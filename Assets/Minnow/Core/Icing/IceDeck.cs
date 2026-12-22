using System;

namespace Minnow.Icing
{
    // The shared NB-01 "B" test deck. All positions are metres from the centre of the transom at
    // deck height: F forward, S starboard, U up. Unity local xyz = S, U, F.
    public static class IceDeck
    {
        public const double
            HalfBeam = 4.8,     // m, centreline to the deck edge over the parallel part of the hull
            TaperF = 24,        // m, F where the bow starts to narrow
            Taper = .3,         // m of half width lost per metre forward of TaperF
            Stern = .3,         // m, furthest aft anything on deck can be
            Bow = 31,           // m, furthest forward
            Body = .28,         // m, radius of a crew member (NB-01 capsule diameter .56)
            Sill = .2,          // m, how far inboard of the edge a low sill stops sliding ice
            RackAft = 3.6, RackFore = 8, RackHalf = 2.2,                     // m, pot stack footprint
            HouseAft = 19, HouseFore = 25.4, HousePort = -2.95, HouseStbd = 3.7, // m, wheelhouse footprint
            TableAft = 9.95, TableFore = 12.05, TableIn = 2.35,              // m, pot landing table, open to the rail
            PostF = 12.5, PostS = -.8, PostR = .45;                          // m, crane pedestal centre and radius

        // Deck half width in metres at a station F.
        public static double Half(double f) => HalfBeam - Math.Max(0, f - TaperF) * Taper;

        // True when a crew member can stand here. pad is the body radius in metres.
        public static bool Clear(double s, double f, double pad = Body)
        {
            if (f < Stern + pad || f > Bow - pad || Math.Abs(s) > Half(f) - pad) return false;
            if (f > RackAft - pad && f < RackFore + pad && Math.Abs(s) < RackHalf + pad) return false;
            if (f > HouseAft - pad && f < HouseFore + pad && s > HousePort - pad && s < HouseStbd + pad) return false;
            if (f > TableAft - pad && f < TableFore + pad && s > TableIn - pad) return false;
            double ds = s - PostS, df = f - PostF, r = PostR + pad; // offsets from the pedestal, m, and its padded radius
            return ds * ds + df * df > r * r;
        }

        // Slides a loose piece that has drifted into something solid back out of the nearest face.
        public static void Eject(ref double s, ref double f)
        {
            const double gap = .3; // m kept between the piece and the face so a pusher can get at it
            if (f > TableAft - gap && f < TableFore + gap && s > TableIn - gap)
            {
                // The table runs to the rail, so ice leaves along the deck and never through the side.
                if (s - (TableIn - gap) < .25) s = TableIn - gap;
                else f = f < (TableAft + TableFore) / 2 ? TableAft - gap : TableFore + gap;
            }
            Box(ref s, ref f, -RackHalf - gap, RackHalf + gap, RackAft - gap, RackFore + gap);
            Box(ref s, ref f, HousePort - gap, HouseStbd + gap, HouseAft - gap, HouseFore + gap);
        }
        static void Box(ref double s, ref double f, double s0, double s1, double f0, double f1)
        {
            if (s <= s0 || s >= s1 || f <= f0 || f >= f1) return;
            double a = s - s0, b = s1 - s, c = f - f0, d = f1 - f, least = Math.Min(Math.Min(a, b), Math.Min(c, d)); // depth past each face, m
            if (least == a) s = s0; else if (least == b) s = s1; else if (least == c) f = f0; else f = f1;
        }
    }

    // Running total of weights and where they act. Every load is added exactly once.
    public struct Mass
    {
        public double Kg,        // kg, total
            S, F, U,             // kg*m, sum of mass times position on each axis
            SS, FF, UU;          // kg*m^2, sums of mass times position squared, used for inertia
        public void Add(double kg, double s, double f, double u)
        {
            Kg += kg; S += kg * s; F += kg * f; U += kg * u;
            SS += kg * s * s; FF += kg * f * f; UU += kg * u * u;
        }
        public void Add(Mass m)
        {
            Kg += m.Kg; S += m.S; F += m.F; U += m.U; SS += m.SS; FF += m.FF; UU += m.UU;
        }
    }
}
