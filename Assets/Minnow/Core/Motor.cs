using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum Mode : byte { Deck, Air, Swim, Climbing, Helm, Towed, Stagger, Down, Held, Ghost }
    [Flags] public enum Buttons : byte { Sprint=1, Duck=2, Jump=4, Brace=8, Reel=16, Grip=32, Ease=64, Work=128 }
    public struct Command
    {
        public int Seq;
        public float X, Z, Yaw, Pitch;
        public Buttons Keys;
        public byte Panel;
        public bool Has(Buttons key) => (Keys & key)!=0;
        public bool Valid => Panel<=2 && Seq>0 && MathF.Abs(X)<=1 && MathF.Abs(Z)<=1
            && MathF.Abs(Yaw)<=360 && MathF.Abs(Pitch)<=90;
    }

    public struct Sailor
    {
        public ulong Id; // transport client id + 1, zero is an empty slot
        public V Pos, Velocity;
        public Mode Mode;
        public int Ack;
        public float Yaw, Pitch, Progress;
        public byte Duck, Braced;
        // Occupy the two bytes of alignment before Partner. Only Gloves survives a seat release.
        public byte Gloves;
        public HandPose Hands;
        // A grip links exactly two network IDs. Only the passenger has Mode.Held.
        public ulong Partner;
        public int Revision, Gesture;
        public ushort Protected, Recovery;
        public byte Lift, MissingGrip, Rescue, Thrown, ShoveCooldown;
        public byte Patch,Repair;
        public Signal Mark;
        public ushort Exposed,SignalTicks;
        public bool Holding => Partner!=0 && Mode!=Mode.Held;
        public bool Local => Mode==Mode.Ghost || Mode==Mode.Deck || Mode==Mode.Helm || Mode==Mode.Climbing || Mode==Mode.Down || Mode==Mode.Held || Mode==Mode.Stagger;
        public V World(Frame frame) => Local ? frame.World(Pos) : Pos;
        public float Height => Mode==Mode.Down ? .68f : Mode==Mode.Held ? 1.22f : Duck==1 ? 1.16f : 1.78f;
        public void KnockDown()
        {
            Mode=Mode.Down; Recovery=150; Protected=250; Revision++;
            Velocity=V.Zero; Braced=Duck=Thrown=0;
        }
        public void Board(V point)
        {
            Revision++; Recovery=0; Thrown=0;
            Pos = point; Mode = Mode.Deck; Velocity = V.Zero; Braced = Duck = 0; Progress = 0;
        }
    }

    public interface ISea { float Height(V world); }

    public static class Motor
    {
        public const float Dt = .02f;
        public const int ClimbTicks=88; // 1.76 seconds for both manual and ring-assisted boarding.
        public static V Wish(Command input)
        {
            float a = input.Yaw * .017453293f;
            V v = new V(input.X*MathF.Cos(a)+input.Z*MathF.Sin(a),0,
                input.Z*MathF.Cos(a)-input.X*MathF.Sin(a));
            return v.LengthSquared()>1 ? V.Normalize(v) : v;
        }

        public static void Step(ref Sailor s, Command input, Frame previous, Frame now, ISea sea, int cargo, bool carrying=false,bool netRig=false)
        {
            s.Yaw = input.Yaw; s.Pitch = input.Pitch;
            if (s.Protected>0) s.Protected--;
            if (s.ShoveCooldown>0) s.ShoveCooldown--;
            if (s.Mode==Mode.Ghost)
            {
                s.Pos=V.Clamp(s.Pos+Wish(input)*Dt*4,new V(-1.95f,0,-5),new V(1.95f,0,4.2f));
                return;
            }
            if (s.Mode==Mode.Helm || s.Mode==Mode.Towed || s.Mode==Mode.Held) return;
            if (s.Mode==Mode.Down)
            {
                if (s.Recovery==0 || --s.Recovery==0) s.Board(s.Pos);
                return;
            }
            if (s.Mode==Mode.Stagger)
            {
                V before=s.Pos;
                MoveXZ(ref s.Pos,s.Velocity*Dt,1.78f,cargo,netRig);
                if (!Deck.Supported(s.Pos))
                {
                    s.Pos=now.World(s.Pos);
                    s.Velocity=now.At(s.Pos)+now.Direction(s.Velocity);
                    s.Mode=Mode.Air;
                    return;
                }
                if ((s.Pos-before-s.Velocity*Dt).LengthSquared()>.00001f && s.Velocity.Length()>1.85f)
                {
                    s.KnockDown();
                    return;
                }
                s.Velocity*=.94f;
                if (s.Velocity.LengthSquared()<.25f) s.Board(s.Pos);
                return;
            }
            if (s.Mode==Mode.Climbing)
            {
                // Reconstruct the integer step so accumulated round-off cannot add
                // an idle tick at the top on either the host or a predicting guest.
                int tick=(int)MathF.Round(s.Progress*ClimbTicks)+1;
                s.Progress=MathF.Min(1,tick/(float)ClimbTicks);
                V top = new V(0,.15f,-5.85f);
                s.Pos = s.Progress < .65f ? V.Lerp(Deck.Ladder-V.UnitY,top,s.Progress/.65f)
                    : V.Lerp(top,Deck.Landing,(s.Progress-.65f)/.35f);
                if (s.Progress>=1) s.Board(Deck.Landing);
                return;
            }
            V wish = Wish(input);
            if (s.Mode==Mode.Deck)
            {
                s.Braced = (byte)(input.Has(Buttons.Brace) ? 1 : 0);
                s.Duck = (byte)(input.Has(Buttons.Duck)||Obstructed(s.Pos,1.78f,cargo,netRig) ? 1 : 0);
                float speed = s.Braced==1 ? 0 : s.Duck==1 ? 1.95f : input.Has(Buttons.Sprint) ? 5.6f : 3.35f;
                if (s.Holding) speed=MathF.Min(speed,2.15f);
                else if (carrying) speed*=.72f;
                V before = s.Pos;
                MoveXZ(ref s.Pos,wish*speed*Dt,s.Height,cargo,netRig);
                if (s.Holding)
                {
                    if (!Deck.Supported(s.Pos)) s.Pos=before;
                    s.Velocity=(s.Pos-before)/Dt;
                    return;
                }
                bool jump = input.Has(Buttons.Jump) && s.Braced==0 && s.Duck==0;
                // Measure only the accepted deck-space displacement, even on a blocked step.
                V relative = (s.Pos-before)/Dt;
                if (!jump && Deck.Supported(s.Pos))
                {
                    s.Velocity=relative;
                    return;
                }
                s.Pos = now.World(s.Pos);
                s.Velocity = now.At(s.Pos)+now.Direction(relative+(jump ? V.UnitY*5.15f : V.Zero));
                s.Mode = Mode.Air;
                return;
            }
            if (s.Mode==Mode.Swim)
            {
                float surface = sea.Height(s.Pos);
                V target = wish*(input.Has(Buttons.Sprint) ? 3.4f : 2.45f);
                s.Velocity = V.Lerp(s.Velocity,target,.16f);
                s.Velocity.Y = Math.Clamp((surface-1.22f-s.Pos.Y)*9,-5,5);
                s.Pos = OutsideHull(s.Pos+s.Velocity*Dt,now);
                return;
            }

            // Sweep the relative path, including the hull's own motion between fixed ticks.
            V from = previous.Local(s.Pos);
            s.Velocity.Y -= 9.81f*Dt;
            V to = now.Local(s.Pos+s.Velocity*Dt);
            int steps = Math.Clamp((int)MathF.Ceiling(V.Distance(from,to)/.07f),1,128);
            V step = (to-from)/steps;
            V p = from;
            for (int i=0;i<steps;i++)
            {
                MoveXZ(ref p,step,s.Height,cargo,netRig);
                if (p.Y>=0 && p.Y+step.Y<=0 && Deck.Supported(p))
                {
                    p.Y=0;
                    Land(ref s,p,now);
                    return;
                }
                V next = p + V.UnitY*step.Y;
                if (Obstructed(next,s.Height,cargo,netRig))
                {
                    // A falling jumper on a rail or chest must not stick forever.
                    if (step.Y<0 && !Obstructed(p,s.Height,cargo,netRig))
                    {
                        V safe = new V(p.X,0,p.Z);
                        if (FindFooting(ref safe,cargo,netRig)) { Land(ref s,safe,now); return; }
                        // The sealed forepeak is not a walkable platform. Clear its outside edge
                        // even when a vertical throw arrives with no horizontal velocity.
                        if(p.Z>Deck.Length/2)
                        {
                            p.Z=7.8f;
                            s.Velocity=now.At(now.World(p))+now.Direction(V.UnitZ);
                            break;
                        }
                    }
                    s.Velocity.Y = MathF.Min(0,s.Velocity.Y);
                }
                else p = next;
            }
            s.Pos = now.World(p);
            if ((!Deck.Supported(p) || p.Y<-.12f) && s.Pos.Y <= sea.Height(s.Pos)-.32f)
            {
                s.Mode=Mode.Swim; s.Duck=s.Thrown=0; s.Pos=OutsideHull(s.Pos,now);
                s.Velocity*=.45f;
            }
        }

        static void Land(ref Sailor s,V p,Frame hull)
        {
            float impact=V.Dot(hull.At(hull.World(p))-s.Velocity,hull.Direction(V.UnitY));
            bool hard=s.Thrown!=0 || impact>7.4f;
            s.Board(p);
            if (hard) s.KnockDown();
        }

        static bool FindFooting(ref V p,int cargo,bool netRig)
        {
            for(int i=0;i<=12;i++)
                for(int j=0;j<12;j++)
                {
                    V q = p + new V(MathF.Cos(j*.523599f),0,MathF.Sin(j*.523599f))*(i*.1f);
                    if (Deck.Supported(q) && !Obstructed(q,1.78f,cargo,netRig)) {p=q;return true;}
                }
            return false;
        }

        static bool Obstructed(V p,float height,int cargo,bool netRig)=>
            Deck.Blocked(p,height,cargo) || (netRig && NetGear.Blocked(p,height));

        static void MoveXZ(ref V p,V delta,float height,int cargo,bool netRig)
        {
            V next = p + V.UnitX*delta.X;
            if (!Obstructed(next,height,cargo,netRig)) p=next;
            next = p + V.UnitZ*delta.Z;
            if (!Obstructed(next,height,cargo,netRig)) p=next;
        }

        public static V OutsideHull(V p,Frame frame)
        {
            V q = frame.Local(p);
            // Taper clearance toward the waterline at the stem.
            float beam=Deck.Width/2+.32f;
            if(q.Z>5.5f) beam-=MathF.Min(1.9f,(q.Z-5.5f)*1.18f);
            float dx=beam-MathF.Abs(q.X), dz=q.Z>0 ? 7.15f-q.Z : Deck.Length/2+.32f+q.Z;
            if (dx<=0 || dz<=0) return p;
            if (dx<dz) q.X+=q.X<0 ? -dx : dx;
            else q.Z+=q.Z<0 ? -dz : dz;
            return frame.World(q);
        }
    }
}
