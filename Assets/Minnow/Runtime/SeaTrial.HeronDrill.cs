#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using Minnow.Heron;
using UnityEngine;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // Scripted host and guest aboard the Blue Heron, one per game window, over real UDP.
    // Tools/HeronTrip/pair.py starts both and compares what they report. Development builds only.
    // The host drives, then works the hold. The guest works the net and the benches. The boat is placed on the
    // school, not steered there. No keys are pressed: ShipInput still needs a person.
    public sealed partial class SeaTrial
    {
        HeronCrew shipDrill;     // The script. Null in normal play.
        const int DrillCatch=8;  // Fish in the ring before the guest shoots and hauls.

        // Starts the drill when the game was launched with its options.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenShipDrill()
        {
            if(Active && TakeOption(Environment.GetCommandLineArgs(),"-heronSeat")!=null)Active.StartCoroutine(Active.ShipDrill());
        }
        // Called once per physics step for this player's movement keys. seq: input number.
        Command ShipDrillInput(int seq)
        {
            var self=latest.Get(Me);
            int seat=LineSeat()-1; // Crew slot of this player, 0 to 5.
            if(!drillWorking || Plant==null || seat<0)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            if(!net.IsServer)self.Pos=predicted.Pos;
            var cmd=shipDrill.Step(seq,self,shipSeen,seat,out var job,out bool alt);
            if(shipDrill.Watching){yaw=260;pitch=22;} // From the port rail down to the middle of the ring.
            else {yaw=cmd.Yaw;pitch=12;}
            if(job!=Chore.None)local.ShipOrderRpc(latest.Epoch,++shipClick,(byte)job,alt);
            return cmd;
        }
        // Puts the net ring's middle on the busiest school.
        void DrillSchool()
        {
            var best=sim.Grounds.Groups[1];
            foreach(var g in sim.Grounds.Groups)if(g.Feeding>best.Feeding)best=g;
            var arm=Quaternion.Euler(0,DrillCourse,0)*HeronShip.RingCentre.U(); // Boat to ring, in the world.
            DrillPlace(best.Center-new Vector3(arm.x,0,arm.z).N(),DrillCourse);
        }
        IEnumerator DrillPicture(string name)
        {
            yield return new WaitForEndOfFrame();
            ScreenCapture.CaptureScreenshot(Path.Combine(drillDir,name+".png"));
            yield return null;
        }

        IEnumerator ShipDrill()
        {
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-heronSeat"),root=TakeOption(args,"-heronTake");
            if(seat!="Host" && seat!="Guest" || string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-heronPort"),out var udp) || udp<1024)
            {Debug.LogError("Invalid Heron drill options");Application.Quit(2);yield break;}
            drillDir=Path.Combine(root,seat);
            if(Directory.Exists(drillDir)){Debug.LogError("Use a fresh folder for each Heron drill");Application.Quit(2);yield break;}
            Directory.CreateDirectory(drillDir);
            drillHost=seat=="Host";
            shipDrill=new HeronCrew(drillHost,DrillCatch);
            QualitySettings.vSyncCount=0;Application.targetFrameRate=-1;
            yield return null;
            port=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+420; // Whole drill, in seconds.
            bool Late()=>Time.realtimeSinceStartup>until;
            if(drillHost){testSeed="83";HostHeronTrial();}
            else Connect(false,boat:Boat.BlueHeron);
            if(!running){EndDrill("could not start: "+status);yield break;}
            while(local==null || latest.Tick==0){if(!running || Late()){EndDrill("no connection: "+status);yield break;}yield return null;}
            DrillNote("protocol",net.NetworkConfig.ProtocolVersion.ToString());
            if(drillHost)
            {
                File.WriteAllText(Path.Combine(drillDir,"ready"),port);
                while(latest.B.Id==0){if(Late()){EndDrill("guest never joined");yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(3); // Shader warm-up in the second window.
                ResetTrial();
                DrillSchool();
                yield return new WaitForSecondsRealtime(4);
                DrillNote("float",(vessel.body.position.y-ocean.DisplayHeight(vessel.Pose.Origin)).ToString("F2")); // Deck above the sea, 1.3 by design.
                sim.Crew[0].Board(Deck.Pilot);sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
                if(sim.Pilot!=Me){EndDrill("host could not take the helm");yield break;}
                yield return DrillPicture("Wheelhouse");
                exterior=true;sim.Throttle=1;
                float roll=0,fast=0; // Largest heel in degrees and best speed in knots.
                float start=Time.realtimeSinceStartup;
                bool pictured=false;
                while(Time.realtimeSinceStartup<start+45)
                {
                    float t=Time.realtimeSinceStartup-start;
                    sim.Rudder=t>30?1:0; // Straight for 30 seconds, then hard over for 15.
                    fast=Mathf.Max(fast,Mathf.Abs(Plant.Knots));roll=Mathf.Max(roll,Mathf.Abs(Plant.Roll));
                    if(t>25 && !pictured){pictured=true;yield return DrillPicture("Under way");}
                    yield return null;
                }
                DrillNote("knots",fast.ToString("F1"));DrillNote("roll",roll.ToString("F1"));
                exterior=false;sim.Throttle=sim.Rudder=0;
                DrillSchool();sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
            }
            else while(latest.Pilot==0 || latest.Pilot==Me){if(!running || Late()){EndDrill("host never drove");yield break;}yield return null;}
            // The guest leaves the wheelhouse only after the drive.
            while(latest.Pilot!=0 || Plant==null){if(!running || Late()){EndDrill("drive never ended");yield break;}yield return null;}
            drillWorking=true;
            string shown=""; // Last step photographed.
            float placed=0;  // When the host last moved the boat, unscaled seconds.
            int frames=Time.frameCount;float clock=Time.realtimeSinceStartup;
            while(shipSeen.Booked==0 || shipSeen.Booked<shipSeen.Aboard)
            {
                var w=Plant;
                if(!running){EndDrill("lost connection: "+status);yield break;}
                if(w==null){yield return null;continue;}
                if(Late())
                {
                    EndDrill($"timed out: net {w.NetPhase} ring {shipSeen.InRing} raw {w.Raw} sorted {w.Sorted} cut {w.Cut} "+
                        $"chute {w.Waiting} power {w.Power} at {latest.Get(Me).Pos} hint {ShipHint(latest.Get(Me),"none")}");
                    yield break;
                }
                // The guest shoots as soon as enough fish are in the ring, and hauls the same way.
                if(drillHost && shipSeen.InRing<DrillCatch && w.NetPhase is 0 or 2 && w.NetTime<=0 && w.Made==0 && Time.unscaledTime>placed+3)
                {placed=Time.unscaledTime;DrillSchool();}
                bool box=latest.Get(Me).Hands==HandPose.Crate;
                string step=drillHost?box?"Hold with crate":w.Waiting>0?"Chute":"":
                    w.NetPhase==2 && shipDrill.Watching?"Net set":w.NetPhase==3?"Net hauling":w.Raw>0?"Sorting table":box?"Crate on deck":"";
                if(step!="" && step!=shown && !File.Exists(Path.Combine(drillDir,step+".png")))
                {shown=step;yield return new WaitForSecondsRealtime(.7f);yield return DrillPicture(step);}
                yield return null;
            }
            float rate=(Time.frameCount-frames)/(Time.realtimeSinceStartup-clock); // Both windows share one PC.
            yield return new WaitForSecondsRealtime(1.5f);
            yield return DrillPicture("Finished");
            DrillNote("fps",rate.ToString("F0"));
            DrillNote("booked",shipSeen.Booked.ToString());DrillNote("aboard",shipSeen.Aboard.ToString());
            DrillNote("rack",string.Join(" ",Plant.Count));DrillNote("power",Plant.Power.ToString());
            if(drillHost)DrillNote("captured",sim.Grounds.Captured.ToString());
            drillWorking=false;
            // The host stays up until the guest has written its figures.
            string peer=Path.Combine(root,"Guest","done");
            if(!drillHost)File.WriteAllText(peer,"");
            else while(!File.Exists(peer) && !Late())yield return null;
            EndDrill("complete");
        }
    }
}
#endif
