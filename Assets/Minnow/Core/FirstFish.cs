using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum FishAction : byte { Take, Bait, Cast, Strike, Lift, Rack, Accept, Ice, Seal, Carry, Stow, Return, Cut, GrabFish, DropFish, Deposit }
    public enum RodPhase : byte { Ready, Waiting, Dip, Fighting, Alongside, Missed, Broken, EmptyWater, Swing, Loose, Held, Escaped, Thrown }
    public enum Pack : byte { Filling, Iced, Closed, Latched } // Latched: a net box stands on its pad and waits a tick for the company's books, see NetHaul.Stow.

    // One identity per hook. Changing hands never constructs another fish or restarts its fight.
    public struct Rod
    {
        public ulong Owner, Challenger;
        public V Point;
        public float Payout, Tension;
        public int Revision;
        int hook; // The fish's number in the low 21 bits, then three bits for its sort. Its size number plus one above them, or 0 for the usual size.
        public int Fish { get=>hook&0x1fffff; set=>hook=hook&~0x1fffff|value; }
        /// <summary>What the fish is, see RodFish.Kind. The host sets it at the strike.</summary>
        public int Sort { get=>hook>>21&7; set=>hook=hook&~0xe00000|value<<21; }
        /// <summary>Size number of a fish from charted water, see FishMark. Below 0 without one.</summary>
        public int Size { get=>(hook>>24)-1; set=>hook=hook&0xffffff|(value+1)<<24; }
        // Millimetres keep six live fish inside the existing snapshot budget.
        public ushort Timer,SlackMm;
        public short DepthMm; // Negative when the mouth breaks the surface.
        public sbyte CrossPull;
        public byte SwimYaw; // Heading in the water. Once the fish is out of it, how spoiled it is instead, see Fresh.
        // One byte shared by the presentation flags and the committed bite plan.
        byte signals;
        public byte Winding { get=>(byte)(signals&1); set=>signals=(byte)((signals&~1)|(value&1)); }
        public Approach Style { get=>(Approach)((signals>>1)&3); set=>signals=(byte)((signals&~6)|((int)value<<1)); }
        public int Source { get=>((signals>>3)&3)-1; set=>signals=(byte)((signals&~24)|((value+1)<<3)); }
        public bool Forgiving { get=>(signals&32)!=0; set=>signals=(byte)(value ? signals|32:signals&~32); }
        public bool Wary { get=>(signals&64)!=0; set=>signals=(byte)(value ? signals|64:signals&~64); }
        public bool Pollock { get=>(signals&128)!=0; set=>signals=(byte)(value ? signals|128:signals&~128); } // It bit in a school of pollock. Otherwise of mackerel. What it is itself: Fishery.Kind.
        public int WaitTicks(int rail)
        {
            int baseWait=Bait==0 ? 150:95;
            int extra=Forgiving ? -(Bait==0 ? 11:5)*(int)Style:(Bait==0 ? 24:19)*(int)Style;
            return baseWait+rail*4+extra+(Wary ? 38:0);
        }
        public int BiteTicks=>Forgiving ? (Bait==0 ? 200:150):
            (Bait==0 ? 165:120)+(Style==Approach.Circle ? 18:Style==Approach.DoubleTap ? 9:0);
        public float LeaderLength=>Bait==0 ? .39f:.25f;
        public float Slack=>SlackMm*.001f;
        public float Depth=>DepthMm*.001f;
        public float Pull=>CrossPull/127f;
        public float Heading=>SwimYaw*(360f/256);
        public int Fresh=>Handling?Math.Max(100-SwimYaw,0):100; // Its freshness in percent, see FishMark.
        public byte Tug, Bait;
        public RodPhase Phase;
        public bool Surge=>Phase==RodPhase.Fighting && new FishMove(this).Running;
        public bool Warning=>Phase==RodPhase.Fighting && new FishMove(this).Warning;
        public bool Handling=>Phase==RodPhase.Swing || Phase==RodPhase.Loose || Phase==RodPhase.Held || Phase==RodPhase.Thrown;
        public bool Fishing=>Phase==RodPhase.Waiting || Phase==RodPhase.Dip || (Fish!=0 && !Handling);
        public void Clear(RodPhase message=RodPhase.Ready)
        {
            this=new Rod{Owner=Owner,Bait=Bait,Revision=Revision+1,Phase=message};
        }
        public void Give(ulong next)
        {
            Owner=next;
            Challenger=0; Tug=0; Revision++;
        }
    }

    // Six four-fish boxes. Store the count per latched pad in three bits.
    // Only the active tub needs four individual freshness timestamps.
    public struct CatchHold
    {
        public ulong Carrier;
        // Packed: three bits for the fish in each latched box, 18 in all. Above them, with rod fish in the tub, three for the kind of each, see Sort. With net fish in it, their one kind instead, and bit 30 (NetBit) is set.
        public int Revision,Clock,Packed,FrozenCents,FirstLanding;
        int a,b,c,d; // One fish in the tub each: the tick it left the water, and its size number from bit StampBits up. See Age and Mark.
        public int Escaped;
        public int Spoiled;            // Cents that the fish in the latched boxes lost before they were iced.
        public byte Count,Slots;
        public Pack Stage;
        public byte ReservedSlots;
        // What each latched box brings: six exact amounts in half-dollar units (the smallest grade step), ten bits each. Four of the largest trophies make 600.
        // batches: all of its fish. mackerel, pollock: only those. Contracts ask for no other rod fish. They stand last, so that the struct has no gaps and the snapshot stays as long as it was.
        ulong batches,mackerel,pollock;
        static int Cents(ulong amounts,int i)=>(int)(amounts>>10*i&1023)*50;                      // Amount i of one of them, in cents.
        static ulong With(ulong amounts,int i,int cents)=>amounts&~(1023UL<<10*i)|(ulong)(cents/50)<<10*i; // The same with a new amount i.
        public int BatchCents(int i)=>i>=0 && i<Slots ? Cents(batches,i):0;
        /// <summary>Cents that all latched boxes bring.</summary>
        public int StoredCents {get{int cents=0;for(int i=0;i<Slots;i++)cents+=Cents(batches,i);return cents;}}
        public const int BoxBits=(1<<18)-1; // The part of Packed that counts boxed fish.
        public int InSlot(int i)=>(Packed>>(3*i))&7;
        public int Sort(int i)=>Netted?0:Packed>>(18+3*i)&7; // What fish i in the tub is, 0 to 3. See RodFish.Kind.
        const int NetBit=1<<30;                                                             // Set in Packed while net fish are in the tub.
        public bool Netted=>(Packed&NetBit)!=0;
        public MarketFish Net=>Netted?(MarketFish)(Packed>>18&255):0;                       // The kind of net fish in the tub, which is one kind in every net box, or 0 for rod fish.
        public int Pad=>Netted?6-ReservedSlots:Slots;       // Where this box goes. Rod boxes fill the pads from the first one, and net boxes from the last.
        public (int,MarketFish) Box=>(Slots+ReservedSlots,Net); // Tells one box from the next: pads taken, and the kind of net fish.
        public FishAction Next=>Stage==Pack.Filling?FishAction.Ice:Stage==Pack.Iced?FishAction.Seal:FishAction.Carry; // What the box in the chest needs next.
        public int Total
        {
            get {int n=Count;for(int i=0;i<Slots;i++) n+=InSlot(i);return n;}
        }
        public bool Full=>Slots+ReservedSlots>=6;
        public bool Room=>!Full && Count<4 && Stage==Pack.Filling && !Netted; // For one more rod fish.
        const int GradeTicks=FishMark.GradeTicks;
        const int StampBits=25;        // A stamp below this many bits leaves six for the size. That is a week of ticks.
        // Ices the tub. From then on the stamps hold the freshness instead of the tick, because it can't change any more.
        public void Freeze()
        {
            FrozenCents=CurrentCents;
            a=Settled(0);b=Settled(1);c=Settled(2);d=Settled(3);Stage=Pack.Iced;
        }
        int Settled(int i)=>i>=Count ? 0:Of(i)>>StampBits<<StampBits|FishMark.FreshOf(Age(i));
        int Of(int i)=>i==0 ? a:i==1 ? b:i==2 ? c:d;
        int Age(int i)=>Clock-(Of(i)&((1<<StampBits)-1));
        public FishMark Mark(int i)=>new FishMark(Of(i)>>StampBits,Stage==Pack.Filling ? FishMark.FreshOf(Age(i)):Of(i)&127); // Size and freshness of fish i in the tub, 0 to 3.
        int Whole(int i)=>i>=Count || Netted ? 0:FishMark.Worth(Prices.Rod(Prices.At),Of(i)>>StampBits,Prices.Power(MarketFish.Mackerel,Prices.At)); // Cents for fish i in the tub while it is fresh. Net fish bring nothing here, because the company's books price them.
        int Price(int i)=>i>=Count || Netted ? 0:FishMark.Pay(Prices.Rod(Prices.At),Of(i)>>StampBits,FishMark.GradeOf(Age(i)),Prices.Power(MarketFish.Mackerel,Prices.At));
        /// <summary>Cents that all rod fish aboard have lost by lying warm.</summary>
        public int Lost=>Spoiled+Whole(0)+Whole(1)+Whole(2)+Whole(3)-CurrentCents;
        public int NextGradeTicks
        {
            get
            {
                if(Stage!=Pack.Filling || Count==0) return -1;
                int earliest=int.MaxValue;
                for(int i=0;i<Count;i++)
                {
                    int age=Age(i);
                    if(age<2*GradeTicks) earliest=Math.Min(earliest,(age<GradeTicks ? GradeTicks:2*GradeTicks)-age);
                }
                return earliest==int.MaxValue ? -1:earliest;
            }
        }
        public int CurrentCents=>Stage!=Pack.Filling ? FrozenCents :
            Price(0)+Price(1)+Price(2)+Price(3);
        /// <summary>Cents that the rod fish of this kind in latched box i bring, or with i=Slots those in the tub. Always 0 for what is neither mackerel nor pollock.</summary>
        public int Worth(MarketFish kind,int i)
        {
            if(kind!=MarketFish.Mackerel && kind!=MarketFish.Pollock)return 0;
            bool second=kind==MarketFish.Pollock; // Its sort is 1, and that of mackerel 0. See RodFish.Sort.
            return i<Slots ? Cents(second?pollock:mackerel,i):InTub(second?1:0);
        }
        // Cents that the rod fish of one sort in the tub bring. Mark knows the grade before and after they are iced.
        int InTub(int sort)
        {
            int cents=0;
            for(int i=0;i<Count && !Netted;i++)if(Sort(i)==sort)cents+=FishMark.Pay(Prices.Rod(Prices.At),Mark(i).Size,Mark(i).Grade,Prices.Power(MarketFish.Mackerel,Prices.At));
            return cents;
        }
        public void Land() => RecordLanding(Clock,0,FishMark.Usual);
        // Capture an already exposed net fish. Rod landings still stamp the current clock. sort: what it is, see RodFish. size: its size number, see FishMark.
        public void Land(int exposure,int sort=0,int size=FishMark.Usual)
        {
            if(!Room || exposure<0 || exposure>Clock) throw new ArgumentOutOfRangeException(nameof(exposure));
            RecordLanding(exposure,sort,size);
        }
        // Puts one net fish in the tub. The net keeps the fish itself for the company's books. kind: its species. air: tick it left the water. size: its size number.
        public void Fill(MarketFish kind,int air,int size)
        {
            if(Count==0){ReservedSlots++;Packed|=NetBit|(int)kind<<18;} // Its pad stays reserved when the box stands on it.
            Put(air|size<<StampBits);
        }
        void RecordLanding(int exposure,int sort,int size)
        {
            Packed|=sort<<(18+3*Count);
            if(FirstLanding==0) FirstLanding=Math.Max(1,Clock);
            Put(exposure|size<<StampBits);
        }
        void Put(int exposure)       // exposure: tick and size as in a, b, c and d.
        {
            switch(Count) {case 0:a=exposure;break;case 1:b=exposure;break;case 2:c=exposure;break;case 3:d=exposure;break;}
            Count++; Revision++;
        }
        public void Latch()
        {
            Spoiled=Lost;
            batches=With(batches,Slots,FrozenCents);mackerel=With(mackerel,Slots,InTub(0));pollock=With(pollock,Slots,InTub(1));
            int box=Count<<(3*Slots); // Its count, in place in Packed.
            Slots++;Clear();Packed|=box;
        }
        /// <summary>An empty tub stands in the chest.</summary>
        public void Clear(){Packed&=BoxBits;Count=0;FrozenCents=0;Stage=Pack.Filling;Carrier=0;Revision++;}
        /// <summary>Fish in the latched boxes that pelicans could carry off. They leave one in each, see CommercialHold.Loot.</summary>
        public int Loot {get{int n=0;for(int i=0;i<Slots;i++)n+=InSlot(i)-1;return n;}}
        /// <summary>Takes an average fish out of the last latched box that has two. False when there is none.</summary>
        public bool Steal()
        {
            int box=Slots-1;                     // The box it comes from.
            while(box>=0 && InSlot(box)<2)box--;
            if(box<0)return false;
            int cents=BatchCents(box),left=InSlot(box)-1; // What the box is worth, and how many fish stay in it.
            int price=cents/InSlot(box)/50*50;   // Cents the bird takes: the average fish in the box, in steps of 50. The box doesn't know what each one is worth.
            Spoiled=(int)((long)Spoiled*(StoredCents-price)/StoredCents)/50*50; // The loss of warm fish shrinks with the theft. Set before the box changes.
            // In a box of several kinds each loses its share, because nobody knows which fish went. Rounded down, so that together they never bring more than the box.
            ulong Less(ulong amounts)=>With(amounts,box,(int)((long)Cents(amounts,box)*(cents-price)/cents)); // amounts: batches, mackerel or pollock.
            mackerel=Less(mackerel);pollock=Less(pollock);batches=With(batches,box,cents-price);
            Packed=Packed&~(7<<3*box)|left<<3*box;
            Revision++;return true;
        }
    }

    // Unmanaged layout is shared with the unreliable world snapshot. No per-fish GameObjects on the wire.
    public partial struct Fishery
    {
        public Rod A,B,C,D,E,F;
        public CatchHold Hold;
        public Shoal Port,Starboard,Outer;
        public int TripSeed;
        public ulong Impacts;
        // Size and freshness of the fish on rod or in hands r. The host rolls the size at the bite. In practice without charted water all have the usual one.
        public FishMark Mark(Rod r)=>new FishMark(r.Size<0 ? FishMark.Usual:r.Size,r.Fresh);
        public Rod At(int n)=>n switch {0=>A,1=>B,2=>C,3=>D,4=>E,5=>F,_=>default};
        public int Owned(ulong id)
        {
            if(id!=0) for(int n=0;n<6;n++) if(At(n).Owner==id) return n;
            return -1;
        }
        /// <summary>Net fish of this kind that fit in the tub now. None while it is being packed, or while rod fish are in it or on their way to it.</summary>
        public int NetSpace(MarketFish kind)=>Hold.Carrier!=0 || Hold.Stage!=Pack.Filling ? 0 :
            Hold.Netted ? (Hold.Net==kind ? 4-Hold.Count:0) : Hold.Count+Pending>0 || Hold.Full ? 0:4;
        /// <summary>Net fish of this kind that the tub and all free pads still take, once the boxes before them are packed.</summary>
        public int NetRoom(MarketFish kind)=>(Hold.Net==kind && Hold.Stage==Pack.Filling ? 4-Hold.Count:0)+
            4*Math.Max(0,6-Hold.Slots-Hold.ReservedSlots-(!Hold.Netted && Hold.Count>0 || Pending>0 ? 1:0)); // Rod fish need a pad of their own.
        /// <summary>Net fish in the tub while it stands in the ice chest.</summary>
        public int NetTub=>Hold.Netted && Hold.Carrier==0 && Hold.Stage!=Pack.Latched ? Hold.Count:0;
        public bool Busy(ulong id)=>id!=0 && (Hold.Carrier==id || Owned(id)>=0);
        public static bool Reach(V feet,int n)=>n>=0 && n<6 && V.DistanceSquared(feet,Deck.Casting(n))<=.95f*.95f;
        public static int Nearest(V feet)
        {
            int best=-1;
            for(int n=0;n<6;n++)
                if(Reach(feet,n) && (best<0 || V.DistanceSquared(feet,Deck.Casting(n))<V.DistanceSquared(feet,Deck.Casting(best)))) best=n;
            return best;
        }
        public static bool AtIce(V p,int cargo=0)=>IceAccess.Reach(p,cargo);
        public static bool AtPad(V p,int pad)=>pad<6 && V.DistanceSquared(p,Deck.Pad(pad))<.74f*.74f;
        public static V Flat(V v)=>new V(v.X,0,v.Z);
        public static V School(int index,int clock)
        {
            float t=clock*Motor.Dt;
            return new V((index==0 ? -13:13)+1.6f*MathF.Sin(.23f*t),0,
                (index==2 ? 42:-3)+1.7f*MathF.Cos(.18f*t+index));
        }
        public static bool Outward(Sailor s,int n)=>Motor.Wish(new Command{Yaw=s.Yaw,Z=1}).X*(n<3 ? -1:1)>.52f;
        public static V CastPoint(Sailor s,int n,Frame f)
        {
            V aim=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            return Flat(f.World(Deck.Socket(n)+aim*Math.Clamp(11-s.Pitch*.11f,5,19)));
        }
    }
}
