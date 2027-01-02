using System;
using Minnow.Longline;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Minnow
{
    // Tin Minnow's small longline kit in the main game. DeckKit owns the rules on the host.
    // This file fits the kit, carries orders and state between players, and shows prompts.
    public sealed partial class SeaTrial
    {
        bool linePractice;            // Hosting or joining the kit practice, without a company.
        DeckKit kit;                  // Host only. The live kit of the current trip, null when none is fitted.
        KitPacket lineSeen=new KitPacket(); // What this screen knows about the kit.
        LineKitView lineKitView;      // Models, ropes and sound. Built the first time the kit is seen.
        float lineReceived;           // Unscaled time in seconds when lineSeen last changed.
        int lineEpoch;                // Number of line sets started this session. Always rises.
        int lineSequence;             // Last order number this player sent.
        int sentEpoch,sentRevision;   // Set number and revision in the last reliable packet.
        bool lineChanged;             // An order was accepted since the last packet.
        float nextLineWork;           // Unscaled time in seconds when a held button may act again.
        float cutUntil;               // Unscaled time in seconds until which the cut keys stay armed.

        // The kit fitted to Tin Minnow's port rail, as this player knows it.
        RailKit Rigged=>Deck.Big?RailKit.Drum:netPractice?RailKit.Net:linePractice?RailKit.Longline:squidPractice?RailKit.Squid:tunaPractice?RailKit.Tuna:gillPractice?RailKit.Gill:Fitting(board,board?.Rail??RailKit.None);
        // choice: the captain's pick, used only when the company owns more than one kit. No kit fits a bigger boat.
        static RailKit Fitting(Company b,RailKit choice)=>b?.Trade!=null && b.Stage==TripStage.Sailing ? b.Trade.Fit(choice) : RailKit.None;
        Set Rope=>Rigged==RailKit.Longline && lineSeen.Sea==latest.Epoch ? lineSeen.Line : null;
        bool LineStale=>!net.IsServer && Time.unscaledTime-lineReceived>.45f;
        const string LinePref="minnow.linesets"; // How many sets this player has seen through, kept on their computer. After three the lessons stay away.
        Stage lineStage=Stage.Closed; // Stage of the line when it was last drawn.
        PullWarning linePull;         // Keeps the warning of a heavy pull steady. It sees every new state of the line, also while the chart hides the warning.
        int lineCounted=-1;           // The last set that was counted.
        public KitPacket LatestLine=>lineSeen;

        public void HostLineTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,lineRig:true);
        }
        void RemoveLine()
        {
            lineKitView?.Dispose();lineKitView=null;
            linePractice=false;kit=null;lineSeen=new KitPacket();
            lineEpoch=lineSequence=sentEpoch=sentRevision=0;lineChanged=false;
            linePull=default;lineStage=Stage.Closed;lineCounted=-1; // Set numbers start again with the next game.
            sim.FitLine(false);
        }
        // catching: a net practice with fish, rather than the plain winch practice.
        // boat: the boat to practise with. Drum means that she is a bigger one with her own gear.
        void ConfigureRig(RailKit rig,bool catching,Boat boat=Boat.TinMinnow)
        {
            RemoveNet();RemoveLine();RemoveSquid();RemoveTuna();RemoveGill();RemoveHeron();RemoveIce();
            practiceBoat=boat;
            FitBoat(BoatFor(company?.Book,company==null?RailKit.None:NextRail));
            sim.Reset(); // Clears a port test weight left by an earlier session, which would block the kit.
            net.NetworkConfig.ProtocolVersion=rig switch{
                RailKit.Net=>catching?NetFishingProtocol:NetPracticeProtocol,RailKit.Longline=>LinePracticeProtocol,RailKit.Squid=>SquidPracticeProtocol,RailKit.Tuna=>TunaPracticeProtocol,RailKit.Gill=>GillPracticeProtocol,
                RailKit.Drum=>boat==Boat.Northbound?NorthboundPracticeProtocol:HeronPracticeProtocol,_=>testRequest?TestProtocol:Protocol};
            StartIce();
            if(polePractice=asked==TutorialKind.Poles)Region.Use(RegionId.NoioBay);
            netPractice=rig==RailKit.Net;linePractice=rig==RailKit.Longline;squidPractice=rig==RailKit.Squid;tunaPractice=rig==RailKit.Tuna;gillPractice=rig==RailKit.Gill;
            sim.FitNet(netPractice,catching);sim.FitLine(linePractice);sim.FitSquid(squidPractice);sim.FitTuna(tunaPractice);sim.FitGill(gillPractice);
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        // seal: also close part-full boxes, for a sale or the end of the day.
        void StowLine(bool seal)
        {
            if(kit==null || sim.Grounds==null || !kit.For(sim.Grounds))return;
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company?.Book.Trade!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            int before=kit.Boxes;
            kit.Stow(commit,seal);
            lineChanged|=before!=kit.Boxes;
        }
        // Host, straight after the crew tick on the same hull pose.
        void StepLine(Frame pose)
        {
            if(sim.Fitted!=RailKit.Longline || sim.Grounds==null){kit=null;return;}
            // A new trip has new fish, so it also gets a freshly racked line.
            if(kit==null || !kit.For(sim.Grounds))
                kit=new DeckKit(sim,(kit==null?lineEpoch:Math.Max(lineEpoch,kit.Gear.Epoch))+1,sim.Fishing.TripSeed!=0?sim.Fishing.TripSeed:practiceSeed);
            lineEpoch=kit.Gear.Epoch;
            kit.Step(pose,ocean);
        }
        // Host, after the hull forces. Hangs the kit, the fish and the rope's pull on the hull.
        void LoadLine(Frame pose)
        {
            if(kit==null)return;
            vessel.body.AddForceAtPosition(kit.Gear.Reaction.U(),pose.World(LineRig.Guide).U());
            // Vessel already weighs boxes that are in the company's books.
            kit.Loads((at,kg)=>vessel.body.AddForceAtPosition(Physics.gravity*kg,pose.World(at).U()),company!=null);
        }
        public void HandleLine(ulong id,int seenEpoch,int set,int revision,int lease,int seq,Act act,int slot)
        {
            if(kit==null || !net.IsServer || !Sailing || returnClock.Active || seenEpoch!=epoch || !kit.For(sim.Grounds))return;
            lineChanged|=kit.Request(id,set,revision,lease,seq,act,slot);
        }
        void ShareLine()
        {
            if(kit==null){if(lineSeen.Line!=null)lineSeen=new KitPacket();return;}
            lineSeen.Follow(kit,epoch);lineReceived=Time.unscaledTime;linePull.See(lineSeen.Line);
            if(net.ConnectedClientsIds.Count<2)return;
            // Changes go reliably at once. In between, ten full copies a second may be lost safely.
            if(lineChanged || sentEpoch!=kit.Gear.Epoch || sentRevision!=kit.Gear.Revision)
            {
                lineChanged=false;sentEpoch=kit.Gear.Epoch;sentRevision=kit.Gear.Revision;
                local.LineChangeRpc(KitPacket.Write(kit,epoch));
            }
            else if(tick%5==2)local.LineMotionRpc(KitPacket.Write(kit,epoch));
        }
        public void ReadLine(byte[] data)
        {
            if(net.IsServer || data==null || data.Length>1200 || !lineSeen.Read(data))return;
            lineReceived=Time.unscaledTime;linePull.See(lineSeen.Line);
        }

        int LineSeat(){for(int i=0;i<6;i++)if(latest.At(i).Id==Me)return i+1;return 0;}
        bool LineHandsFree(Sailor s)=>CrewRules.Available(s,latest.Box.Owner,latest.Line.User) &&
            !latest.Fishing.Busy(s.Id) && s.Patch==0 && activeGesture==0 && !s.Holding;
        void SendLine(Set s,int seat,Act act,int slot=0)
        {
            var hand=s.Crew[seat];
            lineSequence=Math.Max(lineSequence,hand.Seq)+1;
            local.LineOrderRpc(latest.Epoch,s.Epoch,s.Revision,hand.Lease,lineSequence,act,slot);
        }
        // True when the kit used this frame's keys. The camera and walking still work.
        bool LineInput(Sailor self,Keyboard k,Mouse mouse)
        {
            var s=Rope;int seat=LineSeat();
            if(s==null || seat==0 || !Application.isFocused || self.Mode!=Mode.Deck || mouse==null)return false;
            if(net.IsHost && company==null && kit!=null && k.deleteKey.wasPressedThisFrame)
            {
                kit.SwitchedOff=!kit.SwitchedOff;lineChanged=true;
                return true;
            }
            bool atRail=Set.InReach(self.Pos,LineRig.Control);
            // The stop works with full hands, as any crew member may need it.
            if(atRail && k.xKey.wasPressedThisFrame && !k.shiftKey.isPressed && !s.Estop && !latest.Fishing.Busy(Me))
            {
                SendLine(s,seat,Act.Emergency);return true;
            }
            if(!LineHandsFree(self))return false;
            // A person in trouble always comes before the gear.
            if(k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            bool carrying=s.Carry(seat)!=null;
            var spot=KitGuide.Find(self,s,seat,latest.Cargo,out int slot);
            if(spot==KitSpot.None && !carrying)return false;
            if(k.gKey.wasPressedThisFrame && (carrying || s.Handler==seat || s.Crew[seat].Portion || s.Crew[seat].Target!=0))
            {
                SendLine(s,seat,Act.Drop);return true;
            }
            var next=KitGuide.Next(s,seat,spot,slot,latest.Ice!=0,lineSeen.Full);
            bool motor=next==Act.Run || next==Act.Slow || next==Act.Ease || next==Act.Brake; // Moves by mouse, not by E.
            if(spot==KitSpot.Chest)
            {
                if(k.eKey.wasPressedThisFrame)
                {
                    if(latest.Ice==0)local.UseRpc(ActionKey.OpenIce);
                    else if(next!=Act.None && next!=Act.Drop)SendLine(s,seat,next);
                    return true;
                }
                if(k.gKey.wasPressedThisFrame && next==Act.Drop){SendLine(s,seat,Act.Drop);return true;}
                if(k.rKey.wasPressedThisFrame && (next==Act.Ice || next==Act.Drop)){SendLine(s,seat,Act.Portion);return true;}
                return carrying;
            }
            if(spot==KitSpot.Tub)
            {
                // Holding the button works through the baiting steps at a steady pace.
                if(mouse.leftButton.isPressed && next!=Act.None && Time.unscaledTime>=nextLineWork)
                {
                    nextLineWork=Time.unscaledTime+.22f;SendLine(s,seat,next,slot);
                }
                return mouse.leftButton.isPressed;
            }
            if(k.eKey.wasPressedThisFrame && next!=Act.None && !motor){SendLine(s,seat,next);return true;}
            // Between steps E waits for the line. Otherwise it would shift the ballast stored beside the hauler.
            if(k.eKey.wasPressedThisFrame && spot==KitSpot.Hauler && s.Stage>Stage.Rack && s.Stage<Stage.Done && s.Stage!=Stage.Soak)return true;
            if(spot!=KitSpot.Hauler || carrying)return carrying && k.rKey.wasPressedThisFrame;
            if(s.Handler==seat)
            {
                if(mouse.leftButton.wasReleasedThisFrame && next!=Act.None)SendLine(s,seat,next);
                return true;
            }
            if(mouse.rightButton.wasPressedThisFrame){SendLine(s,seat,Act.Brake);return true;}
            if(mouse.leftButton.wasPressedThisFrame && (next==Act.Run || next==Act.Slow || s.Driver==seat))
            {
                SendLine(s,seat,k.shiftKey.isPressed?Act.Slow:Act.Run);return true;
            }
            if(k.rKey.wasPressedThisFrame && s.Stage==Stage.Haul){SendLine(s,seat,Act.Ease);return true;}
            if(k.xKey.wasPressedThisFrame && k.shiftKey.isPressed && !s.Estop && s.Drive==Drive.Brake && s.Stage!=Stage.Done)
            {
                cutUntil=Time.unscaledTime+3;SendLine(s,seat,Act.Inspect);return true;
            }
            if(k.zKey.wasPressedThisFrame && Time.unscaledTime<cutUntil)
            {
                cutUntil=0;
                SendLine(s,seat,k.leftCtrlKey.isPressed?Act.Abandon:k.shiftKey.isPressed?Act.CutMain:Act.CutLeader);
                return true;
            }
            return s.Driver==seat;
        }
        string LineHint(Sailor self,string fallback)
        {
            var s=Rope;int seat=LineSeat();
            if(s==null || seat==0 || self.Mode!=Mode.Deck || !LineHandsFree(self))return fallback;
            var spot=KitGuide.Find(self,s,seat,latest.Cargo,out int slot);
            if(spot==KitSpot.None)return s.Carry(seat)!=null?"Carry fish to the ice chest     G  Put down":fallback;
            if(spot==KitSpot.Hauler && Time.unscaledTime<cutUntil)
                return s.Snagged?"Z  Cut hook free     Shift + Z  Cut whole line":
                    KitGuide.OnDeck(s)?"Ice the fish on deck first":"Ctrl + Z  Abandon the whole line";
            string hint=KitGuide.Hint(s,seat,spot,slot,latest.Ice!=0,lineSeen.Full,lineSeen.Powered,lineSeen.Overboard);
            return string.IsNullOrEmpty(hint)?fallback:hint;
        }
        // The next step with the line, and the way to the nearest grounds before it is set. summary: Tab is held, which shows the counts instead.
        void LineHud(float w,bool summary)
        {
            var s=Rope;
            if(s==null || chartOpen || wheel || latest.Fishing.Busy(Me))return;
            bool stale=LineStale;
            const float width=316; // Same column width as the voice and caption tiles.
            float x=w-width-18,y=ColumnTop;
            void Row(string text,Color tint,DeckIcon icon=DeckIcon.None){Tile(x,y,width,32,text,tint,icon,16);y+=37;}
            if(KitGuide.Finished(lineStage,s.Stage) && lineCounted!=s.Epoch) // A set finished while this player was aboard.
            {
                lineCounted=s.Epoch;PlayerPrefs.SetInt(LinePref,PlayerPrefs.GetInt(LinePref,0)+1);
            }
            lineStage=s.Stage;
            bool heavy=linePull.On; // The line pulls too hard.
            if(summary)
            {
                Row($"{s.Returned}/{s.Hooks.Length} hooks back    {s.Load*.001f:F1} kN",heavy?honey:seaGlass);
                if(lineSeen.Cod+lineSeen.Halibut>0)Row($"Iced  {Prices.Count(MarketFish.Cod,lineSeen.Cod)} cod  {lineSeen.Halibut} halibut    {lineSeen.Boxes} boxed",seaGlass,DeckIcon.Ice);
                return;
            }
            bool alarm=stale; // Something is wrong.
            string step=stale?"No signal from the hauler":lineSeen.Overboard?null: // The danger line already names the swimmer.
                KitGuide.Step(s,latest.Pilot==Me,lineSeen.Powered,lineSeen.Full,heavy,!Teaching && (!guideOn || PlayerPrefs.GetInt(LinePref,0)>=TripLessons.Enough),out alarm);
            if(step!=null && (alarm || !TipHidden))Row(step,alarm?honey:seaGlass,alarm?DeckIcon.Alert:DeckIcon.Fish);
            if(s.Stage==Stage.Rack || s.Stage==Stage.Setting && s.Released==0)
            {
                // Cod and halibut lie deeper than the boat's sounder reads, so the kit names the charted grounds.
                Ground(StockKind.Cod);
                if(DeckKit.Protected!=Species.Halibut)Ground(StockKind.Halibut);
            }
            void Ground(StockKind kind)
            {
                var at=latest.Hull.Origin;int best=-1; // Index of the nearest charted ground for this fish.
                for(int i=0;i<BottomGround.All.Length;i++)
                    if(BottomGround.All[i].Species==kind && (best<0 ||
                        Inlet.Range(at,BottomGround.All[i].Point)<Inlet.Range(at,BottomGround.All[best].Point)))best=i;
                if(best<0)return; // None in this region.
                var g=BottomGround.All[best];float range=Inlet.Range(at,g.Point);
                Row(range<=BottomGround.Width?$"{kind}   You are on {g.Name}":
                    $"{kind}   {g.Name}   {range:F0} m   {Soundings.Bearing(g.Point-at):000}°",seaGlass);
            }
            // Floating markers, so the helm can find the line again.
            if(s.Stage!=Stage.Soak && s.Stage!=Stage.Setting)return;
            void Mark(System.Numerics.Vector3 p,string name)=>
                PinWorld(p.U()+Vector3.up*1.6f,$"{name} marker   {KitGuide.Gap(s,p):F0} m",seaGlass);
            if(s.Phase>=EndPhase.FloatA && !(s.Cut && !s.FromB))Mark(s.A,"First");
            if(s.Phase==EndPhase.Complete && !(s.Cut && s.FromB))Mark(s.B,"Second");
        }
        // Lays this player's hands on the marker or the fish of the longline that they carry. False when they carry none. eye: the camera, in world metres.
        bool KitHands(Vector3 eye)
        {
            if(lineKitView==null || !lineKitView.Held)return false;
            var body=Quaternion.LookRotation(Vector3.Cross(eyes.transform.right,view.hull.up),view.hull.up); // The arms face the way the player looks, level with the deck.
            armRenderer.transform.SetPositionAndRotation(eye,body);
            System.Numerics.Vector3 Own(Vector3 world)=>(Quaternion.Inverse(body)*world).N(); // A world direction in the frame of the arms.
            oilskins.Begin();
            for(int h=0;h<2;h++)                                // Left, right.
            {
                int side=h==0?-1:1;
                var hand=SeaMotion.Palm.Round(side,Own(lineKitView.Grips[h]-eye),Own(lineKitView.Fingers[h]),Own(lineKitView.Thumbs[h]));
                if(lineKitView.Flat)hand=new SeaMotion.Palm(hand.Wrist,hand.Forward,hand.Up,.3f); // Open under a fish. .3: how far the fingers curl.
                var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                oilskins.Arm(side,shoulder,elbow,hand);
            }
            oilskins.FinishPair();ShowOwnArms();
            return true;
        }
        void ShowLine()
        {
            if(PortKit==RailKit.Longline){ShowPortLine();return;}
            var s=Rope;
            if(s==null || latest.DayClock<0 || latest.RecoveryClock.Active){lineKitView?.Hide();return;}
            if(lineKitView==null)lineKitView=new LineKitView(view);
            lineKitView.Show(lineSeen,display,Me,eyes.transform,Level(Bus.Gear));
            if(s.Driver==0)return;
            var hand=display.At(s.Driver-1); // Whoever is running the hauler.
            if(hand.Id==0 || hand.Mode!=Mode.Deck)return;
            if(hand.Id!=Me)view.ReachRod(s.Driver-1,lineKitView.RailGrip,lineKitView.LeverGrip);
            else if(!display.Fishing.Busy(Me))
                view.fish.HoldLever(eyes.transform,view.hull,lineKitView.RailGrip,lineKitView.LeverGrip);
        }
#if MINNOW_COMMERCIAL && (UNITY_EDITOR || DEVELOPMENT_BUILD)
        // Test builds only. Saves playing three full days before the shop opens.
        void HostTestCompany()
        {
            if(!PreparePort(false,false))return; // Sets the profile that belongs to this callsign.
            string path=System.IO.Path.Combine(Application.persistentDataPath,"Payday-Commercial","company-"+slotName+".bin");
            if(!System.Text.RegularExpressions.Regex.IsMatch(slotName,"^[a-zA-Z0-9_-]{1,16}$"))
            {status="Use letters, digits, - or _ for the save slot.";return;}
            try
            {
                System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path));
                Payday.CreateTestCompany(path,profile,skipper);
            }
            catch(Exception e){status=e.Message;return;}
            Connect(true,true);
        }
#endif
    }
}
