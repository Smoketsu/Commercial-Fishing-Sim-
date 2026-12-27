using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Watch Pair()
        {
            var w=new Watch();w.Join(1);w.Join(2);
            w.Crew[0].Board(new V(0,0,-2.2f));
            w.Crew[1].Board(new V(0,0,-1.2f));
            return w;
        }

        static bool Do(Watch w,CrewAction action,int from=0,int to=1,int gesture=1)
        {
            var a=w.Crew[from];var b=w.Crew[to];
            return w.Interact(a.Id,action,b.Id,a.Revision,b.Revision,gesture,Level);
        }
        // Somebody who can't free themselves is put on the nearest clear deck after a few seconds, with whatever they hold.
        static void CrewStuck()
        {
            foreach(Boat boat in Enum.GetValues(typeof(Boat)))
            {
                Deck.Use(boat);
                try
                {
                    var hull=new Frame(new V(3,Docked().Origin.Y,9),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
                    string log=null;int acted=0;     // The last line it wrote, and how many.
                    // A crew of two. In turn: hanging inside something, or standing in it with the tote, or with the other in their arms.
                    for(int kind=0;kind<3;kind++)
                    {
                        var w=new Watch{Log=line=>{log=line;acted++;}};w.Join(1);w.Join(2);acted=0;
                        ref var s=ref w.Crew[0];ref var mate=ref w.Crew[1];
                        // The first place near the middle of the boat with nobody's room in it. An overhead hang has the head in the roof.
                        V at=default;bool found=false;
                        for(float z=-8;z<=8 && !found;z+=.25f)for(float x=-1.5f;x<=1.5f && !found;x+=.25f)
                        {
                            at=new V(x,0,z);at.Y=Deck.Floor(at)+(kind==0?.3f:0);
                            found=Deck.Supported(at) && Motor.Wedged(at,0,RailKit.None) && Array.TrueForAll(Motor.Out,way=>Deck.Blocked(at+way*.05f,1.78f,0));
                        }
                        Check(found,"nowhere to be stuck on "+boat);
                        s.Board(at);
                        if(kind==0){s.Mode=Mode.Air;s.Pos=hull.World(at);}
                        if(kind==1)w.Box=new Tote{Mode=ToteMode.Held,Owner=1,Revision=3,Point=Tote.Hand(s,0)};
                        if(kind==2){s.Partner=2;s.Lift=CrewRules.LiftTicks;s.Gesture=1;mate.Board(at);mate.Mode=Mode.Held;mate.Partner=1;}
                        var keys=new Command[6];keys[0].Seq=keys[1].Seq=1;keys[0].Keys=kind==2?Buttons.Grip:Buttons.Brace;
                        int ticks=0;
                        while(acted==0 && ticks<300){w.Tick(keys,hull,hull,sea);ticks++;}
                        Check(acted==1 && ticks>=(kind==0?250:150) && ticks<=(kind==0?252:152),$"{boat} {kind}: freed after {ticks} ticks");
                        Check(s.Braced==(kind==1?1:0),$"{boat} {kind}: lets go of the brace");
                        keys[0].Keys&=~Buttons.Brace;
                        Check(log.StartsWith("[Stuck] "+boat+": ") && log.Contains(kind==0?"in the air":"on deck"),log);
                        Check(s.Mode==Mode.Deck && Deck.Supported(s.Pos) && !Deck.Blocked(s.Pos,1.78f,0) && V.Distance(s.Pos,at)<5,$"{boat} {kind}: put at {s.Pos} from {at}");
                        if(kind==1)Check(w.Box.Owner==1 && w.Box.Velocity==V.Zero && V.Distance(w.Box.Point,Tote.Hand(s,0))<.01f,boat+": the tote stays in their hands");
                        if(kind==2)Check(s.Partner==2 && mate.Partner==1 && mate.Mode==Mode.Held && V.Distance(mate.Pos,s.Pos)<2,boat+": the crewmate comes along");
                        V free=s.Pos;                // They can walk off, and it leaves them alone from now on.
                        for(int t=0;t<400;t++){keys[0].Yaw=t/100*90;keys[0].Z=.3f;w.Tick(keys,hull,hull,sea);if(V.Distance(s.Pos,free)>.02f)found=false;}
                        Check(!found && acted==1,$"{boat} {kind}: still stuck at {s.Pos}");
                    }
                    // Whoever gets the place of somebody who left, or starts again, isn't stuck yet. And falling doesn't count toward standing in something.
                    {
                        var w=new Watch{Log=line=>{log=line;acted++;}};w.Join(1);acted=0;
                        V inside=default;            // A place with no room in it, deck metres.
                        // Held far up in the air for so many ticks.
                        void Hang(int ticks){for(int t=0;t<ticks;t++){w.Crew[0].Mode=Mode.Air;w.Crew[0].Pos=hull.World(new V(0,60,0));w.Crew[0].Velocity=V.Zero;w.Tick(new Command[6],hull,hull,sea);}}
                        Hang(200);w.Leave(1);w.Join(2);Hang(200);Check(acted==0,"the next player inherits the time");
                        w.Reset();Hang(200);Check(acted==0,"a new trip inherits the time");
                        for(float z=-8;z<=8 && inside==default;z+=.25f)for(float x=-1.5f;x<=1.5f;x+=.25f){var q=new V(x,0,z);q.Y=Deck.Floor(q);if(Deck.Supported(q) && Motor.Wedged(q,0,RailKit.None)){inside=q;break;}}
                        w.Crew[0].Board(inside);for(int t=0;t<100;t++)w.Tick(new Command[6],hull,hull,sea);
                        Check(acted==0,"time in the air counts on deck");
                        // The gnome in their hands comes along at once, so that a knock in the same tick doesn't leave it behind. So does a crate.
                        w.Gnome.Out=1;w.Gnome.Body=new Tote{Mode=ToteMode.Held,Owner=2,Point=Tote.Hand(w.Crew[0],0)};
                        V crate=default;w.Log=line=>{acted++;crate=w.Ship?.Plant.Crew[0].Pos ?? default;}; // Before anything else happens in that tick, metres from the transom.
                        while(acted==0)w.Tick(new Command[6],hull,hull,sea);
                        Check(V.Distance(w.Gnome.Body.Point,Tote.Hand(w.Crew[0],0))<.001f,"the gnome stays behind on "+boat);
                        if(w.Ship!=null)Check(V.Distance(crate-V.UnitZ*HeronHull.Mid,w.Crew[0].Pos)<.001f,"the crate stays behind");
                    }
                    // In port they go to the quay.
                    var berth=Docked();bool show=boat!=Boat.BlueHeron;
                    var port=new Watch{Log=line=>{log=line;acted++;}};port.Join(1);acted=0;
                    ref var ashore=ref port.Crew[0];
                    Quayside.Place(ref ashore,Harbor.Berth+new V(-17.45f,Quayside.Top,0)); // Inside the pack house.
                    for(int t=0;t<149;t++){Quayside.Step(ref ashore,default,berth,sea,show);port.UnstickAshore(0,berth,show);}
                    Check(acted==0,"too early in port");
                    Quayside.Step(ref ashore,default,berth,sea,show);port.UnstickAshore(0,berth,show);
                    Check(acted==1 && log.Contains("in port") && V.Distance(ashore.Pos,Quayside.Spot(0))<.01f && ashore.Mode==Mode.Ashore,"freed in port");
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
        // Whatever a crew does by itself never sets that off: nobody here is stuck.
        static void CrewNotStuck()
        {
            foreach(Boat boat in Enum.GetValues(typeof(Boat)))
            {
                Deck.Use(boat);
                try
                {
                    string doing="";                 // What they are at, for the message.
                    var w=new Watch{Log=line=>throw new Exception(doing+": "+line)};
                    for(ulong id=1;id<=6;id++)w.Join(id);
                    float height=Docked().Origin.Y;  // The deck above the sea, metres.
                    // The boat under way at 9 knots, rolling and pitching.
                    Frame Hull(int t)=>new Frame(new V(0,height+.3f*MathF.Sin(t*.03f),4.6875f*Motor.Dt*t),Quaternion.CreateFromYawPitchRoll(0,.06f*MathF.Sin(t*.025f),.12f*MathF.Sin(t*.02f)),new V(0,0,4.6875f),V.Zero,V.Zero);
                    int tick=0;var keys=new Command[6];
                    void Run(int ticks){for(int t=0;t<ticks;t++)w.Tick(keys,Hull(tick),Hull(++tick),sea);}
                    // Everywhere the game itself puts people is free.
                    foreach(var spot in new[]{Deck.Spawn(0),Deck.Spawn(1),Deck.Spawn(2),Deck.Spawn(3),Deck.Spawn(4),Deck.Spawn(5),Deck.Landing,Deck.Pilot,Lookout.Foot})
                        Check(!Motor.Wedged(new V(spot.X,Deck.Floor(spot),spot.Z),0,RailKit.None),$"{boat}: no room at {spot}");
                    doing="thrown straight up from the roof";
                    for(int i=0;i<6;i++){ref var s=ref w.Crew[i];s.Mode=Mode.Air;s.Thrown=1;s.Pos=Hull(0).World(new V(0,Lookout.Top+1.5f+i,2));s.Velocity=new V(i-3,9,4.6875f);}
                    int fell=0;while(Array.Exists(w.Crew,s=>s.Mode==Mode.Air)){Run(1);fell++;}
                    Check(fell>90 && fell<200,$"{boat}: the longest fall takes {fell} ticks"); // 200: 4 of the 5 seconds.
                    doing="swimming";
                    for(int i=0;i<6;i++){ref var s=ref w.Crew[i];s.Mode=Mode.Swim;s.Pos=Hull(tick).World(new V(8+i,-3,0));s.Exposed=0;}
                    Run(400);Check(w.Crew[0].Mode==Mode.Swim,"swims");
                    doing="riding the duck";
                    w.StartJunk(1<<(int)JunkPrize.Duck,1);
                    for(int i=0;i<6;i++){w.Crew[i].Board(Deck.Spawn(i));Ski.Start(ref w.Crew[i],Hull(tick));}
                    Run(450);w.Act(0,ActionKey.Duck,Hull(tick));Check(Ski.OnDuck(w.Crew[0]),"on the duck");
                    for(int t=0;t<60;t++){for(int i=0;i<6;i++)keys[i]=new Command{Seq=1,X=MathF.Sin(t*.2f+i),Keys=t%2==0?Buttons.Jump:0};Run(10);}
                    // They run, jump, crouch and lean on things in every corner. One of them has a line so poor that nothing comes for seconds.
                    doing="walking about";var pick=new Random(34);int landed=0;
                    for(int i=0;i<6;i++){keys[i]=default;w.Crew[i].Board(Deck.Spawn(i));}
                    for(int t=0;t<400;t++)
                    {
                        for(int i=0;i<6;i++)
                        {
                            if(!w.Crew[i].Local && w.Crew[i].Mode!=Mode.Air || pick.Next(60)==0)w.Crew[i].Board(Deck.Spawn(i)); // Back from the sea.
                            keys[i]=i==5 && t%30>4?default:new Command{Seq=t+1,Z=pick.Next(4)==0?0:1,X=pick.Next(3)-1,Yaw=pick.Next(360),Keys=(Buttons)(pick.Next(8))};
                        }
                        Run(30);foreach(var s in w.Crew)if(s.Mode==Mode.Deck)landed++;
                    }
                    Check(landed>500,"nobody was aboard: "+landed);
                    doing="walking in port";
                    var berth=Docked();bool show=boat!=Boat.BlueHeron;
                    for(int i=0;i<6;i++)Quayside.Place(ref w.Crew[i],i<3?berth.World(Deck.Spawn(i)):Quayside.Spot(i));
                    for(int t=0;t<400;t++)for(int i=0;i<6;i++)
                    {
                        var c=new Command{Z=1,Yaw=pick.Next(360),Keys=(Buttons)(pick.Next(8))};
                        for(int k=0;k<30;k++){Quayside.Step(ref w.Crew[i],c,berth,sea,show);w.UnstickAshore(i,berth,show);}
                        if(w.Crew[i].Mode==Mode.Swim)Quayside.Place(ref w.Crew[i],i<3?berth.World(Deck.Spawn(i)):Quayside.Spot(i));
                    }
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
        // The walk repeats without a jump, no bend is far enough to fold the clothes, and one hand always holds the wheel.
        static void CrewBodies()
        {
            var still=CrewMotion.Body(default,0,0,0,3,0,1);
            Check(still.Hip==V.Zero && still.Hips==V.Zero && still.Back==V.Zero && still.Chest==V.Zero && still.Head==V.Zero,"A body at rest is bent");
            foreach(float legs in new[]{.7f,1,1.3f})foreach(float pace in new[]{1f,3.35f,5.6f})foreach(float ahead in new[]{1f,0,-1})
            {
                var m=new CrewMotion.State{Weight=Math.Min(1,pace/4.1f),Ahead=ahead,Hold=BootContact.Hold(pace,legs,ahead)};
                Check(m.Hold>.2f && m.Hold<1.4f,"Time on deck "+m.Hold);
                CrewMotion.Bend At(float phase){m.Phase=phase;return CrewMotion.Body(m,0,0,0,0,0,legs);}
                var last=At(0);var end=At(2);
                Check(V.Distance(last.Hip,end.Hip)<.0001f && V.Distance(last.Chest,end.Chest)<.001f && V.Distance(last.Head,end.Head)<.001f,"The walk jumps where it repeats");
                var boot=new BootContact();var toe=V.Zero;float height=0,tilt=0,high=0; // The boot a moment ago: from its resting place in metres, and its toe down in degrees.
                float stride=Math.Clamp(.55f+.126f*pace,.72f,1.26f); // One step, metres.
                for(int i=0;i<=800;i++)                      // Four steps, a two hundredth of a step at a time.
                {
                    float phase=i*.005f;
                    var b=At(phase%2);
                    Check(V.Distance(b.Hip,last.Hip)<.003f && V.Distance(b.Chest,last.Chest)<.6f,"The body jumps at "+phase);
                    Check(b.Hip.Y<=0 && b.Hip.Y>-.1f,"The hips move "+b.Hip.Y); // Above 0 the legs are too short to reach the deck.
                    last=b;
                    var foot=new V(0,0,phase*stride);
                    var off=boot.Sample(foot,V.UnitZ,phase%2,-1,pace,m.Weight,legs,ahead);
                    float bend=boot.Tilt*MathF.PI/180;
                    var ankle=CrewMotion.Ankle(off,boot.Tilt,0,false); // As CrewFigure draws it.
                    float low=ankle.Y+.118f-.118f*MathF.Cos(bend)-Math.Max(.275f*MathF.Sin(bend),-.13f*MathF.Sin(bend)); // The lowest point of the sole off the deck, metres.
                    Check(MathF.Abs(low-off.Y)<.0001f,"The sole is "+low+" off the deck, not "+off.Y);
                    Check(boot.Planted ? off.Y==0:off.Y>=0,"A planted sole leaves the deck");
                    if(!boot.Planted)high=Math.Max(high,low);
                    float up=ankle.Y;off=new V(0,0,ankle.Z);
                    if(i>0)Check(V.Distance(off,toe)<.06f && Math.Abs(up-height)<.03f && Math.Abs(boot.Tilt-tilt)<4,"The boot jumps at "+phase+" pace "+pace);
                    Check(up>=0 && Math.Abs(boot.Tilt)<70,"The boot goes through the deck");
                    toe=off;height=up;tilt=boot.Tilt;
                }
                Check(high>.02f && high<.12f,"The sole swings "+high+" metres off the deck");
            }
            foreach(float tilt in new[]{-14f,20,42})             // The end of the sole that is on the deck stays there, degrees toe down.
            {
                float sine=MathF.Sin(tilt*MathF.PI/180),cosine=MathF.Cos(tilt*MathF.PI/180),end=tilt>0 ? .275f:-.13f; // end: how far it is ahead of the ankle, metres.
                var ankle=CrewMotion.Roll(sine,cosine,.275f,.13f,.118f);
                Check(MathF.Abs(ankle.Z+end*cosine-.118f*sine-end)<.0001f && MathF.Abs(ankle.Y-end*sine-.118f*cosine+.118f)<.0001f,"The sole slides at "+tilt);
            }
            var tipped=CrewMotion.Body(new CrewMotion.State{Balance=true},CrewMotion.MostLean,-CrewMotion.MostLean,0,0,0,1);
            float forward=tipped.Hips.X+tipped.Back.X+tipped.Chest.X,left=tipped.Hips.Z+tipped.Back.Z+tipped.Chest.Z; // The whole lean, degrees.
            Check(Math.Abs(forward)>8 && Math.Abs(forward)<=CrewMotion.MostLean && Math.Abs(left+forward)<.01f,"The lean is "+forward);
            float before=CrewMotion.Look(0);
            for(int i=1;i<3300;i++)
            {
                float look=CrewMotion.Look(i*.01f);
                Check(Math.Abs(look)<=33 && Math.Abs(look-before)<1.5f,"The look around jumps at "+i*.01f);
                before=look;
            }
            Check(CrewMotion.WheelHand(-1,0,out _)==-CrewMotion.GripAngle && CrewMotion.WheelHand(1,0,out _)==CrewMotion.GripAngle,"The hands at rest");
            for(int side=-1;side<=1;side+=2)
            {
                float was=CrewMotion.WheelHand(side,-140,out _);
                for(float turned=-140;turned<=140;turned+=.25f)
                {
                    float hand=CrewMotion.WheelHand(side,turned,out float lift);
                    CrewMotion.WheelHand(-side,turned,out float other);
                    Check(lift<.001f || other<.001f,"Both hands leave the wheel at "+turned);
                    Check(Math.Abs(hand-side*CrewMotion.GripAngle)<36 && Math.Abs(hand-was)<4,"A hand jumps at "+turned);
                    was=hand;
                }
            }
        }
        // Boots keep their place on the deck until they step, and never jump: turning on the spot, walking through a turn, starting and stopping.
        // Someone who walks, as the host or a guest sees them, drawn as SeaTrial does it. path: them after so many ticks. seconds: how long to watch.
        // guest: they get every second update and draw 45 ms behind it. frames: a second. seed: of how uneven those are.
        // draw: called for each boot in each frame, with its side, how it is in the walk, whether they are drawn walking, where it is and where they are in the deck's frame, and the seconds so far.
        // lost: how many updates after the first 60 ticks never arrive. apart: from the middle of the body to a boot, metres.
        // turns: called after draw with the side, where that boot points on the deck, where the body faces, and Stance.Twist, all in degrees.
        static void WatchFeet(Func<int,Sailor> path,float seconds,bool guest,int frames,int seed,float legs,Action<int,BootContact,bool,V,V,float> draw,int lost=0,float apart=.125f,Action<int,float,float,float> turns=null)
        {
            var random=new Random(seed);
            int every=guest ? 2:1;                           // Ticks between two updates.
            var track=new Presence();var stride=new Stride();var feet=new Stance();var contacts=new BootContact[2];
            float weight=0;int heard=0;                      // How much of the walk shows, 0 to 1, and the tick of the last update.
            for(float time=.1f;time<seconds;)
            {
                float wait=(.6f+.8f*(float)random.NextDouble())/frames;time+=wait; // Seconds this frame takes.
                for(int tick=heard+every;tick*Motor.Dt<=time;tick+=every){if(tick>60 && tick<=60+lost*every)continue;track.Observe(tick,1,0,path(tick),Level);heard=tick;}
                float shown=Math.Max(0,(time-(guest ? .045f:Motor.Dt))/Motor.Dt); // The moment on screen, in ticks.
                int old=(int)shown/every*every,next=old+every; // The updates before and after it.
                if(old>60 && old<=60+lost*every)old=60;
                if(next>60 && next<=60+lost*every)next=60+(lost+1)*every;
                if(next>heard)old=next=heard;                // They stand still while nothing comes.
                var s=path(next);s.Pos=V.Lerp(path(old).Pos,s.Pos,next==old ? 1:(shown-old)/(next-old)); // As in Snapshot.Blend.
                s.Yaw=path(old).Yaw+MathF.IEEERemainder(s.Yaw-path(old).Yaw,360)*(next==old ? 1:(shown-old)/(next-old));
                float blend=1-MathF.Exp(-wait*33);
                stride.Follow(track,blend,weight<.02f);
                weight+=(Math.Clamp(track.Pace/4.1f,0,1)-weight)*(track.Pace>0 ? blend:1-MathF.Exp(-wait*18));
                bool walk=track.Walking(s);
                var way=s.Velocity==V.Zero ? V.Zero:V.Normalize(s.Velocity);
                float a=s.Yaw*MathF.PI/180;var ahead=new V(MathF.Sin(a),0,MathF.Cos(a));var across=new V(MathF.Cos(a),0,-MathF.Sin(a)); // The body's frame.
                feet.Follow(1,s.Yaw,walk,wait,Deck.Big ? s.Pos:(V?)null);
                if(feet.Renew(track.Rests,s.Revision))contacts=new BootContact[2];
                for(int side=0;side<2;side++)
                {
                    var rest=new V(side==0 ? -apart:apart,.135f,.035f);
                    var foot=s.Pos+across*rest.X+ahead*rest.Z;
                    var shift=contacts[side].Sample(foot,way,stride.Phase,side==0 ? -1:1,walk ? track.Pace:0,weight,legs,V.Dot(way,ahead),Deck.Big ? s.Pos:(V?)null);
                    feet.Boot(side,walk,contacts[side],new V(V.Dot(shift,across),shift.Y,V.Dot(shift,ahead)),rest,wait,out var place,out _,out float point);
                    draw(side,contacts[side],walk,foot+across*place.X+V.UnitY*place.Y+ahead*place.Z,s.Pos,time);
                    turns?.Invoke(side,s.Yaw+point,s.Yaw,feet.Twist);
                }
            }
        }

        static void CrewStops()
        {
            // Nobody's boot jumps when they stop, tap a key or turn back, on the host's screen or a guest's.
            for(int seed=0;seed<200;seed++)foreach(bool guest in new[]{false,true})
            {
                var random=new Random(seed);
                float pace=seed%3==0 ? 5.6f:3.35f;           // Metres a second.
                int stop=40+random.Next(40),still=1+random.Next(24);bool back=seed%4==3; // Ticks until they stop and until they go on, and whether they go back then.
                var path=new Sailor[160];                    // Them after each tick.
                for(int n=0;n<path.Length;n++)
                {
                    float go=n<20 || n>=stop && n<stop+still ? 0:n>=stop && back ? -pace:pace;
                    path[n]=new Sailor{Id=1,Mode=Mode.Deck,Velocity=V.UnitZ*go,Pos=n==0 ? V.UnitZ*-4:path[n-1].Pos+V.UnitZ*(go*Motor.Dt)};
                }
                var was=new V[2];float before=0,now=0;       // Where each boot was a frame ago, and the times of that frame and this one, seconds.
                WatchFeet(n=>path[Math.Min(n,path.Length-1)],3,guest,60,seed,1,(side,contact,walk,here,body,time)=>
                {
                    if(side==0){before=now;now=time;}
                    float fast=V.Distance(here,was[side])/(now-before)/pace; // How fast the boot goes against the body. A plain swing reaches 2.
                    if(before>0)Check(fast<2.6f,"A boot jumps "+V.Distance(here,was[side])+" metres, guest "+guest+", seed "+seed);
                    was[side]=here;
                });
            }
        }

        static void CrewRenew()
        {
            // The boots begin again under the body, eased, when the walk is cut off without a frame that shows it.
            foreach(int frames in new[]{20,30,45,60})for(int seed=0;seed<60;seed++)
            {
                Sailor At(float z,float pace,float y=0,int revision=0)=>new Sailor{Id=1,Mode=Mode.Deck,Revision=revision,Pos=new V(0,y,z),Velocity=V.UnitZ*pace};
                var was=new V[2];float before=0,now=0;       // As in CrewStops.
                void Boot(int side,V here,float time,string what)
                {
                    if(side==0){before=now;now=time;}
                    float fast=V.Distance(here,was[side])/Math.Max(now-before,1/60f)/3.35f; // How fast the boot goes against the body. A plain swing reaches 2.3 with frames this uneven.
                    if(before>0)Check(fast<2.6f,"A boot jumps "+V.Distance(here,was[side])+" metres "+what+", "+frames+" frames, seed "+seed);
                    was[side]=here;
                }
                int stop=50+seed%30;                         // They stop for this one tick.
                WatchFeet(n=>At(-4+3.35f*Motor.Dt*(n<=stop ? n:n-1),n==stop ? 0:3.35f),2,false,frames,seed,1,(side,contact,walk,here,body,time)=>Boot(side,here,time,"in a stop of one tick"));
                // Updates to a guest get lost. The body leaps when they come again, so only the boot's place against it counts.
                before=now=0;was=new V[2];
                WatchFeet(n=>At(-6+3.35f*Motor.Dt*n,3.35f),3,true,frames,seed,1,(side,contact,walk,here,body,time)=>Boot(side,here-body,time,"after lost updates"),3+seed%10);
                // Down a ladder into the Heron's hold with the walk key held.
                try
                {
                    Deck.Use(Boat.BlueHeron);
                    foreach(bool guest in new[]{false,true})
                        WatchFeet(n=>n<stop ? At(-3+.02f*n,1):At(-5+3.35f*Motor.Dt*(n-stop),3.35f,Heron.HeronDeck.Floor,1),(stop+50)*Motor.Dt,guest,frames,seed,1,(side,contact,walk,here,body,time)=>
                        {
                            if(time/Motor.Dt>stop+(guest ? 8:3))Check(here.Y>Heron.HeronDeck.Floor-(time/Motor.Dt<stop+25 ? .03f:.001f) && here.Y<Heron.HeronDeck.Floor+.2f,"A boot stays at "+here.Y+" after the ladder, guest "+guest+", "+frames+" frames, seed "+seed);
                        });
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }

        // The stairs of the boat in use. They run fore and aft. low, high: where they end, metres on deck, with the height there as Y. half: how far a body can go to either side of the middle.
        static System.Collections.Generic.List<(V low,V high,float half)> Stairs()
        {
            var stairs=new System.Collections.Generic.List<(V low,V high,float half)>();
            if(Deck.Boat==Boat.BlueHeron)stairs.Add((new V(1.375f,0,10.8f-HeronHull.Mid),new V(1.375f,1.08f,12.6f-HeronHull.Mid),.235f));
            else for(int k=0;k<NorthboundMap.Ramps.GetLength(0);k++)
            {
                var r=NorthboundMap.Ramps;float left=99,right=-99; // The sides of that lane, found on the map of her deck.
                for(float x=-5;x<5;x+=.02f)
                {
                    var middle=new V(x,(r[k,1]+r[k,3])/2,(r[k,0]+r[k,2])/2-NorthboundHull.Mid);
                    if(Math.Abs(Deck.Floor(middle)-middle.Y)>.01f || NorthboundHull.Stops(middle))continue;
                    left=Math.Min(left,x);right=Math.Max(right,x);
                }
                Check(right-left>.1f,"No stair "+k);
                stairs.Add((new V((left+right)/2,r[k,1],r[k,0]-NorthboundHull.Mid),new V((left+right)/2,r[k,3],r[k,2]-NorthboundHull.Mid),(right-left)/2));
            }
            return stairs;
        }
        static void CrewStairs()
        {
            // Every boot that is down stands on the deck, at both ends of every stair and on it, up and down.
            try
            {
                foreach(var boat in new[]{Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    var stairs=Stairs();
                    int stood=0;                             // Frames with a boot down.
                    foreach(var (low,high,half) in stairs)foreach(float pace in new[]{1.95f,3.35f,5.6f})for(int seed=0;seed<24;seed++)foreach(int way in new[]{1,-1,0}) // Up, down, and from side to side.
                    {
                        // The height at a place along the stair, worked out here from its two ends. Beyond them it is that of the deck in the middle.
                        float Real(float z)
                        {
                            float share=(z-low.Z)/(high.Z-low.Z);
                            return share>=0 && share<=1 ? low.Y+(high.Y-low.Y)*share:Deck.Floor(new V(low.X,share<0 ? low.Y:high.Y,z));
                        }
                        float wall=(seed%3-1)*half;         // They go along one wall, in the middle or along the other.
                        float on=high.Z>low.Z==way>0 ? 1:-1; // 1 when they walk forward along the deck.
                        var path=new Sailor[200];int ticks=way==0 ? 150:0;
                        var at=way==0 ? V.Lerp(low,high,.1f+.035f*seed):(way>0 ? low:high)-V.UnitZ*(on*(.9f+.03f*(seed/3))); // They start this far before the stair, and walk as far beyond it.
                        at.X+=way==0 ? 0:wall;
                        float end=(way>0 ? high:low).Z+on*.9f,across=pace*Motor.Dt; // Metres sideways in the next tick.
                        for(int n=0;n<path.Length;n++)
                        {
                            var old=at;
                            if(n>=10 && way==0)
                            {
                                if(Math.Abs(at.X+across-low.X)>half)across=-across;
                                at.X+=across;at.Y=Real(at.Z);
                            }
                            else if(n>=10 && (end-at.Z)*on>0){at.Z+=on*pace*Motor.Dt;at.Y=Real(at.Z);ticks=n;}
                            path[n]=new Sailor{Id=1,Mode=Mode.Deck,Yaw=way==0 ? seed%4*90:on>0 ? 0:180,Pos=at,Velocity=n==0 ? V.Zero:(at-old)/Motor.Dt};
                        }
                        var flown=new bool[2];var landed=new bool[2];var down=new bool[2]; // Whether a boot has left the deck since they stood and come down again, and whether it was down a frame ago.
                        WatchFeet(n=>path[Math.Min(n,path.Length-1)],ticks*Motor.Dt,seed%2==1,seed%4<2 ? 60:30,seed,1,(side,contact,walk,here,body,time)=>
                        {
                            flown[side]=walk && (flown[side] || down[side] && !contact.Planted);down[side]=contact.Planted;
                            landed[side]=flown[side] && (landed[side] || contact.Planted);
                            float off=here.Y-Real(here.Z);   // How far it is above the stair, metres.
                            string when=" at "+here+", "+boat+", way "+way+", pace "+pace+", seed "+seed;
                            bool sill=(here.Z-low.Z)*(here.Z-high.Z)>0 && MathF.Abs(Real(here.Z)-high.Y-.1f)<.01f; // Beyond the stair, on the Northbound's sill of 10 cm.
                            Check(off>(sill && !walk ? -.13f:-.001f),"A boot is "+off+" under the stair"+when); // Who stands next to the sill has the boot come up onto it.
                            Check(off<(landed[side] ? .1f:.2f),"A boot swings "+off+" above the stair"+when);
                            if(landed[side] && contact.Planted){Check(off<.001f,"A boot stands "+off+" above the stair"+when);stood++;} // Before that it still eases over from where they stood.
                        });
                    }
                    Check(stood>1000*stairs.Count,"Nobody walked the stairs, "+stood);
                    // Someone who stands on a stair has both boots on it whichever way they face, and one tread for both once they have settled.
                    foreach(var (low,high,half) in stairs)foreach(float apart in new[]{.10f,.17f,.24f})foreach(bool walked in new[]{false,true}) // apart: from the middle of the body to a boot, metres. walked: they come there sideways.
                    {
                        var feet=new Stance();var contacts=new BootContact[2];
                        var at=V.Lerp(low,high,.5f);float slope=(high.Y-low.Y)/(high.Z-low.Z);
                        float turned=0,was=0;                // How far they have turned, and how far one boot was turned from the body in the last frame, degrees.
                        for(int n=0;n<2200;n++)
                        {
                            const float dt=1/60f;            // Seconds a frame.
                            bool walk=walked && n<30;
                            if(n>=180 && n%90<30)turned+=1.5f; // They turn by 45 degrees in half a second, and wait for a second.
                            float yaw=(walked ? 90:0)+turned,a=yaw*MathF.PI/180;
                            var ahead=new V(MathF.Sin(a),0,MathF.Cos(a));var across=new V(MathF.Cos(a),0,-MathF.Sin(a)); // The body's frame.
                            var way=walk ? V.UnitX:V.Zero;var here=at+way*((n-15)*.002f);
                            feet.Follow(1,yaw,walk,dt,here);
                            float lower=99;                  // How high the lower boot is against the body's feet, metres.
                            for(int side=0;side<2;side++)
                            {
                                var rest=new V(side==0 ? -apart:apart,0,.035f);
                                var shift=contacts[side].Sample(here+across*rest.X+ahead*rest.Z,way,n*.02f%2,side==0 ? -1:1,walk ? 1.95f:0,.5f,1,V.Dot(way,ahead),here);
                                feet.Boot(side,walk,contacts[side],new V(V.Dot(shift,across),shift.Y,V.Dot(shift,ahead)),rest,dt,out var place,out _,out float point);
                                var boot=rest+place;         // From the body's feet, in its frame.
                                float along=boot.Z*MathF.Cos(a)-boot.X*MathF.Sin(a); // Metres along the deck from the body.
                                float off=boot.Y-along*slope; // How far it is above the stair, metres.
                                string when=" at "+yaw+" degrees, frame "+n+", "+boat+", apart "+apart;
                                Check(off>-.001f && off<(walked && n<60 ? .1f:.051f),"A boot stands "+off+" above the stair"+when);
                                if(n%90>80){Check(off<.002f && MathF.Abs(along)<apart*.72f+.036f,"A boot waits "+off+" above the stair and "+along+" along it"+when);if(side==1)Check(MathF.Abs(feet.Drop+Math.Min(lower,boot.Y))<.01f,"The hips go down "+feet.Drop+when);}
                                lower=Math.Min(lower,boot.Y);
                                if(side==1){if(n>0)Check(MathF.Abs(MathF.IEEERemainder(point-was,360))<25,"A boot spins "+(point-was)+when);was=point;}
                            }
                            Check(MathF.Abs(feet.Twist)<=101,"The legs twist by "+feet.Twist);
                        }
                    }
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }

        static void CrewTurns()
        {
            // On a stair and around its ends no boot jumps up, down or round when they stop there or look about quickly, on the host's screen or a guest's.
            try
            {
                foreach(var boat in new[]{Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    var stairs=Stairs();
                    foreach(var (low,high,_) in stairs)for(int first=-180;first<180;first+=5)foreach(int turn in new[]{-120,120}) // They come to stand facing first and turn slowly, in degrees. No boot stays in the air.
                        WatchFeet(n=>new Sailor{Id=1,Mode=Mode.Deck,Yaw=first+turn*Math.Clamp((n-20)/100f,0,1),Pos=(low+high)/2},3.6f,false,30,1,1,(side,contact,walk,here,body,time)=>
                            Check(time<3.5f || here.Y-Deck.Under(body,here)<.002f,"A boot stays in the air on "+boat+" after a turn from "+first+" by "+turn));
                    foreach(var (low,high,_) in stairs)for(int first=-180;first<180;first+=5)foreach(int quick in new[]{1,2,6,12,24})foreach(int back in new[]{0,60,110})foreach(int turn in new[]{-1,1}) // They face first, turn by 110 degrees in quick ticks, and go back by some degrees at once, in at most 6 ticks.
                    {
                        int home=Math.Min(6,quick);float still=(21+quick+(back>0 ? home:0))*Motor.Dt; // The ticks that going back takes, and the time from which the body stands still, seconds.
                        var down=new float[2];var was=new V[2]; // When each boot was last down, seconds, and where it was a frame ago.
                        WatchFeet(n=>new Sailor{Id=1,Mode=Mode.Deck,Yaw=first+turn*(110*Math.Clamp((n-20)/(float)quick,0,1)-back*Math.Clamp((n-20-quick)/(float)home,0,1)),Pos=(low+high)/2},2.5f,false,60,1,1,(side,contact,walk,here,body,time)=>
                        {
                            string when=" on "+boat+", first "+first+", turn "+turn*110+" in "+quick+" ticks, back "+back+", side "+side+", "+time+" seconds";
                            if(here.Y-Deck.Under(body,here)<.02f)down[side]=time;
                            float up=time-Math.Max(down[side],still),jump=V.Distance(here,was[side]); // How long it has been up since the body stopped, seconds, and how far it went in this frame, metres.
                            Check(up<.3f,"A boot hovers for "+up+" seconds"+when); // One step takes .29.
                            if(time>.2f)Check(jump<.17f,"A boot jumps "+jump+" metres"+when);
                            was[side]=here;
                        });
                    }
                    var spots=new System.Collections.Generic.List<V>{new V(0,Deck.Floor(V.Zero),0)};foreach(var (low,high,_) in stairs)spots.Add((low+high)/2); // Where they stand: on the flat deck, and on every stair.
                    foreach(var at in spots)foreach(int frames in new[]{30,60,144})foreach(int spin in new[]{-900,-600,-450,-300,-150,150,300,450,600,900}) // They keep turning on the spot, by so many degrees a second.
                    {
                        var was=new float[2];float before=0,now=0; // How far each boot was above the deck a frame ago, metres, and the times of that frame and this one.
                        WatchFeet(n=>new Sailor{Id=1,Mode=Mode.Deck,Yaw=spin*Math.Max(0,n-20)*Motor.Dt,Pos=at},4,false,frames,spin+1000,1,(side,contact,walk,here,body,time)=>
                        {
                            if(side==0){before=now;now=time;}
                            float lift=here.Y-Deck.Under(body,here),rise=(lift-was[side])/(now-before); // How far it is above the deck, metres, and how fast it goes up, metres a second.
                            Check(before==0 || rise<Math.Max(.9f,Math.Abs(spin)/400f)+.02f,"A boot goes up by "+(lift-was[side])+" metres in "+(now-before)+" seconds on "+boat+" at "+at+", spin "+spin+", "+frames+" frames, "+time+" seconds"); // A step lifts it at .87. A spin drags it 5 cm up over 20 degrees.
                            was[side]=lift;
                        });
                    }
                    foreach(var at in spots)for(int first=-180;first<180;first+=5)foreach(int wait in new[]{0,6,12,18})foreach(int back in new[]{5,20})foreach(int turn in new[]{-1,1}) // They face first, turn by 35 degrees in 7 ticks, wait for some ticks and look back by some degrees, 5 in a tick.
                    {
                        var was=new V[2];                    // Where each boot was a frame ago.
                        WatchFeet(n=>new Sailor{Id=1,Mode=Mode.Deck,Yaw=first+turn*(35*Math.Clamp((n-20)/7f,0,1)-back*Math.Clamp((n-27-wait)*5f/back,0,1)),Pos=at},1.6f,false,60,1,1,(side,contact,walk,here,body,time)=>
                        {
                            float slide=MathF.Sqrt((here.X-was[side].X)*(here.X-was[side].X)+(here.Z-was[side].Z)*(here.Z-was[side].Z)); // How far it went along the deck in this frame, metres.
                            Check(time<.2f || slide<.004f || here.Y-Deck.Under(body,here)>.001f || was[side].Y-Deck.Under(body,was[side])>.001f,"A boot slides "+slide+" metres on "+boat+" at "+at+", first "+first+", turn "+turn*35+", wait "+wait+", back "+back+", side "+side+", "+time+" seconds");
                            was[side]=here;
                        });
                    }
                    foreach(var (low,high,_) in stairs)foreach(var end in new[]{low,high})foreach(float beyond in new[]{.05f,.08f,.10f,.12f,.15f,.20f,.25f})foreach(int yaw in new[]{0,90,180,270}) // The widest body stands just beyond the end of a stair.
                    {
                        var at=end+V.UnitZ*(beyond*Math.Sign(end.Z-(low.Z+high.Z)/2));at.Y=Deck.Floor(at);
                        WatchFeet(n=>new Sailor{Id=1,Mode=Mode.Deck,Yaw=yaw,Pos=at},1.5f,false,30,1,1,(side,contact,walk,here,body,time)=>
                        {
                            float off=here.Y-Deck.Under(body,here); // How far it is above the deck, metres.
                            Check(time<1.4f || MathF.Abs(off)<.002f,"A wide boot waits "+off+" above the deck, "+beyond+" beyond a stair of "+boat+", facing "+yaw);
                        },0,.24f);
                    }
                    for(int k=0;k<stairs.Count;k++)for(int seed=0;seed<480;seed++)
                    {
                        var (low,high,_)=stairs[k];
                        var random=new Random(seed);float Any(float least,float most)=>least+(most-least)*(float)random.NextDouble();
                        bool guest=seed%2==1,stops=seed%4<2; // stops: they walk along the deck and stop here. Otherwise they stand here and turn.
                        int frames=new[]{20,30,60,144}[seed/4%4];
                        float apart=new[]{.10f,.17f,.24f}[random.Next(3)]; // From the middle of the body to a boot, metres.
                        var end=random.Next(2)==0 ? low:high;
                        float place=end.Z+Any(-.6f,.6f);     // Where they stand in the end, metres along the deck.
                        float pace=stops ? new[]{1.95f,3.35f,5.6f}[random.Next(3)]*(random.Next(2)*2-1):0;int stop=30+random.Next(15); // Metres a second, and the tick in which they stop.
                        float yaw=Any(-180,180),spin=0;int until=20; // Where they face, degrees, how far they turn in a tick, and the tick in which that changes.
                        var path=new Sailor[200];
                        for(int n=0;n<path.Length;n++)
                        {
                            if(!stops && n==until){spin=random.Next(4)==0 ? 0:Any(-1,1)*(random.Next(3)==0 ? 60:900)*Motor.Dt;until+=2+random.Next(18);}
                            if(n>=110)spin=0;
                            yaw+=spin;
                            float along=place+pace*Motor.Dt*Math.Clamp(n-stop,-25,0),share=(along-low.Z)/(high.Z-low.Z);
                            var at=new V(low.X,share>=0 && share<=1 ? low.Y+(high.Y-low.Y)*share:Deck.Floor(new V(low.X,share<0 ? low.Y:high.Y,along)),along);
                            path[n]=new Sailor{Id=1,Mode=Mode.Deck,Yaw=yaw,Pos=at,Velocity=n==0 ? V.Zero:(at-path[n-1].Pos)/Motor.Dt};
                        }
                        var was=new V[2];var pointed=new float[2];float faced=0,twisted=0,before=0,now=0; // Where each boot was a frame ago and where it pointed, the same for the body and its twist, and the times of that frame and this one.
                        string when="";
                        WatchFeet(n=>path[Math.Min(n,path.Length-1)],stops ? 2:3.9f,guest,frames,seed,1,(side,contact,walk,here,body,time)=>
                        {
                            if(side==0){before=now;now=time;}
                            when=", "+boat+" stair "+k+", seed "+seed+", side "+side+", "+time+" seconds";
                            float jump=MathF.Abs(here.Y-was[side].Y)-1.3f*MathF.Abs(here.Z-was[side].Z)-1.2f*(now-before); // Metres up or down that neither the steepest slope nor a lift explains.
                            bool sill=MathF.Abs(Deck.Under(body,here)-Deck.Under(body,was[side]))-1.3f*MathF.Abs(here.Z-was[side].Z)>.05f; // The boot went over a sill in this frame. The Northbound's is 10 cm.
                            if(before>0)Check(jump<(walk || sill ? .101f:.07f),"A boot jumps "+jump+" metres up or down"+when);
                            float off=here.Y-Deck.Under(body,here); // How far it is above the deck, metres.
                            bool ledge=(here.Z-low.Z)*(here.Z-high.Z)>0 && MathF.Abs(off)>=.149f && MathF.Abs(here.Y-body.Y)<.002f; // It is off the stair and next to a ledge, at the height of the body.
                            if(time>(stops ? 1.9f:3.8f))Check(MathF.Abs(off)<.002f || ledge,"A boot waits "+off+" above the deck"+when);
                            was[side]=here;
                        },0,apart,(side,point,face,twist)=>
                        {
                            float wait=Math.Max(now-before,1/60f),turned=MathF.Abs(face-faced); // Seconds since the last frame, and how far the body turned, degrees.
                            float round=(MathF.Abs(MathF.IEEERemainder(point-pointed[side],360))-turned)/wait,bent=(MathF.Abs(twist-twisted)-turned)/wait; // How fast the boot and the hips turned on top of that, degrees a second.
                            if(before>0)Check(round<1200 && (side==0 || bent<1200),"A boot turns by "+round+" and the hips by "+bent+" degrees a second"+when);
                            pointed[side]=point;if(side==1){faced=face;twisted=twist;}
                        });
                    }
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }

        static void CrewFeet()
        {
            const float dt=1/60f;                            // Seconds a frame.
            var feet=new Stance();var contacts=new BootContact[2];
            var was=new V[2];var pointed=new float[2];       // Where each boot was on the deck last frame, metres, and where it pointed, degrees.
            var at=V.Zero;float yaw=0,phase=0;               // Where they stand, where they face in degrees, and how far through their steps they are.
            var high=new float[2];                           // How far each boot was off the deck last frame, metres.
            var tipped=new float[2];                         // Its toe down then, degrees.
            var swung=new bool[2];                           // Whether it was in the swing of a stride then.
            float most=0;                                    // Farthest a boot moved in one frame, metres.
            for(int n=0;n<600;n++)
            {
                bool walk=n>=300 && n<480;
                float turn=n>=60 && n<84 ? 10:n>=150 && n<160 ? 2:n>=290 && n<300 ? 2.5f:n>=360 && n<400 ? 1.5f:n>=430 && n<433 ? 15:0; // Degrees this frame: a spin of 240, a look of 20, a turn of 25 just before the walk, and 60 and then 45 in it.
                yaw+=turn;
                float a=yaw*MathF.PI/180;var ahead=new V(MathF.Sin(a),0,MathF.Cos(a));var across=new V(MathF.Cos(a),0,-MathF.Sin(a)); // The body's frame.
                float pace=walk ? 3.35f:0;
                var way=n>=450 && n<480 ? across:ahead;      // Where they walk: ahead, and to the right for the last half second.
                if(walk){at+=way*pace*dt;phase+=pace*dt/.9721f;} // .9721: one step at this pace, metres.
                feet.Follow(1,yaw,walk,dt);
                for(int side=0;side<2;side++)
                {
                    var rest=new V(side==0 ? -.125f:.125f,.135f,.035f);
                    var shift=contacts[side].Sample(at+across*rest.X+ahead*rest.Z,walk ? way:V.Zero,phase%2,side==0 ? -1:1,pace,.8f,1,V.Dot(way,ahead));
                    feet.Boot(side,walk,contacts[side],new V(V.Dot(shift,across),shift.Y,V.Dot(shift,ahead)),rest,dt,out var place,out float tilt,out float point);
                    var now=at+across*(rest.X+place.X)+ahead*(rest.Z+place.Z);
                    float move=V.Distance(now,was[side]);
                    bool swings=walk && !contacts[side].Planted;
                    if(n>0)
                    {
                        most=Math.Max(most,move);
                        if(n>=150 && n<160)Check(move<.0001f && Math.Abs(yaw+point-pointed[side])<.01f,"A boot turns with a look aside");
                        Check(move<.004f || Math.Max(place.Y,high[side])>.001f || swings || swung[side],"A boot slides "+move+" at frame "+n);
                        Check(Math.Abs(yaw+point-pointed[side])<20,"A boot spins "+(yaw+point-pointed[side])+" at frame "+n);
                        Check(Math.Abs(yaw+point-pointed[side])<.6f || Math.Max(place.Y,high[side])>.001f || swings || swung[side],"A boot twists on the deck by "+(yaw+point-pointed[side])+" degrees at frame "+n);
                        Check(Math.Abs(tilt-tipped[side])<15,"A boot tips "+(tilt-tipped[side])+" degrees at frame "+n);
                    }
                    Check(place.Y>=0,"A sole under the deck");
                    was[side]=now;pointed[side]=yaw+point;high[side]=place.Y;swung[side]=swings;tipped[side]=tilt;
                }
                if(n==289)Check(Math.Abs(feet.Twist)<=Stance.TurnFeet && feet.Still>2,"They do not come to rest");
            }
            Check(most<.16f,"A boot jumps "+most);           // A swinging boot goes about .12 at this pace.
            for(int seed=0;seed<400;seed++)                  // They look around while they walk, stop and go on. No boot twists on the deck.
            {
                feet=new Stance();contacts=new BootContact[2];
                var random=new Random(seed);float spin=random.Next(-6,7),z=0,steps=(float)random.NextDouble()*2; // Degrees they turn in a frame, metres they walked and the stride's phase.
                int stop=20+random.Next(40),go=stop+1+random.Next(20); // The frames in which they stop and go on.
                for(int n=0;n<120;n++)
                {
                    bool walk=n>=5 && (n<stop || n>=go);
                    yaw=n<90 && walk ? yaw+spin:yaw;if(walk){z+=3.35f*dt;steps+=3.35f*dt/.9721f;}
                    float a=yaw*MathF.PI/180;var ahead=new V(MathF.Sin(a),0,MathF.Cos(a));var across=new V(MathF.Cos(a),0,-MathF.Sin(a)); // The body's frame.
                    feet.Follow(1,yaw,walk,dt);
                    for(int side=0;side<2;side++)
                    {
                        var rest=new V(side==0 ? -.125f:.125f,.135f,.035f);
                        var shift=contacts[side].Sample(V.UnitZ*z+across*rest.X+ahead*rest.Z,walk ? V.UnitZ:V.Zero,steps%2,side==0 ? -1:1,walk ? 3.35f:0,.8f,1,ahead.Z);
                        feet.Boot(side,walk,contacts[side],new V(V.Dot(shift,across),shift.Y,V.Dot(shift,ahead)),rest,dt,out var place,out _,out float point);
                        float twist=MathF.IEEERemainder(yaw+point-pointed[side],360); // How far the boot turned on the deck, degrees.
                        Check(n==0 || MathF.Abs(twist)<1 || Math.Max(place.Y,high[side])>.001f || walk && !contacts[side].Planted,"A boot twists on the deck by "+twist+" degrees at frame "+n+", turning "+spin+", seed "+seed);
                        pointed[side]=yaw+point;high[side]=place.Y;
                    }
                }
            }
            for(int tap=0;tap<80;tap++)                      // A tap on a walk key, with the stride at any point. No sole goes under the deck.
            {
                feet=new Stance();contacts=new BootContact[2];
                for(int n=0;n<30;n++)for(int side=0;side<2;side++)
                {
                    bool walk=n>4 && n<5+tap%8;              // For up to seven frames.
                    if(side==0)feet.Follow(1,0,walk,dt);
                    var rest=new V(side==0 ? -.125f:.125f,.135f,.035f);
                    var shift=contacts[side].Sample(new V(rest.X,0,rest.Z+n*3.35f*dt),walk ? V.UnitZ:V.Zero,(tap*.025f+n*3.35f*dt/.9721f)%2,side==0 ? -1:1,3.35f,.8f);
                    feet.Boot(side,walk,contacts[side],shift,rest,dt,out var place,out _,out _);
                    Check(place.Y>=0,"A sole goes "+place.Y+" under the deck in a tap");
                }
            }
            for(int turn=0;turn<80;turn++)                   // Someone who turns back at any point of a stride. The toe doesn't flip.
            {
                feet=new Stance();contacts=new BootContact[2];tipped=new float[2];
                float along=0;                                 // How far along they are, metres.
                for(int n=0;n<90;n++)
                {
                    int way=n<40+turn/2 ? 1:-1;              // Forward, then backward, still facing forward.
                    along+=way*3.35f*dt;feet.Follow(1,0,true,dt);
                    for(int side=0;side<2;side++)
                    {
                        var rest=new V(side==0 ? -.125f:.125f,.135f,.035f);
                        var shift=contacts[side].Sample(new V(rest.X,0,rest.Z+along),V.UnitZ*way,(turn*.025f+n*3.35f*dt/.9721f)%2,side==0 ? -1:1,3.35f,.8f,1,way);
                        feet.Boot(side,true,contacts[side],shift,rest,dt,out _,out float tilt,out _);
                        Check(n==0 || Math.Abs(tilt-tipped[side])<20,"A boot tips "+(tilt-tipped[side])+" degrees when they turn back"); // It eases over by as much as 60.
                        tipped[side]=tilt;
                    }
                }
            }
            // The phase catches up forward after lost updates, and rounding doesn't send it round.
            Check(Math.Abs(SeaMotion.FollowPhase(.2f,1.5f,.5f,.1f)-.85f)<.0001f && Math.Abs(SeaMotion.FollowPhase(.5f,.49999f,.5f,.1f)-.5f)<.001f,"The walk runs back");
            // A boot that is down stays where it landed, on the deck and on stairs, and comes down once for every two steps. The frames are as uneven as in the game.
            foreach(int frames in new[]{10,20,30,60})foreach(float pace in new[]{1f,3.35f,5.6f})foreach(float legs in new[]{.7f,1,1.3f}) // frames: a second. pace: metres a second. legs: against the Fisherman's.
            foreach(float slope in new[]{0f,1,-1})for(int start=0;start<8;start++) // slope: metres up for each metre ahead. start: quarters of a step.
            {
                var random=new Random(start);
                float stride=Math.Clamp(.55f+.126f*pace,.72f,1.26f),time=0,shown=start*.25f; // One step in metres, seconds since they set off, and the phase as it is drawn.
                var forward=V.Normalize(new V(0,slope,1));
                feet=new Stance();contacts=new BootContact[2];
                var spot=new V[2];var down=new bool[2];var landings=new int[2]; // Where each boot was drawn last frame, whether it was down, and how often it came down.
                var flown=new bool[2];                       // Whether it has left the deck since the walk began. Before that it still makes up the ground from where it stood.
                feet.Follow(1,0,false,.02f);                 // They stand first.
                for(int side=0;side<2;side++)feet.Boot(side,false,contacts[side],V.Zero,new V(side==0 ? -.125f:.125f,.135f,.035f),.02f,out _,out _,out _);
                for(int n=0;time<6;n++)
                {
                    float wait=n%(2*frames)==frames ? .25f:(.6f+.8f*(float)random.NextDouble())/frames; // Seconds this frame takes. Every two seconds a long one.
                    time+=wait;
                    float latest=start*.25f+MathF.Floor(time*50)/50*pace/stride; // The phase in the last snapshot. There are 50 a second.
                    shown=SeaMotion.FollowPhase(shown,latest%2,1-MathF.Exp(-wait*33),.1f);
                    var body=forward*(pace*time);
                    feet.Follow(1,0,true,wait);
                    for(int side=0;side<2;side++)
                    {
                        var rest=new V(side==0 ? -.125f:.125f,.135f,.035f);
                        var foot=body+new V(rest.X,0,rest.Z);
                        var shift=contacts[side].Sample(foot,forward,shown,side==0 ? -1:1,pace,.8f,legs);
                        feet.Boot(side,true,contacts[side],shift,rest,wait,out var place,out _,out _);
                        var here=foot+place;bool planted=contacts[side].Planted;
                        string when=" at pace "+pace+", "+frames+" frames, legs "+legs+", slope "+slope;
                        flown[side]|=down[side] && !planted;
                        if(planted)Check(V.Distance(contacts[side].Anchor,foot)<.36f*legs+.051f,"A boot is out of reach, "+V.Distance(contacts[side].Anchor,foot)+when);
                        if(planted && flown[side])Check(V.Distance(here,contacts[side].Anchor)<.001f && (slope!=0 || Math.Abs(place.Y)<.001f),"A boot is off its spot by "+V.Distance(here,contacts[side].Anchor)+when);
                        if(planted && down[side] && flown[side])Check(V.Distance(here,spot[side])<.001f,"A boot slides "+V.Distance(here,spot[side])+when);
                        if(planted && !down[side])landings[side]++;
                        spot[side]=here;down[side]=planted;
                    }
                }
                float due=time*pace/stride/2;                // How often each boot should have come down. At 10 frames a second a quick step can fall between two of them.
                for(int side=0;side<2;side++)Check(landings[side]<=due+1 && landings[side]>=(frames<20 ? .4f:.8f)*due-1,"A boot lands "+landings[side]+" times, not "+due+", at pace "+pace+", "+frames+" frames, legs "+legs);
            }
        }
        // A chosen look survives saving and sending, and nothing another player sends can pick an item that does not exist.
        static void CrewLooks()
        {
            int[] counts={3,4,6,5,5,6,6,3,7,7},usual={1,0,0,0,0,0,0,0,0,0},worn={2,3,5,4,4,5,5,2,6,6}; // Items per slot, the usual look, and the last item of each.
            var back=CrewLook.Unpack(CrewLook.Pack(worn),counts,usual);
            for(int i=0;i<worn.Length;i++)Check(back[i]==worn[i],"Look slot "+i);
            Check(CrewLook.Unpack(0,counts,usual)[0]==1,"Usual look");
            Check(CrewLook.Pack(new int[10])!=0,"First items are still a choice");
            var wild=CrewLook.Unpack(ulong.MaxValue,counts,usual);
            for(int i=0;i<wild.Length;i++)Check(wild[i]==0,"Unknown item "+i);
        }
        // The crew's arms and legs keep their length wherever the hand or boot is asked to go.
        static void CrewReach()
        {
            const float upper=.27f,lower=.24f;                  // Bone lengths, metres.
            var root=new V(.2f,1.3f,0);
            var bend=new V(.7f,0,-.5f);                         // The way the elbow points.
            foreach(var way in new[]{V.UnitX,-V.UnitY,V.UnitZ,Vector3.Normalize(bend)})
                foreach(float far in new[]{0,.05f,.3f,.51f,2})
                {
                    var hand=root+way*far;
                    var joint=CrewLimb.Joint(root,ref hand,upper,lower,bend);
                    Check(MathF.Abs(V.Distance(root,joint)-upper)<.001f && MathF.Abs(V.Distance(joint,hand)-lower)<.001f,"limb stretched");
                    if(far==.3f)Check(V.Distance(hand,root+way*far)<.001f,"hand missed a point in reach");
                }
        }
        static void Run(Watch w,int ticks,bool grip=true)
        {
            var input=new Command[6];
            for(int i=0;i<6;i++)
                input[i]=new Command{Yaw=w.Crew[i].Yaw,Pitch=w.Crew[i].Pitch,Keys=grip ? Buttons.Grip : 0};
            for(int n=0;n<ticks;n++) w.Tick(input,Level,Level,sea);
        }
        static void GripLifetime()
        {
            var w=Pair();w.Join(3);w.Crew[2].Board(new V(.35f,0,-2.2f));
            Check(Do(w,CrewAction.Grab),"Standing grab");
            Check(!Do(w,CrewAction.Grab,2,1) && !Do(w,CrewAction.Grab,2,0),"Grab chain");
            Check(!Do(w,CrewAction.Throw),"Throw before lift");
            Check(!Do(w,CrewAction.BreakFree,2,0),"Third-party escape");
            Run(w,20);
            Check(w.Crew[1].Mode==Mode.Held && w.Crew[1].Pos.Y>.45f,"Lift");
            Check(Do(w,CrewAction.BreakFree,1,0),"Passenger escape");
            Check(w.Crew[0].Partner==0 && w.Crew[1].Protected==250,"Release immunity");
            Run(w,249);
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Early re-grab");
            Run(w,1);
            Check(Do(w,CrewAction.Grab,gesture:11),"Second grip after 5s");
            Check(!Do(w,CrewAction.Release,gesture:1),"Stale release");
            Check(Do(w,CrewAction.Release,gesture:11),"Release before acknowledgement");
            Check(!Do(w,CrewAction.Release,gesture:11),"Duplicate release");
        }
        static void SafeCarry()
        {
            var w=Pair();w.SetPranks(false);
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Pranks disabled");
            w.Crew[1].KnockDown();
            Check(Do(w,CrewAction.Grab),"Assist while protected");
            var inputs=new Command[6];
            inputs[0]=new Command{Z=1,Keys=Buttons.Grip|Buttons.Sprint|Buttons.Jump};
            for(int i=0;i<145;i++)
            {
                w.Tick(inputs,Level,Level,sea);
                var p=w.Crew[1].Pos;p.Y=0;
                Check(w.Crew[0].Mode==Mode.Deck && w.Crew[1].Mode==Mode.Held &&
                    Deck.Supported(p) && !Deck.Blocked(p,1.78f,w.Cargo),"Invalid carry position");
            }
            Check(w.Crew[0].Pos.Z>2.8f,"Carried through door");
            w.SetPranks(true);
            Check(!Do(w,CrewAction.Throw),"Rescue became prank");
            Check(Do(w,CrewAction.Release) && w.Crew[1].Mode==Mode.Deck,"Assisted stand");
        }
        static void ThrowAndRecover()
        {
            var w=Pair();
            w.Crew[0].Board(new V(0,0,-4.3f));w.Crew[1].Board(new V(0,0,-3.3f));
            w.Crew[0].Pitch=18;
            Check(Do(w,CrewAction.Grab),"Take passenger");Run(w,20);
            Check(Do(w,CrewAction.Throw),"Release throw");
            Check(w.Crew[1].Mode==Mode.Air && w.Crew[1].Velocity.Z>5,"Throw trajectory");
            for(int t=0;t<100 && w.Crew[1].Mode==Mode.Air;t++) Run(w,1);
            Check(w.Crew[1].Mode==Mode.Down && w.Crew[1].Protected==250,"Hard landing");
            Run(w,149);
            Check(w.Crew[1].Mode==Mode.Down,"Premature get-up");
            Run(w,1);
            Check(w.Crew[1].Mode==Mode.Deck && w.Crew[1].Protected==100,"Timed recovery");
            w=Pair();w.Crew[0].Yaw=180; w.Crew[1].Board(new V(0,0,-3.2f));
            Check(Do(w,CrewAction.Grab),"Stern grab");Run(w,20);
            Check(Do(w,CrewAction.Throw),"Stern throw");
            Run(w,90);Check(w.Crew[1].Mode==Mode.Swim,"Throw into sea");
        }
        static void ShoveAndCatch()
        {
            Watch w=Pair();w.Crew[0].Yaw=90;
            w.Crew[0].Board(new V(.8f,0,-2));w.Crew[1].Board(new V(1.72f,0,-2));
            Check(Do(w,CrewAction.Shove),"Side shove");Run(w,5);
            Check(w.Crew[1].Mode==Mode.Down && w.Crew[1].Pos.X<1.93f,"Rail blocked shove");
            w=Pair();w.Crew[0].Yaw=180;
            w.Crew[0].Board(new V(0,0,-4.53f));w.Crew[1].Board(new V(0,0,-5.2f));
            Check(Do(w,CrewAction.Shove),"Stern shove");Run(w,6);
            Check(w.Crew[1].Mode==Mode.Air,"Crossed stern");
            w.Join(3);w.Crew[2].Board(new V(.05f,0,-5));
            Check(!Do(w,CrewAction.Grab,0,2),"Ignored falling target");
            w.SetPranks(false);
            Check(Do(w,CrewAction.Grab),"Catch through stern gap");
            Run(w,22);Check(Do(w,CrewAction.Release),"Release after rescue");
            Check(w.Crew[1].Mode==Mode.Deck && Deck.Supported(w.Crew[1].Pos),"Stranded rescue");
        }
        static void GripCleanup()
        {
            foreach(int id in new[]{1,2})
            {
                var w=Pair();Check(Do(w,CrewAction.Grab),"Grab disconnect");
                w.Leave((ulong)id);w.Leave((ulong)id);
                Check(w.Crew[2-id].Mode==Mode.Deck && w.Crew[2-id].Partner==0,"Orphan");
                Check(w.Join(9)==id-1 && w.Crew[id-1].Partner==0,"Slot reuse");
            }
            var v=Pair();Do(v,CrewAction.Grab);Run(v,15,false);
            Check(v.Crew[1].Mode==Mode.Deck && v.Crew[0].Partner==0,"Lost grip input");
            v=Pair();Do(v,CrewAction.Grab);v.SetPranks(false);
            Check(v.Crew[1].Partner==0 && v.Crew[1].Protected==250,"Host cancelled prank");
            v=Pair();Do(v,CrewAction.Grab);v.Act(0,ActionKey.Overboard,Level);
            Check(v.Crew[1].Partner==0 && v.Crew[0].Mode==Mode.Air,"Forced overboard");
            v=Pair();Do(v,CrewAction.Grab);v.Reset();
            Check(v.Crew[0].Partner==0 && v.Crew[1].Partner==0,"Reset grip");
        }
        static void CrewPermissions()
        {
            var w=Pair();w.Crew[1].Braced=1;
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Brace");
            w.Crew[1].Braced=0;
            w.Crew[0].Board(new V(.94f,0,.34f));w.Crew[1].Board(new V(.94f,0,1.5f));
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Cabin wall");
            w=Pair();w.Crew[1].Mode=Mode.Helm;w.Pilot=2;
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Station safety");
            w=Pair();w.Line=new Ring{State=RingMode.Held,User=1};
            Check(!Do(w,CrewAction.Grab) && !Do(w,CrewAction.Shove),"Ring hands occupied");
            w=Pair();w.Box.Owner=1;w.Box.Mode=ToteMode.Held;
            Check(!Do(w,CrewAction.Grab),"Tote hands occupied");
            w=Pair(); w.Crew[0].Board(Deck.Pilot);w.Crew[1].Board(Deck.Pilot-V.UnitZ);
            w.Crew[0].Yaw=180;
            Check(Do(w,CrewAction.Grab),"Near console");
            w.Act(0,ActionKey.Use,Level);
            Check(w.Pilot==0,"Helm with passenger");
            Check(!w.HandleTote(1,ToteAction.Take,w.Box.Revision,Level),"Tote with passenger");
        }
    }
}
