using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum Mode : byte { Deck, Air, Swim, Climbing, Helm, Towed }
    [Flags] public enum Buttons : byte { Sprint=1, Duck=2, Jump=4, Brace=8, Reel=16 }
    public struct Command
    {
        public int Seq;
        public float X, Z, Yaw, Pitch;
        public Buttons Keys;
        public bool Has(Buttons key) => (Keys & key)!=0;
        public bool Valid => Seq>0 && MathF.Abs(X)<=1 && MathF.Abs(Z)<=1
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
        public bool Local => Mode==Mode.Deck || Mode==Mode.Helm || Mode==Mode.Climbing;
        public V World(Frame frame) => Local ? frame.World(Pos) : Pos;
        public float Height => Duck==1 ? 1.16f : 1.78f;
        public void Board(V point)
        {
            Pos = point; Mode = Mode.Deck; Velocity = V.Zero; Braced = Duck = 0; Progress = 0;
        }
    }

    public interface ISea { float Height(V world); }

    public static class Motor
    {
        public const float Dt = .02f;
        public static V Wish(Command input)
        {
            float a = input.Yaw * .017453293f;
            V v = new V(input.X*MathF.Cos(a)+input.Z*MathF.Sin(a),0,
                input.Z*MathF.Cos(a)-input.X*MathF.Sin(a));
            return v.LengthSquared()>1 ? V.Normalize(v) : v;
        }

        public static void Step(ref Sailor s, Command input, Frame previous, Frame now, ISea sea, int cargo, bool carrying=false)
        {
            s.Yaw = input.Yaw; s.Pitch = input.Pitch;
            if (s.Mode==Mode.Helm || s.Mode==Mode.Towed) return;
            if (s.Mode==Mode.Climbing)
            {
                s.Progress = MathF.Min(1,s.Progress+Dt/1.25f);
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
                s.Duck = (byte)(input.Has(Buttons.Duck)||Deck.Blocked(s.Pos,1.78f,cargo) ? 1 : 0);
                float speed = s.Braced==1 ? 0 : s.Duck==1 ? 1.95f : input.Has(Buttons.Sprint) ? 5.6f : 3.35f;
                if (carrying) speed*=.72f;
                V before = s.Pos;
                MoveXZ(ref s.Pos,wish*speed*Dt,s.Height,cargo);
                bool jump = input.Has(Buttons.Jump) && s.Braced==0 && s.Duck==0;
                if (!jump && Deck.Supported(s.Pos)) return;
                V relative = (s.Pos-before)/Dt;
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
                MoveXZ(ref p,step,s.Height,cargo);
                if (p.Y>=0 && p.Y+step.Y<=0 && Deck.Supported(p))
                {
                    p.Y=0;
                    s.Board(p);
                    return;
                }
                V next = p + V.UnitY*step.Y;
                if (Deck.Blocked(next,s.Height,cargo))
                {
                    // A falling jumper on a rail or chest must not stick forever.
                    if (step.Y<0 && !Deck.Blocked(p,s.Height,cargo))
                    {
                        V safe = new V(p.X,0,p.Z);
                        if (FindFooting(ref safe,cargo)) { s.Board(safe); return; }
                    }
                    s.Velocity.Y = MathF.Min(0,s.Velocity.Y);
                }
                else p = next;
            }
            s.Pos = now.World(p);
            if ((!Deck.Supported(p) || p.Y<-.12f) && s.Pos.Y <= sea.Height(s.Pos)-.32f)
            {
                s.Mode=Mode.Swim; s.Duck=0; s.Pos=OutsideHull(s.Pos,now);
                s.Velocity*=.45f;
            }
        }

        static bool FindFooting(ref V p,int cargo)
        {
            for(int i=0;i<=12;i++)
                for(int j=0;j<12;j++)
                {
                    V q = p + new V(MathF.Cos(j*.523599f),0,MathF.Sin(j*.523599f))*(i*.1f);
                    if (Deck.Supported(q) && !Deck.Blocked(q,1.78f,cargo)) {p=q;return true;}
                }
            return false;
        }

        static void MoveXZ(ref V p,V delta,float height,int cargo)
        {
            V next = p + V.UnitX*delta.X;
            if (!Deck.Blocked(next,height,cargo)) p=next;
            next = p + V.UnitZ*delta.Z;
            if (!Deck.Blocked(next,height,cargo)) p=next;
        }

        public static V OutsideHull(V p,Frame frame)
        {
            V q = frame.Local(p);
            float dx = Deck.Width/2+.32f-MathF.Abs(q.X), dz = Deck.Length/2+.32f-MathF.Abs(q.Z);
            if (dx<=0 || dz<=0) return p;
            if (dx<dz) q.X+=q.X<0 ? -dx : dx;
            else q.Z+=q.Z<0 ? -dz : dz;
            return frame.World(q);
        }
    }
}
