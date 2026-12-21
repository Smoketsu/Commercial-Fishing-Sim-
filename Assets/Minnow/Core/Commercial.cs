using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;

namespace Minnow
{
    public enum Installation : byte { Net, Heron, Rack, Icer, LineKit } // Saved by number. Add new items at the end.
    public readonly struct Purchase
    {
        public readonly int AfterDay,Signer,Generation,Price;
        public readonly Installation Item;
        public Purchase(int after,int signer,int generation,Installation item,int price)
        {AfterDay=after;Signer=signer;Generation=generation;Item=item;Price=price;}
    }
    public sealed class Commercial
    {
        public readonly Guid Id;
        internal Guid CommitId=Guid.NewGuid();
        internal readonly List<Receipt> history=new List<Receipt>();
        internal readonly List<Purchase> purchases=new List<Purchase>();
        internal readonly List<int> targets=new List<int>();
        public IReadOnlyList<Receipt> History=>history.AsReadOnly();
        public IReadOnlyList<Purchase> Orders=>purchases.AsReadOnly();
        public int Period=>targets.Count+1;
        public bool Owns(Installation item)=>purchases.Any(p=>p.Item==item);
        public int Capacity=>Owns(Installation.Heron)?12:6;
        public Commercial():this(Guid.NewGuid()){}
        internal Commercial(Guid id){Id=id;}
        public static int Cost(Installation item)=>item switch {
            Installation.Net=>600,Installation.Heron=>1800,Installation.Rack=>450,Installation.Icer=>350,
            Installation.LineKit=>300,_=>-1};
        public static int Target(int period,int seats)
        {
            if(seats<2 || seats>6 || period<1 || period>3)throw new ArgumentOutOfRangeException();
            return period==1?Harbor.Target(seats):(period==2?1600:2300)*(70+15*(seats-2))/100;
        }
        internal static bool Allowed(Installation item,int cleared,Func<Installation,bool> owns)
        {
            if(owns(item))return false;
            switch(item)
            {
                case Installation.Net:return cleared>=1 && !owns(Installation.Heron);
                // The small longline kit bolts to Tin Minnow's rail. Blue Heron buys her own rack below.
                case Installation.LineKit:return cleared>=1 && !owns(Installation.Heron);
                case Installation.Heron:return cleared>=2;
                case Installation.Rack:case Installation.Icer:return cleared>=2 && owns(Installation.Heron);
                default:return false;
            }
        }
        public bool Offered(Company b,Installation item)=>b.Trade==this && b.AtCounter &&
            Allowed(item,Period-(b.Stage==TripStage.Cleared?0:1),Owns);
        // Gear that may land this species: longline gear of either size for cod and halibut, the net for the rest.
        internal static bool Permits(MarketFish kind,Func<Installation,bool> owns)=>
            kind==MarketFish.Cod || kind==MarketFish.Halibut ?
                owns(Installation.Rack) || owns(Installation.LineKit) : owns(Installation.Net);
        internal int Cash(Company b)
        {
            int day=history.Count+b.Days.Count;
            return (b.Last?.Closing ?? history.LastOrDefault()?.Closing ?? 200)
                -purchases.Where(p=>p.AfterDay==day).Sum(p=>p.Price);
        }
    }

    public sealed partial class Payday
    {
        CommercialHold hold;
        public int HoldRevision=>hold?.Revision??0;
        public int HoldGrams=>hold?.LoadGrams??0;
        public int HoldCount=>hold?.Aboard??0;
        public CargoBatch[] Inventory()=>hold?.Batches(Harbor.DayTicks-Left)??Array.Empty<CargoBatch>();
        // A host-only boundary for committed gear transfers. The caller owns the actual Watch.
        // Reserve capacity from the far end; pending rod hands reserve a tub even before deposit.
        public bool TransferCargo(int generation,int revision,ref Fishery fishing,params CargoItem[] changes)
        {
            var b=Book;
            if(Frozen || b.Stage!=TripStage.Sailing || hold==null || generation!=b.Generation ||
                changes==null || fishing.Hold.Clock!=Harbor.DayTicks-Left)return false;
            foreach(var c in changes)
                if(!Commercial.Permits(c.Kind,b.Trade.Owns))return false;
            int rods=fishing.Hold.Slots+(fishing.Hold.Count+fishing.Pending>0?1:0);
            if(!hold.Transfer(generation,revision,fishing.Hold.Clock,rods,changes))return false;
            fishing.Hold.ReservedSlots=(byte)Math.Max(0,6-hold.Capacity+hold.Used);
            b.LoadCount=hold.Aboard;b.LoadGrams=hold.LoadGrams;b.CargoRevision=hold.Revision;
            b.Freight=Inventory();
            fishing.Hold.Revision++;
            b.Revision++;
            return true;
        }
        public bool PurchaseFit(ulong actor,int revision,int generation,Installation item,int quoted,
            Func<Installation,bool> fits)
        {
            var b=Book;var t=b.Trade;
            if(!Captain(actor,revision) || generation!=b.Generation || t==null || !b.AtCounter ||
                quoted!=Commercial.Cost(item) || quoted<0 || quoted>b.Cash ||
                !t.Offered(b,item) ||
                fits==null || !fits(item))return false;
            var next=PortCodec.Copy(b);
            next.Trade.purchases.Add(new Purchase(t.history.Count+b.Days.Count,b.Captain,generation+1,item,quoted));
            return Commit(next);
        }
        void RecordCargo(Receipt d)
        {
            if(hold==null)return;
            d.Cargo=hold.Batches(d.Ticks);
            d.Items=hold.Items.ToArray();
            d.Uncollected+=hold.Count-d.Cargo.Sum(x=>x.Count);
        }
    }
}
