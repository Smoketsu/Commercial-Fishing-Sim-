using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Saved by number in the company's contracts. Add new ones at the end of each list and never renumber.
    public enum RegionId : byte { GullInlet, BellBank, NeedleSound, IceStrait }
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

    // A place contracts are fished in. One row in All puts it into the generator.
    public sealed partial class Region
    {
        public RegionId Id;          // Number used in saves.
        public string Code;          // Stable text name, the same as its water class uses.
        public string Name;          // Shown to players.
        public int From;             // First contract that may go here.
        public bool Open;            // False until the crew can really sail there. A closed region is never offered.
        public MarketFish[] Fish;    // Fish its water holds.
        public TripWeather[] Weather;// Weather a contract here can have. One is picked, each as likely as the next.
        public ThreatRule[] Threats=Array.Empty<ThreatRule>();

        public static readonly Region[] All={
            new Region{Id=RegionId.GullInlet,Code="q1.gull-inlet.01",Name="Gull Inlet",From=1,Open=true,
                Fish=new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Cod,MarketFish.Halibut,MarketFish.KingCrab},
                Weather=new[]{TripWeather.Fair,TripWeather.Unsettled}},
            new Region{Id=RegionId.BellBank,Code="q2.bell-bank.01",Name="Bell Bank",From=2,
                Fish=new[]{MarketFish.Herring},
                Weather=new[]{TripWeather.Unsettled,TripWeather.Rough},
                Threats=new[]{new ThreatRule(ThreatKind.Sharks,MarketFish.Herring,false)}},
            new Region{Id=RegionId.IceStrait,Code="q4.ice-strait.01",Name="Ice Strait",From=4,
                Fish=new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Cod,MarketFish.Halibut},
                Weather=new[]{TripWeather.Freezing}},
        };
        public static Region Of(RegionId id)=>Array.Find(All,r=>r.Id==id);

        // The region the main game is in. Depth, coast, fish grounds and chart all follow it.
        public static Region Now {get;private set;}=All[0];
        // Metres of open water to the nearest shore, negative on land. Null in Gull Inlet, which has its own coast code.
        internal static Func<V,float> Coast;
        // Swell from 0 to 1 that a steady wind keeps up at a point, squall or not. Null where the sea is calm between squalls.
        internal static Func<V,float> Breeze;
        public static void Use(RegionId id)
        {
            if(Now.Id==id)return;
            Now=Of(id)??throw new ArgumentOutOfRangeException(nameof(id));
            Coast=Breeze=null;Fill();
        }
        // Written in Region.Water.cs. Tools/Operations builds without that file, where this call drops out.
        static partial void Fill();
        // Moves a swimmer or a floating line off the shore. Points well inside land stay, so nobody is thrown across an island.
        internal static V Wet(V p)
        {
            const float edge=.31f,reach=2,step=.05f; // Gap to keep, farthest correction, and distance used to find the slope.
            for(int i=0;i<4;i++)
            {
                float gap=Coast(p);
                if(gap>=edge || gap<-reach)break;
                var slope=new V(Coast(p+V.UnitX*step)-Coast(p-V.UnitX*step),0,Coast(p+V.UnitZ*step)-Coast(p-V.UnitZ*step));
                if(slope.LengthSquared()<1e-8f)break;
                p+=V.Normalize(slope)*(edge+.01f-gap);
            }
            return p;
        }
    }
}
