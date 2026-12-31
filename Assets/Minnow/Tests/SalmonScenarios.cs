using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Sockeye salmon in The Sounding. Guide: Docs/Fish-Places.md.
    public static partial class Scenarios
    {
        static readonly V Away=new V(9000,0,9000); // A boat too far off to scare any school.
        // Runs a test in The Sounding and always goes back to the region before.
        static void InSounding(Action test)
        {
            var before=Region.Now.Id;
            try{Region.Use(RegionId.TheSounding);test();}finally{Region.Use(before);}
        }
        // Lets time pass until a school of salmon has just stopped swimming.
        static void NextRest(Population day,Population.School school)
        {
            for(bool swam=false;;)
            {
                day.Advance(Away,0,0);
                bool swims=school.Velocity.Length()>.5f;
                if(swam && !swims)return;
                swam=swims;
            }
        }
        // A day of salmon: waves over deep water, away from every other school, that are gone one after the other at the closed water.
        static void SalmonDay()=>InSounding(()=>
        {
            var map=SoundingMap.Map;
            Check((byte)SalmonRun.Kind==(byte)MarketFish.Salmon && map.Depth(SalmonRun.Stream)<9,"the stream runs out over the mud");
            for(int seed=0;seed<12;seed++)
            {
                var w=new Watch();w.StartTrip(seed);w.EnableGrounds(seed);
                var all=w.Grounds.Groups.Skip(1).ToArray();var salmon=all.Where(s=>s.Species==SalmonRun.Kind).ToArray();
                Check(salmon.Length==SalmonRun.Waves,"waves");
                var gone=new int[salmon.Length]; // Tick each school reached the closed water, 0 while it has not.
                for(int tick=1;tick<=Harbor.DayTicks;tick++)
                {
                    w.Grounds.Advance(Away,0,0);
                    for(int i=0;i<salmon.Length;i++)if(gone[i]==0 && salmon[i].Available==0)gone[i]=tick;
                    if(tick%500!=0)continue;
                    foreach(var s in salmon.Where(s=>s.Available>0))
                    {
                        Check(Inlet.Range(s.Center,SalmonRun.Stream)>SalmonRun.Closed-1,"fish to catch in closed water");
                        Check(map.Depth(s.Center)>20 && map.Clearance(s.Center)>20,$"no room for a net at {ChartedWater.EN(s.Center)}");
                    }
                    foreach(var s in all.Where(s=>!s.Bottom && s.Available>0))
                        Check((Banks.Kind(s.Center)==SalmonRun.Kind)==(s.Species==SalmonRun.Kind),$"guests see the wrong fish at {ChartedWater.EN(s.Center)}");
                }
                // The first is lost to a crew that comes late, and some are left at the end of the day.
                Check(gone[0]>6*3000 && gone[0]<13*3000,"the first wave is gone after "+gone[0]/3000f+" minutes");
                Check(gone.Count(t=>t>0) is >=3 and <=5,"waves gone in a day: "+string.Join(" ",gone));
                for(int i=1;i<gone.Length;i++)Check(gone[i]==0 || gone[i]>gone[i-1],"waves out of order");
            }
            // The chart names the closed water only while it is in view.
            var cover=new byte[48*60*44];Array.Fill(cover,(byte)255); // Letters as solid blocks, so that any label shows.
            int Red(V middle) // Orange pixels on a chart with this middle.
            {
                var chart=new Plotter(cover){Center=middle,Zoom=1};chart.Draw(new Frame(middle,default,default,default,default),new PlotState(),600,false,0,0);
                int n=0;
                for(int y=84;y<550;y++)for(int x=22;x<730;x++)
                {
                    int i=4*((Plotter.H-1-y)*Plotter.W+x);
                    if(chart.Pixels[i]>200 && chart.Pixels[i+1] is >80 and <150 && chart.Pixels[i+2]<120)n++;
                }
                return n;
            }
            V beyond=SalmonRun.Stream-V.UnitX*(SalmonRun.Closed+400); // The circle ends about 45 m outside the chart's edge.
            int near=Red(SalmonRun.Stream-V.UnitX*400),far=Red(beyond); // Seen, and not.
            Check(near>0 && far==0,$"closed water on the chart: {near} orange pixels in view, {far} out of view");
            // Rods do not take them.
            var day=map.Open(3);
            Check(day.Patch(day.Groups.First(s=>s.Species==SalmonRun.Kind).Center)<0,"salmon on a rod");
        });
        // Tin Minnow's ring net round a school that rests: from the ring to sold boxes, and the school waits while the net shuts.
        static void SalmonNet()=>InSounding(()=>
        {
            var b=new NetBoat(kind:SalmonRun.Kind);b.W.IceOpen=true;
            var school=b.W.Grounds.Groups.First(g=>g.Species==SalmonRun.Kind);
            b.Ring();b.Step();
            var at=school.Center;int ringed=b.Kit.InRing;
            Check(ringed>=8,"salmon in the ring "+ringed);
            b.Pull=true;b.Until(()=>b.Kit.Phase==HaulPhase.Gathering,6000,"bottom shut");
            Check(V.Distance(at,school.Center)<1.2f,"the school swam through the net");
            b.Until(()=>b.Kit.Phase==HaulPhase.Pocket,6000,"pocket alongside");b.Pull=false;b.Step();
            Check(b.Order(NetOrder.Release),"let go of the winch");
            int caught=b.Kit.Count(Berth.Pocket);
            Check(caught>=6 && b.Kit.All.All(f=>f.Kind==MarketFish.Salmon),"salmon in the pocket "+caught);
            var seen=HaulState.Read(HaulState.From(b.Kit,1,0).Write()); // What a guest gets.
            Check(seen.Pocket==caught && seen.PocketHerring==0,"a guest sees the wrong fish");
            var books=new CommercialHold(1,6);
            for(int guard=0;b.Kit.All.Count>0 && guard<40;guard++)
            {
                if(b.Kit.Count(Berth.Pocket)>0 && b.Kit.Count(Berth.Well)<=4)b.ScoopOne();
                b.Stand(1,WellFeet);Check(b.Kit.Request(2,HaulAct.Take),"an armful");b.Step();
                b.Stand(1,ChestFeet);Check(b.Kit.Request(2,HaulAct.Ice),"ice");
                b.Kit.Stow(box=>books.Transfer(1,books.Revision,b.W.Fishing.Hold.Clock,0,box),b.Kit.Count(Berth.Pocket)+b.Kit.Count(Berth.Well)+b.Kit.Count(Berth.Scoop)==0);
            }
            Check(b.Kit.Big==caught && b.Kit.Herring==0 && books.Aboard==caught && books.Items.All(f=>f.Kind==MarketFish.Salmon && f.Grams==NetHaul.Weigh(f.Kind,f.Size)),"every salmon boxed");
            Check(books.Batches(b.W.Fishing.Hold.Clock).Sum(x=>x.Cents)==books.Items.Sum(f=>FishMark.Worth(CommercialHold.Price(MarketFish.Salmon),f.Size)),"price");
            at=school.Center;for(int k=0;k<10000;k++)b.W.Grounds.Advance(Away,0,0);
            Check(V.Distance(at,school.Center)>50,"the rest of the school goes on");
            // A ring that is well off to one side of a school that rests draws it in.
            b=new NetBoat(84,kind:SalmonRun.Kind);school=b.W.Grounds.Groups.First(g=>g.Species==SalmonRun.Kind);
            b.Hull=new Frame(school.Center+new V(19,.8f,12),System.Numerics.Quaternion.Identity,V.Zero,V.Zero,school.Center);
            Check(b.Order(NetOrder.Claim),"take winch");b.Pull=true;b.Until(()=>b.Rig.MarkerReady,6000,"back to the marker");
            Check(b.Kit.Netted>=10,"salmon in a ring beside the school "+b.Kit.Netted);
            // But never so far from its way that guests see another fish, and it still ends at the closed water.
            var day=SoundingMap.Map.Open(3);var run=day.Groups.First(g=>g.Species==SalmonRun.Kind);at=run.Center;
            for(int n=0;n<5000;n++){day.Advance(Away,0,0);NetHaul.Draw(day,run.Id,V.UnitZ*15);}
            float off=V.Distance(at,run.Center);
            Check(off>19 && off<21 && Banks.Kind(run.Center)==SalmonRun.Kind,"drawn off its way "+off);
            for(int n=0;n<Harbor.DayTicks && run.Available>0;n++)
            {
                day.Advance(Away,0,0);
                Check(run.Available==0 || Inlet.Range(run.Center,SalmonRun.Stream)>=SalmonRun.Closed && Banks.Kind(run.Center)==SalmonRun.Kind,"a drawn school in closed water or unseen");
            }
            Check(run.Available==0,"a drawn school never ends");
            // Nor does a net draw one that rests beside the closed water into it.
            day=SoundingMap.Map.Open(3);run=day.Groups.First(g=>g.Species==SalmonRun.Kind);
            for(int n=0;n<Harbor.DayTicks && Inlet.Range(run.Center,SalmonRun.Stream)>SalmonRun.Closed+5;n++)day.Advance(Away,0,0);
            for(int n=0;n<3000;n++)
            {
                day.Advance(Away,0,0);NetHaul.Draw(day,run.Id,V.Normalize(SalmonRun.Stream-run.Center)*15);
                Check(run.Available>0 && Inlet.Range(run.Center,SalmonRun.Stream)>SalmonRun.Closed,"a net draws salmon into closed water "+Inlet.Range(run.Center,SalmonRun.Stream));
            }
            for(int n=0;n<Harbor.DayTicks && run.Available>0;n++)day.Advance(Away,0,0);
            Check(run.Available==0,"a school held at the line never ends");
            // Nor one that is already as far off its way as it may go, whichever way it is pulled along that limit.
            V back=V.Normalize(ChartedWater.P(1050,1000)-SalmonRun.Stream),side=new V(-back.Z,0,back.X); // Back along the last leg of the way, and across it.
            for(int turn=0;turn<720;turn++) // Half degrees: the way it is pulled.
            {
                day=SoundingMap.Map.Open(3);run=day.Groups.First(g=>g.Species==SalmonRun.Kind);
                run.den=run.driven=back*16+side*12;run.Center=SalmonRun.Stream+back*456.8441f+side*12;run.penned=day.Tick; // 20 m off, and a millimetre or two outside the line.
                for(int n=0;n<20;n++)
                {
                    day.Advance(Away,0,0);NetHaul.Draw(day,run.Id,Soundings.Unit(turn*.5f)*15);
                    float range=Inlet.Range(run.Center,SalmonRun.Stream); // Metres from the stream.
                    Check(range>SalmonRun.Closed && run.driven.Length()<SalmonRun.Aside+.001f,$"pulled {turn/2f} degrees, {range} m from the stream and {run.driven.Length()} m off its way");
                }
            }
        });
        // The Blue Heron's ring net takes them.
        static void SalmonHeron()=>InSounding(()=>OnHeron(()=>
        {
            var t=new HeronTrip(1);
            var school=t.W.Grounds.Groups.First(g=>g.Species==SalmonRun.Kind);
            NextRest(t.W.Grounds,school);
            Check(t.Haul(school.Id)>=2 && t.W.Grounds.Captured>=8 && school.Capacity-school.Stock==t.W.Grounds.Captured,"salmon in her ring net "+t.W.Grounds.Captured);
            Check(!CatchPlan.All.Any(p=>p.Fish==MarketFish.Salmon && p.Ready(x=>x==Installation.LineKit)),"salmon without a net");
        }));
    }
}
