using System;
using System.Linq;
using System.Collections.Generic;
using System.Numerics;
using static Minnow.Soundings;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A player alone draws a path on the chart and the boat follows it. Real crew, chart, net and stock rules.
    // Only the hull is a stand-in for the Unity Rigidbody, on flat water.
    public static partial class Scenarios
    {
        // One boat with the forces of Vessel.Drive that act along the water: engine, drag, sideways drag, rudder and turning.
        sealed class PathBoat
        {
            public readonly Watch W=new Watch();
            public readonly NetHaul Kit;              // The net's catch. Null without a net.
            public Frame Hull;
            public V Push;                            // Wind and current: speed the water carries her, metres per second.
            public Command Keys;                      // What the player presses.
            public NetCrew Script;                    // Works the net instead of the player when set.
            public bool Burst;                        // Use the stronger rudder at low speed from PR 55.
            public Action<Command[]> Hands;           // Fills in the keys of the others aboard, before every tick, when set.
            public int Tick;
            public float Wheel;                       // Furthest the wheel has been turned, 0 to 1.
            float heading,surge,sway,yaw;             // Radians, metres per second ahead and to starboard, radians per second.
            // at: start, world metres. facing: degrees.  net: fit it.
            public PathBoat(V at,float facing=0,bool net=false)
            {
                W.Join(1);if(net)W.FitNet(true,true);W.EnableGrounds(83);
                heading=facing*MathF.PI/180;Hull=Place(at);
                if(net)Kit=new NetHaul(W);
                Table();Step();
            }
            Frame Place(V p)
            {
                p=Fishery.Flat(p);var turn=Quaternion.CreateFromAxisAngle(V.UnitY,heading);
                V v=V.Transform(new V(sway,0,surge),turn)+Push;
                return new Frame(p+V.UnitY*Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float),turn,v,V.UnitY*yaw,p);
            }
            // Stands where the chart table is the nearest thing to use. On the bigger boats the helm is close to it.
            public void Table()
            {
                V table=Deck.Stations.First(s=>s.Kind==Fixture.Chart).Point;
                for(int i=0;i<49;i++)
                {
                    W.Crew[0].Board(table+new V(i%7-3,0,i/7-3)*.2f);
                    if(Deck.Nearby(W.Crew[0].Pos,W.Crew[0].Mode,W.Cargo)==Fixture.Chart)break;
                }
                Keys.Panel=1;
            }
            public void Step(int count=1)
            {
                var keys=new Command[6];
                while(count-->0)
                {
                    Keys.Seq=++Tick;keys[0]=Keys;
                    if(Script!=null)
                    {
                        var rig=W.NetRig;
                        keys[0]=Script.Deckhand(Tick,W.Crew[0],0,rig.Drive,rig.Load,rig.Owner==1,rig.MarkerReady,
                            HaulState.From(Kit,Tick,0),W.Fishing,W.Cargo,W.IceOpen,out var order,out var act,out var pack,out bool ice);
                        if(order!=null)W.NetRequest(1,order.Value,rig.Revision);
                        if(act!=HaulAct.None)Kit.Request(1,act);
                        if(pack!=null)W.FishRequest(1,pack.Value,-1,W.Fishing.Hold.Revision,Hull);
                        if(ice)W.Act(0,ActionKey.OpenIce,Hull);
                    }
                    // Per kilogram: engine, drag, rudder, its distance from the middle, turning resistance and inertia.
                    float engine=Deck.Pick(13900f/6400,HeronHull.Thrust/HeronHull.DryKg,NorthboundHull.Thrust/NorthboundHull.DryKg);
                    float drag=Deck.Pick(1,HeronHull.DragScale,NorthboundHull.DragScale);
                    float force=Deck.Pick(950f/6400,HeronHull.RudderForce/HeronHull.DryKg,NorthboundHull.RudderForce/NorthboundHull.DryKg);
                    float arm=Deck.Pick(4.75f,HeronHull.SternArm,NorthboundHull.SternArm);
                    float stiff=Deck.Pick(6,HeronHull.YawDamping,NorthboundHull.YawDamping),mass=Deck.Pick(11.9f,HeronHull.Inertia.Y,NorthboundHull.Inertia.Y);
                    float flow=surge+W.Throttle*1.35f; // Water past the rudder, metres per second.
                    if(Burst && W.Throttle>0){float q=surge*MathF.Abs(surge)+21.3f*W.Throttle;flow=MathF.Sign(q)*MathF.Sqrt(MathF.Abs(q));}
                    float steer=W.Rudder*flow*force,wasSurge=surge;
                    surge+=(W.Throttle*engine+Hydro.Drag(surge)*drag+yaw*sway)*Motor.Dt;
                    sway+=(-steer-sway*(1.3f+.4f*MathF.Abs(sway))-yaw*wasSurge)*Motor.Dt;
                    yaw=(yaw+(steer*arm-stiff*yaw)/mass*Motor.Dt)*(1-.6f*Motor.Dt);
                    heading+=yaw*Motor.Dt;
                    var next=Place(Hull.Origin+Hull.Velocity*Motor.Dt);
                    Hands?.Invoke(keys);
                    W.Tick(keys,Hull,next,sea);Hull=next;Kit?.Step(next);Kit?.Stow(null,false);
                    Wheel=MathF.Max(Wheel,MathF.Abs(W.Rudder));
                }
            }
            // Draws a path through these points, one every five metres, as a hand does.
            public string Draw(bool fast,params V[] corners)=>DrawFrom(Fishery.Flat(Hull.Origin),fast,corners);
            // from: where the pen starts, which the boat may have left since.
            public string DrawFrom(V from,bool fast,params V[] corners)
            {
                var points=new List<V>{from};
                foreach(var c in corners)
                {
                    int n=Math.Max(1,(int)(V.Distance(from,c)/5));
                    for(int i=1;i<=n;i++)points.Add(V.Lerp(from,c,(float)i/n));
                    from=c;
                }
                return W.TakePath(1,points,fast,Hull);
            }
            // Sails until the path ends. Returns how far she strayed from the corners' lines, and the least depth under her.
            public (float stray,float depth) Sail(int limit,params V[] corners)
            {
                float stray=0,depth=100;V from=Fishery.Flat(Hull.Origin);
                for(int i=0;i<limit && W.Path!=null;i++)
                {
                    Step();V p=Fishery.Flat(Hull.Origin),a=from;float near=1e9f;
                    foreach(var c in corners)
                    {
                        V d=c-a;float t=Math.Clamp(V.Dot(p-a,d)/MathF.Max(.01f,d.LengthSquared()),0,1);
                        near=MathF.Min(near,V.Distance(p,a+d*t));a=c;
                    }
                    stray=MathF.Max(stray,near);depth=MathF.Min(depth,W.Bottom(p));
                }
                return (stray,depth);
            }
        }

        // Each boat follows a path with two bends, in a side current, and stops at its end.
        // seated: the player sits at the helm with hands off, which must not weaken the autopilot's wheel.
        static void PathFollow()
        {
            foreach(Boat boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            foreach(bool burst in new[]{false,true})
            foreach(bool fast in new[]{false,true})
            foreach(bool seated in new[]{false,true})
            {
                try
                {
                    Deck.Use(boat);
                    var b=new PathBoat(At(500,200),45){Burst=burst,Push=new V(.3f,0,0)};
                    V[] way={At(560,320),At(480,440),At(600,560)};
                    string why=b.Draw(fast,way);Check(why==null,boat+" starts: "+why);
                    if(seated)
                    {
                        b.Keys.Panel=0;b.W.Crew[0].Board(Deck.Pilot);b.W.Act(0,ActionKey.Use,b.Hull);
                        Check(b.W.Pilot==1,"at the helm");
                    }
                    var trip=b.Sail(30000,way);
                    float end=Inlet.Range(b.Hull.Origin,way[2]); // Metres from the end of the path.
                    string note=$"{boat} burst {burst} fast {fast} seated {seated}: wheel {b.Wheel:F2} {b.W.PathOver} stray {trip.stray:F1} m, end {end:F1} m, {b.Tick/50} s";

                    Check(b.W.PathOver==PathEnd.Arrived && b.W.Throttle==0 && b.W.Rudder==0,note);
                    Check(b.Wheel>.95f && trip.stray<Deck.Pick(12,18,26) && end<Deck.Pick(4,5,9),note);
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
        // A short path to one side ends at its last point, not beside it, and a point she can't turn to never makes her circle.
        static void PathToTheSide()
        {
            foreach(Boat boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            foreach(int side in new[]{-1,1})
            foreach(int size in new[]{1,2,6,12}) // Length of the path in tens of metres.
            {
                try
                {
                    Deck.Use(boat);
                    var b=new PathBoat(At(500,300));V to=At(500+side*size*10,300); // The path goes straight out to the side.
                    string why=b.Draw(true,to);Check(why==null,boat+" starts: "+why);
                    float turned=0,was=b.Hull.Heading; // Degrees turned in all.
                    for(int i=0;i<15000 && b.W.Path!=null;i++){b.Step();turned+=Danger.Delta(b.Hull.Heading,was);was=b.Hull.Heading;}
                    float end=Inlet.Range(b.Hull.Origin,to);string note=$"{boat} {side*size*10} m: {b.W.PathOver} end {end:F1} m, turned {turned:F0}, {b.Tick/50} s";
                    Check(b.W.PathOver==PathEnd.Arrived && MathF.Abs(turned)<300,note);
                    // She can turn onto the longer ones. A point inside her turning circle stays out of reach.
                    if(size>=Deck.Pick(6,6,12))Check(end<Deck.Pick(4,5,9),note);
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
        // The boat sails on while the player draws, so the path starts behind her. She joins it ahead and never turns back.
        static void PathStartsBehind()
        {
            foreach(Boat boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            foreach(float late in new[]{4f,12f,40f}) // How far she has gone since the pen went down, metres.
            {
                try
                {
                    Deck.Use(boat);
                    var b=new PathBoat(At(500,200));Check(b.Draw(true,At(500,600))==null,"under way");b.Step(1000);
                    V pen=Fishery.Flat(b.Hull.Origin)+new V(3,0,-late),bend=At(503,b.Hull.Origin.Z+80),to=At(603,b.Hull.Origin.Z+180); // 3 m to one side.
                    float speed=b.Hull.Velocity.Length(),was=b.Hull.Origin.Z;
                    string why=b.DrawFrom(pen,true,bend,to);Check(why==null,boat+" starts: "+why);
                    float turn=0;int ticks=0; // turn: furthest she points from straight ahead before the bend, degrees.
                    for(;b.Hull.Origin.Z<was+50 && ticks<3000;ticks++){b.Step();turn=MathF.Max(turn,MathF.Abs(Danger.Delta(b.Hull.Heading,0)));}
                    Check(turn<40 && b.W.Path!=null,$"{boat} {late} m late: turned {turn:F0} in {ticks/50} s at {speed:F1} m/s");
                    b.Sail(30000,bend,to);
                    Check(b.W.PathOver==PathEnd.Arrived && Inlet.Range(b.Hull.Origin,to)<Deck.Pick(4,5,9),$"{boat} {late} m late: {b.W.PathOver} {Inlet.Range(b.Hull.Origin,to):F1} m off");
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
            // On a list of points. The bow points north from the middle.
            int Passed(params (float x,float z)[] p)=>Autopilot.Passed(V.Zero,V.UnitZ,p.Select(q=>new V(q.x,0,q.z)).ToList());
            Check(Passed((0,-9),(0,-5),(0,-1),(0,3),(0,7))==3,"joins ahead");
            Check(Passed((0,-12),(0,15),(0,40))==1,"points far apart");
            Check(Passed((0,3),(0,7),(5,0),(0,-9))==0,"starts ahead");
            Check(Passed((0,-4),(0,-8),(0,-20))==0,"drawn to go back");
            Check(Passed((0,-9),(0,-5),(0,2),(0,20),(20,20),(20,0),(1,0),(0,20))==2,"a ring past the boat stays");
            Check(Passed()==0 && Passed((0,-9),(0,-5))==1,"nothing ahead");
        }
        // Too little net for a ring at the end of the path: she waits with the winch stopped and goes on when it pays out again.
        static void PathShortNet()
        {
            var b=new PathBoat(At(500,250),0,true);
            Check(b.Draw(false,At(500,300))==null,"start");
            b.Keys.Panel=0;b.W.Crew[0].Board(NetDrill.Feet);
            while(b.Hull.Origin.Z<275)b.Step();
            var rig=b.W.NetRig;
            b.Script=new NetCrew();                  // Pays out.
            for(int i=0;i<4000 && rig.Length<20;i++)b.Step();
            b.Script=null;                           // Lets go of the lever, which brakes the winch.
            b.Step(3000);Check(rig.Drive!=NetDrive.Paying,"winch stopped");var path=b.W.Path;V here=b.Hull.Origin;
            Check(path!=null && path.Waiting && Harbor.Speed(b.Hull)<1 && path.Status(rig).Contains("more net"),$"waits: {path?.Waiting} {Harbor.Speed(b.Hull):F1} kn, net {rig.Length:F0} m");
            b.Step(1500);Check(Inlet.Range(here,b.Hull.Origin)<6,"stays there");
            b.Script=new NetCrew();
            for(int i=0;i<9000 && !path.Returning;i++)b.Step();
            Check(path.Returning && rig.Length>=rig.Shortest,"goes on when the net pays out");
        }
        // Only alone, only with clear water, and the player can always take over.
        static void PathRules()
        {
            V start=At(500,200),far=At(500,500);
            var b=new PathBoat(start);
            Check(b.W.TakePath(1,new V[0],true,b.Hull)!=null && b.Draw(true,At(500,204))!=null,"nothing drawn");
            Check(b.Draw(true,At(-900,200))?.Contains("LAND")==true && b.W.Path==null,"through land");
            Check(b.Draw(true,far)==null && b.W.Path!=null && b.W.Throttle==0,"under way");
            // The pen skips tiny moves and knows which pieces touch land. Its buttons show only to a player alone.
            var pen=new PathPen();for(int i=0;i<=10;i++)pen.Move(At(500,205+i),start,3,b.W.Bottom);
            Check(pen.Points.Count==4 && pen.Open,"pen "+pen.Points.Count);
            pen.Move(At(-900,200),start,3,b.W.Bottom);Check(!pen.Open && pen.Blocked[4] && !pen.Blocked[3],"red piece");
            Check(Plotter.ToolAt(600,100)==ChartTool.None && Plotter.ToolAt(600,100,true)==ChartTool.Path && Plotter.ToolAt(600,150,true)==ChartTool.Speed,"buttons");
            // It goes on with nobody at the helm, and stops when anyone joins.
            b.Keys.Panel=0;b.W.Crew[0].Board(new V(0,0,-1));b.Step(400);
            Check(b.W.Path!=null && b.W.Pilot==0 && b.W.Throttle>.2f && b.Hull.Origin.Z>210,"nobody at the helm");
            b.W.Join(2);b.Step();Check(b.W.Path==null && b.W.PathOver==PathEnd.Crew && b.W.Throttle==0,"second player");
            b.Table();b.Step();Check(!b.W.Solo && b.Draw(true,far)?.Contains("ALONE")==true,"not with two");
            b.W.Leave(2);b.Step();Check(b.Draw(true,far)==null,"alone again");
            // At the helm the wheel takes over and keeps the throttle. Holding a heading does too.
            b.Step(200);b.Keys.Panel=0;b.W.Crew[0].Board(Deck.Pilot);b.W.Act(0,ActionKey.Use,b.Hull);b.Step(50);
            float lever=b.W.Throttle; // Before the player touches anything.
            Check(b.W.Pilot==1 && b.W.Path!=null && lever>.2f,"sitting down changes nothing");
            b.W.Rudder=.5f;b.Keys.X=1;b.Step();Check(b.W.PathOver==PathEnd.Helm && MathF.Abs(b.W.Throttle-lever)<.05f && b.W.Rudder>.4f,"wheel");b.Keys.X=0;
            // The hard stop and the anchor end a path, and no path starts at anchor.
            foreach(bool anchor in new[]{false,true}) // true: the anchor. false: the hard stop.
            {
                b.Table();b.W.Pilot=0;b.Step();Check(b.Draw(true,far)==null,"before a stop");b.Step(100);
                b.Keys.Panel=0;b.W.Crew[0].Board(Deck.Pilot);b.W.Act(0,ActionKey.Use,b.Hull);b.Step();
                if(anchor)b.W.Act(0,ActionKey.DropAnchor,b.Hull);else b.Keys.Keys=Buttons.Sprint;
                b.Step();b.Keys.Keys=0;
                Check(b.W.Path==null && b.W.PathOver==PathEnd.Stopped && b.W.Throttle==0,"stop, anchor "+anchor);
            }
            b.Table();b.W.Pilot=0;b.Step();Check(b.Draw(true,far)?.Contains("ANCHOR")==true && b.W.Path==null,"at anchor");b.W.RaiseAnchor();
            // Leaving the boat stops the engine, so she waits for the swimmer.
            b.Table();b.W.Pilot=0;b.Step();Check(b.Draw(true,far)==null,"again");b.Step(200);
            b.Keys.Panel=0;b.W.Crew[0].Mode=Mode.Swim;b.W.Crew[0].Pos=b.Hull.World(new V(6,-1,0));b.Step();
            Check(b.W.PathOver==PathEnd.Overboard && b.W.Throttle==0,"overboard");
            b.Table();b.Step();Check(b.Draw(true,far)==null,"back aboard");
            foreach(var act in new[]{ActionKey.Respawn,ActionKey.Overboard})
            {
                b.Step(200);b.W.Act(0,act,b.Hull);Check(b.W.PathOver==PathEnd.Overboard && b.W.Path==null && b.W.Throttle==0,act+" ends it");
                b.Table();b.Step();Check(b.Draw(true,far)==null,"after "+act);
            }
            // Letting go of the helm leaves her on the path.
            b.Step(200);b.Keys.Panel=0;b.W.Crew[0].Board(Deck.Pilot);b.W.Act(0,ActionKey.Use,b.Hull);b.Step();lever=b.W.Throttle;
            b.W.Act(0,ActionKey.Use,b.Hull);Check(b.W.Pilot==0 && b.W.Path!=null && b.W.Throttle==lever,"left the helm");
            b.W.Reset();Check(b.W.Path==null,"new trip");
            foreach(PathEnd end in Enum.GetValues(typeof(PathEnd)))Check(end==PathEnd.None==(Autopilot.Words(end)==null),"words "+end);
        }
        // Round the point below Lamp Run in Gull Inlet, and blown toward the shore.
        static void PathNearLand()
        {
            // The planner's own idea of clear water, so the test follows the map if it changes.
            var b=new PathBoat(Harbor.Berth+At(0,40));
            V[] way={At(Harbor.Berth.X+10,Harbor.Berth.Z+140),At(Harbor.Berth.X+120,Harbor.Berth.Z+260)};
            string why=b.Draw(true,way);Check(why==null,"out of the harbor: "+why);
            var trip=b.Sail(20000,way);
            Check(b.W.PathOver==PathEnd.Arrived && trip.depth>Shoals.Draft,$"kept off: {b.W.PathOver} stray {trip.stray:F1} depth {trip.depth:F1}");
            // A wind she can't hold against. She must stop her engine and say so before she touches.
            V open=At(500,300);float edge=open.X;
            while(Autopilot.Clear(At(edge,300),At(edge-1,300),b.W.Bottom))edge--; // Last clear place to the west.
            b=new PathBoat(At(edge+25,300)){Push=new V(-5,0,0)};
            Check(b.Draw(false,At(edge+25,500))==null,"start beside the shore");
            b.Sail(20000,At(edge+25,500));
            Check(b.W.PathOver==PathEnd.Land && !b.W.Aground,"land guard: "+b.W.PathOver);
        }
        // One player rings a school alone: draws past it, works the winch, and the boat brings the marker back.
        static void PathNetAlone()
        {
            foreach(bool burst in new[]{false,true})
            foreach(bool drawn in new[]{false,true}) // Draw the ring too, or only the way up to the school.
            {
                // Start 45 m short of a real school. fish: its middle, where it will be when the net is about half out.
                var water=new Watch();water.FitNet(true,true);water.EnableGrounds(83);var school=water.Grounds.Groups.First(g=>g!=null && g.Species==StockKind.Herring);
                for(int i=0;i<2250;i++)water.Grounds.Advance(V.Zero,0,0); // They swim on. Aim ahead, as the chart's MEET FISH does.
                V fish=school.Center;
                var b=new PathBoat(fish+At(19,-45),0,true){Burst=burst};b.W.IceOpen=true;
                var way=new List<V>{fish+At(18,-5)};
                if(drawn)for(int a=0;a<=330;a+=15)way.Add(fish+At(18*MathF.Cos(a*MathF.PI/180),18*MathF.Sin(a*MathF.PI/180)));
                string why=b.Draw(false,way.ToArray());Check(why==null,"start: "+why);
                b.Keys.Panel=0;b.W.Crew[0].Board(NetDrill.Feet); // Leaves the chart for the winch.
                // Pays out once the school is close ahead.
                for(int i=0;i<4000 && b.Hull.Origin.Z<fish.Z-14;i++)b.Step();
                b.Script=new NetCrew();
                string tag=$"burst {burst} ring {drawn}";bool hooked=false;
                for(int i=0;i<9000 && !hooked;i++){b.Step();hooked=b.W.NetRig.Pinned;}
                Check(hooked,$"{tag} no hook: path {b.W.PathOver} net {b.W.NetRig.Length:F0} m");
                b.Step(200);Check(b.W.Path!=null && b.W.Path.Holding && Harbor.Speed(b.Hull)<2,tag+" holds still");
                for(int i=0;i<30000 && !b.Script.Done;i++)b.Step();
                int caught=b.Kit.Herring+b.Kit.Big;
                b.Step(5);
                Check(b.Script.Done && caught>=4,$"{tag} catch {caught}");
                Check(b.W.Path==null && b.W.PathOver==PathEnd.NetHome && b.W.Throttle==0,tag+" ends "+b.W.PathOver);
            }
        }
    }
}
