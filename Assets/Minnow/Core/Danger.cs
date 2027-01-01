using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Wipe, a crew with nobody left alive, no longer happens. It stays because older saves can hold a receipt with it.
    public enum Loss : byte { None, Flood, Wipe }
    public enum SafetyAction : byte { PumpOn, PumpOff, TakePatch, Signal, HoldCourse, ReleaseCourse, CallTow }
    public enum Signal : byte { None, Port, Starboard, Tote }

    // One starter bilge. Integer units are 1/50 of a flood point. Keep the
    // side loads separate even after the holes are closed, until pumped dry.
    public struct Bilge
    {
        public const int Port=1,Starboard=2,Grace=500;
        public int Left,Right;
        public ushort Critical;
        public byte Holes,Pump;
        public int Total=>Left+Right;
        public float Points=>Total/50f;
        public bool Alarm=>Total>=4000;
        public bool Slow=>Total>=2500;
        public bool Sunk=>Critical>=Grace;
        public bool Open(int side)=>(Holes&side)!=0;
        // drain: units the pump takes out in a tick. Refit.Drain has it for a better pump.
        public void Step(int drain=3)
        {
            if(Sunk) return;
            if(Open(Port)) Left+=2;
            if(Open(Starboard)) Right+=2;
            if(Pump!=0)
            {
                // Draw from the heavier side first and alternate at equality.
                for(int i=0;i<drain && Total>0;i++)
                    if(Left>=Right) Left--;else Right--;
            }
            if(Total<5000) Critical=0;
            else Critical++;
        }
    }

    // The host schedules at most one front per day. Visual wave phases never
    // decide damage. The stationary F4 drill keeps its exact countdown.
    public struct Danger
    {
        // Exposure: ticks in the water before the game puts a player back on deck, 35 seconds. Nobody dies.
        public const int Warning=1250, Exposure=1750, Cooldown=400, Visible=200;
        public Bilge Water;
        public int Until;
        public short Course;
        public byte Enabled,FromEast,Auto,Hauling;
        public Loss End;
        public int Bearing=>FromEast==1 ? 90:270;
        // Use the last byte of the existing 24-byte snapshot layout.
        [Flags] enum State : byte { Moving=1, Practice=2, Warn=4, Wet=8, Tail=16, Hit=32, Spent=64 }
        State front;
        public bool Spatial=>(front&State.Moving)!=0;
        public bool Spent=>(front&State.Spent)!=0;
        public bool HitNow=>Spatial ? (front&State.Hit)!=0:Enabled!=0 && Until==0;
        public bool Alert=>Spatial ? (front&State.Warn)!=0:Enabled!=0 && Until>0 && Until<=Warning;
        public bool Storm=>Spatial ? (front&State.Wet)!=0:Enabled!=0 && Until<=0 && Until>-2250;
        public bool Easing=>Spatial ? (front&State.Tail)!=0:Enabled!=0 && Until<=-2250 && Until>-2750;
        public static Danger Start(int seed,bool drill=false)=>new Danger{
            Enabled=1,front=drill ? 0:State.Moving,Until=drill ? Warning:50*(625+(int)((uint)seed%121)),FromEast=(byte)(seed&1)};
        // moving: a squall that comes across the water, or else one that strikes where the boat is in 25 seconds.
        // boat: where the boat is, so that the moving one always starts 440 m east of it. Only X counts.
        public void Practice(bool moving,V boat=default)
        {
            Enabled=1;FromEast=1;
            front=moving ? State.Moving|State.Practice:0;
            Until=moving ? StormFront.PracticeTicks:Warning;
            if(!moving)return;
            var cell=new StormFront(StormFront.PracticeSeed,0); // The practice squall as it passes its path's Point.
            Until+=(int)((cell.Center.X-boat.X)/(cell.Speed*Motor.Dt)); // It moves west, so Speed is below zero.
        }
        public StormFront Plan(int seed)=>Spatial ?
            new StormFront((front&State.Practice)!=0 ? StormFront.PracticeSeed:seed,Until):default;
        public void Advance(int seed,Frame hull)
        {
            Until--;
            if(!Spatial)return;
            front&=State.Moving|State.Practice|State.Spent;
            var cell=Plan(seed);
            if(!cell.Active)return;
            var p=hull.Origin;
            if(cell.Rain(p)>.05f)front|=State.Wet;
            else if((p.X-cell.Center.X)*cell.Speed<0 && cell.Swell(p)>.08f)front|=State.Tail;
            if(Spent)return;
            if(cell.Dangerous(p))front|=State.Hit|State.Spent;
            else if(cell.Eta(hull)<=Warning*Motor.Dt)front|=State.Warn;
        }
        public static V Seam(int side)=>side==Bilge.Port ? Deck.Pick(new V(-1.78f,0,-1.67f),HeronHull.PortSeam,NorthboundHull.PortSeam):
            Deck.Pick(new V(1.78f,0,-1.67f),HeronHull.StarboardSeam,NorthboundHull.StarboardSeam);
        public static int Nearby(V p)=>V.DistanceSquared(p,Seam(Bilge.Port))<.95f ? Bilge.Port:
            V.DistanceSquared(p,Seam(Bilge.Starboard))<.95f ? Bilge.Starboard:0;
        public static bool AtLocker(V p)=>V.DistanceSquared(p,Deck.Hatch)<=.88f*.88f;
        public static float Delta(float target,float actual)=>(target-actual+540)%360-180;
        public static bool Wet(Mode mode)=>mode==Mode.Swim || mode==Mode.Towed;
        public static bool InCabin(V p)=>p.Y<Lookout.Top-.1f && (Deck.Boat==Boat.Northbound ? Deck.Indoors(p):Deck.Big ? Deck.InHold(p) || p.Z>3.5f && MathF.Abs(p.X)<2:p.Z>1 && MathF.Abs(p.X)<1.36f); // Not on its roof.
    }

    public sealed partial class Watch
    {
        public Danger Risk;
        // Every player aboard or in the water, without the hired deckhand. Nothing sets Mode.Ghost any more, so the checks for it never apply.
        public int Living
        {
            get
            {
                int n=0;
                foreach(var s in Crew) if(s.Player && s.Mode!=Mode.Ghost) n++;
                return n;
            }
        }
        public bool Safety(ulong id,SafetyAction action,int revision,Frame hull)
        {
            int i=Find(id);
            if(id==0 || i<0) return false;
            // Practice without danger can still run aground.
            if(action==SafetyAction.CallTow) return Risk.End==Loss.None && Crew[i].Revision==revision && CallTow(Crew[i],hull);
            if(Risk.Enabled==0 || Risk.End!=Loss.None) return false;
            ref var s=ref Crew[i];
            if(s.Revision!=revision) return false;
            if(s.Mode==Mode.Ghost)
            {
                if(action!=SafetyAction.Signal || s.SignalTicks!=0) return false;
                // A ghost floats at main deck height. Let it point at a seam in the hold from above.
                int side=Danger.Nearby(new V(s.Pos.X,Danger.Seam(Bilge.Port).Y,s.Pos.Z));
                if(side!=0 && Risk.Water.Open(side)) s.Mark=side==Bilge.Port ? Signal.Port:Signal.Starboard;
                else if(Box.Mode==ToteMode.Deck && V.DistanceSquared(s.Pos,Box.Point)<2.25f) s.Mark=Signal.Tote;
                else return false;
                s.SignalTicks=Danger.Cooldown;
                return true;
            }
            if(s.Mode==Mode.Helm && Pilot==id && (action==SafetyAction.HoldCourse || action==SafetyAction.ReleaseCourse))
            {
                if(action==SafetyAction.HoldCourse && (Living!=1 || Risk.Auto!=0)) return false;
                Risk.Auto=(byte)(action==SafetyAction.HoldCourse ? 1:0);
                Risk.Course=(short)MathF.Round(hull.Heading);
                return true;
            }
            if(!HatchOpen || !Danger.AtLocker(s.Pos) || Fishing.Busy(id) ||
                !CrewRules.Available(s,Box.Owner,Line.User)) return false;
            switch(action)
            {
                case SafetyAction.PumpOn:Risk.Water.Pump=1;return true;
                case SafetyAction.PumpOff:Risk.Water.Pump=0;return true;
                case SafetyAction.TakePatch:
                    if(s.Patch!=0 || !Readings.Bare(Risk.Water)) return false;
                    s.Patch=1;return true;
                default:return false;
            }
        }

        void Impact(Frame f)
        {
            float angle=Danger.Delta(Risk.Bearing,f.Heading);
            bool severe=MathF.Abs(angle)>45 && Harbor.Speed(f)>5;
            // A crew that turned into it or slowed down keeps a dry hull.
            if(severe) Risk.Water.Holes=3;
            var impulse=new V(-MathF.Sin(angle*.017453293f),0,-MathF.Cos(angle*.017453293f));
            if(Box.Mode==ToteMode.Deck) Box.Velocity+=impulse*(severe ? 6:3);
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id!=0 && s.Mode==Mode.Trail) s.Board(s.Pos); // The line is gone.
                if(s.Id!=0 && s.Mode==Mode.Lookout) s.Board(Lookout.Foot); // Washed off the roof, and hit like anyone on deck.
                if(s.Id!=0 && s.Mode==Mode.InPot) s.Board(NorthboundHull.Sorting); // Washed out of the pot.
                if(s.Id==0 || s.Mode!=Mode.Deck || s.Braced!=0 || s.Protected!=0 || Danger.InCabin(s.Pos)) continue;
                Release(s.Id);
                if(severe)
                {
                    s.Mode=Mode.Stagger;s.Velocity=impulse*(5.4f*(Duties[i]?.Skills.Shove??1));s.Revision++;
                }
                else s.KnockDown();
            }
        }

        // Only a fast, approaching deck load can clip ankles. A held item
        // and a static overlap are harmless. Slow the tote on first contact.
        void CheckLoad()
        {
            if(Box.Mode!=ToteMode.Deck || Box.Velocity.LengthSquared()<4) return;
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id==0 || s.Mode!=Mode.Deck || s.Protected!=0 || s.Braced!=0) continue;
                var delta=Fishery.Flat(s.Pos-Box.Point);
                if(delta.LengthSquared()>.53f*.53f || V.Dot(delta,Box.Velocity)<=0) continue;
                Release(s.Id);
                s.KnockDown();
                Box.Velocity*=.25f;
                return;
            }
        }

        // Puts anyone who has been in the water too long back on deck, also when alone or left behind by the boat.
        // Runs on every trip, with or without danger. pull: someone at the ring rack is hauling the line in.
        void StepOverboard(bool pull)
        {
            Risk.Hauling=(byte)(pull && Line.State==RingMode.Attached ? 1:0);
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id==0) continue;
                if(!Danger.Wet(s.Mode)) {s.Exposed=0;continue;}
                if(s.Mode==Mode.Towed && Risk.Hauling!=0 && Line.User==s.Id) continue; // A crewmate is pulling them in.
                if(++s.Exposed<ExposureLimit(i) || Kraken.Carries) continue; // Not while she is thrown, or the throw would take them again.
                Release(s.Id);
                s.Board(Deck.Spawn(i));s.Patch=s.Repair=0;s.Exposed=0;
            }
        }

        void StepDanger(Command[] inputs,Frame frame,bool pull)
        {
            StepOverboard(pull);
            if(Risk.Enabled==0 || Risk.End!=Loss.None) return;
            CheckLoad();
            Risk.Advance(Fishing.TripSeed,frame);
            if(Risk.HitNow && !Kraken.Carries) Impact(frame); // Thrown through a squall, she flies over its wave. That squall is spent.
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id==0) continue;
                if(s.Mode==Mode.Ghost)
                {
                    if(s.SignalTicks>0 && --s.SignalTicks<=Danger.Cooldown-Danger.Visible) s.Mark=Signal.None;
                    continue;
                }
                Work(i,inputs[i]);
            }
            StepPlates();
            int helm=Pilot==0 ? -1:Find(Pilot);
            if(Living!=1 || (helm>=0 && MathF.Abs(inputs[helm].X)>.05f)) Risk.Auto=0;
            if(Risk.Auto!=0)
                Rudder=Math.Clamp(Danger.Delta(Risk.Course,frame.Heading)*.045f-frame.Angular.Y*1.6f,-1,1);
            Risk.Water.Step(Refit.Drain);
            if(Risk.Water.Sunk) Risk.End=Loss.Flood;
        }
    }
}
