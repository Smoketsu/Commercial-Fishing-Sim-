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

        // f is a terrain facet. Result is the least upward normal component that still holds snow.
        // Wind-packed snow cones may reach 66 degrees in the tight corners of the coast.
        static float SnowLimit(Facet f) => f.Kind == 3 ? .40f : SnowUp;
        const int Bands = 22;            // Geological intervals above the fans.
        const int FanRows = 12;          // Intervals along a snow fan.
        const int FootRows = 6;          // Intervals across the intertidal foot.
        const int Limit = 200000;        // Maximum harbour triangle count.
        const int FarLimit = 120000;      // Maximum distant coast triangle count.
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
            internal float Lower, Upper; // Permitted elevation interval, m.
            internal float Gully; // Fraction of the drainage floor at this sample.
            internal float Ribbon; // Signed extent of snow along a ledge.
            internal string Joint; // Material of the common edge ending here.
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
            internal bool Full; // Retain every geological contact at this section.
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

        // The measured snow fraction selects the next ledge-width trial.
        // This value is local to one deterministic mesh construction.
        float ledgeClimate;

        // q is shore chainage, m. t is fractional wall elevation.
        // cuts supplies the major valley spacing. far selects wider landforms.
        // nose is the surviving buttress fraction. spur is lesser relief, m.
        // Result is the seaward projection of the rock surface, m.
        static float Promontory(Drain[] cuts, float q, float t, bool far,
                                out float nose, out float spur)
        {
            nose = 0;
            spur = 0;
            float projection = 0;
            int previous = -1;
            t = Sat(t);

            float first = Ease(.18f, .30f, t);
            float second = Ease(.43f, .56f, t);
            float third = Ease(.69f, .82f, t);

            for (int i = 0; i < cuts.Length; i++)
            {
                if (!cuts[i].Deep) continue;
                if (previous >= 0)
                {
                    Drain a = cuts[previous], b = cuts[i];
                    int seed = a.Seed + 4310;
                    float span = b.At - a.At;
                    float centre = a.At + span * (.37f + .26f * H(seed, 1));
                    float exposure = far ? CoastExposure(centre, cuts[0].Seed) : 1;
                    float prominence = far ? .63f + .59f * H(seed, 4750) : 1;

                    float breadth = Min(span * .94f,
                                        40 + 80 * H(seed, 2));
                    float amplitude = far ? 15 + 30 * H(seed, 4)
                                          : 10 + 25 * H(seed, 4);
                    amplitude *= exposure * prominence;

                    float shift0 = (2 + 4 * H(seed, 4751)) *
                                   (H(seed, 4752) < .5f ? -1 : 1);
                    float shift1 = (2 + 4 * H(seed, 4753)) *
                                   (H(seed, 4754) < .5f ? -1 : 1);
                    float shift2 = (2 + 4 * H(seed, 4755)) *
                                   (H(seed, 4756) < .5f ? -1 : 1);

                    centre += first * shift0 + second * shift1 + third * shift2;
                    centre += 3.2f * (t - .4f) * R(seed, 4757);

                    float left = breadth * (.39f + .22f * H(seed, 3));
                    float right = breadth - left;
                    float x = q - centre;
                    int side = x < 0 ? 0 : 13;

                    float scale = 1 + .15f * R(seed, 4760 + side) * first
                                    + .15f * R(seed, 4761 + side) * second
                                    + .15f * R(seed, 4762 + side) * third
                                    - .26f * t;
                    float radius = (x < 0 ? left : right) * Max(.49f, scale);

                    if (Abs(x) < radius + 18)
                    {
                        float u = Abs(x) / Max(1, radius);
                        float brow = .21f + .15f * H(seed, 4763 + side);
                        float shoulder = brow + .26f + .15f * H(seed, 4764 + side);
                        float angle = .022f + .045f * H(seed, 4765 + side);

                        float mass;
                        if (u <= brow)
                            mass = 1 - angle * u / brow;
                        else if (u < shoulder)
                            mass = Mix(1 - angle, .58f,
                                       (u - brow) / (shoulder - brow));
                        else
                            mass = .58f * Sat((1 - u) / (1 - shoulder));

                        float retreat = 1 - .11f * first - .15f * second
                                          - (.12f + .18f * H(seed, 4766)) * third;
                        float fracture = 1 - .36f * third *
                            (1 - Ease(.08f, .39f, Abs(x / Max(1, radius)
                                                  - .42f * R(seed, 4767))));
                        float relief = amplitude * mass * retreat * fracture;

                        projection = Max(projection, relief);
                        nose = Max(nose, mass * exposure * fracture);

                        int ribs = 2 + (int)(3 * H(seed, 9));
                        for (int j = 0; j < ribs; j++)
                        {
                            int key = seed + 71 * (j + 1);
                            float at = centre - left + breadth *
                                ((j + .14f + .72f * H(key, 10)) / ribs);
                            at += first * 3.2f * R(key, 11)
                                + second * 4.1f * R(key, 12);
                            float half = (4 + 8.5f * H(key, 13)) * (1 - .29f * t);
                            float d = Abs(q - at) / Max(1, half);
                            float shape = 1 - Sat((d - .14f) / .86f);
                            float end = .48f + .65f * H(key, 14);
                            float active = 1 - Ease(end - .13f, end, t);
                            float small = (2 + 5 * H(key, 15)) * shape *
                                          active * exposure;
                            spur = Max(spur, small);
                        }
                    }
                }
                previous = i;
            }

            return projection + spur;
        }

        // s is a measured station. t is height fraction within its snow cone.
        // cuts is the drainage network. Result is lateral snow relief, m.
        static float ConeDeposit(Station s, Drain[] cuts, float t)
        {
            float first = 0, second = 0;
            foreach (Drain g in cuts)
            {
                if (g.Start > 0) continue;
                if (!g.Deep && H(g.Seed, 4101) < .36f) continue;
                float spread = 25 + 35 * H(g.Seed, 4100);
                float half = Mix(.50f * spread, .16f * spread, t);
                float axis = g.At + (1 - t) * 4.5f * R(g.Seed, 4320);
                float d = Abs(s.Along - axis);
                if (d >= half) continue;
                float u = d / half;
                float section = (1 - u * u);
                float h = section * section * (g.Deep ? 3.9f : 2.5f);
                h *= .66f + .34f * H(g.Seed, 4321);
                if (h > first)
                {
                    second = first;
                    first = h;
                }
                else second = Max(second, h);
            }
            return (first + .40f * second) * Sin(PI * t);
        }

        // s is a section. cuts is the drainage network.
        // Result is the broad overlapping cone influence at the wall foot.
        static float ConeHead(Station s, Drain[] cuts)
        {
            float strongest = 0, next = 0;
            foreach (Drain g in cuts)
            {
                if (g.Start > 0) continue;
                if (!g.Deep && H(g.Seed, 4101) < .36f) continue;
                float half = 12.5f + 17.5f * H(g.Seed, 4100);
                float u = Abs(s.Along - g.At) / half;
                if (u >= 1.22f) continue;
                float h = (1 - Ease(.04f, 1.22f, u))
                        * (g.Deep ? 1 : .58f + .29f * H(g.Seed, 4322));
                if (h > strongest)
                {
                    next = strongest;
                    strongest = h;
                }
                else next = Max(next, h);
            }
            return Sat(strongest + .26f * next);
        }

        // q is shore chainage, m. k identifies a geological contact.
        // Discontinuous deposition removes weaker ledges over long stretches.
        // The remaining tongues taper in both width and vertical thickness.
        static float LedgeStrength(float q, int k, int region, bool far)
        {
            int seed = region + 463 * k;
            float x = q + .38f * BedOffset(q, k, region);
            float interval = far ? 118 + 72 * H(seed, 4810)
                                 : 59 + 38 * H(seed, 4810);
            float coordinate = x + interval * H(seed, 4811);
            int cell = (int)Floor(coordinate / interval);
            float best = 0;

            for (int i = cell - 1; i <= cell + 1; i++)
            {
                float centre = interval * (i + .5f + .16f * R(i, seed + 4812));
                float length = far ? 57 + 93 * H(i, seed + 4813)
                                   : 23 + 57 * H(i, seed + 4813);
                float half = length * .5f;
                float fade = Min(half * .94f, 6 + 9 * H(i, seed + 4814));
                float d = Abs(coordinate - centre);
                float taper = Sat((half - d) / Max(.1f, fade));
                taper = .64f * taper + .36f * Ease(0, 1, taper);

                float deposit = .56f + 1.17f * H(i, seed + 4815);
                float survivor = MajorTerrace(k) ? 1 :
                    Ease(.12f, .38f, H(i, seed + 4818));
                best = Max(best, taper * deposit * survivor);
            }

            float broad = 1 + .32f * Field(x / (far ? 61 : 24), seed + 4816);
            float small = 1 + .16f * Field(x / (far ? 31 : 10), seed + 4817);

            if (MajorTerrace(k))
                best = Max(best, .98f * TerraceReach(q, k, region));

            return Min(2.06f, best * broad * small);
        }

        // q is shoreline chainage, m. seed identifies the coastal survey.
        // The northern mainland has two dominant promontory groups.
        // The island retains its separate pattern of erosion.
        static float CoastExposure(float q, int seed)
        {
            if (seed == 4103)
            {
                float east = 1 - Ease(43, 137, Abs(q - 347));
                float west = 1 - Ease(56, 158, Abs(q - 1518));
                float secondary = .18f * (1 - Ease(35, 134, Abs(q - 1050)));
                return Sat(.17f + .83f * Max(east, west) + secondary
                         + .055f * Field(q / 132, seed + 4704));
            }

            float x = q + 197 * H(seed, 4700);
            int cell = (int)Floor(x / 526);
            float best = 0;
            for (int i = cell - 1; i <= cell + 1; i++)
            {
                float centre = 526 * (i + .39f + .16f * R(i, seed + 4701));
                float half = 75 + 50 * H(i, seed + 4702);
                float d = Abs(x - centre);
                best = Max(best, 1 - Ease(half, half + 54, d));
            }
            return 1 - .89f * best;
        }

        // s is a coastal section. t is fractional wall elevation.
        // Each selected cape has a short front and unequal planar flanks.
        // The upper front retreats independently of the lower rock.
        static float CornerProjection(Station s, float t)
        {
            if (s.Region != 1301 && s.Region != 7109) return 0;

            float best = 0;
            float lower = Ease(.21f, .33f, t);
            float middle = Ease(.46f, .58f, t);
            float upper = Ease(.70f, .82f, t);

            // c is a chart corner, axis its local shoreline direction.
            // radius and depth are distances, m. seed selects its fractures.
            void Corner(V c, V axis, float radius, float depth, int seed)
            {
                V delta = s.Edge - c;
                float d = delta.Length();
                if (d > radius + 16) return;

                float sign = V.Dot(delta, axis) < 0 ? -1 : 1;
                float x = sign * d;
                float shift = lower * 3.7f * R(seed, 4710)
                            + middle * 4.8f * R(seed, 4711)
                            + upper * 3.1f * R(seed, 4712);
                x -= shift;

                float width = radius * (x < 0 ? .81f : 1.12f);
                width *= 1 - .09f * lower - .13f * middle - .09f * upper;
                float u = Abs(x) / Max(1, width);

                float front = x < 0 ? .18f : .27f;
                float corner = x < 0 ? .49f : .63f;
                float shape = u <= front ? 1 - .055f * u / front
                            : u <= corner ? Mix(.945f, .52f,
                                             (u - front) / (corner - front))
                            : .52f * Sat((1 - u) / (1 - corner));

                float notch = 1 - Ease(.8f, 4.8f,
                    Abs(x - width * (.38f + .085f * middle)));
                float relief = depth * shape *
                    (1 - .11f * lower - .14f * middle - .17f * upper);
                best = Max(best, relief * (1 - .28f * notch));
            }

            if (s.Region == 1301)
            {
                V[] land = IceStrait.Land[0];
                Corner(land[4], Z, 43, 24, 4711);
                Corner(land[16], X, 38, 24, 4714);
                Corner(land[17], Z, 35, 20, 4712);
                Corner(land[18], X, 39, 22, 4713);
            }
            else
            {
                V[] land = IceStrait.Land[2];
                Corner(land[0], Z, 43, 27, 4715);
                Corner(land[1], X, 33, 19, 4716);
                Corner(land[5], Z, 46, 29, 4717);
                Corner(land[6], X, 32, 19, 4718);
            }

            return best;
        }

        // k is the original geological interval index.
        // Result identifies the major supporting terraces at both resolutions.
        static bool MajorTerrace(int k) =>
            k == 4 || k == 10 || k == 14 || k == 18;

        // q is shoreline chainage, m. k is a bed index.
        // Result is the extent of the snow terrace along the rock face.
        static float TerraceReach(float q, int k, int region)
        {
            int seed = region + 491 * k;
            float length = 85 + 69 * H(seed, 4720);
            float x = q + length * H(seed, 4721);
            int cell = (int)Floor(x / length);
            float best = 0;

            for (int j = cell - 1; j <= cell + 1; j++)
            {
                float middle = length * (j + .5f + .11f * R(j, seed + 4722));
                float half = length * (.28f + .23f * H(j, seed + 4723));
                float fade = 10 + 12 * H(j, seed + 4724);
                best = Max(best, 1 - Ease(half - fade, half, Abs(x - middle)));
            }

            return best;
        }

        // s is a measured section. cuts supplies the drainage mouths.
        // t is fractional cone height. Result is snow relief in elevation, m.
        static float TalusRelief(Station s, Drain[] cuts, float t, bool far)
        {
            float q = s.Along;
            float envelope = Ease(.03f, .18f, t) * (1 - Ease(.86f, 1, t));
            float runnel = 0, valley = 0, bank = 0;

            foreach (Drain g in cuts)
            {
                if (g.Start > 0 || Abs(q - g.At) > 40) continue;
                if (!g.Deep && H(g.Seed, 4101) < .36f) continue;

                float axis = g.At + (1 - t) *
                    (3.8f * R(g.Seed, 4730) +
                     1.7f * Field(t * 3, g.Seed + 4731));
                float width = Mix(4.3f, 1.95f, t);
                float d = Abs(q - axis) / width;
                float hollow = 1 - Ease(.04f, 1.31f, d);
                float depth = .50f + .70f * H(g.Seed, 4960);
                if (g.Deep) depth = Max(.86f, depth);

                runnel = Max(runnel, depth * hollow);
                bank = Max(bank, .14f *
                    (1 - Ease(.06f, .77f, Abs(d - 1.32f))));

                float reach = 12.5f + 17.5f * H(g.Seed, 4100);
                float trough = Abs(Abs(q - axis) / reach - .91f);
                valley = Max(valley, .43f *
                    (1 - Ease(.04f, .39f, trough)));
            }

            float deposit = .35f * ConeDeposit(s, cuts, t);
            float detail = (far ? .085f : .15f) * FanRelief(s, t);
            float wind = .18f * Noise(q / 12, t * 3, s.Region + 4732);
            return deposit + envelope * (bank - runnel - valley + detail + wind);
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

        // cuts is the drainage network. q is shore chainage, m.
        // t is fractional height above the cone. k is the bed index.
        // depth is excavation and notch is skyline loss, m.
        // offset,width describe the nearest contributing catchment, m.
        // Result is coverage of the sloping snow floor between the rock banks.
        static float Channel(Drain[] cuts, float q, float t, int k,
                             out float depth, out float notch,
                             out float offset, out float width)
        {
            depth = 0;
            notch = 0;
            offset = 1000;
            width = 32;
            float floor = 0;
            t = Sat(t);

            foreach (Drain g in cuts)
            {
                float raw = q - g.At;
                if (Abs(raw) > 78) continue;
                int seed = g.Seed;
                if (g.Start == 0 && Abs(raw) < Abs(offset))
                {
                    offset = raw;
                    width = 25 + 35 * H(seed, 4100);
                }

                if (!g.Deep && H(seed, 4101) < .36f) continue;
                float alive = g.Start == 0 ? 1
                            : Ease(g.Start - .09f, g.Start + .12f, t);
                alive *= 1 - Ease(g.End - .16f, g.End + .035f, t);
                if (alive <= .001f) continue;

                float bends = 2 + Floor(3 * H(seed, 4102));
                float curve = Field(t * bends + .17f, seed + 4103)
                            - Field(.17f, seed + 4103);
                float axis = g.At + g.Lean * (1.14f * t)
                           + curve * (1.9f + 2.2f * H(seed, 4104));

                float half = Mix(1.9f + .60f * H(seed, 4800),
                                 1.0f + .66f * H(seed, 4801), t);
                float bank = Mix(5.2f + 3.8f * H(seed, 4802),
                                 2.3f + 1.8f * H(seed, 4803), t);
                float full = g.Deep ? 17 + 13 * H(seed, 4107)
                                    : 10 + 10 * H(seed, 4108);

                float d = Abs(q - axis);
                float bed = 1 - Ease(half * .73f, half + .88f, d);
                float shape = 1 - Sat((d - half * .62f) /
                                      Max(.1f, bank - half * .62f));
                shape = .73f * shape + .27f * Ease(0, 1, shape);

                if (g.Deep || H(seed, 4109) > .54f)
                {
                    float fork = .21f + .26f * H(seed, 4110);
                    float u = Ease(fork, 1, t);
                    float direction = H(seed, 4111) < .5f ? -1 : 1;
                    float arm = axis + direction * u * (9 + 13 * H(seed, 4112))
                              + u * 2.1f * Field(t * 4, seed + 4113);
                    float distance = Abs(q - arm);
                    float active = Ease(fork - .04f, fork + .11f, t);
                    float branch = 1 - Ease(.62f * half, half + .66f, distance);
                    float wall = 1 - Sat((distance - .53f * half) /
                                          Max(.1f, bank * .91f - .53f * half));
                    bed = Max(bed, branch * active);
                    shape = Max(shape, wall * active * .88f);
                }

                float strength = g.Deep ? 1 : .70f + .30f * H(seed, 4804);
                floor = Max(floor, bed * alive * strength);
                depth = Max(depth, full * shape * alive);
                if (g.End >= 1)
                    notch = Max(notch, shape * alive *
                        (g.Deep ? 5.6f + 5.7f * H(seed, 4115)
                                : 2.4f + 3.5f * H(seed, 4116)));
            }
            return floor;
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

        // s is a measured section. cuts is the drainage network.
        // fine selects the existing close-range shoreline details.
        // Wall rows are populated together after the whole reach is measured.
        Profile MakeProfile(Station s, Drain[] cuts, bool fine)
        {
            Profile p = new Profile { S = s };
            IceFoot(s, p, fine);

            for (int j = 1; j <= FanRows + 2 * Bands; j++)
                p.Rows.Add(Sample(s.Heel + Y * s.Base, s.Along, 1, true));

            p.Rows.Add(Sample(s.Back + Y * s.Top, s.Along, 2, true));
            return p;
        }

        // a,b,c are ordered terrain samples. stone is the exposed substrate.
        // kind selects the terrain region. layer identifies its geological bed.
        // Common edges receive their material from the canonical section.
        void Face(Node a, Node b, Node c, string stone, int kind, int layer, bool fit)
        {
            V normal = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (normal.LengthSquared() < 1e-13f) return;

            Node u = null, v = null;
            if (a.Joint != null && b.Joint != null)
            {
                u = a;
                v = b;
            }
            else if (b.Joint != null && c.Joint != null)
            {
                u = b;
                v = c;
            }
            else if (c.Joint != null && a.Joint != null)
            {
                u = c;
                v = a;
            }

            if (u != null && kind != 3 && kind < 7)
            {
                string material = u.Id > v.Id ? u.Joint : v.Joint;
                if (material == Snow)
                    layer = -3;
                else
                {
                    layer = -2;
                    stone = material;
                }
            }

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

        // p is a terminal or neighbouring section. weight is its common fraction.
        // cuts is the drainage network of the measured mainland.
        // Both constructors evaluate the same fine geological section with
        // neutral snow supply. The existing foreshore joint is retained.
        void CommonEnd(Profile p, float weight, Drain[] cuts)
        {
            if (weight <= 0) return;

            Station s = p.S;
            bool exact = weight >= .999999f;
            int root = WallToe(p), head = WallHead(p);

            // The northwestern mainland joint belongs to two different surveys.
            // Give it one absolute geological coordinate and drainage network.
            bool northwest = V.DistanceSquared(s.Back, P(0,980)) < .001f;
            Station common = s;
            common.Fixed = true;
            common.Base = 1.82f;
            common.Dock = 0;

            if (northwest)
            {
                common.Region = 1301;
                common.Along = 0;
                common.Run = Max(3, V.Distance(common.Heel, common.Back) * .91f);
                common.Seed = 1301;
                common.Drainage = 0;
                common.Catchment = 34;
                common.Channel = 0;
                common.Incision = 0;
                common.Bowl = 0;
                cuts = Drainages(1, 1301, false);
            }

            Profile model = MakeProfile(common, cuts, false);
            CarveSection(model, cuts, 0, false, 0);
            ShapeRockFront(model, cuts, false);

            // j is a foreshore row. point is its canonical position, world m.
            // mark is its signed snow retention field.
            void Foot(int j, V point, float mark)
            {
                Node n = p.Rows[j];
                SetSample(n, exact ? point : V.Lerp(n.Point, point, weight),
                          exact ? mark : Mix(n.Mark, mark, weight), true);
            }

            Foot(0, s.Edge + Y * Bed, -2);
            Foot(1, s.Edge + Y * .085f, -2);
            Foot(2, V.Lerp(s.Edge, s.Heel, .14f) + Y * .38f, -1);
            Foot(3, V.Lerp(s.Edge, s.Heel, .23f) + Y * .82f, -1);
            Foot(4, V.Lerp(s.Edge, s.Heel, .39f) + Y * 1.13f, 1);
            Foot(5, V.Lerp(s.Edge, s.Heel, .69f) + Y * 1.48f, 1);
            Foot(6, s.Heel + Y * common.Base, 2);

            for (int j = FootRows + 1; j <= head + 1; j++)
            {
                Node n = p.Rows[j], m = model.Rows[j];
                V point = exact ? m.Point : V.Lerp(n.Point, m.Point, weight);
                float mark = exact ? m.Mark : Mix(n.Mark, m.Mark, weight);
                SetSample(n, point, mark, true);
                n.Gully = exact ? m.Gully : Mix(n.Gully, m.Gully, weight);
                n.Ribbon = exact ? m.Ribbon : Mix(n.Ribbon, m.Ribbon, weight);
            }

            for (int k = 0; k < Bands; k++)
            {
                p.Face[k] = exact ? model.Face[k]
                                  : Mix(p.Face[k], model.Face[k], weight);
                p.Cover[k] = exact ? model.Cover[k]
                                   : Mix(p.Cover[k], model.Cover[k], weight);
            }

            p.S.Crest = p.Rows[head].Point.Y;
            p.Full = true;
            if (!exact) return;

            p.S.Base = common.Base;
            p.S.Fixed = true;

            // Record each shared edge independently of its adjoining triangle.
            // The final geometric snow test still applies to both sides.
            for (int j = 0; j <= head + 1; j++)
            {
                Node n = p.Rows[j];
                n.Lower = n.Upper = n.Point.Y;
                if (j <= 3)
                    n.Joint = Wet;
                else if (j <= root || j == head + 1)
                    n.Joint = Snow;
                else
                {
                    int relative = j - root - 1;
                    int k = relative / 2;
                    bool ledge = (relative & 1) != 0;
                    Node previous = p.Rows[j - 1];
                    float horizontal = V.Distance(Flat(n.Point), Flat(previous.Point));
                    float rise = n.Point.Y - previous.Point.Y;
                    bool support = horizontal > .001f && rise <= horizontal * 1.14f;
                    bool snow = support && ((ledge && n.Ribbon > .045f) ||
                                Min(n.Gully, previous.Gully) > .61f);
                    n.Joint = snow ? Snow :
                        k == 4 || k == 13 || Steps[k] >= 3.7f ||
                        H(k, common.Region) < .19f ? Rock : Shale;
                }
            }
        }

        // Both resolutions use the same absolute geological contacts.

        // Crest relief is now part of the carved distance field.

        // Snow eligibility is measured on the finished triangles.

        // The drainage network excavates the individual bed contacts.

        // Independent straight chute profiles have been removed.

        // Branching valleys retain their geological steps.

        // p is a measured coastal section. cuts supplies the drainage network.
        // low is the strength of a promontory descending to the water.
        // All twelve fan intervals reach the actual rock contact.
        // Buried geological contacts share that contact until they emerge.
        void CarveSection(Profile p, Drain[] cuts, float low,
                          bool distant, float ledgeClimate)
        {
            Station s = p.S;
            float q = s.Along;
            float north = s.Edge.Z + 396;
            int region = s.Region;
            int stride = distant ? 2 : 1;
            int count = Bands / stride;
            int root = WallToe(p);
            float run = s.Run;
            bool harbour = HarbourStation(s);
            bool island = region == 7109;
            float saddle = harbour ? PierSaddle(north) : 0;
            float dock = harbour ? Ease(254, 275, north) *
                                   (1 - Ease(360, 385, north)) : 0;
            float climate = ledgeClimate;

            float projection = Promontory(cuts, q, .37f, distant,
                                          out float nose, out float spur);
            float corner = CornerProjection(s, .37f);
            projection = Max(projection, corner);
            nose = Max(nose, Sat(corner / 21));

            float cone = ConeHead(s, cuts);
            float bay = Sat((1 - nose) * (.64f + .36f * cone));

            float summitProjection = Promontory(cuts, q, 1, distant,
                                                 out float summitNose, out _);
            summitProjection = Max(summitProjection, CornerProjection(s, 1));

            float lowerProjection = Max(CornerProjection(s, 0),
                Promontory(cuts, q, 0, distant, out _, out _));

            float flank = Abs(
                Promontory(cuts, q + 2, .45f, distant, out _, out _) -
                Promontory(cuts, q - 2, .45f, distant, out _, out _)) * .25f;
            flank = Ease(.40f, 1.72f, flank);

            Channel(cuts, q, 1, Bands - 1, out _, out float notch, out _, out _);

            float exposure = distant ? CoastExposure(q, cuts[0].Seed) : 1;
            float skyline = s.Top + 1.35f + 4.6f * nose + 3.1f * summitNose
                          + .21f * spur - 2.2f * bay - .78f * notch;
            skyline += 1.62f * Field(q / 71, region + 4501)
                     + .63f * Field(q / (distant ? 29 : 14), region + 4502);

            if (distant)
                skyline += 5.2f * Field(q / 171, region + 4820)
                         + 2.7f * Field(q / 74, region + 4821)
                         - 3.2f * (1 - exposure);

            float broken = Ease(.42f, .86f, nose) *
                           (1 - Ease(.18f, .52f, summitNose));
            skyline -= broken * (3.3f + 3.7f *
                (.5f + .5f * Field(q / 27, region + 4822)));

            if (island)
                skyline = 107.6f + 4.2f * nose + 1.8f * summitNose
                        - 1.9f * bay + 2.6f * Field(q / 145, region + 4503)
                        - .54f * notch - 2.5f * broken;

            if (harbour)
                skyline = Max(Mix(94, 70, saddle),
                          Min(Mix(114.5f, 79.5f, saddle), skyline));
            else
                skyline = Max(26, Min(119, skyline));

            float h = skyline - s.Base;
            float crown = Min(.12f * run, Max(2.8f, run * .047f));
            float room = Max(.5f, run - crown);

            float ratio = Mix(.147f, .456f, bay)
                        + .092f * cone * (1 - .57f * nose)
                        + .018f * Field(q / 36, region + 4504)
                        + .021f * climate;
            ratio = Max(.105f, Min(.565f, ratio));

            float fanH = h * ratio;
            fanH = Mix(fanH, Min(fanH, 19.4f - s.Base), dock);
            fanH = Mix(fanH, Min(fanH, 2.8f + 1.6f * H(region, 4505)), low);
            fanH = Max(.48f, Min(fanH, Min(.57f * h, room * .55f)));

            if (dock > .999f)
                fanH = Max(fanH, 13.2f - s.Base);

            float wallH = h - fanH;
            float floorInfluence = Channel(cuts, q, 0, 0, out _, out _, out _, out _);

            float fanGrade = .846f + .019f * Field(q / 86, region + 4506);
            fanGrade += .060f * floorInfluence;
            float fanRun = fanH / fanGrade;
            float wallMinimum = Min(wallH * .475f, room * .55f);
            fanRun = Min(fanRun, Max(.2f, room - wallMinimum));
            fanRun = Max(.15f, fanRun);

            float nominal = room - Min(4.8f, room * .048f)
                          - Min(room * .33f, summitProjection * .72f);
            float headD = Max(fanRun + .47f * wallH, nominal);
            headD = Min(headD, fanRun + .695f * wallH);
            headD = Min(room, headD);

            float available = Max(.01f, headD - fanRun);
            float dip = BeddingDip(q, region) + .42f * BeddingFault(cuts, q);
            float[] level = new float[count + 1];
            float[] ledge = new float[count];
            float[] apron = new float[count];
            float[] ribbon = new float[count];
            float[] desired = new float[count + 1];
            float[] distance = new float[count + 1];
            float[] minimum = new float[count + 1];
            float[] core = new float[count + 1];
            float[] channelRun = new float[count + 1];

            level[0] = fanH;
            float spacing = 103f / count;
            float spacingMin = Max(.15f, Min(.35f * spacing,
                                      (h - 1) / (count * 1.85f)));

            // Preserve absolute contact elevations across differently buried
            // sections. The top of each major flow has extra vertical room.
            for (int j = 1; j < count; j++)
            {
                int k = (j - 1) * stride;
                float t = (float)j / count;
                float drift = distant
                    ? .63f * Field(q / 71, region + 4510 + k)
                    : .39f * ContactDrift(q, k, region);
                float offset = (distant ? 1.19f : .52f) * R(k, region + 4511);

                if (MajorTerrace(k)) offset += distant ? 1.34f : .91f;
                if (MajorTerrace(k + stride)) offset -= distant ? .76f : .62f;

                float y = 5.4f + j * spacing - s.Base + dip + drift + offset
                        + (h - (108.4f - s.Base)) * Pow(t, 4.7f);
                y = Min(y, h - (count - j) * spacingMin);
                y = Max(fanH, y);

                if (y - level[j - 1] < .29f)
                    y = level[j - 1];

                level[j] = Max(level[j - 1], y);
            }
            level[count] = h;

            // Cone relief is continuous from the bank to the actual fan head.
            // The D coordinates remain regularly spaced along each section.
            for (int j = 1; j <= FanRows; j++)
            {
                float t = (float)j / FanRows;
                float relief = TalusRelief(s, cuts, t, distant);
                float scale = Min(1, fanH / 18);
                float y = s.Base + fanH * t + scale * relief;
                float bound = .31f * fanH / FanRows;
                y = Max(s.Base + fanH * t - bound,
                    Min(s.Base + fanH * t + bound, y));
                if (j == FanRows) y = s.Base + fanH;

                Node n = p.Rows[FootRows + j];
                float mark = 2;
                SetSample(n, s.At(fanRun * t, y), mark, true);
                n.Gully = j == FanRows ? floorInfluence : 0;
            }

            float ledgeTotal = 0, snowRise = 0;
            float terraceTotal = 0, ordinaryTotal = 0;
            core[0] = floorInfluence;
            channelRun[0] = fanRun;

            for (int j = 0; j < count; j++)
            {
                int k = j * stride;
                float rise = level[j + 1] - level[j];
                float t = Sat((level[j + 1] - fanH) / Max(.01f, wallH));
                float bed = Channel(cuts, q, t, k, out float cut,
                                    out _, out _, out _);

                float quiet = distant ? .30f + .70f * exposure : 1;
                core[j + 1] = bed * quiet;

                // A continuous gully floor spends its run first on the lower
                // two thirds. Its head becomes progressively steeper.
                float lower = Min(t, .667f);
                float upper = Max(0, t - .667f);
                float travel = wallH * (1.095f * lower + .32f * upper);
                float bankRun = fanRun + travel;
                float remaining = wallH * (1 - t) * .062f;
                channelRun[j + 1] = Min(room - remaining, bankRun);

                if (rise <= .001f) continue;

                float force = LedgeStrength(q, k, region, distant);
                bool terrace = MajorTerrace(k);
                float reach = terrace ? TerraceReach(q, k, region) : 0;
                float taper = Sat(force / .36f);
                float size = Mix(.94f, 2.31f, bay) + .35f * cone;
                size *= distant ? 1.61f : 1;
                size *= 1 - .24f * flank;
                size *= 1 + .32f * climate;
                size *= force;

                if (terrace)
                {
                    float bold = 3.1f + 4.8f *
                        (.5f + .5f * Field(q / (distant ? 81 : 39),
                                             region + 4830 + k));
                    size = Max(size, bold * reach * (1 + .17f * climate));
                }

                size *= 1 - .36f * core[j + 1];
                if (dock > 0) size *= 1 - .27f * dock;

                float grade = terrace ? .52f + .16f * H(k, region + 4831)
                                      : .70f + .14f * H(k, region + 4832);
                grade *= 1 - .23f * flank;
                grade *= 1 - .12f * nose;

                float rockMin = Min(rise * .52f, distant ? 2.35f : 1.32f);
                float w = Min(terrace ? 8 : 5.3f,
                              Min(size, (rise - rockMin) / Max(.25f, grade)));

                ledge[j] = Max(0, w);
                apron[j] = ledge[j] * grade;
                ribbon[j] = Max(taper, reach);

                float cost = ledge[j] - .105f * apron[j];
                if (terrace) terraceTotal += cost;
                else ordinaryTotal += cost;
            }

            // Reserve the bold terraces before distributing the smaller ledges.
            float capacity = Max(0, available - .105f * wallH);
            float terraceScale = Min(1, capacity * .71f /
                                          Max(.001f, terraceTotal));
            float ordinaryScale = Min(1, Max(0, capacity -
                terraceTotal * terraceScale) / Max(.001f, ordinaryTotal));

            if (ordinaryScale >= .999f)
                terraceScale = Min(1, Max(0, capacity - ordinaryTotal) /
                                          Max(.001f, terraceTotal));

            for (int j = 0; j < count; j++)
            {
                float scale = MajorTerrace(j * stride) ? terraceScale : ordinaryScale;
                ledge[j] *= scale;
                apron[j] *= scale;
                ledgeTotal += ledge[j];
                snowRise += apron[j];
            }

            float rockSlope = Max(.045f, (available - ledgeTotal) /
                                          Max(.01f, wallH - snowRise));
            float walked = fanRun;
            desired[0] = distance[0] = fanRun;

            for (int j = 0; j < count; j++)
            {
                int k = j * stride;
                float rise = level[j + 1] - level[j];
                if (rise <= .001f)
                {
                    desired[j + 1] = desired[j];
                    minimum[j + 1] = minimum[j];
                    continue;
                }

                float t = Sat((level[j + 1] - fanH) / Max(.01f, wallH));
                walked += (rise - apron[j]) * rockSlope + ledge[j];

                float shape = Promontory(cuts, q, t, distant, out _, out _);
                shape = Max(shape, CornerProjection(s, t));
                float reference = Mix(lowerProjection, summitProjection, t);
                float carving = .76f * (reference - shape) * Sin(PI * t);

                float rough = (.17f + .39f * H(k, region + 4550))
                    * Field(q / (distant ? 15 : 3.6f + 2.8f *
                        H(k, region + 4551)), region + 4560 + k);

                Channel(cuts, q, t, k, out float cut, out _, out _, out _);
                float fade = distant ? .22f + .78f * exposure : 1;
                float bankCut = cut * fade * Ease(0, .22f, t);
                float natural = walked + carving + rough * Sin(PI * t)
                              + bankCut * (.67f - .42f * core[j + 1]);
                float floor = channelRun[j + 1];
                float blend = Ease(.13f, .86f, core[j + 1]);

                desired[j + 1] = Mix(natural, floor, blend);

                float support = .049f * rise + .63f * ledge[j];
                float floorSupport = Min(rise * 1.035f,
                    Max(0, channelRun[j + 1] - channelRun[j]));
                float floorWeight = Min(core[j], core[j + 1]);
                support = Max(support, floorSupport *
                              Ease(.58f, .96f, floorWeight));
                minimum[j + 1] = minimum[j] + support;
            }

            // A projected monotone residual retains positive advance after
            // every tier setback, lateral incision and individual ledge.
            float budget = Max(.01f, room - fanRun);
            float baseAdvance = .045f * wallH;
            float excess = Max(.001f, minimum[count] - baseAdvance);
            float squeeze = Min(1, Max(0, budget - baseAdvance) / excess);

            for (int j = 1; j <= count; j++)
            {
                float basePart = .045f * (level[j] - fanH);
                minimum[j] = basePart + (minimum[j] - basePart) * squeeze;
            }

            float endD = Min(room, Max(fanRun + minimum[count],
                                        desired[count]));
            float maximum = Max(0, endD - fanRun - minimum[count]);
            float residual = 0;

            for (int j = 1; j <= count; j++)
            {
                float value = desired[j] - fanRun - minimum[j];
                residual = Max(residual, Min(maximum, value));
                distance[j] = fanRun + minimum[j] + residual;
            }

            float reverse = maximum;
            for (int j = count - 1; j > 0; j--)
            {
                float value = desired[j] - fanRun - minimum[j];
                reverse = Min(reverse, Max(0, value));
                distance[j] = Mix(distance[j], fanRun + minimum[j] + reverse, .50f);
            }
            distance[count] = endD;

            for (int j = 0; j < count; j++)
            {
                int k = j * stride;
                int row = root + 2 * k;
                float y0 = level[j], y2 = level[j + 1];
                float d0 = distance[j], d2 = distance[j + 1];
                float rise = y2 - y0;

                if (rise <= .001f)
                {
                    Node foot = p.Rows[row];
                    for (int m = 1; m <= 2 * stride; m++)
                    {
                        Node n = p.Rows[row + m];
                        SetSample(n, foot.Point, 2, true);
                        n.Gully = foot.Gully;
                        n.Ribbon = 1;
                    }
                    for (int m = 0; m < stride; m++)
                    {
                        p.Face[k + m] = 0;
                        p.Cover[k + m] = 1;
                    }
                    continue;
                }

                float t0 = (y0 - fanH) / Max(.01f, wallH);
                float t2 = (y2 - fanH) / Max(.01f, wallH);
                float centre = Channel(cuts, q, (t0 + t2) * .5f, k,
                                       out _, out _, out _, out _);
                if (distant) centre *= .30f + .70f * exposure;
                float floor = Ease(.19f, .86f, centre);

                float snowH = Max(.018f * rise, Min(.86f * rise, apron[j]));
                float y1 = Mix(y2 - snowH, (y0 + y2) * .5f, floor);
                float width = d2 - d0;
                float ledgeWidth = Max(.012f * width, ledge[j]);
                float d1 = Mix(d2 - ledgeWidth, (d0 + d2) * .5f, floor);

                d1 = Max(d0 + .043f * (y1 - y0),
                     Min(d2 - .043f * (y2 - y1), d1));

                V a = p.Rows[row].Point;
                V b = s.At(d1, s.Base + y1);
                V c = s.At(d2, s.Base + y2);

                float fill = Sat(.44f + .30f * bay + .26f * ribbon[j]
                               - .15f * flank - .12f * nose);
                float mark = Mark(b, q, fill, d2 - d1, region + 97 * k);
                float edge = Mark(c, q, fill + .09f, d2 - d1,
                                  region + 97 * k + 37);

                if (dock > .999f)
                {
                    if (b.Y > 20) mark -= .12f;
                    if (c.Y > 20) edge -= .12f;
                }

                float retained = ribbon[j] * 1.54f - .16f;
                retained += .21f * bay + .075f * climate;
                retained -= .045f * flank;

                // n is a bed sample. point is its carved position, world m.
                // v is its retention field. g is drainage-floor coverage.
                void Put(Node n, V point, float v, float g)
                {
                    SetSample(n, point, v, true);
                    n.Gully = g;
                    n.Ribbon = retained;
                }

                if (stride == 1)
                {
                    Put(p.Rows[row + 1], b, mark, centre);
                    Put(p.Rows[row + 2], c, edge, core[j + 1]);
                }
                else
                {
                    Put(p.Rows[row + 1], V.Lerp(a, b, .5f), mark,
                        Mix(core[j], centre, .5f));
                    Put(p.Rows[row + 2], b, mark, centre);
                    Put(p.Rows[row + 3], V.Lerp(b, c, .5f), edge,
                        Mix(centre, core[j + 1], .5f));
                    Put(p.Rows[row + 4], c, edge, core[j + 1]);
                }

                for (int m = 0; m < stride; m++)
                {
                    p.Cover[k + m] = fill;
                    p.Face[k + m] = (y1 - y0) / stride;
                }
            }

            // Mainland bank elevations remain affine along each original guide.
            // The island shoulder rises towards the continuous snow plateau.
            float backY = island ? 108.6f + 1.15f *
                Field(q / 138, region + 4570) : s.Top;

            SetSample(p.Rows[WallHead(p) + 1], s.Back + Y * backY, 2, true);
            p.S.Crest = skyline;
        }

        // s is a measured northern mainland section.
        // Positive values excavate bays, negative values advance headlands, m.
        static float NorthernCarving(Station s)
        {
            if (s.Region != 4103) return 0;
            float q = s.Along;

            // at is chainage, m. left,right are the unequal half-widths, m.
            float Basin(float at, float left, float right)
            {
                float x = q - at;
                float u = Abs(x) / (x < 0 ? left : right);
                return 1 - Ease(.12f, 1, u);
            }

            float bays = 6 * Basin(706, 144, 113)
                       + 9 * Basin(1853, 152, 129);
            float noses = 27 * Basin(347, 106, 83)
                        + 32 * Basin(1518, 94, 121);
            return bays - noses;
        }

        // p is the originally carved profile. cuts supplies the valley spacing.
        // far selects the bed spacing used to build this particular profile.
        // Redistribute existing horizontal run between rock faces and terraces.
        // Every adjustment remains on the original heel-to-back ray.
        static void ShapeRockFront(Profile p, Drain[] cuts, bool far)
        {
            Station s = p.S;
            int root = WallToe(p), head = WallHead(p);
            int stride = far ? 2 : 1;
            int intervals = (head - root) / stride;
            float q = s.Along;
            V ray = s.Back - s.Heel;
            float length2 = ray.LengthSquared();
            if (length2 < .01f) return;

            // n is an existing shared sample. Result is effective inland run, m.
            float Position(Node n) =>
                V.Dot(n.Point - s.Heel, ray) * s.Run / length2;

            float d0 = Position(p.Rows[root]);
            float oldEnd = Position(p.Rows[head]);
            float height = p.Rows[head].Point.Y - p.Rows[root].Point.Y;
            if (height <= 2 || oldEnd <= d0 + .5f) return;

            float front = Promontory(cuts, q, .37f, far,
                                     out float mass, out float spur);
            float corner = CornerProjection(s, .37f);
            mass = Max(mass, Sat(corner / 22));
            float nose = Ease(.24f, .79f, mass);
            float cornerWeight = Ease(3, 20, corner);
            float north = NorthernCarving(s);

            if (nose < .001f && Abs(north) < .01f &&
                cornerWeight < .001f) return;

            float[] original = new float[intervals + 1];
            float[] advance = new float[intervals + 1];
            float[] reserve = new float[intervals + 1];
            float[] priority = new float[intervals + 1];

            original[0] = d0;
            float mandatory = 0, requested = 0, ordinary = 0;
            float peak = Max(front, corner);

            for (int j = 1; j <= intervals; j++)
            {
                int row = root + j * stride;
                Node a = p.Rows[row - stride], b = p.Rows[row];
                original[j] = Position(b);
                float rise = Max(0, b.Point.Y - a.Point.Y);
                float width = Max(0, original[j] - original[j - 1]);
                if (rise < .0001f && width < .0001f) continue;

                float t = Sat((b.Point.Y - p.Rows[root].Point.Y) / height);
                float floor = Max(a.Gully, b.Gully);
                float protect = Ease(.15f, .70f, floor);
                float minimum = Max(.047f * rise, .0007f);
                minimum = Max(minimum, width * protect);

                int k = ((j - 1) / 2) * stride;
                bool apron = (j & 1) == 0;
                bool main = k == 14 || k == 18;
                float force = 0;

                if (apron && main && rise > .08f)
                {
                    int seed = s.Region + 239 * k;
                    float cut = .5f + .5f * Field(q / 29, seed + 4950);
                    float broken = .46f + .54f *
                        Ease(.13f, .62f, cut);
                    float depth = 4.2f + 3.6f *
                        (.5f + .5f * Field(q / 41, seed + 4951));
                    float physical = depth * s.Run / Sqrt(length2);
                    force = nose * broken * (1 - protect);
                    float target = Max(width, physical);
                    priority[j] = Max(0, Mix(width, target, force) - minimum);
                    requested += priority[j];

                    b.Ribbon = Max(b.Ribbon, force * 1.4f - .08f);
                    a.Ribbon = Max(a.Ribbon, force * 1.4f - .08f);
                }

                reserve[j] = minimum;
                mandatory += minimum;

                float free = Max(0, width - minimum);
                if (priority[j] <= 0)
                {
                    float local = Max(CornerProjection(s, t),
                        Promontory(cuts, q, t, far, out _, out _));
                    float change = (peak - local) * .024f;
                    float factor = 1 + nose * Max(-.33f, Min(.51f, change));
                    advance[j] = free * factor;
                    ordinary += advance[j];
                }
            }

            float retreat = Min(8.5f, .31f * peak) * nose;
            float end = oldEnd - retreat + north;
            float lower = d0 + Max(mandatory, height * .40f);
            float upper = s.Run - Max(1.9f, .031f * s.Run);
            if (upper <= d0 + mandatory + .05f) return;

            end = Max(Min(lower, upper), Min(upper, end));
            float budget = Max(0, end - d0 - mandatory);
            float mainScale = Min(1, budget * .69f / Max(.001f, requested));
            float balance = Max(0, budget - requested * mainScale);

            if (ordinary < .0001f)
            {
                if (requested < .0001f) return;
                mainScale = budget / requested;
                balance = 0;
            }

            float walked = d0;
            for (int j = 1; j <= intervals; j++)
            {
                int row = root + j * stride;
                Node n = p.Rows[row];
                float delta = reserve[j] + priority[j] * mainScale
                            + advance[j] * balance / Max(.0001f, ordinary);
                walked += delta;
                if (j == intervals) walked = end;
                float y = n.Point.Y;
                n.Point = s.At(walked, y);

                if (stride == 2)
                {
                    Node previous = p.Rows[row - 2];
                    Node middle = p.Rows[row - 1];
                    middle.Point = V.Lerp(previous.Point, n.Point, .5f);
                    middle.Home = middle.Point.Y;
                }
            }
        }

        // profiles is a completed reach. count excludes a repeated island end.
        // Lower narrow peaks using an unchanged copy of the original skyline.
        // Wider shoulders and the bottoms of the notches retain their heights.
        static void TrimRockHorns(List<Profile> profiles, int count, bool loop)
        {
            if (count < 3) return;
            float[] crest = new float[count];
            for (int i = 0; i < count; i++)
                crest[i] = profiles[i].Rows[WallHead(profiles[i])].Point.Y;

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                if (p.S.Fixed) continue;

                int l = i, r = i;
                float left = 0, right = 0;

                while (left < 2.15f)
                {
                    int j = l > 0 ? l - 1 : loop ? count - 1 : l;
                    if (j == l || j == i) break;
                    left += V.Distance(profiles[l].S.Edge, profiles[j].S.Edge);
                    l = j;
                }

                while (right < 2.15f)
                {
                    int j = r + 1 < count ? r + 1 : loop ? 0 : r;
                    if (j == r || j == i) break;
                    right += V.Distance(profiles[r].S.Edge, profiles[j].S.Edge);
                    r = j;
                }

                if (l == i || r == i || left > 5 || right > 5) continue;

                float shoulder = Max(crest[l], crest[r]);
                float reduction = Max(0, crest[i] - shoulder - 1.46f);
                if (reduction < .001f) continue;

                int root = WallToe(p), head = WallHead(p);
                float top = crest[i];
                float bottom = p.Rows[root].Point.Y;
                float thickness = Min(19, Max(1, top - bottom));
                reduction = Min(reduction, thickness * .49f);

                for (int j = root + 1; j <= head; j++)
                {
                    Node n = p.Rows[j];
                    float t = Sat((n.Point.Y - (top - thickness)) / thickness);
                    n.Point.Y -= reduction * t;
                    n.Home = n.Point.Y;
                }
                p.S.Crest = p.Rows[head].Point.Y;
            }
        }

        // a,b are neighbouring sections. A buried contact may terminate
        // on one side of a span. Its surviving triangle must face upwards.
        static bool OrderedStrip(Profile a, Profile b)
        {
            int last = WallHead(a) + 1;
            for (int j = FootRows; j < last; j++)
            {
                V p = a.Rows[j].Point, q = b.Rows[j].Point;
                V r = b.Rows[j + 1].Point, s = a.Rows[j + 1].Point;
                bool left = p == s;
                bool right = q == r;
                if (left && right) continue;
                if (left)
                {
                    if (Plan(p, q, r) <= .00000001) return false;
                    continue;
                }
                if (right)
                {
                    if (Plan(p, q, s) <= .00000001) return false;
                    continue;
                }

                double ac = Math.Min(Plan(p, q, r), Plan(p, r, s));
                double bd = Math.Min(Plan(p, q, s), Plan(q, r, s));
                if (Math.Max(ac, bd) <= .00000001) return false;
            }
            return true;
        }

        // profiles is one connected coast. loop selects the closed island.
        // The middle of each ray follows a 42 m moving average of the guides.
        // The heel, actual rear bank and common end remain untouched.
        static void RoundCoast(List<Profile> profiles, bool loop)
        {
            int count = profiles.Count - (loop ? 1 : 0);
            if (count < 3) return;

            int last = WallHead(profiles[0]);
            V[][] original = new V[count][];
            V[] shift = new V[count];
            float[] amount = new float[count];
            float length = profiles[count - 1].S.Along;
            if (loop)
                length += V.Distance(profiles[count - 1].S.Edge,
                                     profiles[0].S.Edge);

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                original[i] = new V[last + 1];
                for (int j = FootRows; j <= last; j++)
                    original[i][j] = p.Rows[j].Point;
                if (p.S.Fixed) continue;

                V centre = V.Lerp(p.S.Heel, p.S.Back, .5f);
                V sum = V.Zero;
                float weight = 0;

                for (int j = 0; j < count; j++)
                {
                    Station s = profiles[j].S;
                    float d = Abs(s.Along - p.S.Along);
                    if (loop) d = Min(d, length - d);
                    if (d >= 43) continue;

                    int before = j > 0 ? j - 1 : loop ? count - 1 : j;
                    int after = j + 1 < count ? j + 1 : loop ? 0 : j;
                    float ds = .5f * (V.Distance(s.Edge, profiles[before].S.Edge)
                                    + V.Distance(s.Edge, profiles[after].S.Edge));
                    float w = (1 - Ease(0, 43, d)) * Max(.01f, ds);
                    sum += V.Lerp(s.Heel, s.Back, .5f) * w;
                    weight += w;
                }

                if (weight <= .001f) continue;
                V offset = sum / weight - centre;
                V axis = Unit(p.S.Back - p.S.Heel, -X);
                offset -= axis * V.Dot(offset, axis);
                float magnitude = offset.Length();
                if (magnitude > 10) offset *= 10 / magnitude;
                shift[i] = offset;
                amount[i] = .91f;
            }

            // i is a profile index. Its transverse correction vanishes at
            // both ends of the ray and preserves its projected distance D.
            void Apply(int i)
            {
                Profile p = profiles[i];
                V ray = p.S.Back - p.S.Heel;
                float denominator = Max(.001f, ray.LengthSquared());
                int land = p.S.Region == 4103 ? 1 : p.S.Region == 7109 ? 2 : 0;
                for (int j = FootRows + 1; j <= last; j++)
                {
                    V point = original[i][j];
                    float t = Sat(V.Dot(point - p.S.Heel, ray) / denominator);
                    float w = 4 * t * (1 - t);
                    V trial = point + shift[i] * (amount[i] * w);
                    if (amount[i] > 0 && !Inside(trial, land, .002f))
                    {
                        amount[i] = 0;
                        for (int k = FootRows + 1; k <= last; k++)
                            p.Rows[k].Point = original[i][k];
                        return;
                    }
                    p.Rows[j].Point = trial;
                }
            }

            for (int i = 0; i < count; i++) Apply(i);

            for (int pass = 0; pass < 12; pass++)
            {
                bool[] reduce = new bool[count];
                bool changed = false;
                int spans = loop ? count : count - 1;
                for (int i = 0; i < spans; i++)
                {
                    int j = (i + 1) % count;
                    if (OrderedStrip(profiles[i], profiles[j])) continue;
                    if (amount[i] > 0) reduce[i] = true;
                    if (amount[j] > 0) reduce[j] = true;
                }
                for (int i = 0; i < count; i++)
                {
                    if (!reduce[i]) continue;
                    amount[i] = pass >= 7 ? 0 : amount[i] * .43f;
                    Apply(i);
                    changed = true;
                }
                if (!changed) break;
            }

            // The original straight guide strips provide the final fallback.
            bool retry;
            do
            {
                retry = false;
                int spans = loop ? count : count - 1;
                for (int i = 0; i < spans; i++)
                {
                    int j = (i + 1) % count;
                    if (OrderedStrip(profiles[i], profiles[j])) continue;
                    if (amount[i] == 0 && amount[j] == 0) continue;
                    amount[i] = amount[j] = 0;
                    Apply(i);
                    Apply(j);
                    retry = true;
                }
            }
            while (retry);
        }

        // p is a completed section. Consolidate wholly buried bed contacts.
        // Each remaining sample has a bounded elevation interval with a strict
        // positive separation from both its uphill and downhill neighbours.
        static void PrepareTalus(Profile p)
        {
            int root = WallToe(p), head = WallHead(p);
            if (p.S.Fixed) return;

            for (int j = root + 1; j <= head; j++)
            {
                Node a = p.Rows[j - 1], b = p.Rows[j];
                if (a.Point == b.Point)
                    p.Rows[j] = a;
            }

            for (int j = FootRows + 1; j < head; j++)
            {
                Node n = p.Rows[j];
                if (ReferenceEquals(n, p.Rows[j - 1])) continue;
                if (j > root && n.Gully < .32f) continue;

                int k = j + 1;
                while (k <= head && ReferenceEquals(n, p.Rows[k])) k++;
                if (k > head) continue;

                Node a = p.Rows[j - 1], b = p.Rows[k];
                float below = Max(0, n.Point.Y - a.Point.Y);
                float above = Max(0, b.Point.Y - n.Point.Y);
                float travel = j <= root ? 1.35f : 1.6f;

                n.Lower = n.Point.Y - Min(travel, .43f * below);
                n.Upper = n.Point.Y + Min(travel, .43f * above);
            }
        }

        // f is a finished fan or drainage-floor triangle.
        // grade is the required maximum rise per horizontal metre.
        // Projection changes elevation only within the precomputed intervals.
        static float SettleTalus(Facet f, float grade)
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
            double slope = Math.Sqrt(gx * gx + gz * gz);
            if (slope <= grade) return 0;

            // n is a sample. d is the derivative of the slope at that sample.
            double Free(Node n, double d)
            {
                if (n.Upper <= n.Lower) return 0;
                if (d > 0 && n.Point.Y <= n.Lower + .00001f) return 0;
                if (d < 0 && n.Point.Y >= n.Upper - .00001f) return 0;
                return d;
            }

            double da = Free(a, (gx * ax + gz * az) / slope);
            double db = Free(b, (gx * bx + gz * bz) / slope);
            double dc = Free(c, (gx * cx + gz * cz) / slope);
            double norm = da * da + db * db + dc * dc;
            if (norm < 1e-14) return 0;

            double move = .81 * (slope - grade) / norm;
            double largest = Math.Max(Math.Abs(da),
                             Math.Max(Math.Abs(db), Math.Abs(dc)));
            move = Math.Min(move, .32 / Math.Max(.000001, largest));

            // n is a fitted sample. d is its gradient coefficient.
            void Move(Node n, double d)
            {
                if (d == 0) return;
                n.Point.Y = Max(n.Lower, Min(n.Upper,
                    n.Point.Y - (float)(move * d)));
            }

            Move(a, da);
            Move(b, db);
            Move(c, dc);
            return (float)(slope - grade);
        }

        // Fit the connected cone surface and the complete drainage floor.
        // The wider support test includes the sides of a bending tributary.
        // Each node remains inside its original ordered elevation interval.
        void FinishTalus()
        {
            List<Facet> fan = new List<Facet>();
            List<Facet> floor = new List<Facet>();

            foreach (Facet f in terrain)
            {
                if (f.Kind == 3)
                    fan.Add(f);
                else if (f.Kind == 4 || f.Kind == 5)
                {
                    float low = Min(f.A.Gully, Min(f.B.Gully, f.C.Gully));
                    float mean = (f.A.Gully + f.B.Gully + f.C.Gully) / 3;
                    if (low > .32f && mean > .49f)
                        floor.Add(f);
                }
            }

            for (int pass = 0; pass < 36; pass++)
            {
                float error = 0;
                for (int j = 0; j < floor.Count; j++)
                {
                    int i = (pass & 1) == 0 ? j : floor.Count - 1 - j;
                    Facet f = floor[i];
                    float mean = (f.A.Gully + f.B.Gully + f.C.Gully) / 3;
                    float grade = Mix(1.17f, .966f, Ease(.49f, .79f, mean));
                    error = Max(error, SettleTalus(f, grade));
                }

                for (int j = 0; j < fan.Count; j++)
                {
                    int i = (pass & 1) == 0 ? j : fan.Count - 1 - j;
                    error = Max(error, SettleTalus(fan[i], 1.148f));
                }
                if (error < .0002f) break;
            }
        }

        // profiles is one continuous reach. cuts supplies its drainage network.
        // The common geological sample uses fine resolution in both constructors.
        // The island has a cyclic outline and needs no artificial end profile.
        void CleanBowls(List<Profile> profiles, Drain[] cuts)
        {
            bool loop = ReferenceEquals(profiles[0], profiles[profiles.Count - 1]);
            int count = profiles.Count - (loop ? 1 : 0);
            float start = profiles[0].S.Along;
            float end = profiles[count - 1].S.Along;
            if (loop)
                end += V.Distance(profiles[count - 1].S.Edge, profiles[0].S.Edge);

            List<float> low = new List<float>();
            if (!distant && HarbourStation(profiles[count / 2].S))
            {
                for (int pick = 0; pick < 3; pick++)
                {
                    float best = -1, at = 0;
                    for (int i = 1; i + 1 < count; i++)
                    {
                        Station s = profiles[i].S;
                        float n = s.Edge.Z + 396;
                        if (n > 249 && n < 395) continue;
                        if (s.Along - start < 36 || end - s.Along < 36) continue;

                        bool clear = true;
                        foreach (float existing in low)
                            if (Abs(s.Along - existing) < 103) clear = false;
                        if (!clear) continue;

                        float front = Promontory(cuts, s.Along, .22f, false,
                                                 out float nose, out float spur);
                        float score = front + 6 * nose + .39f * spur
                                    - 7 * ConeHead(s, cuts);
                        if (score > best)
                        {
                            best = score;
                            at = s.Along;
                        }
                    }
                    if (best > 3) low.Add(at);
                }
            }

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                bool terminal = !loop && (i == 0 || i == count - 1);
                p.S.Fixed = terminal;
                p.Full = !distant;

                float descent = 0;
                foreach (float at in low)
                {
                    float d = Abs(p.S.Along - at);
                    descent = Max(descent, 1 - Ease(3.8f, 17.5f, d));
                }

                CarveSection(p, cuts, descent, distant, ledgeClimate);
                ShapeRockFront(p, cuts, distant);

                if (!loop)
                {
                    float distance = Min(p.S.Along - start, end - p.S.Along);
                    float weight = 1 - Ease(2, 23, distance);
                    if (!terminal) weight = Min(.995f, weight);
                    if (weight > .002f)
                        CommonEnd(p, weight, cuts);
                }

                for (int j = FootRows; j < p.Rows.Count; j++)
                    p.Rows[j].Fixed = true;
            }

            TrimRockHorns(profiles, count, loop);
            RoundCoast(profiles, loop);

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                PrepareTalus(p);

                if (p.S.Region != 7109)
                {
                    V back = p.S.Back;
                    if (Abs(back.X + 225) < .001f) back.X = -225;
                    if (Abs(back.Z + 396) < .001f) back.Z = -396;
                    if (Abs(back.X - 1775) < .001f) back.X = 1775;
                    SetSample(p.Rows[WallHead(p) + 1],
                              back + Y * p.S.Top, 2, true);
                }
            }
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
                        V chart = point - P(0,0);
                        if (chart.X < 190 && chart.Z >= 273 - size &&
                            chart.Z <= 362 + size) continue;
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

        // a,b are neighbouring profiles. region selects their geological province.
        // A change of resolution retains every vertex on the finer profile.
        void WallSpan(Profile a, Profile b, int region)
        {
            int toe = WallToe(a), head = WallHead(a);

            // j is the first row. step is the number of row intervals.
            // left,right select the extra edge vertices at a resolution change.
            void Strip(int j, int step, string stone, int kind, int bed,
                       bool left, bool right)
            {
                Node p = a.Rows[j], q = b.Rows[j];
                Node r = b.Rows[j + step], s = a.Rows[j + step];

                if (p.Point == s.Point && q.Point == r.Point) return;

                if (left && right)
                {
                    for (int m = j; m < j + step; m++)
                        CellFaces(a.Rows[m], b.Rows[m], b.Rows[m + 1],
                                  a.Rows[m + 1], stone, kind, bed, true);
                    return;
                }

                if (left)
                {
                    int middle = j + step / 2;
                    for (int m = j; m < middle; m++)
                        Face(a.Rows[m], q, a.Rows[m + 1], stone, kind, bed, false);
                    Face(a.Rows[middle], q, r, stone, kind, bed, false);
                    for (int m = middle; m < j + step; m++)
                        Face(a.Rows[m], r, a.Rows[m + 1], stone, kind, bed, false);
                    return;
                }

                if (right)
                {
                    int middle = j + step / 2;
                    for (int m = j; m < middle; m++)
                        Face(p, b.Rows[m], b.Rows[m + 1], stone, kind, bed, false);
                    Face(p, b.Rows[middle], s, stone, kind, bed, false);
                    for (int m = middle; m < j + step; m++)
                        Face(s, b.Rows[m], b.Rows[m + 1], stone, kind, bed, false);
                    return;
                }

                if (p.Point == s.Point)
                {
                    Face(p, q, r, stone, kind, bed, false);
                    return;
                }
                if (q.Point == r.Point)
                {
                    Face(p, q, s, stone, kind, bed, false);
                    return;
                }

                if (step > 1)
                {
                    double ac = Math.Min(Plan(p.Point, q.Point, r.Point),
                                         Plan(p.Point, r.Point, s.Point));
                    double bd = Math.Min(Plan(p.Point, q.Point, s.Point),
                                         Plan(q.Point, r.Point, s.Point));
                    if (Math.Max(ac, bd) <= .00000001)
                    {
                        for (int m = j; m < j + step; m++)
                            CellFaces(a.Rows[m], b.Rows[m], b.Rows[m + 1],
                                      a.Rows[m + 1], stone, kind, bed, true);
                        return;
                    }
                }

                CellFaces(p, q, r, s, stone, kind, bed, true);
            }

            int fanStep = distant ? 3 : 1;
            for (int j = FootRows; j < toe; j += fanStep)
                Strip(j, fanStep, Shale, 3, -1,
                      fanStep > 1 && a.S.Fixed, fanStep > 1 && b.S.Fixed);

            int stride = a.Full && b.Full ? 1 : 2;

            for (int j = toe; j < head; j += stride)
            {
                int relative = j - toe;
                int bed = (relative / (2 * stride)) * stride;
                bool step = (relative / stride & 1) == 0;
                bool buried = a.Face[bed] == 0 && b.Face[bed] == 0;
                int kind = buried ? 3 : step ? 4 : 5;
                string rock = bed == 4 || bed == 13 ||
                              (stride == 2 && bed == 12) ||
                              Steps[bed] >= 3.7f || H(bed, region) < .19f
                            ? Rock : Shale;

                Strip(j, stride, rock, kind, bed,
                      stride > 1 && a.Full, stride > 1 && b.Full);
            }

            CellFaces(a.Rows[head], b.Rows[head],
                      b.Rows[head + 1], a.Rows[head + 1],
                      Rock, 6, -1, true);
        }

        // cuts is the geological drainage network. q is shore chainage, m.
        // Result is the preferred horizontal sampling interval on the far coast.
        static float FarSpacing(Drain[] cuts, float q)
        {
            float a = Promontory(cuts, q - 5, .57f, true, out _, out _);
            float b = Promontory(cuts, q, .57f, true, out _, out _);
            float c = Promontory(cuts, q + 5, .57f, true, out _, out _);
            float bend = Max(Abs(a - 2 * b + c) * .26f,
                             Abs(c - a) * .105f);
            float channel = Channel(cuts, q, .47f, 0, out float cut,
                                    out _, out _, out _);

            float focus = Max(Sat(bend), Max(channel, Sat(cut / 7)));
            foreach (Drain g in cuts)
            {
                if (!g.Deep) continue;
                focus = Max(focus, 1 - Ease(5, 18, Abs(q - g.At)));
            }
            return Mix(7.6f, 4.15f, focus);
        }

        // line is a polyline of coastal guides. region is its geological seed.
        // closed selects a cyclic coast. density controls horizontal resolution.
        // rear receives the exact shared shoulder vertices of each guide segment.
        void Cliffs(Guide[] line, int region, bool closed, float density,
                    List<Node>[] rear)
        {
            Measure(line, closed);
            Drain[] cuts = Drainages(line[line.Length - 1].Along, region, region != 1301);
            List<Profile> reach = new List<Profile>();
            Profile firstIsland = null;
            Profile previous = null;

            // p is a section shared by the two adjoining terrain spans.
            void Add(Profile p)
            {
                reach.Add(p);
                previous = p;
            }

            // Complete the distance field before selecting terrain materials.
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
                float step = a.Tag == 2 ? 1.85f
                           : n >= 245 && n <= 570 ? 1.10f : 1.83f;

                List<float> fractions = new List<float>();

                if (!distant)
                {
                    int count = Math.Max(1, (int)Ceiling(length / (step * density)));
                    for (int j = 1; j <= count; j++)
                        fractions.Add((float)j / count);
                }
                else
                {
                    float walked = 0;
                    while (walked < length)
                    {
                        float spacing = FarSpacing(cuts, a.Along + walked) * density;
                        float next = walked + spacing;
                        if (length - next < .54f * spacing) next = length;
                        fractions.Add(next >= length ? 1 : next / length);
                        walked = next;
                    }
                    if (fractions.Count == 0) fractions.Add(1);
                }

                List<Node> bank = rear[i] = new List<Node>();
                if (previous == null)
                {
                    Station start = Describe(a, b, 0, region, cuts, true);
                    Profile p = MakeProfile(start, cuts, !distant);
                    Add(p);
                    if (closed && i == 0) firstIsland = p;
                }
                bank.Add(previous.Rows[previous.Rows.Count - 1]);

                for (int j = 0; j < fractions.Count; j++)
                {
                    float t = fractions[j];
                    bool end = j + 1 == fractions.Count;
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

        // Elevations and minimum horizontal advances are fixed during carving.

        // The carved mesh requires no post-construction vertex displacement.

        // Snow is classified on the finished geometric slope.

        // Fan elevations are integrated into the ordered geological profile.

        // The connected talus and crown use the same geometric snow test.

        // f is a terrain facet. Result is the outward unit face normal.
        static V Geometric(Facet f) =>
            Unit(V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point), Y);

        // f is a terrain facet. Result selects a predominantly exposed rock face.
        static bool Exposed(Facet f)
        {
            if (f.Kind != 4 && f.Kind != 5) return false;
            if (f.Buried) return false;
            if (f.Normal.Y < SnowLimit(f)) return true;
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
            if (normal.Y < SnowLimit(f)) snow = false;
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

        // Measure edge-connected components on the actual clipped surface.
        // Independent wall snow below 12 square metres survives only where
        // its horizontal length exceeds six times its vertical extent.
        // Gully snow must connect downhill to a cone or a continuous snow bed.
        void CleanIslands()
        {
            ClipTerrain();
            int count = terrain.Count;
            int[] parent = new int[count];
            float[] area = new float[count];
            float[] lowY = new float[count], highY = new float[count];
            float[] lowU = new float[count], highU = new float[count];
            V[] low = new V[count], high = new V[count];
            bool[] boundary = new bool[count];
            bool[] eligible = new bool[count];
            bool[] joint = new bool[count];
            bool[] wall = new bool[count];
            float[] channelArea = new float[count];
            Dictionary<(int, int), int> edges =
                new Dictionary<(int, int), int>();

            // i is a triangle index. Result is its component root.
            int Root(int i)
            {
                while (parent[i] != i)
                {
                    parent[i] = parent[parent[i]];
                    i = parent[i];
                }
                return i;
            }

            // a,b are node serial numbers. i is the incident triangle.
            void Join(int a, int b, int i)
            {
                var key = a < b ? (a, b) : (b, a);
                if (!edges.TryGetValue(key, out int j))
                {
                    edges.Add(key, i);
                    return;
                }

                if (terrain[i].Buried != terrain[j].Buried) return;
                int u = Root(i), v = Root(j);
                if (u != v) parent[u] = v;
            }

            // r is the component root. n is one of its clipped vertices.
            void Include(int r, Node n)
            {
                lowY[r] = Min(lowY[r], n.Point.Y);
                highY[r] = Max(highY[r], n.Point.Y);
                lowU[r] = Min(lowU[r], n.U);
                highU[r] = Max(highU[r], n.U);
                low[r] = V.Min(low[r], n.Point);
                high[r] = V.Max(high[r], n.Point);
            }

            for (int pass = 0; pass < 3; pass++)
            {
                edges.Clear();
                Array.Clear(area, 0, count);
                Array.Clear(boundary, 0, count);
                Array.Clear(joint, 0, count);
                Array.Clear(wall, 0, count);
                Array.Clear(channelArea, 0, count);

                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    parent[i] = i;
                    eligible[i] = true;
                    lowY[i] = lowU[i] = float.MaxValue;
                    highY[i] = highU[i] = float.MinValue;
                    low[i] = new V(float.MaxValue);
                    high[i] = new V(float.MinValue);
                    if (f.Kind < 3) continue;

                    if (f.Normal.Y < SnowLimit(f) + .0001f) f.Buried = false;

                    Join(f.A.Id, f.B.Id, i);
                    Join(f.B.Id, f.C.Id, i);
                    Join(f.C.Id, f.A.Id, i);
                }

                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    if (f.Kind < 3) continue;
                    int r = Root(i);
                    area[r] += f.Area;

                    Include(r, f.A);
                    Include(r, f.B);
                    Include(r, f.C);

                    if (f.Kind == 3 || f.Kind == 6 ||
                        (f.Kind == 7 && (f.A.Fixed || f.B.Fixed || f.C.Fixed)))
                        boundary[r] = true;

                    if (f.Kind == 4 || f.Kind == 5) wall[r] = true;
                    if (f.Layer == -2 || f.Layer == -3) joint[r] = true;

                    float g = (f.A.Gully + f.B.Gully + f.C.Gully) / 3;
                    if (g > .34f && (f.Kind == 4 || f.Kind == 5))
                        channelArea[r] += f.Area;

                    if (f.Normal.Y < SnowLimit(f) + .0001f ||
                        f.A.Mark <= -2.5f || f.B.Mark <= -2.5f ||
                        f.C.Mark <= -2.5f)
                        eligible[r] = false;
                }

                bool changed = false;

                for (int i = 0; i < count; i++)
                {
                    Facet f = terrain[i];
                    if (f.Kind < 3) continue;
                    int r = Root(i);
                    if (joint[r]) continue;

                    float vertical = highY[r] - lowY[r];
                    V extent = Flat(high[r] - low[r]);
                    float horizontal = Min(highU[r] - lowU[r], extent.Length());
                    bool ribbon = horizontal > 6 * Max(.035f, vertical);
                    float threshold = wall[r] ? 12 : 6;
                    bool detached = !boundary[r] && channelArea[r] > .62f * area[r];

                    if (f.Buried && !boundary[r] &&
                        ((area[r] < threshold && !ribbon) ||
                         (detached && !ribbon)))
                    {
                        f.Buried = false;
                        changed = true;
                    }
                    else if (pass == 0 && !f.Buried && eligible[r] &&
                             area[r] < 25 && channelArea[r] < .20f * area[r])
                    {
                        f.Buried = true;
                        changed = true;
                    }
                }

                if (!changed) break;
            }
        }

        // f is a finished terrain face. n is a shared corner.
        // Tributaries use a continuous lateral field across geological contacts.
        // Actual face inclination remains authoritative.
        static float Retention(Facet f, Node n)
        {
            if (f.Kind < 2 || f.Layer == -2) return -2;
            if (f.Normal.Y < SnowLimit(f) + .0005f) return -2;
            if (f.Layer == -3) return 2;
            if (f.Kind == 2 || f.Kind == 7) return n.Mark;
            if (f.Kind == 6) return 2;
            if (f.Kind == 3) return n.Mark;

            float support = Ease(SnowUp, .86f, f.Normal.Y);
            float influence = Max(f.A.Gully, Max(f.B.Gully, f.C.Gully));
            float drainage = (n.Gully - .395f) * 3.7f;
            float ordinary;

            if (f.Kind == 5)
                ordinary = n.Ribbon + .075f * n.Mark + .12f * support - .10f;
            else
            {
                float marker = f.Layer == 4 || f.Layer == 13 ? -.35f : -.17f;
                ordinary = .61f * n.Mark + marker + .20f * support;
            }

            if (influence <= .12f) return ordinary;

            float floor = Ease(.12f, .59f, influence);
            float combined = f.Kind == 5
                ? Max(drainage, ordinary - .38f * floor)
                : drainage;
            return Mix(ordinary, combined, floor);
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
                if (f.Normal.Y < SnowLimit(f)) f.Buried = false;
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
            n.Gully = Mix(a.Gully, b.Gully, t);
            n.Ribbon = Mix(a.Ribbon, b.Ribbon, t);
            intersections.Add(key, n);
            nodes.Add(n);
            return n;
        }

        // material is the final material key. a,b,c are ordered shared samples.
        // f is the geometric parent face.
        void TerrainTriangle(string material, Node a, Node b, Node c, Facet f)
        {
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-8f) return;
            V face = Unit(cross, f.Normal);
            if (material == Snow && face.Y < SnowLimit(f)) material = f.Stone;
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

        // p is a rear island sample. centre is the plateau centre, world m.
        // t is inward radial fraction. The two rings share a continuous dome.
        static V PlateauPoint(V p, V centre, float t)
        {
            V point = V.Lerp(Flat(p), Flat(centre), t);
            float x = point.X + 225, z = point.Z + 396;
            float relief = .72f * Noise(x / 103, z / 62, 4900)
                         + .33f * Field(x / 69, 4901);
            float elevation = 112.7f + relief;
            float blend = 1 - (1 - t) * (1 - t);
            point.Y = Mix(p.Y, elevation, blend);
            return point;
        }

        // bank is one continuous island shoulder segment.
        // centre is the common plateau summit, world m.
        // The original shoulder remains intact and both inner rings are shared.
        void IslandPlateau(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;

            int last = bank.Count - 1;
            V[] outer = new V[last + 1];
            V[] first = new V[last + 1];
            V[] second = new V[last + 1];

            for (int i = 0; i <= last; i++)
            {
                outer[i] = bank[i].Point;
                first[i] = PlateauPoint(outer[i], centre, .31f);
                second[i] = PlateauPoint(outer[i], centre, .70f);
            }

            V summit = PlateauPoint(centre, centre, 1);

            for (int i = 0; i < last; i++)
            {
                int j = i + 1;
                InlandTriangle(outer[i], outer[j], first[j]);
                InlandTriangle(outer[i], first[j], first[i]);
                InlandTriangle(first[i], first[j], second[j]);
                InlandTriangle(first[i], second[j], second[i]);
            }

            // Reduce the number of summit triangles without leaving unmatched
            // vertices on the inner ring.
            int start = 0;
            while (start < last)
            {
                int end = Math.Min(last, start + 5);
                int middle = (start + end) / 2;
                V inner = V.Lerp(second[middle], summit, .42f);
                inner.Y = Mix(second[middle].Y, summit.Y, .68f);

                for (int j = start; j < end; j++)
                    InlandTriangle(second[j], second[j + 1], inner);

                InlandTriangle(second[start], inner, summit);
                InlandTriangle(inner, second[end], summit);
                start = end;
            }
        }

        // bank is a mainland shoulder. centre is its interior anchor.
        // The inset row ends at the original segment endpoints so that
        // adjoining sectors retain exactly the same common radial edges.
        void MainlandShoulder(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;

            int last = bank.Count - 1;
            V a = bank[0].Point, b = bank[last].Point;
            double orientation = Plan(centre, a, b);
            if (Math.Abs(orientation) < .00001) return;

            if (last < 3)
            {
                for (int i = 0; i < last; i++)
                    InlandTriangle(centre, bank[i].Point, bank[i + 1].Point);
                return;
            }

            V[] inner = new V[last + 1];
            inner[0] = a;
            inner[last] = b;

            float span = V.Distance(Flat(a), Flat(b));
            float altitude = (float)(Math.Abs(orientation) / Max(.01f, span));

            for (int i = 1; i < last; i++)
            {
                V p = bank[i].Point;
                float t = Sat(V.Distance(Flat(a), Flat(p)) / Max(.01f, span));
                float edge = Min(t, 1 - t);
                float fraction = .39f * Min(1, edge * 5.2f);
                V point = V.Lerp(p, centre, fraction);
                float hill = Min(2.1f, .11f * altitude) *
                             Sin(PI * t) * (.82f + .18f *
                             Field((point.X + .31f * point.Z) / 61, 4902));
                point.Y += hill;
                inner[i] = point;
            }

            for (int i = 0; i < last; i++)
            {
                V p = bank[i].Point, q = bank[i + 1].Point;
                V r = inner[i + 1], s = inner[i];

                if (i == 0)
                    InlandTriangle(p, q, r);
                else if (i + 1 == last)
                    InlandTriangle(p, q, s);
                else
                {
                    InlandTriangle(p, q, r);
                    InlandTriangle(p, r, s);
                }

                InlandTriangle(centre, s, r);
            }
        }

        // bank is a sampled rear guide. centre is the interior sector anchor.
        // The island receives two inner rings and the mainland one inset row.
        void JoinBanks(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;
            if (Flat(centre) == P(970,561))
                IslandPlateau(bank, centre);
            else
                MainlandShoulder(bank, centre);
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
                List<Node> connecting = banks[14];
                V joint = connecting[connecting.Count - 1].Point;
                InlandTriangle(west, joint, corner);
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

        // Result is the snow fraction by actual three-dimensional surface area.
        // The ice foot, rear banks and secondary mountain are excluded.
        float WallSnowFraction()
        {
            double total = 0, snow = 0;
            foreach (Facet f in terrain)
            {
                if (f.Kind < 3 || f.Kind > 6) continue;
                total += f.Area;
                if (f.Buried && f.Normal.Y >= SnowLimit(f)) snow += f.Area;
            }
            return total > 0 ? (float)(snow / total) : 0;
        }

        // a,b are adjoining rear boundary points, world m.
        // The chart perimeter is closed down to the submerged termination.
        // Shared coast profiles and the visible shoreline are excluded.
        static bool ChartBoundary(V a, V b)
        {
            const float epsilon = .001f;
            float ax = a.X + 225, bx = b.X + 225;
            float az = a.Z + 396, bz = b.Z + 396;
            return (Abs(ax) < epsilon && Abs(bx) < epsilon)
                || (Abs(ax - 2000) < epsilon && Abs(bx - 2000) < epsilon)
                || (Abs(az) < epsilon && Abs(bz) < epsilon)
                || (Abs(az - 1500) < epsilon && Abs(bz - 1500) < epsilon);
        }

        // Close the chart boundary using the actual unpaired terrain edges.
        // Each perimeter segment uses exactly the two elevation samples
        // already present on the rear mesh, including every intermediate bend.
        void CloseChart()
        {
            Dictionary<(V, V), int> edges = new Dictionary<(V, V), int>();
            List<(V, V)> order = new List<(V, V)>();

            // a,b are ordered endpoints of a terrain boundary edge, world m.
            void Edge(V a, V b)
            {
                if (!ChartBoundary(a, b)) return;
                if (V.DistanceSquared(Flat(a), Flat(b)) < 1e-10f) return;

                var reverse = (b, a);
                if (edges.TryGetValue(reverse, out int opposite) && opposite > 0)
                {
                    edges[reverse] = opposite - 1;
                    return;
                }

                var key = (a, b);
                if (!edges.TryGetValue(key, out int value))
                {
                    order.Add(key);
                    value = 0;
                }
                edges[key] = value + 1;
            }

            foreach (Facet f in terrain)
            {
                if (f.Kind < 3) continue;
                Edge(f.A.Point, f.B.Point);
                Edge(f.B.Point, f.C.Point);
                Edge(f.C.Point, f.A.Point);
            }

            int original = backs.Count;
            for (int i = 0; i < original; i++)
            {
                var t = backs[i];
                Edge(t.Item1, t.Item2);
                Edge(t.Item2, t.Item3);
                Edge(t.Item3, t.Item1);
            }

            for (int i = 0; i < order.Count; i++) // By index: .NET 8's optimizer crashes on foreach over a list of point pairs.
            {
                var key = order[i]; // One boundary edge, world m.
                if (edges[key] <= 0) continue;

                V a = key.Item1, b = key.Item2;
                V c = Flat(a) + Y * Bed;
                V d = Flat(b) + Y * Bed;

                if (a.Y > Bed + .00001f)
                    backs.Add((b, a, c));
                if (b.Y > Bed + .00001f)
                    backs.Add((b, c, d));
            }
        }

        // Build complete candidates before committing any coast geometry.
        // allowance includes clipped triangles, rear banks and chart closures.
        // Snow trials change physical ledge dimensions before triangulation.
        void Coast(int allowance)
        {
            float density = 1;
            int iceStart = iceSites.Count;

            // climate changes the supply of snow and the width of its ledges.
            int Build(float climate)
            {
                terrain.Clear();
                nodes.Clear();
                backs.Clear();
                sites.Clear();
                intersections.Clear();
                iceSites.RemoveRange(iceStart, iceSites.Count - iceStart);
                serial = 0;
                ledgeClimate = climate;

                Mainland(density);
                FinishTalus();
                CleanIslands();
                CloseChart();
                return Candidate();
            }

            while (true)
            {
                float lo = -1, hi = 1;
                float bestClimate = 0, bestError = float.MaxValue;
                float current = 0;
                int count = 0;

                for (int trial = 0; trial < 5; trial++)
                {
                    float climate = trial == 0 ? 0
                                  : trial == 1 ? (lo == 0 ? 1 : -1)
                                  : (lo + hi) * .5f;

                    count = Build(climate);
                    current = climate;
                    float share = WallSnowFraction();
                    float error = Abs(share - .57f);

                    if (error < bestError)
                    {
                        bestError = error;
                        bestClimate = climate;
                    }

                    if (share >= .535f && share <= .605f) break;
                    if (share < .57f) lo = climate;
                    else hi = climate;
                    if (hi - lo < .001f) break;
                }

                if (bestClimate != current)
                    count = Build(bestClimate);

                if (count <= allowance) break;
                density *= Max(1.045f, (float)count / allowance * 1.018f);
            }

            foreach (Facet f in terrain) Emit(f);

            foreach (var triangle in backs)
            {
                V a = triangle.Item1, b = triangle.Item2, c = triangle.Item3;
                bool rim = Math.Abs(Plan(a, b, c)) < .000001;
                string material = !rim && Grade(a, b, c) <= SnowGrade
                                ? Snow : Rock;
                Tri(material, a, b, c, rim ? V.Zero : Y, true);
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
