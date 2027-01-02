using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow
{
    // Shrimp mud inside a day's run. Public habitat, like the cod and herring grounds.
    // shortcut: all of them lie in Gull Inlet, give each ground a region before shrimp opens anywhere else
    public readonly struct ShrimpGround
    {
        // Same number as MarketFish.Shrimp. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Kind=(StockKind)7;
        public readonly string Name; // Shown on the job chart.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Scoops of shrimp on it each new day, at most 32. Trial value.
        ShrimpGround(string name,float x,float z,int stock){Name=name;Point=new V(x,0,z);Stock=stock;}
        public const float Width=14;  // Metres the shrimp may wander from the middle.
        public const float Radius=16; // Size of the patch, metres.
        public static readonly ShrimpGround[] All={ // Open water with 18 to 30 m of even bottom.
            new ShrimpGround("Near mud",110,110,28),
            new ShrimpGround("South mud",180,-160,28),
            new ShrimpGround("East mud",260,-30,32),
            new ShrimpGround("Far south mud",80,-330,32),
            new ShrimpGround("North mud",200,260,32)};
        public static bool Here=>Region.Now.Id==RegionId.GullInlet; // The grounds are in the water the boat sails.
    }
}

namespace Minnow.Heron
{
    // The sorting table when shrimp lies on it. One box at a time: the crew grabs every crab and small fish with the mouse
    // and flicks it over the port side. What is left is clean shrimp. HeronShip brings the next box. SortTable has the hands.
    public sealed class ShrimpTable : SortTable
    {
        public const int Most=4;                       // Strays in one box, one for each scoop.
        public const float Top=.99f;                   // Height of the table above the deck, metres. Measured on the boat's model, like its rim.
        public const float Left=-2.86f,Right=-1.84f,Aft=4.48f,Fore=5.66f; // Its rim. What crosses Left goes over the bulwark.
        const float sea=-3.6f;                         // Outside the port bulwark.
        const int rest=25;                             // Ticks before a clean box moves on.

        public int Scoops {get;private set;}           // Scoops of shrimp in this box, 0 when the table is free.
        public bool Busy=>Scoops>0;
        public bool Clean=>Busy && wait<=0;            // Ready to move on.
        int wait;                                      // Ticks before a clean box moves on.

        public ShrimpTable():base(Most,Left,Right,Aft,Fore,sea){}
        protected override float Height=>Top;
        // Whether h stands at the table with free hands. bench: another one of the three, as in HeronDeck.Bench.
        public static bool At(Hand h,int bench=0)=>h.Active && !h.Lower && !h.Box && !h.Engaged && h.Stun<=0 && h.Climb<=0 && HeronDeck.Bench(h.Pos)==bench;
        // SortTable's rules for a table of this height.
        public static float Level(float pitch,float eye)=>Level(pitch,eye,Top);
        public static F? Aim(V feet,float yaw,float pitch)=>Aim(feet,yaw,pitch,Top);
        // Where h's hand is: under their crosshair, with the correction that came with their input. Null when they look past the table.
        public static F? Hand(Hand h)=>Aim(h.Pos,h.Yaw+h.Input.HandYaw,h.Pitch+h.Input.HandPitch);
        // Puts a new box on the table. scoops: 1 to 4. crabs, fish: strays in it. mix: any number, spreads them differently.
        public void Load(int scoops,int crabs,int fish,int mix)
        {
            if(crabs+fish==0)fish=1; // There is always something.
            Scoops=scoops;wait=rest;
            for(int i=0;i<Most;i++)
            {
                float turn=(mix*.37f+i*.61f)%1*2*MathF.PI; // Any direction.
                Strays[i]=i>=crabs+fish?new Stray{Seat=-1}:new Stray{On=true,Crab=i<crabs,Seat=-1,Yaw=MathF.IEEERemainder(turn,2*MathF.PI),
                    At=new F(-2.35f+(i%2*2-1)*.25f+.1f*MathF.Cos(turn),4.82f+i/2*.5f+.1f*MathF.Sin(turn))};
            }
        }
        internal void Clear(){Scoops=0;Array.Clear(Strays,0,Most);}
        // One tick of 1/50 s. slope: pull of the roll and pitch along the table, metres a second squared.
        internal void Step(HeronWatch w,F slope)
        {
            Begin();
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                Work(i,Busy && At(h) && !w.Trawl.Holds(i),h.Pos,h.Yaw,h.Pitch,h.Input);
            }
            if(!Busy)return;
            Settle(slope);
            wait=Count>0?rest:wait-1;
        }

        // ---- Packet: a byte for the scoops, then SortTable's. ----
        internal void Write(BinaryWriter w){w.Write((byte)Scoops);Put(w);}
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            Scoops=r.ReadByte();
            if(Scoops>HeronShip.PerBox)throw new InvalidDataException();
            Take(r);
        }
    }
}
