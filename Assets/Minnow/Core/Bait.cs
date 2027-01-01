using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom.

namespace Minnow
{
    // One frozen fish on the bait bench. It has to be cut at two marks.
    public struct BaitFish
    {
        public byte Cuts;        // Marks that are cut: 1 toward its tail, 2 toward its head, 3 both.
        public byte Hits;        // How often the knife came down on it, 0 to 63 and then from 0 again. Every blow makes it hop, see BaitBench.Place.
        public bool Done=>Cuts==3;
    }

    // The bait bench at the Northbound's port rail. Four frozen fish make one jar of bait. Each is cut at two marks with the same hands that
    // sort crab, see SortTable: look at a mark and press LMB. A blow beside the marks spoils the cuts that fish already has.
    // Every number marked "trial" is an assumption.
    public sealed class BaitBench : SortTable
    {
        public const int Most=4;                       // Fish for one jar. Trial.
        public const int Shelf=4;                      // Jars that stand ready or are carried at most, one for each pot.
        public const float Top=.9f;                    // Height of its surface above the deck, metres. Measured on Art/Astra/BaitTable.
        public const float Port=-4.33f,Starboard=-3.44f,Aft=19.88f,Fore=21.32f; // Its four edges, model metres.
        public const float Mark=.1f;                   // From the middle of a fish to each mark, metres. Trial.
        public const float Near=.05f;                  // A blow this close to a mark cuts it, metres along the fish. Trial.
        const float half=.26f,wide=.11f;               // A blow this far along and across from its middle still hits the fish, metres. Trial.
        const float glove=.07f;                        // A blow this close to a crewmate's hand hurts it, metres. Trial.
        const int swing=15,sting=60,rest=25;           // Ticks between two blows of one person, that a hurt hand rests, and until the next fish lie ready. Trial.
        public static readonly V Spot=new V(-3.05f,0,(Aft+Fore)/2-NorthboundHull.Mid); // Where a person stands at it, deck metres.
        public readonly BaitFish[] Fish=new BaitFish[Most];
        public bool Busy {get;private set;}=true;      // Fish lie on it.
        public int Batch {get;private set;}            // Counts the sets of four, 0 to 255 and then from 0 again. Each lies a little differently.
        readonly int[] tired=new int[6];               // Ticks until each crew slot can strike again. Host only.
        readonly ulong[] ids=new ulong[6];             // Who had each crew slot in the last tick. Host only.
        int wait;                                      // Ticks until the next fish. Host only.

        public BaitBench():base(0,Port,Starboard,Aft,Fore,-5.6f){}
        protected override float Height=>Top;
        // Whether feet (deck metres) are at the bench.
        public static bool At(V feet)=>V.DistanceSquared(feet,Spot)<=1.1f*1.1f;
        // The spot on the bench that somebody looks at. feet: deck metres. yaw, pitch: degrees in deck directions, pitch down.
        public static F? Aim(V feet,float yaw,float pitch)=>Aim(feet+V.UnitZ*NorthboundHull.Mid,yaw,pitch,Top);
        // Where fish k lies now. at: its middle, model metres. yaw: way its head points, radians from forward. Worked out from the count of blows, so guests need no more.
        public void Place(int k,out F at,out float yaw)
        {
            int n=Batch*31+k*7+Fish[k].Hits*13;         // Any number that changes with every blow.
            float Any(float step)=>2*(n*step%1)-1;      // From -1 to 1, spread evenly.
            at=new F(-3.6f-k/2*.26f+.025f*Any(.618034f),(Aft+Fore)/2+(k%2*2-1)*.33f+.04f*Any(.754878f));
            yaw=.18f*Any(.569840f)+((Batch+k)%2==0?0:MathF.PI);
        }
        // One tick after the crew has moved. crew, inputs: by slot. ready: jars on the shelf and in hands. tote, ring: ids of whoever has the tote
        // and the life ring. True when a jar is full.
        internal bool Step(Sailor[] crew,Command[] inputs,int ready,ulong tote,ulong ring)
        {
            Begin();
            if(!Busy && ready<Shelf && --wait<=0){Busy=true;Batch=(Batch+1)&255;Array.Clear(Fish,0,Most);}
            for(int i=0;i<6;i++)
            {
                var s=crew[i];
                if(ids[i]!=s.Id){Leave(i);ids[i]=s.Id;tired[i]=0;}
                if(tired[i]>0)tired[i]--;
                Work(i,Busy && s.Patch==0 && CrewRules.Available(s,tote,ring) && At(s.Pos),s.Pos+V.UnitZ*NorthboundHull.Mid,s.Yaw,s.Pitch,inputs[i]);
            }
            if(!Busy || !Array.TrueForAll(Fish,f=>f.Done))return false;
            Busy=false;wait=rest;return true;
        }
        // The knife of one crew slot comes down where they look.
        protected override bool Act(int seat,bool down,bool fresh)
        {
            if(!fresh || tired[seat]>0)return false;
            var at=HandAt(seat).Value;                  // Where the knife lands.
            tired[seat]=swing;
            for(int i=0;i<6;i++)if(i!=seat && HandAt(i) is F other && (other-at).Length()<glove)Sting(i,sting);
            for(int k=0;k<Most;k++)
            {
                if(Fish[k].Done)continue;
                Place(k,out var middle,out float yaw);
                F way=Way(yaw),off=at-middle;            // Toward its head, and from its middle to the blow.
                float along=F.Dot(off,way),across=off.X*way.Y-off.Y*way.X;
                if(MathF.Abs(along)>half || MathF.Abs(across)>wide)continue;
                ref var f=ref Fish[k];
                f.Cuts=(byte)(MathF.Abs(MathF.Abs(along)-Mark)<=Near?f.Cuts|(along<0?1:2):0);
                f.Hits=(byte)((f.Hits+1)&63);
                break;
            }
            return false;
        }

        // ---- Packet: 6 bytes. ----
        internal const int Bytes=2+Most;
        internal void Write(BinaryWriter w)
        {
            int hurt=Busy?64:0;                         // One bit for each crew slot with a hurt hand, and one for fish on the bench.
            for(int i=0;i<6;i++)if(Hurt(i))hurt|=1<<i;
            w.Write((byte)hurt);w.Write((byte)Batch);
            foreach(var f in Fish)w.Write((byte)(f.Cuts|f.Hits<<2));
        }
        internal void Read(BinaryReader r)
        {
            int hurt=r.ReadByte();
            Busy=(hurt&64)!=0;Batch=r.ReadByte();
            for(int i=0;i<6;i++)if((hurt>>i&1)!=0)Sting(i,1);
            for(int k=0;k<Most;k++){int b=r.ReadByte();Fish[k]=new BaitFish{Cuts=(byte)(b&3),Hits=(byte)(b>>2)};}
        }
    }

    // Somebody lies in the pot on the launcher to hang the bait. Their head points to starboard and their boots stick out of the pot's inboard side.
    // While Mode is InPot they move only with the pot, and look about inside it. Places in the pot: metres from its middle, X outboard, Y up, Z forward.
    public static class InPot
    {
        public const float Time=2.5f;                   // Seconds of work on the hook until the bait hangs. Trial.
        public const float Aim=5.5f,Slack=5;            // Degrees from the hook that count, and what the host allows on top because the click arrives late. Trial.
        public const int Rest=25;                       // Ticks before they can climb out again, so a second press of E does nothing.
        static readonly V body=new V(-.85f,-.3f,0);     // Their belt, on the bars of the floor.
        public static readonly V Eye=new V(-.3f,-.08f,0);
        // Where the bait hook swings. clock: trip clock in ticks. Two swings that never line up, so it can't be learned by heart.
        public static V Hook(float clock)=>new V(.35f,.25f+.03f*MathF.Sin(clock*.042f),.14f*MathF.Sin(clock*.03f)+.05f*MathF.Sin(clock*.054f));
        // Turns a place in the pot into deck metres. p: the pot at the rail.
        public static V Place(in Pots.CrabHaulHost.Pose p,V at)
        {
            float c=(float)Math.Cos(p.Angle),s=(float)Math.Sin(p.Angle);
            return new V((float)p.S+at.X*c-at.Y*s,(float)p.U+at.X*s+at.Y*c,20-NorthboundHull.Mid+at.Z); // The launcher is 20 m from the transom.
        }
        public static V Body(in Pots.CrabHaulHost.Pose p)=>Place(p,body);
        // Whether somebody in the pot has the hook in their crosshair. Their camera tips with the pot, so its lean doesn't matter.
        // yaw, pitch: degrees in deck directions, pitch down. width: degrees from the hook that count.
        public static bool On(float yaw,float pitch,float clock,float width)
        {
            float way=yaw*.017453293f,down=pitch*.017453293f;
            var look=new V(MathF.Cos(down)*MathF.Sin(way),-MathF.Sin(down),MathF.Cos(down)*MathF.Cos(way));
            return V.Dot(look,V.Normalize(Hook(clock)-Eye))>=MathF.Cos(width*.017453293f);
        }
    }
}
