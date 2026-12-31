using System;

namespace Minnow
{
    /// <summary>
    /// The other kinds that take a rod's hook beside the mackerel or pollock of its school, and mingle with that school.
    /// The host draws the kind at the strike, from the trip, the fish's number and the depth there, and sends it in the rod. Guide: Docs/More-Fish.md.
    /// </summary>
    public static class RodFish
    {
        public const int Lesson=4;                  // The first fish hooked on a trip are always of the school, because the first trip's tips are about them.
        const float Any=999;                        // No kind here is kept out by water this deep, metres.
        // Kinds of each region, how many of 100 fish they are at most, and the water they live in, metres deep. At most six kinds, because a fish has three bits for it, see Rod.Sort.
        // Region and depth of each have a source in Docs/More-Fish.md. The shares are choices.
        static readonly (MarketFish Kind,int Share,float Least,float Most)[]
            gull={(MarketFish.Haddock,20,30,Any),(MarketFish.StripedBass,6,0,25),(MarketFish.Sculpin,5,0,Any)},
            bell={(MarketFish.Haddock,18,10,Any),(MarketFish.Wolffish,9,0,Any),(MarketFish.ArcticChar,6,0,25),(MarketFish.ShorthornSculpin,4,0,Any)},
            needle={(MarketFish.Haddock,14,10,Any),(MarketFish.Redfish,8,30,Any),(MarketFish.Wolffish,5,0,Any),(MarketFish.ShorthornSculpin,6,0,Any)},
            strait={(MarketFish.BlackRockfish,18,0,Any),(MarketFish.KelpGreenling,7,0,46),(MarketFish.IrishLord,5,0,Any)},
            shelf={(MarketFish.AtkaMackerel,16,15,Any),(MarketFish.BlackRockfish,8,0,Any),(MarketFish.IrishLord,5,0,Any)},
            sounding={(MarketFish.BlackRockfish,14,0,Any),(MarketFish.KelpGreenling,5,0,46),(MarketFish.IrishLord,4,0,Any),(MarketFish.Lingcod,2,10,Any)},
            none={};
        public static (MarketFish Kind,int Share,float Least,float Most)[] In(RegionId place)=>place switch{RegionId.GullInlet=>gull,RegionId.BellBank=>bell,RegionId.NeedleSound=>needle,
            RegionId.IceStrait=>strait,RegionId.WhiteShelf=>shelf,RegionId.TheSounding=>sounding,_=>none};

        /// <summary>
        /// Which sort a fish is: 0 a mackerel, 1 a pollock, and from 2 on the kinds of In(place) in their order.
        /// trip: the trip's seed. fish: its number on the trip, from 1. pollock: it bit in a school of pollock. depth: of the water there, metres.
        /// </summary>
        public static int Sort(RegionId place,int trip,int fish,bool pollock,float depth)
        {
            int school=pollock?1:0;
            if(fish<=Lesson)return school;
            uint n=unchecked((uint)(trip*73856093^fish*19349663)); // Scrambled identity of this fish. Other factors than FishMark.Roll, so that no kind has its own sizes.
            n^=n>>16;n*=0x45d9f3b;n^=n>>16;
            int draw=(int)(n%100);var kinds=In(place);
            for(int i=0;i<kinds.Length;i++)if((draw-=kinds[i].Share)<0)return depth>=kinds[i].Least && depth<=kinds[i].Most?i+2:school; // Out of its depth: one of the school instead.
            return school;
        }
        /// <summary>The kind behind a sort in a region.</summary>
        public static MarketFish Kind(RegionId place,int sort)
        {
            var kinds=In(place);
            return sort<2 || sort-2>=kinds.Length?sort==1?MarketFish.Pollock:MarketFish.Mackerel:kinds[sort-2].Kind;
        }
        /// <summary>False for a kind that no buyer takes. The ice chest refuses it, and the crew throws it back.</summary>
        public static bool Sells(MarketFish kind)=>!(kind is MarketFish.StripedBass or MarketFish.ArcticChar or MarketFish.Sculpin or MarketFish.ShorthornSculpin or MarketFish.KelpGreenling or MarketFish.Lingcod or MarketFish.IrishLord);
        /// <summary>It runs down on the hook and has to be pumped up. The rest run across, as mackerel do. In Alaska every rod fish dives, see PollockFight.</summary>
        public static bool Dives(MarketFish kind)=>kind==MarketFish.Pollock || kind>MarketFish.Scallop && !(kind is MarketFish.StripedBass or MarketFish.ArcticChar or MarketFish.AtkaMackerel);
        /// <summary>It swims in schools off the bottom, so it is drawn among those near the top. The others live on the bottom and are first seen on the hook.</summary>
        public static bool Mingles(MarketFish kind)=>kind is MarketFish.StripedBass or MarketFish.ArcticChar or MarketFish.BlackRockfish or MarketFish.AtkaMackerel;
    }

    public partial struct Fishery
    {
        /// <summary>Kind of the fish on rod or in hands r, see RodFish.</summary>
        public MarketFish Kind(Rod r)=>RodFish.Kind(Region.Now.Id,r.Sort);
    }
}
