using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The White Shelf: a harbor under a snowy volcanic mountain, a low gravel spit that stops the swell,
    // and open crab water to the east. Modelled on Unalaska and Dutch Harbor. All distances are metres.
    // Draft of the map only. Fish grounds, depth and routes follow once the look is agreed.
    public sealed class WhiteShelf
    {
        public const string Id="q5.white-shelf.01";
        public const float Width=2000,Height=1500; // Size of the chart. Its edges are closed.
        // e,n: metres east and north of the chart's south-west corner. The boat starts at P(225,300), as in every region.
        public static V P(float e,float n)=>BellWater.P(e,n);
        public static V EN(V p)=>BellWater.EN(p); // World point to chart metres, X east and Z north.

        // Outlines that stop boats, by number:
        // 0 harbor shore and the southern hills, 1 Ballast Mountain, 2 the spit, 3 the pier, 4 the buyer's shed, 5 the pot yard.
        public static readonly V[][] Land={
            new[]{P(0,0),P(0,980),P(70,930),P(120,800),P(95,660),P(125,520),P(85,400),P(150,362),P(138,252),P(290,185),
                P(430,95),P(620,60),P(800,130),P(900,90),P(1040,40),P(1120,0)},
            new[]{P(0,980),P(0,1500),P(1250,1500),P(1190,1400),P(1080,1330),P(960,1260),P(820,1290),P(690,1180),P(540,1130),
                P(400,1010),P(260,1040),P(160,960),P(70,930)},
            new[]{P(520,1125),P(600,1000),P(650,860),P(655,740),P(620,640),P(660,610),P(700,700),P(705,860),P(660,1010),P(600,1155)},
            new[]{P(130,283),P(213.68f,283),P(213.68f,317),P(130,317)},
            new[]{P(128,326),P(187,326),P(187,350),P(128,350)},
            new[]{P(90,350),P(187,350),P(187,440),P(110,470)}
        };
        // A rock standing in the sea. It never moves.
        public readonly struct Stack
        {
            public readonly V Point;      // Middle, world metres.
            public readonly float Radius, // Waterline radius that stops boats.
                Tall;                     // Height above the water.
            public Stack(float e,float n,float radius,float tall){Point=P(e,n);Radius=radius;Tall=tall;}
        }
        // The Priest, off the mountain's cape, and its two broken neighbours.
        public static readonly Stack[] Stacks={new Stack(1335,1330,26,58),new Stack(1275,1375,15,24),new Stack(1400,1290,11,9)};
        // Open water kept free of all scenery, for a drifting light that comes later.
        public static readonly V Lantern=P(1610,400);
        public const float LanternRoom=250; // Radius of that water.

        // Metres from p to the nearest coast, stack or chart edge. Negative inside one.
        public static float Clearance(V p)
        {
            p=Fishery.Flat(p);
            V a=EN(p);                                               // The same point in chart metres.
            float g=Min(Min(a.X,Width-a.X),Min(a.Z,Height-a.Z));     // Shortest distance found so far.
            foreach(var s in Stacks)g=Min(g,V.Distance(p,s.Point)-s.Radius);
            foreach(var poly in Land)g=Min(g,BellWater.Gap(p,poly));
            return g;
        }
    }
}
