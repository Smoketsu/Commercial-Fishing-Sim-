using System;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Size and freshness of a caught fish. Guide: Docs/Fish-Size.md.
    public static partial class Scenarios
    {
        static void FishSizes()
        {
            var sizes=Enumerable.Range(0,20000).Select(i=>FishMark.ScaleOf(FishMark.Roll(i/32,i%32))).ToArray(); // Sizes of the fish of many schools.
            Check(sizes.Min()>=.5f && sizes.Max()<=1.5f && FishMark.ScaleOf(0)==.5f && FishMark.ScaleOf(FishMark.Steps)==1.5f && FishMark.ScaleOf(FishMark.Usual)==1,"half to one and a half");
            double Share(Func<float,bool> of)=>sizes.Count(of)/(double)sizes.Length;
            Check(Math.Abs(sizes.Average()-1)<.01 && Share(s=>s>.8f && s<1.2f)>.6 && Share(s=>s<.6f || s>1.4f) is >.005 and <.06,$"most near the usual size: {sizes.Average():F3} {Share(s=>s>.8f && s<1.2f):F2} {Share(s=>s<.6f || s>1.4f):F3}");
            Check(NetHaul.Weigh(MarketFish.Mackerel,40)==FishMark.Grams(380,40) && FishMark.Grams(1000,FishMark.Steps)==3375,"a longer fish is heavier");
            for(int size=0;size<=FishMark.Steps;size++)for(int fresh=0;fresh<=100;fresh++)
            {
                var m=new FishMark(new FishMark(size,fresh).Bits);
                Check(m.Size==size && m.Fresh==fresh && m.Bits!=65535,"two bytes hold both");
            }
        }
        static void FishFreshness()
        {
            // The percentage agrees with what the buyer pays, on both sides of every limit.
            foreach(int age in new[]{0,11999,12000,23999,24000,60000})
            {
                var item=new CargoItem(1,0,1,1,MarketFish.Mackerel,100,380,Custody.Table);
                int grade=FishMark.GradeAt(100,-1,100+age);
                Check(item.Cents(100+age,Prices.Now)==item.Fresh(Prices.Now)*FishMark.Percent(grade)/100 && FishMark.Percent(grade)==(age>=24000?50:age>=12000?80:100),"pay at "+age);
                Check(new FishMark(0,FishMark.FreshAt(100,-1,100+age)).Grade==grade && FishMark.FreshOf(age)>50==age<12000,$"{FishMark.FreshOf(age)}% at {age}");
            }
            Check(FishMark.FreshAt(-1,-1,50000)==100 && FishMark.FreshAt(100,200,50000)==100 && FishMark.FreshOf(6000)==75 && FishMark.FreshOf(24000)==0,"in the water or on ice it stays fresh");
            Check(new FishMark(FishMark.Usual,100).Label(MarketFish.Mackerel)=="32 mackerel · 36 cm · 100% · $16" && new FishMark(FishMark.Steps,43).Label(MarketFish.Cod)=="3 trophy cod · 108 cm · 43% · $324","over a fish");
            Check(FishMark.Label(MarketFish.Herring,new[]{new FishMark(0,90),new FishMark(FishMark.Steps,43)})=="400 herring · 13-39 cm · 43%","over an armful");
        }
        // A longer fish pays more, a trophy pays double, and books from before price went by size keep their amounts.
        static void FishPrices()
        {
            const int usual=1600; // Cents for a piece of mackerel of the usual size.
            Check(FishMark.Worth(2500,0,1)==1250 && FishMark.Worth(2500,FishMark.Steps,1)==7500 && FishMark.Worth(60000,FishMark.Steps,Prices.Power(MarketFish.Tuna,Prices.Now))==180000,"by length on the first list, and for a tuna, whose number goes by weight");
            Check(FishMark.Worth(usual,-1,3)==usual && FishMark.Worth(usual,FishMark.Usual,3)==usual && FishMark.Worth(usual,0,3)==200 && FishMark.Worth(usual,FishMark.Steps,3)==10800,"price by weight");
            Check(Enumerable.Range(1,FishMark.Steps).All(n=>FishMark.Worth(usual,n,3)>=FishMark.Worth(usual,n-1,3) && FishMark.Worth(usual,n,3)%50==0) &&
                FishMark.Worth(usual,FishMark.Trophy,3)>FishMark.Worth(usual,FishMark.Trophy-1,3)*19/10,"never less for a longer one");
            var near=Enumerable.Range(0,20000).Select(i=>FishMark.Grown(FishMark.Roll(i/32,i%32),FishMark.Near)).ToArray(); // Size numbers of fish by the dock.
            Check(near.Average(n=>FishMark.Worth(usual,n,3)) is >usual*1.15 and <usual*1.3,$"a fifth over the usual price by the dock on average, thanks to the trophies, {near.Average(n=>FishMark.Worth(usual,n,3)):F0} cents");
            // The label, the tub and the books agree on every size and freshness.
            for(int size=0;size<=FishMark.Steps;size++)foreach(int age in new[]{0,FishMark.GradeTicks,2*FishMark.GradeTicks})
            {
                var tub=new CatchHold{Clock=age};tub.Land(0,1,size);
                int cents=new CargoItem(1,0,5,0,MarketFish.Pollock,0,1100,Custody.Table,size:size).Cents(age,Prices.Now);
                Check(tub.CurrentCents==cents && new FishMark(size,FishMark.FreshOf(age)).Label(MarketFish.Pollock).EndsWith("$"+Harbor.Price(cents,false)),$"size {size} after {age}: {tub.CurrentCents} and {cents} cents");
            }

            // Through the hold and a saved company. A cod sold before had no size.
            var box=new[]{0,FishMark.Usual,FishMark.Steps,-1}.Select((size,i)=>new CargoItem(1,i,5,i,MarketFish.Cod,0,NetHaul.Weigh(MarketFish.Cod,Math.Max(0,size)),Custody.Box,0,0,i==1,false,size)).ToArray();
            var hold=new CommercialHold(1,6);
            Check(hold.Transfer(1,0,0,0,box) && hold.Batches(0)[0].Cents==750+7500+40500+6000,"a box of four sizes");
            Check(!new CommercialHold(1,6).Transfer(1,0,0,0,new CargoItem(1,0,5,0,MarketFish.KingCrab,0,2000,Custody.Box,0,0,size:9)),"crab have one price");
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")); // The company's save.
            try
            {
                var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),1);p.Join(Guid.NewGuid(),"A",1);
                Check(p.TestGear(Installation.LineKit,true) && p.Depart(1,p.Book.Revision),"sails "+p.Error);
                var day=RodLoad(2,1);          // Nine rod fish: eight usual ones and a spoiled trophy in the open tub.
                day.Hold.Count=0;day.Hold.Packed&=CatchHold.BoxBits;day.Hold.Land(0,0,FishMark.Steps);day.Hold.Clock=2*FishMark.GradeTicks;
                while(Harbor.DayTicks-p.Left<day.Hold.Clock)p.Tick(default);
                Check(p.TransferCargo(p.Book.Generation,p.HoldRevision,ref day,box),"stowed");
                ReturnToBuyer(p);Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),day),"sold");
                var sold=p.Book.Last;
                Check(sold.Gross==128+548+54 && sold.GradeLossCents==5400,$"${sold.Gross}, and {sold.GradeLossCents} cents lost by the warm fish");
                Check(p.Pay(1,p.Book.Revision,new[]{0}),"paid "+p.Error);
                var back=PortCodec.Load(file).Last;
                Check(back.Gross==sold.Gross && back.GradeLossCents==5400 && back.Items.Select(f=>(f.Size,f.Prepared)).SequenceEqual(box.Select(f=>(f.Size,f.Prepared))),"the same after a reload");
            }
            finally {foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
        }
        // Every school starts well away from the dock, and those far out hold larger fish, which also fight longer.
        static void FishDistance()
        {
            foreach(int seed in Enumerable.Range(1,40))
                foreach(var s in new Population(seed,true).Groups.Skip(1))Check(Inlet.Range(s.Center,Harbor.Berth)>=Population.Quay-(s.Bottom?BottomGround.Width:0),$"{s.Species} {Inlet.Range(s.Center,Harbor.Berth):F0} m from the dock on day {seed}");
            var sea=new Population(83);for(int t=0;t<20000;t++)sea.Advance(Harbor.Berth,0,0);
            Check(sea.Groups.Skip(1).All(s=>Inlet.Range(s.Center,Harbor.Berth)>Population.Quay-25),"they stay out there");
            var moved=new Population(83);moved.Advance(Harbor.Berth,0,0);var still=new Population(83); // One day under way, and the same one before it starts.
            foreach(var s in moved.Groups.Skip(1))s.Center+=V.UnitX*400;
            Check(moved.Groups.Skip(1).All(s=>Enumerable.Range(0,s.Capacity).All(i=>s.Size(i)==still.Groups[s.Id].Size(i))),"size goes by where a school starts, not by where it is first seen");
            float Mean(float metres)=>Enumerable.Range(0,20000).Average(i=>FishMark.ScaleOf(FishMark.Grown(FishMark.Roll(i/32,i%32),metres))); // Mean length against the usual one.
            Check(Math.Abs(Mean(FishMark.Near)-1)<.01 && Mean(600)>1.08f && Mean(FishMark.Remote)>1.15f && Mean(3000)==Mean(FishMark.Remote),$"larger far out: {Mean(200):F2} {Mean(600):F2} {Mean(1000):F2}");
            Check(Enumerable.Range(0,FishMark.Steps+1).All(n=>FishMark.Grown(n,200)==n && FishMark.Grown(n,900)>=n && FishMark.Grown(n,900)<=FishMark.Steps),"never smaller, never past the largest");

            // The same fish on the same rod, small and large, played as the prompt says. Returns seconds to the rail, on average.
            float Fight(int size,bool pollock)
            {
                var hull=Pose(0);int ticks=0; // ticks: of all fights.
                for(int id=1;id<=30;id++)
                {
                    V socket=hull.World(Deck.Socket(0)),point=Fishery.Flat(socket)-V.UnitX*11; // Rod tip, and the fish 11 m off.
                    var r=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Size=size,Pollock=pollock,Point=point,Tension=.26f,Payout=V.Distance(socket,point)};FightState state=default;
                    Check(r.Fish==id && r.Size==size,"number and size share a field");
                    for(int k=0;k<3000 && r.Phase==RodPhase.Fighting;k++,ticks++)
                    {
                        var cmd=new Command{Yaw=-90,Keys=r.Surge?r.Slack>.08f?0:Buttons.Ease:Buttons.Reel,Pitch=r.Surge?0:7+7*MathF.Cos(k*.08f)};
                        FishFight.Step(ref r,ref state,0,hull,cmd,Scenarios.sea,0,pollock?StockKind.Pollock:0,FishMark.ScaleOf(size),atlantic:true,demanding:pollock,company:pollock);
                    }
                    Check(r.Phase==RodPhase.Alongside,$"fish {id} of size {size} lost");
                }
                return ticks/30f*Motor.Dt;
            }
            foreach(bool pollock in new[]{false,true})
            {
                float small=Fight(0,pollock),large=Fight(FishMark.Steps,pollock);
                Console.WriteLine($"      {(pollock?"pollock":"mackerel")}: smallest landed in {small:F1} s, largest in {large:F1} s");
                Check(large>small*1.15f && large<small*2,"a big one fights longer");
            }
        }
        // Each fish in the tub keeps its size, and icing stops its freshness and its price.
        static void FishTub()
        {
            var hold=new CatchHold{Clock=30000};
            hold.Land(30000-24000,0,0);hold.Land(30000-12000,1,FishMark.Steps);hold.Land(29000,0,40);
            const int worth=100+8650+2400; // Cents. The smallest at half of $2. The largest at four fifths of $108, to the next half-dollar. The third at its full price.
            void Same(string when)=>Check(Enumerable.Range(0,3).Select(i=>(hold.Mark(i).Size,hold.Mark(i).Fresh)).SequenceEqual(new[]{(0,0),(FishMark.Steps,50),(40,96)}) && hold.CurrentCents==worth,when);
            Same("in the tub");
            hold.Freeze();hold.Clock+=60000;Same("on ice");
            hold.Latch();hold.Land();
            Check(hold.StoredCents==worth && hold.Mark(0).Size==FishMark.Usual && hold.Mark(0).Fresh==100,"the next box starts clean");
        }
        // Red and olive cod in the Atlantic, more red ones among the small, and one grey kind in Alaska.
        static void FishColours()
        {
            var fish=Enumerable.Range(0,20000).Select(i=>new FishMark(FishMark.Roll(i/32,i%32),100)).ToArray(); // Fish of many schools.
            bool Red(FishMark m)=>m.Tint(MarketFish.Cod,RegionId.GullInlet)!=V.One;
            double Share(bool small)=>fish.Where(m=>m.Size<FishMark.Usual==small).Average(m=>Red(m)?1.0:0);
            Check(fish.Average(m=>Red(m)?1.0:0) is >.25 and <.4 && Share(true)>Share(false)+.1,$"red cod: {Share(true):F2} of the small, {Share(false):F2} of the large");
            Check(fish.Select(m=>m.Tint(MarketFish.Cod,RegionId.IceStrait)).Distinct().Count()==1 && fish.All(m=>m.Tint(MarketFish.Mackerel,RegionId.GullInlet)==V.One),"one kind in Alaska, and mackerel as painted");
            var shades=fish.Select(m=>m.Tint(MarketFish.Halibut,RegionId.GullInlet).X).ToArray(); // Brightness of each halibut.
            Check(shades.Min()>=.6f && shades.Max()<=1.35f && shades.Distinct().Count()>40,"halibut from dark to pale");
        }
        // A thrown fish goes on ageing, so its percentage agrees with the pay when it lands in the ice.
        static void FishAirborne()
        {
            var t=new Trip();var w=t.w;
            t.Hook();t.Reel(0);
            Check(t.Ask(0,FishAction.Lift),"lift");t.Wait(55);
            Check(t.Ask(0,FishAction.GrabFish),"grab");t.Wait(1);
            Check(w.Fishing.A.Fresh>=99,"fresh from the sea");
            Toss(t);w.Fishing.Hold.Clock+=FishMark.GradeTicks;t.Wait(1); // Four minutes pass in the air.
            Check(w.Fishing.A.Phase==RodPhase.Thrown && w.Fishing.A.Fresh is >48 and <=50,$"in the air: {w.Fishing.A.Phase} {w.Fishing.A.Fresh}%");
        }
        // Looking at a fish finds it, and nothing out of reach or behind.
        static void FishLook()
        {
            V eye=new V(0,1.6f,0),nose=new V(-.2f,1.6f,2),tail=new V(.2f,1.6f,2);
            Check(FishMark.Miss(eye,V.UnitZ,nose,tail,3)<.001f && FishMark.Miss(eye,-V.UnitZ,nose,tail,3)<0 && FishMark.Miss(eye,V.UnitZ,nose,tail,1.5f)<0 &&
                Math.Abs(FishMark.Miss(eye,V.UnitZ,nose+V.UnitY,tail+V.UnitY,3)-1)<.001f,"aim");
        }
    }
}
