using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where one set has got to. Read from the winch and the fish, never stored.
    public enum HaulPhase : byte { Ready, Setting, Pursing, Gathering, Pocket, Spare }
    // What a deckhand can ask for away from the winch lever.
    public enum HaulAct : byte { None, Scoop, Tip, Take, Pick, Ice, Drop, Open, Feed, Toss } // Drop: put the armful down. Toss: over the side at the open chest, when no box is left for it.
    // Where one caught fish is. Every fish is in exactly one place.
    public enum Berth : byte { Pocket, Scoop, Well, Held, Deck, Iced, Boxed, Lost }

    // Host side of the net kit on Tin Minnow. NetGear moves the net and the winch. Watch holds the crew and rescue rules.
    // This class decides which fish are caught and carries each one to a sold box.
    public sealed partial class NetHaul
    {
        public const int MostFish=12;     // Fish the pocket can hold. The stock ledger allows no more in one claim.
        public const int ScoopFish=4;     // Fish in one scoop, one armful or one full box.
        public const int WellFish=8;      // Fish the receiving well holds.
        public const int MaxBoxes=6;      // Deck pads on Tin Minnow, shared with rod boxes.
        public const float PocketLength=9;// Metres of net left alongside while it still holds fish.
        public const int LiftTicks=110;   // Time for the scoop to rise and swing over the well, 50 ticks a second.
        public const int SpareTicks=1500; // Time to rig the spare net after cutting one away.
        public const float Steady=.2f;    // Scoop within this many metres of the middle lands every fish in the well.
        public const float Mass=150;      // Dry kit weight in kilograms: winch, davit, well and net.
        const float Grace=10;             // Seconds after the ring closes before the first fish starts to dive.
        const float Rope=.8f;             // Length the scoop swings on, metres.
        const float HerdPace=.5f;         // Speed at which the netting drives a school toward the middle of the ring, metres per second.
        internal const float HerdReach=20;// Farthest a school's middle may be from the middle of the ring to be driven, metres. The whole net makes a ring of 17.5 m. The Blue Heron's nets use it too.

        public sealed class Fish
        {
            public int Group,Sample,Offset;  // School, fish in that school, and place in its claim. Together its identity.
            public int Size;                 // Size number, see FishMark.
            public long Lot;                 // Stock claim it was caught under.
            public MarketFish Kind;
            public Berth At;
            public int Seat;                 // Crew slot 0-5 when Held.
            public int Air=-1,Ice=-1;        // Trip ticks when it left the water and when it was iced.
            public V Spot;                   // Deck position when lying on Deck.
            public int Grams=>Weigh(Kind,Size);
        }
        // A fish inside the ring that has not been caught yet. It may still dive out under the net.
        struct Swimmer
        {
            public int Group,Sample; public MarketFish Kind;
            public float Depth;      // Metres below the surface.
            public float Dive;       // Seconds after the ring closed when it starts down.
            public float Luck;       // 0 to 1. It finds the gap while the gap is wider than this.
        }

        readonly Watch watch;               // The boat this kit is fitted to.
        readonly Population day;            // Fish stock of the current trip.
        readonly FishSample[] scan=new FishSample[32]; // Reused list of one school's fish.
        readonly List<Swimmer> ring=new List<Swimmer>();
        readonly List<Fish> fish=new List<Fish>();     // Every fish caught this trip that is not yet boxed or lost.
        readonly V[] feet=new V[6];         // Last place each crew slot stood on deck.
        readonly ulong[] ids=new ulong[6];  // Crew id last seen in each slot.
        long operation;                     // Last stock claim number used this trip.
        float closed;                       // Seconds since the ring closed.
        float sway,swing;                   // Scoop offset from the well in metres, and its speed.
        public NetGear Rig=>gear;
        public IReadOnlyList<Fish> All=>fish;
        public int Lift {get;private set;}  // Ticks since the scoop was dipped. LiftTicks means it hangs over the well.
        public float Sway=>sway;
        public int Spare {get;private set;} // Ticks until the spare net is ready.
        public int Boxes {get;private set;} // Closed net boxes on the pads.
        // The larger fish of the waters the game is in. The net has that kind and herring to tell apart.
        public static MarketFish Large=>Array.IndexOf(Region.Now.Fish,MarketFish.Salmon)>=0?MarketFish.Salmon:MarketFish.Mackerel;
        // Keeps a school calm while the net goes and shuts round it, and keeps salmon from swimming on. In SoundingSalmon.cs, because only those travel.
        static partial void Pen(Population day,int group);
        // Moves the place a school keeps to by step, metres. There too, because Tools/Operations builds without that file and with schools that have no such place.
        static partial void Shift(Population day,int group,V step);
        public int Big {get;private set;}      // Mackerel or salmon iced this trip, see Large.
        public int Herring {get;private set;}  // Herring iced this trip.
        public int Escaped {get;private set;}  // Fish that dived out of the last ring.
        public int InRing=>ring.Count;
        // Fish the net has round it, at most the MostFish it can hold. While the ring is open: those it would hold if the marker were hooked now.
        public int Netted=>Math.Min(MostFish,closed==0 && gear.Purse<1?round:ring.Count+Count(Berth.Pocket));
        // Kind, size and freshness of each fish in the closed net, for the screens. Until the bottom is shut the last of them may still get out.
        public IEnumerable<(MarketFish Kind,FishMark Mark)> Within=>closed>0?
            Schools.SelectMany(g=>g).Take(MostFish).Select(f=>(f.Kind,new FishMark(day.Groups[f.Group].Size(f.Sample),100))):fish.Where(f=>f.At==Berth.Pocket).Select(f=>(f.Kind,Mark(f)));
        // The fish in the ring by school, in the order the net takes them when it has room for only MostFish.
        IEnumerable<IGrouping<int,Swimmer>> Schools=>ring.GroupBy(f=>f.Group).OrderByDescending(g=>g.Count());
        int round;                          // Fish inside the open ring at the last count, see Step. Still used in the moment between the hook and the next tick.
        // The net is long enough to close, so the count means something and the fish shy from it.
        bool Rounding=>Phase==HaulPhase.Setting && gear.Length>=gear.Shortest;
        public bool Overboard {get;private set;}
        public bool SwitchedOff;            // Practice switch that cuts the winch's power.
        // The winch runs off the engine: an overheated or half-flooded engine cannot drive it.
        public bool Powered=>!SwitchedOff && watch.Readings.Red==0 && !watch.Risk.Water.Slow;
        public bool For(Population grounds,NetGear rig)=>ReferenceEquals(day,grounds) && ReferenceEquals(gear,rig);
        readonly NetGear gear;              // The net this kit was made for.
        public int Count(Berth at){int n=0;foreach(var f in fish)if(f.At==at)n++;return n;}
        public int Count(Berth at,MarketFish kind){int n=0;foreach(var f in fish)if(f.At==at && f.Kind==kind)n++;return n;}
        public int Held(int slot){int n=0;foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)n++;return n;}
        public MarketFish HeldKind(int slot){foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)return f.Kind;return 0;}

        public HaulPhase Phase=>PhaseOf(gear);
        static HaulPhase PhaseOf(NetGear g)=>g.Drive==NetDrive.Cut?HaulPhase.Spare:g.Count==0?HaulPhase.Ready:
            !g.Pinned?HaulPhase.Setting:g.Purse<1?HaulPhase.Pursing:g.Length>PocketLength?HaulPhase.Gathering:HaulPhase.Pocket;

        public NetHaul(Watch watch)
        {
            if(watch.NetRig?.Catching!=true)throw new InvalidOperationException("Fit the net first");
            this.watch=watch;gear=watch.NetRig;
            day=watch.Grounds??throw new InvalidOperationException("Start the trip first");
        }
        /// <summary>Size and freshness of a caught fish, for the screens. Fish still in the water are fresh.</summary>
        public FishMark Mark(Fish f)=>new FishMark(f.Size,FishMark.FreshAt(f.Air,f.Ice,watch.Fishing.Hold.Clock));
        // Typical weights in grams, from FishBase's length-weight curves: 36 cm mackerel and 26 cm herring, as long as the models.
        public const int MackerelGrams=380,HerringGrams=135;
        public const int PollockGrams=1100; // A fish of about half a metre. Pollock grow heavier, but this is what a day's school holds.
        public const int SalmonGrams=2700; // A usual sockeye.
        public const int SkipjackGrams=4500; // A fish of about 60 cm.
        public const int ScallopGrams=35; // Only the meat goes in the box.
        // Weight in grams, by its size number. A scoop of shrimp always weighs the same. kind: its species. size: see FishMark.
        public static int Weigh(MarketFish kind,int size)
        {
            int usual=kind==MarketFish.Herring?HerringGrams:kind==MarketFish.Pollock?PollockGrams:kind==MarketFish.Salmon?SalmonGrams:kind==MarketFish.Skipjack?SkipjackGrams:kind==MarketFish.Scallop?ScallopGrams:MackerelGrams;
            return FishMark.Length(kind)==0?usual:FishMark.Grams(usual,size);
        }
        // Repeatable 0 to 1 value for one fish in one set, so the host never rolls dice twice.
        float Chance(int group,int sample,int salt)
        {
            uint n=unchecked((uint)(day.Seed*73856093^group*19349663^sample*83492791^(day.Tick+salt)*2654435));
            n^=n>>15;n*=0x2c1b3c6d;n^=n>>12;n*=0x297a2d39;n^=n>>15;
            return (n&0xffffff)/16777216f;
        }

        // Call once after every Watch.Tick, on the same hull pose.
        public void Step(Frame hull)
        {
            Overboard=false;
            if(watch.Fishing.Hold.Stage!=Pack.Filling)foreach(var f in fish)if(f.At==Berth.Iced && f.Ice<0)f.Ice=watch.Fishing.Hold.Clock; // The crew has added ice.
            for(int i=0;i<6;i++)
            {
                var s=watch.Crew[i];
                bool same=s.Id==ids[i];
                if(!same || s.Id!=0 && !watch.FreeForLine(i))SetDown(i); // Anyone who leaves, falls or grabs other gear drops their fish.
                ids[i]=s.Id;
                if(s.Id==0)continue;
                Overboard|=Danger.Wet(s.Mode);
                if(s.Mode==Mode.Deck)feet[i]=s.Pos;
            }
            gear.Lock(Overboard || !Powered);
            StepSharks(hull);
            if(gear.Drive==NetDrive.Cut)
            {
                if(Spare==0)
                {
                    // A cut net takes the fish still in it. Fish already aboard are kept.
                    Spare=SpareTicks;ring.Clear();Lift=0;
                    Lose(Berth.Pocket);Lose(Berth.Scoop);
                }
                else if(--Spare==0)gear.Reset();
                return;
            }
            Spare=0;
            if(gear.Count==0 || !gear.Pinned)
            {
                closed=0;ring.Clear();
                if(!Rounding)round=0;
                else
                {
                    Herd();
                    if(day.Tick%10==0){Encircle();round=ring.Count;ring.Clear();} // Five times a second is enough for a count.
                }
            }
            else if(gear.Purse<1)
            {
                if(closed==0){closed=Motor.Dt;Escaped=round=0;Encircle();}
                Escape();
            }
            else if(closed>0){Catch();closed=0;ring.Clear();}
            gear.Keep=Count(Berth.Pocket)+Count(Berth.Scoop)>0?PocketLength:0;
            SwingScoop(hull);
        }

        // Only these swim high enough for the net. Other kinds stay on the bottom, and pollock dive out under it.
        static bool Ringable(MarketFish kind)=>kind==MarketFish.Mackerel || kind==MarketFish.Herring || kind==MarketFish.Salmon;
        V Middle() // Middle of the floats, on flat water.
        {
            V sum=V.Zero;
            for(int i=0;i<gear.Count;i++)sum+=gear.Top(i)/gear.Count;
            return Fishery.Flat(sum);
        }
        // Fish shy from netting, so a school that the net goes round gathers in the middle. A turn that is too wide, too tight or
        // off to one side then still closes round them.
        void Herd()
        {
            V middle=Middle();
            for(int g=1;g<day.Groups.Length;g++)
            {
                V way=middle-day.Groups[g].Center; // From the school to that middle.
                if(Fishery.Flat(way).Length()<=HerdReach && Ringable((MarketFish)(byte)day.Groups[g].Species))Draw(day,g,way);
            }
        }
        // One tick beside a net: the school stays calm and goes the way the netting drives it. g: number of the school.
        // way: from the middle of the school to where the net wants it, metres. The Blue Heron's nets drive fish with this too.
        internal static void Draw(Population day,int g,V way)
        {
            var school=day.Groups[g];
            way.Y=0;
            float far=way.Length();         // Metres still to go.
            Pen(day,g);                     // It stays calm, and salmon stop swimming on.
            if(far<1)return;
            V step=way*(HerdPace*Motor.Dt/far)-Fishery.Flat(school.Velocity)*Motor.Dt; // Its move in this tick. The netting turns it back from its own course too, which can be as fast.
            if(!Soundings.Suitable(school.Center+step,school.Radius*1.5f))return;
            // The place it keeps to moves along for the rest of the day. Most regions work out the middle from that place again each tick.
            school.Center+=step;Shift(day,g,step);
        }
        /// <summary>
        /// Whether a fish of school s can be within reach of p, seen from above. Saves working out every fish of the others. p: world position. reach: metres.
        /// Not in School, because Tools/Operations builds with an older Grounds.cs.
        /// </summary>
        public static bool Near(Population.School s,V p,float reach)=>s.SampleProfile!=null || Inlet.Range(s.Center,p)<=s.Spread+reach; // A practice may put its fish anywhere.
        // Which fish the ring holds: inside the floats seen from above, and above the weights. An open ring is closed with a straight line.
        void Encircle()
        {
            ring.Clear();
            V middle=Middle();              // Middle of the floats, on flat water.
            float wide=0;                   // Metres from there to the farthest float.
            for(int i=0;i<gear.Count;i++)wide=MathF.Max(wide,Inlet.Range(middle,gear.Top(i)));
            for(int g=1;g<day.Groups.Length;g++)
            {
                var kind=(MarketFish)(byte)day.Groups[g].Species; // Both enums number these fish alike.
                if(!Ringable(kind) || !Near(day.Groups[g],middle,wide))continue;
                int n=day.Query(g,day.Tick,scan,out _); // n: free fish in this school.
                for(int i=0;i<n;i++)
                {
                    var f=scan[i];
                    if(!Inside(f.Point) || f.Depth>=DepthNear(f.Point))continue;
                    ring.Add(new Swimmer{Group=g,Sample=f.Index,Kind=kind,
                        Depth=f.Depth,Dive=Grace+30*Chance(g,f.Index,0),Luck=Chance(g,f.Index,7)});
                }
            }
        }
        bool Inside(V p)
        {
            bool odd=false; // Crossings of a line from p to the east.
            for(int i=0,j=gear.Count-1;i<gear.Count;j=i++)
            {
                V a=gear.Top(i),b=gear.Top(j);
                if((a.Z>p.Z)!=(b.Z>p.Z) && p.X<(b.X-a.X)*(p.Z-a.Z)/(b.Z-a.Z)+a.X)odd=!odd;
            }
            return odd;
        }
        float DepthNear(V p) // Depth of the net's bottom edge at the nearest float, metres.
        {
            float best=float.MaxValue,depth=0;
            for(int i=0;i<gear.Count;i++)
            {
                V d=gear.Top(i)-p;d.Y=0;
                if(d.LengthSquared()>=best)continue;
                best=d.LengthSquared();depth=gear.Top(i).Y-gear.Lead(i).Y;
            }
            return depth;
        }
        // The longer the bottom stays open, the more fish dive out. Engine noise sends them down faster.
        void Escape()
        {
            closed+=Motor.Dt;
            float noise=Math.Clamp((MathF.Abs(watch.Throttle)-Fishery.Quiet)/(1-Fishery.Quiet),0,1); // 0 quiet, 1 loud.
            for(int i=ring.Count-1;i>=0;i--)
            {
                var f=ring[i];
                Pen(day,f.Group);
                if(closed<Grace || closed+noise*4<f.Dive)continue;
                f.Depth+=Motor.Dt*(.45f+.5f*noise);
                if(f.Depth<NetGear.Drop){ring[i]=f;continue;}
                // At the bottom edge it slips through a wide gap, or meets the closing net and turns back up.
                if(1-gear.Purse>f.Luck){ring.RemoveAt(i);Escaped++;continue;}
                f.Depth=1.5f;f.Dive=closed+6;ring[i]=f;
            }
        }
        // The bottom is shut. Claim the fish from the shared stock once, so a rod or a second set cannot catch them again.
        void Catch()
        {
            int left=MostFish-Count(Berth.Pocket);
            foreach(var school in Schools)
            {
                if(left<=0)break;
                uint wanted=0; // One bit for each fish of this school still in the ring.
                foreach(var f in school)wanted|=1u<<f.Sample;
                long lot=++operation;
                uint got=day.Reserve(lot,school.Key,day.Tick,wanted,left);
                day.Close(lot,true);
                int offset=0;
                for(int i=0;i<32;i++)
                {
                    if((got&(1u<<i))==0)continue;
                    fish.Add(new Fish{Group=school.Key,Sample=i,Size=day.Groups[school.Key].Size(i),Offset=offset++,Lot=lot,Kind=school.First().Kind,At=Berth.Pocket});
                    left--;
                }
            }
        }
        // Sharks follow a net that is in the water, and sooner when it holds fish. A shut net without fish bores them.
        bool Prey=>ring.Count+Count(Berth.Pocket)>0; // The net holds fish they can reach.
        void StepSharks(Frame hull)
        {
            if(watch.Threat.Kind!=ThreatKind.Sharks)return;
            bool food=Prey;
            int lure=gear.Count==0 || gear.Drive==NetDrive.Cut?0:food?3:gear.Purse<1?1:0;
            if(!watch.StepThreat(hull,lure,food,Threat.SharkBite))return;
            var prey=fish.Find(f=>f.At==Berth.Pocket);
            if(prey!=null){prey.At=Berth.Lost;Sweep();}
            else if(ring.Count>0)ring.RemoveAt(ring.Count-1); // Not caught yet, so it stays in the stock.
            else return; // The rest dived away first.
            watch.Threat.Losses++;watch.Threat.Bait=Prey; // That may have been the last one.
        }
        void Lose(Berth from){foreach(var f in fish)if(f.At==from)f.At=Berth.Lost;Sweep();}
        void Sweep()=>fish.RemoveAll(f=>f.At==Berth.Lost || f.At==Berth.Boxed);

        // Middle of the receiving well, and a clear place beside it where missed fish land. Deck metres.
        public static readonly V Well=new V(-1.78f,.85f,-3.49f),Floor=new V(-1.0f,0,-3.3f);
        void SwingScoop(Frame hull)
        {
            if(Count(Berth.Scoop)==0){Lift=0;sway=swing=0;return;}
            if(Lift<LiftTicks){if(++Lift==LiftTicks){sway=-.3f;swing=.9f;}return;}
            float tilt=hull.Direction(V.UnitX).Y; // Rolling carries the scoop off to the low side.
            swing+=Motor.Dt*(-9.81f/Rope*(sway+Rope*tilt)-.9f*swing);
            sway+=Motor.Dt*swing;
        }
        internal void SetDown(int slot) // Puts a crew slot's armful on deck, whatever the boxes have room for.
        {
            int n=0;
            foreach(var f in fish)
                if(f.At==Berth.Held && f.Seat==slot){f.At=Berth.Deck;f.Spot=feet[slot]+new V(.12f*(n%2),0,.14f*n++);}
        }

        public static bool AtWell(V feet){V d=feet-Well;d.Y=0;return d.Length()<=1.35f;}
        public static bool AtFish(V feet,V spot){V d=feet-spot;d.Y=0;return d.Length()<=1.25f;}

        // A crew order. id: sender. Returns false, and changes nothing, when it does not apply any more.
        public bool Request(ulong id,HaulAct act)
        {
            int slot=watch.Find(id);
            if(id==0 || slot<0 || gear.Owner==id || !watch.FreeForLine(slot) || watch.Threat.Harpooner==slot+1)return false;
            V at=watch.Crew[slot].Pos;
            int held=Held(slot);
            bool chest=Fishery.AtIce(at,watch.Cargo),well=AtWell(at);
            bool still=gear.Drive==NetDrive.Brake || gear.Drive==NetDrive.Stopped;
            int clock=watch.Fishing.Hold.Clock;
            switch(act)
            {
                case HaulAct.Scoop:
                    if(!well || held>0 || !still || Phase!=HaulPhase.Pocket || Count(Berth.Scoop)>0 || Count(Berth.Pocket)==0)return false;
                    foreach(var f in fish.Where(f=>f.At==Berth.Pocket).Take(ScoopFish)){f.At=Berth.Scoop;f.Air=clock;}
                    Lift=0;return true;
                case HaulAct.Tip:
                    if(!well || held>0 || Lift<LiftTicks || Count(Berth.Scoop)==0 || Count(Berth.Well)+Count(Berth.Scoop)>WellFish)return false;
                    // Tipping off-centre is quick, but some fish land on deck and must be picked up.
                    int miss=MathF.Abs(sway)<=Steady?0:MathF.Abs(sway)<=.3f?1:2,n=0;
                    foreach(var f in fish.Where(f=>f.At==Berth.Scoop).ToArray())
                        if(n++<miss){f.At=Berth.Deck;f.Spot=Floor+new V(.15f*n,0,.22f*n);}
                        else f.At=Berth.Well;
                    watch.Duties[slot]?.Credit(Contribution.Fish);
                    return true;
                case HaulAct.Take:
                    if(!well || held>0)return false;
                    return Gather(slot,fish.Where(f=>f.At==Berth.Well).OrderBy(f=>f.Kind!=watch.Fishing.Hold.Net)); // First those that go with the fish in the tub.
                case HaulAct.Pick:
                    return held<ScoopFish && Gather(slot,fish.Where(f=>f.At==Berth.Deck && AtFish(at,f.Spot)).OrderBy(f=>f.Kind!=watch.Fishing.Hold.Net));
                case HaulAct.Ice:
                    if(held==0 || !chest || !watch.IceOpen)return false;
                    int room=Math.Min(held,watch.Fishing.NetSpace(HeldKind(slot)));
                    if(room==0)return false;
                    foreach(var f in fish.Where(f=>f.At==Berth.Held && f.Seat==slot).Take(room))
                    {
                        f.At=Berth.Iced;watch.Fishing.Hold.Fill(f.Kind,f.Air,f.Size); // The ice comes with the crew's next step.
                        if(f.Kind==MarketFish.Herring)Herring++;else Big++;
                    }
                    return true;
                case HaulAct.Drop:
                    if(held==0)return false;
                    SetDown(slot);return true;
                case HaulAct.Toss:
                    if(held==0 || !chest || !watch.IceOpen || Room(HeldKind(slot))>0)return false;
                    foreach(var f in fish)if(f.At==Berth.Held && f.Seat==slot)f.At=Berth.Lost;
                    Sweep();return true;
                case HaulAct.Open: // Let the last fish go when no box could take them, so the net can come home.
                    if(!well || held>0 || !Full || Count(Berth.Pocket)==0)return false;
                    Lose(Berth.Pocket);return true;
                case HaulAct.Feed: // Over the side by the net. The sharks leave the net to eat it.
                    if(!well || held==0 || !watch.Threat.Hungry || !Prey)return false; // It would buy nothing.
                    fish.Find(f=>f.At==Berth.Held && f.Seat==slot).At=Berth.Lost;Sweep();
                    watch.Threat.Distract(Threat.SharkMeal);return true;
                default:return false;
            }
        }
        /// <summary>An order for the shark harpoon, see Watch.Harpoon. It needs both hands, so nobody takes it with the winch or fish in them.</summary>
        public bool Harpoon(ulong id,HarpoonAct act,int shark)
        {
            int slot=watch.Find(id);
            return slot>=0 && gear.Owner!=id && Held(slot)==0 && watch.Harpoon(id,act,shark);
        }
        // Takes up to an armful of one species, topping up what is already in hand.
        bool Gather(int slot,IEnumerable<Fish> from)
        {
            var kind=HeldKind(slot);int space=ScoopFish-Held(slot);
            var chosen=from.ToArray();
            if(kind==0 && chosen.Length>0)kind=chosen[0].Kind;
            chosen=chosen.Where(f=>f.Kind==kind).Take(space).ToArray();
            foreach(var f in chosen){f.At=Berth.Held;f.Seat=slot;}
            return chosen.Length>0;
        }

        /// <summary>How many more fish of this kind the boxes can take, once those before them are packed. Net fish go in the same tub as rod fish and are packed by the same steps, see CatchHold.</summary>
        public int Room(MarketFish kind)=>watch.Fishing.NetRoom(kind);
        public int Space(MarketFish kind)=>watch.Fishing.NetSpace(kind); // Of those, the fish that fit in the tub now.
        /// <summary>Net fish in the tub while it stands in the ice chest, and whether that box has its ice and takes no more.</summary>
        public int Tub=>watch.Fishing.NetTub;
        public bool Packing=>Tub>0 && watch.Fishing.Hold.Stage!=Pack.Filling;
        public bool Full=>Room(Large)==0 && Room(MarketFish.Herring)==0;
        // Books the box that stands latched on its pad. sealAll takes the one still being packed too, just before a sale or the deadline.
        // commit records one box in the company's books and returns false to try again later.
        // Without a company it is null and boxes are only counted.
        public void Stow(Func<CargoItem[],bool> commit,bool sealAll)
        {
            ref var hold=ref watch.Fishing.Hold;
            if(!hold.Netted || hold.Stage!=Pack.Latched && !sealAll)return;
            var box=fish.Where(f=>f.At==Berth.Iced).ToArray();int now=hold.Clock;
            if(commit!=null && !commit(box.Select(f=>new CargoItem(f.Lot,f.Offset,f.Group,f.Sample,f.Kind,
                f.Air,f.Grams,Custody.Box,Boxes,f.Ice<0?now:f.Ice,size:f.Size)).ToArray()))return;
            foreach(var f in box)f.At=Berth.Boxed;
            Sweep();Boxes++;hold.Clear();
        }
        // Weights to hang on the hull, as deck position and kilograms. Boxes recorded in the company's books
        // are already weighed there, so booked leaves them out. Fish in the water are carried by the water.
        public void Loads(Action<V,float> add,bool booked)
        {
            add(NetGear.Drum.Centre,Mass);
            foreach(var f in fish)
                if(f.At!=Berth.Pocket)add(f.At switch {Berth.Scoop=>NetGear.Davit.Centre,Berth.Well=>Well,Berth.Held=>feet[f.Seat],
                    Berth.Deck=>f.Spot,_=>watch.Tray},f.Grams*.001f);
            if(!booked)for(int i=0;i<Boxes;i++)add(Deck.Pad(5-i),2);
        }
    }
}
