using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;

namespace Minnow
{
    // Shapes of Ice Strait's unseen shore walls and its icebergs, in triangles. IceArt draws the coast. World metres, Y up. IceStrait.Clearance decides where a boat can go.
    public static class IceCoast
    {
        public const float Shelf = 2.6f; // Height of the flat ice foot along the water, metres.
        const int Shores = 3;            // The first outlines in IceStrait.Land are coasts. The rest are the pier.

        // Walls along an outline, from under water to the top of the ice foot or pier, and a flat top. They stop hulls and are not drawn.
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
