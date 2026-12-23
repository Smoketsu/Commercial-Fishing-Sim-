using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Walking around the harbor between trips.
    public static partial class Scenarios
    {
        // The boat that Deck says is in use, tied up at the quay.
        static Frame Docked()=>Alongside(Quayside.Moored(Deck.Boat),Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float));
        // Level hull at p with its deck height above the sea.
        static Frame Alongside(V p,float height)
        {
            var origin=new V(p.X,height,p.Z);
            return new Frame(origin,System.Numerics.Quaternion.Identity,V.Zero,V.Zero,origin);
        }
        // Walks s straight at each point in turn, as a player holding W would. Points are metres from Harbor.Berth.
        static void March(ref Sailor s,Frame hull,bool show,params (float x,float z)[] path)
        {
            foreach(var (x,z) in path)
            {
                float left=0; // Metres still to go.
                for(int t=0;t<400;t++)
                {
                    V to=Harbor.Berth+new V(x,0,z)-s.Pos;to.Y=0;left=to.Length();
                    if(left<.12f)break;
                    Quayside.Step(ref s,new Command{Z=Math.Min(1,left*4),Yaw=MathF.Atan2(to.X,to.Z)*57.29578f},hull,sea,show);
                }
                Check(left<.12f && s.Mode==Mode.Ashore,$"Walk to {x},{z} stopped at {s.Pos-Harbor.Berth} {s.Mode}");
            }
        }
        static (float x,float z) From(V world)=>(world.X-Harbor.Berth.X,world.Z-Harbor.Berth.Z);

        static void QuayWalk()
        {
            const bool show=false; // DisplayWalk covers the boat on display.
            void Tour()
            {
                var hull=Docked();
                for(int slot=0;slot<6;slot++)
                {
                    Sailor s=default;Quayside.Place(ref s,hull.World(Deck.Spawn(slot)));
                    var start=s.Pos;
                    Quayside.Step(ref s,default,hull,sea,show);
                    Check(V.Distance(start,s.Pos)<.01f,"Standing still on deck");
                    if(Deck.Boat==Boat.BlueHeron)Quayside.Place(ref s,hull.World(new V(2.57f,0,-1.35f))); // Down from the wheelhouse is HeronWalk's test.
                    if(Deck.Boat==Boat.Northbound)
                    {
                        // Up the bridge stair and back. A floor looked up from the wrong height would drop them through the bridge.
                        Quayside.Place(ref s,hull.World(new V(-1.66f,0,-7.7f)));
                        March(ref s,hull,show,From(hull.World(new V(-1.66f,0,-11.2f))));
                        Check(MathF.Abs(s.Pos.Y-hull.Origin.Y-NorthboundHull.Bridge)<.02f,"On the bridge");
                        // Down the engine stair, and a jump there is not a swim.
                        Quayside.Place(ref s,hull.World(new V(-1.68f,0,-10.9f)));
                        March(ref s,hull,show,From(hull.World(new V(-1.68f,0,-7.8f))));
                        float low=hull.Origin.Y+NorthboundHull.Low; // Height of the lower deck, world metres.
                        Check(MathF.Abs(s.Pos.Y-low)<.1f,"On the lower deck");
                        for(int t=0;t<80;t++)
                        {
                            Quayside.Step(ref s,new Command{Keys=t==0?Buttons.Jump:0},hull,sea,show);
                            Check(s.Mode==Mode.Ashore,"Swimming indoors");
                        }
                        Quayside.Place(ref s,hull.World(new V(-1.66f,NorthboundHull.Bridge,-11.2f)));
                        March(ref s,hull,show,From(hull.World(new V(-1.66f,0,-7.7f))));
                        // Every inside ladder, both ways. A person must be able to stand and jump where it leads.
                        for(int i=0;i<NorthboundHull.Ladders.Length;i++)
                        {
                            V end=NorthboundHull.Ladders[i^1]; // Where it leads, her deck metres.
                            Quayside.Place(ref s,hull.World(NorthboundHull.Ladders[i]));
                            Check(Quayside.Ladder(s.Pos,hull,show,out var to),"Northbound ladder in reach");
                            Quayside.Place(ref s,to);
                            for(int t=0;t<80;t++)Quayside.Step(ref s,new Command{Keys=t==5?Buttons.Jump:0},hull,sea,show);
                            Check(s.Mode==Mode.Ashore && V.Distance(hull.Local(s.Pos),end)<.1f,"Northbound ladder "+i);
                        }
                        Quayside.Place(ref s,start);
                    }
                    var deck=Deck.Boat==Boat.Northbound ?
                        new[]{From(hull.World(new V(-3.4f,0,-6.2f))),From(hull.World(new V(-3.4f,0,-16.4f))),From(hull.World(new V(-2,0,-16.4f))),From(hull.World(new V(-2,0,-17.8f)))} :
                        Deck.Big ?
                        new[]{From(hull.World(new V(2.57f,0,-1.35f))),From(hull.World(new V(2.63f,0,-7.8f))),From(hull.World(new V(2.63f,0,-11.2f)))} :
                        new[]{From(hull.World(new V(0,0,-1))),From(hull.World(new V(0,0,-4.8f))),From(hull.World(new V(0,0,-6.4f)))};
                    March(ref s,hull,show,deck);
                    March(ref s,hull,show,(-10.6f,-8.8f),(-12.35f,-8.8f));
                    Check(MathF.Abs(s.Pos.Y-Quayside.Top)<.001f,"On the planks");
                    foreach(var stop in Quayside.Stops)
                    {
                        var (x,z)=From(stop.point);
                        March(ref s,hull,show,(-12.35f,stop.kind==Stop.Boats?-12.5f:stop.kind==Stop.Desk?-3.4f:12.8f),(x,z));
                        Check(Quayside.Near(s.Pos)==stop.kind,stop.name);
                        March(ref s,hull,show,(-12.35f,stop.kind==Stop.Boats?-12.5f:stop.kind==Stop.Desk?-3.4f:12.8f));
                    }
                    March(ref s,hull,show,(-12.35f,-8.8f),(-10.6f,-8.8f));
                    Array.Reverse(deck);March(ref s,hull,show,deck);
                    Check(MathF.Abs(s.Pos.Y-hull.Origin.Y)<.02f,"Back aboard");
                    Quayside.Place(ref s,Quayside.Spot(slot));start=s.Pos;
                    Quayside.Step(ref s,default,hull,sea,show);
                    Check(V.Distance(start,s.Pos)<.001f,"Clear landing spot");
                }
            }
            Tour();OnHeron(Tour);OnNorthbound(Tour);
        }

        // Aboard the Blue Heron on display, below by one ladder, up by the other and back to the quay.
        static void DisplayWalk()
        {
            const bool show=true;
            var hull=Docked();var ship=Quayside.Display;
            (float x,float z) At(float x,float z)=>From(ship.World(new V(x,0,z))); // Her deck metres to berth metres.
            for(float z=-9;z<=9;z+=.5f)foreach(float x in new[]{-3.4f,0,3.4f})
                Check(z>7 || InletShore.Open(ship.World(new V(x,0,z)),true,0),"She lies in open water");
            Sailor s=default;Quayside.Place(ref s,Quayside.Spot(0));
            March(ref s,hull,show,(-12.35f,-8.8f),(-12.6f,-15),(-14,-16.3f),(-14,-18));
            March(ref s,hull,show,At(2.63f,-7.8f),At(2.57f,-5.5f),At(1.7f,-5.5f));
            Check(MathF.Abs(s.Pos.Y-HeronHull.Float)<.01f,"On her deck");
            void Climb(bool down,string where)
            {
                Check(Quayside.Ladder(s.Pos,hull,show,out var to),where+" ladder in reach");
                Quayside.Place(ref s,to);
                for(int t=0;t<20;t++)Quayside.Step(ref s,new Command{Keys=t==5?Buttons.Jump:0},hull,sea,show);
                Check(s.Mode==Mode.Ashore && Quayside.Below(s.Pos,hull,show)==down,where);
            }
            Climb(true,"Down");
            March(ref s,hull,show,At(1.1f,-3.2f),At(1.3f,-4.7f));
            Climb(false,"Up");
            March(ref s,hull,show,At(2.57f,-5.5f),At(2.63f,-7.8f),(-14,-18),(-14,-16.3f));
            Check(MathF.Abs(s.Pos.Y-Quayside.Top)<.01f,"Back on the quay");
            // Nobody swims through her.
            s.Mode=Mode.Swim;s.Pos=ship.World(new V(4.5f,-1.6f,0));
            for(int t=0;t<400;t++)Quayside.Step(ref s,new Command{Z=1,Yaw=90},hull,sea,show);
            Check(MathF.Abs(ship.Local(s.Pos).X)>3 || MathF.Abs(ship.Local(s.Pos).Z)>9,"Outside her hull");
        }

        static void QuayEdge()
        {
            void Splash(bool show)
            {
                var hull=Docked();
                // Run off the quay end by the rescue ladder, then swim to it.
                Sailor s=default;Quayside.Place(ref s,Quayside.Head);
                for(int t=0;t<150 && s.Mode==Mode.Ashore;t++)
                    Quayside.Step(ref s,new Command{Z=1,Yaw=90,Keys=Buttons.Sprint},hull,sea,show);
                Check(s.Mode==Mode.Swim && s.Pos.X>Harbor.Berth.X-11.4f,"Into the water beside the quay");
                for(int t=0;t<900 && s.Mode==Mode.Swim;t++)
                {
                    V to=Quayside.Foot-s.Pos;
                    Quayside.Step(ref s,new Command{Z=1,Yaw=MathF.Atan2(to.X,to.Z)*57.29578f},hull,sea,show);
                }
                Check(s.Mode==Mode.Ashore && s.Pos==Quayside.Head,"Out by the ladder");
                // No input may put a person inside something solid or leave them floating. Pseudorandom walk, fixed seed.
                var dice=new Random(7);Quayside.Place(ref s,hull.World(Deck.Spawn(0)));Command c=default;
                for(int t=0;t<60000;t++)
                {
                    if(t%35==0)c=new Command{X=dice.Next(-1,2),Z=1,Yaw=dice.Next(360),Keys=(Buttons)dice.Next(8)};
                    Quayside.Step(ref s,c,hull,sea,show);
                    Check(float.IsFinite(s.Pos.LengthSquared()) && s.Pos.Y>-3 && s.Pos.Y<9,"Finite");
                    if(t%3000==0)Quayside.Place(ref s,Quayside.Spot(t/3000%6));
                    foreach(var prop in Quayside.Props)
                        Check(s.Mode!=Mode.Ashore || !prop.Contains(s.Pos-Harbor.Berth,Deck.Radius,1),"Inside "+prop.Name);
                }
            }
            // Between the quay and the boat a swimmer stays where they fell, and swims or is hauled along her side without a jump.
            void Gap()
            {
                var hull=Docked();
                float end=Deck.Pick(5.82f,9.34f,17.34f);  // Metres from her middle to her stern.
                V At(float z)=>new V(Harbor.Berth.X-11.1f,-1.22f,hull.Origin.Z+z); // z: metres ahead of her middle.
                V Come(V p)=>InletShore.Swimmer(Motor.OutsideHull(p,hull),hull,true); // Where a swimmer sent to p ends up.
                V last=Come(At(-20));                     // Where they were one step ago.
                for(float z=-20;z<=20;z+=.05f)
                {
                    V wet=Come(At(z));
                    Check(V.Distance(wet,At(z))<.7f && hull.Local(wet).X<0 && V.Distance(wet,Come(wet))<.01f,$"{Deck.Boat} {z}: fell in and came up at {wet}");
                    Check(V.Distance(wet,last)<.7f,$"{Deck.Boat} {z}: jumped from {last} to {wet}");last=wet;
                }
                // From beside her middle they swim out to the rescue ladder on the quay.
                Sailor s=default;s.Id=1;s.Mode=Mode.Swim;s.Pos=last=Come(At(0));
                for(int t=0;t<1500 && s.Mode==Mode.Swim;t++)
                {
                    V to=Quayside.Foot-s.Pos;             // The way to the ladder.
                    Quayside.Step(ref s,new Command{Z=1,Yaw=MathF.Atan2(to.X,to.Z)*57.29578f},hull,sea,false);
                    Check(s.Mode!=Mode.Swim || V.Distance(s.Pos,last)<.7f,$"{Deck.Boat} swam from {last} to {s.Pos}");last=s.Pos;
                }
                Check(s.Mode==Mode.Ashore,$"{Deck.Boat}: stuck at {s.Pos}");
                // A crewmate hauls them on the ring from near her bow, past the middle, to the ladder: on the quay side, then on the open side.
                float bow=Math.Min(end,10);               // Metres ahead of her middle. The line is 30 m long.
                Haul(hull,Come(At(bow)),0);
                Haul(hull,new V(hull.Origin.X+6,-1.22f,hull.Origin.Z+bow),0);
                // The same while she goes astern, from 1 to 6 knots. The ladder then moves back past the ring.
                foreach(float knots in new[]{1f,2,3,6})
                foreach(int side in new[]{-1,1})
                {
                    var open=Alongside(new V(40,0,-60),hull.Origin.Y); // Clear of the quay and the shore.
                    Haul(open,new V(40+side*6,-1.22f,-60),knots*.5144f);
                }
                // She lies south of the quay with its corner just ahead of her bow. The swimmer is beside the quay, 40 cm wide of
                // her side. The Northbound is longer than the 30 m line, so nobody on it is ahead of her.
                if(Deck.Boat!=Boat.Northbound)
                    Haul(Alongside(new V(Harbor.Berth.X-11.4f-Deck.Pick(2.74f,3.81f,0),0,Harbor.Berth.Z-18-end-1.5f),hull.Origin.Y),new V(Harbor.Berth.X-11,-1.22f,Harbor.Berth.Z-13),0);
            }
            // ship: where the boat starts. start: the swimmer's feet. astern: her speed backwards, m/s.
            void Haul(Frame ship,V start,float astern)
            {
                var watch=new Watch{BuyerQuay=true};
                watch.Join(1);watch.Join(2);watch.Crew[0].Board(Deck.Rack-V.UnitY*1.08f);
                var keys=new Command[6];keys[0].Keys=Buttons.Reel;keys[0].Seq=1;
                watch.Crew[1].Mode=Mode.Towed;watch.Crew[1].Pos=start;V last=start;
                watch.Line=new Ring{State=RingMode.Attached,User=2,Point=start+V.UnitY*1.3f};
                for(int t=0;t<600;t++)
                {
                    var next=Alongside(ship.Origin-V.UnitZ*(astern*Motor.Dt),ship.Origin.Y); // The hull one tick on.
                    watch.Tick(keys,ship,next,sea);ship=next;
                    if(watch.Crew[1].Mode!=Mode.Towed)break;
                    V now=watch.Crew[1].Pos,ring=watch.Line.Point;
                    string where=$"{Deck.Boat} at {ship.Origin}, astern {astern} m/s: hauled from {last} to {now}, ring at {ring}";
                    Check(V.Distance(now,last)<.7f && Fishery.Flat(now-ring).Length()<1,where);last=now;
                    Check(ship.Local(ring).Z<Deck.Pick(7.65f,10.1f,17.9f) || InletShore.Open(ring,true,.1f),where+", through the land");
                }
                Check(watch.Crew[1].Mode==Mode.Climbing,$"{Deck.Boat} at {ship.Origin}, astern {astern} m/s: hauled from {start} but never reached the ladder, last at {last}");
            }
            Gap();OnHeron(Gap);OnNorthbound(Gap);
            Splash(false);Splash(true);OnHeron(()=>Splash(false));OnNorthbound(()=>{Splash(false);Splash(true);});
            // A standing jump on the quay sounds one landing and no footsteps.
            Sailor jumper=default;jumper.Id=1;Quayside.Place(ref jumper,Quayside.Spot(0));
            Presence gait=default;int land=0;float high=0; // Landings heard, and the top of the jump in metres.
            for(int t=1;t<100;t++)
            {
                Quayside.Step(ref jumper,new Command{Keys=t==5?Buttons.Jump:0},Docked(),sea,false);
                var cue=gait.Observe(t,0,0,jumper,Docked());
                Check((cue&Contact.Step)==0 && gait.Pace==0,"Walked in the air");
                if((cue&Contact.Land)!=0)land++;
                high=Math.Max(high,jumper.Pos.Y-Quayside.Top);
            }
            Check(land==1 && high>.8f,$"One landing after a jump, got {land} from {high} m");
        }
    }
}
