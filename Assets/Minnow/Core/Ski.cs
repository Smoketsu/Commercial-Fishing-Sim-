using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Water skiing on a hatch cover behind the boat, holding a rope. The rider carves with A and D, jumps the boat's wake
    // with Space and grabs leaping fish with the mouse.
    // Step uses nothing but the rider, their input and the hull, so a guest works out their own ride at once and the host
    // agrees. That is also why a ride needs no messages of its own: a skier borrows fields of Sailor that only other modes use:
    //   Pos          X metres to starboard and Z metres ahead of the hull's origin, level and turned with her heading.
    //                Y is the height above the water, 0 on the board. Relative to the boat, so a slow line cannot pull
    //                the rope and the rider apart on screen.
    //   Velocity     over the ground, world axes, m/s. Kept from tick to tick, so a rider swings wide when the boat turns.
    //   Progress     metres of rope out.
    //   Recovery     ticks since the rider fell and is dragged along. 0 while they stand.
    //   Rescue       1 while the rope is being reeled in.
    //   SignalTicks  ticks since the ride began. Times the fish.
    //   Lift         fish grabbed on this ride.
    //   MissingGrip  the last fish grabbed, its number plus 1, so that one is gone.
    //   Duck         1 while they sit on the crew's giant rubber duck instead of the board.
    //   ShoveCooldown  on the duck: ticks since Space was pressed in the air, counted down from Wait. Motor.Step counts it.
    public static class Ski
    {
        const float Rope=17,Longer=2.5f;  // Metres of rope, and what two steps of the six lengths add.
        const float Out=.5f,In=4;         // Rope paid out as a share of the boat's speed, so it stays tight, and reeled in, m/s.
        const float Aboard=1.6f;          // Metres of rope left at which the rider climbs the ladder.
        public const float Least=3;       // Boat speed needed to start or stand up, m/s. About 6 knots.
        const float Sink=2.2f;            // A rider slower than this sinks, m/s.
        const float Carve=1.25f,Edge=.82f;// Sideways speed of a full carve as a share of the boat's, and the widest swing as a share of the rope.
        const float Grip=2.8f,Slide=1;    // How fast the board and a body in the water take up a new sideways speed, 1/s.
        const float Drag=.9f,Body=4;      // Slowing by the water on a slack rope, standing and fallen, m/s2.
        const float Gravity=9.81f;        // m/s2.
        public const float Hop=2.4f;      // Upward speed of a jump on flat water, m/s.
        const float Bump=.3f,Pop=.55f;    // Upward speed from crossing the wake, and from a jump on it, as a share of the sideways speed.
        const float Lip=1.1f;             // Metres either side of the wave where a jump counts as on it.
        const float Most=7;               // Highest upward speed, m/s. 2.5 m high.
        const float Hard=3.2f;            // Falling faster than this, m/s, the rider must land straight: a carve throws them.
        // The rubber duck, a find of the sea junk: it slides about, bounces off the water and forgives a crooked landing.
        const float Paddle=1.5f;          // Grip of the duck, 1/s.
        const float Tossed=.5f;           // Upward speed from crossing the wake, as a share of the sideways speed.
        const float Bounce=.62f,Flat=1.2f;// Share of the fall that throws it up again, and the slowest fall that still does, m/s.
        const float Kick=2.2f,High=9;     // Upward speed that a bounce timed with Space adds to the whole fall, and the highest, m/s. 4 m high.
        const float Buck=7.5f;            // Falling faster than this, m/s, a carve throws the rider off.
        const byte Wait=40,Late=28;       // Space counts for a landing within Wait-Late ticks, and again after Wait. So hammering it does not help.
        public const int Dunk=50;         // Ticks in the water before they can stand up again.
        const int Give=150;               // Ticks in the water after which a slow boat reels them in.
        public const int Gap=200;         // Ticks from one fish to the next.
        public const float Leap=2.7f;     // Second of a fish's turn at which it is highest.
        const float Half=.7f;             // Half the time it is out of the water, seconds.
        const float Lane=6;               // Fish leap at most this far to either side of the middle, metres.
        public const float Reach=2.4f; // Metres at which a fish can be grabbed.

        public static float Length(ulong id)=>Rope+id%6*Longer*.5f; // Different ropes keep riders apart.
        // Where the rope is made fast, deck metres: over the stern ladder.
        public static V Cleat=>new V(Deck.Ladder.X,1.15f,Deck.Ladder.Z);
        public static bool Down(Sailor s)=>s.Recovery>0;
        public static bool Ready(Frame f)=>V.Dot(f.Velocity,f.Direction(V.UnitZ))>=Least; // Going ahead, never astern.
        public static bool OnDuck(Sailor s)=>s.Mode==Mode.Ski && s.Duck!=0;
        public static bool Paid(Sailor s)=>s.Rescue==0 && s.Progress>Length(s.Id)-.5f; // The whole rope is out.

        static V Turn(V p,float degrees)
        {
            float a=degrees*PI/180;
            return new V(p.X*Cos(a)+p.Z*Sin(a),p.Y,p.Z*Cos(a)-p.X*Sin(a));
        }
        // From a skier's own coordinates to the world and back. Y is not changed by either.
        public static V World(Frame f,V p)=>Turn(p,f.Heading)+Fishery.Flat(f.Origin);
        public static V Level(Frame f,V world)=>Turn(world-Fishery.Flat(f.Origin),-f.Heading);

        public static string Prompt(Sailor s,Frame f)=>
            s.Rescue!=0 ? "E  Let the rope out" :
            OnDuck(s) && !Down(s) && s.Velocity.Y<-Flat ? "Space  Bounce" : // On the way down, when it is time to press it.
            Down(s) ? (!Ready(f) ? "The boat is too slow     ":s.Recovery>Dunk ? "Space  Stand up     ":"")+"E  Reel in" :
            s.SignalTicks<500 ? "A/D  Carve     Space  Jump" : s.SignalTicks<900 ? "C  Camera     E  Reel in" : "E  Reel in";

        public static void Start(ref Sailor s,Frame f)
        {
            Off(ref s);
            s.Revision++;s.Mode=Mode.Ski;s.Braced=s.Duck=s.Thrown=0;
            s.Progress=2.5f;
            var at=f.World(Cleat-V.UnitZ*s.Progress);
            s.Pos=Level(f,Fishery.Flat(at))+V.UnitY*.9f;    // A leap off the stern.
            s.Velocity=Fishery.Flat(f.At(at))*(1-Out)+V.UnitY*1.5f;
        }
        // Gives the borrowed fields back.
        public static void Off(ref Sailor s)
        {
            s.Progress=0;s.Recovery=s.SignalTicks=0;s.Rescue=s.Lift=s.MissingGrip=s.Duck=0;
        }
        static void Fall(ref Sailor s){if(s.Recovery==0)s.Recovery=1;}

        // Distance of the wake's wave from the middle of the boat's track, metres. z: a skier's Z.
        public static float Ridge(float z)=>Deck.Width/2+.15f*Max(0,-Deck.Length/2-z);

        // One tick. was, now: the hull before and after it.
        public static void Step(ref Sailor s,Command c,Frame was,Frame now)
        {
            V start=s.Pos;                                   // Before this tick.
            V p=World(was,s.Pos);p.Y=0;
            V v=Fishery.Flat(s.Velocity);
            float height=s.Pos.Y,rise=s.Velocity.Y;          // Above the water, metres, and upward speed.
            V post=now.World(Cleat);                         // Where the rope is fast.
            V pull=Fishery.Flat(now.At(post));               // Its speed.
            post.Y=0;
            float speed=pull.Length();
            bool air=height>0 || rise>0,down=Down(s),duck=s.Duck!=0;
            float steer=down?0:Math.Clamp(c.X,-1,1);
            s.SignalTicks++;

            V along=post-p;float far=along.Length();         // Along the rope to the boat.
            along=far>.01f?along/far:now.Direction(V.UnitZ);
            V side=new V(along.Z,0,-along.X);                // The rider's right.
            if(!air)
            {
                float swing=(start.X-Cleat.X)/Length(s.Id);  // How far out they are, 1 is a whole rope.
                float bite=steer*swing>0?Max(0,1-swing*swing/(Edge*Edge)):1; // The rope stops a rider who is already out wide.
                float across=V.Dot(v,side);
                v+=side*((steer*bite*Carve*speed-across)*(1-Exp(-(down?Slide:duck?Paddle:Grip)*Motor.Dt)));
                float pace=v.Length();
                if(pace>.01f)v-=v/pace*Min(pace,(down?Body:Drag)*Motor.Dt);
            }
            p+=v*Motor.Dt;

            s.Progress=s.Rescue!=0?Max(0,s.Progress-In*Motor.Dt):Min(Length(s.Id),Max(s.Progress,Min(far+.5f,s.Progress+Out*speed*Motor.Dt)));
            along=post-p;far=along.Length();
            // The drum brakes the rope while it runs out, so the boat pulls the rider at part of her speed until it is all out.
            bool running=s.Rescue==0 && s.Progress<Length(s.Id);
            if(far>.01f && (running || far>s.Progress))
            {
                along/=far;
                if(far>s.Progress)p=post-along*s.Progress;   // The rope is tight.
                v+=along*Max(0,V.Dot(pull*(running?1-Out:1)-v,along));
            }
            V at=Level(now,p);

            // The wake is a ramp. Crossing it throws the rider up, and a jump timed on it throws them far higher.
            float slip=Abs(at.X-start.X)/Motor.Dt;           // Sideways speed across the boat's track, m/s.
            float edge=Ridge(at.Z),before=Abs(start.X)-Ridge(start.Z),after=Abs(at.X)-edge;
            if(!air && !down)
            {
                bool jump=c.Has(Buttons.Jump);
                if(jump)rise=Hop+(Abs(after)<Lip?Pop*slip:0);
                else if(before*after<0)rise=(duck?Tossed:Bump)*slip;
                rise=Min(Most,rise);
            }
            if(duck && air && !down && s.ShoveCooldown==0 && c.Has(Buttons.Jump))s.ShoveCooldown=Wait;
            if(height>0 || rise>0)
            {
                rise-=Gravity*Motor.Dt;height+=rise*Motor.Dt;
                if(height<=0)
                {
                    if(rise<-(duck?Buck:Hard) && Abs(steer)>.5f)Fall(ref s); // Landed on an edge.
                    height=0;
                    rise=!duck || Down(s) || rise>-Flat?0:s.ShoveCooldown>Late?Min(High,Kick-rise):-rise*Bounce;
                }
            }
            if(down)
            {
                if(s.Recovery<ushort.MaxValue)s.Recovery++;
                if(s.Recovery>Dunk && speed>=Least && c.Has(Buttons.Jump)){s.Recovery=0;rise=Hop;}
                else if(s.Recovery>Give && speed<Sink)s.Rescue=1; // Nobody is left behind a boat that has stopped.
            }
            else if(height<=0 && v.Length()<Sink && s.Rescue==0 && (speed<Sink || s.Progress>=Length(s.Id)))Fall(ref s);

            s.Pos=new V(at.X,height,at.Z);
            s.Velocity=new V(v.X,rise,v.Z);
            if(c.Has(Buttons.Reel) && !Down(s) && Fish(s,now,out var fish,out _) && V.Distance(fish,s.Pos+V.UnitY)<Reach)
            {
                s.MissingGrip=(byte)(s.SignalTicks/Gap%250+1);
                if(s.Lift<byte.MaxValue)s.Lift++;
            }
            if(s.Rescue!=0 && s.Progress<=Aboard){Off(ref s);Watch.BeginClimb(ref s);}
        }

        // Keeps a rider out of the land and the boat, and tips them over when they hit either. quay: the company's quay is there.
        public static void Shore(ref Sailor s,Frame hull,bool quay)
        {
            V p=World(hull,s.Pos);p.Y=0;
            V q=Fishery.Flat(InletShore.Swimmer(p,hull,quay));
            if(V.DistanceSquared(p,q)<.0025f)return;
            float height=s.Pos.Y;
            s.Pos=Level(hull,q);s.Pos.Y=height;
            if(s.Rescue==0)Fall(ref s);                      // Reeled in, they only slide along her stern.
        }

        // This rider's fish: one at a time, each in its own lane. True while it is out of the water and can be grabbed.
        // p: where it is, in a skier's coordinates. hint: 0 to 1, how close the leap is, for the bubbles that show the lane.
        public static bool Fish(Sailor s,Frame hull,out V p,out float hint)
        {
            int turn=s.SignalTicks/Gap;
            float t=(s.SignalTicks%Gap)*Motor.Dt-Leap;       // Seconds from the top of the leap.
            p=default;hint=0;
            if(!Paid(s) || s.MissingGrip==turn%250+1)return false;
            uint roll=unchecked(((uint)turn+1)*2654435761u^(uint)s.Id*1597334677u);
            roll^=roll>>15;
            float x=((roll&1023)/511.5f-1)*Lane;             // Its lane.
            float r=Length(s.Id),z=Cleat.Z-Sqrt(r*r-(x-Cleat.X)*(x-Cleat.X)); // On the arc the rider swings along.
            bool leaping=Abs(t)<Half;
            hint=t<0?Math.Clamp(1+(t+Half)/1.6f,0,1):0;
            float speed=Fishery.Flat(hull.Velocity).Length();
            // It leaps where it swims, so the boat and the rider sweep past it.
            p=new V(x,leaping?1.9f*(1-t*t/(Half*Half)):0,z-speed*.8f*Math.Clamp(t,-Half,Half));
            return leaping;
        }
    }
}
