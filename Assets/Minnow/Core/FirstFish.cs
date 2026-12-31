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
        public int Revision, Fish;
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
        public bool Pollock { get=>(signals&128)!=0; set=>signals=(byte)(value ? signals|128:signals&~128); } // The fish on this hook. Otherwise a mackerel.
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
        // Packed: three bits for the fish in each latched box, 18 in all, then one bit for each fish in the tub that is a pollock, and from bit 22 five bits for the kind of net fish in the tub, 0 for rod fish.
        public int Revision,Clock,Packed,StoredCents,FrozenCents,FirstLanding;
        int a,b,c,d; // One fish in the tub each: the tick it left the water, and its size number from bit StampBits up. See Age and Mark.
        public int Escaped;
        // Six exact amounts in half-dollar units (the smallest grade step).
        ulong batches;
        public int BatchCents(int i)=>i>=0 && i<Slots ? (int)((batches>>(8*i))&255)*50:0;
        public byte Count,Slots;
        public Pack Stage;
        public const int BoxBits=(1<<18)-1; // The part of Packed that counts boxed fish.
        public int InSlot(int i)=>(Packed>>(3*i))&7;
        public bool Pollock(int i)=>(Packed>>(18+i)&1)!=0; // Rod fish i in the tub, 0 to 3, is a pollock.
        public MarketFish Net=>(MarketFish)(Packed>>22&31); // The kind of net fish in the tub, which is one kind in every net box, or 0 for rod fish.
        public bool Netted=>Net!=0;
        public int Pad=>Netted?6-ReservedSlots:Slots;       // Where this box goes. Rod boxes fill the pads from the first one, and net boxes from the last.
        public (int,MarketFish) Box=>(Slots+ReservedSlots,Net); // Tells one box from the next: pads taken, and the kind of net fish.
        public FishAction Next=>Stage==Pack.Filling?FishAction.Ice:Stage==Pack.Iced?FishAction.Seal:FishAction.Carry; // What the box in the chest needs next.
        public int Total
        {
            get {int n=Count;for(int i=0;i<Slots;i++) n+=InSlot(i);return n;}
        }
        public byte ReservedSlots;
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
        int Price(int i)=>i>=Count || Netted ? 0:25*FishMark.Percent(FishMark.GradeOf(Age(i)));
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
        public void Land() => RecordLanding(Clock,false,FishMark.Usual);
        // Capture an already exposed net fish. Rod landings still stamp the current clock. size: its size number, see FishMark.
        public void Land(int exposure,bool pollock=false,int size=FishMark.Usual)
        {
            if(!Room || exposure<0 || exposure>Clock) throw new ArgumentOutOfRangeException(nameof(exposure));
            RecordLanding(exposure,pollock,size);
        }
        // Puts one net fish in the tub. The net keeps the fish itself for the company's books. kind: its species. air: tick it left the water. size: its size number.
        public void Fill(MarketFish kind,int air,int size)
        {
            if(Count==0){ReservedSlots++;Packed|=(int)kind<<22;} // Its pad stays reserved when the box stands on it.
            Put(air|size<<StampBits);
        }
        void RecordLanding(int exposure,bool pollock,int size)
        {
            if(pollock) Packed|=1<<(18+Count);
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
            batches|=(ulong)(FrozenCents/50)<<(8*Slots);
            StoredCents+=FrozenCents;
            int box=Count<<(3*Slots); // Its count, in place in Packed.
            Slots++;Clear();Packed|=box;
        }
        /// <summary>An empty tub stands in the chest.</summary>
        public void Clear(){Packed&=BoxBits;Count=0;FrozenCents=0;Stage=Pack.Filling;Carrier=0;Revision++;}
    }

    // Unmanaged layout is shared with the unreliable world snapshot. No per-fish GameObjects on the wire.
    public partial struct Fishery
    {
        public Rod A,B,C,D,E,F;
        public CatchHold Hold;
        public Shoal Port,Starboard,Outer;
        public int TripSeed;
        public ulong Impacts;
        // Size and freshness of the fish on rod or in hands r. Everybody works out the same size from the trip and the fish's number.
        public FishMark Mark(Rod r)=>new FishMark(r.Fish==0 ? FishMark.Usual:FishMark.Roll(TripSeed,r.Fish),r.Fresh);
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
