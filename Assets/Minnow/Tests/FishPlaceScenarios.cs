using System;
using System.IO;
using System.Linq;
using Minnow.Heron;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Every fish lives where it really does, and pollock on the rods. Guide: Docs/Fish-Places.md.
    public static partial class Scenarios
    {
        static void FishPlaces()
        {
            bool Holds(RegionId place,MarketFish fish)=>Region.Of(place).Fish.Contains(fish);
            RegionId[] alaska={RegionId.IceStrait,RegionId.WhiteShelf,RegionId.TheSounding}; // Modelled on Kodiak, Unalaska and Seward.
            var before=Region.Now.Id; // The region to go back to.
            try
            {
                foreach(var place in Region.All)
                {
                    bool north=alaska.Contains(place.Id);
                    Check(!north || !Holds(place.Id,MarketFish.Mackerel) && !Holds(place.Id,MarketFish.JonahCrab),"an Atlantic fish in "+place.Name);
                    Check(north || !Holds(place.Id,MarketFish.KingCrab),"king crab in "+place.Name);
                    Check(!place.Fish.Contains(place.Protected),"a job for a protected fish in "+place.Name);
                    foreach(var plan in CatchPlan.All)Check(Prices.Of(plan.Fish,Prices.Now)>0,"no price for "+plan.Fish);
                    Region.Use(place.Id);
                    for(int seed=0;seed<12;seed++)
                    {
                        var w=new Watch();w.StartTrip(seed);w.EnableGrounds(seed);
                        for(int tick=0;tick<9000;tick++) // Three minutes, so the schools leave the middle of their banks.
                        {
                            if(tick%900==0)foreach(var s in w.Grounds.Groups.Skip(1).Where(s=>!s.Bottom && s.Species!=StockKind.Herring && s.Species!=SalmonRun.Kind && s.Species!=PoleRig.Skipjack && s.Species!=PoleRig.Nehu))
                            {
                                Check(s.Species==(north?StockKind.Pollock:s.Species) && (s.Species==StockKind.Mackerel || s.Species==StockKind.Pollock),$"{s.Species} on the rods in {place.Name}");
                                Check(Banks.Kind(s.Center)==s.Species,$"guests see the wrong fish at {s.Center} in {place.Name}");
                            }
                            w.Grounds.Advance(new V(9000,0,9000),0,0);
                        }
                        if(place.Id==RegionId.GullInlet)
                            Check(w.Grounds.Groups[1].Species==StockKind.Mackerel && w.Grounds.Groups.Count(s=>s.Species==StockKind.Pollock) is >=10 and <=13,"pollock schools in Gull Inlet");
                    }
                }
            }
            finally{Region.Use(before);}
        }
        // Every open region has full schools a long trip away, a straight run there and back leaves time to fish, and the fish are larger.
        static void LongTrips()
        {
            const float sea=5;                      // Speed of a boat under way, metres a second.
            var before=Region.Now.Id;               // The region to go back to.
            try
            {
                foreach(var place in Region.All.Where(r=>r.Open))
                {
                    Region.Use(place.Id);
                    if(Banks.All.Length==0)continue; // Noio Bay has no rod schools.
                    var w=new Watch();w.StartTrip(83);w.EnableGrounds(83);
                    var far=w.Grounds.Groups.Skip(1).Where(s=>s.Rich).ToArray(); // Rod schools a long trip away.
                    Check(far.Length>=4 && far.All(s=>s.Stock==Population.MaxFish && s.Feeders==Population.MaxFish || place.Id==RegionId.BellBank && s.Id==1),$"{far.Length} far schools in {place.Name}");
                    foreach(var s in w.Grounds.Groups.Skip(1))
                        Check(2*Inlet.Range(s.Center,Harbor.Berth)/sea<Harbor.DayTicks*Motor.Dt*.65f,$"no time to fish school {s.Id} of {place.Name}");
                    for(int t=1;t<=34000;t++) // Four turns of the feeding of the other schools, 170 seconds each, while the boat lies still at the berth.
                    {
                        w.Grounds.Advance(Harbor.Berth,0,0);
                        if(t%250==0)foreach(var s in far)Check(s.Feeding==s.Feeders && s.Feeders==s.peak,$"{s.Feeding} of {s.peak} feed in school {s.Id} of {place.Name} after {t/50} s");
                    }
                }
            }
            finally{Region.Use(before);}
            double Pay(float metres)=>Enumerable.Range(0,20000).Average(i=>FishMark.Worth(Prices.Rod(Prices.Now),FishMark.Grown(FishMark.Roll(i/32,i%32),metres),3)); // Mean cents of a rod fish.
            Check(Pay(1000)>Pay(200)*1.6 && Pay(1300)>Pay(200)*1.8 && Pay(1600)>Pay(1000)*1.15,$"a long trip pays {Pay(200):F0}, {Pay(1000):F0} and {Pay(1600):F0} cents a fish");
        }
        // A longline and a net leave out the schools that NetHaul.Near says are too far away. That must never leave out a fish they could have caught.
        static void SchoolsInReach()
        {
            var dice=new Random(7);var fish=new FishSample[Population.MaxFish]; // fish: the free ones of one school.
            foreach(var day in new[]{Population.WithHerring(83),new Population(83,true)})
                for(int t=1;t<=6000;t++)
                {
                    day.Advance(day.Groups[1+t/500].Center,1,8); // A loud boat on a school spreads it out.
                    if(t%100!=0)continue;
                    for(int g=1;g<day.Groups.Length;g++)
                    {
                        int count=day.Query(g,day.Tick,fish,out _);
                        for(int i=0;i<count;i++)
                        {
                            float reach=3+17*(float)dice.NextDouble(); // A hook's reach up to that of a whole ring, metres.
                            V p=fish[i].Point+Soundings.Unit(360*(float)dice.NextDouble())*(reach*.999f); // A hook or a ring that just reaches this fish.
                            Check(NetHaul.Near(day.Groups[g],p,reach),$"a fish of school {g} is left out");
                        }
                    }
                    Check(!NetHaul.Near(day.Groups[2],day.Groups[2].Center+V.UnitX*(day.Groups[2].Spread+21),20),"a far school is searched");
                }
        }
        // A job signed for a fish that has moved goes on for the one that took its place, in a save and in a guest's copy.
        static void FishMovedJobs()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            // Sets a field that the game keeps to itself.
            void Put(object of,string field,object value)=>of.GetType().GetField(field,System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(of,value);
            void Tidy(){foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
            try
            {
                foreach(var (place,was,now) in new[]{(RegionId.IceStrait,MarketFish.Mackerel,MarketFish.Pollock),(RegionId.WhiteShelf,MarketFish.Mackerel,MarketFish.Pollock),
                    (RegionId.GullInlet,MarketFish.KingCrab,MarketFish.JonahCrab),(RegionId.NeedleSound,MarketFish.Halibut,MarketFish.Cod),
                    (RegionId.GullInlet,MarketFish.Halibut,MarketFish.Halibut),(RegionId.WhiteShelf,MarketFish.KingCrab,MarketFish.KingCrab),(RegionId.BellBank,MarketFish.Mackerel,MarketFish.Mackerel)})
                {
                    var p=Open(file);
                    while(p.Book.Trade==null || !p.Book.Continue)Work(p);
                    Check(p.Depart(1,p.Book.Revision),"sails "+p.Error);
                    var c=p.Book.Contract;                  // As the desk wrote it.
                    Put(p.Book,"signed",new Contract(place,was,c.Days,c.Target,c.Weather,ThreatKind.None)); // As an older version signed it.
                    p.Book.Generation++;Put(p.Book.Trade,"CommitId",Guid.NewGuid());PortCodec.Save(file,p.Book);
                    var moved=new Contract(place,now,c.Days,c.Target,c.Weather,ThreatKind.None);
                    p=Open(file);
                    Check(p.Book.Contract.Equals(moved),$"{was} in {place} became {p.Book.Contract.Fish}");
                    Check(PortCodec.ReadReport(PortCodec.Report(p.Book)).Contract.Equals(moved),"a guest sees another job");
                    Check(p.Book.Stage==TripStage.Replay && p.Depart(1,p.Book.Revision),"the day goes on "+p.Error);
                    Tidy();
                }
            }
            finally{Tidy();}
        }
        // Fights 220 pollock from still water. follow: the player does what the prompt says and pumps. Otherwise only the button is held or eased.
        // Returns how many came alongside, and the seconds the usual one of them took.
        static (int Landed,float Usual) Pollock(bool follow,bool atlantic)
        {
            int landed=0;var seconds=new System.Collections.Generic.List<float>(); // Of each fish brought in.
            foreach(int rail in new[]{0,3})
            foreach(float metres in new[]{5f,8f,11f,15f,19f}) // Distance to the fish when it is hooked.
            for(int id=1;id<=22;id++)                         // Fish number, which sets the pattern of its runs.
            {
                var hull=new Frame(new V(0,.8f,0),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
                int sign=rail<3?-1:1;                         // Port is -1.
                var socket=hull.World(Deck.Socket(rail));
                var r=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Pollock=true,Tension=.26f,DepthMm=535,Point=Fishery.Flat(socket)+V.UnitX*(sign*metres)-V.UnitY*.535f};
                r.Payout=V.Distance(socket,r.Point);
                FightState state=default;var guide=new FightGuide();
                var cmd=new Command{Yaw=sign*90,Pitch=10};
                int tick=0;                                   // Since the strike.
                for(;tick<4500 && r.Phase==RodPhase.Fighting;tick++)
                {
                    if(tick%10==0)guide.Observe(r,cmd.Pitch,r.Tension);
                    cmd.Keys=guide.Hint==RodHint.Ease?Buttons.Ease:Buttons.Reel;
                    if(follow)
                    {
                        cmd.Yaw+=guide.Turn*.55f;
                        cmd.Pitch=Math.Clamp(cmd.Pitch+(guide.Hint==RodHint.Raise?-.63f:.63f),0,16);
                    }
                    FishFight.Step(ref r,ref state,rail,hull,cmd,sea,0,StockKind.Pollock,atlantic:atlantic,demanding:true,company:true);
                }
                if(r.Phase!=RodPhase.Alongside)continue;
                Check(r.Pollock,"the fish changed its kind");
                landed++;seconds.Add(tick*Motor.Dt);
            }
            seconds.Sort();return (landed,seconds[seconds.Count/2]);
        }
        static void PollockFight()
        {
            foreach(bool atlantic in new[]{true,false})
            {
                var good=Pollock(true,atlantic);var lazy=Pollock(false,atlantic);
                Console.WriteLine($"Pollock, {(atlantic?"Atlantic":"Alaska")}: guided {good.Landed}/220, usual {good.Usual:F0} s. Button only {lazy.Landed}/220, usual {lazy.Usual:F0} s");
                Check(good.Landed>=210,"the prompt does not land it");
                Check(lazy.Landed<good.Landed && lazy.Usual>3*good.Usual,"holding the button is as good as pumping");
            }
        }
        // The kind of fish follows it from the hook into the tub, and never into the day's books.
        static void PollockTub()
        {
            using var old=new OldPrices();
            var h=default(CatchHold);h.Clock=9;
            for(int box=0;box<6;box++)
            {
                h.Land(0,1);h.Land(0);h.Land(0,7);h.Land(0,2);
                Check(h.Sort(0)==1 && h.Sort(1)==0 && h.Sort(2)==7 && h.Sort(3)==2 && h.Count==4,"mixed tub");
                h.FrozenCents=h.CurrentCents;h.Latch();
                Check(h.InSlot(box)==4 && Enumerable.Range(0,4).All(k=>h.Sort(k)==0) && h.BatchCents(box)==10000,"box "+box);
            }
            Check(h.Total==24 && h.Packed==(h.Packed&CatchHold.BoxBits),"six boxes");
            // The host learns the kind from the school the hook was taken in.
            foreach(var place in new[]{RegionId.GullInlet,RegionId.IceStrait})
                try
                {
                    Region.Use(place);
                    var t=new Trip();t.w.EnableGrounds(5);
                    t.hull=new Frame(t.w.Grounds.Groups[1].Center+new V(11,.8f,0),Quaternion.Identity,V.Zero,V.Zero,V.Zero); // The school lies a cast away.
                    t.Stand(0,0);
                    Check(t.Ask(0,FishAction.Take) && t.Ask(0,FishAction.Cast),"cast");
                    for(int k=0;k<400 && t.w.Fishing.A.Phase==RodPhase.Waiting;k++)t.Wait(1);
                    Check(t.w.Fishing.A.Phase==RodPhase.Dip && t.Ask(0,FishAction.Strike),"bite in "+place+" "+t.w.Fishing.A.Phase);
                    Check(t.w.Fishing.A.Pollock==(place==RegionId.IceStrait) && t.w.Fishing.A.Sort==(t.w.Fishing.A.Pollock?1:0),"wrong fish hooked in "+place);
                }
                finally{Region.Use(RegionId.GullInlet);}
        }
    }
}
