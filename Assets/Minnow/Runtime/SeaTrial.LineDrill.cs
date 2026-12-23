#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using Minnow.Longline;
using UnityEngine;

namespace Minnow
{
    // Scripted host and guest for Tin Minnow's longline kit, one per game window, over real UDP.
    // Tools/LineKit/pair.py starts both and compares what they report. Development builds only.
    // It presses no keys: LineInput and the shop's buttons still need a person.
    public sealed partial class SeaTrial
    {
        LineCrew lineDrill;     // The script. Null in normal play.
        bool drillHost;         // This window hosts and steers. The other one works the line.
        bool drillCompany;      // Buy the kit, then sell the catch, instead of the free practice.
        bool drillWorking;      // The boat is on the grounds and the script may act.
        string drillDir;        // Folder for this window's report and pictures.
        const float DrillCourse=40; // Setting course in degrees.

        // Starts the drill when the game was launched with its options.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenLineDrill()
        {
            if(Active && TakeOption(Environment.GetCommandLineArgs(),"-lineSeat")!=null)Active.StartCoroutine(Active.LineDrill());
        }
        // Called once per physics step for this player's movement keys. Only the deckhand walks.
        Command DrillInput(int seq)
        {
            var self=latest.Get(Me);var s=Rope;
            if(!drillWorking || s==null || self.Id==0)return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            if(drillHost)
            {
                (sim.Throttle,sim.Rudder)=lineDrill.Helm(vessel.Pose,s,DrillCourse);
                yaw=205;pitch=12; // Look aft over the port rail.
                return new Command{Seq=seq,Yaw=yaw,Pitch=pitch};
            }
            int seat=LineSeat();
            var cmd=lineDrill.Deckhand(seq,self,s,seat,latest.Cargo,latest.Ice!=0,lineSeen.Full,out var act,out int slot,out bool openIce);
            yaw=cmd.Yaw;pitch=cmd.Pitch;
            if(openIce)local.UseRpc(ActionKey.OpenIce);
            else if(act!=Act.None)SendLine(s,seat,act,slot);
            return cmd;
        }
        void DrillNote(string name,string value)
        {
            Debug.Log($"[LineDrill] {name}={value}");
            File.AppendAllText(Path.Combine(drillDir,"report.txt"),name+"="+value+"\n");
        }
        void EndDrill(string result)
        {
            DrillNote("result",result);
            Application.Quit(result=="complete"?0:2);
        }
        void DrillPlace(System.Numerics.Vector3 at,float heading)
        {
            vessel.body.linearVelocity=vessel.body.angularVelocity=Vector3.zero;
            vessel.body.position=at.U()+Vector3.up*vessel.FloatHeight;
            vessel.body.rotation=Quaternion.Euler(0,heading,0);
            sim.Throttle=sim.Rudder=0;
            Physics.SyncTransforms();previous=vessel.Pose;
        }
        bool DrillOrder(PortAction action,int seat=0,int a=0)
        {
            int before=company.Book.Revision;
            PortRequest(Me,new PortOrder{Action=action,Revision=before,Trip=company.Book.Generation,Lines=company.Book.Lines,Seat=seat,A=a});
            return company.Book.Revision!=before || action==PortAction.Tie && company.Book.Tied;
        }
        // Fish on hooks, or being handled at the rail, that the grounds still hold for the line.
        int DrillClaims(){int n=0;foreach(var g in sim.Grounds.Groups)n+=g.Stock-g.Available;return n;}

        IEnumerator LineDrill()
        {
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-lineSeat"),root=TakeOption(args,"-lineTake");
            if(seat!="Host" && seat!="Guest" || string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-linePort"),out var udp) || udp<1024)
            {Debug.LogError("Invalid line drill options");Application.Quit(2);yield break;}
            drillDir=Path.Combine(root,seat);
            if(Directory.Exists(drillDir)){Debug.LogError("Use a fresh folder for each line drill");Application.Quit(2);yield break;}
            Directory.CreateDirectory(drillDir);
            drillHost=seat=="Host";drillCompany=Array.IndexOf(args,"-lineCompany")>=0;
            lineDrill=new LineCrew();
            QualitySettings.vSyncCount=0;Application.targetFrameRate=60;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+900; // Whole drill, in seconds.
            bool Late()=>Time.realtimeSinceStartup>until;
            if(drillCompany)
            {
#if MINNOW_COMMERCIAL
                slotName="drill-"+DateTime.Now.ToString("HHmmssfff"); // A new save each time.
                if(drillHost)HostTestCompany();else Connect(false);
#else
                EndDrill("build without MINNOW_COMMERCIAL");yield break;
#endif
            }
            else if(drillHost){testSeed="84";HostLineTrial();}
            else Connect(false,lineRig:true);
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
                    int cash=company.Book.Cash;
                    if(!DrillOrder(PortAction.Install,(int)Installation.LineKit,Commercial.Cost(Installation.LineKit)) ||
                        !company.Book.Trade.Owns(Installation.LineKit)){EndDrill("kit not bought: "+company.Error);yield break;}
                    DrillNote("price",(cash-company.Book.Cash).ToString());
                    int home=Array.FindIndex(company.Book.Offers(),c=>c.Region==RegionId.GullInlet && company.Book.Equipped(c)); // The drill places the boat on Gull Inlet's grounds.
                    if(!DrillOrder(PortAction.Depart,home) || company.Book.Stage!=TripStage.Sailing){EndDrill("could not depart: "+company.Error);yield break;}
#endif
                }
                else ResetTrial();
                // Long ledge holds cod for the company trip. South drift holds halibut for the practice.
                DrillPlace(BottomGround.All[drillCompany?1:3].Point-Soundings.Unit(DrillCourse)*24,DrillCourse);
                sim.Crew[0].Board(Deck.Pilot);sim.Act(0,ActionKey.Use,vessel.Pose);
                yield return new WaitForSecondsRealtime(1);
                if(sim.Pilot!=Me){EndDrill("host could not take the helm");yield break;}
            }
            else while(Rope==null || latest.Pilot==0)
            {
                if(!running || Late()){EndDrill("never went sailing: "+status);yield break;}yield return null;
            }
            drillWorking=true;
            while(Rope==null){if(!running || Late()){EndDrill("no line state");yield break;}yield return null;}
            int first=Rope.Epoch; // Number of the line worked in this drill. A practice reset has already used one.

            // Work the line. The guest drops out once, and the host cuts the power once, while hauling.
            string shown="";      // Last step photographed.
            bool left=false,cut=false,back=false;
            while(true)
            {
                if(Late()){var g=lineSeen.Line;EndDrill($"timed out in {g?.Stage}/{g?.Phase}/{g?.Recovery}, prompt {LineHint(latest.Get(Me),"none")}");yield break;}
                if(!running){EndDrill("lost connection: "+status);yield break;}
                if(latest.RecoveryClock.Active || drillCompany && latest.DayClock<0){EndDrill("trip ended early");yield break;}
                var s=Rope;
                if(s==null){yield return null;continue;}
                if(s.Epoch>first)break; // The guest coiled the first line and racked a fresh one.
                string step=$"{s.Stage}-{s.Phase}-{s.Recovery}";
                if(step!=shown && !File.Exists(Path.Combine(drillDir,step+".png")))
                {
                    shown=step;yield return new WaitForEndOfFrame();
                    ScreenCapture.CaptureScreenshot(Path.Combine(drillDir,step+".png"));
                }
                bool hauling=s.Stage==Stage.Haul && s.Driver==2; // The guest is running the hauler.
                if(drillHost && !cut && hauling && s.Returned>=1)
                {
                    cut=true;int fish=DrillClaims();
                    kit.SwitchedOff=true;lineChanged=true;yield return new WaitForSecondsRealtime(1.5f);
                    DrillNote("power",kit.Gear.Drive==Drive.Brake && kit.Gear.Driver==0 && DrillClaims()==fish?"braked":"FAILED");
                    kit.SwitchedOff=false;lineChanged=true;
                }
                if(drillHost && !back && cut && latest.B.Id==0)
                {
                    back=true;yield return new WaitForSecondsRealtime(.5f);
                    DrillNote("guest-left",kit.Gear.Drive==Drive.Brake && kit.Gear.Driver==0?"braked":"FAILED");
                    DrillNote("claims-left",DrillClaims().ToString());
                    while(latest.B.Id==0 && !Late())yield return null;
                    DrillNote("claims-back",DrillClaims().ToString());
                }
                if(!drillHost && !left && hauling && s.Returned>=3)
                {
                    left=true;drillWorking=false;net.Shutdown();
                    while(running || net.ShutdownInProgress)yield return null;
                    yield return new WaitForSecondsRealtime(3);
                    Connect(false,lineRig:!drillCompany);
                    while(Rope==null){if(!running || Late()){EndDrill("could not rejoin: "+status);yield break;}yield return null;}
                    lineDrill=new LineCrew();drillWorking=true;DrillNote("rejoined",Rope.Stage.ToString());
                }
                yield return null;
            }
            yield return new WaitForSecondsRealtime(1);
            DrillNote("cod",lineSeen.Cod.ToString());DrillNote("halibut",lineSeen.Halibut.ToString());
            if(drillHost)DrillNote("captured",sim.Grounds.Captured.ToString());
            drillWorking=false;
            if(drillCompany)
            {
                if(drillHost)
                {
                    DrillNote("lines",company.Book.Lines.ToString());
                    DrillPlace(Harbor.Berth,0);yield return new WaitForSecondsRealtime(4);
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
