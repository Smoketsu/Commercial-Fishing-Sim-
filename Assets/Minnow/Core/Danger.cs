using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum Loss : byte { None, Flood, Wipe }
    public enum SafetyAction : byte { PumpOn, PumpOff, TakePatch, Signal, HoldCourse, ReleaseCourse }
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
        public void Step()
        {
            if(Sunk) return;
            if(Open(Port)) Left+=2;
            if(Open(Starboard)) Right+=2;
            if(Pump!=0)
            {
                // Draw from the heavier side first and alternate at equality.
                for(int i=0;i<3 && Total>0;i++)
                    if(Left>=Right) Left--;else Right--;
            }
            if(Total<5000) Critical=0;
            else Critical++;
        }
    }

    // The host schedules a single front per day. Visual wave phases never
    // decide damage. Positive ticks count down to the crest, negative count away.
    public struct Danger
    {
        public const int Warning=1250, Exposure=1750, Seal=150, Cooldown=400, Visible=200;
        public Bilge Water;
        public int Until;
        public short Course;
        public byte Enabled,FromEast,Auto,Hauling;
        public Loss End;
        public int Bearing=>FromEast==1 ? 90:270;
        public bool Alert=>Enabled!=0 && Until>0 && Until<=Warning;
        public bool Storm=>Enabled!=0 && Until<=0 && Until>-2250;
        public bool Easing=>Enabled!=0 && Until<=-2250 && Until>-2750;
        public static Danger Start(int seed,bool drill=false)=>new Danger{
            Enabled=1,Until=drill ? Warning:50*(625+(int)((uint)seed%121)),FromEast=(byte)(seed&1)};
        public static V Seam(int side)=>new V(side==Bilge.Port ? -1.78f:1.78f,0,-1.67f);
        public static int Nearby(V p)=>V.DistanceSquared(p,Seam(Bilge.Port))<.95f ? Bilge.Port:
            V.DistanceSquared(p,Seam(Bilge.Starboard))<.95f ? Bilge.Starboard:0;
        public static bool AtLocker(V p)=>V.DistanceSquared(p,Deck.Hatch)<=.88f*.88f;
        public static float Delta(float target,float actual)=>(target-actual+540)%360-180;
        public static bool Wet(Mode mode)=>mode==Mode.Swim || mode==Mode.Towed;
        public static bool InCabin(V p)=>p.Z>1 && MathF.Abs(p.X)<1.36f;
    }

    public sealed partial class Watch
    {
        public Danger Risk;
        public int Living
        {
            get
            {
                int n=0;
                foreach(var s in Crew) if(s.Id!=0 && s.Mode!=Mode.Ghost) n++;
                return n;
            }
        }
        public bool Safety(ulong id,SafetyAction action,int revision,Frame hull)
        {
            int i=Find(id);
            if(id==0 || i<0 || Risk.Enabled==0 || Risk.End!=Loss.None) return false;
            ref var s=ref Crew[i];
            if(s.Revision!=revision) return false;
            if(s.Mode==Mode.Ghost)
            {
                if(action!=SafetyAction.Signal || s.SignalTicks!=0) return false;
                int side=Danger.Nearby(s.Pos);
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
                    if(s.Patch!=0 || Risk.Water.Holes==0) return false;
                    s.Patch=1;return true;
                default:return false;
            }
        }

        void Impact(Frame f)
        {
            float angle=Danger.Delta(Risk.Bearing,f.Heading);
            bool severe=MathF.Abs(angle)>45 && Harbor.Speed(f)>5;
            int first=angle<0 ? Bilge.Port:Bilge.Starboard;
            Risk.Water.Holes|=(byte)(severe ? 3:first);
            var impulse=new V(-MathF.Sin(angle*.017453293f),0,-MathF.Cos(angle*.017453293f));
            if(Box.Mode==ToteMode.Deck) Box.Velocity+=impulse*(severe ? 6:3);
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id==0 || s.Mode!=Mode.Deck || s.Braced!=0 || s.Protected!=0 || Danger.InCabin(s.Pos)) continue;
                Release(s.Id);
                if(severe)
                {
                    s.Mode=Mode.Stagger;s.Velocity=impulse*(Equipped(i,Gear.Boots) ? 4.32f:5.4f);s.Revision++;
                }
                else s.KnockDown();
            }
        }

        void Work(ref Sailor s,Command cmd)
        {
            int side=Danger.Nearby(s.Pos);
            if(s.Patch==0 || side==0 || !Risk.Water.Open(side) || !cmd.Has(Buttons.Work) ||
                s.Braced==0 || !CrewRules.Available(s,Box.Owner,Line.User) || Fishing.Busy(s.Id))
            {s.Repair=0;return;}
            if(++s.Repair<Danger.Seal) return;
            Duties[Find(s.Id)]?.Credit(Contribution.Repair);
            Assist(side==Bilge.Port ? Signal.Port:Signal.Starboard);
            Risk.Water.Holes&=(byte)~side;
            s.Repair=s.Patch=0;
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

        void StepDanger(Command[] inputs,Frame frame,bool pull)
        {
            if(Risk.Enabled==0 || Risk.End!=Loss.None) return;
            CheckLoad();
            if(--Risk.Until==0) Impact(frame);
            Risk.Hauling=(byte)(pull && Line.State==RingMode.Attached ? 1:0);
            bool occupied=false;
            for(int i=0;i<Crew.Length;i++)
            {
                ref var s=ref Crew[i];
                if(s.Id==0) continue;
                occupied=true;
                if(s.Mode==Mode.Ghost)
                {
                    if(s.SignalTicks>0 && --s.SignalTicks<=Danger.Cooldown-Danger.Visible) s.Mark=Signal.None;
                    continue;
                }
                Work(ref s,inputs[i]);
                if(!Danger.Wet(s.Mode)) {s.Exposed=0;continue;}
                if(s.Mode==Mode.Towed && Risk.Hauling!=0 && Line.User==s.Id) continue;
                if(++s.Exposed<ExposureLimit(i)) continue;
                Release(s.Id);
                s.Board(Deck.Spawn(i));s.Mode=Mode.Ghost;s.Patch=s.Repair=0;
            }
            int live=Living;
            int helm=Pilot==0 ? -1:Find(Pilot);
            if(live!=1 || (helm>=0 && MathF.Abs(inputs[helm].X)>.05f)) Risk.Auto=0;
            if(Risk.Auto!=0)
                Rudder=Math.Clamp(Danger.Delta(Risk.Course,frame.Heading)*.045f-frame.Angular.Y*1.6f,-1,1);
            Risk.Water.Step();
            if(Risk.Water.Sunk) Risk.End=Loss.Flood;
            else if(occupied && live==0) Risk.End=Loss.Wipe;
        }
    }
}
