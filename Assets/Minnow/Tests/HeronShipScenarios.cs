using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow.Heron;
using V=System.Numerics.Vector3;
using Chore=Minnow.Heron.Job;

namespace Minnow
{
    // The Blue Heron as a boat of the main game: walking, going overboard, the net, the fish and the shop.
    public static partial class Scenarios
    {
        // Runs a test aboard the Blue Heron and always puts Tin Minnow back for the tests that follow.
        static void OnHeron(Action test)
        {
            Deck.Use(Boat.BlueHeron);
            try{test();}finally{Deck.Use(Boat.TinMinnow);}
        }
        // A level hull. at: middle of the boat on the water. speed: metres a second ahead. roll: degrees, starboard side up.
        static Frame Hull(V at,float speed=0,float roll=0)
        {
            var origin=new V(at.X,HeronHull.Float,at.Z);
            return new Frame(origin,Quaternion.CreateFromAxisAngle(V.UnitZ,roll*.017453293f),new V(0,0,speed),V.Zero,origin);
        }

        const float cell=.05f; // Grid spacing of Walk in metres.
        static (int x,int z) Cell(V p)=>((int)MathF.Round(p.X/cell),(int)MathF.Round(p.Z/cell));
        // Every cell a standing player can reach from start, and for each the next cell on the shortest way back there. below: walk the hold instead of the deck.
        static Dictionary<(int x,int z),(int x,int z)> Walk(V start,bool below)
        {
            var seen=new Dictionary<(int x,int z),(int x,int z)>{[Cell(start)]=Cell(start)};var open=new Queue<(int x,int z)>(seen.Keys);
            while(open.Count>0)
            {
                var at=open.Dequeue();
                foreach(var (dx,dz) in new[]{(1,0),(-1,0),(0,1),(0,-1)})
                {
                    var next=(at.x+dx,at.z+dz);var p=new V(next.Item1*cell,below?HeronHull.Low:0,next.Item2*cell);
                    p.Y=Deck.Floor(p);
                    if(seen.ContainsKey(next) || !Deck.Supported(p) || Deck.Blocked(p-V.UnitX*.01f,1.78f,0) || Deck.Blocked(p+V.UnitX*.01f,1.78f,0))continue; // 1 cm to spare: exactly at an edge, rounding decides.
                    seen.Add(next,at);open.Enqueue(next);
                }
            }
            return seen;
        }
        // Can somebody on the main deck walk to a place where they can take this tote? deck: from Walk.
        static bool Fetch(Tote tote,Dictionary<(int x,int z),(int x,int z)> deck)
        {
            var lies=Cell(tote.Point);
            for(int dx=-32;dx<=32;dx+=2)for(int dz=-32;dz<=32;dz+=2) // 1.6 m each way, the farthest they reach.
            {
                if(!deck.ContainsKey((lies.x+dx,lies.z+dz)))continue;
                var there=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V((lies.x+dx)*cell,0,(lies.z+dz)*cell)};
                there.Pos.Y=Deck.Floor(there.Pos);
                there.Yaw=MathF.Atan2(tote.Point.X-there.Pos.X,tote.Point.Z-there.Pos.Z)*57.29578f;
                if(tote.CanTake(there,0,default))return true;
            }
            return false;
        }
        static void HeronWalk()=>OnHeron(()=>
        {
            var deck=Walk(Deck.Landing,false);
            var hold=Walk(Deck.Hatch,true);
            Check(deck.Count*cell*cell>20 && hold.Count*cell*cell>10,"room to work on both decks");
            // The jobs the machines offer from every reachable cell, exactly as HeronWatch decides them.
            var second=new HashSet<Chore>{Chore.None,Chore.Gate,Chore.Release}; // All that R may do on a boat without gear on the winch. It once climbed the ladders too.
            var jobs=new HashSet<Chore>();var racks=new HashSet<int>();var stations=new HashSet<Fixture>();int seams=0;
            var plant=new HeronWatch{Fitted=true};var hand=plant.Crew[0];hand.Active=true;
            foreach(bool below in new[]{false,true})
                foreach(var (x,z) in (below?hold:deck).Keys)
                {
                    var p=new V(x*cell,below?HeronHull.Low:0,z*cell);p.Y=Deck.Floor(p);
                    hand.Pos=p+V.UnitZ*HeronHull.Mid;
                    Check(second.Contains(plant.Context(0,true)),"R does "+plant.Context(0,true)+", which is E's job");
                    jobs.Add(plant.Context(0));racks.Add(plant.Bay(hand.Pos));
                    stations.Add(Deck.Nearby(p,Mode.Deck,0));seams|=Danger.Nearby(p);
                }
            // A loose crate at the foot of the forward ladder has E, so R climbs there. The crate lies as close as it can slide.
            plant.Loose[0]=new FreeBox{On=true,X=-.735f,Z=13.4f};int shut=0; // shut: spots where the crate has E and R climbs.
            foreach(var (x,z) in hold.Keys)
            {
                hand.Pos=new V(x*cell,HeronDeck.Floor,z*cell+HeronHull.Mid);
                if(plant.Context(0)!=Chore.Pickup || plant.Context(0,true)!=Chore.Escape)continue;
                shut++;Check(HeronUI.Prompt(plant,0).EndsWith("R  Go up"),"shut in by a crate: "+HeronUI.Prompt(plant,0));
            }
            Check(shut>0,"no spot with both the crate and the ladder");
            plant.Loose[0]=default;
            foreach(var job in new[]{Chore.Net,Chore.Sort,Chore.Cut,Chore.Pack,Chore.Lock,Chore.Ladder,Chore.Escape,Chore.Power,Chore.Gate})
                Check(jobs.Contains(job),"no way to "+job);
            Check(!jobs.Contains(Chore.Helm) && !jobs.Contains(Chore.Chart),"the main game owns the helm and the chart");
            for(int b=0;b<12;b++)Check(racks.Contains(b),"no way to rack "+HeronDeck.Name(b));
            foreach(var station in new[]{Fixture.Helm,Fixture.Chart,Fixture.Lamp,Fixture.Ring,Fixture.Hatch})
                Check(stations.Contains(station),"no way to the "+station);
            Check(!stations.Contains(Fixture.Ballast) && !stations.Contains(Fixture.Ice),"Tin Minnow fittings stay on Tin Minnow");
            Check(seams==3,"both seams can be reached");
            for(int i=0;i<6;i++)Check(!Deck.Blocked(Deck.Spawn(i),1.78f,0) && Deck.Floor(Deck.Spawn(i))==Deck.Spawn(i).Y,"spawn "+i);
            Check(Callouts.Point(Anchor.Chart,Hull(V.Zero),default).Z>14-HeronHull.Mid,"chart callout");
            // Up the steps to the wheelhouse on foot, with host and guest agreeing at every tick.
            var a=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(1.38f,0,1)};
            for(int t=0;t<120;t++)Motor.Step(ref a,new Command{Z=1},Hull(V.Zero),Hull(V.Zero),sea,0);
            Check(a.Mode==Mode.Deck && a.Pos.Y>1.07f && a.Pos.Z>3.5f,"walks up into the wheelhouse");
            // The crew never reaches or grabs anyone through the deck.
            var above=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(0,0,-1),Yaw=0};
            var under=new Sailor{Id=2,Mode=Mode.Down,Pos=new V(0,HeronHull.Low,-.3f)};
            Check(CrewRules.Score(above,under,Hull(V.Zero),0,true,false)==float.MaxValue,"deck between them");
        });

        static void HeronOverboard()=>OnHeron(()=>
        {
            var still=Hull(V.Zero);
            // Over the starboard side with a running jump, round to the stern and up the ladder.
            var s=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(2.8f,0,-2)};
            Motor.Step(ref s,new Command{X=1,Keys=Buttons.Jump|Buttons.Sprint},still,still,sea,0);
            for(int t=0;t<200 && s.Mode!=Mode.Swim;t++)Motor.Step(ref s,new Command{X=1},still,still,sea,0);
            Check(s.Mode==Mode.Swim && still.Local(s.Pos).X>3.6f,"jumps over the bulwark");
            // A sprinting jump along the rail toward the wheelhouse. x, z: where it starts, deck metres. yaw: its way, degrees. Whoever is still aboard walks back to the stern.
            int jumps=0;
            var deck=Walk(Deck.Landing,false);
            var ends=new HashSet<(int x,int z)>();               // Cells they came to rest in and walked back from.
            for(float x=-2.9f;x<3;x+=.1f)for(float z=-2;z<1.5f;z+=.1f)for(int yaw=-30;yaw<=30;yaw+=10)
            {
                var j=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(x,0,z)};
                if(Deck.Blocked(j.Pos,1.78f,0))continue;
                jumps++;
                Motor.Step(ref j,new Command{Yaw=yaw,Z=1,Keys=Buttons.Jump|Buttons.Sprint},still,still,sea,0);
                for(int t=0;t<90;t++)Motor.Step(ref j,new Command{Yaw=yaw,Z=1,Keys=Buttons.Sprint},still,still,sea,0);
                if(j.Mode==Mode.Swim)continue;
                Check(j.Mode==Mode.Deck && !Deck.Blocked(j.Pos,1.78f,0),"trapped after a jump from "+x+", "+z+" yaw "+yaw+" at "+j.Pos);
                if(!ends.Add(Cell(j.Pos)))continue;
                var end=j.Pos;
                for(int t=0;t<1000 && V.Distance(j.Pos,Deck.Landing)>.3f;t++)
                {
                    var next=Cell(j.Pos);
                    // The nearest cell on the way, up to two cells off: they can stand between cells. Then two cells further along it.
                    for(int n=0;n<25 && !deck.ContainsKey(next);n++)next=(Cell(j.Pos).x+n%5-2,Cell(j.Pos).z+n/5-2);
                    for(int n=0;n<2 && deck.ContainsKey(next);n++)next=deck[next];
                    float dx=next.x*cell-j.Pos.X,dz=next.z*cell-j.Pos.Z;
                    Motor.Step(ref j,new Command{Yaw=MathF.Atan2(dx,dz)*57.29578f,Z=1},still,still,sea,0);
                }
                Check(V.Distance(j.Pos,Deck.Landing)<=.3f,"no way back aft from "+end+", stuck at "+j.Pos);
            }
            Check(jumps>1000 && ends.Count>50,"no room to jump");
            // The same in port, straight ahead: they come down on the deck or on a fitting, not on a ledge in the air before the wheelhouse or under its floor.
            var port=Docked();
            for(float x=-2.9f;x<3;x+=.1f)for(float z=-2;z<1.5f;z+=.1f)
            {
                if(Deck.Blocked(new V(x,0,z),1.78f,0))continue;
                var j=new Sailor{Id=1};Quayside.Place(ref j,port.World(new V(x,0,z)));
                for(int t=0;t<90;t++)Quayside.Step(ref j,new Command{Z=1,Keys=t==0?Buttons.Jump|Buttons.Sprint:Buttons.Sprint},port,sea,false);
                var feet=port.Local(j.Pos);
                Check(j.Mode!=Mode.Ashore || MathF.Abs(feet.Y-Deck.Floor(feet))<.01f || Array.Exists(HeronHull.Blocks,b=>b.Contains(feet-V.UnitY*.1f,Deck.Radius,.05f)),"in the air in port at "+feet+" from "+x+", "+z);
            }
            // Coming down on the outer edge of the steps over the stern, they can walk on toward the middle of the step.
            foreach(var tread in Quayside.Stile)foreach(int side in new[]{-1,1})
            {
                var top=new V(Quayside.StileX+side*(Quayside.StileHalf-.02f),tread.top+.3f,(tread.aft+tread.fore)/2);
                var j=new Sailor{Id=1};Quayside.Place(ref j,port.World(top));
                for(int t=0;t<60;t++)Quayside.Step(ref j,default,port,sea,false);
                for(int t=0;t<8;t++)Quayside.Step(ref j,new Command{Z=1,Yaw=-90*side},port,sea,false);
                Check(MathF.Abs(port.Local(j.Pos).X-Quayside.StileX)<Quayside.StileHalf-.3f,"stuck on the edge of the steps at "+port.Local(j.Pos));
            }
            // A tote let go on the after deck, thrown or dropped: once it lies still aboard, somebody can walk to a place where it can be taken.
            int thrown=0;
            for(float x=-2.8f;x<3;x+=.35f)for(float z=-5;z<1.5f;z+=.5f)for(int yaw=0;yaw<360;yaw+=15)for(int pitch=-45;pitch<=45;pitch+=15)
            {
                var j=new Sailor{Id=1,Mode=Mode.Deck,Pos=new V(x,0,z),Yaw=yaw,Pitch=pitch};
                if(Deck.Blocked(j.Pos,1.78f,0))continue;
                var tote=new Tote{Mode=ToteMode.Held,Owner=1,Revision=1,Point=Tote.Hand(j,0)};
                Check(tote.Request(pitch==45?ToteAction.Drop:ToteAction.Throw,1,j,still,0,default),"tote let go");
                for(int t=0;t<1000 && (tote.Mode==ToteMode.Flight || tote.Mode==ToteMode.Deck && tote.Velocity!=V.Zero);t++)tote.Step(still,still,sea,0);
                if(tote.Mode==ToteMode.Floating)continue;
                thrown++;
                Check(Fetch(tote,deck),"nobody can fetch the tote at "+tote.Point+" "+tote.Mode+", let go at "+j.Pos+" yaw "+yaw+" pitch "+pitch);
            }
            Check(thrown>1000,"no totes on deck");
            s.Pos=still.World(Deck.Ladder+new V(0,-1.2f,-2));
            for(int t=0;t<100;t++)Motor.Step(ref s,new Command{Z=1},still,still,sea,0); // Straight at the ladder.
            var w=new Watch();int i=w.Join(1);w.Crew[i]=s;
            Check(Deck.Nearby(still.Local(s.Pos),s.Mode,0)==Fixture.Ladder,"swimmer finds the ladder "+still.Local(s.Pos));
            w.Act(i,ActionKey.Use,still);
            var idle=new Command[6];
            for(int t=0;t<Motor.ClimbTicks+2;t++)w.Tick(idle,still,still,sea);
            Check(w.Crew[i].Mode==Mode.Deck && V.Distance(w.Crew[i].Pos,Deck.Landing)<.01f,"climbs aboard");
            Check(V.Distance(SeaMotion.ClimbFeet(1),Deck.Landing)<.01f &&
                MathF.Abs(SeaMotion.ClimbFeet(0).Y-(Deck.Ladder.Y-1))<.01f,"drawn climb meets the rules");
            // Throw a person from everywhere in every direction. Nobody may hang in the air or sink into the hull.
            var dice=new Random(4);
            float Roll(float lo,float hi)=>lo+(hi-lo)*(float)dice.NextDouble();
            for(int n=0;n<6000;n++)
            {
                bool below=n%3==0; // One in three starts in the hold.
                var p=new V(Roll(-3,3),below?HeronHull.Low:0,Roll(-8.6f,5.6f));p.Y=Deck.Floor(p);
                below=p.Y<-1; // Aft of the engine room there is only the main deck.
                if(Deck.Blocked(p,1.78f,0))continue;
                var start=p;
                float speed=Roll(0,7),way=Roll(0,6.28f);
                var body=new Sailor{Id=1,Mode=Mode.Air,Thrown=1,Pos=still.World(p+V.UnitY*.48f),
                    Velocity=new V(speed*MathF.Cos(way),Roll(-1,6.3f),speed*MathF.Sin(way))};
                for(int t=0;t<400 && body.Mode==Mode.Air;t++)Motor.Step(ref body,default,still,still,sea,0);
                Check(body.Mode==Mode.Down || body.Mode==Mode.Swim,"thrown from "+start+" stays "+body.Mode+" at "+still.Local(body.Pos));
                if(body.Mode==Mode.Swim){Check(!below,"nobody swims in the hold");continue;}
                Check(!Deck.Blocked(body.Pos,1.78f,0) && Deck.Supported(body.Pos) && body.Pos.Y==Deck.Floor(body.Pos),
                    "lands standing room "+start+" "+body.Pos);
                Check(below==(body.Pos.Y<-1),"nobody passes through the deck");
            }
            // The cargo tote rests on whatever floor is under it.
            for(int n=0;n<2000;n++)
            {
                var p=new V(Roll(-2.6f,2.6f),1.2f,Roll(-8,4));
                if(Deck.Blocked(p-V.UnitY*Tote.HalfHeight,.37f,0) || HeronHull.Beside(p))continue;
                var tote=new Tote{Mode=ToteMode.Flight,Revision=1,Point=still.World(p),Velocity=new V(Roll(-5,5),Roll(0,4),Roll(-5,5))};
                for(int t=0;t<1500 && tote.Mode==ToteMode.Flight;t++)tote.Step(still,still,sea,0);
                Check(tote.Mode!=ToteMode.Flight,"tote keeps bouncing from "+p+" at "+still.Local(tote.Point));
            }
            // Thrown up from the hold it stays aboard, and does not slip out between the hold's ceiling and the deck.
            // Heeled over, the gap between those two lies below the sea on one side.
            var heeled=new Frame(still.Origin,Quaternion.CreateFromAxisAngle(V.UnitZ,20*MathF.PI/180),V.Zero,V.Zero,still.Origin);
            foreach(var hull in new[]{still,heeled})for(int n=0;n<1200;n++)
            {
                var p=new V(Roll(-2.6f,2.6f),HeronHull.Low,Roll(-6.9f,5.6f));
                if(Deck.Blocked(p,1.78f,0))continue;
                var tote=new Tote{Mode=ToteMode.Flight,Revision=1,Point=hull.World(p+V.UnitY*1.05f),Velocity=hull.Direction(new V(Roll(-5,5),Roll(2,6),Roll(-5,5)))};
                for(int t=0;t<1500 && tote.Mode==ToteMode.Flight;t++)tote.Step(hull,hull,sea,0);
                Check(tote.Mode==ToteMode.Deck,"tote from the hold "+p+" ends "+tote.Mode+" at "+hull.Local(tote.Point));
            }
        });

        // On a boat under way that rolls: whatever somebody lets go beside a wall comes down. They drop the tote, throw it, jump with it in hand, or throw a crewmate.
        static void ToteUnderWay()
        {
            static void NoRescue(string line)=>throw new Exception("came down only by the rescue: "+line);
            try
            {
                var dice=new Random(7);
                float Roll(float lo,float hi)=>lo+(hi-lo)*(float)dice.NextDouble();
                foreach(var boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
                {
                    Deck.Use(boat);
                    float height=Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float),pace=Roll(4,5); // Of the deck above the sea, metres, and how fast she goes, m/s.
                    // She goes ahead and rolls 9 degrees to each side in 5 seconds. tick: 50 a second.
                    Frame At(int tick)
                    {
                        float t=tick*Motor.Dt;var origin=new V(0,height,pace*t);
                        return new Frame(origin,Quaternion.CreateFromAxisAngle(V.UnitZ,.15f*MathF.Sin(1.25f*t)),new V(0,0,pace),new V(0,0,.1875f*MathF.Cos(1.25f*t)),origin);
                    }
                    var idle=new Command[6];
                    var deck=boat==Boat.BlueHeron?Walk(Deck.Landing,false):null;
                    int let=0,jumped=0;                          // How many let go, and how many of those by a jump.
                    for(int n=0;n<6000 && let<400;n++)
                    {
                        // Half of them on the Heron stand just aft of the closed strip beside her wheelhouse.
                        bool wall=boat==Boat.BlueHeron && n%2==0;
                        var p=wall?new V(Roll(2.3f,2.95f),0,Roll(1.2f,1.5f)):new V(Roll(-5,5),0,Roll(-17,17));
                        float yaw=wall?Roll(-40,40):Roll(0,360);
                        p.Y=Deck.Floor(p);
                        if(!Deck.Supported(p) || Deck.Blocked(p,1.78f,0))continue;
                        int way=let++%4,tick=n*3%9000;           // way: 0 drop, 1 throw, 2 jump, 3 a crewmate.
                        var w=new Watch{Log=NoRescue};w.Join(1);w.Join(2);
                        ref var s=ref w.Crew[0];
                        s.Pos=p;s.Yaw=yaw;s.Pitch=Roll(-40,40);
                        var inputs=new Command[6];
                        inputs[0]=new Command{Yaw=yaw,Pitch=s.Pitch,Keys=way==2?Buttons.Jump:0};
                        if(way==3)
                        {
                            // The other one is already up in their hands.
                            ref var mate=ref w.Crew[1];
                            mate.Board(CrewRules.CarryPoint(s,0)+V.UnitY*(CrewRules.LiftTicks*.024f));mate.Mode=Mode.Held;mate.Partner=1; // As high as FollowGrips lifts them.
                            s.Partner=2;s.Lift=CrewRules.LiftTicks;s.Gesture=1;
                            Check(w.Interact(1,CrewAction.Throw,2,s.Revision,mate.Revision,1,At(tick)),"crewmate thrown");
                        }
                        else
                        {
                            w.Box.Mode=ToteMode.Held;w.Box.Owner=1;w.Box.Point=Tote.Hand(s,0);
                            if(way<2)Check(w.HandleTote(1,way==0?ToteAction.Drop:ToteAction.Throw,w.Box.Revision,At(tick)),"tote let go");
                        }
                        bool Up()=>way==3?w.Crew[1].Mode==Mode.Air:w.Box.Mode==ToteMode.Flight;
                        w.Tick(inputs,At(tick),At(++tick),sea); // Under a low roof there is no jump, and they keep the tote.
                        for(int t=0;t<(way==3?200:500) && Up();t++)w.Tick(idle,At(tick),At(++tick),sea); // A tote up to 10 seconds, and a crewmate 4: Watch.Unstick helps them after 5.
                        if(deck!=null && w.Box.Mode==ToteMode.Deck)Check(Fetch(w.Box,deck),$"nobody can fetch the tote at {w.Box.Point}, way {way} from {p} yaw {yaw}");
                        if(way==2 && w.Box.Mode!=ToteMode.Held)jumped++;
                        Check(!Up(),$"{boat}: still in the air, way {way} from {p} yaw {yaw}, at {At(tick).Local(way==3?w.Crew[1].Pos:w.Box.Point)}");
                    }
                    Check(let>300 && jumped>50,"no room to let go");
                }
                // In the Northbound's stairway, too low to lift somebody in, a crewmate who is thrown comes down as well.
                foreach(var (feet,yaw) in new[]{(new V(-1.7858503f,0,-10.327735f),18f),(new V(-1.7858503f,0,-10.327735f),0f)})
                {
                    var w=new Watch{Log=NoRescue};w.Join(1);w.Join(2);
                    ref var s=ref w.Crew[0];ref var mate=ref w.Crew[1];
                    s.Pos=new V(feet.X,Deck.Floor(feet),feet.Z);s.Yaw=yaw;
                    mate.Board(CrewRules.CarryPoint(s,0)+V.UnitY*(CrewRules.LiftTicks*.024f));mate.Mode=Mode.Held;mate.Partner=1;
                    s.Partner=2;s.Lift=CrewRules.LiftTicks;s.Gesture=1;
                    var still=new Frame(new V(0,NorthboundHull.Float,0),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
                    Check(Deck.Blocked(mate.Pos,1.78f,0) && w.Interact(1,CrewAction.Throw,2,s.Revision,mate.Revision,1,still),"no low ceiling");
                    Check(!Deck.Blocked(still.Local(mate.Pos),1.78f,0),"thrown from inside the ceiling");
                    for(int t=0;t<200 && mate.Mode==Mode.Air;t++)w.Tick(new Command[6],still,still,sea);
                    Check(mate.Mode!=Mode.Air,"a crewmate hangs in the stairway at "+still.Local(mate.Pos));
                }
                static Frame Ahead(int tick)=>Hull(new V(0,0,4.6875f*Motor.Dt*tick),4.6875f); // 9 knots: 9.4 cm a tick.
                // The carrier of the garden gnome is knocked down there by the sliding tote. It falls to the deck, and doesn't hang until it goes home by itself.
                {
                    Deck.Use(Boat.BlueHeron);
                    var w=new Watch();w.Join(1);w.StartJunk((byte)(1<<(int)JunkPrize.Gnome),5);w.Risk.Enabled=1;
                    w.Crew[0].Pos=new V(2.8f,0,1.453125f);w.Crew[0].Yaw=0;w.Crew[0].Protected=0;
                    w.Gnome.Out=1;w.Gnome.Body=new Tote{Mode=ToteMode.Held,Owner=1,Point=Tote.Hand(w.Crew[0],0)};w.Crew[0].Hands=HandPose.Gnome;
                    w.Box.Mode=ToteMode.Deck;w.Box.Point=w.Crew[0].Pos+new V(0,Tote.HalfHeight,-.45f);w.Box.Velocity=new V(0,0,3);
                    int tick=0;
                    void Step(){w.Tick(new Command[6],Ahead(tick),Ahead(tick+1),sea);w.StepJunk(Ahead(tick),Ahead(++tick),sea);}
                    Step();
                    Check(w.Crew[0].Mode==Mode.Down && w.Gnome.Body.Mode==ToteMode.Flight,"knocked down, and lets go of the gnome");
                    for(int t=0;t<250 && w.Gnome.Body.Mode==ToteMode.Flight;t++)Step(); // Up to 5 seconds. It goes home after 20.
                    Check(w.Gnome.Out!=0 && w.Gnome.Body.Mode==ToteMode.Deck,"the gnome is "+w.Gnome.Body.Mode+" at "+Ahead(tick).Local(w.Gnome.Body.World(Ahead(tick))));
                }
                // Between two ticks, with the tote right at the closed strip and the boat going straight ahead: its carrier starts over, as in the crewmate exercise,
                // or somebody else uses something and the carrier leaves the game.
                Deck.Use(Boat.BlueHeron);
                foreach(bool leaves in new[]{false,true})
                {
                    var w=new Watch();w.Join(1);w.Join(2);
                    ref var s=ref w.Crew[0];
                    s.Pos=new V(2.8f,0,1.453125f);s.Yaw=0;
                    w.Box.Mode=ToteMode.Held;w.Box.Owner=1;w.Box.Point=Tote.Hand(s,0);
                    int tick=0;
                    w.Tick(new Command[6],Ahead(tick),Ahead(++tick),sea);
                    if(leaves){w.Act(1,ActionKey.Use,Ahead(tick));w.ReleaseSeat(1);}
                    else w.Act(0,ActionKey.Respawn,Ahead(tick));
                    Check(w.Box.Mode==ToteMode.Flight,"the tote is let go");
                    for(int t=0;t<500 && w.Box.Mode==ToteMode.Flight;t++)w.Tick(new Command[6],Ahead(tick),Ahead(++tick),sea);
                    Check(w.Box.Mode==ToteMode.Deck && Fetch(w.Box,Walk(Deck.Landing,false)),(leaves?"carrier left":"carrier started over")+": the tote is "+w.Box.Mode+" at "+Ahead(tick).Local(w.Box.World(Ahead(tick))));
                }
            }
            finally{Deck.Use(Boat.TinMinnow);}
        }

        // A Heron with a crew, parked so that her net ring lies over a school.
        sealed class HeronTrip
        {
            public readonly Watch W;
            public Frame Hull;
            public readonly Command[] Inputs=new Command[6];
            readonly int[] clicks=new int[7];
            public HeronShip Ship=>W.Ship;
            public HeronTrip(int crew,int seed=83)
            {
                W=new Watch();W.Reset();
                for(ulong id=1;id<=(ulong)crew;id++)W.Join(id);
                W.EnableGrounds(seed);
                Park(1);
            }
            public void Park(int school,float speed=0,float roll=0) // Puts the ring's middle on that school.
            {
                var at=W.Grounds.Groups[school].Center-Fishery.Flat(HeronShip.RingCentre);
                Hull=Scenarios.Hull(at,speed,roll);
            }
            public Action Each;                       // Runs after every tick when set.
            readonly PathBoat under;                  // Sails her when set. Null keeps her where the test puts her.
            public HeronTrip(PathBoat boat){under=boat;W=boat.W;Hull=boat.Hull;W.Reset();W.EnableGrounds(83);}
            public void Run(int ticks)
            {
                while(ticks-->0)
                {
                    if(under!=null){under.Keys=Inputs[0];under.Step();Hull=under.Hull;}else W.Tick(Inputs,Hull,Hull,sea);
                    Each?.Invoke();
                }
            }
            public void Stand(ulong id,float x,float z,bool below=false) // x, z: model metres, like HeronDeck.
            {
                var p=new V(x,below?HeronHull.Low:0,z-HeronHull.Mid);p.Y=Deck.Floor(p);
                Check(!Deck.Blocked(p,1.78f,0),"stand at "+x+" "+z);
                W.Crew[W.Find(id)].Board(p);
            }
            public bool Do(ulong id,Chore job,bool alt=false)=>W.ShipRequest(id,++clicks[id],job,alt,Hull);
            public void Must(ulong id,Chore job,bool alt=false)=>Check(Do(id,job,alt),"player "+id+" cannot "+job+", offered "+Ship.Plant.Context(W.Find(id),alt));
            public int Haul(int school=1) // Player 1 shoots and hauls round that school, and throws the fish down the hatch. Returns boxes of raw fish on the sorting table.
            {
                int before=Ship.Plant.Raw;
                Stand(1,.3f,1.45f);Park(school);
                Must(1,Chore.Net);Run(210);Park(school);
                Must(1,Chore.Net);Run((int)(HeronWatch.RingHaul*50)+20);
                if(Ship.Trawl.Loose.Exists(f=>f.Kind!=Rubble.Kind))Toss(this);
                return Ship.Plant.Raw-before;
            }
            public void Prepare(ulong id) // One box from the sorting table into this player's arms.
            {
                for(int bench=0;bench<3;bench++)Bench(id,bench);
                Must(id,Chore.Pack);
            }
            // Plays one box through the game of a bench, as in HeronDeck.Bench. The box ends at the next one, or iced. Returns the ticks it took.
            public int Bench(ulong id,int bench)
            {
                int i=W.Find(id),ticks=0,left=Waiting();var hand=new BenchHand();
                int Waiting()=>bench==0?Ship.Plant.Raw:bench==1?Ship.Plant.Sorted:0; // Boxes that wait there. For the ice nothing moves on.
                Stand(id,-1.3f,5.17f+1.5f*bench);Run(1);
                for(;bench<2?Waiting()==left:Ship.Trawl.Icing.Busy;ticks++)
                {
                    Check(ticks<3000,"the game at bench "+bench+" never ends");
                    Inputs[i]=default;hand.Step(ref Inputs[i],Ship.Trawl,bench,i,W.Crew[i].Pos+V.UnitZ*HeronHull.Mid);Run(1);
                }
                Inputs[i]=default;Run(1);
                return ticks;
            }
            public void Lower(ulong id) // From this player's arms to the bottom of the chute.
            {
                Stand(id,.6f,8.67f);Must(id,Chore.Load);Run(100);
            }
            public void Latch(ulong id) // Shuts every rack that stands open.
            {
                for(int b=0;b<12;b++)if(!Ship.Plant.Shut[b]){Stand(id,HeronDeck.Side(b)*.6f,HeronDeck.BayZ[b],true);Must(id,Chore.Release,true);}
            }
            public void Shelve(ulong id,int bay)
            {
                Stand(id,.4f,8.67f,true);Must(id,Chore.Take);Run(60);
                float x=HeronDeck.Side(bay)*.6f,z=HeronDeck.BayZ[bay];
                Stand(id,x,z,true);
                if(Ship.Plant.Shut[bay]){Must(id,Chore.Gate,true);Run(40);}
                Must(id,Chore.Stow);
            }
        }

        static void HeronFishing()=>OnHeron(()=>
        {
            var t=new HeronTrip(2);var ship=t.Ship;var grounds=t.W.Grounds;
            // A ring that floats 8 m beside a school for half a minute, with the engine running, ends up round it.
            t.Stand(1,.3f,1.45f);t.Hull=Hull(grounds.Groups[1].Center+V.UnitX*8-Fishery.Flat(HeronShip.RingCentre));
            t.W.Throttle=.6f;t.Must(1,Chore.Net);t.Run(1710);
            Check(ship.InRing==grounds.Groups[1].Stock,"the netting draws the school in, fish "+ship.InRing);
            t=new HeronTrip(2);ship=t.Ship;grounds=t.W.Grounds;
            Check(t.W.Fitted==RailKit.Drum && Enumerable.Range(0,6).All(n=>Rigging.Masked(t.W.Fitted,n)),"no rods aboard");
            Check(!t.W.FitLine(true) && !t.W.Shift(1,t.Hull),"no Tin Minnow gear aboard");
            int alive=grounds.Groups[1].Stock,drawn=0; // drawn: most fish that a guest's screen has in the net.
            t.Each=()=>
            {
                if(t.W.Ship.Plant.Tick%10!=0)return;
                var guest=Seen(t);drawn=Math.Max(drawn,guest.Plant.Trawl.Within.Count);
                if(guest.Plant.NetPhase!=3)return;
                for(int n=0;n<25;n++)guest.Predict(); // Half a second without a packet, the longest that a guest runs on.
                Check(guest.Plant.Raw==0 && guest.Plant.NetPhase==3,"a guest makes up boxes on the table before the catch is known: "+guest.Plant.Raw);
            };
            Check(alive>12 && t.Haul()==(alive+3)/4,"the whole school in boxes, got "+ship.Plant.Raw);
            Check(grounds.Captured==alive && grounds.Groups[1].Stock==0 && Raw(ship)==alive,"real fish leave the school, and each one is in a box once");
            Check(drawn==12 && ship.Trawl.Within.Count==0,"the closing ring shows its catch until it is aboard, fish "+drawn);
            t.Each=null;
            // Player 1 packs and feeds the chute. Player 2 stows below.
            for(int n=0;n<3;n++)
            {
                t.Prepare(1);
                Check(t.W.Crew[0].Hands==HandPose.Crate && !CrewRules.Available(t.W.Crew[0],0,0),"both arms full");
                t.W.Crew[0].Board(Deck.Pilot);t.W.Act(0,ActionKey.Use,t.Hull);
                Check(t.W.Pilot==0,"no steering with a crate");
                t.Lower(1);Check(t.W.Crew[0].Hands==HandPose.Idle,"hands free again");
                t.Shelve(2,1);
            }
            Check(ship.Plant.Count[1]==3 && !ship.Stow(null),"an open rack does not count");
            // The company's hold is the strict part: it rejects a repeated fish, a gap or a wrong ice time.
            var hold=new CommercialHold(1,CommercialHold.Racks);int boxes=0;
            bool Commit(CargoItem[] box)
            {
                Check(box.Length==4 && box.All(f=>f.Grams==NetHaul.Weigh(f.Kind,f.Size) && f.Ice>=f.Air),"a real box of four");
                Check(hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,box),"the company takes box "+boxes);
                boxes++;return true;
            }
            t.Stand(2,-.6f,HeronDeck.BayZ[1],true);t.Must(2,Chore.Release,true);
            Check(!ship.Stow(Commit),"the gate must close first");
            t.Run(60);
            Check(ship.Stow(Commit) && boxes==3 && !ship.Stow(Commit) && hold.Used==3 && hold.Aboard==12,"latched boxes are booked once");
            t.Must(2,Chore.Gate,true);t.Run(60);
            Check(ship.Plant.Context(1)!=Chore.Remove && !t.Do(2,Chore.Remove),"booked boxes stay in the rack");
            t.Must(2,Chore.Release,true);t.Run(60);
            Check(hold.Batches(t.W.Fishing.Hold.Clock).Sum(b=>b.Cents)==hold.Items.Sum(f=>FishMark.Worth(1600,f.Size,3)),"fresh price");
        });
        // The ring net brings the whole school and drops it on deck, haul after haul, until the deck has no more places. Only full racks stop her.
        static void HeronDump()=>OnHeron(()=>
        {
            var t=new HeronTrip(2);var ship=t.Ship;var trawl=ship.Trawl;var grounds=t.W.Grounds;t.Stand(2,2.6f,5);
            int most=0; // Longest packet, bytes.
            // One haul round the best school left that feeds near the top. Nobody clears the deck. Returns what the ring held.
            int Set()
            {
                int best=Enumerable.Range(1,grounds.Groups.Length-1).Where(g=>trawl.Takes(grounds.Groups[g].Species) && grounds.Groups[g].Feeders>0).OrderByDescending(g=>grounds.Groups[g].Stock).First();
                t.Stand(1,.3f,1.45f);t.Park(best);t.Run(20);t.Must(1,Chore.Net);t.Run(210);t.Park(best);t.Run(20);
                int held=ship.InRing,stock=grounds.Groups[best].Stock;
                Check(held==Math.Min(stock,HeronTrawl.Heap-trawl.Loose.Count),$"{held} of {stock} fish in the ring, {trawl.Loose.Count} on deck, school {best}");
                Check(ShipGuide.Net(Seen(t))==(held>0?$"Set   {Prices.Say(ship.Ringed)} fish in the ring":"Set   Clear the deck first"),"the screen counts them: "+ShipGuide.Net(Seen(t)));
                t.Must(1,Chore.Net);t.Run(5);Check(trawl.Bag==held && ship.Plant.Haul==0,"in the net, "+trawl.Bag);
                for(int n=0;n<600 && ship.Plant.NetPhase==3;n++)t.Run(1);
                return held;
            }
            int first=Set();
            Check(trawl.Open && !trawl.Landed && !HeronHull.Bagged && trawl.Bag==first && ship.Plant.Raw==0 && ship.Aboard==(first+3)/4,"aboard, and it opens by itself");
            Check(!t.Do(1,Chore.Net) && !t.Do(1,Chore.FitTrawl,true),"no haul and no change of gear while it empties");
            var seen=Seen(t);Check(seen.Plant.Trawl.Open && seen.Plant.Trawl.Bag==trawl.Bag && ShipGuide.Net(seen)=="The fish drop on deck","a guest sees it: "+ShipGuide.Net(seen));
            t.Run(100); // A few slide straight into the hatch.
            Check(!trawl.Open && trawl.Bag==0 && trawl.Loose.Count>first-10 && trawl.Loose.Count+Hopper(trawl)+Raw(ship)==first,$"{trawl.Loose.Count} of {first} fish on deck, {ship.Plant.Raw} boxes");
            for(int haul=1;haul<4;haul++){Set();for(int n=0;n<100;n++){t.Run(1);most=Math.Max(most,ShipPacket.Write(ship,1).Length);}}
            Check(trawl.Loose.Count>HeronTrawl.Heap-12 && trawl.Loose.Count<=HeronTrawl.Heap,"a full deck: "+trawl.Loose.Count);
            Check(most<=ShipPacket.Datagram && Seen(t).Plant.Trawl.Loose.Count==trawl.Loose.Count,$"a guest sees all of them, packet of {most} bytes");
            // Every one of them goes into a box once.
            int aboard=grounds.Captured;Toss(t);Check(Raw(ship)==aboard && ship.Plant.Raw>HeronTrawl.Heap/4-3,$"{Raw(ship)} of {aboard} fish in {ship.Plant.Raw} boxes");
            // Full racks are the only end. The boxes in them are made up here.
            for(int b=0;b<12;b++)ship.Plant.Count[b]=8;
            Check(ship.Full && !t.Do(1,Chore.Net),"no room for another haul");
            Console.WriteLine($"      {aboard} fish from four hauls, packet up to {most} bytes");
        });
        // The company's books take all 96 boxes of a full hold, for the host, the guests and the save.
        static void HeronFullHold()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),1);p.Join(Guid.NewGuid(),"A",1);
            // With the Northbound as well, which alone holds twenty.
            Check(p.TestGear(Installation.Heron,true) && p.TestGear(Installation.Northbound,true) && p.Depart(1,p.Book.Revision),"sails "+p.Error);
            var load=default(Fishery);
            CargoItem[] Box(int k)=>Enumerable.Range(0,4).Select(n=>new CargoItem(k+1,n,k/8+1,k%8*4+n,MarketFish.Herring,0,500,Custody.Box,k,0)).ToArray();
            for(int k=0;k<CommercialHold.Racks;k++)Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref load,Box(k)),"box "+(k+1));
            Check(!p.TransferCargo(p.Book.Generation,p.HoldRevision,ref load,Box(CommercialHold.Racks)) && p.HoldCount==384,"and no more than the racks hold");
            Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Freight.Length==CommercialHold.Racks,"guests see every box");
            ReturnToBuyer(p);Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),load),"sale");
            Check(p.Book.Last.Cargo.Length==CommercialHold.Racks && p.Book.Last.Gross==384*Prices.Of(MarketFish.Herring,Prices.Now)/100,"all sold, $"+p.Book.Last.Gross);
            Check(p.Pay(1,p.Book.Revision,new[]{0}),"paid "+p.Error);
            var back=PortCodec.Load(file);Check(back.Cash==p.Book.Cash && back.Last.Cargo.Length==CommercialHold.Racks,"the save opens again");
            foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);
        }

        static void HeronTrouble()=>OnHeron(()=>
        {
            var t=new HeronTrip(2);var ship=t.Ship;var plant=ship.Plant;
            Check(t.Haul()>=3,"fish to work with");int boxes=ship.Aboard;
            // A box dropped on deck goes back to the ice bench. In the hold it lies on the floor until somebody lifts it.
            t.Prepare(1);t.W.Crew[0].KnockDown();t.Run(1);
            Check(plant.Cut==1 && t.W.Crew[0].Hands==HandPose.Idle,"back on the bench");t.Run(200);
            t.Stand(1,-1.3f,8.17f);t.Must(1,Chore.Pack);t.Lower(1); // It is on ice already, so there is no second game.
            t.Stand(2,.4f,8.67f,true);t.Must(2,Chore.Take);
            t.W.Leave(2);t.Run(100);
            Check(plant.Loose.Count(b=>b.On)==1 && ship.Aboard==boxes,"a leaver's crate stays aboard");
            t.W.Join(2);
            var spot=plant.Loose.First(b=>b.On);
            t.Stand(2,Math.Clamp(spot.X,-.6f,.6f),spot.Z,true);
            Check(t.W.ShipRequest(2,1,Chore.Pickup,false,t.Hull),"picked up again");
            // Rolling hard with an open rack throws the box out. The same fish are in it afterwards.
            t.Stand(2,-.6f,HeronDeck.BayZ[1],true);
            Check(t.W.ShipRequest(2,2,Chore.Gate,true,t.Hull),"gate");t.Run(60);
            Check(t.W.ShipRequest(2,3,Chore.Stow,false,t.Hull),"stow");
            t.Stand(2,0,13,true);t.Park(1,0,-12);t.Run(80);
            Check(plant.Count[1]==0 && plant.Loose.Count(b=>b.On)==1,"spills at 12 degrees");
            t.Park(1);t.Run(200);
            spot=plant.Loose.First(b=>b.On);
            t.Stand(2,Math.Clamp(spot.X,-.6f,.6f),spot.Z,true);
            Check(t.W.ShipRequest(2,4,Chore.Pickup,false,t.Hull),"spilled box recovered");
            // Power: an overheated engine trips the breaker. It cannot be reset until the engine has cooled.
            t.W.Readings.Red=1;t.W.Throttle=1;
            for(int n=0;n<13000 && plant.Power;n++)t.Run(1);
            Check(!plant.Power && ship.Tripped,"redline trips the breaker");
            t.W.Throttle=0;t.Run(2500);
            t.Stand(1,1.3f,5.9f,true);t.Must(1,Chore.Power);t.Run(5);
            Check(plant.Power && !ship.Tripped,"reset at the board");
            // Net, pump and chute together overload the generator. Any two are fine.
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.W.Risk.Water.Pump=1;t.Run(120);
            Check(plant.Power,"net and pump");
            plant.Drop=1;plant.Waiting=1;t.Run(60);
            Check(!plant.Power && ship.Tripped,"all three trip it");
            // Hauling at speed opens the ring. The fish go back to the school.
            plant.Waiting=0;plant.Drop=0;plant.Power=true;t.W.Risk.Water.Pump=0;t.Run(300);
            var second=t.W.Grounds.Groups[2];int stock=second.Stock; // The first school is in boxes.
            t.Park(2);t.Run(20);t.Must(1,Chore.Net);
            Check(second.Available==0,"the school is held in the ring");
            t.Park(2,2.6f);t.Run(2);
            Check(ship.Escaped && second.Stock==stock && second.Available==stock,"swept open");
            // The trip state survives the wire, and a new trip starts with an empty deck.
            var copy=HeronWire.Read(HeronWire.Write(plant,0),out _);
            Check(copy.NetPhase==plant.NetPhase && copy.Cut==plant.Cut && copy.Strapped.SequenceEqual(plant.Strapped),"wire copy");
            var seen=new ShipPacket();byte[] data=ShipPacket.Write(ship,3);
            Check(data.Length<900 && seen.Read(data) && seen.Epoch==3 && seen.Escaped && seen.Aboard==ship.Aboard &&
                seen.Plant.Fitted && seen.SchoolRange==ship.SchoolRange,"crew packet");
            Check(!seen.Read(data) && !seen.Read(ShipPacket.Write(ship,2)) && !seen.Read(new byte[40]) && !seen.Read(data.Take(60).ToArray()),
                "late, old and broken packets are ignored");
            t.W.StartTrip(5);
            Check(t.W.Ship!=ship && t.W.Ship.Aboard==0 && t.W.HatchOpen,"fresh trip");
        });

        // The scripted crew works a whole catch with ordinary input. The second player only sees packets, as a guest does.
        // Once with the ring net, and once with a trawl bag that both first push into the hatch.
        static void HeronDrill()=>OnHeron(()=>
        {
            Work(new HeronTrip(2));
            var t=Trawling();
            for(int s=1;s<9 && t.Ship.Trawl.Bag<14;s++)TowPast(t,s,1.5f,85); // 85 m: past the first school only, because one rack takes eight boxes.
            t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(720);
            ClearDeck(t,2,true,out _);
            Work(t);
            // A fish right at the end of the arm: the host may hold it to be out of reach, so the deckhand has to go closer instead of asking for ever.
            var guest=new ShipPacket();guest.Read(ShipPacket.Write(t.Ship,1)); // What the deckhand's screen knows.
            var hand=t.W.Crew[1];hand.Board(new V(.85f,0,2.43f-HeronHull.Mid));
            guest.Plant.Trawl.Loose.Add(new DeckFish{At=new System.Numerics.Vector2(.85f,2.43f+.8995f)});
            var step=new HeronCrew(false).Step(1,hand,guest,1,out var job,out _);
            Check(guest.Plant.Trawl.Nearest(new V(.85f,0,2.43f))>=0 && step.Z==1 && job==Chore.None,"the deckhand walks up to a fish at the end of the arm");
        });
        // From the net, or a full sorting table, to a latched rack.
        // school: the one to ring. commit: puts the boxes in a company's books. Null only counts them.
        // least: fish the net must take from the school.
        static void Work(HeronTrip t,int school=1,Func<CargoItem[],bool> commit=null,int least=8)
        {
            var ship=t.Ship;
            var stower=new HeronCrew(true);var deckhand=new HeronCrew(false,8);
            var live=new ShipPacket();var guest=new ShipPacket(); // What the host's and the guest's screens know.
            int done=0; // Tick on which the rack was latched.
            for(int tick=1;tick<25000 && done==0;tick++)
            {
                live.Follow(ship,1);
                byte[] data=ShipPacket.Write(ship,1);
                if(tick%4==1)guest.Read(data);else guest.Predict();
                t.Inputs[0]=stower.Step(tick,t.W.Crew[0],live,0,out var a,out bool altA);
                t.Inputs[1]=deckhand.Step(tick,t.W.Crew[1],guest,1,out var b,out bool altB);
                if(a!=Chore.None)t.Do(1,a,altA);
                if(b!=Chore.None)t.Do(2,b,altB);
                if(tick%50==0 && deckhand.AtNet)t.Park(school); // The skipper keeps the ring over the school.
                t.Run(1);
                if(stower.Done)done=tick;
            }
            Check(done>0,$"stuck: net {ship.Plant.NetPhase} raw {ship.Plant.Raw} sorted {ship.Plant.Sorted} cut {ship.Plant.Cut} chute {ship.Plant.Waiting} rack {ship.Plant.Count[1]} "+
                $"at {t.W.Crew[0].Pos} and {t.W.Crew[1].Pos}");
            Check(ship.Stow(commit) && ship.Booked==ship.Aboard && ship.Booked>=2 && t.W.Grounds.Captured>=least,"the whole catch is stowed, boxes "+ship.Booked+" of "+ship.Aboard+", caught "+t.W.Grounds.Captured);
        }

        // Tows north through a school at speed, metres a second. Starts and ends well clear of it.
        // side: metres to the east of where the school was. NaN: the skipper follows the school on the sonar instead.
        static void TowPast(HeronTrip t,int school,float speed,float metres=110,Action each=null,float side=float.NaN)
        {
            var from=t.W.Grounds.Groups[school].Center-V.UnitZ*45;
            if(!float.IsNaN(side))from.X+=side;
            for(int n=0;n*speed*Motor.Dt<metres;n++)
            {
                if(float.IsNaN(side))from.X=t.W.Grounds.Groups[school].Center.X;
                t.Hull=Hull(from+V.UnitZ*(n*speed*Motor.Dt),speed);t.Run(1);each?.Invoke();
            }
        }
        // Everything a scripted crew does after the tow. Returns seconds from untying to the last fish. crew: 1 or 2. blades: with pushers.
        static float ClearDeck(HeronTrip t,int crew,bool blades,out int most)
        {
            var hands=new TrawlCrew[crew];
            for(int i=0;i<crew;i++)hands[i]=new TrawlCrew(i==0,blades);
            var live=new ShipPacket();var guest=new ShipPacket(); // The host's and the guest's screens.
            int total=t.Ship.Trawl.Bag,from=0;most=0;
            for(int tick=1;tick<15000;tick++)
            {
                live.Follow(t.Ship,1);
                byte[] data=ShipPacket.Write(t.Ship,1);
                most=Math.Max(most,data.Length);
                if(tick%4==1)Check(guest.Read(data) && guest.Plant.Trawl.Loose.Select(f=>f.Mark).SequenceEqual(t.Ship.Trawl.Loose.Select(f=>f.Mark)) &&
                    Enumerable.Range(0,3).All(b=>guest.Plant.Trawl.Benches[b].Kind==t.Ship.Trawl.Benches[b].Kind && guest.Plant.Trawl.Benches[b].Fish.SequenceEqual(t.Ship.Trawl.Benches[b].Fish)) && guest.Plant.Trawl.Within.Count==0,"guest reads the deck, every fish at its size");
                for(int i=0;i<crew;i++)
                {
                    t.Inputs[i]=hands[i].Step(tick,t.W.Crew[i],i==0?live:guest,i,out var job,out bool alt);
                    if(job!=Chore.None)t.Do((ulong)i+1,job,alt);
                }
                t.Run(1);
                if(from==0 && t.Ship.Trawl.Open)from=tick;
                if(Array.TrueForAll(hands,h=>h.Done))
                {
                    Array.Clear(t.Inputs,0,6);
                    return (tick-from)*Motor.Dt;
                }
            }
            throw new Exception($"{t.Ship.Trawl.Loose.Count} of {total} fish still on deck, crew {t.W.Crew[0].Pos} {t.W.Crew[1].Pos}, first fish "+
                (t.Ship.Trawl.Loose.Count>0?t.Ship.Trawl.Loose[0].At.ToString():"none"));
        }
        static HeronTrip Trawling(int crew=2) // Trawl fitted and in the water, nothing caught yet.
        {
            var t=new HeronTrip(crew);
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);
            t.Must(1,Chore.Net);t.Run(420);
            Check(t.Ship.Plant.NetPhase==2 && t.Ship.Trawl.Bag==0,"trawl is out");
            return t;
        }
        static void HeronTrawling()=>OnHeron(()=>
        {
            // The ring net stays the gear she sails with, and works as before after a change there and back.
            var t=new HeronTrip(2);
            Check(!t.Ship.Trawl.On,"ring net first");
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);
            t.Run(200);Check(!t.Do(1,Chore.FitTrawl,true) && t.Ship.Trawl.On,"a late second press does not swap it back");
            t.Must(1,Chore.FitShrimp,true);t.Must(1,Chore.FitDredge,true);t.Must(1,Chore.FitRing,true);
            Check(!t.Ship.Trawl.On && t.Haul()>=3,"ring net again");

            // Not every tow meets the school's middle. The ropes drive the fish into the path of a net that passes 10 m beside it, with the engine running.
            int off=0; // Fish of six such tows.
            for(int s=1;s<=6;s++){t=Trawling(1);TowPast(t,s,1.5f,each:()=>t.W.Throttle=.6f,side:10);off+=t.Ship.Trawl.Bag;}
            Check(off>=90,"six tows 10 m beside a school catch "+off);

            t=Trawling();var trawl=t.Ship.Trawl;var plant=t.Ship.Plant;var grounds=t.W.Grounds;
            Check(!t.Do(1,Chore.FitRing,true),"no change of gear with the net out");
            TowPast(t,1,.3f,20);
            Check(trawl.Shut && trawl.Bag==0,"too slow to open the mouth");
            int alive=grounds.Groups[1].Stock;
            TowPast(t,1,1.5f);
            Check(trawl.Bag>=8 && grounds.Captured==0 && grounds.Groups[1].Stock==alive,"fish in the net still belong to the sea, "+trawl.Bag);
            for(int s=2;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);
            int bag=trawl.Bag;
            Check(bag>24 && bag<=HeronTrawl.Heap,"a heavy bag: "+bag+" in boxes "+t.Ship.Aboard);
            Check(trawl.Within.Count==HeronTrawl.Shown && Seen(t).Plant.Trawl.Within.SequenceEqual(trawl.Within),"every screen draws fish in the towed net");
            // A damaged list of them is refused.
            {
                var good=ShipPacket.Write(t.Ship,2);Check(new ShipPacket().Read(good),"whole packet with fish in the net");
                var list=new byte[1+3*HeronTrawl.Shown]; // That part of the packet: the count, then the kind and the mark of each.
                list[0]=HeronTrawl.Shown;
                for(int i=0;i<HeronTrawl.Shown;i++){var f=trawl.Within[i];list[1+3*i]=(byte)f.Kind;BitConverter.GetBytes(f.Mark.Bits).CopyTo(list,2+3*i);}
                int from=good.AsSpan().IndexOf(list); // Where it starts.
                Check(from>0,"the list is in the packet");
                foreach(var (at,value) in new[]{(0,HeronTrawl.Shown+1),(0,255),(1,0),(1,4),(1,7),(4,13),(34,255)}) // Too many, no fish, cod, shrimp, and numbers without a fish.
                {
                    var bad=(byte[])good.Clone();bad[from+at]=(byte)value;
                    Check(!new ShipPacket().Read(bad),$"takes {value} at byte {at} of the list");
                }
                // One fish more, with all its bytes there.
                var longer=good.Take(from+list.Length).Concat(new byte[]{1,0,0}).Concat(good.Skip(from+list.Length)).ToArray();
                longer[from]++;BitConverter.GetBytes((ushort)(BitConverter.ToUInt16(good,13)+3)).CopyTo(longer,13);
                Check(!new ShipPacket().Read(longer),"takes 13 fish");
            }
            // The winch waits for whoever stands where the cod end comes down.
            t.Must(1,Chore.Net);t.Run(50);
            Check(ShipGuide.Net(Seen(t))==$"Hauling   13 s   {Prices.Say(trawl.Tally)} fish" && trawl.Within.Count==HeronTrawl.Shown,"the haul shows its fish: "+ShipGuide.Net(Seen(t)));
            t.Stand(2,1.4f,1.5f);t.Run(1000);
            Check(plant.NetPhase==3 && !trawl.Landed && ShipGuide.Net(Seen(t)).StartsWith("Stand clear"),"waits for the stern");
            int jumps=0; // Ticks in the air.
            t.Hull=Hull(t.Hull.Origin); // Lying still. The jumper lands where they left.
            for(int n=0;n<600;n++)
            {
                t.Inputs[1]=new Command{Seq=n+1,Keys=n%60==0?Buttons.Jump:0};t.Run(1);
                if(t.W.Crew[1].Mode==Mode.Air)jumps++;
            }
            t.Inputs[1]=default;
            Check(jumps>50 && plant.NetPhase==3 && !trawl.Landed,"does not come down on somebody who jumps, ticks in the air "+jumps);
            t.Stand(2,2.6f,5);t.Run(20);
            Check(trawl.Landed && trawl.Bag==bag && grounds.Captured==bag && plant.Raw==0,"cod end on deck");
            Check(Deck.Blocked(new V(1.4f,0,1.5f-HeronHull.Mid),1.78f,0) && !t.Do(1,Chore.Net),"solid, and in the way of the next haul");
            for(int i=0;i<6;i++)Check(!Deck.Blocked(Deck.Spawn(i),1.78f,0),"spawn "+i+" beside the cod end");
            float two=ClearDeck(t,2,true,out int most);
            Check(most<=ShipPacket.Datagram,"packet of "+most+" bytes");
            Check(!trawl.Landed && !HeronHull.Bagged && trawl.BoxCount()==0 && plant.Raw==t.Ship.Aboard,"all on the sorting table, boxes "+plant.Raw);
            Check(two>8 && two<150,"seconds for two with pushers: "+two);
            Check(Raw(t.Ship)==bag,"the same fish, once each");
            // From here it is the ordinary line and the company's own strict hold.
            var hold=new CommercialHold(1,CommercialHold.Racks);int boxes=plant.Raw;
            for(int n=0;n<boxes;n++){t.Prepare(1);t.Lower(1);t.Shelve(2,1+n/8*2);}
            t.Latch(2);
            t.Run(60);
            Check(t.Ship.Stow(box=>hold.Transfer(1,hold.Revision,t.W.Fishing.Hold.Clock,0,box)) && hold.Aboard==bag && hold.Used==boxes,"the whole bag is sold as usual, "+hold.Aboard);
        });
        static ShipPacket Seen(HeronTrip t){var p=new ShipPacket();Check(p.Read(ShipPacket.Write(t.Ship,1)),"packet");return p;} // As a guest sees it.

        // What the screens draw of both nets from the drum to the deck: nothing jumps, nothing goes through the boat, and the fish fall into a heap.
        static void HeronNetLook()=>OnHeron(()=>
        {
            const float sea=-1.25f;               // The level sea here, model metres.
            foreach(bool trawling in new[]{true,false})
            {
                var t=trawling?Trawling():new HeronTrip(1);var nets=new HeronNets();var pour=new FishPour();var trawl=t.Ship.Trawl;var plant=t.Ship.Plant;
                V last=default;bool had=false;    // The lower end of the bag in the last frame.
                if(trawling)nets.Step(plant,default,p=>p,HeronWatch.Dt);
                foreach(var p in nets.Spool.Net.Cloth.Points)Check(MathF.Abs(p.X-HeronSpool.Hub.X)<.84f && new V(0,p.Y-HeronSpool.Hub.Y,p.Z-HeronSpool.Hub.Z).Length()<.78f,$"the wound net reaches {p}, out between the cheeks of the drum");
                double spent=0;                   // Milliseconds that the fish took in all.
                float thin=1,low=99,wet=0;int bags=0,swam=0; // Thinnest net on the drum, lowest lower end of the bag over the deck, seconds it dripped, how often a bag came into sight, and how many ticks it floated before that.
                float aside=0,stands=-99,flips=-99,turned_=float.NaN,jerk=0; // How far the full bag swings out from under its hook at most, how high the end of the empty one and of the full one comes over that, how far the drum had turned in the last frame, and the most in one frame.
                void Watch(int ticks)
                {
                    for(;ticks>0;ticks--)
                    {
                        t.Run(1);
                        nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);
                        long began=System.Diagnostics.Stopwatch.GetTimestamp();pour.Step(plant,nets,HeronWatch.Dt);
                        spent+=(System.Diagnostics.Stopwatch.GetTimestamp()-began)*1000.0/System.Diagnostics.Stopwatch.Frequency;
                        Check(pour.Shown.Count<=FishPour.Most+20,pour.Shown.Count+" fish are drawn");
                        foreach(var f in pour.Shown)
                            Check(f.At.Y>-1.2f && f.At.Y<5 && MathF.Abs(f.At.X)<6 && f.At.Z>-3 && f.At.Z<11 && MathF.Abs(f.Turn.Length()-1)<1e-3f && MathF.Abs(f.Bend)<.3f || !trawl.Landed && !trawl.Open && pour.Loose==0,$"a fish at {f.At}, bent {f.Bend}");
                        thin=MathF.Min(thin,nets.Spool.On/nets.Spool.Net.Full);
                        if(turned_==turned_)jerk=MathF.Max(jerk,MathF.Abs(nets.Spool.Turned-turned_));turned_=nets.Spool.Turned;
                        Check(nets.Twine.Count<3500 && nets.Rope.Count<560 && nets.Drops.Count<110,$"{nets.Twine.Count} strands, {nets.Rope.Count} ropes and {nets.Drops.Count} drops have room"); // See TrawlView.
                        foreach(var cloth in new[]{nets.Folds,nets.Heart})
                        {
                            Check(cloth.Points.Count==cloth.Ends.Sum()*HeronNets.Sides,"whole rings");
                            int turned=0;     // Faces that look into the tube.
                            for(int n=0,first=0;n<cloth.Ends.Count;first+=cloth.Ends[n++]*HeronNets.Sides)
                                for(int k=first;k<first+(cloth.Ends[n]-1)*HeronNets.Sides;k+=HeronNets.Sides)
                                {
                                    V a=cloth.Points[k],b=cloth.Points[k+1],c=cloth.Points[k+HeronNets.Sides],other=cloth.Points[k+HeronNets.Sides/2];
                                    if(V.Dot(V.Cross(b-a,c-a),other-a)>1e-6f)turned++;
                                }
                            Check(turned<9,turned+" faces look inward"); // A few do where a net folds sharply over the block.
                        }
                        foreach(var s in nets.Twine.Concat(nets.Rope).Concat(nets.Drops))
                            Check((s.A-s.B).Length()<60 && MathF.Abs(s.A.X)<80 && MathF.Abs(s.A.Y)<20 && MathF.Abs(s.A.Z)<80,"strand from "+s.A+" to "+s.B);
                        if(nets.Bag)
                        {
                            if(!had){bags++;if(trawl.Bag>0)Check((nets.Low-last).Length()<.2f && swam>25,$"the crane takes the bag at {nets.Low}, {swam} ticks long it floated, last at {last}");}
                            else Check((nets.Low-last).Length()<(trawl.Bag>0?.2f:.5f),$"the bag jumps from {last} to {nets.Low} in phase {plant.NetPhase}, {plant.NetTime:F1} s left");
                            float end=nets.Low.Y; // Its lower end.
                            if(trawl.Bag>0 && nets.Hook.Y>.2f)flips=MathF.Max(flips,end-nets.Hook.Y);
                            if(trawl.Bag>0 && end>sea)aside=MathF.Max(aside,new V(nets.Low.X-nets.Hook.X,0,nets.Low.Z-nets.Hook.Z).Length());
                            if(trawl.Bag==0 && nets.Hook.Y>2.3f)stands=MathF.Max(stands,end-nets.Hook.Y); // Until its neck lies on the drum.
                            bool over=nets.Low.Z>.3f && MathF.Abs(nets.Low.X)<3; // Over the deck, no longer over the transom or the side.
                            if(over)low=MathF.Min(low,end);
                            if(MathF.Abs(nets.Low.Z)<.1f && trawling && trawl.Bag>0)Check(end>.8f,"it slides over the transom, "+end);
                            if(over && nets.Low.X<.2f && nets.Low.Z<1.8f && trawl.Bag>0)Check(end>1.4f,$"it clears the winch and its controls at {nets.Low}");
                            Check(nets.Tied==(!trawl.Open && trawl.Bag>0),"tied until somebody unties it");
                            if(nets.Drops.Count>0)wet+=HeronWatch.Dt;
                        }
                        swam=nets.Afloat?swam+1:nets.Bag?swam:0;had=nets.Bag;last=nets.Low;
                    }
                }
                if(trawling)for(int s=1;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);
                else{t.Park(1);t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);}
                Watch(260);Check(plant.NetPhase==2 && !nets.Bag && nets.Rope.Count>0 && nets.Corks.Count>8 && thin<.7f,"the net is out and the drum is thin, "+thin);
                float paid=nets.Spool.Turned;           // Turn of the drum with the net out, radians.
                Check(trawling || paid<10 && nets.Spool.On<4,$"the drum turns backward while the net runs out, {paid:F1}, and {nets.Spool.On:F1} m are left");
                t.Must(1,Chore.Net);if(trawling)t.Stand(1,2.6f,5);
                for(int n=0;n<900 && !(trawl.Landed || trawl.Open);n++)Watch(1);
                int haul=trawl.Bag+trawl.Loose.Count;
                if(trawling)
                {
                    Watch(100);Check(nets.Tied && nets.Spool.On>10 && trawl.Landed && (nets.Low-HeronNets.Hang+V.UnitY*HeronNets.Long).Length()<.5f && nets.Gape<.01f,"it hangs until it is untied, "+nets.Low);
                    t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);
                }
                float full=nets.Fat,gape=0;int packed=pour.Shown.Count; // Before it opens: half its thickness, and the fish in it. gape: how far its mouth opened.
                Check(nets.Mates>0 && packed+pour.Loose==(1+nets.Mates)*haul || !trawling,$"{packed} fish in the bag for {haul}");
                nets.Surface(.4f,1,.2f,out V beside,out _,out _,out _);V held=beside,under=nets.Low-V.UnitY*.3f; // beside: 20 cm outside the netting. under: below the mouth.
                Check(nets.Within(ref held,.02f) && MathF.Abs((held-beside).Length()-.22f)<.08f && !nets.Within(ref under,.02f),$"the netting holds what is beside its mouth, {beside} to {held}");
                // The fish pour out, land on each other and come to rest near where the host has them.
                float fastest=0;
                for(int n=0;n<100;n++)
                {
                    int before=pour.Loose;Watch(1);gape=MathF.Max(gape,nets.Gape);fastest=MathF.Max(fastest,pour.Loose-before);
                    foreach(var f in trawl.Loose)Check(f.At.Y>1.4f,"no fish slides in behind the winch, "+f.At);
                }
                Check(gape>.9f,"its mouth opens, "+gape);
                Watch(800);
                Check(trawl.Bag==0 && !nets.Bag && bags==1 && full>.35f && low>.5f && wet>1,$"one bag came and went: {bags}, half as thick as {full:F2}, lowest {low:F2}, wet {wet:F1} s");
                Console.WriteLine($"      aside {aside:F2}, stands {stands:F2}, flips {flips:F2}, paid {paid:F1}, turned {nets.Spool.Turned:F1}, jerk {jerk:F2}");
                Check(aside<1 && stands<-.3f && flips<-.9f,$"the full bag hangs steeply, {aside:F2} m aside, and the empty one hangs too, its end {stands:F2} m over its hook");
                Check(nets.Spool.Turned>paid+8 && jerk<.45f,$"the drum winds the net in, {paid:F1} to {nets.Spool.Turned:F1}, at most {jerk:F2} in one frame");
                Check(pour.Awake<pour.Loose/4,$"{pour.Awake} of {pour.Loose} fish still move after 18 s");
                float heap=pour.Shown.Max(f=>f.At.Y),off=0; // Height of the heap, and how far the counted fish are from their places at most.
                foreach(var f in trawl.Loose)
                    off=MathF.Max(off,pour.Shown.Min(x=>(new V(x.At.X,0,x.At.Z)-new V(f.At.X,0,f.At.Y)).Length()));
                Check(heap>.08f && heap<.6f && off<.3f,$"{haul} fish lie {heap:F2} m high and {off:F2} m off");
                Check(pour.Shown.All(f=>f.At.Y>.01f),"no fish lies in the deck");
                float wide=pour.Shown.Max(f=>f.At.X)-pour.Shown.Min(f=>f.At.X);Check(wide>.9f,"they spill over the deck, "+wide);
                // A fish that goes into the hatch takes its Mates along.
                int all=pour.Loose,lying=trawl.Loose.Count;
                var near=trawl.Loose.OrderBy(f=>f.At.Y).Last().At; // The one farthest forward, where there is room to stand.
                t.W.Crew[0].Board(new V(near.X,0,near.Y-HeronHull.Mid+.3f));t.Must(1,Chore.Toss,true);Watch(300);
                Check(trawl.Loose.Count==lying-1 && pour.Loose<=all-1 && pour.Loose>=all-1-nets.Mates,$"{all-pour.Loose} fish went down for one that was thrown");
                Console.WriteLine($"      {(trawling?"trawl":"ring net")}: {haul} fish, {all} drawn, up to {fastest} at once, heap {heap*100:F0} cm high and {wide:F1} m wide, {spent/1900:F2} ms a tick");
            }
            // A second haul on a deck that nobody cleared: fewer extra fish, and those that lie there stay where they are though the host gives them new slots.
            {
                var t=Trawling();var nets=new HeronNets();var pour=new FishPour();var trawl=t.Ship.Trawl;
                t.Each=()=>{nets.Step(t.Ship.Plant,default,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);pour.Step(t.Ship.Plant,nets,HeronWatch.Dt);};
                void Bag(int first,int last) // Tows past those schools and hangs the catch over the deck.
                {
                    for(int s=first;s<last;s++)TowPast(t,s,1.5f);
                    t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(720);t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);
                }
                Bag(1,2);t.Must(1,Chore.Untie);t.Run(900);int old=nets.Mates,lay=pour.Loose; // lay: fish on deck from the first haul, with the drawn ones.
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(420);Bag(2,7);
                var was=pour.Shown.Skip(pour.Packed).Select(f=>f.At).ToList();t.Must(1,Chore.Untie);t.Run(25); // The first new ones land now.
                int moved=was.Count(a=>pour.Shown.Skip(pour.Packed).Min(f=>(f.At-a).Length())>.1f);
                Console.WriteLine($"      second haul: {lay} lie there, {old} then {nets.Mates} beside each, {pour.Shown.Count} drawn, {moved} moved");
                Check(lay>20 && moved<=was.Count/20 && pour.Shown.Count<FishPour.Most*3/2+20,$"{moved} of {was.Count} fish slide when the next bag opens, {pour.Shown.Count} drawn");
            }
            // Somebody throws a fish down the hatch, and the next bag opens before it has landed there. Every fish that stays keeps a body of its own.
            {
                var t=Trawling();var nets=new HeronNets();var pour=new FishPour();var trawl=t.Ship.Trawl;
                t.Each=()=>{nets.Step(t.Ship.Plant,default,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);pour.Step(t.Ship.Plant,nets,HeronWatch.Dt);};
                void All(string when)
                {
                    foreach(var f in trawl.Loose)
                        if(f.Fall==0)Check(pour.Place(f.Slot) is V at && (new V(at.X,0,at.Z)-new V(f.At.X,0,f.At.Y)).Length()<1.5f,$"the fish in slot {f.Slot} at {f.At} is seen {when}, {pour.Place(f.Slot)}");
                }
                void Haul(int first,int last)
                {
                    t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(420);
                    for(int s=first;s<last;s++)TowPast(t,s,1.5f);
                    t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(720);t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);
                }
                TowPast(t,1,1.5f);
                t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(720);t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);
                t.Must(1,Chore.Untie);t.Run(900);All("after the first haul");Haul(2,4);
                // The one that lies nearest to the fish with the next number, which then takes over its number.
                int first=Enumerable.Range(0,trawl.Loose.Count-1).OrderBy(i=>(trawl.Loose[i].At-trawl.Loose[i+1].At).Length()).First(i=>trawl.Loose[i].At.Y>2.6f),lay=trawl.Loose.Count;
                var spot_=trawl.Loose[first].At;t.W.Crew[1].Board(new V(spot_.X,0,spot_.Y-HeronHull.Mid+.05f));t.Must(2,Chore.Toss,true);
                for(int n=0;n<100 && !trawl.Loose.Any(f=>f.Fall>0);n++)t.Run(1);
                Check(trawl.Loose[first].Fall>0,"that fish falls down the hatch");t.Must(1,Chore.Untie);
                Check(trawl.Open && trawl.Loose.Count<lay+3,"the bag opens while that fish falls");
                t.Run(320);All("after the second haul");
                // A packet that stands still, as in a bad connection: the same fish do not come out again and again.
                int lie=pour.Loose;t.Each=null;for(int n=0;n<300;n++){nets.Step(t.Ship.Plant,default,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);pour.Step(t.Ship.Plant,nets,HeronWatch.Dt);}
                Check(pour.Loose==lie,$"{pour.Loose} fish and not {lie} after three seconds without news");
                // The boat's next trip starts with a clean deck.
                var next=new HeronTrip(1);nets.Step(next.Ship.Plant,default,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);pour.Step(next.Ship.Plant,nets,HeronWatch.Dt);
                Check(nets.Anew && pour.Loose==0 && pour.Shown.Count==0 && !nets.Bag,$"{pour.Loose} fish of the last trip are on deck");
                // Two fish in one slot: a damaged packet, which changes nothing.
                var good=ShipPacket.Write(t.Ship,2);var seen=new ShipPacket();Check(seen.Read(good) && seen.Plant.Trawl.Loose.Count==trawl.Loose.Count,"whole packet with fish on deck");
                var one=trawl.Loose[0];var two=trawl.Loose[1];var spot=new byte[5]; // spot: the start of the second fish in the packet.
                spot[0]=(byte)two.Slot;BitConverter.GetBytes((short)MathF.Round(two.At.X*1000)).CopyTo(spot,1);BitConverter.GetBytes((short)MathF.Round(two.At.Y*1000)).CopyTo(spot,3);
                int place=good.AsSpan().IndexOf(spot);Check(place>0 && good[place-9]==one.Slot,"both fish are in the packet");
                t.Run(1);var bad=ShipPacket.Write(t.Ship,2);place=bad.AsSpan().IndexOf(spot);
                Check(place>0,"the second fish lies still");bad[place]=(byte)one.Slot;var old=seen.Plant;
                Check(!seen.Read(bad) && seen.Plant==old,"refuses two fish in one slot");
            }
            // Two people push a haul in, and no fish that is only drawn stays behind.
            var push=Trawling();var net=new HeronNets();var fish=new FishPour();int drawn=0; // drawn: most loose fish at once.
            for(int s=1;s<9 && push.Ship.Trawl.Bag<32;s++)TowPast(push,s,1.5f);
            push.Stand(1,.3f,1.45f);push.Stand(2,2.6f,5);push.Must(1,Chore.Net);push.Run(720);
            push.Each=()=>{net.Step(push.Ship.Plant,default,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);fish.Step(push.Ship.Plant,net,HeronWatch.Dt);drawn=Math.Max(drawn,fish.Loose);};
            ClearDeck(push,2,true,out _);push.Run(200);
            Check(drawn>100 && fish.Loose==0,$"{fish.Loose} of {drawn} drawn fish are left on a clear deck");
            V mid=V.Zero,nose=new V(0,0,.155f),up=V.UnitY,ahead=V.UnitY; // Two corners of a straight fish with the way they face.
            FishPour.Curl(ref mid,ref up,.31f,.1f);FishPour.Curl(ref nose,ref ahead,.31f,.1f);
            Check(mid.Y>.01f && nose.Y<-.01f && up.Y>.999f && MathF.Abs(ahead.Z)>.2f && MathF.Abs(ahead.Length()-1)<1e-4f,$"a bent fish: {mid}, {nose}, {ahead}");
        });
        // A new net goes out while the empty bag of the last one is still on its way to the drum. Nothing jumps, the bag stays on its ropes, and the drum turns as far as the net is long at any frame rate.
        static void HeronNetAgain()=>OnHeron(()=>
        {
            const float sea=-1.25f;
            foreach(bool trawling in new[]{false,true})foreach(int wait in new[]{0,50,180,225,300})
            {
                var t=trawling?Trawling():new HeronTrip(1);var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;
                int[] every={1,3,12};             // Ticks between two frames of the three screens that watch.
                var nets=every.Select(_=>new HeronNets()).ToArray();
                float rope=0,jump=0,hop=0,turn=0;V low=default;V[] floats=null;bool had=false; // Longest lifting rope, farthest that the end of the bag and a cork of the ring went in a tick, and the most the drum turned in one.
                float best=0,back=0;int phase=0;     // Farthest that the drum has wound or run out in this phase of the winch, metres, and how far it went back from there at most.
                int clock=0;
                void Watch(int ticks)
                {
                    for(;ticks>0;ticks--,clock++)
                    {
                        t.Run(1);float before=nets[0].Spool.Turned;
                        for(int i=0;i<every.Length;i++)if(clock%every[i]==0)nets[i].Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt*every[i]);
                        var n=nets[0];if(clock>0)turn=MathF.Max(turn,MathF.Abs(n.Spool.Turned-before)); // The first frame only finds the net where it is.
                        float on=plant.NetPhase==1?-n.Spool.On:n.Spool.On;if(phase!=plant.NetPhase || clock==0){phase=plant.NetPhase;best=on;}
                        best=MathF.Max(best,on);if(phase==1 || phase==3)back=MathF.Max(back,best-on);
                        if(n.Bag && n.Hook.Y>2.3f)rope=MathF.Max(rope,(n.Crane.Hub-n.Hook).Length());
                        if(n.Bag && had && n.Hook.Y>0)jump=MathF.Max(jump,(n.Low-low).Length());
                        had=n.Bag;low=n.Low;
                        if(!trawling && floats!=null)foreach(var c in n.Corks)hop=MathF.Max(hop,floats.Min(f=>(f-c.At).Length())); // To where one was before.
                        floats=n.Corks.Select(c=>c.At).ToArray();
                    }
                }
                void Net(){t.Stand(1,.3f,1.45f);if(!trawling)t.Park(1);t.Must(1,Chore.Net);}
                if(trawling)for(int s=1;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);else{Net();Watch(260);}
                Net();if(trawling)t.Stand(2,2.6f,5);
                for(int n=0;n<900 && !(trawl.Landed || trawl.Open);n++)Watch(1);
                if(trawling){t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);}
                for(int n=0;n<300 && trawl.Bag>0;n++)Watch(1);
                Check(trawl.Bag==0 && trawl.Loose.Count>0,"the bag is empty");
                Watch(wait);float start=nets[0].Spool.Turned;rope=0;Net();Watch(trawling?420:220);
                Console.WriteLine($"      {(trawling?"trawl":"ring")} after {wait}: rope {rope:F2}, jump {jump:F2}, cork {hop:F2}, turn {turn:F2}, back {back:F2}, drum {start:F1} to {string.Join(" ",nets.Select(n=>n.Spool.Turned.ToString("F1")))}");
                Check(plant.NetPhase==2 && !nets[0].Bag,"the net is out again and the bag went with it");
                Check(rope<2.2f && jump<.45f && hop<.9f && turn<.5f,$"shot again after {wait} ticks: the bag hangs on {rope:F2} m of rope, jumps {jump:F2} m, a cork {hop:F2} m, and the drum turns {turn:F2} in a tick");
                Check(back<(trawling?.6f:2.2f),$"the drum goes {back:F2} m the wrong way"); // With the ring net the crane pulls some off as it carries the bag over the deck.
                Check(nets[0].Spool.Turned<start-5 && nets.All(n=>MathF.Abs(n.Spool.Turned-nets[0].Spool.Turned)<4),"the drum turns as far on a slow screen");
            }
            // A screen that stands still while the last fish falls out, somebody fits the other net and it goes out: the old bag does not go along.
            foreach(bool trawling in new[]{false,true})
            {
                var t=trawling?Trawling():new HeronTrip(1);var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;var nets=new HeronNets();
                void Watch(){t.Run(1);nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);}
                if(trawling)for(int s=1;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);
                else{t.Stand(1,.3f,1.45f);t.Park(1);t.Must(1,Chore.Net);for(int n=0;n<260;n++)Watch();}
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);if(trawling)t.Stand(2,2.6f,5);
                for(int n=0;n<900 && !(trawl.Landed || trawl.Open);n++)Watch();
                if(trawling){t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);Watch();}
                Check(nets.Bag && trawl.Bag>0,"the bag is open and not empty");
                for(int n=0;n<300 && trawl.Bag>0;n++)t.Run(1);
                t.Stand(1,.3f,1.45f);
                for(int n=0;n<4 && trawl.On==trawling;n++)trawl.Use(plant,1,trawl.Next); // Not by hand, since a fish that lies within reach comes first there.
                Check(trawl.On!=trawling && !trawl.Dredging,"the other net is on the drum");
                t.Must(1,Chore.Net);t.Run(5);
                for(int n=0;n<60;n++){Watch();Check(!nets.Bag && plant.NetPhase==1,"the bag of the last net is gone");}
            }
            // Somebody fits the other net while the crane and the drum still put the empty bag away: that goes, and all of the new net is on the drum and goes out.
            foreach(bool trawling in new[]{false,true})foreach(int wait in new[]{2,50,180,225,300})
            {
                var t=trawling?Trawling():new HeronTrip(1);var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;var nets=new HeronNets();float turn=0; // turn: most that the drum turned in a tick after that.
                void Watch(){t.Run(1);nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);}
                if(trawling)for(int s=1;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);
                else{t.Stand(1,.3f,1.45f);t.Park(1);t.Must(1,Chore.Net);for(int n=0;n<260;n++)Watch();}
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);if(trawling)t.Stand(2,2.6f,5);
                for(int n=0;n<900 && !(trawl.Landed || trawl.Open);n++)Watch();
                if(trawling){t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);}
                for(int n=0;n<300 && trawl.Bag>0;n++)Watch();
                for(int n=0;n<wait;n++)Watch();
                t.Stand(1,.3f,1.45f);
                for(int n=0;n<4 && trawl.On==trawling;n++)trawl.Use(plant,1,trawl.Next); // Not by hand, since a fish that lies within reach comes first there.
                Check(trawl.On!=trawling && !trawl.Dredging,"the other net is fitted");
                for(int n=0;n<560;n++)
                {
                    if(n==60)t.Must(1,Chore.Net);
                    float before=nets.Spool.Turned;Watch();if(n>0)turn=MathF.Max(turn,MathF.Abs(nets.Spool.Turned-before));
                    Check(!nets.Bag && MathF.Abs(nets.Spool.Face)<2.5f,$"{n} ticks after that the net leaves the drum at {nets.Spool.Face:F1}, the old bag {(nets.Bag?"is there":"is gone")}");
                    if(n<60)Check(nets.Spool.On>nets.Spool.Net.Full-.1f,$"{nets.Spool.On:F1} of {nets.Spool.Net.Full:F1} m are on the drum");
                }
                Check(turn<.5f && plant.NetPhase==2 && nets.Spool.On<9,$"the drum turns {turn:F2} in a tick and keeps {nets.Spool.On:F1} m");
            }
            // A screen with a long frame now and then: the full bag stays under its hook, and is not thrown up.
            {
                var t=Trawling();var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;var nets=new HeronNets();float over=-99; // over: how high the lower end of the bag comes over its hook at most.
                for(int s=1;s<9 && trawl.Bag<32;s++)TowPast(t,s,1.5f);
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Stand(2,2.6f,5);
                for(int n=0,wait=0;n<900 && !trawl.Landed;n++)
                {
                    t.Run(1);if(++wait<(n%40<20?20:1))continue;
                    nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt*wait);wait=0;
                    if(nets.Bag && nets.Hook.Y>.2f)over=MathF.Max(over,nets.Low.Y-nets.Hook.Y); // Before that it still floats.
                }
                Check(trawl.Landed && over<-1.3f,$"the end of the full bag comes {over:F2} m over its hook");
            }
            // The trawl goes out while the boat lies still, and then she sails: the drum stands, and the net swings round gently.
            {
                var t=new HeronTrip(2);var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;var nets=new HeronNets();V last=default;float jump=0,turn=0,speed=0,wide=0,opens=0; // last: the float on the cod end. jump, turn: the most that it and the drum moved in a tick. speed: of the boat, m/s. wide, opens: width of the headline, and the most that it changed in a tick.
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.FitTrawl,true);t.Must(1,Chore.Net);
                for(int n=0;n<2100;n++)
                {
                    if(n>450)speed=n<1500?MathF.Min(2,speed+.01f):MathF.Max(0,speed-.02f); // And then she stops again.
                    t.Hull=Hull(t.Hull.Origin+V.UnitZ*(speed*Motor.Dt),speed);t.Run(1);float before=nets.Spool.Turned;
                    nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,sea,p.Z),HeronWatch.Dt);
                    if(n<=450)continue;
                    V end=nets.Corks.First(c=>c.Size==HeronNets.Buoy).At;var line=nets.Corks.Where(c=>c.Size<HeronNets.Buoy).ToArray();float now=(line[0].At-line[^1].At).Length(); // The headline's floats.
                    if(n>451)opens=MathF.Max(opens,MathF.Abs(now-wide));
                    wide=now;
                    if(n>451)jump=MathF.Max(jump,(end-last).Length());
                    last=end;turn=MathF.Max(turn,MathF.Abs(nets.Spool.Turned-before));
                }
                Console.WriteLine($"      sails off: the cod end goes {jump:F2} m and the drum turns {turn:F3} in a tick, its end at {last}, headline {wide:F1} m, {opens:F2} m in a tick");
                Check(opens<.3f && plant.NetPhase==2 && jump<.2f && turn<.02f && last.Z<-30,$"the cod end jumps {jump:F2} m and the drum turns {turn:F3} in a tick, its end at {last}");
            }
        });
        // Every length that a net passes through on its way out and in gives a line of few points. In Unity this once never ended, see HeronNets.Towed.
        static void HeronNetLengths()=>OnHeron(()=>
        {
            foreach(bool trawling in new[]{false,true})
            {
                var t=new HeronTrip(1);var nets=new HeronNets();var plant=t.Ship.Plant;
                if(!trawling)t.Park(1);
                t.Stand(1,.3f,1.45f);if(trawling)t.Must(1,Chore.FitTrawl,true);
                int most=0,frames=0;              // Most rings of netting in one tube, and how often that was looked at.
                void Real(V p,string what)=>Check(float.IsFinite(p.X+p.Y+p.Z),$"{what} is at {p}, phase {plant.NetPhase}, {plant.NetTime:F2} s left"); // p: a place that has to be made of real numbers. what: its name.
                void Look(float dt)               // dt: seconds since the last look.
                {
                    nets.Step(plant,t.Hull.Local(t.Ship.Trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>{Real(p,"a place on the sea");return new V(p.X,-1.25f,p.Z);},dt);frames++;
                    foreach(var c in nets.Corks)Real(c.At,"a float");
                    foreach(var p in nets.Folds.Points)Real(p,"the cloth");
                    foreach(var l in new[]{nets.Twine,nets.Rope})foreach(var x in l)Real(x.A+x.B,"a strand");
                    Check(!trawling || nets.Corks.Count(c=>c.Size==HeronNets.Buoy)<=1,$"two floats on the cod end, phase {plant.NetPhase}, {plant.NetTime:F2} s left");
                    foreach(int rings in nets.Folds.Ends)most=Math.Max(most,rings);
                    Check(most<100,$"{most} rings of netting in one piece, phase {plant.NetPhase}, {plant.NetTime:F2} s left");
                }
                void Move()                       // Until the net is out, or in again.
                {
                    for(int n=0;n<5;n++)Look(1e-6f); // It has hardly left the drum.
                    for(int n=0;n<3000 && plant.NetPhase%2==1;n++){t.Run(1);for(int k=0;k<8;k++)Look(HeronWatch.Dt/8);}
                }
                t.Must(1,Chore.Net);Move();Check(plant.NetPhase==2,"the net is out");
                t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);Move();
                Check(plant.NetPhase==0 && most>10 && frames>3000,$"{frames} looks at a net on its way, {most} rings");
            }
        });
        // Three full hauls in waves, from the first tick of the winch until the bag hangs: its float stays with it, water only runs out of netting, and it does not spin.
        static void HeronNetRise()=>OnHeron(()=>
        {
            foreach(string gear in new[]{"trawl","shrimp net","ring net"})
            {
                HeronTrip t;
                if(gear=="shrimp net"){t=Shrimping();TowMud(t,FirstShrimp(t),null);}
                else if(gear=="trawl"){t=Trawling();for(int s=1;s<9 && t.Ship.Trawl.Bag<32;s++)TowPast(t,s,1.5f);}
                else{t=new HeronTrip(1);t.Park(1);t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(260);}
                var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;var nets=new HeronNets();
                float clock=0,spin=1,strays=0,astray=0;int swam=0; // Seconds gone, least that the bag still looks the same way as one tick before (1 is the same), how far water starts from any netting and the float from the bag at most, metres, and ticks that the bag floated.
                V was=default;bool had=false;     // The way one side of the bag looked in the last tick, and whether there was one.
                V Sea(V p)=>new V(p.X,-1.25f+.2f*MathF.Sin(p.X*.5f+p.Z*.7f+clock*1.4f)+.1f*MathF.Sin(p.Z*1.6f-clock*2.3f),p.Z); // The place on the sea at p.
                void Look()
                {
                    clock+=HeronWatch.Dt;
                    nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,Sea,HeronWatch.Dt);
                }
                for(int n=0;n<200;n++)Look();
                t.Hull=Hull(t.Hull.Origin);t.Stand(1,.3f,1.45f);if(trawl.On)t.Stand(2,2.6f,5);
                t.Run(1);t.Must(1,Chore.Net);
                Check(trawl.Bag>0 || gear=="ring net",gear+" has a catch");
                for(int n=0;n<900 && !trawl.Landed && !trawl.Open;n++)
                {
                    t.Run(1);Look();
                    if(nets.Afloat)swam++;
                    bool there=nets.Afloat || nets.Bag;
                    if(there)
                    {
                        nets.Surface(.5f,0,0,out _,out _,out _,out V away);
                        if(had)spin=MathF.Min(spin,V.Dot(away,was));was=away;
                        // The float may be up to the length of the bag over it, but it does not leave it for the surface.
                        if(gear!="ring net")astray=MathF.Max(astray,(nets.Corks.Single(c=>c.Size>=HeronNets.Buoy).At-nets.Low).Length());
                    }
                    had=there;
                    if(!nets.Bag)foreach(var d in nets.Drops) // The bag's own run off the bag.
                        strays=MathF.Max(strays,nets.Folds.Points.Count==0?99:nets.Folds.Points.Min(p=>new System.Numerics.Vector2(p.X-d.A.X,p.Z-d.A.Z).Length()));
                }
                Console.WriteLine($"      {gear}: {trawl.Bag} in the bag, afloat for {swam} ticks, turns {spin:F3}, float {astray:F2} m off, water {strays:F2} m from the net");
                Check((trawl.Landed || trawl.Open) && nets.Bag && swam>25 && spin>.9f && astray<2.3f && strays<.35f,$"{gear}: afloat for {swam} ticks, turns {spin:F3}, its float {astray:F2} m off, water {strays:F2} m from the net");
            }
        });
        // The crane that holds the nets and the dredge: it stays in one piece wherever it goes, gets there in time, and folds back.
        static void HeronCraneArm()=>OnHeron(()=>
        {
            var crane=new HeronCrane();V drop=HeronCrane.End-HeronCrane.Axle; // drop: from the block up to the end of the boom.
            foreach(HeronCrane.Bone b in Enum.GetValues(typeof(HeronCrane.Bone)))
                Check((crane.Move(b,new V(1,2,3))-new V(1,2,3)).Length()<4e-3f,$"{b} rests where the model has it, off by {crane.Move(b,new V(1,2,3))-new V(1,2,3)}");
            // The joints hold and the cylinders reach, everywhere it may be sent.
            void Whole(string when)
            {
                float Gap(HeronCrane.Bone a,HeronCrane.Bone b,V p)=>(crane.Move(a,p)-crane.Move(b,p)).Length(); // How far a joint at p is torn open.
                Check(Gap(HeronCrane.Bone.Fixed,HeronCrane.Bone.Crown,new V(HeronCrane.Foot.X,0,HeronCrane.Foot.Z))<1e-3f && Gap(HeronCrane.Bone.Crown,HeronCrane.Bone.Inner,HeronCrane.Foot)<1e-3f &&
                    Gap(HeronCrane.Bone.Inner,HeronCrane.Bone.Outer,HeronCrane.Elbow)<1e-3f && Gap(HeronCrane.Bone.Tip,HeronCrane.Bone.Block,HeronCrane.End)<1e-3f && Gap(HeronCrane.Bone.Block,HeronCrane.Bone.Wheel,HeronCrane.Axle)<1e-3f,"the joints hold "+when);
                V heel=crane.Move(HeronCrane.Bone.HeelRod,new V(-2.91f,3.76f,8.41f)),knee=crane.Move(HeronCrane.Bone.KneeRod,new V(-3.08f,5.9f,3.6f)); // The upper pins of the two cylinders.
                float low=(heel-crane.Move(HeronCrane.Bone.HeelBarrel,new V(-2.88f,2.86f,9.52f))).Length(),high=(knee-crane.Move(HeronCrane.Bone.KneeBarrel,new V(-3.01f,6.22f,4.97f))).Length();
                Check(Gap(HeronCrane.Bone.HeelRod,HeronCrane.Bone.Inner,new V(-2.91f,3.76f,8.41f))<1e-3f && Gap(HeronCrane.Bone.KneeRod,HeronCrane.Bone.Outer,new V(-3.08f,5.9f,3.6f))<1e-3f,"the cylinders push the booms "+when);
                Check(low>1.15f && low<1.75f && high>1.2f && high<1.65f,$"the cylinders are {low:F2} and {high:F2} m long {when}");
                Check(crane.Out>=0 && crane.Out<=HeronCrane.Slide,$"its beam is {crane.Out:F2} m out {when}");
            }
            foreach(float x in new[]{-5f,-3,-1,1,2.5f})foreach(float z in new[]{-.6f,1,2.5f})foreach(float y in new[]{4.6f,5.2f,6})
            {
                var to=new V(x,y,z);
                for(int n=0;n<500;n++)crane.Step(to,3,0,-V.UnitY,V.Zero,HeronWatch.Dt);
                Check((crane.Tip-to).Length()<.06f || crane.Out>HeronCrane.Slide-.01f && (crane.Tip-to).Length()<.8f,$"it reaches {to}, and is at {crane.Tip} with its beam {crane.Out:F2} m out");Whole($"at {to}");
            }
            // One haul with each gear. hangs: what its block holds.
            foreach(string gear in new[]{"trawl","ring net","dredge"})
            {
                HeronTrip t;
                if(gear=="trawl"){t=Trawling();for(int s=1;s<9 && t.Ship.Trawl.Bag<32;s++)TowPast(t,s,1.5f);}
                else if(gear=="ring net"){t=new HeronTrip(1);t.Park(1);t.Stand(1,.3f,1.45f);}
                else{t=new HeronTrip(2);t.Stand(1,.3f,1.45f);for(int n=0;n<3 && !t.Ship.Trawl.Dredging;n++)t.Must(1,t.Ship.Trawl.Next,true);}
                var nets=new HeronNets();var plant=t.Ship.Plant;var trawl=t.Ship.Trawl;crane=nets.Crane;
                V last=default;float time=0,most=0,far=0,held=0,spun=0;V turn=default; // Its block in the last tick, seconds, the fastest it moved, how far it went from its rest, seconds that it held a bag over the deck, and how the sheave turned.
                void Watch(int ticks)
                {
                    for(;ticks>0;ticks--)
                    {
                        t.Run(1);nets.Step(plant,t.Hull.Local(trawl.Mouth)+V.UnitZ*HeronHull.Mid,p=>new V(p.X,-1.25f,p.Z),HeronWatch.Dt);
                        V hub=crane.Hub;Whole($"with the {gear}, phase {plant.NetPhase}, {plant.NetTime:F1} s left");
                        if(time>0)most=MathF.Max(most,(hub-last).Length()/HeronWatch.Dt);
                        last=hub;time+=HeronWatch.Dt;far=MathF.Max(far,(hub-HeronCrane.Axle).Length());
                        V rim=crane.Move(HeronCrane.Bone.Wheel,HeronCrane.Axle+V.UnitY*.3f)-hub;if(time>.1f)spun+=(rim-turn).Length();turn=rim;
                        Check(hub.Y>2.8f,"nobody gets the block on the head, "+hub);
                        Check((new V(hub.X,0,hub.Z)-new V(3.24f,0,1.16f)).Length()>.65f,"it keeps off the exhaust pipe, "+hub);
                        if(!nets.Bag || nets.Hook.Z<.5f || MathF.Abs(nets.Hook.X)>2.5f || trawl.Bag==0)continue;
                        held+=HeronWatch.Dt;V gap=hub-nets.Hook;
                        Check(gap.Y>.45f && gap.Length()<1.5f && MathF.Sqrt(gap.X*gap.X+gap.Z*gap.Z)<.9f,$"the block is over the bag, {hub} and {nets.Hook}, {plant.NetTime:F1} s left");
                    }
                }
                Watch(50);Check(far<.3f,$"it rests before the {gear} goes out, {far}");
                if(gear!="trawl"){t.Must(1,Chore.Net);Watch(450);}
                if(gear=="dredge")Check((crane.Hub-HeronCrane.Axle).Length()>4 && crane.Hub.X>2.2f,"it tows from starboard, "+crane.Hub);
                t.Must(1,Chore.Net);t.Stand(1,2.6f,5);
                for(int n=0;n<900 && plant.NetPhase!=0;n++)Watch(1);
                if(gear=="dredge")Check((crane.Tip-new V(HeronTrawl.Knot.X,5.9f,1.2f)).Length()<1,"it swung the dredge in, "+crane.Tip);
                if(gear=="trawl"){Watch(100);t.Stand(1,HeronTrawl.Knot.X,HeronTrawl.Knot.Y);t.Must(1,Chore.Untie);}
                Watch(900);
                Check((crane.Hub-HeronCrane.Axle).Length()<.15f && crane.Out==0,"it folds back, "+crane.Hub);
                Check(far>3.5f && most<5 && (held>.5f || gear=="dredge") && spun>1,$"{gear}: it went {far:F1} m, at most {most:F1} m/s, held the bag {held:F1} s, and its sheave turned {spun:F1}");
                Console.WriteLine($"      {gear}: the block goes {far:F1} m, at most {most:F1} m/s");
            }
            // Pieces of the model, as boxes, and the parts that they have to move with. A piece that goes with the wrong part would tear off.
            foreach(var (low,high,want) in new[]{
                (new V(-3.27f,.2f,9.2f),new V(-2.46f,3.17f,10.06f),HeronCrane.Bone.Fixed),(new V(-2.66f,2.62f,9.73f),new V(-1.52f,3.57f,12.43f),HeronCrane.Bone.Fixed),(new V(3.05f,.04f,.97f),new V(3.43f,4.2f,1.35f),HeronCrane.Bone.Fixed),
                (new V(-3.32f,3.13f,9.2f),new V(-2.45f,3.81f,10.07f),HeronCrane.Bone.Crown),(new V(-3.18f,3.35f,5.01f),new V(-2.7f,6.1f,9.7f),HeronCrane.Bone.Inner),(new V(-3.28f,5.7f,4.85f),new V(-2.72f,6.2f,5.35f),HeronCrane.Bone.Inner),
                (new V(-3.36f,5.07f,1.81f),new V(-2.81f,6.1f,5.14f),HeronCrane.Bone.Outer),(new V(-3.43f,5,1.64f),new V(-2.91f,5.42f,2.06f),HeronCrane.Bone.Tip),(new V(-3.65f,3.63f,1.5f),new V(-3.42f,4.32f,2.19f),HeronCrane.Bone.Block),
                (new V(-3.36f,3.53f,1.41f),new V(-2.98f,4.41f,2.29f),HeronCrane.Bone.Wheel),(new V(-3.02f,2.81f,8.76f),new V(-2.76f,3.51f,9.55f),HeronCrane.Bone.HeelBarrel),(new V(-3.07f,3.63f,8.28f),new V(-2.75f,3.89f,8.54f),HeronCrane.Bone.HeelRod),
                (new V(-3.16f,5.92f,4.09f),new V(-2.91f,6.3f,4.97f),HeronCrane.Bone.KneeBarrel),(new V(-3.21f,5.79f,3.49f),new V(-2.95f,6.01f,3.71f),HeronCrane.Bone.KneeRod)})
            {
                var corners=new[]{low,high,new V(low.X,high.Y,low.Z),new V(high.X,low.Y,high.Z)};var first=new HeronCrane.Bone[4];var second=new HeronCrane.Bone[4];var share=new float[4];
                HeronCrane.Bind(corners,new[]{0,1,2,1,2,3},first,second,share);
                Check(first.All(b=>b==want) && second.All(b=>b==want),$"the piece from {low} to {high} moves with {want}, not {first[0]}");
            }
            Check(HeronCrane.OnCable(new V(-1.4f,6,9.2f)) && !HeronCrane.OnCable(new V(0,6.4f,13.1f)) && !HeronCrane.OnCable(new V(.9f,5.13f,12.9f)),"only the cable leaves the mast");
        });
        // Fish left on deck, people who let go, a storm, and how long the deck takes with fewer or no pushers.
        static void HeronDeckFish()=>OnHeron(()=>
        {
            float Time(int crew,bool blades)
            {
                var t=Trawling();
                for(int s=1;s<9 && t.Ship.Trawl.Bag<32;s++)TowPast(t,s,1.5f);
                t.Stand(1,.3f,1.45f);t.Stand(2,2.6f,5);t.Must(1,Chore.Net);t.Run(720);
                return ClearDeck(t,crew,blades,out _);
            }
            float pair=Time(2,true),one=Time(1,true),bare=Time(1,false);
            Console.WriteLine($"      heavy bag: two pushers {pair:F0} s, one {one:F0} s, one person throwing {bare:F0} s");
            Check(pair<one && one<bare,"two people with pushers are quickest");

            var t=Trawling();var trawl=t.Ship.Trawl;var plant=t.Ship.Plant;
            TowPast(t,1,1.5f,85);                             // Not on into the herring behind the first school, which would fill the hold.
            t.Stand(2,2.75f,7);t.Must(2,Chore.TakePusher);
            Check(t.W.Crew[1].Hands==HandPose.Pusher && !CrewRules.Available(t.W.Crew[1],0,0) && trawl.Holds(1),"both hands on the pusher");
            t.W.Act(1,ActionKey.Drop,t.Hull);t.Run(1);
            Check(t.W.Crew[1].Hands==HandPose.Idle && !trawl.Holds(1),"put back");
            Check(!t.Do(2,Chore.HangUp) && !trawl.Holds(1),"a press for hanging it up does not take it again");
            t.Must(2,Chore.TakePusher);t.W.Crew[1].KnockDown();t.Run(1);
            Check(t.W.Crew[1].Hands==HandPose.Idle && !trawl.Holds(1),"let go when knocked down");t.Run(300);
            t.Stand(2,2.75f,7);t.Must(2,Chore.TakePusher);t.W.Leave(2);t.W.Join(3);t.Run(1);
            Check(!trawl.Holds(1) && t.W.Crew[1].Hands==HandPose.Idle,"a newcomer does not inherit it");
            Check(trawl.Bag>=8,"fish for the next part, "+trawl.Bag);
            t.Stand(1,.3f,1.45f);t.W.Crew[1].Board(new V(2.6f,0,-4));
            t.Must(1,Chore.Net);t.Run(720);
            int bag=trawl.Bag;t.Stand(1,1.45f,2.8f);t.Must(1,Chore.Untie);
            int Fish()=>trawl.Bag+trawl.Loose.Count+Hopper(trawl)+Raw(t.Ship);
            // Runs for some seconds and counts the fish that slide out of the cod end, as the host lists them. Guests must know the same ones as fresh.
            int Slid(int ticks)
            {
                int n=0;
                for(;ticks>0;ticks--)
                {
                    t.Run(1);n+=trawl.Loose.Count(f=>f.Out==0);
                    var there=Seen(t).Plant.Trawl.Loose; // What a guest gets.
                    for(int i=0;i<trawl.Loose.Count;i++)
                        Check(there[i].Fall==trawl.Loose[i].Fall && trawl.Loose[i].Out-there[i].Out is >=0 and <4 && (there[i].Out==DeckFish.Fresh)==(trawl.Loose[i].Out==DeckFish.Fresh),$"a guest sees {there[i].Out} ticks for {trawl.Loose[i].Out}");
                }
                return n;
            }
            // The next bag is opened on top of what is left.
            int slid=Slid(300);Check(slid==bag && trawl.Loose.All(f=>f.Out==DeckFish.Fresh),$"{slid} of {bag} fish tumble out of the cod end");
            int left=trawl.Loose.Count;
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(420);
            for(int s=3;s<6;s++)TowPast(t,s,1.5f);
            t.Stand(1,.3f,1.45f);t.Must(1,Chore.Net);t.Run(720);
            int more=trawl.Bag;bag+=more;
            Check(left>0 && trawl.Landed && Fish()==bag,"second bag aboard, left from the first "+left);
            // The slots change when the cod end opens. A throw in the same tick takes the fish at the thrower's feet.
            var close=trawl.Loose.OrderByDescending(f=>trawl.Loose.Min(g=>g.Slot==f.Slot?99:(g.At-f.At).Length())).First().At; // The one with the most room round it, because in a heap they lie on each other.
            t.Stand(1,1.45f,2.8f);t.Must(1,Chore.Untie);
            t.W.Crew[1].Board(new V(close.X,0,close.Y-HeronHull.Mid));t.Must(3,Chore.Toss,true);slid=Slid(1);
            Check(trawl.Loose.Exists(f=>f.Fall>0) && !trawl.Loose.Exists(f=>f.Fall==0 && f.Out==DeckFish.Fresh && (f.At-close).Length()<.05f),"the near fish is thrown");
            slid+=Slid(300);Check(slid==more,$"{slid} of {more} fish tumble out of the second bag, and none that lay there"); // Its fish took the slots of the first bag's.
            // Ten minutes of rolling with nobody at work. No fish leaves the deck except through the hatch.
            var at=t.Hull.Origin;int most=0;double busy=0;
            var clock=new System.Diagnostics.Stopwatch();
            for(int n=0;n<30000;n++)
            {
                t.Hull=Hull(at,0,14*MathF.Sin(n*.021f));clock.Restart();t.Run(1);
                if(trawl.Loose.Count>most){most=trawl.Loose.Count;busy=0;}
                if(trawl.Loose.Count==most)busy=Math.Max(busy,clock.Elapsed.TotalMilliseconds);
                Check(Fish()==bag,"a fish is lost or doubled at tick "+n);
                foreach(var f in trawl.Loose)
                    Check(MathF.Abs(f.At.X)<3.3f && f.At.Y>0 && f.At.Y<10.5f,"fish off the deck at "+f.At);
            }
            Console.WriteLine($"      {left} strays under the second bag, slowest tick with {most} loose fish {busy:F2} ms, {trawl.Loose.Count} left after ten minutes of storm");
            Check(most>=20 && Raw(t.Ship)<=bag,"boxes "+t.Ship.Aboard+", loose "+most);
            // A blade on the deck beside the life ring's post does not haul the ring in.
            t.Stand(3,2.75f,7);t.Must(3,Chore.TakePusher);t.Stand(3,1.9f,.8f);
            t.W.Line.State=RingMode.Floating;t.W.Line.Point=t.Hull.World(Deck.Ladder)-V.UnitZ*10;
            t.Inputs[1]=new Command{Seq=1,Keys=Buttons.Reel};t.Run(5);
            Check(Deck.Nearby(t.W.Crew[1].Pos,Mode.Deck,0)==Fixture.Ring && t.W.Line.State==RingMode.Floating,"the ring stays out");
            t.W.Act(1,ActionKey.Drop,t.Hull);t.Inputs[1].Seq=2;t.Run(5);
            Check(t.W.Line.State==RingMode.Returning,"free hands haul it in");
            t.Inputs[1]=default;t.W.Line=default;
            // Damaged and foreign packets.
            var seen=new ShipPacket();byte[] data=ShipPacket.Write(t.Ship,2);
            for(int n=0;n<data.Length;n++)Check(!seen.Read(data.Take(n).ToArray()),"cut at "+n);
            Check(seen.Read(data) && seen.Plant.Trawl.Loose.Count==trawl.Loose.Count && seen.Plant.Trawl.On && seen.InRing==t.Ship.InRing,"whole packet");
            for(int n=15;n<32;n++){ // The trawl's own bytes, up to the number of loose fish.
                var bad=(byte[])data.Clone();bad[n]=255;new ShipPacket().Read(bad); // Refused or not, it must never throw.
            }
            for(int i=0;i<2;i++)t.W.Crew[i].Mode=Mode.Ghost;
            t.Run(1);data=ShipPacket.Write(t.Ship,2);
            Check(!t.Ship.Plant.Crew.Any(h=>h.Active) && seen.Read(data),"guests still hear from an empty deck");
            t.W.StartTrip(5);t.Run(1);
            Check(!HeronHull.Bagged && !t.Ship.Trawl.On && t.Ship.Trawl.Loose.Count==0,"a new trip starts clean");
        });
        static int Hopper(HeronTrawl t)=>((System.Collections.ICollection)typeof(HeronTrawl).GetField("hopper",
            System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(t)).Count;
        static int Raw(HeronShip s)=>((List<FishLot>)typeof(HeronShip).GetField("raw",
            System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic).GetValue(s)).Sum(l=>Enumerable.Range(0,32).Count(n=>(l.Fish&(1u<<n))!=0));

        // The numbers of HeronHull in the same forces as Vessel.Drive, without Unity. Waves: a long regular swell.
        static void HeronStability()=>OnHeron(()=>
        {
            const float dt=Motor.Dt,dry=HeronHull.DryKg;
            var centre=new V(0,-1.1f,0); // Same as Hydro.Centre.
            // height, length: swell in metres. from: 0 is ahead, 90 is abeam. Returns the largest roll and pitch in degrees.
            (float roll,float pitch,float speed,float sink,float turn) Sail(int ticks,float throttle,float rudder,
                float height=0,float length=50,float from=0,bool net=false,float push=0)
            {
                var turn=Quaternion.Identity;V at=new V(0,HeronHull.Float,0)+centre,velocity=V.Zero,spin=V.Zero;
                float roll=0,pitch=0,sink=0;
                float a=from*.017453293f,k=2*MathF.PI/length,rate=MathF.Sqrt(9.81f*k);
                for(int t=0;t<ticks;t++)
                {
                    var f=new Frame(at-V.Transform(centre,turn),turn,velocity,spin,at);
                    V force=-V.UnitY*9.81f*dry,torque=V.Zero;
                    void Push(V p,V n){force+=n;torque+=V.Cross(p-at,n);}
                    for(int i=0;i<Hydro.Points;i++)
                    {
                        V p=f.World(Hydro.Sample(i));
                        float sea=height/2*MathF.Sin(k*(p.X*MathF.Sin(a)+p.Z*MathF.Cos(a))+rate*t*dt)*Math.Min(1,t/500f);
                        Push(p,V.UnitY*Hydro.Lift(sea-p.Y,f.At(p).Y,dry,HeronHull.Draft,HeronHull.Damping));
                    }
                    V fore=Fishery.Flat(f.Direction(V.UnitZ));fore=V.Normalize(fore);V right=V.Cross(V.UnitY,fore);
                    float surge=V.Dot(velocity,fore),sway=V.Dot(velocity,right);
                    force+=fore*(throttle*HeronHull.Thrust+Hydro.Drag(surge)*HeronHull.DragScale*dry
                        -(net?surge*MathF.Abs(surge)*HeronHull.NetDrag*dry:0))-right*(sway*(1.3f+.4f*MathF.Abs(sway))*dry);
                    Push(at-fore*HeronHull.SternArm,-right*(rudder*Hydro.RudderFlow(surge,throttle)*HeronHull.RudderForce));
                    torque.Y-=spin.Y*dry*HeronHull.YawDamping;
                    if(t==0)spin.Z=push;
                    velocity+=force/dry*dt;
                    var back=Quaternion.Conjugate(turn);
                    spin+=V.Transform(V.Transform(torque,back)/(HeronHull.Inertia*dry),turn)*dt;spin*=1-.6f*dt;
                    at+=velocity*dt;
                    float w=spin.Length();
                    if(w>1e-6f)turn=Quaternion.Normalize(Quaternion.CreateFromAxisAngle(spin/w,w*dt)*turn);
                    if(t<ticks/3)continue;
                    roll=Math.Max(roll,MathF.Abs(MathF.Asin(f.Direction(V.UnitX).Y))*57.3f);
                    pitch=Math.Max(pitch,MathF.Abs(MathF.Asin(f.Direction(V.UnitZ).Y))*57.3f);
                    sink=Math.Max(sink,MathF.Abs(f.Origin.Y-HeronHull.Float));
                }
                return (roll,pitch,Fishery.Flat(velocity).Length(),sink,spin.Y);
            }
            string Show((float roll,float pitch,float speed,float sink,float turn) r)=>
                $"roll {r.roll:F1} pitch {r.pitch:F1} speed {r.speed:F2} sink {r.sink:F2} turn {r.turn:F2}";
            var still=Sail(1500,0,0);
            Check(still.roll<.1f && still.pitch<.1f && still.sink<.02f,"floats level "+Show(still));
            var knock=Sail(1500,0,0,push:.5f);
            Check(knock.roll<1,"rolls back upright "+Show(knock));
            var cruise=Sail(3000,1,0);
            Check(cruise.speed>4.8f && cruise.speed<6 && cruise.pitch<4,"cruises near 10 knots "+Show(cruise));
            var nets=Sail(3000,1,0,net:true);
            Check(nets.speed<2.1f,"the net holds her back "+Show(nets));
            var hard=Sail(3000,1,1);
            Check(hard.turn>.15f && hard.turn<.6f && hard.roll<15,"turns without falling over "+Show(hard));
            // Swell of the rough preset, about 2 m high and 50 m long, from ahead and from the side.
            foreach(float from in new[]{0f,45,90})
            {
                var storm=Sail(6000,.5f,0,2,50,from);
                Check(storm.roll<30 && storm.pitch<30 && storm.sink<3,"storm from "+from+" "+Show(storm));
                if(from==90)Check(storm.roll>5,"a beam sea still moves loose crates "+Show(storm));
            }
        });

        // A rack gate that shuts on two boxes in the day's very last tick, or in the one before. Each is paid once, at the late price.
        static void HeronLastTick()=>OnHeron(()=>
        {
            // Two boxes caught, racked and shut in by the same gate. start: trip tick to begin at. Returns the ticks until the gate is shut.
            // each: runs after every tick, or null.
            int Fish(int start,Action<HeronTrip> each)
            {
                var t=new HeronTrip(2);int ticks=0,shut=0; // shut: ticks when the gate was seen shut on the box.
                t.W.Fishing.Hold.Clock=start;
                t.Each=()=>{ticks++;var w=t.Ship.Plant;if(shut==0 && w.Count[1]==2 && w.Shut[1] && w.Gate[1]<=.01f)shut=ticks;each?.Invoke(t);};
                t.Haul();for(int n=0;n<2;n++){t.Prepare(1);t.Lower(1);t.Shelve(2,1);}
                t.Stand(2,-.6f,HeronDeck.BayZ[1],true);t.Must(2,Chore.Release,true);t.Run(60);
                return shut;
            }
            int need=Fish(0,null);
            Check(need>0,"the gate shuts");
            // spare: ticks left in the day when the gate shuts, -1 for one tick too late. book: whether the last tick books its cargo.
            foreach(var (spare,book,loss,sold) in new[]{(1,true,Loss.None,true),(0,true,Loss.None,true),(0,false,Loss.None,false),(0,true,Loss.Flood,false),(-1,true,Loss.None,false)})
            {
                int start=Harbor.DayTicks-need-spare,ended=0,calls=0,paid=0; // ended: days settled. calls: times the last booking ran. paid: dollars at the late price for the boxes that the company took.
                string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
                var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),1);p.Join(Guid.NewGuid(),"A",1);
                Check(p.TestGear(Installation.Heron,true) && p.Depart(1,p.Book.Revision),"sails "+p.Error);
                while(Harbor.DayTicks-p.Left<start)p.Tick(default);
                Fish(start,t=>
                {
                    if(ended>0)return;
                    void Stow()=>t.Ship.Stow(box=>
                    {
                        bool took=p.TransferCargo(p.Book.Generation,p.HoldRevision,ref t.W.Fishing,box);
                        if(took && sold)paid+=Harbor.Price(box.Sum(f=>f.Fresh(Prices.Now)),true);
                        return took;
                    });
                    bool over=p.Tick(t.W.Fishing,p.Left==1?loss:Loss.None,book?()=>{calls++;Stow();return t.W.Fishing;}:(Func<Fishery>)null);
                    if(over)ended++;else Stow(); // The game books before its next tick.
                });
                string what=$"{spare} ticks to spare, booked {book}, {loss}: ${p.Book.Last.Gross}";
                Check(ended==1 && p.Book.Last.Ticks==Harbor.DayTicks && calls==(book && loss==Loss.None?1:0),"the day ends once, "+what);
                Check(paid>0==sold && p.Book.Last.Gross==paid && p.Book.Last.Late==(loss==Loss.None),what);
                Check(p.Pay(1,p.Book.Revision,new[]{0}),"paid "+p.Error);
                var back=PortCodec.Load(file); // The same company, opened again.
                Check((back.Last.Gross,back.Last.Deposited,back.Banked,back.Cash)==(paid,p.Book.Last.Deposited,p.Book.Banked,p.Book.Cash) && back.Cash==200+paid,"the same after a reload, "+what);
                foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);
            }
        });

        // Two cleared contracts on rods, then $1,800 buys the boat, and her own catch is sold through the same books.
        static void HeronPurchase()
        {
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            try
            {
                string file=Path.Combine(folder,"company");
                Guid host=Guid.NewGuid(),mate=Guid.NewGuid();
                var p=new Payday(new Company(),b=>PortCodec.Save(file,b),77);
                p.Join(host,"A",1);p.Join(mate,"B",2);
                Check(p.Choose(1,p.Book.Revision,true,0),"captain");
                void Resume(){p=new Payday(PortCodec.Load(file),b=>PortCodec.Save(file,b),77);p.Join(host,"A",1);p.Join(mate,"B",2);}
                void Sell(Fishery load)
                {
                    ReturnToBuyer(p);
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),load),"sale");
                    Check(p.Pay(1,p.Book.Revision,new[]{0,0}),"pay");
                }
                bool Buy(int offer)=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,Installation.Heron,offer,x=>x==Installation.Heron);
                var rods=RodLoad(6);
                for(int day=0;!p.Book.Continue || p.Book.Period<2;day++) // Contract two may last two to four days.
                {
                    if(day==3){Resume();Check(!Buy(1800),"not before the second contract is cleared");}
                    Check(p.Depart(1,p.Book.Revision),"depart");AnyFish(p);Sell(rods);
                }
                int cash=p.Book.Cash;
                Check(!Buy(1700) && Buy(1800) && !Buy(1800) && p.Book.Cash==cash-1800,"one debit at the listed price");
                Resume();
                Check(p.Book.Trade.Owns(Installation.Heron) && p.Book.Trade.Capacity==CommercialHold.Racks && p.Book.Cash==cash-1800 &&
                    !p.Book.Trade.Offered(p.Book,Installation.LineKit),"the boat survives a reload");
                Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Trade.Owns(Installation.Heron),"guests learn which boat sails");
                Check(p.Depart(1,p.Book.Revision),"first trip aboard her");int worth=0; // Dollars that the boxes are worth, fish by fish.
                OnHeron(()=>
                {
                    var t=new HeronTrip(2);
                    Check(t.Haul()>=3,"at least three boxes");
                    for(int n=0;n<3;n++){t.Prepare(1);t.Lower(1);t.Shelve(2,1);}
                    t.Stand(2,-.6f,HeronDeck.BayZ[1],true);t.Must(2,Chore.Release,true);t.Run(60);
                    while(Harbor.DayTicks-p.Left<t.W.Fishing.Hold.Clock)p.Tick(t.W.Fishing); // Same clock as the boat.
                    Check(t.Ship.Stow(box=>{worth+=Harbor.Price(box.Sum(f=>f.Fresh(Prices.Now)),false);return p.TransferCargo(p.Book.Generation,p.HoldRevision,ref t.W.Fishing,box);}) &&
                        p.HoldCount==12 && p.HoldGrams>12*NetHaul.HerringGrams*.7f-12 && p.HoldGrams<=12*NetHaul.MackerelGrams*1.3f,"three boxes of four in the company's hold");
                    Sell(t.W.Fishing);
                });
                Check(p.Book.Last.Gross==worth && worth>150 && p.Book.Last.Audit.Count==12,"sold once at the net fish price, got "+p.Book.Last.Gross);
                Resume();
                Check(p.Book.Last.Gross==worth && p.Book.Trade.Owns(Installation.Heron),"receipt reloads");
            }
            finally {Directory.Delete(folder,true);}
        }
    }
}
