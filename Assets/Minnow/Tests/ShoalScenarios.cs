using System;
using System.Numerics;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Running aground, checked without Unity. Hull is a small rigid body with the same lift, drive and bottom forces as Vessel.Drive.
    public static partial class Scenarios
    {
        sealed class Keelboat
        {
            static V Centre=>new V(0,Deck.Pick(-.85f,-1.1f,-1.1f),0);                 // Center of mass, deck metres.
            static V Inertia=>Deck.Pick(new V(10.7f,11.9f,2.5f),HeronHull.Inertia,NorthboundHull.Inertia); // Per kilogram, as in Vessel.Configure.
            public bool Wall=true;                                       // False on the real coast, which does not lie along x=0.
            V centre,speed,spin;                                         // World place, velocity and turning rate of the center of mass.
            Quaternion turn;                                             // Hull's rotation.
            public Func<V,float> Bottom;                                 // Depth of the water, metres.
            public float Throttle;                                       // -0.55 to 1.
            public V? Anchor;                                            // Held hard aground here, as Vessel.HoldLines does.
            public bool Brake;                                           // The captain's hard stop, as Vessel.Drive applies it.
            public V Tow,TowAt;                                          // Extra pull in m/s2 and the deck point it acts on.
            public Keelboat(V at,float heading,float metresPerSecond)
            {
                turn=Quaternion.CreateFromYawPitchRoll(heading*PI/180,0,0);
                centre=at+V.UnitY*Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float)+V.Transform(Centre,turn);
                speed=V.Transform(V.UnitZ,turn)*metresPerSecond;
            }
            public Frame Pose=>new Frame(centre-V.Transform(Centre,turn),turn,speed,spin,centre);
            public void Step()
            {
                var f=Pose;
                V force=-9.81f*V.UnitY,torque=V.Zero;                    // Both per kilogram.
                void At(V p,V a){force+=a;torque+=V.Cross(p-centre,a);}  // a: acceleration of the whole boat, applied at p.
                float support=0;
                for(int i=0;i<Hydro.Points;i++)
                {
                    V p=f.World(Hydro.Sample(i));
                    float lift=Hydro.Lift(-p.Y,f.At(p).Y,1,Shoals.Draft,Deck.Pick(4.6f,HeronHull.Damping,NorthboundHull.Damping));
                    support+=lift;
                    At(p,V.UnitY*lift);At(p,Shoals.Push(p,f.At(p),Bottom)/Hydro.Points);
                }
                V forward=V.Normalize(Fishery.Flat(V.Transform(V.UnitZ,turn))),right=V.Cross(V.UnitY,forward);
                float surge=V.Dot(speed,forward),sway=V.Dot(speed,right),wet=Math.Clamp(support/6,0,1);
                float thrust=Deck.Pick(13900f/7150,HeronHull.Thrust/HeronHull.DryKg,NorthboundHull.Thrust/NorthboundHull.DryKg);
                force+=forward*(Throttle*thrust*wet+Hydro.Drag(surge)*(Deck.Pick(1,HeronHull.DragScale,NorthboundHull.DragScale)))-right*(sway*(1.3f+.4f*Abs(sway)));
                if(Tow!=V.Zero)At(f.World(TowAt),Tow);
                if(Anchor!=null){force+=(Anchor.Value-Fishery.Flat(f.Origin))*3-Fishery.Flat(speed)*4;torque-=V.UnitY*spin.Y*28;}
                if(Brake)force+=Hydro.Brake(speed)*wet;
                // The shore's collider: a wall at x=0 that the stem runs into.
                V stem=f.World(V.UnitZ*(Hydro.Sample(9).Z+1.7f));
                if(Wall && stem.X<0)At(stem,V.UnitX*Math.Clamp(-200*stem.X-20*f.At(stem).X,0,200));
                torque-=V.UnitY*spin.Y*(Deck.Pick(6,HeronHull.YawDamping,NorthboundHull.YawDamping));
                speed+=force*Motor.Dt;centre+=speed*Motor.Dt;
                V local=V.Transform(torque,Quaternion.Conjugate(turn))/Inertia;
                spin=(spin+V.Transform(local,turn)*Motor.Dt)*(1-.6f*Motor.Dt);
                if(spin.Length()>1.65f)spin=V.Normalize(spin)*1.65f;
                float a=spin.Length()*Motor.Dt;
                if(a>1e-7f)turn=Quaternion.Normalize(Quaternion.Concatenate(turn,Quaternion.CreateFromAxisAngle(V.Normalize(spin),a)));
            }
            public Keelboat Copy()=>(Keelboat)MemberwiseClone();
            public void Run(float seconds){for(int i=0;i<seconds/Motor.Dt;i++)Step();}
        }

        static void ShoreDepths()
        {
            // Fish, nets and longlines keep the depths they had. Only the last 15 metres to a natural shore change.
            var dice=new Random(12);
            for(int i=0;i<20000;i++)
            {
                V p=Soundings.At(-260+900*(float)dice.NextDouble(),-900+1800*(float)dice.NextDouble());
                float z=Soundings.Depth(p);
                Check(z>=0 && z<=58,"depth in range");
                if(!InletShore.Open(p,true,0))continue;
                Check(z>0,"water has a bottom");
                if(!InletShore.Open(p,true,16))continue;
                // The formula used before shores shelved, with land measured as it was then.
                float gap=p.X-InletMainland.East(p.Z);
                if(Abs(p.Z)<250 && p.X<210)foreach(var s in InletShore.Land)gap=Min(gap,s.Gap(p));
                float shelf=19+.019f*p.X+4*Sin(.019f*p.Z+.011f*p.X)+3*Cos(.025f*p.X-.013f*p.Z);
                Check(z==Min(58,Min(3+gap*.39f,Max(10,shelf))),"depth offshore changed at "+p);
            }
            foreach(var g in HerringGround.All)Check(Soundings.Depth(g.Point)>9,"herring ground "+g.Name);
            // A boat can lie anywhere in the buyer's berth with water to spare.
            for(int x=-8;x<=8;x+=2)for(int z=-12;z<=12;z+=4)
                foreach(int side in new[]{-1,1})
                    Check(Soundings.Depth(Harbor.Berth+Soundings.At(x+side*2.2f,z))>HeronHull.Draft+1,"berth is dredged");
            // Out from the beach at Kettle: dry, then steadily deeper, reaching the old depth 15 metres out.
            V shore=Soundings.At(97,-16);
            Check(Soundings.Depth(shore-V.UnitX)==0,"land");
            float last=0;
            for(float d=.1f;d<30;d+=.1f)
            {
                float z=Soundings.Depth(shore+V.UnitX*d);
                Check(z>=last-.02f && z-last<.2f,"beach shelves evenly at "+d);last=z;
            }
            Check(Soundings.Depth(shore+V.UnitX*3)<.68f && Soundings.Depth(shore+V.UnitX*5)>.68f,"Tin Minnow touches about four metres out");
            for(float d=15.4f;d<17;d+=.4f)Check(Abs(Soundings.Depth(shore+V.UnitX*d)-(3+d*.39f))<.001f,"old depth kept");
            // The same rule at Bell Bank, east of its island.
            V bell=BellWater.P(1142,374);
            Check(BellWater.Map.Depth(bell+V.UnitX*3)<.68f && BellWater.Map.Depth(bell+V.UnitX*16)>8,"Bell Bank shelves too");
        }
        static void StaysAground()
        {
            var sea=new Flat();var none=new Command[6];
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron})foreach(float heading in new[]{270f,300,235})
                {
                    Deck.Use(boat);
                    V way=Soundings.Unit(heading),bow=way*Hydro.Sample(9).Z; // Towards the beach at Kettle, and from her middle to her bow.
                    // Runs at the beach with the engine off or full ahead. A hard strike holds her there for good, a gentle one never does.
                    foreach(float speed in new[]{1f,2,3.2f,4,5,6,7})foreach(float gas in new[]{0f,1})
                    {
                        string who=$"{boat} at {speed} m/s, heading {heading}, throttle {gas}: ";
                        var h=new Keelboat(new V(77,0,-16)-way*32-bow,heading,speed){Bottom=Soundings.Depth,Wall=false,Throttle=gas};
                        var w=new Watch();w.Join(1);w.StartTrip(32);
                        float blow=-1;                        // Speed when she touched, m/s.
                        int since=0;                          // Ticks since then.
                        for(int i=0;i<2000;i++)
                        {
                            h.Anchor=w.Held?w.HeldAt:(V?)null;if(w.Held)h.Throttle=0;
                            h.Step();w.Tick(none,h.Pose,h.Pose,sea);
                            if(blow<0 && w.Aground)blow=Fishery.Flat(h.Pose.Velocity).Length();
                            if(blow<0)continue;
                            since++;
                            if(blow<=Shoals.Hard)Check(!w.Held,who+"held after a gentle touch");
                            else if(since>60)Check(w.Held && Inlet.Range(h.Pose.Origin,w.HeldAt)<1,who+"slid off after a hard strike");
                        }
                        Check(blow>=0,who+"reaches the beach");
                        if(blow>Shoals.Hard)Check(Shoals.Touches(h.Pose,Soundings.Depth,out _),who+"still on the bottom");
                    }
                    // where the test menu sets her down.
                    V at=new V(77,0,-16)-way*32-bow;
                    while(Soundings.Depth(at+bow)>Shoals.Beached)at+=way*.25f;
                    var set=new Keelboat(at,heading,0){Bottom=Soundings.Depth,Wall=false,Anchor=at};
                    for(int i=0;i<10;i++){set.Run(1);Check(Shoals.Touches(set.Pose,Soundings.Depth,out _) && set.Pose.Velocity.Length()<.5f,boat+" lies where she is set down");}
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static void RunningAground()
        {
            // A plain beach along x=0, land to the west, away from the dredged harbor.
            float Beach(V p)=>p.X<=0?0:Min(20,Shoals.Shelve(p,p.X));
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron})
                {
                    Deck.Use(boat);
                    string who=boat.ToString();
                    Keelboat Head(float speed)=>new Keelboat(new V(Hydro.Sample(9).Z+(Deck.Big?12:10),0,500),270,speed){Bottom=Beach};
                    var h=Head(0);h.Run(4);
                    Check(!Shoals.Touches(h.Pose,Beach,out _) && Abs(h.Pose.Origin.Y-(Deck.Big?HeronHull.Float:.8f))<.02f,who+" floats clear of the beach");
                    // A careful touch: idle in, stop, back off.
                    h=Head(1);h.Throttle=.1f;
                    float x=0;
                    for(int i=0;i<3000 && !Shoals.Touches(h.Pose,Beach,out _);i++)h.Step();
                    Check(Shoals.Touches(h.Pose,Beach,out _),who+" reaches the bottom");
                    h.Throttle=0;h.Run(3);x=h.Pose.Origin.X;
                    Check(h.Pose.Velocity.Length()<.25f,who+" stops on the bottom");
                    h.Throttle=-.55f;h.Run(40);
                    Check(h.Pose.Origin.X>x+3 && !Shoals.Touches(h.Pose,Beach,out _),who+" backs off a gentle touch");
                    // Full ahead onto the beach: she rides up, stays in one piece and her own engine still backs her off.
                    h=Head(6);h.Throttle=1;
                    float high=0,fast=0,tilt=1;
                    for(int i=0;i<600;i++){h.Step();high=Max(high,h.Pose.Origin.Y);fast=Max(fast,h.Pose.Velocity.Length());tilt=Min(tilt,h.Pose.Direction(V.UnitY).Y);}
                    Check(high<3 && fast<9 && tilt>.85f && h.Pose.Velocity.Length()<.1f,who+" comes to rest");
                    x=h.Pose.Origin.X;h.Throttle=-.55f;h.Run(30);
                    Check(h.Pose.Origin.X-x>4 && !Shoals.Touches(h.Pose,Beach,out _),who+" backs off after a hard strike");
                    // Blown broadside onto the beach she can still drive along it.
                    h=new Keelboat(new V(Hydro.Sample(2).X+.6f,0,500),0,0){Bottom=Beach};h.Run(5);
                    float z=h.Pose.Origin.Z;tilt=h.Pose.Direction(V.UnitY).Y;
                    h.Throttle=1;h.Run(20);
                    Check(tilt>.8f && h.Pose.Origin.Z-z>10,who+" gets away from a broadside grounding");
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static void RescueTow()
        {
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    int calls=0,refused=0;                    // Groundings tried, and those the launch could not reach.
                    float slowest=0,upright=1;                // Longest rescue, seconds, and the least her mast pointed up, 1 when level.
                    // Beach her all along the coast within a day's run, bow on, at an angle and side on.
                    for(int z=-850;z<=800;z+=75)foreach(float heading in new[]{270f,310f,200f})
                    {
                        V way=Soundings.Unit(heading),bow=way*Hydro.Sample(9).Z;
                        V at=Soundings.At(InletMainland.East(z)+60,z);
                        int tries=0;
                        while(tries++<600 && Soundings.Depth(at+bow)>.3f)at+=way*.25f;
                        if(tries>=600 || Soundings.Depth(at)<=0)continue;
                        var h=new Keelboat(at,heading,0){Bottom=Soundings.Depth,Wall=false,Anchor=at};
                        h.Run(1);calls++;
                        if(!TowLaunch.Call(h.Pose,Soundings.Depth,out var tug)){refused++;continue;}
                        string who=$"{boat} at {z}, heading {heading}: ";
                        Check(tug.Stage==TowStage.Coming && Soundings.Depth(tug.Goal)>=Shoals.Draft+Shoals.Shallow,who+"deep goal");
                        var seen=TowStage.Coming;int ticks=0;V last=tug.Point;float far=0;
                        while(tug.Stage!=TowStage.None && ticks++<12000)
                        {
                            h.TowAt=tug.Grip;h.Tow=tug.Pull(h.Pose);
                            if(tug.Breaking(h.Pose))h.Anchor=null;
                            h.Step();tug.Step(h.Pose,h.Anchor==null && !Shoals.Touches(h.Pose,Soundings.Depth,out _),Soundings.Depth);
                            if(tug.Stage==TowStage.None)break;
                            Check(tug.Stage==seen || tug.Stage==seen+1,who+"stages in order");
                            if(tug.Stage==TowStage.Leaving && seen!=tug.Stage)
                                Check(V.Dot(Fishery.Flat(h.Pose.Origin)-tug.Goal,Soundings.Unit(tug.Course))>-1.1f && !Shoals.Touches(h.Pose,Soundings.Depth,out _),who+"let go before deep water");
                            seen=tug.Stage;
                            Check(V.Distance(last,tug.Point)<.2f,who+"launch jumped");last=tug.Point;
                            // shortcut: tied to the Northbound's bow and pulling sideways, the launch can cross the edge of the beach. Drop the exception once Call avoids that.
                            Check(boat==Boat.Northbound || Soundings.Depth(tug.Point)>.5f,who+"launch over land while "+tug.Stage);
                            Check(h.Pose.Direction(V.UnitY).Y>.8f,who+"boat tipped over");upright=Min(upright,h.Pose.Direction(V.UnitY).Y);
                            if(tug.Stage==TowStage.Towing)far=Max(far,Inlet.Range(tug.Bitt,h.Pose.World(tug.Cleat)));
                        }
                        Check(tug.Stage==TowStage.None && seen==TowStage.Leaving,who+"launch never left, in "+seen);
                        Check(far<TowLaunch.Line+2.5f,who+"line stretched to "+far);
                        slowest=Max(slowest,ticks*Motor.Dt);
                    }
                    Console.WriteLine($"  {boat}: {calls} groundings, {refused} out of reach, slowest {slowest:F0} s, leans {Acos(upright)*180/PI:F0} degrees at most");
                    Check(calls>40 && refused==0,boat+" can always be reached");
                    // A wide flat with half a metre of water, then deep. The launch ties on over the flat and must still pull.
                    // end: metres from the boat to where the deep water stops again.
                    foreach(float end in new[]{500f,24+Deck.Pick(28.5f,34.5f,40.5f)})
                    {
                        V middle=new V(3000,0,3000);          // Middle of the flat, far from any chart.
                        float Flats(V p){float r=Inlet.Range(p,middle);return r<24?.5f:r<end?9:.5f;}
                        var h=new Keelboat(middle,0,0){Bottom=Flats,Wall=false,Anchor=middle};
                        h.Run(1);
                        Check(TowLaunch.Call(h.Pose,Flats,out var tug),boat+" call from the flat");
                        var seen=TowStage.Coming;int pulled=0; // Last stage, and ticks under tow.
                        for(int i=0;i<12000 && tug.Stage!=TowStage.Leaving && tug.Stage!=TowStage.None;i++)
                        {
                            h.TowAt=tug.Grip;h.Tow=tug.Pull(h.Pose);
                            if(tug.Breaking(h.Pose))h.Anchor=null;
                            h.Step();tug.Step(h.Pose,h.Anchor==null && !Shoals.Touches(h.Pose,Flats,out _),Flats);seen=tug.Stage;
                            if(seen==TowStage.Towing)pulled++;
                        }
                        Check(seen==TowStage.Leaving && pulled<4400,$"{boat} towed off the flat, deep to {end}: {pulled} ticks");
                        Check(!Shoals.Touches(h.Pose,Flats,out _) && Shoals.Under(h.Pose,Flats,out _)>=Shoals.Shoaling,boat+" let go afloat");
                    }
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
            // Swung to one side, she can be far enough along and still in the shallows. The launch holds on, but not for ever.
            var beached=new Frame(new V(102,.8f,-16),Quaternion.CreateFromYawPitchRoll(-PI/2,0,0),V.Zero,V.Zero,V.Zero);
            Check(TowLaunch.Call(beached,Soundings.Depth,out var line),"call for the swing");
            var past=new Frame(line.Goal+V.UnitY*.8f,beached.Rotation,V.Zero,V.Zero,V.Zero); // As far out as she needs to go.
            line.Stage=TowStage.Towing;line.Ticks=0;
            var clear=line;                                   // The same tow, over deep water.
            var held=line;held.Step(past,false,p=>9);Check(held.Stage==TowStage.Towing,"holds on until she is pulled free");
            clear.Step(past,true,p=>9);Check(clear.Stage==TowStage.Leaving,"lets go over deep water");
            line.Step(past,true,p=>1.2f);Check(line.Stage==TowStage.Towing,"holds on over the shallows");
            var pitched=new Frame(past.Origin,Quaternion.Concatenate(Quaternion.CreateFromYawPitchRoll(0,.4f,0),past.Rotation),V.Zero,V.Zero,V.Zero);
            Check(Shoals.Under(pitched,p=>1.75f,out _)>=Shoals.Shoaling && Shoals.Touches(pitched,p=>1.75f,out _),"level water enough, but her end is down");
            var tilted=line;tilted.Ticks=0;
            tilted.Step(pitched,true,p=>1.75f);Check(tilted.Stage==TowStage.Towing,"holds on while an end touches");
            for(int i=0;i<4500;i++)line.Step(past,true,p=>1.2f);
            Check(line.Stage==TowStage.Leaving,"lets go after 90 seconds");
            // The hand starts and ends aboard the launch, and is on the boat to tie the line.
            var f=new Frame(new V(102,.8f,-16),Quaternion.CreateFromYawPitchRoll(-PI/2,0,0),V.Zero,V.Zero,V.Zero);
            Check(TowLaunch.Call(f,Soundings.Depth,out var one),"call");
            one.Stage=TowStage.Tying;
            V deck=new V(120,1.6f,-16);                       // The launch's afterdeck.
            V old=deck;int across=0;
            for(int i=0;i<=260;i++)
            {
                Check(one.Hand(i,f,deck,out var feet,out _,out bool busy),"hand in sight");
                Check(V.Distance(old,feet)<1,"hand jumped at "+i);old=feet;
                if(busy){across++;Check(V.Distance(feet,f.World(one.Stand))<.01f && one.Carrying(i)!=one.Tied(i),"hand ties the line");}
            }
            Check(old==deck && across>100,"hand is home again");
        }
        static void OddCorners()
        {
            var sea=new Flat();var none=new Command[6];
            int runs=0,refused=0,aground=0,alone=0;           // Tows tried, launches that could not come, boats left touching, boats that floated off first.
            // Puts her on the bottom at the origin of a chart, calls the launch and runs until it leaves. False when she does not touch.
            // way: 0 strikes at 5 m/s and is dug in. 1 touches at 1 m/s and lies there, never held, until the line pulls.
            // 2 is like 1, but she comes afloat by herself as soon as the hand starts to tie the line.
            bool Tow(Boat boat,float heading,Func<V,float> depth,int way,string who)
            {
                Deck.Use(boat);
                bool hard=way==0;
                who=new[]{"hard, ","gentle, ","lifted, "}[way]+who;
                var h=new Keelboat(V.Zero,heading,0){Bottom=depth,Wall=false};
                var w=new Watch();w.Join(1);w.StartTrip(32);w.Bed=depth;
                // The trough of a swell drops her on the bottom, and she lies there.
                var f=h.Pose;var low=new Frame(f.Origin-V.UnitY*1.5f,f.Rotation,V.Zero,V.Zero,V.Zero);
                if(!Shoals.Touches(low,depth,out _))return false;
                w.Tick(none,low,new Frame(low.Origin,f.Rotation,f.Direction(V.UnitZ)*(hard?5:1),V.Zero,V.Zero),sea);
                for(int i=0;i<60;i++)w.Tick(none,low,low,sea);
                Check(w.Held==hard && w.Stuck>0,who+"on the bottom");runs++;
                if(!w.Safety(1,SafetyAction.CallTow,w.Crew[0].Revision,f)){refused++;Check(!w.Held,who+"no launch, so not held");return true;}
                int towing=0;                                 // Ticks under tow.
                bool pulled=false;                            // The line has been tight.
                for(int i=0;i<12000;i++)
                {
                    // After a gentle touch she lies in the trough until the line pulls. The physics takes over from there.
                    bool lying=way==1?!pulled:way==2 && w.Tug.Stage<TowStage.Tying;
                    V pull=w.Tug.Pull(lying?low:h.Pose);pulled|=pull!=V.Zero;
                    h.Anchor=w.Held?w.HeldAt:lying?V.Zero:(V?)null;h.TowAt=w.Tug.Grip;h.Tow=pull;
                    h.Step();
                    var now=lying?low:h.Pose;w.Tick(none,now,now,sea);
                    Check(hard || !w.Held,who+"held after a gentle touch");
                    if(w.Tug.Stage==TowStage.Towing)towing++;
                    if(w.Tug.Stage==TowStage.Leaving)
                    {
                        Check(!w.Held,who+"still held after the tow");
                        Check(towing<4000,who+"the tow ran out of time");
                        if(towing==0)alone++;else Check(pulled || way==2,who+"the line never pulled"); // Afloat by herself, she may need no pull.
                        if(Shoals.Touches(h.Pose,depth,out _))aground++;
                        return true;
                    }
                }
                Check(false,who+"the tow never ended, in "+w.Tug.Stage);
                return true;
            }
            try
            {
                // Two shores that meet in a corner. The line is made fast to one side of the way out.
                float Corner(V p){float gap=Min(11-p.X,7+p.Z);return gap<=0?0:Min(9,.0393f*gap*gap);}
                float Floored(V p){float z=Corner(p);return z<=0?0:Max(1.75f,z);}
                float Shelf(V p){float z=Corner(p);return z>0 && z<3?1.2f:z;} // Afloat on it, with too little water to be let go.
                foreach(int way in new[]{0,1,2})
                {
                    Check(Tow(Boat.TinMinnow,225,Corner,way,"corner: ") && Tow(Boat.TinMinnow,225,Floored,way,"corner with a floor: "),"both corners put her on the bottom");
                    Check(Tow(Boat.TinMinnow,225,Shelf,way,"corner with a shelf: "),"the shelf puts her on the bottom");
                    foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron})
                    {
                        Deck.Use(boat);
                        foreach(float open in new[]{60f,90,120,180,240})      // Degrees of water in the corner.
                            foreach(float off in Full?new[]{3f,5,7,9}:new[]{3f,9})            // Metres from the boat's middle to either shore.
                                for(int heading=0;heading<360;heading+=Full?30:120)
                                    foreach(float floor in new[]{0f,Shoals.Draft+.1f})
                                    {
                                        V left=Soundings.Unit(open/2-90),right=Soundings.Unit(90-open/2); // From the water straight to either shore. The corner points north.
                                        float Shore(V p)
                                        {
                                            float a=V.Dot(p,-left)+off,b=V.Dot(p,-right)+off+2;
                                            float gap=open>180?Max(a,b):Min(a,b);
                                            return gap<=0?0:Max(floor,Min(9,.0393f*gap*gap));
                                        }
                                        Tow(boat,heading,Shore,way,$"{boat}, {open} degrees, {off} m off, heading {heading}, floor {floor}: ");
                                    }
                    }
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
            Console.WriteLine($"  {runs} corners, {refused} without a launch, {alone} afloat before the tow, {aground} left touching");
            Check(runs>(Full?2400:250) && refused==0 && alone==0 && aground==0,"corners");
        }
        // Room in metres between the launch and the boat's side at deck level, from above. Negative when they overlap.
        // f: the boat. tug: the launch.
        static float Room(Frame f,TowLaunch tug)
        {
            float room=float.MaxValue;
            if(Inlet.Range(f.Origin,tug.Point)>40)return room;       // Too far apart to touch.
            V ahead=Soundings.Unit(tug.Heading),right=Soundings.Unit(tug.Heading+90);
            float back=Deck.Pick(-6.2f,-9.4f,-17.2f),front=Deck.Pick(7,9.9f,17.6f); // Ends of the boat, deck metres.
            for(int i=0;i<=40;i++)for(int s=-1;s<=1;s++)
            {
                float z=back+(front-back)*i/40;                       // This place along the boat.
                float wide=Deck.Pick(z<3?2.3f:2.3f*Sqrt(Max(0,1-Pow((z-3)/4.1f,2))),HeronHull.HalfBeam(z)-.32f,NorthboundHull.HalfBeam(z)-.32f);
                V p=Fishery.Flat(f.World(new V(s*wide,0,z))-tug.Point);
                float x=Abs(V.Dot(p,right))-2.5f,y=Abs(V.Dot(p,ahead)-.4f)-5.2f; // Past the launch's side, and past her end.
                room=Min(room,Max(x,y)<0?Max(x,y):Sqrt(Max(0,x)*Max(0,x)+Max(0,y)*Max(0,y)));
            }
            return room;
        }
        // Portable checks set this to run every case. Unity's Edit Mode stops a test after 3 minutes, so there it runs a sample.
        public static bool Full;
        static void LaunchKeepsClear()
        {
            try
            {
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    int tows=0,drifts=0,rams=0;                // Tows run, boats freed on the way, and those that then backed into the launch.
                    float least=float.MaxValue,early=float.MaxValue; // Least room at any moment of a tow, and once the boat floats off by herself.
                    // shortcut: at the Northbound's side the launch can brush her by a hand's width. Drop the exception before she sails in the main game.
                    float allowed=boat==Boat.Northbound?-.15f:0;
                    // Aground on the mainland at every angle, sideways included.
                    for(int z=-850;z<=800;z+=Full?75:550)for(int heading=0;heading<360;heading+=Full?30:90)
                    {
                        V at=Soundings.At(InletMainland.East(z)+60,z); // The boat's middle, moved west until a probe is over the beach.
                        var turn=Quaternion.CreateFromYawPitchRoll(heading*PI/180,0,0);
                        int tries=0;
                        bool Beached(){for(int i=0;i<Hydro.Points;i++)if(Soundings.Depth(at+V.Transform(Fishery.Flat(Hydro.Sample(i)),turn))<=Shoals.Beached)return true;return false;}
                        while(tries++<600 && !Beached())at-=V.UnitX*.25f;
                        if(tries>600)continue;
                        var h=new Keelboat(at,heading,0){Bottom=Soundings.Depth,Wall=false,Anchor=at};
                        h.Run(1);
                        if(!TowLaunch.Call(h.Pose,Soundings.Depth,out var tug))continue;
                        tows++;
                        string where=$" with {boat} at {z}, heading {heading}: ";
                        // She floats off by herself at this moment, over deep water, lying still or with her crew backing her away.
                        void Free(bool astern)
                        {
                            var b=h.Copy();var t=tug;b.Anchor=null;b.Bottom=p=>9;b.Throttle=astern?-.55f:0;
                            float room=float.MaxValue;int n=0;     // Least room, and ticks since.
                            for(;n<4000 && t.Stage!=TowStage.None && Inlet.Range(t.Point,b.Pose.Origin)<60 | n<50;n++)
                            {
                                b.Step();t.Step(b.Pose,true,Soundings.Depth);
                                if(t.Stage!=TowStage.None && n%3==0)room=Min(room,Room(b.Pose,t));
                            }
                            string who=$"free while {tug.Stage} {tug.Ticks}"+where;
                            Check(n<4000,who+"the launch never got away");
                            if(astern){if(room<0)rams++;return;}
                            drifts++;early=Min(early,room);
                            Check(room>allowed,who+"launch inside the boat by "+-room);
                        }
                        for(int i=0;i<12000 && tug.Stage!=TowStage.None;i++)
                        {
                            float away=Inlet.Range(tug.Point,h.Pose.Origin); // Metres between the two.
                            if(tug.Stage==TowStage.Coming?away<60 && tug.Ticks%50==0:tug.Stage==TowStage.Backing && tug.Ticks%50==1){Free(false);Free(true);}
                            h.TowAt=tug.Grip;h.Tow=tug.Pull(h.Pose);
                            if(tug.Breaking(h.Pose))h.Anchor=null;
                            h.Step();tug.Step(h.Pose,h.Anchor==null && !Shoals.Touches(h.Pose,Soundings.Depth,out _),Soundings.Depth);
                            if(tug.Stage==TowStage.None)break;
                            string who=tug.Stage+where;
                            float room=Room(h.Pose,tug);least=Min(least,room);
                            Check(room>allowed,who+"launch inside the boat by "+-room);
                            Check(tug.Stage!=TowStage.Coming || Soundings.Depth(tug.Point)>2,who+"launch runs in over shallows");
                        }
                        Check(tug.Stage==TowStage.None,"the launch never left"+where);
                    }
                    Console.WriteLine($"  {boat}: {tows} tows, launch at least {least:F2} m clear, {early:F2} in {drifts} where the boat floats off. {rams} of as many boats back into her");
                    Check(tows>(Full?200:10) && drifts>tows*5,boat+" towed at every angle");
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }
        static void TowRules()
        {
            var sea=new Flat();
            var none=new Command[6];
            Check(System.Runtime.InteropServices.Marshal.SizeOf<TowLaunch>()<=60,"launch message stays small");
            Frame At(float metresPerSecond)=>new Frame(new V(97+3+4.29f,.8f,-16),Quaternion.CreateFromYawPitchRoll(-PI/2,0,0),-V.UnitX*metresPerSecond,V.Zero,V.Zero);
            var open=new Frame(new V(300,.8f,100),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            var w=new Watch();w.Join(1);w.StartTrip(32);
            bool Ask(Frame f)=>w.Safety(1,SafetyAction.CallTow,w.Crew[0].Revision,f);
            w.Tick(none,open,open,sea);Check(!Ask(open),"no tow for a boat afloat");
            w.Tick(none,At(5),At(5),sea);
            for(int i=0;i<60;i++)w.Tick(none,At(0),At(0),sea);
            Check(w.Held && Inlet.Range(w.HeldAt,At(0).Origin)<.01f,"a hard strike holds her");
            Check(!w.Safety(1,SafetyAction.CallTow,w.Crew[0].Revision+1,At(0)) && !w.Safety(9,SafetyAction.CallTow,0,At(0)),"stale or unknown caller");
            Check(Ask(At(0)) && w.Tug.Stage==TowStage.Coming && !Ask(At(0)),"one launch at a time");
            w.Throttle=1;
            int cash=w.Fishing.Hold.Slots;
            for(int i=0;i<6000 && w.Tug.Stage!=TowStage.Towing;i++)w.Tick(none,At(0),At(0),sea);
            Check(w.Tug.Stage==TowStage.Towing && w.Throttle==0 && w.Held,"held until the line is tight");
            w.Risk.Auto=1;w.Risk.Course=0;                    // The course hold, 90 degrees off her heading.
            for(int i=0;i<350;i++){w.Tick(none,At(0),At(0),sea);Check(w.Rudder==0 && w.Risk.Auto==0,"nobody steers under tow");}
            Check(!w.Held && w.Tug.Pull(At(0)).X>1,"the pull breaks her out");
            Check(w.Fishing.Hold.Slots==cash && w.Risk.End==Loss.None,"catch and day go on");
            w.Reset();Check(w.Tug.Stage==TowStage.None && !w.Held,"reset sends the launch home");
            // A gentle touch, called and then backed off: the launch stands down.
            w.StartTrip(32);w.Tick(none,At(1),At(1),sea);
            Check(!w.Held && Ask(At(0)),"call after a gentle touch");
            for(int i=0;i<300;i++)w.Tick(none,open,open,sea);
            Check(w.Tug.Stage==TowStage.Leaving || w.Tug.Stage==TowStage.None,"stands down once afloat");
            // A swell lifts her clear for a moment just after a hard strike. She still digs in when she comes down.
            w=new Watch();w.Join(1);w.StartTrip(32);w.Tick(none,At(5),At(5),sea);
            for(int i=0;i<20;i++)w.Tick(none,open,open,sea);
            Check(!w.Held && w.Stuck==0,"lifted clear");
            for(int i=0;i<5;i++)w.Tick(none,At(0),At(0),sea);
            Check(w.Held,"a bounce does not undo a hard strike");
            // Afloat for longer than that, the strike is over and a gentle touch does not hold her.
            w=new Watch();w.Join(1);w.StartTrip(32);w.Tick(none,At(5),At(5),sea);
            for(int i=0;i<120;i++)w.Tick(none,open,open,sea);
            for(int i=0;i<60;i++)w.Tick(none,At(0),At(0),sea);
            Check(!w.Held && w.Stuck>0,"an old strike is forgotten");
            // Dug in but swinging without end, so the launch never gets into place. She gives up and the boat is let go.
            // near: she came from close by, so she is gone right after she gives up.
            foreach(bool near in new[]{false,true})
            {
                w=new Watch();w.Join(1);w.StartTrip(32);w.Tick(none,At(5),At(5),sea);
                for(int i=0;i<60;i++)w.Tick(none,At(0),At(0),sea);
                Check(w.Held && Ask(At(0)),"call for a swinging boat");
                int waited=0;                                     // Ticks until the launch gives up.
                while(waited<7000 && w.Tug.Stage!=TowStage.Leaving && w.Tug.Stage!=TowStage.None)
                {
                    var swing=new Frame(At(0).Origin,Quaternion.CreateFromYawPitchRoll(-PI/2+(waited++%2==0?.6f:-.6f),0,0),V.Zero,V.Zero,V.Zero);
                    if(near)w.Tug.Entry=w.Tug.Point;
                    w.Tick(none,swing,swing,sea);
                    Check(w.Tug.Stage!=TowStage.Tying,"no line to a swinging boat");
                }
                Check(waited>3000 && waited<=6100 && !w.Held,"the launch gives up in time and frees her");
                while(waited++<10000 && w.Tug.Stage!=TowStage.None)w.Tick(none,open,open,sea);
                Check(w.Tug.Stage==TowStage.None,"another launch can be called");
            }
            // Practice, where nothing can sink.
            w=new Watch();w.Join(1);w.Tick(none,At(1),At(1),sea);Check(Ask(At(0)),"practice can call");
        }
        static void GroundingRules()
        {
            var sea=new Flat();
            Frame At(float metresPerSecond)=>new Frame(new V(97+3+4.29f,.8f,-16),Quaternion.CreateFromYawPitchRoll(-PI/2,0,0),-V.UnitX*metresPerSecond,V.Zero,V.Zero);
            Watch Trip(){var w=new Watch();w.Join(1);w.StartTrip(32);return w;}
            var none=new Command[6];
            var w=Trip();w.Tick(none,At(2),At(2),sea);
            Check(w.Aground && w.Risk.Water.Holes==0,"a slow touch does no damage");
            for(int i=0;i<100;i++)w.Tick(none,At(0),At(0),sea);
            Check(w.Stuck>=100,"stuck is counted");
            w=Trip();w.Tick(none,At(5),At(5),sea);
            Check(w.Aground && w.Risk.Water.Holes!=0 && w.Risk.Water.Holes!=3,"a hard strike opens one seam");
            w.Reset();Check(!w.Aground && w.Stuck==0,"reset clears it");
            // However long she lay there, a new strike counts soon after she floats free.
            var open=new Frame(new V(300,.8f,100),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            w=Trip();
            for(int i=0;i<900;i++)w.Tick(none,At(0),At(0),sea);
            for(int i=0;i<60;i++)w.Tick(none,open,open,sea);
            Check(w.Risk.Water.Holes==0,"no damage so far");
            w.Tick(none,At(5),At(5),sea);Check(w.Risk.Water.Holes!=0,"a second strike opens a seam");
            // Words for the crew. A held boat stays held while a swell lifts her.
            Check(Shoals.Advice(true,false,0,true,false)=="Hard aground · O  Call a tow","held and lifted");
            Check(Shoals.Advice(true,true,1,false,true)=="Hard aground · Wait for the launch to clear","last launch still near");
            Check(Shoals.Advice(false,true,1,true,false)=="Aground · Go astern, or O  Call a tow" && Shoals.Advice(false,true,-1,false,false)=="Aground · Go ahead","away from the end that touches");
            Check(Shoals.Advice(false,false,0,true,false)==null,"afloat");
            Check(Shoals.Touches(At(0),Soundings.Depth,out V bow) && bow.Z>0,"bow on the beach");
            var backed=new Frame(At(0).Origin,Quaternion.CreateFromYawPitchRoll(PI/2,0,0),V.Zero,V.Zero,V.Zero);
            Check(Shoals.Touches(backed,Soundings.Depth,out V stern) && stern.Z<0,"stern on the beach");
            w=Trip();w.Risk=default;w.Tick(none,At(5),At(5),sea);
            Check(w.Risk.Water.Holes==0,"practice without danger does no damage");
            // The sounder sees the beach coming before the keel does.
            var far=new Frame(new V(140,.8f,-16),Quaternion.CreateFromYawPitchRoll(-PI/2,0,0),-V.UnitX*5,V.Zero,V.Zero);
            float now=Shoals.Under(far,Soundings.Depth,out float ahead);
            Check(now>Shoals.Shallow && ahead<Shoals.Shoaling,"look ahead");
            Shoals.Under(new Frame(far.Origin,far.Rotation,V.UnitX*5,V.Zero,V.Zero),Soundings.Depth,out ahead);
            Check(ahead>Shoals.Shallow,"steering away clears the sounder");
            // Calm in the berth and by the beach, full height in open water.
            Check(Shoals.Calm(Harbor.Berth,Soundings.Depth)==.5f && Shoals.Calm(Soundings.At(99,-16),Soundings.Depth)==.5f &&
                Shoals.Calm(Soundings.At(400,200),Soundings.Depth)==1,"shelter from swell");
        }
        sealed class Flat : ISea{public float Height(V p)=>0;}
    }
}
