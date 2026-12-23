#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using UnityEngine;

namespace Minnow
{
    // Scripted host and guest aboard the Northbound, one per game window, over real UDP.
    // Tools/HeronTrip/pair.py --boat northbound starts both and compares what they report. Development builds only.
    // The host drives, then works the winch and the live well. The guest works the rail, the table and the hatch.
    // The boat is placed on the ground, not steered there, and the pot does not have to soak. No keys are pressed:
    // CrabInput still needs a person.
    public sealed partial class SeaTrial
    {
        CrabCrew crabDrill;      // The script. Null in normal play.

        // Starts the drill when the game was launched with its options.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenCrabDrill()
        {
            if(Active && TakeOption(Environment.GetCommandLineArgs(),"-crabSeat")!=null)Active.StartCoroutine(Active.CrabDrill());
        }
        // Called once per physics step for this player's movement keys. seq: input number.
        Command CrabDrillInput(int seq)
        {
            var self=latest.Get(Me);
            int seat=LineSeat()-1; // Crew slot of this player, 0 to 5.
            if(!drillWorking || Crab==null || seat<0)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            self.Pos=CrabFeet(self);
            var cmd=crabDrill.Step(seq,self,Crab,seat,Crab.Hooks(latest.Hull),latest.Panel.Red!=0,out var job);
            // At the pot stations look at the pot, or at the buoy side while it is under water. Otherwise look ahead.
            bool atPots=NorthboundShip.AtPots(self.Pos);
            yaw=atPots?(drillHost?45:5):cmd.Yaw;pitch=atPots?8:cmd.Pitch>0?cmd.Pitch:12;
            if(job!=CrabJob.None)local.ShipOrderRpc(latest.Epoch,++shipClick,(byte)job,false);
            return cmd;
        }
        IEnumerator CrabDrill()
        {
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-crabSeat"),root=TakeOption(args,"-crabTake");
            if(seat!="Host" && seat!="Guest" || string.IsNullOrEmpty(root) || !Directory.Exists(root) || !HasNorthbound ||
               !ushort.TryParse(TakeOption(args,"-crabPort"),out var udp) || udp<1024)
            {Debug.LogError("Invalid Northbound drill options, or a build without her model");Application.Quit(2);yield break;}
            drillDir=Path.Combine(root,seat);
            if(Directory.Exists(drillDir)){Debug.LogError("Use a fresh folder for each Northbound drill");Application.Quit(2);yield break;}
            Directory.CreateDirectory(drillDir);
            drillHost=seat=="Host";
            crabDrill=new CrabCrew(drillHost);
            QualitySettings.vSyncCount=0;Application.targetFrameRate=-1;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+420; // Whole drill, in seconds.
            bool Late()=>Time.realtimeSinceStartup>until;
            if(drillHost){testSeed="83";HostNorthboundTrial();}
            else Connect(false,boat:Boat.Northbound);
            if(!running){EndDrill("could not start: "+status);yield break;}
            while(local==null || latest.Tick==0){if(!running || Late()){EndDrill("no connection: "+status);yield break;}yield return null;}
            DrillNote("protocol",net.NetworkConfig.ProtocolVersion.ToString());
            if(drillHost)
            {
                File.WriteAllText(Path.Combine(drillDir,"ready"),port);
                while(latest.B.Id==0){if(Late()){EndDrill("guest never joined");yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(3); // Shader warm-up in the second window.
                ResetTrial();
                DrillPlace(CrabGround.All[1].Point,DrillCourse);
                yield return new WaitForSecondsRealtime(4);
                DrillNote("float",(vessel.body.position.y-ocean.DisplayHeight(vessel.Pose.Origin)).ToString("F2")); // Deck above the sea, 1.06 by design.
                sim.Crew[0].Board(Deck.Pilot);sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
                if(sim.Pilot!=Me){EndDrill("host could not take the helm");yield break;}
                yield return DrillPicture("Wheelhouse");
                exterior=true;sim.Throttle=1;
                float roll=0,fast=0; // Largest heel in degrees and best speed in knots.
                float start=Time.realtimeSinceStartup;
                bool pictured=false;
                while(Time.realtimeSinceStartup<start+60)
                {
                    float t=Time.realtimeSinceStartup-start;
                    sim.Rudder=t>42?1:0; // Straight for 42 seconds, then hard over for 18.
                    fast=Mathf.Max(fast,Harbor.Speed(vessel.Pose));
                    roll=Mathf.Max(roll,Mathf.Abs(Mathf.DeltaAngle(0,vessel.body.rotation.eulerAngles.z)));
                    if(t>25 && !pictured){pictured=true;yield return DrillPicture("Under way");}
                    yield return null;
                }
                DrillNote("knots",fast.ToString("F1"));DrillNote("roll",roll.ToString("F1"));
                exterior=false;sim.Throttle=sim.Rudder=0;
                DrillPlace(CrabGround.All[1].Point,DrillCourse);
                sim.Act(0,ActionKey.Use,vessel.Pose);sim.Crew[0].Board(Deck.Spawn(0)); // Straight down to the working deck.
                yield return new WaitForSecondsRealtime(1);
            }
            else while(latest.Pilot==0 || latest.Pilot==Me){if(!running || Late()){EndDrill("host never drove");yield break;}yield return null;}
            // The guest starts only after the drive.
            while(latest.Pilot!=0 || Crab==null){if(!running || Late()){EndDrill("drive never ended");yield break;}yield return null;}
            drillWorking=true;
            int frames=Time.frameCount;float clock=Time.realtimeSinceStartup;
            while(Crab==null || Crab.Booked==0)
            {
                var s=Crab;
                if(!running){EndDrill("lost connection: "+status);yield break;}
                if(s==null){yield return null;continue;}
                if(Late())
                {
                    EndDrill($"timed out: rail {s.Rail} phase {s.Pose.Phase} table {s.Table} power {s.Power} "+
                        $"at {latest.Get(Me).Pos} hint {CrabHint(latest.Get(Me),"none")}");
                    yield break;
                }
                if(drillHost && s.Rail<0 && s.BuoyRange>=0 && s.BuoyCrab<NorthboundShip.PerBasket)s.Ripen();
                bool basket=latest.Get(Me).Hands==HandPose.Crate;
                // The moments worth a picture. Each is taken once.
                string step=basket?!drillHost?"Basket":(latest.Get(Me).Pos-NorthboundHull.Well(0)).Length()<.5f?"Live wells":"":s.Rail<0?s.Table>0 && !drillHost?"Sorting table":"":
                    s.Pose.Phase is Pots.SetPhase.Released or Pots.SetPhase.Feeding or Pots.SetPhase.Landing?"Pot "+s.Pose.Phase:"";
                if(step!="" && !File.Exists(Path.Combine(drillDir,step+".png")))
                {
                    if(s.Pose.Phase==Pots.SetPhase.Landing)yield return new WaitForSecondsRealtime(5); // Out of the water and over the rail.
                    yield return DrillPicture(step);
                }
                yield return null;
            }
            float rate=(Time.frameCount-frames)/(Time.realtimeSinceStartup-clock); // Both windows share one PC.
            yield return new WaitForSecondsRealtime(1.5f);
            yield return DrillPicture("Finished");
            DrillNote("fps",rate.ToString("F0"));
            DrillNote("booked",Crab.Booked.ToString());DrillNote("crab",Crab.Live[0].Count.ToString());
            DrillNote("pots",string.Join(" ",Array.ConvertAll(Crab.Pots,p=>p.State.ToString())));
            DrillNote("power",Crab.Power.ToString());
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
