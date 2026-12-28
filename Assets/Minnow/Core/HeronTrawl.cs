using System;
using System.Collections.Generic;
using System.IO;
using Minnow.Spill;
using V=System.Numerics.Vector3;
using F=System.Numerics.Vector2; // A place on the deck: X starboard, Y forward. Model metres from the transom, as in HeronDeck.

namespace Minnow.Heron
{
    // One loose fish as a screen sees it.
    public struct DeckFish
    {
        public int Slot;          // Its place in the bed. Stays the same until the next bag is opened.
        public F At;              // Middle of the fish.
        public float Yaw;         // Way the nose points, radians from forward.
        public int Fall;          // Ticks since it went over the hatch, 0 while it lies on deck.
        public int Out;           // Ticks since it slid out of the cod end, or Fresh when that is longer ago or it came another way.
        public const int Fresh=50;// It tumbles on the screens within this time, one second.
        public StockKind Kind;
        public FishMark Mark;     // Its size and freshness.
    }
    public struct Pusher
    {
        public int Seat;          // Crew slot of whoever holds it, -1 on the rack.
        public bool Down;         // Blade on the deck.
        public float Yaw;         // Way the blade faces, radians. Turns slower than the head does.
    }

    // The Blue Heron's trawl. The crew tows it through the schools, winches it in, unties the heavy bag on the stern
    // deck and pushes the loose fish into the hatch. From there they are ordinary raw boxes on the sorting table.
    // HeronWatch owns the winch and its phases, which the ring net shares. HeronShip owns the boxes.
    // The shrimp net is the same trawl with small meshes, towed along the bottom. The boat's pace sets its depth: slow sinks
    // it into the mud, fast lifts it over the shrimp. One "fish" of it is a scoop of shrimp, often with a crab or a small
    // fish in it, which ShrimpTable has the crew pick out.
    // Every number marked "trial" is an assumption. The design has no figures for the trawl.
    public sealed class HeronTrawl
    {
        public const float ShootSeconds=8,HaulSeconds=14; // Winch time out and in. Trial.
        public const float Warp=30;             // Metres from the stern to the mouth of the net. Trial.
        public const float HalfMouth=6;         // Half the width of the mouth, metres. Trial.
        public const float Reach=16;            // Catches fish down to this depth, metres. The ring net stops at 4. Trial.
        public const float MinPace=.6f;         // Slower than this, in metres a second, the mouth hangs shut. Trial.
        public const float HatchHalf=.62f,HatchAft=3.3f,HatchFore=4.9f; // The barred fish hatch, on the model's own deck plate.
        public const float Band=6;              // The shrimp net catches this close above the bottom, metres. Trial.
        const float deepest=44,lift=16;         // It hangs at deepest-lift*Pace metres. 20 m of water needs 2.9 knots, 30 m 1.7. Trial.
        const float sink=3;                     // Seconds it takes to follow a new pace. Trial.
        const float drag=4;                     // It may hang this much too deep and slide over the mud before it digs in, metres. Trial.
        const int stuckTicks=150;               // Ticks digging into the bottom before it snags. Trial.
        public static readonly F Knot=new F(1.45f,2.8f);     // Where to stand to untie the cod end.
        public static readonly F Rack=new F(2.75f,7);       // Where to stand to take a pusher.
        public static readonly V Stern=new V(0,0,-.3f-HeronHull.Mid); // Where the warps leave the boat, deck metres.
        public const float Arm=.83f;            // From the feet to the middle of the blade, metres.
        const float mouthZ=2.56f;               // Fish slide out of the cod end here.
        const float throwReach=.9f;             // A fish this close to the feet can be thrown by hand, metres.
        const int throwTicks=75;                // Ticks for one hand-thrown fish, a second and a half. Trial.

        // A caught fish. It belongs to exactly one of the three lists below until its box is packed.
        struct Catch
        {
            public int School,Index,Air;        // School in Population.Groups, bit in that school, trip tick it left the water.
            public StockKind Kind;
            public bool Gone;                   // Only in deck: it has reached the hopper.
            public int Spilled;                 // Trip tick it slid out of the cod end, 0 before that.
            public byte Stray;                  // In a scoop of shrimp: 0 clean, 1 a crab, 2 a small fish.
        }
        readonly List<Catch> net=new List<Catch>();    // In the towed net or the tied cod end.
        readonly List<Catch> deck=new List<Catch>();   // One for each slot of the bed, also after that fish has gone down.
        readonly List<Catch> hopper=new List<Catch>(); // Under the hatch, waiting for a full box of one school.
        readonly List<long> claims=new List<long>();   // Population claims of the fish in the towed net.
        readonly int[] nextThrow=new int[6];           // Plant tick at which each crew slot may throw again.
        Bed bed=new Bed();
        int bags,opened;                               // Bags opened so far, and the plant tick of the last untying.
        int now;                                       // Trip tick of the last step, for the age of the fish on deck.

        public bool On;                                // The trawl is on the drum. Otherwise the ring net is.
        public bool ShrimpNext;                        // The next box to gut, or to ice when none is left to gut, holds shrimp. For drawing the benches.
        public MarketFish BenchKind;                   // The fish of the next box to sort, gut or ice, for drawing the benches. 0 when there is none.
        public readonly List<FishMark> Bench=new List<FishMark>(); // Its fish: their size and freshness.
        public const int Shown=12;                     // Most fish that are drawn in the net. Tin Minnow's net holds as many.
        // Kind, size and freshness of the first fish in the towed trawl, or of those in the ring net while it is hauled, for drawing them in
        // the water. The shrimp net has none, because it works out of sight on the bottom.
        public readonly List<(MarketFish Kind,FishMark Mark)> Within=new List<(MarketFish,FishMark)>();
        public bool Shrimping;                         // It is the shrimp net. Only with On.
        public float Deep {get;private set;}           // Depth of the shrimp net, metres.
        public bool Snagged {get;private set;}         // It is stuck in the mud and catches nothing until it lifts off.
        bool taut;                                     // The boat has pulled the whole warp tight since the net was shot. Until then it hangs near the surface.
        int mud;                                       // Ticks digging into the bottom without a break.
        public float Above=>MathF.Max(0,Soundings.Depth(Mouth)-Deep); // Metres from the shrimp net to the bottom.
        public readonly ShrimpTable Table=new ShrimpTable();
        public bool Landed {get;private set;}          // The cod end lies on the stern deck with fish in it.
        public bool Open {get;private set;}            // It is untied and running out.
        public bool Blocked {get;internal set;}        // Somebody stands where the cod end comes down, so the winch waits.
        public int Bag {get;private set;}              // Fish in the net or cod end.
        public V Mouth {get;private set;}              // Mouth of the towed net in the world, at sea level.
        public float Pace {get;private set;}           // Smoothed speed of the mouth, metres a second. Host only.
        public bool Shut=>Pace<MinPace;
        public bool Slack=>!taut;                      // The rope is still running out behind the boat.
        public readonly Pusher[] Pushers={new Pusher{Seat=-1},new Pusher{Seat=-1}};
        public readonly List<DeckFish> Loose=new List<DeckFish>(); // Fish on deck or falling. The same on every screen.

        // ---- What the crew can do. Runs on every screen, so it only reads what the packet carries. ----
        int Held(int seat)=>Pushers[0].Seat==seat?0:Pushers[1].Seat==seat?1:-1;
        public bool Holds(int seat)=>Held(seat)>=0;
        static bool Near(V p,F spot,float d)=>HeronDeck.Range(p,spot.X,spot.Y)<=d*d;
        public Job Context(HeronWatch w,int seat,bool alternate)
        {
            var h=w.Crew[seat];
            if(h.Box)return Job.None;
            if(alternate && !Holds(seat) && Nearest(h.Pos)>=0)return Job.Toss; // First, so that a fish beside a station is never out of reach.
            if(Landed && !Open && Near(h.Pos,Knot,.6f))return Job.Untie;
            if(Near(h.Pos,Rack,.8f) && (Holds(seat) || Held(-1)>=0))return Holds(seat)?Job.HangUp:Job.TakePusher;
            if(!alternate || Holds(seat))return Job.None;
            if(w.NetPhase==0 && !Landed && Near(h.Pos,new F(-.48f,1.45f),1.21f))return !On?(PoleRig.Here?Job.None:Job.FitTrawl):!Shrimping && ShrimpGround.Here?Job.FitShrimp:Job.FitRing;
            return Job.None;
        }
        // Slot of the loose fish nearest to p, or -1. p: feet in model metres.
        public int Nearest(V p)
        {
            int best=-1;float near=throwReach*throwReach;
            foreach(var f in Loose)
            {
                float d=HeronDeck.Range(p,f.At.X,f.At.Y);
                if(f.Fall==0 && d<near){best=f.Slot;near=d;}
            }
            return best;
        }

        // ---- Host only from here to the packet. ----
        internal bool Use(HeronWatch w,int seat,Job job)
        {
            switch(job)
            {
                case Job.FitTrawl:On=true;Shrimping=false;return true;
                case Job.FitShrimp:Shrimping=true;return true;
                case Job.FitRing:On=Shrimping=false;return true;
                case Job.Untie:Untie(w.Tick);return true;
                case Job.HangUp:PutBack(seat);return true;
                case Job.TakePusher:
                    int free=Held(-1); // A pusher still on the rack.
                    Pushers[free]=new Pusher{Seat=seat,Yaw=w.Crew[seat].Yaw*.017453293f};
                    return true;
                case Job.Toss:
                    if(w.Tick<nextThrow[seat] || !bed.Toss(Nearest(w.Crew[seat].Pos)))return false;
                    nextThrow[seat]=w.Tick+throwTicks;return true;
            }
            return false;
        }
        // shortcut: a pusher let go of anywhere is back on the rack at once, add one that lies on deck when it matters
        internal void PutBack(int seat)
        {
            int n=Held(seat);
            if(n>=0)Pushers[n]=new Pusher{Seat=-1};
        }
        static int Boxes(params List<Catch>[] lists)
        {
            var count=new Dictionary<int,int>(); // Fish by school.
            foreach(var list in lists)foreach(var f in list){count.TryGetValue(f.School,out int n);count[f.School]=n+1;}
            int boxes=0;
            foreach(int n in count.Values)boxes+=(n+HeronShip.PerBox-1)/HeronShip.PerBox;
            return boxes;
        }
        // Boxes these fish will fill. A box holds one school, so a mixed catch needs more.
        public int BoxCount()
        {
            var lying=new List<Catch>(hopper);
            for(int i=0;i<deck.Count;i++)if(!deck[i].Gone)lying.Add(deck[i]);
            return Landed?Boxes(net,lying):Boxes(net)+Boxes(lying);
        }

        // The net on the winch can catch this kind. The sounder shows no other. Skipjack dive out under the ring.
        internal bool Takes(StockKind kind)=>Shrimping?kind==ShrimpGround.Kind:On?kind is StockKind.Mackerel or StockKind.Herring or StockKind.Pollock:
            kind!=StockKind.Cod && kind!=StockKind.Halibut && kind!=PoleRig.Skipjack && kind!=ShrimpGround.Kind;

        // Lets the mouth go at the stern of hull. Public so that a scripted run that moves the boat can move the net with her.
        public void Shoot(Frame hull){Mouth=Fishery.Flat(hull.World(Stern));Pace=Deep=0;mud=0;Snagged=taut=false;}
        // One tick of towing. room: boxes free for everything here, including what is already caught.
        internal void Tow(HeronWatch w,Population grounds,Frame hull,int room)
        {
            if(!On || w.NetPhase==0)return;
            float outside=w.NetPhase==1?1-w.NetTime/ShootSeconds:w.NetPhase==3?w.NetTime/HaulSeconds:1; // Share of the warp in the water.
            V before=Mouth,pull=Fishery.Flat(hull.World(Stern))-Mouth;
            float length=pull.Length(),warp=Warp*outside;
            if(length>warp){Mouth+=pull*(1-warp/length);taut|=w.NetPhase==2;} // A slack warp leaves the net where it is.
            Pace+=((Mouth-before).Length()/HeronWatch.Dt-Pace)*.04f;
            if(Shrimping)Sink(taut && w.NetPhase==2);
            else if(w.NetPhase==2 && !Shut && grounds!=null)Herd(grounds,pull/MathF.Max(.01f,length));
            if(w.NetPhase!=2 || Shut || Shrimping && (!taut || Snagged || Above>Band) || grounds==null || grounds.Tick%10!=0)return;
            for(int i=1;i<grounds.Groups.Length;i++)
            {
                var school=grounds.Groups[i];
                if(!Takes(school.Species) ||
                    Inlet.Range(school.Center,Mouth)>HalfMouth+school.Spread)continue;
                uint inside=0; // Fish in the mouth now, one bit each.
                for(int n=0;n<school.Capacity;n++)
                {
                    if((school.Free&(1u<<n))==0)continue;
                    var fish=school.Sample(n,grounds.Tick);
                    if((Shrimping || fish.Depth<=Reach) && Inlet.Range(fish.Point,Mouth)<=HalfMouth)inside|=1u<<n;
                }
                if(inside==0)continue;
                int mine=net.FindAll(f=>f.School==i).Count; // They may top up a box this school has started.
                int space=(room-BoxCount())*HeronShip.PerBox+(HeronShip.PerBox-mine%HeronShip.PerBox)%HeronShip.PerBox;
                if(space<=0)continue;
                long op=grounds.NextRodOperation();
                inside=grounds.Reserve(op,i,grounds.Tick,inside,space);
                if(inside==0)continue;
                claims.Add(op);
                for(int n=0;n<school.Capacity;n++)
                    if((inside&(1u<<n))!=0)net.Add(new Catch{School=i,Index=n,Kind=school.Species,Stray=Mixed(op*32+n)});
            }
            Bag=net.Count;
        }
        // The ropes and doors ahead of an open net frighten fish sideways into its path, so a skipper who is some metres off still
        // meets the school. The shrimp net does not, because shrimp stay where they are. ahead: the way the net is towed, length 1.
        void Herd(Population grounds,V ahead)
        {
            for(int i=1;i<grounds.Groups.Length;i++)
            {
                V way=Fishery.Flat(grounds.Groups[i].Center)-Mouth; // From the mouth to the middle of the school.
                float along=V.Dot(way,ahead);                       // How far that is ahead of the mouth, metres.
                V side=way-ahead*along;                             // How far it is off to one side.
                if(Takes(grounds.Groups[i].Species) && along>-HalfMouth && along<Warp && side.Length()<=NetHaul.HerdReach)NetHaul.Draw(grounds,i,-side);
            }
        }
        // What came up with a scoop of shrimp. Nearly a third have a crab and half a small fish. key: any number. Trial.
        byte Mixed(long key)
        {
            if(!Shrimping)return 0;
            uint dice=unchecked((uint)key*2654435761u)>>28; // 0 to 15.
            return (byte)(dice<5?1:dice<13?2:0);
        }
        // Depth of the shrimp net for one tick. towing: it is all the way out and the warp has been tight.
        void Sink(bool towing)
        {
            float floor=Soundings.Depth(Mouth),want=towing?MathF.Max(0,deepest-lift*Pace):0; // Where this pace would hang it.
            Deep=MathF.Min(floor,Deep+(want-Deep)*HeronWatch.Dt/sink);
            mud=towing && want>floor+drag && floor-Deep<.05f?mud+1:0;
            if(mud==stuckTicks && !Snagged)
            {
                Snagged=true;
                for(int i=0,more=3;i<net.Count && more>0;i++) // It digs crabs out of the mud.
                    if(net[i].Stray==0){var f=net[i];f.Stray=1;net[i]=f;more--;}
            }
            if(!towing || floor-Deep>1)Snagged=false;
        }
        // The winch has the cod end aboard. clock: trip tick, from which the fish begin to age.
        internal void Land(Population grounds,int clock)
        {
            foreach(long op in claims)grounds.Close(op,true);
            claims.Clear();
            for(int i=0;i<net.Count;i++){var f=net[i];f.Air=clock;net[i]=f;}
            Landed=net.Count>0;Pace=0;
        }
        void Untie(int tick)
        {
            Renew();
            Open=true;opened=tick;List(); // The slots have changed, and a throw names one of them.
        }
        void Renew()
        {
            // A bed never reuses a slot, so each bag gets a new one. Fish left from the last bag keep their places.
            var old=bed;var kept=deck.ToArray();
            bed=new Bed();deck.Clear();bags++;
            for(int i=0;i<kept.Length;i++)
            {
                var f=old.At(i);
                if(kept[i].Gone)continue;
                if(f.State==Phase.Falling)hopper.Add(kept[i]);
                else Spill(kept[i],f.Center,F.Zero,MathF.Atan2(f.B.X-f.A.X,f.B.Y-f.A.Y));
            }
        }
        void Spill(Catch fish,F at,F speed,float yaw)
        {
            if(!bed.TrySpill(new Tag(bags,deck.Count,Origin.Trawl),at,speed,yaw))throw new InvalidOperationException("No place for a fish on deck");
            deck.Add(fish);
        }
        // One tick on deck. packed: called with each box that is ready for the sorting table. clock: trip tick.
        internal void Step(HeronWatch w,Action<FishLot> packed,int clock)
        {
            now=clock;
            if(Open && (w.Tick-opened)%10==1)
                for(int lane=0;lane<7 && net.Count>0;lane++) // Side by side, spaced as in the deck practice.
                {
                    float x=(lane-3)*.233f,jitter=MathF.Sin(deck.Count*31.75f);
                    var next=net[0];next.Spilled=now; // The fish that slides out now.
                    Spill(next,new F(Knot.X+x,mouthZ),new F(x*.72f+jitter*.26f,1.9f+.45f*jitter),jitter*.48f);
                    net.RemoveAt(0);
                }
            Bag=net.Count;Within.Clear();
            for(int i=0;i<Bag && i<Shown && On && !Shrimping && !Landed;i++)Within.Add(((MarketFish)(byte)net[i].Kind,new FishMark(FishMark.Roll(net[i].School,net[i].Index),100)));
            if(Open && Bag==0)Open=Landed=false; // The empty net goes back on the drum.
            var blades=new Blade[2];
            for(int n=0;n<2;n++)
            {
                ref var p=ref Pushers[n];
                if(p.Seat<0)continue;
                var h=w.Crew[p.Seat];
                if(!h.Active || h.Lower || h.Stun>0){PutBack(p.Seat);continue;}
                p.Down=h.Input.Has(Buttons.Reel);
                float turn=MathF.IEEERemainder(h.Yaw*.017453293f-p.Yaw,2*MathF.PI),most=p.Down?.042f:.104f; // Same as in the practice.
                p.Yaw=MathF.IEEERemainder(p.Yaw+Math.Clamp(turn,-most,most),2*MathF.PI);
                var ahead=new F(MathF.Sin(p.Yaw),MathF.Cos(p.Yaw));
                blades[n]=new Blade{Center=new F(h.Pos.X,h.Pos.Z)+ahead*Arm,Along=new F(ahead.Y,-ahead.X),Down=p.Down};
            }
            if(deck.Exists(f=>!f.Gone))
            {
                bed.Solid=Landed;
                // The same slopes that slide crates in the hold.
                bed.Step(new F(-9.81f*MathF.Sin(w.Roll*.017453293f),9.81f*MathF.Sin(w.Pitch*.017453293f)),blades[0],blades[1]);
                for(int i=0;i<deck.Count;i++)
                {
                    var f=deck[i];
                    if(f.Gone || bed.At(i).State!=Phase.Received)continue;
                    hopper.Add(f);f.Gone=true;deck[i]=f;
                }
            }
            Pack(w,packed);
            Table.Step(w,new F(-9.81f*MathF.Sin(w.Roll*.017453293f),9.81f*MathF.Sin(w.Pitch*.017453293f)));
            List();
        }
        void List() // Fills Loose from the bed.
        {
            Loose.Clear();
            for(int i=0;i<deck.Count;i++)
            {
                var f=bed.At(i);
                if(!deck[i].Gone)
                    Loose.Add(new DeckFish{Slot=i,At=f.Center,Yaw=MathF.Atan2(f.B.X-f.A.X,f.B.Y-f.A.Y),Fall=f.FallTicks,Kind=deck[i].Kind,
                        Out=f.FallTicks>0 || deck[i].Spilled==0?DeckFish.Fresh:Math.Min(now-deck[i].Spilled,DeckFish.Fresh),
                        Mark=new FishMark(FishMark.Roll(deck[i].School,deck[i].Index),FishMark.FreshAt(deck[i].Air,-1,now))});
            }
        }
        // A fish swung aboard with a pole joins the ones on deck. at, speed, yaw: as in the bed. clock: trip tick.
        internal void Swing(int school,int index,F at,F speed,float yaw,int clock)
        {
            if(bags==0 || deck.Count==SpillBed.Capacity)Renew(); // The bed takes no fish before its first bag.
            Spill(new Catch{School=school,Index=index,Kind=PoleRig.Skipjack,Air=clock},at,speed,yaw);
        }
        // Fish that still fit into the box this school has started, 0 when it has none.
        internal int Gap(int school)=>-(deck.FindAll(f=>!f.Gone && f.School==school).Count+hopper.FindAll(f=>f.School==school).Count)&HeronShip.PerBox-1;
        // Four fish of one school make a box. The last ones of a school go in a part box.
        void Pack(HeronWatch w,Action<FishLot> packed)
        {
            for(int i=0;i<hopper.Count;)
            {
                int school=hopper[i].School;
                var box=hopper.FindAll(f=>f.School==school);
                if(box.Count<HeronShip.PerBox && (w.Poles?.Expects(school)==true || deck.Exists(f=>!f.Gone && f.School==school) || Landed && net.Exists(f=>f.School==school)))
                {i++;continue;} // More of them are still to come.
                var lot=new FishLot{School=school,Kind=box[0].Kind,Air=box[0].Air,Ice=-1};
                for(int n=0;n<box.Count && n<HeronShip.PerBox;n++)
                {
                    lot.Fish|=1u<<box[n].Index;lot.Air=Math.Min(lot.Air,box[n].Air); // The oldest fish sets the age.
                    if(box[n].Stray==1)lot.Crabs++;else if(box[n].Stray==2)lot.Strays++;
                    hopper.Remove(box[n]);
                }
                packed(lot);i=0;
            }
        }

        // The deck the fish slide on: every fitting of HeronHull that stands on it, and the barred hatch.
        sealed class Bed : SpillBed
        {
            const float fore=10.4f;             // The fish stay aft of the wheelhouse steps.
            public bool Solid;                  // The cod end lies on deck.
            struct Wall{public float L,R,A,B;}  // Left, right, aft and forward edges, model metres.
            static Wall Edge(Block b)=>new Wall{L=b.Centre.X-b.Size.X/2,R=b.Centre.X+b.Size.X/2,
                A=b.Centre.Z-b.Size.Z/2+HeronHull.Mid,B=b.Centre.Z+b.Size.Z/2+HeronHull.Mid};
            static readonly Wall bag=Edge(HeronHull.CodEnd);
            static readonly Wall[] walls=Build();
            static Wall[] Build()
            {
                var all=new List<Wall>();
                foreach(var b in HeronHull.Blocks)
                    if(b.Centre.Y+b.Size.Y/2>.1f && b.Centre.Z-b.Size.Z/2+HeronHull.Mid<fore)all.Add(Edge(b));
                // Kick boards close the two pockets to port, where no blade could get behind a fish.
                all.Add(new Wall{L=-3.4f,R=-1.03f,A=2.35f,B=4.41f});
                all.Add(new Wall{L=-3.4f,R=-1.72f,A=8.9f,B=fore+.2f});
                return all.ToArray();
            }
            protected override bool Fits(F p)=>MathF.Abs(p.X)<3.3f && p.Y>0 && p.Y<fore;
            protected override bool Over(F p)=>MathF.Abs(p.X)<HatchHalf && p.Y>HatchAft && p.Y<HatchFore;
            static void Leave(ref F p,Wall w) // Out through the nearest side.
            {
                float l=p.X-w.L+Radius,r=w.R+Radius-p.X,a=p.Y-w.A+Radius,b=w.B+Radius-p.Y;
                if(l<=0 || r<=0 || a<=0 || b<=0)return;
                float least=MathF.Min(MathF.Min(l,r),MathF.Min(a,b));
                if(least==b)p.Y+=b;else if(least==l)p.X-=l;else if(least==r)p.X+=r;else p.Y-=a;
            }
            protected override void Hold(ref F p)
            {
                foreach(var wall in walls)Leave(ref p,wall);
                if(Solid)Leave(ref p,bag);
                p.X=Math.Clamp(p.X,-3.26f+Radius,3.26f-Radius);p.Y=Math.Clamp(p.Y,.11f+Radius,fore-Radius);
            }
        }

        // ---- Packet: 21 bytes, 9 for each loose fish, 2 for each on the bench, 3 for each one drawn in the net, and the sorting table. ----
        internal void Write(BinaryWriter w)
        {
            w.Write((byte)((On?1:0)|(Landed?2:0)|(Open?4:0)|(Shut?8:0)|(Blocked?16:0)|(Shrimping?32:0)|(Snagged?64:0)|(taut?128:0)));w.Write((byte)Bag);
            w.Write((byte)MathF.Round(Math.Clamp(Deep*4,0,255)));
            w.Write(Mouth.X);w.Write(Mouth.Z);
            foreach(var p in Pushers){w.Write((sbyte)(p.Down?p.Seat+8:p.Seat));w.Write((short)MathF.Round(p.Yaw*10000));}
            w.Write((byte)Loose.Count);
            foreach(var f in Loose)
            {
                w.Write((byte)f.Slot);w.Write((short)MathF.Round(f.At.X*1000));w.Write((short)MathF.Round(f.At.Y*1000));
                int time=f.Fall>0?f.Fall:f.Out<DeckFish.Fresh?SpillBed.DropTicks+1+f.Out/4:0; // Five bits: a fall ends after 18 ticks, and the numbers above that are a fresh fish, in steps of 4 ticks.
                w.Write((short)MathF.Round(f.Yaw*10000));w.Write((byte)(time|(f.Kind==StockKind.Herring?32:f.Kind==ShrimpGround.Kind?64:f.Kind==StockKind.Pollock?96:f.Kind==PoleRig.Skipjack?128:0)));
                w.Write(f.Mark.Bits);
            }
            w.Write((byte)BenchKind);w.Write((byte)Bench.Count);
            foreach(var m in Bench)w.Write(m.Bits);
            w.Write((byte)Within.Count);
            foreach(var f in Within){w.Write((byte)f.Kind);w.Write(f.Mark.Bits);}
            Table.Write(w);
        }
        // Throws InvalidDataException or EndOfStreamException when the packet is damaged.
        internal static HeronTrawl Read(BinaryReader r)
        {
            int flags=r.ReadByte();
            var t=new HeronTrawl{On=(flags&1)!=0,Landed=(flags&2)!=0,Open=(flags&4)!=0,Blocked=(flags&16)!=0,Shrimping=(flags&32)!=0,Snagged=(flags&64)!=0,taut=(flags&128)!=0,
                Pace=(flags&8)!=0?0:MinPace,Bag=r.ReadByte(),Deep=r.ReadByte()*.25f};
            t.Mouth=new V(r.ReadSingle(),0,r.ReadSingle());
            for(int n=0;n<2;n++)
            {
                int seat=r.ReadSByte();
                bool down=seat>=8;
                if(seat<-1 || seat>13 || seat==6 || seat==7)throw new InvalidDataException();
                t.Pushers[n]=new Pusher{Seat=down?seat-8:seat,Down=down,Yaw=r.ReadInt16()*.0001f};
            }
            for(int n=r.ReadByte();n>0;n--)
            {
                var f=new DeckFish{Slot=r.ReadByte(),At=new F(r.ReadInt16()*.001f,r.ReadInt16()*.001f),Yaw=r.ReadInt16()*.0001f};
                int tail=r.ReadByte();f.Mark=new FishMark(r.ReadUInt16());
                int time=tail&31;         // See Write.
                f.Fall=time<=SpillBed.DropTicks?time:0;f.Out=time>SpillBed.DropTicks?(time-SpillBed.DropTicks-1)*4:DeckFish.Fresh;f.Kind=(tail>>5) switch{0=>StockKind.Mackerel,1=>StockKind.Herring,2=>ShrimpGround.Kind,4=>PoleRig.Skipjack,_=>StockKind.Pollock};
                if(tail>159)throw new InvalidDataException();
                if(f.Slot>=SpillBed.Capacity)throw new InvalidDataException();
                t.Loose.Add(f);
            }
            t.BenchKind=(MarketFish)r.ReadByte();
            for(int n=r.ReadByte();n>0;n--)t.Bench.Add(new FishMark(r.ReadUInt16()));
            int inside=r.ReadByte();            // Fish drawn in the net.
            if(inside>Shown)throw new InvalidDataException();
            for(;inside>0;inside--)
            {
                var kind=(MarketFish)r.ReadByte();
                if(kind!=MarketFish.Mackerel && kind!=MarketFish.Herring && kind!=MarketFish.Pollock && kind!=MarketFish.Salmon && kind!=(MarketFish)(byte)PoleRig.Nehu)throw new InvalidDataException();
                t.Within.Add((kind,new FishMark(r.ReadUInt16())));
            }
            t.Table.Read(r);
            return t;
        }
    }
}
