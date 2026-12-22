using System;
using Minnow.Heron;
using UnityEngine;
using UnityEngine.InputSystem;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job; // Minnow.Job is a crew role. This one is a station on the Heron.

namespace Minnow
{
    // The Blue Heron as the working boat of the main game. HeronShip owns the rules on the host.
    // This file changes boats, carries orders and state between players, and shows prompts.
    public sealed partial class SeaTrial
    {
        bool heronPractice;               // Hosting or joining the Blue Heron practice, without a company.
        ShipPacket shipSeen=new ShipPacket(); // What this screen knows about the working deck.
        int shipClick;                    // Number of the last press this player sent. Always rises.
        int shipSent;                     // Plant revision in the last reliable packet.
        float shipReceived;               // Unscaled time in seconds when shipSeen last changed.
        bool handwheel;                     // E is held at the jammed chute's handwheel.
        float priorLevel;                 // Own feet height last frame, deck metres. A jump means an inside ladder.
        float blinkEnd;                   // Unscaled time in seconds when the ladder blink is over.
        int heardRevision,heardLost;      // Plant revision and spilled crate count already heard.
        int heardFalling;                 // Fish dropping through the hatch in the last frame.
        bool heardOpen;                   // The cod end was open in the last frame.
        AudioSource netWinch;             // Winch loop at the stern drum.
        readonly HeronWatch idlePlant=new HeronWatch{Fitted=true,Trawl=new HeronTrawl()}; // An empty working deck to draw until a trip starts.

        static bool OwnsHeron(Company b)=>b?.Trade!=null && b.Trade.Owns(Installation.Heron);
        // The working deck now, or null aboard Tin Minnow and before the first packet of this trial.
        HeronWatch Plant=>Deck.Big && shipSeen.Epoch==latest.Epoch ? shipSeen.Plant:null;

        public void HostHeronTrial()
        {
            if(!int.TryParse(testSeed,out practiceSeed)){status="Enter an integer seed";return;}
            dynamicPractice=true;
            Connect(true,heronRig:true);
        }
        void RemoveHeron()
        {
            heronPractice=false;shipSeen=new ShipPacket();handwheel=false;
            if(netWinch)netWinch.Stop();
            FitBoat(false);
        }
        // Changes the boat for the rules, physics, model and sound. Does nothing when she already sails.
        // big: true for the Blue Heron, false for Tin Minnow.
        void FitBoat(bool big)
        {
            if(Deck.Big==big)return;
            Deck.Use(big?Boat.BlueHeron:Boat.TinMinnow);
            shipSeen=new ShipPacket();smoothing=V.Zero;
            if(!vessel || !view)return; // The scene is closing.
            vessel.Fit(ocean);
            var at=vessel.body.position;at.y=vessel.FloatHeight;vessel.body.position=at;
            if(AtQuay)Remoor(); // Bought or loaded in port.
            view.Fit(ocean);
            if(service!=null)
            {
                // Tin Minnow's panel lies under the hatch. The Heron's stands on the front of the diesel.
                service.Root.localPosition=big?Deck.Hatch.U()+new Vector3(0,1.02f,-.38f):Deck.Hatch.U()+new Vector3(0,.02f,-.207f);
                service.Root.localRotation=big?Quaternion.Euler(0,180,0):Quaternion.Euler(90,0,0);
            }
            engine.transform.localPosition=big?new Vector3(0,HeronHull.Low+.7f,-4.8f):(Deck.Hatch-V.UnitY*.4f).U();
            pump.transform.localPosition=choked.transform.localPosition=Deck.Hatch.U();
            exhaust.transform.localPosition=big?new Vector3(.2f,.2f,-9):new Vector3(.2f,.09f,-5.15f);
        }

        // Host, before the crew and stock clocks move on. Puts finished boxes in the company's books.
        void StowShip()
        {
            if(sim.Ship==null)return;
            Func<CargoItem[],bool> commit=null; // Practice only counts boxes.
            if(company!=null)commit=box=>CommitLanding(company.Book.Generation,LandingRevision,box);
            sim.Ship.Stow(commit);
        }
        // seenEpoch: trial the player sees. click, job, alt: see Watch.ShipRequest.
        public void HandleShip(ulong id,int seenEpoch,int click,byte job,bool alt)
        {
            if(net.IsServer && Sailing && seenEpoch==epoch)sim.ShipRequest(id,click,(Chore)job,alt,vessel.Pose);
        }
        void ShareShip()
        {
            if(sim.Ship==null)return;
            shipSeen.Follow(sim.Ship,epoch);shipReceived=Time.unscaledTime;
            if(net.ConnectedClientsIds.Count<2)return;
            bool change=shipSent!=sim.Ship.Plant.Revision;
            if(!change && tick%4!=1)return;
            byte[] data=ShipPacket.Write(sim.Ship,epoch);
            // Presses, fish and crates go reliably at once. Between those a lost packet does no harm.
            if(change){shipSent=sim.Ship.Plant.Revision;local.ShipChangeRpc(data);}
            else local.ShipMotionRpc(data);
        }
        public void ReadShip(byte[] data)
        {
            if(!net.IsServer && shipSeen.Read(data))shipReceived=Time.unscaledTime;
        }
        // Guest, once per tick. Runs gates, winch time and sliding crates on until the next packet replaces them.
        void PredictShip()
        {
            if(Plant==null || Time.unscaledTime-shipReceived>=.5f)return;
            // Only the host knows that the stern is clear, so only the host ends a haul of the trawl.
            if(Plant.Trawl.On && Plant.NetPhase==3)Plant.NetTime=Mathf.Max(Plant.NetTime,.1f);
            Plant.Step();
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
            return crate || job!=Chore.None && (alt || k.eKey.isPressed);
        }
        string ShipHint(Sailor self,string fallback)
        {
            int seat=ShipSeat(self);
            return seat<0 || self.Patch!=0 && ShipJob(self,seat,false)==Chore.None?fallback:ShipGuide.Hint(shipSeen,seat)??fallback;
        }
        void ShipHud(float w,float h)
        {
            // The view cuts to the other deck on an inside ladder. A short blink hides the cut.
            if(blinkEnd>Time.unscaledTime)Solid(0,0,w,h,new Color(0,0,0,Mathf.Clamp01((blinkEnd-Time.unscaledTime)*4)));
            if(Plant==null || chartOpen || wheel)return;
            bool stale=!net.IsServer && Time.unscaledTime-shipReceived>.45f;
            const float width=316; // Same column as the line kit and voice tiles.
            float x=w-width-18,y=96;
            void Row(string text,bool alarm){Tile(x,y,width,32,text,alarm?honey:seaGlass,DeckIcon.None,16);y+=37;}
            string gear=stale?"Link lost":ShipGuide.Net(shipSeen);
            Row("NET   "+gear,stale || shipSeen.Escaped || Plant.NetTime>0 && (!Plant.Power || Mathf.Abs(Plant.Knots)>=3.5f));
            var trawl=Plant.Trawl;
            if(Plant.NetPhase!=1 && Plant.NetPhase!=3 && !shipSeen.Full && !trawl.Landed)
                Row(shipSeen.InRing>0 && !trawl.On?$"{shipSeen.InRing} fish beside the port rail":shipSeen.SchoolRange>0?
                    $"School   {shipSeen.SchoolRange} m   {shipSeen.SchoolBearing:000}°":"No school in net range",false);
            if(trawl.Loose.Count>0)Row(trawl.Loose.Count+" fish loose on deck",false);
            if(Plant.Raw+Plant.Sorted+Plant.Cut>0)
                Row($"Sort {Plant.Raw}    Cut {Plant.Sorted}    Iced {Plant.Cut}",false);
            Row($"Hold {shipSeen.Booked}/{HeronShip.MaxBoxes}    Chute {ShipGuide.Chute(Plant)}",Plant.Fault!=0 || Plant.Damage);
            int open=shipSeen.Aboard-shipSeen.Booked; // Crates the buyer would not count.
            if(open>0 && board!=null && board.Tied)Row($"{open} not latched   Will not sell",true);
            if(!Plant.Power)Row(shipSeen.Tripped?"Breaker tripped   Engine room":"Deck power off   Engine room",true);
            int loose=0; // Crates sliding about on the hold floor.
            foreach(var b in Plant.Loose)if(b.On)loose++;
            if(loose>0)Row(loose+(loose==1?" loose crate below":" loose crates below"),true);
        }
        void ShowShip(Sailor self)
        {
            if(!Deck.Big)return;
            if(self.Mode==Mode.Deck && Mathf.Abs(self.Pos.Y-priorLevel)>1 && Mathf.Abs(self.Pos.Y-priorLevel)<3)
                blinkEnd=Time.unscaledTime+.45f;
            priorLevel=self.Pos.Y;
            bool below=!exterior && self.Local && Deck.InHold(self.Pos);
            var w=Plant;
            self.Yaw=yaw; // The camera turns every frame, the sailor only every tick.
            view.ShowHeron(w??idlePlant,display,self,Me,below,exterior,ocean);
            if(w==null)return;
            if(!netWinch)
            {
                netWinch=Emitter("Heron net winch",view.hull,new V(-2,1.2f,-7.9f),30);
                netWinch.clip=library["Winch"];netWinch.loop=true;
            }
            bool run=w.NetTime>0 && w.Power && Mathf.Abs(w.Knots)<3.5f;
            if(run!=netWinch.isPlaying){if(run)netWinch.Play();else netWinch.Stop();}
            netWinch.volume=.5f*Level(Bus.Gear)*mix.RadioGain;
            // A guest's plant runs ahead between packets and is then replaced, so only react to a rise.
            if(w.LostToDeck>heardLost)Spot("Fish1",new V(0,HeronHull.Low,0),.8f,Bus.Gear,"Crate loose in the hold");
            else if(w.Revision>heardRevision)Spot("Latch",self.Pos+V.UnitY,.3f);
            heardLost=w.LostToDeck;heardRevision=w.Revision;
            int falling=0; // Fish dropping through the hatch now.
            foreach(var f in w.Trawl.Loose)if(f.Fall>0)falling++;
            if(w.Trawl.Open && !heardOpen)Spot("Fish1",new V(HeronTrawl.Knot.X,.2f,HeronTrawl.Knot.Y-HeronHull.Mid),1,Bus.Gear,"Fish spill out on deck");
            else if(falling>heardFalling)Spot("Fish1",new V(0,0,HeronTrawl.HatchAft-HeronHull.Mid),.35f,Bus.Gear);
            heardOpen=w.Trawl.Open;heardFalling=falling;
        }
    }
}
