#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Minnow
{
    // Scripted host and guest for Tin Minnow's net, one per game window, over real UDP. Development builds only.
    // Tools/LineKit/pair.py --kit net starts both and compares what they report.
    // It presses no keys: NetInput, HaulInput and the shop's buttons still need a person.
    // The report, placing and port helpers, and the drillHost, drillCompany, drillWorking and drillDir fields, are in SeaTrial.LineDrill.cs.
    public sealed partial class SeaTrial
    {
        NetCrew netCrew; // The scripted deckhand. Null in normal play.

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenNetDrill()
        {
            if(Active && TakeOption(Environment.GetCommandLineArgs(),"-netSeat")!=null)Active.StartCoroutine(Active.NetHaulDrill());
        }
        // Called once per physics step for this player's keys. The host steers, the guest works the deck.
        Command NetDrillInput(int seq)
        {
            var self=latest.Get(Me);var s=HaulNow;
            var cmd=new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            if(!drillWorking || s==null || self.Id==0 || netNow.Epoch!=latest.Epoch)return cmd;
            if(drillHost)
            {
                var marker=netNow.Count>0?netNow.At(0).Top:latest.Hull.Origin+latest.Hull.Direction(System.Numerics.Vector3.UnitZ)*50; // Where to bring the boat back to.
                NetDrill.Return(ref cmd,latest.Hull,latest.Throttle,netNow.Length,marker,s.Phase>=HaulPhase.Pursing || netCrew.Done);
                yaw=205;pitch=12;cmd.Yaw=yaw;cmd.Pitch=pitch; // Look aft over the port rail.
                return cmd;
            }
            cmd=netCrew.Deckhand(seq,self,LineSeat()-1,netNow.Drive,netNow.Load,AtNetControl,CanHook,s,latest.Fishing,latest.Cargo,latest.Ice!=0,
                out var order,out var act,out var pack,out bool openIce);
            yaw=cmd.Yaw;pitch=cmd.Pitch;
            if(order!=null)local.NetOrderRpc(order.Value,netNow.Revision,latest.Epoch,sequence);
            if(pack!=null)local.FishRpc(pack.Value,-1,latest.Fishing.Hold.Revision);
            if(openIce)local.UseRpc(ActionKey.OpenIce);
            else if(act!=HaulAct.None)local.HaulOrderRpc(act,latest.Epoch);
            return cmd;
        }

        IEnumerator NetHaulDrill()
        {
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-netSeat"),root=TakeOption(args,"-lineTake");
            if(seat!="Host" && seat!="Guest" || string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-linePort"),out var udp) || udp<1024)
            {Debug.LogError("Invalid net drill options");Application.Quit(2);yield break;}
            drillDir=Path.Combine(root,seat);
            if(Directory.Exists(drillDir)){Debug.LogError("Use a fresh folder for each net drill");Application.Quit(2);yield break;}
            Directory.CreateDirectory(drillDir);
            drillHost=seat=="Host";drillCompany=Array.IndexOf(args,"-lineCompany")>=0;
            bool hunted=Array.IndexOf(args,"-netSharks")>=0; // Sharks come during this set.
            netCrew=new NetCrew();
            QualitySettings.vSyncCount=0;Application.targetFrameRate=60;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+900; // Whole drill, in seconds.
            bool Late()=>Time.realtimeSinceStartup>until;
            void Join(){if(drillCompany)Connect(false);else Connect(false,netRig:true,catching:true);}
            if(drillCompany)
            {
#if MINNOW_COMMERCIAL
                slotName="drill-"+DateTime.Now.ToString("HHmmssfff"); // A new save each time.
                if(drillHost)HostTestCompany();else Join();
#else
                EndDrill("build without MINNOW_COMMERCIAL");yield break;
#endif
            }
            else if(drillHost){testSeed="84";HostNetFishing();}
            else Join();
            if(!running){EndDrill("could not start: "+status);yield break;}
            while(local==null || latest.Tick==0){if(!running || Late()){EndDrill("no connection: "+status);yield break;}yield return null;}
            DrillNote("protocol",net.NetworkConfig.ProtocolVersion.ToString());
            if(drillHost)
            {
                File.WriteAllText(Path.Combine(drillDir,"ready"),port);
                while(latest.B.Id==0){if(Late()){EndDrill("guest never joined");yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(3); // Shader warm-up in the second window.
                if(drillCompany)
                {
#if MINNOW_COMMERCIAL
                    if(company.Book.Captain!=0)DrillOrder(PortAction.Captain);
                    int cash=company.Book.Cash; // Company money before buying, in dollars.
                    // The line kit is bought last, so the net is only fitted if the captain's choice works.
                    if(!DrillOrder(PortAction.Install,(int)Installation.Net,Commercial.Cost(Installation.Net)) ||
                        !company.Book.Trade.Owns(Installation.Net)){EndDrill("net not bought: "+company.Error);yield break;}
                    DrillNote("price",(cash-company.Book.Cash).ToString());
                    if(!DrillOrder(PortAction.Install,(int)Installation.LineKit,Commercial.Cost(Installation.LineKit))){EndDrill("line kit not bought: "+company.Error);yield break;}
                    DrillOrder(PortAction.Rail,(int)RailKit.Net);
                    int home=Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.GullInlet && company.Book.Equipped(c)); // The drill places the boat on Gull Inlet's grounds.
                    if(!DrillOrder(PortAction.Depart,home) || company.Book.Stage!=TripStage.Sailing){EndDrill("could not depart: "+company.Error);yield break;}
#endif
                }
                else ResetTrial();
                if(sim.Fitted!=RailKit.Net){EndDrill("net not fitted: "+sim.Fitted);yield break;}
                // Start 19 m east of a herring school, heading north, so a turn to port goes round it.
                // Setting takes about 50 seconds and the school swims about 14 m meanwhile, so aim 30 seconds ahead of it.
                var school=sim.Grounds.Groups.First(g=>g.Species==StockKind.Herring);
                PutBoat(school.Center+school.Velocity*30+System.Numerics.Vector3.UnitX*19,0);
                DrillNote("seed",sim.Grounds.Seed.ToString()); // The fish of this trip. A company draws its own seed.
                sim.Crew[0].Board(Deck.Pilot);sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
                if(sim.Pilot!=Me){EndDrill("host could not take the helm");yield break;}
                if(hunted && !SharkDrill()){EndDrill("no sharks");yield break;}
            }
            while(HaulNow==null || latest.Pilot==0)
            {
                if(!running || Late()){EndDrill("never went sailing with the net: "+status);yield break;}yield return null;
            }
            drillWorking=true;

            // Work one set. The host cuts the power once, and the guest drops out once, while hauling.
            string shown="";             // Last step photographed.
            bool left=false,cut=false,back=false,set=false; // set: the ring has been closed.
            int ring=0;                  // Host: most fish inside the closed ring before any dived out.
            while(true)
            {
                var s=HaulNow;
                if(Late()){EndDrill($"timed out in {haulSeen.Phase}/{netNow.Drive}, {netNow.Length:F0} m out, prompt {HaulHint(latest.Get(Me),NetHint(latest.Get(Me),"none"))}");yield break;}
                if(!running){EndDrill("lost connection: "+status);yield break;}
                if(latest.RecoveryClock.Active || drillCompany && latest.DayClock<0){EndDrill("trip ended early");yield break;}
                if(s==null){yield return null;continue;}
                set|=s.Phase>=HaulPhase.Pursing;
                if(drillHost)ring=Math.Max(ring,haul.InRing);
                if(drillHost?set && s.Phase==HaulPhase.Ready && s.Waiting==0 && !latest.Fishing.Hold.Netted:netCrew.Done)break;
                string step=$"{s.Phase}-{(s.Scoop>0?"scoop":s.InWell>0?"well":"net")}{(hunted?"-"+Menace.Stage:"")}";
                if(step!=shown && !File.Exists(Path.Combine(drillDir,step+".png")))
                {
                    shown=step;yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(drillDir,step+".png"));
                }
                bool hauling=s.Phase==HaulPhase.Gathering && netNow.Drive==NetDrive.Recovering && netNow.Owner!=0; // The guest is on the lever.
                if(drillHost && !cut && hauling)
                {
                    cut=true;int fish=sim.Grounds.Captured; // Fish caught before the power went.
                    haul.SwitchedOff=true;haulChanged=true;yield return new WaitForSecondsRealtime(1.5f);
                    DrillNote("power",sim.NetRig.Drive==NetDrive.Brake && sim.Grounds.Captured==fish?"braked":"FAILED");
                    haul.SwitchedOff=false;haulChanged=true;
                }
                if(drillHost && !back && cut && latest.B.Id==0)
                {
                    back=true;yield return new WaitForSecondsRealtime(.5f);
                    DrillNote("guest-left",sim.NetRig.Drive==NetDrive.Brake && sim.NetRig.Owner==0 && sim.NetRig.Pinned?"braked":"FAILED");
                    DrillNote("claims-left",sim.Grounds.Captured.ToString());
                    while(latest.B.Id==0 && !Late())yield return null;
                    DrillNote("claims-back",sim.Grounds.Captured.ToString());
                }
                if(!drillHost && !left && hauling && netNow.Length<60) // Well after the power test, which starts near 90 m.
                {
                    left=true;drillWorking=false;net.Shutdown();
                    while(running || net.ShutdownInProgress)yield return null;
                    yield return new WaitForSecondsRealtime(3);
                    Join();
                    while(HaulNow==null){if(!running || Late()){EndDrill("could not rejoin: "+status);yield break;}yield return null;}
                    netCrew=new NetCrew();drillWorking=true;DrillNote("rejoined",HaulNow.Phase.ToString());
                }
                yield return null;
            }
            yield return new WaitForSecondsRealtime(1);
            DrillNote("mackerel",haulSeen.IcedBig.ToString());DrillNote("herring",haulSeen.IcedHerring.ToString());
            if(hunted){DrillNote("sharks",Menace.Stage.ToString());DrillNote("lost",Menace.Losses.ToString());}
            if(drillHost)DrillNote("ring",ring.ToString());
            if(drillHost)DrillNote("captured",sim.Grounds.Captured.ToString());
            drillWorking=false;
            if(drillCompany)
            {
                if(drillHost)
                {
                    PutBoat(Harbor.Berth,0);yield return new WaitForSecondsRealtime(4);
                    if(!DrillOrder(PortAction.Tie)){EndDrill("could not tie up");yield break;}
                    yield return new WaitForSecondsRealtime(1);
                    DrillOrder(PortAction.Bell);
                }
                while(board==null || board.Stage!=TripStage.Settlement)
                {
                    if(!running || Late()){EndDrill("no sale");yield break;}yield return null;
                }
                yield return new WaitForSecondsRealtime(2);
                DrillNote("sold",board.Last.Deposited.ToString());DrillNote("gross",board.Last.Gross.ToString());
                DrillNote("cash",board.Cash.ToString());
                ScreenCapture.CaptureScreenshot(Path.Combine(drillDir,"Sale.png"));
                yield return new WaitForSecondsRealtime(1);
            }
            // The host stays up until the guest has written its figures.
            string peer=Path.Combine(root,"Guest","done");
            if(!drillHost)File.WriteAllText(peer,"");
            else while(!File.Exists(peer) && !Late())yield return null;
            EndDrill("complete");
        }
    }
}
#endif
