using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum FishAction : byte { Take, Bait, Cast, Strike, Lift, Rack, Accept, Ice, Seal, Carry, Stow, Return, Cut }
    public enum RodPhase : byte { Ready, Waiting, Dip, Fighting, Alongside, Missed, Broken, EmptyWater }
    public enum Pack : byte { Filling, Iced, Closed }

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
        public byte SwimYaw,Winding;
        public float Slack=>SlackMm*.001f;
        public float Depth=>DepthMm*.001f;
        public float Pull=>CrossPull/127f;
        public float Heading=>SwimYaw*(360f/256);
        public byte Tug, Bait;
        public RodPhase Phase;
        public bool Surge=>Phase==RodPhase.Fighting && Timer%200>=135;
        public bool Fishing=>Phase==RodPhase.Waiting || Phase==RodPhase.Dip || Fish!=0;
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
        public int Revision,Clock,Packed,StoredCents,FrozenCents,FirstLanding;
        int a,b,c,d;
        public byte Count,Slots;
        public Pack Stage;
        public int InSlot(int i)=>(Packed>>(3*i))&7;
        public int Total
        {
            get {int n=Count;for(int i=0;i<Slots;i++) n+=InSlot(i);return n;}
        }
        public bool Room=>Slots<6 && Count<4 && Stage==Pack.Filling;
        int Price(int stamp)=>Clock-stamp>=24000 ? 1250 : Clock-stamp>=12000 ? 2000 : 2500;
        public int CurrentCents=>Stage!=Pack.Filling ? FrozenCents :
            (Count>0?Price(a):0)+(Count>1?Price(b):0)+(Count>2?Price(c):0)+(Count>3?Price(d):0);
        internal void Land()
        {
            if(FirstLanding==0) FirstLanding=Math.Max(1,Clock);
            switch(Count) {case 0:a=Clock;break;case 1:b=Clock;break;case 2:c=Clock;break;case 3:d=Clock;break;}
            Count++; Revision++;
        }
        internal void Latch()
        {
            StoredCents+=FrozenCents;
            Packed|=Count<<(3*Slots);
            Slots++;Count=0;FrozenCents=0;Stage=Pack.Filling;Carrier=0;Revision++;
        }
    }

    // Unmanaged layout is shared with the unreliable world snapshot. No per-fish GameObjects on the wire.
    public struct Fishery
    {
        public Rod A,B,C,D,E,F;
        public CatchHold Hold;
        public Rod At(int n)=>n switch {0=>A,1=>B,2=>C,3=>D,4=>E,5=>F,_=>default};
        public int Owned(ulong id)
        {
            if(id!=0) for(int n=0;n<6;n++) if(At(n).Owner==id) return n;
            return -1;
        }
        public bool Busy(ulong id)=>id!=0 && (Hold.Carrier==id || Owned(id)>=0);
        public static bool Reach(V feet,int n)=>n>=0 && n<6 && V.DistanceSquared(feet,Deck.Casting(n))<=.95f*.95f;
        public static int Nearest(V feet)
        {
            int best=-1;
            for(int n=0;n<6;n++)
                if(Reach(feet,n) && (best<0 || V.DistanceSquared(feet,Deck.Casting(n))<V.DistanceSquared(feet,Deck.Casting(best)))) best=n;
            return best;
        }
        public static bool AtIce(V p)=>V.DistanceSquared(p,new V(-1.23f,0,-.35f))<.9f*.9f && p.Z<.43f;
        public static bool AtPad(V p,int pad)=>pad<6 && V.DistanceSquared(p,Deck.Pad(pad))<.74f*.74f;
        public static V Flat(V v)=>new V(v.X,0,v.Z);
        public static V School(int index,int clock)
        {
            float t=clock*Motor.Dt;
            return new V((index==0 ? -13:13)+1.6f*MathF.Sin(.23f*t),0,
                (index==2 ? 42:-3)+1.7f*MathF.Cos(.18f*t+index));
        }
        public bool OnSchool(V point)
        {
            for(int k=0;k<(Hold.FirstLanding==0 ? 2:3);k++)
                if(V.DistanceSquared(Flat(point),School(k,Hold.Clock))<(k==2 ? 121:49)) return true;
            return false;
        }
        public static bool Outward(Sailor s,int n)=>Motor.Wish(new Command{Yaw=s.Yaw,Z=1}).X*(n<3 ? -1:1)>.52f;
        public static V CastPoint(Sailor s,int n,Frame f)
        {
            V aim=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            return Flat(f.World(Deck.Socket(n)+aim*Math.Clamp(11-s.Pitch*.11f,5,19)));
        }
    }
}
