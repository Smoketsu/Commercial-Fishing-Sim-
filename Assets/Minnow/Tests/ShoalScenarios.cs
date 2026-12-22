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
            static bool Big=>Deck.Big;
            static V Centre=>new V(0,Big?-1.1f:-.85f,0);                 // Center of mass, deck metres.
            static V Inertia=>Big?HeronHull.Inertia:new V(10.7f,11.9f,2.5f); // Per kilogram, as in Vessel.Configure.
            V centre,speed,spin;                                         // World place, velocity and turning rate of the center of mass.
            Quaternion turn;                                             // Hull's rotation.
            public Func<V,float> Bottom;                                 // Depth of the water, metres.
            public float Throttle;                                       // -0.55 to 1.
            public Keelboat(V at,float heading,float metresPerSecond)
            {
                turn=Quaternion.CreateFromYawPitchRoll(heading*PI/180,0,0);
                centre=at+V.UnitY*(Big?HeronHull.Float:.8f)+V.Transform(Centre,turn);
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
                    float lift=Hydro.Lift(-p.Y,f.At(p).Y,1,Big?HeronHull.Draft:.68f,Big?HeronHull.Damping:4.6f);
                    support+=lift;
                    At(p,V.UnitY*lift);At(p,Shoals.Push(p,f.At(p),Bottom)/Hydro.Points);
                }
                V forward=V.Normalize(Fishery.Flat(V.Transform(V.UnitZ,turn))),right=V.Cross(V.UnitY,forward);
                float surge=V.Dot(speed,forward),sway=V.Dot(speed,right),wet=Math.Clamp(support/6,0,1);
                float thrust=Big?HeronHull.Thrust/HeronHull.DryKg:13900f/7150;
                force+=forward*(Throttle*thrust*wet+Hydro.Drag(surge)*(Big?HeronHull.DragScale:1))-right*(sway*(1.3f+.4f*Abs(sway)));
                // The shore's collider: a wall at x=0 that the stem runs into.
                V stem=f.World(V.UnitZ*(Hydro.Sample(9).Z+1.7f));
                if(stem.X<0)At(stem,V.UnitX*Math.Clamp(-200*stem.X-20*f.At(stem).X,0,200));
                torque-=V.UnitY*spin.Y*(Big?HeronHull.YawDamping:6);
                speed+=force*Motor.Dt;centre+=speed*Motor.Dt;
                V local=V.Transform(torque,Quaternion.Conjugate(turn))/Inertia;
                spin=(spin+V.Transform(local,turn)*Motor.Dt)*(1-.6f*Motor.Dt);
                if(spin.Length()>1.65f)spin=V.Normalize(spin)*1.65f;
                float a=spin.Length()*Motor.Dt;
                if(a>1e-7f)turn=Quaternion.Normalize(Quaternion.Concatenate(turn,Quaternion.CreateFromAxisAngle(V.Normalize(spin),a)));
            }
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
