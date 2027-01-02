using System;
using System.Collections.Generic;
using System.IO;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow.Heron
{
    // The little games at the Blue Heron's three benches: sort the fish, gut them, ice them. All three use SortTable's hands, so they
    // need no messages, and only the host moves anything. Shrimp and scallops have tables of their own for the first bench and skip the
    // second. Guide with every number: Docs/Bench-Games.md. Every number marked "trial" is an assumption.

    // The next box at one bench, for drawing it.
    public sealed class BenchBox
    {
        public MarketFish Kind;                        // 0 when none lies there.
        public readonly List<FishMark> Fish=new List<FishMark>(); // Size and freshness of each. Empty for what its own table draws.

        // ---- Packet: a byte, and two for each fish. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)((int)Kind|Fish.Count<<5));
            foreach(var m in Fish)w.Write(m.Bits);
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            int head=r.ReadByte(),count=head>>5;
            if(count>HeronShip.PerBox || count>0 && (head&31)==0)throw new InvalidDataException();
            Kind=(MarketFish)(head&31);
            while(count-->0)Fish.Add(new FishMark(r.ReadUInt16()));
        }
    }

    // Sorting a box of fish. They go forward to the gutting bench, and what else came up in the net goes over the side.
    public sealed class FishTable : SortTable
    {
        public const int Most=6;                       // Places: four fish of the box, then two pieces of rubbish.
        const int rest=10;                             // Ticks before an empty table moves on. Trial.
        public bool Busy {get;private set;}            // A box lies on it.
        public bool Clean=>Busy && wait<=0;            // Ready to move on.
        int wait;                                      // Ticks before it does.

        public FishTable():base(Most,ShrimpTable.Left,ShrimpTable.Right,ShrimpTable.Aft,ShrimpTable.Fore,-3.6f){}
        protected override float Height=>ShrimpTable.Top;
        protected override bool Onward(int k)=>Fish(k);
        protected override bool Flops(int k)=>false;   // They have lain on deck for a while.
        public static bool Fish(int k)=>k<HeronShip.PerBox; // Otherwise rubbish: a crab when Stray.Crab is set, or else a beer can.
        // Puts a new box on the table. fish: 1 to 4. id: of the box. It decides which rubbish lies among them: a can, a crab or both.
        public void Load(int fish,int id)
        {
            Busy=true;wait=rest;
            for(int k=0;k<Most;k++)
            {
                float turn=(id*.37f+k*.61f)%1*2*MathF.PI; // Any direction.
                bool on=Fish(k)?k<fish:(id+k)%3!=0;
                Strays[k]=!on?new Stray{Seat=-1}:Fish(k)?
                    new Stray{On=true,Seat=-1,Yaw=.4f*MathF.Sin(turn),At=new F(-2.35f+(k%2*2-1)*.25f,4.84f+k/2*.46f)}:
                    new Stray{On=true,Seat=-1,Crab=k==Most-1,Yaw=MathF.IEEERemainder(turn,2*MathF.PI),At=new F(-2.35f+.1f*MathF.Cos(turn),k==Most-1?5.25f:4.9f)};
            }
        }
        internal void Clear(){Busy=false;Array.Clear(Strays,0,Most);}
        // One tick of 1/50 s. slope: pull of the roll and pitch along the table, metres a second squared.
        internal void Step(HeronWatch w,F slope)
        {
            Begin();
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                Work(i,Busy && ShrimpTable.At(h) && !w.Trawl.Holds(i),h.Pos,h.Yaw,h.Pitch,h.Input);
            }
            if(!Busy)return;
            Settle(slope);
            wait=Count>0?rest:wait-1;
        }

        // ---- Packet: a byte, then SortTable's while it is busy. ----
        internal void Write(BinaryWriter w){w.Write(Busy);if(Busy)Put(w);}
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            int busy=r.ReadByte();
            if(busy>1)throw new InvalidDataException();
            if(busy==0)return;
            Busy=true;Take(r);
        }
    }

    // Gutting a box of fish: draw the knife along the belly of one, from the vent to the gills, and the machine does the rest of the box. A knife that leaves the line slips.
    public sealed class GutBench : SortTable
    {
        // Fish of each box that are gutted by hand, 1 to HeronShip.PerBox. The machine does the others as soon as those are done. This one number decides how long a box takes
        // here, and so how much two people sell in a day: with all four by hand they could not reach the Blue Heron's quotas. Trial.
        public const int ByHand=1;
        public const float Plate=.92f;                 // Height of the cutting board above the deck, metres. Measured on the boat's model.
        public const float X=-2.1f,Z=6.67f;            // Middle of the line, model metres.
        const float share=.45f,shortest=.1f,longest=.32f; // Length of the line against the fish's own, and its limits, metres. Trial.
        const float bow=.18f;                          // How far its middle bends towards the player, against its length. Trial.
        const float start=.07f;                        // The knife goes in this close to where the cut begins, metres. Trial.
        const float slip=.035f;                        // It slips out this far beside the line, metres. Trial.
        const int sting=40,rest=10;                    // Ticks a hand hurts after that, and before a finished box moves on. Trial.
        readonly float[] length=new float[HeronShip.PerBox],top=new float[HeronShip.PerBox]; // Of each fish: its line, and its upper side above the deck, metres.
        int count;                                     // Fish in the box.
        int wait;                                      // Ticks before it moves on.
        F knife,grip;                                  // Where the knife is, and how far the hand is beside it. The second fades away. Host only.
        public int Box {get;private set;}              // FishLot.Id of the box, 0 without one. Guests know only that there is one.
        public bool Busy=>Box!=0;
        public int Now {get;private set;}              // The fish under the knife. The ones before it are done.
        public float Cut {get;private set;}            // How much of its line is cut, 0 to 1.
        public int Seat {get;private set;}=-1;         // Crew slot of whoever has the knife in, -1 when nobody does.
        public int Left=>Math.Max(0,Math.Min(ByHand,count)-Now); // Fish still to do by hand.
        public bool Clean=>Busy && wait<=0;            // Ready to move on.

        public GutBench():base(0,-3,-1.5f,6,7.4f,-3.6f){} // The rim only matters for strays, and here are none.
        protected override float Height=>Top;
        // Height that the hands work with, see SortTable. They then are right on top of the fish, where the line is drawn.
        public float Top=>(Left>0?top[Now]:Plate)+.01f-Over;
        // A place on the line of the fish under the knife. u: 0 at the vent, 1 at the gills.
        public F Line(float u)
        {
            float l=length[Math.Min(Now,length.Length-1)];
            return new F(X+bow*l*(4*u*(1-u)-.5f),Z+(u-.5f)*l);
        }
        // Lays a new box on the bench. id: of the box.
        public void Load(int id,BenchBox box)
        {
            var kind=(StockKind)(byte)box.Kind;
            Box=id;count=box.Fish.Count;Now=0;Cut=0;Seat=-1;wait=rest;
            for(int k=0;k<count;k++)
            {
                length[k]=Math.Clamp(share*DeckPile.Long(kind)*box.Fish[k].Scale,shortest,longest);
                top[k]=Plate+2*DeckPile.Thick(kind)*box.Fish[k].Scale;
            }
        }
        internal void Clear(){Box=count=Now=0;Seat=-1;}
        internal override void Leave(int seat){base.Leave(seat);if(Seat==seat)Seat=-1;}
        // One tick of 1/50 s.
        internal void Step(HeronWatch w)
        {
            Begin();
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                Work(i,Busy && ShrimpTable.At(h,1) && !w.Trawl.Holds(i),h.Pos,h.Yaw,h.Pitch,h.Input);
            }
            if(Busy)wait=Left>0?rest:wait-1;
        }
        // The knife of one crew slot, as in ShuckTable.
        protected override bool Act(int i,bool down,bool fresh)
        {
            if(Seat!=i)
            {
                if(!fresh || Seat>=0 || Left==0 || (HandAt(i).Value-Line(Cut)).Length()>start)return false;
                Seat=i;knife=Line(Cut);grip=HandAt(i).Value-knife;
                return true;
            }
            if(!down){Seat=-1;return false;}           // The cut stays where it is.
            grip*=.93f;
            F from=knife,to=HandAt(i).Value-grip;knife=to;
            float vent=Line(0).Y,gills=Line(1).Y+.001f; // Both ends of the line along the boat. A millimetre more, so that rounding never stops a cut just before its end.
            F way=to-from;
            if(from.Y<vent && to.Y>vent)from+=way*((vent-from.Y)/way.Y);  // Only the part of the way that lies beside the line,
            if(to.Y>gills && from.Y<gills)to=from+way*((gills-from.Y)/way.Y); // or a long jump would pass the belly unseen.
            for(int n=1;n<=8;n++)                      // A slow computer sends a jump. The knife then went straight.
            {
                var at=from+(to-from)*(n/8f);
                float u=Math.Clamp((at.Y-Line(0).Y)/(Line(1).Y-Line(0).Y),0,1);
                if(MathF.Abs(at.X-Line(u).X)>slip){Sting(i,sting);Cut=0;Seat=-1;return false;}
                Cut=MathF.Max(Cut,u);
                if(Cut>=1){Now=Left>1?Now+1:count;Cut=0;Seat=-1;return false;}
            }
            return false;
        }

        // ---- Packet: a byte, and two more while it is busy. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)(Busy?1+Now|(Seat+1)<<3:0));
            if(!Busy)return;
            int hurt=0;                                // One bit for each crew slot whose knife slipped.
            for(int i=0;i<6;i++)if(Hurt(i))hurt|=1<<i;
            w.Write((byte)MathF.Round(Cut*250));w.Write((byte)hurt);
        }
        // box: the fish on the bench, from the same packet. Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r,BenchBox box)
        {
            int head=r.ReadByte(),seat=(head>>3)-1;
            if(head==0)return;
            Load(1,box);Now=(head&7)-1;
            int cut=r.ReadByte(),hurt=r.ReadByte();
            if(Now<0 || Now>count || seat>5 || cut>250)throw new InvalidDataException();
            Seat=seat;Cut=cut/250f;
            for(int i=0;i<6;i++)if((hurt>>i&1)!=0)Sting(i,1);
        }
    }

    // Icing a box of any catch: fill the scoop at the heap of ice, then shake it out over the whole box.
    public sealed class IceBench : SortTable
    {
        public const int Cells=6,All=(1<<Cells)-1;     // Parts of a box that need ice, and the bits of all of them.
        public const uint Whole=0x888888;              // Laid of a box that is covered.
        public const float X=-1.84f,Z=8.17f;           // Middle of the box, model metres. It lies on the belt.
        public const float Wide=.13f,Long=.16f;        // One part: across the boat and along her, metres. There are two across and three along.
        public const float HeapX=-2.22f,HeapZ=8.2f;    // Middle of the heap of ice, model metres. Measured on the boat's model.
        public const float Top=1.02f;                  // Height of the fish in the box above the deck, metres.
        public const int Full=30;                      // Ice in a full scoop. Each tick over the box shakes out 1. Trial.
        const int fill=2,needs=8;                      // Ice a scoop takes in a tick, and ice that covers one part. So a box takes two scoops. Trial.
        const float deep=.2f,along=.3f;                // Half the size of the heap, across the boat and along her, metres.
        readonly int[] scoop=new int[6];               // Ice in the scoop of each crew slot, 0 to Full. Guests know it to 2.
        public int Box {get;private set;}              // FishLot.Id of the box, 0 without one. Guests know only that there is one.
        public uint Laid {get;private set;}            // Ice on each part, 0 to needs, four bits each. Guests know only which parts are covered.
        public int Cover {get{int bits=0;for(int n=0;n<Cells;n++)if((Laid>>4*n&15)>=needs)bits|=1<<n;return bits;}} // One bit for each part that is covered.
        public bool Busy=>Box!=0 && Cover!=All;        // A box still needs ice.
        public int Scoop(int seat)=>scoop[seat];

        public IceBench():base(0,-3,-1.5f,7.4f,9,-3.6f){} // The rim only matters for strays, and here are none.
        protected override float Height=>Top;
        // Middle of part n of the box.
        public static F Cell(int n)=>new F(X+(n%2-.5f)*Wide,Z+(n/2-1)*Long);
        public static bool Heap(F at)=>MathF.Abs(at.X-HeapX)<deep && MathF.Abs(at.Y-HeapZ)<along;
        // Lays a box on the bench. id: of the box. laid: the ice that is on it already, see Laid.
        public void Load(int id,uint laid){Box=id;Laid=laid;}
        internal void Clear()=>Load(0,0);
        internal override void Leave(int seat){base.Leave(seat);scoop[seat]=0;}
        // One tick of 1/50 s.
        internal void Step(HeronWatch w)
        {
            Begin();
            for(int i=0;i<6;i++)
            {
                var h=w.Crew[i];
                Work(i,Busy && ShrimpTable.At(h,2) && !w.Trawl.Holds(i),h.Pos,h.Yaw,h.Pitch,h.Input);
            }
        }
        // The scoop of one crew slot. down: the button is held.
        protected override bool Act(int i,bool down,bool fresh)
        {
            if(!(HandAt(i) is F at)){scoop[i]=0;return false;} // Gone from the bench.
            if(!down)return false;
            if(Heap(at)){scoop[i]=Math.Min(Full,scoop[i]+fill);return false;}
            int a=(int)MathF.Floor((at.X-X)/Wide+1),b=(int)MathF.Floor((at.Y-Z)/Long+1.5f); // Across and along.
            if(a<0 || a>1 || b<0 || b>2 || scoop[i]==0)return false;
            scoop[i]--;
            if((Cover>>a+2*b&1)==0)Laid+=1u<<4*(a+2*b);
            return false;
        }

        // ---- Packet: a byte, and three more while the box needs ice. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)(Box==0?0:1+Cover));
            if(Busy)for(int i=0;i<6;i+=2)w.Write((byte)((scoop[i]+1)/2|(scoop[i+1]+1)/2<<4));
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal void Read(BinaryReader r)
        {
            int head=r.ReadByte();
            if(head>1+All)throw new InvalidDataException();
            uint laid=0;for(int n=0;n<Cells;n++)if((head-1>>n&1)!=0)laid|=(uint)needs<<4*n;
            if(head>0)Load(1,laid);
            if(Busy)for(int i=0;i<6;i+=2){int two=r.ReadByte();scoop[i]=(two&15)*2;scoop[i+1]=(two>>4)*2;}
        }
    }

    // Plays the three games with ordinary input, from what a screen shows. The hired deckhand, HeronCrew and the checks use it.
    sealed class BenchHand
    {
        int beat;                                      // Ticks since it last took hold of something, or let go of it.
        bool holding;                                  // It had something in its hand in the last tick.
        bool pouring;                                  // The scoop was full and is not empty yet.
        // One tick of work for crew slot seat at a bench (0 to 2), from their feet in model metres. Sets where they look and the button.
        // False when that bench has no game now.
        internal bool Step(ref Command cmd,HeronTrawl t,int bench,int seat,V feet)
        {
            F spot;float top;bool held=false,down;     // Where the hand goes, the height it works with, whether it holds a fish or the knife, and the button.
            if(bench==0 && t.Fish.Busy)
            {
                var all=t.Fish.Strays;top=ShrimpTable.Top;
                int k=Array.FindIndex(all,s=>s.On && s.Seat==seat);
                held=k>=0;Turn(held);
                if(!held)k=Array.FindIndex(all,s=>s.On && s.Seat<0 && s.Air==0);
                if(k<0)return true;
                var at=all[k].At;
                spot=!held?at-SortTable.Way(all[k].Yaw)*.08f:FishTable.Fish(k)?new F(at.X,ShrimpTable.Fore+.15f):new F(ShrimpTable.Left-.15f,at.Y); // A crab is safe from behind.
                down=held?beat<12:beat%30>=15;         // Every grab is a new press.
            }
            else if(bench==1 && t.Gut.Busy)
            {
                if(t.Gut.Left==0)return true;
                top=t.Gut.Top;held=t.Gut.Seat==seat;Turn(held);
                spot=t.Gut.Line(held?MathF.Max(t.Gut.Cut,MathF.Min(beat*.02f,1.1f)):t.Gut.Cut); // A second for each fish.
                down=held || beat%30>=15;
            }
            else if(bench==2 && t.Icing.Busy)
            {
                int ice=t.Icing.Scoop(seat);
                pouring=ice>=IceBench.Full || pouring && ice>0;
                int n=0;while(n<IceBench.Cells-1 && (t.Icing.Cover>>n&1)!=0)n++; // The first part without ice.
                top=IceBench.Top;spot=pouring?IceBench.Cell(n):new F(IceBench.HeapX,IceBench.HeapZ);
                down=true;
            }
            else return false;
            var to=spot-new F(feet.X,feet.Z);          // From the feet to it.
            cmd.Yaw=MathF.Atan2(to.X,to.Y)*57.29578f;
            cmd.Pitch=MathF.Atan2(SortTable.Eye-top-SortTable.Over,to.Length())*57.29578f;
            if(down)cmd.Keys=Buttons.Reel;
            return true;
        }
        void Turn(bool held){if(held!=holding){holding=held;beat=0;}beat++;}
    }
}
