using System;
using System.Linq;
using System.Collections.Generic;
using System.IO;

namespace Minnow
{
    public enum Installation : byte { Net, Heron, Rack, Icer, LineKit, Northbound, Gillnet,
        Winch2, Winch3, Engine2, Engine3, Pump2, Pump3, Sonar2, Sonar3 } // The last eight make every boat better, see Refit.cs. Saved by number. Add new items at the end.
    public readonly struct Purchase
    {
        public readonly int AfterDay,Signer,Generation,Price;
        public readonly Installation Item;
        public bool Reroll=>Item==Commercial.Reroll; // Paid for new offers on the desk, and is no gear.
        public Purchase(int after,int signer,int generation,Installation item,int price)
        {AfterDay=after;Signer=signer;Generation=generation;Item=item;Price=price;}
    }
    public sealed class Commercial
    {
        public readonly Guid Id;
        internal Guid CommitId=Guid.NewGuid();
        internal readonly List<Receipt> history=new List<Receipt>();
        internal readonly List<Purchase> purchases=new List<Purchase>();
        internal readonly List<Contract> signed=new List<Contract>(); // Finished contracts, oldest first. The current one is Company.Contract.
        public IReadOnlyList<Receipt> History=>history.AsReadOnly();
        public IReadOnlyList<Purchase> Orders=>purchases.AsReadOnly();
        public int Period=>signed.Count+1;
        public int Archived=>signed.Sum(c=>c.Days); // Days in finished contracts. Guests get this without the receipts.
        public const int LastPeriod=255;            // The save has one byte for the contract number.
        // What the books write as the item when the captain paid for new offers. Not in the list of gear, so no shop shows it and a build that doesn't know it refuses the save.
        public const Installation Reroll=(Installation)255;
        public const int RerollStep=100;            // Dollars the first new desk of a contract costs. Each further one costs this much more than the one before.
        // shortcut: at most 240 new desks in a whole career, because the save counts all orders in one byte and the gear needs the rest. Widen the count when the save format next changes.
        public const int MostRerolls=240;
        /// <summary>Dollars for the next new desk. day: days fished when the last contract was cleared, as in Purchase.AfterDay.</summary>
        public int RerollPrice(int day)=>RerollStep*(1+purchases.Count(p=>p.Reroll && p.AfterDay==day));
        public bool Owns(Installation item)=>purchases.Any(p=>p.Item==item);
        public int Capacity=>Owns(Installation.Heron)?CommercialHold.Racks:Owns(Installation.Northbound)?20:6; // Boxes. Live wells come on top.
        // The kit that catches a contract's fish, when the company owns it. Otherwise choice, the captain's last pick.
        public RailKit KitFor(MarketFish fish,RailKit choice)=>
            fish==MarketFish.Tuna?RailKit.Tuna: // Comes with Tin Minnow too.
            fish==MarketFish.Squid?RailKit.Squid: // Comes with Tin Minnow. The trip is at night, when nothing else aboard works.
            (fish==MarketFish.Herring || fish==MarketFish.Salmon) && Owns(Installation.Net)?RailKit.Net:
            fish==MarketFish.Pollock && Owns(Installation.Gillnet)?RailKit.Gill: // Four rods stay in reach beside it.
            fish==MarketFish.Cod && choice!=RailKit.Longline && Kits.LastOrDefault(k=>choice==RailKit.Gill?k==choice:k is RailKit.Gill or RailKit.Longline)==RailKit.Gill?RailKit.Gill: // Both kits catch cod. Without a pick the newer one goes.
            (fish==MarketFish.Cod || fish==MarketFish.Halibut) && Owns(Installation.LineKit)?RailKit.Longline:choice;
        // The kits that the shop sells for Tin Minnow's port rail, and what each is once it is fitted.
        static readonly (Installation Item,RailKit Kit)[] rail={(Installation.Net,RailKit.Net),(Installation.LineKit,RailKit.Longline),(Installation.Gillnet,RailKit.Gill)};
        /// <summary>The kit that an item from the shop puts on the port rail. None for anything else.</summary>
        public static RailKit KitOf(Installation? item)=>rail.FirstOrDefault(r=>r.Item==item).Kit;
        /// <summary>The kits for the port rail that the company owns, in the order they were bought.</summary>
        public IEnumerable<RailKit> Kits=>purchases.Where(p=>rail.Any(r=>r.Item==p.Item)).Select(p=>rail.First(r=>r.Item==p.Item).Kit);
        // The kit on Tin Minnow's port rail, where only one fits. choice: the captain's pick, used when the company owns it.
        // Without a pick the newest purchase is fitted.
        public RailKit Fit(RailKit choice)
        {
            if(Owns(Installation.Heron) || Owns(Installation.Northbound))return RailKit.None; // Neither kit fits a bigger boat.
            if(choice is RailKit.Squid or RailKit.Tuna)return choice;
            return Kits.Contains(choice)?choice:Kits.LastOrDefault(); // None when it owns none.
        }
        public Commercial():this(Guid.NewGuid()){}
        internal Commercial(Guid id){Id=id;}
        public static int Cost(Installation item)=>item switch {
            Installation.Net=>600,Installation.Heron=>1800,Installation.Rack=>450,Installation.Icer=>350,
            Installation.LineKit=>300,Installation.Gillnet=>300,Installation.Northbound=>5200,_=>Upgrade.Of(item)?.Price??-1};
        public static int Target(int period,int seats)
        {
            if(seats<2 || seats>6 || period<1)throw new ArgumentOutOfRangeException();
            return Contracts.Quota(period)*(70+15*(seats-2))/100;
        }
        // How many contracts must be cleared before the shop sells an item. The Northbound is the third boat, from the design.
        public static int Opens(Installation item)=>item switch {Installation.Net=>1,Installation.LineKit=>1,Installation.Gillnet=>1,Installation.Northbound=>4,_=>Upgrade.Of(item)?.Opens??2};
        // cleared: contracts finished so far. owns: what the company already has.
        public static bool Allowed(Installation item,int cleared,Func<Installation,bool> owns)
        {
            if(owns(item) || cleared<Opens(item))return false;
            switch(item)
            {
                case Installation.Net:
                // The small longline kit bolts to Tin Minnow's rail. Blue Heron buys her own rack below.
                case Installation.Gillnet:
                case Installation.LineKit:return !owns(Installation.Heron) && !owns(Installation.Northbound);
                case Installation.Heron:case Installation.Northbound:return true;
                case Installation.Rack:case Installation.Icer:return owns(Installation.Heron);
                default:return Upgrade.Of(item) is Upgrade u && (u.Before==null || owns(u.Before.Item));
            }
        }
        /// <summary>How good the parts of the company's boat are.</summary>
        public Refit Refit=>Refit.Of(Owns);
        public bool Offered(Company b,Installation item)=>b.Trade==this && b.AtCounter &&
            Allowed(item,Period-(b.Stage==TripStage.Cleared?0:1),Owns) && !Strands(b,item);
        // Buying item between the days of a signed contract would leave no gear aboard for its fish, while its quota is still owed.
        // Both big boats leave Tin Minnow's gear ashore. b: the company. item: what the shop would sell.
        public bool Strands(Company b,Installation item)
        {
            bool Can(Func<Installation,bool> owns)=>CatchPlan.All.Any(p=>p.Fish==b.Contract.Fish && p.Ready(owns)); // Gear for the contract, with this fleet.
            return b.Stage==TripStage.Paid && b.Owed>0 && Can(Owns) && !Can(x=>x==item || Owns(x));
        }
        // Gear that may land this species: longline gear of either size for cod and halibut, a net for the rest. A gillnet takes cod and pollock.
        // The Blue Heron comes with her own stern net.
        // Only the Blue Heron tows a net along the bottom for shrimp or a dredge for scallops, or carries the poles and the bait tank for skipjack.
        // Only the Northbound carries pots and live wells.
        // Jig lines for squid and heavy rods for tuna come with Tin Minnow.
        // The kinds after Scallop are never commercial cargo, see RodFish.
        public static bool Permits(MarketFish kind,Func<Installation,bool> owns)=>kind<=MarketFish.Scallop &&
            (kind==MarketFish.Squid || kind==MarketFish.Tuna ||
            (CommercialHold.Live(kind) ? owns(Installation.Northbound) :
            kind==MarketFish.Shrimp || kind==MarketFish.Skipjack || kind==MarketFish.Scallop ? owns(Installation.Heron) :
            (kind==MarketFish.Cod || kind==MarketFish.Pollock) && owns(Installation.Gillnet) ? true :
            kind==MarketFish.Cod || kind==MarketFish.Halibut ?
                owns(Installation.Rack) || owns(Installation.LineKit) : owns(Installation.Net) || owns(Installation.Heron)));
        internal int Cash(Company b)
        {
            int day=Archived+b.Days.Count;
            return (b.Last?.Closing ?? history.LastOrDefault()?.Closing ?? b.Start)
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
            int rods=fishing.Hold.Slots+(!fishing.Hold.Netted && fishing.Hold.Count>0 || fishing.Pending>0?1:0);
            if(!hold.Transfer(generation,revision,fishing.Hold.Clock,rods,changes))return false;
            fishing.Hold.ReservedSlots=(byte)Math.Max(0,6-hold.Capacity+hold.Used);
            Restow(ref fishing);
            return true;
        }
        // The commercial hold has just changed. Brings the books in line with it. A theft empties no box, so the pads stay as they are:
        // the gear also keeps some for iced fish that are in no box yet, which this hold doesn't know.
        void Restow(ref Fishery fishing)
        {
            var b=Book;
            b.LoadCount=hold.Aboard;b.LoadGrams=hold.LoadGrams;b.CargoRevision=hold.Revision;
            b.Freight=Inventory();
            fishing.Hold.Revision++;
            b.Revision++;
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
            next.Trade.purchases.Add(new Purchase(t.Archived+b.Days.Count,b.Captain,generation+1,item,quoted));
            return Commit(next);
        }
        // The captain pays for three new offers while the next contract is unsigned. generation: the books they saw. quoted: the price they saw, dollars.
        public bool Reroll(ulong actor,int revision,int generation,int quoted)
        {
            var b=Book;
            if(!Captain(actor,revision) || generation!=b.Generation || !b.CanReroll || quoted!=b.RerollCost)return false;
            var next=PortCodec.Copy(b);
            next.Trade.purchases.Add(new Purchase(b.Trade.Archived+b.Days.Count,b.Captain,generation+1,Commercial.Reroll,quoted));
            return Commit(next);
        }
        // For test builds: writes a new save that has just cleared its first contract, so the shop is open.
        // Every step goes through the normal ledger, so the save passes the same checks as a played one.
        // path: save file, which must not exist yet. host, name: the player who will host it.
        // A second, absent member signs on as the other crew.
        public static void CreateTestCompany(string path,Guid host,string name)
        {
            if(File.Exists(path))throw new IOException("That save slot is already in use.");
            var p=new Payday(Company.Trial(),b=>PortCodec.Save(path,b),1);
            p.Join(host,name,1);p.Join(Guid.NewGuid(),"Dockhand",2);
            var berth=new Frame(Harbor.Berth+System.Numerics.Vector3.UnitY,System.Numerics.Quaternion.Identity,default,default,default);
            var catches=default(Fishery); // Six full boxes of fresh mackerel, sold on each of the three days.
            for(int box=0;box<6;box++)
            {
                for(int i=0;i<4;i++)catches.Hold.Land();
                catches.Hold.FrozenCents=catches.Hold.CurrentCents;catches.Hold.Latch();
            }
            for(int day=0;day<3;day++)
            {
                p.Depart(1,p.Book.Revision);p.Observe(berth);
                p.Observe(new Frame(berth.Origin+System.Numerics.Vector3.UnitX*99,berth.Rotation,default,default,default));
                p.SetLines(1,p.Book.Generation,p.Book.Lines,berth,true);
                p.Bell(1,p.Book.Generation,p.Book.Lines,berth,catches);
                p.Pay(1,p.Book.Revision,new[]{0,0});
            }
            if(!p.Book.Continue)throw new InvalidDataException("Test company did not clear its contract. "+p.Error);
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
