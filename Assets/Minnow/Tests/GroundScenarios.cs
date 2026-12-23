using System;
using System.Numerics;
using V=System.Numerics.Vector3;
using static Minnow.Soundings;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Frame NavHull(V p,float speed=0)=>new Frame(p+V.UnitY*.8f,Quaternion.Identity,V.UnitZ*speed,V.Zero,p);
        static Population Pool(int feed=10,int count=10)
        {
            var pop=new Population(7001);
            foreach(var other in pop.Groups)other.Center=At(1000,1000);
            var s=pop.Groups[4];s.Start(count,feed);s.Center=At(300,300);s.CoreDepth=14;
            return pop;
        }
        static void RouteAndFix()
        {
            Check(Minnow.Course.Meet(V.Zero,V.UnitX*60,V.UnitX*.5f,2.5f,out var p,out float t) &&
                t==30 && p.X==75,"Lead geometry");
            Check(!Minnow.Course.Meet(V.Zero,V.UnitX*60,V.UnitX*3,2,out _,out _) &&
                !Minnow.Course.Meet(V.Zero,V.UnitX*60,V.Zero,0,out _,out _),"Unreachable lead");
            Course route=new Course{A=At(120,-16),Count=1};
            V from=At(39,-16);
            Check(!route.Length(from,out _,false) && !Beam(from,route.A,1),"Island");
            route.Insert(0,At(78,34));
            Check(route.Length(from,out float metres,false) && metres>110,"Bend");
            Check(!Leg(At(-70,-96),Harbor.Berth)&&!Leg(At(-105,35),At(-109,137)),"Quay or spit");
            var fix=new Echo{Fix=V.UnitX*60,Drift=V.UnitX*.5f,Passes=2,Seen=100};
            Check(!fix.Predict(1500,V.Zero,2,out _,out _) && fix.Error(1500)>fix.Error(100),"Stale");
            PlotState packet=new PlotState{Epoch=7,Tick=80,Revision=2};
            var newer=packet;newer.Tick=90;newer.Revision++;
            Check(newer.NewerThan(packet,7)&&!packet.NewerThan(newer,7)&&!newer.NewerThan(default,8),"Packet order");
        }
        static void SounderEvidence()
        {
            var pop=Pool(0);var mate=new Navigator();
            var f=NavHull(At(300,260));
            var fast=NavHull(At(300,260),3);
            Check(Navigator.Inside(f,f.Origin+V.UnitZ*55,64)&&!Navigator.Inside(f,f.Origin+V.UnitZ*55.1f,64),"Range");
            Check(!Navigator.Inside(f,f.Origin+Unit(37)*30,64) && Navigator.Inside(f,f.Origin+Unit(37)*30,84),"Sweep");
            void Ping(Frame hull,int rank=0)
            {
                pop.Advance(hull.Origin,0,0);var s=pop.Groups[4];
                s.Center=At(300+pop.Tick*.008f,300);
                mate.Scan(pop,hull,1,4,rank,4);
            }
            Ping(fast);Check(mate.Display.Cone==38 && !mate.Display.Focus.Live,"Fast width");
            Ping(f);Check(mate.Display.Cone==84 && !mate.Display.Focus.Live,"Deep leak");
            for(int i=0;i<89;i++)Ping(f,4);
            Check(mate.Display.Focus.Progress<100 && mate.Display.Focus.Live,"Early identification");
            Ping(f,4);Check(mate.Display.Focus.Passes==1,"Fish sign");
            for(int i=0;i<510;i++)Ping(f,4);
            Check(mate.Display.Focus.Passes==1,"Parked second pass");
            Ping(NavHull(At(300,275)),4);
            Check(mate.Display.Focus.Passes==2 && mate.Display.Focus.Drift.X>0,"Motion");
            pop.Groups[5].Center=pop.Groups[4].Center;
            Ping(f,4);Ping(f,4);
            Check(mate.Display.Focus.Conflict==1 && mate.Display.B.Live && mate.Display.Selected==0,"Confused tracks");
            mate.Release();
            Check(!mate.Display.Focus.Live && mate.Display.Focus.Passes>0,"Lease reset");
            pop=Pool(3);mate=new Navigator();
            for(int i=0;i<90;i++)Ping(f);
            var members=new FishSample[32];
            int n=pop.Query(4,pop.Tick,members,out _);float maxDepth=0;
            for(int i=0;i<n;i++)if(members[i].Depth<=12)maxDepth=Math.Max(maxDepth,members[i].Depth);
            Check(mate.Display.Focus.Layer<=25 && mate.Display.Focus.Lower<=120 &&
                Math.Abs(mate.Display.Focus.Lower*.1f-maxDepth)<.051f && mate.Display.Focus.Passes==1,"Mixed depth disclosure");
        }
        // Test-only moving edge. The real 1.1 solver will supply a retained sample mask.
        static int Pocket(Population pool,long op,float edge,float speed,float reach=5,int id=4)
        {
            var samples=new FishSample[32];
            int n=pool.Query(id,pool.Tick,samples,out var view);
            uint bits=0;
            for(int i=0;i<n;i++)
            {
                var q=samples[i];
                if(q.Point.X-view.Center.X<=edge+speed*pool.Tick*.02f && q.Depth<=reach)bits|=1u<<q.Index;
            }
            pool.Reserve(op,id,pool.Tick,bits,12);
            return pool.Close(op,true);
        }
        static void PocketLedger()
        {
            var p=Pool();var s=p.Groups[4];
            Check(p.Reserve(1,4,0,1,1)==1 && p.Reserve(2,4,0,2,1)==2,"Rod rights");
            Check(Pocket(p,3,50,0)==8 && Pocket(p,3,50,0)==0 && s.Stock==2,"Net race");
            Check(p.Close(1,false)==1 && p.Close(1,false)==0 && p.Close(2,true)==1 && s.Available==1 &&
                s.Stock+p.Captured==10,"Abandoned rod");
            Check(Pocket(Pool(0),1,20,0)==0 && Pocket(Pool(4),1,20,0)==4 && Pocket(Pool(22,22),1,20,0)==12,"Layer or cap");
            var mixed=Pool();var sample=new FishSample[32];
            mixed.Query(4,0,sample,out _);var first=sample[0];
            mixed.Advance(V.Zero,0,0);mixed.Query(4,1,sample,out _);
            Check(first.Index==sample[0].Index && V.Distance(first.Point,sample[0].Point)<.2f &&
                mixed.Query(4,0,sample,out _)==0,"Sample continuity");
            int part=Pocket(mixed,4,0,3);
            Check(part>0&&part<10,"Partial closure");
            var dive=Pool();
            for(int i=0;i<100;i++)dive.Advance(dive.Groups[4].Center,1,11);
            Check(Pocket(dive,4,20,0)==0 && dive.Groups[4].Feeding==0,"Dive");
            for(int i=0;i<600;i++)dive.Advance(V.Zero,0,0);
            Check(dive.Groups[4].Feeding>0,"Quiet recovery");
        }
        // Markers: quick clicks, bending a leg, removing one, reaching one, and the reason given when a button can't work.
        static void ChartMarkers()
        {
            var w=new Watch();w.Join(1);w.EnableGrounds(83);
            var keys=new Command[6];var f=NavHull(At(300,263)); // The boat, in open water.
            w.Crew[0].Board(Deck.Stations[1].Point);keys[0].Panel=1;w.Tick(keys,f,f,sea);
            var seen=w.Mate.Display;int sent=0; // The chart as the player still sees it, and changes made since.
            bool Ask(Plot a,int i,V p)=>w.PlotRequest(1,a,i,p,seen.Revision+sent++,seen.Lease,0,f);
            Check(Ask(Plot.Add,0,At(300,330)) && Ask(Plot.Add,0,At(400,330)) && Ask(Plot.Insert,1,At(350,400)),"quick clicks");
            var r=w.Mate.Display.Route;
            Check(r.Count==3 && r.A.X==300 && r.B.X==350 && r.C.X==400,"bent leg");
            var own=seen.Route;own.Change(Plot.Add,0,r.A);own.Change(Plot.Add,0,r.C);own.Change(Plot.Insert,1,r.B);
            Check(own.Equals(r),"the player's copy matches");
            Check(Ask(Plot.Drop,0,default) && !Ask(Plot.Drop,2,default) && w.Mate.Display.Route.A.X==350,"removed one");
            f=NavHull(At(350,400-Navigator.Near-2));w.Tick(keys,f,f,sea);Check(w.Mate.Display.Route.Count==2,"not there yet");
            f=NavHull(At(350,400-Navigator.Near+2));w.Tick(keys,f,f,sea);Check(w.Mate.Display.Route.Count==1,"reached");

            // A marker that leads around land stays until the boat is round it.
            V bend=At(78,34),past=At(120,-16),shy=default; // shy: near the bend, with land still in the way.
            for(int i=0;i<360;i+=5)
            {
                V p=bend+Unit(i)*15;
                if(Leg(p,bend) && !Leg(p,past)){shy=p;break;}
            }
            Check(shy!=default,"blocked spot");
            var pop=Pool();var mate=new Navigator();mate.Display.Route=new Course{A=bend,B=past,Count=2};
            mate.Scan(pop,NavHull(shy),0,0,0,0);Check(mate.Display.Route.Count==2,"bend kept");
            mate.Scan(pop,NavHull(bend),0,0,0,0);Check(mate.Display.Route.Count==1,"bend reached");

            var s=new PlotState{Tick=100};
            Check(Plotter.Why(Plot.Add,s,f)==null && Plotter.Why(Plot.Remove,s,f)!=null && Plotter.Why(Plot.Clear,s,f)!=null &&
                Plotter.Why(Plot.Mark,s,f)!=null && Plotter.Why(Plot.Lead,s,f)!=null && Plotter.Why(Plot.Home,s,f)==null,"empty chart");
            s.Route.Change(Plot.Home,0,default);Check(Plotter.Why(Plot.Home,s,f)!=null,"home twice");
            while(s.Route.Count<5)s.Route.Change(Plot.Add,0,At(300,300));
            Check(Plotter.Why(Plot.Add,s,f)!=null,"full");
            s.A=new Echo{Number=1,Fix=f.Origin+V.UnitZ*20,Progress=100,Passes=1,Seen=100};
            Check(Plotter.Why(Plot.Mark,s,f)==null && Plotter.Why(Plot.Lead,s,f)!=null,"one look");

            var chart=new Plotter(new byte[48*60*44]){Center=At(300,300),Zoom=1};
            var road=new Course{Count=2,A=At(300,340),B=At(380,340)};
            Check(chart.PickLeg(road,At(300,260),Plotter.MidX+3,Plotter.MidY)==0 && chart.PickLeg(road,At(300,260),Plotter.MidX+40,Plotter.MidY-43)==1 &&
                chart.PickLeg(road,At(300,260),Plotter.MidX+40,Plotter.MidY)==-1,"leg under the mouse");
            Check(Plotter.ToolAt(30,650)==ChartTool.Home && Plotter.ToolAt(300,300)==ChartTool.None,"buttons");
            // Dragging the chart draws only the new strip. It must match a chart drawn from nothing.
            var plan=new PlotState();
            foreach(var step in new[]{At(0,0),At(40,-25),At(-90,13),At(7,60),At(0,0)})
            {chart.Center=At(300,300)+step;chart.Draw(f,plan,600,false,0,0);}
            var fresh=new Plotter(new byte[48*60*44]){Center=At(300,300),Zoom=1};fresh.Draw(f,plan,600,false,0,0);
            Check(((ReadOnlySpan<byte>)chart.Pixels).SequenceEqual(fresh.Pixels),"dragged chart");
        }
        // A guest's quick changes, with an answer from the host only every few steps.
        static void ChartQueue()
        {
            var host=new Navigator();var f=NavHull(At(300,263));var pop=Pool();
            void Scan(Frame at,ulong who){pop.Advance(V.Zero,0,0);host.Scan(pop,at,who,0,0,0);}
            Scan(f,1);
            var queue=new PlotQueue();var view=host.Display; // view: the host's chart as the guest last got it.
            float now=0;bool under=false;ChartOrder next=default; // under: next is on its way to the host.
            void Ask(Plot a,int i=0,V p=default)=>queue.Add(new ChartOrder{Action=a,Index=i,Point=p},view);
            void Send(){if(queue.Next(view,now,out var o)){next=o;under=true;}}
            bool Land(){under=false;return host.Edit(next.Action,next.Index,next.Point,view.Revision,view.Lease,next.Number,f);}
            void Settle(){for(int i=0;i<12;i++){Send();if(under)Land();view=host.Display;now+=.1f;}}
            V a=At(300,330),b=At(400,330),c=At(350,400);
            Ask(Plot.Add,0,a);Ask(Plot.Add,0,b);Ask(Plot.Insert,1,c);
            Check(queue.Show(view).Route.Count==3 && view.Route.Count==0,"shown at once");
            Settle();
            Check(view.Route.Count==3 && view.Route.B==c && queue.Show(view).Route.Equals(view.Route),"quick changes in order");
            // Marker 1 is reached while a change that names a marker is under way. It must not hit another one.
            Ask(Plot.Drop,1);Ask(Plot.Drop,0);Ask(Plot.Add,0,a);Send();
            Scan(NavHull(a),1);Check(host.Display.Route.Count==2 && !Land(),"reached first");
            view=host.Display;Settle();
            Check(view.Route.Count==3 && view.Route.A==c && view.Route.B==b && view.Route.C==a,"later marker kept, new one sent");
            // The same for a change that doesn't name one. It is sent again.
            Ask(Plot.Add,0,b);Send();Scan(NavHull(c),1);Check(!Land(),"turned down");
            view=host.Display;Settle();Check(view.Route.Count==3 && view.Route.C==b,"sent again");
            Ask(Plot.Clear);Check(queue.Show(view).Route.Count==0,"clear shown at once");
            Ask(Plot.Add,0,a);Settle();Check(view.Route.Count==1 && view.Route.A==a,"clear, then a marker");
            // Undo a marker just added while the boat reaches two. It must not take the last one of the old route.
            Ask(Plot.Clear);Ask(Plot.Add,0,a);Ask(Plot.Add,0,b);Ask(Plot.Add,0,c);Settle();
            Ask(Plot.Add,0,At(300,400));Ask(Plot.Remove);Send();
            Scan(NavHull(a),1);Scan(NavHull(b),1);Check(!Land() && host.Display.Route.Count==1,"reached two");
            view=host.Display;Settle();Check(view.Route.A==c,"undo spared the old marker");
            // Meet fish and mark fish show before the answer, so what follows is about the new route.
            var seen=view;seen.A=new Echo{Number=7,Fix=b};seen.Selected=0; // A fish on the sonar.
            Ask(Plot.Lead);Ask(Plot.Add,0,a);var plan=queue.Show(seen);
            Check(plan.Route.Count==2 && plan.Route.A==b && plan.Route.B==a,"old route gone at once");
            queue.Clear();queue.Add(new ChartOrder{Action=Plot.Mark,Number=7},seen);plan=queue.Show(seen);
            Check(plan.MarkNumber==7 && plan.Mark==b,"mark shown at once");queue.Clear();
            // Closing waits for this: every change answered.
            Ask(Plot.Clear);Ask(Plot.Add,0,a);Send();Check(Land() && queue.Waiting,"second still waiting");
            view=host.Display;Send();Check(under && Land() && queue.Waiting,"second under way");
            view=host.Display;Send();Check(!queue.Waiting && view.Route.Count==1 && view.Route.A==a,"both kept");
            // No answer, and someone else at the chart.
            Ask(Plot.Add,0,b);Send();under=false;now+=PlotQueue.Patience;Send();
            Check(!under && queue.GaveUp && !queue.Waiting && queue.Show(view).Route.Count==1,"gave up");
            Ask(Plot.Add,0,b);Scan(f,2);view=host.Display;Send();
            Check(!under && queue.Show(view).Route.Count==1,"lost the chart");
        }
        // The sonar runs for whoever drives while the chart table is empty, with their own training. The table comes first.
        static void HelmSonar()
        {
            foreach(Boat boat in new[]{Boat.TinMinnow,Boat.BlueHeron,Boat.Northbound})
            {
                try
                {
                    Deck.Use(boat);
                    var w=new Watch();w.Join(1);w.Join(2);w.EnableGrounds(83);
                    var keys=new Command[6];var s=w.Grounds.Groups[4];s.Start(18,18);s.Center=At(300,300);
                    var f=NavHull(At(300,263)); // A school 37 m ahead of the bow.
                    void Tick(int n){for(int i=0;i<n;i++)w.Tick(keys,f,f,sea);}
                    Tick(200);Check(w.Mate.Display.Focus.Number==0,"nobody at the wheel or the table");
                    w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,f);Check(w.Pilot==1,"driving");
                    Tick(200);var d=w.Mate.Display;
                    Check(d.Focus.Number>0 && d.Focus.Progress==100 && w.Readings.Navigator==0,boat+" fish at the wheel");
                    int cone=d.Cone;
                    Check(!w.PlotRequest(1,Plot.Add,0,At(300,330),d.Revision,d.Lease,0,f),"the chart is still changed only at its table");
                    w.Duties[0]=new Duty(new Training());w.Duties[0].Skills.Pick[1]=1;w.Duties[0].Skills.Rank[1]=2;
                    Tick(1);Check(w.Mate.Display.Cone>cone,"the driver's own training");
                    // Someone sits down at the table and takes over the sonar. The driver still gets the same picture.
                    V table=Array.Find(Deck.Stations,x=>x.Kind==Fixture.Chart).Point;
                    for(int i=0;i<49;i++)
                    {
                        w.Crew[1].Board(table+new V(i%7-3,0,i/7-3)*.2f); // Close by, where the table is the nearest thing to use.
                        if(Deck.Nearby(w.Crew[1].Pos,w.Crew[1].Mode,w.Cargo)==Fixture.Chart)break;
                    }
                    int lease=d.Lease;   // Goes up with each new owner, so an order meant for the last one is refused.
                    keys[1].Panel=1;Tick(1);d=w.Mate.Display;
                    Check(w.Readings.Navigator==2 && d.Focus.Progress==100 && d.Lease!=lease,boat+" the table keeps the driver's find");
                    Tick(200);d=w.Mate.Display;
                    Check(w.Readings.Navigator==2 && d.Cone==cone && d.Focus.Progress==100,boat+" table first");
                    Check(w.PlotRequest(2,Plot.Mark,0,default,d.Revision,d.Lease,d.Focus.Number,f),"mark from the table");
                    keys[1].Panel=0;Tick(1);
                    Check(w.Readings.Navigator==0 && w.Mate.Display.Cone>cone && w.Mate.Display.MarkNumber>0 && w.Mate.Display.Focus.Progress==100,"back to the driver, mark kept");
                    // Both gone: the sonar stops.
                    w.Act(0,ActionKey.Use,f);Tick(1);
                    Check(w.Pilot==0 && w.Mate.Display.Focus.Progress==0,"wheel left");
                    // A driver with Fish Sign needs 120 ticks instead of 150. The find stays with someone who would need longer.
                    w.Duties[0].Skills.Pick[1]=0;w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,f);Tick(125);
                    keys[1].Panel=1;Tick(1);
                    Check(w.Pilot==1 && w.Readings.Navigator==2 && w.Mate.Display.Focus.Progress==100,boat+" quick find kept");
                }
                finally{Deck.Use(Boat.TinMinnow);}
            }
        }
        static void DynamicRail()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.EnableGrounds(83);
            var keys=new Command[6];var pop=w.Grounds;var s=pop.Groups[4];
            s.Start(18,18);s.Center=At(300,300);
            var f=NavHull(At(300,263));
            void Tick()=>w.Tick(keys,f,f,sea);
            for(int i=0;i<2;i++){w.Crew[i].Board(Deck.Stations[1].Point);keys[i].Panel=1;}
            for(int i=0;i<150;i++)Tick();
            var d=w.Mate.Display;
            bool Mark(ulong who)=>w.PlotRequest(who,Plot.Mark,0,default,d.Revision,d.Lease,d.Focus.Number,f);
            Check(w.Readings.Navigator==1 && !Mark(2)&&Mark(1)&&!Mark(1),"Mark lease");
            var saved=w.Mate.Display.Mark;
            keys[0].Panel=0;Tick();Check(!Mark(1)&&w.Readings.Navigator==2&&w.Readings.Confidence==100,"Seat migration");
            keys[1].Panel=0;
            f=NavHull(s.Center+At(13,1.5f));
            for(int i=0;i<2;i++){w.Crew[i].Board(Deck.Casting(0));keys[i].Yaw=w.Crew[i].Yaw=-90;}
            bool Ask(ulong id,FishAction a)=>w.FishRequest(id,a,0,w.Fishing.A.Revision,f);
            Check(Ask(1,FishAction.Take)&&Ask(1,FishAction.Cast),"Cast");
            for(int i=0;i<300 && w.Fishing.A.Phase==RodPhase.Waiting;i++)Tick();
            Check(s.Available==17 && Ask(1,FishAction.Strike) && Ask(2,FishAction.Take)&&Ask(1,FishAction.Accept),"Handoff");
            s.Center=At(1100,1100);pop.Project(ref w.Fishing,f.Origin);
            Check(pop.Slot(4)==-1,"Culling");
            for(int i=0;i<1300 && w.Fishing.A.Phase==RodPhase.Fighting;i++)
            {keys[1].Keys=w.Fishing.A.Surge?Buttons.Ease:Buttons.Reel;Tick();}
            Check(Ask(2,FishAction.Lift),"Lift");
            for(int i=0;i<53;i++)Tick();
            Check(Ask(1,FishAction.GrabFish),"Grab");
            w.Crew[0].Board(At(-.81f,-.35f));w.Act(0,ActionKey.OpenIce,f);
            Check(Ask(1,FishAction.Deposit)&&!Ask(1,FishAction.Deposit)&&s.Stock==17&&s.Available==17 &&
                w.Fishing.Hold.Total==1 && w.Mate.Display.Mark==saved,"Source or duplicate");
            w.Reset();Check(w.Mate==null&&w.Grounds==null,"Rollover");
        }
        static void CompoundClaims()
        {
            var w=new Watch();w.EnableGrounds(83);
            var f=NavHull(At(400,400));var keys=new Command[6];
            var pop=w.Grounds;
            for(int j=0;j<2;j++)
            {
                var s=pop.Groups[1+j];s.Start(j==0?10:22,j==0?10:22);
                s.Center=At(j==0?387:413,397);s.Velocity=V.Zero;
            }
            for(int j=0;j<6;j++)
            {
                ulong who=(ulong)j+1;
                w.Join(who);w.Crew[j].Board(Deck.Casting(j));
                keys[j].Yaw=w.Crew[j].Yaw=j<3?-90:90;
                bool Do(FishAction action)=>w.FishRequest(who,action,j,w.Fishing.At(j).Revision,f);
                Check(Do(FishAction.Take)&&Do(FishAction.Cast),"Six casts");
            }
            for(int j=0;j<185;j++)w.Tick(keys,f,f,sea);
            for(int j=0;j<6;j++)Check(w.Fishing.At(j).Phase==RodPhase.Dip,"Missing bite "+j+" "+w.Fishing.At(j).Phase);
            w.Leave(1);
            Check(pop.Groups[1].Available==7 && w.Fishing.A.Owner==0,"Parked claim");
            Check(Pocket(pop,1000,80,0,5,1)==7 && Pocket(pop,1000,80,0,5,1)==0,"Concurrent set");
            for(int j=0;j<200;j++)w.Tick(keys,f,f,sea);
            Check(pop.Groups[1].Available==3 && pop.Groups[2].Available==22 &&
                pop.Captured==7 && pop.Releases==6,"Six releases");
        }
        static void ChartGeometry()
        {
            var chart=new Plotter(new byte[48*60*44]);
            foreach(float zoom in new[]{.18f,1.8f,9})
            foreach(int width in new[]{1280,1920,3440})
            foreach(float pref in new[]{.9f,1f,1.24f})
            {
                int height=width==1280?720:width==1920?1080:1440;
                float scale=Plotter.Fit(width,height,pref);
                Check(Plotter.W*scale<=width && Plotter.H*scale<=height,"HUD overflow");
                chart.Zoom=zoom;
                float x=width/2+94*scale,y=height/2-45*scale;
                V p=chart.World(Plotter.W*.5f+(x-width*.5f)/scale,Plotter.H*.5f-(y-height*.5f)/scale);
                Check(Inlet.Range(p,chart.World(694,395))<.01f,"Hit test");
            }
        }
    }
}
