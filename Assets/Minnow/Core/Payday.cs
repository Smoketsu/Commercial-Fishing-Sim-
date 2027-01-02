using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum TripStage : byte { Pier, Sailing, Replay, Settlement, Paid, Cleared, Failed }
    public enum PortAction : byte { Captain, Mate, Depart, Bell, Payroll, Retry, Tie, CastOff, Train, Spec, Buy, Install, Rail, Reroll }

    public static class Harbor
    {
        public const int DayTicks=21*60*50;
        public const float LimitKnots=2,MetresToKnots=1.94384f;
        public static readonly V Berth=new V(0,0,-96);
        public static V Offset(Frame f)=>Berth-Fishery.Flat(f.Origin);
        public static bool Inside(Frame f)=>Math.Abs(Offset(f).X)<=8 && Math.Abs(Offset(f).Z)<=12;
        // Where a route from the boat starts, world metres. A boat lying in the berth is too near the quay for the room
        // Soundings.Leg keeps from land, so every way out would look blocked. It starts from the middle of the berth.
        public static V Start(V boat)=>Inside(new Frame(boat,default,default,default,default))?Berth:boat;
        public static float Speed(Frame f)=>Fishery.Flat(f.Velocity).Length()*MetresToKnots;
        public static float DockLimit(int rank)=>LimitKnots*(1+.05f*Math.Clamp(rank,0,4));
        public static bool Safe(Frame f,int rank=0)=>Inside(f) && Speed(f)<DockLimit(rank);
        // What contract one asks of this crew, dollars. Four of them owe the middle number, and each one more or fewer changes it by 15%. That is about 60% of three full chests from near the dock. list: see Prices.
        public static int Target(int crew,byte list=Prices.Now)
        {
            if(crew<2 || crew>6)throw new ArgumentOutOfRangeException(nameof(crew));
            return (list==Prices.First?1200:800)*Contracts.Crew(crew)/100;
        }
        // Positive cents. Apply the discount before rounding each batch, ties up.
        public static int Price(int cents,bool late)=>late ? (cents+100)/200:(cents+50)/100;
        public static int Secured(CatchHold h,bool late=false)
        {
            int total=0;
            for(int i=0;i<h.Slots;i++) total+=Price(h.BatchCents(i),late);
            return total;
        }
    }

    public sealed class Account
    {
        public Guid Profile;  // private to the host's checkpoint
        public string Name;
        public int Wallet;
        public readonly Training Training=new Training();
        public ulong Peer;    // connection key, never persisted
    }

    public sealed class Receipt
    {
        public int Day,Seed,Opening,Signer=-1,Ticks,LooseCount,LooseCents,Escaped,Packed,Uncollected;
        internal CargoItem[] Items=Array.Empty<CargoItem>();
        public CargoBatch[] Cargo {get;internal set;}=Array.Empty<CargoBatch>();
        public IReadOnlyList<CargoItem> Audit=>Array.AsReadOnly(Items);
        public int RodLoss=>(Packed>>18)*50; // Cents the rod fish lost by lying warm, in the bits of Packed above the boxes. PortCodec works it out for receipts from before price went by size.
        public int FreshCents=>Boxes.Sum()+LooseCents+RodLoss+Cargo.Sum(c=>c.Fresh);
        public int InBox(int i)=>(Packed>>(3*i))&7;
        public int[] Awards=Array.Empty<int>();
        public int[] Crew=Array.Empty<int>(),Wages=Array.Empty<int>(),Boxes=Array.Empty<int>();
        public bool Late;
        public Loss Disaster;
        public Hire Hand;                       // The deckhand hired for this day, or None.
        public int HandPay=>Hand==Hire.None?0:Gross*Deckhand.Terms(Hand).Share/100; // Their share of the sale, in dollars. Never more than the day brought in.
        public int Deposited
        {
            get {int n=LooseCount+Cargo.Sum(c=>c.Count);for(int i=0;i<Boxes.Length;i++) n+=InBox(i);return n;}
        }
        public int GradeLossCents=>FreshCents-Boxes.Sum()-LooseCents-Cargo.Sum(c=>c.Cents);
        public int OnTimeValue=>Cargo.Sum(c=>Harbor.Price(c.Cents,false))+Boxes.Sum(c=>Harbor.Price(c,false))+Harbor.Price(LooseCents,false);
        public int Gross=>Disaster!=Loss.None ? 0:Cargo.Sum(c=>Late && c.Loose?0:Harbor.Price(c.Cents,Late))+Boxes.Sum(c=>Harbor.Price(c,Late))+(Late ? 0:Harbor.Price(LooseCents,false));
        public int Other;                       // Dollars of Gross from fish the contract did not ask for. They don't count toward its quota. 0 where every sale counts.
        public int Credit=>Late ? 0:Gross-Other; // Dollars that count toward the quota.
        // Works out Other for a day that has just been sold. fish: what the contract asks for. hold: the rod fish that were sold, which Boxes and LooseCents come from.
        // Every box, and the tub after them, is rounded by itself as in Gross. So nothing in one box can change what another counts.
        internal void Sort(MarketFish fish,CatchHold hold)
        {
            Other=Credit==0?0:Enumerable.Range(0,Boxes.Length+1).Sum(i=>Harbor.Price(i<Boxes.Length?Boxes[i]:LooseCents,false)-Harbor.Price(hold.Worth(fish,i),false))+
                Cargo.Where(c=>c.Kind!=fish).Sum(c=>Harbor.Price(c.Cents,false));
        }
        public int Closing=>Opening+Gross-HandPay-Wages.Sum();
    }

    public sealed class Company
    {
        public TripStage Stage;
        // Only on the live board. 0 outbound, odd returning, positive even tied.
        // Incrementing prevents a delayed sale from a previous tie-up on this trip.
        public int Lines;
        public bool Tied=>Lines>0 && Lines%2==0;
        public int Captain=-1,Mate=-1,Target,Revision,Generation;
        public readonly List<Account> Members=new List<Account>();
        public readonly List<Receipt> Days=new List<Receipt>();
        public Receipt Last=>Days.Count==0 ? null:Days[Days.Count-1];
        // Whoever was hired last, or None. A day with a crew in between does not count. Host only, because guests do not get finished contracts.
        public Hire LastHire=>(Trade?.history??new List<Receipt>()).Concat(Days).LastOrDefault(d=>d.Hand!=Hire.None)?.Hand??Hire.None;
        public Commercial Trade {get;internal set;}
        public static Company Trial()=>new Company{Trade=new Commercial()};
        public static Company Test()=>new Company{Trade=new Commercial(),Testing=true};
        public bool Testing {get;internal set;} // Started from the test menu. Saved, sent to guests, and never changes.
        internal bool Folded;                   // Read from a file that still had a First mate. Not saved.
        internal byte list=Prices.Opening;      // What contract one sells by, see Prices.
        public int Start=200;                   // Dollars the company began with. Only a test company may differ.
        public bool Crewed=>Online>=1;                 // Enough players to leave the pier. One alone takes a deckhand, see Alone.
        public bool Alone=>!Testing && Online==1;      // One player is connected, so a hired deckhand would come along on the next trip.
        // The hired deckhand is on this trip: its manifest names one player. Every screen can work this out, and who was hired is on the receipt.
        public bool Hired=>!Testing && Stage==TripStage.Sailing && Last.Crew.Length==1;
        public int Seats=>Math.Max(2,Online);      // Crew size used for the sales target. One tester gets the two-player target.
        public int Period=>Trade?.Period??1;
        public bool Continue=>Trade!=null && Stage==TripStage.Cleared && Period<Commercial.LastPeriod;
        internal Contract signed;                  // Set when signing. Companies from before contracts were generated leave it empty.
        public Contract Contract=>signed.Days>0?signed:Contract.Classic(Target,list); // The job being worked, or just finished.
        // The jobs on the buyer's desk once a contract is cleared. Everyone works out the same ones.
        public Contract[] Offers()
        {
            if(!Continue)return Array.Empty<Contract>();
            int day=Trade.Archived+Days.Count; // Purchases with this number were made since the contract was cleared.
            return Contracts.Desk(Trade.Id,Period+1,Seats,Last.Closing,x=>Trade.Orders.Any(p=>p.Item==x && p.AfterDay<day),Trade.Orders.Where(p=>p.AfterDay>=day));
        }
        public int RerollCost=>Continue?Trade.RerollPrice(Trade.Archived+Days.Count):0; // Dollars for three new offers now. 0 while there are none to replace.
        public bool CanReroll=>Continue && Cash>=RerollCost && Trade.Orders.Count(p=>p.Reroll)<Commercial.MostRerolls;
        // The company already owns gear that can reach this offer's quota. Until then it cannot sign it.
        public bool Equipped(Contract offer)=>Contracts.PlanFor(offer,Period+1,Cash,Trade.Owns)?.Ready(Trade.Owns)==true;
        public bool AtCounter=>Continue || Trade!=null && Stage==TripStage.Paid;
        public int LoadGrams,LoadCount,CargoRevision;
        public bool CounterReady,SimulatedFits;
        public RailKit Rail; // Which kit goes out next: the captain's pick, or else the one for the contract. Drum picks the Blue Heron over the Northbound. Sent to guests, never saved.
        public CargoBatch[] Freight=Array.Empty<CargoBatch>();
        public int Cash=>Trade?.Cash(this) ?? Last?.Closing ?? 200;
        public int CargoValue(bool loose,bool late=false)
        {
            int amount=0;
            foreach(var batch in Freight)
                if(batch.Loose==loose && !(late && loose))amount+=Harbor.Price(batch.Cents,late);
            return amount;
        }
        public int Banked=>Days.Sum(d=>d.Credit);
        public int Owed=>Math.Max(0,Target-Banked);
        public bool Finished=>Stage==TripStage.Cleared || Stage==TripStage.Failed;
        public bool LockerOpen=>Stage==TripStage.Pier || Stage==TripStage.Paid || Continue; // Crew may train and buy their own gear.
        public bool Planning=>Stage==TripStage.Pier || Stage==TripStage.Paid || Stage==TripStage.Replay;
        public int Online=>Members.Count(m=>m.Peer!=0);
        public int Seat(ulong peer)=>peer==0 ? -1:Members.FindIndex(m=>m.Peer==peer);
        public bool Connected(int seat)=>seat>=0 && seat<Members.Count && Members[seat].Peer!=0;
        public string Label(int seat)=>seat<0 ? "Unassigned":Members[seat].Name+" #"+(seat+1);
    }

    // Only the host owns this object. Peers see a redacted copy of the book.
    public sealed partial class Payday
    {
        public Company Book {get;private set;}
        public int Left {get;private set;}
        public string Error {get;private set;}="";
        public bool Frozen=>pending!=null;
        readonly Action<Company> save;
        readonly int seed;
        // The one switch for careers. False ends an ordinary company after contract one, as before.
        static readonly bool Career=true;
        Company pending;
        public Payday(Company book,Action<Company> save,int seed)
        {
            Book=book;
            this.save=save;
            this.seed=seed;
            if(Book.Stage==TripStage.Sailing) Book.Stage=TripStage.Replay;
            if(Career)PortCodec.OpenBooks(Book);
        }

        public bool Admits(Guid profile)
        {
            if(profile==Guid.Empty || Frozen || Book.Online>=6) return false;
            int i=Book.Members.FindIndex(m=>m.Profile==profile);
            if(Book.Connected(i)) return false;
            if(Book.Stage==TripStage.Sailing)
                return Array.IndexOf(Book.Last.Crew,i)>=0;
            return i>=0 || ((!Book.Finished || Book.Continue) && Book.Members.Count<18);
        }

        // What a guest reads in the menu when the host turns them away, or when no answer came.
        public const string Full="The crew is full.",
            NoAnswer="Could not join. The crew may be full, out at sea or on another version, or the address is wrong. Ask the host, and try again at the pier.";
        /// <summary>Why the crew cannot take a guest now. The host sends it to a guest it turned away.</summary>
        public string Refusal=>Book.Online>=6?Full:
            Book.Stage!=TripStage.Sailing?"The host could not take you aboard. If you just dropped out, wait a moment and try again with the same name.":
            Book.Hired?"The host is out at sea alone. Join when they are back at the pier.":
            "The crew is out at sea. Join when they are back at the pier. If you left with them today, use the same name.";

        public int Join(Guid profile,string name,ulong peer)
        {
            if(!Admits(profile) || peer==0 || Book.Seat(peer)>=0 || !ValidName(name)) return -1;
            int i=Book.Members.FindIndex(m=>m.Profile==profile);
            if(i<0)
            {
                i=Book.Members.Count;
                Book.Members.Add(new Account{Profile=profile,Name=name});
            }
            Book.Members[i].Peer=peer;
            if(Book.Captain<0 && (Book.Stage!=TripStage.Settlement || Array.IndexOf(Book.Last.Crew,i)>=0)) Book.Captain=i;
            Book.Revision++;
            return i;
        }
        public static bool ValidName(string name)=>!string.IsNullOrWhiteSpace(name) && name.Length<=16 &&
            name.All(c=>c>=' ' && c<='~' && c!='<' && c!='>');
        static void Remove(Company book,ulong peer)
        {
            int i=book.Seat(peer);
            if(i<0) return;
            book.Members[i].Peer=0;
            if(book.Captain==i)
                book.Captain=book.Connected(book.Mate) &&
                    (book.Stage!=TripStage.Settlement || Array.IndexOf(book.Last.Crew,book.Mate)>=0)
                    ? book.Mate:book.Seat(1);
            // A replacement host can reopen an unpaid receipt without being on the manifest.
            // Leave the office vacant so the host can nominate a returning crew member.
            if(book.Stage==TripStage.Settlement && Array.IndexOf(book.Last.Crew,book.Captain)<0)
                book.Captain=-1;
            if(book.Mate==i || book.Mate==book.Captain) book.Mate=-1;
            book.Revision++;
        }
        public void Leave(ulong peer)
        {
            Remove(Book,peer);
            if(Frozen) Remove(pending,peer);
        }
        // Give a saved guest captain time to reconnect. The host may reclaim
        // authority at the pier if that guest is absent.
        public bool Choose(ulong actor,int revision,bool captain,int seat)
        {
            var b=Book;
            if(actor!=1 || Frozen || revision!=b.Revision || !b.Connected(seat) || b.Finished && !b.Continue ||
                b.Stage==TripStage.Sailing || (!b.Planning && !b.Continue && (b.Connected(b.Captain) || !captain))) return false;
            if(!b.Planning && !b.Continue && Array.IndexOf(b.Last.Crew,seat)<0) return false;
            if(captain) {b.Captain=seat;if(b.Mate==seat) b.Mate=-1;}
            else if(seat!=b.Captain) b.Mate=seat;
            else return false;
            b.Revision++;return true;
        }
        bool Captain(ulong actor,int revision)=>!Frozen && revision==Book.Revision &&
            Book.Captain>=0 && Book.Seat(actor)==Book.Captain;
        // offer: which of Offers to sign. Only read when the last contract is cleared.
        // hand: who to hire when one player sails alone, None for the plain deckhand. Not read otherwise.
        public bool Depart(ulong actor,int revision,int offer=0,Hire hand=Hire.None)
        {
            if(hand>Hire.OldHand)return false;
            if(!Captain(actor,revision) || !Book.Crewed || !Book.Planning && !Book.Continue) return false;
            var desk=Book.Offers();
            if(Book.Continue && (offer<0 || offer>=desk.Length || !Book.Equipped(desk[offer])))return false;
            var next=PortCodec.Copy(Book);
            if(next.Continue)
            {
                next.Trade.history.AddRange(next.Days);
                next.Trade.signed.Add(next.Contract);
                next.Days.Clear();
                next.signed=desk[offer];next.Target=next.signed.Target;
            }
            var crew=Enumerable.Range(0,next.Members.Count).Where(next.Connected).ToArray();
            if(Book.Stage==TripStage.Replay)
            {
                // Replace only the unsigned manifest. Prior wages belong to the original identities.
                next.Last.Crew=crew;
            }
            else
            {
                if(next.Stage==TripStage.Pier)next.Target=Harbor.Target(next.Seats,next.list);
                next.Days.Add(new Receipt{Day=next.Days.Count+1,Seed=Contracts.DaySeed(unchecked(seed+7919*((next.Trade?.Archived??0)+next.Days.Count)),next.Contract.Weather),Opening=next.Cash,Crew=crew});
            }
            // The previous day's mate may be offline on a restored Paid save.
            // They must sail on this manifest to inherit the signing authority.
            if(!next.Connected(next.Mate)) next.Mate=-1;
            next.Last.Hand=!Book.Alone?Hire.None:hand==Hire.None?Hire.Deckhand:hand;
            next.Stage=TripStage.Sailing;
            return Commit(next);
        }

        public V TiePoint {get;private set;}
        /// <summary>Tied up and lying still enough to sell. pose: the boat now. rank: the crew's docking skill.</summary>
        public bool Moored(Frame pose,int rank=0)=>Book.Tied && Harbor.Safe(pose,rank);
        public void Observe(Frame pose,int rank=0)
        {
            if(Frozen || Book.Stage!=TripStage.Sailing) return;
            if((Book.Lines==0 && !Harbor.Inside(pose)) || (Book.Tied && !Harbor.Safe(pose,rank)))
                ChangeLines();
        }
        void ChangeLines() {Book.Lines++;Book.Revision++;}
        bool Live(ulong actor,int trip,int lines)=>!Frozen && Book.Stage==TripStage.Sailing &&
            Left>0 && trip==Book.Generation && lines==Book.Lines && Book.Seat(actor)>=0;
        public bool SetLines(ulong actor,int trip,int lines,Frame pose,bool tie,int rank=0)
        {
            if(!Live(actor,trip,lines) || lines==0 || tie==Book.Tied || (tie && !Harbor.Safe(pose,rank))) return false;
            if(tie) TiePoint=Fishery.Flat(pose.Origin);
            ChangeLines();
            return true;
        }
        public bool Bell(ulong actor,int trip,int lines,Frame pose,Fishery state,int rank=0)
        {
            if(!Live(actor,trip,lines) || !Moored(pose,rank)) return false;
            return Settle(state,false,Loss.None);
        }
        // One tick at sea. True when the day has just ended. state: the rod fish aboard. disaster: how the trip was lost, or None.
        // last: called once when time runs out, just before the sale. It books what was finished in this same tick and returns the rod fish again,
        // because booking changes them.
        public bool Tick(Fishery state,Loss disaster=Loss.None,Func<Fishery> last=null)
        {
            if(Frozen || Book.Stage!=TripStage.Sailing) return false;
            Left--;
            if(hold!=null && hold.NextDrop==Harbor.DayTicks-Left)
            {
                Book.Freight=Inventory();Book.Revision++;
            }
            // Loss on the deadline takes precedence over a half-price tow.
            if(disaster!=Loss.None) return Settle(state,false,disaster);
            if(Left!=0)return false;
            if(last!=null)state=last();
            return Settle(state,true,Loss.None);
        }
        bool Settle(Fishery state,bool late,Loss disaster)
        {
            var next=PortCodec.Copy(Book);
            var d=next.Last;
            d.Late=late;d.Disaster=disaster;
            d.Ticks=Harbor.DayTicks-Left;
            var h=state.Hold;
            d.Boxes=new int[h.Slots];
            for(int i=0;i<h.Slots;i++) d.Boxes[i]=h.BatchCents(i);
            d.LooseCount=h.Netted?0:h.Count; // Net fish are in the books or nowhere.
            d.LooseCents=h.CurrentCents;
            d.Escaped=h.Escaped;d.Packed=h.Packed&CatchHold.BoxBits|h.Lost/50<<18;d.Uncollected=state.Pending;
            RecordCargo(d);
            if(next.Contract.Strict)d.Sort(next.Contract.Fish,h);
            SettleTraining(next);
            next.Stage=TripStage.Settlement;
            return Commit(next);
        }
        public const int MaxWage=10000; // Most one person can be paid for a day once a company has commercial books, in dollars.
        public bool Pay(ulong actor,int revision,int[] wages)
        {
            if(!Captain(actor,revision) || Book.Stage!=TripStage.Settlement || Array.IndexOf(Book.Last.Crew,Book.Captain)<0 ||
                wages==null || wages.Length!=Book.Last.Crew.Length) return false;
            int balance=Book.Cash;
            foreach(int money in wages)
            {
                if(money<0 || money>balance || Book.Trade!=null && money>MaxWage) return false;
                balance-=money;
            }
            var next=PortCodec.Copy(Book);
            var d=next.Last;
            d.Signer=next.Captain;
            d.Wages=(int[])wages.Clone();
            for(int i=0;i<wages.Length;i++) next.Members[d.Crew[i]].Wallet+=wages[i];
            next.Stage=d.Day<next.Contract.Days ? TripStage.Paid:next.Owed==0 ? TripStage.Cleared:TripStage.Failed;
            if(next.Stage==TripStage.Failed)
                foreach(var member in next.Members) member.Training.ResetRun();
            if(Career)PortCodec.OpenBooks(next);
            return Commit(next);
        }
        // next: the book to save and use from now on. purse: only wallets changed. Then Revision stays, as with a bet at sea, so nobody's
        // desk waits for the new report and no order of the captain is refused as out of date.
        bool Commit(Company next,bool purse=false)
        {
            if(!purse)next.Revision++;
            next.Generation++;
            if(next.Trade!=null)next.Trade.CommitId=Guid.NewGuid();
            pending=next;
            return Retry();
        }
        // Failed writes freeze play. Retrying persists exactly the original intent.
        public bool Retry()
        {
            if(!Frozen) return false;
            try {save(pending);}
            catch(Exception e) when(e is IOException || e is UnauthorizedAccessException || e is InvalidDataException)
            {
                Error=e.Message;return false;
            }
            if(pending.Stage==TripStage.Sailing) Array.Clear(duties,0,duties.Length);
            hold=pending.Trade!=null && pending.Stage==TripStage.Sailing ?
                new CommercialHold(pending.Generation,pending.Trade.Capacity,pending.Contract.List):null;
            if(pending.Stage==TripStage.Sailing)Prices.Use(pending.Contract.List); // Before the first fish is landed.
            Book=pending;pending=null;Error="";
            Left=Book.Stage==TripStage.Sailing ? Harbor.DayTicks:0;
            var deed=owed;owed=null;deed?.Invoke(); // Before anyone can order again. See Once.
            return true;
        }
    }
}
