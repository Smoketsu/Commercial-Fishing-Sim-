using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum ToteMode : byte { Deck, Held, Flight, Floating }
    public enum ToteAction : byte { Take, Drop, Throw }

    // One physical object. Deck and Held store local coordinates. Flight and Floating use world space.
    public struct Tote
    {
        public const float Radius=.28f, HalfHeight=.185f;
        public static V Home=>Deck.Pick(new V(1.8f,HalfHeight,-.38f),HeronHull.ToteHome,NorthboundHull.ToteHome);
        public static Tote Initial => new Tote{Point=Home,Revision=1};
        public ulong Owner;
        public int Revision;
        public V Point, Velocity;
        public ToteMode Mode; // Last, so that the struct has no gap before Owner. The boxes in CatchHold use the 8 bytes of the snapshot that this saves.
        public bool OnHull => Mode==ToteMode.Deck || Mode==ToteMode.Held;
        public V World(Frame f) => OnHull ? f.World(Point) : Point;

        // The tote between two updates, a and b. hull: the boat as drawn between them. later: the boat of b.
        // share: how far from a to b. Above 1 while the next update is late, and the tote then waits at b. seconds: from a to b.
        // left: if it was let go between them, the seconds until b is on screen. It is then at b's place on the drawn boat, and ToteLook draws the way there if it came from the hands on screen. Otherwise 0.
        public static Tote Blend(Tote a,Tote b,Frame hull,Frame later,float share,float seconds,out float left)
        {
            left=0;
            if (a.Revision==b.Revision) b.Point=V.Lerp(a.Point,b.Point,Math.Min(share,1));
            else if (a.OnHull && b.Mode==ToteMode.Flight && b.Revision==a.Revision+1 && share<1)
            {
                left=(1-share)*seconds;
                b.Point=hull.World(later.Local(b.Point));
            }
            // It comes down between them: it flies on to where b has it, and is down once b is on screen.
            else if (a.Mode==ToteMode.Flight && b.Mode!=ToteMode.Held && b.Revision==a.Revision+1 && share<1)
            {
                a.Point=V.Lerp(a.Point,b.World(later),share);
                return a;
            }
            return b;
        }

        // Puts it back home. 3: no landing or letting go takes that step, so that the picture shows it there at once.
        public void Restore()
        {
            int next=Revision+3;
            this=Initial;
            Revision=next;
        }

        const float Stride=.074f, Close=.24f, High=.25f;         // Metres: one step of Hand's reach, the nearest Rest puts the middle, and the most it lifts.
        const int Steps=10;                                      // Steps in a full reach.

        // Where the host holds it. It is what collisions, a drop and a throw go by.
        public static V Hand(Sailor s,int cargo)=>
            Reach(s.Pos+V.UnitY*Height(s),Motor.Wish(new Command{Yaw=s.Yaw,Z=1}),cargo,out _);
        static float Height(Sailor s)=>s.Duck==1 ? .57f : 1.05f; // Of its middle above their feet, metres.
        // As far as it can go from a point before it meets something. from: its middle there, deck metres. way: level, length 1. steps: how many it took.
        static V Reach(V from,V way,int cargo,out int steps)
        {
            // Shorten reach when facing a wall. Never place the box on the far side.
            for(steps=0;steps<Steps;steps++)
            {
                V p=from+way*Stride;
                if (Solid(p,cargo)) break;
                from=p;
            }
            return from;
        }
        // Where it is drawn in somebody's hands. Hand pulls it into the body and head of whoever stands close to something. Here they
        // hold it out over a rail or another low thing instead, and in front of anything taller they hug it below the chin.
        // shoulder: how high this body's shoulders are, metres above its feet. lift: how far it is raised over a rail, metres.
        // shortcut: up to .24 m of it is inside a tall wall they press against, until people keep their distance while they carry.
        public static V Rest(Sailor s,int cargo,float shoulder,out float lift)
        {
            V way=Motor.Wish(new Command{Yaw=s.Yaw,Z=1}),near=s.Pos+V.UnitY*Height(s);
            V held=Reach(near,way,cargo,out int reach);          // The same as Hand.
            lift=0;
            if(reach==Steps)return held;
            for(int i=1;i<=5;i++)
            {
                lift=High*i/5;
                V over=Reach(near+V.UnitY*lift,way,cargo,out int steps);
                if(steps==Steps)return over;
            }
            lift=0;
            return new V(near.X,MathF.Min(near.Y,s.Pos.Y+shoulder-HalfHeight),near.Z)+way*MathF.Max(Close,Stride*reach);
        }

        public bool CanTake(Sailor s,int cargo,Ring ring)
        {
            if (s.Id==0 || s.Partner!=0 || s.Mode!=Minnow.Mode.Deck || ring.User==s.Id || Mode!=ToteMode.Deck || Owner!=0) return false;
            V delta=Point-s.Pos;
            if (MathF.Abs(delta.Y)>2.1f) return false; // On another floor.
            delta.Y=0;
            if (delta.LengthSquared()>1.6f*1.6f) return false;
            // A loose tote underfoot can always be picked up. Otherwise face it.
            V look=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            if (delta.LengthSquared()>.32f*.32f && V.Dot(delta,look)<.57f*delta.Length()) return false;
            for(int i=1;i<12;i++)
            {
                V p=V.Lerp(s.Pos+V.UnitY*.72f,Point,i/12f);
                if (Deck.Blocked(p-V.UnitY*.04f,.08f,cargo,.04f) && !Room(p,cargo)) return false;
            }
            return true;
        }

        public bool Request(ToteAction action,int expected,Sailor s,Frame hull,int cargo,Ring ring)
        {
            if (expected!=Revision || s.Mode!=Minnow.Mode.Deck || s.Id==0) return false;
            if (action==ToteAction.Take)
            {
                if (!CanTake(s,cargo,ring)) return false;
                Owner=s.Id; Mode=ToteMode.Held; Revision++;
                Point=Hand(s,cargo); Velocity=V.Zero;
                return true;
            }
            if (Owner!=s.Id || Mode!=ToteMode.Held || (action!=ToteAction.Drop && action!=ToteAction.Throw))
                return false;
            V impulse=V.Zero;
            if (action==ToteAction.Throw)
            {
                float angle=Math.Clamp(-s.Pitch+13,-32,57)*MathF.PI/180;
                var forward=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
                impulse=7.4f*(forward*MathF.Cos(angle)+V.UnitY*MathF.Sin(angle));
            }
            Point=Hand(s,cargo);                                 // s may face another way than when it was last stepped.
            Release(hull,impulse);
            return true;
        }
        public void Release(Frame hull,V impulse)
        {
            if (Mode!=ToteMode.Held) return;
            Point=hull.World(Point);
            Velocity=hull.At(Point)+hull.Direction(Velocity+impulse);
            Mode=ToteMode.Flight; Owner=0; Revision++;
        }

        // p: middle of the tote, deck metres. cargo: side of the shifted weight.
        // Below the deck of a big boat there are no blocks for the sides and machines, so there only the deck map counts.
        static bool Solid(V p,int cargo) =>
            (Deck.Big && p.Y<-.1f && Deck.Supported(p) || Deck.InHold(p) || Deck.Boat==Boat.BlueHeron && HeronHull.Beside(p) || Deck.Blocked(p-V.UnitY*HalfHeight,HalfHeight*2,cargo,Radius)) && !Room(p,cargo);

        // Is p in the space of a person who could stand there? A tote is wider than a person and the blocks are coarser than
        // the deck map, so without this a tote let go close to a fitting is inside a block on every side and hangs in the air.
        static bool Room(V p,int cargo)
        {
            float height=Deck.Big ? 1.78f : 1.16f; // Standing. On the Tin Minnow people also duck under things.
            for(float down=0;down<height;down+=.6f) // Looking from lower down finds the deck under a flight of stairs.
            {
                var feet=new V(p.X,Deck.Floor(p-V.UnitY*down),p.Z);
                if (p.Y>feet.Y && (p.Y<feet.Y+height || Deck.InHold(p)) && Deck.Supported(feet) && !Deck.Blocked(feet,height,cargo)) return true;
            }
            return false;
        }

        public bool Obstructs(int slot, Frame f)
        {
            if (slot==0 || Mode==ToteMode.Floating) return false;
            V p=V.Abs((OnHull ? Point : f.Local(Point))-Deck.Cargo(slot));
            return p.X<.46f+Radius && p.Z<.46f+Radius && p.Y<.4f+HalfHeight;
        }

        public void Step(Frame old,Frame hull,ISea sea,int cargo,int steady=0)
        {
            if (Mode==ToteMode.Held) return;
            if (Mode==ToteMode.Floating)
            {
                Velocity*=.975f;
                Point=Motor.OutsideHull(Point+Velocity*Motor.Dt,hull);
                Point.Y=sea.Height(Point)+.085f;
                return;
            }
            if (Mode==ToteMode.Deck)
            {
                // Static friction holds through ordinary motion. Incline and hull acceleration
                // can overcome it. Use the same local point on successive hull poses.
                V acceleration=(hull.At(hull.World(Point))-old.At(old.World(Point)))/Motor.Dt;
                V g=V.Transform(-9.81f*V.UnitY-acceleration,System.Numerics.Quaternion.Conjugate(hull.Rotation));
                float normal=Math.Clamp(-g.Y,1,20);
                g.Y=0;
                if (Velocity.LengthSquared()<.0004f && g.Length()<=.35f*normal) {Velocity=V.Zero;return;}
                Velocity+=g*Motor.Dt;
                float speed=Velocity.Length();
                if (speed>0) Velocity*=Math.Clamp(speed-.26f*normal*Motor.Dt,0,6)/speed;
                V next=Point+Velocity*Motor.Dt*(1-.06f*steady);
                MoveAlongDeck(ref next,cargo);
                if (Deck.Big && Deck.Supported(next)) next.Y=Deck.Floor(next)+HalfHeight; // Past the edge there is no floor. It falls from the height it slid at.
                Point=next;
                if (Deck.Supported(Point)) return;
                Point=hull.World(Point);
                Velocity=hull.At(Point)+hull.Direction(Velocity);
                Mode=ToteMode.Flight; Revision++;
                return;
            }

            Velocity.Y-=9.81f*Motor.Dt;
            V start=old.Local(Point);
            V end=hull.Local(Point+Velocity*Motor.Dt);
            int count=Math.Clamp((int)MathF.Ceiling(V.Distance(start,end)/.05f),1,128);
            V step=(end-start)/count;
            const float skin=.002f; // Metres. Rounding between world and deck can put a tote that touches something just inside it, where no way is open. This frees it.
            if (Solid(start,cargo))
                foreach(var way in Motor.Out)
                    if (!Solid(start+way*skin,cargo)) {start+=way*skin;break;}
            V p=start;
            V rel=V.Transform(Velocity-hull.At(Point),System.Numerics.Quaternion.Conjugate(hull.Rotation));
            bool contact=false;
            for(int i=0;i<count;i++)
            {
                V x=p+step.X*V.UnitX;
                if (Solid(x,cargo)) {rel.X*=-.28f;step.X=0;contact=true;} else p=x;
                V z=p+step.Z*V.UnitZ;
                if (Solid(z,cargo)) {rel.Z*=-.28f;step.Z=0;contact=true;} else p=z;
                V y=p+step.Y*V.UnitY;
                float rest=Deck.Floor(p)+HalfHeight; // Height of the tote's middle when it stands here.
                // It also lands from a little below: over an open stairwell it lies on the deck plate, 3 cm low, and it can slide against a step.
                // Thrown up a stairway, its middle can come to just above the deck with the plate under it. Then it lies there too, instead of hanging in the plate.
                if (step.Y<0 && y.Y<=rest && (p.Y>=rest-(Deck.Big?.05f:0) || rest!=HalfHeight && p.Y>rest-.7f || p.Y>=rest-HalfHeight && Solid(y,cargo)) && Deck.Supported(p))
                {
                    Point=new V(p.X,rest,p.Z);
                    Velocity=new V(rel.X,0,rel.Z)*.52f;
                    Mode=ToteMode.Deck; Revision++;
                    return;
                }
                if (Solid(y,cargo))
                {
                    // Deflect from the roof, rails and fittings. A vertical impact needs
                    // a small sideways kick to avoid hovering indefinitely on a flat top.
                    if (step.Y<0 && rel.X*rel.X+rel.Z*rel.Z<.64f)
                    {
                        rel.X=p.X<0==Deck.Supported(p) ? .85f : -.85f; // Toward the middle, or off a ledge outside the rail.
                        rel.Z=p.Z>0 ? -.7f : .7f;
                    }
                    rel.Y*=-.2f; step.Y=0; contact=true;
                }
                else p=y;
            }
            Point=hull.World(p);
            if (contact) Velocity=hull.At(Point)+hull.Direction(rel);
            if ((!Deck.Supported(p) || !Deck.Big && p.Y<-.1f) && !Deck.InHold(p) && Point.Y<=sea.Height(Point)+.085f)
            {
                Mode=ToteMode.Floating; Revision++;
                Velocity.Y=0; Velocity*=.34f;
                Point.Y=sea.Height(Point)+.085f;
            }
        }

        void MoveAlongDeck(ref V next,int cargo)
        {
            if (Solid(new V(next.X,Point.Y,Point.Z),cargo)) {next.X=Point.X;Velocity.X*=-.18f;}
            if (Solid(next,cargo)) {next.Z=Point.Z;Velocity.Z*=-.18f;}
        }
    }
}
