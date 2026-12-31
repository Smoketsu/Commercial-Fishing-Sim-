using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Open water where giant bluefin tuna feed by day. Public habitat, like the squid grounds.
    // shortcut: all of them lie in Gull Inlet, give each ground a region before tuna open anywhere else
    public readonly struct TunaGround
    {
        // Same number as MarketFish.Tuna. Not in the StockKind list, because Tools/Operations builds with an older Grounds.cs.
        public const StockKind Kind=(StockKind)11;
        public readonly string Name; // Shown on the job chart and the tuna readout.
        public readonly V Point;     // Middle of the ground, world metres.
        public readonly int Stock;   // Tuna on it each new day, at most 32. Trial value.
        TunaGround(string name,float x,float z,int stock){Name=name;Point=new V(x,0,z);Stock=stock;}
        public const float Width=15;  // Metres the school may wander from the middle.
        public const float Radius=12; // Size of the school, metres.
        public const float Draw=60;   // The slick draws a school from this far off, metres.
        public static readonly TunaGround[] All={ // About 30 m deep, with open water to the east for a long run.
            new TunaGround("Slick edge",500,130,5),
            new TunaGround("Outer ledge",620,-20,5),
            new TunaGround("South ledge",570,-270,5)};
        public static int Nearest(V p) // Index into All. p: world position.
        {
            int best=0;
            for(int i=1;i<All.Length;i++)if(Inlet.Range(p,All[i].Point)<Inlet.Range(p,All[best].Point))best=i;
            return best;
        }
    }

    public sealed partial class Watch
    {
        bool tunaFitted;             // True while the tuna gear is aboard.
        // Returns false on a bigger boat, or when other gear has the rail.
        public bool FitTuna(bool fitted)
        {
            if(fitted && (Deck.Big || NetRig!=null || lineFitted || squidFitted || gillFitted))return false;
            tunaFitted=fitted;return true;
        }
    }

    // Ready: no bait on. Soak: bait out under its balloon. Fish: a tuna is on. Rerig: the line was lost, a new one is being tied.
    public enum RodUse : byte { Ready, Soak, Fish, Rerig }
    // Where the tuna is. Fight: running and resting far from the boat. Circle: under the boat. Side: at the surface alongside.
    // Dart: the harpoon holds it. Gaffed: a gaff holds its head. Roped: tied by the tail. Deck: aboard.
    public enum TunaStage : byte { None, Fight, Circle, Side, Dart, Gaffed, Roped, Deck }
    // What a deckhand can ask for. Winding, the drag, the throw and the pulls are not here: the host reads them from the mouse in Command.
    public enum TunaAct : byte { None, Chunk, Bait, Clear, Rod, Harpoon, Gaff, Rope, Bleed, Haul, Gut, TakeIce, Pack, Drop }

    /// <summary>
    /// Host side of rod fishing for giant bluefin tuna from Tin Minnow. The crew baits the water, hooks one fish, follows it with the boat, brings
    /// it up from under the hull, harpoons, gaffs and ropes it, bleeds it, hauls it aboard and packs it in ice.
    /// Every number marked "trial" is a guess to be tuned by playing. Guide and sources: Docs/Tuna.md.
    /// </summary>
    public sealed class TunaRig
    {
        public const int Limit=3;             // Tuna a boat may keep in a day.
        public const int First=2,Second=5;    // Sockets of the two heavy rods, at the stern corners.
        public const int ChunkGap=75;         // Bait thrown sooner than this after the last does nothing more, ticks. Trial.
        public const float Chunk=.045f;       // What one throw adds to the slick. Trial.
        const float Thin=.006f,Wash=.1f;      // What the slick loses in a second, lying still and under way. Trial.
        public const float Enough=.4f;        // Slick a tuna follows to the baits, 0 to 1. Trial.
        const float Bite=.0006f;              // Chance of a bite in one tick on one bait in a full slick. Trial.
        public const float Calm=1.5f;         // Above this many knots the boat leaves her slick behind.
        public const float Spool=500;         // Line on a reel, metres.
        public const int HotRun=800;          // Length of the first run, ticks. Trial.
        const float Pace=5.5f;                // Speed of a fresh tuna's run, metres a second. Trial.
        const float Wind=1.1f,Slack=3;        // Metres one turn of the handle brings in, and of loose line. Trial.
        const float Tire=.014f;               // Strength a run against the full drag costs in a second. Trial.
        public const float Weak=.35f;         // Below this strength it can be held under the boat.
        public const float Close=16;          // Line left when it gets there, metres.
        public const float Loose=25;          // More loose line than this and the hook works free, metres. Trial.
        public const int CrossTicks=500;      // Time to clear the other line before the fish crosses it, ticks. Trial.
        public const float TurnTicks=300;     // One circle under the boat, ticks. Trial.
        public const int TurnGap=9;           // Fewest ticks between two turns of the handle that count.
        public const int SideTicks=1300;      // How long it stays at the surface, ticks. Trial.
        public const float Aim=.45f;          // A harpoon passing this near its shoulder holds, metres. Trial.
        public const int RetrieveTicks=125;   // Time to pull a missed harpoon back in, ticks.
        const int Alone=400;                  // The one with the gaff may also rope the tail after this long, ticks. A crewmate can at once.
        public const float BleedTicks=3000;   // Time to bleed out lying still, ticks. Towed slowly it takes a third. Trial.
        public const float TowLeast=1,TowMost=6; // Knots between which water runs through the gills.
        public const float HaulKnots=3;       // Above this many knots it cannot be hauled aboard.
        const int KilosAPull=6;               // Kilograms of fish that one pull of one person answers for. Trial.
        public const int Cuts=4,Packs=4;      // Strokes to gut it, and loads of ice to fill and cover it.
        public const int CutGap=30;           // Fewest ticks between two strokes.
        public const int RerigTicks=750;      // Time to tie a new line, 15 seconds. Trial.
        public const int Grade=12000;         // Age that costs one grade in the books, ticks. A fish that did not bleed counts as this much older.
        public const float Mass=70;           // Weight of rods, bait and harpoon in kilograms.
        // Where the bait tub stands, where the harpoon hangs, where a fish lies on deck, and where the crew hauls. Feet are places to stand. Deck metres.
        public static readonly V Tub=new V(-1.95f,0,-1.5f),TubFeet=new V(-1.5f,0,-1.5f),Rack=new V(1.45f,1.25f,.78f),RackFeet=new V(1.01f,0,.25f),
            Bed=new V(0,0,-3.6f),Gate=new V(0,0,-4.7f);
        public static bool IsRod(int n)=>n==First || n==Second;

        public sealed class Rod
        {
            public ulong Owner;               // Who winds it, 0 when it stands alone in its swivel holder.
            public RodUse Use;
            public int Timer;                 // Rerig: ticks left.
        }
        public sealed class Fish
        {
            public int Group,Sample;          // School and place in it. Together its identity.
            public long Lot;                  // Stock claim it was caught under.
            public int Air,Ice=-1;            // Trip ticks when it took the hook and when it was iced. A long fight spoils the meat.
            public TunaStage Stage;
            public int Rod;                   // Socket it hangs on.
            public V At;                      // World place, metres. Hull place once it is alongside.
            public float Deep,Out;            // Its depth, and line out, metres.
            public float Strength=1;          // 1 fresh, 0 spent.
            public float Strain;              // Pull on the line. Above 1 it wears.
            public float Wear;                // 0 new line, 1 it parts.
            public bool Light;                // The drag is eased.
            public int Run,Rest;              // Ticks left of this run, or of this rest.
            public V Way;                     // Direction of the run.
            public float Turn;                // Circle: place on its circle, 0 to 1.
            public int Timer;                 // Side: ticks until it dives. Gaffed: ticks on the gaff.
            public bool Cut;                  // Its gills are cut.
            public float Bled;                // 0 to 1.
            public int Pulls,Guts,Packs;      // Pulls it has come up, strokes made, and loads of ice packed.
            public int Since;                 // Ticks since the bite.
            public int Grams=>Weigh(Group,Sample);
            public int Size=>Grams*FishMark.Steps/240000-FishMark.Usual; // Size number for its price, which goes by its weight here. The usual one weighs 240 kg.
            public int Need=>Grams/1000/KilosAPull; // Pulls that bring it aboard.
            public bool Lifting=>Stage==TunaStage.Circle && Turn>.05f && Turn<.5f; // It swings up toward the rod.
        }

        readonly Watch watch;                 // The boat this gear is on.
        readonly Population day;              // Stock of the current day.
        readonly Rod[] rods={new Rod(),new Rod()}; // Port corner, starboard corner.
        readonly List<Fish> iced=new List<Fish>(); // Packed fish that are not in the books yet.
        readonly Buttons[] keys=new Buttons[6],arm=new Buttons[6]; // Each crew slot's mouse buttons last tick, and the button of their last pull.
        readonly bool[] ice=new bool[6];      // Crew slots carrying a load of ice.
        long operation;                       // Last stock claim number used today.
        int thrown=ChunkGap;                  // Ticks since the last bait went over.
        int wound,cut,idle;                   // Ticks since the last turn of the handle, stroke of the knife and pull on the tail rope.
        Frame hullNow;                        // The boat at the last Step.
        readonly V[] trail=new V[Behind+1];   // Where the fish alongside was in the last ticks, hull metres.
        float jolt;                           // Extra strain from winding against a run.
        public float[] Arms {get;}=new float[6]; // How tired each crew slot's arms are, 0 to 1.
        public Rod At(int n)=>rods[n==First?0:1];
        public Fish Hooked {get;private set;} // The one fish on the gear, or null.
        public int School {get;private set;}  // Index of the school the slick can reach, 0 when there is none.
        public float Slick {get;private set;} // How good the slick is, 0 to 1.
        public ulong Harpooner {get;private set;} // Who holds the harpoon, 0 when nobody does.
        public int Flight {get;private set;}  // Ticks until a missed harpoon is back.
        public ulong Gaffer {get;private set;} // Who holds the gaff.
        public byte Haulers {get;private set;} // One bit for each crew slot on the tail rope.
        public int Boxes {get;private set;}   // Tuna in the books, or counted in practice.
        public int Landed=>Boxes+iced.Count;
        public byte Throws,Hits,Lost,Chunks,Turns; // Counters that only go up, so guests hear each one.
        public bool Carries(int slot)=>ice[slot];
        public bool For(Population grounds)=>ReferenceEquals(day,grounds);
        /// <summary>Whether the day's limit leaves room for another fish.</summary>
        public bool Open=>Landed+(Hooked==null?0:1)<Limit;

        public TunaRig(Watch watch)
        {
            if(watch.Fitted!=RailKit.Tuna)throw new InvalidOperationException("Fit the tuna gear first");
            this.watch=watch;day=watch.Grounds??throw new InvalidOperationException("Start the trip first");
        }
        // Weight in grams, 150 to 330 kg, varied by its place in the school. All are over the legal 185 cm.
        static int Weigh(int group,int sample)=>150000+(int)(unchecked((uint)(group*19349663^(sample+1)*83492791))%180001);
        // Repeatable 0 to 1 value. salt: what it is for.
        float Chance(int salt)
        {
            uint x=unchecked((uint)(day.Seed*73856093^salt*83492791^day.Tick*2654435));
            x^=x>>15;x*=0x2c1b3c6d;x^=x>>12;x*=0x297a2d39;x^=x>>15;
            return (x&0xffffff)/16777216f;
        }
        static V Flat(V p){p.Y=0;return p;}
        static float Side(int n)=>n<3?-1:1;   // -1 port, 1 starboard.
        static bool Near(V a,V b,float reach)=>Flat(a-b).Length()<=reach;
        public const float Abeam=5,Under=.2f; // Metres from the middle of the boat to a fish alongside, and its middle below the surface there. Nearer, the bulwark hides it.
        /// <summary>Where it swims alongside, hull metres. It keeps to the surface, however the boat leans. n: socket of its rod. tick: any steady clock.</summary>
        public static V Alongside(int n,int tick,Frame hull,ISea sea)
        {
            V p=hull.World(new V(Side(n)*Abeam,0,-3+1.6f*MathF.Sin(tick*.014f)));
            p.Y=sea.Height(p)-Under;return hull.Local(p);
        }
        /// <summary>Close enough to the rail to throw over it at a fish on this side, or to gaff, rope and cut it. n: socket of its rod.</summary>
        public static bool AtRail(V at,int n)=>at.X*Side(n)>=1.8f && MathF.Abs(at.Z-Held(n).Z)<1.9f;
        public const int Behind=30;           // How far back a throw may count, ticks: the delay both ways, the wait for the next message and the eased drawing. Trial.
        /// <summary>Metres by which a throw misses the shoulder, at the closest of the places the fish had. A guest throws at what they see, which is late.
        /// places: its middle in the last Behind ticks, hull metres. eye: where it is thrown from, hull metres. look: its direction, length 1.</summary>
        public static float Miss(V[] places,V eye,V look)
        {
            float best=float.MaxValue;
            foreach(var p in places)
            {
                V d=Shoulder(p)-eye;float along=V.Dot(look,d); // Metres to where it passes closest.
                if(along>0 && along<7)best=MathF.Min(best,(d-look*along).Length());
            }
            return best;
        }
        /// <summary>Middle of a fish that comes in tail first, back up, over the stern sill between the ladder's posts. Hull metres.
        /// up: 0 its tail is at the sill, 1 it is aboard. tilt: degrees its nose hangs down.</summary>
        public static V Slide(float up,out float tilt)
        {
            tilt=40*(1-up);
            float a=tilt*.017453293f,past=1.3f-1.9f*up; // Tilt in radians, and metres its middle is still behind the sill.
            return new V(0,.28f,-5.6f)-new V(0,MathF.Sin(a),MathF.Cos(a))*past;
        }
        /// <summary>Where a harpooned or gaffed fish lies, hull metres. The screen floats it at the surface. Nearer, the bulwark hides it.</summary>
        public static V Held(int n)=>new V(Side(n)*4.6f,-1,-3.2f);
        /// <summary>Middle of a fish tied by its tail to the rail, hull metres. It hangs out into the water, back up, where whoever cuts its gills can see it.
        /// n: socket of its rod. nose: the way it points, length 1.</summary>
        public static V Hang(int n,out V nose)
        {
            const float steep=.8f;            // Down from level, radians.
            nose=new V(Side(n)*MathF.Cos(steep),-MathF.Sin(steep),0);
            return new V(Side(n)*2.55f,.8f,-3.2f)+nose*1.2f; // From its tail, just outside the top rail.
        }
        /// <summary>The harpoon belongs here, behind the fin on its side. fish: its middle, hull metres.</summary>
        public static V Shoulder(V fish)=>fish+new V(0,.15f,.35f);
        /// <summary>Metres to raise a pole so that it passes over the top rail and not through it, at most .45. 0 when it does not reach the rail.
        /// at: a point on the pole, hull metres. aim: the way it points, length 1. reach: metres of pole beyond at.</summary>
        public static float Lift(V at,V aim,float reach)
        {
            float gap=2.25f-MathF.Abs(at.X),along=aim.X*MathF.Sign(at.X); // Metres from there out to the rail, and how much of that each metre of pole covers.
            if(gap<0 || along*reach<gap)return 0;
            return Math.Clamp(1.08f-(at.Y+aim.Y*gap/along),0,.45f); // The rail's top is at 1.02 m.
        }
        /// <summary>The way to draw a pole in a crewmate's hands, however far down they look: its point stays over the deck, and it passes over the side
        /// rail, or under the top rail for somebody crouching. It tips, because hands above the shoulders fold the arms. It comes up over the last
        /// half metre, so that it does not jump while they turn. at: beside their shoulder, on the line of the pole, hull metres. Raised for the lowest. aim: the way
        /// they look, length 1. reach: metres from at to the point. low: how far down they crouch, 0 to 1.</summary>
        public static V Shallow(ref V at,V aim,float reach,float low)
        {
            float flat=MathF.Sqrt(aim.X*aim.X+aim.Z*aim.Z);    // How much of the way is level.
            if(flat<1e-3f)return aim;
            float end=at.X+aim.X/flat*reach;                   // Where a level pole ends, metres to starboard.
            float near=Math.Clamp(1-(2.25f-MathF.Abs(end))/.5f,0,1); // 0 half a metre short of the rail on that side, 1 when it gets there.
            float far=near<1?reach:MathF.Min(reach,MathF.Max(.05f,2.25f-at.X*MathF.Sign(end))*flat/MathF.Abs(aim.X)); // Level metres to the rail, or to its end.
            float cap=.64f+.39f*Math.Clamp((at.Z+MathF.Max(0,aim.Z/flat)*reach-1)/6.32f,0,.36f); // Just over the bulwark there, metres. It rises toward the bow, see Loft.Shell.
            // shortcut: .78 m at most, or short arms go up again. Forward of 3.3 m the pole can cut the bulwark's edge by some centimetres.
            float pass=1.08f+(cap-1.08f)*low;                  // Height to pass the side at, metres. The top rail lies from .94 to 1.02 m.
            at.Y+=near*MathF.Max(0,pass-at.Y);
            float down=Math.Clamp((.03f-at.Y)/reach,-.99f,0),deck=down/MathF.Sqrt(1-down*down); // Steepest way with the point .03 m over the plates: per metre of pole, and per level metre.
            float rail=(pass-at.Y)/far;                        // The same with the pole at that height over the rail.
            float least=MathF.Max(deck,deck+(rail-deck)*near); // The steepest that it is drawn.
            return aim.Y>=least*flat?aim:V.Normalize(new V(aim.X/flat,least,aim.Z/flat));
        }
        /// <summary>Whether the line leads across or under the hull. n: socket. to: the fish, hull metres.</summary>
        public static bool Crossed(int n,V to)
        {
            V d=to-Deck.Socket(n);float outboard=d.X*Side(n); // Metres it lies clear of this side.
            return outboard<0 && d.Z>.7f*outboard;
        }
        public static bool AtTub(V at)=>Near(at,TubFeet,1);
        public static bool AtRack(V at)=>Near(at,RackFeet,1.1f);
        public static bool AtGate(V at)=>Near(at,Gate,1.3f);
        public static bool AtBed(V at)=>Near(at,Bed,1.7f);
        /// <summary>Near the rail beside a held fish. Whoever holds the gaff may not go farther. Orders at the fish need AtRail, where it is in view. n: socket of its rod.</summary>
        public static bool AtFish(V at,int n)=>at.X*Side(n)>.9f && MathF.Abs(at.Z-Held(n).Z)<1.9f;

        /// <summary>Call once after every Watch.Tick. hull: the boat now. inputs: the same commands that tick used, by crew slot. sea: the water.</summary>
        public void Step(Frame hull,Command[] inputs,ISea sea)
        {
            hullNow=hull;thrown=Math.Min(thrown+1,ChunkGap);wound++;cut++;idle++;
            if(Flight>0)Flight--;
            jolt=MathF.Max(0,jolt-.6f*Motor.Dt);
            foreach(var r in rods)if(r.Use==RodUse.Rerig && --r.Timer<=0)r.Use=RodUse.Ready;
            for(int i=0;i<6;i++)
            {
                var s=watch.Crew[i];bool free=s.Id!=0 && watch.FreeForLine(i); // Still on deck with both hands.
                Arms[i]=s.Id==0?0:MathF.Max(0,Arms[i]-.04f*Motor.Dt);
                if(!free)ice[i]=false;
                if((Haulers&1<<i)!=0 && (!free || !AtGate(s.Pos) || Hooked?.Stage!=TunaStage.Roped))Haulers&=(byte)~(1<<i);
            }
            Check(rods[0],First);Check(rods[1],Second);
            int slot=watch.Find(Harpooner);
            if(Harpooner!=0 && (slot<0 || !watch.FreeForLine(slot)))Harpooner=0;
            StepSlick(hull);
            if(Hooked!=null)StepFish(hull,sea);
            for(int i=0;i<6;i++)
            {
                var c=inputs[i];
                if(watch.Crew[i].Id==0){keys[i]=0;continue;}
                if(c.Seq==0)continue;         // No packet came. Nothing moved.
                var press=c.Keys&~keys[i];    // Buttons that went down this tick.
                keys[i]=c.Keys;
                if(press!=0)Press(i,press,c);
            }
        }
        // A rod left alone stays in its holder, so letting go never costs the fish. n: its socket.
        void Check(Rod r,int n)
        {
            int slot=watch.Find(r.Owner);
            if(r.Owner!=0 && (slot<0 || !watch.FreeForLine(slot) || !Fishery.Reach(watch.Crew[slot].Pos,n) || r.Use!=RodUse.Fish))r.Owner=0;
        }
        void StepSlick(Frame hull)
        {
            int near=0;float best=TunaGround.Draw; // Closest school in reach, and how far off it is.
            for(int g=1;g<day.Groups.Length;g++)
            {
                if(day.Groups[g].Species!=TunaGround.Kind || day.Groups[g].Available==0)continue;
                float d=Inlet.Range(day.Groups[g].Center,hull.Origin);
                if(d<best){best=d;near=g;}
            }
            School=near;
            bool shy=Harbor.Speed(hull)>Calm || MathF.Abs(watch.Throttle)>Fishery.Quiet; // Under way, or a noisy engine.
            Slick=MathF.Max(0,Slick-(shy?Wash:Thin)*Motor.Dt);
            if(Hooked!=null || !Open || near==0 || shy || Slick<Enough)return;
            for(int k=0;k<2;k++)if(rods[k].Use==RodUse.Soak && Chance(1+k)<Bite*Slick){Take(hull,k==0?First:Second);return;}
        }
        // A tuna takes the bait on the rod at socket n. A circle hook sets itself.
        void Take(Frame hull,int n)
        {
            long lot=++operation;
            uint got=day.Reserve(lot,School,day.Tick,uint.MaxValue,1);
            if(got==0)return;
            int sample=0;while((got&1u<<sample)==0)sample++; // Lowest bit set.
            V back=Flat(hull.Direction(new V(Side(n)*.4f,0,-1)));back/=back.Length(); // Away from the boat, off her corner.
            At(n).Use=RodUse.Fish;wound=0;jolt=0;
            Hooked=new Fish{Group=School,Sample=sample,Lot=lot,Air=watch.Fishing.Hold.Clock,Stage=TunaStage.Fight,Rod=n,
                At=Flat(hull.World(Deck.Socket(n)))+back*18,Deep=8,Out=20,Run=HotRun,Way=back};
        }
        // The hook, the line or the fish is gone.
        void Lose()
        {
            var f=Hooked;var r=At(f.Rod);
            day.Close(f.Lot,false);Hooked=null;Gaffer=0;Haulers=0;Lost++;
            r.Owner=0;r.Use=RodUse.Rerig;r.Timer=RerigTicks;
        }
        // A new direction to run in, away from the boat and never into the shallows. from: from the boat to the fish.
        V Bolt(V at,V from)
        {
            float a=MathF.Atan2(from.X,from.Z)+(Chance(3)-.5f)*1.9f; // Up to 54 degrees to either side.
            V way=default;
            for(int i=0;i<8;i++)
            {
                float b=a+(i%2==0?1:-1)*((i+1)/2)*.7f; // Tried from the middle out.
                way=new V(MathF.Sin(b),0,MathF.Cos(b));
                if(Soundings.Depth(at+way*40)>12)break;
            }
            return way;
        }
        void StepFish(Frame hull,ISea sea)
        {
            var f=Hooked;f.Since++;
            float knots=Harbor.Speed(hull);
            switch(f.Stage)
            {
                case TunaStage.Fight:Fight(f,hull);break;
                case TunaStage.Circle:
                    f.Turn+=1/TurnTicks;if(f.Turn>=1)f.Turn-=1;
                    f.Deep=MathF.Min(f.Deep+.05f*Motor.Dt,Close);
                    f.At=Flat(hull.World(Deck.Socket(f.Rod)));f.Out=f.Deep;
                    f.Strain=(f.Lifting?.45f:.75f)+jolt;
                    if(knots>4){f.Stage=TunaStage.Fight;f.Strength=MathF.Max(f.Strength,Weak+.05f);f.At+=Flat(hull.Direction(new V(Side(f.Rod)*3,0,-12)));f.Out=20;f.Rest=0;f.Run=0;} // Driven off.
                    else if(f.Deep<=1){f.Stage=TunaStage.Side;f.Timer=SideTicks;f.Strain=.3f;f.At=Alongside(f.Rod,day.Tick,hull,sea);Array.Fill(trail,f.At);}
                    break;
                case TunaStage.Side:
                    f.At=trail[day.Tick%trail.Length]=Alongside(f.Rod,day.Tick,hull,sea);
                    if(--f.Timer<=0 || knots>4){f.Stage=TunaStage.Circle;f.Deep=7;f.Turn=.5f;} // It dives again.
                    break;
                case TunaStage.Dart:f.At=Held(f.Rod);break;
                case TunaStage.Gaffed:
                    f.Timer++;int g=watch.Find(Gaffer);
                    if(g<0 || !watch.FreeForLine(g) || !AtFish(watch.Crew[g].Pos,f.Rod)){Gaffer=0;f.Stage=TunaStage.Dart;} // The harpoon still holds.
                    break;
                case TunaStage.Roped:
                    if(f.Cut && f.Pulls==0)f.Bled=MathF.Min(1,f.Bled+(knots>=TowLeast && knots<=TowMost?3:1)/BleedTicks);
                    if(f.Pulls>0 && idle>75 && idle%25==0)f.Pulls--; // It slides back when nobody pulls.
                    break;
            }
            if(Hooked==null || f.Stage>TunaStage.Side)return;
            var other=At(f.Rod==First?Second:First); // The line that is in the way.
            float wear=MathF.Max(0,f.Strain-1)*.12f; // Share of the line's life lost in a second.
            if(other.Use==RodUse.Soak && f.Since>CrossTicks)wear+=.03f;
            if(f.Stage==TunaStage.Fight)
            {
                V to=hull.Local(f.At);
                if(f.Out>Close+4 && Crossed(f.Rod,to))wear+=.035f;
                if(Loosened(f,hull)>Loose)wear+=.05f;
            }
            f.Wear+=wear*Motor.Dt;
            if(f.Wear>=1 || f.Out>=Spool)Lose();
        }
        // From the rod to the fish, metres.
        static float Reach(Fish f,Frame hull){float flat=Flat(f.At-hull.World(Deck.Socket(f.Rod))).Length();return MathF.Sqrt(flat*flat+f.Deep*f.Deep);}
        static float Loosened(Fish f,Frame hull)=>f.Out-Reach(f,hull); // Loose line, metres.
        void Fight(Fish f,Frame hull)
        {
            V from=Flat(f.At-hull.World(Deck.Socket(f.Rod)));
            from=from.Length()<.1f?hull.Direction(-V.UnitZ):V.Normalize(from);
            if(f.Run>0)
            {
                if(f.Run%100==0 && Soundings.Depth(f.At+f.Way*40)<=12)f.Way=Bolt(f.At,from);
                f.Run--;f.At+=f.Way*(Pace*(f.Light?1.25f:1)*(.45f+.55f*f.Strength)*Motor.Dt);
                f.Strength=MathF.Max(.05f,f.Strength-(f.Light?.35f:1)*Tire*Motor.Dt);
                f.Deep+=Math.Clamp(12-f.Deep,-Motor.Dt,Motor.Dt);
                if(f.Run==0)f.Rest=350+(int)(400*(1-f.Strength)); // The more tired, the longer it rests.
            }
            else if(--f.Rest<=0){f.Way=Bolt(f.At,from);f.Run=250+(int)(400*f.Strength);}
            else f.At+=new V(from.Z,0,-from.X)*(.9f*Side(f.Rod)*Motor.Dt); // It drifts round toward the bow, so the captain has to turn with it.
            float far=Reach(f,hull),paid=far-f.Out; // Metres it is off, and line it took this tick.
            if(paid>0)f.Out=far;
            f.Strain=(paid>0?f.Light?.35f:.6f+.55f*f.Strength:paid>-1?.4f:0)+jolt;
            if(far<Close && f.Out<Close+2)
            {
                if(f.Strength<Weak){f.Stage=TunaStage.Circle;f.Deep=MathF.Min(14,Soundings.Depth(hull.Origin)-2);f.Turn=0;f.Light=false;}
                else if(f.Run==0){f.Way=Bolt(f.At,from);f.Run=250+(int)(400*f.Strength);} // It sees the boat.
            }
        }
        // slot: crew slot. press: buttons that went down. c: where they look.
        void Press(int slot,Buttons press,Command c)
        {
            var s=watch.Crew[slot];var f=Hooked;
            if(f==null || !watch.FreeForLine(slot))return;
            if((Haulers&1<<slot)!=0)
            {
                var side=press&(Buttons.Reel|Buttons.Ease); // The arm that pulls now, if any.
                if(side!=Buttons.Reel && side!=Buttons.Ease || side==arm[slot] || Harbor.Speed(hullNow)>HaulKnots)return;
                arm[slot]=side;idle=0;
                if(++f.Pulls>=f.Need)Aboard(f);
                return;
            }
            if(Harpooner==s.Id && (press&Buttons.Reel)!=0){Throw(f,s,c);return;}
            var r=At(f.Rod);
            if(r.Owner!=s.Id)return;
            if((press&Buttons.Ease)!=0 && f.Stage==TunaStage.Fight)f.Light=!f.Light;
            if((press&Buttons.Reel)!=0)Turn(f,slot);
        }
        // One turn of the handle.
        void Turn(Fish f,int slot)
        {
            if(wound<TurnGap || f.Stage>TunaStage.Circle)return;
            wound=0;Turns++;
            float grip=Arms[slot]>=.95f?.5f:1;            // Spent arms bring in half.
            Arms[slot]=MathF.Min(1,Arms[slot]+.035f);
            if(f.Stage==TunaStage.Circle)
            {
                if(f.Lifting)f.Deep-=.8f*grip;            // It swings up toward the rod.
                else {f.Deep=MathF.Min(f.Deep+.4f,Close);jolt=MathF.Min(1,jolt+.45f);f.Wear+=.02f;}
                return;
            }
            float loose=Loosened(f,hullNow);
            if(loose>.5f){f.Out-=MathF.Min(loose,Slack);return;}
            if(f.Run>0){jolt=MathF.Min(1.2f,jolt+.35f);return;} // Nothing comes in against a run.
            float gain=Wind*grip*(f.Light?.3f:1);
            V to=Flat(hullNow.World(Deck.Socket(f.Rod))-f.At);float far=to.Length();
            if(far>.1f)f.At+=to/far*MathF.Min(gain,far);
            f.Strength=MathF.Max(.05f,f.Strength-.0015f*grip);
            f.Out=Reach(f,hullNow);
        }
        // c: where they look. HandYaw and HandPitch turn it into deck directions, see SeaTrial.TableAim. The harpoon flies straight from the eyes of whoever throws it.
        void Throw(Fish f,Sailor s,Command c)
        {
            if(Flight>0 || f.Stage!=TunaStage.Side || s.Duck!=0 || !AtRail(s.Pos,f.Rod))return;
            Throws++;
            float yaw=(c.Yaw+c.HandYaw)*.017453293f,pitch=(c.Pitch+c.HandPitch)*.017453293f;
            V look=new V(MathF.Sin(yaw)*MathF.Cos(pitch),-MathF.Sin(pitch),MathF.Cos(yaw)*MathF.Cos(pitch));
            if(Miss(trail,s.Pos+V.UnitY*SortTable.Eye,look)<=Aim)
            {
                Hits++;f.Stage=TunaStage.Dart;f.At=Held(f.Rod);f.Strain=0;Harpooner=0;At(f.Rod).Owner=0;
                Credit(s.Id,Contribution.Fish);
            }
            else {Flight=RetrieveTicks;f.Timer-=150;}     // The splash bothers it.
        }
        void Credit(ulong id,Contribution work){int i=watch.Find(id);if(i>=0)watch.Duties[i]?.Credit(work);}
        void Aboard(Fish f)
        {
            for(int i=0;i<6;i++)if((Haulers&1<<i)!=0)watch.Duties[i]?.Credit(Contribution.Fish);
            day.Close(f.Lot,true);
            f.Stage=TunaStage.Deck;f.At=Bed;Haulers=0;cut=0;
            if(f.Bled<1)f.Air=Math.Max(0,f.Air-Grade);    // Blood left in the meat costs a grade. shortcut: hooked in the day's first 4 minutes it loses less, as Air can't go below 0; needs a field of its own in the save.
            var r=At(f.Rod);r.Owner=0;r.Use=RodUse.Ready;
        }
        // Packed and covered. It goes into the books at the next Stow.
        void Finish(Fish f)
        {
            f.Ice=watch.Fishing.Hold.Clock;iced.Add(f);Hooked=null;
            Array.Clear(ice,0,6);Reserve();
        }

        /// <summary>A crew order. id: sender. n: socket of the rod for Bait, Clear and Rod. False, and nothing changes, when it does not apply any more.</summary>
        public bool Request(ulong id,TunaAct act,int n)
        {
            int slot=watch.Find(id);
            if(id==0 || slot<0 || !watch.FreeForLine(slot))return false;
            V at=watch.Crew[slot].Pos;var f=Hooked;
            bool busy=ice[slot] || Harpooner==id || Gaffer==id || (Haulers&1<<slot)!=0 || rods[0].Owner==id || rods[1].Owner==id; // Something in hand.
            bool side=f!=null && AtRail(at,f.Rod);        // At the rail beside the fish.
            switch(act)
            {
                case TunaAct.Chunk:
                    if(busy || !AtTub(at) || thrown<ChunkGap)return false;
                    thrown=0;Chunks++;Slick=MathF.Min(1,Slick+Chunk);return true;
                case TunaAct.Bait:
                    if(busy || !IsRod(n) || !Fishery.Reach(at,n) || At(n).Use!=RodUse.Ready || f!=null || !Open)return false;
                    At(n).Use=RodUse.Soak;return true;
                case TunaAct.Clear:
                    if(busy || !IsRod(n) || !Fishery.Reach(at,n) || At(n).Use!=RodUse.Soak)return false;
                    At(n).Use=RodUse.Ready;return true;
                case TunaAct.Rod:
                    if(!IsRod(n) || At(n).Use!=RodUse.Fish)return false;
                    if(At(n).Owner==id){At(n).Owner=0;return true;}
                    if(busy || At(n).Owner!=0 || !Fishery.Reach(at,n) || f.Stage>TunaStage.Side)return false;
                    At(n).Owner=id;return true;
                case TunaAct.Harpoon:
                    if(Harpooner==id){Harpooner=0;return true;} // Hung up from anywhere, so nobody walks back for it.
                    if(busy || Harpooner!=0 || !AtRack(at))return false;
                    Harpooner=id;return true;
                case TunaAct.Gaff:
                    if(Gaffer==id){Gaffer=0;f.Stage=TunaStage.Dart;return true;}
                    if(busy || !side || f.Stage!=TunaStage.Dart)return false;
                    Gaffer=id;f.Stage=TunaStage.Gaffed;f.Timer=0;return true;
                case TunaAct.Rope:
                    if(!side && Gaffer!=id || f?.Stage!=TunaStage.Gaffed || busy && !(Gaffer==id && f.Timer>=(watch.Crew.Count(s=>s.Player)<2?0:Alone)))return false;
                    f.Stage=TunaStage.Roped;Gaffer=0;return true;
                case TunaAct.Bleed:
                    if(busy || !side || f.Stage!=TunaStage.Roped || f.Cut)return false;
                    f.Cut=true;return true;
                case TunaAct.Haul:
                    if((Haulers&1<<slot)!=0){Haulers&=(byte)~(1<<slot);return true;}
                    if(busy || f?.Stage!=TunaStage.Roped || !AtGate(at))return false;
                    Haulers|=(byte)(1<<slot);arm[slot]=0;keys[slot]=Buttons.Reel|Buttons.Ease;return true; // A held button is not a pull.
                case TunaAct.Gut:
                    if(busy || f?.Stage!=TunaStage.Deck || f.Guts>=Cuts || cut<CutGap || !AtBed(at))return false;
                    cut=0;f.Guts++;return true;
                case TunaAct.TakeIce:
                    if(busy || f?.Stage!=TunaStage.Deck || !watch.IceOpen || !Fishery.AtIce(at,watch.Cargo))return false;
                    ice[slot]=true;return true;
                case TunaAct.Pack:
                    if(!ice[slot] || f?.Stage!=TunaStage.Deck || f.Guts<Cuts || !AtBed(at))return false;
                    ice[slot]=false;
                    if(++f.Packs>=Packs){watch.Duties[slot]?.Credit(Contribution.Box);Finish(f);}
                    return true;
                case TunaAct.Drop:
                    if(!ice[slot])return false;
                    ice[slot]=false;return true;
                default:return false;
            }
        }
        // Each tuna takes one of the six box places in the books.
        void Reserve()
        {
            ref var hold=ref watch.Fishing.Hold;
            if(hold.ReservedSlots==Landed)return;
            hold.ReservedSlots=(byte)Landed;hold.Revision++;
        }
        /// <summary>
        /// Books every packed tuna. sealAll: also the one on deck as it is, just before a sale or the deadline. commit records one in the
        /// company's books and returns false to try again later. In practice it is null and they are only counted.
        /// </summary>
        public void Stow(Func<CargoItem[],bool> commit,bool sealAll)
        {
            if(sealAll && Hooked?.Stage==TunaStage.Deck)Finish(Hooked);
            while(iced.Count>0)
            {
                var f=iced[0];
                if(commit!=null && !commit(new[]{new CargoItem(f.Lot,0,f.Group,f.Sample,MarketFish.Tuna,f.Air,f.Grams,Custody.Box,Boxes,f.Ice,size:f.Size)}))return;
                iced.RemoveAt(0);Boxes++;Reserve();
            }
        }
        public int Waiting=>iced.Count;       // Packed fish that are not in the books yet.
        /// <summary>The fish's pull on the boat in newtons, world directions. It hangs on the rod at Hooked.Rod.</summary>
        public V Tow
        {
            get
            {
                if(Hooked?.Stage!=TunaStage.Fight)return V.Zero;
                V to=Flat(Hooked.At-hullNow.World(Deck.Socket(Hooked.Rod)));
                return to.Length()<1?V.Zero:V.Normalize(to)*(700*MathF.Min(1.2f,Hooked.Strain));
            }
        }
        /// <summary>Weights to hang on the hull, as deck position and kilograms. booked: the company's books already weigh the packed fish.</summary>
        public void Loads(Action<V,float> add,bool booked)
        {
            add(new V(0,.5f,-3.5f),Mass);
            var f=Hooked;
            if(f?.Stage==TunaStage.Deck)add(Bed,f.Grams*.001f);
            else if(f?.Stage==TunaStage.Roped && f.Pulls>0)add(Gate,f.Grams*.001f*f.Pulls/f.Need);
            foreach(var x in iced)add(Bed,x.Grams*.001f);
            if(!booked)add(Bed,Boxes*220);    // Practice keeps no weights.
        }
    }
}
