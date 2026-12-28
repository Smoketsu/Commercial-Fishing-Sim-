using System;
using System.Linq;
using Minnow.Heron;
using V=System.Numerics.Vector3;

namespace Minnow
{
    /// <summary>
    /// Where the fish of Noio Bay are. Skipjack travel in the blue water outside the reef and drive small fish to the top, so birds show
    /// them. Nehu, the small anchovy that is their bait, keep to the still lagoon. Guide: Docs/Poles.md.
    /// </summary>
    public static class NoioFish
    {
        public const float SeaPace=.8f,BayPace=.12f; // How fast a school of skipjack and of nehu travels, metres a second. Trial.
        public const float SeaRange=55,BayRange=8;   // How far a school of each gets from the middle of its ground, metres. Trial.
        // Fish is the stock of the school that keeps to the ground.
        public static readonly JobSpot[] Sea={Spot("Reef edge",1580,820),Spot("First ledge",1760,1010),Spot("North birds",1700,1150),
            Spot("Blue water",1800,800),Spot("Deep ledge",1800,590),Spot("Point ledge",1760,340)};
        public static readonly JobSpot[] Bay={Spot("Pier lagoon",420,400),Spot("South lagoon",560,300),Spot("Channel side",600,560),Spot("Sandbar edge",360,700)};
        static JobSpot Spot(string name,float east,float north)=>new JobSpot(name,ChartedWater.P(east,north),Population.MaxFish); // east, north: chart metres.

        // The day's schools, to go after the others. first: number of the first one. dice: the day's.
        internal static Population.School[] Open(int first,Random dice)
        {
            return Sea.Select(g=>School(g,PoleRig.Skipjack,SeaPace,SeaRange,9)).Concat(Bay.Select(g=>School(g,PoleRig.Nehu,BayPace,BayRange,4.5f)))
                .Select((s,i)=>{s.Id=first+i;return s;}).ToArray();
            // wide: size of the school, metres.
            Population.School School(JobSpot ground,StockKind kind,float pace,float range,float wide)
            {
                var s=new Population.School{Species=kind,den=ground.Point,range=range,phase=(float)dice.NextDouble()*6.28f,cruise=pace/range,
                    Radius=wide,CoreDepth=kind==PoleRig.Nehu?2:8,netOnly=true};
                s.Center=ChartedWater.Position(s,0);
                s.Start((int)ground.Fish,kind==PoleRig.Nehu?0:(int)ground.Fish); // Gulls dive over what feeds at the top. Over bait they would lead the crew astray.
                return s;
            }
        }
        /// <summary>Which of the two a school at p is. Guests get no species with a school, so they ask Banks.Kind, which asks here.</summary>
        public static StockKind At(V p)=>Bay.Any(g=>Inlet.Range(p,g.Point)<BayRange*3)?PoleRig.Nehu:PoleRig.Skipjack;
    }
    public sealed partial class Watch
    {
        partial void Pin(Population.School fish,V at){fish.den=at;fish.range=0;fish.Alarm=0;}
    }
}
