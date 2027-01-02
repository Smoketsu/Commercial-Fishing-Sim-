using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Collections.Generic;

namespace Minnow
{
    public static partial class PortCodec
    {
        const int CFY5=0x35594643;
        const int CFY6=0x36594643; // Adds the contracts themselves. CFY5 only kept each quota.
        const int CFYU=0x55594643; // The same step for test companies.
        const int CFYC=0x43594643; // These three add who was hired for each day, the size of every fish sold and what the rod fish lost by lying warm: a company without commercial books,
        const int CFY9=0x39594643; // one with them,
        const int CFYX=0x58594643; // and a test company. An older build must not open them, because it would read a size as a gutted fish.
        const int CFYD=0x44594643; // These two add whether only the contract's own fish counts toward its quota, and what the others brought each day: a company with commercial books,
        const int CFYZ=0x5A594643; // and a test company. An older build must not open them, because it would count every sale.
        const int CFYE=0x45594643; // These three add the number of the price list that each contract sells by: a company without commercial books,
        const int CFYF=0x46594643; // one with them,
        const int CFYG=0x47594643; // and a test company. An older build must not open them, because it would sell by its own prices.
        const int Largest=50331648; // Most bytes in a save, 48 MiB. Sixteen full crab baskets, 1,280 crab of 31 bytes each, on all 1,004 days of 251 contracts come to about 40 million.
        const int CFYT=0x54594643; // A test company. Ordinary companies never carry it, so neither kind opens as the other.

        // The id of the books an ordinary company opens. Worked out from what never changes after contract one, so the
        // offers are the same however often the save is reopened before the next contract is signed.
        static Guid BooksId(Company b)
        {
            using var hash=SHA256.Create();
            var days=b.Trade?.history.Count>0?b.Trade.history:b.Days;
            var seed=b.Members[0].Profile.ToByteArray().Concat(days.Take(3).SelectMany(d=>BitConverter.GetBytes(d.Seed))).ToArray();
            return new Guid(hash.ComputeHash(seed).Take(16).ToArray());
        }
        // Gives an ordinary company that has cleared contract one the books it needs for the rest of its career.
        // A company whose old books do not add up stays as it is, finished and readable.
        internal static void OpenBooks(Company b)
        {
            if(b.Trade!=null || b.Testing || b.Stage!=TripStage.Cleared)return;
            b.Trade=new Commercial(BooksId(b));
            try{ValidateTrade(b,Format.Checkpoint);}
            catch(InvalidDataException){b.Trade=null;}
        }

        // Explicit dry run on a copy. Save() refuses to replace the source format or another company's UUID.
        public static Company TrialCopy(string source)
        {
            if(!File.Exists(source))throw new FileNotFoundException();
            var b=Load(source);
            Check(b.Trade==null);
            b.Trade=new Commercial();
            ValidateTrade(b,Format.Checkpoint);
            return b;
        }
        public static void CreateTrialCopy(string source,string destination)
        {
            var b=TrialCopy(source);
            var data=Encode(b,Format.Checkpoint);
            Decode(data,Format.Checkpoint);
            using var hash=System.Security.Cryptography.SHA256.Create();
            string tmp=destination+"."+Guid.NewGuid().ToString("N")+".tmp";
            try
            {
                using(var file=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
                {
                    file.Write(data,0,data.Length);file.Write(hash.ComputeHash(data),0,32);file.Flush(true);
                }
                File.Move(tmp,destination);
            }
            finally {if(File.Exists(tmp))File.Delete(tmp);}
        }

        static void WriteTrade(BinaryWriter w,Company b,Format format)
        {
            var t=b.Trade;
            w.Write(t.Id.ToByteArray());
            if(format!=Format.Public)w.Write(t.CommitId.ToByteArray());
            w.Write((byte)t.Period);
            foreach(var c in t.signed)WriteContract(w,c);
            if(b.Stage!=TripStage.Pier)WriteContract(w,b.Contract);
            Check(t.purchases.Count<=byte.MaxValue);w.Write((byte)t.purchases.Count);
            foreach(var x in t.purchases)
            {
                w.Write((ushort)x.AfterDay);w.Write((byte)x.Signer);w.Write(x.Generation);
                w.Write((byte)x.Item);w.Write(x.Price);
            }
            if(format==Format.Public)
            {
                w.Write(b.CounterReady);w.Write(b.SimulatedFits);w.Write((byte)b.Rail);
                w.Write(b.LoadGrams);w.Write(b.LoadCount);w.Write(b.CargoRevision);
                WriteBatches(w,b.Freight);
            }
        }
        static void WriteContract(BinaryWriter w,Contract c)
        {
            w.Write((byte)c.Region);w.Write((byte)c.Fish);w.Write((byte)c.Days);w.Write(c.Target);w.Write((byte)c.Weather);w.Write((byte)c.Threat);w.Write(c.Strict);w.Write(c.List);
        }
        // Refuses a job in a region without fish. Nobody could finish it, and no desk offers one. It does not ask whether the region is
        // Open, because tests close and open regions while jobs there go on. So an edited save could hold a job in a closed region.
        // strict: the file says whether only the job's own fish counts. In older files every sale does.
        // listed: the file says which price list the job sells by. In older files it is the first one.
        static Contract ReadContract(BinaryReader r,bool strict,bool listed)
        {
            var c=new Contract((RegionId)r.ReadByte(),(MarketFish)r.ReadByte(),r.ReadByte(),r.ReadInt32(),(TripWeather)r.ReadByte(),(ThreatKind)r.ReadByte(),strict && r.ReadBoolean(),listed?r.ReadByte():Prices.First);
            Check(Prices.Known(c.List) && Region.Of(c.Region)?.Fish.Length>0 && Enum.IsDefined(typeof(MarketFish),c.Fish) && c.Fish<=MarketFish.Scallop && // No job asks for the kinds that only a rod takes.
                c.Days>=Contracts.Shortest && c.Days<=Contracts.Longest &&
                Enum.IsDefined(typeof(TripWeather),c.Weather) && Enum.IsDefined(typeof(ThreatKind),c.Threat));
            return Moved(c);
        }
        // Jobs signed before every fish was put where it really lives. The job stays, and its buyer now asks for the fish that took
        // the old one's place there. Quota, days and weather do not change, and neither do the fish already sold.
        static Contract Moved(Contract c)
        {
            var fish=c.Fish==MarketFish.Mackerel && Region.Of(c.Region).Rod==MarketFish.Pollock?MarketFish.Pollock:
                c.Fish==MarketFish.KingCrab && c.Region==RegionId.GullInlet?MarketFish.JonahCrab:
                c.Fish==MarketFish.Halibut && Region.Of(c.Region).Protected==MarketFish.Halibut?MarketFish.Cod:c.Fish;
            return new Contract(c.Region,fish,c.Days,c.Target,c.Weather,c.Threat,c.Strict,c.List);
        }
        // contracts: the file has them. Older files only have quotas, all for three days in Gull Inlet. strict, listed: as in ReadContract.
        static void ReadTrade(BinaryReader r,Company b,Format format,bool contracts,bool strict,bool listed)
        {
            var t=b.Trade=new Commercial(new Guid(r.ReadBytes(16)));
            if(format!=Format.Public)t.CommitId=new Guid(r.ReadBytes(16));
            int n=r.ReadByte();Check(n>=1);
            for(int i=1;i<n;i++)t.signed.Add(contracts?ReadContract(r,strict,listed):Contract.Classic(r.ReadInt32(),Prices.First));
            if(contracts && b.Stage!=TripStage.Pier){b.signed=ReadContract(r,strict,listed);Check(b.signed.Target==b.Target);}
            n=r.ReadByte(); // Orders. ValidateOrders refuses unknown gear, the same gear twice and too many fees.
            for(int i=0;i<n;i++)t.purchases.Add(new Purchase(contracts?r.ReadUInt16():r.ReadByte(),r.ReadByte(),r.ReadInt32(),
                (Installation)r.ReadByte(),r.ReadInt32()));
            if(format==Format.Public)
            {
                b.CounterReady=r.ReadBoolean();b.SimulatedFits=r.ReadBoolean();b.Rail=(RailKit)r.ReadByte();Check(b.Rail<=RailKit.Gill); // Drum: the Blue Heron, for a company with both big boats.
                b.LoadGrams=r.ReadInt32();b.LoadCount=r.ReadInt32();b.CargoRevision=r.ReadInt32();
                b.Freight=ReadBatches(r,b.Contract.List);
                Check(b.LoadGrams>=0 && b.LoadGrams<=256000000 && b.LoadCount>=0 && b.LoadCount<=CommercialHold.Most &&
                    b.CargoRevision>=0 && b.Freight.Count(x=>!CommercialHold.Live(x.Kind))<=t.Capacity && b.Freight.Sum(x=>x.Count)<=b.LoadCount &&
                    b.Freight.Sum(x=>x.Grams)<=b.LoadGrams &&
                    (b.Stage==TripStage.Sailing || b.LoadGrams==0 && b.LoadCount==0 && b.CargoRevision==0));
            }
        }
        static void WriteBatches(BinaryWriter w,CargoBatch[] batches)
        {
            w.Write((byte)batches.Length);
            foreach(var x in batches)
            {
                w.Write((byte)(x.Slot+1));w.Write((byte)x.Kind);w.Write((byte)x.Count);
                w.Write(x.Fresh);w.Write(x.Cents);w.Write(x.Grams);
            }
        }
        static CargoBatch[] ReadBatches(BinaryReader r,byte list) // list: what they are priced by, see Prices.
        {
            int n=r.ReadByte();Check(n<=CommercialHold.Racks);
            int well=CommercialHold.LiveSlot; // Lowest place in the live wells that the next crab basket may stand in.
            var bins=new CargoBatch[n];int slot=0;
            for(int i=0;i<n;i++)
            {
                var x=bins[i]=new CargoBatch{Slot=r.ReadByte()-1,Kind=(MarketFish)r.ReadByte(),Count=r.ReadByte(),
                    Fresh=r.ReadInt32(),Cents=r.ReadInt32(),Grams=r.ReadInt32()};
                bool crab=CommercialHold.Live(x.Kind);
                Check(crab?x.Slot>=well && x.Slot<CommercialHold.LiveSlot+CommercialHold.LiveSlots:x.Loose?i==0:x.Slot==slot++);
                if(crab)well=x.Slot+1;
                Check(x.Count>=1 && x.Count<=(crab?CommercialHold.LiveCount:4) && x.Grams>0 && x.Grams<=500000*x.Count);
                int unit=Prices.Of(x.Kind,list); // Cents for one of the usual size. Refuses an unknown kind.
                bool sized=CommercialHold.Sized(x.Kind);int power=Prices.Power(x.Kind,list); // sized: their price goes by their size. power: see FishMark.Worth.
                int least=sized?FishMark.Worth(unit,0,power):unit; // Cents for the smallest and, on the next line, the largest one.
                int most=sized?FishMark.Worth(x.Kind==MarketFish.Cod?Prices.CutCod(list):unit,FishMark.Steps,power):unit;
                Check(x.Fresh>=least*x.Count && x.Fresh<=most*x.Count && x.Fresh%50==0 && x.Cents>=x.Fresh/2 && x.Cents<=x.Fresh);
            }
            return bins;
        }
        static void WriteCargo(BinaryWriter w,Receipt d,Format format)
        {
            if(format==Format.Public){WriteBatches(w,d.Cargo);return;}
            w.Write((ushort)d.Items.Length);
            foreach(var p in d.Items)
            {
                w.Write(p.Lot);w.Write((byte)p.Offset);w.Write(p.School);w.Write((byte)p.Sample);w.Write((byte)p.Kind);
                w.Write(p.Air);w.Write(p.Grams);w.Write((byte)p.Place);w.Write((byte)(p.Slot+1));w.Write(p.Ice);
                w.Write((byte)(p.Prepared?1|p.Size+1<<1:p.Size+1<<1));w.Write(p.Supported); // Bit 0: prepared. Above it the size number plus one, which is 0 for a fish without one.
            }
        }
        // sized: the save has the size of every fish. list: what the day sold by, see Prices.
        static void ReadCargo(BinaryReader r,Receipt d,Format format,bool sized,byte list)
        {
            if(format==Format.Public){d.Cargo=ReadBatches(r,list);return;}
            int n=r.ReadUInt16();Check(n<=CommercialHold.Most);
            if(n==0)return;
            d.Items=new CargoItem[n];
            for(int i=0;i<n;i++)
            {
                var (lot,offset,school,sample)=(r.ReadInt64(),r.ReadByte(),r.ReadInt32(),r.ReadByte());
                var (kind,air,grams,place)=((MarketFish)r.ReadByte(),r.ReadInt32(),r.ReadInt32(),(Custody)r.ReadByte());
                var (slot,ice,look,supported)=(r.ReadByte()-1,r.ReadInt32(),r.ReadByte(),r.ReadBoolean()); // look: see WriteCargo.
                Check(sized || look<=1);
                d.Items[i]=new CargoItem(lot,offset,school,sample,kind,air,grams,place,slot,ice,(look&1)!=0,supported,(look>>1)-1);
            }
            var hold=new CommercialHold(1,CommercialHold.Racks,list);
            Check(hold.Transfer(1,0,d.Ticks,0,d.Items));
            d.Cargo=hold.Batches(d.Ticks);
        }
        // Contract one has five possible quotas. Later ones are kept as signed, because a newer generator may write others.
        static bool ValidTarget(int period,int target,byte list)=>period>1?target>0 && target<=10000000:Enumerable.Range(2,5).Any(n=>Harbor.Target(n,list)==target);
        // The orders, in saves and in what guests get. Gear is known to the shop and bought once. Fees for new offers were paid while offers were on
        // the desk, each at its own price. Together they are never so many that their count outgrows its byte. If RerollStep ever changes, saves from before need the old price here.
        static void ValidateOrders(Company b)
        {
            var gear=b.Trade.purchases.Where(p=>!p.Reroll).Select(p=>p.Item).ToArray();
            Check(gear.All(x=>Enum.IsDefined(typeof(Installation),x)) && gear.Distinct().Count()==gear.Length);
            var fees=b.Trade.purchases.Where(p=>p.Reroll).ToArray();
            Check(fees.Length<=Commercial.MostRerolls);
            var desks=new HashSet<int>();int day=0; // Days fished when each contract was cleared, and so far.
            foreach(var c in b.Trade.signed)desks.Add(day+=c.Days);
            if(b.Continue)desks.Add(day+b.Days.Count);
            foreach(var desk in fees.GroupBy(p=>p.AfterDay))
                Check(desks.Contains(desk.Key) && desk.Select((p,i)=>p.Price==Commercial.RerollStep*(i+1)).All(right=>right));
        }
        static void ValidateTrade(Company b,Format format)
        {
            var t=b.Trade;
            Check(t.CommitId!=Guid.Empty && t.Id!=Guid.Empty && b.Generation>=0 && b.Revision>=0 && b.Online<=6 &&
                b.Members.Where(m=>m.Peer!=0).Select(m=>m.Peer).Distinct().Count()==b.Online);
            if(format!=Format.Public)Check(b.Members.All(m=>m.Profile!=Guid.Empty) &&
                b.Members.Select(m=>m.Profile).Distinct().Count()==b.Members.Count);
            Check(b.Stage==TripStage.Pier ? b.Period==1 && b.Target==0 : ValidTarget(b.Period,b.Target,b.Contract.List));
            Check(b.Finished ? b.Days.Count==b.Contract.Days && (b.Owed==0)==(b.Stage==TripStage.Cleared) :
                b.Stage!=TripStage.Paid || b.Days.Count<b.Contract.Days);
            ValidateOrders(b);
            var all=t.history.Concat(b.Days).ToArray();
            // A guest's copy starts at the current contract. The host has already checked everything before it.
            int past=format==Format.Public?t.Archived:0; // Days missing from this copy.
            int job=past>0?t.signed.Count:0;             // Contract the day being checked belongs to, counted from 0.
            int cash=past>0?b.Days[0].Opening:b.Start,order=0,serial=0,cleared=job,credit=0;
            var owned=new HashSet<Installation>();
            // The test menu may give or take away any gear at any time, so a test company's past days may use all of it.
            if(b.Testing)
            {
                foreach(Installation item in Enum.GetValues(typeof(Installation)))owned.Add(item);
                while(order<t.purchases.Count && t.purchases[order].AfterDay==0)Check(t.purchases[order++].Price==0);
            }
            while(past>0 && order<t.purchases.Count && t.purchases[order].AfterDay<=past){serial=t.purchases[order].Generation;owned.Add(t.purchases[order++].Item);}
            for(int i=0;i<all.Length;i++)
            {
                var d=all[i];
                bool active=i==all.Length-1 && (b.Stage==TripStage.Sailing || b.Stage==TripStage.Replay);
                bool unpaid=active || i==all.Length-1 && b.Stage==TripStage.Settlement;
                Check(d.Opening==cash && d.Ticks>=0 && d.Ticks<=Harbor.DayTicks && d.Uncollected>=0 && d.Escaped>=0 &&
                    (unpaid?d.Signer==-1:d.Crew.Contains(d.Signer)) && (!d.Late || d.Ticks==Harbor.DayTicks));
                Check(!active || d.Deposited==0 && d.Items.Length==0 && d.Awards.Length==0 && d.Ticks==0 &&
                    d.Disaster==Loss.None && !d.Late);
                Check(d.Boxes.Length+d.Cargo.Count(x=>!CommercialHold.Live(x.Kind))+(d.LooseCount>0?1:0)<=
                    (owned.Contains(Installation.Heron)?CommercialHold.Racks:owned.Contains(Installation.Northbound)?20:6));
                Check(d.Packed>=0 && (d.Packed&CatchHold.BoxBits)>>(3*d.Boxes.Length)==0 && d.RodLoss<=d.Boxes.Sum()+d.LooseCents);
                var contract=job<t.signed.Count?t.signed[job]:b.Contract; // The one this day belongs to.
                for(int k=0;k<d.Boxes.Length;k++)Check(ValidRod(d.InBox(k),d.Boxes[k],contract.List) && d.InBox(k)>0);
                Check(ValidRod(d.LooseCount,d.LooseCents,contract.List));
                bool Permitted(MarketFish kind)=>Commercial.Permits(kind,owned.Contains);
                Check(d.Cargo.All(x=>Permitted(x.Kind)) && d.Items.All(x=>Permitted(x.Kind)));
                Check(d.Other==0 || contract.Strict && !d.Late && d.Other>0 && d.Other<=d.Gross);
                cash=d.Closing;credit+=d.Credit;
                if(d.Day==contract.Days && !unpaid)
                {
                    int target=contract.Target;
                    Check(ValidTarget(++job,target,contract.List));
                    if(credit>=target)cleared++;
                    else Check(i==all.Length-1 && b.Stage==TripStage.Failed);
                    credit=0;
                }
                while(order<t.purchases.Count && t.purchases[order].AfterDay==past+i+1)
                {
                    var x=t.purchases[order++];
                    if(x.Reroll)
                    {
                        Check(cash>=x.Price && x.Signer>=0 && x.Signer<b.Members.Count && (b.Testing || x.Generation>serial && x.Generation<=b.Generation));
                        cash-=x.Price;serial=x.Generation;continue; // The rest is checked in ValidateOrders.
                    }
                    if(b.Testing)
                    {
                        Check((x.Price==0 || x.Price==Commercial.Cost(x.Item)) && cash>=x.Price);
                        cash-=x.Price;continue;
                    }
                    Check(!unpaid && !(i==all.Length-1 && b.Finished && !b.Continue) &&
                        x.Generation>serial && x.Generation<=b.Generation && x.Signer>=0 && x.Signer<b.Members.Count &&
                        Commercial.Allowed(x.Item,cleared,owned.Contains) && Commercial.Cost(x.Item)==x.Price && cash>=x.Price);
                    owned.Add(x.Item);cash-=x.Price;serial=x.Generation;
                }
            }
            Check(order==t.purchases.Count && b.Cash==cash);
        }
        static int TopRod(byte list)=>FishMark.Worth(Prices.Rod(list),FishMark.Steps,Prices.Power(MarketFish.Mackerel,list)); // Cents for the largest fresh rod fish.
        // Whether count rod fish can be worth this. The smallest one, long spoiled, brings half of its own price. list: what they sold by, see Prices.
        static bool ValidRod(int count,int cents,byte list)=>count>=0 && count<=4 && cents%50==0 && cents>=count*(FishMark.Worth(Prices.Rod(list),0,Prices.Power(MarketFish.Mackerel,list))/2) && cents<=count*TopRod(list);
    }
}
