using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;
using UV = System.Numerics.Vector2;

namespace Minnow
{
    // Ice Strait. World distances are metres, with Y up and sea level at zero.
    public sealed class IceArt
    {
        public const string Lamp = "FFD588"; // Emissive glazing colour, hexadecimal sRGB.

        const string Rock = "Gneiss";    // Massive dark bedrock material key.
        const string Shale = "Shale";    // Broken laminated rock material key.
        const string Wet = "TideRock";   // Wet intertidal stone material key.
        const string Snow = "Snow";      // Settled snow material key.
        const string Ice = "BlueIce";    // Frozen spray material key.
        const string Wood = "Oak";       // Weathered board material key.
        const string Pile = "Creosote";  // Treated timber material key.
        const string Yellow = "Ochre";   // Yellow painted boarding material key.
        const string Red = "Oxide";      // Red painted boarding material key.
        const string Steel = "Iron";     // Dark galvanised steel material key.
        const string Rust = "Rust";      // Corroded iron material key.
        const string Roof = "Zinc";      // Corrugated roofing material key.
        const string Cloth = "Windsock"; // Woven windsock material key.

        public static readonly string[] Surfaces =
        {
            Rock, Shale, Wet, Snow, Ice, Wood, Pile,
            Yellow, Red, Steel, Rust, Roof, Cloth
        }; // Non-emissive material keys in texture generation order.

        static readonly V X = V.UnitX; // East unit vector.
        static readonly V Y = V.UnitY; // Up unit vector.
        static readonly V Z = V.UnitZ; // North unit vector.

        const float Turn = 2 * PI;       // Full revolution, radians.
        const float Deck = .65f;         // Finished pier deck elevation, m.
        const float Quay = 1.35f;        // Finished quay elevation, m.
        const float Bed = -1.85f;        // Submerged mesh termination elevation, m.
        const float Cell = 92;           // Horizontal mesh bucket width, m.
        const float QueryCell = 8;       // Ground lookup grid spacing, m.
        const float SnowUp = .615662f;   // Minimum upward normal component at 52 degrees.
        const float SnowGrade = 1.264f;  // Snow fitting rise per metre of horizontal run.
        const int Bands = 22;            // Geological intervals above the fans.
        const int FanRows = 12;          // Intervals along a snow fan.
        const int FootRows = 6;          // Intervals across the intertidal foot.
        const int Limit = 170000;        // Maximum harbour triangle count.
        const int FarLimit = 80000;      // Maximum distant coast triangle count.
        const int BlockLimit = 260;      // Maximum optional fallen block count.

        // Ordinary 106 m station, heel at 2 m, with 100 m measured inland.
        // 34 m fan / .70 = 48.57 m. The 22 steps have 40 m rock at
        // .22 m run per metre rise = 8.80 m and 30 m snow at 1.04 = 31.20 m.
        // 48.57 + 8.80 + 31.20 + 4.00 crown + 3.00 incision = 95.57 m.
        // The remaining 4.43 m accommodates local dip and the upper shoulder.
        static readonly float[] Steps =
        {
            1.50f,1.85f,1.55f,1.72f,4.65f,
            1.63f,1.51f,2.12f,3.97f,
            1.52f,1.76f,1.54f,2.09f,4.81f,
            1.54f,1.85f,1.60f,3.86f,
            1.72f,1.52f,1.95f,4.17f
        }; // Unscaled rock thickness weights, relative metres.

        static readonly float[] Aprons =
        {
            .72f,1.03f,.65f,1.02f,3.78f,
            .74f,.92f,1.13f,3.14f,
            .69f,.87f,.72f,1.16f,4.12f,
            .75f,1.01f,.88f,3.27f,
            .83f,.71f,1.28f,3.61f
        }; // Unscaled snow rise weights, relative metres.

        public sealed class Piece
        {
            public string Surface;                  // Material key or emissive colour key.
            public List<V> Points = new List<V>();  // Consecutive triangle vertices, world m.
            public List<V> Normals = new List<V>(); // Outward unit shading normals.
            public List<UV> Uv = new List<UV>();    // Texture coordinates, repeats.
            internal V Low, High;                   // World-space bounding corners, m.
        }

        public readonly List<Piece> Pieces = new List<Piece>(); // Finished spatial mesh streams.

        readonly Dictionary<(string, int, int), Piece> open =
            new Dictionary<(string, int, int), Piece>(); // Current spatial material buckets.

        readonly List<StoneSite> sites = new List<StoneSite>(); // Rooted rockfall candidates.
        readonly List<IceSite> iceSites = new List<IceSite>(); // Frozen spray attachment sites.
        readonly List<IceSite> dockIce = new List<IceSite>(); // Pier and quay icicle sites.
        readonly HeightIndex index = new HeightIndex(); // Generated terrain height lookup.
        readonly bool distant; // Selects the coast outside the harbour and cove.

        static HeightIndex published; // Last completed deterministic terrain height lookup.

        int triangles; // Number of emitted nondegenerate triangles.

        // e,n are chart easting and northing, m.
        static V P(float e, float n) => new V(e - 225, 0, n - 396);

        // p is a world position, m. Result is its sea-level projection, m.
        static V Flat(V p) => new V(p.X, 0, p.Z);

        // x is a scalar. Result is a bounded fraction.
        static float Sat(float x) => Max(0, Min(1, x));

        // a,b have matching units. t is an interpolation fraction.
        static float Mix(float a, float b, float t) => a + (b - a) * t;

        // a,b,x have matching units. Result is a smooth interval fraction.
        static float Ease(float a, float b, float x)
        {
            float t = Sat((x - a) / (b - a));
            return t * t * (3 - 2 * t);
        }

        // x is a phase in cycles.
        static float Frac(float x) => x - Floor(x);

        // v is a direction. fallback is a unit direction for zero-length inputs.
        static V Unit(V v, V fallback)
        {
            float length = v.LengthSquared();
            return length > 1e-16f ? v / Sqrt(length) : fallback;
        }

        // a,b are integer sample coordinates. Result is a reproducible fraction.
        static float H(int a, int b)
        {
            unchecked
            {
                uint h = (uint)a * 0x9e3779b1u + (uint)b * 0x85ebca77u + 0x68bc21ebu;
                h ^= h >> 16;
                h *= 0x7feb352du;
                h ^= h >> 15;
                h *= 0x846ca68bu;
                h ^= h >> 16;
                return (h & 0xffffffu) / 16777216f;
            }
        }

        // a,b are integer sample coordinates. Result is a signed fraction.
        static float R(int a, int b) => 2 * H(a, b) - 1;

        // x is a continuous lattice coordinate. seed selects an independent field.
        static float Field(float x, int seed)
        {
            int i = (int)Floor(x);
            float t = Frac(x);
            t = t * t * (3 - 2 * t);
            return Mix(R(i, seed), R(i + 1, seed), t);
        }

        // x,y are lattice coordinates. seed identifies the noise field.
        static float Noise(float x, float y, int seed)
        {
            int i = (int)Floor(x), j = (int)Floor(y);
            float u = Frac(x), v = Frac(y);
            u = u * u * (3 - 2 * u);
            v = v * v * (3 - 2 * v);
            int row = seed + j * 7919;
            return Mix(Mix(R(i, row), R(i + 1, row), u),
                       Mix(R(i, row + 7919), R(i + 1, row + 7919), u), v);
        }

        // s is a material key. Result is the physical tile width, m.
        static float Scale(string s)
        {
            switch (s)
            {
                case Rock: return 23.8f;
                case Shale: return 18.7f;
                case Wet: return 7.6f;
                case Snow: return 13.7f;
                case Ice: return 2.4f;
                case Wood: return 3.36f;
                case Pile: return 1.82f;
                case Yellow:
                case Red: return 3.24f;
                case Roof: return 3.6f;
                case Rust: return 2.14f;
                case Cloth: return 1.3f;
                default: return 1.8f;
            }
        }

        // s is a material key. a,b,c are world positions, m.
        Piece Bucket(string s, V a, V b, V c)
        {
            V middle = (a + b + c) / 3;
            var key = (s, (int)Floor(middle.X / Cell), (int)Floor(middle.Z / Cell));
            V low = V.Min(a, V.Min(b, c)), high = V.Max(a, V.Max(b, c));

            if (open.TryGetValue(key, out Piece piece))
            {
                V lo = V.Min(low, piece.Low), hi = V.Max(high, piece.High);
                if (piece.Points.Count < 62000 && (hi - lo).LengthSquared() < 280 * 280)
                {
                    piece.Low = lo;
                    piece.High = hi;
                    return piece;
                }
            }

            piece = new Piece { Surface = s, Low = low, High = high };
            open[key] = piece;
            Pieces.Add(piece);
            return piece;
        }

        // piece is a mesh stream. p is a world position, m.
        // n is a unit shading normal. uv is a texture coordinate in repeats.
        static void Vertex(Piece piece, V p, V n, UV uv)
        {
            piece.Points.Add(p);
            piece.Normals.Add(n);
            piece.Uv.Add(uv);
        }

        // proposed is a shading direction. face is the geometric unit normal.
        static V Shade(V proposed, V face)
        {
            V n = Unit(proposed, face);
            return V.Dot(n, face) > .32f ? n : face;
        }

        // s is a material key. a,b,c are triangle corners, world m.
        // outward is the desired visible direction, or zero for ordered geometry.
        // ua,ub,uc are texture coordinates in repeats.
        // na,nb,nc are optional unit shading normals.
        // ground includes the triangle in the terrain height lookup.
        void T(string s, V a, V b, V c, V outward,
               UV ua, UV ub, UV uc, V na = default, V nb = default,
               V nc = default, bool ground = false)
        {
            V cross = V.Cross(b - a, c - a);
            if (cross.LengthSquared() < 1e-13f) return;

            if (V.Dot(cross, outward) < 0)
            {
                (b, c) = (c, b);
                (ub, uc) = (uc, ub);
                (nb, nc) = (nc, nb);
                cross = -cross;
            }

            if (triangles >= (distant ? FarLimit : Limit))
                throw new InvalidOperationException("Ice Strait mesh budget exceeded.");

            V face = V.Normalize(cross);
            Piece piece = Bucket(s, a, b, c);
            Vertex(piece, a, Shade(na, face), ua);
            Vertex(piece, b, Shade(nb, face), ub);
            Vertex(piece, c, Shade(nc, face), uc);
            triangles++;

            if (ground && !distant && cross.Y > 1e-7f)
                index.Add(a, b, c);
        }

        // p is a world position, m. n is a projection normal. s is a material key.
        static UV Project(V p, V n, string s)
        {
            float scale = Scale(s);
            float x = Abs(n.X), y = Abs(n.Y), z = Abs(n.Z);

            if (s == Rock || s == Shale)
            {
                if (y > .92f) return new UV(p.X, p.Z) / scale;
                return new UV(x >= z ? p.Z : p.X, p.Y) / scale;
            }

            if (y >= Max(x, z))
            {
                if (s == Wood) return new UV(p.X, p.Z) / scale;
                return new UV(p.X + .213f * p.Z, p.Z - .213f * p.X) / scale;
            }

            return new UV(x >= z ? p.Z : p.X, p.Y) / scale;
        }

        // s is a material key. a,b,c are corners, m. f is the outward direction.
        // ground selects participation in the terrain height lookup.
        void Tri(string s, V a, V b, V c, V f, bool ground = false)
        {
            V n = Unit(V.Cross(b - a, c - a), Y);
            T(s, a, b, c, f, Project(a, n, s), Project(b, n, s),
              Project(c, n, s), ground: ground);
        }

        // s is a material key. a,b,c,d are perimeter corners, m.
        // f is the outward direction. ground selects terrain height lookup.
        void Q(string s, V a, V b, V c, V d, V f, bool ground = false)
        {
            V n = Unit(V.Cross(b - a, d - a), Y);
            UV u = Project(a, n, s), v = Project(b, n, s);
            UV w = Project(c, n, s), z = Project(d, n, s);
            T(s, a, b, c, f, u, v, w, ground: ground);
            T(s, a, c, d, f, u, w, z, ground: ground);
        }

        // s is a material key. a,b,c,d are perimeter positions, m.
        // f is the outward direction. u0,u1,v0,v1 are texture bounds in repeats.
        // l,r are optional shading directions on the first and second edges.
        void Sheet(string s, V a, V b, V c, V d, V f,
                   float u0, float u1, float v0, float v1,
                   V l = default, V r = default)
        {
            UV u = new UV(u0, v0), v = new UV(u1, v0);
            UV w = new UV(u1, v1), z = new UV(u0, v1);
            T(s, a, b, c, f, u, v, w, l, r, r);
            T(s, a, c, d, f, u, w, z, l, r, l);
        }

        // s is a material key. o is the centre, m. a,b are half-axes, m.
        // f is the outward direction.
        void Panel(string s, V o, V a, V b, V f)
        {
            float scale = Scale(s);
            float u = Frac(o.X * .107f + o.Z * .171f);
            float v = Frac(o.Y * .277f + o.X * .079f);
            Sheet(s, o - a - b, o + a - b, o + a + b, o - a + b, f,
                  u, u + 2 * a.Length() / scale, v, v + 2 * b.Length() / scale);
        }

        // s is a material key. o is the centre, m. a,b,c are orthogonal half-axes, m.
        void Solid(string s, V o, V a, V b, V c)
        {
            Panel(s, o + a, c, b, a);
            Panel(s, o - a, c, b, -a);
            Panel(s, o + c, a, b, c);
            Panel(s, o - c, a, b, -c);
            Panel(s, o + b, a, c, b);
            Panel(s, o - b, a, c, -b);
        }

        // s is a material key. o is the centre, m. w,h,d are full dimensions, m.
        void Box(string s, V o, float w, float h, float d) =>
            Solid(s, o, X * (w * .5f), Y * (h * .5f), Z * (d * .5f));

        // s is a material key. a,b are endpoint centres, m.
        // w,d are rectangular section dimensions, m.
        void Beam(string s, V a, V b, float w, float d)
        {
            V axis = Unit(b - a, Y);
            V u = Unit(V.Cross(axis, Abs(axis.Y) > .94f ? Z : Y), X);
            V v = V.Cross(axis, u);
            Solid(s, (a + b) * .5f, u * (w * .5f), (b - a) * .5f, v * (d * .5f));
        }

        // s is a material key. a,b are end centres, m.
        // ra,rb are end radii, m. sides is the circumferential segment count.
        // smooth selects curved shading. caps closes both ends.
        void Cylinder(string s, V a, V b, float ra, float rb, int sides,
                      bool smooth = true, bool caps = true)
        {
            float length = V.Distance(a, b);
            if (length < .00001f) return;

            V axis = (b - a) / length;
            V u = Unit(V.Cross(axis, Abs(axis.Y) > .91f ? Z : Y), X);
            V v = V.Cross(axis, u);
            float scale = Scale(s);
            float wrap = Turn * (ra + rb) * .5f / scale;
            float slope = (ra - rb) / length;

            for (int i = 0; i < sides; i++)
            {
                float t0 = Turn * i / sides, t1 = Turn * ((i + 1) % sides) / sides;
                V l = u * Cos(t0) + v * Sin(t0);
                V r = u * Cos(t1) + v * Sin(t1);
                V p = a + l * ra, q = a + r * ra;
                V w = b + r * rb, z = b + l * rb;
                V nl = smooth ? Unit(l + axis * slope, l) : V.Zero;
                V nr = smooth ? Unit(r + axis * slope, r) : V.Zero;

                Sheet(s, p, q, w, z, l + r,
                      wrap * i / sides, wrap * (i + 1) / sides,
                      0, length / scale, nl, nr);

                if (caps)
                {
                    if (ra > 0) Tri(s, a, q, p, -axis);
                    if (rb > 0) Tri(s, b, z, w, axis);
                }
            }
        }

        // s is a material key. p is the base centre, m.
        // r,t are bottom and top radii, m. h is height, m.
        // count is the side count. smooth selects curved shading.
        void Drum(string s, V p, float r, float t, float h, int count, bool smooth = true) =>
            Cylinder(s, p, p + Y * h, r, t, count, smooth);

        // s is a material key. p is the centre, m. a,b are orthogonal unit plane axes.
        // ra,rb are centreline ellipse radii, m. tube is the section radius, m.
        // count,section are ellipse and section segment counts.
        void Loop(string s, V p, V a, V b, float ra, float rb,
                  float tube, int count, int section)
        {
            V axis = Unit(V.Cross(a, b), Y);
            float scale = Scale(s);

            for (int i = 0; i < count; i++)
            {
                float t = Turn * i / count, h = Turn * ((i + 1) % count) / count;
                V p0 = p + a * (ra * Cos(t)) + b * (rb * Sin(t));
                V p1 = p + a * (ra * Cos(h)) + b * (rb * Sin(h));
                V f0 = Unit(a * (rb * Cos(t)) + b * (ra * Sin(t)), a);
                V f1 = Unit(a * (rb * Cos(h)) + b * (ra * Sin(h)), a);

                for (int j = 0; j < section; j++)
                {
                    float q = Turn * j / section;
                    float r = Turn * ((j + 1) % section) / section;
                    V n0 = f0 * Cos(q) + axis * Sin(q);
                    V n1 = f1 * Cos(q) + axis * Sin(q);
                    V n2 = f1 * Cos(r) + axis * Sin(r);
                    V n3 = f0 * Cos(r) + axis * Sin(r);
                    V v0 = p0 + n0 * tube, v1 = p1 + n1 * tube;
                    V v2 = p1 + n2 * tube, v3 = p0 + n3 * tube;
                    float u0 = Turn * i * (ra + rb) * .5f / (count * scale);
                    float u1 = Turn * (i + 1) * (ra + rb) * .5f / (count * scale);
                    float z0 = Turn * j * tube / (section * scale);
                    float z1 = Turn * (j + 1) * tube / (section * scale);
                    V f = n0 + n1 + n2 + n3;

                    T(s, v0, v1, v2, f, new UV(u0, z0), new UV(u1, z0),
                      new UV(u1, z1), n0, n1, n2);
                    T(s, v0, v2, v3, f, new UV(u0, z0), new UV(u1, z1),
                      new UV(u0, z1), n0, n2, n3);
                }
            }
        }

        readonly struct GroundFace
        {
            internal readonly V A, B, C; // Terrain triangle corners, world m.

            // a,b,c are terrain triangle corners, world m.
            internal GroundFace(V a, V b, V c)
            {
                A = a;
                B = b;
                C = c;
            }

            // x,z are horizontal world coordinates, m. y receives elevation, m.
            internal bool Sample(float x, float z, out float y)
            {
                double bx = B.X - A.X, bz = B.Z - A.Z;
                double cx = C.X - A.X, cz = C.Z - A.Z;
                double px = x - A.X, pz = z - A.Z;
                double det = bx * cz - bz * cx;
                y = 0;

                if (Math.Abs(det) < 1e-11) return false;

                double u = (px * cz - pz * cx) / det;
                double v = (bx * pz - bz * px) / det;

                if (u < -.00001 || v < -.00001 || u + v > 1.00001)
                    return false;

                y = (float)(A.Y + u * (B.Y - A.Y) + v * (C.Y - A.Y));
                return true;
            }
        }

        sealed class HeightIndex
        {
            readonly Dictionary<(int, int), List<GroundFace>> cells =
                new Dictionary<(int, int), List<GroundFace>>(); // Terrain faces by grid cell.

            // x is a world distance, m. Result is a signed grid index.
            static int Grid(float x) => (int)Floor(x / QueryCell);

            // a,b,c are upward-facing terrain triangle corners, world m.
            internal void Add(V a, V b, V c)
            {
                GroundFace face = new GroundFace(a, b, c);
                int x0 = Grid(Min(a.X, Min(b.X, c.X)));
                int x1 = Grid(Max(a.X, Max(b.X, c.X)));
                int z0 = Grid(Min(a.Z, Min(b.Z, c.Z)));
                int z1 = Grid(Max(a.Z, Max(b.Z, c.Z)));

                for (int z = z0; z <= z1; z++)
                for (int x = x0; x <= x1; x++)
                {
                    var key = (x, z);
                    if (!cells.TryGetValue(key, out List<GroundFace> list))
                    {
                        list = new List<GroundFace>();
                        cells.Add(key, list);
                    }
                    list.Add(face);
                }
            }

            // p is a horizontal world position, m. Result is upper ground elevation, m.
            internal float At(V p)
            {
                if (!cells.TryGetValue((Grid(p.X), Grid(p.Z)), out List<GroundFace> list))
                    return 0;

                float high = float.NegativeInfinity;
                foreach (GroundFace face in list)
                    if (face.Sample(p.X, p.Z, out float height))
                        high = Max(high, height);

                return float.IsNegativeInfinity(high) ? 0 : high;
            }
        }

        // e,n are chart easting and northing, m.
        // Returns the upper drawn terrain elevation or finished deck elevation, m.
        // Water and undrawn chart areas return sea level.
        public static float Ground(float e, float n)
        {
            if (e >= 130 && e <= 213.68f && n >= 283 && n <= 317)
                return Deck;

            if (e >= 128 && e <= 187 && n >= 326 && n <= 350)
                return Quay;

            HeightIndex lookup = published;
            if (lookup == null)
            {
                IceArt art = new IceArt();
                lookup = art.index;
            }
            return lookup.At(P(e, n));
        }

        sealed class Guide
        {
            internal V Edge;       // Charted waterline point, world m.
            internal V Heel;       // Rear edge of the ice foot, world m.
            internal V Back;       // Rear shoulder point, world m.
            internal float Top;    // Elevation of the rear shoulder, m.
            internal float Along;  // Cumulative shoreline distance, m.
            internal float Run;    // Effective perpendicular section width, m.
            internal int Tag;      // Reach identifier.

            // edge,heel,back are horizontal guide points, world m.
            // top is rear shoulder elevation, m. tag identifies the following reach.
            internal Guide(V edge, V heel, V back, float top, int tag)
            {
                Edge = edge;
                Heel = heel;
                Back = back;
                Top = top;
                Tag = tag;
            }
        }

        readonly struct Drain
        {
            internal readonly float At;      // Channel centre at its mouth, m alongshore.
            internal readonly float Width;   // Width of the drainage basin, m.
            internal readonly float Depth;   // Maximum channel incision, m.
            internal readonly float Lean;    // Lateral displacement through the wall, m.
            internal readonly float Start;   // Lower activity limit, height fraction.
            internal readonly float End;     // Upper activity limit, height fraction.
            internal readonly int Seed;      // Local erosion variation index.
            internal readonly bool Deep;     // Selects a major couloir.

            // at,width,depth,lean are distances, m.
            // start,end are height fractions. seed selects local variation.
            // deep identifies a principal drainage.
            internal Drain(float at, float width, float depth, float lean,
                           float start, float end, int seed, bool deep)
            {
                At = at;
                Width = width;
                Depth = depth;
                Lean = lean;
                Start = start;
                End = end;
                Seed = seed;
                Deep = deep;
            }
        }

        struct Station
        {
            internal V Edge, Heel, Back; // Waterline, toe and rear guide positions, m.
            internal float Along;        // Shoreline chainage, m.
            internal float Run;          // Effective horizontal run, m.
            internal float Top;          // Rear guide elevation, m.
            internal float Crest;        // Front crest elevation, m.
            internal float Base;         // Ice-foot heel elevation, m.
            internal float Dock;         // Adjoining deck elevation, m, or zero.
            internal float Bowl;         // Sheltered snow-bowl coverage, fraction.
            internal float Channel;      // Lower channel coverage, fraction.
            internal float Incision;     // Reserved incision, m.
            internal float Drainage;     // Lateral distance to the closest drainage, m.
            internal float Catchment;    // Width of its drainage basin, m.
            internal int Region;         // Geological region index.
            internal int Seed;           // Local deterministic variation index.
            internal bool Fixed;         // Preserves shared terminal profiles.

            // d is effective horizontal run, m. y is world elevation, m.
            internal V At(float d, float y) =>
                V.Lerp(Heel, Back, Sat(d / Max(.01f, Run))) + Y * y;
        }

        sealed class Node
        {
            internal V Point;     // Shared mesh position, world m.
            internal V SnowSum;   // Accumulated snow shading direction.
            internal V RockSum;   // Accumulated stone shading direction.
            internal float U;     // Geological chainage, m.
            internal float Mark;  // Signed snow retention field, dimensionless.
            internal bool Fixed;  // Holds a boundary position during slope fitting.
            internal float Home;  // Elevation before slope fitting, m.
            internal float Travel = 2; // Maximum fitting displacement, m.
            internal int Id;      // Stable node serial number.

            // p is a world position, m. u is alongshore distance, m.
            // mark is the signed retention field. hold fixes the node during fitting.
            // id is its stable serial number.
            internal Node(V p, float u, float mark, bool hold, int id)
            {
                Point = p;
                U = u;
                Mark = mark;
                Fixed = hold;
                Home = p.Y;
                Id = id;
            }
        }

        sealed class Profile
        {
            internal readonly List<Node> Rows = new List<Node>(); // Ordered section samples.
            internal readonly float[] Cover = new float[Bands]; // Snow burial by bed, fraction.
            internal readonly float[] Face = new float[Bands]; // Exposed face rise by bed, m.
            internal Station S; // Measured coastal section.
        }

        sealed class Facet
        {
            internal Node A, B, C; // Triangle corners in outside winding order.
            internal string Stone; // Stone or ice material key.
            internal int Kind;     // Surface classification index.
            internal int Layer;    // Geological interval index, or minus one.
            internal bool Fit;     // Enables snow grade projection.
            internal bool Buried;  // Suppresses a small isolated exposure.
            internal V Normal;     // Geometric face unit normal.
            internal float Area;   // Three-dimensional face area, square m.
        }

        struct StoneSite
        {
            internal V Point;    // Block contact position, world m.
            internal V Tangent;  // Alongshore unit direction.
            internal V Inland;   // Inland unit direction.
            internal float Size; // Long radius, m.
            internal int Seed;   // Shape variation index.
            internal float Rank; // Deterministic selection priority.
            internal bool Tail;  // Selects a downhill drift.
            internal int Land;   // Supporting outline index.
        }

        struct IceSite
        {
            internal V Point;      // Frozen spray attachment point, world m.
            internal V Along;      // Unit direction along the attachment edge.
            internal V Outer;      // Outward horizontal unit direction.
            internal float Length; // Icicle length below attachment, m.
            internal float Radius; // Root radius, m.
            internal int Seed;     // Icicle shape variation index.
            internal float Rank;   // Deterministic selection priority, fraction.
        }

        readonly List<Facet> terrain = new List<Facet>(); // Terrain before material clipping.
        readonly List<Node> nodes = new List<Node>(); // Shared terrain vertices.
        readonly Dictionary<(int, int), Node> intersections =
            new Dictionary<(int, int), Node>(); // Shared snow contour intersections.
        readonly List<(V, V, V)> backs = new List<(V, V, V)>(); // Inland snow triangles, m.
        int serial; // Next stable terrain node serial number.

        // p is a world position, m. u is chainage, m.
        // mark is signed retention. hold preserves a shared boundary.
        Node Sample(V p, float u, float mark, bool hold = false)
        {
            Node n = new Node(p, u, mark, hold, serial++);
            nodes.Add(n);
            return n;
        }

        // a,b,c are positions, world m. Result is twice signed plan area, square m.
        static double Plan(V a, V b, V c) =>
            ((double)b.Z - a.Z) * ((double)c.X - a.X)
            - ((double)b.X - a.X) * ((double)c.Z - a.Z);

        // p is a horizontal world point, m. land identifies the supporting polygon.
        // margin is the required inward clearance, m.
        static bool Inside(V p, int land, float margin)
        {
            V[] poly = IceStrait.Land[land];
            bool inside = false;
            float gap = float.MaxValue;
            V a = poly[poly.Length - 1];
            p = Flat(p);
            foreach (V b in poly)
            {
                if ((a.Z > p.Z) != (b.Z > p.Z) &&
                    p.X < (b.X - a.X) * (p.Z - a.Z) / (b.Z - a.Z) + a.X)
                    inside = !inside;
                V d = b - a;
                float t = Sat(V.Dot(p - a, d) / Max(1e-8f, d.LengthSquared()));
                gap = Min(gap, V.Distance(p, a + d * t));
                a = b;
            }
            return inside && gap >= margin;
        }

        // a,b are charted edge endpoints, world m. n is chart northing, m.
        static V AtNorth(V a, V b, float n)
        {
            V p = V.Lerp(a, b, (n - 396 - a.Z) / (b.Z - a.Z));
            p.Z = n - 396;
            return p;
        }

        // edge and back are horizontal world positions, m.
        // h is shoulder elevation, m. tag identifies the following reach.
        static Guide G(V edge, V back, float h, int tag)
        {
            float width = V.Distance(edge, back);
            return new Guide(edge, V.Lerp(edge, back, Min(.17f, 5.4f / Max(width, 1))),
                             back, h, tag);
        }

        // line is a coastal polyline. closed selects a cyclic island outline.
        static void Measure(Guide[] line, bool closed)
        {
            float q = 0;
            int last = line.Length - 1;
            for (int i = 0; i <= last; i++)
            {
                if (i > 0) q += V.Distance(line[i - 1].Edge, line[i].Edge);
                Guide g = line[i];
                g.Along = q;
                Guide l = line[i > 0 ? i - 1 : closed ? last - 1 : 0];
                Guide r = line[i < last ? i + 1 : closed ? 1 : last];
                V a = V.Lerp(g.Heel, g.Back, .53f);
                V b = V.Lerp(l.Heel, l.Back, .53f);
                V c = V.Lerp(r.Heel, r.Back, .53f);
                V left = Unit(a - b, Unit(c - a, -Z));
                V right = Unit(c - a, left);
                V tangent = Unit(left + right, right);
                V ray = g.Back - g.Heel;
                float width = Abs(V.Dot(ray, V.Cross(Y, tangent)));
                g.Run = Max(3, Min(ray.Length(), width));
            }
            if (closed) line[last].Run = line[0].Run;
        }

        // length is coastal chainage, m. region selects the drainage pattern.
        // far selects the wider distant drainage basins.
        static Drain[] Drainages(float length, int region, bool far)
        {
            List<Drain> list = new List<Drain>();
            float major = -71;
            int n = 0;
            while (major < length + 160)
            {
                int key = region + 577 * n;
                float span = 90 + 70 * H(key, 11);
                float next = major + span;
                float direction = H(key, 12) < .5f ? -1 : 1;
                list.Add(new Drain(major, 25 + 21 * H(key, 13),
                    7 + 3 * H(key, 14), direction * (5.3f + 7.2f * H(key, 15)),
                    0, 1.25f, key, true));

                float p = major;
                int j = 0;
                while (true)
                {
                    int seed = key + 37 * (++j);
                    float pick = H(seed, 22);
                    float spacing = far ? 25 + 49 * pick * pick
                                        : 10 + 50 * pick * pick;
                    if (p + spacing > next - (far ? 18 : 10)) break;
                    p += spacing;
                    float start = H(seed, 23) < .19f ? .32f + .22f * H(seed, 24) : 0;
                    float end = H(seed, 25) < .28f || start > 0
                              ? 1.2f : .43f + .39f * H(seed, 26);
                    float lean = (H(seed, 27) < .5f ? -1 : 1)
                               * (5.5f + 10.1f * H(seed, 28));
                    list.Add(new Drain(p, Min(spacing * 1.15f, 47),
                        2 + 2 * H(seed, 29), lean, start, end, seed, false));
                }
                major = next;
                n++;
            }
            return list.ToArray();
        }

        // cuts is the drainage network. q is chainage, m. t is wall height fraction.
        // k is the geological interval. depth is the initial bed setback, m.
        // notch is crest lowering, m. offset,width describe the catchment, m.
        static float Channel(Drain[] cuts, float q, float t, int k,
                             out float depth, out float notch,
                             out float offset, out float width)
        {
            depth = 0;
            notch = 0;
            offset = 1000;
            width = 32;

            foreach (Drain g in cuts)
            {
                float raw = q - g.At;
                if (Abs(raw) > 90) continue;

                if (g.Start == 0 && Abs(raw) < Abs(offset))
                {
                    offset = raw;
                    width = g.Width;
                }

                float lower = g.Start <= 0 ? 1
                            : Ease(g.Start - .12f, g.Start + .13f, t);
                float upper = 1 - Ease(g.End - .17f, g.End + .06f, t);
                float alive = lower * upper;
                if (alive <= 0) continue;

                float centre = g.At + g.Lean * t
                             + .67f * Sin(5.3f * t + g.At * .071f);
                float distance = Abs(q - centre);
                float half = g.Deep ? Mix(9.8f, 5.9f, t)
                                    : Max(2.7f, Mix(.236f, .143f, t) * g.Width);
                float shape = 1 - Ease(.25f, half * 1.25f, distance);

                depth = Max(depth, alive * shape * (g.Deep ? 1.65f : .83f));
                if (g.End >= 1)
                    notch = Max(notch, alive * shape * (g.Deep ? 1.55f : .72f));
            }

            // Build the complete bedded alternative first. A drainage receives
            // continuous snow only after testing its full width in plan.
            return 0;
        }

        // q is chainage, m. k is a bed index. region is a geology seed.
        // Result is independent lateral displacement of a flow termination, m.
        static float BedOffset(float q, int k, int region)
        {
            int seed = region + 173 * k;
            float direction = H(seed, 14) < .5f ? -1 : 1;
            float reach = 2 + 10 * H(seed, 15);
            float phase = Turn * H(seed, 16);
            return direction * reach * (.72f + .28f * Cos(q / 43 + phase))
                 + .74f * Field(q / 9.3f, seed + 17);
        }

        // q is chainage, m. k is a bed index. region selects the geological field.
        // Result is the surviving fraction of one flow, including tapered ends.
        static float Persistence(float q, int k, int region)
        {
            int seed = region + 229 * k;
            bool marker = k == 4 || k == 13;
            float reach = marker ? 185 + 86 * H(seed, 80)
                                 : 39 + 81 * H(seed, 80);
            float x = q + reach * H(seed, 81);
            int cell = (int)Floor(x / reach);
            float best = 0;

            for (int j = cell - 1; j <= cell + 1; j++)
            {
                float centre = reach * (j + .5f + .074f * R(j, seed + 82));
                float half = reach * (marker ? .535f : .421f + .105f * H(j, seed + 83));
                float left = centre - half;
                float right = centre + half;
                float rise = 3 + 5 * H(j, seed + 84);
                float fall = 3 + 5 * H(j, seed + 85);
                float a = Ease(left, left + rise, x);
                float b = 1 - Ease(right - fall, right, x);
                best = Max(best, a * b);
            }

            return marker ? .81f + .19f * best : best;
        }

        // q is shore chainage, m. region selects the geological province.
        // Result is the regional dip and reversal of the bedding, m.
        static float BeddingDip(float q, int region)
        {
            float x = q + 190 * H(region, 871);
            float length = 145 + 22 * R(region, 872);
            float phase = x / length;
            float wave = 1 - 2 * Abs(2 * Frac(phase * .5f) - 1);
            float rounded = .84f * wave + .16f * Sin(PI * (phase - .5f));
            return length * .0192f * rounded
                 + .38f * Field(q / 57, region + 873);
        }

        // cuts is the channel network. q is shoreline chainage, m.
        // Result is the local displacement of the adjoining beds, m.
        static float BeddingFault(Drain[] cuts, float q)
        {
            float h = 0;
            foreach (Drain g in cuts)
            {
                if (!g.Deep && H(g.Seed, 881) < .78f) continue;
                float x = q - g.At;
                if (Abs(x) > 64) continue;
                float sign = H(g.Seed, 882) < .5f ? -1 : 1;
                float throwHeight = .5f + 1.5f * H(g.Seed, 883);
                float step = Ease(-2.7f, 2.7f, x) - .5f;
                h += sign * throwHeight * step * (1 - Ease(27, 64, Abs(x)));
            }
            return Max(-2, Min(2, h));
        }

        // q is chainage, m. k is the flow index. region selects the geology.
        // Result is the relative local thickness of a basalt flow.
        static float FlowWave(float q, int k, int region)
        {
            int seed = region + k * 317;
            float length = 15 + 45 * H(seed, 891);
            float phase = Turn * H(seed, 892);
            float x = q + 2.8f * Field(q / 31, seed + 893);
            float broad = Sin(Turn * x / length + phase);
            float shortWave = Field(x / (length * .42f), seed + 894);
            float wave = .95f + .77f * broad + .28f * shortWave;
            if (k == 4 || k == 13)
                return 1.04f + .19f * broad + .11f * shortWave;
            return Max(0, Min(1.9f, wave));
        }

        // q is chainage, m. k is the bed index. region selects the geology.
        // Result is the displacement of a contact relative to its neighbours, m.
        static float ContactDrift(float q, int k, int region)
        {
            int seed = region + k * 353;
            float length = 26 + 34 * H(seed, 895);
            float phase = Turn * H(seed, 896);
            return .82f * Sin(Turn * q / length + phase)
                 + .38f * Field(q / 11.4f, seed + 897);
        }

        // n is chart northing, m. Result is harbour saddle influence, fraction.
        static float PierSaddle(float n) =>
            Ease(200, 302, n) * (1 - Ease(399, 505, n));

        // s is a measured section. Result identifies the western harbour wall.
        static bool HarbourStation(Station s)
        {
            float n = s.Edge.Z + 396;
            return s.Region == 1301 && n >= 179.99f && n <= 720.01f
                && s.Edge.X + 225 < 320;
        }

        // a,b are guide endpoints. t is interpolation fraction.
        // region identifies the coast. cuts is its drainage network.
        // hold selects a shared end section.
        static Station Describe(Guide a, Guide b, float t, int region,
                                Drain[] cuts, bool hold)
        {
            V edge = t == 0 ? a.Edge : t == 1 ? b.Edge : V.Lerp(a.Edge, b.Edge, t);
            V heel = t == 0 ? a.Heel : t == 1 ? b.Heel : V.Lerp(a.Heel, b.Heel, t);
            V back = t == 0 ? a.Back : t == 1 ? b.Back : V.Lerp(a.Back, b.Back, t);
            float q = t == 0 ? a.Along : t == 1 ? b.Along : Mix(a.Along, b.Along, t);
            float run = t == 0 ? a.Run : t == 1 ? b.Run : Mix(a.Run, b.Run, t);
            float top = t == 0 ? a.Top : t == 1 ? b.Top : Mix(a.Top, b.Top, t);
            float e = edge.X + 225, n = edge.Z + 396;
            float dock = 0;
            if (region == 1301 && e > 135 && e < 155)
            {
                if (n >= 282.999f && n <= 317.001f) dock = Deck;
                if (n >= 325.999f && n <= 350.001f) dock = Quay;
            }

            float channel = Channel(cuts, q, 0, 0, out float incision,
                                    out float ignored, out float offset, out float width);
            Channel(cuts, q, 1, Bands - 1, out float highCut,
                    out float notch, out _, out _);

            float bowl = Ease(.61f, .92f, .73f * Field(q / 76, region + 106)
                                         + .27f * Field(q / 29, region + 107));
            bool harbour = region == 1301 && n >= 179.99f && n <= 720.01f && e < 320;
            if (harbour)
            {
                float hollow0 = 1 - Ease(5, 23, Abs(n - 548));
                float hollow1 = 1 - Ease(6, 27, Abs(n - 388));
                bowl = Max(.49f * bowl, Max(.57f * hollow0, .71f * hollow1));
            }

            float broad = 1.52f * Field(q / 107, region + 108)
                        + .72f * Field(q / 39, region + 109);
            float crest = top + broad - notch;
            if (harbour)
            {
                float saddle = PierSaddle(n);
                float floor = Mix(92, 70, saddle);
                float ceiling = Mix(112, 79, saddle);
                crest = Max(floor, Min(ceiling, crest));
            }
            else
                crest = Max(36, Min(123, crest));
            float elevation = 2.06f + .31f * Field(q / 9, region + 111)
                                    + .12f * Field(q / 2.4f, region + 112);

            if (harbour && e > 130 && e < 158)
            {
                float pierDistance = Max(0, Max(283 - n, n - 317));
                float quayDistance = Max(0, Max(326 - n, n - 350));
                float pierBlend = 1 - Ease(0, 7, pierDistance);
                float quayBlend = 1 - Ease(0, 6, quayDistance);
                elevation = Mix(elevation, Quay - .12f, quayBlend);
                elevation = Mix(elevation, Deck - .12f, pierBlend);
            }
            if (dock > 0) elevation = dock - .12f;

            if (region == 1301 && e >= 959 && e <= 1171)
            {
                float hollow = 1 - Ease(12, 57, Abs(n - 164));
                bowl = Max(bowl, .71f * hollow);
            }

            return new Station
            {
                Edge = edge,
                Heel = heel,
                Back = back,
                Along = q,
                Run = Min(V.Distance(heel, back), Max(3, run)),
                Top = top,
                Crest = crest,
                Base = elevation,
                Dock = dock,
                Bowl = bowl,
                Channel = channel,
                Incision = Max(incision, highCut),
                Drainage = offset,
                Catchment = width,
                Region = region,
                Seed = region + (int)Round(q * 17),
                Fixed = hold
            };
        }

        // s is a section. t is height fraction on the lower fan.
        // Result is wind and slide relief in elevation, m.
        static float FanRelief(Station s, float t)
        {
            float q = s.Along;
            int seed = s.Region + 350;
            float x = q + .58f * Field(q / 23, seed);
            int i = (int)Floor(x / 6);
            float slide = 0;

            for (int j = i - 2; j <= i + 2; j++)
            {
                float centre = 6 * j + 1.48f * R(j, seed + 1);
                float w = .55f + .92f * H(j, seed + 2);
                float d = Abs(x - centre) / w;
                float end = .10f + .38f * H(j, seed + 3);
                float upper = .77f + .23f * H(j, seed + 4);
                float active = Ease(end, end + .13f, t)
                             * (1 - Ease(upper, upper + .14f, t));
                float hollow = (1 - Ease(.07f, 1.15f, d))
                             * (.4f + .60f * H(j, seed + 5));
                float edge = H(j, seed + 6) > .43f
                           ? .21f * (1 - Ease(.03f, .52f, Abs(d - 1.21f))) : 0;
                float lobe = .27f * (1 - Ease(.03f, .14f, Abs(t - end)))
                           * (1 - Ease(.3f, 1.6f, d));
                slide += active * (edge - hollow) + lobe;
            }

            float d0 = Abs(s.Drainage) / Max(8, s.Catchment * .62f);
            float fan = (1 - Ease(.06f, 1.05f, d0))
                      * (1.52f + .68f * Field(q / 37, seed + 7));
            float cross = .23f * Sin(Turn * (t * 4.3f + .18f * Field(q / 11, seed + 8)))
                        + .14f * Noise(q / 5, t * 8, seed + 9);
            float wind = .25f * Noise(q / 8, t * 4.3f, seed + 10);
            float fade = Ease(0, .18f, t) * (1 - Ease(.83f, 1, t));
            return fade * (fan + slide + cross + wind);
        }

        // p is the sample position, world m. u is chainage, m.
        // fill is snow burial and ledge is local supporting width, m.
        // seed selects geological variation.
        static float Mark(V p, float u, float fill, float ledge, int seed)
        {
            float x = p.X + .371f * p.Z + .13f * u;
            float y = p.Y + .121f * p.Z;
            float coarse = Noise(x / 6, y / 5.2f, seed + 1);
            float medium = Noise(x / 2, y / 1.7f, seed + 2);
            float fine = Noise(x / .53f, y / .51f, seed + 3);
            return 2.55f * (fill - .5f) + .16f * Min(2.5f, ledge)
                 + .22f * coarse + .31f * medium + .22f * fine;
        }

        // q is chainage, m. seed identifies the coastal weather pattern.
        // id receives the shelf number. phase is distance from its centre, m.
        // span is the full length of the shelf, m.
        static bool ShelfAt(float q, int seed, out int id, out float phase, out float span)
        {
            float start = -34;
            id = 0;
            while (true)
            {
                span = 4 + 16 * H(id, seed + 11);
                float gap = H(id, seed + 12) < .27f
                          ? 10 + 20 * H(id, seed + 13)
                          : 1.8f + 5.7f * H(id, seed + 14);
                if (q < start + span + gap)
                {
                    phase = q - start - .5f * span;
                    return q >= start && q < start + span;
                }
                start += span + gap;
                id++;
            }
        }

        // s is the measured section. q is the shelf coordinate, m.
        // fine selects close-range frozen spray.
        // p receives the six shared foreshore intervals.
        void ShelfProfile(Station s, float q, bool fine, Profile p)
        {
            int seed = s.Region + 510;
            bool shelf = ShelfAt(q, seed, out int id, out float phase, out float span);
            float width = V.Distance(s.Edge, s.Heel);
            float lobe = .5f + .5f * Field(q / 5.7f, seed);
            float broken = .5f + .5f * Field(q / 1.76f, seed + 1);
            float tilt = .21f * R(id, seed + 15) * phase / Max(2, span * .5f);
            float thickness = .46f + .69f * H(id, seed + 16);
            float front = Min(width * .31f, .29f + 1.48f * lobe + .15f * broken);
            float toe = Max(.06f, front * .65f);
            float face = Min(width * .44f, front + .13f + .12f * broken);
            float shoulder = Min(width * .68f, face + .58f + .38f * lobe);
            float low = .05f + .07f * broken;
            float lip = .28f + .23f * broken;
            float edge = shelf ? lip + Max(.30f, Min(1.20f, thickness + tilt))
                               : lip + .14f + .13f * broken;
            float bank = .98f + .23f * lobe + .12f * broken;
            float cap = shelf ? Max(edge + .065f, bank)
                              : bank - .13f;

            if (s.Dock > 0)
            {
                shelf = false;
                low = .035f;
                lip = s.Base * .32f;
                edge = s.Base * .58f;
                cap = s.Base * .78f;
            }

            // d is the distance from the charted shore, m. y is elevation, m.
            V At(float d, float y) =>
                V.Lerp(s.Edge, s.Heel, Sat(d / Max(.01f, width))) + Y * y;

            float mark = shelf ? 1.6f : -1.5f;
            p.Rows.Add(Sample(s.Edge + Y * Bed, q, -2, true));
            p.Rows.Add(Sample(s.Edge + Y * low, q, -2, true));
            p.Rows.Add(Sample(At(toe, lip), q, mark, true));
            p.Rows.Add(Sample(At(face, edge), q, mark, true));
            p.Rows.Add(Sample(At(shoulder, cap), q, mark, true));
            p.Rows.Add(Sample(At(Mix(shoulder, width, .52f),
                Mix(cap, s.Base, .54f) + (s.Dock > 0 ? 0 : .064f * broken)),
                q, shelf ? 1.8f : .34f, s.Fixed));
            p.Rows.Add(Sample(s.Heel + Y * s.Base, q, 2, s.Fixed));

            if (!fine || s.Fixed || !shelf || s.Dock > 0 || face < .34f) return;
            if (H(s.Seed, 520) > .38f) return;

            V inland = Unit(s.Heel - s.Edge, -X);
            V tangent = Unit(V.Cross(inland, Y), Z);
            int count = 2 + (int)(4 * H(s.Seed, 521));
            for (int j = 0; j < count; j++)
            {
                int key = s.Seed * 13 + j;
                V root = At(face, edge) + tangent * ((j - (count - 1) * .5f) * .115f);
                if (!Inside(root, 0, .19f)) continue;
                iceSites.Add(new IceSite
                {
                    Point = root,
                    Along = tangent,
                    Outer = -inland,
                    Length = .10f + .49f * H(key, 523),
                    Radius = .032f + .039f * H(key, 524),
                    Seed = key,
                    Rank = H(key, 525)
                });
            }
        }

        // s is the coastal section. p receives its complete foreshore profile.
        // fine selects the detailed near-water surface.
        void IceFoot(Station s, Profile p, bool fine)
        {
            ShelfProfile(s, s.Along, fine, p);
            Node shoulder = p.Rows[4], bank = p.Rows[5], heel = p.Rows[6];
            float h = Mix(shoulder.Point.Y, heel.Point.Y, .52f);
            bank.Point.Y = h + (s.Dock > 0 ? 0 : .035f);
            bank.Home = bank.Point.Y;
            bank.Travel = .25f;
            heel.Travel = .25f;
        }

        // s is a measured station. cuts is the drainage network.
        // fine selects close-range relief and shoreline details.
        Profile MakeProfile(Station s, Drain[] cuts, bool fine)
        {
            Profile p = new Profile { S = s };
            IceFoot(s, p, fine);

            float q = s.Along;
            float run = s.Run;
            int region = s.Region;
            bool harbour = HarbourStation(s);
            float north = s.Edge.Z + 396;
            float saddle = harbour ? PierSaddle(north) : 0;
            float northern = harbour ? Ease(415, 478, north) : 0;

            float fanRatio = .309f + .012f * Field(q / 91, region + 601);
            bool cove = !distant && !harbour;
            float target = (cove ? .449f : .365f - .049f * northern)
                         + .013f * Field(q / 87, region + 602);
            float crown = Min(5.8f, Max(2.1f, run * .049f));
            float minimum = harbour ? Mix(92, 70, saddle) - s.Base
                                    : Min(34, s.Crest - s.Base);
            float reserve = Min(run * .087f, 1.2f + .62f * s.Incision);
            float ordinary = fanRatio / .714f
                           + (1 - fanRatio) * (.222f * (1 - target) + 1.035f * target);
            float h = Max(minimum, Min(s.Crest - s.Base,
                      (run - crown - reserve) / Max(.25f, ordinary)));
            h = Max(12, Min(h, 122 - s.Base));

            float fanH = h * fanRatio;
            float upperH = h - fanH;
            float toe = s.Base + fanH;
            float fanRun = fanH / (.704f + .014f * Field(q / 71, region + 603));
            float through = 1;
            float maximum = 0;

            float[] cover = new float[Bands];
            float[] channel = new float[Bands];
            float[] depth = new float[Bands];
            float[] weight = new float[Bands];
            float[] contact = new float[Bands + 1];
            float[] exposed = new float[Bands];
            float[] pitch = new float[Bands];
            float[] contactRun = new float[Bands + 1];
            float[] ledgeRun = new float[Bands];

            float rockTotal = 0, snowTotal = 0;
            for (int k = 0; k < Bands; k++)
            {
                rockTotal += Steps[k];
                snowTotal += Aprons[k];
            }

            float dip = BeddingDip(q, region) + BeddingFault(cuts, q);
            float sum = 0;
            for (int k = 0; k < Bands; k++)
            {
                float t = (k + .5f) / Bands;
                float x = q + BedOffset(q, k, region);
                float core = Channel(cuts, q, t, k, out float incision,
                                     out _, out _, out _);
                channel[k] = core;
                depth[k] = incision;
                through = Min(through, core);
                maximum = Max(maximum, core);

                float edge = Channel(cuts, x, t, k, out _, out _, out _, out _);
                float end = Persistence(x, k, region);
                bool marker = k == 4 || k == 13;
                float wave = FlowWave(q, k, region);

                int group = k < 5 ? 0 : k < 9 ? 1 : k < 14 ? 2 : k < 18 ? 3 : 4;
                float shelter = s.Bowl * Ease(-.05f, .65f,
                    Field((x + group * 11) / 37, region + 640 + group) + .16f);
                float tongue = s.Channel * (1 - Ease(.015f, .245f, t));
                float fill = Max(Ease(.56f, .93f, core),
                             Max(.78f * shelter, .87f * tongue));
                fill = Max(fill, edge * (marker ? .13f : .29f));
                if (core > .94f) fill = 1;

                float r = Steps[k] * (1 - target) / rockTotal;
                float a = Aprons[k] * target / snowTotal;
                float bed = r / (r + a);
                float fluctuation = marker ? .20f : .45f;
                float fraction = bed * (1 + fluctuation * (wave - .95f));
                fraction = Min(.966f, Max(.035f, fraction));
                if (!marker)
                {
                    float pinch = Ease(.025f, .36f, wave);
                    fraction *= pinch * end;
                }
                fraction *= 1 - fill;

                float local = .13f * Field(x / 17, region + 691 + k)
                            + .065f * Field(x / 6.3f, region + 755 + k);
                float thickness = (r + a) * (1 + local);
                weight[k] = thickness;
                sum += thickness;
                exposed[k] = Sat(fraction);
                cover[k] = Max(fill, 1 - Min(1, fraction / .27f));
                p.Cover[k] = cover[k];
            }

            // The fan and the chute compete for measured ground before the beds.
            float floorRun = upperH * .902f;
            float chute = Ease(.62f, .94f, through);
            float fanLimit = run - crown - floorRun;
            float fanMin = fanH * .925f;
            float fanMax = Max(fanMin, run - crown - upperH * .445f);
            fanRun = Min(fanMax, fanRun);
            fanRun = Mix(fanRun, Max(fanMin, Min(fanRun, fanLimit)), chute);
            fanRun = Max(.15f * run, Min(.59f * run, fanRun));

            float possible = run - crown - fanRun;
            if (chute > .2f && possible < upperH * .852f && h > minimum)
            {
                float permitted = (run - crown) /
                    Max(.1f, fanRatio * .96f + (1 - fanRatio) * .866f);
                float reduction = Min(h - minimum, Max(0, h - permitted));
                h -= reduction * chute;
                fanH = h * fanRatio;
                upperH = h - fanH;
                toe = s.Base + fanH;
                fanRun = Min(fanRun, Max(fanH * .94f,
                             run - crown - upperH * .866f));
            }

            float available = Max(.15f, run - crown - fanRun);
            float ordinaryWall = upperH * (.635f + .018f * Field(q / 65, region + 809));
            float wallRun = Min(available, Max(upperH * .49f,
                            ordinaryWall + .54f * s.Incision));
            wallRun = Mix(wallRun, Min(available, upperH * .94f),
                          Max(chute, .51f * maximum));
            wallRun = Min(available, Max(.12f, wallRun));

            // Each contact has its own drift. Adjacent contacts stay ordered.
            contact[0] = 0;
            float accumulated = 0;
            for (int k = 0; k < Bands - 1; k++)
            {
                accumulated += weight[k] / sum;
                float t = (k + 1f) / Bands;
                float drift = ContactDrift(q, k, region);
                float small = .17f * Field(q / 3.7f, region + 911 + k);
                float envelope = Min(1, Min(t, 1 - t) * 7);
                float y = upperH * accumulated + envelope * (dip + drift + small);
                float floor = contact[k] + .44f;
                float ceiling = upperH - (Bands - k - 1) * .44f;
                contact[k + 1] = Max(floor, Min(ceiling, y));
            }
            contact[Bands] = upperH;

            // A thick flow can swallow the small ledge between adjoining flows.
            float rawRun = 0;
            for (int k = 0; k < Bands; k++)
            {
                float rise = contact[k + 1] - contact[k];
                float face = rise * exposed[k];
                float apron = rise - face;
                float rockRun = face * (.218f + .035f * Field(q / 24, region + 810 + k));
                float snowRun = apron * (1.025f + .068f *
                                          Field(q / 21, region + 842 + k));
                float buriedRun = rise * .927f;
                float remove = Ease(.68f, .96f, cover[k]);
                pitch[k] = Mix(rockRun + snowRun, buriedRun, remove);
                ledgeRun[k] = Mix(rockRun, .5f * buriedRun, remove);
                p.Face[k] = face;
                rawRun += pitch[k];
            }

            float previous = 0;
            float walked = 0;
            float minimumWidth = Min(.17f, wallRun / (Bands * 5));
            contactRun[0] = 0;

            for (int k = 0; k < Bands; k++)
            {
                walked += pitch[k];
                float t = (k + 1f) / Bands;
                float position = wallRun * walked / Max(.01f, rawRun);
                float cut = depth[k] * (.32f + .43f * Sin(PI * t));
                float rough = (.2f + .6f * H(k, region + 910))
                            * Field(q / (2 + 4 * H(k, region + 911)),
                                    region + 907 + k);
                float damping = 1 - Ease(.48f, .94f, channel[k]);
                float delta = (cut + rough * damping) * Sin(PI * t);
                float proposed = position + delta;
                float core = Ease(.69f, .965f, channel[k]);
                proposed = Mix(proposed, wallRun * t, core);

                float right = wallRun - (Bands - k - 1) * minimumWidth;
                contactRun[k + 1] = k == Bands - 1 ? wallRun
                    : Max(previous + minimumWidth, Min(right, proposed));
                previous = contactRun[k + 1];
            }

            // The fan has no exposed-rock field. Tracks end before the shoreline.
            for (int j = 1; j <= FanRows; j++)
            {
                float t = (float)j / FanRows;
                float y = s.Base + fanH * t;
                float relief = FanRelief(s, t);
                float fade = 1 - .36f * saddle;
                if (!fine && !s.Fixed) fade *= .72f;
                V point = s.At(fanRun * t, y + relief * fade);
                p.Rows.Add(Sample(point, q, 3, s.Fixed));
            }

            float lastY = 0;
            float lastD = 0;
            for (int k = 0; k < Bands; k++)
            {
                float t = (k + 1f) / Bands;
                float core = Ease(.69f, .965f, channel[k]);
                float a = contact[k];
                float b = contact[k + 1];
                float pair = b - a;
                float r = exposed[k];

                float outerY = Mix(b, upperH * t, core);
                float innerY = Mix(a + pair * r,
                                   upperH * ((k + .5f) / Bands), core);
                float remaining = Bands - k - 1;
                outerY = k == Bands - 1 ? upperH
                       : Max(lastY + .16f, Min(upperH - remaining * .16f, outerY));
                innerY = Max(lastY + .045f, Min(outerY - .045f, innerY));

                float d2 = contactRun[k + 1];
                float width = d2 - lastD;
                float fraction = ledgeRun[k] / Max(.001f, pitch[k]);
                float nose = (.20f + .60f * H(k, region + 921))
                           * Field(q / (2 + 4 * H(k, region + 922)),
                                   region + 923 + k);
                float d1 = lastD + width * fraction
                         + nose * (1 - core) * Min(.61f, width * .33f);
                d1 = Mix(d1, (lastD + d2) * .5f, core);
                d1 = Max(lastD + .045f * width, Min(d2 - .045f * width, d1));

                V first = s.At(fanRun + d1, toe + innerY);
                V second = s.At(fanRun + d2, toe + outerY);
                float supported = d2 - d1;
                float mark = Mark(first, q, cover[k], supported, region + 97 * k);
                if (core > .90f || cover[k] > .89f) mark = 2;
                if (r > .43f && cover[k] < .28f) mark = Min(-.38f, mark);
                float ledge = Mark(second, q, .78f, supported, region + 97 * k + 37);

                p.Rows.Add(Sample(first, q, mark, s.Fixed));
                p.Rows.Add(Sample(second, q, Max(.27f, ledge), s.Fixed));
                p.Face[k] = innerY - lastY;
                lastY = outerY;
                lastD = d2;
            }

            p.Rows.Add(Sample(s.Back + Y * s.Top, q, 2, true));
            return p;
        }

        // a,b,c are ordered terrain samples. stone is the exposed substrate.
        // kind selects intertidal, fan, step, apron, crown or ridge geometry.
        // layer is the geological bed number. fit enables snow slope fitting.
        void Face(Node a, Node b, Node c, string stone, int kind, int layer, bool fit)
        {
            V normal = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (normal.LengthSquared() < 1e-13f) return;
            terrain.Add(new Facet
            {
                A = a, B = b, C = c, Stone = stone,
                Kind = kind, Layer = layer, Fit = fit
            });
        }

        // a,b,c,d are shared grid corners in outside order.
        // stone is the substrate. kind selects the terrain region.
        // layer is the interval index. fit enables snow grade projection.
        void CellFaces(Node a, Node b, Node c, Node d,
                       string stone, int kind, int layer, bool fit)
        {
            V p = a.Point, q = b.Point, r = c.Point, s = d.Point;
            double ac0 = Plan(p, q, r), ac1 = Plan(p, r, s);
            double bd0 = Plan(p, q, s), bd1 = Plan(q, r, s);
            double ac = Math.Min(ac0, ac1);
            double bd = Math.Min(bd0, bd1);

            bool first;
            if (kind == 0 && Max(Abs((float)ac), Abs((float)bd)) < .000001f)
                first = V.DistanceSquared(p, r) <= V.DistanceSquared(q, s);
            else if (ac <= 1e-8 || bd <= 1e-8)
                first = ac > bd;
            else if (fit)
            {
                float ga = Max(Grade(p, q, r), Grade(p, r, s));
                float gb = Max(Grade(p, q, s), Grade(q, r, s));
                float bias = .009f * (V.Distance(p, r) - V.Distance(q, s));
                first = ga + bias <= gb;
            }
            else
                first = V.DistanceSquared(p, r) <= V.DistanceSquared(q, s);

            if (first)
            {
                Face(a, b, c, stone, kind, layer, fit);
                Face(a, c, d, stone, kind, layer, fit);
            }
            else
            {
                Face(a, b, d, stone, kind, layer, fit);
                Face(b, c, d, stone, kind, layer, fit);
            }
        }

        // profiles is a contiguous row of sections. first,last bound a bed run.
        // k is the geological interval. Result is approximate face area, square m.
        static float ExposureArea(List<Profile> profiles, int first, int last, int k)
        {
            float area = 0;
            for (int j = first; j < last; j++)
            {
                float span = profiles[j + 1].S.Along - profiles[j].S.Along;
                area += span * .5f * (profiles[j].Face[k] + profiles[j + 1].Face[k]);
            }
            return area;
        }

        // p is a measured section. Result is its wall-toe row index.
        static int WallToe(Profile p) => FootRows + FanRows;

        // p is a measured section. Result is its front crest row index.
        static int WallHead(Profile p) => WallToe(p) + 2 * Bands;

        // n is a shared sample. point is its designed position, world m.
        // mark is the signed snow field. hold fixes a common profile.
        static void SetSample(Node n, V point, float mark, bool hold)
        {
            n.Point = point;
            n.Home = point.Y;
            n.Mark = mark;
            n.Fixed = hold;
        }

        // p is a coastal section. weight is the common-profile blend fraction.
        // The common profile uses only waterline, heel, rear guide and rear height.
        static void CommonEnd(Profile p, float weight)
        {
            if (weight <= 0) return;

            Station s = p.S;
            int toe = WallToe(p), head = WallHead(p);
            bool exact = weight >= .999999f;
            float length = V.Distance(s.Heel, s.Back);
            float height = s.Top;
            float baseY = 1.82f;
            float fanY = baseY + .30f * (height - baseY);
            float crestY = height - .8f;
            float fanFraction = Min(.43f, Max(.24f,
                (fanY - baseY) / Max(1, length * .72f)));
            float crestFraction = .92f;

            // j is a section row. point is a common world position, m.
            // mark is the joint retention field.
            void Blend(int j, V point, float mark)
            {
                Node n = p.Rows[j];
                V result = exact ? point : V.Lerp(n.Point, point, weight);
                float value = exact ? mark : Mix(n.Mark, mark, weight);
                SetSample(n, result, value, exact || n.Fixed);
            }

            Blend(0, s.Edge + Y * Bed, -2);
            Blend(1, s.Edge + Y * .085f, -2);
            Blend(2, V.Lerp(s.Edge, s.Heel, .14f) + Y * .38f, -1);
            Blend(3, V.Lerp(s.Edge, s.Heel, .23f) + Y * .82f, -1);
            Blend(4, V.Lerp(s.Edge, s.Heel, .39f) + Y * 1.13f, 1);
            Blend(5, V.Lerp(s.Edge, s.Heel, .69f) + Y * 1.48f, 1);
            Blend(6, s.Heel + Y * baseY, 2);

            for (int j = 1; j <= FanRows; j++)
            {
                float t = (float)j / FanRows;
                V point = V.Lerp(s.Heel, s.Back, fanFraction * t)
                        + Y * Mix(baseY, fanY, t);
                Blend(FootRows + j, point, 2);
            }

            for (int k = 0; k < Bands; k += 2)
            {
                float t0 = (float)k / Bands;
                float t1 = (k + 2f) / Bands;
                float tRock = Mix(t0, t1, .60f);
                float dRock = Mix(t0, t1, .26f);

                V a = V.Lerp(s.Heel, s.Back, Mix(fanFraction, crestFraction, t0))
                    + Y * Mix(fanY, crestY, t0);
                V b = V.Lerp(s.Heel, s.Back, Mix(fanFraction, crestFraction, dRock))
                    + Y * Mix(fanY, crestY, tRock);
                V c = V.Lerp(s.Heel, s.Back, Mix(fanFraction, crestFraction, t1))
                    + Y * Mix(fanY, crestY, t1);

                int row = toe + 2 * k;
                Blend(row + 1, V.Lerp(a, b, .5f), 1);
                Blend(row + 2, b, 1);
                Blend(row + 3, V.Lerp(b, c, .5f), 1);
                Blend(row + 4, c, 1);
            }

            Blend(head + 1, s.Back + Y * s.Top, 2);
            if (exact)
            {
                p.S.Base = baseY;
                p.S.Fixed = true;
            }
        }

        // p is a measured section. Resulting contacts represent paired distant flows.
        // The intervening samples remain available for joining full-resolution ends.
        static void DistantBeds(Profile p)
        {
            const int pairs = Bands / 2; // Number of paired geological intervals.
            int toe = WallToe(p), head = WallHead(p);
            Node first = p.Rows[toe], last = p.Rows[head];
            float q = p.S.Along;
            int seed = p.S.Region;
            float height = last.Point.Y - first.Point.Y;
            float run = V.Distance(Flat(first.Point), Flat(last.Point));
            float[] rise = new float[pairs];
            float[] fraction = new float[pairs];
            float[] width = new float[pairs];
            float total = 0, full = 0;

            for (int j = 0; j < pairs; j++)
            {
                int key = seed + 397 * j;
                int k = 2 * j;
                float length = 60 + 100 * H(key, 1240);
                float phase = Turn * H(key, 1241);
                float wave = Sin(Turn * q / length + phase);
                float second = Field(q / (length * .68f), key + 1242);
                bool marker = j == 2 || j == 6;
                float bed = Steps[k] + Steps[k + 1];
                float ledge = Aprons[k] + Aprons[k + 1];

                rise[j] = (bed + ledge) * (1 + .13f * wave + .08f * second);
                float pinch = marker ? 1 : Ease(-.93f, -.44f,
                    Field(q / (78 + 37 * H(key, 1243)), key + 1244));
                float f = marker ? .73f + .075f * wave
                                 : .593f + .149f * wave + .071f * second;
                fraction[j] = Max(.09f, Min(.88f, f * (.22f + .78f * pinch)));
                width[j] = rise[j] * (.225f * fraction[j] + 1.04f * (1 - fraction[j]));
                total += rise[j];
                full += width[j];
            }

            float h = 0, d = 0;
            for (int j = 0; j < pairs; j++)
            {
                int k = j * 2;
                int row = toe + 2 * k;
                float f = fraction[j];
                float h0 = h, d0 = d;
                h += rise[j] / total;
                d += width[j] / full;
                if (j == pairs - 1) h = d = 1;

                float rockRun = .225f * f / (.225f * f + 1.04f * (1 - f));
                float hd = Mix(h0, h, f);
                float rd = Mix(d0, d, rockRun);

                // x is the horizontal progression fraction. y is height fraction.
                V At(float x, float y) =>
                    V.Lerp(Flat(first.Point), Flat(last.Point), x)
                    + Y * (first.Point.Y + height * y);

                V a = At(d0, h0);
                V b = At(rd, hd);
                V c = j == pairs - 1 ? last.Point : At(d, h);
                float mark = f < .21f ? .91f : -.83f;
                SetSample(p.Rows[row + 1], V.Lerp(a, b, .5f), mark, false);
                SetSample(p.Rows[row + 2], b, mark, false);
                SetSample(p.Rows[row + 3], V.Lerp(b, c, .5f), 1, false);
                SetSample(p.Rows[row + 4], c, 1, false);
                p.Cover[k] = p.Cover[k + 1] = f < .21f ? 1 : 0;
                p.Face[k] = p.Face[k + 1] = height * (h - h0) * f * .5f;
            }
        }

        // p is a section. The front crest follows the elevation of its rear guide.
        // The existing vertical bed proportions are retained through the adjustment.
        static void SeatCrown(Profile p)
        {
            int toe = WallToe(p), head = WallHead(p);
            Node a = p.Rows[toe], b = p.Rows[head], c = p.Rows[head + 1];
            float run = V.Distance(Flat(b.Point), Flat(c.Point));
            float allowed = Min(1.6f, .24f * run);
            float target = Max(c.Point.Y - allowed, Min(c.Point.Y + allowed, b.Point.Y));
            float change = target - b.Point.Y;
            float height = Max(.01f, b.Point.Y - a.Point.Y);

            for (int j = toe + 1; j <= head; j++)
            {
                Node n = p.Rows[j];
                float t = Sat((n.Point.Y - a.Point.Y) / height);
                n.Point.Y += change * t;
                n.Home = n.Point.Y;
            }
            c.Fixed = true;
        }

        // a,b,c,d are the corners of a proposed snow cell, world m.
        // limit is maximum rise per horizontal metre, including transverse slope.
        static bool SnowCell(V a, V b, V c, V d, float limit)
        {
            if (Plan(a, b, c) <= .000001 || Plan(a, c, d) <= .000001 ||
                Plan(a, b, d) <= .000001 || Plan(b, c, d) <= .000001)
                return false;

            return Grade(a, b, c) <= limit && Grade(a, c, d) <= limit
                && Grade(a, b, d) <= limit && Grade(b, c, d) <= limit;
        }

        // p is a section. raise is cone rise, m. drop is notch depth, m.
        // retreat moves the fan head towards the sea, m. cut is incision, m.
        // toe and crest receive the proposed ends of a continuous chute, world m.
        static bool ChuteEnds(Profile p, float raise, float drop,
                              float retreat, float cut, out V toe, out V crest)
        {
            Station s = p.S;
            V original = p.Rows[WallToe(p)].Point;
            float length = V.Distance(s.Heel, s.Back);
            float d0 = V.Distance(s.Heel, Flat(original)) * s.Run / Max(.01f, length);
            float y0 = original.Y + raise;
            float y1 = s.Top - drop;
            d0 = Max((y0 - s.Base) * .94f, d0 - retreat);
            float gap = Max(3.4f, drop * 1.13f + .75f);
            float d1 = Min(s.Run - gap, d0 + (y1 - y0) * 1.045f);
            d1 = Min(s.Run - gap, d1 + cut);

            toe = s.At(d0, y0);
            crest = s.At(d1, y1);
            return y1 > y0 + 9 && d1 > d0 + 6
                && (y1 - y0) / (d1 - d0) < 1.238f
                && (y0 - s.Base) / Max(.01f, d0) < 1.12f;
        }

        // profiles are neighbouring sections. first,last delimit the entire drain.
        // centre,half are its chainage and half-width, m.
        // raise,drop,retreat are proposed cone rise, notch and toe displacement, m.
        // toes,heads receive the tested boundaries, world m.
        static bool TestChute(List<Profile> profiles, int first, int last,
                              float centre, float half, float raise, float drop,
                              float retreat, V[] toes, V[] heads)
        {
            float leastRun = float.MaxValue;
            float greatestRise = 0;
            for (int i = first; i <= last; i++)
            {
                Profile p = profiles[i];
                float d = Abs(p.S.Along - centre);
                float cut = .39f * (1 - Ease(.2f, half, d));
                int j = i - first;
                if (!ChuteEnds(p, raise, drop, retreat, cut,
                               out toes[j], out heads[j])) return false;

                float length = V.Distance(p.S.Heel, p.S.Back);
                float projected = V.Distance(Flat(toes[j]), Flat(heads[j]))
                                * p.S.Run / Max(.01f, length);
                leastRun = Min(leastRun, projected);
                greatestRise = Max(greatestRise, heads[j].Y - toes[j].Y);

                if (i == first) continue;
                Profile previous = profiles[i - 1];
                V heel0 = previous.Rows[FootRows].Point;
                V heel1 = p.Rows[FootRows].Point;
                V back0 = previous.Rows[WallHead(previous) + 1].Point;
                V back1 = p.Rows[WallHead(p) + 1].Point;

                if (!SnowCell(heel0, heel1, toes[j], toes[j - 1], 1.155f))
                    return false;
                if (!SnowCell(heads[j - 1], heads[j], back1, back0, 1.16f))
                    return false;

                // Test the actual subdivisions, including the side grade of the cut.
                V a = toes[j - 1], b = toes[j];
                for (int k = 1; k <= 2 * Bands; k++)
                {
                    float t = k / (2f * Bands);
                    V c = V.Lerp(toes[j], heads[j], t);
                    V d0 = V.Lerp(toes[j - 1], heads[j - 1], t);
                    if (!SnowCell(a, b, c, d0, 1.235f)) return false;
                    a = d0;
                    b = c;
                }
            }

            return greatestRise <= leastRun * 1.25f;
        }

        // p is a bedded section. toe,head are tested chute endpoints, world m.
        // side is the distance from the floor edge, m. core locks the verified floor.
        static void LayChute(Profile p, V toe, V head, float side, bool core)
        {
            float weight = core ? 1 : 1 - Ease(0, 9, side);
            int root = WallToe(p), last = WallHead(p);
            V heel = p.Rows[FootRows].Point;
            V oldToe = p.Rows[root].Point;

            for (int j = 1; j <= FanRows; j++)
            {
                Node n = p.Rows[FootRows + j];
                float t = (float)j / FanRows;
                V straight = V.Lerp(heel, toe, t);
                V relief = n.Point - V.Lerp(heel, oldToe, t);
                V target = straight + relief * (.72f * (1 - Ease(.62f, 1, t)));
                if (j == FanRows) target = toe;
                V point = core ? target : V.Lerp(n.Point, target, weight);
                SetSample(n, point, 3, core && j == FanRows);
            }

            for (int j = root + 1; j <= last; j++)
            {
                Node n = p.Rows[j];
                float t = (float)(j - root) / (last - root);
                V target = j == last ? head : V.Lerp(toe, head, t);
                float reach = Mix(8, 1.5f, Sqrt(t));
                weight = core ? 1 : 1 - Ease(0, reach, side);
                V point = core ? target : V.Lerp(n.Point, target, weight);
                float mark = core ? 2 : Mix(n.Mark, 2, weight);
                SetSample(n, point, mark, core);
            }

            for (int k = 0; k < Bands; k++)
            {
                weight = core ? 1 : 1 - Ease(0, Mix(8, 1.5f, Sqrt((k + .5f) / Bands)), side);
                p.Cover[k] = core ? 1 : Mix(p.Cover[k], 1, weight);
                p.Face[k] *= 1 - weight;
            }
        }

        // profiles are the complete measured reach. cuts is its drainage network.
        // Each drain is accepted as a whole or retains its original bedded profile.
        void ChooseChutes(List<Profile> profiles, Drain[] cuts)
        {
            int count = profiles.Count;
            if (count < 5) return;

            bool[] occupied = new bool[count];
            float start = profiles[0].S.Along;
            float end = profiles[count - 1].S.Along;
            if (end <= start) end = profiles[count - 2].S.Along;
            List<Drain> candidates = new List<Drain>();

            foreach (Drain g in cuts)
            {
                if (g.Start > .01f) continue;
                if (g.At <= start + 26 || g.At >= end - 26) continue;
                candidates.Add(g);
            }

            candidates.Sort((a, b) =>
            {
                int order = b.Deep.CompareTo(a.Deep);
                if (order != 0) return order;
                order = H(a.Seed, 1301).CompareTo(H(b.Seed, 1301));
                return order != 0 ? order : a.At.CompareTo(b.At);
            });

            int accepted = 0;
            int quota = (int)Ceiling(candidates.Count * (distant ? .36f : .30f));

            foreach (Drain g in candidates)
            {
                if (accepted >= quota) break;
                float centre = g.At + .32f * g.Lean;
                float half = g.Deep ? 4.9f : Max(2.4f, Min(4.1f, .122f * g.Width));
                half *= .62f + .74f * H(g.Seed, 1311);
                half = Max(half, distant ? 10.5f : 2.1f);

                int first = 1;
                while (first + 1 < count && profiles[first].S.Along < centre - half)
                    first++;
                int last = first;
                while (last + 1 < count - 1 &&
                       profiles[last + 1].S.Along <= centre + half) last++;

                if (first >= count - 2 || last <= first) continue;
                if (profiles[first].S.Along > centre ||
                    profiles[last].S.Along < centre) continue;

                bool free = true;
                int left = first, right = last;
                while (left > 1 && centre - profiles[left - 1].S.Along < half + 9)
                    left--;
                while (right + 1 < count - 1 &&
                       profiles[right + 1].S.Along - centre < half + 9)
                    right++;

                for (int i = left; i <= right; i++)
                    if (occupied[i] || profiles[i].S.Fixed ||
                        profiles[i].S.Along - start < 25 ||
                        end - profiles[i].S.Along < 25)
                        free = false;
                if (!free) continue;

                V[] toes = new V[last - first + 1];
                V[] heads = new V[last - first + 1];
                bool fits = false;
                float raise = 0, drop = 0, retreat = 0;

                for (int attempt = 0; attempt < 6; attempt++)
                {
                    raise = .8f + 1.03f * attempt;
                    drop = Min(12, 1.3f + 1.36f * attempt);
                    retreat = .65f + .84f * attempt;
                    if (!TestChute(profiles, first, last, centre, half,
                                   raise, drop, retreat, toes, heads)) continue;
                    fits = true;
                    break;
                }
                if (!fits) continue;

                for (int i = left; i <= right; i++)
                {
                    Profile p = profiles[i];
                    bool core = i >= first && i <= last;
                    if (core)
                    {
                        LayChute(p, toes[i - first], heads[i - first], 1, true);
                    }
                    else
                    {
                        float d = Abs(p.S.Along - centre);
                        if (ChuteEnds(p, raise, drop, retreat, .12f,
                                      out V toe, out V head))
                            LayChute(p, toe, head, d - half, false);
                    }
                    occupied[i] = true;
                }
                accepted++;
            }
        }

        // profiles are consecutive sections. cuts is their drainage network.
        // The 25 m terminal blend is identical for all coast constructors.
        void CleanBowls(List<Profile> profiles, Drain[] cuts)
        {
            bool loop = ReferenceEquals(profiles[0], profiles[profiles.Count - 1]);
            int count = profiles.Count - (loop ? 1 : 0);
            float start = profiles[0].S.Along;
            float end = profiles[count - 1].S.Along;

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                bool terminal = i == 0 || (!loop && i == count - 1);
                p.S.Fixed = terminal;

                for (int j = 5; j <= WallHead(p); j++)
                    p.Rows[j].Fixed = terminal;

                p.Rows[5].Travel = .25f;
                p.Rows[6].Travel = .25f;
                SeatCrown(p);

                if (distant) DistantBeds(p);

                float distance = Min(p.S.Along - start, end - p.S.Along);
                if (loop)
                {
                    float closing = V.Distance(profiles[count - 1].S.Edge, profiles[0].S.Edge);
                    distance = Min(p.S.Along - start, end + closing - p.S.Along);
                }

                CommonEnd(p, 1 - Ease(0, 25, distance));
            }

            ChooseChutes(profiles, cuts);
        }

        // a,b are adjoining foreshore sections.
        // first,last are inclusive first and exclusive final interval indices.
        void ShoreCells(Profile a, Profile b, int first, int last)
        {
            bool left = a.Rows[3].Mark > 0;
            bool right = b.Rows[3].Mark > 0;
            bool brokenEnd = left != right;

            for (int j = first; j < last; j++)
            {
                Node p = a.Rows[j], q = b.Rows[j];
                Node r = b.Rows[j + 1], s = a.Rows[j + 1];
                int kind = j < 2 ? 0 : j == 2 ? 1 : 2;
                string stone = j == 2 && (left || right) ? Ice : Wet;
                if (brokenEnd && j == 3)
                {
                    kind = 1;
                    stone = Ice;
                }
                CellFaces(p, q, r, s, stone, kind, -1, false);
            }
        }

        // a,b are adjacent wall columns. t is a fraction along their waterline.
        // q is the position used to select a particular ice shelf, m.
        Profile ShoreEnd(Profile a, Profile b, float t, float q)
        {
            Station s = a.S;
            s.Edge = V.Lerp(a.S.Edge, b.S.Edge, t);
            s.Heel = V.Lerp(a.S.Heel, b.S.Heel, t);
            s.Along = Mix(a.S.Along, b.S.Along, t);
            s.Base = Mix(a.S.Base, b.S.Base, t);
            s.Fixed = true;
            s.Dock = Max(a.S.Dock, b.S.Dock);
            Profile p = new Profile { S = s };
            ShelfProfile(s, q, false, p);
            for (int i = 0; i <= FootRows; i++)
                p.Rows[i].U = s.Along;
            return p;
        }

        // a,b are neighbouring profiles. Only the foreshore gains extra end samples.
        void ShoreSpan(Profile a, Profile b)
        {
            bool left = a.Rows[3].Mark > 0;
            bool right = b.Rows[3].Mark > 0;
            float length = b.S.Along - a.S.Along;

            if (distant || left == right || length < .32f ||
                a.S.Dock > 0 || b.S.Dock > 0 ||
                a.S.Fixed || b.S.Fixed)
            {
                ShoreCells(a, b, 0, FootRows);
                return;
            }

            float lo = a.S.Along, hi = b.S.Along;
            for (int j = 0; j < 15; j++)
            {
                float q = (lo + hi) * .5f;
                bool state = ShelfAt(q, a.S.Region + 510, out _, out _, out _);
                if (state == left) lo = q;
                else hi = q;
            }

            float at = Max(.16f, Min(.84f, ((lo + hi) * .5f - a.S.Along) / length));
            float delta = Min(.09f, .095f / length);
            float t0 = at - delta, t1 = at + delta;
            Profile c = ShoreEnd(a, b, t0, lo - .01f);
            Profile d = ShoreEnd(a, b, t1, hi + .01f);

            // Keep the rear bank continuous across the broken vertical ice edge.
            // p is an inserted section. t is its fraction along the original span.
            void Bank(Profile p, float t)
            {
                V position = V.Lerp(a.Rows[4].Point, b.Rows[4].Point, t);
                SetSample(p.Rows[4], position, 1, true);
            }

            Bank(c, t0);
            Bank(d, t1);
            ShoreCells(a, c, 0, 4);
            ShoreCells(c, d, 0, 4);
            ShoreCells(d, b, 0, 4);

            Node u = a.Rows[5], v = b.Rows[5];
            Face(a.Rows[4], c.Rows[4], u, Ice, 2, -1, false);
            Face(c.Rows[4], d.Rows[4], u, Ice, 2, -1, false);
            Face(d.Rows[4], v, u, Ice, 2, -1, false);
            Face(d.Rows[4], b.Rows[4], v, Ice, 2, -1, false);
            ShoreCells(a, b, 5, FootRows);
        }

        // p is a horizontal world position, m. Result is distance to the coast, m.
        static float ShoreDistance(V p)
        {
            V[] land = IceStrait.Land[0];
            V a = land[land.Length - 1];
            float best = float.MaxValue;
            p = Flat(p);
            foreach (V b in land)
            {
                V d = b - a;
                float t = Sat(V.Dot(p - a, d) / Max(.00001f, d.LengthSquared()));
                best = Min(best, V.Distance(p, a + d * t));
                a = b;
            }
            return best;
        }

        // profiles are the measured wall sections. cuts is their drainage network.
        void Rockfall(List<Profile> profiles, Drain[] cuts)
        {
            if (distant || profiles.Count < 2) return;

            foreach (Drain g in cuts)
            {
                if (g.Start > .01f) continue;
                if (g.At < profiles[0].S.Along + 3 ||
                    g.At > profiles[profiles.Count - 1].S.Along - 3) continue;

                int i = 0;
                while (i + 1 < profiles.Count && profiles[i + 1].S.Along < g.At) i++;
                if (i + 1 >= profiles.Count) continue;

                Station a = profiles[i].S, b = profiles[i + 1].S;
                if (a.Dock > 0 || b.Dock > 0) continue;

                float t = Sat((g.At - a.Along) / Max(.001f, b.Along - a.Along));
                V edge = V.Lerp(a.Edge, b.Edge, t);
                V tangent = Unit(b.Edge - a.Edge, -Z);
                V inland = Unit(V.Cross(Y, tangent), -X);
                int heaps = g.Deep ? 2 : 1;

                for (int group = 0; group < heaps; group++)
                {
                    int seed = g.Seed + group * 97;
                    bool high = H(seed, 960) > .79f;
                    float distance = high ? 15 + 5 * H(seed, 961)
                                          : 3.2f + 7.6f * H(seed, 962);
                    V centre = edge + inland * distance + tangent * (3 * R(seed, 963));
                    int count = 4 + (int)(9 * H(seed, 964));
                    float rank = H(seed, 965) - (g.Deep ? .08f : 0);
                    float phase = Turn * H(seed, 966);

                    for (int j = 0; j < count; j++)
                    {
                        int key = seed * 43 + j;
                        float size = j == 0 ? .91f + .33f * H(key, 967)
                                   : .26f + .93f * Pow(H(key, 968), 1.7f);
                        float angle = phase + j * 2.399963f;
                        float radius = j == 0 ? 0 : .80f * Sqrt(j) + .13f * R(key, 969);
                        V point = centre + tangent * (radius * Cos(angle))
                                         + inland * (radius * .79f * Sin(angle));
                        if (!Inside(point, 0, size * 1.12f + .09f)) continue;
                        float range = ShoreDistance(point);

                        sites.Add(new StoneSite
                        {
                            Point = point,
                            Tangent = tangent,
                            Inland = inland,
                            Size = size,
                            Seed = key,
                            Rank = rank + j * .0001f,
                            Tail = range > 5,
                            Land = 0
                        });
                    }
                }
            }
        }

        // a,b are neighbouring coastal profiles. region selects the substrate.
        // Paired distant flows retain the intermediate seam vertices at their ends.
        void WallSpan(Profile a, Profile b, int region)
        {
            int toe = WallToe(a), head = WallHead(a);

            for (int j = FootRows; j < toe; j++)
                CellFaces(a.Rows[j], b.Rows[j], b.Rows[j + 1], a.Rows[j + 1],
                          Shale, 3, -1, true);

            int stride = distant ? 2 : 1;
            for (int j = toe; j < head; j += stride)
            {
                int relative = j - toe;
                int bed = relative / 2;
                bool step = (relative / stride & 1) == 0;
                bool buried = Min(a.Cover[bed], b.Cover[bed]) > .79f;
                string rock = bed == 4 || bed == 13 || bed == 12 ||
                              Steps[bed] >= 3.7f || H(bed, region) < .19f
                            ? Rock : Shale;
                int kind = step ? 4 : 5;
                bool fit = !step || buried;

                Node p = a.Rows[j], q = b.Rows[j];
                Node r = b.Rows[j + stride], s = a.Rows[j + stride];

                bool splitLeft = distant && a.S.Fixed;
                bool splitRight = distant && b.S.Fixed;
                if (splitLeft && splitRight)
                {
                    Node u = a.Rows[j + 1], v = b.Rows[j + 1];
                    CellFaces(p, q, v, u, rock, kind, bed, fit);
                    CellFaces(u, v, r, s, rock, kind, bed, fit);
                }
                else if (splitLeft)
                {
                    Node u = a.Rows[j + 1];
                    Face(p, q, u, rock, kind, bed, fit);
                    Face(u, q, r, rock, kind, bed, fit);
                    Face(u, r, s, rock, kind, bed, fit);
                }
                else if (splitRight)
                {
                    Node v = b.Rows[j + 1];
                    Face(p, q, v, rock, kind, bed, fit);
                    Face(p, v, s, rock, kind, bed, fit);
                    Face(v, r, s, rock, kind, bed, fit);
                }
                else
                    CellFaces(p, q, r, s, rock, kind, bed, fit);
            }

            CellFaces(a.Rows[head], b.Rows[head],
                      b.Rows[head + 1], a.Rows[head + 1],
                      Rock, 6, -1, true);
        }

        // line is a polyline of coastal guides. region is its geological seed.
        // closed selects a cyclic coast. density is horizontal sampling scale.
        // rear receives the sampled rear shoulder for each guide segment.
        void Cliffs(Guide[] line, int region, bool closed, float density,
                    List<Node>[] rear)
        {
            Measure(line, closed);
            Drain[] cuts = Drainages(line[line.Length - 1].Along, region, region != 1301);
            List<Profile> reach = new List<Profile>();
            Profile firstIsland = null;
            Profile previous = null;

            // section is a crossing shared by neighbouring wall cells.
            void Add(Profile section)
            {
                reach.Add(section);
                previous = section;
            }

            // Complete the reach before deciding which drainage floors carry snow.
            void Finish()
            {
                if (reach.Count >= 2)
                {
                    CleanBowls(reach, cuts);
                    Rockfall(reach, cuts);
                    for (int i = 0; i + 1 < reach.Count; i++)
                    {
                        Profile a = reach[i], b = reach[i + 1];
                        ShoreSpan(a, b);
                        WallSpan(a, b, region);
                    }
                }
                reach.Clear();
                previous = null;
            }

            for (int i = 0; i + 1 < line.Length; i++)
            {
                Guide a = line[i], b = line[i + 1];
                bool local = a.Tag == 1 || a.Tag == 2;
                if (distant == local)
                {
                    Finish();
                    continue;
                }

                float length = V.Distance(a.Edge, b.Edge);
                float n = (a.Edge.Z + b.Edge.Z) * .5f + 396;
                float step = distant ? 9.8f
                           : a.Tag == 2 ? 1.85f
                           : n >= 245 && n <= 570 ? 1.10f : 1.83f;
                int count = Math.Max(1, (int)Ceiling(length / (step * density)));
                List<Node> bank = rear[i] = new List<Node>();

                if (previous == null)
                {
                    Station start = Describe(a, b, 0, region, cuts, true);
                    Profile p = MakeProfile(start, cuts, !distant);
                    Add(p);
                    if (closed && i == 0) firstIsland = p;
                }
                bank.Add(previous.Rows[previous.Rows.Count - 1]);

                for (int j = 1; j <= count; j++)
                {
                    float t = (float)j / count;
                    bool end = j == count;
                    Profile p;
                    if (closed && i + 2 == line.Length && end && firstIsland != null)
                        p = firstIsland;
                    else
                    {
                        Station s = Describe(a, b, t, region, cuts, end);
                        p = MakeProfile(s, cuts, !distant);
                    }
                    Add(p);
                    bank.Add(p.Rows[p.Rows.Count - 1]);
                }
            }
            Finish();
        }

        // a,b,c are world positions, m. Result is the absolute rise per metre.
        static float Grade(V a, V b, V c)
        {
            V n = V.Cross(b - a, c - a);
            return Sqrt(n.X * n.X + n.Z * n.Z) / Max(.000001f, Abs(n.Y));
        }

        // f is a terrain triangle. grade is maximum rise per horizontal metre.
        // Result is remaining excess grade before this bounded correction.
        static float ProjectGrade(Facet f, float grade)
        {
            Node a = f.A, b = f.B, c = f.C;
            V p = a.Point, q = b.Point, r = c.Point;
            double det = (double)(q.X - p.X) * (r.Z - p.Z)
                       - (double)(q.Z - p.Z) * (r.X - p.X);
            if (Math.Abs(det) < 1e-9) return 0;

            double ax = (q.Z - r.Z) / det, az = (r.X - q.X) / det;
            double bx = (r.Z - p.Z) / det, bz = (p.X - r.X) / det;
            double cx = (p.Z - q.Z) / det, cz = (q.X - p.X) / det;
            double gx = bx * (q.Y - p.Y) + cx * (r.Y - p.Y);
            double gz = bz * (q.Y - p.Y) + cz * (r.Y - p.Y);
            double length = Math.Sqrt(gx * gx + gz * gz);
            if (length <= grade) return 0;

            double da = a.Fixed ? 0 : (gx * ax + gz * az) / length;
            double db = b.Fixed ? 0 : (gx * bx + gz * bz) / length;
            double dc = c.Fixed ? 0 : (gx * cx + gz * cz) / length;

            if ((da > 0 && p.Y <= a.Home - a.Travel + .0001f) ||
                (da < 0 && p.Y >= a.Home + a.Travel - .0001f)) da = 0;
            if ((db > 0 && q.Y <= b.Home - b.Travel + .0001f) ||
                (db < 0 && q.Y >= b.Home + b.Travel - .0001f)) db = 0;
            if ((dc > 0 && r.Y <= c.Home - c.Travel + .0001f) ||
                (dc < 0 && r.Y >= c.Home + c.Travel - .0001f)) dc = 0;

            double norm = da * da + db * db + dc * dc;
            if (norm < 1e-15) return 0;
            double move = .83 * (length - grade) / norm;
            double largest = Math.Max(Math.Abs(da),
                             Math.Max(Math.Abs(db), Math.Abs(dc)));
            move = Math.Min(move, .36 / Math.Max(1e-12, largest));

            a.Point.Y -= (float)(move * da);
            b.Point.Y -= (float)(move * db);
            c.Point.Y -= (float)(move * dc);
            Hold(a);
            Hold(b);
            Hold(c);
            return (float)(length - grade);
        }

        // n is a shared sample. Its individual travel allowance is measured in m.
        static void Hold(Node n)
        {
            if (n.Fixed) return;
            n.Point.Y = Max(n.Home - n.Travel, Min(n.Home + n.Travel, n.Point.Y));
        }

        // passes is the maximum number of alternating grade projections.
        // The waterline and ice shelves retain their designed shape.
        void FitSnow(int passes)
        {
            for (int pass = 0; pass < passes; pass++)
            {
                float error = 0;
                for (int priority = 0; priority < 2; priority++)
                {
                    for (int j = 0; j < terrain.Count; j++)
                    {
                        int i = (pass & 1) == 0 ? j : terrain.Count - 1 - j;
                        Facet f = terrain[i];
                        if (!f.Fit || f.Kind < 3) continue;
                        bool sheet = f.Kind == 3 || f.Kind == 6;
                        if (sheet != (priority == 1)) continue;
                        float grade = f.Kind == 3 ? 1.105f
                                    : f.Kind == 6 ? 1.12f : SnowGrade;
                        error = Max(error, ProjectGrade(f, grade));
                    }
                }
                if (error < .00035f) break;
            }
        }

        // f is an oversteep fan triangle. Lower its free uphill samples, m.
        // The bottom two bank rows retain their original movement allowance.
        static bool LowerFan(Facet f)
        {
            Node a = f.A, b = f.B, c = f.C;
            if (a.Point.Y < b.Point.Y) (a, b) = (b, a);
            if (a.Point.Y < c.Point.Y) (a, c) = (c, a);
            if (b.Point.Y < c.Point.Y) (b, c) = (c, b);

            float before = Grade(a.Point, b.Point, c.Point);
            if (before <= 1.244f) return false;

            // n is an uphill sample. floor is its minimum permissible height, m.
            bool Lower(Node n, float floor)
            {
                if (n.Fixed || n.Travel < .3f) return false;
                float old = n.Point.Y;
                float limit = Max(floor, n.Home - n.Travel);
                if (limit >= old - .0001f) return false;

                float best = old;
                float score = Grade(a.Point, b.Point, c.Point);
                for (int j = 1; j <= 12; j++)
                {
                    n.Point.Y = Mix(old, limit, j / 12f);
                    float g = Grade(a.Point, b.Point, c.Point);
                    if (g < score)
                    {
                        score = g;
                        best = n.Point.Y;
                    }
                    if (score < 1.19f) break;
                }

                n.Point.Y = best;
                return best < old - .00001f;
            }

            bool changed = Lower(a, Max(c.Point.Y, a.Point.Y - .38f));
            changed |= Lower(b, Max(c.Point.Y, b.Point.Y - .28f));
            return changed;
        }

        // Settle residual fan and crown slopes before clipping and material selection.
        void SeatSnowSheets()
        {
            List<Facet> sheets = new List<Facet>();
            foreach (Facet f in terrain)
            {
                if (f.Kind != 3 && f.Kind != 6) continue;
                sheets.Add(f);
                f.Fit = true;
            }

            for (int pass = 0; pass < 96; pass++)
            {
                bool pending = false;
                for (int j = 0; j < sheets.Count; j++)
                {
                    int i = (pass & 1) == 0 ? j : sheets.Count - 1 - j;
                    Facet f = sheets[i];
                    float grade = Grade(f.A.Point, f.B.Point, f.C.Point);
                    if (grade <= 1.236f) continue;
                    pending = true;
                    if (f.Kind == 3 && pass < 32) LowerFan(f);
                    ProjectGrade(f, 1.199f);
                }
                if (!pending) break;
            }

            // Subsequent exposure cleanup must preserve the established fan surface.
            foreach (Facet f in sheets)
            {
                if (Geometric(f).Y < SnowUp + .0005f) continue;
                f.A.Fixed = true;
                f.B.Fixed = true;
                f.C.Fixed = true;
                f.Buried = true;
            }
        }

        // f is a terrain facet. Result is the outward unit face normal.
        static V Geometric(Facet f) =>
            Unit(V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point), Y);

        // f is a terrain facet. Result selects a predominantly exposed rock face.
        static bool Exposed(Facet f)
        {
            if (f.Kind != 4 && f.Kind != 5) return false;
            if (f.Buried) return false;
            if (f.Normal.Y < SnowUp) return true;
            return f.Kind == 4 && (f.A.Mark + f.B.Mark + f.C.Mark) < -.6f;
        }

        // a,b are endpoints of a previously intersected terrain edge.
        Node Crossing(Node a, Node b)
        {
            var key = a.Id < b.Id ? (a.Id, b.Id) : (b.Id, a.Id);
            intersections.TryGetValue(key, out Node n);
            return n;
        }

        // result receives the clipped terrain. f is the original terrain facet.
        // a,b,c are shared corner samples. snow selects the resulting material.
        static void Fragment(List<Facet> result, Facet f, Node a, Node b, Node c,
                             bool snow)
        {
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-13f) return;
            V normal = Unit(cross, f.Normal);
            if (normal.Y < SnowUp) snow = false;
            result.Add(new Facet
            {
                A = a, B = b, C = c,
                Kind = f.Kind,
                Layer = f.Layer,
                Stone = f.Stone,
                Fit = snow,
                Buried = snow,
                Area = cross.Length() * .5f,
                Normal = normal
            });
        }

        // result receives one conforming subdivision. f is its original triangle.
        // Intersections made by the opposite face are included in this subdivision.
        void ClipFacet(List<Facet> result, Facet f)
        {
            Node a = f.A, b = f.B, c = f.C;
            Node ab = Crossing(a, b), bc = Crossing(b, c), ca = Crossing(c, a);
            int cover = Coverage(f, out float x, out float y, out float z);
            int cuts = (ab == null ? 0 : 1) + (bc == null ? 0 : 1)
                     + (ca == null ? 0 : 1);

            if (cuts == 0)
            {
                Fragment(result, f, a, b, c, cover == 3);
                return;
            }

            if (cuts == 1)
            {
                if (ab == null)
                {
                    if (bc != null)
                    {
                        (a, b, c) = (b, c, a);
                        ab = bc;
                    }
                    else
                    {
                        (a, b, c) = (c, a, b);
                        ab = ca;
                    }
                }
                Fragment(result, f, a, ab, c, cover == 3);
                Fragment(result, f, ab, b, c, cover == 3);
                return;
            }

            if (cuts == 2)
            {
                if (ab == null)
                {
                    (a, b, c) = (c, a, b);
                    (x, y, z) = (z, x, y);
                    (ab, bc, ca) = (ca, ab, bc);
                }
                else if (ca == null)
                {
                    (a, b, c) = (b, c, a);
                    (x, y, z) = (y, z, x);
                    (ab, bc, ca) = (bc, ca, ab);
                }

                bool isolated = x >= 0;
                bool other = cover == 3 || (cover != 0 && !isolated);
                Fragment(result, f, a, ab, ca, isolated);
                Fragment(result, f, ab, b, c, other);
                Fragment(result, f, ab, c, ca, other);
                return;
            }

            Fragment(result, f, a, ab, ca, x >= 0);
            Fragment(result, f, ab, b, bc, y >= 0);
            Fragment(result, f, ca, bc, c, z >= 0);
            Fragment(result, f, ab, bc, ca, cover >= 2);
        }

        // Performs clipping once before measuring connected material patches.
        void ClipTerrain()
        {
            intersections.Clear();
            foreach (Facet f in terrain)
            {
                f.Normal = Geometric(f);
                int cover = Coverage(f, out float x, out float y, out float z);
                if (cover == 0 || cover == 3) continue;
                if ((x >= 0) != (y >= 0)) Cut(f.A, f.B, x, y);
                if ((y >= 0) != (z >= 0)) Cut(f.B, f.C, y, z);
                if ((z >= 0) != (x >= 0)) Cut(f.C, f.A, z, x);
            }

            List<Facet> clipped = new List<Facet>(terrain.Count + intersections.Count * 2);
            foreach (Facet f in terrain) ClipFacet(clipped, f);
            terrain.Clear();
            terrain.AddRange(clipped);
        }

        // Measure edge-connected material components on the actual clipped surface.
        // Small rock patches receive a new slope fit before accepting snow.
        void CleanIslands()
        {
            ClipTerrain();

            int count = terrain.Count;
            int[] parent = new int[count];
            float[] area = new float[count];
            bool[] openSnow = new bool[count];
            Dictionary<(int, int), int> edges = new Dictionary<(int, int), int>();

            // i is a clipped triangle index. Result is its component index.
            int Root(int i)
            {
                while (parent[i] != i)
                {
                    parent[i] = parent[parent[i]];
                    i = parent[i];
                }
                return i;
            }

            // a,b are sample serial numbers. i is the adjoining triangle index.
            void Join(int a, int b, int i)
            {
                var key = a < b ? (a, b) : (b, a);
                if (edges.TryGetValue(key, out int j))
                {
                    if (terrain[i].Buried != terrain[j].Buried) return;
                    int u = Root(i), v = Root(j);
                    if (u != v) parent[u] = v;
                }
                else edges.Add(key, i);
            }

            for (int pass = 0; pass < 4; pass++)
            {
                edges.Clear();
                Array.Clear(area, 0, count);
                Array.Clear(openSnow, 0, count);

                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    parent[i] = i;
                    V cross = V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point);
                    f.Normal = Unit(cross, Y);
                    f.Area = .5f * cross.Length();
                    if (f.Kind < 3) continue;

                    if (f.Normal.Y < SnowUp) f.Buried = false;
                    Join(f.A.Id, f.B.Id, i);
                    Join(f.B.Id, f.C.Id, i);
                    Join(f.C.Id, f.A.Id, i);
                }

                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    if (f.Kind < 3) continue;
                    int root = Root(i);
                    area[root] += f.Area;
                    if (f.Kind == 3 || f.Kind == 6 ||
                        (f.Kind == 7 && (f.A.Fixed || f.B.Fixed || f.C.Fixed)))
                        openSnow[root] = true;
                }

                bool changed = false;
                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    if (f.Kind < 3) continue;
                    int root = Root(i);
                    if (f.Buried)
                    {
                        if (!openSnow[root] && area[root] < 6)
                        {
                            f.Buried = false;
                            f.Fit = false;
                            changed = true;
                        }
                    }
                    else if (area[root] < 25 || f.Kind == 3)
                    {
                        f.Fit = true;
                        f.Buried = true;
                        changed = true;
                    }
                }

                if (!changed) break;
                FitSnow(18);
                foreach (Facet f in terrain)
                {
                    if (f.Kind < 3) continue;
                    f.Normal = Geometric(f);
                    if (f.Normal.Y < SnowUp + .00003f)
                        f.Buried = false;
                }
            }
        }

        // f is a terrain facet. n is one of its three shared corner samples.
        // Result is the signed snow retention field at the sample.
        static float Retention(Facet f, Node n)
        {
            if (f.Kind < 2) return -2;
            if (f.Normal.Y < SnowUp + .0004f) return -2;
            if (f.Buried || f.Kind == 3 || f.Kind == 6) return 2;
            if (f.Kind == 2 || f.Kind == 7) return n.Mark;
            if (f.Kind == 5)
                return n.Mark < -.68f ? .18f : Max(.075f, n.Mark + .27f);
            if (f.Layer == 4 || f.Layer == 13)
                return n.Mark - .16f;
            return n.Mark;
        }

        // f is a material-clipped face. a,b,c receive its signed corner values.
        static int Coverage(Facet f, out float a, out float b, out float c)
        {
            a = Retention(f, f.A);
            b = Retention(f, f.B);
            c = Retention(f, f.C);
            return (a >= 0 ? 1 : 0) + (b >= 0 ? 1 : 0) + (c >= 0 ? 1 : 0);
        }

        // Count the already clipped triangles and accumulate their shading normals.
        int Candidate()
        {
            int count = backs.Count;
            foreach (Node n in nodes)
            {
                n.SnowSum = V.Zero;
                n.RockSum = V.Zero;
            }

            foreach (Facet f in terrain)
            {
                V cross = V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point);
                if (cross.LengthSquared() < 1e-13f) continue;
                f.Normal = Unit(cross, Y);
                if (f.Normal.Y < SnowUp) f.Buried = false;
                count++;
                V normal = f.Normal * Min(2.5f, Sqrt(Max(.01f, cross.Length())));
                if (f.Buried)
                {
                    f.A.SnowSum += normal;
                    f.B.SnowSum += normal;
                    f.C.SnowSum += normal;
                }
                else
                {
                    f.A.RockSum += normal;
                    f.B.RockSum += normal;
                    f.C.RockSum += normal;
                }
            }
            return count;
        }

        // a,b are edge samples. x,y are their signed snow retention values.
        // Each edge owns one intersection, including the adjoining uncut face.
        Node Cut(Node a, Node b, float x, float y)
        {
            if (a.Id > b.Id) return Cut(b, a, y, x);
            var key = (a.Id, b.Id);
            if (intersections.TryGetValue(key, out Node previous)) return previous;

            float t = Max(.018f, Min(.982f, x / (x - y)));
            V point = V.Lerp(a.Point, b.Point, t);
            Node n = new Node(point, Mix(a.U, b.U, t), 0,
                              a.Fixed && b.Fixed, serial++);
            n.Home = Mix(a.Home, b.Home, t);
            n.Travel = Min(a.Travel, b.Travel);
            intersections.Add(key, n);
            nodes.Add(n);
            return n;
        }

        // material is the final material key. a,b,c are ordered shared samples.
        // f is the geometric parent face.
        void TerrainTriangle(string material, Node a, Node b, Node c, Facet f)
        {
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-13f) return;
            V face = Unit(cross, f.Normal);
            if (material == Snow && face.Y < SnowUp) material = f.Stone;
            bool snow = material == Snow;
            float blend = snow ? .91f : material == Wet ? .32f : .19f;
            V na = V.Lerp(face, Unit(snow ? a.SnowSum : a.RockSum, face), blend);
            V nb = V.Lerp(face, Unit(snow ? b.SnowSum : b.RockSum, face), blend);
            V nc = V.Lerp(face, Unit(snow ? c.SnowSum : c.RockSum, face), blend);

            // p is a shared terrain sample. Result is its texture coordinate, repeats.
            UV Map(Node p)
            {
                if (material == Rock || material == Shale)
                    return new UV(p.U + .13f * p.Point.X - .09f * p.Point.Z, p.Point.Y)
                         / Scale(material);
                return Project(p.Point, face, material);
            }

            T(material, a.Point, b.Point, c.Point, V.Zero,
              Map(a), Map(b), Map(c), na, nb, nc, true);
        }

        // f is a fitted, clipped and connected terrain triangle.
        void Emit(Facet f)
        {
            TerrainTriangle(f.Buried ? Snow : f.Stone, f.A, f.B, f.C, f);
        }

        // a,b,c are rear terrain corners, world m. Winding follows land in plan.
        void InlandTriangle(V a, V b, V c)
        {
            double plan = Plan(a, b, c);
            if (Math.Abs(plan) < .00001) return;
            if (plan < 0) (b, c) = (c, b);
            backs.Add((a, b, c));
        }

        // bank is the sampled crest edge. centre is an interior anchor, world m.
        // The endpoint elevations are affine along each edge.
        void JoinBanks(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;
            V a = bank[0].Point, b = bank[bank.Count - 1].Point;
            double sign = Plan(centre, a, b);
            if (Math.Abs(sign) < .00001) return;
            for (int i = 0; i + 1 < bank.Count; i++)
            {
                V p = bank[i].Point, q = bank[i + 1].Point;
                if (Plan(centre, p, q) * sign <= 0) continue;
                InlandTriangle(centre, p, q);
            }
        }

        // x is chart easting, m. Result is ridge elevation, m.
        static float RidgeHeight(float x)
        {
            float saddle0 = 1 - Ease(32, 178, Abs(x - 606));
            float saddle1 = 1 - Ease(26, 148, Abs(x - 1438));
            float longForm = 5.1f * Field(x / 306, 3021);
            float medium = 2.65f * Field(x / 77, 3022);
            float small = 1.18f * Field(x / 19, 3023);
            float shelf = 1 - .68f * Max(1 - Ease(60, 154, Abs(x - 343)),
                                        1 - Ease(70, 161, Abs(x - 1138)));
            return 174 + longForm + shelf * (medium + small)
                 - 28 * saddle0 - 24 * saddle1;
        }

        // x is chart easting, m. t is the fractional climb behind the coast.
        // head receives rock-head relief, m. trough receives channel depth, m.
        static float RidgeRib(float x, float t, out float head, out float trough)
        {
            float result = 0;
            head = 0;
            trough = 0;
            float centre = -96;
            for (int j = 0; j < 48 && centre < 2150; j++)
            {
                float spacing = 30 + 110 * H(j, 3040);
                float axis = centre + (1 - t) * (12 + 27 * R(j, 3041))
                           + 2.7f * Field(t * 4, 3050 + j);
                float width = 7.6f + 21.4f * H(j, 3042);
                float start = .12f + .53f * H(j, 3043);
                float funnel = Max(.03f, Sat((t - start) / Max(.1f, 1 - start)));
                float d = Abs(x - axis);
                float w = width * (.13f + .87f * Sqrt(funnel));
                float rock = (1 - Ease(.28f, 1.09f, d / Max(1, w)))
                           * Ease(start - .08f, start + .12f, t);
                float blank = 1 - Ease(.66f, .91f, Field(centre / 168, 3044));
                result = Max(result, rock * blank);
                float nose = 1 - Ease(.04f, 1.26f, d / Max(1, width));
                head = Max(head, nose * blank * (3.1f + 5.6f * H(j, 3045)));
                float groove = Abs(x - axis - .41f * spacing) / Max(4, spacing * .21f);
                trough = Max(trough, (1 - Ease(.05f, 1, groove))
                                     * (1.6f + 3.1f * H(j, 3046)));
                centre += spacing;
            }
            return result;
        }

        // banks contains the connected front shoulder of the northern mainland.
        void NorthernRidge(List<Node>[] banks)
        {
            const int rows = 12; // Number of intervals up the secondary mountain.
            Node[] previous = null;
            foreach (List<Node> bank in banks)
            {
                if (bank == null) continue;
                for (int i = 0; i < bank.Count; i++)
                {
                    if (i == 0 && previous != null) continue;
                    Node front = bank[i];
                    V p = front.Point;
                    float x = p.X + 225;
                    float run = 1500 - (p.Z + 396);
                    float shoulder = RidgeHeight(x);
                    Node[] line = new Node[rows + 1];
                    line[0] = front;
                    for (int j = 1; j <= rows; j++)
                    {
                        float t = (float)j / rows;
                        float rock = RidgeRib(x, t, out float head, out float trough);
                        float slope = t * (.79f + .21f * t);
                        float drift = 1.37f * Noise(x / 34, t * 4, 3091);
                        float slide = .74f * Field((x + 4 * t) / 6, 3092)
                                    * Ease(.09f, .32f, t) * (1 - Ease(.72f, 1, t));
                        float relief = (head - trough) * Ease(.06f, .8f, t)
                                     + drift * Sin(PI * t) + slide;
                        float y = Mix(p.Y, shoulder, slope) + relief;
                        float advance = -.13f * run * Sin(PI * t) * rock;
                        float interval = run / rows;
                        float previousZ = line[j - 1].Point.Z;
                        float minimumZ = previousZ + .32f * interval;
                        float maximumZ = p.Z + run - (rows - j) * .32f * interval;
                        float z = j == rows ? p.Z + run
                                : Max(minimumZ, Min(maximumZ, p.Z + run * t + advance));
                        V point = new V(p.X, y, z);
                        float mark = .56f - rock - .13f * Ease(.79f, 1, t)
                                   + .18f * Noise(x / 6, y / 4, 3093);
                        line[j] = Sample(point, front.U, mark, j == rows);
                    }
                    if (previous != null)
                    {
                        for (int j = 0; j < rows; j++)
                        {
                            Node a = previous[j], b = line[j];
                            Node c = line[j + 1], d = previous[j + 1];
                            bool fit = Min(Min(a.Mark, b.Mark), Min(c.Mark, d.Mark)) > -.12f;
                            CellFaces(a, b, c, d, Rock, 7, -1, fit);
                        }
                    }
                    previous = line;
                }
            }
        }

        // density is the dimensionless horizontal resolution multiplier.
        // Each local and distant reach uses the same boundary section.
        void Mainland(float density)
        {
            V[] land = IceStrait.Land[0];

            // n is chart northing, m. x is heel easting, m.
            // bx,bn are rear guide coordinates, m.
            Guide HarbourBend(float n, float x, float bx, float bn) =>
                new Guide(AtNorth(land[7], land[8], n), P(x, n), P(bx, bn),
                          74 + 5 * (1 - Ease(259, 310, n)), 1);

            Guide[] south =
            {
                G(land[2],P(0,980),60,0),
                G(land[3],P(0,790),107,0),
                new Guide(AtNorth(land[3],land[4],720),P(112,720),P(0,720),105,1),
                new Guide(land[4],P(89,641),P(0,632),96,1),
                new Guide(land[5],P(113,501),P(0,493),105,1),
                new Guide(land[6],P(79,396),P(0,372),76,1),
                new Guide(land[7],P(124,361),P(19,313),74,1),
                HarbourBend(354,123.5f,19,306),
                HarbourBend(350,123,19,302),
                HarbourBend(326,121,19,278),
                HarbourBend(323,120.7f,19,275),
                HarbourBend(320,120.4f,19,272),
                HarbourBend(317,120,19,269),
                HarbourBend(283,117,19,235),
                HarbourBend(279,116.5f,19,231),
                new Guide(land[8],P(116,246),P(19,190),82,1),
                new Guide(land[9],P(296,183),P(212,40),103,1),
                new Guide(AtNorth(land[9],land[10],180),P(307,173),P(251,28),103,0),
                G(land[10],P(405,0),90,0),
                G(land[11],P(615,0),73,0),
                G(land[12],P(717,0),82,0),
                G(land[13],P(815,115),78,0),
                G(land[14],P(832,112),76,0),
                G(land[15],P(843,57),74,0),
                new Guide(land[16],P(962,54),P(985,0),72,2),
                new Guide(land[17],P(1066,69),P(1153,0),87,2),
                new Guide(land[18],P(1086,242),P(1166,148),94,2),
                new Guide(land[19],P(1172,217),P(1220,104),96,0),
                G(land[20],P(1320,0),90,0),
                G(land[21],P(1469,246),64,0),
                G(land[22],P(1490,460),64,0),
                G(land[23],P(1501,506),64,0),
                G(land[24],P(1515,473),64,0),
                G(land[25],P(1510,330),64,0),
                G(land[26],P(1517,178),64,0),
                G(land[27],P(1580,8),64,0),
                G(land[28],P(1610,0),64,0)
            };

            List<Node>[] banks = new List<Node>[south.Length - 1];
            Cliffs(south, 1301, false, density, banks);

            V west = P(0,245) + Y * 75;
            V corner = P(0,0) + Y * 94;
            V middle = P(810,0) + Y * 78;
            V cove = P(1180,0) + Y * 89;
            V cape = P(1502,340) + Y * 64;
            V lower = P(1495,0) + Y * 64;

            for (int i = 5; i <= 14; i++) JoinBanks(banks[i], west);
            for (int i = 15; i <= 17; i++) JoinBanks(banks[i], corner);
            for (int i = 20; i <= 23; i++) JoinBanks(banks[i], middle);
            for (int i = 25; i <= 27; i++) JoinBanks(banks[i], cove);
            JoinBanks(banks[28], lower);
            for (int i = 29; i <= 33; i++) JoinBanks(banks[i], cape);
            JoinBanks(banks[34], lower);
            JoinBanks(banks[35], lower);

            if (!distant)
            {
                InlandTriangle(west, south[15].Back + Y * south[15].Top, corner);
                return;
            }

            V left = south[29].Back + Y * south[29].Top;
            V right = south[34].Back + Y * south[34].Top;
            InlandTriangle(left, cape, lower);
            InlandTriangle(cape, right, lower);

            V[] n = IceStrait.Land[1];
            Guide[] north =
            {
                G(n[3],P(2000,1440),105,0),
                G(n[4],P(1800,1412),108,0),
                G(n[5],P(1630,1460),102,0),
                G(n[6],P(1440,1370),109,0),
                G(n[7],P(1240,1410),105,0),
                G(n[8],P(1040,1325),106,0),
                G(n[9],P(850,1360),103,0),
                G(n[10],P(690,1260),110,0),
                G(n[11],P(505,1300),104,0),
                G(n[12],P(330,1200),108,0),
                G(n[13],P(165,1240),98,0),
                G(n[14],P(0,980),60,0)
            };
            List<Node>[] northern = new List<Node>[north.Length - 1];
            Cliffs(north, 4103, false, density, northern);
            NorthernRidge(northern);

            V[] island = IceStrait.Land[2];
            Guide[] anvil =
            {
                G(island[0],P(728,526),105,0),
                G(island[1],P(783,571),112,0),
                G(island[2],P(880,608),116,0),
                G(island[3],P(1040,615),99,0),
                G(island[4],P(1160,616),108,0),
                G(island[5],P(1210,581),110,0),
                G(island[6],P(1180,545),108,0),
                G(island[7],P(1110,520),104,0),
                G(island[8],P(940,527),102,0),
                G(island[9],P(817,494),111,0),
                G(island[10],P(764,499),107,0),
                G(island[0],P(728,526),105,0)
            };
            List<Node>[] islandBanks = new List<Node>[anvil.Length - 1];
            Cliffs(anvil, 7109, true, density, islandBanks);
            V centre = P(970,561) + Y * 106;
            foreach (List<Node> bank in islandBanks) JoinBanks(bank, centre);
        }

        // Builds and measures a complete candidate before committing any wall faces.
        // allowance is the triangle count available for all coast geometry.
        void Coast(int allowance)
        {
            float density = 1;
            int count;
            do
            {
                terrain.Clear();
                nodes.Clear();
                backs.Clear();
                sites.Clear();
                intersections.Clear();
                serial = 0;
                int iceStart = iceSites.Count;
                Mainland(density);
                FitSnow(42);
                SeatSnowSheets();
                CleanIslands();
                count = Candidate();
                if (count <= allowance) break;
                iceSites.RemoveRange(iceStart, iceSites.Count - iceStart);
                density *= Max(1.055f, (float)count / allowance * 1.025f);
            }
            while (true);

            foreach (Facet f in terrain) Emit(f);
            foreach (var triangle in backs)
            {
                V a = triangle.Item1, b = triangle.Item2, c = triangle.Item3;
                Tri(Grade(a, b, c) <= SnowGrade ? Snow : Rock, a, b, c, Y, true);
            }
            terrain.Clear();
            nodes.Clear();
            backs.Clear();
            intersections.Clear();
        }

        // p is the block contact point, m. along,inland are horizontal unit axes.
        // size is the long radius, m. seed is the local shape variation index.
        // ground includes the block cap in the ground lookup.
        void FallenBlock(V p, V along, V inland, float size, int seed, bool ground)
        {
            const int sides = 6; // Number of irregular block outline corners.
            float angle = Turn * H(seed, 540);
            V u = along * Cos(angle) + inland * Sin(angle);
            V v = inland * Cos(angle) - along * Sin(angle);
            float depth = size * (.65f + .25f * H(seed, 541));
            float height = size * (.62f + .38f * H(seed, 542));
            float tilt = .10f * R(seed, 543);
            float phase = Turn * H(seed, 544);
            float cap = .09f + .15f * H(seed, 545);
            bool capped = !ground || H(seed, 546) > .26f;

            V[] lower = new V[sides], waist = new V[sides];
            V[] rim = new V[sides], snow = new V[sides];

            V bottom = p - Y * (height * 1.16f);
            V top = p + u * (.055f * size) + Y * (height * .77f + cap);

            for (int i = 0; i < sides; i++)
            {
                float a = phase + Turn * i / sides + .12f * R(seed, 550 + i);
                float rough = .79f + .20f * H(seed, 560 + i);
                V arm = (u * (size * Cos(a)) + v * (depth * Sin(a))) * rough;
                float cut = .63f + .16f * H(seed, 570 + i);

                lower[i] = bottom + arm * .68f;
                waist[i] = p + arm + Y * (height * (.02f + .16f * H(seed, 580 + i)));
                rim[i] = p + arm * cut + u * (.055f * size)
                       + Y * (height * (.47f + .14f * H(seed, 590 + i))
                            + tilt * V.Dot(arm, u));
                snow[i] = rim[i] + Y * cap - arm * .14f;
            }

            string stone = ground && p.Y < 3 ? Wet : H(seed, 600) > .58f ? Shale : Rock;

            for (int i = 0; i < sides; i++)
            {
                int k = (i + 1) % sides;
                V f = Flat((waist[i] + waist[k]) * .5f - p);

                Q(stone, lower[i], lower[k], waist[k], waist[i], f, ground);
                Q(stone, waist[i], waist[k], rim[k], rim[i],
                  f + Y * (.35f * size), ground);

                if (capped)
                {
                    Q(Ice, rim[i], rim[k], snow[k], snow[i],
                      f + Y * (.18f * size), ground);
                    V normal = Unit(V.Cross(snow[i] - top, snow[k] - top), Y);
                    string material = Abs(normal.Y) >= SnowUp ? Snow : Ice;
                    V ni = Unit(Y + Flat(snow[i] - p) * (.56f / size), Y);
                    V nk = Unit(Y + Flat(snow[k] - p) * (.56f / size), Y);
                    T(material, top, snow[i], snow[k], Y,
                      Project(top, Y, material), Project(snow[i], Y, material),
                      Project(snow[k], Y, material), Y, ni, nk, ground);
                }
                else
                    Tri(stone, top - Y * cap, rim[i], rim[k], Y, ground);
                Tri(stone, bottom, lower[k], lower[i], -Y);
            }
        }

        // a,b are top edge endpoints, m. outer is the outward horizontal unit vector.
        // seed selects edge variation. quay selects the wider quay drift.
        void SnowEdge(V a, V b, V outer, int seed, bool quay)
        {
            float length = V.Distance(a, b);
            V along = Unit(b - a, X);
            int count = Math.Max(2, (int)Ceiling(length / 1.64f));
            V[] inner = new V[count + 1], middle = new V[count + 1];
            V[] lip = new V[count + 1], low = new V[count + 1];

            for (int i = 0; i <= count; i++)
            {
                float t = (float)i / count;
                float d = t * length;
                float group = Field(d / 7.9f, seed + 1);
                float detail = Field(d / 2.3f, seed + 2);
                float fade = Ease(0, 1.7f, Min(d, length - d));
                float width = (quay ? .83f : .54f)
                            + .22f * group + .11f * detail;
                float height = (.137f + .064f * group + .039f * detail)
                             * (.38f + .62f * fade);
                V p = V.Lerp(a, b, t);

                inner[i] = p - outer * Max(.18f, width) + Y * .004f;
                middle[i] = p - outer * (width * .37f) + Y * height;
                lip[i] = p - outer * .017f + Y * (height * .71f);
                low[i] = p - outer * .011f - Y * (.042f + .035f * H(i, seed + 3));
            }

            for (int i = 0; i < count; i++)
            {
                int k = i + 1;
                Q(Snow, inner[i], inner[k], middle[k], middle[i], Y);
                Q(Snow, middle[i], middle[k], lip[k], lip[i], Y);
                Q(Ice, lip[i], lip[k], low[k], low[i], outer);
            }

            Tri(Snow, inner[0], middle[0], low[0], -along);
            Tri(Snow, middle[0], lip[0], low[0], -along);
            Tri(Snow, inner[count], middle[count], low[count], along);
            Tri(Snow, middle[count], lip[count], low[count], along);

            DockIcicles(a, b, outer, seed);
        }

        // a,b are deck edge endpoints, world m. outer is its outside unit direction.
        // seed selects independent frozen spray groups.
        void DockIcicles(V a, V b, V outer, int seed)
        {
            float length = V.Distance(a, b);
            V along = Unit(b - a, X);
            int groups = Math.Max(1, (int)Floor(length / 1.95f));
            for (int i = 0; i < groups; i++)
            {
                int id = seed * 117 + i;
                float spacing = length / groups;
                float centre = spacing * (i + .5f + .12f * R(id, 911));
                int teeth = 6 + (int)(3 * H(id, 912));
                if (i % 11 == 3) teeth = 3;
                if (i % 11 == 7) teeth = 9;
                float pitch = .105f + .057f * H(id, 913);
                int longest = (int)(teeth * H(id, 914));
                int second = H(id, 915) < .49f ? (longest + teeth / 2) % teeth : -1;
                float span = (teeth - 1) * pitch;
                V root = a + along * centre + outer * .013f - Y * .028f;

                if (H(id, 916) > .32f)
                {
                    V p = root - along * (span * .53f);
                    V q = root + along * (span * .53f);
                    Cylinder(Ice, p, q, .047f, .062f, 5, true);
                }

                for (int j = 0; j < teeth; j++)
                {
                    int key = id * 17 + j;
                    float offset = (j - (teeth - 1) * .5f) * pitch
                                 + .022f * R(key, 917);
                    float h = j == longest || j == second
                            ? .5f + .4f * H(key, 918)
                            : .08f + .32f * H(key, 919);
                    float radius = .029f + .049f * H(key, 920)
                                 + (j == longest ? .017f : 0);
                    dockIce.Add(new IceSite
                    {
                        Point = root + along * offset
                              + outer * (.016f * H(key, 921)),
                        Along = along,
                        Outer = outer,
                        Length = h,
                        Radius = radius,
                        Seed = key,
                        Rank = H(key, 922)
                    });
                }
            }
        }

        // site is an edge attachment with dimensions and a variation index.
        void Icicle(IceSite site)
        {
            const int sides = 4; // Number of facets in a frozen droplet section.
            V p = site.Point;
            float r = site.Radius, h = site.Length;
            V bend = site.Along * (.025f * R(site.Seed, 401))
                   + site.Outer * (.013f + .021f * H(site.Seed, 402));
            V neck = p - Y * (h * .38f) + bend * .63f;
            V tip = p - Y * h + bend;
            float angle = Turn * H(site.Seed, 403);

            for (int i = 0; i < sides; i++)
            {
                float a = angle + Turn * i / sides;
                float b = angle + Turn * ((i + 1) % sides) / sides;
                V l = site.Along * Cos(a) + site.Outer * Sin(a);
                V t = site.Along * Cos(b) + site.Outer * Sin(b);

                V q = p + l * r + Y * .037f;
                V w = p + t * r + Y * .037f;
                V e = neck + t * (r * .53f);
                V z = neck + l * (r * .53f);

                Q(Ice, q, w, e, z, l + t);
                Tri(Ice, z, e, tip, l + t);
                Tri(Ice, p + Y * .037f, q, w, Y);
            }
        }

        // p is a timber pile axis at sea level, m.
        // top is the finished pile elevation, m. radius is the dry radius, m.
        // seed selects the cap variation.
        void TimberPile(V p, float top, float radius, int seed)
        {
            Cylinder(Pile, p + Y * Bed, p + Y * top,
                     radius * 1.08f, radius, 8, false);

            float strap = top - .115f;
            Cylinder(Steel, p + Y * strap, p + Y * (strap + .069f),
                     radius * 1.025f, radius * 1.025f, 8, false, false);

            if (top > Deck + .1f)
                Drum(Snow, p + Y * top, radius * .98f, radius * .77f,
                     .046f + .038f * H(seed, 450), 8);
        }

        // p is a pile centre at sea level, m. outer is its exposed unit direction.
        // radius is timber radius, m. seed selects the tidal crust pattern.
        void SpraySleeve(V p, V outer, float radius, int seed)
        {
            const int sides = 10; // Circumferential facets in the spray crust.
            V along = V.Cross(Y, outer);
            V[] baseRing = new V[sides], middle = new V[sides], top = new V[sides];
            float h = .29f + .18f * H(seed, 950);
            float phase = Turn * H(seed, 951);
            for (int j = 0; j < sides; j++)
            {
                float t = Turn * j / sides;
                V arm = outer * Cos(t) + along * Sin(t);
                float swell = .016f + .025f * Sat(.5f + .5f * Cos(t - .37f))
                            + .009f * H(j, seed + 952);
                float wave = .041f * Sin(3 * t + phase) + .020f * R(j, seed + 953);
                baseRing[j] = p + arm * (radius * 1.05f + swell)
                            - Y * (.043f + .028f * H(j, seed + 954));
                middle[j] = p + arm * (radius * 1.047f + swell * 1.13f)
                          + Y * (.091f + wave * .46f);
                top[j] = p + arm * (radius * 1.04f + .009f + swell * .33f)
                       + Y * Min(.49f, h + wave);
            }
            for (int j = 0; j < sides; j++)
            {
                int k = (j + 1) % sides;
                V f = Flat(baseRing[j] + baseRing[k] - 2 * p);
                Q(Ice, baseRing[j], baseRing[k], middle[k], middle[j], f);
                Q(Ice, middle[j], middle[k], top[k], top[j], f);
                V a = Flat(top[j] - p) * .87f + p + Y * (top[j].Y - .037f);
                V b = Flat(top[k] - p) * .87f + p + Y * (top[k].Y - .037f);
                Q(Ice, top[j], top[k], b, a, Y);
            }

            int count = 3 + (int)(4 * H(seed, 955));
            for (int j = 0; j < count; j++)
            {
                int key = seed * 31 + j;
                float angle = Mix(-1.04f, 1.04f, (j + .5f) / count);
                V f = outer * Cos(angle) + along * Sin(angle);
                Icicle(new IceSite
                {
                    Point = p + f * (radius * 1.04f + .025f) + Y * .086f,
                    Along = V.Cross(Y, f),
                    Outer = f,
                    Length = .065f + .23f * H(key, 956),
                    Radius = .019f + .021f * H(key, 957),
                    Seed = key
                });
            }
        }

        // a,b are waterline endpoints, m. outer is the exposed unit direction.
        // count is pile count. seed selects original pile placement.
        // quay and front select the original pile radii.
        void SprayRow(V a, V b, V outer, int count, int seed, bool quay, bool front)
        {
            for (int i = 0; i < count; i++)
            {
                if ((i + seed) % 4 != 0) continue;
                V p = V.Lerp(a, b, (i + .5f) / count)
                    + outer * (quay ? .045f : .047f);
                float radius = quay ? .245f
                             : (front ? .247f : .214f) + .039f * H(i, seed + 1);
                SpraySleeve(p, outer, radius, seed + i);
            }
        }

        // a,b are drift endpoints at deck level, m. inward is the deckward axis.
        // seed selects the walked and wind-scoured edge variation.
        void WalkedDrift(V a, V b, V inward, int seed)
        {
            const int rows = 4; // Number of transverse drift samples.
            int count = Math.Max(5, (int)Ceiling(V.Distance(a, b) / .53f));
            V[,] points = new V[count + 1, rows];
            for (int i = 0; i <= count; i++)
            {
                float t = (float)i / count;
                float fade = Ease(0, .13f, t) * (1 - Ease(.83f, 1, t));
                float span = (.78f + .19f * Field(t * 6, seed)) * fade;
                float h = (.039f + .012f * Field(t * 14, seed + 1)) * fade;
                V p = V.Lerp(a, b, t);
                for (int j = 0; j < rows; j++)
                {
                    float u = (float)j / (rows - 1);
                    float y = .002f + h * Sin(PI * u)
                            * (.87f + .12f * Noise(t * 29, u * 4, seed + 2));
                    points[i, j] = p + inward * (.67f + span * u) + Y * y;
                }
            }
            for (int i = 0; i < count; i++)
            for (int j = 0; j + 1 < rows; j++)
                Q(Snow, points[i,j], points[i+1,j], points[i+1,j+1], points[i,j+1], Y);
        }

        // Additional weathering on the established pier and quay.
        void WaterfrontIce()
        {
            V[] p = IceStrait.Land[3], q = IceStrait.Land[4];
            SprayRow(p[0],p[1],-Z,19,521,false,false);
            SprayRow(p[3],p[2],Z,19,541,false,false);
            SprayRow(p[1],p[2],X,10,561,false,true);
            SprayRow(q[0],q[1],-Z,14,610,true,false);
            SprayRow(q[1],q[2],X,6,620,true,false);
            SprayRow(q[3],q[2],Z,14,630,true,false);

            WalkedDrift(P(147,283)+Y*Deck,P(168,283)+Y*Deck,Z,971);
            WalkedDrift(P(181,283)+Y*Deck,P(205,283)+Y*Deck,Z,972);
            WalkedDrift(P(151,317)+Y*Deck,P(187,317)+Y*Deck,-Z,973);
            WalkedDrift(P(150,326)+Y*Quay,P(174,326)+Y*Quay,Z,974);
            WalkedDrift(P(187,332)+Y*Quay,P(187,345)+Y*Quay,-X,975);
            foreach (IceSite site in dockIce) Icicle(site);
        }

        // p is a bollard mounting point, world m.
        void Bollard(V p)
        {
            Box(Steel, p + Y * .052f, .67f, .104f, .55f);
            Drum(Rust, p + Y * .10f, .178f, .151f, .39f, 10);
            Drum(Steel, p + Y * .49f, .215f, .236f, .09f, 10);

            for (int i = 0; i < 4; i++)
            {
                float x = (i & 1) == 0 ? -.237f : .237f;
                float z = (i & 2) == 0 ? -.18f : .18f;
                Drum(Rust, p + X * x + Z * z + Y * .098f, .034f, .034f, .039f, 5);
            }
        }

        // p is a lamp post foot, m. arm is an inward horizontal unit direction.
        void YardLight(V p, V arm)
        {
            Drum(Pile, p, .213f, .164f, .43f, 8);
            Drum(Steel, p + Y * .39f, .108f, .071f, 5.03f, 9);
            V o = p + Y * 5.24f + arm * .94f;

            Beam(Steel, p + Y * 5.24f, o, .094f, .094f);
            Beam(Rust, p + Y * 4.65f, o - arm * .16f, .053f, .053f);
            Drum(Steel, o - Y * .21f, .365f, .082f, .21f, 10);
            Drum(Lamp, o - Y * .49f, .178f, .224f, .28f, 10);
            Drum(Steel, o - Y * .535f, .20f, .20f, .046f, 10);

            for (int i = 0; i < 4; i++)
            {
                float t = Turn * i / 4;
                V f = X * Cos(t) + Z * Sin(t);
                Beam(Steel, o + f * .193f - Y * .50f,
                     o + f * .232f - Y * .204f, .019f, .019f);
            }
        }

        // a,b are sea-level endpoints of a pier edge, world m.
        // outward is its horizontal outside direction. count is its pile count.
        // seed selects the edge variation. front selects the east fender line.
        void PierEdge(V a, V b, V outward, int count, int seed, bool front)
        {
            V along = Unit(b - a, X);
            float length = V.Distance(a, b);
            V previous = V.Zero;

            for (int i = 0; i < count; i++)
            {
                float t = (i + .5f) / count;
                V p = V.Lerp(a, b, t) + outward * .047f;
                float radius = (front ? .247f : .214f) + .039f * H(i, seed + 1);
                float top = .52f;
                if (i % 4 == 1)
                    top = .91f + .19f * H(i, seed + 2);

                TimberPile(p, top, radius, seed + i);

                if (i > 0)
                {
                    V low = (i & 1) == 0 ? p : previous;
                    V high = (i & 1) == 0 ? previous : p;
                    Beam(Pile, low - Y * 1.18f - outward * .09f,
                               high + Y * .31f - outward * .09f, .17f, .18f);
                }

                if (front || i % 3 == 1)
                {
                    V fender = p + outward * .251f;
                    Solid(Wood, fender - Y * .22f, along * .165f,
                          Y * .842f, outward * .071f);
                    Solid(Steel, fender + Y * .347f + outward * .072f,
                          along * .136f, Y * .037f, outward * .016f);
                }

                previous = p;
            }

            V centre = (a + b) * .5f - outward * .12f;
            Solid(Pile, centre + Y * .244f, along * (length * .5f),
                  Y * .144f, outward * .133f);
            SnowEdge(a + Y * Deck, b + Y * Deck, outward, seed + 16, false);
        }

        // The walking surface remains flat at 0.65 m with fittings at the margins.
        void Pier()
        {
            V[] outline = IceStrait.Land[3];
            V a = outline[0], b = outline[1], c = outline[2], d = outline[3];
            V centre = (a + c) * .5f;
            float width = V.Distance(a, b), depth = V.Distance(b, c);

            Box(Wood, centre + Y * (Deck - .101f), width, .202f, depth);

            for (int i = 0; i < 5; i++)
            {
                float t = (i + .5f) / 5;
                V p = V.Lerp(a, d, t);
                V q = V.Lerp(b, c, t);
                Beam(Pile, p + Y * .302f, q + Y * .302f, .255f, .266f);
            }

            for (int i = 0; i < 8; i++)
            {
                float east = 145 + (i % 4) * 19.5f;
                float north = 293 + (i / 4) * 14;
                TimberPile(P(east, north), .415f, .235f, 510 + i);
            }

            PierEdge(a, b, -Z, 19, 521, false);
            PierEdge(d, c, Z, 19, 541, false);
            PierEdge(b, c, X, 10, 561, true);

            for (int i = 0; i < 3; i++)
                Bollard(P(212.56f, 287.6f + i * 12.4f) + Y * Deck);

            YardLight(P(211.55f, 284.16f) + Y * Deck, Z);
            YardLight(P(190.3f, 315.84f) + Y * Deck, -Z);
            YardLight(P(158.2f, 284.14f) + Y * Deck, Z);
        }

        // a,b are quay edge endpoints at sea level, m.
        // outward is the horizontal outside unit direction. seed selects local wear.
        void QuayEdge(V a, V b, V outward, int seed)
        {
            V along = Unit(b - a, X);
            float length = V.Distance(a, b);
            int count = Math.Max(2, (int)Ceiling(length / 4.5f));

            V rail = (a + b) * .5f - outward * .116f;
            Solid(Pile, rail + Y * .871f, along * (length * .5f),
                  Y * .154f, outward * .115f);

            for (int i = 0; i < count; i++)
            {
                V p = V.Lerp(a, b, (i + .5f) / count);
                TimberPile(p + outward * .045f, 1.24f, .245f, seed + i);
            }

            SnowEdge(a + Y * Quay, b + Y * Quay, outward, seed, true);
        }

        // o is the centre of the opening, m. u,f are horizontal wall and outward axes.
        // w,h are the clear opening dimensions, m.
        void Window(V o, V u, V f, float w, float h)
        {
            V p = o + f * .047f;
            Solid(Pile, p, u * (w * .5f + .095f), Y * (h * .5f + .095f), f * .048f);
            Solid(Lamp, p + f * .052f, u * (w * .5f), Y * (h * .5f), f * .018f);

            for (int i = 0; i < 2; i++)
            {
                float sign = i == 0 ? -1 : 1;
                Solid(Wood, p + f * .092f + u * (sign * (w * .5f + .032f)),
                      u * .041f, Y * (h * .5f + .085f), f * .043f);
                Solid(Wood, p + f * .092f + Y * (sign * (h * .5f + .032f)),
                      u * (w * .5f + .077f), Y * .041f, f * .043f);
            }

            Solid(Pile, p + f * .092f, u * .022f, Y * (h * .5f), f * .025f);
            Solid(Pile, p + f * .092f, u * (w * .5f), Y * .022f, f * .025f);
            Solid(Steel, p + f * .123f - Y * (h * .5f + .105f),
                  u * (w * .5f + .15f), Y * .036f, f * .125f);
            Solid(Snow, p + f * .158f - Y * (h * .5f + .051f),
                  u * (w * .5f + .11f), Y * .023f, f * .086f);
        }

        // p is a doorway threshold, m. u,f are horizontal wall and outward axes.
        // w,h are door dimensions, m. shed selects the braced net shed door.
        void Door(V p, V u, V f, float w, float h, bool shed)
        {
            V o = p + Y * (h * .5f) + f * .06f;
            Solid(Pile, o, u * (w * .5f), Y * (h * .5f), f * .071f);

            for (int i = 0; i < 2; i++)
            {
                float sign = i == 0 ? -1 : 1;
                Solid(Wood, o + u * (sign * (w * .5f + .068f)) + f * .051f,
                      u * .064f, Y * (h * .5f + .055f), f * .082f);
            }

            Solid(Wood, o + Y * (h * .5f + .078f) + f * .062f,
                  u * (w * .5f + .144f), Y * .072f, f * .096f);

            for (int i = 0; i < 2; i++)
            {
                float y = (i == 0 ? -.33f : .33f) * h;
                Solid(Rust, o - u * (w * .31f) + Y * y + f * .089f,
                      u * (w * .21f), Y * .034f, f * .018f);
            }

            if (shed)
            {
                Solid(Wood, o + f * .095f, u * .046f, Y * (h * .5f), f * .046f);

                for (int i = 0; i < 2; i++)
                {
                    float sign = i == 0 ? -1 : 1;
                    Beam(Wood, o + u * (sign * w * .04f) - Y * (h * .42f) + f * .127f,
                               o + u * (sign * w * .45f) + Y * (h * .42f) + f * .127f,
                               .106f, .065f);
                }
            }

            Solid(Steel, o + u * (w * .32f) - Y * .147f + f * .132f,
                  u * .034f, Y * .117f, f * .04f);
        }

        // p is the wall mounting point, m. f is the outward unit direction.
        void WallLight(V p, V f)
        {
            V o = p + f * .44f;
            Beam(Steel, p + Y * .15f, o + Y * .15f, .052f, .052f);
            Drum(Steel, o, .256f, .071f, .16f, 9);
            Drum(Lamp, o - Y * .22f, .122f, .15f, .22f, 9);
            Drum(Steel, o - Y * .25f, .143f, .143f, .035f, 8);
        }

        // a,b are wall-foot endpoints, world m. f is the outward horizontal unit axis.
        // height is maximum drift height, m. width is maximum spread, m.
        // seed is the snow variation index.
        void WallDrift(V a, V b, V f, float height, float width, int seed)
        {
            float length = V.Distance(a, b);
            int count = Math.Max(3, (int)Ceiling(length / .87f));
            V[] root = new V[count + 1], middle = new V[count + 1];
            V[] edge = new V[count + 1];

            for (int i = 0; i <= count; i++)
            {
                float t = (float)i / count;
                float d = t * length;
                float fade = .25f + .75f * Ease(0, .93f, Min(d, length - d));
                float deposit = .74f + .19f * Field(d / 2.45f, seed)
                              + .07f * Field(d / .92f, seed + 1);
                float h = height * deposit * fade;
                float w = width * (.78f + .20f * Field(d / 1.8f, seed + 2)) * fade;
                V p = V.Lerp(a, b, t);

                root[i] = p - f * .025f + Y * h;
                middle[i] = p + f * (w * .43f) + Y * (h * .68f);
                edge[i] = p + f * w + Y * .006f;
            }

            for (int i = 0; i < count; i++)
            {
                int k = i + 1;
                Q(Snow, root[i], root[k], middle[k], middle[i], Y);
                Q(Snow, middle[i], middle[k], edge[k], edge[i], Y);
            }

            V along = Unit(b - a, X);
            Tri(Snow, root[0], middle[0], edge[0], -along);
            Tri(Snow, root[count], middle[count], edge[count], along);
        }

        // o is the building floor centre, m. length,width are plan dimensions, m.
        // wall is eave height above the floor, m. rise is the gable rise, m.
        // hut selects the occupied yellow building. seed selects roof snow variation.
        void Building(V o, float length, float width, float wall, float rise,
                      bool hut, int seed)
        {
            string siding = hut ? Yellow : Red;
            float halfLength = length * .5f, halfWidth = width * .5f;
            float over = hut ? .34f : .27f;
            float roofLength = halfLength + over, roofWidth = halfWidth + over;
            float pitch = rise / halfWidth;
            float ridge = wall + rise;
            float eave = wall - over * pitch;

            Box(Pile, o + Y * .104f, length + .15f, .208f, width + .15f);

            for (int i = 0; i < 2; i++)
            {
                float sign = i == 0 ? -1 : 1;
                V f = Z * sign;
                V p = o + f * halfWidth;
                float scale = Scale(siding);

                Sheet(siding, p - X * halfLength, p + X * halfLength,
                      p + X * halfLength + Y * wall, p - X * halfLength + Y * wall,
                      f, 0, length / scale, 0, wall / scale);

                Solid(Pile, p + f * .027f + Y * .194f,
                      X * halfLength, Y * .108f, f * .062f);
                Solid(Wood, p + f * .042f + Y * (wall - .104f),
                      X * halfLength, Y * .073f, f * .064f);

                WallDrift(p - X * halfLength, p + X * halfLength,
                          f, i == 0 ? .43f : .50f, i == 0 ? .87f : 1.17f,
                          seed + i * 17);

                if (hut)
                {
                    Window(p - X * 2.07f + Y * 1.72f, X, f, 1.16f, 1.27f);
                    Window(p + X * 1.78f + Y * 1.72f, X, f, 1.13f, 1.27f);
                }

                V low = o + f * roofWidth + Y * eave;
                V high = o + Y * ridge;
                V slope = (high - low) * .5f;
                V normal = Unit(Y + f * pitch, Y);
                V centre = (low + high) * .5f;

                Solid(Roof, centre - normal * .063f,
                      X * roofLength, slope, normal * .068f);

                Beam(Steel, low - X * roofLength, low + X * roofLength, .112f, .13f);

                int strips = hut ? 11 : 9;
                V[] edge = new V[strips + 1], mid = new V[strips + 1];
                V[] top = new V[strips + 1], underside = new V[strips + 1];

                for (int j = 0; j <= strips; j++)
                {
                    float t = (float)j / strips;
                    float x = Mix(-roofLength, roofLength, t);
                    float drift = .137f + .066f * Field(x / 2.24f, seed + i)
                                + .021f * R(seed + i, j + 10);
                    float thickness = .193f + .054f * Field(x / 3.67f, seed + i + 17);
                    underside[j] = low + X * x + normal * .006f;
                    edge[j] = low + X * x + Y * drift + f * .035f;
                    mid[j] = V.Lerp(low, high, .45f) + X * x
                           + Y * (thickness + .042f);
                    top[j] = high + X * x + Y *
                             (.214f + .038f * Field(x / 2.8f, seed + 27));
                }

                for (int j = 0; j < strips; j++)
                {
                    int k = j + 1;
                    Q(Snow, edge[j], edge[k], mid[k], mid[j], normal);
                    Q(Snow, mid[j], mid[k], top[k], top[j], normal);
                    Q(Snow, underside[j], underside[k], edge[k], edge[j], f);
                }

                for (int j = 0; j < 2; j++)
                {
                    int k = j == 0 ? 0 : strips;
                    V endFace = X * (j == 0 ? -1 : 1);
                    V a = high + endFace * roofLength;
                    V b = V.Lerp(underside[k], a, .45f);
                    Q(Snow, underside[k], b, mid[k], edge[k], endFace);
                    Q(Snow, b, a, top[k], mid[k], endFace);
                }

                for (int j = 0; j < strips * 2; j++)
                {
                    int id = seed * 113 + j + i * 50;
                    if (H(id, 62) < .32f) continue;
                    float t = (j + .21f + .57f * H(id, 63)) / (strips * 2);
                    iceSites.Add(new IceSite
                    {
                        Point = low + X * Mix(-roofLength, roofLength, t) + f * .046f,
                        Along = X,
                        Outer = f,
                        Length = .095f + .37f * H(id, 64),
                        Radius = .021f + .032f * H(id, 65),
                        Seed = id,
                        Rank = H(id, 66)
                    });
                }
            }

            for (int i = 0; i < 2; i++)
            {
                float sign = i == 0 ? -1 : 1;
                V f = X * sign;
                V p = o + f * halfLength;
                V a = p - Z * halfWidth + Y * wall;
                V b = p + Z * halfWidth + Y * wall;
                V c = p + Y * ridge;
                float scale = Scale(siding);

                Sheet(siding, p - Z * halfWidth, p + Z * halfWidth, b, a,
                      f, 0, width / scale, 0, wall / scale);
                T(siding, a, b, c, f,
                  new UV(0, wall / scale), new UV(width / scale, wall / scale),
                  new UV(halfWidth / scale, ridge / scale));

                for (int j = 0; j < 2; j++)
                {
                    float side = j == 0 ? -1 : 1;
                    V corner = p + Z * (side * halfWidth);
                    Box(Wood, corner + Y * (wall * .5f), .156f, wall, .156f);

                    Beam(Wood, o + f * roofLength + Z * (side * roofWidth) + Y * eave,
                               o + f * roofLength + Y * ridge, .143f, .159f);
                }

                if (i == 0)
                {
                    WallDrift(p - Z * halfWidth, p + Z * halfWidth,
                              f, .49f, 1.24f, seed + 46);
                }
                else if (hut)
                {
                    Door(p - Z * .61f + Y * .1f, Z, f, 1.13f, 2.22f, false);
                    Window(p + Z * 1.54f + Y * 1.69f, Z, f, .91f, 1.16f);
                    WallLight(p - Z * .61f + Y * 2.78f, f);
                    Box(Wood, p + f * .36f - Z * .61f + Y * .069f,
                        .74f, .138f, 1.63f);
                    WallDrift(p + Z * .45f, p + Z * halfWidth,
                              f, .36f, .72f, seed + 49);
                    WallDrift(p - Z * halfWidth, p - Z * 1.67f,
                              f, .31f, .64f, seed + 50);
                }
                else
                {
                    Door(p + Y * .08f, Z, f, 2.81f, 2.83f, true);
                    Beam(Steel, p - Z * 1.93f + Y * 3.1f + f * .17f,
                               p + Z * 1.93f + Y * 3.1f + f * .17f, .11f, .13f);
                }
            }

            if (hut)
            {
                V pipe = o - X * 1.94f + Z * .89f + Y * (ridge - pitch * .89f - .13f);
                Drum(Rust, pipe, .27f, .19f, .48f, 10);
                Drum(Steel, pipe + Y * .36f, .141f, .141f, 1.73f, 10);
                Drum(Rust, pipe + Y * 2.04f, .18f, .18f, .104f, 10);
                Drum(Steel, pipe + Y * 2.15f, .224f, .102f, .112f, 10);
            }
        }

        // p is the centre of a rivet head, m. f is its outward unit axis.
        void Rivet(V p, V f)
        {
            Cylinder(Steel, p, p + f * .041f, .044f, .033f, 5, false);
        }

        // p is the winch axis projected onto its quay mounting surface, m.
        void Winch(V p)
        {
            V centre = p + Y * 1.96f;

            Box(Pile, p + Y * .125f, 4.17f, .25f, 3.04f);

            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                V foot = p + X * (sign * 1.36f);
                V axle = centre + X * (sign * 1.36f);

                Box(Rust, foot + Y * .315f, .49f, .18f, 2.69f);
                Beam(Rust, foot - Z * .92f + Y * .34f, axle, .224f, .235f);
                Beam(Rust, foot + Z * .92f + Y * .34f, axle, .224f, .235f);
                Box(Steel, axle, .39f, .44f, .55f);
                Cylinder(Rust, axle - X * .27f, axle + X * .27f, .247f, .247f, 12);

                for (int j = 0; j < 3; j++)
                    Rivet(foot + X * (sign * .244f) + Z * ((j - 1) * .81f) + Y * .32f,
                          X * sign);
            }

            Cylinder(Steel, centre - X * 1.81f, centre + X * 1.81f, .147f, .147f, 12);
            Cylinder(Rust, centre - X * .87f, centre + X * .87f, .689f, .689f, 20);

            for (int side = 0; side < 2; side++)
            {
                float sign = side == 0 ? -1 : 1;
                V wheel = centre + X * (.94f * sign);

                Loop(Rust, wheel, Y, Z, 1.119f, 1.119f, .081f, 24, 6);
                Cylinder(Rust, wheel - X * .105f, wheel + X * .105f, .245f, .245f, 12);

                for (int i = 0; i < 10; i++)
                {
                    float t = Turn * i / 10;
                    V f = Y * Cos(t) + Z * Sin(t);
                    V tangent = Y * (-Sin(t)) + Z * Cos(t);
                    Solid(Rust, wheel + f * .675f,
                          X * .054f, f * .452f, tangent * .046f);
                    Rivet(wheel + f * .99f + X * (sign * .055f), X * sign);
                }
            }

            for (int i = 0; i < 8; i++)
            {
                float x = -.765f + i * .2185f;
                Loop(i % 3 == 0 ? Rust : Steel, centre + X * x,
                     Y, Z, .737f, .737f, .049f, 18, 4);
            }

            V baseCentre = p + Z * 2.31f;
            V topCentre = baseCentre + Y * 7.97f;
            V[] lower = new V[4], upper = new V[4];

            for (int i = 0; i < 4; i++)
            {
                float x = (i & 1) == 0 ? -1 : 1;
                float z = (i & 2) == 0 ? -1 : 1;
                lower[i] = baseCentre + X * (x * 1.28f) + Z * (z * .76f);
                upper[i] = topCentre + X * (x * .65f) + Z * (z * .47f);
                Box(Rust, lower[i] + Y * .094f, .54f, .188f, .52f);
                Beam(Rust, lower[i] + Y * .12f, upper[i], .192f, .197f);
            }

            for (int i = 0; i < 4; i++)
            {
                int j = i == 0 ? 1 : i == 1 ? 3 : i == 3 ? 2 : 0;

                for (int k = 0; k < 3; k++)
                {
                    float t0 = k / 3f, t1 = (k + 1) / 3f;
                    V a = V.Lerp(lower[i], upper[i], t0);
                    V b = V.Lerp(lower[j], upper[j], t0);
                    V c = V.Lerp(lower[j], upper[j], t1);
                    V d = V.Lerp(lower[i], upper[i], t1);

                    Beam(Rust, d, c, .142f, .148f);
                    Beam(Rust, a, c, .092f, .105f);
                    if (k != 1 || i == 0 || i == 3)
                        Beam(Rust, b, d, .089f, .101f);

                    V f = Unit(Flat((a + b) * .5f - baseCentre), X);
                    V plate = d + f * .107f;
                    V along = Unit(Flat(c - d), Z);
                    Solid(Rust, plate, along * .169f, Y * .172f, f * .023f);
                    Rivet(plate + f * .024f + Y * .093f, f);
                    Rivet(plate + f * .024f - Y * .093f, f);
                }
            }

            Cylinder(Steel, topCentre - X * .87f, topCentre + X * .87f,
                     .116f, .116f, 10);
            Loop(Rust, topCentre, Y, Z, .31f, .31f, .072f, 12, 5);

            V roller = P(182.2f, 326.36f) + Y * 2.13f;

            for (int i = 0; i < 2; i++)
            {
                float sign = i == 0 ? -1 : 1;
                V support = roller + X * (sign * .42f);
                Box(Rust, support - Y * .385f + Z * .038f, .152f, .81f, .41f);
                Cylinder(Steel, support - X * .10f, support + X * .10f,
                         .121f, .121f, 8);
            }

            Cylinder(Rust, roller - X * .354f, roller + X * .354f, .293f, .293f, 14);
            Cylinder(Steel, roller - X * .53f, roller + X * .53f, .091f, .091f, 10);

            Chain(centre, roller);
        }

        // drum is the winch axis centre, m. roller is the fairlead axis centre, m.
        void Chain(V drum, V roller)
        {
            const float radius = .428f; // Chain centreline radius over the roller, m.
            const float pitch = .173f;  // Approximate link centre spacing, m.
            const float bottom = -1.31f; // Submerged chain end elevation, m.

            V start = drum - Y * .758f;
            V crown = roller + Y * radius;
            V drop = roller - Z * radius;
            float lead = V.Distance(start, crown);
            float bend = PI * .5f * radius;
            float fall = drop.Y - bottom;
            float total = lead + bend + fall;
            int links = (int)Ceiling(total / pitch);

            // d is distance along the chain centreline, m.
            // tangent receives the direction of travel.
            V At(float d, out V tangent)
            {
                if (d <= lead)
                {
                    tangent = Unit(crown - start, -Z);
                    return V.Lerp(start, crown, d / lead);
                }

                if (d <= lead + bend)
                {
                    float t = (d - lead) / radius;
                    tangent = -Y * Sin(t) - Z * Cos(t);
                    return roller + Y * (radius * Cos(t)) - Z * (radius * Sin(t));
                }

                tangent = -Y;
                return drop - Y * (d - lead - bend);
            }

            for (int i = 0; i <= links; i++)
            {
                V p = At(total * i / links, out V tangent);
                V cross = Unit(V.Cross(tangent, X), Z);
                V width = (i & 1) == 0 ? X : cross;
                Loop(i % 5 == 0 ? Rust : Steel, p, tangent, width,
                     .121f, .064f, .022f, 8, 4);
            }
        }

        // p is the windsock mast foot, world m.
        void Windsock(V p)
        {
            const int spans = 9;   // Number of curved fabric intervals.
            const int sides = 10;  // Number of fabric facets around the opening.
            const float height = 12; // Mast height above the quay, m.

            Drum(Steel, p, .142f, .067f, height, 9);
            Drum(Rust, p, .212f, .168f, .51f, 9);

            V wind = Unit(-X * .94f - Z * .342f, -X);
            V side = V.Cross(Y, wind);
            V pivot = p + Y * (height - .29f);
            V start = pivot + wind * .51f;

            Beam(Steel, pivot + Y * .16f, start + Y * .298f, .043f, .043f);
            Beam(Steel, pivot - Y * .16f, start - Y * .298f, .043f, .043f);
            Loop(Steel, start, side, Y, .302f, .302f, .022f, 12, 4);

            V[,] grid = new V[spans + 1, sides];
            V[] centres = new V[spans + 1];

            for (int i = 0; i <= spans; i++)
            {
                float t = (float)i / spans;
                float sag = -.49f * t + .131f * Sin(t * 8.1f);
                float sweep = .18f * Sin(t * 5.7f) + .089f * Sin(t * 12.3f);
                V centre = start + wind * (t * 4.38f) + Y * sag + side * sweep;
                centres[i] = centre;

                float radius = Mix(.302f, .103f, t);

                for (int j = 0; j < sides; j++)
                {
                    float a = Turn * j / sides;
                    float ripple = 1 + .052f * Sin(3 * a + t * 11.2f);
                    grid[i, j] = centre + (side * Cos(a) + Y * Sin(a))
                                         * (radius * ripple);
                }
            }

            for (int i = 0; i < spans; i++)
            for (int j = 0; j < sides; j++)
            {
                int k = (j + 1) % sides;
                V a = grid[i, j], b = grid[i, k];
                V c = grid[i + 1, k], d = grid[i + 1, j];
                V f = a + b + c + d - 2 * (centres[i] + centres[i + 1]);

                float u0 = i * 4.38f / (spans * Scale(Cloth));
                float u1 = (i + 1) * 4.38f / (spans * Scale(Cloth));
                float v0 = (float)j / sides, v1 = (float)(j + 1) / sides;

                Sheet(Cloth, a, d, c, b, f, u0, u1, v0, v1);
                Sheet(Cloth, a, d, c, b, -f, u0, u1, v0, v1);
            }
        }

        // a,b are the endpoints of the bank crest at deck level, world m.
        // f is the outward horizontal unit direction.
        // spread is the horizontal half-width, m. rise is the maximum height, m.
        // seed selects the drift variation.
        void SnowBank(V a, V b, V f, float spread, float rise, int seed)
        {
            float length = V.Distance(a, b);
            int count = Math.Max(5, (int)Ceiling(length / .87f));
            V[,] grid = new V[count + 1, 5];

            for (int i = 0; i <= count; i++)
            {
                float t = (float)i / count;
                float d = length * t;
                float taper = Ease(0, Min(2.6f, length * .28f), Min(d, length - d));
                float h = rise * taper * (.78f + .18f * Field(d / 3.9f, seed)
                                       + .04f * Field(d / 1.1f, seed + 1));
                float w = spread * (.87f + .12f * Field(d / 2.5f, seed + 2));
                V p = V.Lerp(a, b, t);

                grid[i, 0] = p - f * w + Y * .009f;
                grid[i, 1] = p - f * (w * .47f) + Y * (.69f * h + .009f);
                grid[i, 2] = p + Y * (h + .009f);
                grid[i, 3] = p + f * (w * .49f) + Y * (.64f * h + .009f);
                grid[i, 4] = p + f * w + Y * .009f;
            }

            for (int i = 0; i < count; i++)
            for (int j = 0; j < 4; j++)
                Q(Snow, grid[i, j], grid[i + 1, j],
                  grid[i + 1, j + 1], grid[i, j + 1], Y);
        }

        // The rear quay carries the accumulated bank and half-buried backshore stones.
        void QuaySnow()
        {
            SnowBank(P(129.7f, 334.7f) + Y * Quay,
                     P(129.7f, 348.4f) + Y * Quay, X, 1.54f, 1.86f, 810);

            SnowBank(P(132.6f, 347.91f) + Y * Quay,
                     P(151.8f, 347.91f) + Y * Quay, Z, 1.78f, 1.57f, 820);

            SnowBank(P(165.2f, 348.25f) + Y * Quay,
                     P(186.3f, 348.25f) + Y * Quay, Z, 1.51f, 1.29f, 830);

            V[] positions =
            {
                P(131.2f,340.6f), P(131.1f,344.1f), P(133.8f,346.1f),
                P(137.1f,347.2f), P(140.0f,347.9f), P(143.2f,347.3f),
                P(167.3f,348.0f), P(169.4f,347.7f), P(173.3f,348.3f),
                P(175.4f,348.4f), P(182.9f,348.4f), P(185.5f,347.8f)
            };

            for (int i = 0; i < positions.Length; i++)
            {
                float size = i < 6 ? 1.05f + .77f * H(i, 841)
                                   : .69f + .55f * H(i, 842);
                V p = positions[i] + Y * (Quay + .18f + .17f * H(i, 843));
                FallenBlock(p, X, Z, size, 9001 + i, false);
            }
        }

        // Build the snow-edged quay and its working buildings and machinery.
        void HarbourWorks()
        {
            V[] outline = IceStrait.Land[4];
            V a = outline[0], b = outline[1], c = outline[2], d = outline[3];
            V centre = (a + c) * .5f;
            float width = V.Distance(a, b), depth = V.Distance(b, c);

            Box(Wet, centre + Y * ((Bed + .95f) * .5f),
                width - .32f, .95f - Bed, depth - .32f);
            Box(Pile, centre + Y * 1.025f, width, .31f, depth);
            Box(Wood, centre + Y * (Quay - .092f), width, .184f, depth);

            QuayEdge(a, b, -Z, 610);
            QuayEdge(b, c, X, 620);
            QuayEdge(d, c, Z, 630);

            Building(P(179.6f, 343.65f) + Y * Quay,
                     9, 6, 3.43f, 1.69f, true, 701);
            Building(P(157.8f, 337.56f) + Y * Quay,
                     10.6f, 6.67f, 3.46f, 1.41f, false, 731);

            Winch(P(182.2f, 330.43f) + Y * Quay);
            Windsock(P(171.7f, 345.8f) + Y * Quay);
            QuaySnow();
        }

        // p is a horizontal terrain position, m. size is block radius, m.
        // Result is the local uphill gradient in world horizontal coordinates.
        V BlockGradient(V p, float size)
        {
            float d = Max(.27f, size * .72f);
            float east = (index.At(p + X * d) - index.At(p - X * d)) / (2 * d);
            float north = (index.At(p + Z * d) - index.At(p - Z * d)) / (2 * d);
            V gradient = X * east + Z * north;
            float length = gradient.Length();
            if (length > .92f) gradient *= .92f / length;
            return gradient;
        }

        // site is a selected rockfall candidate. p is its terrain contact, world m.
        // gradient is the measured terrain rise per horizontal metre.
        void BuriedBlock(StoneSite site, V p, V gradient)
        {
            const int sides = 7; // Corners of the irregular boulder outline.
            float size = site.Size;
            int seed = site.Seed;
            float angle = Turn * H(seed, 1151);
            V u = site.Tangent * Cos(angle) + site.Inland * Sin(angle);
            V v = site.Inland * Cos(angle) - site.Tangent * Sin(angle);
            float depth = size * (.58f + .34f * H(seed, 1152));
            float height = size * (1.04f + .49f * H(seed, 1153));
            float buried = .45f + .20f * H(seed, 1154);
            float tilt = .69f + .23f * H(seed, 1155);
            float phase = Turn * H(seed, 1156);
            V centre = p + Y * (height * (.5f - buried));
            V bottom = centre - Y * (height * .5f);
            V peak = centre + Y * (height * .5f);
            bool capped = H(seed, 1157) > .39f;
            string stone = p.Y < 2.4f ? Wet : H(seed, 1158) < .72f ? Rock : Shale;

            V[] baseRing = new V[sides];
            V[] waist = new V[sides];
            V[] rim = new V[sides];
            V[] normals = new V[sides];

            for (int i = 0; i < sides; i++)
            {
                float a = phase + Turn * i / sides + .095f * R(seed, 1160 + i);
                float rough = .76f + .23f * H(seed, 1170 + i);
                V arm = (u * (size * Cos(a)) + v * (depth * Sin(a))) * rough;
                float incline = V.Dot(gradient, arm) * tilt;
                float cut = .54f + .18f * H(seed, 1180 + i);
                float shoulder = .265f + .11f * H(seed, 1190 + i);

                baseRing[i] = centre + arm * .62f
                            + Y * (incline * .62f - height * .41f);
                waist[i] = centre + arm
                         + Y * (incline + height * .045f * R(seed, 1200 + i));
                rim[i] = centre + arm * cut
                       + Y * (incline * cut * .67f + height * shoulder);
                normals[i] = Unit(Y - gradient * .51f + arm * (.62f / size), Y);
            }

            for (int i = 0; i < sides; i++)
            {
                int j = (i + 1) % sides;
                V outwards = Flat(waist[i] + waist[j] - 2 * centre);
                Q(stone, baseRing[i], baseRing[j], waist[j], waist[i],
                  outwards, true);
                Q(stone, waist[i], waist[j], rim[j], rim[i],
                  outwards + Y * (.33f * size), true);
                Tri(stone, bottom, baseRing[j], baseRing[i], -Y);

                V normal = Unit(V.Cross(rim[i] - peak, rim[j] - peak), Y);
                bool snow = capped && Abs(normal.Y) >= SnowUp + .001f;
                string material = snow ? Snow : stone;
                V topNormal = Unit(Y - gradient * .43f, Y);
                T(material, peak, rim[i], rim[j], Y,
                  Project(peak, normal, material),
                  Project(rim[i], normal, material),
                  Project(rim[j], normal, material),
                  snow ? topNormal : V.Zero,
                  snow ? normals[i] : V.Zero,
                  snow ? normals[j] : V.Zero, true);
            }
        }

        // Allocate whole rockfall heaps and complete ice solids deterministically.
        void Details()
        {
            const int stoneCost = 48; // Maximum triangles per buried block and tail.
            const int iceCost = 16;   // Maximum triangles per four-sided icicle.
            const int maxIce = 400;   // Optional shore and building icicle count.

            sites.Sort((a, b) =>
            {
                int order = a.Rank.CompareTo(b.Rank);
                return order != 0 ? order : a.Seed.CompareTo(b.Seed);
            });

            iceSites.Sort((a, b) =>
            {
                int order = a.Rank.CompareTo(b.Rank);
                return order != 0 ? order : a.Seed.CompareTo(b.Seed);
            });

            int reserve = Math.Min(iceSites.Count, maxIce) * iceCost;
            int capacity = Math.Min(BlockLimit, Math.Max(0,
                (Limit - triangles - reserve) / stoneCost));

            List<(StoneSite, V, V)> low = new List<(StoneSite, V, V)>();
            List<(StoneSite, V, V)> high = new List<(StoneSite, V, V)>();

            // Sample all contacts before adding any boulders to the height index.
            foreach (StoneSite site in sites)
            {
                V p = Flat(site.Point);
                V chart = p - P(0,0);
                if (chart.X > 125 && chart.X < 217 &&
                    chart.Z > 279 && chart.Z < 354) continue;
                if (!Inside(p, 0, site.Size * 1.08f + .05f)) continue;

                float height = index.At(p);
                if (height < .075f || height > 25) continue;
                V gradient = BlockGradient(p, site.Size);
                float distance = ShoreDistance(p);
                p.Y = height;

                if (distance <= 14)
                    low.Add((site, p, gradient));
                else
                    high.Add((site, p, gradient));
            }

            int lowerCount = Math.Min(low.Count, (int)Ceiling(capacity * .74f));
            int upperCount = Math.Min(high.Count,
                Math.Min(capacity - lowerCount, (int)Floor(lowerCount * .39f)));
            lowerCount = Math.Min(low.Count, capacity - upperCount);

            // item contains a candidate, its measured contact and its terrain gradient.
            void Place((StoneSite, V, V) item)
            {
                StoneSite site = item.Item1;
                V p = item.Item2;
                BuriedBlock(site, p, item.Item3);
            }

            for (int i = 0; i < lowerCount; i++) Place(low[i]);
            for (int i = 0; i < upperCount; i++) Place(high[i]);

            int ice = 0;
            foreach (IceSite site in iceSites)
            {
                if (ice >= maxIce || triangles + iceCost > Limit) break;
                Icicle(site);
                ice++;
            }
        }

        // Generate the harbour, working waterfront and cove head.
        public IceArt() : this(false) { }

        // far selects the remaining coast and secondary northern mountain.
        public IceArt(bool far)
        {
            distant = far;
            if (far)
            {
                Coast(FarLimit);
            }
            else
            {
                Pier();
                HarbourWorks();
                WaterfrontIce();
                Coast(Limit - triangles - 15400);
                Details();
                published = index;
            }

            open.Clear();
            sites.Clear();
            iceSites.Clear();
            dockIce.Clear();
        }

        // Colour contains sRGB albedo. Normal and Mask contain linear channels.
        // All sampled texture fields are periodic and normal differences wrap.
        public sealed class Maps
        {
            public const int Size = 1024; // Texture side length, pixels.

            public readonly byte[] Colour = new byte[Size * Size * 4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal = new byte[Size * Size * 4]; // Tangent normal RGBA, bytes.
            public readonly byte[] Mask = new byte[Size * Size * 4]; // Metallic, AO, detail, smoothness, bytes.

            // x is a normalised channel. Result is an unsigned byte.
            static byte Byte(float x) => (byte)(Sat(x) * 255 + .5f);

            // r,g,b are sRGB channel values on a zero-to-255 scale.
            static V RGB(float r, float g, float b) => new V(r, g, b) / 255;

            // x is a periodic phase in cycles. Result is distance to the nearest cycle.
            static float Seam(float x) => Abs(Frac(x + .5f) - .5f);

            // x is a linear colour channel. Result is its sRGB encoding.
            static float Encode(float x)
            {
                x = Sat(x);
                return x <= .0031308f ? x * 12.92f :
                    1.055f * Pow(x, 1 / 2.4f) - .055f;
            }

            // u,v are texture coordinates in repeats. nx,ny are lattice periods per tile.
            // seed selects the independent periodic field.
            static float Tile(float u, float v, int nx, int ny, int seed)
            {
                float x = Frac(u) * nx, y = Frac(v) * ny;
                int i = (int)x, j = (int)y;
                float a = Frac(x), b = Frac(y);
                i %= nx;
                j %= ny;
                int k = (i + 1) % nx, l = (j + 1) % ny;
                a = a * a * a * (a * (a * 6 - 15) + 10);
                b = b * b * b * (b * (b * 6 - 15) + 10);

                return Mix(Mix(H(i + seed, j + seed * 3), H(k + seed, j + seed * 3), a),
                           Mix(H(i + seed, l + seed * 3), H(k + seed, l + seed * 3), a), b);
            }

            static class Fields
            {
                internal static readonly float[] Broad = new float[Size * Size]; // Large patches, fraction.
                internal static readonly float[] Body = new float[Size * Size]; // Medium mineral patches, fraction.
                internal static readonly float[] Chip = new float[Size * Size]; // Broken flakes, fraction.
                internal static readonly float[] Fine = new float[Size * Size]; // Fine granular relief, fraction.
                internal static readonly float[] Grain = new float[Size * Size]; // Pixel-scale grain, fraction.
                internal static readonly float[] Run = new float[Size * Size]; // Long water streaks, fraction.
                internal static readonly float[] Fibre = new float[Size * Size]; // Narrow vertical fibres, fraction.
                internal static readonly float[] Beds = new float[Size * Size]; // Thin rock laminations, fraction.
                internal static readonly float[] Joint = new float[Size * Size]; // Broken seams, fraction.
                internal static readonly float[] Split = new float[Size * Size]; // Vertical cracks, fraction.
                internal static readonly float[] Drift = new float[Size * Size]; // Wind-packed snow deposits, fraction.
                internal static readonly float[] Warp = new float[Size * Size]; // Independent displacement, fraction.
                internal static readonly float[] Shelf = new float[Size * Size]; // Local snow deposits, fraction.
                internal static readonly float[] Slab = new float[Size * Size]; // Flow composition, fraction.
                internal static readonly float[] Dust = new float[Size * Size]; // Snow speck coverage, fraction.
                internal static readonly float[] Rough = new float[Size * Size]; // Bed friability, fraction.

                // u,v are periodic tile coordinates. grain,chip,fine are mineral fractions.
                // joint,split,shelf,slab,dust,rough receive periodic material fractions.
                static void Basalt(float u, float v, float grain, float chip, float fine,
                                   out float joint, out float split, out float shelf,
                                   out float slab, out float dust, out float rough)
                {
                    const int layers = 25; // Unequal basalt laminations per tile.
                    float w = Tile(u, v, 13, 11, 177);
                    float z = Tile(u, v, 41, 27, 178);
                    float warped = v + .0037f * (w - .5f)
                                     + .0021f * (z - .5f)
                                     + .0016f * (chip - .5f)
                                     + .0009f * (fine - .5f);
                    float yy = Frac(warped) * layers;
                    int row = (int)Floor(yy);
                    float nearest = 10;
                    int layer = 0;
                    int course = 0;
                    float relative = 0;

                    for (int j = row - 1; j <= row + 1; j++)
                    {
                        int id = (j + layers) % layers;
                        float y = j + .286f * R(id, 179);
                        float d = yy - y;
                        if (d >= 0) course = id;
                        if (Abs(d) < nearest)
                        {
                            nearest = Abs(d);
                            layer = id;
                            relative = d;
                        }
                    }

                    float erosion = Tile(u, v, 27, 57, 181);
                    float crumble = .34f * chip + .31f * fine
                                  + .16f * grain + .19f * erosion;
                    float fissure = 1 - Ease(.009f, .049f, nearest);
                    joint = fissure * Ease(.48f, .76f,
                        .46f * erosion + .33f * chip + .21f * fine);

                    float fracture = Tile(u + .0042f * w + .0027f * chip
                                             + .0015f * fine,
                                          v + .004f * erosion, 73, 13, 184);
                    float broken = Tile(u, v, 31, 36, 185);
                    split = (1 - Ease(.003f, .029f, Abs(fracture - .51f)))
                          * Ease(.52f, .76f, broken)
                          * Ease(.27f, .63f, chip);

                    float chemistry = H(course, 186);
                    float grainSize = H(course, 187);
                    float body = Tile(u, warped, 11, 33, 188);
                    rough = Sat(.67f * grainSize + .33f * body);
                    slab = .57f * chemistry + .28f * body
                         + .15f * Tile(u, warped, 35, 71, 189);

                    float cloud = .55f * Tile(u, v, 6, 7, 191)
                                + .28f * Tile(u, v, 13, 19, 192)
                                + .17f * Tile(u, v, 29, 33, 193);
                    float shelter = Ease(.54f, .73f, cloud);

                    int segments = 6 + (int)(7 * H(layer, 194));
                    float shifted = Frac(u + H(layer, 195)) * segments;
                    int dash = (int)Floor(shifted);
                    int idDash = layer * 37 + dash;
                    float centre = .28f + .44f * H(idDash, 196);
                    float length = .015f + .61f * Pow(H(idDash, 197), 1.9f);
                    float dx = Abs(Frac(shifted) - centre);
                    float limit = Min(.24f, length / segments);
                    float half = .5f * limit * segments;
                    float envelope = 1 - Ease(half * .58f, half + .014f, dx);
                    float width = .014f + .102f * Pow(H(idDash, 198), 1.7f);
                    float ledge = Abs(relative - .039f + .069f * (crumble - .5f));
                    float deposit = 1 - Ease(width * .23f, width, ledge);

                    shelf = deposit * envelope * shelter
                          * Ease(.18f, .55f, .48f * crumble
                            + .36f * H(idDash, 199) + .16f * erosion);

                    float fleck = Ease(.685f, .847f,
                        .27f * chip + .26f * fine + .24f * grain + .23f * erosion);

                    dust = fleck * shelter * (1 - Ease(.04f, .25f, nearest));
                }

                static Fields()
                {
                    for (int j = 0; j < Size; j++)
                    for (int i = 0; i < Size; i++)
                    {
                        int q = j * Size + i;
                        float u = (i + .5f) / Size, v = (j + .5f) / Size;
                        float w = Tile(u, v, 7, 9, 11);
                        float z = Tile(u, v, 17, 19, 23);
                        float grain = H(i + 903, j + 173);
                        float a = u + .037f * (w - .5f) + .009f * (z - .5f);
                        float b = v + .029f * (z - .5f) + .013f * (w - .5f);
                        float broad = Tile(a, b, 5, 7, 31);
                        float body = Tile(a, b, 19, 23, 37);
                        float chip = Tile(a, b, 57, 62, 41);
                        float fine = Tile(a, b, 167, 189, 47);
                        float run = .64f * Tile(u + .004f * z, v, 113, 9, 53)
                                  + .36f * Tile(u + .011f * w, v, 43, 5, 59);
                        float fibre = .55f * Tile(u + .002f * w, v, 297, 19, 61)
                                    + .45f * Tile(u + .003f * z, v, 157, 7, 67);

                        float vertical = v + .004f * w + .002f * z
                                           + .0017f * body + .0011f * chip;
                        float bedding = .39f * Tile(u, vertical, 31, 151, 71)
                                      + .61f * Tile(a, b, 84, 106, 72);

                        Basalt(u, v, grain, chip, fine,
                               out float joint, out float split, out float shelf,
                               out float slab, out float dust, out float rough);

                        float wind = Tile(u + .034f * w, v + .051f * z, 9, 31, 79);
                        float ripple = Tile(u + .012f * body, v + .027f * wind, 24, 97, 83);

                        Broad[q] = broad;
                        Body[q] = body;
                        Chip[q] = chip;
                        Fine[q] = fine;
                        Grain[q] = grain;
                        Run[q] = run;
                        Fibre[q] = fibre;
                        Beds[q] = bedding;
                        Joint[q] = joint;
                        Split[q] = split;
                        Drift[q] = .67f * wind + .33f * ripple;
                        Warp[q] = w;
                        Shelf[q] = shelf;
                        Slab[q] = slab;
                        Dust[q] = dust;
                        Rough[q] = rough;
                    }
                }
            }

            // surface is one registered non-emissive material key.
            public Maps(string surface)
            {
                if (Array.IndexOf(Surfaces, surface) < 0)
                    throw new ArgumentException("Unknown Ice Strait material.", nameof(surface));

                const int n = Size; // Texture side length, pixels.
                float[] relief = new float[n * n];
                float scale = Scale(surface);
                V baseColour = RGB(59, 55, 50);
                int kind = 0;

                switch (surface)
                {
                    case Rock:
                        baseColour = RGB(55, 52, 49);
                        break;
                    case Shale:
                        baseColour = RGB(63, 58, 53);
                        break;
                    case Wet:
                        baseColour = RGB(40, 42, 43);
                        kind = 1;
                        break;
                    case Snow:
                        kind = 2;
                        break;
                    case Ice:
                        kind = 3;
                        break;
                    case Wood:
                        baseColour = RGB(122, 105, 83);
                        kind = 4;
                        break;
                    case Pile:
                        baseColour = RGB(65, 53, 43);
                        kind = 4;
                        break;
                    case Yellow:
                        baseColour = RGB(188, 134, 57);
                        kind = 5;
                        break;
                    case Red:
                        baseColour = RGB(145, 55, 40);
                        kind = 5;
                        break;
                    case Steel:
                        baseColour = RGB(65, 70, 72);
                        kind = 6;
                        break;
                    case Rust:
                        baseColour = RGB(93, 65, 48);
                        kind = 6;
                        break;
                    case Roof:
                        kind = 7;
                        break;
                    case Cloth:
                        kind = 8;
                        break;
                }

                for (int j = 0; j < n; j++)
                for (int i = 0; i < n; i++)
                {
                    int q = j * n + i, k = q * 4;
                    float u = (i + .5f) / n, v = (j + .5f) / n;
                    float broad = Fields.Broad[q], body = Fields.Body[q];
                    float chip = Fields.Chip[q], fine = Fields.Fine[q];
                    float grain = Fields.Grain[q], run = Fields.Run[q];
                    float fibre = Fields.Fibre[q], beds = Fields.Beds[q];
                    float joint = Fields.Joint[q], split = Fields.Split[q];
                    float drift = Fields.Drift[q], warp = Fields.Warp[q];
                    float grit = .43f * fine + .36f * grain + .21f * chip;

                    float metal = 0, ao = 1, gloss = .23f;
                    float h = 0;
                    V colour = baseColour;

                    switch (kind)
                    {
                        case 0:
                        {
                            bool shale = surface == Shale;
                            float slab = Fields.Slab[q];
                            float shelf = Fields.Shelf[q];
                            float dust = Fields.Dust[q];
                            float rough = Fields.Rough[q];
                            float fracture = Max(joint, .86f * split);
                            float stain = Ease(.49f, .78f,
                                .39f * run + .27f * body + .21f * broad + .13f * chip);
                            float mineral = Ease(.62f, .85f,
                                .37f * chip + .34f * fine + .29f * beds);
                            float chips = Ease(.24f, .73f,
                                .39f * chip + .32f * fine + .18f * grain + .11f * body);
                            float tone = (shale ? .094f : .081f)
                                       + .098f * (slab - .5f)
                                       + .026f * (broad - .5f)
                                       + .024f * (body - .5f)
                                       + (.015f + .036f * rough) * (chips - .5f)
                                       + .015f * (grain - .5f)
                                       + .018f * (beds - .5f);
                            tone = Max(.014f, Min(.162f, tone));
                            float brown = .58f * stain + .36f * rough
                                        + .21f * Ease(.47f, .79f, slab);
                            float red = tone * (1.035f + .24f * brown);
                            float green = tone * (.975f - .089f * brown);
                            float blue = tone * (.912f - .254f * brown);

                            colour = new V(Encode(red), Encode(green), Encode(blue));
                            colour = V.Lerp(colour, RGB(116, 97, 78), .19f * mineral);
                            colour = V.Lerp(colour, RGB(21, 20, 19), fracture * .76f);

                            float deposit = shale ?
                                Sat(1.09f * shelf + .77f * dust) :
                                Sat(.91f * shelf * Ease(.21f, .62f, body) + .44f * dust);
                            V snow = RGB(211, 218, 223) * (.93f + .07f * fine);
                            colour = V.Lerp(colour, snow, deposit);

                            float erosion = .33f + .94f * rough;
                            h = .042f * (slab - .5f)
                              + erosion * (.033f * (body - .5f)
                              + .041f * (chips - .5f) + .015f * (fine - .5f)
                              + .0046f * (grain - .5f)
                              + (shale ? .027f : .018f) * (beds - .5f))
                              + .009f * (run - .5f) - .032f * joint
                              - .034f * split + .019f * deposit;

                            ao = 1 - .43f * joint - .34f * split
                                   - .13f * rough * (1 - chips);
                            ao = Mix(ao, .97f, deposit);
                            gloss = .12f + .17f * (1 - rough)
                                  + .14f * stain + .061f * run;
                            gloss = Mix(gloss, .21f, deposit);
                            break;
                        }

                        case 1:
                        {
                            float salt = Ease(.54f, .76f,
                                .39f * chip + .32f * fine + .29f * body);
                            float damp = Ease(.19f, .74f, .63f * run + .37f * broad);
                            float crack = Max(joint, split);

                            colour = baseColour * (.73f + .31f * body + .23f * grit
                                                - .27f * crack);
                            colour = V.Lerp(colour, RGB(103, 105, 99), salt * .31f);
                            h = .018f * (chip - .5f) + .012f * (fine - .5f)
                              + .004f * (grain - .5f) - .025f * crack + .008f * salt;
                            ao = .94f - .36f * crack + .04f * chip;
                            gloss = .43f + .34f * damp - .12f * salt;
                            break;
                        }

                        case 2:
                        {
                            float breeze = Tile(u + .011f * body,
                                                v + .043f * warp, 7, 81, 301);
                            float crust = Ease(.49f, .79f,
                                .56f * drift + .24f * body + .20f * fine);
                            float hollow = Ease(.42f, .81f,
                                .48f * broad + .32f * drift + .20f * chip);
                            float crystal = Ease(.73f, .92f,
                                .58f * grain + .42f * fine);
                            float brightness = .697f + .095f * (broad - .5f)
                                             + .059f * (drift - .5f)
                                             + .026f * (breeze - .5f)
                                             + .012f * (grain - .5f)
                                             - .068f * hollow;
                            brightness = Max(.586f, Min(.77f, brightness));

                            colour = new V(
                                Encode(Max(.55f, brightness - .031f - .012f * hollow)),
                                Encode(brightness),
                                Encode(Min(.8f, brightness + .026f + .012f * hollow)));

                            h = .038f * (broad - .5f) + .027f * (drift - .5f)
                              + .009f * (chip - .5f) + .005f * (breeze - .5f)
                              + .0038f * (fine - .5f) + .0011f * (grain - .5f)
                              - .009f * hollow;
                            ao = .963f + .034f * body - .039f * hollow;
                            gloss = .18f + .15f * crust + .07f * crystal;
                            break;
                        }

                        case 3:
                        {
                            float vein = 1 - Ease(.007f, .058f,
                                Seam(17 * u + .42f * body + .19f * chip + .13f * run));
                            float bubble = Ease(.66f, .87f,
                                .43f * fine + .33f * grain + .24f * chip);
                            float milk = Ease(.31f, .77f,
                                .39f * fibre + .31f * run + .3f * broad);

                            colour = V.Lerp(RGB(117, 151, 174), RGB(188, 211, 223), milk);
                            colour = V.Lerp(colour, RGB(214, 226, 232),
                                            .27f * vein + .36f * bubble);
                            h = .0045f * (run - .5f) + .0022f * (fibre - .5f)
                              + .0013f * (fine - .5f) - .0027f * vein;
                            ao = .96f - .09f * vein;
                            gloss = .64f + .19f * milk - .12f * bubble;
                            break;
                        }

                        case 4:
                        case 5:
                        {
                            bool paint = kind == 5;
                            bool treated = surface == Pile;
                            int boards = paint ? 16 : treated ? 7 : 14;
                            float plank = u * boards;
                            int board = (int)Floor(plank);
                            float seam = 1 - Ease(.007f, .044f, Seam(plank));
                            float boardTone = H(board, 911);
                            float grainLine = .5f + .5f * Sin(Turn *
                                (137 * u + .39f * warp + .115f * body + .036f * chip));
                            float check = (1 - Ease(.008f, .046f,
                                Seam(43 * u + .26f * body + .074f * chip)))
                                * Ease(.45f, .77f, run);

                            float dx = Min(Seam(plank - .17f), Seam(plank + .17f));
                            float dy = Seam(3 * v);
                            float nail = 1 - Ease(.00065f, .0038f, dx * dx + dy * dy);
                            float bleach = Ease(.39f, .78f,
                                .43f * run + .31f * fibre + .26f * body);
                            float flake = Ease(.56f, .76f,
                                .34f * chip + .26f * fine + .21f * run
                                + .19f * grain + .12f * seam);

                            float tone = .80f + .18f * boardTone + .115f * fibre
                                       + .082f * grainLine + .057f * grain
                                       - .40f * seam - .21f * check;

                            if (paint)
                            {
                                V faded = surface == Yellow ? RGB(202, 167, 98)
                                                            : RGB(163, 88, 69);
                                V wood = RGB(111, 92, 72) * (.78f + .43f * fibre);
                                colour = V.Lerp(baseColour, faded, .53f * bleach) * tone;
                                colour = V.Lerp(colour, wood, .83f * flake);
                            }
                            else
                            {
                                V faded = treated ? RGB(87, 79, 65) : RGB(161, 149, 129);
                                colour = V.Lerp(baseColour, faded, .71f * bleach) * tone;

                                if (!treated)
                                {
                                    float frost = Ease(.60f, .81f,
                                        .42f * broad + .29f * run + .19f * chip + .1f * fine);
                                    colour = V.Lerp(colour, RGB(194, 198, 194), .31f * frost);
                                }
                            }

                            colour = V.Lerp(colour, RGB(60, 56, 51), nail);
                            h = .0024f * (fibre - .5f) + .0016f * (grainLine - .5f)
                              + .0011f * (grain - .5f) - .007f * seam
                              - .0038f * check + .0015f * nail
                              - (paint ? .0014f * flake : 0);
                            metal = .57f * nail;
                            ao = 1 - .48f * seam - .23f * check;
                            gloss = (treated ? .35f : paint ? .28f : .21f)
                                  + .14f * run - .084f * seam - .051f * flake;
                            break;
                        }

                        case 6:
                        {
                            bool corroded = surface == Rust;
                            float oxidation = .30f * broad + .24f * chip + .20f * run
                                            + .16f * fine + .10f * grain;
                            float rust = Ease(corroded ? .29f : .54f,
                                              corroded ? .61f : .78f, oxidation);
                            float pit = Ease(.57f, .82f,
                                .39f * chip + .34f * fine + .27f * grain);
                            float bare = Ease(.66f, .86f,
                                .49f * fibre + .31f * fine + .20f * grain);

                            V iron = RGB(63, 68, 71) * (.76f + .41f * grit);
                            V oxide = V.Lerp(RGB(76, 47, 34), RGB(148, 79, 43),
                                             .57f * chip + .43f * run);
                            colour = V.Lerp(iron, oxide, rust) * (1 - .21f * pit);
                            colour = V.Lerp(colour, RGB(134, 133, 124), .37f * bare);

                            h = .0017f * (fine - .5f) + .00086f * (grain - .5f)
                              + .0022f * rust - .0031f * pit;
                            metal = Mix(.82f, .045f, rust);
                            metal = Mix(metal, .89f, bare * .56f);
                            ao = 1 - .29f * pit;
                            gloss = .48f + .13f * run - .31f * rust - .12f * pit;
                            break;
                        }

                        case 7:
                        {
                            float wave = .5f + .5f * Cos(Turn * (32 * u));
                            float overlap = 1 - Ease(.007f, .028f, Seam(3 * u));
                            float jointLine = 1 - Ease(.003f, .014f, Seam(2 * v));
                            float dx = Seam(6 * u), dy = Seam(4 * v);
                            float bolt = 1 - Ease(.0004f, .0021f, dx * dx + dy * dy);
                            float rust = Ease(.54f, .76f,
                                .28f * run + .23f * broad + .21f * chip + .15f * fine
                                + .13f * grain + .12f * overlap + .16f * jointLine);

                            V zinc = V.Lerp(RGB(73, 81, 85), RGB(119, 123, 121),
                                            .58f * broad + .42f * run);
                            colour = zinc * (.79f + .17f * wave + .09f * grit
                                          - .14f * jointLine);
                            colour = V.Lerp(colour, RGB(117, 68, 43), rust * .86f);
                            colour = V.Lerp(colour, RGB(62, 65, 64), bolt);

                            h = .017f * wave + .0031f * overlap + .0016f * jointLine
                              + .0025f * bolt + .00081f * grain + .0014f * rust;
                            metal = .64f * (1 - rust);
                            ao = 1 - .13f * overlap - .09f * (1 - wave);
                            gloss = .35f + .12f * wave + .09f * run - .23f * rust;
                            break;
                        }

                        case 8:
                        {
                            float warpThread = .5f + .5f * Cos(Turn * 181 * u);
                            float weftThread = .5f + .5f * Cos(Turn * 157 * v);
                            float stitch = 1 - Ease(.003f, .014f, Seam(4 * u));
                            float fade = .46f * broad + .29f * body + .25f * fine;
                            float weave = .53f * warpThread + .47f * weftThread;

                            colour = V.Lerp(RGB(156, 43, 31), RGB(207, 81, 59), fade);
                            colour *= .91f + .115f * weave + .043f * grain - .09f * stitch;
                            h = .00032f * weave + .00019f * grain + .0007f * stitch;
                            ao = .96f - .075f * stitch;
                            gloss = .15f + .095f * fade;
                            break;
                        }
                    }

                    relief[q] = h;
                    Colour[k] = Byte(colour.X);
                    Colour[k + 1] = Byte(colour.Y);
                    Colour[k + 2] = Byte(colour.Z);
                    Colour[k + 3] = 255;

                    Mask[k] = Byte(metal);
                    Mask[k + 1] = Byte(ao);
                    Mask[k + 2] = 255;
                    Mask[k + 3] = Byte(gloss);
                }

                float separation = 2 * scale / n;

                for (int j = 0; j < n; j++)
                {
                    int up = ((j + 1) % n) * n;
                    int down = ((j + n - 1) % n) * n;

                    for (int i = 0; i < n; i++)
                    {
                        int q = j * n + i, k = q * 4;
                        float dx = relief[j * n + (i + n - 1) % n]
                                 - relief[j * n + (i + 1) % n];
                        float dy = relief[down + i] - relief[up + i];
                        V normal = Unit(new V(dx, dy, separation), Z);

                        Normal[k] = Byte(.5f + .5f * normal.X);
                        Normal[k + 1] = Byte(.5f + .5f * normal.Y);
                        Normal[k + 2] = Byte(.5f + .5f * normal.Z);
                        Normal[k + 3] = 255;
                    }
                }
            }
        }
    }
}
