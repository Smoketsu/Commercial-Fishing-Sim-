using System;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static CargoItem[] LoadBoxes(int slots,MarketFish kind,bool cut=false)
        {
            return Enumerable.Range(0,slots*4).Select(i=>new CargoItem(1+i/4,i%4,1+i/32,i%32,
                kind,0,500,Custody.Box,i/4,0,cut,kind==MarketFish.Halibut)).ToArray();
        }
        static void HoldLimits()
        {
            foreach(int capacity in new[]{6,20,CommercialHold.Racks})
            foreach(var kind in new[]{MarketFish.Herring,MarketFish.Mackerel,MarketFish.Pollock,MarketFish.Cod,MarketFish.Halibut})
            {
                var h=new CommercialHold(3,capacity);
                var rows=LoadBoxes(capacity,kind);
                Check(!h.Transfer(3,0,0,1,rows) && !h.Transfer(2,0,0,0,rows) && h.Count==0,"atomic capacity");
                Check(h.Transfer(3,0,0,0,rows) && !h.Transfer(3,1,0,0,rows),"sealed replay");
                int expected=kind==MarketFish.Herring?11200:kind is MarketFish.Mackerel or MarketFish.Pollock?6400:kind==MarketFish.Cod?24000:70000;
                Check(h.LoadGrams==2000*capacity && h.Batches(63000).All(b=>b.Cents==expected) &&
                    h.Batches(0).Length==capacity,"high value capacity");
            }
            var test=new CommercialHold(9,6);
            var a=new CargoItem(1,0,2,3,MarketFish.Herring,0,130,Custody.Wet);
            Check(test.Transfer(9,0,0,0,a) && test.LoadGrams==0,"gear");
            Check(!test.Transfer(9,1,1,0,new CargoItem(2,0,2,3,MarketFish.Herring,0,130,Custody.Wet)) &&
                !test.Transfer(9,1,1,0,new CargoItem(2,0,2,4,(MarketFish)200,0,130,Custody.Wet)) &&
                !test.Transfer(9,1,1,0,new CargoItem(1,0,2,3,MarketFish.Herring,1,130,Custody.Well)) &&
                !test.Transfer(9,1,1,0,new CargoItem(2,0,3,0,MarketFish.Halibut,0,130,Custody.Table)),"identity and support");
            Check(test.Transfer(9,1,1,0,a.Move(Custody.Well)) && test.Transfer(9,2,2,0,a.Move(Custody.Tub)) &&
                test.Batches(2)[0].Cents==2800 && test.Batches(12000)[0].Cents==2240,"through tub");
            Check(test.Transfer(9,3,24000,0,a.Move(Custody.Box,0,24000)) &&
                test.Batches(63000)[0].Cents==1400 && Harbor.Price(1850,false)==19,"half grade");
            var b=new CargoItem(2,0,2,4,MarketFish.Cod,0,500,Custody.Table);
            Check(test.Transfer(9,4,24000,0,b) && test.Transfer(9,5,24000,0,b.Move(Custody.Bait)) &&
                !test.Transfer(9,6,24000,0,b) && test.LoadGrams==130,"bait terminal");
            var odd=new CommercialHold(1,6);
            Check(!odd.Transfer(1,0,0,0,a.Move(Custody.Box,0,0),b.Move(Custody.Box,0,0)) &&
                odd.Transfer(1,0,0,0,LoadBoxes(1,MarketFish.Cod,true)) && odd.Batches(0)[0].Cents==30000,"cod value");
        }
        // A day of rod fishing. boxes: stowed boxes of four. loose: fish left in the open tub.
        // Rod fish in the chest. sort: what they are, see RodFish.Sort: 0 mackerel, 1 pollock.
        static Fishery RodLoad(int boxes,int loose=0,int sort=0)
        {
            var t=new Trip();t.w.IceOpen=true;
            for(int i=0;i<boxes;i++)
            {
                Aim(t,1,new V(-.8f,0,-.35f),0);
                SeedTray(t,4,sort);t.PackBox(1);
                t.w.Crew[1].Board(Deck.Pad(i));
                Check(t.Ask(1,FishAction.Stow,-1),"rod stow");
            }
            if(loose>0){Aim(t,1,new V(-.8f,0,-.35f),0);SeedTray(t,loose,sort);}
            return t.w.Fishing;
        }
        static void CommercialTrip()
        {
            using var prices=new OldPrices();
            string folder=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(folder);
            try
            {
                string file=Path.Combine(folder,"company");
                bool fail=false,lostAck=false;
                void Save(Company c)
                {
                    if(fail){fail=false;throw new IOException("unavailable");}
                    PortCodec.Save(file,c);
                    if(lostAck){lostAck=false;throw new IOException("lost acknowledgement");}
                }
                Payday p=null;Guid host=default;var skipper=Guid.NewGuid();
                void Join()
                {
                    Check(p.Join(host,"A",1)==0 && p.Join(skipper,"B",2)==1,"roster");
                }
                void Close(Fishery state)
                {
                    ReturnToBuyer(p);
                    int g=p.Book.Generation,l=p.Book.Lines;
                    Check(p.Bell(1,g,l,Dock(),state) && !p.Bell(2,g,l,Dock(),state),"sale once");
                }
                var rods=RodLoad(6);
                // The script below needs a three-day job in contracts two and three that its sales can fill. Start companies until one is offered both.
                int job2=-1,job3=-1; // Places of those jobs on the desk.
                bool Owns2(Installation x)=>x==Installation.Net;
                bool Owns3(Installation x)=>x!=Installation.LineKit && x!=Installation.Northbound;
                Purchase Buy(Installation x)=>new Purchase(0,0,0,x,Commercial.Cost(x));
                while(job2<0 || job3<0)
                {
                    File.Delete(file);host=Guid.NewGuid();
                    p=new Payday(new Company(),b=>PortCodec.Save(file,b),77);
                    Join();
                    Check(p.Choose(1,p.Book.Revision,true,1),"guest skipper");
                    for(int i=0;i<3;i++)
                    {
                        Check(p.Depart(2,p.Book.Revision),"opening");Close(rods);
                        Check(p.Pay(2,p.Book.Revision,new[]{0,0}),"pay");
                    }
                    Check(p.Book.Trade!=null && p.Book.Continue && p.Book.Cash==2000,"an ordinary company goes on");
                    var id=p.Book.Trade.Id;
                    job2=Array.FindIndex(Contracts.Desk(id,2,2,2000,x=>false,new[]{Buy(Installation.Net)}),c=>c.Days==3 && c.Target<=2650 && Contracts.PlanFor(c,2,1400,Owns2).Ready(Owns2));
                    job3=Array.FindIndex(Contracts.Desk(id,3,2,4020,Owns2,new[]{Buy(Installation.Heron),Buy(Installation.Rack),Buy(Installation.Icer)}),c=>c.Days==3 && c.Target<=2640 && Contracts.PlanFor(c,3,1420,Owns3).Ready(Owns3));
                }
                void Resume(){p=new Payday(PortCodec.Load(file),Save,77);Join();AnyFish(p);} // It sells whatever fits the step, so every sale has to count.
                Resume();
                int rev=p.Book.Revision,gen=p.Book.Generation;
                var rival=new Payday(PortCodec.Load(file),Save,77);
                rival.Join(host,"A",1);rival.Join(skipper,"B",2);
                bool Net(ulong actor,int quote,bool fits)=>p.PurchaseFit(actor,rev,gen,Installation.Net,quote,x=>fits);
                Check(!Net(1,600,true) && !Net(2,0,true) && !Net(2,600,false) &&
                    !p.PurchaseFit(2,rev,gen,Installation.Heron,1800,x=>true),"authority and fit");
                fail=true;
                Check(!Net(2,600,true) && p.Frozen && !p.Depart(2,rev) && PortCodec.Load(file).Cash==2000,"frozen purchase");
                Check(p.Retry() && !Net(2,600,true) && p.Book.Cash==1400 && p.Book.Banked==1800,"single debit");
                Check(!rival.PurchaseFit(2,rev,gen,Installation.Net,600,x=>true) && rival.Frozen,"concurrent write");
                Resume();
                Check(p.Book.Trade.Orders.Count==1 && !p.Depart(2,p.Book.Revision,3) && !p.Depart(2,p.Book.Revision,-1) && p.Depart(2,p.Book.Revision,job2) && p.Book.Contract.Days==3 &&
                    p.Book.Trade.History.Count==3 && p.Book.Last.Opening==1400 && p.Book.Banked==0,"rollover");
                int old=p.Book.Generation;
                var f=default(Fishery);
                Check(p.TransferCargo(old,0,ref f,LoadBoxes(6,MarketFish.Herring)) && !f.Hold.Room,"rod interlock");
                Resume();
                Check(p.Book.Stage==TripStage.Replay && p.HoldCount==0 && p.Depart(2,p.Book.Revision) &&
                    !p.TransferCargo(old,0,ref f,LoadBoxes(1,MarketFish.Herring)),"mid-trip reset");
                for(int i=0;i<3;i++)
                {
                    if(i>0)Check(p.Depart(2,p.Book.Revision),"Q2 day");
                    f=i==0?RodLoad(1):default;
                    var rows=LoadBoxes(i==0?5:6,MarketFish.Herring);
                    int g=p.Book.Generation;
                    if(i==0)Check(!p.TransferCargo(g,0,ref f,LoadBoxes(6,MarketFish.Herring)),"shared slot");
                    Check(p.TransferCargo(g,0,ref f,rows) && !p.TransferCargo(g,0,ref f,rows) &&
                        !p.TransferCargo(g,1,ref f,rows) && !f.Hold.Room,"receive once");
                    var guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
                    Check(guest.LoadCount==rows.Length && guest.LoadGrams==rows.Length*500 &&
                        guest.Freight.Length==rows.Length/4 && guest.Members.All(m=>m.Profile==Guid.Empty),"manifest snapshot");
                    if(i==0)
                    {
                        ReturnToBuyer(p);fail=true;
                        Check(!p.Bell(2,g,p.Book.Lines,Dock(),f) && p.Frozen && !p.TransferCargo(g,1,ref f,rows) &&
                            p.Retry() && p.Book.Last.Gross==850,"sale retry");
                    }
                    else Close(f);
                    Resume();
                    guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
                    Check(guest.Last.Audit.Count==0 && p.Book.Last.Audit.Count==rows.Length &&
                        guest.Last.Gross==p.Book.Last.Gross && guest.Last.GradeLossCents==0,"redacted sale");
                    int r=p.Book.Revision;int[] wages={10,0};fail=i!=2;lostAck=i==2;
                    Check(!p.Pay(2,r,wages) && p.Frozen,"pay freeze");wages[0]=500;
                    Check(PortCodec.Load(file).Members[0].Wallet==(i==2?30:i*10),"durable before acknowledgement");
                    Check(p.Retry() && !p.Pay(2,r,wages) && p.Book.Members[0].Wallet==10*(i+1),"pay once");
                }
                int before=p.Book.Cash;
                foreach(var fit in new[]{Installation.Heron,Installation.Rack,Installation.Icer})
                {
                    Check(p.PurchaseFit(2,p.Book.Revision,p.Book.Generation,fit,Commercial.Cost(fit),x=>true),"install "+fit);
                    Resume();
                }
                Check(p.Book.Cash==before-2600 && p.Book.Banked==2650 && p.Book.Trade.Orders.Count==4,"order chain");
                Check(p.Depart(2,p.Book.Revision,job3) && p.Book.Contract.Days==3,"Q3");AnyFish(p);
                f=default;
                var mixed=LoadBoxes(11,MarketFish.Halibut).Concat(new[]{
                    new CargoItem(77,0,7,7,MarketFish.Cod,0,900,Custody.Tub)}).ToArray();
                Check(p.TransferCargo(p.Book.Generation,0,ref f,mixed),"full Heron");
                for(int j=0;j<Harbor.DayTicks;j++)p.Tick(f);
                Check(p.Book.Last.Gross==1210 && p.Book.Banked==0 && p.Book.Last.Deposited==45,"tow excludes tub");
                Resume();
                Check(p.Pay(2,p.Book.Revision,new[]{0,0}) && p.Depart(2,p.Book.Revision),"recovery");
                f=default;
                Check(p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(12,MarketFish.Cod,true)),"cod");
                for(int j=1;j<Harbor.DayTicks;j++)p.Tick(f);
                Check(p.Tick(f,Loss.Flood) && !p.Book.Last.Late && p.Book.Last.Gross==0,"deadline takes precedence");
                Check(p.Pay(2,p.Book.Revision,new[]{0,0}) && p.Depart(2,p.Book.Revision),"recovery two");
                f=default;
                Check(p.TransferCargo(p.Book.Generation,0,ref f,LoadBoxes(12,MarketFish.Halibut)),"12 boxes");
                Close(f);
                Check(p.Book.Last.Gross==2640 && p.Pay(2,p.Book.Revision,new[]{0,0}),"Q3 gross");
                Resume();
                var end=PortCodec.ReadReport(PortCodec.Report(p.Book));
                Check(end.Stage==TripStage.Cleared && end.Continue && end.Offers().Length==3 && end.Banked==2640 && end.Cash==5270 &&
                    end.Trade.History.Count==0 && p.Book.Trade.History.Count==6,"final ledger");
                var broken=File.ReadAllBytes(file);broken[32]^=1;File.WriteAllBytes(file,broken);
                try{PortCodec.Load(file);Check(false,"checksum");}catch(InvalidDataException){}
            }
            finally {Directory.Delete(folder,true);}
        }
    }
}
