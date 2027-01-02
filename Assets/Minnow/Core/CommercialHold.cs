using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;

namespace Minnow
{
    // Stable across gear assemblies. Translate their local enums explicitly.
    public enum MarketFish : byte { Mackerel=1, Herring, Pollock, Cod, Halibut, KingCrab, Shrimp, Squid, JonahCrab, Salmon, Tuna, Skipjack, Scallop,
        Haddock, StripedBass, ArcticChar, Redfish, Sculpin, Wolffish, ShorthornSculpin, BlackRockfish, KelpGreenling, AtkaMackerel, Lingcod, IrishLord } // From Haddock on: only on the rods, see RodFish. Never in a contract or a commercial hold. // Saved by number. Add new ones at the end.
    public enum Custody : byte { Wet, Well, Table, Cradle, Tub, Box, Bait, Lost }
    public readonly struct CargoItem
    {
        public readonly long Lot;
        public readonly int Offset, School, Sample, Air, Ice, Slot, Grams;
        public readonly int Size;    // Size number, see FishMark. -1 for what is sold at one price, and for all fish sold before price went by size.
        public readonly MarketFish Kind;
        public readonly bool Prepared, Supported;
        public readonly Custody Place;
        public CargoItem(long lot,int offset,int school,int sample,MarketFish kind,int air,int grams,
            Custody place,int slot=-1,int ice=-1,bool prepared=false,bool supported=false,int size=-1)
        {
            Lot=lot;Offset=offset;School=school;Sample=sample;Kind=kind;Air=air;Grams=grams;
            Place=place;Slot=slot;Ice=ice;Prepared=prepared;Supported=supported;Size=size;
        }
        public CargoItem Move(Custody place,int slot=-1,int ice=-1,bool prepare=false,bool support=false)=>
            new CargoItem(Lot,Offset,School,Sample,Kind,Air,Grams,place,slot,ice<0?Ice:ice,Prepared||prepare,Supported||support,Size);
        // Cents for a fresh one of the usual size. Crab sold before they went up have no Prepared mark, so old sales keep their sum.
        int Price=>Kind==MarketFish.Cod && Prepared?CommercialHold.CutCod:CommercialHold.Live(Kind) && !Prepared?CommercialHold.OldCrab:CommercialHold.Price(Kind);
        public int Fresh=>FishMark.Worth(Price,Size);
        // Crab is sold alive. Its Ice is the tick it went too long without water, and then it is worth half.
        public int Cents(int tick)
        {
            if(CommercialHold.Live(Kind))return Ice<0?Fresh:Fresh/2;
            return FishMark.Pay(Price,Size,FishMark.GradeAt(Air,Ice,tick));
        }
        internal bool Valid(int tick,int slots)
        {
            bool crab=CommercialHold.Live(Kind);
            return Lot>0 && Offset>=0 && Offset<(crab?CommercialHold.LiveCount:16) && School>=0 && Sample>=0 && Sample<(crab?CommercialHold.LiveCount:64) &&
                (byte)Kind>=1 && (byte)Kind<=(byte)MarketFish.Scallop && (!Prepared || Kind==MarketFish.Cod || crab) &&
                Air>=0 && Air<=tick && (Ice==-1 || Ice>=Air && Ice<=tick) &&
                Grams>0 && Grams<=500000 && Size>=-1 && Size<=FishMark.Steps && (Size<0 || CommercialHold.Sized(Kind)) && (byte)Place<=(byte)Custody.Lost &&
                (crab ? Place==Custody.Well && Slot>=CommercialHold.LiveSlot && Slot<CommercialHold.LiveSlot+CommercialHold.LiveSlots :
                    Place==Custody.Box ? Slot>=0 && Slot<slots && Ice>=0 : Slot==-1) &&
                (Kind!=MarketFish.Halibut || Supported || Place==Custody.Wet || Place==Custody.Lost) &&
                (Place!=Custody.Bait || Kind==MarketFish.Cod && Ice==-1 && !Prepared);
        }
        internal bool Follows(CargoItem p)
        {
            if(School!=p.School || Sample!=p.Sample || Kind!=p.Kind || Air!=p.Air || Grams!=p.Grams || Size!=p.Size ||
                p.Supported&&!Supported || p.Prepared&&!Prepared || p.Ice>=0 && (Ice!=p.Ice || Prepared!=p.Prepared) ||
                p.Place==Custody.Box || p.Place==Custody.Bait || p.Place==Custody.Lost) return false;
            if(Place==Custody.Lost)return true;
            if(Slot!=p.Slot && CommercialHold.Live(Kind))return false;
            if(Place==p.Place)return Ice!=p.Ice || Prepared!=p.Prepared || Supported!=p.Supported;
            return p.Place switch {
                Custody.Wet=>Place==Custody.Well || Place==Custody.Table || Place==Custody.Cradle,
                Custody.Well=>Place==Custody.Table || Place==Custody.Tub,
                Custody.Cradle=>Place==Custody.Table,
                Custody.Table=>Place==Custody.Tub || Place==Custody.Bait || Place==Custody.Box,
                Custody.Tub=>Place==Custody.Box,
                _=>false };
        }
    }

    public sealed class CargoBatch
    {
        public MarketFish Kind {get; internal set;}
        public int Count {get; internal set;}
        public int Cents {get; internal set;}
        public int Fresh {get; internal set;}
        public int Grams {get; internal set;}
        public int Slot {get; internal set;}
        public bool Loose=>Slot==-1;
    }

    // Only host landing adapters submit committed samples. No client command accepts a fish, grade or amount.
    public sealed class CommercialHold
    {
        // Live wells of the Northbound. Their baskets come after the boxes and do not use up a box place.
        public const int Racks=96; // Boxes in the twelve racks of the Blue Heron, eight in each.
        public const int LiveSlot=20,LiveSlots=16,LiveCount=80; // Number of the first basket place, places in the four wells, and crab in a full basket. Place n is in well n%4.
        public const int Most=LiveSlots*LiveCount; // Animals in one hold: sixteen full baskets. The Blue Heron's racks take 384 fish.
        /// <summary>Crab, which are kept and sold alive.</summary>
        public static bool Live(MarketFish kind)=>kind==MarketFish.KingCrab || kind==MarketFish.JonahCrab;
        /// <summary>Fish whose size varies, and with it their price.</summary>
        public static bool Sized(MarketFish kind)=>FishMark.Length(kind)>0 || kind==MarketFish.Tuna;
        public const int CutCod=5000; // Cents for a gutted cod of the usual size.
        public const int OldCrab=1250; // Cents for a crab sold before the price went up to what Price says. Only old saves have them.
        /// <summary>What one fresh fish of the usual size sells for, cents. See FishMark.Worth for the others.</summary>
        public static int Price(MarketFish fish)=>fish switch {
            MarketFish.Mackerel=>2500, MarketFish.Herring=>3750, MarketFish.Cod=>4000, MarketFish.Halibut=>5500,
            MarketFish.KingCrab=>2500, MarketFish.Shrimp=>3750, // A scoop of shrimp. The same as a herring until prices are balanced.
            MarketFish.Squid=>3750, // Ten squid. The same again.
            MarketFish.Pollock=>2500, // The same as a mackerel, because the rod boxes count and grade both alike.
            MarketFish.Salmon=>3750, // The same as a herring until prices are balanced.
            MarketFish.JonahCrab=>2500, // The same as a king crab until prices are balanced.
            MarketFish.Tuna=>60000, // One fish for a day's work until prices are balanced. A real one brings thousands.
            MarketFish.Skipjack=>3750, // The same as a herring until prices are balanced.
            MarketFish.Scallop=>3750, // The same again.
            _=>throw new InvalidDataException("Unpriced species") };
        readonly Dictionary<(long,int),CargoItem> items=new Dictionary<(long,int),CargoItem>();
        public int Trip {get;}
        public int Capacity {get;}
        public int Revision {get;private set;}
        public int Clock {get;private set;}
        public int Count=>items.Count;
        public int NextDrop {get;private set;}=-1;
        public int Used {get;private set;}
        public int LoadGrams {get;private set;}
        public int Aboard {get;private set;}
        public IEnumerable<CargoItem> Items=>items.Values;
        public CommercialHold(int trip,int capacity)
        {
            if(trip<1 || capacity!=6 && capacity!=20 && capacity!=Racks)throw new ArgumentOutOfRangeException();
            Trip=trip;Capacity=capacity;
        }
        // Validate a whole scoop before changing either the hold or the batch revision.
        public bool Transfer(int trip,int revision,int tick,int rodSlots,params CargoItem[] changes)
        {
            if(trip!=Trip || revision!=Revision || tick<Clock || tick>Harbor.DayTicks || rodSlots<0 || rodSlots>6 ||
                changes==null || changes.Length==0 || changes.Length>Most)return false;
            var next=new Dictionary<(long,int),CargoItem>(items);
            var seen=new HashSet<(long,int)>();
            foreach(var p in changes)
            {
                var key=(p.Lot,p.Offset);
                if(!p.Valid(tick,Capacity) || !seen.Add(key))return false;
                if(items.TryGetValue(key,out var old) && !p.Follows(old))return false;
                next[key]=p;
            }
            if(next.Count>Most)return false;
            var samples=new HashSet<(int,int)>();
            var bins=new Dictionary<int,(MarketFish kind,int count)>();
            var wells=new Dictionary<int,long>(); // Basket in each live well.
            int grams=0,aboard=0,highest=-1;
            foreach(var p in next.Values)
            {
                if(!samples.Add((p.School,p.Sample)))return false;
                if(p.Place==Custody.Bait || p.Place==Custody.Lost || p.Place==Custody.Wet)continue;
                grams=checked(grams+p.Grams);aboard++;
                if(Live(p.Kind))
                {
                    if(wells.TryGetValue(p.Slot,out long basket) && basket!=p.Lot)return false;
                    wells[p.Slot]=p.Lot;continue;
                }
                if(p.Place!=Custody.Box && p.Place!=Custody.Tub)continue;
                if(bins.TryGetValue(p.Slot,out var b) && (b.kind!=p.Kind || b.count>=4))return false;
                bins[p.Slot]=(p.Kind,b.count+1);
                highest=Math.Max(highest,p.Slot);
            }
            if(bins.Count+rodSlots>Capacity || highest+1+(bins.ContainsKey(-1)?1:0)!=bins.Count)return false;
            // A latched partial box is closed. One call can latch multiple fish together.
            foreach(var p in items.Values)
                if(p.Place==Custody.Box && changes.Any(q=>q.Place==Custody.Box && q.Slot==p.Slot))return false;
            foreach(var p in changes)items[(p.Lot,p.Offset)]=p;
            Used=bins.Count;LoadGrams=grams;Aboard=aboard;Clock=tick;Revision++;return true;
        }
        // Closed boxes that a pelican can take from. A tuna and a halibut are too heavy for it. It leaves one fish in each box, because the
        // gear that filled the boxes numbers the next one by how many there are.
        IEnumerable<IGrouping<int,CargoItem>> Pecked=>items.Values.Where(p=>p.Place==Custody.Box && p.Kind!=MarketFish.Tuna && p.Kind!=MarketFish.Halibut)
            .GroupBy(p=>p.Slot).Where(g=>g.Count()>1);
        /// <summary>How many fish pelicans could carry off.</summary>
        public int Loot=>Pecked.Sum(g=>g.Count()-1);
        /// <summary>Takes one fish out of the last such box. Returns its kind, 0 when there is none.</summary>
        public MarketFish Steal()
        {
            var box=Pecked.OrderBy(g=>g.Key).LastOrDefault();
            if(box==null)return 0;
            var p=box.First();
            items.Remove((p.Lot,p.Offset));
            LoadGrams-=p.Grams;Aboard--;Revision++;
            return p.Kind;
        }
        public CargoBatch[] Batches(int tick)
        {
            if(tick<Clock || tick>Harbor.DayTicks)throw new InvalidDataException("Cargo clock");
            NextDrop=-1;
            foreach(var p in Items)
            {
                if(p.Place!=Custody.Tub || p.Ice>=0 || tick-p.Air>=24000)continue;
                int stamp=p.Air+(tick-p.Air>=12000?24000:12000);
                if(NextDrop<0 || stamp<NextDrop)NextDrop=stamp;
            }
            return Items.Where(p=>p.Place==Custody.Box || p.Place==Custody.Tub || Live(p.Kind))
                .GroupBy(p=>p.Slot).OrderBy(g=>g.Key).Select(g=>new CargoBatch{Slot=g.Key,Kind=g.First().Kind,
                    Count=g.Count(),Cents=g.Sum(p=>p.Cents(tick)),Fresh=g.Sum(p=>p.Fresh),Grams=g.Sum(p=>p.Grams)}).ToArray();
        }
    }
}
