using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One ordinary company from its first day until it has cleared a contract in both of the last regions: contracts, regions, all three boats, wages, lockers and one save file.
    public static partial class Scenarios
    {
        static void CareerWhole()
        {
            var worked=new HashSet<(Boat,RegionId,MarketFish)>(); // Every job any of the companies did.
            foreach(int seats in new[]{2,4,6})
            {
                var c=new CareerRun(seats,worked);
                try{c.Play();}
                catch(Exception e){throw new Exception($"crew of {seats}, contract {c.P.Book.Period} day {c.P.Book.Days.Count}, {c.P.Book.Contract.Fish} in {c.P.Book.Contract.Region}, ${c.P.Book.Cash}: {e.Message}",e);}
                finally{c.Dispose();}
            }
            foreach(var job in new[]{(Boat.TinMinnow,RegionId.BellBank,MarketFish.Herring),(Boat.BlueHeron,RegionId.GullInlet,MarketFish.Herring),
                (Boat.BlueHeron,RegionId.BellBank,MarketFish.Herring),(Boat.BlueHeron,RegionId.IceStrait,MarketFish.Pollock)})
                Check(worked.Contains(job),"never worked "+job+", only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.TinMinnow,RegionId.NeedleSound,MarketFish.Cod)),"never worked in Needle Sound, only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.BlueHeron,RegionId.TheSounding,MarketFish.Salmon)),"never fished for salmon, only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.BlueHeron,RegionId.IceStrait,MarketFish.Herring)),"never worked in Ice Strait, only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.BlueHeron,RegionId.GullInlet,MarketFish.Shrimp)),"never went shrimping, only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.TinMinnow,RegionId.GullInlet,MarketFish.Tuna)),"never fished for tuna, only "+string.Join(" ",worked));
            Check(worked.Contains((Boat.TinMinnow,RegionId.GullInlet,MarketFish.Squid)),"never jigged for squid, only "+string.Join(" ",worked));
        }
        // The same with Noio Bay open. Once it is open in the game, CareerWhole does this by itself.
        static void CareerNoio()
        {
            var bay=Region.Of(RegionId.NoioBay);bool open=bay.Open; // open: as the game has it, put back at the end.
            var worked=new HashSet<(Boat,RegionId,MarketFish)>();
            bay.Open=true;
            var c=new CareerRun(4,worked);
            try{c.Play();}
            catch(Exception e){throw new Exception($"contract {c.P.Book.Period} day {c.P.Book.Days.Count}, {c.P.Book.Contract.Fish} in {c.P.Book.Contract.Region}: {e.Message}",e);}
            finally{c.Dispose();bay.Open=open;}
            Check(worked.Contains((Boat.BlueHeron,RegionId.NoioBay,MarketFish.Skipjack)),"never fished with poles");
            Check(MenuWords.Catches(Installation.Heron).Contains(MarketFish.Skipjack)==open,"the shop shows skipjack only while the bay is open");
        }
        sealed class CareerRun : IDisposable
        {
            const int Wage=25;                 // Dollars each member is paid a day.
            readonly string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            readonly Guid[] crew;              // Profile of each member. The first one hosts and is captain.
            readonly HashSet<(Boat,RegionId,MarketFish)> fished=new HashSet<(Boat,RegionId,MarketFish)>(); // Jobs the scripted crews have worked.
            int opened;                        // Times the save was opened. Also the seed for the days that follow.
            int cash=200;                      // The test's own count of the company's money.
            readonly HashSet<(Boat,RegionId,MarketFish)> worked; // The same for every crew size together. Belongs to the caller.
            public Payday P;
            string Save=>Path.Combine(folder,"company");
            public CareerRun(int seats,HashSet<(Boat,RegionId,MarketFish)> worked)
            {
                this.worked=worked;
                Directory.CreateDirectory(folder);
                // Fixed profiles, because the first one decides which offers the company gets. With 159, the three crews together are offered all the jobs CareerWhole checks.
                crew=Enumerable.Range(1,seats).Select(i=>new Guid(i,(short)seats,159,new byte[8])).ToArray();
                Open();
            }
            public void Dispose(){Deck.Use(Boat.TinMinnow);Region.Use(RegionId.GullInlet);Directory.Delete(folder,true);}
            // Closes the game and opens the save again with the same crew.
            void Open()
            {
                P=new Payday(PortCodec.Load(Save),b=>PortCodec.Save(Save,b),++opened);
                for(int i=0;i<crew.Length;i++)Check(P.Join(crew[i],"Hand "+(i+1),(ulong)i+1)==i,"seat "+i+" after a reload");
            }
            // Reopens the save. Nothing the crew owns, owes or was offered may change.
            void Reload(string when)
            {
                var was=P.Book;Open();var now=P.Book;
                Check(now.Cash==was.Cash && now.Period==was.Period && now.Banked==was.Banked && now.Contract.Equals(was.Contract) &&
                    now.Stage==(was.Stage==TripStage.Sailing?TripStage.Replay:was.Stage) && now.Offers().SequenceEqual(was.Offers()) &&
                    now.Last?.Seed==was.Last?.Seed,"company changed by a reload "+when);
                for(int i=0;i<crew.Length;i++)
                {
                    Training a=was.Members[i].Training,b=now.Members[i].Training; // The locker before and after.
                    Check(was.Members[i].Wallet==now.Members[i].Wallet && a.Kit==b.Kit && a.Focus==b.Focus && a.XP.SequenceEqual(b.XP) &&
                        a.Pick.SequenceEqual(b.Pick) && a.Rank.SequenceEqual(b.Rank),"locker changed by a reload "+when);
                }
                var guest=PortCodec.ReadReport(PortCodec.Report(now));
                Check(now.Cash==cash && guest.Cash==cash && guest.Period==now.Period && guest.Offers().SequenceEqual(now.Offers()),"guest or cash count differs "+when);
            }
            bool Owns(Installation item)=>P.Book.Trade?.Owns(item)==true;
            // The boat for a contract, as SeaTrial.BoatFor picks it when the captain follows the desk's advice.
            Boat BoatFor(MarketFish fish)=>Owns(Installation.Northbound) && (CommercialHold.Live(fish) || !Owns(Installation.Heron))?Boat.Northbound:
                Owns(Installation.Heron)?Boat.BlueHeron:Boat.TinMinnow;

            public void Play()
            {
                var cleared=new HashSet<RegionId>(); // Regions with a cleared contract.
                for(int day=0;!(cleared.Contains(RegionId.WhiteShelf) && cleared.Contains(RegionId.TheSounding) && (cleared.Contains(RegionId.NoioBay) || !Region.Of(RegionId.NoioBay).Open));day++)
                {
                    Check(day<200,"no end in sight, only "+string.Join(" ",cleared));
                    Shop();Lockers();
                    int offer=Pick();
                    bool signing=P.Book.Continue;
                    Check(P.Depart(1,P.Book.Revision,offer),"cannot depart");
                    if(signing)Check(P.Book.Banked==0 && P.Book.Days.Count==1,"a new contract starts from nothing");
                    if(P.Book.Last.Day==2){Reload("at sea");Check(P.Depart(1,P.Book.Revision),"cannot replay");}
                    Day(P.Book.Period==1 && P.Book.Last.Day==2 && crew.Length==2); // Two people can still clear contract one after losing the boat once.
                    if(P.Book.Continue)cleared.Add(P.Book.Contract.Region);
                    Check(P.Book.Stage!=TripStage.Failed,"company lost, sold "+string.Join(" ",P.Book.Days.Select(d=>d.Gross))+$" of ${P.Book.Contract.Target}");
                }
                foreach(var job in new[]{(Boat.TinMinnow,RegionId.GullInlet,MarketFish.Mackerel),(Boat.Northbound,RegionId.WhiteShelf,MarketFish.KingCrab)})
                    Check(fished.Contains(job),"never worked "+job);
                worked.UnionWith(fished);
                Check(P.Book.Members.All(m=>m.Training.Has(Gear.Boots) && m.Training.Has(Gear.Coat) && m.Training.Rank.Any(r=>r>0)),"nobody was left without gear or a skill");
            }
            void Shop()
            {
                foreach(var item in new[]{Installation.Net,Installation.LineKit,Installation.Heron,Installation.Northbound})
                {
                    // The crew of four works Needle Sound with the longline before it buys a boat the kit does not fit. The others go straight for the boats.
                    bool line=crew.Length==4 && !fished.Contains((Boat.TinMinnow,RegionId.NeedleSound,MarketFish.Cod));
                    if(item==Installation.LineKit && !line || item is Installation.Heron or Installation.Northbound && (line || P.Book.Period>1 && !P.Book.Continue && P.Book.Contract.Fish is MarketFish.Cod or MarketFish.Halibut))continue;
                    if(item==Installation.Heron && !P.Book.Continue && P.Book.Contract.Fish is MarketFish.Squid or MarketFish.Tuna)continue; // Their gear only fits Tin Minnow, so finish the job first.
                    int price=Commercial.Cost(item);
                    if(P.Book.Trade?.Offered(P.Book,item)!=true || P.Book.Cash<price)continue;
                    Check(P.PurchaseFit(1,P.Book.Revision,P.Book.Generation,item,price,x=>true),"cannot buy "+item);
                    cash-=price;Reload("after buying "+item);
                }
            }
            // Everyone trains another job between trips, spends a point when there is one, and buys boots and a coat.
            void Lockers()
            {
                for(int i=0;i<crew.Length;i++)
                {
                    ulong peer=(ulong)i+1;
                    bool Do(PortAction action,int a,int b=0,int c=0)=>P.Outfit(peer,P.Book.Revision,action,a,b,c);
                    Training t()=>P.Book.Members[i].Training; // Read again after each order, which replaces the book.
                    Check(Do(PortAction.Train,(int)Training.Jobs[(Array.IndexOf(Training.Jobs,t().Focus)+1)%Training.Jobs.Length]),"locker shut at "+P.Book.Stage);
                    for(int row=0;row<4;row++)if(t().Rank[row]==0 && t().Free(Training.JobOf(row))>0)Check(Do(PortAction.Spec,row,i%3,1),"skill");
                    if(!t().Has(Gear.Boots) && P.Book.Members[i].Wallet>=50)Check(Do(PortAction.Buy,(int)Gear.Boots),"boots");
                    if(!t().Has(Gear.Coat) && P.Book.Members[i].Wallet>=75)Check(Do(PortAction.Buy,(int)Gear.Coat),"coat");
                }
                Reload("after the lockers");
            }
            // The offer to sign: crab first, then a job nobody has worked yet, and squid after the others, because only one crew has to jig. Zero when no contract is due.
            int Pick()
            {
                var desk=P.Book.Offers();
                if(desk.Length==0)return 0;
                Check(desk.Length==3 && desk.Any(P.Book.Equipped),"nothing to sign");
                return Enumerable.Range(0,3).Where(i=>P.Book.Equipped(desk[i])).OrderByDescending(i=>CommercialHold.Live(desk[i].Fish))
                    .ThenBy(i=>fished.Contains((BoatFor(desk[i].Fish),desk[i].Region,desk[i].Fish))).ThenBy(i=>desk[i].Fish==MarketFish.Squid).First();
            }
            // One day at sea, sold and paid. sink: lose the boat and the catch instead.
            void Day(bool sink)
            {
                var c=P.Book.Contract;var boat=BoatFor(c.Fish);
                Deck.Use(boat);Region.Use(c.Region);
                var load=default(Fishery);
                if(fished.Add((boat,c.Region,c.Fish)))Work(boat,c.Fish,ref load);
                Fill(boat,c,ref load);
                for(int i=0;i<crew.Length;i++)for(int t=0;t<36000;t++)P.WorkFor((ulong)i+1).Step(true);
                if(sink)Check(P.Tick(load,Loss.Flood) && P.Book.Last.Gross==0,"sinking");
                else
                {
                    ReturnToBuyer(P);
                    Check(P.Bell((ulong)crew.Length,P.Book.Generation,P.Book.Lines,Dock(),load),"sale "+P.Error);
                }
                Deck.Use(Boat.TinMinnow);Region.Use(RegionId.GullInlet);
                cash+=P.Book.Last.Gross;
                Reload("before wages");
                Check(P.Pay(1,P.Book.Revision,Enumerable.Repeat(Wage,crew.Length).ToArray()),"wages "+P.Error);
                cash-=Wage*crew.Length;
                Reload("after wages");
            }
            // The first day of each job: a scripted crew really catches, packs and books fish of the kind the contract asks for.
            void Work(Boat boat,MarketFish fish,ref Fishery load)
            {
                if(boat==Boat.TinMinnow && fish is MarketFish.Mackerel or MarketFish.Pollock or MarketFish.Cod or MarketFish.Halibut)return; // Rods and the longline have their own tests. Fill hands over the fish.
                int seed=P.Book.Last.Seed;
                Watch w=null;bool Commit(CargoItem[] box)
                {
                    while(Harbor.DayTicks-P.Left<w.Fishing.Hold.Clock)Check(!P.Tick(w.Fishing),"the day ran out"); // Same clock as the boat.
                    return P.TransferCargo(P.Book.Generation,P.HoldRevision,ref w.Fishing,box);
                }
                if(boat==Boat.TinMinnow && fish==MarketFish.Squid)
                {
                    var b=new SquidBoat(4,seed);w=b.W;b.Stand(0,SquidRig.BoxFeet); // One on the lamps, three jigging.
                    var crew=new[]{LampHand(1),Jigger(1,3),Jigger(2,4),Jigger(3,5)};
                    b.Script=x=>{foreach(var hand in crew)hand(x);};
                    b.Until(()=>b.Rig.Iced>=SquidRig.BoxHolds,12000,"squid iced");b.Rig.Stow(Commit,true);
                }
                else if(boat==Boat.TinMinnow && fish==MarketFish.Tuna)
                {
                    var b=new TunaBoat(4,seed){Script=TunaCrew()};w=b.W;
                    b.Until(()=>b.Rig.Landed>0,40000,"tuna packed");b.Rig.Stow(Commit,true);
                }
                else if(boat==Boat.TinMinnow)
                {
                    var b=new NetBoat(seed,kind:(StockKind)(byte)fish){Script=new NetCrew(),Commit=Commit};w=b.W;
                    b.Until(()=>b.Script.Done,12000,"net set");
                    while(Harbor.DayTicks-P.Left<w.Fishing.Hold.Clock)Check(!P.Tick(w.Fishing),"the day ran out"); // Same clock as the boat.
                }
                else if(fish==MarketFish.Shrimp){var t=Shrimping(seed);w=t.W;LandShrimp(t,1,Commit);}
                else if(fish==MarketFish.Scallop){var t=Dredging(seed);w=t.W;LandScallops(t,1,Commit);}
                else if(fish==MarketFish.Skipjack)
                {
                    var t=new HeronTrip(2,seed);w=t.W;t.Run(1);Net(t);
                    int landed=Poled(t,First(t,PoleRig.Skipjack),6000,Commit);Check(landed>=4,"skipjack swung aboard: "+landed);
                }
                else if(boat==Boat.BlueHeron)
                {
                    var t=new HeronTrip(2,seed);w=t.W;
                    var school=w.Grounds.Groups.Where(g=>(MarketFish)(byte)g.Species==fish).OrderByDescending(g=>g.Feeding).FirstOrDefault();
                    Check(school!=null,"no "+fish+" for the Blue Heron in "+Region.Now.Name);
                    t.Park(school.Id);Scenarios.Work(t,school.Id,Commit,6); // Any school of the day, and some are looser than the one in HeronDrill.
                }
                else
                {
                    var t=new CrabTrip(2);w=t.W;
                    var winch=new CrabCrew(true);var guide=new CrabCrew(false); // The two stations at the rail.
                    for(int tick=1;!t.Ship.Live[0].Latched;tick++)
                    {
                        Check(tick<12000,"pot stuck");
                        if(t.Ship.Rail<0)t.Ship.Ripen();
                        t.Inputs[0]=winch.Step(tick,w.Crew[0],t.Ship,0,t.Ship.Hooks(t.Hull),false,out var a);if(a!=CrabJob.None)t.Do(1,a);
                        t.Inputs[1]=guide.Step(tick,w.Crew[1],t.Ship,1,t.Ship.Hooks(t.Hull),false,out var b);if(b!=CrabJob.None)t.Do(2,b);
                        t.Run();
                    }
                    Check(t.Ship.Stow(Commit),"basket booked");
                }
                Check(P.Inventory().Any(x=>x.Kind==fish),$"{boat} in {Region.Now.Name}: no {fish} to sell, only "+string.Join(", ",P.Inventory().Select(x=>x.Kind+" "+x.Count)));
                load=w.Fishing;
            }
            // Tops the hold up to seven eighths of a good day, the most any contract asks for.
            void Fill(Boat boat,Contract c,ref Fishery load)
            {
                var plan=CatchPlan.All.First(x=>x.Fish==c.Fish && x.Heron==(boat==Boat.BlueHeron));
                int goal=(c.Strict?plan.Day:600)*Region.Of(c.Region).Share/100*7/8; // Dollars. In contract one the whole chest counts.
                if(boat==Boat.TinMinnow && c.Fish is MarketFish.Mackerel or MarketFish.Pollock)
                {
                    // The chest holds 24 pieces, so they are as heavy as it takes. That is how large rod fish are far out.
                    int size=FishMark.Usual;while(FishMark.Worth(1600,size,3)*24<goal*100+300)size++; // size: of each piece. The $3 cover the rounding of six boxes.
                    load=default;load.Hold.Clock=1;
                    for(int n=0;n<24;n++){load.Hold.Land(1,c.Fish==MarketFish.Pollock?1:0,size);if(n%4==3){load.Hold.Freeze();load.Hold.Latch();}}
                    return;
                }
                bool crab=CommercialHold.Live(c.Fish);
                int Worth()=>P.Inventory().Sum(b=>Harbor.Price(b.Cents,false)); // Dollars aboard.
                int first=crab?CommercialHold.LiveSlot:0,room=crab?CommercialHold.LiveSlots:P.Book.Trade.Capacity,most=crab?CommercialHold.LiveCount:4; // First place, places, and animals in each.
                for(int k=0;k<room && Worth()<goal;k++)
                {
                    int slot=first+k,now=Harbor.DayTicks-P.Left; // Place to fill, and the time.
                    if(P.Inventory().Any(b=>b.Slot==slot))continue;
                    CargoItem Animal(int n)=>new CargoItem(1000+slot,n,1000+slot,n,c.Fish,now,600,crab?Custody.Well:Custody.Box,slot,crab?-1:now,false,c.Fish==MarketFish.Halibut); // A halibut may only leave the water in the cradle.
                    int count=Math.Min(most,((goal-Worth())*100+Animal(0).Fresh(Prices.Now)-1)/Animal(0).Fresh(Prices.Now)); // Animals still missing.
                    Check(P.TransferCargo(P.Book.Generation,P.HoldRevision,ref load,Enumerable.Range(0,count).Select(Animal).ToArray()),"box "+slot);
                }
                Check(Worth()>=goal,$"a good day of {c.Fish} brings only ${Worth()} of ${goal}");
            }
        }
    }
}
