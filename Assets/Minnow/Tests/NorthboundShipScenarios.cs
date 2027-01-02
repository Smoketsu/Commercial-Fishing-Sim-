using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow.Pots;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The Northbound as a boat of the main game: walking, going overboard, pots, live crab, stability and the shop.
    public static partial class Scenarios
    {
        // Runs a test aboard the Northbound and always puts Tin Minnow back for the tests that follow.
        static void OnNorthbound(Action test)
        {
            Deck.Use(Boat.Northbound);
            try{test();}finally{Deck.Use(Boat.TinMinnow);}
        }
        // A level hull. at: middle of the boat on the water. speed: metres a second ahead.
        static Frame Ship(V at,float speed=0)
        {
            var origin=new V(at.X,NorthboundHull.Float,at.Z);
            return new Frame(origin,Quaternion.Identity,new V(0,0,speed),V.Zero,origin);
        }
        // Every 10 cm cell and height a crew member can walk to from the spawn, using the inside ladders.
        static List<V> NorthboundFloor()
        {
            const float cell=.1f; // Grid spacing in metres.
            var seen=new HashSet<(int,int,int)>();var open=new Queue<V>();var all=new List<V>();
            void Add(V p)
            {
                p=new V(MathF.Round(p.X/cell)*cell,p.Y,MathF.Round(p.Z/cell)*cell);
                if(Deck.Blocked(p,1.78f,0))return; // Checked at the height they come from, as Motor does, or this would drop off the side of a stair.
                p.Y=Deck.Floor(p);
                if(!Deck.Supported(p) || Deck.Blocked(p,1.78f,0))return;
                if(!seen.Add(((int)MathF.Round(p.X/cell),(int)MathF.Round(p.Y),(int)MathF.Round(p.Z/cell))))return;
                open.Enqueue(p);all.Add(p);
            }
            Add(Deck.Spawn(0));
            while(open.Count>0)
            {
                var p=open.Dequeue();
                foreach(var d in new[]{V.UnitX,-V.UnitX,V.UnitZ,-V.UnitZ})Add(p+d*cell);
                for(int i=0;i<4;i++)if(V.Distance(p,NorthboundHull.Ladders[i])<.8f)Add(NorthboundHull.Ladders[i^1]);
            }
            return all;
        }

        static void NorthboundWalk()=>OnNorthbound(()=>
        {
            var floor=NorthboundFloor();
            Check(floor.Count*.01f>170,"room to walk, got "+floor.Count*.01f);
            void Reach(string what,V at,float reach)=>Check(floor.Any(p=>V.Distance(p,at)<reach),"no way to "+what);
            Reach("the winch",NorthboundHull.Brake,.3f);Reach("the rail",NorthboundHull.Guide,.4f);
            Reach("the sorting table",NorthboundHull.Sorting,.3f);Reach("the intake hatch",NorthboundHull.Intake,.3f);
            Reach("the receiver",NorthboundHull.Receiver,.3f);Reach("the valve",NorthboundHull.Valve,.3f);
            for(int i=0;i<4;i++)Reach("live well "+i,NorthboundHull.Well(i),.3f);
            Reach("the foredeck",new V(0,NorthboundHull.Fore,13),.4f);Reach("the engine room",NorthboundHull.Service,.4f);
            foreach(var f in new[]{Fixture.Helm,Fixture.Chart,Fixture.Lamp,Fixture.Ring,Fixture.Hatch})
                Check(floor.Any(p=>Deck.Nearby(p,Mode.Deck,0)==f),"no way to the "+f);
            // The sea is hidden from an eye in her closed rooms only, and that eye is always inside the walls that show it again in doors and windows.
            foreach(var p in floor)
            {
                if(NorthboundHull.InHold(p))continue; // There it is hidden by the feet.
                var eye=p+V.UnitY*1.62f;bool room=NorthboundHull.Room(eye);
                Check(!room || NorthboundHull.Indoors(p),"sea hidden on deck at "+p);
                Check(room || !NorthboundHull.Indoors(p+V.UnitZ*.4f) || !NorthboundHull.Indoors(p-V.UnitZ*.4f),"sea shown in a room at "+p); // A doorway is neither.
                float z=eye.Z+NorthboundHull.Mid;var w=NorthboundHull.SeaWalls;int box=z<20?0:1; // House or forecastle.
                Check(!room || eye.X>w[box,0]+.2f && eye.X<w[box,1]-.2f && z>w[box,2]+.2f && z<w[box,3]-.2f && eye.Y>w[box,4] && eye.Y<w[box,5],"eye outside the sea walls at "+p);
            }
            Check(floor.Any(p=>(Danger.Nearby(p)&1)!=0) && floor.Any(p=>(Danger.Nearby(p)&2)!=0),"both seams can be reached");
            // On foot down the engine stair, off its foot and round it to the port seam.
            var mender=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(-1.68f,0,6.1f-NorthboundHull.Mid)};var calm=Ship(V.Zero);
            foreach(var goal in new[]{new V(-1.68f,NorthboundHull.Low,NorthboundHull.PortSeam.Z),NorthboundHull.PortSeam}) // Straight lines from one to the next.
                for(int t=0;t<200;t++)
                {
                    float x=goal.X-mender.Pos.X,z=goal.Z-mender.Pos.Z; // Metres still to go.
                    Motor.Step(ref mender,new Command{X=Math.Clamp(x*5,-1,1),Z=Math.Clamp(z*5,-1,1)},calm,calm,sea,0);
                }
            Check(V.Distance(mender.Pos,NorthboundHull.PortSeam)<.1f && (Danger.Nearby(mender.Pos)&Bilge.Port)!=0,"walks to the port seam, stands at "+mender.Pos);
            // Whoever steps off the side of the engine stair gets out of the port passage again on foot.
            var lost=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(-1.5f,NorthboundHull.Low,5-NorthboundHull.Mid)};var still=Ship(V.Zero);
            for(int t=0;t<400 && lost.Pos.Y<-.1f;t++)Motor.Step(ref lost,new Command{X=lost.Pos.Z<-9?Math.Clamp((-1.68f-lost.Pos.X)*9,-1,1):0,Z=lost.Pos.Y>-2.8f?-1:1},still,still,sea,0);
            Check(lost.Mode==Mode.Deck && MathF.Abs(lost.Pos.Y)<.1f,"trapped in the port passage at "+lost.Pos);
            void Stands(string what,V p)=>Check(!Deck.Blocked(p,1.78f,0) && MathF.Abs(Deck.Floor(p)-p.Y)<.01f,"nobody can stand at "+what);
            for(int i=0;i<6;i++)Stands("spawn "+i,Deck.Spawn(i));
            Stands("the helm",Deck.Pilot);Stands("the landing",Deck.Landing);
            for(int i=0;i<4;i++)Stands("ladder "+i,NorthboundHull.Ladders[i]);
            // Up the bridge stair and down the engine stair on foot, without a jump of the view.
            void Climb(V from,V to)
            {
                var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=from};var hull=Ship(V.Zero);
                for(int t=0;t<200;t++)
                {
                    float before=s.Pos.Y;
                    Motor.Step(ref s,new Command{Z=to.Z>from.Z?1:-1},hull,hull,sea,0);
                    Check(MathF.Abs(s.Pos.Y-before)<.13f,"smooth stair at "+s.Pos);
                }
                Check(s.Mode==Mode.Deck && MathF.Abs(s.Pos.Y-to.Y)<.1f,"stair ends at "+s.Pos);
            }
            Climb(new V(-1.66f,0,9.3f-17),new V(-1.66f,NorthboundHull.Bridge,5.8f-17));
            Climb(new V(-1.66f,NorthboundHull.Bridge,5.8f-17),new V(-1.66f,0,9.3f-17));
            // The wing console on the bridge is solid, and the way past it to the wheel and the chart table is open.
            Check(NorthboundHull.Stops(new V(2.9f,NorthboundHull.Bridge,8-17)),"Wing console is solid");
            for(float z=6;z<9;z+=.1f)Check(!NorthboundHull.Stops(new V(1.7f,NorthboundHull.Bridge,z-17)),$"Clear beside the wing console at {z:F1}");
            Climb(new V(-1.68f,0,6.1f-17),new V(-1.68f,NorthboundHull.Low,9.2f-17));
            Climb(new V(-1.6f,NorthboundHull.Low,30-17),new V(-1.6f,0,26.7f-17));
            // Whoever walks straight at a stair, anywhere across its width, gets to its other end or is stopped before it, never partway.
            for(int k=0;k<NorthboundMap.Ramps.GetLength(0);k++)foreach(bool down in new[]{true,false})foreach(var keys in new[]{default(Buttons),Buttons.Sprint}) // keys: walking or running.
            {
                float foot=NorthboundMap.Ramps[k,0]-17,low=NorthboundMap.Ramps[k,1],head=NorthboundMap.Ramps[k,2]-17,high=NorthboundMap.Ramps[k,3]; // Its two ends: deck Z and height, metres.
                int done=0;                                  // Tracks that lead all the way.
                for(float x=-2.1f;x<-1.1f;x+=.01f)foreach(float aside in new[]{0,-.3f,.3f}) // Across the ship, metres, and how much they lean to a side on the way.
                {
                    var from=down?new V(x,high,head-.25f):new V(x,low,foot+.25f);
                    if(Deck.Blocked(from,1.78f,0))continue;
                    var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=from};var hull=Ship(V.Zero);
                    for(int t=0;t<150;t++)
                    {
                        float before=s.Pos.Y;
                        Motor.Step(ref s,new Command{X=aside,Z=down?1:-1,Keys=keys},hull,hull,sea,0);
                        Check(MathF.Abs(s.Pos.Y-before)<.2f,$"off the side of stair {k} at {s.Pos}, from {from}, leaning {aside}");
                    }
                    Check(s.Pos.Y<low+.12f || s.Pos.Y>high-.12f,$"stuck on stair {k} at {s.Pos}, from {from}, leaning {aside}");
                    if(MathF.Abs(s.Pos.Y-(down?low:high))<.12f)done++;
                }
                Check(done>120,$"stair {k} is open across its width, {done} tracks lead along it");
            }
        });

        // Jump into the open chute of the basket hatch and stand in the sorting room.
        static void NorthboundChute()=>OnNorthbound(()=>
        {
            var still=Ship(V.Zero);
            Frame Lying(int t)=>still;
            Frame Moored(int t)=>Docked();
            // Making 4 m/s in a swell that lifts her .8 m and drops her again every 4.8 s, so the deck falls away under a jump at up to 1.4 m/s2, while she
            // rolls 7 degrees to each side. t: tick. phase: how far into the swell tick 0 is, radians.
            Func<int,Frame> Waves(float phase)=>t=>
            {
                const float swell=1.31f,sway=1.05f;        // Radians a second of the swell and of her roll.
                float time=t*Motor.Dt,lift=swell*time+phase,roll=sway*time+phase*1.7f; // Seconds, then where she is in the swell and in her roll, radians.
                var at=still.Origin+new V(0,.8f*MathF.Sin(lift),4*time);
                return new Frame(at,Quaternion.CreateFromAxisAngle(V.UnitZ,.12f*MathF.Sin(roll)),new V(0,.8f*swell*MathF.Cos(lift),4),V.UnitZ*(.12f*sway*MathF.Cos(roll)),at);
            };
            var rim=NorthboundHull.Rollers;                // Middle of the opening. Its rim is .98 high.
            // hull: how the boat lies on each tick. port: in the harbor. side: the way they jump. run: sprinting. Returns where they end up, deck metres.
            // back: how far from the rim they start, metres.
            V Jump(Func<int,Frame> hull,bool port,V side,bool run,bool jump,float back,out Mode mode)
            {
                var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(rim.X,0,rim.Z)-side*1.8f};
                for(int t=0;t<100 && !Deck.Blocked(s.Pos+side*.02f,1.78f,0);t++)s.Pos+=side*.02f; // Right up to the rim.
                s.Pos-=side*back;
                Check(!Deck.Blocked(s.Pos,1.78f,0),"room in front of the chute at "+s.Pos);
                if(port)Quayside.Place(ref s,hull(0).World(s.Pos));
                bool landed=false;                         // They are below the rollers.
                for(int t=0;t<200;t++)
                {
                    var keys=(run?Buttons.Sprint:0)|(jump && t==0?Buttons.Jump:0);
                    var cmd=new Command{X=t<60?side.X:0,Z=t<60?side.Z:0,Keys=keys}; // They let go of the keys after 1.2 s.
                    if(port)Quayside.Step(ref s,cmd,hull(t+1),sea,false);else Motor.Step(ref s,cmd,hull(t),hull(t+1),sea,0);
                    Check(s.Mode!=Mode.Swim,"swims in the chute");
                    V feet=s.Mode==Mode.Deck?s.Pos:hull(t+1).Local(s.Pos);
                    if(landed || feet.Y>rim.Y-.1f)continue;
                    landed=true;
                    Check(V.Distance(feet,NorthboundHull.Receiver)<.01f,"comes out of the chute at "+feet);
                }
                mode=s.Mode;
                return port?hull(200).Local(s.Pos):s.Pos;
            }
            bool Below(V end)=>MathF.Abs(end.Y-NorthboundHull.Low)<.01f && !Deck.Blocked(end,1.78f,0); // On the floor of the sorting room, with room to stand.
            // From her port side, from aft, and from the corner between them.
            foreach(var side in new[]{V.UnitX,V.UnitZ,V.Normalize(new V(1,0,1))})foreach(bool run in new[]{false,true})
            {
                string way=side+(run?" running":" walking");
                foreach(float back in new[]{0,.5f,1,1.5f})
                {
                    var end=Jump(Lying,false,side,run,true,back,out var mode);
                    Check(mode==Mode.Deck && Below(end),$"jump down the chute {way} from {back} ends at {end} {mode}");
                    end=Jump(Moored,true,side,run,true,back,out mode);
                    Check(mode==Mode.Ashore && Below(end),$"jump down the chute in port {way} from {back} ends at {end} {mode}");
                }
                for(float phase=0;phase<6.28f;phase+=.2f)
                {
                    foreach(float back in new[]{0,.5f,1,1.5f})
                    {
                        if(back>1 && !run)continue;        // Too far to walk: off a deck that heaves up, they fall short of the corner.
                        var end=Jump(Waves(phase),false,side,run,true,back,out var mode);
                        Check(mode==Mode.Deck && Below(end),$"jump down the chute in waves at {phase:F1} {way} from {back} ends at {end} {mode}");
                    }
                    Check(Jump(Waves(phase),false,side,run,false,0,out _).Y>-.1f,"walks into the chute in waves without a jump "+way);
                }
                Check(Jump(Lying,false,side,run,false,1,out _).Y>-.1f,"walks into the chute without a jump "+way);
                Check(Jump(Moored,true,side,run,false,1,out _).Y>-.1f,"walks into the chute in port without a jump "+way);
            }
            // A running jump just aft of the hatch stays on deck, and somebody thrown flat across it flies on.
            var past=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(rim.X-2,0,rim.Z-1.2f)};
            for(int t=0;t<100;t++)
            {
                Motor.Step(ref past,new Command{X=t<30?1:0,Keys=Buttons.Sprint|(t==0?Buttons.Jump:0)},still,still,sea,0);
                Check(t!=10 || past.Velocity.X>5.5f,"a jump past the chute keeps its speed "+past.Velocity);
            }
            Check(past.Mode==Mode.Deck && past.Pos.Y>-.1f,"a jump past the chute ends at "+past.Pos);
            var over=new Sailor{Id=1,Mode=Mode.Air,Thrown=1,Pos=still.World(rim+new V(-.4f,1.1f-rim.Y,0)),Velocity=new V(6,3,0)};
            for(int t=0;t<200 && over.Mode==Mode.Air;t++)Motor.Step(ref over,default,still,still,sea,0);
            Check(over.Mode!=Mode.Air && V.Distance(over.Pos,NorthboundHull.Receiver)>1,"thrown across the chute ends at "+over.Pos);
            // Thrown in by a crewmate 2.2 m to port, 3.8 m/s sideways and 4.2 m/s up: down, but not in the sea.
            V from=new V(rim.X-2.2f,.48f,rim.Z),speed=new V(3.8f,4.2f,0);
            for(float phase=0;phase<6.28f;phase+=.5f)
            {
                var hull=Waves(phase);
                var body=new Sailor{Id=1,Mode=Mode.Air,Thrown=1,Pos=hull(0).World(from),Velocity=hull(0).At(hull(0).World(from))+hull(0).Direction(speed)};
                for(int t=0;t<200 && body.Mode==Mode.Air;t++)Motor.Step(ref body,default,hull(t),hull(t+1),sea,0);
                Check(body.Mode==Mode.Down && V.Distance(body.Pos,NorthboundHull.Receiver)<.01f,$"thrown down the chute at {phase:F1} {body.Mode} {body.Pos}");
            }
            // In port nobody lies down after a throw, on the quay or here.
            var guest=new Sailor{Id=1,Mode=Mode.Ashore,Thrown=1,Pos=Docked().World(from),Velocity=speed};
            for(int t=0;t<200;t++)Quayside.Step(ref guest,default,Docked(),sea,false);
            Check(guest.Mode==Mode.Ashore && guest.Thrown==0 && V.Distance(Docked().Local(guest.Pos),NorthboundHull.Receiver)<.01f,"thrown down the chute in port "+guest.Mode+" "+Docked().Local(guest.Pos));
        });

        static void NorthboundOverboard()=>OnNorthbound(()=>
        {
            var still=Ship(V.Zero);
            var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(-3.3f,0,-5)};
            Motor.Step(ref s,new Command{X=-1,Keys=Buttons.Jump|Buttons.Sprint},still,still,sea,0);
            for(int t=0;t<200 && s.Mode!=Mode.Swim;t++)Motor.Step(ref s,new Command{X=-1},still,still,sea,0);
            Check(s.Mode==Mode.Swim && still.Local(s.Pos).X<-4.8f,"jumps over the rail, "+s.Mode+" "+still.Local(s.Pos));
            s.Pos=still.World(Deck.Ladder+new V(0,-1.2f,-2));
            for(int t=0;t<100;t++)Motor.Step(ref s,new Command{Z=1},still,still,sea,0);
            var w=new Watch();int i=w.Join(1);w.Crew[i]=s;
            Check(Deck.Nearby(still.Local(s.Pos),s.Mode,0)==Fixture.Ladder,"swimmer finds the ladder "+still.Local(s.Pos));
            w.Act(i,ActionKey.Use,still);
            for(int t=0;t<Motor.ClimbTicks+2;t++)w.Tick(new Command[6],still,still,sea);
            Check(w.Crew[i].Mode==Mode.Deck && V.Distance(w.Crew[i].Pos,Deck.Landing)<.01f,"climbs aboard");
            Check(V.Distance(SeaMotion.ClimbFeet(1),Deck.Landing)<.01f && MathF.Abs(SeaMotion.ClimbFeet(0).Y-(Deck.Ladder.Y-1))<.01f,
                "drawn climb meets the rules");
            // Throw a person from everywhere in every direction. Nobody may hang in the air or sink into the hull.
            var dice=new Random(4);var floor=NorthboundFloor();
            float Roll(float lo,float hi)=>lo+(hi-lo)*(float)dice.NextDouble();
            for(int n=0;n<6000;n++)
            {
                var p=floor[dice.Next(floor.Count)];
                float speed=Roll(0,7),way=Roll(0,6.28f);
                var body=new Sailor{Id=1,Mode=Mode.Air,Thrown=1,Pos=still.World(p+V.UnitY*.48f),
                    Velocity=new V(speed*MathF.Cos(way),Roll(-1,6.3f),speed*MathF.Sin(way))};
                for(int t=0;t<500 && body.Mode==Mode.Air;t++)Motor.Step(ref body,default,still,still,sea,0);
                Check(body.Mode==Mode.Down || body.Mode==Mode.Swim,"thrown from "+p+" stays "+body.Mode+" at "+still.Local(body.Pos));
                if(body.Mode==Mode.Swim){Check(p.Y>-1 && p.Y<3,"nobody swims in the hold, from "+p);continue;}
                Check(!Deck.Blocked(body.Pos,1.78f,0) && Deck.Supported(body.Pos) && MathF.Abs(body.Pos.Y-Deck.Floor(body.Pos))<.01f,
                    "lands standing room "+p+" "+body.Pos);
                Check(p.Y>=-1 || body.Pos.Y<.11f, // Up an open stair to the main deck at most. The sill of the forecastle door, beside the bow stair, is .1 high.
                    "nobody flies up through the deck from "+p+" to "+body.Pos);
            }
            // The rail across the foredeck's back edge stops whoever walks or runs at it, and whoever jumps when already against it. A leap on the
            // way there clears its .9 m, or the ladder in its gap, and ends on the working deck. leap: tick of the jump, or -1 for none.
            for(float x=-4;x<4.2f;x+=.1f)foreach(bool run in new[]{false,true})foreach(int leap in new[]{-1,0,1,2,3,40})
            {
                var walker=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(x,NorthboundHull.Fore,27.2f-NorthboundHull.Mid)};
                if(Deck.Blocked(walker.Pos,1.78f,0))continue;
                bool chute=false;                                                                                 // They fell into the crab chute under the foredeck's edge.
                for(int t=0;t<150;t++)
                {
                    Motor.Step(ref walker,new Command{Z=-1,Keys=(run?Buttons.Sprint:0)|(t==leap?Buttons.Jump:0)},still,still,sea,0);
                    chute|=walker.Mode==Mode.Air && NorthboundHull.Chute(still.Local(walker.Pos)) && still.Local(walker.Pos).Y<0;
                }
                var end=walker.Mode==Mode.Air || walker.Mode==Mode.Swim?still.Local(walker.Pos):walker.Pos;
                bool over=leap>=0 && (leap<4 || MathF.Abs(x+3)<.5f) && MathF.Abs(end.Y-(chute?NorthboundHull.Low:0))<.01f && end.Z<26.4f-NorthboundHull.Mid; // Leapt it and landed, below only through the chute.
                Check(walker.Mode!=Mode.Air && walker.Mode!=Mode.Swim && (end.Y>2 || over),"foredeck rail at "+x+(run?" running":" walking")+", jump on tick "+leap+", ends at "+end+" "+walker.Mode);
            }
            // Over the edge of the foredeck, on a ship that lies still, level or heeled. Rounding between world and deck used to hold a few of them on the edge for good.
            var drops=new Random(5);                 // Its own numbers, so that the totes below keep theirs.
            float Any(float lo,float hi)=>lo+(hi-lo)*(float)drops.NextDouble();
            foreach(var at in new[]{V.Zero,new V(900,0,700)})foreach(float heel in new[]{0f,8f,-10f})for(int n=0;n<3000;n++)
            {
                var lean=new Frame(at+V.UnitY*NorthboundHull.Float,Quaternion.CreateFromAxisAngle(V.UnitZ,heel*MathF.PI/180),V.Zero,V.Zero,at+V.UnitY*NorthboundHull.Float); // heel: degrees.
                int side=n%2*2-1;                                                                                     // -1 port, 1 starboard.
                float z=Any(9.6f,16),edge=MathF.Min(NorthboundHull.Width/2,NorthboundHull.HalfBeam(z)-.3f);
                var p=new V(side*(edge+Any(.02f,.37f)),NorthboundHull.Fore+Any(.01f,.6f),z);                      // Feet, just past the edge.
                if(Deck.Blocked(p,1.78f,0))continue;
                var body=new Sailor{Id=1,Mode=Mode.Air,Thrown=(byte)(n%3==0?1:0),Pos=lean.World(p),Velocity=lean.Direction(new V(side*Any(0,1.5f),0,Any(-.5f,.5f)))};
                for(int t=0;t<500 && body.Mode==Mode.Air;t++)Motor.Step(ref body,default,lean,lean,sea,0);
                Check(body.Mode!=Mode.Air,"hangs beside the foredeck from "+p+" heel "+heel+" at "+lean.Local(body.Pos));
                Check(body.Mode==Mode.Swim || body.Pos.Y>2 || body.Pos.Z<26.4f-NorthboundHull.Mid,"pulled into the forecastle from "+p+" heel "+heel+" to "+body.Pos);
            }
            // Inside two things at once, the port rail and the forecastle: only a diagonal is open.
            var wedge=new V(150,NorthboundHull.Float,255.00001526f);var held=new Frame(wedge,Quaternion.Identity,V.Zero,V.Zero,wedge);
            var stuck=new Sailor{Id=1,Mode=Mode.Air,Pos=new V(145.31875610f,1.86f,264.28125f),Velocity=new V(3.1242f,-1,-3.1235f)};
            for(int t=0;t<500 && stuck.Mode==Mode.Air;t++)Motor.Step(ref stuck,default,held,held,sea,0);
            Check(stuck.Mode!=Mode.Air,"hangs in the corner of the rail and the forecastle at "+held.Local(stuck.Pos));
            // A life ring that comes down on the strip under the foredeck's edge goes back to its rack.
            var thrown=new Watch();thrown.Line.State=RingMode.Flying;thrown.Line.Point=still.World(new V(3.6f,-1.1f,13.5f));
            thrown.Tick(new Command[6],still,still,sea);
            Check(thrown.Line.State==RingMode.Rack,"ring floats inside the bow, "+thrown.Line.State);
            for(int n=0;n<2000;n++)
            {
                var p=floor[dice.Next(floor.Count)]+V.UnitY*1.2f;
                if(Deck.Blocked(p-V.UnitY*Tote.HalfHeight,.37f,0))continue;
                var tote=new Tote{Mode=ToteMode.Flight,Revision=1,Point=still.World(p),Velocity=new V(Roll(-5,5),Roll(0,4),Roll(-5,5))};
                for(int t=0;t<1500 && tote.Mode==ToteMode.Flight;t++)tote.Step(still,still,sea,0);
                Check(tote.Mode!=ToteMode.Flight,"tote keeps bouncing from "+p+" at "+still.Local(tote.Point));
            }
        });

        // Can anybody pick up the tote that lies on deck? floor: every place to stand.
        static bool Reachable(List<V> floor,Tote tote)=>floor.Any(p=>
        {
            var d=tote.Point-p; // From the picker's feet to the tote.
            if(d.Y<0 || d.Y>2.1f || d.X*d.X+d.Z*d.Z>1.6f*1.6f)return false;
            return tote.CanTake(new Sailor{Id=1,Mode=Mode.Deck,Pos=p,Yaw=MathF.Atan2(d.X,d.Z)*180/MathF.PI},0,default);
        });

        // Lets a tote go from a crew member's hands and follows it until it rests. at: their feet. yaw: where they face, degrees.
        // act: drop or throw. Fails when it never rests, or rests where nobody at all can pick it up.
        static Tote LetGo(List<V> floor,V at,float yaw,ToteAction act,string what)
        {
            var still=Ship(V.Zero);
            var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=at,Yaw=yaw};
            var tote=new Tote{Mode=ToteMode.Held,Owner=1,Revision=1,Point=Tote.Hand(s,0)};
            Check(tote.Request(act,1,s,still,0,default),"lets go of the tote");
            for(int t=0;t<1500 && tote.Mode==ToteMode.Flight;t++)tote.Step(still,still,sea,0);
            string where=what+" "+at+" yaw "+yaw+" "+act+", now "+(tote.Mode==ToteMode.Deck?tote.Point:still.Local(tote.Point));
            Check(tote.Mode!=ToteMode.Flight,"tote hangs in the air from "+where);
            for(int t=0;t<300 && tote.Mode==ToteMode.Deck;t++)tote.Step(still,still,sea,0);
            if(tote.Mode==ToteMode.Deck)Check(Reachable(floor,tote),"nobody can pick up the tote from "+where);
            return tote;
        }

        // A tote let go right beside a fitting used to start inside its block and hang there for good.
        static void NorthboundTote()=>OnNorthbound(()=>
        {
            var floor=NorthboundFloor();
            // On the bridge, seen from the lower deck right under it.
            var above=floor.First(p=>p.Y>3 && floor.Any(q=>q.Y<-2.8f && V.Distance(q,new V(p.X,q.Y,p.Z))<.3f));
            var under=new Sailor{Id=1,Mode=Mode.Deck,Pos=floor.First(q=>q.Y<-2.8f && V.Distance(q,new V(above.X,q.Y,above.Z))<.3f)};
            Check(!new Tote{Revision=1,Point=above+V.UnitY*Tote.HalfHeight}.CanTake(under,0,default),"takes a tote through the floors");
            for(float yaw=0;yaw<360;yaw+=22.5f)foreach(var act in new[]{ToteAction.Drop,ToteAction.Throw})
            {
                LetGo(floor,NorthboundHull.Intake,yaw,act,"the basket hatch");
                LetGo(floor,new V(1.6f,0,23-NorthboundHull.Mid),yaw,act,"outside the basket hatch");
                LetGo(floor,new V(3.925f,0,17.9f-NorthboundHull.Mid),yaw,act,"the hauler mast");
                Check(LetGo(floor,floor.First(p=>MathF.Abs(p.Y)<.01f && p.Z>27-NorthboundHull.Mid),yaw,act,"the forecastle").Mode==ToteMode.Deck,"tote goes through the forecastle's side");
            }
            // Thrown from the foredeck. One that slid over the edge used to drop to the main deck's height at once, inside the forecastle, and hang there.
            var still=Ship(V.Zero);
            foreach(var feet in floor.Where(p=>MathF.Abs(p.Y-NorthboundHull.Fore)<.01f).Where((p,n)=>n%40==0)) // Every fortieth place to stand there.
            for(int yaw=0;yaw<360;yaw+=15)foreach(int pitch in new[]{-20,20,60}) // Degrees: up, ahead and down.
            {
                var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=feet,Yaw=yaw,Pitch=pitch};
                var tote=new Tote{Mode=ToteMode.Held,Owner=1,Revision=1,Point=Tote.Hand(s,0)};
                Check(tote.Request(ToteAction.Throw,1,s,still,0,default),"throws the tote");
                for(int t=0;t<600 && tote.Mode!=ToteMode.Floating;t++)tote.Step(still,still,sea,0);
                Check(tote.Mode!=ToteMode.Flight,"tote hangs in the air from "+feet+" yaw "+yaw+" pitch "+pitch+", now "+still.Local(tote.Point));
                Check(tote.Mode!=ToteMode.Deck || tote.Point.Y<NorthboundHull.Fore || !Deck.Blocked(tote.Point-V.UnitY*(Tote.HalfHeight-.01f),.35f,0,0),"tote ends inside a foredeck fitting at "+tote.Point);
            }
            // Dropped along the back of the foredeck's rail: no strip between rail and edge holds a tote that nobody can reach.
            for(float x=-4;x<4.2f;x+=.4f)for(float z=26.1f;z<26.6f;z+=.002f)
            {
                var tote=new Tote{Mode=ToteMode.Flight,Revision=1,Point=still.World(new V(x,NorthboundHull.Fore+Tote.HalfHeight+.05f,z-NorthboundHull.Mid))};
                for(int t=0;t<300 && tote.Mode==ToteMode.Flight;t++)tote.Step(still,still,sea,0);
                Check(tote.Mode!=ToteMode.Deck || Reachable(floor,tote),"nobody can reach the tote behind the foredeck's rail, dropped at x "+x+" z "+z+", now "+tote.Point);
            }
            // Sliding off the foredeck's edge on a ship that rolls and heaves. Rounding between world and deck must not catch it on the edge.
            Frame Rolling(float time,float roll,float heel) // Seconds, then degrees: how far she rolls to each side, and about which lean.
            {
                const float rad=MathF.PI/180;
                var at=new V(0,NorthboundHull.Float+.05f*roll*MathF.Sin(1.1f*time),0);
                return new Frame(at,Quaternion.CreateFromAxisAngle(V.UnitZ,(heel+roll*MathF.Sin(.9f*time))*rad),
                    new V(0,.055f*roll*MathF.Cos(1.1f*time),0),new V(0,0,.9f*roll*MathF.Cos(.9f*time)*rad),at);
            }
            foreach(var (roll,heel) in new[]{(0f,0f),(4f,0f),(12f,0f),(0f,8f),(0f,-10f),(6f,-15f)})for(int n=0;n<200;n++)
            {
                int side=n%2*2-1;                                                                 // -1 port, 1 starboard.
                float z=9.5f+n*.03f,edge=MathF.Min(NorthboundHull.Width/2,NorthboundHull.HalfBeam(z)-.3f); // Along the foredeck, and its edge there.
                var tote=new Tote{Mode=ToteMode.Deck,Revision=1,Point=new V(side*(edge-.01f),NorthboundHull.Fore+Tote.HalfHeight,z),Velocity=new V(side*(.4f+n%7*.3f),0,0)};
                var now=Rolling(n,roll,heel);
                int air=0; // Ticks in the air without a break.
                for(int t=1;t<900 && tote.Mode!=ToteMode.Floating;t++)
                {
                    var next=Rolling(n+t*Motor.Dt,roll,heel);
                    tote.Step(now,next,sea,0);now=next;
                    air=tote.Mode==ToteMode.Flight?air+1:0;
                    Check(air<400,"tote hangs at the foredeck's edge, z "+z+" roll "+roll+" heel "+heel+", now "+now.Local(tote.Point));
                }
                Check(tote.Mode!=ToteMode.Deck || Reachable(floor,tote),"nobody can reach the tote that slid off the foredeck, z "+z+" roll "+roll+" heel "+heel+", now "+tote.Point);
            }
        });

        // The Northbound with a crew. Station posts are reached by standing there, as the walk test proves is possible.
        sealed class CrabTrip
        {
            public readonly Watch W=new Watch();
            public Frame Hull=Ship(CrabGround.All[1].Point);
            public readonly Command[] Inputs=new Command[6];
            readonly int[] clicks=new int[7];
            public NorthboundShip Ship=>W.Crab;
            public CrabTrip(int crew,int seed=5) // seed: of the trip. It sets when the return pipe blocks.
            {
                W.StartTrip(seed);
                for(ulong id=1;id<=(ulong)crew;id++)W.Join(id);
            }
            public Action Each; // Runs after every tick when set.
            public void Run(int ticks=1){while(ticks-->0){W.Tick(Inputs,Hull,Hull,sea);Each?.Invoke();}}
            public void Overheat(){W.Throttle=1;for(int n=0;n<13000 && Ship.Power;n++)Run();} // Full ahead until the breaker trips.
            public void Cool(){W.Throttle=0;for(int n=0;n<6000 && W.Readings.Red!=0;n++)Run();}
            public void Stand(ulong id,V at)
            {
                Check(!Deck.Blocked(at,1.78f,0),"stand at "+at);
                W.Crew[W.Find(id)].Board(at);
            }
            public bool Do(ulong id,CrabJob job)=>W.CrabRequest(id,++clicks[id],job,Hull);
            public void Must(ulong id,CrabJob job)
            {
                int i=W.Find(id);
                Check(Do(id,job),"player "+id+" cannot "+job+", offered "+Ship.Context(i,W.Crew[i].Pos,Ship.Hooks(Hull),false,out _));
            }
            public int Misses; // Pots that swung past the table and were lifted again.
            // Works the pot at the rail by its prompts until it is on the bottom or on the table.
            // winch, guide: players at the two stations. The same number twice is one person alone.
            // clumsy: ticks after leaving the water during which nobody touches the brake or the guide line.
            public void Work(ulong winch,ulong guide,string what,int clumsy=0)
            {
                for(int t=0,near=0,left=0;t<9000 && Ship.Rail>=0;t++)
                {
                    var p=Ship.Pose;
                    Check(CrabGuide.Pot(Ship).Length<=26,"too long for the readout: "+CrabGuide.Pot(Ship));
                    if(!Ship.TooFast && Ship.Power)
                        Check((CrabGuide.Pot(Ship)=="Buoy ready to hook")==(p.Phase==SetPhase.Set) &&
                            (CrabGuide.Pot(Ship)=="Coming down on the table")==(p.Phase>=SetPhase.Landing && p.LowerTick>=0 && !p.Seated),"readout at "+p.Phase);
                    if(left>0 && p.TransferAt>left)Misses++;
                    left=p.TransferAt;
                    bool idle=p.TransferAt>0 && near++<clumsy;
                    Array.Clear(Inputs,0,6);
                    Inputs[W.Find(winch)].Keys|=idle?0:CrabCrew.Hold(p,true);
                    Inputs[W.Find(guide)].Keys|=idle?0:CrabCrew.Hold(p,false);
                    if(Ship.Context(W.Find(guide),W.Crew[W.Find(guide)].Pos,false,false,out _)==CrabJob.Lead)Must(guide,CrabJob.Lead);
                    Run();
                }
                Array.Clear(Inputs,0,6);
                Check(Ship.Rail<0,what+" stuck at "+Ship.Pose.Phase+" tick "+Ship.Pose.Tick);
            }
            public int Clean(ulong id) // Stands at the sorting table and throws back what may not be kept. Returns the ticks it took.
            {
                Stand(id,NorthboundHull.Sorting);
                int i=W.Find(id),ticks=0;var hand=new CrabCrew(false);
                for(;Ship.Back.Count>0;ticks++)
                {
                    Check(ticks<6000,"the table is never clean");
                    Inputs[i]=hand.Step(ticks+1,W.Crew[i],Ship,i,false,false,out _);Run();
                }
                Inputs[i]=default;Run();
                return ticks;
            }
            public void ToWell(ulong id,int well) // From the sorting table to a latched live well.
            {
                Clean(id);Must(id,CrabJob.Sort);
                Stand(id,NorthboundHull.Intake);Must(id,CrabJob.Lower);
                Stand(id,NorthboundHull.Receiver);Must(id,CrabJob.Take);
                Stand(id,NorthboundHull.Well(well));Must(id,CrabJob.Seat);Must(id,CrabJob.Latch);
            }
        }

        static void NorthboundCrab()=>OnNorthbound(()=>
        {
            foreach(var g in CrabGround.All)
                Check(Soundings.Suitable(g.Point,CrabGround.Radius) && Soundings.Depth(g.Point)>18,g.Name+" has sea room and depth "+Soundings.Depth(g.Point));
            var t=new CrabTrip(2);var ship=t.Ship;
            Check(t.W.Ship==null && t.W.Fitted==RailKit.Drum && !t.W.Shift(1,t.Hull),"none of the other boats' gear");
            V home=t.Hull.Origin;
            // Two people set a pot, then one person alone sets the next one 25 m on.
            t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);
            t.Must(1,CrabJob.Launch);t.Work(1,2,"set");
            Check(ship.Pots.Count(p=>p.State==CrabPotState.Down)==1 && ship.Pots[0].Ground==2,"a pot soaks on the ground");
            t.Hull=Ship(home+new V(0,0,25));t.Stand(1,V.UnitZ*-6.2f);
            t.Must(2,CrabJob.Launch);t.Work(2,2,"set alone");
            // Leaving the ground costs most of the catch.
            t.Hull=Ship(home+new V(0,0,-60));
            t.Must(2,CrabJob.Launch);t.Work(2,2,"set off the ground");
            Check(ship.Pots[2].Ground==0,"poor bottom");
            Check(!ship.Hooks(Ship(home+new V(0,0,60))),"no buoy in reach out here");
            t.Run(NorthboundShip.SoakTicks);
            t.Hull=Ship(home);t.Run(20);
            Check(ship.BuoyCrab==80 && ship.BuoyRange<2,"the full pot is offered first, "+ship.BuoyCrab+" crab at "+ship.BuoyRange);
            int stock=ship.Stock[1];
            t.Stand(1,NorthboundHull.Brake);t.Must(1,CrabJob.Recover);t.Work(1,2,"lift");
            Check(ship.Table==80 && ship.Stock[1]==stock-80 && ship.Pots[0].State==CrabPotState.Aboard,"eighty crab on the table, got "+ship.Table);
            t.Hull=Ship(home+new V(0,0,25));
            t.Run(20);Check(ship.Hooks(t.Hull) && !t.Do(1,CrabJob.Recover),"the table must be cleared first");
            // Below with the crab. Only a latched basket gets water and counts.
            t.Stand(1,NorthboundHull.Sorting);
            Check(ship.Back.Count==CrabTable.Most && !t.Do(1,CrabJob.Sort) && CrabGuide.Hint(ship,0,NorthboundHull.Sorting,false,false).Contains("overboard"),"the throwbacks go first");
            int picked=t.Clean(1);
            Console.WriteLine($"      {CrabTable.Most} crab thrown back in {picked/50} s by a script that never misses");
            Check(ship.Table==80,"every keeper is still there");t.Must(1,CrabJob.Sort);
            Check(t.W.Crew[0].Hands==HandPose.Crate && ship.Table==0 && !ship.Stow(null),"both arms full");
            t.Stand(1,NorthboundHull.Intake);t.Must(1,CrabJob.Lower);
            Check(t.W.Crew[0].Hands==HandPose.Idle,"hands free");
            t.Stand(1,NorthboundHull.Receiver);t.Must(1,CrabJob.Take);
            Check(CrabGuide.Hint(t.Ship,0,NorthboundHull.Receiver,false,false).StartsWith("Carry to a well with room") &&
                CrabGuide.Hint(t.Ship,0,NorthboundHull.Intake+new V(0,0,-3),false,false).StartsWith("Carry to the intake hatch"),"the place on this level");
            t.Stand(1,NorthboundHull.Well(2));t.Must(1,CrabJob.Seat);
            Check(!ship.Stow(null),"an open basket is not booked");t.Must(1,CrabJob.Latch);
            var hold=new CommercialHold(1,20);
            bool Commit(CargoItem[] crab)=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,crab);
            Check(ship.Stow(Commit) && !ship.Stow(Commit) && hold.Aboard==80 && hold.Used==0,"booked once, without using a box place");
            var lot=hold.Batches(t.W.Fishing.Hold.Clock).Single();
            Check(lot.Cents==200000 && lot.Count==80 && lot.Grams==80*600 && lot.Kind==MarketFish.JonahCrab && lot.Slot==22,"a full basket is worth $2,000");
            // The poor pot.
            t.Hull=Ship(home+new V(0,0,-60));t.Run(20);
            t.Stand(1,NorthboundHull.Brake);t.Must(1,CrabJob.Recover);t.Work(1,2,"lift the poor pot after a miss",700);
            Check(t.Misses==1,"a pot that misses the table is lifted again");
            Check(ship.Table>=12 && ship.Table<=24,"little crab off the ground, got "+ship.Table);
        });

        // Two scripted players take one pot from the launcher to a live well with ordinary input. The one at the rail
        // sees packets a quarter of a second old, and the buttons and presses reach the host late. Walking is predicted,
        // so a guest does not feel the delay there.
        static void NorthboundCrew()=>OnNorthbound(()=>
        {
            var t=new CrabTrip(2);var ship=t.Ship;var w=t.W;
            Check(Deck.Supported(new V(-3.38f,0,-9)) && !Deck.Blocked(new V(-3.38f,0,-9),1.78f,0) &&
                !Deck.Blocked(new V(-3.38f,0,-9.88f),1.78f,0),"room for the practice mate");
            var winch=new CrabCrew(true);var guide=new CrabCrew(false);
            var late=new Queue<byte[]>();var keys=new Queue<(Buttons held,CrabJob job)>();
            NorthboundShip seen=null;int epoch=-1,tick=0,ticks=0;
            for(;ship.Live[0].Place!=BasketPlace.Well || !ship.Live[0].Latched;ticks++)
            {
                if(ship.Rail<0 && ship.Table>0)
                {
                    // Someone who never saw the pot in the water still sorts what is on the table.
                    var newcomer=w.Crew[1];newcomer.Pos=NorthboundHull.Sorting;
                    new CrabCrew(false).Step(1,newcomer,ship,1,false,false,out var first);
                    Check(first==CrabJob.Sort || ship.Back.Count>0 && CrabTable.At(newcomer.Pos),"a missed packet leaves the rail worker waiting");
                }
                Check(ticks<12000,$"stuck: rail {ship.Rail} phase {ship.Pose.Phase} table {ship.Table} basket {ship.Live[0].Place} at {w.Crew[0].Pos} and {w.Crew[1].Pos}");
                if(ship.Rail<0)ship.Ripen();
                if(ticks%4==0)late.Enqueue(ship.Write(1,ticks+1));
                if(late.Count>3)seen=NorthboundShip.Read(late.Dequeue(),ref epoch,ref tick)??seen;
                t.Inputs[0]=winch.Step(ticks+1,w.Crew[0],ship,0,ship.Hooks(t.Hull),false,out var job);
                if(job!=CrabJob.None)t.Do(1,job);
                var c=guide.Step(ticks+1,w.Crew[1],seen,1,seen!=null && seen.Hooks(t.Hull),false,out job);
                keys.Enqueue((c.Keys,job));c.Keys=0;t.Inputs[1]=c;
                if(keys.Count>5){var k=keys.Dequeue();t.Inputs[1].Keys=k.held;if(k.job!=CrabJob.None)t.Do(2,k.job);}
                t.Run();
            }
            Check(ship.Stow(null) && ship.Booked==1 && ship.Live[0].Count==80,"a full basket, took "+ticks/50+" s");
        });

        // Two pots in reach at once, and a winch hand who does not let go after the haul.
        static void NorthboundPrompts()=>OnNorthbound(()=>
        {
            var t=new CrabTrip(2);var ship=t.Ship;V home=t.Hull.Origin;
            t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);
            NorthboundShip Guest(){int epoch=-1,tick=0;return NorthboundShip.Read(ship.Write(1,1),ref epoch,ref tick);}
            t.Must(1,CrabJob.Launch);t.Work(1,2,"set the first");t.Run(20);
            ship.Pots[0].Since=t.W.Fishing.Hold.Clock;t.Must(1,CrabJob.Recover); // Lifted at once, so it has caught nothing.
            Check(!ship.Laden && !Guest().Laden,"an empty pot comes up empty on every screen");t.Work(1,2,"lift it empty");
            t.Must(1,CrabJob.Launch);t.Work(1,2,"set it again");
            t.Hull=Ship(home+new V(0,0,14));
            t.Must(1,CrabJob.Launch);t.Work(1,2,"set the second");
            t.Hull=Ship(home+new V(0,0,8));
            int clock=t.W.Fishing.Hold.Clock; // Trip clock now.
            ship.Pots[0].Since=clock-NorthboundShip.SoakTicks;ship.Pots[1].Since=clock-NorthboundShip.SoakTicks/2;
            t.Run(20);Check(ship.BuoyCrab==80 && ship.BuoyRange>=7,"the fuller of two pots in reach, not the nearer");
            t.Hull=Ship(home+new V(0,0,16));
            t.Run(20);Check(ship.BuoyCrab==40 && ship.BuoyRange<3,"a pot in reach comes before a fuller one out of reach");
            t.Hull=Ship(home+new V(0,0,8));
            t.Run();Check(ship.BuoyCrab==80,"the readout follows within one tick");
            t.Must(1,CrabJob.Recover);Check(ship.Rail==0 && ship.Laden && Guest().Laden,"the pot on the readout comes up, with crab on every screen");
            string Hint(NorthboundShip s)=>CrabGuide.Hint(s,0,t.W.Crew[0].Pos,false,false); // The winch hand's prompt on this copy.
            for(int n=0;n<9000 && ship.Pose.Phase!=SetPhase.Landing;n++)
            {
                t.Inputs[0].Keys=Buttons.Reel;t.Inputs[1].Keys=ship.Pose.Phase<SetPhase.Feeding?Buttons.Ease:0;
                if(ship.Pose.Phase==SetPhase.Feeding)t.Do(2,CrabJob.Lead);
                t.Run();
            }
            void Held(string when)=>Check(ship.Pose.BrakeTick<0 && Hint(ship).StartsWith("Let go first") && Hint(Guest())==Hint(ship),
                "the held key does not brake "+when+", "+Hint(ship));
            t.Run(400);Held("after the haul");
            int first=ship.Pose.TransferAt; // When it left the water. A new lift changes it.
            for(int n=0;n<1000 && ship.Pose.TransferAt==first;n++)t.Run();
            Check(ship.Pose.TransferAt>first+1000,"a missed pot is lifted again");
            t.Run(50);Held("after a new lift");
            t.Inputs[0].Keys=0;t.Run();
            Check(Hint(ship).StartsWith("Hold LMB  Brake") && Hint(Guest())==Hint(ship),"ready to brake");
            t.Inputs[0].Keys=Buttons.Reel;t.Run();
            Check(ship.Pose.BrakeTick>=0 && Hint(ship)=="Release LMB  Lower     RMB  Pull in","a new press brakes");
            t.Inputs[0].Keys=0;t.Run();t.Work(1,2,"lift");
            Check(ship.Table==80 && Guest().Table==80,"its crab is on the table, also for guests");
        });

        // The hand on the pot table: what it takes, what pinches, and which way things fly.
        static void NorthboundSorting()=>OnNorthbound(()=>
        {
            var t=new CrabTrip(2);var ship=t.Ship;var back=ship.Back;int seq=0;
            foreach(var (keepers,want) in new[]{(0,0),(1,1),(14,2),(40,3),(80,6)}){back.Load(keepers,3);Check(back.Count==want,keepers+" keepers bring "+back.Count);}
            t.Stand(1,NorthboundHull.Sorting);var feet=NorthboundHull.Sorting;
            void One(){back.Load(1,0);back.Strays[0].At=new System.Numerics.Vector2(2.6f,20.2f);back.Strays[0].Yaw=0;} // Its claws point forward.
            void Look(float x,float f,bool down,int ticks=1) // Model metres on the table.
            {
                float s=x-feet.X,z=f-feet.Z-NorthboundHull.Mid;
                while(ticks-->0)
                {
                    t.Inputs[0]=new Command{Seq=++seq,Yaw=MathF.Atan2(s,z)*57.29578f,Keys=down?Buttons.Reel:0,
                        Pitch=MathF.Atan2(SortTable.Eye-CrabTable.Top-SortTable.Over,MathF.Sqrt(s*s+z*z))*57.29578f};
                    t.Run();
                }
            }
            NorthboundShip Guest(){int epoch=-1,tick=0;return NorthboundShip.Read(ship.Write(1,1),ref epoch,ref tick);}
            One();Look(2.6f,20.28f,false);Look(2.6f,20.28f,true);
            Check(back.Hurt(0) && Guest().Back.Hurt(0) && CrabGuide.Hint(ship,0,feet,false,false).StartsWith("Pinched"),"the claws pinch");
            Look(3.2f,19.5f,false,80);
            // From behind. A gentle hand puts it down, a quick one to starboard throws it, and one carried past the rim goes over.
            One();Look(2.6f,20.12f,false);Look(2.6f,20.12f,true,8);
            Check(back.Strays[0].Seat==0 && Guest().Back.Strays[0].Seat==0,"held, on every screen");
            Look(2.6f,20.12f,false,40);Check(back.Count==1,"put down again");
            One();Look(2.6f,20.12f,false);Look(2.6f,20.12f,true,3);
            for(int n=1;n<9;n++)Look(2.6f+.05f*n,20.12f,true);
            Look(3,20.12f,false,90);Check(back.Count==0 && Guest().Back.Count==0,"flicked over the starboard side");
            One();Look(2.6f,20.12f,false);Look(2.6f,20.12f,true,3);
            for(int n=1;n<90 && back.Strays[0].At.X<=CrabTable.Right;n++)Look(2.6f+.01f*n,20.12f,true);
            Look(3.4f,20.12f,false,90);Check(back.Count==0,"carried over the side slowly");
            // Somebody with their hands full, or who leaves, holds nothing.
            One();Look(2.6f,20.12f,false);t.W.Crew[0].Patch=1;Look(2.6f,20.12f,true,2);Check(back.Strays[0].Seat<0,"busy with a patch");t.W.Crew[0].Patch=0;
            Look(2.6f,20.12f,false);Look(2.6f,20.12f,true,2);Check(back.Strays[0].Seat==0,"held");
            t.Inputs[0]=default;t.W.Leave(1);t.Run();Check(back.Strays[0].Seat<0 && back.Count==1,"a leaver lets go");
            // One that crosses the rim on the last tick of its flight, 22 after the flick, still goes over.
            One();back.Strays[0].At=new System.Numerics.Vector2(2.49f,20.2f);back.Strays[0].Speed=new System.Numerics.Vector2(2,0);back.Strays[0].Air=22;
            t.Run(90);Check(back.Count==0,"over the rim on the last tick");
            // One put down against the far rim crawls back, so that a hand fits behind it.
            One();back.Strays[0].At=new System.Numerics.Vector2(CrabTable.Right-.1f,CrabTable.Aft+.1f);t.Run(50);
            Check(back.Strays[0].At.X<CrabTable.Right-.29f && back.Strays[0].At.Y>CrabTable.Aft+.29f,"room behind a crab, at "+back.Strays[0].At);
            // Heavy rolling slides them but never off the table.
            t.W.Crew[1].Board(NorthboundHull.Brake);back.Load(80,5);var at=back.Strays[0].At;float moved=0;var place=t.Hull.Origin;
            for(int n=0;n<6000;n++)
            {
                t.Hull=new Frame(place,System.Numerics.Quaternion.CreateFromAxisAngle(V.UnitZ,.24f*MathF.Sin(n*.021f)),V.Zero,V.Zero,place);t.Run();
                Check(back.Count==6 && back.Strays.All(s=>s.At.X>CrabTable.Left && s.At.X<CrabTable.Right && s.At.Y>CrabTable.Aft && s.At.Y<CrabTable.Fore),"off the table at tick "+n);
                moved=Math.Max(moved,(back.Strays[0].At-at).Length());
            }
            Check(moved>.3f,"the roll slides them");
            // Damaged packets are refused and never throw.
            byte[] data=ship.Write(1,1);Check(data.Length==NorthboundShip.Bytes+36 && data.Length<700 && Guest()!=null,"full packet "+data.Length);
            for(int n=0;n<data.Length;n++){int epoch=-1,tick=0;Check(NorthboundShip.Read(data.Take(n).ToArray(),ref epoch,ref tick)==null,"cut at "+n);}
            foreach(int n in new[]{NorthboundShip.Bytes-2,NorthboundShip.Bytes-1,NorthboundShip.Bytes})
            {
                var bad=(byte[])data.Clone();bad[n]=255;int epoch=-1,tick=0;
                Check(NorthboundShip.Read(bad,ref epoch,ref tick)==null,"broken at "+n);
            }
        });

        static void NorthboundTrouble()=>OnNorthbound(()=>
        {
            var t=new CrabTrip(2);var ship=t.Ship;
            void Catch() // One full pot on the table.
            {
                t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);
                t.Must(1,CrabJob.Launch);int pot=ship.Rail;t.Work(1,2,"set");
                ship.Pots[pot].Since-=NorthboundShip.SoakTicks; // A day is too short to soak five pots in turn.
                t.Must(1,CrabJob.Recover);t.Work(1,2,"lift");
            }
            // Too much speed or no power stops the pot, and nothing is lost.
            t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);t.Must(1,CrabJob.Launch);
            t.Overheat();t.Inputs[0].Keys=Buttons.Reel;t.Inputs[1].Keys=Buttons.Ease;t.Run(50);
            Check(!ship.Power && ship.Pose.Phase==SetPhase.Ready,"no winch without power");
            t.Hull=Ship(CrabGround.All[1].Point,3);t.Run(50);
            int at=ship.Pose.Tick;t.Run(50);Check(ship.TooFast && ship.Pose.Tick==at,"waits for the boat to slow down");
            t.Hull=Ship(CrabGround.All[1].Point);
            t.Stand(1,NorthboundHull.Service);
            Check(!t.Do(1,CrabJob.Power),"the engine must cool first");
            t.Cool();t.Must(1,CrabJob.Power);
            t.Stand(1,NorthboundHull.Brake);t.Work(1,2,"set");
            t.Run(NorthboundShip.SoakTicks);t.Must(1,CrabJob.Recover);t.Work(1,2,"lift");
            // A basket dropped in a fall stays where it fell. A leaver's stays aboard too.
            t.Clean(1);t.Must(1,CrabJob.Sort);
            t.W.Crew[0].KnockDown();t.Run(1);
            Check(ship.Live[0].Place==BasketPlace.Deck && t.W.Crew[0].Hands==HandPose.Idle,"dropped");
            t.Run(200);t.Must(1,CrabJob.Pickup);t.W.Leave(1);t.Run(1);
            Check(ship.Live[0].Place==BasketPlace.Deck,"left behind");
            t.W.Join(1);t.Stand(1,ship.Live[0].Point);t.Must(1,CrabJob.Pickup);
            Check(ship.Held(0)==0 && !t.Do(1,CrabJob.Ladder),"no ladders with a basket");
            t.Stand(1,NorthboundHull.Intake);t.Must(1,CrabJob.Lower);
            t.Stand(1,NorthboundHull.Receiver);t.Must(1,CrabJob.Take);
            t.Stand(1,NorthboundHull.Well(0));t.Must(1,CrabJob.Seat);t.Must(1,CrabJob.Latch);
            var hold=new CommercialHold(1,20);
            bool Commit(CargoItem[] crab)=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,crab);
            Check(ship.Stow(Commit),"booked");
            // The return pipe blocks once. Water back in time saves the crab, water too late does not.
            t.Run(NorthboundShip.BlockAt(5));
            Check(ship.Blocked && !ship.Flow,"the return pipe blocks");
            t.Run(CrabWater.Limit-200);Check(ship.Live[0].LostAt==0 && CrabGuide.Dry(ship,out int left)=="Crab needs water: half price in "+left+" s" && left>0 && left<=5,"still whole, and the crew is warned");
            t.Stand(1,NorthboundHull.Valve);t.Must(1,CrabJob.Clear);t.Run(500);
            Check(ship.Flow && ship.Live[0].Debt<CrabWater.Limit-600 && !ship.Stow(Commit) && CrabGuide.Dry(ship,out _)==null,"recovers slowly, with no warning");
            t.Overheat();t.Run(CrabWater.Limit);
            Check(ship.Live[0].LostAt!=0 && ship.Stow(Commit) && !ship.Stow(Commit) &&
                hold.Batches(t.W.Fishing.Hold.Clock).Single().Cents==100000,"a lost grade halves the price once");
            t.Cool();t.Stand(1,NorthboundHull.Service);t.Must(1,CrabJob.Power);
            // A basket in each well does not fill her. The fifth stands beside the first one.
            for(int n=1;n<5;n++){Catch();t.ToWell(1,n%4);}
            Check(!ship.Full && ship.Stow(Commit) && hold.Aboard==400 && hold.Used==0 && ship.InWell(0)>=0 && ship.InWell(4)>=0 && ship.InWell(5)<0,"five baskets, two of them in the first well");
            Check(ship.Stock[1]==240,"crab left on the ground, got "+ship.Stock[1]);
            // Sixteen do. The next pot stays in the water with its crab. The others are made up here.
            t.Stand(1,NorthboundHull.Brake);t.Stand(2,NorthboundHull.Guide);
            t.Must(1,CrabJob.Launch);t.Work(1,2,"set the last");ship.Ripen();t.Run(10);
            for(int n=5;n<NorthboundShip.Baskets;n++)ship.Live[n]=new Basket{Place=BasketPlace.Well,Where=(byte)n,Count=80,Id=100+n,Latched=true,Clock=true,Air=t.W.Fishing.Hold.Clock};
            Check(ship.Full && ship.Stow(Commit) && hold.Aboard==1280 && hold.Used==0 && hold.Batches(t.W.Fishing.Hold.Clock).Length==16,"sixteen baskets in the books");
            Check(ship.Hooks(t.Hull) && ship.BuoyCrab==80 && !t.Do(1,CrabJob.Recover) && ship.Rail<0 && ship.Table==0 && ship.Stock[1]==240,"no lift without room");
            Check(CrabGuide.Hint(ship,0,t.W.Crew[0].Pos,true,false)=="The live wells are full","says why");
            // What guests see.
            t.Stand(1,NorthboundHull.Brake);
            byte[] data=ship.Write(3,100);int epoch=-1,tick=0;
            var seen=NorthboundShip.Read(data,ref epoch,ref tick);
            Check(data.Length==NorthboundShip.Bytes && data.Length<700 && seen!=null && epoch==3 && tick==100 && seen.Table==ship.Table &&
                seen.Pots.SequenceEqual(ship.Pots) && seen.Live.Select(b=>(b.Place,b.Where,b.Count,b.Latched,b.LostAt)).SequenceEqual(
                    ship.Live.Select(b=>(b.Place,b.Where,b.Count,b.Latched,b.LostAt))) && seen.Pose.Phase==ship.Pose.Phase &&
                Math.Abs(seen.Pose.Immersion-ship.Pose.Immersion)<1e-5,"crew packet "+data.Length);
            var badGround=(byte[])data.Clone();badGround[21+17]=4;int badEpoch=-1,badTick=0; // The first pot's ground. There are three.
            Check(NorthboundShip.Read(data,ref epoch,ref tick)==null && NorthboundShip.Read(new byte[40],ref epoch,ref tick)==null &&
                NorthboundShip.Read(badGround,ref badEpoch,ref badTick)==null &&
                NorthboundShip.Read(ship.Write(2,200),ref epoch,ref tick)==null,"late, old and broken packets are ignored");
            t.W.StartTrip(6);
            Check(t.Ship!=ship && t.Ship.Booked==0 && t.Ship.Pots.All(p=>p.State==CrabPotState.Aboard),"fresh trip");
        });

        // The numbers of NorthboundHull in the same forces as Vessel.Drive, without Unity. See HeronStability.
        static void NorthboundStability()=>OnNorthbound(()=>
        {
            const float dt=Motor.Dt,dry=NorthboundHull.DryKg;
            var centre=Hydro.Centre(dry,0,0);
            // height: swell in metres, 50 m long. from: 0 is ahead, 90 is abeam. push: starting roll speed, rad/s.
            // ice: kilograms frozen to the starboard rail.
            (float roll,float pitch,float speed,float sink,float turn) Sail(int ticks,float throttle,float rudder,float height=0,float from=0,float push=0,float ice=0)
            {
                var turn=Quaternion.Identity;V at=new V(0,NorthboundHull.Float,0)+centre,velocity=V.Zero,spin=V.Zero;
                float roll=0,pitch=0,sink=0,a=from*.017453293f,k=2*MathF.PI/50,rate=MathF.Sqrt(9.81f*k);
                for(int t=0;t<ticks;t++)
                {
                    var f=new Frame(at-V.Transform(centre,turn),turn,velocity,spin,at);
                    V force=-V.UnitY*9.81f*dry,torque=V.Zero;
                    void Push(V p,V n){force+=n;torque+=V.Cross(p-at,n);}
                    for(int i=0;i<Hydro.Points;i++)
                    {
                        V p=f.World(Hydro.Sample(i));
                        float sea=height/2*MathF.Sin(k*(p.X*MathF.Sin(a)+p.Z*MathF.Cos(a))+rate*t*dt)*Math.Min(1,t/500f);
                        Push(p,V.UnitY*Hydro.Lift(sea-p.Y,f.At(p).Y,dry,NorthboundHull.Draft,NorthboundHull.Damping));
                    }
                    Push(f.World(new V(4.5f,1,-1)),-V.UnitY*9.81f*ice);
                    V fore=V.Normalize(Fishery.Flat(f.Direction(V.UnitZ))),right=V.Cross(V.UnitY,fore);
                    float surge=V.Dot(velocity,fore),sway=V.Dot(velocity,right);
                    force+=fore*(throttle*NorthboundHull.Thrust+Hydro.Drag(surge)*NorthboundHull.DragScale*dry)
                        -right*(sway*(1.3f+.4f*MathF.Abs(sway))*dry);
                    Push(at-fore*NorthboundHull.SternArm,-right*(rudder*Hydro.RudderFlow(surge,throttle)*NorthboundHull.RudderForce));
                    torque.Y-=spin.Y*dry*NorthboundHull.YawDamping;
                    if(t==0)spin.Z=push;
                    velocity+=force/dry*dt;
                    var back=Quaternion.Conjugate(turn);
                    spin+=V.Transform(V.Transform(torque,back)/(NorthboundHull.Inertia*dry),turn)*dt;spin*=1-.6f*dt;
                    at+=velocity*dt;
                    float w=spin.Length();
                    if(w>1e-6f)turn=Quaternion.Normalize(Quaternion.CreateFromAxisAngle(spin/w,w*dt)*turn);
                    if(t<ticks/3)continue;
                    roll=Math.Max(roll,MathF.Abs(MathF.Asin(f.Direction(V.UnitX).Y))*57.3f);
                    pitch=Math.Max(pitch,MathF.Abs(MathF.Asin(f.Direction(V.UnitZ).Y))*57.3f);
                    sink=Math.Max(sink,MathF.Abs(f.Origin.Y-NorthboundHull.Float));
                }
                return (roll,pitch,Fishery.Flat(velocity).Length(),sink,spin.Y);
            }
            string Show((float roll,float pitch,float speed,float sink,float turn) r)=>
                $"roll {r.roll:F1} pitch {r.pitch:F1} speed {r.speed:F2} sink {r.sink:F2} turn {r.turn:F2}";
            var still=Sail(1500,0,0);
            Check(still.roll<.1f && still.pitch<.1f && still.sink<.02f,"floats level "+Show(still));
            var knock=Sail(1500,0,0,push:.4f);
            Check(knock.roll<1,"rolls back upright "+Show(knock));
            var cruise=Sail(4500,1,0);
            Check(cruise.speed>4.8f && cruise.speed<6 && cruise.pitch<4,"cruises near 10 knots "+Show(cruise));
            var hard=Sail(4500,1,1);
            Check(hard.turn>.1f && hard.turn<.4f && hard.roll<12,"turns without falling over "+Show(hard));
            // Ice that just puts her rail under leans her, and twice as much in a storm does not lay her over.
            float awash=(float)Minnow.Icing.BoatIce.Awash/4.5f;
            var iced=Sail(3000,0,0,ice:awash);
            Check(iced.roll>2 && iced.roll<5,"leans under ice "+Show(iced));
            var worst=Sail(6000,.5f,0,2,90,ice:2*awash);
            Check(worst.roll<23,"twice the ice in a storm "+Show(worst));
            foreach(float from in new[]{0f,45,90})
            {
                var storm=Sail(6000,.5f,0,2,from);
                Check(storm.roll<20 && storm.pitch<15 && storm.sink<3,"storm from "+from+" "+Show(storm));
            }
        });

        // The shop rule, a sale through the real books, and a reload.
        static void NorthboundPurchase()
        {
            bool Allowed(int cleared,params Installation[] owned)=>Commercial.Allowed(Installation.Northbound,cleared,owned.Contains);
            Check(!Allowed(3) && Allowed(4) && Allowed(4,Installation.Heron) && !Allowed(4,Installation.Northbound) &&
                Commercial.Cost(Installation.Northbound)==5200,"$5,200 after the fourth contract");
            foreach(var kit in new[]{Installation.Net,Installation.LineKit})
                Check(Commercial.Allowed(kit,4,_=>false) && !Commercial.Allowed(kit,4,i=>i==Installation.Northbound),"no kit that she cannot fit");
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            try
            {
                string file=Path.Combine(folder,"test");Guid host=Guid.NewGuid();
                var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),77);
                Check(p.Join(host,"A",1)==0,"join "+p.Error);
                void Resume(){p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),77);p.Join(host,"A",1);}
                Check(p.TestDay(2,1) && p.TestGear(Installation.Northbound,true) && p.TestGear(Installation.Net,true),"test company gets her");
                Check(p.Book.Trade.Capacity==20 && p.Book.Trade.Fit(RailKit.Net)==RailKit.None,"twenty boxes, no rail kit");
                Check(p.TestGear(Installation.Heron,true) && p.TestGear(Installation.LineKit,true),"and everything else "+p.Error);
                foreach(RailKit pick in Enum.GetValues(typeof(RailKit))) // The desk sends Drum when the captain takes the Blue Heron.
                {
                    p.Book.Rail=pick;
                    Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Rail==pick,"guests see the pick "+pick);
                }
                // A tester can take the big boats away again after that pick. Tin Minnow then still gets a kit of her own.
                Check(p.TestGear(Installation.Heron,false) && p.TestGear(Installation.Northbound,false) &&
                    p.Book.Trade.Fit(RailKit.Drum) is RailKit.Net or RailKit.Longline,"no stern drum on Tin Minnow");
                Check(p.TestGear(Installation.LineKit,false) && p.TestGear(Installation.Northbound,true),"her again");
                Resume();
                Check(p.Book.Trade.Owns(Installation.Northbound) &&
                    PortCodec.ReadReport(PortCodec.Report(p.Book)).Trade.Owns(Installation.Northbound),"she survives a reload, and guests see her");
                Check(p.Depart(1,p.Book.Revision),"first trip aboard her "+p.Error);
                var f=default(Fishery);
                CargoItem[] Basket(int id,int well,int lost,bool old=false)=>Enumerable.Range(0,old?20:80).Select(n=>new CargoItem(id,n,id,n,MarketFish.JonahCrab,0,
                    NorthboundShip.CrabGrams,Custody.Well,CommercialHold.LiveSlot+well,lost,!old)).ToArray(); // well: place in the wells. old: as the game wrote them while a basket held twenty and a crab brought $12.50.
                bool Land(CargoItem[] c)=>p.TransferCargo(p.Book.Generation,p.HoldRevision,ref f,c);
                Check(!Land(Basket(101,16,-1)) && Land(Basket(101,15,-1)) && Land(Basket(103,1,-1,true)) && !Land(Basket(102,15,-1)) && Land(Basket(102,0,-1)) && Land(Basket(102,0,0)),
                    "one basket in each of sixteen places, and a grade lost later");
                Check(!Land(Basket(101,2,-1)) && Land(LoadBoxes(1,MarketFish.Herring)) && p.HoldCount==184,"a latched basket stays, and boxes still fit");
                Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Freight.Length==4,"guests see box and baskets");
                ReturnToBuyer(p);
                Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),f),"sale "+p.Error);
                Check(p.Book.Last.Gross==150+2000+1000+250,"box, whole basket, half price basket and one from an old save, got "+p.Book.Last.Gross);
                Check(p.Pay(1,p.Book.Revision,new[]{0}),"pay "+p.Error);Resume();
                Check(p.Book.Last.Gross==3400 && p.Book.Last.Cargo.Length==4,"receipt reloads");
            }
            finally{Directory.Delete(folder,true);}
        }
        // The longest career, with sixteen full baskets on every day, still fits in the save: it opens, sells another day, pays and opens again.
        static void NorthboundLongCareer()
        {
            const int finished=250;      // Contracts of four days before the one being fished.
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                var p=Tester(2);
                Check(p.TestGear(Installation.Northbound,true),"hers from the test menu");
                var b=PortCodec.Copy(p.Book);int cash=b.Cash; // cash: what the next day opens with.
                var job=new Contract(RegionId.GullInlet,MarketFish.JonahCrab,4,5000,TripWeather.Fair,ThreatKind.None);
                CargoItem[] Load()=>Enumerable.Range(0,CommercialHold.Most).Select(n=>new CargoItem(1+n/80,n%80,1+n/80,n%80,MarketFish.JonahCrab,0,
                    NorthboundShip.CrabGrams,Custody.Well,CommercialHold.LiveSlot+n/80,-1,true)).ToArray(); // Sixteen baskets of eighty.
                var hold=new CommercialHold(1,20);Check(hold.Transfer(1,0,0,0,Load()),"a full hold");
                Receipt Sold(int day)
                {
                    var d=new Receipt{Day=day,Opening=cash,Crew=new[]{0,1},Wages=new[]{0,0},Signer=0,Ticks=Harbor.DayTicks-1,Items=hold.Items.ToArray(),Cargo=hold.Batches(Harbor.DayTicks-1)};
                    cash=d.Closing;return d;
                }
                for(int n=0;n<finished;n++)
                {
                    b.Trade.signed.Add(n>0?job:new Contract(job.Region,job.Fish,4,Harbor.Target(2),job.Weather,job.Threat)); // The first has the harbor's own quota.
                    for(int day=1;day<=4;day++)b.Trade.history.Add(Sold(day));
                }
                Payday Reopen()
                {
                    var q=new Payday(PortCodec.Load(file),x=>PortCodec.Save(file,x),5);
                    for(int i=0;i<2;i++)Check(q.Join(b.Members[i].Profile,b.Members[i].Name,(ulong)i+1)==i,"crew back");
                    return q;
                }
                b.signed=job;b.Target=job.Target;for(int day=1;day<=3;day++)b.Days.Add(Sold(day));
                b.Stage=TripStage.Paid;b.Generation=1;PortCodec.Save(file,b);
                Check(new FileInfo(file).Length>33554432,"longer than the old limit, "+new FileInfo(file).Length);
                p=Reopen();
                Check(p.Book.Cash==cash && p.Depart(1,p.Book.Revision),"opens and sails "+p.Error);
                var chest=default(Fishery); // No rod fish.
                Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref chest,Load()),"another full hold");
                ReturnToBuyer(p);
                Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),chest) && p.Pay(1,p.Book.Revision,new[]{0,0}),"sold and paid "+p.Error);
                p=Reopen();
                Check(p.Book.Continue && p.Book.Cash==cash+CommercialHold.Price(MarketFish.JonahCrab)/100*CommercialHold.Most,"and opens again");
            }
            finally{foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
        }
        // An ordinary company fishes with rods until the shop sells her the Northbound, then clears a contract with crab alone.
        static void NorthboundCareer()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                var p=new Payday(new Company(),b=>PortCodec.Save(file,b),4);
                p.Join(OldHost,"Skipper",1);p.Join(OldMate,"Mate",2);
                int price=Commercial.Cost(Installation.Northbound);
                bool Buy()=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,Installation.Northbound,price,x=>true);
                for(int day=0;p.Book.Period<4 || !p.Book.Continue || p.Book.Cash<price;day++)
                {
                    Check(day<40,"never earned enough");
                    Check(p.Book.Period>4 || p.Book.Period==4 && p.Book.Continue || p.Book.Trade?.Offered(p.Book,Installation.Northbound)!=true,"not for sale before contract four is cleared");
                    Work(p);
                }
                int paid=p.Book.Cash; // Just before she is bought.
                Check(!p.Book.Testing && Buy() && p.Book.Cash==paid-price && !Buy(),"bought once in the normal shop");
                p=Open(file); // Everything after this comes from the save.
                Check(p.Book.Trade.Owns(Installation.Northbound) && p.Book.Trade.Capacity==20,"hers after a reload");
                int offer=Array.FindIndex(p.Book.Offers(),c=>c.Fish==MarketFish.JonahCrab && p.Book.Equipped(c));
                Check(offer>=0,"a crab contract to sign");
                int period=p.Book.Period+1,cash=p.Book.Cash,days=0;
                do
                {
                    Check(p.Depart(1,p.Book.Revision,offer) && p.Book.Contract.Fish==MarketFish.JonahCrab,"sails for crab");
                    var hold=default(Fishery); // The live catch of this day.
                    for(int well=0;well<4;well++)
                        Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref hold,Enumerable.Range(0,80).Select(n=>new CargoItem(101+well,n,101+well,n,
                            MarketFish.JonahCrab,0,NorthboundShip.CrabGrams,Custody.Well,CommercialHold.LiveSlot+well,-1,true)).ToArray()),"basket "+well);
                    ReturnToBuyer(p);
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),hold) && p.Pay(1,p.Book.Revision,new[]{0,0}),"day sold and paid");
                    days++;
                }while(p.Book.Stage==TripStage.Paid);
                p=Open(file);
                Check(p.Book.Continue && p.Book.Period==period && p.Book.Cash==cash+8000*days,"cleared with crab at $2,000 a basket");
            }
            finally{foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
        }
    }
}
