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
        static readonly Guid OldHost=new Guid(1,2,3,4,5,6,7,8,9,10,11),OldMate=new Guid(2,2,3,4,5,6,7,8,9,10,11);

        // Opens a save with both players aboard. seed: for the days still to come.
        static Payday Open(string path)
        {
            var p=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),9);
            Check(p.Join(OldHost,"Skipper",1)==0 && p.Join(OldMate,"Mate",2)==1,"crew back");
            return p;
        }
        // Sails and settles one day with a full chest of mackerel. offer: contract to sign, when one is due.
        static void Work(Payday p,int offer=0)
        {
            Check(p.Depart(1,p.Book.Revision,offer),"depart");ReturnToBuyer(p);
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
                var stale=Open(path); // A second copy of the game with the same company open.
                Check(p.Depart(1,p.Book.Revision,2) && p.Book.Period==2 && p.Book.Target==desk[2].Target && p.Book.Contract.Equals(desk[2]) &&
                    p.Book.Banked==0 && p.Book.Cash==1550,"signed");
                Check(!stale.Depart(1,stale.Book.Revision,1) && stale.Frozen,"stale copy refused");
                p=Open(path);
                Check(p.Book.Stage==TripStage.Replay && p.Book.Contract.Equals(desk[2]) && p.Book.Trade.History.Count==3 && p.Book.Cash==1550,"reload");

                Put(ClearedSave);
                // A shop purchase can be the first thing written to an old save.
                p=Open(path);
                Check(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,Installation.Net,600,x=>true) && Open(path).Book.Cash==950,"shop opens");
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
                    p.Book.Trade.Owns(Installation.Net) && p.Book.Contract.Equals(Contract.Classic(1120)),"commercial save");
                Work(p);Work(p);p=Open(path);
                Check(p.Book.Continue && p.Book.Banked==1800 && p.Book.Trade.History.Count==3,"commercial save goes on");

                Put(TestSave);
                p=Open(path);
                Check(p.Book.Testing && p.Book.Period==2 && p.Book.Cash==1400 && p.TestMoney(10,0) && Open(path).Book.Cash==1410,"test save");

                // An ordinary company may not be replaced by a different one, even at the right step.
                Put(ClearedSave);
                var other=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),9);
                other.Join(OldHost,"Skipper",1);other.Join(OldMate,"Mate",2);
                Put(PaidSave);
                Check(!other.Depart(1,other.Book.Revision) && other.Frozen,"another company");
            }
            finally{Directory.Delete(dir,true);}
        }
        // Thirty contracts in a row with rods alone, checking books, saves and what guests receive on the way.
        static void CareerEndless()
        {
            byte[] disk=null;int biggest=0;
            var p=new Payday(new Company(),b=>{},4);
            p.Join(OldHost,"Skipper",1);p.Join(OldMate,"Mate",2);
            var past=new System.Collections.Generic.List<int>(); // Seeds of every day so far.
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
                Check(p.Book.Continue && p.Book.Period==period && p.Book.Days.Count==p.Book.Contract.Days && p.Book.Cash==opening+600*p.Book.Days.Count &&
                    (period==1 || p.Book.Contract.Equals(desk[0])),"contract "+period);
            }
            Check(past.Distinct().Count()>past.Count*9/10 && biggest<2000,"days differ, and reports stay small "+biggest);
        }
        static void CareerDesk()
        {
            // Whatever a company buys while it chooses, and in any order, the job it bought for stays and every job can be fished.
            var items=(Installation[])Enum.GetValues(typeof(Installation));
            var dice=new Random(12);int bought=0;
            foreach(int seats in new[]{2,3,4,5,6})
            foreach(int period in new[]{2,3,4,5,6,7,9,14,40})
            foreach(int cash in new[]{0,300,700,1200,1900,2500,3600,6000,12000})
            foreach(var fleet in Fleets)
            for(int n=0;n<8;n++)
            {
                Func<Installation,bool> then=x=>Array.IndexOf(fleet,x)>=0;
                var desk=Contracts.Offers(Firm(n),period,seats,cash,then);
                Check(desk.SequenceEqual(Contracts.Desk(Firm(n),period,seats,cash,then,cash,then)),"nothing bought");
                var owned=fleet.ToList();int left=cash; // Gear and money after each purchase.
                foreach(var buy in items.OrderBy(x=>dice.Next()))
                {
                    if(Commercial.Cost(buy)>left || !Commercial.Allowed(buy,period-1,owned.Contains))continue;
                    var before=owned.ToArray();
                    var shown=Contracts.Desk(Firm(n),period,seats,cash,then,left,x=>Array.IndexOf(before,x)>=0); // Desk before this purchase.
                    owned.Add(buy);left-=Commercial.Cost(buy);bought++;
                    var after=Contracts.Desk(Firm(n),period,seats,cash,then,left,owned.Contains);
                    Check(after.Length==3 && after.Select(o=>(o.Region,o.Fish,o.Days)).Distinct().Count()==3 &&
                        after.All(o=>o.Target>0 && Contracts.PlanFor(o,period,left,owned.Contains)!=null) &&
                        Contracts.PlanFor(after[0],period,left,owned.Contains).Ready(owned.Contains),"desk after buying "+buy);
                    for(int i=0;i<3;i++)
                        if(desk[i].Equals(shown[i]) && CatchPlan.All.Any(p=>p.Fish==desk[i].Fish && p.Buy==buy &&
                            !p.Ready(x=>Array.IndexOf(before,x)>=0) && p.Ready(owned.Contains) && desk[i].Target<=p.Day*desk[i].Days*7/8))
                            Check(after[i].Equals(desk[i]),"bought for this job");
                }
            }
            Check(bought>5000,"purchases tried "+bought);
            // The case that once left a company without a desk.
            Check(Contracts.Desk(Firm(0),6,2,1900,x=>false,1600,x=>x==Installation.LineKit).Length==3,"one line kit");
        }
    }
}
