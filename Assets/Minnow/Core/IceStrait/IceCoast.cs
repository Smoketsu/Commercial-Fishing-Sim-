using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;

namespace Minnow
{
    // Shapes of the Ice Strait shores and icebergs, in triangles. World metres, Y up. Drawing only: IceStrait.Clearance decides where a boat can go.
    public static class IceCoast
    {
        public const float Shelf = 2.6f, // Height of the flat ice foot along the water, metres.
            Cell = 11;                   // Grid spacing of the mountains, metres.
        const int Shores = 3;            // The first outlines in IceStrait.Land are coasts. The rest are the pier.

        // Metres inland from the nearest coast. Negative on the water. Bergs, pier and chart edges do not count.
        static float Inland(V p)
        {
            float gap = float.MaxValue;
            for (int i = 0; i < Shores; i++) gap = Min(gap, BellWater.Gap(p, IceStrait.Land[i]));
            return -gap;
        }
        // Rough ground from -1 to 1, about scale metres between hills.
        static float Rough(V p, float scale) =>
            (Sin(p.X / scale + 1.7f * Sin(p.Z / scale * .8f)) + Sin(p.Z / scale * 1.3f + 1.3f * Sin(p.X / scale * .6f + 2)) + .6f * Sin((p.X + p.Z) / scale * 2.1f)) / 2.6f;
        // Top of the land at p, metres. Below water off the coast.
        public static float Height(V p)
        {
            float d = Inland(p) - 12; // Metres past the ice foot.
            if (d <= 0) return Inland(p) > 0 ? Shelf - .4f : -9; // Low enough offshore that no slope shows over the water.
            float ridge = 1 - Abs(Rough(p, 38)), crag = 1 - Abs(Rough(p, 13)); // 1 along sharp crests, less in the gullies.
            float peak = 105 + 60 * Rough(p, 110);                            // Height the slope levels off at.
            float rise = 1.75f * d * (.35f + .65f * ridge * ridge);
            return Shelf + peak * (1 - Exp(-rise / peak)) + 15 * (crag - .6f) * Math.Clamp(d / 40, 0, 1);
        }
        // Mountains, three points a triangle. Steep faces go to rock and the rest to snow.
        public static void Mountains(List<V> snow, List<V> rock)
        {
            int w = (int)(IceStrait.Width / Cell) + 1, l = (int)(IceStrait.Height / Cell) + 1; // Grid points east and north.
            var at = new V[w, l];
            for (int x = 0; x < w; x++) for (int z = 0; z < l; z++)
            {
                // Uneven spacing hides the grid.
                V p = IceStrait.P(x * Cell + 4 * Sin(x * 12.9f + z * 78.2f), z * Cell + 4 * Sin(x * 39.3f + z * 11.1f));
                p.Y = Height(p); at[x, z] = p;
            }
            for (int x = 1; x < w; x++) for (int z = 1; z < l; z++)
            {
                Add(at[x - 1, z - 1], at[x - 1, z], at[x, z]); Add(at[x - 1, z - 1], at[x, z], at[x, z - 1]);
            }
            void Add(V a, V b, V c)
            {
                if (Max(a.Y, Max(b.Y, c.Y)) <= Shelf) return;
                float up = V.Normalize(V.Cross(b - a, c - a)).Y; // 1 for level ground.
                var to = up < .6f ? rock : snow;
                to.Add(a); to.Add(b); to.Add(c);
            }
        }
        // Cliffs of the ice foot, from under water to its top, and its flat top. Every outline, the pier's included.
        public static void Foot(int outline, List<V> wall, List<V> top)
        {
            var poly = IceStrait.Land[outline];
            float high = outline < Shores ? Shelf : .65f;
            float area = 0; V a = poly[poly.Length - 1];
            foreach (var b in poly) { area += a.X * b.Z - b.X * a.Z; a = b; }
            var ring = new List<V>(poly);
            if (area < 0) ring.Reverse(); // Counterclockwise from above, X east and Z north.
            for (int i = 0; i < ring.Count; i++)
            {
                V p = ring[i], q = ring[(i + 1) % ring.Count], down = V.UnitY * 6, up = V.UnitY * high;
                foreach (var v in new[] { p - down, q + up, q - down, p - down, p + up, q + up }) wall.Add(v);
            }
            float Turn(V u, V v, V w) => (v.X - u.X) * (w.Z - u.Z) - (v.Z - u.Z) * (w.X - u.X);
            while (ring.Count > 2) // Cut one empty corner at a time.
            {
                int cut = -1;
                for (int i = 0; i < ring.Count && cut < 0; i++)
                {
                    V u = ring[(i + ring.Count - 1) % ring.Count], v = ring[i], w = ring[(i + 1) % ring.Count];
                    if (Turn(u, v, w) <= 0 || ring.Exists(p => p != u && p != v && p != w && Turn(u, v, p) >= 0 && Turn(v, w, p) >= 0 && Turn(w, u, p) >= 0)) continue;
                    cut = i;
                    foreach (var p in new[] { u, w, v }) top.Add(p + V.UnitY * high);
                }
                if (cut < 0) throw new InvalidOperationException("Outline " + outline + " crosses itself");
                ring.RemoveAt(cut);
            }
        }
        // One iceberg around its own middle. index: place in IceStrait.Bergs.
        public static List<V> Berg(int index)
        {
            const int sides = 11, rows = 5;
            var b = IceStrait.Bergs[index]; var dice = new Random(700 + index); var faces = new List<V>();
            var at = new V[rows, sides];
            float lean = (float)dice.NextDouble() * 6.28f; // Way its summit is pushed off the middle.
            for (int r = 0; r < rows; r++) for (int s = 0; s < sides; s++)
            {
                // Rows: under water, waterline, two shoulders and the crown. The waterline row touches the charted circle.
                float wide = new[] { .8f, .96f, .86f, .62f, .24f }[r] * (.88f + .12f * (float)dice.NextDouble());
                float high = new[] { -9, .4f, .42f * b.Tall, .74f * b.Tall, b.Tall }[r] * (r < 2 ? 1 : .8f + .3f * (float)dice.NextDouble());
                float a = 6.2832f * (s + .3f * (r % 2)) / sides;
                at[r, s] = new V(b.Radius * wide * Cos(a), high, b.Radius * wide * Sin(a)) + Max(0, high) / b.Tall * .2f * b.Radius * new V(Cos(lean), 0, Sin(lean));
            }
            V tip = V.Zero; for (int s = 0; s < sides; s++) tip += at[rows - 1, s] / sides;
            tip.Y += b.Tall * .06f;
            for (int s = 0; s < sides; s++)
            {
                int n = (s + 1) % sides;
                for (int r = 1; r < rows; r++) faces.AddRange(new[] { at[r - 1, s], at[r, s], at[r, n], at[r - 1, s], at[r, n], at[r - 1, n] });
                faces.AddRange(new[] { at[rows - 1, s], tip, at[rows - 1, n] });
            }
            return faces;
        }
    }
}
