using System;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow
{
    // Rocky ground with scallops inside a day's run, at Bell Bank and in Gull Inlet. Public habitat, like the shrimp mud.
    public readonly struct ScallopGround
    {
        // Same number as MarketFish.Scallop. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Kind=(StockKind)13;
        public readonly string Name; // Shown on the job chart.
        public readonly V Point;     // Middle of the bed, world metres. Scallops stay where they are.
        public readonly int Stock;   // Scallops on it each new day, at most 32. Trial value.
        readonly float turn;         // Where its first boulder lies, degrees.
        ScallopGround(string name,float x,float z,int stock,float turn){Name=name;Point=new V(x,0,z);Stock=stock;this.turn=turn;}
        public const float Radius=16;  // Size of the bed, metres.
        public const int Boulders=3;   // Big rocks on each bed.
        // One of them, world metres. k: 0 to Boulders-1. The same ones every day, so a crew can learn them.
        public V Boulder(int k)
        {
            float a=(turn+k*137)*.017453293f; // Radians.
            return Point+new V(MathF.Sin(a),0,MathF.Cos(a))*(4+k*4.5f);
        }
        static ScallopGround Bell(string name,float east,float north,float turn)=>
            new ScallopGround(name,Harbor.Berth.X+east-225,Harbor.Berth.Z+north-300,32,turn); // The numbers of BellWater.P.
        static readonly ScallopGround[] none=Array.Empty<ScallopGround>(),bell={
            Bell("Bell rocks",420,560,20),Bell("Middle shell",560,560,75),Bell("North shell",420,1010,130),Bell("Rib gravel",1050,700,250)},
            gull={
            new ScallopGround("Lamp gravel",150,20,32,40),new ScallopGround("East gravel",330,60,32,110),
            new ScallopGround("South gravel",220,-260,32,200),new ScallopGround("North gravel",160,340,32,300)};
        // The beds of a region. Empty where there are none.
        public static ScallopGround[] In(RegionId id)=>id==RegionId.BellBank?bell:id==RegionId.GullInlet?gull:none;
        public static ScallopGround[] All=>In(Region.Now.Id); // In the water the boat sails.
        public static bool Here=>All.Length>0;
    }

    // What else a dredge brings up. It goes back over the side.
    public enum RubbleLook : byte { Rock, Shell, Crab, Boot, Pants, Can }
    public static class Rubble
    {
        public const StockKind Kind=(StockKind)100;  // Never in a school or in the books.
        public const float Step=4;                   // Metres of bottom that bring up one piece. Trial.
        public const int Most=28;                    // Pieces in one haul. Trial.
        // One piece. key: any number. The look travels in the place where a fish has its freshness.
        public static FishMark Piece(long key)
        {
            uint n=unchecked((uint)key*2654435761u);n^=n>>15;n*=0x7feb352d;n^=n>>16; // Scrambled.
            uint dice=n%60;                          // One piece in sixty is something that somebody lost.
            var look=dice==0?(RubbleLook)(3+(n>>8)%3):dice<34?RubbleLook.Rock:dice<51?RubbleLook.Shell:RubbleLook.Crab;
            return new FishMark((int)(n>>16&31)+(int)(n>>21&31),(int)look);
        }
        public static RubbleLook Look(FishMark mark)=>(RubbleLook)Math.Min(mark.Fresh,(int)RubbleLook.Can);
        // What it is called in a prompt.
        public static string Name(FishMark mark)=>Look(mark) switch{RubbleLook.Rock=>"rock",RubbleLook.Shell=>"empty shell",RubbleLook.Crab=>"crab",
            RubbleLook.Boot=>"somebody's boot",RubbleLook.Pants=>"somebody's underpants",_=>"beer can"};
    }
}

namespace Minnow.Heron
{
    // One scallop on the shucking table.
    public struct Shell
    {
        public const int Shut=0,Slit=1,Open=2;       // What has been done to it.
        public bool On;                              // Still on the table.
        public int Stage;                            // One of the three above.
        public bool Torn;                            // The meat has been cut once. The second time it is lost.
        public float Cut;                            // How far the knife has slid in this stage, metres.
        public F At;                                 // Its middle.
        public int Seat;                             // Crew slot that has the knife in it, -1 when nobody has.
    }

    // The sorting table when scallops lie on it. One box at a time, and everybody at the table can take a shell. Hold the button and slide
    // the knife slowly across, flick to open the shell, then slide slowly once more under the meat. Too fast slips: into the glove
    // while it is shut, into the meat once it is open. SortTable has the hands. Only the host moves anything.
    // Every number marked "trial" is an assumption.
    public sealed class ShuckTable : SortTable
    {
        public const int Most=4;                     // Shells in one box.
        public const float Across=.2f;               // Metres the knife slides through a shell, or under its meat. Trial.
        public const float Slip=1.2f;                // Fastest slide that does not slip, and slowest flick that opens the shell, metres a second. Trial.
        const float reach=.15f;                      // A shell this close to the hand can be taken, metres. Trial.
        const float leave=.32f,wide=.8f;             // The knife comes out this far from the middle, metres. A flick may go wider.
        const int sting=60;                          // Ticks a cut glove hurts. Trial.
        const int rest=25;                           // Ticks before a finished box moves on.
        public readonly Shell[] Shells=new Shell[Most];
        public bool Busy {get;private set;}          // A box lies on it.
        public int Left{get{int n=0;foreach(var s in Shells)if(s.On)n++;return n;}} // Shells still to do.
        public bool Clean=>Busy && wait<=0;          // Ready to move on.
        public int Lost {get;private set;}           // Scallops of this box whose meat was cut to pieces, one bit for each shell. Host only.
        int wait;                                    // Ticks before the box moves on.

        public ShuckTable():base(0,ShrimpTable.Left,ShrimpTable.Right,ShrimpTable.Aft,ShrimpTable.Fore,-3.6f){}
        protected override float Height=>ShrimpTable.Top;
        // Puts a new box on the table. count: scallops in it, 1 to 4.
        public void Load(int count)
        {
            Busy=true;Lost=0;wait=rest;
            for(int k=0;k<Most;k++)Shells[k]=new Shell{On=k<count,Seat=-1,At=new F(-2.35f+(k%2*2-1)*.25f,4.82f+k/2*.5f)};
        }
        internal void Clear(){Busy=false;Array.Clear(Shells,0,Most);}
        internal override void Leave(int seat){base.Leave(seat);LetGo(seat);}
        void LetGo(int seat){for(int k=0;k<Most;k++)if(Shells[k].Seat==seat)Shells[k].Seat=-1;}
        // The shell crew slot seat has the knife in, or -1.
        public int Held(int seat)=>Array.FindIndex(Shells,s=>s.On && s.Seat==seat);
        // One tick of 1/50 s.
        internal void Step(HeronWatch w)
        {
            Begin();
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                bool here=Busy && ShrimpTable.At(h) && !w.Trawl.Holds(i); // At the table with free hands.
                if(!here)LetGo(i);
                Work(i,here,h.Pos,h.Yaw,h.Pitch,h.Input);
            }
            if(Busy)wait=Left>0?rest:wait-1;
        }
        // The knife of one crew slot. down: the button is held. fresh: since this tick. True when it has just been put to a shell.
        protected override bool Act(int seat,bool down,bool fresh)
        {
            int k=Held(seat);
            if(k<0)
            {
                float near=reach;
                for(int n=0;fresh && n<Most;n++)
                {
                    float d=(Shells[n].At-HandAt(seat).Value).Length();
                    if(Shells[n].On && Shells[n].Seat<0 && d<near){k=n;near=d;}
                }
                if(k<0)return false;
                Shells[k].Seat=seat;return true;
            }
            ref var s=ref Shells[k];
            float speed=HandSpeed(seat),off=down?(HandAt(seat).Value-s.At).Length():99; // Metres a second, and metres from its middle.
            if(s.Stage==Shell.Slit)
            {
                if(down && speed>=Slip){s.Stage=Shell.Open;s.Cut=0;s.Seat=-1;}
                else if(off>wide)s.Seat=-1;
                return false;
            }
            if(down && speed>Slip)
            {
                s.Seat=-1;s.Cut=0;
                if(s.Stage==Shell.Shut)Sting(seat,sting);
                else if(s.Torn){s.On=false;Lost|=1<<k;}
                else s.Torn=true;
                return false;
            }
            if(off>leave){s.Seat=-1;return false;}
            s.Cut+=speed*.02f;
            if(s.Cut<Across)return false;
            s.Cut=0;
            if(s.Stage==Shell.Shut)s.Stage=Shell.Slit;else {s.On=false;s.Seat=-1;}
            return false;
        }

        // ---- Packet: a byte while it is empty. Otherwise two, and two for each shell. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)(Busy?1+Left:0));
            if(!Busy)return;
            int hurt=0; // One bit for each crew slot with a cut glove.
            for(int i=0;i<6;i++)if(Hurt(i))hurt|=1<<i;
            w.Write((byte)hurt);
            for(int k=0;k<Most;k++)
            {
                var s=Shells[k];
                if(!s.On)continue;
                w.Write((byte)(k|s.Stage<<2|(s.Torn?16:0)|(s.Seat+1)<<5));w.Write((byte)Math.Clamp(s.Cut/Across*250,0,250));
            }
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            int count=r.ReadByte()-1;
            if(count<0)return;
            if(count>Most)throw new InvalidDataException();
            Load(0);
            int hurt=r.ReadByte();
            for(int i=0;i<6;i++)if((hurt>>i&1)!=0)Sting(i,1);
            var places=new ShuckTable();places.Load(Most); // Where the shells lie.
            for(;count>0;count--)
            {
                int head=r.ReadByte(),k=head&3,stage=head>>2&3,seat=(head>>5)-1;
                if(stage>Shell.Open || seat>5 || Shells[k].On)throw new InvalidDataException();
                Shells[k]=new Shell{On=true,Stage=stage,Torn=(head&16)!=0,Seat=seat,Cut=r.ReadByte()/250f*Across,At=places.Shells[k].At};
            }
        }
    }
}
