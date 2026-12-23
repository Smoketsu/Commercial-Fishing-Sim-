#if DEVELOPMENT_BUILD
using System;
using System.Collections;
using System.IO;
using System.Linq;
using Minnow.Icing;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Scripted host and guest in Ice Strait, one per game window, over real UDP. Development builds only.
    // Tools/IceTrip/pair.py starts both and compares what they report. The guest takes a mallet, breaks one rail clear,
    // drops out and comes back. The host moves the boat and the guest. No keys are pressed: IceInput still needs a person.
    // The report, placing and port helpers, and drillHost and drillDir, are in SeaTrial.LineDrill.cs.
    public sealed partial class SeaTrial
    {
        bool iceDrill; // This window plays the script. It then ignores the keyboard and mouse.

        // Starts the drill when the game was launched with its options.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void OpenIceDrill()
        {
            if(Active && TakeOption(Environment.GetCommandLineArgs(),"-iceSeat")!=null)Active.StartCoroutine(Active.IceDrill());
        }
        IEnumerator IceDrill()
        {
            string[] args=Environment.GetCommandLineArgs();
            string seat=TakeOption(args,"-iceSeat"),root=TakeOption(args,"-iceTake");
            if(seat!="Host" && seat!="Guest" || string.IsNullOrEmpty(root) || !Directory.Exists(root) ||
               !ushort.TryParse(TakeOption(args,"-icePort"),out var udp) || udp<1024 ||
               !Enum.TryParse(TakeOption(args,"-iceBoat"),out Boat boat)) // Only the host uses it. The guest learns the boat from the ice.
            {Debug.LogError("Invalid ice drill options");Application.Quit(2);yield break;}
            drillDir=Path.Combine(root,seat);
            if(Directory.Exists(drillDir)){Debug.LogError("Use a fresh folder for each ice drill");Application.Quit(2);yield break;}
            Directory.CreateDirectory(drillDir);
            drillHost=seat=="Host";iceDrill=true;
            QualitySettings.vSyncCount=0;Application.targetFrameRate=60;
            yield return null;
            port=joinPort=udp.ToString();address="127.0.0.1";skipper=drillHost?"DrillHost":"DrillGuest";
            float until=Time.realtimeSinceStartup+180; // Whole drill, in seconds.
            bool Late()=>!running || Time.realtimeSinceStartup>until;
            if(drillHost){testSeed="83";HostIceTrial(boat);}
            else JoinIceTrial();
            if(!running){EndDrill("could not start: "+status);yield break;}
            while(IceNow==null || latest.Tick==0){if(Late()){EndDrill("no ice arrived: "+status);yield break;}yield return null;}
            DrillNote("protocol",net.NetworkConfig.ProtocolVersion.ToString());
            string back=Path.Combine(root,"Guest","back"),done=Path.Combine(root,"Guest","done"); // The guest makes these files.
            if(drillHost)
            {
                File.WriteAllText(Path.Combine(drillDir,"ready"),port);
                while(latest.B.Id==0){if(Late()){EndDrill("guest never joined");yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(3); // Shader warm-up in the second window.
                ResetTrial();
                yield return new WaitForSecondsRealtime(1);
                DrillPlace(IceStrait.P(1560,780),340); // Open water, wind on the starboard bow.
                yield return new WaitForSecondsRealtime(12);
                DrillNote("grown",sim.Ice.Deposited.ToString());
                yield return DrillPicture("Open water");
                DrillPlace(Harbor.Berth,0); // Nothing freezes on here, so both windows can settle on the same figures.
                int guest=sim.Find(latest.B.Id); // Crew slot of the guest.
                int roof=Array.FindIndex(BoatIce.Plan.Patches,p=>Math.Abs(p.S)<BoatIce.Plan.Half(p.F)); // Its ice lands on deck.
                sim.Ice.Place(roof,2*BoatIce.Plan.Bite);sim.Ice.Strike(roof);
                sim.Ice.Place(0,3*BoatIce.Plan.Bite);sim.IceChanged=true;
                sim.Crew[guest].Board(BoatIce.Rack);
                while(!sim.IceHands[guest].Has){if(Late()){EndDrill("guest took no mallet");yield break;}yield return null;}
                var rail=BoatIce.Plan.Patches[0];
                sim.Crew[guest].Board(new V((float)rail.S-1,0,(float)rail.F));
                while(latest.B.Id!=0){if(Late()){EndDrill("guest never left");yield break;}yield return null;}
                DrillNote("tool-left",sim.IceHands[guest].Has.ToString()); // A tool must not stay with an empty seat.
                DrillNote("rail-left",sim.Ice.Attached[0].ToString()); // Grams on the rail the guest cleared.
                while(!File.Exists(back)){if(Late()){EndDrill("guest never came back");yield break;}yield return null;}
                DrillNote("rail-back",sim.Ice.Attached[0].ToString());
            }
            else
            {
                int most=0; // Grams seen on the first rail patch.
                while((most=Math.Max(most,IceNow?.Attached[0]??0))<3*BoatIce.Plan.Bite || !BoatIce.AtRack(latest.Get(Me).Pos))
                {if(Late()){EndDrill("never stood at the rack");yield break;}yield return null;}
                yaw=0;pitch=20;
                local.IceOrderRpc(latest.Epoch,IceAct.TakeMallet,0,0);
                while(!HoldingIceTool || BoatIce.AtRack(latest.Get(Me).Pos)){if(Late()){EndDrill("no mallet in hand");yield break;}yield return null;}
                yaw=90;
                yield return new WaitForSecondsRealtime(.6f);
                int swings=0,first=IceNow?.Revision[0]??0; // Orders sent, and the strikes the rail had taken before them.
                while(IceNow==null || IceNow.Attached[0]>=IceField.Skin)
                {
                    if(Late() || swings>12){EndDrill("rail not cleared, said "+IceNow?.Hands[LineSeat()-1].Said);yield break;}
                    var s=IceNow;
                    int aim=s==null?-1:IceGuide.Aim(s,latest.Get(Me).Pos,yaw,pitch,eyeHeight); // The patch the prompt offers.
                    if(aim!=0){EndDrill("aimed at patch "+aim);yield break;}
                    iceView?.Strike(LineSeat()-1);local.IceOrderRpc(latest.Epoch,IceAct.Strike,aim,s.Revision[aim]);
                    if(++swings==2){yield return new WaitForSecondsRealtime(.15f);yield return DrillPicture("Striking");}
                    yield return new WaitForSecondsRealtime(.8f);
                }
                DrillNote("strikes",(IceNow.Revision[0]-first).ToString()); // Only the ones that broke ice.
                net.Shutdown();
                float gone=Time.realtimeSinceStartup+20; // Latest time the connection may take to close.
                while(running || net.ShutdownInProgress)
                {if(Time.realtimeSinceStartup>gone){EndDrill("connection did not close");yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(3);
                DrillNote("away",Region.Now.Id.ToString());
                JoinIceTrial();
                while(IceNow==null || latest.Get(Me).Id==0){if(Late()){EndDrill("could not rejoin: "+status);yield break;}yield return null;}
                yield return new WaitForSecondsRealtime(2);
                DrillNote("tool-back",HoldingIceTool.ToString());DrillNote("rail-back",IceNow.Attached[0].ToString());
                File.WriteAllText(back,"");
            }
            yield return new WaitForSecondsRealtime(2);
            yield return DrillPicture("Finished");
            DrillNote("boat",Deck.Boat.ToString());DrillNote("region",Region.Now.Id.ToString());
            DrillNote("attached",string.Join(" ",IceNow.Attached));
            DrillNote("loose",IceNow.Loose.Sum(c=>c.Grams).ToString());
            // The host stays up until the guest has written its figures.
            if(!drillHost)File.WriteAllText(done,"");
            else while(!File.Exists(done) && !Late())yield return null;
            EndDrill(File.Exists(done)?"complete":"guest did not finish");
        }
    }
}
#endif
