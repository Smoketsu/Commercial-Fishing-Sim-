using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Saved by number in the company's contracts. Add new ones at the end of each list and never renumber.
    public enum RegionId : byte { GullInlet=0, BellBank=1, NeedleSound=2, IceStrait=3, WhiteShelf=4, TheSounding=5, NoioBay=6 }
    public enum ThreatKind : byte { None, Sharks }
    // Unsettled is the game's original mix: a squall on four days in five. Fair has none. Rough has a strong one every day.
    // Freezing is Unsettled, and spray freezes to the boat.
    public enum TripWeather : byte { Unsettled, Fair, Rough, Freezing }

    // A threat a region allows. The generator picks at most one for a contract.
    public readonly struct ThreatRule
    {
        public readonly ThreatKind Kind; // The threat.
        public readonly MarketFish Fish; // Only contracts for this fish can meet it.
        public readonly bool Ready;      // False until the threat works in the main game. It is never picked before that.
        public ThreatRule(ThreatKind kind,MarketFish fish,bool ready){Kind=kind;Fish=fish;Ready=ready;}
    }

    // One way the day's squall can cross a region. Its middle is within 75 m north or south of this line, see StormFront.
    public readonly struct SquallPath
    {
        public readonly V Point;     // World point it passes in the middle of its day, metres. Zero is Gull Inlet's, off the pier.
        public readonly float Slant; // Metres north it moves for every metre east. Zero runs straight east or west.
        public SquallPath(float x,float z,float slant){Point=new V(x,0,z);Slant=slant;}
    }

    // A place contracts are fished in. One row in All puts it into the generator.
    public sealed partial class Region
    {
        public RegionId Id;          // Number used in saves.
        public string Code;          // Stable text name, the same as its water class uses.
        public string Name;          // Shown to players.
        public int From;             // First contract that may go here.
        public bool Open;            // False until the crew can really sail there. A closed region is never offered.
        public MarketFish[] Fish;    // Fish its water holds. True to the real place it is modelled on, see Docs/Fish-Places.md.
        public MarketFish Rod=MarketFish.Mackerel; // Fish of its rod schools. Gull Inlet has pollock too, see Banks.Kind.
        public MarketFish Protected; // Fish that must go back alive when they take a hook here. None is 0.
        public TripWeather[] Weather;// Weather a contract here can have. One is picked, each as likely as the next.
        public int Share=100;        // Percent of a day's catch in Gull Inlet that is left after the longer run out and home.
        public ThreatRule[] Threats=Array.Empty<ThreatRule>();
        // Ways a squall can go here. The day's seed picks one, each about as often as the next. Several where the fishing grounds do not lie on one line.
        public SquallPath[] Squalls={default}; // Gull Inlet's, unless the row says otherwise.

        public static readonly Region[] All={
            new Region{Id=RegionId.GullInlet,Code="q1.gull-inlet.01",Name="Gull Inlet",From=1,Open=true,
                Fish=new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Cod,MarketFish.Halibut,MarketFish.JonahCrab,MarketFish.Shrimp,MarketFish.Squid,MarketFish.Pollock,MarketFish.Tuna,MarketFish.Scallop},
                Weather=new[]{TripWeather.Fair,TripWeather.Unsettled},
                Threats=new[]{new ThreatRule(ThreatKind.Sharks,MarketFish.Squid,true)}},
            new Region{Id=RegionId.BellBank,Code="q2.bell-bank.01",Name="Bell Bank",From=2,Open=true,Share=50,
                Squalls=new[]{new SquallPath(650,364,.4f)}, // Along the herring grounds, which lie on a line from the quay out to the north-east.
                Fish=new[]{MarketFish.Herring,MarketFish.Scallop},
                Weather=new[]{TripWeather.Unsettled,TripWeather.Rough},
                Threats=new[]{new ThreatRule(ThreatKind.Sharks,MarketFish.Herring,true)}},
            new Region{Id=RegionId.NeedleSound,Code="q3.needle-sound.01",Name="Needle Sound",From=3,Open=true,Share=90,
                Squalls=new[]{new SquallPath(675,-66,-.15f),new SquallPath(675,274,-.1f)}, // Pier hole and South wall, or the north side and Outer needles.
                Fish=new[]{MarketFish.Cod},Protected=MarketFish.Halibut, // Iceland closed the halibut fishery in 2012. Live ones must be let go.
                Weather=new[]{TripWeather.Fair,TripWeather.Unsettled,TripWeather.Rough}},
            new Region{Id=RegionId.IceStrait,Code="q4.ice-strait.01",Name="Ice Strait",From=4,Open=true,Share=80,
                Squalls=new[]{new SquallPath(675,-106,-.1f),new SquallPath(675,404,.1f),new SquallPath(675,674,-.65f)}, // South shore, the middle of the strait, or North wall to Cape race.
                Fish=new[]{MarketFish.Pollock,MarketFish.Herring,MarketFish.Cod,MarketFish.Halibut},Rod=MarketFish.Pollock,
                Weather=new[]{TripWeather.Freezing}},
            new Region{Id=RegionId.WhiteShelf,Code="q5.white-shelf.01",Name="White Shelf",From=5,Open=true,Share=80,
                Squalls=new[]{new SquallPath(675,94,.15f),new SquallPath(675,704,-.3f)}, // Spit shelf, or Priest bank and Outer shelf.
                Fish=new[]{MarketFish.KingCrab},Rod=MarketFish.Pollock,
                Weather=new[]{TripWeather.Rough}},
            new Region{Id=RegionId.TheSounding,Code="q6.the-sounding.02",Name="The Sounding",From=6,Open=true,Share=85,
                Squalls=new[]{new SquallPath(675,124,.15f),new SquallPath(675,414,.15f)}, // Along the town's shore, or Flats edge, Mud line and the salmon runs.
                Fish=new[]{MarketFish.Herring,MarketFish.Cod,MarketFish.Halibut,MarketFish.Salmon},Rod=MarketFish.Pollock,
                Weather=new[]{TripWeather.Fair,TripWeather.Unsettled,TripWeather.Rough}},
            // Open for playtesting. Nobody has played a whole day there by hand yet: Docs/Noio-Bay.md.
            new Region{Id=RegionId.NoioBay,Code="q8.noio-bay.01",Name="Noio Bay",From=8,Open=true,Share=80,
                Fish=new[]{MarketFish.Skipjack},
                Weather=new[]{TripWeather.Fair,TripWeather.Unsettled}},
        };
        public static Region Of(RegionId id)=>Array.Find(All,r=>r.Id==id);
        /// <summary>Some region that is open holds this fish, so a company can be asked for it.</summary>
        public static bool Holds(MarketFish fish)=>Array.Exists(All,r=>r.Open && Array.IndexOf(r.Fish,fish)>=0);

        // The region the main game is in. Depth, coast, fish grounds and chart all follow it.
        public static Region Now {get;private set;}=All[0];
        // Metres of open water to the nearest shore, negative on land. Null in Gull Inlet, which has its own coast code.
        internal static Func<V,float> Coast;
        // Swell from 0 to 1 that a steady wind keeps up at a point, squall or not. Null where the sea is calm between squalls.
        internal static Func<V,float> Breeze;
        // Share of a squall's swell and wind waves that reaches a point, 0 to 1. Null where only the berth is sheltered. Gull Inlet has its own rule.
        internal static Func<V,float> Lee;
        // Metres to the nearest hazard without a collision shape: a reef, a mark or the map's edge. Null in Gull Inlet.
        internal static Func<V,float> Bare;
        // Crab grounds of the region. Null where Gull Inlet's list applies. Always as many as in Gull Inlet, see CrabGround.
        internal static CrabGround[] Crab;
        public static void Use(RegionId id)
        {
            if(Now.Id==id)return;
            Now=Of(id)??throw new ArgumentOutOfRangeException(nameof(id));
            Coast=Bare=Breeze=Lee=null;Crab=null;Fill();
        }
        // Written in Region.Water.cs. Tools/Operations builds without that file, where this call drops out.
        static partial void Fill();
        // Which way open water lies from a point near the shore, one metre long. Zero where the coast gives no direction.
        // gap: Coast or Bare, whichever to move away from.
        static V Offshore(V p,Func<V,float> gap)
        {
            const float step=.05f; // Distance used to find the slope, in metres.
            var slope=new V(gap(p+V.UnitX*step)-gap(p-V.UnitX*step),0,gap(p+V.UnitZ*step)-gap(p-V.UnitZ*step));
            return slope.LengthSquared()<1e-8f?V.Zero:V.Normalize(slope);
        }
        // Keeps the boat off reefs, marks and the edge of the map, which have no collision shape. Does nothing in Gull Inlet.
        // p: middle of the boat. velocity: metres a second. side, reach: water to keep around the middle, in metres. Returns the velocity to sail with.
        // side: off a shore, which has a collision shape. reach: off everything else, where the whole hull must stay clear, whichever way she lies:
        // her farthest corner is 5.7 m from the middle of Tin Minnow, 9.7 m from the Heron's and 17.6 m from the Northbound's.
        public static V Fend(V p,V velocity,float side,float reach)=>Coast==null?velocity:
            Push(p,Push(p,velocity,side,Coast),reach,Bare);
        // room: water to keep around the middle, in metres. distance: Coast or Bare.
        static V Push(V p,V velocity,float room,Func<V,float> distance)
        {
            float gap=distance(p);
            if(gap>=room)return velocity;
            var away=Offshore(p,distance);
            float push=Math.Min(1.5f,(room-gap)*.5f)-V.Dot(velocity,away); // Speed still missing to drift clear.
            return push>0?velocity+away*push:velocity;
        }
        // The boat is close to land or a reef, away from the berth. For the warning on the screen.
        public static bool Shoal(V p)=>Coast!=null && Coast(p)<25 && V.Distance(new V(p.X,0,p.Z),Harbor.Berth)>90;
        // Moves a swimmer or a floating line off the shore. Points well inside land stay, so nobody is thrown across an island.
        internal static V Wet(V p)
        {
            const float edge=.31f,reach=2; // Gap to keep, and farthest correction.
            for(int i=0;i<4;i++)
            {
                float gap=Coast(p);
                if(gap>=edge || gap<-reach)break;
                p+=Offshore(p,Coast)*(edge+.01f-gap);
            }
            return p;
        }
    }
}
