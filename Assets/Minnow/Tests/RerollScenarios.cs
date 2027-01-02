using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;

namespace Minnow
{
    // Paying for three new offers on the desk. Guide: Docs/Contracts.md, "Pay for new offers".
    public static partial class Scenarios
    {
        // Asks for new offers as the captain's desk does. price: dollars, or null for the price on the button.
        static bool Reroll(Payday p,int? price=null)=>p.Reroll(1,p.Book.Revision,price??p.Book.RerollCost);

        // Every new desk follows the rules of a free one, and brings other jobs while there are any.
        static void RerollDesk()
        {
            foreach(int period in new[]{2,3,4,5,6,9,40})
            foreach(var fleet in Fleets.Where(f=>period>4 || !f.Contains(Installation.Northbound))) // She is for sale once four contracts are cleared.
            foreach(int cash in new[]{300,1900,12000})
            for(int n=0;n<8;n++)
            {
                Func<Installation,bool> owns=x=>Array.IndexOf(fleet,x)>=0;
                var fees=new List<Purchase>();int left=cash; // What was paid so far, and the money after it.
                Contract[] Desk(int seats=4)=>Contracts.Desk(Firm(n),period,seats,cash,owns,fees);
                var last=Desk();                             // The desk before.
                for(int turn=1;turn<=4 && left>=100*turn;turn++)
                {
                    fees.Add(new Purchase(0,0,0,Commercial.Reroll,100*turn));left-=100*turn;
                    var desk=Desk();string at=$"period {period} fleet {string.Join("+",fleet)} cash {cash} firm {n} turn {turn}"; // For a failed check.
                    Check(desk.SequenceEqual(Desk()),"same offers again, "+at);
                    Check(desk.Select(o=>(o.Region,o.Fish,o.Days)).Distinct().Count()==3,"three different jobs, "+at);
                    Check(desk.All(o=>o.Target>0 && Region.Of(o.Region).Open && Region.Of(o.Region).From<=period && Contracts.PlanFor(o,period,left,owns)!=null) &&
                        Contracts.PlanFor(desk[0],period,left,owns).Ready(owns),"each can be fished, the first right away, "+at);
                    Check(desk.Select(o=>(o.Region,o.Fish,o.Days)).SequenceEqual(Desk(2).Select(o=>(o.Region,o.Fish,o.Days))),"crew size changes only money, "+at);
                    // Crab is all that the Northbound alone can fish, so one of her jobs may come straight back.
                    bool few=fleet.Contains(Installation.Northbound) && !fleet.Contains(Installation.Heron);
                    Check(desk.Count(o=>last.Any(l=>(l.Region,l.Fish,l.Days)==(o.Region,o.Fish,o.Days)))<=(few?1:0),"other jobs than before, "+at);
                    last=desk;
                }
            }
            // Jobs that only some desks have turn up within a few presses. A company that owns the Blue Heron and the Northbound looks for crab.
            Func<Installation,bool> both=x=>x is Installation.Heron or Installation.Northbound;
            for(int n=0;n<60;n++)
            {
                var fees=Enumerable.Range(1,4).Select(k=>new Purchase(0,0,0,Commercial.Reroll,100*k)).ToArray();
                Check(Enumerable.Range(0,5).Any(k=>Contracts.Desk(Firm(n),5,4,3000,both,fees.Take(k)).Any(o=>CommercialHold.Live(o.Fish))),"crab within four new desks, firm "+n);
            }
        }

        // The money, the save, who may ask, and what a guest sees.
        static void RerollBooks()
        {
            string dir=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")),path=Path.Combine(dir,"company");
            Directory.CreateDirectory(dir);
            try
            {
                File.WriteAllBytes(path,Convert.FromBase64String(ClearedSave));
                var p=Open(path);var free=p.Book.Offers();
                Check(p.Book.Cash==1550 && p.Book.RerollCost==100 && p.Book.CanReroll,"$100 first");
                Check(!p.Reroll(2,p.Book.Revision,100) && !p.Reroll(1,p.Book.Revision-1,100) &&
                    !Reroll(p,99) && !Reroll(p,0) && !Reroll(p,-100) && p.Book.Offers().SequenceEqual(free),"only the captain, with the newest books and the right price");
                int cash=1550; // Dollars that should be left.
                for(int turn=1;turn<=3;turn++)
                {
                    var was=p.Book.Offers();
                    Check(Reroll(p) && p.Book.Cash==(cash-=100*turn) && p.Book.RerollCost==100*(turn+1) && !p.Book.Offers().SequenceEqual(was),"paid, turn "+turn);
                    var guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
                    Check(guest.Cash==cash && guest.RerollCost==p.Book.RerollCost && guest.Offers().SequenceEqual(p.Book.Offers()),"guest agrees, turn "+turn);
                    var desk=p.Book.Offers();p=Open(path);
                    Check(p.Book.Cash==cash && p.Book.Offers().SequenceEqual(desk),"reload brings neither money nor old offers back, turn "+turn);
                }
                // Gear for a job on the new desk leaves that job there, and the first desk's price is gone once the contract is signed.
                var buy=Installation.LineKit;var before=p.Book.Offers();
                Check(p.PurchaseFit(1,p.Book.Revision,p.Book.Generation,buy,300,x=>true) && p.Book.Cash==650 && p.Book.RerollCost==400,"gear is no new desk");
                Check(p.Book.Trade.Kits.Single()==RailKit.Longline,"a fee is no kit");
                for(int i=0;i<3;i++)if(before[i].Fish is MarketFish.Cod or MarketFish.Halibut)Check(p.Book.Offers()[i].Equals(before[i]),"bought for this job");
                Check(Reroll(p) && p.Book.Cash==250 && !p.Book.CanReroll && !Reroll(p),"no more than the company has");
                int pick=Array.FindIndex(p.Book.Offers(),p.Book.Equipped);var job=p.Book.Offers()[pick];
                Work(p,pick);
                Check((p.Book.Contract.Region,p.Book.Contract.Fish,p.Book.Contract.Target)==(job.Region,job.Fish,job.Target) && p.Book.RerollCost==0 && !p.Book.CanReroll && !Reroll(p),"signed from the new desk, and not between its days");
                while(!p.Book.Continue)Work(p);
                p=Open(path);Check(p.Book.Period==2 && p.Book.RerollCost==100 && Reroll(p) && PortCodec.ReadReport(PortCodec.Report(p.Book)).Offers().SequenceEqual(p.Book.Offers()),"$100 again on the next desk");

                // Edited books are refused, as a save and as a guest's report. good: whether they should open. edit: changes the list of orders. Everything else in them is right.
                void Edited(bool good,string why,Action<List<Purchase>> edit)
                {
                    var b=PortCodec.Copy(p.Book);b.Generation+=500; // Room for orders with a number of their own.
                    edit(b.Trade.purchases);
                    Check(Throws<InvalidDataException>(()=>PortCodec.ReadReport(PortCodec.Report(b)))!=good && Throws<InvalidDataException>(()=>PortCodec.Copy(b))!=good,why);
                }
                int days=p.Book.Trade.Archived+p.Book.Days.Count,next=p.Book.Generation+1; // Days fished so far, and the number of the next order.
                Purchase Fee(int after,int price,int number=0)=>new Purchase(after,0,next+number,Commercial.Reroll,price); // after: days before the fee. price: dollars.
                Check(p.Book.Cash>=500,"money for the fees below");
                Edited(true,"the right price",o=>o.Add(Fee(days,200)));
                foreach(int price in new[]{-200,0,1,100,199,201,300})Edited(false,"second fee of $"+price,o=>o.Add(Fee(days,price)));
                Edited(false,"not in the future",o=>o.Add(Fee(days+1,100)));
                int old=p.Book.Trade.purchases.FindIndex(o=>o.Reroll); // Place of the first fee, from the contract before.
                foreach(int price in new[]{1,200})Edited(false,"an old fee of $"+price,o=>o[old]=new Purchase(o[old].AfterDay,0,o[old].Generation,Commercial.Reroll,price));
                Edited(false,"an old fee between two desks",o=>o[old]=new Purchase(o[old].AfterDay+1,0,o[old].Generation,Commercial.Reroll,100));
            }
            finally{Directory.Delete(dir,true);}

            // At most 240 in a career, so the count of orders still fits the save. Here with four desks of 60, and then every piece of gear.
            var rich=Tester(2);
            Check(rich.TestDay(5,1),"four contracts cleared");
            rich.Book.Start+=900000;foreach(var d in rich.Book.Trade.history.Concat(rich.Book.Days))d.Opening+=900000;
            for(int contract=1;contract<=4;contract++)
            {
                for(int k=1;k<=60;k++)rich.Book.Trade.purchases.Add(new Purchase(3*contract,0,0,Commercial.Reroll,100*k));
                foreach(var d in rich.Book.Trade.history.Concat(rich.Book.Days).Skip(3*contract))d.Opening-=183000; // What 60 cost.
            }
            Check(!rich.Book.CanReroll && !Reroll(rich),"no more after 240");
            foreach(Installation item in Enum.GetValues(typeof(Installation)))Check(rich.TestGear(item,true),"owns "+item);
            Check(rich.Book.Trade.Orders.Count==255 && !rich.Frozen && PortCodec.ReadReport(PortCodec.Report(rich.Book)).Trade.Orders.Count==255,"the fullest books still open");
            var over=PortCodec.Copy(rich.Book);
            over.Trade.purchases.RemoveAll(o=>!o.Reroll);over.Trade.purchases.Add(new Purchase(12,0,0,Commercial.Reroll,6100));
            Check(Throws<InvalidDataException>(()=>PortCodec.Copy(over)) && Throws<InvalidDataException>(()=>PortCodec.ReadReport(PortCodec.Report(over))),"241 are refused");
            var start=PortCodec.Copy(Tester(2).Book);start.Trade.purchases.Add(new Purchase(0,0,0,Commercial.Reroll,0));
            Check(Throws<InvalidDataException>(()=>PortCodec.Copy(start)),"a fee is no free starting gear");
            // Edited orders for gear. items: their numbers. after: days before them, 0 for free starting gear and 3 for an order from the contract before.
            void Orders(bool good,string why,int after,params int[] items)
            {
                var t=Tester(2);Check(t.TestDay(3,1),"two contracts cleared");
                var b=PortCodec.Copy(t.Book);b.Generation+=500;
                b.Trade.purchases.AddRange(items.Select((x,i)=>new Purchase(after,0,i+1,(Installation)x,0)));
                Check(Throws<InvalidDataException>(()=>PortCodec.Copy(b))!=good && Throws<InvalidDataException>(()=>PortCodec.ReadReport(PortCodec.Report(b)))!=good,why+", after day "+after);
            }
            int kinds=Enum.GetValues(typeof(Installation)).Length; // Kinds of gear the shop knows.
            foreach(int after in new[]{0,3,6})
            {
                Orders(true,"every kind once",after,Enumerable.Range(0,kinds).ToArray());
                Orders(false,"an unknown kind",after,kinds);Orders(false,"the last number before the fee",after,254);Orders(false,"the same twice",after,0,0);
                Orders(false,"255 made-up kinds",after,Enumerable.Range(0,255).ToArray());Orders(false,"256 orders",after,Enumerable.Range(0,256).Select(x=>x%kinds).ToArray());
            }
            Check(kinds+Commercial.MostRerolls<=byte.MaxValue,"all gear and all fees fit one byte");
            // Jumping to another day keeps the gear and drops the fees.
            rich=Tester(2);
            Check(rich.TestDay(2,1) && rich.TestMoney(1000,0) && Reroll(rich) && Reroll(rich) && rich.TestGear(Installation.Net,true) && rich.TestGear(Installation.Net,false) && rich.Book.Cash==900,"test company pays too");
            Check(rich.TestDay(3,1) && rich.Book.Cash==900 && rich.Book.Trade.Orders.Count==0 && rich.Book.RerollCost==100,"another day");
        }
    }
}
