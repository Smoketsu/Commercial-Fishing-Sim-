using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum RingMode : byte { Rack, Held, Flying, Floating, Attached, Returning }
    public enum ActionKey : byte { Use, Throw, Drop, Overboard, Respawn, OpenIce, CloseIce, OpenHatch, CloseHatch, DropAnchor, RaiseAnchor, Trail, Duck, Flamingo, Shoo }
    public struct Ring
    {
        public RingMode State;
        public ulong User;
        public V Point, Speed;
    }

    // Authoritative rules. Slots have stable indices for the duration of a connection.
    public sealed partial class Watch
    {
        public readonly Sailor[] Crew = new Sailor[6];
        public Ring Line;
        public Tote Box=Tote.Initial;
        Frame lastHull=new Frame(V.Zero,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero);
        Frame? tickHull;                             // While Tick runs, the boat it starts from. Otherwise null.

        // aim: the way they faced when they asked to drop or throw it, as (Yaw, Pitch) in degrees. It comes with the request, because their moves can be lost, come later, or have turned on already.
        // Without it, and for a pickup, it goes by the move that was played last.
        // hull: the boat of the last Tick, where the crew stand now and where the next Tick starts from.
        public bool HandleTote(ulong id,ToteAction action,int revision,Frame hull,(float Yaw,float Pitch)? aim=null)
        {
            int i=Find(id);
            var s=i<0 ? default:Crew[i];
            if (aim is var (yaw,pitch) && action!=ToteAction.Take)
            {
                if (!(MathF.Abs(yaw)<=360 && MathF.Abs(pitch)<=90)) return false; // The limits of Command.Valid. NaN fails them too.
                s.Yaw=yaw;s.Pitch=pitch;
            }
            if (i<0 || Fishing.Busy(id) || Crew[i].Partner!=0 || !Box.Request(action,revision,s,hull,Cargo,Line)) return false;
            if(action==ToteAction.Take) Assist(Signal.Tote);
            lastHull=hull;
            return true;
        }
        public ulong Pilot;
        public int Cargo;
        public bool BuyerQuay;
        public bool Lamp=true, HatchOpen, IceOpen; // Lamp: the deck light. On from the start, because decks are nearly black at dusk without it.
        public float Throttle, Rudder;
        public int Find(ulong id) => Array.FindIndex(Crew,c=>c.Id==id);
        public int Join(ulong id)
        {
            int i=Find(0);
            if (id==0 || i<0 || Find(id)>=0) return -1;
            hand[i]=default;deckMotion[i]=V.Zero;stuck[i]=0;crabClicks[i]=0;flocksFound[i]=0;cameDown[i]=-99;harpoonClick&=(byte)~(1<<i);
            ForgetHands(i);welcome[i]=Kraken.Carries?Kraken.Welcome:0;
            Crew[i]=new Sailor{Id=id};
            Crew[i].Board(Deck.Spawn(i));
            return i;
        }
        // Written in Core/IceStrait/IceWatch.cs. slot: crew slot whose ice tool goes back to the rack. f: the hull this tick.
        partial void ResetIce();
        partial void StowTool(int slot);
        partial void StepIce(Frame f);
        void Release(ulong id)
        {
            StowTool(Find(id));
            if(Threat.Harpooner!=0 && Threat.Harpooner==Find(id)+1)Threat.Harpooner=0; // Nobody inherits the harpoon with the place. One in the air still takes its time.
            NetRig?.Leave(id);
            FreeGear(id);
            Unlink(id);
            DropCrate(id);DropBasket(id);PutGnome(Find(id),tickHull??lastHull,V.Zero); // StepJunk moves the gnome after Tick, from the boat that Tick started from.
            if (Pilot==id)
            {
                Pilot=0;
                if(Path==null)Rudder=0; // A boat on a drawn path steers herself on.
                // Net practice has no unattended drive. Let the hull coast.
                if(NetRig!=null && Path==null){Throttle=0;Risk.Auto=0;}
            }
            if (Line.User==id) Line=default;
            if (Box.Owner==id) Box.Release(lastHull,V.Zero);
        }
        public Sailor ReleaseSeat(ulong id)
        {
            int i=Find(id);
            if(i<0 || id==0) return default;
            Release(id);
            var s=Crew[i];
            s.Patch=s.Repair=0;
            s.Hands=default;
            if(s.Mode==Mode.Helm) s.Board(Deck.Pilot);
            if(s.Mode==Mode.Lookout) s.Board(Lookout.Foot);
            if(s.Mode==Mode.Trail) s.Board(s.Pos);
            if(s.Mode==Mode.InPot) s.Board(NorthboundHull.Sorting);
            if(s.Mode==Mode.Towed) s.Mode=Mode.Swim;
            if(s.Mode==Mode.Ski){Ski.Off(ref s);s.Board(Deck.Landing);} // They rejoin aboard.
            Duties[i]?.BreakObservation();
            ReleaseWork(i);stuck[i]=0;flocksFound[i]=0;cameDown[i]=-99;
            Duties[i]=null;
            Crew[i]=default;
            return s;
        }
        public void Leave(ulong id)=>ReleaseSeat(id);
        public void Reset()
        {
            Refit=default;Gnome=default;Risk=default;Threat=default;harpoonClick=0;Kraken=default;Slap=default;Raid=default;RaiseAnchor();Path=null;PathOver=PathEnd.None;Blocked=false;
            NetRig?.Reset();
            ResetWork();ResetGround();
            ResetFishing();
            Box.Restore(); Pilot=0; Line=default; Throttle=Rudder=0; Cargo=0; IceOpen=false; Lamp=true; HatchOpen=Deck.Big; // A bigger boat's service point has no lid.
            ResetShip();
            ResetIce();ResetVices();ResetLookout();
            Array.Clear(stuck,0,6);
            for (int i=0;i<6;i++) ForgetHands(i);
            for (int i=0;i<6;i++) if (Crew[i].Id!=0)
            {
                var old=Crew[i];
                Crew[i]=new Sailor{Id=old.Id,Revision=old.Revision,Ack=old.Ack};
                Crew[i].Board(Deck.Spawn(i));
            }
        }
        public bool Shift(int side, Frame f)
        {
            if (Deck.Big || (Fitted!=RailKit.None && side<0) || side < -1 || side > 1 || Box.Obstructs(side,f) || Gnome.Out!=0 && Gnome.Body.Obstructs(side,f)) return false;
            foreach (var s in Crew)
                if (s.Id!=0 && s.Mode!=Mode.Ghost && !Deck.CanShift(f.Local(s.World(f)),side)) return false;
            for(int n=0;n<6;n++)
            {
                var rod=Fishing.At(n);
                if(rod.Phase==RodPhase.Loose && !Deck.CanShift(Fishery.Flat(rod.Point),side)) return false;
            }
            Cargo=side; return true;
        }

        public const string Steering="WASD  Engine and steering     Hold H  Horn     E  Leave"; // The prompt at the wheel of every boat.
        public const string Shifting="E  Move ballast"; // The prompt at the weight.
        public const string Hauling="Hold LMB  Haul line"; // The prompt at the life ring's post while the ring is out.
        public static string Prompt(Sailor s, Frame f, Ring line, int cargo, ulong pilot, bool hatch=false, bool ice=false)
        {
            if (s.Mode==Mode.Helm) return Steering;
            if (s.Mode==Mode.Towed) return "G  Let go of the line";
            if (s.Mode==Mode.Climbing) return "Boarding";
            if (s.Mode==Mode.Ski) return Ski.Prompt(s,f);
            if (s.Mode==Mode.Trail) return Trail.Prompt(s,f);
            if (s.Mode==Mode.InPot) return ""; // See CrabGuide.Inside.
            if (line.State==RingMode.Held && line.User==s.Id) return "LMB  Throw ring     G  Put down";
            if (s.Mode==Mode.Swim && line.State==RingMode.Floating && Reach(s,line))
                return "E  Catch ring";
            switch (Deck.Nearby(f.Local(s.World(f)),s.Mode,cargo))
            {
                case Fixture.Helm: return pilot==0 ? "E  Take the wheel" : "Wheel in use";
                case Fixture.Ring: return line.State==RingMode.Rack ? "E  Take life ring" :
                    line.State==RingMode.Held ? "Ring in use" : Hauling;
                case Fixture.Ladder: return "E  Climb ladder";
                case Fixture.Ice: return ice ? "E  Close ice chest" : "E  Open ice chest";
                case Fixture.Hatch: return Deck.Big ? "Engine intake, bilge pump and patches" : hatch ? "E  Close hatch" : "E  Open hatch";
                case Fixture.Chart:
                    return "N  Open the chart";
                case Fixture.Lamp: return "E  Deck light";
                case Fixture.Ballast: return Shifting;
                case Fixture.Board: return Ski.Ready(f) ? "E  Water ski     B  Trail a lure" : "";
                case Fixture.Roof: return Lookout.Prompt;
            }
            return s.Mode==Mode.Swim ? "Swim to the orange stern ladder" :
                s.Braced==1 ? "Braced" : "";
        }

        // Send an explicit desired state. Two friends opening the same cover should
        // leave it open. A delayed request must never toggle an unrelated fitting.
        public static ActionKey UseKey(Fixture station,bool hatch,bool ice)
        {
            if(station==Fixture.Hatch) return hatch ? ActionKey.CloseHatch : ActionKey.OpenHatch;
            if(station==Fixture.Ice) return ice ? ActionKey.CloseIce : ActionKey.OpenIce;
            return ActionKey.Use;
        }

        bool DuckFree=>(Junk.Kept>>(int)JunkPrize.Duck&1)!=0 && !Array.Exists(Crew,Ski.OnDuck); // It stands on the roof.
        static bool Reach(Sailor s,Ring r) => V.Distance(s.Pos+V.UnitY*1.2f,r.Point)<2.2f;
        // f: the boat of the last Tick, as in HandleTote. Release lets go of the tote from there when its carrier leaves.
        public void Act(int i, ActionKey action, Frame f)
        {
            if (i<0 || i>=Crew.Length || Crew[i].Id==0) return;
            lastHull=f;
            ref Sailor s=ref Crew[i];
            if (action==ActionKey.Respawn || action==ActionKey.Overboard)
            {
                if (s.Mode==Mode.Ski) Ski.Off(ref s);
                DropPath(PathEnd.Overboard);Release(s.Id); s.Board(Deck.Spawn(i));
                s.Patch=s.Repair=0;s.Exposed=s.SignalTicks=0;s.Mark=Signal.None;
                if (action==ActionKey.Overboard)
                {
                    s.Mode=Mode.Air; s.Pos=f.World(new V(0,.35f,Deck.Pick(-7.8f,-11.2f,-19.2f)));
                    s.Velocity=f.At(s.Pos);
                }
                return;
            }
            if (action==ActionKey.DropAnchor || action==ActionKey.RaiseAnchor)
            {
                if (s.Mode==Mode.Helm && Pilot==s.Id) {if (action==ActionKey.DropAnchor) DropAnchor(f); else RaiseAnchor();}
                return;
            }
            int rail=Fishing.Owned(s.Id);
            if ((action==ActionKey.OpenIce || action==ActionKey.CloseIce) && rail>=0 && Fishing.At(rail).Phase==RodPhase.Held &&
                s.Mode==Mode.Deck && Fishery.AtIce(s.Pos,Cargo)) {IceOpen=action==ActionKey.OpenIce;return;}
            if (action==ActionKey.Drop && s.Hands>=HandPose.Crate) {DropCrate(s.Id);DropBasket(i);PutGnome(i,f,V.Zero);return;}
            if (Fishing.Busy(s.Id) || s.Partner!=0 || Box.Owner==s.Id || s.Hands>=HandPose.Crate) return;
            if (action==ActionKey.Drop)
            {
                if (Line.User==s.Id)
                {
                    if (s.Mode==Mode.Towed) s.Mode=Mode.Swim;
                    Line=default;
                }
                return;
            }
            if (action==ActionKey.Throw && Line.State==RingMode.Held && Line.User==s.Id && s.Mode==Mode.Deck)
            {
                if (Kraken.Carries) return;
                float pitch=Math.Clamp(-s.Pitch,-35,45)*.017453293f;
                V aim=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
                Line.Point=f.World(s.Pos+V.UnitY*1.48f);
                Line.Speed=f.At(Line.Point)+f.Direction(aim*12*MathF.Cos(pitch)+V.UnitY*(3+12*MathF.Sin(pitch)));
                Line.State=RingMode.Flying; Line.User=0; thrower=s.Id;
                return;
            }
            if (action==ActionKey.Duck)
            {
                // A skier swaps the board for the rubber duck, or back. The crew has only one.
                if (s.Mode==Mode.Ski && !Ski.Down(s) && s.Rescue==0 && (s.Duck!=0 || DuckFree)) {s.Duck^=1;if(s.Pos.Y<=0)s.Velocity.Y=Ski.Hop;}
                return;
            }
            if (action==ActionKey.Flamingo)
            {
                // Ties the plastic flamingo to the line in place of the lure, or takes it off. The crew has only one.
                if (s.Mode==Mode.Trail && s.MissingGrip==Trail.Ready && (Trail.Pink(s) || FlamingoFree)) s.Rescue^=2;
                return;
            }
            if (action==ActionKey.Trail)
            {
                if (Line.User!=s.Id && Deck.Nearby(s.Pos,s.Mode,Cargo)==Fixture.Board && s.Mode==Mode.Deck && Ski.Ready(f) && !Kraken.Carries && FreeLane() is var lane && lane>=0)
                    {Release(s.Id);Trail.Begin(ref s,lane,f);}
                return;
            }
            if (action!=ActionKey.Use)
            {
                if (Line.User==s.Id || s.Mode!=Mode.Deck) return;
                Fixture station=Deck.Nearby(s.Pos,s.Mode,Cargo);
                if (action!=UseKey(station,HatchOpen,IceOpen)) return;
                if (station==Fixture.Hatch && !Deck.Big) HatchOpen=action==ActionKey.OpenHatch;
                if (station==Fixture.Ice) IceOpen=action==ActionKey.OpenIce;
                return;
            }
            if (s.Mode==Mode.Helm) {Release(s.Id); s.Board(Deck.Pilot);return;}
            if (s.Mode==Mode.Lookout) {if (s.Progress>.4f) {s.Board(Lookout.Foot);cameDown[i]=Fishing.Hold.Clock;}return;} // Not on a second press of the E that sent them up.
            if (s.Mode==Mode.Trail) {s.Board(s.Pos);cameDown[i]=Fishing.Hold.Clock;return;}
            if (s.Mode==Mode.InPot) {if (Crab!=null && Crab.LetOut(Fishing.Hold.Clock)) s.Board(NorthboundHull.Sorting);return;}
            if (s.Mode==Mode.Ski) {if (s.SignalTicks>=25) s.Rescue^=1;return;} // Reel in, or let the rope out again. A second press of the E that began the ride does neither.
            if (Line.State==RingMode.Held && Line.User==s.Id) return;
            if (s.Mode==Mode.Swim && Line.State==RingMode.Floating && Reach(s,Line))
            {
                Line.User=s.Id; Line.State=RingMode.Attached;
                s.Mode=Mode.Towed; s.Velocity=V.Zero; return;
            }
            switch (Deck.Nearby(f.Local(s.World(f)),s.Mode,Cargo))
            {
                case Fixture.Helm:
                    if (Pilot!=0) break;
                    Pilot=s.Id; s.Board(Deck.Pilot); s.Mode=Mode.Helm; break;
                case Fixture.Ring:
                    if (Line.State==RingMode.Rack) Line=new Ring{State=RingMode.Held,User=s.Id};
                    break;
                case Fixture.Lamp: Lamp=!Lamp; break;
                case Fixture.Ballast: Shift(Cargo==1 ? (Fitted!=RailKit.None ? 0:-1) : Cargo+1,f); break;
                case Fixture.Ladder: BeginClimb(ref s); break;
                case Fixture.Board: if (Ski.Ready(f) && !Kraken.Carries && Math.Abs(Fishing.Hold.Clock-cameDown[i])>=Lookout.Rest) {Release(s.Id);Ski.Start(ref s,f);} break;
                case Fixture.Roof: if (Fitted!=RailKit.Squid && Math.Abs(Fishing.Hold.Clock-cameDown[i])>=Lookout.Rest && FreeSeat() is var seat && seat>=0) {Release(s.Id);Lookout.Start(ref s,seat);} break;
            }
        }

        // Who threw the ring and hasn't let go of the button since it came down, or 0. The same button throws and hauls,
        // so their click would haul the ring straight back. Kept while the ring flies, because a guest's throw can
        // arrive before the button that made it.
        ulong thrower;
        byte harpoonClick;              // One bit for each crew slot that had the harpoon and hasn't let go of that same button since. That click must not haul the ring either.
        internal static void BeginClimb(ref Sailor s)
        {
            s.Mode=Mode.Climbing; s.Progress=0; s.Velocity=V.Zero; s.Pos=Deck.Ladder-V.UnitY;
        }
        public void Tick(Command[] inputs, Frame old, Frame f, ISea sea)
        {
            lastHull=f;tickHull=old;
            var pressed=inputs;                      // The kraken reads the buttons as they came.
            inputs=SortHands(inputs);
            bool pull=false;
            for (int i=0;i<Crew.Length;i++)
            {
                ref Sailor s=ref Crew[i];
                if (s.Id==0) continue;
                var input=inputs[i];
                if (input.Seq>0) s.Ack=input.Seq;
                if (s.Id==Pilot)
                {
                    float delay=input.Z<0 && Throttle>0 ? 1-.08f*Rank(i,Talent.FineThrottle):1;
                    Throttle=Math.Clamp(Throttle+input.Z*Motor.Dt*.54f/delay,-.55f,1);
                    // Hands off, the wheel is the autopilot's. Easing it back here would keep it from ever going hard over.
                    if(Path==null || MathF.Abs(input.X)>.05f)Rudder+=.12f*(input.X-Rudder);
                }
                bool carrying=Box.Owner==s.Id;
                bool onDeck=s.Mode==Mode.Deck;
                V before=s.Pos;
                priorFeet[i]=before;
                Motor.Step(ref s,input,old,f,sea,Cargo,carrying || Fishing.Hold.Carrier==s.Id,Fitted);
                if(Unstick(i,f)) before=priorFeet[i]=s.Pos; // Put there, not walked: what they carry gets no speed from it.
                deckMotion[i]=onDeck && s.Mode==Mode.Deck ? (s.Pos-before)/Motor.Dt:V.Zero;
                if(s.Mode==Mode.Swim) s.Pos=InletShore.Swimmer(s.Pos,f,BuyerQuay);
                if(s.Mode==Mode.Ski) Ski.Shore(ref s,f,BuyerQuay);
                if (carrying)
                {
                    if (s.Mode==Mode.Deck)
                    {
                        Box.Velocity=(s.Pos-before)/Motor.Dt;
                        Box.Point=Tote.Hand(s,Cargo);
                    }
                    else Box.Release(old,V.Zero); // From old, like everybody's feet: Box.Step below takes it from there to f.
                }
                if (s.Id==thrower && Line.State!=RingMode.Flying && input.Seq>0 && !input.Has(Buttons.Reel)) thrower=0; // Seq 0: no packet came, which isn't letting go.
                if (Harpooning(s.Id)) harpoonClick|=(byte)(1<<i);
                else if (input.Seq>0 && !input.Has(Buttons.Reel)) harpoonClick&=(byte)~(1<<i);
                if (s.Id!=thrower && (harpoonClick>>i&1)==0 && !carrying && !Fishing.Busy(s.Id) && !s.Holding && s.Mode==Mode.Deck && s.Hands<HandPose.Crate && input.Has(Buttons.Reel) &&
                    Deck.Nearby(s.Pos,s.Mode,Cargo)==Fixture.Ring) pull=true;
            }
            StepAnchor(inputs,f);
            FollowGrips(inputs);
            int steady=Pilot!=0 && Harbor.Speed(f)<=5 && MathF.Abs(Rudder)>.05f ? Rank(Find(Pilot),Talent.SteadyTurn):0;
            Box.Step(old,f,sea,Cargo,steady);
            StepRing(f,sea,pull);
            UpdateHands(inputs,f);
            StepFishing(inputs,old,f,sea);
            StepGround(f);
            StepDanger(inputs,f,pull);
            StepPath(inputs,f);
            StepWork(inputs,f);
            StepNet(inputs,f,sea);
            StepShip(inputs,f);
            StepIce(f);
            StepCrab(inputs,f);
            StepKraken(pressed,f);
            tickHull=null;
        }
        void StepRing(Frame f, ISea sea, bool pull)
        {
            if (Line.State==RingMode.Rack) return;
            if (Line.State==RingMode.Held)
            {
                int holder=Find(Line.User);
                if (holder<0 || Crew[holder].Mode!=Mode.Deck) Line=default;
                return;
            }
            V end=f.World(Deck.Ladder);
            if (Line.State==RingMode.Flying)
            {
                Line.Speed.Y-=9.81f*Motor.Dt;
                Line.Point+=Line.Speed*Motor.Dt;
                if (Line.Point.Y<=sea.Height(Line.Point))
                {
                    V down=f.Local(Line.Point);        // Where the ring came down, deck metres.
                    if (Deck.Boat==Boat.Northbound) down.Y=NorthboundHull.Fore; // It goes back to its rack from the strip under the foredeck's edge too.
                    if (Deck.Supported(down)) {Line=default;return;}
                    // fell: where it came down. wet: the open water the shore code finds for it. Past 32 m it comes back by itself.
                    V fell=Line.Point,wet=InletShore.Water(fell,BuyerQuay);
                    Line.State=V.Distance(fell,end)>32?RingMode.Returning:RingMode.Floating;
                    // Come down on a pier, shore or island, it would float underneath or come out on the far side, out of the swimmer's reach.
                    // Draw it toward the ladder to the first open water. With open water within half a metre
                    // on the ladder's side, Water below moves it enough. On the far side it can hang there, hauled in and put back every tick.
                    if(!InletShore.Open(fell,BuyerQuay,0) && !(InletShore.Open(wet,BuyerQuay) && V.Distance(fell,wet)<.5f && V.Dot(wet-fell,end-wet)>=0))
                        for(int i=1;i<=100 && !InletShore.Open(Line.Point,BuyerQuay);i++)Line.Point=V.Lerp(fell,end,i/100f); // At most .32 m a step.
                }
            }
            bool attached=Line.State==RingMode.Attached;
            float side=Deck.Pick(2.74f,3.81f,5.05f);      // Metres from her middle at which the ring clears her side.
            // Hauled along her side, the ring passes between her and the quay, or it would hang on the corner of the quay.
            // Further ahead than half a metre past her bow it keeps clear of the land.
            bool Beside(){V q=f.Local(Line.Point);return attached && q.Z>Deck.Ladder.Z && q.Z<Deck.Pick(7.65f,10.1f,17.9f) && MathF.Abs(q.X)<side+.5f;}
            if (pull || Line.State==RingMode.Returning)
            {
                // The line comes in at the same speed past the boat, whatever way she has on. Hauled only through the water, a ring astern of the Blue Heron at full speed hardly came nearer.
                V gone=tickHull is Frame was?end-was.World(Deck.Ladder):V.Zero; // How far the ladder went in this tick.
                gone.Y=0;Line.Point+=gone;
            }
            float d=V.Distance(Line.Point,end);
            if (!attached && (d>32 || pull)) Line.State=RingMode.Returning;
            if (Line.State==RingMode.Flying) return;
            if (pull || d>30 || Line.State==RingMode.Returning)
            {
                float distance=MathF.Max(5.6f*Motor.Dt,d-30);
                Line.Point=V.Lerp(Line.Point,end,MathF.Min(1,distance/MathF.Max(.01f,d)));
            }
            if (!Beside()) Line.Point=InletShore.Water(Line.Point,BuyerQuay);
            Line.Point.Y=sea.Height(Line.Point)+.09f;
            V delta=Line.Point-end; delta.Y=0;
            if (attached)
            {
                int i=Find(Line.User);
                if (i<0) {Line=default;return;}
                ref Sailor s=ref Crew[i];
                if (delta.Length()<1.15f && pull) { BeginClimb(ref s); Line=default; return; }
                // Route the tether around the nearest side until it is level with the stern ladder, then pull it in. The limit
                // must stay ahead of the ladder, or the ring is thrown back out to the side on its way there.
                V local=f.Local(Line.Point);
                if (local.Z > Deck.Ladder.Z+.1f && pull)
                {
                    // On its way across behind her stern. She pushes it along when she goes astern, so it isn't sent out to the side again.
                    if (local.Z<Deck.Ladder.Z+1 && MathF.Abs(local.X)<side-.12f) local.Z=Deck.Ladder.Z; // .12: one tick's pull is .112 m.
                    else
                    {
                        local.X=(local.X<0 ? -1:1)*MathF.Max(MathF.Abs(local.X),side);
                        local.Z-=.09f;
                    }
                    Line.Point=f.World(local); Line.Point.Y=sea.Height(Line.Point)+.09f;
                }
                if (!Beside()) Line.Point=InletShore.Water(Line.Point,BuyerQuay);
                s.Pos=InletShore.Swimmer(Motor.OutsideHull(Line.Point-V.UnitY*1.3f,f),f,BuyerQuay);
            }
            else if (Line.State==RingMode.Returning && delta.Length()<1.1f) Line=default;
        }
    }
}
