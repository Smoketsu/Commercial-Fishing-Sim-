using System;
using System.Linq;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Mugs and plates stay put in port and in ordinary seas, fall in a storm, and never leave their rooms.
        static void LooseThings()
        {
            const float dt=Motor.Dt;
            // Sails one boat for some seconds through the four waves of Tools/Checks/OceanBench.cs. size: metres, .4 is the middle sea and 1.6 the storm.
            // from: 0 is ahead, 90 is abeam. frame: seconds between two drawn frames. Returns her things afterwards.
            LooseProps Sail(Boat boat,float size,float from,float seconds,float frame=dt)
            {
                bool big=boat==Boat.Northbound;
                float dry=big?NorthboundHull.DryKg:6400,draft=big?NorthboundHull.Draft:.68f,damping=big?NorthboundHull.Damping:4.6f;
                V inertia=big?NorthboundHull.Inertia:new V(10.7f,11.9f,2.5f),centre=Hydro.Centre(dry,0,0);
                var things=LooseProps.Aboard(boat);
                var turn=Q.Identity;V at=new V(0,big?NorthboundHull.Float:.8f,0)+centre,velocity=V.Zero,spin=V.Zero;
                float a=from*PI/180,wait=0;                                          // Heading of the waves, and time since the last drawn frame.
                for(int t=0;t<seconds/dt;t++)
                {
                    var f=new Frame(at-V.Transform(centre,turn),turn,velocity,spin,at);
                    wait+=dt;
                    if(wait>=frame-.001f){things.Step(f,wait);wait=0;}
                    float Wave(V p,float k,float way)=>Sin(k*(p.X*Sin(way)+p.Z*Cos(way))+Sqrt(9.81f*k)*t*dt);
                    V force=-V.UnitY*9.81f*dry,torque=V.Zero;
                    for(int i=0;i<Hydro.Points;i++)
                    {
                        V p=f.World(Hydro.Sample(i));
                        float sea=size*Min(1,t/500f)*(.58f*Wave(p,.156f,a)+.32f*Wave(p,.231f,a+.19f)+.21f*Wave(p,.49f,a-.68f)+.086f*Wave(p,.91f,a+.52f));
                        V lift=V.UnitY*Hydro.Lift(sea-p.Y,f.At(p).Y,dry,draft,damping);
                        force+=lift;torque+=V.Cross(p-at,lift);
                    }
                    V fore=V.Normalize(Fishery.Flat(f.Direction(V.UnitZ))),right=V.Cross(V.UnitY,fore);
                    float sway=V.Dot(velocity,right);
                    force-=right*(sway*(1.3f+.4f*Abs(sway))*dry)+fore*(V.Dot(velocity,fore)*dry*.1f);
                    torque.Y-=spin.Y*dry*NorthboundHull.YawDamping;
                    velocity+=force/dry*dt;
                    spin+=V.Transform(V.Transform(torque,Q.Conjugate(turn))/(inertia*dry),turn)*dt;spin*=1-.6f*dt;
                    at+=velocity*dt;
                    float w=spin.Length();
                    if(w>1e-6f)turn=Q.Normalize(Q.CreateFromAxisAngle(spin/w,w*dt)*turn);
                }
                return things;
            }
            // How many things are not where they belong, and how many lie lower than that.
            int Moved(LooseProps set)=>set.Rooms.Sum(r=>r.Props.Count(p=>V.Distance(p.Foot,p.Home)>.02f));
            int Fell(LooseProps set)=>set.Rooms.Sum(r=>r.Props.Count(p=>p.Home.Y-p.Foot.Y>.2f));
            foreach(var boat in new[]{Boat.TinMinnow,Boat.Northbound})
            {
                Deck.Use(boat);
                try
                {
                    var level=LooseProps.Aboard(boat);
                    foreach(var room in level.Rooms) // Nudged awake on a level deck, they must already lie as they would settle.
                        for(int i=0;i<50;i++)room.Slide(new V(i==0?9:0,-9.81f,0),i==0?1e-5f:dt);
                    Check(Moved(level)==0,$"{boat}: {Moved(level)} things do not lie where they are laid");
                    foreach(float from in new[]{0f,45,90})
                    {
                        Check(Moved(Sail(boat,.4f,from,60))==0,$"{boat}: things slide in an ordinary sea from {from}");
                        if(from==0)continue; // The Northbound may well keep her mugs with her bow to the sea.
                        foreach(float frame in new[]{dt,.1f}) // Fifty and ten pictures a second.
                        {
                            var storm=Sail(boat,1.6f,from,120,frame);
                            Check(Fell(storm)>0,$"{boat}: nothing falls in a storm from {from}");
                            foreach(var room in storm.Rooms)foreach(var p in room.Props)
                                Check(float.IsFinite(p.At.Length()) && p.At.Y<p.Home.Y+1 && room.Holds(p),$"{boat}: {p.Kind.Part} is loose at {p.At}");
                            storm.Tidy();
                            Check(Moved(storm)==0,$"{boat}: not tidied in port");
                        }
                    }
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
            Check(LooseProps.Aboard(Boat.BlueHeron)==null,"nothing small is loose on the Blue Heron");
            // A storm costs little: the time of one frame with everything sliding.
            var busy=LooseProps.Aboard(Boat.Northbound);
            var clock=System.Diagnostics.Stopwatch.StartNew();
            for(int t=0;t<3000;t++)foreach(var room in busy.Rooms)room.Slide(new V(4*Sin(t*.03f),-9.81f,3*Cos(t*.05f)),dt);
            Console.WriteLine($"      {clock.Elapsed.TotalMilliseconds/3000:F3} ms a frame with everything on the Northbound sliding");
        }
    }
}
