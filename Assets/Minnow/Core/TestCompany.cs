using System;
using System.Linq;

namespace Minnow
{
    // Host-only shortcuts for test companies. Every one refuses a company that was not started as a test,
    // and every ledger change is saved through the same Commit as normal play.
    public sealed partial class Payday
    {
        // Most money the menu will give a company or a wallet, in dollars.
        public const int TestCashLimit=1000000;
        // Most dollars a test company may have begun with. A save with more does not open.
        public const int TestStartLimit=2*TestCashLimit;
        // The books may be changed now: a test company, in port, with no failed save waiting.
        bool TestPort=>Book.Testing && !Frozen && Book.Stage!=TripStage.Sailing && Book.Online>0;

        // company: dollars added to the company. wallet: dollars added to each connected player's wallet.
        public bool TestMoney(int company,int wallet)
        {
            if(!TestPort || company<0 || wallet<0 || company>TestCashLimit-Book.Cash || company>TestStartLimit-Book.Start ||
                Book.Members.Any(m=>m.Peer!=0 && wallet>TestCashLimit-m.Wallet))return false;
            var next=PortCodec.Copy(Book);
            // As if the company had started richer, so every later day still adds up.
            next.Start+=company;
            foreach(var d in next.Trade.history.Concat(next.Days))d.Opening+=company;
            foreach(var m in next.Members)if(m.Peer!=0)m.Wallet+=wallet;
            return Commit(next);
        }
        // item: boat gear from the game's own list. fit: true to own it for free, false to take it away.
        public bool TestGear(Installation item,bool fit)
        {
            if(!TestPort || !Enum.IsDefined(typeof(Installation),item) || Book.Trade.Owns(item)==fit)return false;
            var next=PortCodec.Copy(Book);
            var t=next.Trade;
            var days=t.history.Concat(next.Days).ToArray(); // Every day so far, oldest first.
            if(fit)t.purchases.Add(new Purchase(days.Length,Math.Max(0,next.Captain),next.Generation+1,item,0));
            else
            {
                var sold=t.purchases.First(p=>p.Item==item); // The order being undone.
                t.purchases.Remove(sold);
                // Refund what was paid, including in the opening balance of each day since.
                for(int i=sold.AfterDay;i<days.Length;i++)days[i].Opening+=sold.Price;
            }
            return Commit(next);
        }
        // All personal gear and full training in every job for everyone connected.
        public bool TestCrew()
        {
            if(!TestPort)return false;
            var next=PortCodec.Copy(Book);
            foreach(var m in next.Members)
            {
                if(m.Peer==0)continue;
                foreach(Gear g in Enum.GetValues(typeof(Gear)))m.Training.Kit|=g;
                foreach(int j in Training.Jobs){m.Training.XP[j]=2400;m.Training.Best[j]=20;} // 2400 XP is level 20, the top.
            }
            return Commit(next);
        }
        public const int TestContracts=8; // Contracts the menu can jump to. Eight is the first with every region.
        // Goes to the pier on the morning of a day. contract: 1 to TestContracts. day: 1 to 3. Day 1 of a later contract opens its offers.
        // The other days are three-day jobs in Gull Inlet, with a quota the stand-in days can meet.
        // Earlier days become stand-ins with a full, sold chest. Money, gear and crew carry over.
        public bool TestDay(int contract,int day)
        {
            if(!TestPort || Book.Cash>TestStartLimit || contract<1 || contract>TestContracts || day<1 || day>3)return false;
            var next=PortCodec.Copy(Book);
            var t=next.Trade;
            var crew=Enumerable.Range(0,next.Members.Count).Where(next.Connected).ToArray(); // Seats aboard now.
            int cash=next.Cash;                                  // Carried over unchanged.
            var owned=t.purchases.Where(p=>!p.Reroll).Select(p=>p.Item).ToArray(); // Gear carried over unchanged.
            bool signing=day==1 && contract>1;                   // The last contract is cleared and the next one unsigned.
            int open=signing?contract-1:contract;                // Contract whose days are still on the desk.
            int past=signing?3:day-1;                            // Finished days of that contract.
            t.history.Clear();t.signed.Clear();next.signed=default;t.purchases.Clear();next.Days.Clear();next.list=Prices.Now;
            next.Start=cash;
            foreach(var item in owned)t.purchases.Add(new Purchase(0,0,next.Generation+1,item,0));
            // The takings go out as wages on paper, so each stand-in day closes with the cash it opened with.
            Receipt StandIn(int n)=>new Receipt{Day=n%3+1,Seed=1,Ticks=1,Opening=cash,Signer=crew[0],Crew=crew,
                Boxes=Enumerable.Repeat(10000,6).ToArray(),Packed=Enumerable.Range(0,6).Sum(k=>4<<(3*k)),
                Wages=crew.Select((_,k)=>k==0?600:0).ToArray()};
            int Goal(int c,int seats)=>Math.Min(Commercial.Target(c,seats),c<open || signing?1800:int.MaxValue); // Three stand-in days sell $1,800.
            for(int c=1;c<open;c++)t.signed.Add(Contract.Classic(Goal(c,2)));
            for(int n=0;n<(open-1)*3;n++)t.history.Add(StandIn(n));
            for(int n=0;n<past;n++)next.Days.Add(StandIn(n));
            next.Stage=signing?TripStage.Cleared:day==1?TripStage.Pier:TripStage.Paid;
            next.Target=signing?Goal(open,2):day==1?0:Goal(open,next.Seats);
            return Commit(next);
        }
        // Skips ahead at sea. left: ticks of the day that remain, 50 a second. fishing: the live catch, whose clock moves too.
        // Only forwards, because fish already aboard carry the time they were landed.
        public bool TestTime(int left,ref Fishery fishing)
        {
            if(!Book.Testing || Frozen || Book.Stage!=TripStage.Sailing || left<50 || left>=Left)return false;
            fishing.Hold.Clock+=Left-left;
            Left=left;
            Book.Freight=Inventory();Book.Revision++; // Fish left on deck may have dropped a grade.
            return true;
        }
    }

    public sealed partial class Watch
    {
        // Fills every free pad with a sealed box of four fresh mackerel, or pollock, and tops up the open tub first.
        // Refuses while a fish or a box is in someone's hands. pollock: which of the two. size: their size number, see FishMark.
        public bool TestFill(bool pollock=false,int size=FishMark.Usual)
        {
            ref CatchHold h=ref Fishing.Hold;
            if(h.Full || h.Carrier!=0 || h.Stage!=Pack.Filling || h.Netted || Fishing.Pending>0)return false;
            while(!h.Full)
            {
                while(h.Count<4)h.Land(h.Clock,pollock?1:0,size);
                h.FrozenCents=h.CurrentCents;h.Latch();
            }
            return true;
        }
    }
}
