using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow.Heron
{
    // Mending the Blue Heron's nets. While the net is on the drum a piece of it lies over the tub beside the drum, with three tears in it. Each is laced up
    // with the same hands that sort shrimp, see SortTable: hold LMB where the needle lies and draw it from knot to knot, across the tear and back.
    // Skip a knot and the twine tangles. Every closed tear brings more fish with the next haul, and that haul tears the net again.
    // A net that nobody mends catches what it always did. The dredge has nothing to mend.
    // Every number marked "trial" is an assumption.
    public sealed class NetBench : SortTable
    {
        public const int Tears=3,Knots=8;              // Tears in a net, and knots along each. Trial.
        public const float Top=.88f;                   // Height of the netting above the deck, metres. The tub's rim is at .87, measured on Art/Astra/LandingWell.
        public const float Hands=Top-Over;             // The height that the hands work with, see SortTable. They then lie on the netting itself: a knot is small, and the crosshair has to be right on it.
        public const float Port=-1.8f,Starboard=-1.09f,Aft=3.17f,Fore=3.93f; // The tub's four edges, model metres.
        public const float Across=.045f;               // From the middle of a tear to the knots on each side of it, metres. Trial.
        const float apart=.195f,along=.07f;            // Between two tears, and between two knots on the way forward, metres. Trial.
        const float pick=.07f;                         // The needle is taken from this close, metres. Trial.
        const float catches=.035f,slip=.03f;           // The needle goes through the next knot from this close, and tangles in a later one, metres. Trial.
        const int loses=2,tangle=30;                   // Knots that a tangle pulls out, and ticks until that hand can go on. Trial.
        const int snatch=50,patience=250;              // Ticks after the last stitch that the net still takes them along, and that the hired deckhand waits. Trial.
        const float near=1.2f;                         // So close to the middle of the tub they can mend, metres.
        public static readonly F Middle=new F((Port+Starboard)/2,(Aft+Fore)/2);

        readonly byte[,] laced=new byte[3,Tears];      // Knots done, by net and tear: 0 ring net, 1 trawl, 2 shrimp net. Each net keeps its own. Guests know only the one on the drum.
        int net;                                       // The net on the drum, a row of laced. -1 for the dredge.
        readonly int[] hold={-1,-1,-1};                // Crew slot that has the needle of each tear, or -1.
        readonly int[] grip=new int[6];                // Counts down from patience since each crew slot last had a needle. Host only.
        public bool Spread {get;private set;}          // The net lies over the tub: it is on the drum, and it is no dredge.
        public int Worn {get;private set;}             // Counts the nets that came back torn, 0 to 255 and then from 0 again. The tears then start on the other side.
        public int Taken {get;private set;}            // Who went over the side with the net the last time, a bit for each crew slot.
        public int Drags {get;private set;}            // Counts those times, 0 to 255 and then from 0 again.

        public NetBench():base(0,Port,Starboard,Aft,Fore,-3.6f){}
        protected override float Height=>Hands;
        public int Laced(int tear)=>net<0?0:laced[net,tear]; // Knots of that tear that are done.
        public int Holder(int tear)=>hold[tear];
        // Tears that are closed in the net on the drum, or in the water.
        public int Closed{get{int n=0;for(int t=0;t<Tears;t++)if(Laced(t)==Knots)n++;return n;}}
        public bool Busy=>Spread && Closed<Tears;      // There is something to mend.
        // Where knot k of a tear is. They lie on both sides of it in turn.
        public F Knot(int tear,int k)=>new F(Middle.X+(tear-1)*apart+((k+tear+Worn)%2*2-1)*Across,Middle.Y+(k-(Knots-1)*.5f)*along);
        // Where the needle of a tear lies: at the last knot that is done, or the first one.
        public F Rest(int tear)=>Knot(tear,Math.Max(0,Laced(tear)-1));
        // Whether feet (model metres) are at the tub, and not at the sorting table, which needs the same hands.
        public static bool Beside(V feet)=>feet.Y>-1 && HeronDeck.Range(feet,Middle.X,Middle.Y)<=near*near && HeronDeck.Range(feet,-1.77f,5.17f)>1.15f*1.15f;
        // Whether crew slot seat can mend now. Where E already does something, such as at the winch, they can't.
        public static bool At(HeronWatch w,int seat)
        {
            var h=w.Crew[seat];
            return Beside(h.Pos) && h.Active && !h.Box && !h.Engaged && h.Stun<=0 && h.Climb<=0 && !w.Trawl.Holds(seat) && !(w.Poles?.Held(seat)>=0) && w.Context(seat)==Job.None;
        }
        // The spot on the net under their crosshair, with the correction that came with their input. Null when they look past it.
        public static F? Hand(Hand h)=>Aim(h.Pos,h.Yaw+h.Input.HandYaw,h.Pitch+h.Input.HandPitch,Hands);
        // Whether the net takes crew slot seat along when it goes out now: they had a needle in hand a moment ago and still stand at the tub.
        internal bool Caught(HeronWatch w,int seat)=>grip[seat]>patience-snatch && w.Crew[seat].Active && !w.Crew[seat].Engaged && Beside(w.Crew[seat].Pos);
        public bool Wanted {get;private set;}          // Somebody mends, or did a moment ago. The prompt at the winch says so, and the hired deckhand leaves the net on the drum.
        // The net goes out. Returns who goes with it, a bit for each crew slot. by: crew slot of whoever lets it out, who stays.
        internal int Snatch(HeronWatch w,int by)
        {
            Fit(w.Trawl);                              // It can have been fitted in this very tick.
            int over=0;
            for(int i=0;i<6;i++)if(i!=by && Caught(w,i))over|=1<<i;
            if(over!=0){Taken=over;Drags=(Drags+1)&255;}
            Array.Clear(grip,0,6);
            return over;
        }
        // The net is back on the drum, or a new one is, with new tears.
        internal void Tear()
        {
            if(net<0)return;
            for(int t=0;t<Tears;t++)laced[net,t]=0;
            Worn=(Worn+1)&255;
        }
        // Looks which net is on the drum. When R has put another one there, every needle is down and nobody's hands are in it.
        void Fit(HeronTrawl t)
        {
            int now=t.Dredging?-1:!t.On?0:t.Shrimping?2:1;
            if(now==net)return;
            net=now;Array.Fill(hold,-1);Array.Clear(grip,0,6);
        }
        // One tick after the crew has moved.
        internal void Step(HeronWatch w)
        {
            Fit(w.Trawl);
            Spread=net>=0 && w.NetPhase==0;
            Begin();
            for(int i=0;i<6;i++)
            {
                if(grip[i]>0)grip[i]--;
                var h=w.Crew[i];
                Work(i,Busy && At(w,i),h.Pos,h.Yaw,h.Pitch,h.Input);
            }
            Wanted=Spread && Array.Exists(grip,g=>g>0); // Also after the stitch that closes the last tear.
        }
        protected override bool Act(int seat,bool down,bool fresh)
        {
            int t=Array.IndexOf(hold,seat);            // The tear they work on.
            if(!down){if(t>=0)hold[t]=-1;return false;}
            var at=HandAt(seat).Value;
            if(t<0)
            {
                if(!fresh)return false;
                for(int n=0;n<Tears;n++)if(hold[n]<0 && Laced(n)<Knots && (at-Rest(n)).Length()<=pick)t=n; // They lie too far apart to reach two.
                if(t<0)return false;
                hold[t]=seat;
                if(laced[net,t]==0)laced[net,t]=1;     // Tied on.
            }
            grip[seat]=patience;
            int done=laced[net,t];
            if((at-Knot(t,done)).Length()<=catches){laced[net,t]++;if(done+1==Knots)hold[t]=-1;return false;}
            for(int k=done+1;k<Knots;k++)
                if((at-Knot(t,k)).Length()<=slip)
                {
                    laced[net,t]=(byte)Math.Max(1,done-loses);hold[t]=-1;Sting(seat,tangle);
                    break;
                }
            return false;
        }
        internal override void Leave(int seat)
        {
            base.Leave(seat);grip[seat]=0;
            for(int t=0;t<Tears;t++)if(hold[t]==seat)hold[t]=-1;
        }

        // ---- Packet: 7 bytes. ----
        internal void Write(BinaryWriter w)
        {
            int flags=(Spread?64:0)|(Wanted?128:0);     // And one bit for each crew slot whose twine is tangled.
            for(int i=0;i<6;i++)if(Hurt(i))flags|=1<<i;
            w.Write((byte)flags);w.Write((byte)Worn);w.Write((byte)Taken);w.Write((byte)Drags);
            for(int t=0;t<Tears;t++)w.Write((byte)(Laced(t)|(hold[t]+1)<<4));
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            int flags=r.ReadByte();
            Spread=(flags&64)!=0;Wanted=(flags&128)!=0;Worn=r.ReadByte();Taken=r.ReadByte();Drags=r.ReadByte();
            for(int i=0;i<6;i++)if((flags>>i&1)!=0)Sting(i,1);
            for(int t=0;t<Tears;t++)
            {
                int b=r.ReadByte();
                if((b&15)>Knots || b>>4>6)throw new InvalidDataException();
                laced[0,t]=(byte)(b&15);hold[t]=(b>>4)-1;
            }
        }
    }
}
