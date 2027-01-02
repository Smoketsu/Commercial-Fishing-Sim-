using System;
using System.Linq;
using Minnow.Heron;
using Minnow.Pots;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>One lesson for each kind of gear. Finished ones are saved by number, so add new ones at the end.</summary>
    public enum TutorialKind : byte { Rods, Net, Line, Squid, Ring, Trawl, Shrimp, Crab, Tuna, Ice, Repairs, Poles }

    /// <summary>One thing the player does in a tutorial.</summary>
    public sealed class TutorialStep
    {
        public readonly string Goal;      // What to do, in five words at most. The prompt in the middle names the key.
        public readonly Func<bool> Done;  // Whether it has been done. Asked every tick while this is the step.
        public readonly Func<V?> Pin;     // Where to do it, deck metres. Null, or an answer of null, for no marker.
        public readonly string Fact;      // One thing worth knowing now, in eight words at most. Empty for nothing. Null leaves the gear's own tip there.
        public TutorialStep(string goal,Func<bool> done,Func<V?> pin=null,string fact=null){Goal=goal;Done=done;Pin=pin;Fact=fact;}
    }

    /// <summary>
    /// Teaches one kind of gear by having a lone player use it, one step at a time. It watches the real gear on the host and never does
    /// the player's work. What would need a second person or a long wait is done for them: the boat steers itself, the fish stay
    /// by her, the anchor is down where it should be, and a crab pot fills at once. SeaTrial.Tutorial.cs draws it. Guide: Docs/Tutorials.md.
    /// </summary>
    public sealed class Tutorial
    {
        public readonly TutorialKind Kind;
        public readonly TutorialStep[] Steps;
        public readonly string End;                   // Shown when it is finished, in eight words at most.
        public V? Start {get;private set;}            // Where the boat starts, world metres. Null leaves her where practice puts her.
        public float Heading {get;private set;}       // Which way she points there, degrees.
        public V? Stand {get;private set;}            // Where the player begins, deck metres, facing the first marker. Null for their usual place.
        public int At {get;private set;}              // The step under way. Steps.Length once finished.
        public bool Finished=>At>=Steps.Length;
        public TutorialStep Now=>Finished?null:Steps[At];
        readonly Action<Frame> help;                  // What the tutorial does for the player each tick, given the hull. May be null.
        readonly Func<int,int> back;                  // Given the step under way, the step to be on. Only ever sends the player back. May be null.
        public Tutorial(TutorialKind kind,string end,TutorialStep[] steps,Action<Frame> help=null,Func<int,int> back=null,V? start=null,float heading=0,V? stand=null)
        {Kind=kind;End=end;Steps=steps;this.help=help;this.back=back;Start=start;Heading=heading;Stand=stand;}

        /// <summary>Host, once a tick after the gear has moved. hull: the boat now.</summary>
        public void Step(Frame hull)
        {
            if(Finished)return;
            help?.Invoke(hull);
            if(back!=null)At=Math.Min(At,back(At));
            while(!Finished && Steps[At].Done())At++;
        }

        // ---- The lessons. w: the host's rules. The gear is asked for each time, because a restart makes it anew. ----

        const float Hand=1.1f;                        // Height of a marker above the deck it belongs to, metres.
        static Func<V?> Spot(V feet)=>()=>feet+V.UnitY*Hand;
        static Sailor Player(Watch w)=>w.Crew.FirstOrDefault(s=>s.Id!=0); // The one player aboard.
        // Keeps a school where it is, so the lesson doesn't swim away. pen: where that is, world metres.
        public static void Keep(Population.School fish,V pen){fish.Center=pen;fish.Velocity=V.Zero;fish.Alarm=0;}

        /// <summary>Rods on Tin Minnow, beside a school that stays put.</summary>
        public static Tutorial Rods(Watch w)
        {
            Rod Mine(){int n=w.Fishing.Owned(Player(w).Id);return n<0?default:w.Fishing.At(n);} // The rod in hand.
            bool Has(params RodPhase[] any){for(int n=0;n<6;n++)if(any.Contains(w.Fishing.At(n).Phase))return true;return false;}
            CatchHold Hold()=>w.Fishing.Hold;
            bool Boxed()=>Hold().Slots>0;             // A box is latched.
            bool Fresh()=>Hold().Count>0 || Boxed();  // A fish is in the ice chest, or further on.
            bool Landed()=>Fresh() || Has(RodPhase.Loose,RodPhase.Held); // A fish is aboard.
            var chest=(Func<V?>)(()=>IceStation.Opening);
            return new Tutorial(TutorialKind.Rods,"Four catches fill a box",new[]{
                new TutorialStep("Take a rod",()=>w.Fishing.Owned(Player(w).Id)>=0 || Landed(),
                    ()=>Enumerable.Range(0,6).Select(Deck.Socket).OrderBy(at=>V.DistanceSquared(at,Player(w).Pos)).First(),""), // Any of the six will do, so the nearest.
                new TutorialStep("Cast at the gulls",()=>Mine().Fishing || Landed(),fact:""),
                new TutorialStep("Strike when the float dips",()=>Has(RodPhase.Fighting,RodPhase.Alongside,RodPhase.Swing) || Landed(),fact:"Too early and the fish backs off"),
                new TutorialStep("Reel it in",()=>Has(RodPhase.Alongside,RodPhase.Swing) || Landed()),
                new TutorialStep("Lift it aboard",Landed,fact:""),
                new TutorialStep("Put it in the chest",Fresh,chest,"It loses value after four minutes"),
                new TutorialStep("Add ice",()=>Hold().Stage!=Pack.Filling || Boxed(),chest,fact:""),
                new TutorialStep("Seal the box",()=>Hold().Stage==Pack.Closed || Boxed(),chest,fact:""),
                new TutorialStep("Carry it to a pad",Boxed,()=>Hold().Carrier!=0?Deck.Pad(Hold().Pad)+V.UnitY*.3f:IceStation.Opening,"Only latched boxes are safe")},
                back:at=>at>0 && at<6 && !Landed() && Has(RodPhase.Broken,RodPhase.Missed,RodPhase.EmptyWater,RodPhase.Escaped)?1:at);
        }

        /// <summary>The ring net on Tin Minnow. kit: her net and its fish.</summary>
        public static Tutorial Net(Watch w,Func<NetHaul> kit)
        {
            var fish=Herring(w);V pen=Fishery.Flat(fish.Center),side=new V(-18,0,12); // side: where the school lies from the boat, deck metres.
            HaulPhase Phase()=>kit()?.Phase??HaulPhase.Ready;
            bool From(HaulPhase p)=>Phase()>=p && Phase()!=HaulPhase.Spare;
            int Iced()=>kit()==null?0:kit().Herring+kit().Big;
            int Aboard()=>kit()==null?0:kit().Count(Berth.Well)+kit().Count(Berth.Held)+kit().Count(Berth.Deck);
            void Help(Frame hull)
            {
                if(w.NetRig.Count==0 && w.Path==null)pen=Fishery.Flat(hull.World(side)); // The boat may drift before the player begins.
                if(!From(HaulPhase.Gathering) && Iced()+Aboard()==0)Keep(fish,pen);
                // As soon as net goes out she runs a short way ahead. Autopilot then rings to port and comes back to the marker.
                if(w.NetRig.Count>0 && !w.NetRig.Pinned)w.Lead(Fishery.Flat(hull.World(new V(0,0,14))),hull,Autopilot.Slow);
            }
            Func<V?> winch=()=>NetGear.Lever,well=()=>NetHaul.Well;
            return new Tutorial(TutorialKind.Net,"Alone? Draw a path at the chart table",new[]{
                new TutorialStep("Take the winch",()=>w.NetRig.Owner!=0,winch,fact:"The boat steers herself here"),
                new TutorialStep("Pay out the net",()=>w.NetRig.Length>=ComeBack || w.NetRig.MarkerReady || w.NetRig.Pinned,winch),
                new TutorialStep("Come back to the marker",()=>w.NetRig.MarkerReady || w.NetRig.Pinned,fact:"Fish dive out until it is shut"),
                new TutorialStep("Hook the marker",()=>w.NetRig.Pinned,winch),
                new TutorialStep("Close the bottom",()=>From(HaulPhase.Gathering),winch),
                new TutorialStep("Haul in",()=>Phase()==HaulPhase.Pocket,winch),
                new TutorialStep("Scoop at the well",()=>Aboard()+Iced()>0,well,Salmon),
                new TutorialStep("Carry fish to the ice",()=>Iced()>0,()=>kit().Count(Berth.Held)>0?IceStation.Opening:NetHaul.Well,"They lose value after four minutes"),
                new TutorialStep("Add ice",()=>w.Fishing.Hold.Stage!=Pack.Filling || kit().Boxes>0,()=>IceStation.Opening,fact:"Four catches fill a box"),
                new TutorialStep("Seal the box",()=>w.Fishing.Hold.Stage>=Pack.Closed || kit().Boxes>0,()=>IceStation.Opening,fact:""),
                new TutorialStep("Carry it to a pad",()=>kit().Boxes>0,()=>w.Fishing.Hold.Carrier!=0?Deck.Pad(w.Fishing.Hold.Pad)+V.UnitY*.3f:IceStation.Opening,"Only latched boxes are safe")},
                // The net was cut, or came home empty.
                Help,at=>at>1 && Iced()+Aboard()==0 && !From(HaulPhase.Setting)?0:at,pen-side);
        }
        const string Salmon="Salmon: no nets within 500 yards of streams"; // The one rule of theirs that both ring nets share. See SalmonRun.Closed.
        const float ComeBack=60;                      // Net out when the boat turns for its marker, metres. A little less than Autopilot's own.

        /// <summary>Jigging for squid from Tin Minnow. rig: her lamps and lines.</summary>
        public static Tutorial Jig(Watch w,Func<SquidRig> rig)
        {
            int Line()=>rig()==null?-1:Socket(n=>rig().Lines[n].Owner!=0,-1); // Rod socket of the line in hand, or -1.
            int Tens()=>rig()==null?0:rig().Count(Berth.Well)+rig().Count(Berth.Held)+rig().Iced;
            bool Caught()=>Tens()>0 || rig()!=null && Enumerable.Range(0,6).Any(n=>rig().Loose(n)>0);
            bool Jigging()=>Line()>=0 && rig().Lines[Line()].Squid>0;
            Func<V?> lamps=()=>SquidRig.Box,side=()=>Deck.Socket(3);
            return new Tutorial(TutorialKind.Squid,"In a crew, one keeps the lamps",new[]{
                new TutorialStep("Work the lamps",()=>rig()!=null && (rig().LampHand!=0 || Caught()),lamps,"Anchor first, or the light moves away"),
                new TutorialStep("Light all four lamps",()=>rig().Lit==SquidRig.Lamps,lamps,fact:"One at a time, or they scare"),
                new TutorialStep("Let the squid gather",()=>rig().Gather>=.7f,fact:"Bright lamps draw them in, deep down"),
                new TutorialStep("Put two lamps out",()=>rig().Lit>0 && rig().Lit<=2,lamps,"Dim lamps bring them up"),
                new TutorialStep("Take a line",()=>Line()>=0 || Caught(),side,fact:"Duck when they come up, or get inked"),
                new TutorialStep("Lower it to the squid",()=>Line()>=0 && MathF.Abs(rig().Lines[Line()].Depth-rig().Deep)<=1.5f || Jigging() || Caught()),
                new TutorialStep("Jig until they grab",()=>Jigging() || Caught()),
                new TutorialStep("Haul the line in",Caught),
                new TutorialStep("Fill a basket",()=>Tens()>0),
                new TutorialStep("Carry them to the ice",()=>rig().Iced>0,()=>rig().Count(Berth.Held)>0?IceStation.Opening:Basket(),fact:"")},
                hull=>{if(Tens()==0)w.Park(hull);},at=>at==5 && Line()<0 && !Caught()?4:at);
            V Basket()=>Deck.Socket(Socket(n=>rig().Basket(n)>0,3)); // The one with ten in it.
            int Socket(Func<int,bool> fits,int none){for(int n=0;n<6;n++)if(fits(n))return n;return none;} // First rod socket that fits.
        }

        /// <summary>Giant tuna from Tin Minnow, from the first bait to the ice. rig: her tuna gear.</summary>
        public static Tutorial Tuna(Watch w,Func<TunaRig> rig)
        {
            var fish=w.Grounds.Groups.First(g=>g!=null && g.Species==TunaGround.Kind);
            TunaRig.Fish On()=>rig()?.Hooked;         // The tuna on the gear, or null.
            bool Packed()=>rig()?.Landed>0;
            bool Got(TunaStage s)=>Packed() || On()?.Stage>=s; // It got this far.
            int Me()=>Array.FindIndex(w.Crew,s=>s.Id!=0);
            int Other()=>On().Rod==TunaRig.First?TunaRig.Second:TunaRig.First; // Socket of the rod without the fish.
            bool Baited(int n)=>rig()!=null && rig().At(n).Use==RodUse.Soak;
            bool Mine()=>On()!=null && rig().At(On().Rod).Owner==Player(w).Id; // The player has the rod with the fish.
            bool Armed()=>rig()!=null && rig().Harpooner!=0;
            Func<V?> tub=()=>TunaRig.Tub+V.UnitY*.6f,rail=()=>On()==null || TunaRig.AtRail(Player(w).Pos,On().Rod)?null:
                new V(MathF.Sign(Deck.Socket(On().Rod).X)*1.9f,Hand,TunaRig.Held(On().Rod).Z); // Beside the fish, until they stand there.
            void Help(Frame hull)
            {
                var f=On();
                if(f==null)
                {
                    if(w.Led)w.DropPath(PathEnd.Arrived); // The fish got away, or is on ice.
                    if(!Packed()){Keep(fish,Fishery.Flat(hull.Origin));w.Park(hull);}
                    return;
                }
                if(f.Since<50)f.Strength=MathF.Min(f.Strength,Tired); // A fresh one takes over three minutes to wear out.
                if(f.Stage==TunaStage.Side)f.Timer=TunaRig.SideTicks; // It stays up until the harpoon holds, however long the walk.
                if(f.Stage==TunaStage.Deck){if(w.Led)w.DropPath(PathEnd.Arrived);return;}
                w.RaiseAnchor();
                bool chase=f.Stage==TunaStage.Fight,tow=f.Stage==TunaStage.Roped && f.Cut && f.Bled<1 && f.Pulls==0; // Follow the fish, or tow it until it has bled.
                if(tow && w.Led && w.Path.Chase!=null)w.DropPath(PathEnd.Arrived);
                if(chase)w.Lead(Fishery.Flat(f.At),hull,Follow);
                else if(tow){V at=Fishery.Flat(hull.Origin);w.Lead(at+Soundings.Unit(Course(w,at,Drain))*Drain,hull,Pace);}
                if(!w.Led)return;
                if(chase){w.Path.Chase=f.At;w.Path.Side=f.Rod<3?-40:40;}
                w.Path.Still=!chase && !tow;
            }
            return new Tutorial(TutorialKind.Tuna,"A boat may keep three a day",new[]{
                new TutorialStep("Bait both corner rods",()=>Baited(TunaRig.First) && Baited(TunaRig.Second) || Got(TunaStage.Fight),
                    ()=>Deck.Socket(Baited(TunaRig.First)?TunaRig.Second:TunaRig.First),"Anchor first, or the bait trail washes away"),
                new TutorialStep("Throw bait from the tub",()=>rig().Slick>=TunaRig.Enough || Got(TunaStage.Fight),tub,"A handful every second or two"),
                new TutorialStep("Keep throwing until one bites",()=>Got(TunaStage.Fight),tub,""),
                new TutorialStep("Clear the other line",()=>Got(TunaStage.Dart) || !Baited(Other()),()=>Deck.Socket(Other()),"Crossed lines cut each other"),
                new TutorialStep("Take the rod",()=>Mine() || Got(TunaStage.Side),()=>Deck.Socket(On().Rod),"The boat follows the fish herself here"),
                new TutorialStep("Wind while it rests",()=>Got(TunaStage.Circle)),
                new TutorialStep("Wind while the rod lifts",()=>Got(TunaStage.Side),fact:"Any other time wears the line"),
                new TutorialStep("Take the harpoon",()=>Armed() || Got(TunaStage.Dart),()=>TunaRig.Rack,"A real one dives again if you dawdle"),
                new TutorialStep("Harpoon it behind the fin",()=>Got(TunaStage.Dart),rail,""),
                new TutorialStep("Gaff the head",()=>Got(TunaStage.Gaffed),rail,""),
                new TutorialStep("Rope the tail",()=>Got(TunaStage.Roped),rail,""),
                new TutorialStep("Cut the gills",()=>Got(TunaStage.Deck) || On()?.Cut==true,rail,"A tuna that bled sells for more"),
                new TutorialStep("Let it bleed",()=>Got(TunaStage.Deck) || On()?.Bled>=1 || On()?.Pulls>0,fact:"Towing it slowly is faster"),
                new TutorialStep("Haul it aboard",()=>Got(TunaStage.Deck),()=>TunaRig.Gate+V.UnitY*Hand,"In a crew, everyone pulls"),
                new TutorialStep("Gut it",()=>Packed() || On()?.Guts>=TunaRig.Cuts,()=>TunaRig.Bed+V.UnitY*.6f,""),
                new TutorialStep("Pack four loads of ice",Packed,()=>rig().Carries(Me())?TunaRig.Bed+V.UnitY*.6f:IceStation.Opening,"Iced within four minutes, it pays most")},
                Help,Back,fish.Center,Course(w,Fishery.Flat(fish.Center),200));
            int Back(int at)
            {
                if(Packed())return at;
                var f=On();
                if(f==null)return at>2?0:at>0 && !(Baited(TunaRig.First) || Baited(TunaRig.Second))?0:at; // It got away, or both baits are in.
                return f.Stage<TunaStage.Side?at<5?at:Mine()?Math.Min(at,f.Stage==TunaStage.Fight?5:6):4: // Someone has to wind.
                    f.Stage==TunaStage.Side?at==8 && !Armed()?7:at:
                    f.Stage==TunaStage.Dart && at>9?9:at;                                 // The gaff was let go.
            }
        }
        const float Follow=3.6f;                      // Speed after a hooked tuna, metres a second. 7 knots.
        const float Tired=.6f;                        // Strength the first tuna takes the bait with, 0 to 1.
        const float Drain=150;                        // Metres of open water ahead when she tows it to bleed.

        /// <summary>The two repair games on Tin Minnow: weed on the engine's intake, then a leak on the port side.</summary>
        public static Tutorial Repairs(Watch w)
        {
            const int port=Bilge.Port;                // The side that leaks.
            bool fouled=false,holed=false;            // The lesson has clogged the intake, and has opened the leak.
            bool Clear()=>fouled && w.Readings.Blocked==0;
            bool Sealed()=>holed && !w.Risk.Water.Open(port);
            bool Hung()=>w.Readings.Plate(port)!=0 || Sealed(); // The plate is over the leak.
            bool Patched()=>Player(w).Patch!=0 || Hung(); // The patch has been taken, or used.
            Func<V?> hatch=()=>w.Readings.Engineer!=0?null:Deck.Hatch+V.UnitY*Hand, // Neither marker covers the work once the player is at it.
                leak=()=>Danger.Nearby(Player(w).Pos)==port?null:Danger.Seam(port)+V.UnitY*.6f;
            void Help(Frame hull)
            {
                if(!fouled){fouled=true;w.Risk=new Danger{Enabled=1,Until=-5000};w.Foul();} // Until: no storm today, but surges as always.
                if(Clear() && !holed){holed=true;w.Risk.Water.Holes|=port;}
                w.Risk.Water.Left=Math.Min(w.Risk.Water.Left,Most); // Without this she would sink in little over a minute.
            }
            return new Tutorial(TutorialKind.Repairs,"Now start the pump at the hatch",new[]{
                new TutorialStep("Open the stern hatch",()=>w.HatchOpen || Patched(),hatch,"The intake and the patches are there"),
                new TutorialStep("Pull out three strands",Clear,hatch,"The further it comes, the closer"),
                new TutorialStep("Take a patch",Patched,hatch,"She has sprung a leak to port"),
                new TutorialStep("Hang it over the leak",Hung,leak,""),
                new TutorialStep("Tighten all four bolts, twice",Sealed,leak,"Lean on it when a surge comes")},
                Help,at=>at>3 || Patched()?at:w.HatchOpen?Math.Min(at,2):0);
        }
        const int Most=1500;                          // Most water the repair lesson lets in on the port side, in the units of Bilge. She is slow from 2500 and goes down from 5000.

        // ---- Blue Heron ----
        // A place on her deck, or in her hold when low. x, z: model metres, as in HeronDeck.
        static Func<V?> Post(float x,float z,bool low=false)=>Spot(new V(x,low?HeronHull.Low:0,z-HeronHull.Mid));
        static readonly Func<V?> drum=Post(-.48f,1.45f);
        // A course from here that stays clear of land. from: start. metres: how far. Degrees.
        static float Course(Watch w,V from,float metres)
        {
            for(int c=0;c<360;c+=15)if(Autopilot.Clear(from,from+Soundings.Unit(c)*metres,w.Bottom))return c;
            return 0;
        }
        static Population.School Herring(Watch w)=>w.Grounds.Groups.First(g=>g!=null && g.Species==StockKind.Herring);

        /// <summary>The Blue Heron's ring net, and her deck and hold down to a latched rack.</summary>
        public static Tutorial Ring(Watch w)
        {
            var fish=Herring(w);
            HeronWatch P()=>w.Ship.Plant;
            Hand Me()=>P().Crew[Array.FindIndex(w.Crew,s=>s.Id!=0)];
            bool Below()=>Me().Lower;
            bool Racked()=>P().Count.Any(n=>n>0);
            bool Down()=>P().Raw+P().Sorted+P().Cut+P().Boxes>0; // A box of them has gone down the hatch.
            bool Boxed()=>P().Boxes>0;                // A box is packed, wherever it is now.
            bool Sent()=>P().Waiting>0 || Boxed() && Below() || Racked(); // It went down the chute.
            return new Tutorial(TutorialKind.Ring,"Tin Minnow's net and line don't fit her",new[]{
                new TutorialStep("Shoot the net",()=>P().NetPhase>0,drum),
                new TutorialStep("Let the net settle",()=>P().NetPhase==2 || w.Ship.Aboard>0,fact:Salmon),
                new TutorialStep("Haul the net",()=>P().NetPhase==3 || w.Ship.Aboard>0,drum),
                new TutorialStep("Wait for the fish",()=>w.Ship.Aboard>0),
                new TutorialStep("Take a deck pusher",()=>w.Ship.Trawl.Pushers.Any(p=>p.Seat>=0) || Down(),Post(HeronTrawl.Rack.X,HeronTrawl.Rack.Y)),
                new TutorialStep("Push them down the hatch",Down,Post(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2)),
                new TutorialStep("Sort a box",()=>P().Sorted+P().Cut>0 || Boxed(),Post(-1.77f,5.17f),"Fish go forward, rubbish over the side"),
                new TutorialStep("Gut it",()=>P().Cut>0 || Boxed(),Post(-1.77f,6.67f),"Draw the knife along the yellow line"),
                new TutorialStep("Ice it and take it",Boxed,Post(-1.77f,8.17f),"Fish lose value after four minutes"),
                new TutorialStep("Send it down the chute",Sent,Post(1.13f,8.67f)),
                new TutorialStep("Climb down to the hold",()=>Below() || Racked(),Post(1.58f,3.45f)),
                new TutorialStep("Take the box",()=>Me().Box || Racked(),Post(.98f,8.67f,true)),
                new TutorialStep("Open a rack",()=>P().Shut.Any(s=>!s) || Racked(),Bay),
                new TutorialStep("Stow the box",Racked,Bay),
                new TutorialStep("Shut the rack",()=>w.Ship.Booked>0,Bay,"Open racks spill when she rolls")},
                hull=>{if(w.Ship.Aboard==0)Keep(fish,Fishery.Flat(hull.World(HeronShip.RingCentre)));},
                at=>at>0 && at<4 && w.Ship.Aboard==0 && P().NetPhase==0?0:at,Fishery.Flat(fish.Center-HeronShip.RingCentre));
            V? Bay() // The rack in use, or the nearest one on the port side.
            {
                int b=Array.FindIndex(P().Count,n=>n>0);
                if(b<0){b=Array.FindIndex(P().Shut,s=>!s);if(b<0)b=1;}
                return new V(HeronDeck.Side(b)*1.1f,HeronHull.Low+Hand,HeronDeck.BayZ[b]-HeronHull.Mid);
            }
        }
        /// <summary>Her trawl, or with shrimp the shrimp net and its sorting table.</summary>
        public static Tutorial Tow(Watch w,bool shrimp)
        {
            var fish=shrimp?w.Grounds.Groups.First(g=>g!=null && g.Species==ShrimpGround.Kind):Herring(w);
            V pen=Fishery.Flat(fish.Center);
            float gone=shrimp?50:30;                  // Metres she starts short of the fish. The shrimp net needs time to sink.
            float course=Course(w,pen,Past);          // Every way in is open water, because the grounds are.
            HeronWatch P()=>w.Ship.Plant;
            HeronTrawl T()=>w.Ship.Trawl;
            bool Fitted()=>T().On && T().Shrimping==shrimp;
            bool Ashore()=>T().Landed || Spilt();     // The cod end is on deck, or already open.
            bool Spilt()=>T().Open || T().Loose.Count>0 || w.Ship.Aboard>0 && T().Bag==0;
            bool Down()=>P().Raw+P().Sorted+P().Cut+P().Boxes>0; // Some have gone down the hatch.
            void Help(Frame hull)
            {
                if(P().NetPhase<3 && !Ashore())Keep(fish,pen);
                bool tow=(P().NetPhase==1 || P().NetPhase==2) && T().Bag<Enough;
                if(tow && w.Path==null)           // Through the fish and out the other side. Again if she missed.
                {
                    V to=pen-Fishery.Flat(hull.Origin);
                    w.Lead(pen+(to.Length()>1?V.Normalize(to):Soundings.Unit(course))*Past,hull,Pace);
                }
                if(!w.Led)return;                 // No path, or one the player drew.
                w.Path.Still=!tow;                // Stops for the haul.
                if(P().NetPhase==0)w.DropPath(PathEnd.Arrived);
            }
            var steps=new[]{
                new TutorialStep(shrimp?"Fit the shrimp net":"Fit the trawl",Fitted,drum),
                new TutorialStep(shrimp?"Shoot the shrimp net":"Shoot the trawl",()=>P().NetPhase>0,drum),
                new TutorialStep(shrimp?"Tow along the bottom":"Tow through the school",()=>T().Bag>=Enough || Ashore(),
                    fact:shrimp?"Slow sinks the net, fast lifts it":"The boat steers herself here"),
                new TutorialStep(shrimp?"Haul the shrimp net":"Haul the trawl",()=>P().NetPhase==3 || Ashore(),drum),
                new TutorialStep("Stand clear of the stern",Ashore),
                new TutorialStep("Untie the cod end",Spilt,Post(HeronTrawl.Knot.X,HeronTrawl.Knot.Y)),
                new TutorialStep("Take a deck pusher",()=>T().Pushers.Any(p=>p.Seat>=0) || T().Loose.Count==0 && Down(),Post(HeronTrawl.Rack.X,HeronTrawl.Rack.Y)),
                new TutorialStep("Push them down the hatch",()=>Down() && (shrimp || T().Loose.Count==0 && !T().Landed),
                    Post(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2))}.ToList();
            if(shrimp)steps.Add(new TutorialStep("Clear crabs and fish off",()=>P().Sorted+P().Cut+P().Boxes>0,Post(-1.77f,5.17f),"Grab crabs from behind, they pinch"));
            return new Tutorial(shrimp?TutorialKind.Shrimp:TutorialKind.Trawl,"Sort, gut, ice and stow the catch",steps.ToArray(),Help,
                at=>at>1 && at<5 && !Ashore() && P().NetPhase==0?1:at,pen-Soundings.Unit(course)*gone,course);
        }
        /// <summary>Pole fishing for skipjack in Noio Bay, beside a school that stays put and hungry. The bait is aboard already.</summary>
        public static Tutorial Poles(Watch w)
        {
            const int enough=3;                       // Fish that make the lesson.
            var fish=w.Grounds.Groups.First(g=>g!=null && g.Species==PoleRig.Skipjack);
            var beside=new V(12,0,-2);                // Where the school feeds, deck metres: off the starboard side, by the poles.
            PoleRig R()=>w.Ship.Plant.Poles;          // Null until her first tick in the bay.
            int Landed()=>R()==null?0:R().Poles.Sum(p=>p.Landed);
            int Mine()=>R()==null?-1:R().Held(Array.FindIndex(w.Crew,s=>s.Id!=0)); // The pole in hand, or -1.
            bool Wet()=>Mine()>=0 && R().Poles[Mine()].Phase is PolePhase.Down or PolePhase.Bite; // The hook is on the water.
            Func<V?> well=Post(PoleRig.Well.X,PoleRig.Well.Y);
            bool fed=false;                           // They have had their first scoops.
            void Help(Frame hull)
            {
                if(R()==null)return;
                R().Fill(PoleRig.Tank);
                fed|=R().Throws>1;
                if(Landed()>=enough)return;
                w.Hold(fish,Fishery.Flat(hull.World(beside)));
                if(fed)R().Tease();
            }
            return new Tutorial(TutorialKind.Poles,"Sort, gut, ice and stow the catch",new[]{
                new TutorialStep("Turn on the spray",()=>R()?.Spray==true,well,"It hides the boat from the fish"),
                new TutorialStep("Throw bait twice",()=>fed,well,"Real trips: net the bait inshore first"),
                new TutorialStep("Take a pole",()=>Mine()>=0,Post(PoleRig.Rail[2].X,PoleRig.Rail[2].Y),"In a crew, one keeps throwing bait"), // The third pole. Fish from the first two drop through the hatch by themselves.
                new TutorialStep("Look down at the water",()=>Wet() || Landed()>0,fact:"The hook goes where you look"),
                new TutorialStep("Bite? Look up fast",()=>Landed()>0,fact:"The hook has no barb, so hurry"),
                new TutorialStep("Swing three catches aboard",()=>Landed()>=enough,fact:"Nobody should stand behind you"),
                new TutorialStep("Hang up the pole",()=>Mine()<0,fact:""),
                new TutorialStep("Throw them down the hatch",()=>w.Ship.Trawl.Loose.Count==0 && !Array.Exists(R().Poles,p=>p.Phase==PolePhase.Fly),Post(0,(HeronTrawl.HatchAft+HeronTrawl.HatchFore)/2))}, // The last fish may still be in the air.
                Help,at=>at is >2 and <6 && Mine()<0?2:at,Fishery.Flat(fish.Center));
        }

        const float Pace=1.42f;                       // Towing speed, metres a second. 2.8 knots. The winch works under 3.
        const float Past=75;                          // Metres she tows on past the fish, so the net, 30 m behind, goes through them.
        const int Enough=8;                           // Fish or scoops that make a haul worth the lesson.

        /// <summary>The Northbound's crab pots, sorting table and live wells.</summary>
        public static Tutorial Pots(Watch w)
        {
            NorthboundShip S()=>w.Crab;
            bool Wet()=>S().Pots.Any(p=>p.State==CrabPotState.Down);
            bool Packed()=>S().Live.Any(b=>b.Place!=BasketPlace.None);
            bool Up()=>S().Table>0 || Packed();       // The pot has been lifted and emptied.
            bool Rail(SetPhase from)=>S().Rail>=0 && S().Pose.Phase>=from;
            bool Placed(params BasketPlace[] any)=>S().Live.Any(b=>any.Contains(b.Place));
            bool Below()=>Player(w).Pos.Y<-1;
            Func<V?> rail=Spot(NorthboundHull.Guide),table=Spot(NorthboundHull.Sorting);
            return new Tutorial(TutorialKind.Crab,"Set the next pots and come back",new[]{
                new TutorialStep("Put a pot out",()=>S().Rail>=0 || Wet() || Up(),rail),
                new TutorialStep("Tip it over the side",()=>Wet() || Up(),rail),
                new TutorialStep("Lift the full pot",()=>S().Rail>=0 || Up(),rail,"This one filled early. Most take four minutes"),
                new TutorialStep("Hook the buoy line",()=>Rail(SetPhase.Feeding) || Up(),rail),
                new TutorialStep("Lead the line in",()=>Rail(SetPhase.Gate) || Up(),rail),
                new TutorialStep("Haul the pot up",()=>Rail(SetPhase.Landing) || Up(),rail),
                new TutorialStep("Lower it and latch it",Up,rail),
                new TutorialStep("Throw back the small ones",()=>S().Back.Count==0,table,"Females go back too"),
                new TutorialStep("Pack the crab",Packed,table),
                new TutorialStep("Lower the basket",()=>Placed(BasketPlace.Receiver,BasketPlace.Well),Spot(NorthboundHull.Intake)),
                new TutorialStep("Climb down to it",()=>Below() || Placed(BasketPlace.Well),Spot(NorthboundHull.Ladders[1])),
                new TutorialStep("Carry it to a well",()=>Placed(BasketPlace.Well),()=>Placed(BasketPlace.Receiver)?NorthboundHull.Receiver+V.UnitY*Hand:NorthboundHull.Well(0)+V.UnitY*Hand),
                new TutorialStep("Latch it",()=>S().Booked>0,
                    ()=>NorthboundHull.Well(Enumerable.Range(0,NorthboundShip.Baskets).FirstOrDefault(i=>S().InWell(i)>=0 && !S().Live[S().InWell(i)].Latched)%NorthboundShip.Wells)+V.UnitY*Hand, // The well that holds the loose basket.
                    "A minute without water halves the price")},
                hull=>{if(!Up())w.Park(hull);if(S().Rail<0 && Wet() && !Up() && S().BuoyCrab<NorthboundShip.PerBasket)S().Ripen();},
                at=>at==6 && !Up() && S().Rail>=0 && S().Pose.Phase<SetPhase.Landing?5:at, // It missed the table and is lifted again.
                CrabGround.All[0].Point,stand:NorthboundHull.Clear);
        }
    }

    public sealed partial class Watch
    {
        /// <summary>Host. Drops the anchor without the captain's order, for a tutorial. Does nothing while somebody steers. f: the hull now.</summary>
        public void Park(Frame f){if(Pilot==0)DropAnchor(f);}
        /// <summary>Host. Land or being stuck stopped Lead, or land is in its way. She waits until the player has taken the wheel and left it again.</summary>
        public bool Blocked {get;private set;}
        // Holds a charted school in one place, which Tutorial.Keep cannot: it swims round its den by the clock. Written in NoioFish.cs.
        // Tools/Operations builds without that file, where this call drops out.
        partial void Pin(Population.School fish,V at);
        internal void Hold(Population.School fish,V at)=>Pin(fish,at); // For Tutorial. at: world metres.
        bool led;                                     // Lead made the newest path. False once the player draws one.
        /// <summary>Host. She is on a path that Lead made, so a tutorial may change or end it. Never true for one the player drew.</summary>
        public bool Led=>led && Path!=null;
        /// <summary>
        /// Host. The boat steers herself straight to a place, for a tutorial. Unlike TakePath nobody has to stand at the chart.
        /// Call it every tick she should be under way. She keeps the path she has, and somebody at the wheel steers her instead.
        /// to: world metres. f: the hull now. pace: metres a second.
        /// </summary>
        public void Lead(V to,Frame f,float pace)
        {
            if(Path!=null || Pilot!=0)return;
            Blocked|=PathOver is PathEnd.Land or PathEnd.Stuck || !Autopilot.Clear(Fishery.Flat(f.Origin),Fishery.Flat(to),Bottom);
            if(Blocked){Throttle=Rudder=0;Risk.Auto=0;return;}
            Path=new Autopilot(f.Origin,new[]{to}){Pace=pace};led=true;PathOver=PathEnd.None;Risk.Auto=0;
        }
    }
}
