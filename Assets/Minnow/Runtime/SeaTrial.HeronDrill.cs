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
    // With "-heronGear Trawl" the host tows from the wheel while the guest works the trawl. Then both clear the deck.
    public sealed partial class SeaTrial
    {
        HeronCrew shipDrill;     // The script. Null in normal play.
        TrawlCrew trawlDrill;    // The script until the deck is clear of loose fish. Null with the ring net and after that.
        const int DrillBag=20;   // Fish in the trawl before the guest hauls it. More than TrawlCrew throws in by hand, so the pushers are used.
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
            Chore job;bool alt; // The press to send now, and whether it is R.
            if(trawlDrill!=null)trawlDrill.HaulNow=Plant.Trawl.Bag>=DrillBag;
            var cmd=trawlDrill!=null?trawlDrill.Step(seq,self,shipSeen,seat,out job,out alt):shipDrill.Step(seq,self,shipSeen,seat,out job,out alt);
            if(trawlDrill!=null)
            {
                yaw=cmd.Yaw;pitch=30; // Down at the fish.
                if(trawlDrill.Done)trawlDrill=null;
            }
            else if(shipDrill.Watching){yaw=260;pitch=22;} // From the port rail down to the middle of the ring.
            else {yaw=cmd.Yaw;pitch=12;}
            if(job!=Chore.None)local.ShipOrderRpc(latest.Epoch,++shipClick,(byte)job,alt);
            return cmd;
        }
        // Puts the net ring's middle on the busiest school.
        void DrillSchool()
        {
            var best=sim.Grounds.Groups[1];
            foreach(var g in sim.Grounds.Groups)if(g.Feeding>best.Feeding && !Population.Full(g.Center))best=g; // The practice stays near the harbor.
            var arm=Quaternion.Euler(0,DrillCourse,0)*HeronShip.RingCentre.U(); // Boat to ring, in the world.
            PutBoat(best.Center-new Vector3(arm.x,0,arm.z).N(),DrillCourse);
        }
        // Puts the boat behind the fullest school, so that the net passes through it. Half ahead from there.
        void DrillTow()
        {
            var best=sim.Grounds.Groups[1];
            foreach(var g in sim.Grounds.Groups)
                if((g.Species==StockKind.Mackerel || g.Species==StockKind.Herring) && g.Available>best.Available)best=g;
            PutBoat(best.Center+best.Velocity*40-Soundings.Unit(DrillCourse)*35,DrillCourse); // It swims on for about 40 seconds.
            var hull=vessel.Pose; // The net trails at full length already. Otherwise the jump would drag it through the sea.
            sim.Ship.Trawl.Shoot(new Frame(hull.Origin-Soundings.Unit(DrillCourse)*HeronTrawl.Warp,hull.Rotation,hull.Velocity,hull.Angular,hull.Centre));
            sim.Throttle=.5f;
        }
        // This player walks behind a pusher whose blade is on the deck.
        bool Pushing(HeronTrawl t)
        {
            foreach(var p in t.Pushers)if(p.Seat==LineSeat()-1 && p.Down)return true;
            return false;
        }
        // Fish that lie loose on the deck now, without those falling down the hatch.
        int Lying()
        {
            int n=0;
            if(Plant!=null)foreach(var f in Plant.Trawl.Loose)if(f.Fall==0)n++;
            return n;
        }
        Action drillAim; // Points the camera while a picture is taken, or null.
        // Runs at the end of LateUpdate, before InletAtmosphere centres its 16 m box of clouds on the camera.
        // A camera moved after that can be outside the box, and the clouds then end at its edges.
        partial void AimDrill()=>drillAim?.Invoke();
        // from: where to take it, model metres of the Heron, or null for this player's own view. to: the place in the middle.
        // late: for the last fish. Aim now, but take it as soon as 1 to 5 fish lie on deck. It says when the drill is out of time.
        // Nothing is saved when the fish are gone first, the time is up or the connection is lost.
        IEnumerator DrillPicture(string name,Vector3? from=null,Vector3 to=default,Func<bool> late=null)
        {
            void Aim() // After the player's camera has moved.
            {
                if(from==null || !eyes || !view)return;
                eyes.transform.position=view.hull.TransformPoint(from.Value-Vector3.forward*HeronHull.Mid);
                eyes.transform.LookAt(view.hull.TransformPoint(to-Vector3.forward*HeronHull.Mid));
            }
            // This player's own arms belong to a view from their eyes. From anywhere else they hang in the air without a body.
            void Arms(bool shown)
            {
                // The empty arms, and the hands on whatever they hold.
                foreach(var arms in new[]{armRenderer?armRenderer.transform:null,view && view.fish?view.fish.hands:null})
                    if(arms)foreach(var part in arms.GetComponentsInChildren<Renderer>(true))part.forceRenderingOff=!shown;
            }
            Arms(from==null);
            drillAim=Aim;
            try
            {
                if(late!=null)while(running && !late() && Lying()>5)yield return null;
                else if(from!=null)yield return new WaitForSecondsRealtime(1); // The exposure needs a moment.
                yield return new WaitForEndOfFrame();
                if(late!=null && (!running || late() || Lying() is 0 or >5))yield break;
                ScreenCapture.CaptureScreenshot(Path.Combine(drillDir,name+".png"));
                yield return null;
            }
            finally{drillAim=null;Arms(true);}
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
            bool trawling=TakeOption(args,"-heronGear")=="Trawl";
            if(trawling)trawlDrill=new TrawlCrew(!drillHost);
            QualitySettings.vSyncCount=0;Application.targetFrameRate=-1;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+600; // Whole drill, in seconds.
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
                exterior=true;
                if(trawling)
                {
                    while(Plant.NetPhase!=2){if(Late()){EndDrill("trawl never shot");yield break;}yield return null;}
                    DrillTow();
                    float left=Time.realtimeSinceStartup; // When this pass began.
                    bool seen=false;
                    while(Plant.NetPhase==2)
                    {
                        if(Late()){EndDrill($"caught only {Plant.Trawl.Bag}");yield break;}
                        if(Time.realtimeSinceStartup>left+70){left=Time.realtimeSinceStartup;DrillTow();}
                        if(!seen && Time.realtimeSinceStartup>left+25)
                        {seen=true;DrillNote("tow knots",Plant.Knots.ToString("F1"));yield return DrillPicture("Towing",new Vector3(1.6f,4.6f,4),new Vector3(0,0,-9));}
                        yield return null;
                    }
                }
                else
                {
                sim.Throttle=1;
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
                DrillSchool();
                }
                exterior=false;sim.Throttle=sim.Rudder=0;
                sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
            }
            else while(latest.Pilot==0 || latest.Pilot==Me){if(!running || Late()){EndDrill("host never drove");yield break;}yield return null;}
            // The guest leaves the wheelhouse only after the drive.
            while(latest.Pilot!=0 && (!trawling || drillHost) || Plant==null){if(!running || Late()){EndDrill("drive never ended");yield break;}yield return null;}
            drillWorking=true;
            string shown=""; // Last step photographed.
            float placed=0;  // When the host last moved the boat, unscaled seconds.
            int busy=0;float busyTime=0; // Frames and seconds with fifteen or more fish loose on deck.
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
                if(w.Trawl.Loose.Count>=15){busy++;busyTime+=Time.unscaledDeltaTime;}
                if(drillHost && !trawling && shipSeen.InRing<DrillCatch && w.NetPhase is 0 or 2 && w.NetTime<=0 && w.Made==0 && Time.unscaledTime>placed+3)
                {placed=Time.unscaledTime;DrillSchool();}
                bool box=latest.Get(Me).Hands==HandPose.Crate;
                string step=trawlDrill!=null?w.Trawl.Loose.Count>0?w.Trawl.Loose.Count>15?Pushing(w.Trawl)?"Pushing":"Fish on deck":!w.Trawl.Landed && w.Trawl.Loose.Count<=8?"Last fish":"":w.Trawl.Landed?"Cod end":w.NetPhase==3 && w.NetTime<2?"Coming aboard":"":
                    drillHost?box?"Hold with crate":w.Waiting>0?"Chute":"":
                    w.NetPhase==2 && shipDrill.Watching?"Net set":w.NetPhase==3?"Net hauling":w.Raw>0?"Sorting table":box?"Crate on deck":"";
                if(step!="" && step!=shown && !File.Exists(Path.Combine(drillDir,step+".png")))
                {
                    shown=step;
                    // Loose fish from above the stern, where nobody stands in the way.
                    if(step is "Fish on deck" or "Last fish")yield return DrillPicture(step,new Vector3(1.5f,3.8f,.2f),new Vector3(0,0,4),step=="Last fish"?Late:null);
                    // The hanging bag from below, 1 m above the deck and to port of whoever waits to untie it.
                    else if(step=="Coming aboard")yield return DrillPicture(step,new Vector3(-.6f,1,3.6f),new Vector3(1,2.3f,1));
                    else{yield return new WaitForSecondsRealtime(.7f);yield return DrillPicture(step);}
                }
                yield return null;
            }
            float rate=(Time.frameCount-frames)/(Time.realtimeSinceStartup-clock); // Both windows share one PC.
            yield return new WaitForSecondsRealtime(1.5f);
            yield return DrillPicture("Finished");
            DrillNote("fps",rate.ToString("F0"));
            if(busyTime>0)DrillNote("deck fps",(busy/busyTime).ToString("F0"));
            if(trawling && !File.Exists(Path.Combine(drillDir,"Last fish.png")))DrillNote("last fish","no picture");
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
