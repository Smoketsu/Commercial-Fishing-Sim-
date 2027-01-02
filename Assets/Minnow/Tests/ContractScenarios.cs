using System;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Guid Firm(int n)=>new Guid(n,7,9,1,2,3,4,5,6,7,8); // A made-up company id.
        // Every mix of gear a company can own, by the shop's own rules.
        static readonly Installation[][] Fleets={new Installation[0],new[]{Installation.Net},new[]{Installation.LineKit},
            new[]{Installation.Net,Installation.LineKit},new[]{Installation.Heron},new[]{Installation.Net,Installation.LineKit,Installation.Heron},
            new[]{Installation.Northbound},new[]{Installation.Net,Installation.LineKit,Installation.Northbound},new[]{Installation.Heron,Installation.Northbound}};
        // Runs a check with every region open, as if all of them were finished.
        static void AllOpen(Action check)
        {
            var before=Region.All.Select(r=>r.Open).ToArray();
            try{foreach(var r in Region.All)r.Open=true;check();}
            finally{for(int i=0;i<before.Length;i++)Region.All[i].Open=before[i];}
        }
        static void ContractQuotas()
        {
            for(int seats=2;seats<=6;seats++)
                Check(Commercial.Target(1,seats)==800*(70+15*(seats-2))/100 && Harbor.Target(seats)==Commercial.Target(1,seats) && Harbor.Target(seats,Prices.First)==1200*(70+15*(seats-2))/100,"contract one");
            Check(Contracts.Quota(4)==3200 && Contracts.Quota(5)==4400 && Contracts.Quota(6)==4840 && Contracts.Quota(7)==5320,"design curve");
            for(int p=2;p<=255;p++)Check(Contracts.Quota(p)>=Contracts.Quota(p-1) && Contracts.Quota(p)<1200000,"curve range");
        }
        static void ContractOffers()
        {
            void Sweep()
            {
                for(int firm=0;firm<40;firm++)
                foreach(int period in new[]{2,3,4,5,9,60,255})
                foreach(var fleet in Fleets)
                foreach(int cash in new[]{0,450,6000})
                {
                    Func<Installation,bool> owns=x=>Array.IndexOf(fleet,x)>=0;
                    var small=Contracts.Offers(Firm(firm),period,2,cash,owns);
                    for(int seats=2;seats<=6;seats++)
                    {
                        var offers=Contracts.Offers(Firm(firm),period,seats,cash,owns);
                        Check(offers.Length==Contracts.Offered && offers.SequenceEqual(Contracts.Offers(Firm(firm),period,seats,cash,owns)),"same offers again");
                        Check(offers.Select(o=>(o.Region,o.Fish,o.Days)).Distinct().Count()==offers.Length,"three different jobs");
                        Check(CatchPlan.All.Any(p=>p.Fish==offers[0].Fish && p.Ready(owns)),"first needs nothing new");
                        for(int i=0;i<offers.Length;i++)
                        {
                            var o=offers[i];var place=Region.Of(o.Region);
                            Check(place.Open && place.From<=period && place.Fish.Contains(o.Fish) && place.Weather.Contains(o.Weather),"region rules");
                            Check(o.Days>=2 && o.Days<=4 && o.Target>0 && o.Target%10==0,"days and quota");
                            // Owned gear, or one purchase the shop allows and the company can pay for, must be able to fill the quota.
                            Check(CatchPlan.All.Any(p=>p.Fish==o.Fish && o.Target<=Contracts.Most(place,p,o.Days) && (p.Ready(owns) ||
                                p.Buy is Installation x && Commercial.Allowed(x,period-1,owns) && Commercial.Cost(x)<=cash &&
                                p.Ready(y=>y==x || owns(y)))),"can be finished");
                            Check(CatchPlan.All.Any(p=>p.Fish==o.Fish && o.Target==Math.Min(p.Day*place.Share/100*o.Days*Contracts.Share(period)/100*Contracts.Crew(seats)/100,Contracts.Most(place,p,o.Days))/10*10 ||
                                p.Fish==o.Fish && Math.Abs(o.Target-p.Day*place.Share/100f*o.Days*Contracts.Share(period)*Contracts.Crew(seats)/10000f)<=11),"a share of good days of its own fish");
                            // Crew size changes the money only, so the desk keeps its offers when somebody joins.
                            Check(o.Region==small[i].Region && o.Fish==small[i].Fish && o.Days==small[i].Days && o.Weather==small[i].Weather &&
                                o.Threat==small[i].Threat && o.Target>=small[i].Target,"crew size");
                        }
                    }
                }
            }
            Sweep();AllOpen(Sweep);
            // period 5 with $6,000 in the bank: the fish each company is asked for.
            MarketFish[] Asked(params Installation[] fleet)=>Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),5,4,6000,fleet.Contains))
                .Select(o=>o.Fish).Distinct().ToArray();
            Check(Contracts.Offers(Firm(1),5,4,0,x=>x==Installation.Northbound).All(o=>CommercialHold.Live(o.Fish)),"only crab for a crab boat");
            // Crab jobs of a company with only the Northbound. period and seats: as in Offers. inlet and shelf: dollars a day each job asks there.
            void Crab(int period,int seats,int inlet,int shelf)
            {
                var jobs=Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),period,seats,0,x=>x==Installation.Northbound)).ToArray();
                Check(jobs.Any(o=>o.Region==RegionId.GullInlet) && jobs.Any(o=>o.Region==RegionId.WhiteShelf) &&
                    jobs.All(o=>o.Target/o.Days/10==(o.Region==RegionId.GullInlet?inlet:shelf)/10),"crab jobs ask "+string.Join(" ",jobs.Select(o=>o.Target/o.Days).Distinct()));
            }
            Crab(5,2,5250,6720);Crab(5,4,7500,9600);Crab(5,6,8750,11200); // 75% of the good days, for two, four and six players, or Most.
            Crab(60,2,5950,7610);Crab(60,6,8750,11200);                    // 85%, and Most for six.
            // A crab contract signed while a day was $1,000 keeps its quota, and the Northbound can still fish it.
            Check(Contracts.PlanFor(new Contract(RegionId.GullInlet,MarketFish.JonahCrab,3,2620,TripWeather.Fair,ThreatKind.None),5,0,x=>x==Installation.Northbound)!=null,"an old crab contract");
            Check(Asked(Installation.Heron,Installation.Northbound) is var both && both.Contains(MarketFish.JonahCrab) && both.Contains(MarketFish.Herring),
                "work for both big boats");
            Check(Asked().Contains(MarketFish.JonahCrab) && !Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),4,4,6000,x=>false))
                .Any(o=>o.Fish==MarketFish.JonahCrab),"crab only once the Northbound is for sale");
            // With only Gull Inlet open.
            var before=Region.All.Select(r=>r.Open).ToArray();
            foreach(var r in Region.All)r.Open=r.Id==RegionId.GullInlet;
            var seen=Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),2,4,600,x=>false)).ToArray();
            for(int i=0;i<before.Length;i++)Region.All[i].Open=before[i];
            Check(seen.All(o=>o.Region==RegionId.GullInlet),"closed regions stay off the desk");
            Check(seen.Select(o=>o.Fish).Distinct().Count()>=3 && seen.Select(o=>o.Days).Distinct().Count()==3 &&
                seen.Select(o=>o.Weather).Distinct().Count()==2,"offers vary");
            AllOpen(()=>Check(Enumerable.Range(0,60).Select(n=>Contracts.Offers(Firm(n),2,4,600,x=>false))
                .All(d=>d.Any(o=>o.Region==RegionId.BellBank)),"a new region is on the desk when the crew can fish it"));
        }
        static void ContractThreats()
        {
            var bell=Region.Of(RegionId.BellBank);var before=bell.Threats;
            int Sharks()=>Enumerable.Range(0,200).SelectMany(n=>Contracts.Offers(Firm(n),3,4,600,x=>x==Installation.Net))
                .Count(o=>o.Threat!=ThreatKind.None && o.Fish!=MarketFish.Squid); // Squid nights in Gull Inlet have sharks of their own.
            Check(before.Single().Ready,"Bell Bank's sharks are switched on");
            AllOpen(()=>{
                try
                {
                    bell.Threats=new[]{new ThreatRule(ThreatKind.Sharks,MarketFish.Herring,false)};
                    Check(Sharks()==0,"an unfinished threat never appears");
                    bell.Threats=new[]{new ThreatRule(ThreatKind.Sharks,MarketFish.Herring,true)};
                    var all=Enumerable.Range(0,200).SelectMany(n=>Contracts.Offers(Firm(n),3,4,600,x=>x==Installation.Net)).ToArray();
                    var herring=all.Where(o=>o.Region==RegionId.BellBank && o.Fish==MarketFish.Herring).ToArray();
                    Check(all.All(o=>o.Threat==ThreatKind.None || o.Fish==MarketFish.Squid || o.Region==RegionId.BellBank && o.Fish==MarketFish.Herring) &&
                        herring.Any(o=>o.Threat==ThreatKind.Sharks) && herring.Any(o=>o.Threat==ThreatKind.None),"only where allowed, and not always");
                    var big=Enumerable.Range(0,200).SelectMany(n=>Contracts.Offers(Firm(n),3,4,600,x=>x==Installation.Heron))
                        .Where(o=>o.Region==RegionId.BellBank).ToArray(); // Bell Bank jobs for a company that sails the Blue Heron.
                    Check(big.Length>0 && big.All(o=>o.Threat==ThreatKind.None),"none for the Blue Heron, whose net draws no sharks");
                    int left=0; // Shark jobs that were on a desk when the company bought the Blue Heron.
                    for(int n=0;n<200;n++)
                    {
                        Contract[] Desk(params Purchase[] bought)=>Contracts.Desk(Firm(n),3,4,2400,x=>x==Installation.Net,bought);
                        left+=Desk().Count(o=>o.Threat==ThreatKind.Sharks);
                        Check(Desk(new Purchase(0,0,0,Installation.Heron,1800)).All(o=>o.Threat==ThreatKind.None),"buying the Blue Heron takes shark jobs off the desk");
                    }
                    Check(left>0,"some desks had a shark job");
                }
                finally{bell.Threats=before;}
            });
        }
        static void ContractWeather()
        {
            for(int raw=-300;raw<300;raw++)
            {
                float Power(TripWeather w)=>new StormFront(Contracts.DaySeed(raw,w),0).Power;
                Check(Contracts.DaySeed(raw,TripWeather.Unsettled)==raw && Contracts.DaySeed(raw,TripWeather.Freezing)==raw &&
                    Power(TripWeather.Fair)==0 && Power(TripWeather.Rough)>=.95f,"weather of a day");
            }
        }
        // An ordinary company after day one of its fifth contract, when the shop sells every boat. fish: what that contract asks for. kit: gear bought before it, or null. file: its save.
        static Payday MidContract(string file,MarketFish fish,Installation? kit=null)
        {
            for(int n=0;n<500;n++) // The desk depends on the company's random id, so start companies until one is offered the job.
            {
                System.IO.File.Delete(file);
                var p=new Payday(new Company(),b=>PortCodec.Save(file,b),77);
                p.Join(Guid.NewGuid(),"A",1);p.Join(Guid.NewGuid(),"B",2);
                while(p.Book.Period<4 || !p.Book.Continue)Work(p,p.Book.Continue?Array.FindIndex(p.Book.Offers(),p.Book.Equipped):0);
                if(kit is Installation k)Check(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,k,Commercial.Cost(k),x=>true),"buys "+k);
                int job=Array.FindIndex(p.Book.Offers(),c=>c.Fish==fish && p.Book.Equipped(c));
                if(job<0)continue;
                Work(p,job);
                if(p.Book.Owed==0)continue; // One day was enough for this one.
                Check(p.Book.Stage==TripStage.Paid && p.Book.Contract.Fish==fish && p.Book.Period==5,"between the days of the job");
                return p;
            }
            throw new Exception("no company was offered "+fish);
        }
        // Ordinary company written by commit fc2c512c, when every sale still counted: day one of a three-day herring job for $1,120 in Ice Strait, sold as 16 mackerel for $400.
        const string LooseSave=
            "Q0ZZOQEEDQAAABcAAABgBAAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVyAAAAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1h"+
            "dGUAAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAABc93omkbRZ3XT9D2kaxVCzq7Q/YkSyuTbDOPs8iIQhhAgABA0gDAAAAAAMCA2AEAAADAAEDAAAKAAAAAFgCAAABAQAA"+
            "AAkAAADIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAgAAAAAAAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAIAAAAAAAAAAAAAAAIA"+
            "AAD4HgAAIAMAAAAAAAAAAAAAAAAAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAIAAAAAAAAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAAAD"+
            "AAAA5z0AAHgFAAAAAAAAAAAAAAAAAAAAAAAAAAAAACRJAgAAAAAAAAACAAAAAAEAAAACAAAAAAAAAAAGECcAABAnAAAQJwAAECcAABAnAAAQJwAAAgAAAAAAAAAAAAAA"+
            "AQAAANZcAAB4BQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkCQAAAAAAAAAAAgAAAAABAAAAAgAAAAAAAAAABBAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAADCda/1JwwT"+
            "YRld/xM8CTDh9NxEYFnePIxWZNDoc2pSNQ==";
        // Only the fish of the contract counts toward its quota. The rest is paid all the same.
        static void ContractFish()
        {
            string file=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                System.IO.File.WriteAllBytes(file,Convert.FromBase64String(LooseSave));
                var p=Open(file);
                Check(!p.Book.Contract.Strict && p.Book.Contract.Fish==MarketFish.Herring && (p.Book.Banked,p.Book.Owed)==(400,720),"an older job keeps its rule");
                Work(p);p=Open(file);
                Check(!p.Book.Contract.Strict && p.Book.Banked==1000 && System.IO.File.ReadAllText(file)[..4]=="CFYF","and its next day counts whole, "+p.Book.Banked);
                // A day's sale for a job. fish: what it asks for. rods: the rod fish aboard. boxes: full boxes of herring beside them. Returns what counts.
                int Day(MarketFish fish,Fishery rods,int boxes)
                {
                    System.IO.File.WriteAllBytes(file,Convert.FromBase64String(LooseSave));p=Open(file);
                    p.Book.signed=new Contract(fish==MarketFish.Mackerel?RegionId.GullInlet:RegionId.IceStrait,fish,3,1120,TripWeather.Freezing,ThreatKind.None); // No mackerel live in Ice Strait.
                    Check(p.Depart(1,p.Book.Revision) && (boxes==0 || p.TransferCargo(p.Book.Generation,0,ref rods,LoadBoxes(boxes,MarketFish.Herring))),"loaded");
                    int cash=p.Book.Cash,had=p.Book.Banked;
                    ReturnToBuyer(p);Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),rods),"sold "+p.Error);
                    var d=p.Book.Last;var back=PortCodec.Load(file);var guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
                    Check(p.Book.Cash==cash+d.Gross && d.Other==d.Gross-(p.Book.Banked-had),"everything is paid");
                    Check((back.Banked,back.Cash,guest.Banked,guest.Cash)==(p.Book.Banked,p.Book.Cash,p.Book.Banked,p.Book.Cash) && guest.Contract.Strict,"the save and a guest agree");
                    Check(p.Pay(1,p.Book.Revision,new[]{0,0}),"paid");
                    return p.Book.Banked-had;
                }
                Prices.Use(Prices.Now); // The older job left its own list behind, and the chests below are filled before the next trip starts.
                // As in Nate's playtest: pollock in the chest of a herring job. A box of herring is $112, one of pollock $64.
                Check(Day(MarketFish.Herring,RodLoad(3,1,1),0)==0 && p.Book.Last.Gross==208,"pollock don't count for herring $"+p.Book.Last.Gross);
                Check(Day(MarketFish.Herring,RodLoad(3,1,1),2)==224 && p.Book.Last.Gross==432,"only the herring counts");
                Check(Day(MarketFish.Pollock,RodLoad(3,1,1),2)==208 && p.Book.Last.Gross==432,"only the pollock counts");
                Check(Day(MarketFish.Pollock,RodLoad(3),0)==0 && Day(MarketFish.Mackerel,RodLoad(3),0)==192,"mackerel for mackerel");
                // One box with a pollock, a mackerel, a large pollock and a rockfish, iced late, and a spoiled pollock in the tub.
                var mixed=default(Fishery);ref var h=ref mixed.Hold;const int grade=FishMark.GradeTicks;
                h.Clock=2*grade;h.Land(h.Clock,1);h.Land(h.Clock,0);h.Land(grade,1,50);h.Land(h.Clock,2);
                int large=FishMark.Pay(Prices.Rod(Prices.Now),50,1,3);           // Cents for the large pollock, which lay warm for one grade.
                Check(h.Worth(MarketFish.Pollock,0)==1600+large && h.Worth(MarketFish.Mackerel,0)==1600 && h.Worth(MarketFish.BlackRockfish,0)==0,"in the tub");
                h.Freeze();Check(h.Worth(MarketFish.Pollock,0)==1600+large,"on ice");
                h.Latch();h.Land(0,1);
                Check(h.Worth(MarketFish.Pollock,0)==1600+large && h.Worth(MarketFish.Pollock,1)==800 && h.Worth(MarketFish.Mackerel,0)==1600 && h.Worth(MarketFish.Mackerel,1)==0,"in the box and the tub");
                Check(Day(MarketFish.Pollock,mixed,0)==Harbor.Price(1600+large,false)+Harbor.Price(800,false),"part of a box counts");
                // A pelican takes an average fish, and every kind in that box loses its share.
                int part=h.Worth(MarketFish.Pollock,0),box=h.BatchCents(0); // Cents for the pollock and for the whole box, before the theft.
                Check(h.Steal() && h.Worth(MarketFish.Pollock,0)==(int)((long)part*h.BatchCents(0)/box)/50*50 && h.Worth(MarketFish.Pollock,1)==800,"a bird's share");
                // Latched boxes of four rod fish. sorts: what is in each, 1 for pollock and 2 for black rockfish. small: one fish of each box is the smallest whose price ends in 50 cents.
                int half=Enumerable.Range(0,FishMark.Steps).First(n=>FishMark.Worth(1600,n,3)%100==50),whole=(4800+FishMark.Worth(1600,half,3)+50)/100; // half: that size. whole: dollars for its box, rounded up.
                Fishery Chest(bool small,params int[] sorts)
                {
                    var f=default(Fishery);f.Hold.Clock=1;
                    foreach(int sort in sorts)
                    {
                        for(int n=0;n<4;n++)f.Hold.Land(1,sort,small && n==0?half:FishMark.Usual);
                        f.Hold.Freeze();f.Hold.Latch();
                    }
                    return f;
                }
                // The bird takes from the last box. That is missing from the kind in it and from no other.
                var last=Chest(false,1,2);Check(last.Hold.Steal() && Day(MarketFish.Pollock,last,0)==64 && p.Book.Last.Gross==112,"a stolen rockfish costs no credit");
                last=Chest(false,2,1);Check(last.Hold.Steal() && Day(MarketFish.Pollock,last,0)==48 && p.Book.Last.Gross==112,"a stolen pollock does");
                // Two such boxes of pollock sell for the next whole dollar each. They count as much with a rockfish in the tub.
                var odd=Chest(true,1,1);Check(Day(MarketFish.Pollock,odd,0)==2*whole && p.Book.Last.Gross==2*whole,"every box is rounded by itself");
                odd.Hold.Land(1,2);Check(Day(MarketFish.Pollock,odd,0)==2*whole && p.Book.Last.Gross==2*whole+16,"another fish takes no credit away");
            }
            finally{System.IO.File.Delete(file);System.IO.File.Delete(file+".lock");}
        }
        // The two price lists, and a contract with a list that this build does not know.
        static void ContractPrices()
        {
            var rods=new[]{MarketFish.Mackerel,MarketFish.Pollock,MarketFish.Haddock,MarketFish.Wolffish,MarketFish.Redfish,MarketFish.BlackRockfish,MarketFish.AtkaMackerel};
            foreach(var kind in rods)Check(Math.Abs(Prices.Each(kind)*Prices.Pack(kind,Prices.Now)-Prices.Rod(Prices.Now))<=2,"a line of "+kind+" is worth one price"); // Redfish is 2 cents off.
            Check(Prices.Of(MarketFish.Herring,Prices.Now)==2800 && Prices.Of(MarketFish.Herring,Prices.First)==3750 && Prices.CutCod(Prices.First)==5000 && Prices.Count(MarketFish.JonahCrab,80)=="1,600","both lists, and animals on a screen");
            // A guest gets the older job, then the same one with a list from a later version.
            string file=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            try
            {
                System.IO.File.WriteAllBytes(file,Convert.FromBase64String(LooseSave));var book=PortCodec.Load(file);var c=book.signed;
                Check(c.List==Prices.First && PortCodec.ReadReport(PortCodec.Report(book)).Contract.List==Prices.First,"an older job keeps its list");
                book.signed=new Contract(c.Region,c.Fish,c.Days,c.Target,c.Weather,c.Threat,c.Strict,Prices.Now+1);
                Check(Throws<Exception>(()=>PortCodec.ReadReport(PortCodec.Report(book))),"refuses a list from a later version");
                // A company saved by version 52 before it ever sailed has signed nothing, so it starts at today's prices.
                System.IO.File.Delete(file);var pier=PortCodec.Copy(Tester(4).Book);pier.list=Prices.First;pier.Generation=1;PortCodec.Save(file,pier);
                Check(PortCodec.Load(file).list==Prices.First,"a pier save of this version keeps what it says");
                // The same bytes as version 52 wrote them: its mark for a test company, CFYZ, no list number after the mark, the format and the stage, and a fresh checksum.
                var body=System.IO.File.ReadAllBytes(file)[..^32].ToList();body[3]=(byte)'Z';body.RemoveAt(6);
                using(var hash=System.Security.Cryptography.SHA256.Create())System.IO.File.WriteAllBytes(file,body.Concat(hash.ComputeHash(body.ToArray())).ToArray());
                Check(PortCodec.Load(file) is var fresh && fresh.Stage==TripStage.Pier && fresh.list==Prices.Now,"and an older one gets the new prices");
            }
            finally{System.IO.File.Delete(file);System.IO.File.Delete(file+".lock");}
        }
        // Between the days of a contract the shop sells no boat that would leave the crew unable to finish it.
        static void ContractPurchase()
        {
            const string later="Finish this contract first"; // What the shop says then.
            bool Buy(Payday p,Installation x)=>p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,x,Commercial.Cost(x),y=>true);
            string dir=System.IO.Path.Combine(System.IO.Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")),file=System.IO.Path.Combine(dir,"company");
            System.IO.Directory.CreateDirectory(dir);
            try
            {
                foreach(var fish in new[]{MarketFish.Tuna,MarketFish.Squid,MarketFish.Cod})
                {
                    var p=MidContract(file,fish,fish==MarketFish.Cod?Installation.LineKit:(Installation?)null);
                    foreach(var boat in new[]{Installation.Heron,Installation.Northbound})
                        Check(!p.Book.Trade.Offered(p.Book,boat) && MenuWords.Closed(p.Book,boat)==later && !Buy(p,boat),fish+" job refuses "+boat);
                    Check(MenuWords.Closed(p.Book,Installation.Net)==null && MenuWords.Closed(p.Book,Installation.Rack)=="Needs the Blue Heron","other reasons stay");
                    var before=System.IO.File.ReadAllBytes(file); // The save as it is now.
                    // A company that bought her there before this rule still opens.
                    var old=PortCodec.Copy(p.Book);
                    old.Trade.purchases.Add(new Purchase(old.Trade.Archived+old.Days.Count,old.Captain,++old.Generation,Installation.Heron,Commercial.Cost(Installation.Heron)));
                    PortCodec.Save(file,old);
                    Check(PortCodec.Load(file) is var back && back.Trade.Owns(Installation.Heron) && back.Cash==p.Book.Cash-1800,"an older save opens");
                    System.IO.File.WriteAllBytes(file,before);
                    while(!p.Book.Continue)Work(p);
                    foreach(var boat in new[]{Installation.Heron,Installation.Northbound})Check(p.Book.Trade.Offered(p.Book,boat),boat+" is for sale again");
                }
                var m=MidContract(file,MarketFish.Mackerel);
                Check(MenuWords.Closed(m.Book,Installation.Northbound)==later && !Buy(m,Installation.Northbound),"no pots for a mackerel job");
                Check(Buy(m,Installation.Net) && Buy(m,Installation.Heron) && m.Book.Trade.Offered(m.Book,Installation.Northbound),"a net, then the Blue Heron, and then a second boat");
            }
            finally{System.IO.Directory.Delete(dir,true);}
            // Made-up companies between two days. target: the quota, dollars. banked: what they have sold so far. fleet: what they own.
            Company Signed(MarketFish fish,int target,int banked,ThreatKind threat,params Installation[] fleet)
            {
                var b=new Company{Trade=new Commercial(),Stage=TripStage.Paid,Target=target,signed=new Contract(RegionId.BellBank,fish,2,target,TripWeather.Fair,threat)};
                b.Days.Add(new Receipt{Day=1,Boxes=new[]{banked*100}});
                foreach(var x in fleet)b.Trade.purchases.Add(new Purchase(0,0,0,x,0));
                return b;
            }
            bool Strands(Company b)=>b.Trade.Strands(b,Installation.Heron);
            Check(Strands(Signed(MarketFish.Tuna,90000,600,ThreatKind.None)) && Strands(Signed(MarketFish.Tuna,1050,1049,ThreatKind.None)),"an old contract with a high quota counts too");
            Check(!Strands(Signed(MarketFish.Tuna,1050,1050,ThreatKind.None)),"a crew that has its quota buys what it likes");
            Check(!Strands(Signed(MarketFish.Herring,500,0,ThreatKind.Sharks,Installation.Net)),"the Blue Heron nets the herring of a shark job");
        }
        // Walks a swimmer into every stretch of a coast. clearance: metres to the nearest shore of the region in use. They must stay wet and never jump.
        static void WalkShore(Func<V,float> clearance,V[] land)
        {
            for(int i=0;i<land.Length;i++)
            {
                V a=land[i],b=land[(i+1)%land.Length],mid=(a+b)/2;
                V side=V.Normalize(new V(b.Z-a.Z,0,a.X-b.X));
                if(clearance(mid+side)<0)side=-side;
                V p=mid+side*2;
                if(clearance(p)<1)continue; // Off the chart, or two coasts that meet.
                for(int k=0;k<60;k++)
                {
                    V next=InletShore.Water(p-side*.08f,true);
                    Check(clearance(next)>=.3f && V.Distance(p,next)<.3f,"swimmer at the shore "+i);
                    p=next;
                }
            }
        }
        // Steers a boat straight at goal for 400 seconds. It must never touch. clearance: metres to the nearest shore. bare: metres to the nearest hazard without a solid shape.
        static void SailAt(Func<V,float> clearance,Func<V,float> bare,V from,V goal)
        {
            foreach(var (side,reach) in new[]{(3f,6.3f),(3.5f,10f),(5f,18f)}) // Tin Minnow, the Blue Heron and the Northbound, as in KeepOffShoals.
            {
                V at=from;
                for(int k=0;k<60*400;k++)
                {
                    at+=Region.Fend(at,V.Normalize(goal-at)*5,side,reach)*Motor.Dt;
                    if(clearance(at)<side-3.2f || bare(at)<reach-.2f)throw new Exception("ran aground "+BellWater.EN(at));
                }
            }
        }
        // The White Shelf: a way to every ground with room for the Northbound, and shores that stop everybody.
        static void WhiteShelfWater()
        {
            var map=WhiteShelf.Map;
            try
            {
                Region.Use(RegionId.WhiteShelf);
                Check(Region.Now.Code==WhiteShelf.Id && Region.Now.Open && Region.Now.From==5 && (byte)RegionId.WhiteShelf==4,"region row");
                Check(Soundings.Depth(Harbor.Berth)>4 && !Region.Shoal(Harbor.Berth) && map.Clearance(Harbor.Berth)>10,"berth");
                foreach(var land in map.Land)WalkShore(map.Clearance,land);
                foreach(var stack in map.Stacks)SailAt(map.Clearance,map.Bare,stack.Point-Soundings.Unit(0)*(stack.Radius+90),stack.Point);
                foreach(var goal in new[]{ChartedWater.P(655,800),ChartedWater.P(900,-50),ChartedWater.P(900,1400),ChartedWater.P(2200,800)})
                    SailAt(map.Clearance,map.Bare,ChartedWater.P(900,480),goal);
                // room: water to keep around a leg, metres. The Northbound's farthest corner is 17.6 m from her middle.
                bool Way(V p,float room)
                {
                    V quay=ChartedWater.P(270,300); // Clear of the pier, so the leg can keep more room than the berth has.
                    if(map.Leg(quay,p,room))return true;
                    for(int e=100;e<1900;e+=50)for(int n=100;n<1400;n+=50)
                    {V via=ChartedWater.P(e,n);if(map.Leg(quay,via,room) && map.Leg(via,p,room))return true;}
                    return false;
                }
                Check(CrabGround.All==WhiteShelf.Crab && CrabGround.All.Length==new NorthboundShip().Stock.Length,"crab grounds");
                foreach(var g in CrabGround.All)
                    Check(Soundings.Suitable(g.Point,CrabGround.Radius) && Soundings.Depth(g.Point)>18 && Way(g.Point,18) &&
                        V.Distance(g.Point,WhiteShelf.Lantern)>WhiteShelf.LanternRoom+CrabGround.Radius,"no crab at "+g.Name);
                foreach(var b in map.Banks)Check(map.Clearance(b.Point)>30 && map.Depth(b.Point)>10 && Way(b.Point,6.3f),"no way to "+b.Name);
                Check(map.Clearance(WhiteShelf.Lantern)>WhiteShelf.LanternRoom,"room for the light");
                var w=new Watch();w.StartTrip(5);w.EnableGrounds(5);
                Check(w.Grounds.Groups.Length==1+map.Banks.Length && w.Grounds.Patch(w.Grounds.Groups[1].Center)==1,"schools");
                // The same scenery checks as Needle Sound's, with the scanned rock. Unity and Tools/Checks both run from the folder that holds Assets.
                var raw=System.IO.File.ReadAllBytes("Assets/Minnow/Art/WhiteShelf/Scans.bytes");
                var scans=new float[raw.Length/4];Buffer.BlockCopy(raw,0,scans,0,raw.Length);
                int faces=0; // Triangles in all.
                var used=new System.Collections.Generic.HashSet<string>(); // Surfaces that the pieces have.
                foreach(var part in new WhiteShelfArt(scans).Pieces)
                {
                    bool scan=part.Surface==WhiteShelfArt.Scan; // Scanned rock, which also says how much snow lies on each corner.
                    used.Add(part.Surface);
                    Check(scan || part.Surface==WhiteShelfArt.Lamp || WhiteShelfArt.Surfaces.Contains(part.Surface),"unknown surface "+part.Surface);
                    Check(part.Points.Count%3==0 && part.Normals.Count==part.Points.Count && part.Uv.Count==part.Points.Count &&
                        part.Cover.Count==(scan?part.Points.Count:0) && part.Cover.All(c=>c>=0 && c<=1),"lists differ");
                    for(int i=0;i<part.Points.Count;i+=3,faces++)
                    {
                        V a=part.Points[i],across=V.Cross(part.Points[i+1]-a,part.Points[i+2]-a); // First corner, and the way the face looks.
                        if(across.Length()>1e-5f && !(V.Dot(across,part.Normals[i]+part.Normals[i+1]+part.Normals[i+2])>0)) // Slivers have no side.
                            throw new Exception("face lit from behind "+ChartedWater.EN(a));
                        for(int k=i;k<i+3;k++) // The hills run on past the chart, which counts as land.
                            if(!(part.Points[k].Y<=.5f || map.Clearance(part.Points[k])<=3))throw new Exception("scenery over open water "+ChartedWater.EN(part.Points[k]));
                    }
                }
                Check(faces>150000 && faces<=400000 && used.Contains(WhiteShelfArt.Scan),"scenery of "+faces+" triangles");
                Check(new WhiteShelfArt(null).Pieces.All(q=>q.Surface!=WhiteShelfArt.Scan),"no scans, no scanned rock");
            }
            finally{Region.Use(RegionId.GullInlet);}
            Check(CrabGround.All!=WhiteShelf.Crab && CrabGround.All.Length==WhiteShelf.Crab.Length,"Gull Inlet's crab again, and as many grounds");
        }
        static void NeedleWater()
        {
            var map=NeedleSound.Map;
            try
            {
                Region.Use(RegionId.NeedleSound);
                Check(Soundings.Depth(Harbor.Berth)>4 && !Region.Shoal(Harbor.Berth) && Region.Shoal(map.Stacks[0].Point+V.UnitX*20),"berth and warning");
                V beach=map.Stacks[0].Point+V.UnitX*(map.Stacks[0].Radius+4); // Four metres off a needle, where Tin Minnow touches.
                Check(map.Depth(beach)<Shoals.Draft && map.Depth(beach+V.UnitX*12)>4,"the bottom does not rise to the shore");
                foreach(var land in map.Land)WalkShore(map.Clearance,land);
                foreach(var stack in map.Stacks)
                {
                    WalkShore(map.Clearance,NeedleArt.Rim(stack));
                    SailAt(map.Clearance,map.Bare,stack.Point+Soundings.Unit(70)*(stack.Radius+60),stack.Point);
                }
                foreach(var goal in new[]{ChartedWater.P(1115,580),ChartedWater.P(700,-50),ChartedWater.P(700,1100),ChartedWater.P(2200,800)})SailAt(map.Clearance,map.Bare,ChartedWater.P(850,480),goal);
                // Every ground is deep, clear of rock, and at most one turn away from the quay.
                void Reach(V p,string name,float room)
                {
                    bool Turn()
                    {
                        for(int e=100;e<1900;e+=50)for(int n=100;n<1400;n+=50)
                        {V via=ChartedWater.P(e,n);if(map.Leg(Harbor.Berth,via) && map.Leg(via,p))return true;}
                        return false;
                    }
                    Check(map.Clearance(p)>room && map.Depth(p)>15 && (map.Leg(Harbor.Berth,p) || Turn()),"no way to "+name);
                }
                foreach(var g in map.Bottom)Reach(g.Point,g.Name,80);
                foreach(var b in map.Banks)Reach(b.Point,b.Name,40);
                // The scenery stands on the land the rules know, and leaves the sea open.
                // Every part has a surface, its lists match, and every face looks the way it is lit.
                var art=new NeedleArt();int faces=0; // faces: triangles in all.
                Check(art.Lamps.Count>=4 && art.Lamps.All(l=>l.At.Y>NeedleArt.Deck+1.5f && l.At.Y<9),"quay lamps hang over the quay");
                var heights=new[]{.05f,1,1.5f,1.8f}; // Where rock is measured against the walls, metres above the water.
                foreach(var part in art.Pieces)
                {
                    Check(part.Surface==NeedleArt.Lamp || NeedleArt.Surfaces.Contains(part.Surface),"unknown surface "+part.Surface);
                    Check(part.Points.Count%3==0 && part.Normals.Count==part.Points.Count && part.Uv.Count==part.Points.Count,"lists differ");
                    for(int i=0;i<part.Points.Count;i+=3,faces++)
                    {
                        V a=part.Points[i],across=V.Cross(part.Points[i+1]-a,part.Points[i+2]-a); // First corner, and the way the face looks.
                        for(int k=0;k<3;k++)
                        {
                            V p=part.Points[i+k];
                            // From the water to a swimmer's head, no rock stands outside the walls. Cut every edge, because slanted ones pass between corners.
                            V q=part.Points[i+(k+1)%3]; // The next corner.
                            foreach(float y in heights)
                            {
                                if((p.Y<y)==(q.Y<y))continue;
                                V cut=V.Lerp(p,q,(y-p.Y)/(q.Y-p.Y));float past=map.Shore(cut); // Where the edge passes that height, and metres outside the wall there.
                                if(past>.01f)throw new Exception($"rock {past:0.000} m outside a wall {ChartedWater.EN(cut)} height {y}");
                            }
                            if(!(V.Dot(across,part.Normals[i+k])>0))throw new Exception("face lit from behind "+ChartedWater.EN(p));
                            var en=ChartedWater.EN(p); // Chart metres. The island's hilltop must have no face so steep that it turns black when the sun is behind it.
                            if(k==0 && part.Surface=="Turf" && en.X>1000 && en.X<1240 && en.Z>480 && en.Z<680 &&
                                Enumerable.Range(i,3).Min(c=>part.Points[c].Y)>66 && MathF.Abs(across.Y)<.64f*across.Length())throw new Exception("steep grass on the island "+en);
                            foreach(var stack in map.Stacks) // No rock stands outside a needle's wall. Ledges may overhang it a little, above everyone's head.
                            {
                                float off=Inlet.Range(p,stack.Point)-stack.Radius; // Metres outside the wall.
                                if(p.Y<4 && off>(p.Y<2.4f?.01f:.7f) && off<3)throw new Exception($"rock {off:0.00} m outside a needle's wall {ChartedWater.EN(p)} height {p.Y:0.0}");
                            }
                            if(p.Y>.5f && map.Shore(p)>3)throw new Exception("scenery over open water "+ChartedWater.EN(p));
                        }
                    }
                }
                Check(faces>150000 && faces<=440000,"scenery of "+faces+" triangles");
                Check(art.FoldedStrips==0,art.FoldedStrips+" folded strips of wet rock round the island");
                var w=new Watch();w.StartTrip(5);w.FitLine(true);w.EnableGrounds(5);
                Check(w.Grounds.Groups.Count(g=>g.Species==StockKind.Cod)==8 && w.Grounds.Groups.Where(g=>g.Species==StockKind.Halibut).Sum(g=>g.Stock)==17 &&
                    w.Grounds.Patch(w.Grounds.Groups[1].Center)==1,"schools");
            }
            finally{Region.Use(RegionId.GullInlet);}
            var offers=Enumerable.Range(0,60).Select(n=>(Early:Contracts.Offers(Firm(n),2,4,600,x=>x==Installation.LineKit),
                Later:Contracts.Offers(Firm(n),3,4,600,x=>x==Installation.LineKit))).ToArray();
            Check(offers.All(o=>o.Early.All(c=>c.Region!=RegionId.NeedleSound)) &&
                offers.Count(o=>o.Later.Any(c=>c.Region==RegionId.NeedleSound))>=20,"offered from contract three");
        }
        // Signing fits the kit the contract needs, if the company has it.
        static void KitForFish()
        {
            var firm=Tester();
            RailKit Kit(MarketFish fish)=>firm.Book.Trade.KitFor(fish,RailKit.None);
            Check(Kit(MarketFish.Cod)==RailKit.None && Kit(MarketFish.Herring)==RailKit.None,"no kit owned");
            Check(firm.TestGear(Installation.LineKit,true) && firm.TestGear(Installation.Net,true),"both kits");
            Check(Kit(MarketFish.Cod)==RailKit.Longline && Kit(MarketFish.Halibut)==RailKit.Longline && Kit(MarketFish.Herring)==RailKit.Net &&
                firm.Book.Trade.KitFor(MarketFish.Mackerel,RailKit.Longline)==RailKit.Longline,"kit for the fish");
        }
        // A company with both big boats gets the one that catches the contract's fish until the captain picks, also after a reload.
        static void BoatForFish()
        {
            var both=new[]{Installation.Heron,Installation.Northbound}; // What the company owns.
            foreach(var r in Region.All)foreach(var fish in r.Fish)
            {
                var job=new Contract(r.Id,fish,3,100,TripWeather.Fair,ThreatKind.None);
                var plan=CatchPlan.All.FirstOrDefault(p=>p.Fish==fish && p.Ready(both.Contains)); // How she fishes it, or null where neither boat can.
                if(plan!=null)Check(Contracts.ForHeron(job)==plan.Heron,fish+" in "+r.Name);
            }
            Contract Loose(RegionId place)=>new Contract(place,MarketFish.Herring,3,100,TripWeather.Fair,ThreatKind.None,false); // A job where every sale counts.
            Check(!Contracts.ForHeron(Loose(RegionId.GullInlet)) && Contracts.ForHeron(Loose(RegionId.IceStrait)),"the Northbound only where she finds crab");
            Check(Contracts.OnlyBoat(Loose(RegionId.GullInlet))==null && Contracts.ForHeron(Loose(RegionId.GullInlet),RailKit.Drum) && !Contracts.ForHeron(Loose(RegionId.IceStrait),RailKit.None),"the captain's pick where every sale counts");
            // A company with both, whose captain picks the wrong one, on the day it signs, on a later day and on a day played again after a reload.
            foreach(var fish in new[]{MarketFish.Skipjack,MarketFish.KingCrab})
            {
                bool heron=fish==MarketFish.Skipjack;             // Whether the Blue Heron is the right boat.
                string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")); // The save.
                var p=new Payday(Company.Test(),b=>PortCodec.Save(file,b),5);p.Join(new Guid(1,2,3,4,5,6,7,8,9,10,11),"Tester",1);
                Check(p.TestMoney(100000,0) && p.TestGear(Installation.Heron,true) && p.TestGear(Installation.Northbound,true) && p.TestDay(8,1),"both boats");
                int At()=>Array.FindIndex(p.Book.Offers(),o=>o.Fish==fish); // Place of the job on the desk, or -1.
                for(int n=0;At()<0;n++)Check(n<20 && p.Reroll(1,p.Book.Revision,p.Book.RerollCost),"never offered "+fish);
                void Right(string when)=>Check(Contracts.ForHeron(p.Book.Contract,heron?RailKit.None:RailKit.Drum)==heron && Contracts.ForHeron(p.Book.Contract,null)==heron,fish+" "+when);
                Check(Contracts.OnlyBoat(p.Book.Offers()[At()])==(heron?Boat.BlueHeron:Boat.Northbound),"what the desk shows for "+fish);
                Check(p.Depart(1,p.Book.Revision,At()),"signs");Right("on the first day");
                ReturnToBuyer(p);Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) && p.Pay(1,p.Book.Revision,new[]{0}),"sold");Right("between days");
                Check(p.Depart(1,p.Book.Revision),"second day");Right("on a later day");
                p=new Payday(PortCodec.Load(file),_=>{},6);p.Join(new Guid(1,2,3,4,5,6,7,8,9,10,11),"Tester",1);
                Check(p.Book.Stage==TripStage.Replay && p.Depart(1,p.Book.Revision),"plays it again");Right("after a reload");
                foreach(string suffix in new[]{"",".lock",".new"})File.Delete(file+suffix);
            }
        }
        static void RegionSwitch()
        {
            V deep=BellWater.P(1300,1000),beach=BellWater.P(150,800); // Open water, and dry land, at Bell Bank.
            float gull=Soundings.Depth(deep);
            // The chart follows the region, even when neither its centre nor its zoom changes.
            var chart=new Plotter(new byte[48*60*44]);var plot=new PlotState();
            byte[] Page(Plotter c){c.Draw(Dock(),plot,600,false,0,0);return (byte[])c.Pixels.Clone();} // One drawn screen.
            var home=Page(chart);
            chart.Trace(Harbor.Berth);chart.Trace(Harbor.Berth+V.UnitX*20); // A short trail, gone after the move.
            Check(!Page(chart).SequenceEqual(home),"trail drawn");
            try
            {
                Region.Use(RegionId.BellBank);
                Check(Region.Now.Name=="Bell Bank" && Soundings.Depth(deep)==BellWater.Map.Depth(deep) && Soundings.Depth(deep)!=gull,"depth");
                Check(InletShore.Open(deep,true) && !InletShore.Open(beach,true) && !Soundings.Leg(deep,beach) &&
                    Soundings.Leg(BellWater.Routes[1][0],BellWater.Routes[1][1],1),"coast");
                Check(Banks.All.All(b=>BellWater.Map.Depth(b.Point)>5) && HerringGround.All.Length==7 && BottomGround.All.Length==0,"grounds");
                WalkShore(p=>BellWater.Map.Clearance(p),BellWater.Land[1]);
                // Sail at the reef, a buoy, an island and all four edges. The boat always stops short, and a clear course is never touched.
                foreach(var goal in new[]{BellWater.Reef,BellWater.Low,BellWater.P(900,400),BellWater.P(2100,1000),BellWater.P(1300,1600),BellWater.P(1200,-100)})
                    SailAt(p=>BellWater.Map.Clearance(p),p=>BellWater.Map.Bare(p),goal==BellWater.Low?BellWater.P(520,570):BellWater.P(1300,740),goal);
                V speed=new V(5,.4f,1); // Metres a second, with some heave.
                foreach(var route in BellWater.Routes)foreach(var stop in route.Skip(1))Check(Region.Fend(stop,speed,3.5f,10)==speed,"clear course");
                Check(!Region.Shoal(Harbor.Berth) && !Region.Shoal(deep) && Region.Shoal(BellWater.Reef+V.UnitX*130),"shoal warning");
                // A net trip finds herring, and rods cannot reach them.
                var w=new Watch();w.StartTrip(5);w.EnableGrounds(5);
                var herring=w.Grounds.Groups.Where(g=>g.Species==StockKind.Herring).ToArray();
                Check(herring.Length==8 && herring.Count(g=>g.Feeding>0 && Inlet.Range(g.Center,Harbor.Berth)<600)==3 && herring.All(g=>w.Grounds.Patch(g.Center)==-1) &&
                    w.Grounds.Patch(w.Grounds.Groups[1].Center)==1,"schools");
                var lines=w.Grounds.Groups.Skip(1+herring.Length+1).ToArray(); // The mackerel schools beside the practice's own one.
                Check(lines.Length==5 && lines.All(g=>g.Species==StockKind.Mackerel && w.Grounds.Patch(g.Center)==g.Id),"mackerel for rods all over the map");
                // Each feeding school stays on its charted ground, so the net readout can say "On West lip".
                for(int t=0;t<60*600;t++)
                {
                    w.Grounds.Advance(Harbor.Berth,0,0);
                    foreach(var (school,ground) in new[]{(2,0),(4,1),(5,2),(6,3),(7,4),(8,5),(9,6)}) // Numbers in Groups and in Herring.
                        Check(Inlet.Range(w.Grounds.Groups[school].Center,HerringGround.All[ground].Point)<=HerringGround.Width,"school left its ground");
                }
                var away=Page(chart);
                Check(!away.SequenceEqual(home) && away.SequenceEqual(Page(new Plotter(new byte[48*60*44]))),"chart of the new region");
            }
            finally{Region.Use(RegionId.GullInlet);}
            Check(Page(chart).SequenceEqual(home),"chart back home");
            Check(Region.Fend(BellWater.Reef,V.UnitX,3,6.3f)==V.UnitX && Soundings.Depth(deep)==gull && Banks.All.Length==21 && InletShore.Open(deep,true),"back in Gull Inlet");
        }
    }
}
