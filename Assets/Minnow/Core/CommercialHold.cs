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
        int Price(byte list)=>Kind==MarketFish.Cod && Prepared?Prices.CutCod(list):Prices.Of(Kind,list); // Cents for a fresh one of the usual size. list: see Prices.
        public int Fresh(byte list)=>FishMark.Worth(Price(list),Size,Prices.Power(Kind,list));
        // Crab is sold alive. Its Ice is the tick it went too long without water, and then it is worth half.
        public int Cents(int tick,byte list)
        {
            if(CommercialHold.Live(Kind))return Ice<0?Fresh(list):Fresh(list)/2;
            return FishMark.Pay(Price(list),Size,FishMark.GradeAt(Air,Ice,tick),Prices.Power(Kind,list));
        }
        internal bool Valid(int tick,int slots)
        {
            bool crab=CommercialHold.Live(Kind);
            return Lot>0 && Offset>=0 && Offset<(crab?CommercialHold.LiveCount:16) && School>=0 && Sample>=0 && Sample<(crab?CommercialHold.LiveCount:64) &&
                (byte)Kind>=1 && (byte)Kind<=(byte)MarketFish.Scallop && (!Prepared || Kind==MarketFish.Cod) &&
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
        public readonly byte List; // What its fish sell by, see Prices.
        public CommercialHold(int trip,int capacity,byte list=Prices.Now)
        {
            if(trip<1 || capacity!=6 && capacity!=20 && capacity!=Racks)throw new ArgumentOutOfRangeException();
            Trip=trip;Capacity=capacity;List=list;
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
                    Count=g.Count(),Cents=g.Sum(p=>p.Cents(tick,List)),Fresh=g.Sum(p=>p.Fresh(List)),Grams=g.Sum(p=>p.Grams)}).ToArray();
        }
    }
}
