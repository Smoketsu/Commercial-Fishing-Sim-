using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Coming: running in from open water. Backing: turning her stern to the boat and closing. Tying: her hand leaps across,
    // makes the line fast and leaps back. Towing: pulling the boat to deep water. Leaving: line cast off, running out.
    public enum TowStage : byte { None, Coming, Backing, Tying, Towing, Leaving }

    // The harbor launch that tows a grounded boat to deep water. The host runs it and sends it whole, so every screen shows
    // the same launch. It has no collision. A tow costs only the time it takes.
    public struct TowLaunch
    {
        public const float Line=9;                 // Length of the tow line in metres before it pulls.
        const float Swift=8,Slow=2.5f,Steady=2.4f; // Speeds in m/s: running, backing up, towing.
        const float Tail=4.65f,Gap=2.4f;           // Metres from the launch's middle to her stern, and stern to cleat while tying, at least.
        const float HalfWide=2.6f,Clear=.8f;       // Metres from her middle to her side, and between her stern and the boat's side while tying.
        const float Berth=6;                       // Metres past the boat's ends that she keeps clear while leaving.
        const float Turning=6;                     // Metres further out than her tying place where she stops to turn round.
        static float Pull0=>Deck.Pick(4.5f,4.5f,2); // Strongest pull, m/s2 on the whole boat. More rolls the Northbound over on a slope.
        const int Leap=40,Fast=85,Back=200,Home=245,TyingTicks=260; // Ticks of Tying: he leaps, is across, leaps back, is home, and it ends.
        const int Longest=4500;                    // Ticks after which a tow that gets nowhere lets go, 90 seconds.
        const int Patience=3000;                   // Ticks she spends coming, and again backing up, before she gives up, 60 seconds.

        public TowStage Stage;
        public byte Stern;       // 1: towed by the stern. 0: by the bow.
        public ushort Ticks;     // Host ticks in this stage.
        public V Point;          // Middle of the launch at the waterline, world metres.
        public V Velocity;       // Her velocity, m/s. Guests carry her along it between messages.
        public float Heading;    // Compass degrees her bow points.
        public float Course;     // Compass degrees from the boat to deep water.
        public V Goal;           // Where the boat's middle is afloat with water to spare.
        public V Entry;          // Where the launch came from, and leaves to.

        // Where the line is made fast aboard, and where the hand stands to do it. Deck metres.
        public V Cleat=>Stern!=0?Deck.Pick(new V(0,.45f,-5.7f),new V(0,.9f,-9),new V(0,.9f,-16.7f)):Recovery.Bow;
        // Where the pull acts on the hull, deck metres. Level with the Northbound's middle of mass, because at her high cleat it capsizes her.
        public V Grip=>new V(Cleat.X,Deck.Pick(Cleat.Y,Cleat.Y,-1.1f),Cleat.Z);
        public V Stand=>Stern!=0?Deck.Pick(new V(0,0,-5),new V(0,0,-8.4f),new V(0,0,-16)):Deck.Pick(new V(0,.82f,5.9f),new V(0,1.43f,8.6f),new V(0,NorthboundHull.Fore,16.15f)); // Hers lies between the foredeck hatch and the stem, a quarter metre abaft the cleat.
        // Turns a point aboard the launch into world metres, without her roll and heave.
        public V World(V p)=>Point+Soundings.Unit(Heading)*p.Z+Soundings.Unit(Heading+90)*p.X+V.UnitY*p.Y;
        public V Bitt=>World(Recovery.Bitt);     // Where the line is made fast on the launch.

        // Sends for the launch. f: the boat. depth: the bottom of this water. False when no deep water lies in a straight line.
        public static bool Call(Frame f,Func<V,float> depth,out TowLaunch launch)
        {
            launch=default;
            V from=Fishery.Flat(f.Origin);
            float half=Deck.Pick(6,9.5f,17.5f);                    // Half the boat's length.
            float need=Shoals.Draft+Shoals.Shallow+1;      // Depth the boat is taken to.
            // First try for 40 clear metres past deep water, which the boat, line and launch need. Then make do with what this boat needs at least.
            foreach(float room in new[]{40f,Deck.Pick(28f,34f,40f)})
            {
                float best=float.MaxValue;                 // Shortest way to deep water so far.
                for(int a=0;a<360;a+=10)
                {
                    float start=-1;                        // Where the deep water begins on this bearing.
                    for(float d=2;d<=130;d+=2)
                    {
                        float water=depth(from+Soundings.Unit(a)*d);
                        if(water<=0)break;
                        if(water<need){start=-1;continue;}
                        if(start<0)start=d;
                        if(d-start<room)continue;
                        if(start<best){best=start;launch.Course=a;}
                        break;
                    }
                }
                if(best==float.MaxValue)continue;
                V way=Soundings.Unit(launch.Course);
                launch.Goal=from+way*(best+half);
                launch.Stern=(byte)(V.Dot(way,Fishery.Flat(f.Direction(V.UnitZ)))<0?1:0);
                // Come in over the longest open water, from the harbor side when there is a choice, and never across the boat.
                V harbor=Harbor.Berth-launch.Goal;harbor/=Max(1,harbor.Length());
                float most=0;
                V wait=launch.Waiting(f);
                launch.Entry=launch.Goal+way*room*.5f;
                for(int a=0;a<360;a+=10)
                {
                    V side=Soundings.Unit(a);
                    if(V.Dot(side,way)<-.3f)continue;
                    V beam=new V(side.Z,0,-side.X)*HalfWide; // From her middle to her side, so she clears the corners of piers.
                    float run=0;
                    while(run<160 && Min(depth(wait+side*(run+1)),Min(depth(wait+side*(run+1)+beam),depth(wait+side*(run+1)-beam)))>=2.5f)run++;
                    float score=run+15*V.Dot(side,harbor);
                    if(score>most && run>20){most=score;launch.Entry=wait+side*run;}
                }
                launch.Point=launch.Entry;
                launch.Heading=Soundings.Bearing(wait-launch.Entry);
                launch.Stage=TowStage.Coming;
                return true;
            }
            return false;
        }

        // Half width of the boat's hull at deck level, metres. z: deck metres along her.
        public static float Side(float z)
        {
            if(Deck.Big)return (Deck.Boat==Boat.Northbound?NorthboundHull.HalfBeam(z):HeronHull.HalfBeam(z))-.32f; // They add .32 for a swimmer.
            float q=Math.Clamp((z-5.35f)/2.04f,0,1);       // 0 at the shoulder, 1 at the stem.
            return 2.3f*Sqrt(1-q*q);
        }
        // The launch's middle while her hand works: straight out from the cleat, far enough to clear the boat's side when she lies at an angle.
        V Close(Frame f)
        {
            V way=Soundings.Unit(Course),side=Soundings.Unit(Course+90),cleat=Fishery.Flat(f.World(Cleat));
            float gap=Gap,front=Deck.Pick(7.39f,9.3f,17.1f),back=Deck.Pick(-6.2f,-9.4f,-17.2f); // Metres cleat to stern, and the boat's ends.
            for(int i=0;i<=60;i++)
            {
                float z=back+(front-back)*i/60;            // Place along the boat, looked at on both sides.
                for(int s=-1;s<=1;s+=2)
                {
                    V p=Fishery.Flat(f.World(new V(s*Side(z),0,z)))-cleat;
                    if(Abs(V.Dot(p,side))<HalfWide)gap=Max(gap,V.Dot(p,way)+Clear);
                }
            }
            return cleat+way*(gap+Tail);
        }
        // Where she stops to turn round: on the clear way out, far enough from the boat to swing.
        V Waiting(Frame f)
        {
            V way=Soundings.Unit(Course);
            return Goal+way*Max(0,V.Dot(Close(f)-Goal,way)+Turning);
        }

        void Next(TowStage stage){Stage=stage;Ticks=0;}
        // Speed that changes by at most a m/s2 towards want.
        static float Ease(float now,float want,float a)=>now+Math.Clamp(want-now,-a*Motor.Dt,a*Motor.Dt);
        // Turns towards bearing by at most rate degrees a second. True once there.
        bool Turn(float bearing,float rate)
        {
            float off=Danger.Delta(bearing,Heading),step=rate*Motor.Dt;
            Heading=(Heading+Math.Clamp(off,-step,step)+360)%360;
            return Abs(off)<=step;
        }
        // Host, once a tick. f: the boat. free: she is afloat, not dug in or lying on the bottom.
        // depth: the bottom of this water.
        public void Step(Frame f,bool free,Func<V,float> depth)
        {
            if(Stage==TowStage.None)return;
            Ticks++;
            V way=Soundings.Unit(Course);
            // She stays a tick, because close to Entry she would be gone at once and StepTow would never see her leave.
            if((free || Ticks>Patience) && (Stage==TowStage.Coming || Stage==TowStage.Backing)){Next(TowStage.Leaving);return;}
            switch(Stage)
            {
                case TowStage.Coming:
                {
                    V to=Waiting(f)-Point;
                    float left=to.Length();                // Metres still to run.
                    if(left<.5f){Velocity=V.Zero;Next(TowStage.Backing);break;}
                    Velocity=to/left*Min(Swift,.6f+left*.5f);
                    break;
                }
                case TowStage.Backing:
                {
                    Velocity=V.Zero;
                    if(!Turn(Course,50))break;
                    V to=Close(f)-Point;
                    // Get in line with the cleat before closing, or her side would sweep across the boat.
                    to+=way*Min(Turning,1.5f*(to-way*V.Dot(to,way)).Length());
                    float left=to.Length();
                    if(left<.3f){Next(TowStage.Tying);break;}
                    Velocity=to/left*Min(Slow,.3f+left*.6f);
                    break;
                }
                case TowStage.Tying:
                    Velocity=(Close(f)-Point)*2;             // Keeps her place as the boat moves on the swell.
                    if(Velocity.Length()>1)Velocity=V.Normalize(Velocity);
                    if(Ticks>=TyingTicks){Velocity=V.Zero;Next(TowStage.Towing);}
                    break;
                case TowStage.Towing:
                {
                    bool wait=Stretch(f)>1.6f;             // The boat is not following, so the launch gets no further ahead.
                    // She ties on beside the way out that Call found clear, so she edges over to its middle while she pulls.
                    V aside=Point-Goal;aside-=way*V.Dot(aside,way);   // Metres from that middle line.
                    V along=V.Normalize(way-aside*Min(.08f,.5f/Max(.01f,aside.Length())));
                    Turn(Soundings.Bearing(along),10);
                    Velocity=along*Ease(Velocity.Length(),wait?0:Steady,wait?4:.8f);
                    // Past the goal with shallows close ahead, so this is as far out as the boat should go. It never stops the launch,
                    // because a line that is not tight yet would then stay slack.
                    bool end=V.Dot(Point-Goal,way)>0 && depth(Point+along*7)<2;
                    // Let go once the boat is out as far as she can be, with real water under all of her and no part touching. A swell may lift a boat that is still dug in, so the line must pull first.
                    if(free && (end || V.Dot(Fishery.Flat(f.Origin)-Goal,way)>-1) && Shoals.Under(f,depth,out _)>=Shoals.Shoaling &&
                        !Shoals.Touches(f,depth,out _) || Ticks>Longest)Next(TowStage.Leaving);
                    break;
                }
                case TowStage.Leaving:
                {
                    // Home by the shortest way that goes round the boat. She may have come afloat right ahead of the launch.
                    V boat=Fishery.Flat(f.Origin)-Point;
                    float toBoat=Soundings.Bearing(boat),home=Soundings.Bearing(Entry-Point); // Compass degrees.
                    float near=(Deck.Pick(7.4f,9.5f,17.4f)+Berth)/Max(1,boat.Length());       // 1 or more once inside the room she keeps.
                    float wide=near<1?Asin(near)*180/PI:Min(170,90*near);                     // Least degrees between her bow and the boat.
                    float off=Danger.Delta(home,toBoat);
                    if(Abs(off)<wide)home=toBoat+(off<0?-wide:wide);
                    // Never swing her bow across the boat: when the short way round does that, take the long way.
                    float turn=Danger.Delta(home,Heading),past=Danger.Delta(toBoat,Heading);
                    if(turn*past>0 && Abs(past)<Abs(turn))home=Heading-90*Sign(turn);
                    // Facing the boat she stops and turns on the spot. Otherwise she runs on, also so that a boat just let go cannot catch up.
                    // Close by and heading off, she keeps straight on, because a turn would swing her stern into the boat.
                    bool facing=Abs(past)<wide-5;
                    if(facing || near<1)Turn(home,50);
                    V bow=Soundings.Unit(Heading);
                    float speed=V.Dot(Velocity,bow);      // Metres a second, negative while she still runs astern.
                    Velocity=bow*Ease(speed,facing?0:Swift,facing || speed<0?4:1.2f);
                    if(Ticks>250 && Inlet.Range(Point,f.Origin)>110 || Ticks>2000 || Inlet.Range(Point,Entry)<8){this=default;return;}
                    break;
                }
            }
            Point+=Velocity*Motor.Dt;
        }
        // Metres the line is stretched past its length, zero when slack.
        float Stretch(Frame f)=>Max(0,Inlet.Range(Bitt,f.World(Cleat))-Line);
        // The line's pull on the boat at Cleat, as acceleration of the whole boat in m/s2. Zero unless she is under tow.
        public V Pull(Frame f)
        {
            float over=Stage==TowStage.Towing?Stretch(f):0;
            if(over<=0)return V.Zero;
            V at=f.World(Cleat),way=V.Normalize(Fishery.Flat(Bitt-at));
            // The second part stops her bouncing on the end of the line.
            return way*Math.Clamp(3*over-1.2f*V.Dot(f.At(at)-Velocity,way),0,Pull0);
        }
        // Is the line pulling hard enough to break her out of the bottom?
        public bool Breaking(Frame f)=>Stage==TowStage.Towing && Stretch(f)>1.2f;

        // The launch's deckhand in world metres. ticks: this stage's ticks, with a fraction between messages. f: the boat drawn.
        // deck: the launch's afterdeck as drawn, where he starts and ends. busy: he is bent over the line. False when out of sight aboard.
        public bool Hand(float ticks,Frame f,V deck,out V feet,out float yaw,out bool busy)
        {
            feet=deck;yaw=Course+180;busy=false;
            if(Stage==TowStage.None)return false;
            if(Stage!=TowStage.Tying)return true;
            V aboard=f.World(Stand);
            if(ticks>Leap && ticks<Back)feet=Hop(deck,aboard,(ticks-Leap)/(Fast-Leap));
            else if(ticks>=Back)feet=Hop(aboard,deck,(ticks-Back)/(Home-Back));
            busy=ticks>=Fast && ticks<Back;
            if(ticks>=Back-10)yaw=Course;
            return true;
        }
        // A leap from a to b. t: 0 at take-off, 1 on landing.
        public static V Hop(V a,V b,float t)
        {
            t=Math.Clamp(t,0,1);
            return V.Lerp(a,b,t)+V.UnitY*(4*t*(1-t));
        }
        // Is the line fast on both boats? Before that its end is in the hand's grip, from the moment he leaps.
        public bool Tied(float ticks)=>Stage==TowStage.Towing || Stage==TowStage.Tying && ticks>=Back-15;
        public bool Carrying(float ticks)=>Stage==TowStage.Tying && ticks>Leap && !Tied(ticks);
    }

    public sealed partial class Watch
    {
        public TowLaunch Tug;                       // The rescue launch. Host's own copy, sent to guests in TowImage.
        public bool Held {get;private set;}      // Driven hard onto the bottom. Only a tow gets her off.
        public V HeldAt {get;private set;}       // Where, on flat water.
        int struck;                              // Ticks since she hit the bottom hard, for two seconds. A swell may lift her clear in between.

        void ResetTow(){Tug=default;Held=false;struck=0;}
        // Digs her in at a world point.
        public void DigIn(V at){Held=true;HeldAt=Fishery.Flat(at);}
        // hit: she struck hard this tick. f: the hull.
        void StepTow(Frame f,bool hit)
        {
            struck=hit?1:struck>0 && struck<100?struck+1:0;
            // She digs in once the blow is spent, or after a second. Waiting for her to lie still let the slope push her off again.
            if(struck>0 && !Held && !Kraken.Carries && Aground && (struck>50 || Fishery.Flat(f.Velocity).Length()<1) && Tug.Stage!=TowStage.Towing)DigIn(f.Origin);
            var was=Tug.Stage;                   // Before this tick.
            Tug.Step(f,Kraken.Carries || !Held && Stuck==0,Bottom); // Lifted off the bottom by the kraken, she needs no launch. Stuck takes up to a second to run down.
            // Freed by the pull, or by the end of a tow that got nowhere, so nobody is ever stuck for good.
            if(Tug.Breaking(f) || was<TowStage.Leaving && Tug.Stage==TowStage.Leaving){Held=false;struck=0;}
            // Under tow the engine stays out of gear, and the course hold lets go of the wheel.
            if(Tug.Stage==TowStage.Tying || Tug.Stage==TowStage.Towing){Throttle=Rudder=0;Risk.Auto=0;}
        }
        // Anybody at work aboard may call. A boat that is afloat needs no tow.
        bool CallTow(Sailor s,Frame hull)
        {
            if(s.Mode!=Mode.Deck && s.Mode!=Mode.Helm || !Held && Stuck==0 || Kraken.Carries || Tug.Stage!=TowStage.None)return false;
            if(TowLaunch.Call(hull,Bottom,out Tug))return true;
            Held=false;struck=0; // The launch cannot reach her, so do not hold her there for good.
            return false;
        }
    }
}
