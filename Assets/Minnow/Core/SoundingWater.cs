using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The Sounding: a drowned red coast with a tide far too big for it, beside a trench with no charted bottom.
    // Real places behind it: the Bay of Fundy (tide, red cliffs, flowerpot rocks, herring weirs), the survey pier at Seward,
    // and the Newfoundland houses that families floated to new harbors. See Docs/Sounding.md.
    // World points are hull world metres. Chart points are metres east and north of the south-west corner.
    // Only the map for now. It becomes an IPracticeWater, and a row in Region.All, once the look is approved.
    public static class SoundingWater
    {
        public const string Id="q6.the-sounding.01";
        public const float Width=2000,Height=1500, // Size of the chart, metres. Its edges are closed.
            Tide=12;                               // Metres from low water, which is world height 0, up to the high-water mark on the rock.
        // e,n: chart metres. The boat starts at P(225,300), as in every region.
        public static V P(float e,float n)=>BellWater.P(e,n);
        public static V EN(V p)=>BellWater.EN(p); // World point to chart metres, X east and Z north.

        // Shores and piers at the waterline. Boats stop at these lines.
        public static readonly V[][] Land={
            // 0, mainland. The Split is the hooked cape whose tip is at 850 east, 765 north. Old Harbor is the bay at 500 east, 1110 north.
            new[]{P(0,0),P(420,0),P(380,70),P(250,110),P(110,180),P(60,260),P(45,380),P(70,500),P(110,590),P(150,650),P(210,720),
                P(180,830),P(250,930),P(360,980),P(420,1090),P(560,1130),P(640,1060),P(700,940),P(760,830),P(830,760),P(870,770),
                P(860,870),P(820,980),P(850,1100),P(960,1210),P(1120,1260),P(1260,1380),P(1300,1500),P(0,1500)},
            // 1, Weir Island.
            new[]{P(560,150),P(620,260),P(740,330),P(880,340),P(960,260),P(1080,250),P(1120,150),P(1000,70),P(820,60),P(660,80)},
            // 2, the pier, and 3, the station's quay, in the same places as in the other regions.
            new[]{P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)},
            new[]{P(128,326),P(187,326),P(187,350),P(128,350)},
            // 4, the long lamp-lit trestle from the quay to the shore.
            new[]{P(140,350),P(148,350),P(148,638),P(140,638)}
        };
        // Something round that stands or floats in the water.
        public readonly struct Mark
        {
            public readonly V Point;      // Middle, world metres.
            public readonly float Radius, // Widest reach at any height, metres. Boats stop here.
                Tall;                     // Height above low water, metres.
            public Mark(float e,float n,float radius,float tall){Point=P(e,n);Radius=radius;Tall=tall;}
        }
        // Flowerpot rocks: narrow at the foot, widest above the high-water mark, with trees on top.
        public static readonly Mark[] Pots={
            new Mark(330,640,9,22),new Mark(365,695,12,27),new Mark(412,662,8,20),new Mark(300,765,10,25),
            new Mark(900,690,14,34),new Mark(950,642,10,27),new Mark(906,606,7,19),
            new Mark(700,385,9,21),new Mark(762,402,7,18)};
        // Herring weirs: rings of tall stakes hung with net.
        public static readonly Mark[] Weirs={new Mark(480,325,22,15),new Mark(470,890,24,15)};
        // Houses afloat on log rafts and barrels. They change harbors, so each one is a model of its own.
        public static readonly Mark[] Houses={
            new Mark(182,420,8,10),new Mark(203,452,8,10),new Mark(180,492,8,11),new Mark(208,530,8,10),new Mark(184,572,8,10)};

        public static readonly string[] Names={"Under the Split","Outside the pots","Old Harbor"};
        // Clear ways out from the berth, one for each name.
        public static readonly V[][] Routes={
            new[]{Harbor.Berth,P(420,420),P(700,600),P(882,730),P(1100,800),P(1450,800)},
            new[]{Harbor.Berth,P(420,420),P(700,480),P(1000,500),P(1450,800)},
            new[]{Harbor.Berth,P(420,420),P(560,760),P(530,1000)}};

        // Metres from p to the nearest shore, rock, weir, house or chart edge. Negative inside one.
        public static float Clearance(V p)
        {
            p=Fishery.Flat(p);
            V a=EN(p); // The same point in chart metres.
            float g=Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z)); // Smallest distance so far.
            foreach(var poly in Land)g=Min(g,BellWater.Gap(p,poly));
            foreach(var marks in new[]{Pots,Weirs,Houses})foreach(var m in marks)g=Min(g,V.Distance(p,m.Point)-m.Radius);
            return g;
        }
    }
}
