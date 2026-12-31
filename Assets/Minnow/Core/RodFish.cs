using System;

namespace Minnow
{
    /// <summary>
    /// The other kinds that take a rod's hook beside the mackerel or pollock of its school, and mingle with that school.
    /// Everybody works out the same kind from the trip and the fish's number, so nothing is sent. Guide: Docs/More-Fish.md.
    /// </summary>
    public static class RodFish
    {
        public const int Lesson=4;                  // The first fish hooked on a trip are always of the school, because the first trip's tips are about them.
        // Kinds of each region and how many of 100 fish they are, on average. At most six, because a fish in the tub has three bits, see CatchHold.Sort.
        static readonly (MarketFish Kind,int Share)[]
            gull={(MarketFish.Haddock,14),(MarketFish.Redfish,8),(MarketFish.StripedBass,5),(MarketFish.Sculpin,5)},
            bell={(MarketFish.BlackSeaBass,14),(MarketFish.Haddock,8),(MarketFish.StripedBass,5),(MarketFish.Sculpin,4)},
            needle={(MarketFish.Haddock,12),(MarketFish.Redfish,8),(MarketFish.Wolffish,6),(MarketFish.CuckooWrasse,6)},
            strait={(MarketFish.BlackRockfish,18),(MarketFish.KelpGreenling,6),(MarketFish.IrishLord,4)},
            shelf={(MarketFish.AtkaMackerel,16),(MarketFish.BlackRockfish,8),(MarketFish.IrishLord,5)},
            sounding={(MarketFish.BlackRockfish,18),(MarketFish.KelpGreenling,5),(MarketFish.Lingcod,4)},
            none={};
        public static (MarketFish Kind,int Share)[] In(RegionId place)=>place switch{RegionId.GullInlet=>gull,RegionId.BellBank=>bell,RegionId.NeedleSound=>needle,
            RegionId.IceStrait=>strait,RegionId.WhiteShelf=>shelf,RegionId.TheSounding=>sounding,_=>none};

        /// <summary>
        /// Which sort a fish is: 0 a mackerel, 1 a pollock, and from 2 on the kinds of In(place) in their order.
        /// trip: the trip's seed. fish: its number on the trip, from 1. pollock: it bit in a school of pollock.
        /// </summary>
        public static int Sort(RegionId place,int trip,int fish,bool pollock)
        {
            int school=pollock?1:0;
            if(fish<=Lesson)return school;
            uint n=unchecked((uint)(trip*73856093^fish*19349663)); // Scrambled identity of this fish. Other factors than FishMark.Roll, so that no kind has its own sizes.
            n^=n>>16;n*=0x45d9f3b;n^=n>>16;
            int draw=(int)(n%100);var kinds=In(place);
            for(int i=0;i<kinds.Length;i++)if((draw-=kinds[i].Share)<0)return i+2;
            return school;
        }
        /// <summary>The kind behind a sort in a region.</summary>
        public static MarketFish Kind(RegionId place,int sort)
        {
            var kinds=In(place);
            return sort<2 || sort-2>=kinds.Length?sort==1?MarketFish.Pollock:MarketFish.Mackerel:kinds[sort-2].Kind;
        }
        /// <summary>False for a kind that no buyer takes. The ice chest refuses it, and the crew throws it back.</summary>
        public static bool Sells(MarketFish kind)=>!(kind is MarketFish.StripedBass or MarketFish.Sculpin or MarketFish.CuckooWrasse or MarketFish.KelpGreenling or MarketFish.Lingcod or MarketFish.IrishLord);
        /// <summary>It runs down on the hook and has to be pumped up. The rest run across, as mackerel do. In Alaska every rod fish dives, see PollockFight.</summary>
        public static bool Dives(MarketFish kind)=>kind==MarketFish.Pollock || kind>MarketFish.Scallop && !(kind is MarketFish.StripedBass or MarketFish.AtkaMackerel or MarketFish.CuckooWrasse);
        /// <summary>It is drawn among the schools near the top. The others keep to the bottom and are first seen on the hook.</summary>
        public static bool Mingles(MarketFish kind)=>!(kind is MarketFish.Sculpin or MarketFish.IrishLord or MarketFish.Wolffish or MarketFish.Lingcod);
    }

    public partial struct Fishery
    {
        /// <summary>Sort and kind of the fish on rod or in hands r, see RodFish. Without a fish, that of its school.</summary>
        public int Sort(Rod r)=>RodFish.Sort(Region.Now.Id,TripSeed,r.Fish,r.Pollock);
        public MarketFish Kind(Rod r)=>RodFish.Kind(Region.Now.Id,Sort(r));
    }
}
