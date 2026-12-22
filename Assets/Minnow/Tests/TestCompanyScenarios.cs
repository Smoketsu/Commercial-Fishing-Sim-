using System;
using System.IO;
using System.Linq;

namespace Minnow
{
    // Rules behind the host's test menu. The menu itself needs Unity, see TestMenuSmoke.
    public static partial class Scenarios
    {
        // A hosted test company with this many players aboard. save: where commits go, nowhere by default.
        static Payday Tester(int crew=1,Action<Company> save=null)
        {
            var p=new Payday(Company.Test(),save??(b=>PortCodec.ReadReport(PortCodec.Report(b))),5);
            for(int i=1;i<=crew;i++)Check(p.Join(Guid.NewGuid(),"Tester "+i,(ulong)i)==i-1,"test crew");
            return p;
        }
        static void TestCompanyLedger()
        {
            var p=Tester(2);
            Check(p.TestMoney(1000,250) && p.Book.Cash==1200 && p.Book.Members.All(m=>m.Wallet==250),"money");
            Check(!p.TestMoney(-1,0) && !p.TestMoney(0,-1) && !p.TestMoney(int.MaxValue,0) && !p.TestMoney(0,int.MaxValue),"money limits");
            foreach(Installation item in Enum.GetValues(typeof(Installation)))
                Check(p.TestGear(item,true) && !p.TestGear(item,true) && p.Book.Trade.Owns(item) && p.Book.Cash==1200,"fit "+item);
            Check(!p.TestGear((Installation)99,true),"unknown gear");
            foreach(Installation item in Enum.GetValues(typeof(Installation)))
                Check(p.TestGear(item,false) && !p.Book.Trade.Owns(item),"remove "+item);
            Check(p.TestCrew() && p.Book.Members.All(m=>m.Training.Has(Gear.Boots) && m.Training.Has(Gear.Coat) &&
                Enumerable.Range(0,4).All(j=>m.Training.Level(j)==20)),"crew");

            // Topping up a company that pays out every day must stop before the save would be refused.
            var rich=Tester(6);bool refused=false;
            for(int day=0;day<20;day++)
            {
                int gap=Payday.TestCashLimit-rich.Book.Cash,room=Payday.TestStartLimit-rich.Book.Start; // Dollars to the cash limit and to the start limit.
                Check(rich.TestMoney(gap,0)==(gap<=room) && !rich.Frozen,"top up "+day);refused|=gap>room;
                Check(rich.Depart(1,rich.Book.Revision),"rich day");ReturnToBuyer(rich);
                Check(rich.Bell(1,rich.Book.Generation,rich.Book.Lines,Dock(),RodLoad(6)) &&
                    !rich.Pay(1,rich.Book.Revision,new[]{Payday.MaxWage+1,0,0,0,0,0}) &&
                    rich.Pay(1,rich.Book.Revision,Enumerable.Repeat(Payday.MaxWage,6).ToArray()),"most wages");
            }
            Check(refused,"start limit reached");
            // Jumping to a day starts the books again with today's cash, which must fit the same limit.
            var over=Tester();over.Book.Start=Payday.TestStartLimit+1;
            Check(!over.TestDay(2,1) && over.Book.Start==Payday.TestStartLimit+1,"jump with too much cash");
            over.Book.Start--;Check(over.TestDay(2,1),"jump at the limit");

            // A paid order is refunded in full, even after another day has been worked.
            Check(p.TestDay(2,2) && p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,Installation.LineKit,300,x=>true) &&
                p.Book.Cash==900,"shop still charges");
            Check(p.Depart(1,p.Book.Revision),"depart");ReturnToBuyer(p);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) && p.Pay(1,p.Book.Revision,new[]{100,0}) && p.Book.Cash==800,"day worked");
            Check(p.TestGear(Installation.LineKit,false) && p.Book.Cash==1100,"refund");

            // An ordinary or commercial company refuses every shortcut.
            foreach(var book in new[]{new Company(),Company.Trial()})
            {
                var real=new Payday(book,_=>throw new Exception("real books saved"),5);
                real.Join(Guid.NewGuid(),"Skipper",1);
                var fishing=default(Fishery);
                Check(!real.TestMoney(1,1) && !real.TestGear(Installation.Net,true) && !real.TestCrew() && !real.TestDay(1,2) &&
                    !real.TestTime(50,ref fishing) && !real.Depart(1,real.Book.Revision) && real.Book.Cash==200 && !real.Book.Crewed,"real company untouched");
            }
        }
        static void TestCompanyDays()
        {
            foreach(int crew in new[]{1,2,6})
            {
                var p=Tester(crew);
                Check(p.TestMoney(500,0) && p.TestGear(Installation.LineKit,true),"setup");
                for(int contract=Payday.TestContracts;contract>=1;contract--)
                for(int day=3;day>=1;day--)
                {
                    string at=$"contract {contract} day {day} crew {crew}";
                    Check(p.TestDay(contract,day) && p.Book.Cash==700 && p.Book.Trade.Owns(Installation.LineKit),at);
                    var desk=p.Book.Offers(); // Empty unless this is the first day of a later contract.
                    Check(desk.Length==(contract>1 && day==1?3:0),"offers "+at);
                    int pick=Math.Max(0,Array.FindLastIndex(desk,p.Book.Equipped)); // The last job this company has the gear for.
                    Check(p.Depart(1,p.Book.Revision,pick) && p.Book.Period==contract && p.Book.Last.Day==day && p.Left==Harbor.DayTicks &&
                        p.Book.Target==(desk.Length>0?desk[pick].Target:Commercial.Target(contract,Math.Max(2,crew))),"depart "+at);
                    Check(!p.TestDay(1,1) && !p.TestMoney(1,0) && !p.TestGear(Installation.Net,true) && !p.TestCrew(),"port only");
                    ReturnToBuyer(p);
                    Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) && p.Pay(1,p.Book.Revision,new int[crew]),"settle "+at);
                }
                Check(!p.TestDay(0,1) && !p.TestDay(Payday.TestContracts+1,1) && !p.TestDay(1,0) && !p.TestDay(1,4),"day range");
            }
        }
        static void TestCompanySaves()
        {
            string dir=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(dir);
            try
            {
                string test=Path.Combine(dir,"test"),real=Path.Combine(dir,"real");
                var host=Guid.NewGuid();
                var p=new Payday(Company.Test(),b=>PortCodec.Save(test,b),5);p.Join(host,"Tester",1);
                Check(p.TestMoney(5000,0) && p.TestGear(Installation.Net,true) && p.TestDay(3,3),"saved");
                p=new Payday(PortCodec.Load(test),b=>PortCodec.Save(test,b),6);p.Join(host,"Tester",1);
                Check(p.Book.Testing && p.Book.Cash==5200 && p.Book.Period==3 && p.Book.Days.Count==2 && p.Book.Trade.Owns(Installation.Net),"reload");
                var guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
                Check(guest.Testing && guest.Cash==5200 && guest.Members[0].Profile==Guid.Empty,"guests see the mark");

                var q=new Payday(new Company(),b=>PortCodec.Save(real,b),5);q.Join(host,"Skipper",1);q.Join(Guid.NewGuid(),"Mate",2);
                Check(q.Depart(1,q.Book.Revision) && !PortCodec.Load(real).Testing && !PortCodec.ReadReport(PortCodec.Report(q.Book)).Testing,"real mark");
                // Even pointed at the wrong file, a test company cannot replace a real one.
                var before=File.ReadAllBytes(real);
                var stray=new Payday(Company.Test(),b=>PortCodec.Save(real,b),5);stray.Join(host,"Tester",1);
                Check(!stray.TestMoney(1,0) && stray.Frozen && File.ReadAllBytes(real).SequenceEqual(before),"real save kept");
            }
            finally{Directory.Delete(dir,true);}
        }
        // Free net gear, a whole set worked by the scripted deckhand, and every fish sold through a test company's books.
        static void TestCompanyNet()
        {
            var p=Tester();
            Check(p.TestGear(Installation.Net,true) && p.Book.Trade.Fit(RailKit.None)==RailKit.Net && p.Depart(1,p.Book.Revision),"net fitted for free");
            var b=new NetBoat();b.Script=new NetCrew();
            int landed=0,worth=0; // Fish booked so far, and their price in cents.
            bool Commit(CargoItem[] box)
            {
                if(!p.TransferCargo(p.Book.Generation,p.HoldRevision,ref b.W.Fishing,box))return false;
                landed+=box.Length;worth+=box.Sum(f=>f.Cents(b.W.Fishing.Hold.Clock));return true;
            }
            for(int i=0;i<12000 && !b.Script.Done;i++)
            {
                b.Kit.Stow(Commit,false);
                b.Step();p.Tick(b.W.Fishing);
            }
            b.Kit.Stow(Commit,true);
            Check(b.Script.Done && landed>=6 && landed==b.W.Grounds.Captured && b.Kit.All.Count==0,"every net fish booked "+landed);
            ReturnToBuyer(p);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),b.W.Fishing) && p.Book.Last.Deposited==landed &&
                Math.Abs(p.Book.Last.Gross*100-worth)<=50*b.Kit.Boxes,"net fish sold for "+p.Book.Last.Gross); // Each box rounds to a dollar.
        }
        static void TestCompanyTrip()
        {
            var p=Tester();
            Check(p.TestGear(Installation.LineKit,true) && p.Depart(1,p.Book.Revision),"alone");
            var t=new Trip();
            Check(p.TransferCargo(p.Book.Generation,0,ref t.w.Fishing,LoadBoxes(1,MarketFish.Cod)),"cod box");
            Check(t.w.TestFill() && t.w.Fishing.Hold.Slots==5 && t.w.Fishing.Hold.Full && !t.w.TestFill(),"chest leaves cod its pad");
            Check(!p.TestTime(Harbor.DayTicks,ref t.w.Fishing) && !p.TestTime(0,ref t.w.Fishing),"time range");
            Check(p.TestTime(500,ref t.w.Fishing) && p.Left==500 && t.w.Fishing.Hold.Clock==Harbor.DayTicks-500 &&
                !p.TestTime(3000,ref t.w.Fishing),"forward only");
            ReturnToBuyer(p);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing) && p.Book.Last.Gross==5*100+160,"sale");
            var busy=new Trip();
            busy.w.Fishing.Hold.Carrier=1;
            Check(!busy.w.TestFill(),"box in hand");
        }
    }
}
