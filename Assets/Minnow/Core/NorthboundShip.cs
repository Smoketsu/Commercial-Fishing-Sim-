using System;
using System.IO;
using Minnow.Pots;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // King crab grounds inside a day's run. Public habitat, like the cod and herring grounds.
    // shortcut: every region with crab has exactly three, because pots and packets number them. Give a pot its region before that changes.
    public readonly struct CrabGround
    {
        public readonly string Name; // Shown on the pot readout.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Keepers on the ground each new day. Trial value.
        internal CrabGround(string name,float x,float z,int stock){Name=name;Point=new V(x,0,z);Stock=stock;}
        public const float Radius=45; // A pot this close to the middle fishes at the full rate, metres.
        internal static readonly CrabGround[] Gull={
            new CrabGround("South shelf",160,-300,480),
            new CrabGround("East hole",390,60,640),
            new CrabGround("Blue reach",560,250,800)};
        public static CrabGround[] All=>Region.Crab??Gull; // In the region the game is in.
        public static bool Here=>Region.Now.Id==RegionId.GullInlet || Region.Crab!=null; // The grounds are in the water she sails.
        public static int Nearest(V p) // Index into All. p: world position.
        {
            int best=0;
            for(int i=1;i<All.Length;i++)if(Inlet.Range(p,All[i].Point)<Inlet.Range(p,All[best].Point))best=i;
            return best;
        }
    }

    public enum CrabPotState : byte { Aboard, Rail, Down }
    public struct CrabPot
    {
        public CrabPotState State;
        public V Point;         // Buoy in the world while the pot is down.
        public int Since;       // Trip clock when it reached the bottom.
        public byte Ground;     // Crab ground it stands on plus 1, 0 on poor bottom.
        public bool Bait;       // A jar of bait hangs in it. It fills NorthboundShip.BaitRate times as fast until it is landed again.
    }

    public enum BasketPlace : byte { None, Hands, Deck, Receiver, Well }
    // Up to 80 crab that stay together from the sorting table to the sale.
    public struct Basket
    {
        public BasketPlace Place;
        public byte Where;      // Crew slot in hands, place 0-15 in the wells, otherwise 0. Place n is in well n%4.
        public byte Count;      // Crab in it.
        public bool Latched;    // Locked onto its water port. Only a latched basket gets water.
        public bool Booked;     // In the company's books. It stays in its well until the sale.
        public bool Marked;     // The books know that it lost its grade.
        public bool Clock;      // Has been in a well, so its water clock runs.
        public V Point;         // Feet height deck position while it stands on deck.
        public int Id;          // Counts up from 1 each trip.
        public int Air;         // Trip clock when the crab was sorted.
        public int Debt,LostAt; // See CrabWater.Step.
    }

    // What E does at each working place of the Northbound.
    public enum CrabJob : byte { None, Launch, Recover, Lead, Sort, Lower, Take, Seat, Latch, Pickup, Clear, Power, Ladder, Jar, Climb }

    // The Northbound's working deck in the main game. CrabHaulHost moves the pot over the rail exactly as in the
    // practice scene. This class adds what the main game needs: many pots, soak time, crab, live wells and power.
    // Only the host changes it. Guests read CrabPacket.
    public sealed class NorthboundShip
    {
        public const int PotCount=4;          // Pots aboard at the start of a day. Trial value.
        public const int Wells=4;             // Live wells, from the design.
        public const int Baskets=CommercialHold.LiveSlots; // Room for baskets: four side by side on the floor of each well. More than a day has time for.
        public const int PerBasket=CommercialHold.LiveCount; // Crab in a full pot, and in the basket they are packed in. The design had 20.
        // The crab of the water she sails. Gull Inlet has Jonah crab, as the coast of Maine does. King crab live off Alaska.
        public static MarketFish Kind=>Region.Now.Id==RegionId.GullInlet?MarketFish.JonahCrab:MarketFish.KingCrab;
        // One crab. King crab: from the design's 100 kg for 20. Jonah crab: a male big enough to keep weighs 1 to 2 pounds.
        public static int CrabGrams=>Kind==MarketFish.JonahCrab?600:5000;
        public const int SoakTicks=4*60*50;   // A pot on a crab ground is full after four minutes. Trial value.
        public const float BaitRate=1.5f;     // A pot with bait fills this many times faster: 2 minutes 40 seconds on a crab ground. Trial value.
        public const int PoorBottom=5;        // Away from the grounds a pot fills this many times slower. Trial value.
        public const float BuoyReach=12;      // The hook reaches a buoy this close to the launcher, metres.
        public const float WorkSpeed=1.6f;    // Pots are worked below this speed through the water, m/s (3 knots).
        public const int PowerUnits=10;       // What the generator carries, from the design.
        public const int TankUnits=2,WinchUnits=2,PumpUnits=2; // Loads, as in the live tank practice. Icing heat adds two.
        const int missTicks=1000;             // A pot that is not on the table 20 seconds after it left the water is lifted again.
        const int cycleLimit=int.MaxValue;    // A pot waits at the rail for as long as the crew needs.

        public readonly CrabPot[] Pots=new CrabPot[PotCount];
        public readonly Basket[] Live=new Basket[Baskets];
        public readonly int[] Stock=new int[CrabGround.All.Length]; // Keepers left on each ground. Host only: a guest's copy is always full.
        public int Rail {get;private set;}=-1;        // Pot on the launcher or its line, -1 when the rail is clear.
        public int Table {get;private set;}           // Keepers waiting on the sorting table.
        public readonly CrabTable Back=new CrabTable(); // Small crab and females among them. They go over the side before the keepers can be packed.
        public readonly BaitBench Bench=new BaitBench(); // Where the crew chops bait. Nobody has to: a pot without any works as it always did.
        public int Jars {get;private set;}           // Full jars of bait on the bench.
        int carry;                                   // One bit for each crew slot that has a jar.
        public int Inside {get;private set;}=-1;     // Crew slot of whoever is in the pot at the rail, or -1.
        public float Hang {get;private set;}         // How far they are with hanging the bait, 0 to 1.
        int entered;                                 // Trip clock when they climbed in. Host only.
        public float Haul=1;                         // What the winch's speed is multiplied by, see Refit.
        public bool Power {get;private set;}=true;    // Winch and tank pump have electricity.
        public bool Blocked {get;private set;}        // The return pipe of the live wells is blocked.
        public bool Winding {get;private set;}        // The winch pulled during the last tick.
        public bool TooFast {get;private set;}        // The pot waits until the boat slows down.
        public int Units {get;private set;}           // Power drawn now, of PowerUnits.
        public int Revision {get;private set;}        // Rises with every change that is not plain motion.
        public CrabHaulHost.Pose Pose {get;private set;} // The pot at the rail, in the frame of the practice scene.
        public bool Flow=>Power && !Blocked;          // Water moves through the wells.
        public int BuoyRange {get;private set;}=-1;   // Metres from the launcher to the pot in the water that is best lifted next, -1 when none.
        public int BuoyBearing {get;private set;}     // Compass bearing to it, degrees.
        public int BuoyCrab {get;private set;}        // Crab in that pot now.
        public bool BuoyDone {get;private set;}       // Waiting brings no more: it is full, or holds all that its ground has left. Host only.
        readonly CrabHaulHost[] hosts=new CrabHaulHost[PotCount]; // Rail motion of each pot, null while it is stowed.
        readonly int[] seats=new int[PotCount*2];     // Seat leases for winch and guide of each pot.
        int water;                                    // Ticks during which at least one basket had water.
        int sequence,lastBasket,cycles;               // Count up, so inputs, baskets and pot cycles stay distinct.
        int landing;                                  // Crab in the pot on its way up.
        public bool Laden=>landing>0;                 // There are any. Guests know only this, not how many.

        public NorthboundShip(){for(int i=0;i<Stock.Length;i++)Stock[i]=CrabGround.All[i].Stock;}
        // Ticks of running water until the return pipe blocks, once a trip: one to three minutes. Trial value.
        public static int BlockAt(int seed)=>3000+(int)(unchecked((uint)(seed*7919))%6000);

        static bool Near(V a,V b,float reach)=>V.DistanceSquared(a,b)<=reach*reach;
        public int Held(int seat)=>At(BasketPlace.Hands,seat); // Basket carried by a crew slot, or -1.
        public bool Jar(int seat)=>(carry>>seat&1)!=0; // That crew slot has a jar of bait.
        public bool Loaded(int seat)=>Held(seat)>=0 || Jar(seat); // Both hands are full.
        public bool AnyJar=>carry!=0;
        // A pot stands on the launcher and has not begun to slide, so people can climb in and out.
        public bool Open=>Rail>=0 && Pose.Phase is SetPhase.Ready or SetPhase.Tilting;
        public int InWell(int place)=>At(BasketPlace.Well,place); // place: 0 to 15, see Basket.Where.
        int At(BasketPlace place,int where){for(int i=0;i<Baskets;i++)if(Live[i].Place==place && Live[i].Where==where)return i;return -1;} // A loop, because prompts ask many times a frame.
        int Free=>Array.FindIndex(Live,b=>b.Place==BasketPlace.None);
        public bool Full=>Free<0;
        int Stowed=>Array.FindIndex(Pots,p=>p.State==CrabPotState.Aboard);

        // Crab in a pot after soaking until clock, before the stock of its ground is counted.
        static int Soaked(in CrabPot p,int clock)=>
            Math.Min(PerBasket,(int)((clock-p.Since)*(p.Bait?BaitRate:1)*PerBasket/(SoakTicks*(p.Ground==0?PoorBottom:1))));
        int Crab(in CrabPot p,int clock)=>Math.Min(Soaked(p,clock),p.Ground==0?PerBasket:Stock[p.Ground-1]);
        // Crab on a ground that the pots standing there leave over. 0 or less: another pot would catch nothing. ground: index into CrabGround.All. Host only.
        public int Spare(int ground)
        {
            int left=Stock[ground];
            foreach(var p in Pots)if(p.State==CrabPotState.Down && p.Ground==ground+1)left-=PerBasket;
            return left;
        }

        // The pot in the water worth lifting next, or -1: the fullest, and the closest of equals.
        // hull: the boat now. clock: trip clock. reach: how far from the launcher to look, metres.
        int Buoy(Frame hull,int clock,float reach=BuoyReach)
        {
            int best=-1,most=0;float near=0;V rail=hull.World(NorthboundHull.Launcher); // Best pot so far, its crab and its distance.
            for(int i=0;i<PotCount;i++)
            {
                if(Pots[i].State!=CrabPotState.Down)continue;
                float d=Inlet.Range(Pots[i].Point,rail);int crab=Crab(Pots[i],clock);
                if(d>reach || best>=0 && (crab<most || crab==most && d>=near))continue;
                best=i;most=crab;near=d;
            }
            return best;
        }

        // What E does for crew slot seat with feet at this deck position. arg: basket, or place in the wells, it applies to.
        // buoy: a buoy is in reach. red: the engine is overheated. The host and the prompt both ask here.
        public CrabJob Context(int seat,V feet,bool buoy,bool red,out int arg)
        {
            arg=-1;
            int held=Held(seat);
            if(held>=0)
            {
                for(int w=0;w<Baskets;w++)
                    if(InWell(w)<0 && Near(feet,NorthboundHull.Well(w%Wells),1)){arg=w;return CrabJob.Seat;}
                return Near(feet,NorthboundHull.Intake,1.1f) && At(BasketPlace.Receiver,0)<0?CrabJob.Lower:CrabJob.None;
            }
            if(Jar(seat))return Open && !Pots[Rail].Bait && Inside<0 && Near(feet,NorthboundHull.Sorting,1.3f)?CrabJob.Climb:CrabJob.None;
            for(int l=0;l<4;l++)if(Near(feet,NorthboundHull.Ladders[l],.8f)){arg=l;return CrabJob.Ladder;}
            if(At(BasketPlace.Receiver,0)>=0 && Near(feet,NorthboundHull.Receiver,1.2f))return CrabJob.Take;
            if(Blocked && Near(feet,NorthboundHull.Valve,.8f))return CrabJob.Clear;
            for(int w=0;w<Baskets;w++)
            {
                int b=InWell(w);
                if(b>=0 && !Live[b].Latched && Near(feet,NorthboundHull.Well(w%Wells),1)){arg=w;return CrabJob.Latch;}
            }
            if(!Power && !red && Near(feet,NorthboundHull.Service,1.1f))return CrabJob.Power;
            bool guide=Near(feet,NorthboundHull.Guide,1.1f),pots=guide || Near(feet,NorthboundHull.Brake,1.1f); // At the pot controls.
            // A dropped basket comes after what one press settles and before what would hide it for good: bait, the next pot and the crab on the table.
            for(int i=0;i<Baskets && (Rail<0 || !pots);i++)
                if(Live[i].Place==BasketPlace.Deck && Near(feet,Live[i].Point,1.2f)){arg=i;return CrabJob.Pickup;}
            if(Jars>0 && BaitBench.At(feet))return CrabJob.Jar;
            if(pots)
            {
                if(Rail>=0)return guide && (Pose.Phase==SetPhase.Feeding || Pose.Phase==SetPhase.Landing && Pose.Seated)?CrabJob.Lead:CrabJob.None;
                if(buoy && Table==0)return Full?CrabJob.None:CrabJob.Recover; // Another catch would stay on the table for good.
                return Stowed>=0?CrabJob.Launch:CrabJob.None;
            }
            return Table>0 && Back.Count==0 && !Full && Near(feet,NorthboundHull.Sorting,1.3f)?CrabJob.Sort:CrabJob.None;
        }

        // One press by crew slot seat. expected: the job the player saw. clock: trip clock in ticks.
        // moved: where the press puts the feet, for a ladder. False when nothing happened.
        internal bool Use(int seat,V feet,CrabJob expected,Frame hull,bool red,int clock,out V moved)
        {
            moved=feet;
            int buoy=Buoy(hull,clock);
            if(expected==CrabJob.None || Context(seat,feet,buoy>=0,red,out int arg)!=expected)return false;
            switch(expected)
            {
                case CrabJob.Launch:
                    Rail=Stowed;Begin(Rail);Pots[Rail].State=CrabPotState.Rail;landing=0;
                    break;
                case CrabJob.Recover:
                    Rail=buoy;landing=Crab(Pots[Rail],clock);
                    if(Pots[Rail].Ground!=0)Stock[Pots[Rail].Ground-1]-=landing;
                    Pots[Rail].State=CrabPotState.Rail;Pose=hosts[Rail].Read();
                    break;
                case CrabJob.Lead:lead=true;break;
                case CrabJob.Sort:
                    int free=Free;
                    Live[free]=new Basket{Place=BasketPlace.Hands,Where=(byte)seat,Count=(byte)Table,Id=++lastBasket,Air=clock};
                    Table=0;break;
                case CrabJob.Lower:Put(Held(seat),BasketPlace.Receiver,0);break;
                case CrabJob.Take:Put(At(BasketPlace.Receiver,0),BasketPlace.Hands,seat);break;
                case CrabJob.Pickup:Put(arg,BasketPlace.Hands,seat);break;
                case CrabJob.Seat:
                    int b=Held(seat);
                    Put(b,BasketPlace.Well,arg);Live[b].Clock=true;break;
                case CrabJob.Latch:Live[InWell(arg)].Latched=true;break;
                case CrabJob.Clear:Blocked=false;break;
                case CrabJob.Power:Power=true;break;
                case CrabJob.Ladder:moved=NorthboundHull.Ladders[arg^1];break;
                case CrabJob.Jar:Jars--;carry|=1<<seat;break;
                case CrabJob.Climb:Inside=seat;Hang=0;entered=clock;break;
            }
            Revision++;return true;
        }
        bool lead; // The guide pressed E: lead the line into the hauler, or shut the table latch.
        void Put(int basket,BasketPlace place,int where){Live[basket].Place=place;Live[basket].Where=(byte)where;}
        void Begin(int pot)
        {
            var h=hosts[pot]=new CrabHaulHost(++cycles,false,true,cycleLimit);
            seats[pot*2]=h.Claim(PotStation.Brake,1,cycles,true);seats[pot*2+1]=h.Claim(PotStation.Guide,2,cycles,true);
            Pose=h.Read();
        }
        // Whether whoever is in the pot can climb out now. Not once it slides, unless a boat that is too fast holds it there.
        internal bool LetOut(int clock)
        {
            if(!Open && !TooFast || clock-entered<InPot.Rest)return false;
            Out(false);return true;
        }
        // Nobody is in the pot any more. lost: they went down with it, and so did the jar they still had.
        internal void Out(bool lost)
        {
            if(lost)carry&=~(1<<Inside);
            Inside=-1;Hang=0;Revision++;
        }
        // Crew slot seat puts the basket down at feet, or the jar back on the bench. Used by G, falls and players who leave.
        // shortcut: a dropped jar stands on the bench again at once, draw it on the deck when somebody misses it
        internal void Drop(int seat,V feet)
        {
            if(Jar(seat)){carry&=~(1<<seat);Jars++;Revision++;return;}
            int b=Held(seat);
            if(b<0)return;
            Put(b,BasketPlace.Deck,0);Live[b].Point=feet;Revision++;
        }

        // One 50 Hz tick after the crew has moved. crew, inputs: by slot. pumping: the bilge pump runs.
        // red: the engine is overheated. clock: trip clock. seed: of this trip. tote, ring: ids of whoever has the tote and the life ring.
        internal void Step(Sailor[] crew,Command[] inputs,Frame hull,bool pumping,bool red,int clock,int seed,ulong tote=0,ulong ring=0)
        {
            if(red && Power){Power=false;Revision++;}
            Back.Step(crew,inputs,tote,ring,hull);
            int ready=Jars;for(int i=0;i<6;i++)if(Jar(i))ready++; // Jars on the bench and in hands.
            if(Bench.Step(crew,inputs,ready,tote,ring)){Jars++;Revision++;}
            StepHook(crew,inputs,clock);
            StepRail(crew,inputs,hull,clock);
            Units=(Power?TankUnits+(Winding?WinchUnits:0):0)+(pumping?PumpUnits:0);
            bool any=false;
            for(int i=0;i<Baskets;i++)
            {
                ref var b=ref Live[i];
                if(!b.Clock || b.Place==BasketPlace.None)continue;
                bool wet=Flow && b.Latched;any|=wet;
                int lost=b.LostAt;
                CrabWater.Step(ref b.Debt,ref b.LostAt,wet,clock);
                if(b.LostAt!=lost)Revision++;
            }
            if(any && ++water==BlockAt(seed)){Blocked=true;Revision++;}
            Search(hull,clock); // Every tick, so the readout always names the pot that E would lift.
        }
        // Whoever is in the pot ties the bait to the hook while they hold LMB and keep the hook in sight.
        void StepHook(Sailor[] crew,Command[] inputs,int clock)
        {
            if(Inside<0 || Rail<0 || !Jar(Inside) || !inputs[Inside].Has(Buttons.Reel) || !InPot.On(crew[Inside].Yaw,crew[Inside].Pitch,clock,InPot.Aim+InPot.Slack))return;
            Hang+=Motor.Dt/InPot.Time;
            if(Hang<1)return;
            Hang=0;Pots[Rail].Bait=true;carry&=~(1<<Inside);Revision++;
        }
        void StepRail(Sailor[] crew,Command[] inputs,Frame hull,int clock)
        {
            bool winch=false,pull=false,brakeman=false,guideman=false; // Held controls, and who stands at them.
            for(int pass=0;pass<2;pass++) // First see who stands where, then read the keys.
                for(int i=0;i<crew.Length;i++)
                {
                    var s=crew[i];
                    if(s.Id==0 || s.Mode!=Mode.Deck || s.Partner!=0 || s.Hands==HandPose.Crate)continue;
                    bool g=Near(s.Pos,NorthboundHull.Guide,1.1f),b=!g && Near(s.Pos,NorthboundHull.Brake,1.1f);
                    if(pass==0){guideman|=g;brakeman|=b;continue;}
                    // One person alone works both controls from either place.
                    if(b || g && !brakeman)winch|=inputs[i].Has(Buttons.Reel);
                    if(g || b && !guideman)pull|=inputs[i].Has(Buttons.Ease);
                }
            Winding=false;TooFast=false;
            if(Rail<0){lead=false;return;}
            TooFast=Fishery.Flat(hull.Velocity).Length()>WorkSpeed;
            if(TooFast)return;
            var h=hosts[Rail];
            winch&=Power;Winding=winch;
            sequence++;
            bool latch=lead && !pull;
            h.Input(PotStation.Brake,1,h.Generation,seats[Rail*2],sequence,true,winch);
            // A refused latch must not stop the cycle, so send the plain input instead.
            if(!h.Input(PotStation.Guide,2,h.Generation,seats[Rail*2+1],sequence,true,pull,latch))
                h.Input(PotStation.Guide,2,h.Generation,seats[Rail*2+1],sequence,true,pull);
            if(latch)lead=false;
            h.Haul=Haul;
            h.Advance();
            var was=Pose.Phase;Pose=h.Read();
            if(Pose.Phase==SetPhase.Landing && !Pose.Seated && Pose.Tick-Pose.TransferAt>missTicks){h.Relift();Pose=h.Read();Revision++;}
            if(Pose.Phase!=was)Revision++;
            if(Pose.Phase==SetPhase.Set && was!=SetPhase.Set && Pose.CastAt<0)
            {
                V at=Fishery.Flat(hull.World(NorthboundHull.Launcher));
                int ground=CrabGround.Nearest(at);
                Pots[Rail]=new CrabPot{State=CrabPotState.Down,Point=at,Since=clock,Bait=Pots[Rail].Bait,
                    Ground=(byte)(CrabGround.Here && Inlet.Range(at,CrabGround.All[ground].Point)<=CrabGround.Radius?ground+1:0)};
                Rail=-1;Search(hull,clock);
            }
            else if(Pose.Phase==SetPhase.Secured)
            {
                Pots[Rail]=default;hosts[Rail]=null;Table=landing;Rail=-1;Back.Load(landing,cycles);
            }
        }
        // Fills the readout: the pot that E would lift here, or the best one to steer to when none is in reach.
        void Search(Frame hull,int clock)
        {
            BuoyRange=-1;BuoyCrab=0;BuoyDone=false;
            int pot=Buoy(hull,clock);
            if(pot<0)pot=Buoy(hull,clock,float.MaxValue);
            if(pot<0)return;
            V to=Pots[pot].Point-hull.World(NorthboundHull.Launcher); // From the launcher to the buoy.
            BuoyRange=(int)Inlet.Range(to,V.Zero);BuoyCrab=Crab(Pots[pot],clock);
            BuoyDone=BuoyCrab>=PerBasket || Pots[pot].Ground!=0 && BuoyCrab>=Stock[Pots[pot].Ground-1];
            BuoyBearing=((int)(MathF.Atan2(to.X,to.Z)*57.29578f)+360)%360;
        }
        // The feet are at the winch controls or the rail.
        public static bool AtPots(V feet)=>Near(feet,NorthboundHull.Guide,1.1f) || Near(feet,NorthboundHull.Brake,1.1f);
        // Tests and the test menu: every pot in the water has soaked for long enough. False when there is none.
        public bool Ripen()
        {
            bool any=false;
            for(int i=0;i<PotCount;i++)
                if(Pots[i].State==CrabPotState.Down){Pots[i].Since-=SoakTicks*PoorBottom;any=true;}
            return any;
        }
        // A buoy is close enough to hook. The clock only decides which one, so any clock does here.
        public bool Hooks(Frame hull)=>Buoy(hull,0)>=0;

        // Books every newly latched basket, and the lost grade of a booked one. commit: changes the company's hold
        // and says whether it accepted. Null in practice, where baskets are only counted.
        public bool Stow(Func<CargoItem[],bool> commit)
        {
            bool changed=false;
            for(int i=0;i<Baskets;i++)
            {
                ref var b=ref Live[i];
                if(b.Place!=BasketPlace.Well || !b.Latched || b.Booked && (b.Marked || b.LostAt==0))continue;
                var crab=new CargoItem[b.Count];
                // Basket numbers count from 1, so they can match the lot or school number of a fish. Nothing fills her
                // boxes yet. Whoever adds that must keep the two kinds of number apart.
                for(int n=0;n<b.Count;n++) // Crab has no school, so its basket number stands in for one.
                    crab[n]=new CargoItem(b.Id,n,b.Id,n,Kind,b.Air,CrabGrams,Custody.Well,
                        CommercialHold.LiveSlot+b.Where,b.LostAt==0?-1:b.LostAt);
                if(commit!=null && !commit(crab))continue;
                b.Booked=true;b.Marked=b.LostAt!=0;Revision++;changed=true;
            }
            return changed;
        }
        public int Booked {get{int n=0;foreach(var b in Live)if(b.Booked)n++;return n;}}

        // Everything a guest needs to draw and prompt, about 650 bytes. epoch: trial, the same number as Snapshot.Epoch.
        public byte[] Write(int epoch,int tick)
        {
            using var data=new MemoryStream();using var w=new BinaryWriter(data);
            void Put(V p){w.Write(p.X);w.Write(p.Y);w.Write(p.Z);}
            w.Write(epoch);w.Write(tick);w.Write(Revision);
            w.Write((sbyte)Rail);w.Write((byte)Table);w.Write((byte)Units);
            w.Write((byte)((Power?1:0)|(Blocked?2:0)|(Winding?4:0)|(TooFast?8:0)|(Laden?16:0)));
            w.Write((short)BuoyRange);w.Write((short)BuoyBearing);w.Write((byte)BuoyCrab);
            foreach(var p in Pots){w.Write((byte)((int)p.State|(p.Bait?4:0)));Put(p.Point);w.Write(p.Since);w.Write(p.Ground);}
            foreach(var b in Live)
            {
                w.Write((byte)b.Place);w.Write(b.Where);w.Write(b.Count);
                w.Write((byte)((b.Latched?1:0)|(b.Booked?2:0)|(b.Clock?4:0)));
                Put(b.Point);w.Write((short)b.Debt);w.Write(b.LostAt);
            }
            var a=Pose;
            foreach(int n in new[]{a.Generation,a.Tick,a.EndTick,a.ReleasedAt,a.ContactAt,a.SetAt,a.CastAt,a.HaulAt,a.TransferAt,a.BrakeTick,a.LowerTick})w.Write(n);
            w.Write((byte)a.Phase);
            w.Write((byte)((a.Clear?1:0)|(a.Power?2:0)|(a.Pulling?4:0)|(a.Braking?8:0)|(a.Seated?16:0)|(a.Secured?32:0)|(a.Paused?64:0)));
            foreach(double x in new[]{a.WaveTime,a.Tilt,a.BuoyS,a.BuoyU,a.BuoyF,a.GaffS,a.GaffU,a.GaffF,a.Feed,a.Gate,a.S,a.U,a.Angle,
                a.EyeS,a.EyeU,a.HookS,a.HookU,a.Paid,a.Tension,a.GuideLoad,a.Roll,a.Heave,a.Immersion})w.Write((float)x);
            w.Write((byte)Jars);w.Write((byte)carry);w.Write((sbyte)Inside);w.Write((byte)(Hang*250));Bench.Write(w);
            Back.Write(w);
            return data.ToArray();
        }
        public const int Bytes=21+PotCount*18+Baskets*22+46+23*4+4+BaitBench.Bytes+2; // Length of a packet with nothing to throw back. Each crab that is adds six.
        // Guest copy of the host's deck. seenEpoch, seenTick: the newest packet already shown. Null when this one is
        // damaged, late or from an earlier trial.
        public static NorthboundShip Read(byte[] data,ref int seenEpoch,ref int seenTick)
        {
            if(data==null || data.Length<Bytes || data.Length>Bytes+6*CrabTable.Most)return null;
            using var r=new BinaryReader(new MemoryStream(data));
            V Point()=>new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            int epoch=r.ReadInt32(),tick=r.ReadInt32();
            if(epoch<seenEpoch || epoch==seenEpoch && tick<=seenTick)return null;
            var s=new NorthboundShip{Revision=r.ReadInt32(),Rail=r.ReadSByte(),Table=r.ReadByte(),Units=r.ReadByte()};
            int f=r.ReadByte();s.Power=(f&1)!=0;s.Blocked=(f&2)!=0;s.Winding=(f&4)!=0;s.TooFast=(f&8)!=0;s.landing=f>>4&1;
            s.BuoyRange=r.ReadInt16();s.BuoyBearing=r.ReadInt16();s.BuoyCrab=r.ReadByte();
            for(int i=0;i<PotCount;i++)
            {
                int state=r.ReadByte();
                s.Pots[i]=new CrabPot{State=(CrabPotState)(state&3),Bait=(state&4)!=0,Point=Point(),Since=r.ReadInt32(),Ground=r.ReadByte()};
                if(s.Pots[i].Ground>CrabGround.All.Length)return null;
            }
            for(int i=0;i<Baskets;i++)
            {
                var b=new Basket{Place=(BasketPlace)r.ReadByte(),Where=r.ReadByte(),Count=r.ReadByte()};
                f=r.ReadByte();b.Latched=(f&1)!=0;b.Booked=(f&2)!=0;b.Clock=(f&4)!=0;
                b.Point=Point();b.Debt=r.ReadInt16();b.LostAt=r.ReadInt32();
                s.Live[i]=b;
                if(b.Place>BasketPlace.Well || b.Where>=(b.Place==BasketPlace.Well?Baskets:6))return null;
            }
            var a=new CrabHaulHost.Pose{Id=CrabHaulHost.PotId,Generation=r.ReadInt32(),Tick=r.ReadInt32(),EndTick=r.ReadInt32(),
                ReleasedAt=r.ReadInt32(),ContactAt=r.ReadInt32(),SetAt=r.ReadInt32(),CastAt=r.ReadInt32(),HaulAt=r.ReadInt32(),
                TransferAt=r.ReadInt32(),BrakeTick=r.ReadInt32(),LowerTick=r.ReadInt32(),Phase=(SetPhase)r.ReadByte()};
            f=r.ReadByte();a.Clear=(f&1)!=0;a.Power=(f&2)!=0;a.Pulling=(f&4)!=0;a.Braking=(f&8)!=0;
            a.Seated=(f&16)!=0;a.Secured=(f&32)!=0;a.Paused=(f&64)!=0;
            a.WaveTime=r.ReadSingle();a.Tilt=r.ReadSingle();a.BuoyS=r.ReadSingle();a.BuoyU=r.ReadSingle();a.BuoyF=r.ReadSingle();
            a.GaffS=r.ReadSingle();a.GaffU=r.ReadSingle();a.GaffF=r.ReadSingle();a.Feed=r.ReadSingle();a.Gate=r.ReadSingle();
            a.S=r.ReadSingle();a.U=r.ReadSingle();a.Angle=r.ReadSingle();a.EyeS=r.ReadSingle();a.EyeU=r.ReadSingle();
            a.HookS=r.ReadSingle();a.HookU=r.ReadSingle();a.Paid=r.ReadSingle();a.Tension=r.ReadSingle();a.GuideLoad=r.ReadSingle();
            a.Roll=r.ReadSingle();a.Heave=r.ReadSingle();a.Immersion=r.ReadSingle();
            s.Pose=a;
            s.Jars=r.ReadByte();s.carry=r.ReadByte();s.Inside=r.ReadSByte();s.Hang=r.ReadByte()/250f;s.Bench.Read(r);
            if(s.Jars>BaitBench.Shelf || s.carry>63 || s.Inside<-1 || s.Inside>5)return null;
            try{s.Back.Read(r);}
            catch(Exception e) when(e is InvalidDataException || e is EndOfStreamException){return null;}
            if(r.BaseStream.Position!=data.Length)return null;
            if(s.Rail<-1 || s.Rail>=PotCount || a.Phase>SetPhase.Secured)return null;
            seenEpoch=epoch;seenTick=tick;
            return s;
        }
    }

    // Words for the Northbound's stations.
    public static class CrabGuide
    {
        // Name of a place in the wells: the well, and which of its four baskets. place: see Basket.Where.
        public static string Spot(int place)=>$"{place%NorthboundShip.Wells+1}{"abcd"[place/NorthboundShip.Wells]}";
        // Prompt for a crew member, or null when no station is in reach. feet: deck position. hooks: a buoy is in reach.
        public static string Hint(NorthboundShip s,int seat,V feet,bool hooks,bool red)
        {
            switch(s.Context(seat,feet,hooks,red,out int arg))
            {
                case CrabJob.Launch:return "E  Put pot on launcher";
                case CrabJob.Recover:return "E  Lift this pot";
                case CrabJob.Lead:return s.Pose.Phase==SetPhase.Feeding?"E  Lead line into hauler":"E  Shut the table latch";
                case CrabJob.Sort:return $"E  Pack {Prices.Count(NorthboundShip.Kind,s.Table)} crab";
                case CrabJob.Lower:return "E  Lower the basket     G  Put down";
                case CrabJob.Take:return "E  Take the basket";
                case CrabJob.Seat:return $"E  Set in well {Spot(arg)}     G  Put down";
                case CrabJob.Latch:return $"E  Latch well {Spot(arg)}";
                case CrabJob.Pickup:return "E  Pick up the basket";
                case CrabJob.Clear:return "E  Clear the return pipe";
                case CrabJob.Power:return "E  Reset breaker";
                case CrabJob.Ladder:return arg%2==0?"E  Climb up":"E  Climb down";
                case CrabJob.Climb:return "E  Climb into the pot     G  Put the jar back";
                case CrabJob.Jar:return "E  Take a jar of bait"+(!s.Bench.Busy?"":s.Bench.Hurt(seat)?"     Watch your fingers":"     LMB  Chop at the marks");
            }
            if(s.Jar(seat))return (!s.Open?"Carry bait to the next pot on the launcher":s.Inside>=0?"Somebody is in the pot already":s.Pots[s.Rail].Bait?"This pot has bait":"Carry the bait to the pot")+"     G  Put the jar back";
            if(s.Held(seat)>=0)
            {
                // The hatch is on deck and the wells are below. Name the one on this player's level.
                bool below=Math.Abs(feet.Y-NorthboundHull.Well(0).Y)<Math.Abs(feet.Y-NorthboundHull.Intake.Y);
                return (below?"Carry to a well with room":"Carry to the intake hatch")+"     G  Put down";
            }
            if(s.Back.Count>0 && CrabTable.At(feet))
                return s.Back.Hurt(seat)?"Pinched   Grab crabs from behind":"Hold LMB  Flick small crab and females overboard";
            if(BaitBench.At(feet) && s.Bench.Busy)return s.Bench.Hurt(seat)?"Watch your fingers":"LMB  Chop each fish at both marks";
            if(NorthboundShip.AtPots(feet))return s.Rail>=0?Rail(s):s.Table>0?"Clear the sorting table first":hooks && s.Full?"The live wells are full":null;
            return null;
        }
        // For whoever is in the pot. seat: their crew slot.
        public static string Inside(NorthboundShip s,int seat)=>!s.Open && !s.TooFast?"Hold your breath":
            (s.Pose.Phase==SetPhase.Tilting?"They are tipping the pot!     ":s.Jar(seat)?$"Hold LMB  Hang the bait on the hook{(s.Hang>0?$"  {s.Hang*100:0}%":"")}     ":"The bait hangs     ")+"E  Climb out";
        // What the pot at the rail needs next.
        public static string Rail(NorthboundShip s)
        {
            if(s.TooFast)return "Slow down to under 3 kn";
            if(!s.Power && s.Pose.Phase!=SetPhase.Set)return "No power. Reset the breaker below";
            switch(s.Pose.Phase)
            {
                case SetPhase.Ready:case SetPhase.Tilting:return s.Inside>=0?"Somebody is in the pot!     Hold LMB + RMB  Tip it anyway":"Hold LMB + RMB  Tip the pot";
                case SetPhase.Rolling:case SetPhase.Released:case SetPhase.Sinking:case SetPhase.Settling:return "Stand clear, pot going down";
                case SetPhase.Set:case SetPhase.Casting:return "Hold RMB  Hook the buoy line";
                case SetPhase.Recovering:return "Hold RMB  Pull in the buoy line";
                case SetPhase.Feeding:return "Lead the line into the hauler";
                case SetPhase.Gate:return "Hauler gate closing";
                case SetPhase.Power:case SetPhase.Hauling:return "Hold LMB  Haul";
                default:return s.Pose.Seated?"Shut the table latch":
                    s.Pose.LowerTick>=0?"Pot coming down on the table":
                    // The brake takes a new press. LMB still held from the haul does nothing.
                    s.Winding && s.Pose.BrakeTick<0?"Let go first     Hold LMB  Brake":
                    s.Pose.BrakeTick>=0?"Release LMB  Lower     RMB  Pull in":
                    "Hold LMB  Brake     RMB  Pull in";
            }
        }
        // What the pot is doing, short enough for the readout at the top right. Rail tells the two people at the stations what to do.
        public static string Pot(NorthboundShip s)=>s.TooFast?"Too fast, slow down":!s.Power && s.Pose.Phase!=SetPhase.Set?"No power":s.Pose.Phase switch{
            SetPhase.Ready or SetPhase.Tilting=>s.Inside>=0?s.Pots[s.Rail].Bait?"Somebody is in it, with bait":"Somebody is in it":s.Pots[s.Rail].Bait?"On the launcher, with bait":"On the launcher",
            SetPhase.Rolling or SetPhase.Released or SetPhase.Sinking or SetPhase.Settling=>"Going down",
            SetPhase.Set=>"Buoy ready to hook",
            SetPhase.Casting or SetPhase.Recovering=>"Catching the buoy line",
            SetPhase.Feeding or SetPhase.Gate=>"Line to the hauler",
            SetPhase.Power or SetPhase.Hauling=>"Coming up",
            _=>s.Pose.Seated?"On the table, not latched":s.Pose.LowerTick>=0?"Coming down on the table":"Swinging to the table"};
        // Warns of the first basket to lose half its price for want of water, or null when all have it. left: whole seconds until then.
        public static string Dry(NorthboundShip s,out int left)
        {
            int ticks=int.MaxValue; // Least time left of any dry basket.
            foreach(var b in s.Live)
                if(b.Place!=BasketPlace.None && b.Clock && b.LostAt==0 && !(b.Latched && s.Flow))ticks=Math.Min(ticks,CrabWater.Limit-b.Debt);
            left=(ticks-1)/50+1;
            return ticks==int.MaxValue?null:$"Crab needs water: half price in {left} s";
        }
        public static string Water(NorthboundShip s)=>!s.Power?"No power":s.Blocked?"Return pipe blocked":"Running";
    }

    public sealed partial class Watch
    {
        // The Northbound's deck machinery, null aboard the other boats.
        public NorthboundShip Crab {get;private set;}
        // Host only. A press on one of the Northbound's own stations. job: what the player's prompt offered.
        // click: rises with every press of this player, so a repeated message does nothing.
        public bool CrabRequest(ulong id,int click,CrabJob job,Frame hull)
        {
            int i=Find(id);
            if(Crab==null || id==0 || i<0 || click<=crabClicks[i])return false;
            ref var s=ref Crew[i];
            bool crate=s.Hands==HandPose.Crate;
            if(s.Mode!=Mode.Deck || s.Partner!=0 || s.Patch!=0 && job!=CrabJob.Ladder && job!=CrabJob.Power ||
                !crate && !CrewRules.Available(s,Box.Owner,Line.User))return false;
            crabClicks[i]=click;
            if(!Crab.Use(i,s.Pos,job,hull,Readings.Red!=0,Fishing.Hold.Clock,out V moved))return false;
            // shortcut: the inside ladders move a person at once, add a climb when there is an animation for it
            if(moved!=s.Pos)s.Board(moved);
            if(job==CrabJob.Climb){s.Board(InPot.Body(Crab.Pose));s.Mode=Mode.InPot;}
            s.Hands=Crab.Loaded(i) && s.Mode==Mode.Deck?HandPose.Crate:HandPose.Idle;
            return true;
        }
        readonly int[] crabClicks=new int[6];
        void DropBasket(ulong id)=>DropBasket(Find(id));
        void DropBasket(int i)
        {
            if(Crab==null || i<0 || !Crab.Loaded(i))return;
            // Someone already over the side drops it where they last stood.
            Crab.Drop(i,Crew[i].Local?Crew[i].Pos:priorFeet[i]);
            if(Crew[i].Hands==HandPose.Crate)Crew[i].Hands=HandPose.Idle;
        }
        void StepCrab(Command[] inputs,Frame hull)
        {
            if(Crab==null)return;
            Crab.Haul=Refit.Haul;
            for(int i=0;i<6;i++) // A basket falls when its carrier is knocked down, grabbed or washed away.
                if(Crab.Loaded(i) && (Crew[i].Mode!=Mode.Deck || Crew[i].Partner!=0) && !(Crab.Inside==i && Crew[i].Mode==Mode.InPot))DropBasket(i);
            if(Crab.Inside>=0 && Crew[Crab.Inside].Mode!=Mode.InPot)Crab.Out(false); // Something took them out of it, such as the kraken.
            for(int i=0;i<6;i++)if(Crew[i].Mode==Mode.InPot && Crab.Inside!=i)Crew[i].Board(NorthboundHull.Sorting);
            Crab.Step(Crew,inputs,hull,Risk.Water.Pump!=0,Readings.Red!=0,Fishing.Hold.Clock,Fishing.TripSeed,Box.Owner,Line.User);
            if(Crab.Inside>=0) // They go where the pot goes, and over the side with it.
            {
                ref var s=ref Crew[Crab.Inside];
                s.Pos=InPot.Body(Crab.Pose);
                if(Crab.Pose.Phase>SetPhase.Released)
                {
                    s.Pos=Motor.OutsideHull(hull.World(s.Pos),hull);s.Velocity=V.Zero;s.Mode=Mode.Swim;s.Revision++; // The pot sinks away from under them.
                    Crab.Out(true);
                }
            }
            for(int i=0;i<6;i++)
                if(Crab.Loaded(i) && Crew[i].Mode==Mode.Deck)Crew[i].Hands=HandPose.Crate;
                else if(Crew[i].Hands==HandPose.Crate)Crew[i].Hands=HandPose.Idle;
        }
    }
}
