using System;
using System.IO;
using System.Linq;

namespace Minnow
{
    // Companies that go on past contract one, and the saves they come from.
    public static partial class Scenarios
    {
        // Real saves written by the game before contracts were generated, commit 85133ee. Host "Skipper", guest "Mate".
        // Each day sold six boxes of mackerel and paid wages of $100 and $50.
        const string ClearedSave= // Ordinary company, contract one just cleared.
            "Q0ZZNAEFCQAAABEAAABIAwAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVyLAEAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdG"+
            "WWAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAAMBAAAAAQAAAMgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACRJAgAAAAAAAAACAAAAAAEAAAACZAAAADIAAAAGECcAABAnAAAQ"+
            "JwAAECcAABAnAAAQJwAAAgAAAAAAAAAAAgAAAPAeAACKAgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAmQAAAAyAAAABhAnAAAQJwAAECcAAB"+
            "AnAAAQJwAAECcAAAIAAAAAAAAAAAMAAADfPQAATAQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAJkAAAAMgAAAAYQJwAAECcAABAnAAAQJwAA"+
            "ECcAABAnAAACAAAAAAAAAADWTV1OFjjUF1Y5LAw1RjIZag8JL0+s1yb8oxl/eD4Mmg==";
        const string PaidSave= // Ordinary company after day one.
            "Q0ZZNAEEAwAAAAcAAABIAwAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVyZAAAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdG"+
            "UyAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAAEBAAAAAQAAAMgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACRJAgAAAAAAAAACAAAAAAEAAAACZAAAADIAAAAGECcAABAnAAAQ"+
            "JwAAECcAABAnAAAQJwAAAgAAAAAAAAAA3CemCv92nPTyKxVLqEHFk5TorduAKfO8VUtEwD9pmhQ=";
        const string SailingSave= // Commercial build, bought the net, closed during day two of contract two.
            "Q0ZZNQEBDgAAABgAAABgBAAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVykAEAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdG"+
            "XIAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAI1KBRVxFZZPiLjmbbQuSau/lNRACaQfSJYYwVX+s8KbAkgDAAABAwAKAAAAAFgCAAACAQAAAAEAAADIAAAAAAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAmQAAAAyAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAIAAAAAAAAAAAAAAgAAAPAeAACKAgAAAAAAAAAAAAAAAA"+
            "AAAAAAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAmQAAAAyAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAIAAAAAAAAAAAAAAwAAAN89AABMBAAAAAAAAAAAAAAAAAAA"+
            "AAAAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAmQAAAAyAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAIAAAAAAAAAAAAAAQAAAM5cAAC2AwAAAAAAAAAAAAAAAAAAAA"+
            "AAAAAAAAAkSQIAAAAAAAAAAgAAAAABAAAAAmQAAAAyAAAABhAnAAAQJwAAECcAABAnAAAQJwAAECcAAAIAAAAAAAAAAAAAAgAAAL17AAB4BQAA/////wAAAAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAAAAAAAAgAAAAABAAAAAAAAAABbNVaCI0u0ssJRXSCddlPz/mzYno4nJ0RtwVhlPI87Eg==";
        const string TestSave= // Test company with the net, after day one of contract two.
            "Q0ZZVAEEDQAAABcAAABgBAAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVykAEAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdG"+
            "XIAAAAAAAAAAEAAAAAAQAAAAABAAAAAAEAAGD/j6AQLLpGsB/hxuDRToKInndRKKXMSbj2XrRSM1lxAkgDAAABAwAKAAAAAFgCAADIAAAAAQEAAAABAAAAyAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAJkAAAAMgAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAAIAAADwHgAAigIAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAJkAAAAMgAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAAMAAADfPQAATAQAAAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAJkAAAAMgAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAAEAAADOXAAAtgMAAAAAAAAAAAAAAA"+
            "AAAAAAAAAAAAAAJEkCAAAAAAAAAAIAAAAAAQAAAAJkAAAAMgAAAAYQJwAAECcAABAnAAAQJwAAECcAABAnAAACAAAAAAAAAAAAAKFYGdafKki8+NuEZgUE5tvvD9hBfTno"+
            "Q5gaNH5ju69n";
        // Two more, written by commit beed9c96 before price went by size. Day one is sold and not paid out: a box of four fresh mackerel, one with a
        // fresh, a cooling and a spoiled one, and a spoiled one in the tub. The rod fish lost $30 of $200.
        const string WarmSave= // Ordinary company.
            "Q0ZZNAEDAgAAAAYAAABIAwAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVyAAAAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdGUAAAAAAAAA"+
            "AAEAAAAAAQAAAAABAAAAAAEAAAEBAAAAAQAAAMgAAAD/////MHUAAAEAAADiBAAAAAAAABwAAAAAAAAAAAACAAAAAAEAAAAAAhAnAAB2FgAAAgAAAAAAAAAAYYAOo0jf7UzYSGKInrKj"+
            "aoyhFixDVHBI5ANnOa7beGE=";
        const string WarmTestSave= // Test company with the longline, and a spoiled gutted cod and a fresh whole one besides.
            "Q0ZZVQEDAwAAAAgAAABIAwAAAAAAAP////8CAQAAAAIAAwAEBQYHCAkKCwdTa2lwcGVyAAAAAAAAAAABAAAAAAEAAAAAAQAAAAABAAACAAAAAgADAAQFBgcICQoLBE1hdGUAAAAAAAAA"+
            "AAEAAAAAAQAAAAABAAAAAAEAAHY809kQRbFCn1x2li6iw9G9+kgrOogvRJByLs1PwXwCAQABA0gDAAAAAAEAAAABAAAABAAAAADIAAAAAQEAAAABAAAAyAAAAP////8wdQAAAQAAAOIE"+
            "AAAAAAAAHAAAAAAAAAAAAAIAAAAAAQAAAAACECcAAHYWAAACAAAAAAAAAAACAAEAAAAAAAAAAAUAAAAABAAAAADeDQAABQEwdQAAAQABAAAAAAAAAAEFAAAAAQQwdQAA3g0AAAUBMHUA"+
            "AAAAlFPystqNJdRTc0JIwz5jwRgZV7An0EQIBhBKeLljEos=";
        static readonly Guid OldHost=new Guid(1,2,3,4,5,6,7,8,9,10,11),OldMate=new Guid(2,2,3,4,5,6,7,8,9,10,11);

        // Opens a save with both players aboard. seed: for the days still to come.
        static Payday Open(string path)
        {
            var p=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),9);
            Check(p.Join(OldHost,"Skipper",1)==0 && p.Join(OldMate,"Mate",2)==1,"crew back");
            return p;
        }
        // Turns the signed job into one from before only its own fish counted, for tests about money and days that always sell mackerel, and keeps its quota to what those rods bring. What a job counts: ContractFish.
        static void AnyFish(Payday p)
        {
            var c=p.Book.signed;
            if(c.Strict)p.Book.signed=new Contract(c.Region,c.Fish,c.Days,p.Book.Target=Math.Min(c.Target,300*c.Days),c.Weather,c.Threat,false,c.List);
        }
        // Sails and settles one day with a full chest of mackerel. offer: contract to sign, when one is due.
        static void Work(Payday p,int offer=0)
        {
            Check(p.Depart(1,p.Book.Revision,offer),"depart");ReturnToBuyer(p);
            AnyFish(p);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),RodLoad(6)) && p.Pay(1,p.Book.Revision,new[]{0,0}),"day");
        }
        static void CareerOldSaves()
        {
            string dir=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            try
            {
                string path=Path.Combine(dir,"company");
                void Put(string save)=>File.WriteAllBytes(path,Convert.FromBase64String(save));

                Put(ClearedSave);
                var before=File.ReadAllBytes(path);
                var p=Open(path);var desk=p.Book.Offers();
                Check(p.Book.Cash==1550 && p.Book.Continue && p.Book.Period==1 && desk.Length==3,"a finished company goes on");
                Check(before.SequenceEqual(File.ReadAllBytes(path)) && desk.SequenceEqual(Open(path).Book.Offers()),"looking changes nothing");
                Check(p.Book.Contract.List==Prices.First && desk.All(c=>c.List==Prices.Now),"finished jobs keep the old prices, and the next one has today's");
                var stale=Open(path); // A second copy of the game with the same company open.
                int pick=Array.FindLastIndex(desk,p.Book.Equipped),shop=Array.FindIndex(desk,c=>!p.Book.Equipped(c)); // One to sign now, and one that needs gear.
                Check(shop>0 && !p.Depart(1,p.Book.Revision,shop) && !p.Frozen,"gear comes first");
                Check(p.Depart(1,p.Book.Revision,pick) && p.Book.Period==2 && p.Book.Target==desk[pick].Target && p.Book.Contract.Equals(desk[pick]) &&
                    p.Book.Banked==0 && p.Book.Cash==1550,"signed");
                Check(!stale.Depart(1,stale.Book.Revision) && stale.Frozen,"stale copy refused");
                p=Open(path);
                Check(p.Book.Stage==TripStage.Replay && p.Book.Contract.Equals(desk[pick]) && p.Book.Trade.History.Count==3 && p.Book.Cash==1550,"reload");

                Put(ClearedSave);
                // A shop purchase can be the first thing written to an old save.
                p=Open(path);
                var buy=Contracts.PlanFor(desk[shop],2,p.Book.Cash,p.Book.Trade.Owns).Buy.Value;int cost=Commercial.Cost(buy); // What the job needs.
                Check(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,buy,cost,x=>true) && Open(path).Book.Cash==1550-cost,"shop opens");
                Check(p.Book.Offers()[shop].Equals(desk[shop]) && p.Depart(1,p.Book.Revision,shop) && p.Book.Contract.Equals(desk[shop]),"bought, then signed");
                Put(ClearedSave);
                bool lost=true; // The first write reaches the disk but reports a failure.
                p=new Payday(PortCodec.Load(path),b=>{PortCodec.Save(path,b);if(lost){lost=false;throw new IOException("lost");}},9);
                p.Join(OldHost,"Skipper",1);p.Join(OldMate,"Mate",2);
                Check(!p.Depart(1,p.Book.Revision) && p.Frozen && p.Retry() && p.Book.Stage==TripStage.Sailing,"retry after a lost reply");

                Put(PaidSave);
                p=Open(path);
                Check(p.Book.Trade==null && p.Book.Cash==650 && p.Book.Contract.Days==3 && p.Book.Contract.Region==RegionId.GullInlet,"mid contract one");
                Work(p);Check(p.Book.Trade==null && p.Book.Stage==TripStage.Paid,"day two");
                Work(p);Check(p.Book.Continue && p.Book.Banked==1800 && Open(path).Book.Offers().SequenceEqual(p.Book.Offers()),"clears and goes on");

                Put(SailingSave);
                p=Open(path);
                Check(p.Book.Stage==TripStage.Replay && p.Book.Period==2 && p.Book.Target==1120 && p.Book.Cash==1400 && p.Book.Last.Day==2 &&
                    p.Book.Trade.Owns(Installation.Net) && p.Book.Contract.Equals(Contract.Classic(1120,Prices.First)),"commercial save");
                Work(p);Work(p);p=Open(path);
                Check(p.Book.Continue && p.Book.Banked==1800 && p.Book.Trade.History.Count==3,"commercial save goes on");

                Put(TestSave);
                p=Open(path);
                Check(p.Book.Testing && p.Book.Period==2 && p.Book.Cash==1400 && p.TestMoney(10,0) && Open(path).Book.Cash==1410,"test save");

                // The books of a day sold before price went by size stay as they were, also once this version has written them.
                foreach(var (save,gross,fresh,warm) in new[]{(WarmSave,171,20000,3000),(WarmTestSave,236,29000,5500)})
                {
                    Put(save);string mark=File.ReadAllText(path)[..4];p=Open(path);
                    for(int pass=0;pass<2;pass++)
                    {
                        var d=p.Book.Last;
                        Check((d.Gross,d.FreshCents,d.GradeLossCents,p.Book.Cash)==(gross,fresh,warm,200+gross),$"{mark} {pass}: ${d.Gross}, {d.FreshCents} fresh, {d.GradeLossCents} lost");
                        Check(d.Items.All(f=>f.Size<0),"no sizes");
                        if(pass==0){Check(p.Pay(1,p.Book.Revision,new[]{0,0}),"wages "+p.Error);p=Open(path);}
                    }
                    string now=File.ReadAllText(path)[..4];
                    Check(new[]{"CFYE","CFYF","CFYG"}.Contains(now) && now!=mark,"an older build refuses "+now);
                    // Marks of two test versions that kept only the deckhand or only the sizes. Nobody outside had them, so they are refused, never guessed at.
                    foreach(string odd in new[]{"CFYA","CFY7","CFYV","CFYB","CFY8","CFYW"})
                    {
                        var report=PortCodec.Report(p.Book);            // The books as a guest gets them, with their mark in the first four bytes.
                        System.Text.Encoding.ASCII.GetBytes(odd).CopyTo(report,0);
                        Check(Throws<Exception>(()=>PortCodec.ReadReport(report)),"refuses "+odd);
                    }
                }

                // An ordinary company may not be replaced by a different one, even at the right step.
                Put(ClearedSave);
                var other=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),9);
                other.Join(OldHost,"Skipper",1);other.Join(OldMate,"Mate",2);
                Put(PaidSave);
                Check(!other.Depart(1,other.Book.Revision) && other.Frozen,"another company");

                // Two companies of one host, both about to clear contract one at the same step. Neither may replace the other.
                Payday Third(string file,int seed)
                {
                    var c=new Payday(new Company(),b=>PortCodec.Save(file,b),seed);
                    c.Join(OldHost,"Skipper",1);c.Join(OldMate,"Mate",2);
                    Work(c);Work(c);
                    Check(c.Depart(1,c.Book.Revision),"day three");ReturnToBuyer(c);
                    Check(c.Bell(1,c.Book.Generation,c.Book.Lines,Dock(),RodLoad(6)),"sold");return c;
                }
                File.Delete(path);
                var first=Third(path,4);var second=Third(path+"2",5);
                Check(first.Book.Generation==second.Book.Generation,"same step");
                File.Copy(path+"2",path,true);before=File.ReadAllBytes(path);
                Check(!first.Pay(1,first.Book.Revision,new[]{0,0}) && first.Frozen && File.ReadAllBytes(path).SequenceEqual(before),"the other company is kept");
                Check(second.Pay(1,second.Book.Revision,new[]{0,0}) && second.Book.Continue,"its own file goes on");
            }
            finally{Directory.Delete(dir,true);}
        }
        // Thirty contracts in a row with rods alone, checking books, saves and what guests receive on the way.
        static void CareerEndless()
        {
            byte[] disk=null;int biggest=0;
            var p=new Payday(new Company(),b=>{},4);
            p.Join(OldHost,"Skipper",1);p.Join(OldMate,"Mate",2);
            var past=new System.Collections.Generic.List<int>(); // Seeds of every day so far. Each day brings 24 pieces of rod fish at $16.
            for(int period=1;period<=30;period++)
            {
                var desk=p.Book.Offers();
                Check(period==1 || desk.Length==3,"always offers");
                int opening=p.Book.Cash;
                do
                {
                    Work(p);
                    past.Add(p.Book.Last.Seed);
                    var d=p.Book.Last;var c=p.Book.Contract;
                    float power=new StormFront(d.Seed,0).Power;
                    Check(c.Weather!=TripWeather.Fair || power==0,"fair day");
                    disk=PortCodec.Report(p.Book);biggest=Math.Max(biggest,disk.Length);
                    var guest=PortCodec.ReadReport(disk);
                    Check(guest.Cash==p.Book.Cash && guest.Period==period && guest.Banked==p.Book.Banked && guest.Contract.Equals(c) &&
                        guest.Offers().SequenceEqual(p.Book.Offers()),"guest agrees");
                }while(p.Book.Stage==TripStage.Paid);
                Check(p.Book.Continue && p.Book.Period==period && p.Book.Days.Count==p.Book.Contract.Days && p.Book.Cash==opening+384*p.Book.Days.Count &&
                    (period==1 || (p.Book.Contract.Region,p.Book.Contract.Fish,p.Book.Contract.Days,p.Book.Contract.Target)==(desk[0].Region,desk[0].Fish,desk[0].Days,Math.Min(desk[0].Target,300*desk[0].Days))),"contract "+period);
            }
            Check(past.Distinct().Count()>past.Count*9/10 && biggest<2000,"days differ, and reports stay small "+biggest);
        }
        static void CareerDesk()
        {
            // Whatever a company buys while it chooses, and in any order, the job it bought for stays and every job can be fished.
            var items=(Installation[])Enum.GetValues(typeof(Installation));
            var dice=new Random(12);int bought=0,moved=0; // moved: jobs bought for that were not on the first desk.
            foreach(int seats in new[]{2,3,4,5,6})
            foreach(int period in new[]{2,3,4,5,6,7,9,14,40})
            foreach(int cash in new[]{0,300,700,1200,1900,2500,3600,6000,12000})
            foreach(var fleet in Fleets)
            for(int n=0;n<8;n++)
            {
                Func<Installation,bool> then=x=>Array.IndexOf(fleet,x)>=0;
                var desk=Contracts.Offers(Firm(n),period,seats,cash,then);
                Check(desk.SequenceEqual(Contracts.Desk(Firm(n),period,seats,cash,then,Array.Empty<Purchase>())),"nothing bought");
                var owned=fleet.ToList();int left=cash; // Gear and money after each purchase.
                var orders=new System.Collections.Generic.List<Purchase>();
                foreach(var buy in items.OrderBy(x=>dice.Next()))
                {
                    if(Commercial.Cost(buy)>left || !Commercial.Allowed(buy,period-1,owned.Contains))continue;
                    var before=owned.ToArray();
                    var shown=Contracts.Desk(Firm(n),period,seats,cash,then,orders); // Desk before this purchase.
                    owned.Add(buy);left-=Commercial.Cost(buy);bought++;orders.Add(new Purchase(0,0,0,buy,Commercial.Cost(buy)));
                    var after=Contracts.Desk(Firm(n),period,seats,cash,then,orders);
                    Check(after.Length==3 && after.Select(o=>(o.Region,o.Fish,o.Days)).Distinct().Count()==3 &&
                        after.All(o=>o.Target>0 && Contracts.PlanFor(o,period,left,owned.Contains)!=null) &&
                        Contracts.PlanFor(after[0],period,left,owned.Contains).Ready(owned.Contains),"desk after buying "+buy);
                    for(int i=0;i<3;i++)
                        // Also for an offer that only came onto the desk after an earlier purchase.
                        // A shark job is only ever for the net, so buying the Blue Heron takes it away.
                        if((shown[i].Threat!=ThreatKind.Sharks || buy==Installation.Net) && CatchPlan.All.Any(p=>p.Fish==shown[i].Fish && p.Buy==buy &&
                            !p.Ready(x=>Array.IndexOf(before,x)>=0) && p.Ready(owned.Contains) && shown[i].Target<=Contracts.Most(Region.Of(shown[i].Region),p,shown[i].Days)))
                        {
                            Check(after[i].Equals(shown[i]),"bought for this job");
                            if(!desk[i].Equals(shown[i]))moved++;
                        }
                }
            }
            Check(bought>5000 && moved>20,$"purchases tried {bought}, for later offers {moved}");
            // The case that once left a company without a desk.
            Check(Contracts.Desk(Firm(0),6,2,1900,x=>false,new[]{new Purchase(0,0,0,Installation.LineKit,300)}).Length==3,"one line kit");
        }
    }
}
