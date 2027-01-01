using System;
using V = System.Numerics.Vector3;

namespace Minnow
{
    public enum Mode : byte { Deck, Air, Swim, Climbing, Helm, Towed, Stagger, Down, Held, Ghost, Ashore, Ski, Lookout, Trail, InPot }
    [Flags] public enum Buttons : byte { Sprint=1, Duck=2, Jump=4, Brace=8, Reel=16, Grip=32, Ease=64, Work=128 }
    public struct Command
    {
        public int Seq;
        public float X, Z, Yaw, Pitch;
        // Degrees to add to Yaw and Pitch for the hand on a sorting table only, see SortTable. Walking and the body never use them.
        public float HandYaw, HandPitch;
        public Buttons Keys;
        public byte Panel;
        // Running total of the time the player's screen took to draw the turns of Yaw and Pitch, milliseconds. Starts over at 65,536.
        // A total, so a command that is lost or skipped loses no time. Only SortTable uses it.
        public ushort Drawn;
        // How often this player has pressed the left button since their game started, plus 1, see WinchMouse. The winch tells one press from the next by it, also when the inputs
        // between them were lost, see NetGear. 0 for a script, which sets Keys without a mouse.
        public int Press;
        public bool Has(Buttons key) => (Keys & key)!=0;
        // Panel: 0 nothing, 1 monitor, 2 pot hook, Plate.First on a bolt, Weed.Hook on the intake hook's angle, Tuning.Panel tuning the engine.
        public bool Valid => (Panel<Plate.First+Plate.Bolts || Panel>=Weed.Hook && Panel<=Weed.Hook+Weed.Steps || Panel==Tuning.Panel) && Seq>0 && Press>=0 && MathF.Abs(X)<=1 && MathF.Abs(Z)<=1
            && MathF.Abs(Yaw)<=360 && MathF.Abs(Pitch)<=90 && MathF.Abs(HandYaw)<=360 && MathF.Abs(Pitch+HandPitch)<=90;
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
        public bool Player => Id!=0 && Id!=Deckhand.Id; // A real person: not an empty slot and not the hired deckhand.
        public bool Holding => Partner!=0 && Mode!=Mode.Held;
        public bool Local => Mode==Mode.Ghost || Mode==Mode.Deck || Mode==Mode.Helm || Mode==Mode.Climbing || Mode==Mode.Down || Mode==Mode.Held || Mode==Mode.Stagger || Mode==Mode.Lookout || Mode==Mode.Trail || Mode==Mode.InPot;
        public bool Afoot => Mode==Mode.Deck || Mode==Mode.Ashore; // Walking, at sea or in port.
        public bool FromBow => Local || Mode==Mode.Ski; // Yaw is measured from the bow, not from north.
        public V World(Frame frame) => Local ? frame.World(Pos) : Mode==Mode.Ski ? Ski.World(frame,Pos) : Pos;
        public float Height => Mode==Mode.Down || Mode==Mode.InPot ? .68f : Mode==Mode.Held ? 1.22f : Duck==1 && !(Mode==Mode.Ski && Ski.Down(this)) ? 1.16f : 1.78f;
        public void KnockDown()
        {
            if(Mode==Mode.Trail)Trail.Off(ref this);
            Mode=Mode.Down; Recovery=150; Protected=250; Revision++;
            Velocity=V.Zero; Braced=Duck=Thrown=0;
        }
        public void Board(V point)
        {
            if(Mode==Mode.Ski)Ski.Off(ref this);         // Moved in the middle of a ride, such as to the quay after a tow.
            if(Mode==Mode.Trail)Trail.Off(ref this);
            if(Mode==Mode.Lookout)Rescue=0;              // It held their seat.
            Revision++; Recovery=0; Thrown=0;
            Pos = point; Mode = Mode.Deck; Velocity = V.Zero; Braced = Duck = 0; Progress = 0;
        }
    }

    public interface ISea { float Height(V world); }

    public static class Motor
    {
        public const float Dt = .02f;
        public const float ChutePull=3;           // How fast the sides of the Northbound's crab chute bring a falling person to its middle, m/s.
        // Where to look for room when rounding has put something just inside a fitting: up, to the sides, then the corners.
        public static readonly V[] Out={V.UnitY,V.UnitX,-V.UnitX,V.UnitZ,-V.UnitZ,new V(1,0,1),new V(1,0,-1),new V(-1,0,1),new V(-1,0,-1)};
        public const int ClimbTicks=88; // 1.76 seconds for both manual and ring-assisted boarding.
        public static V Wish(Command input)
        {
            float a = input.Yaw * .017453293f;
            V v = new V(input.X*MathF.Cos(a)+input.Z*MathF.Sin(a),0,
                input.Z*MathF.Cos(a)-input.X*MathF.Sin(a));
            return v.LengthSquared()>1 ? V.Normalize(v) : v;
        }

        public static void Step(ref Sailor s, Command input, Frame previous, Frame now, ISea sea, int cargo, bool carrying=false,RailKit rig=RailKit.None)
        {
            float up=s.Pitch-input.Pitch;                    // Degrees their view went up in this tick.
            s.Yaw = input.Yaw; s.Pitch = input.Pitch;
            if (s.Protected>0) s.Protected--;
            if (s.ShoveCooldown>0) s.ShoveCooldown--;
            if (s.Mode==Mode.Ghost)
            {
                s.Pos=V.Clamp(s.Pos+Wish(input)*Dt*4,Deck.Pick(new V(-1.95f,0,-5),new V(-2.9f,0,-8.6f),new V(-4,0,-16.5f)),
                    Deck.Pick(new V(1.95f,0,4.2f),new V(2.9f,0,5.4f),new V(4,0,9)));
                return;
            }
            if (s.Mode==Mode.Helm || s.Mode==Mode.Towed || s.Mode==Mode.Held || s.Mode==Mode.InPot) return; // InPot: the host moves them with the pot.
            if (s.Mode==Mode.Lookout) {Lookout.Step(ref s);return;}
            if (s.Mode==Mode.Trail) {Trail.Step(ref s,up,now);return;}
            if (s.Mode==Mode.Ski) {Ski.Step(ref s,input,previous,now);return;}
            if (s.Mode==Mode.Down)
            {
                if (s.Recovery==0 || --s.Recovery==0) s.Board(s.Pos);
                return;
            }
            if (s.Mode==Mode.Stagger)
            {
                V before=s.Pos;
                MoveXZ(ref s.Pos,s.Velocity*Dt,1.78f,cargo,rig);
                if (Deck.Big) s.Pos.Y=Deck.Floor(s.Pos);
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
                V top = Deck.Sill;
                s.Pos = s.Progress < .65f ? V.Lerp(Deck.Ladder-V.UnitY,top,s.Progress/.65f)
                    : V.Lerp(top,Deck.Landing,(s.Progress-.65f)/.35f);
                if (s.Progress>=1) s.Board(Deck.Landing);
                return;
            }
            V wish = Wish(input);
            if (s.Mode==Mode.Deck)
            {
                s.Braced = (byte)(input.Has(Buttons.Brace) ? 1 : 0);
                s.Duck = (byte)(input.Has(Buttons.Duck)||Obstructed(s.Pos,1.78f,cargo,rig) ? 1 : 0);
                float speed = s.Braced==1 ? 0 : s.Duck==1 ? 1.95f : input.Has(Buttons.Sprint) ? 5.6f : 3.35f;
                if (s.Holding) speed=MathF.Min(speed,2.15f);
                else if (s.Hands==HandPose.Pusher) speed=MathF.Min(speed,input.Has(Buttons.Reel) ? 1.3f : 2.4f); // Blade down, blade up.
                else if (carrying || s.Hands==HandPose.Crate) speed*=.72f;
                V before = s.Pos;
                MoveXZ(ref s.Pos,wish*speed*Dt,s.Height,cargo,rig);
                if (Deck.Big) s.Pos.Y=Deck.Floor(s.Pos); // Steps and the hold. Tin Minnow is flat.
                if (s.Holding)
                {
                    if (!Deck.Supported(s.Pos)) s.Pos=before;
                    s.Velocity=(s.Pos-before)/Dt;
                    return;
                }
                bool jump = input.Has(Buttons.Jump) && s.Braced==0 && s.Duck==0 && !Deck.Indoors(s.Pos);
                // Measure only the accepted deck-space displacement, even on a blocked step.
                V relative = (s.Pos-before)/Dt;
                // Against the rim of the crab chute that is nothing, and they would hop on the spot. Within .9 m and toward it, they jump at a walk.
                if (jump && Deck.Boat==Boat.Northbound && NorthboundHull.Chute(before+wish*.9f)) relative=wish*3.35f;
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
            const float skin=.002f; // Metres. Rounding between world and deck can put feet that touch something just inside it, where no way is open. This frees them.
            if (Obstructed(from,s.Height,cargo,rig))
                foreach(var way in Out)
                    if (!Obstructed(from+way*skin,s.Height,cargo,rig)) {from+=way*skin;break;}
            V p = from;
            bool chute=false;                             // The crab chute holds them.
            for (int i=0;i<steps;i++)
            {
                if (NorthboundHull.Slide(ref p,step.Y,ChutePull*Dt/steps,s.Thrown!=0)) // Down the Northbound's crab chute.
                {
                    chute=true;
                    if (p!=NorthboundHull.Receiver) continue;
                    bool thrown=s.Thrown!=0;
                    s.Board(p);
                    if (thrown) s.KnockDown();            // Whoever jumped lands on their feet.
                    return;
                }
                MoveXZ(ref p,step,s.Height,cargo,rig);
                float floor=Deck.Floor(p);
                // On the wheelhouse steps a sideways step can put the feet a little below the next tread.
                if (Deck.Supported(p) && p.Y+step.Y<=floor && (p.Y>=floor || (floor>0 || Deck.Boat==Boat.Northbound) && p.Y>floor-.7f))
                {
                    p.Y=floor;
                    Land(ref s,p,now);
                    return;
                }
                V next = p + V.UnitY*step.Y;
                if (Obstructed(next,s.Height,cargo,rig))
                {
                    // A falling jumper on a rail or chest must not stick forever.
                    if (step.Y<0 && !Obstructed(p,s.Height,cargo,rig))
                    {
                        V safe = new V(p.X,Deck.Big?p.Y:0,p.Z); // At the feet's own height: past the foredeck's edge Floor is the main deck, inside the forecastle.
                        if (FindFooting(ref safe,cargo,rig)) { Land(ref s,safe,now); return; }
                        // The sealed forepeak is not a walkable platform. Clear its outside edge
                        // even when a vertical throw arrives with no horizontal velocity.
                        if(p.Z>Deck.Pick(5.5f,5.66f,15))
                        {
                            p.Z=Deck.Pick(7.8f,9.9f,18);
                            s.Velocity=now.At(now.World(p))+now.Direction(V.UnitZ);
                            break;
                        }
                    }
                    s.Velocity.Y = MathF.Min(0,s.Velocity.Y);
                }
                else p = next;
            }
            s.Pos = now.World(p);
            // It takes their run, or a runner whom a falling deck leaves above it for a moment would fly on.
            if (chute) {V mast=now.Direction(V.UnitY),drift=now.At(s.Pos);s.Velocity=drift+mast*V.Dot(s.Velocity-drift,mast);} // Only up and down her mast.
            if ((!Deck.Supported(p) || p.Y<-.12f) && !Deck.InHold(p) && !(Deck.Boat==Boat.Northbound && NorthboundHull.Chute(p)) && s.Pos.Y <= sea.Height(s.Pos)-.32f)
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

        // Nearest place on deck to p, deck metres, where somebody can stand and walk off. False when there is none.
        internal static bool FindFooting(ref V p,int cargo,RailKit rig)
        {
            for(int i=0;i<=12;i++)
                for(int j=0;j<12;j++)
                {
                    V q = p + new V(MathF.Cos(j*.523599f),0,MathF.Sin(j*.523599f))*(i*(Deck.Big ? .35f:.1f));
                    if (Deck.Big) q.Y=Deck.Floor(q);
                    if (Deck.Supported(q) && !Obstructed(q,1.78f,cargo,rig) && !Wedged(q,cargo,rig)) {p=q;return true;}
                }
            return false;
        }

        // No room for a step of 2 cm to any side, even crouched: inside something, or shut in by it. p: deck metres.
        public static bool Wedged(V p,int cargo,RailKit rig)
        {
            for(int k=1;k<=4;k++)                        // The four sides in Out. MoveXZ tries them one by one too.
                if(!Obstructed(p+Out[k]*Nudge,1.16f,cargo,rig)) return false;
            return true;
        }
        public const float Nudge=.02f;                   // Metres. Less than a crouched step in one tick, more than rounding against a wall.

        static bool Obstructed(V p,float height,int cargo,RailKit rig)=>
            Deck.Blocked(p,height,cargo) || Rigging.Blocked(rig,p,height);

        static void MoveXZ(ref V p,V delta,float height,int cargo,RailKit rig)
        {
            V next = p + V.UnitX*delta.X;
            if (!Obstructed(next,height,cargo,rig)) p=next;
            next = p + V.UnitZ*delta.Z;
            if (!Obstructed(next,height,cargo,rig)) p=next;
        }

        public static V OutsideHull(V p,Frame frame)
        {
            V q = frame.Local(p);
            // Taper clearance toward the waterline at the stem.
            float beam=Deck.Width/2+.32f;
            if(q.Z>5.5f) beam-=MathF.Min(1.9f,(q.Z-5.5f)*1.18f);
            if(Deck.Big) beam=Deck.Boat==Boat.Northbound ? NorthboundHull.HalfBeam(q.Z):HeronHull.HalfBeam(q.Z);
            float dx=beam-MathF.Abs(q.X), dz=q.Z>0 ? Deck.Pick(7.15f,9.6f,17.4f)-q.Z : Deck.Pick(5.82f,9.34f,17.34f)+q.Z;
            if (dx<=0 || dz<=0) return p;
            if (dx<dz) q.X+=q.X<0 ? -dx : dx;
            else q.Z+=q.Z<0 ? -dz : dz;
            return frame.World(q);
        }
    }
}
