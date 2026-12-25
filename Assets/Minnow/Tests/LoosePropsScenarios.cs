using System;
using System.Linq;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Mugs and plates stay put in port and in ordinary seas, fall and break in a storm, and never leave their rooms.
        // Guests are told where they are, and see the same.
        static void LooseThings()
        {
            const float dt=Motor.Dt;
            // Sails one boat for some seconds through the four waves of Tools/Checks/OceanBench.cs. size: metres, .4 is the middle sea and 1.6 the storm.
            // from: 0 is ahead, 90 is abeam. frame: seconds between two drawn frames. Returns her things afterwards.
            // seen: called after each step of the host, with the number of the step, or null.
            LooseProps Sail(Boat boat,float size,float from,float seconds,float frame=dt,Action<LooseProps,int> seen=null)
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
                    seen?.Invoke(things,t);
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
            // How many things are not where they belong, and how many reached the floor.
            int Moved(LooseProps set)=>set.Rooms.Sum(r=>r.Props.Count(p=>V.Distance(p.Foot,p.Home)>.02f));
            int Fell(LooseProps set)=>set.Rooms.Sum(r=>r.Props.Count(p=>p.Down>0 || p.Gone));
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
                            Check(storm.Rooms.All(r=>r.Props.All(p=>p.Down<4.2f && !(p.Kind.Breaks && p.Down>0 && !p.Gone))),$"{boat}: something stays on the floor");
                            storm.Tidy();
                            Check(Moved(storm)==0,$"{boat}: not tidied in port");
                        }
                    }
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
            // Two guests. One hears everything, a fifth of a second late. The other loses four packets in five and joins halfway.
            foreach(var boat in new[]{Boat.TinMinnow,Boat.Northbound})
            {
                Deck.Use(boat);
                try
                {
                    var near=LooseProps.Aboard(boat);var late=LooseProps.Aboard(boat);
                    var way=new System.Collections.Generic.Queue<(int at,byte[] data)>(); // Packets on their way to the first, and the step at which they arrive.
                    int sent=0,most=0,early=0,deaf=0;                              // Packets sent, the longest in bytes, things a guest saw go before the host, and landings heard too late.
                    var host=Sail(boat,1.6f,90,120,dt,(set,t)=>
                    {
                        if(set.Fresh?t%5==1:t%50==31)
                        {
                            var data=set.Write(7);
                            if(data!=null)
                            {
                                Check(LooseProps.Epoch(data)==7,"the trip comes over");
                                sent++;most=Math.Max(most,data.Length);way.Enqueue((t+10,data));
                                if(t>3000 && (sent%5==0 || t%50==31))late.Read(data);
                            }
                        }
                        while(way.Count>0 && way.Peek().at<=t)Check(near.Read(way.Dequeue().data),"a packet is refused");
                        near.Glide(dt);late.Glide(dt);
                        for(int r=0;r<set.Rooms.Length;r++)for(int i=0;i<set.Rooms[r].Props.Length;i++)
                        {
                            var a=set.Rooms[r].Props[i];var b=near.Rooms[r].Props[i];
                            if(b.Gone && !a.Gone)early++;
                            if(a.Down>.5f && !a.Gone && b.Down==0)deaf++;            // The news needs .2 s, and .1 s until the next packet.
                        }
                    });
                    Check(deaf==0,$"{boat}: a guest hears things land late, {deaf} times");
                    Check(early==0 && most<=353,$"{boat}: {early} went early, longest packet {most}");
                    var last=host.Write(7);                                        // The one that repeats once a second.
                    foreach(var guest in new[]{near,late})
                    {
                        Check(guest.Read(last) && !guest.Quiet,"news is not quiet");
                        for(int k=0;k<20;k++)guest.Glide(dt);
                        for(int r=0;r<host.Rooms.Length;r++)for(int i=0;i<host.Rooms[r].Props.Length;i++)
                        {
                            Prop(host.Rooms[r].Props[i],guest.Rooms[r].Props[i]);
                            void Prop(LooseProps.Prop a,LooseProps.Prop b)=>Check(a.Gone==b.Gone && (a.Gone || V.Distance(a.At,b.At)<.002f && Abs(Q.Dot(a.Turn,b.Turn))>.999f),
                                $"{boat}: {a.Kind.Part} is at {b.At} for a guest and at {a.At} for the host");
                        }
                    }
                    var fresh=LooseProps.Aboard(boat);
                    Check(!fresh.Read(null) && !fresh.Read(new byte[5]) && !fresh.Read(last.Take(last.Length-1).ToArray()),"a damaged packet is refused");
                    Check(fresh.Read(last) && fresh.Quiet,"what was broken before a guest joined is not heard");
                    near.Tidy();
                    Check(Moved(near)==0 && near.Write(7)==null,"a guest tidies in port");
                    Console.WriteLine($"      {boat}: {sent} packets in 120 s of storm, the longest {most} bytes");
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
