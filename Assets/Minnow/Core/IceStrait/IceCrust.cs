using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace Minnow.Icing
{
    // The shape of the ice frozen on one patch of the boat: a lumpy crust wrapped round what it sits on, with icicles below.
    // Every point is Base + Grow * fullness, so more ice only moves points. Looks only. Deck metres, as in BoatIce.
    // The visible side of a triangle a,b,c is the one Cross(b-a,c-a) points to, as everywhere in the game.
    public sealed class IceCrust
    {
        public readonly List<V> Base = new List<V>(), Grow = new List<V>();                     // where each point starts, and how far it moves at fullness 1
        public readonly List<int> Crust = new List<int>(), Icicles = new List<int>();           // triangles, three point numbers each
        const float Under = .008f,                                                              // m the bare crust starts below the surface, so its edges disappear into it
            Cell = .05f;                                                                        // m between points along the boat
        readonly Random dice;                                                                   // icicle places and lengths, the same on every screen
        readonly int seed;                                                                      // picks this patch's lumps

        // 1 for 75 kg on each square metre, about the most a crew should ever let build up.
        public static float Fullness(int grams, double area) => (float)Math.Min(1.4, Math.Sqrt(grams * .001 / area / 75));

        // One point of a cross-section.
        struct Row
        {
            public V At, Out,    // place in the cross-section, and the way out of the surface
                Slip;            // the way the crust's last two rows wander along the surface, so its edge is ragged
            public float Deep,   // m of ice at fullness 1
                Run;             // m along the cross-section from its first point
        }

        public IceCrust(int patch)
        {
            seed = 100 + patch; dice = new Random(seed);
            var p = BoatIce.Plan.Patches[patch];
            float side = Math.Sign(p.S), f = (float)p.F;                                        // which side of the boat, and the middle of the patch
            switch (p.Zone)
            {
                case "SR": case "PR":
                    if (Deck.Big)
                    {
                        // Over the flat top of the steel bulwark and part of the way down both faces.
                        float[] s = { 3.26f, 3.26f, 3.26f, 3.26f, 3.27f, 3.38f, 3.49f, 3.5f, 3.5f, 3.5f, 3.5f }, u = { .55f, .57f, .7f, .84f, .94f, .945f, .94f, .8f, .6f, .47f, .45f };
                        Sheet(Flat(s, u, new[] { 0, .07f, .08f, .11f, .16f, .2f, .2f, .16f, .12f, .11f, 0 }, side), f - 2.1f, f + 2.1f, V.UnitZ, .3f);
                        Drip(i => new V(side * 3.5f, .53f, i), new V(side * .06f, 0, 0), f - 1.9f, f + 1.9f, .5f, .13f);
                        Drip(i => new V(side * 3.26f, .63f, i), new V(-side * .035f, 0, 0), f - 1.9f, f + 1.9f, .25f, .2f);
                    }
                    else
                    {
                        // A sleeve round the top rail, with icicles down to the hull's edge, and a crust over that edge.
                        Sheet(Round(side * 2.25f, .98f, .037f, .085f), f - 1.6f, f + 1.6f, V.UnitZ, .3f);
                        Drip(i => new V(side * 2.25f, .955f, i), new V(0, -.03f, 0), f - 1.5f, f + 1.5f, .3f, .085f);
                        float[] s = { 2.19f, 2.19f, 2.19f, 2.2f, 2.25f, 2.31f, 2.35f, 2.35f, 2.3f, 2.3f, 2.3f }, u = { .28f, .3f, .42f, .555f, .575f, .61f, .56f, .52f, .44f, .36f, .34f };
                        Sheet(Flat(s, u, new[] { 0, .05f, .06f, .08f, .11f, .12f, .11f, .09f, .09f, .075f, 0 }, side), f - 1.6f, f + 1.6f, V.UnitZ, .3f, Sheer);
                        Drip(i => new V(side * 2.3f, .42f + Sheer(i), i), new V(side * .04f, 0, 0), f - 1.5f, f + 1.5f, .34f, .1f);
                        Drip(i => new V(side * 2.19f, .36f + Sheer(i), i), new V(-side * .025f, 0, 0), f - 1.5f, f + 1.5f, .2f, .15f);
                    }
                    break;
                case "DR":
                    // Lies over the top of the wound net and hangs off both sides of the drum.
                    Sheet(Arc(f, 1.22f, .74f, .2f), -3.1f, -1.15f, V.UnitX, .3f);
                    foreach (int end in new[] { -1, 1 })
                        Drip(i => new V(i, 1.18f, f + end * .73f), new V(0, 0, end * .05f), -3f, -1.25f, .45f, .12f);
                    break;
                default:
                {
                    // A roof: a sheet with a lip over its side and another over its aft edge.
                    bool big = p.Zone == "HS";                                                  // the Blue Heron's wheelhouse
                    float top = big ? 3.63f : 2.61f, low = big ? 3.36f : 2.51f,                 // m, the roof's top and the underside of its edge
                        edge = big ? 2.35f : 1.6f, aft = big ? 3.35f : .6f, fore = big ? 5.6f : 2.9f, deep = big ? .24f : .13f; // m, half width, aft edge, forward end, ice at fullness 1
                    float[] s = { -.15f, .02f, edge * .25f, edge * .5f, edge * .75f, edge - .06f, edge, edge, edge }, u = { top, top, top, top, top, top, top - .03f, low + .03f, low + .01f }; // a little past the middle, over the other half's ice
                    float[] thick = { 0, deep * .7f, deep * .8f, deep, deep, deep, deep, deep * .7f, 0 };
                    Sheet(Flat(s, u, thick, side), aft + .02f, fore, V.UnitZ, .12f);
                    float[] z = { aft + .9f, aft + .5f, aft + .06f, aft, aft, aft };             // the same roof cut the other way, for the aft lip
                    Sheet(Lip(z, new[] { top, top, top, top - .03f, low + .03f, low + .01f }, new[] { 0, deep * .8f, deep, deep, deep * .7f, 0 }), side > 0 ? -.12f : -edge - .04f, side > 0 ? edge + .04f : .12f, V.UnitX, .12f);
                    Drip(i => new V(side * i, low + .04f, aft), new V(0, 0, -deep * .45f), 0, edge, big ? .6f : .36f, .09f);
                    Drip(i => new V(side * edge, low + .04f, i), new V(side * deep * .45f, 0, 0), aft, fore - .4f, big ? .5f : .3f, .12f);
                    if (!big)
                    {
                        Sheet(Round(side * 1.39f, 2.93f, .027f, .06f), 1.01f, 3, V.UnitZ, .3f); // the low rail round the roof
                        Drip(i => new V(side * 1.39f, 2.91f, i), new V(0, -.02f, 0), 1.05f, 2.9f, .2f, .1f);
                    }
                    break;
                }
            }
        }
        // How much higher Tin Minnow's hull edge is towards the bow than amidships, metres. The same curve as Loft.Shell.
        static float Sheer(float z) => .39f * Math.Min(1, Math.Max(0, (z - 1) / 6.32f));

        // A cross-section given by points with sideways s and height u, from inboard to outboard.
        static Row[] Flat(float[] s, float[] u, float[] deep, float side)
        {
            var rows = new Row[s.Length];
            for (int i = 0; i < s.Length; i++) rows[i] = new Row { At = new V(side * s[i], u[i], 0), Deep = deep[i] };
            return Face(rows, side);
        }
        // The same across the boat: z runs from forward to aft.
        static Row[] Lip(float[] z, float[] u, float[] deep)
        {
            var rows = new Row[z.Length];
            for (int i = 0; i < z.Length; i++) rows[i] = new Row { At = new V(0, u[i], z[i]), Deep = deep[i] };
            return Face(rows, 0);
        }
        // Finds the way out of the surface at each point, and the length walked. turn: the boat's side, or 0 for a walk towards the stern.
        static Row[] Face(Row[] rows, float turn)
        {
            for (int i = 0; i < rows.Length; i++)
            {
                V a = rows[Math.Max(0, i - 1)].At, b = rows[Math.Min(rows.Length - 1, i + 1)].At, d = V.Normalize(b - a); // the walk through this point
                rows[i].Out = turn == 0 ? new V(0, -d.Z, d.Y) : new V(-d.Y * turn, d.X * turn, 0);
                if (i < 2) rows[i].Slip = V.Normalize(rows[0].At - rows[1].At);
                if (i > rows.Length - 3) rows[i].Slip = V.Normalize(rows[rows.Length - 1].At - rows[rows.Length - 2].At);
                if (i > 0) rows[i].Run = rows[i - 1].Run + V.Distance(rows[i].At, rows[i - 1].At);
            }
            return rows;
        }
        // All the way round a pipe along the boat, thicker on top and outboard where the spray comes from.
        static Row[] Round(float s, float u, float radius, float deep)
        {
            var rows = new Row[13];
            for (int i = 0; i < rows.Length; i++)
            {
                double a = -2 * Math.PI * i / (rows.Length - 1);                                // clockwise seen from aft
                var o = new V((float)Math.Cos(a), (float)Math.Sin(a), 0);
                rows[i] = new Row { At = new V(s, u, 0) + o * radius, Out = o, Deep = deep * (.55f + .3f * o.Y + .15f * o.X * Math.Sign(s)), Run = i * .05f };
            }
            return rows;
        }
        // Over the top half of a drum that lies across the boat.
        static Row[] Arc(float z, float u, float radius, float deep)
        {
            var rows = new Row[13];
            for (int i = 0; i < rows.Length; i++)
            {
                double a = Math.PI * (-.06 + 1.12 * i / (rows.Length - 1));                     // from forward, over the top, to aft
                var o = new V(0, (float)Math.Sin(a), (float)Math.Cos(a));
                rows[i] = new Row { At = new V(0, u, z) + o * radius, Out = o, Deep = i == 0 || i == rows.Length - 1 ? 0 : deep * (.45f + .55f * Math.Max(0, o.Y)), Run = i * radius * .29f };
            }
            return rows;
        }

        // Stretches a cross-section from one place to another along the axis. fade: m over which it thins out towards both ends.
        // lift: extra height at each place.
        void Sheet(Row[] rows, float from, float to, V axis, float fade, Func<float, float> lift = null)
        {
            int first = Base.Count, steps = (int)Math.Ceiling((to - from) / Cell), wide = rows.Length;
            for (int j = 0; j <= steps; j++)
            {
                float at = from + (to - from) * j / steps;                                      // m along the axis
                for (int i = 0; i < wide; i++)
                {
                    var r = rows[i];
                    // Lumps at three sizes: how much froze here, bumps, and grain. The last row of a pipe repeats the first.
                    float x = r.Run / .16f, run = i == wide - 1 && V.Distance(rows[0].At, r.At) < .001f ? 0 : x;
                    float lump = .35f + .75f * Noise(at / .42f, run * .3f, 0) + .55f * Noise(at / .13f, run, 1) - .3f + .25f * Noise(at / .07f, run * 2.3f, 2);
                    float end = Math.Min(at - from, to - at) + .8f * fade * (Noise(at / .2f, run, 3) - .5f); // m to the nearer end, uneven so it is no clean cut
                    float share = at == from || j == steps ? 0 : Math.Min(1, Math.Max(0, end / fade)); // of the full thickness
                    Base.Add(axis * at + r.At + r.Slip * (.1f * Noise(at / .19f, 0, 5) - .05f) + V.UnitY * (lift == null ? 0 : lift(at)) - r.Out * Under);
                    Grow.Add(r.Out * (Under + r.Deep * Math.Max(0, lump)) * share);
                }
            }
            // Which way round the triangles go depends on the cross-section, so ask one: a middle point with its own way out.
            int m = wide / 2; V across = rows[m + 1 < wide ? m + 1 : m].At - rows[m - 1].At;
            bool flip = V.Dot(V.Cross(axis, across), rows[m].Out) < 0;
            for (int j = 0; j < steps; j++)
                for (int i = 0; i + 1 < wide; i++)
                {
                    int a = first + j * wide + i, b = a + wide, c = a + 1, d = b + 1;           // this place, the next one along, and the same two on the next row
                    if (flip) { int t = b; b = c; c = t; }
                    Crust.AddRange(new[] { a, b, d, a, d, c });
                }
        }

        // Icicles along an edge. root: where one hangs at a place along the edge. swell: how far the crust carries its root out at fullness 1.
        // most: m, the longest. gap: m between them on average.
        void Drip(Func<float, V> root, V swell, float from, float to, float most, float gap)
        {
            for (float at = from + R() * gap; at < to; at += gap * (.35f + 1.3f * R()))
            {
                float cold = Noise(at / .5f, 0, 4), size = R();                                 // 0..1, neighbours hang alike, with a few long ones
                float length = most * (.15f + .85f * cold * size * size + .15f * size), fat = .009f + .05f * length; // m, and its radius at the root
                float bend = (R() - .5f) * .12f * length;                                       // m the tip hangs off the line
                int first = Base.Count; V hang = root(at);
                for (int ring = 0; ring < 3; ring++)
                    for (int k = 0; k < 5; k++)
                    {
                        double a = 2 * Math.PI * k / 5 + ring * .3;
                        float w = fat * (ring == 0 ? 0 : ring == 1 ? 1.2f : .5f), down = ring == 0 ? -.03f : length * (ring == 1 ? .12f : .6f); // m, radius and drop. Closed at the top
                        Base.Add(hang);
                        Grow.Add(swell + new V((float)Math.Cos(a) * w, -down, (float)Math.Sin(a) * w + bend * ring * .4f));
                    }
                Base.Add(hang); Grow.Add(swell + new V(0, -length, bend));
                for (int k = 0; k < 5; k++)
                {
                    int n = (k + 1) % 5;
                    for (int ring = 0; ring < 2; ring++)
                    {
                        int a = first + ring * 5 + k, b = first + ring * 5 + n, c = a + 5, d = b + 5; // two on this ring, two below
                        Icicles.AddRange(new[] { a, b, d, a, d, c });
                    }
                    Icicles.AddRange(new[] { first + 10 + k, first + 10 + n, first + 15 });
                }
            }
        }
        float R() => (float)dice.NextDouble();

        // Smooth random height, 0..1, over a plane. layer keeps the sizes apart.
        float Noise(float x, float y, int layer)
        {
            int i = (int)Math.Floor(x), j = (int)Math.Floor(y);
            float a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b);       // share of the way to the next corner, eased
            float p = Corner(i, j, layer), q = Corner(i + 1, j, layer), r = Corner(i, j + 1, layer), s = Corner(i + 1, j + 1, layer);
            return (p + (q - p) * a) * (1 - b) + (r + (s - r) * a) * b;
        }
        float Corner(int i, int j, int layer)
        {
            unchecked
            {
                uint h = (uint)(i * 374761393 + j * 668265263 + layer * 1274126177 + seed * 69069); // mixed bits
                h = (h ^ h >> 13) * 1274126177u; return ((h ^ h >> 16) & 0xffff) / 65535f;
            }
        }

        // A broken piece about 1 m across, three points a triangle: a block with its corners knocked about.
        public static List<V> Shard(int seed)
        {
            var dice = new Random(900 + seed); var c = new V[8];                                // corners: bit 0 is X, bit 1 is Y, bit 2 is Z
            float R() => (float)dice.NextDouble();
            for (int i = 0; i < 8; i++)
                c[i] = new V(((i & 1) - .5f) * (.45f + .6f * R()), ((i >> 1 & 1) - .5f) * (.3f + .5f * R()), ((i >> 2) - .5f) * (.55f + .6f * R()));
            var faces = new List<V>();
            foreach (var q in new[] { new[] { 0, 1, 5, 4 }, new[] { 2, 6, 7, 3 }, new[] { 0, 2, 3, 1 }, new[] { 4, 5, 7, 6 }, new[] { 0, 4, 6, 2 }, new[] { 1, 3, 7, 5 } })
            {
                V a = c[q[0]], b = c[q[1]], d = c[q[2]], e = c[q[3]], o = V.Cross(b - a, d - a); // one side, and the way it faces
                if (V.Dot(o, a + b + d) < 0) { var t = b; b = e; e = t; }
                faces.AddRange(new[] { a, b, d, a, d, e });
            }
            return faces;
        }
    }
}
