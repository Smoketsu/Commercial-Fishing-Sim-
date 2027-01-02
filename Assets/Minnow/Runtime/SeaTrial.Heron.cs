using System;
using System.Linq;
using Minnow.Heron;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // The Blue Heron as the working boat of the main game. HeronShip owns the rules on the host.
    // The Northbound's side is in SeaTrial.Northbound.cs. This file changes boats, carries orders and state between players, and shows prompts.
    public sealed partial class SeaTrial
    {
        Boat practiceBoat;                // Bigger boat hosted or joined for practice, without a company. Otherwise Tin Minnow.
        ShipPacket shipSeen=new ShipPacket(); // What this screen knows about the working deck.
        int shipClick;                    // Number of the last press this player sent. Always rises.
        int shipSent;                     // Plant revision in the last reliable packet.
        float shipReceived;               // Unscaled time in seconds when shipSeen last changed.
        bool handwheel;                     // E is held at the jammed chute's handwheel.
        float priorLevel;                 // Own feet height last frame, metres: above the deck in Mode.Deck, above the sea in the air or in port.
        Mode priorMode;                   // Own mode last frame. priorLevel only compares with the height now while the mode is the same.
        bool priorChute;                  // They were falling down the Northbound's crab chute in the last frame.
        float blinkEnd;                   // Unscaled time in seconds when the ladder blink is over.
        int heardRevision=-1;             // Working deck revision already heard, on either big boat. -1: nothing yet, so the first frame is silent.
        int heardLost;                    // Spilled crate count already heard.
        int heardFalling;                 // Fish dropping through the hatch in the last frame.
        bool heardOpen;                   // The cod end was open in the last frame.
        bool heardFast,heardBroke;        // A boulder held the dredge, and its weak link had parted, in the last frame.
        int heardOver;                    // Pieces of rubble going over the side in the last frame.
        int heardKeep,heardRock;          // Most scallops and most rubble in the dredge so far on this tow.
        int heardPile;                    // Pieces loose on deck in the last frame.
        bool heardDredge;                 // The dredge lay on deck in the last frame.
        int gained;float gainEnd;         // Scallops that came into the dredge just now, and until when the screen shows them, seconds.
        int heardShells;                  // Work left on the shucking table in the last frame: 3 for a shut shell, 2 for a cut one, 1 for an open one.
        int heardStrays;                  // Crabs and fish on the sorting table in the last frame.
        int heardThrows,heardLanded,heardShaken,heardBites; // Scoops of bait thrown, fish swung aboard, fish that got off and hooks with a fish on, for all poles together.
        int heardMesh,heardStitches,heardClosed,heardDrags; // Which net lay over the tub in the last frame, its knots and tears that were done, and how often the net had taken somebody along.
        int heardJunk,heardKeepers,heardGutted,heardIce; // Rubbish and fish on the sorting table, gutted fish, and parts of the box with ice on them in the last frame.
        bool heardIcing;                  // A box needed ice in the last frame.
        bool heardNip;                    // This player's hand was pinched in the last frame.
        AudioSource netWinch;             // Winch loop of the big boats.
        readonly HeronWatch idlePlant=new HeronWatch{Fitted=true,Trawl=new HeronTrawl()}; // An empty working deck to draw until a trip starts.

        // Her model was generated with this scene. Without it nobody can buy her or sail her.
        bool HasNorthbound=>view && view.northbound;
        // Shown when a company owns her and this game has no model of her. Without it the host and a guest would walk on different decks.
        const string NoNorthbound="This company owns the Northbound, and this game was built without her model. See Docs/Northbound-Working-Boat.md.";
        // Shown to a guest in Ice Strait whose game has no model of her.
        const string HostNorthbound="The host sails the Northbound, and this game was built without her model.";
        bool Lacks(Company b)=>!HasNorthbound && b?.Trade!=null && b.Trade.Owns(Installation.Northbound);
        // The company can choose between the two bigger boats.
        bool TwoBoats(Company b)=>HasNorthbound && b?.Trade!=null && b.Trade.Owns(Installation.Heron) && b.Trade.Owns(Installation.Northbound);
        // The boat that sails next. choice: the captain's pick or the game's, see NextRail.
        Boat BoatFor(Company b,RailKit choice)=>practiceBoat!=Boat.TinMinnow?practiceBoat:b?.Trade==null?Boat.TinMinnow:
            HasNorthbound && b.Trade.Owns(Installation.Northbound) && !(TwoBoats(b) && choice==RailKit.Drum)?Boat.Northbound:
            b.Trade.Owns(Installation.Heron)?Boat.BlueHeron:Boat.TinMinnow;
        // The working deck now, or null aboard another boat and before the first packet of this trial.
        HeronWatch Plant=>Deck.Boat==Boat.BlueHeron && shipSeen.Epoch==latest.Epoch ? shipSeen.Plant:null;

        // This player stands at the tub with a torn net over it, and the mouse mends it.
        bool Mending=>Plant is HeronWatch w && LineSeat()>0 && w.Trawl.Mend.Busy && NetBench.At(w,LineSeat()-1);
        // The bench with a game that this player stands at, as in HeronDeck.Bench, or -1.
        int Playing()
        {
            if(!(Plant is HeronWatch w) || LineSeat()<=0)return -1;
            var h=w.Crew[LineSeat()-1];int bench=HeronDeck.Bench(h.Pos);
            return bench>=0 && w.Trawl.Playing(bench) && ShrimpTable.At(h,bench)?bench:-1;
        }
        // This player works at one of the three benches, at a torn net, or at the Northbound's bait bench. The usual place of the keys would hide what lies nearest to them.
        bool AtTable=>Crab!=null?Crab.Bench.Busy && LineSeat()>0 && BaitBench.At(CrabFeet(latest.Get(Me))):Mending || Playing()>=0;

        // The host works out a hand on a sorting table from an average eye height and in deck directions. These are the degrees
        // to add to the camera's yaw and pitch for a short or tall player and for a boat that leans more than the camera, so the hand is where the crosshair is.
        // The harpoon for a tuna is thrown the same way, with the fish in place of the table.
        // Worked out everywhere aboard, so it is right in the very tick they step up to the table. The host only uses it there.
        // Deck.Eye(view.heightTrial): the player's standing eye height, metres. Not the moving camera's, so crouching doesn't move the hand.
        // hull: the boat as shown. aim: the camera's way in deck directions.
        (float Yaw,float Pitch) TableAim()
        {
            var tuna=TunaNow;bool throws=tuna!=null && tuna.Harpooner!=0 && tuna.Harpooner==LineSeat(); // They hold the harpoon.
            if(Plant==null && Crab==null && !throws || display.Tick==0)return default; // Neither a sorting table nor a harpoon, or nothing shown yet.
            var hull=display.Hull;
            var aim=SortTable.Turn(yaw,pitch,(Quaternion.Inverse(hull.Rotation.U())*Tilt(latest.Get(Me),hull)).N());
            return (Mathf.DeltaAngle(yaw,aim.Yaw),Mathf.Clamp(SortTable.Level(aim.Pitch,Deck.Eye(view.heightTrial),throws?tuna.At.Y:Crab!=null?BaitBench.At(CrabFeet(latest.Get(Me)))?BaitBench.Top:CrabTable.Top:NetBench.Beside(latest.Get(Me).Pos+V.UnitZ*HeronHull.Mid)?NetBench.Hands:Plant?.Trawl.Height(HeronDeck.Bench(latest.Get(Me).Pos+V.UnitZ*HeronHull.Mid))??ShrimpTable.Top),-89.9f,89.9f)-pitch); // The host refuses more than 90.
        }
        public void HostHeronTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,boat:Boat.BlueHeron);
        }
        public void HostNorthboundTrial()
        {
            if(!HasNorthbound){status="Generate the Northbound's model first";return;}
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,boat:Boat.Northbound);
        }
        void RemoveHeron()
        {
            practiceBoat=Boat.TinMinnow;shipSeen=new ShipPacket();handwheel=false;
            if(netWinch)netWinch.Stop();
            FitBoat(Boat.TinMinnow);
        }
        // Changes the boat for the rules, physics, model and sound. Does nothing when she already sails.
        void FitBoat(Boat boat)
        {
            if(Deck.Boat==boat)return;
            Deck.Use(boat);DropTuneView();DropLookoutView();
            junkView?.Dispose();junkView=null; // The finds stand on the new roof.
            shipSeen=new ShipPacket();ForgetCrab();smoothing=V.Zero;bottomKnown=false;
            if(!vessel || !view)return; // The scene is closing.
            vessel.Fit(ocean);
            var at=vessel.body.position;at.y=vessel.FloatHeight;vessel.body.position=at;
            if(AtQuay)Remoor(); // Bought or loaded in port.
            view.Fit(ocean);
            if(service!=null)PlaceStrainer();
            engine.transform.localPosition=Deck.Pick((Deck.Hatch-V.UnitY*.4f).U(),new Vector3(0,HeronHull.Low+.7f,-4.8f),new Vector3(0,NorthboundHull.Low+.9f,-11.5f));
            pump.transform.localPosition=choked.transform.localPosition=Deck.Hatch.U();
            exhaust.transform.localPosition=Deck.Pick(new Vector3(.2f,.09f,-5.15f),new Vector3(.2f,.2f,-9),new Vector3(.4f,6.5f,-15));
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        void StowShip()
        {
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            sim.Ship?.Stow(commit);sim.Crab?.Stow(commit);
        }
        // seenEpoch: trial the player sees. click, job, alt: see Watch.ShipRequest, and Watch.CrabRequest for the Northbound.
        public void HandleShip(ulong id,int seenEpoch,int click,byte job,bool alt)
        {
            if(!net.IsServer || !Sailing || seenEpoch!=epoch)return;
            if(sim.Crab!=null)sim.CrabRequest(id,click,(CrabJob)job,vessel.Pose);
            else sim.ShipRequest(id,click,(Chore)job,alt,vessel.Pose);
        }
        void ShareShip()
        {
            if(sim.Crab!=null){ShareCrab();return;}
            if(sim.Ship==null)return;
            shipSeen.Follow(sim.Ship,epoch);shipReceived=Time.unscaledTime;
            if(net.ConnectedClientsIds.Count<2)return;
            bool change=shipSent!=sim.Ship.Plant.Revision;
            if(!change && tick%4!=1)return;
            byte[] data=ShipPacket.Write(sim.Ship,epoch);
            // Presses, fish and crates go reliably at once. Between those a lost packet does no harm.
            if(change || data.Length>ShipPacket.Datagram){shipSent=sim.Ship.Plant.Revision;local.ShipChangeRpc(data);}
            else local.ShipMotionRpc(data);
        }
        public void ReadShip(byte[] data)
        {
            if(net.IsServer)return;
            if(Deck.Boat==Boat.Northbound?ReadCrab(data):shipSeen.Read(data))shipReceived=Time.unscaledTime;
        }
        // Guest, once per tick. Runs gates, winch time and sliding crates on until the next packet replaces them.
        void PredictShip()
        {
            if(Plant==null || Time.unscaledTime-shipReceived>=.5f)return;
            Plant.WinchPace=board?.Trade?.Refit.Haul??1; // Every packet brings a new plant, which does not know the company's winch.
            shipSeen.Predict();
        }

        // Crew slot of this player in the plant, or -1 while the hands are needed elsewhere.
        // self: this player now. The plant's copy moves to the same place, so reach tests follow the predicted feet.
        int ShipSeat(Sailor self)
        {
            int seat=LineSeat()-1;
            if(Plant==null || seat<0 || self.Mode!=Mode.Deck || self.Partner!=0 || activeGesture!=0 ||
                latest.Box.Owner==Me || latest.Line.User==Me)return -1;
            var h=Plant.Crew[seat];
            h.Active=true;h.Pos=(net.IsServer?self.Pos:predicted.Pos)+V.UnitZ*HeronHull.Mid;
            return seat;
        }
        // What a press would do for crew slot seat. Someone holding a patch can only change decks or reset the power.
        Chore ShipJob(Sailor self,int seat,bool alt)
        {
            var job=Plant.Context(seat,alt);
            return self.Patch==0 || job==Chore.Ladder || job==Chore.Escape || job==Chore.Power?job:Chore.None;
        }
        // True when the working deck used this frame's keys. Walking and the camera still work.
        bool ShipInput(Sailor self,Keyboard k)
        {
            handwheel=false;
            if(Deck.Boat==Boat.Northbound)return CrabInput(self,k);
            int seat=ShipSeat(self);
            if(seat<0 || !Application.isFocused)return false;
            bool crate=self.Hands>=HandPose.Crate; // Or a pusher.
            if(crate && k.gKey.wasPressedThisFrame){local.UseRpc(ActionKey.Drop);return true;}
            // A person in trouble always comes before the gear.
            if(!crate && k.eKey.isPressed)
            {
                var person=Focus(self);
                if(CrewRules.Rescue(person)){StartGrip(self,person);return true;}
            }
            bool alt=k.rKey.wasPressedThisFrame;
            var job=ShipJob(self,seat,alt);
            handwheel=job==Chore.Wind && k.eKey.isPressed;
            if((alt || k.eKey.wasPressedThisFrame) && job!=Chore.None && job!=Chore.Wind)
                local.ShipOrderRpc(latest.Epoch,++shipClick,(byte)job,alt);
            return crate || self.Patch==0 && (Mending || Playing()>=0 && !k.eKey.isPressed && !k.gKey.isPressed) || job!=Chore.None && (alt || k.eKey.isPressed); // At such work the mouse must not also start a throw or a shove. At a bench E still takes the tote or the life ring.
        }
        string ShipHint(Sailor self,string fallback)
        {
            if(Deck.Boat==Boat.Northbound)return CrabHint(self,fallback);
            int seat=ShipSeat(self);
            if(seat>=0 && self.Patch!=0 && ShipJob(self,seat,false)==Chore.None) // A crate beside the ladder has E, but a patch leaves no hand for it.
                return ShipJob(self,seat,true)==Chore.None?fallback:"R  Go up";
            if(seat<0 || ShipGuide.Hint(shipSeen,seat) is not string ship)return fallback; // ship: what the working deck offers here.
            // The life ring's post stands in reach of the winch and of loose fish. Hauling the line in takes the mouse and those take keys, so both are shown.
            return self.Hands<HandPose.Crate && fallback.StartsWith(Watch.Hauling)?Watch.Hauling+"     "+ship:ship;
        }
        void ShipHud(float w,float h)
        {
            // The view cuts to the other deck on an inside ladder. A short blink hides the cut.
            if(blinkEnd>Time.unscaledTime)Solid(0,0,w,h,new Color(0,0,0,Mathf.Clamp01((blinkEnd-Time.unscaledTime)*4)));
            if(chartOpen || wheel)return;
            if(Deck.Boat==Boat.Northbound){CrabHud(w);return;}
            if(Plant==null)return;
            bool stale=!net.IsServer && Time.unscaledTime-shipReceived>.45f;
            shipColumn=w-ShipWidth-18;
            float y=ColumnTop;
            void Row(string text,bool alarm)=>ShipRow(ref y,text,alarm);
            string gear=stale?"Link lost":ShipGuide.Net(shipSeen);
            Row((Plant.Trawl.Dredging?"DREDGE   ":"NET   ")+gear,stale || Plant.Trawl.Fast || Plant.Trawl.Broke || shipSeen.Escaped || Plant.NetTime>0 && (!Plant.Power || Mathf.Abs(Plant.Knots)>=3.5f));
            var trawl=Plant.Trawl;
            if(ShipGuide.Catch(shipSeen,Time.time<gainEnd?gained:0) is string kept)Row(kept,false);
            if(Plant.NetPhase!=1 && Plant.NetPhase!=3 && !shipSeen.Full && !trawl.Landed)
                Row(shipSeen.InRing>0 && !trawl.On?$"{Prices.Say(shipSeen.Ringed)} fish beside the port rail":shipSeen.SchoolRange>0?
                    (trawl.Shrimping?"Shrimp":trawl.Dredging?"Scallops":Plant.Poles!=null?"Bait fish":"School")+$"   {shipSeen.SchoolRange} m   {shipSeen.SchoolBearing:000}°":trawl.Shrimping?"No shrimp here":trawl.Dredging?"No scallops left":"No school in net range",false);
            if(Plant.Poles is PoleRig poles)
            {
                Row("POLES   "+poles.Line(Plant),poles.Dry>250 && !Plant.Power);
                var here=latest.Hull.Origin;var spot=NoioFish.Bay.OrderBy(g=>Inlet.Range(here,g.Point)).First(); // Closest place with bait.
                if(poles.Bait<=4 && poles.School==0 && shipSeen.SchoolRange==0)
                    Row($"Bait   {spot.Name}   {Inlet.Range(here,spot.Point):F0} m   {Soundings.Bearing(spot.Point-here):000}°",false);
            }
            if(ShipGuide.Pile(trawl) is string pile)Row(pile,false);
            if(Plant.Raw+Plant.Sorted+Plant.Cut>0)
                Row($"{(trawl.Shuck.Busy?"Shuck":"Sort")} {Plant.Raw}    Gut {Plant.Sorted}    Ice {Plant.Cut}",false);
            Row($"Hold {shipSeen.Booked}    Chute {ShipGuide.Chute(Plant)}",Plant.Fault!=0 || Plant.Damage);
            int open=shipSeen.Aboard-shipSeen.Booked; // Crates the buyer would not count.
            if(open>0 && board!=null && board.Tied)Row($"{open} not latched   Will not sell",true);
            if(!Plant.Power)Row(shipSeen.Tripped?"Breaker tripped   Engine room":"Deck power off   Engine room",true);
            int loose=0; // Crates sliding about on the hold floor.
            foreach(var b in Plant.Loose)if(b.On)loose++;
            if(loose>0)Row(loose+(loose==1?" loose crate below":" loose crates below"),true);
            ScallopPins();
        }
        // Names over the flags of the nearest beds while the dredge can use them. The very nearest also points the way when it is out of view.
        void ScallopPins()
        {
            var t=Plant.Trawl;
            if(!t.Dredging || t.Landed || t.Stuffed || shipSeen.Full || Plant.NetPhase is 1 or 3)return;
            var boat=display.Hull.Origin;
            var near=ScallopGround.All.Where((g,k)=>(t.Beds>>k&1)!=0).OrderBy(g=>Inlet.Range(boat,g.Point)).Take(ScallopGround.Patches).ToArray(); // Beds worth a tow, nearest first.
            for(int i=0;i<near.Length;i++)
            {
                var at=near[i].Point.U()+Vector3.up*5; // Above the flags.
                if(i==0 || InView(at))PinWorld(at,$"Scallops · {Inlet.Range(boat,near[i].Point):F0} m",honey);
            }
        }
        const float ShipWidth=316; // Same column as the line kit and voice tiles.
        float ColumnTop=>(IceNow!=null?170:96)+TutorialRoom; // Top of the first readout of the deck, net or longline. The two ice tiles and a tutorial's step come before it.
        float shipColumn;          // Left edge of that column on this screen.
        // One readout of the working deck. y: its top, moved on for the next one.
        void ShipRow(ref float y,string text,bool alarm)
        {
            Tile(shipColumn,y,ShipWidth,32,text,alarm?honey:seaGlass,DeckIcon.None,16);y+=37;
        }
        void ShowShip(Sailor self)
        {
            view.ShowDents(Blows);
            bool port=latest.DayClock<0,show=port && Quayside.OnShow(board); // In port, and the Heron is on display.
            var fall=display.Hull.Local(self.Pos);               // Own feet on her deck, while in the air.
            bool chute=Deck.Boat==Boat.Northbound && self.Mode==Mode.Air && NorthboundHull.Chute(fall);
            bool below=!exterior && (chute && fall.Y<-.7f || (port?self.Mode==Mode.Ashore && Quayside.Below(self.Pos,display.Hull,show):self.Local && (Deck.InHold(self.Pos) ||
                Deck.Boat==Boat.Northbound && NorthboundHull.Room(display.Hull.Local(eyes.transform.position.N()))))); // A storm wave over her deck must not show in her rooms.
            if(Deck.Boat!=Boat.BlueHeron)view.Display(show,idlePlant,below,ocean);
            if(!Deck.Big && !show)return;
            // Landing from a jump changes the height from sea to deck metres, over 1 m on both big boats, and is no ladder. The tallest ladder is 3.41 m.
            // The bottom of the chute sets them 1 m to the side and 1 m down at once, like a ladder.
            if(self.Afoot && self.Mode==priorMode && Mathf.Abs(self.Pos.Y-priorLevel)>1 && Mathf.Abs(self.Pos.Y-priorLevel)<3.5f || priorChute && self.Local && Deck.InHold(self.Pos))
                blinkEnd=Time.unscaledTime+.45f;
            priorLevel=self.Pos.Y;priorMode=self.Mode;priorChute=chute;
            if(!Deck.Big)return;
            self.Yaw=yaw;self.Pitch=pitch; // The camera turns every frame, the sailor only every tick.
            if(Deck.Boat==Boat.Northbound){ShowCrab(self,below);return;}
            var w=Plant;
            if(w!=null && LineSeat()>0)
            {
                ref var mine=ref w.Crew[LineSeat()-1].Input; // Their own ring on the shrimp table follows the camera at once.
                (mine.HandYaw,mine.HandPitch)=TableAim();
            }
            view.ShowHeron(w??idlePlant,display,self,Me,below,exterior,ocean);
            if(w==null){heardRevision=-1;return;}
            bool first=heardRevision<0; // Just came aboard, so what lies on deck is not news.
            ShipWinch(w.NetTime>0 && w.Power && Mathf.Abs(w.Knots)<3.5f,new Vector3(-2,1.2f,-7.9f));
            // A guest's plant runs ahead between packets and is then replaced, so only react to a rise.
            if(first){}
            else if(w.LostToDeck>heardLost)Spot("Fish1",new V(0,HeronHull.Low,0),.8f,Bus.Gear,"Crate loose in the hold");
            else if(w.Revision>heardRevision)Spot("Latch",self.Pos+V.UnitY,.3f);
            heardLost=w.LostToDeck;heardRevision=w.Revision;
            int falling=0; // Fish dropping through the hatch now.
            int over=0;    // Rubble going over the side now.
            foreach(var f in w.Trawl.Loose)if(f.Fall>0){if(f.Kind==Rubble.Kind)over++;else falling++;}
            if(first){}
            else if(w.Trawl.Open && !heardOpen)Spot("Fish1",new V(HeronTrawl.Knot.X,.2f,HeronTrawl.Knot.Y-HeronHull.Mid),1,Bus.Gear,w.Trawl.Dredging?"Rock and shell spill out on deck":"Fish spill out on deck");
            else if(falling>heardFalling)Spot("Fish1",new V(0,0,HeronTrawl.HatchAft-HeronHull.Mid),.35f,Bus.Gear);
            var stern=new V(0,1,-HeronHull.Mid);       // Where the dredge's wire leaves the boat, deck metres.
            var shuck=w.Trawl.Shuck;int shells=0;foreach(var s in shuck.Shells)if(s.On)shells+=3-s.Stage;
            if(!first)
            {
                if(w.Trawl.Fast && !heardFast)Spot("Thud",stern,1,Bus.Gear,"The dredge is fast on a boulder");
                if(w.Trawl.Broke && !heardBroke)Spot("Snap",stern,1,Bus.Gear,"The weak link snaps");
                if(over>heardOver)Spot("Splash",new V(4,-1.2f,3.5f-HeronHull.Mid),.4f);
                if(shuck.Busy && shells<heardShells)Spot("Latch",new V(-2.3f,1,5.1f-HeronHull.Mid),.4f);
                // What goes into the dredge is felt and heard along the wire: a knock for rock, a rattle for scallops.
                if(w.Trawl.Dredging && w.NetPhase==2)
                {
                    int more=w.Trawl.Keep-heardKeep; // Scallops since the last frame.
                    if(more>0)
                    {
                        bool fresh=Time.time>=gainEnd; // The last ones are no longer on the screen.
                        gained=(fresh?0:gained)+more;gainEnd=Time.time+3;
                        Spot("Dice",stern,.9f,Bus.Gear,fresh?"Scallops rattle into the dredge":null);
                    }
                    else if(w.Trawl.Bag-w.Trawl.Keep>heardRock)Spot("Thud",stern,.3f);
                }
                else gainEnd=0;
                if(w.Trawl.Dredging && w.Trawl.Landed && !heardDredge)Spot("Clunk",new V(HeronTrawl.Knot.X,.3f,1.4f-HeronHull.Mid),1,Bus.Gear,"The dredge drops on deck");
                if(w.Trawl.Dredging && w.Trawl.Open && w.Trawl.Loose.Count>heardPile)Spot("Thud",new V(HeronTrawl.Knot.X,.1f,3.2f-HeronHull.Mid),.45f); // The next lot of rock lands.
            }
            bool empty=w.Trawl.Bag==0;     // A new tow. Otherwise the counts never go down, because a guest's run ahead and are then put back.
            heardKeep=empty?0:Mathf.Max(heardKeep,w.Trawl.Keep);heardRock=empty?0:Mathf.Max(heardRock,w.Trawl.Bag-w.Trawl.Keep);heardPile=w.Trawl.Loose.Count;heardDredge=w.Trawl.Landed;
            heardFast=w.Trawl.Fast;heardBroke=w.Trawl.Broke;heardOver=over;heardShells=shuck.Busy?shells:0;
            var table=w.Trawl.Table;int seat=LineSeat()-1;
            var fish=w.Trawl.Fish;var gut=w.Trawl.Gut;var ice=w.Trawl.Icing;
            bool nip=seat>=0 && (table.Hurt(seat) || shuck.Hurt(seat) || fish.Hurt(seat) || gut.Hurt(seat)); // By a crab, or by the knife.
            if(!first && table.Busy && table.Count<heardStrays)Spot("Splash",new V(-4,-1.2f,5.1f-HeronHull.Mid),.35f);
            if(nip && !heardNip)Spot("Slap1",self.Pos+V.UnitY,.5f,Bus.Gear,shuck.Hurt(seat)?"The knife slips into your glove":gut.Hurt(seat)?"The knife slips":"A crab pinches you");
            int keep=0;for(int k=0;k<FishTable.Most;k++)if(FishTable.Fish(k) && fish.Strays[k].On)keep++; // Fish still on the sorting table.
            int junk=fish.Count-keep,done=gut.Busy?gut.Now:0,parts=0; // Rubbish on it, fish of the next box that are gutted, and parts of the box at the last bench with ice on them.
            for(int n=0;n<IceBench.Cells;n++)parts+=ice.Cover>>n&1;
            if(!first)
            {
                if(junk<heardJunk)Spot("Splash",new V(-4,-1.2f,5.1f-HeronHull.Mid),.35f);
                if(keep<heardKeepers)Spot("Slap2",new V(-2.2f,1,5.9f-HeronHull.Mid),.4f);
                if(done>heardGutted)Spot("Fish0",new V(GutBench.X,1,GutBench.Z-HeronHull.Mid),.35f);
                if(parts>heardIce && ice.Busy | heardIcing)Spot("Ice",new V(IceBench.X,1,IceBench.Z-HeronHull.Mid),.35f); // Not for a box that somebody brought back.
            }
            heardJunk=junk;heardKeepers=keep;heardGutted=done;heardIce=parts;heardIcing=ice.Busy;
            heardStrays=table.Busy?table.Count:0;heardNip=nip;
            HearMending(w.Trawl,first);HearPoles(w.Poles,first);
            heardOpen=w.Trawl.Open;heardFalling=falling;
        }
        // The sounds of mending, and who goes over the side with the net. first: as below.
        void HearMending(HeronTrawl t,bool first)
        {
            var net=t.Mend;
            int mesh=net.Worn*4+(t.Dredging?3:t.Shrimping?2:t.On?1:0),stitches=0;  // As in the fields.
            for(int n=0;n<NetBench.Tears;n++)stitches+=net.Laced(n);
            var tub=new V(NetBench.Middle.X,NetBench.Top,NetBench.Middle.Y-HeronHull.Mid); // Deck metres.
            if(!first && mesh==heardMesh)
            {
                if(net.Closed>heardClosed)Spot("Clunk",tub,.45f,Bus.Gear,net.Busy?"A tear is closed":"The net is whole");
                else if(stitches>heardStitches)Spot("Latch",tub,.25f);
                else if(stitches<heardStitches)Spot("Snap",tub,.35f,Bus.Gear,"The twine tangles");
            }
            if(!first && net.Drags!=heardDrags)
            {
                Spot("Whoosh",tub,.9f);
                for(int i=0;i<6;i++)
                    if((net.Taken>>i&1)!=0 && latest.At(i).Id is var gone && gone!=0)Caption(gone==Me?"You went over with the net!":NameOf(gone)+" went over with the net!",4);
            }
            heardMesh=mesh;heardStitches=stitches;heardClosed=net.Closed;heardDrags=net.Drags;
        }
        // The sounds of pole fishing. rig: null outside Noio Bay. first: just came aboard, so nothing is news.
        void HearPoles(PoleRig rig,bool first)
        {
            if(rig==null)return;
            int landed=0,lost=0,bites=0;                     // The same counts now.
            V beside=new V(4.5f,-1.2f,-2.5f);                // The water by the poles, deck metres.
            foreach(var p in rig.Poles){landed+=p.Landed;lost+=p.Lost;if(p.Phase==PolePhase.Bite)bites++;}
            if(!first)
            {
                if(rig.Throws!=heardThrows)Spot("Splash",new V(-4,-1.2f,PoleRig.Well.Y-HeronHull.Mid),.3f);
                if(bites>heardBites)Spot("Splash",beside,.45f);
                if(landed!=heardLanded)Spot("Fish1",new V(2,1.5f,-3),.6f,Bus.Gear,"A fish flies aboard");
                if(lost!=heardShaken)Spot("Splash",beside,.6f);
            }
            heardThrows=rig.Throws;heardLanded=landed;heardShaken=lost;heardBites=bites;
        }
        const int PoleJets=9,JetDrops=16,PoleBoils=6; // Nozzles of the spray pipe, drops falling at the end of each jet, and places where feeding fish whip up the sea.
        readonly Vector3[] jet=new Vector3[8];         // Points along one jet, world metres. Filled again for each.
        readonly float[] jetGirth=new float[8];        // Half its thickness at each of them, metres.
        // The jets of the Heron's spray pipe, and the white water over the feeding skipjack beside her. Runs while the spray mesh is filled.
        void PoleWater()
        {
            if(!(Plant?.Poles is PoleRig rig))return;
            var hull=display.Hull;
            float now=Time.time;
            Vector3 World(Vector3 at)=>hull.World(new V(at.x,at.y,at.z-HeronHull.Mid)).U(); // at: model metres, as in PoleView.
            Vector3 outward=hull.Rotation.U()*Vector3.right,ahead=hull.Rotation.U()*Vector3.forward; // To starboard, and toward the bow.
            for(int j=0;j<(rig.Spray && Plant.Power?PoleJets:0);j++)
            {
                var from=World(PoleView.Pipe+Vector3.forward*(PoleView.Long*(j+.5f)/PoleJets)); // The nozzle.
                float sea=ocean.DisplayHeight((from+outward*2.5f).N());   // Where this jet comes down, world metres.
                Vector3 Leaves(float left)=>outward*(3.3f+.3f*Mathf.Sin(left*7+j*1.9f))+ahead*(.35f*Mathf.Sin(left*5+j*2.7f))+Vector3.up*(1.2f+.15f*Mathf.Sin(left*11+j)); // Speed of the water that left at this time, m/s. The nozzles shake.
                Vector3 Flown(Vector3 v,float age)=>from+v*age+Vector3.down*(4.905f*age*age); // Where it is age seconds later.
                for(int i=0;i<jet.Length;i++)                   // The unbroken part.
                {
                    float age=.065f*i;                          // Seconds since this water left the nozzle.
                    jet[i]=Flown(Leaves(now-age),age);jetGirth[i]=.006f-.0005f*i;
                }
                spray.Tube(jet,jetGirth);
                for(int k=0;k<JetDrops;k++)                     // Then it falls apart.
                {
                    int d=j*JetDrops+k;                         // Number of the drop in the whole pipe.
                    float beat=now*(2+.4f*Chance(d,0))+Chance(d,1),t=beat-Mathf.Floor(beat),age=.36f+.5f*t; // t: share of its fall, 0 to 1. age: seconds since the nozzle.
                    int n=d+PoleJets*JetDrops*((int)beat%997);  // A new drop on every flight.
                    var v=Leaves(now-age)+(outward*(Chance(n,2)-.5f)+ahead*(Chance(n,3)-.5f))*(.7f*t); // They drift apart.
                    var p=Flown(v,age);
                    if(p.y>sea)FlyingDrop(p,v+Vector3.down*(9.81f*age),.003f+.005f*Chance(n,4));
                }
            }
            for(int i=0;i<Mathf.CeilToInt(rig.Frenzy*PoleBoils);i++)
            {
                float a=now*(.19f+.03f*i)+i*2.4f;               // Each place wanders slowly, radians.
                float force=(.35f+.65f*rig.Frenzy)*(.65f+.35f*Mathf.Sin(now*(2.1f+.3f*i)+i*1.7f)); // How wild it is there, 0 to 1. It swells and dies down.
                var top=World(new Vector3(6+1.4f*Mathf.Sin(a),0,3.2f+1.2f*i+.9f*Mathf.Cos(a*.8f)));
                top.y=ocean.DisplayHeight(top.N());
                Boil(top,force);
                if(ocean.contact)ocean.contact.Boils.Add(new Vector4(top.x,force,top.z,1+.6f*force));
            }
        }
        const int DredgeDrops=180;                     // Drops falling from the dredge at the same time while it is full of water.
        // White water where the dredge breaks the surface, and the water that runs out of its rings on the way aboard. Runs while the spray mesh is filled.
        void DredgeWater()
        {
            if(Plant==null || !Plant.Trawl.Dredging || Plant.NetPhase!=3 || Plant.NetTime>HeronTrawl.Hang+2)return;
            float left=Plant.NetTime,now=Time.time;    // left: seconds to the end of the haul.
            var hull=display.Hull;
            var at=Heron.ScallopView.Aloft(Mathf.Min(left,HeronTrawl.Hang),Plant.Trawl.Sway); // The dredge, model metres.
            Vector3 World(Vector3 p)=>hull.World(new V(p.x,p.y,p.z-HeronHull.Mid)).U();        // p: model metres.
            const float breaks=3.7f;                   // It breaks the surface this long before the end of the haul, seconds.
            float force=Mathf.Clamp01(1-Mathf.Abs(left-breaks)/1.8f); // Of the white water, 0 to 1.
            var top=World(at);top.y=ocean.DisplayHeight(top.N());
            if(force>0)
            {
                Boil(top,force,.4f);                   // Fine spray. At full size its drops look like pellets this close.
                if(ocean.contact)ocean.contact.Boils.Add(new Vector4(top.x,force,top.z,1+.6f*force));
            }
            if(left>breaks)return;
            for(int d=0;d<DredgeDrops*(.3f+.7f*left/breaks);d++) // It runs dry on the way.
            {
                float beat=now*1.4f+Chance(d,5),age=(beat-Mathf.Floor(beat))*.7f; // age: seconds since this drop left the rings.
                int n=d+DredgeDrops*((int)beat%997);   // A new drop on every fall.
                float low=Chance(n,7);                 // Most of the water runs down the bag and leaves it near its lower end, .9 m under the middle.
                var from=at+new Vector3(1.4f*Chance(n,6)-.7f,-.9f+.9f*low*low,-.65f*Chance(n,8)); // The bag bulges away from the transom.
                var p=from+Vector3.down*(4.905f*age*age);
                if(p.z>0 && p.y<0)continue;            // It has hit the deck.
                var drop=World(p);
                if(drop.y>top.y)FlyingDrop(drop,Vector3.down*(9.81f*age+.5f),.006f+.006f*Chance(n,9),4+14*age); // The faster it falls, the longer the streak.
            }
        }
        // The winch loop of either big boat. at: where the winch stands, deck metres.
        void ShipWinch(bool run,Vector3 at)
        {
            if(!netWinch)
            {
                netWinch=Emitter("Deck winch",view.hull,V.Zero,30);
                netWinch.clip=library["WinchRun"];netWinch.loop=true;
            }
            netWinch.transform.localPosition=at;
            if(run!=netWinch.isPlaying){if(run)netWinch.Play();else netWinch.Stop();}
            netWinch.volume=.5f*Level(Bus.Gear)*mix.RadioGain;
        }
    }
}
