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

        const string Rock = "Gneiss";            // Massive dark bedrock.
        const string Shale = "Shale";            // Broken laminated rock.
        const string Wet = "TideRock";           // Wet intertidal stone.
        const string Snow = "Snow";              // Settled snow.
        const string Ice = "BlueIce";            // Frozen spray.
        const string Wood = "Oak";               // Weathered boards.
        const string Pile = "Creosote";          // Treated timber.
        const string Yellow = "Ochre";           // Yellow painted boarding.
        const string Red = "Oxide";              // Red painted boarding.
        const string Steel = "Iron";             // Dark galvanised steel.
        const string Rust = "Rust";              // Corroded iron.
        const string Roof = "Zinc";              // Corrugated roofing.
        const string Cloth = "Windsock";         // Woven windsock material.
        const string DustRock = "GneissDust";    // Lightly frosted massive basalt.
        const string CoatRock = "GneissPlaster"; // Plastered massive basalt.
        const string DustShale = "ShaleDust";    // Lightly frosted laminated basalt.
        const string CoatShale = "ShalePlaster"; // Plastered laminated basalt.

        const string Trodden = "TroddenSnow";    // Walked, dirty snow with ice showing through.
        const string Planks = "DeckPlanks";      // Grey deck boards of mixed age.
        const string Tarred = "TarredBoards";    // Black tarred boarding.
        const string White = "WhiteBoards";      // White painted boarding.
        const string Stone = "Masonry";          // Rough stone footings.
        const string Net = "NetHeap";            // Heaped netting and rope.

        public static readonly string[] Surfaces =
        {
            Rock, Shale, Wet, Snow, Ice, Wood, Pile,
            Yellow, Red, Steel, Rust, Roof, Cloth,
            DustRock, CoatRock, DustShale, CoatShale,
            Trodden, Planks, Tarred, White, Stone, Net
        }; // Material keys in texture generation order.

        static readonly V X = V.UnitX; // East unit vector.
        static readonly V Y = V.UnitY; // Up unit vector.
        static readonly V Z = V.UnitZ; // North unit vector.

        const float Turn = 2 * PI;       // Full revolution, radians.
        const float Deck = .65f;         // Finished pier deck elevation, m.
        const float Quay = 1.35f;        // Finished quay elevation, m.
        const float Bed = -1.85f;        // Submerged mesh termination elevation, m.
        const float Cell = 92;           // Horizontal mesh bucket width, m.
        const float QueryCell = 8;       // Ground lookup grid spacing, m.
        const float SnowUp = .615662f;   // Minimum upward normal at 52 degrees.
        const float SnowGrade = 1.264f;  // Conservative snow rise per horizontal metre.
        const float ConeUp = .406737f;   // Minimum upward normal at 66 degrees.
        const int Bands = 22;            // Geological intervals before burial.
        const int FanRows = 21;          // Available uphill snow fan intervals.
        const int ToeRows = 9;           // Intervals reserved for avalanche debris.
        const int ShoulderRow = 17;      // First interval of the fan-head detail.
        const int FootRows = 6;          // Intervals across the intertidal foot.
        const int Limit = 200000;        // Maximum harbour triangle count.
        const int FarLimit = 120000;     // Maximum distant coast triangle count.
        const int CoastStart = 45580;    // Triangle count the approved coast was fitted after.
        const int WorksLimit = 108000;   // Maximum triangle count of the built harbour.
        const int BlockLimit = 260;      // Maximum optional fallen block count.
        const float ArcMin = .60f;       // Minimum horizontal bed texture scale.
        const float ArcMax = 1.70f;      // Maximum horizontal bed texture scale.

        // f is a terrain triangle. Result is its minimum physical snow support.
        static float SnowLimit(Facet f) => f.Kind == 3 ? ConeUp : SnowUp;

        static readonly float[] Steps =
        {
            1.50f,1.85f,1.55f,1.72f,4.65f,
            1.63f,1.51f,2.12f,3.97f,
            1.52f,1.76f,1.54f,2.09f,4.81f,
            1.54f,1.85f,1.60f,3.86f,
            1.72f,1.52f,1.95f,4.17f
        }; // Relative bed thicknesses, m.

        static readonly float[] Aprons =
        {
            .72f,1.03f,.65f,1.02f,3.78f,
            .74f,.92f,1.13f,3.14f,
            .69f,.87f,.72f,1.16f,4.12f,
            .75f,1.01f,.88f,3.27f,
            .83f,.71f,1.28f,3.61f
        }; // Relative supporting shelf widths, m.

        public sealed class Piece
        {
            public string Surface;                  // Material or emissive colour key.
            public List<V> Points = new List<V>();  // Triangle vertices, world m.
            public List<V> Normals = new List<V>(); // Outward unit shading normals.
            public List<UV> Uv = new List<UV>();    // Texture coordinates, repeats.
            internal V Low, High;                   // World bounding corners, m.
        }

        public readonly List<Piece> Pieces = new List<Piece>(); // Finished mesh streams.

        readonly Dictionary<(string, int, int), Piece> open =
            new Dictionary<(string, int, int), Piece>(); // Spatial material buckets.

        readonly List<StoneSite> sites = new List<StoneSite>(); // Rockfall candidates.
        readonly List<IceSite> iceSites = new List<IceSite>(); // Frozen spray attachments.
        readonly List<IceSite> dockIce = new List<IceSite>(); // Waterfront attachments.
        readonly HeightIndex index = new HeightIndex(); // Generated terrain height lookup.
        readonly bool distant; // Selects the coast outside the harbour and cove.

        static HeightIndex published; // Most recent completed local height lookup.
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

        // x is a lattice coordinate. seed selects the independent field.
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
                case DustRock:
                case CoatRock:
                case Rock: return 23.8f;
                case DustShale:
                case CoatShale:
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
                case Trodden:
                case Planks:
                case Tarred:
                case White:
                case Stone:
                case Net: return WorksScale(s);
                default: return 1.8f;
            }
        }

        // s is a material key. Result identifies all bedrock variants.
        static bool Bedrock(string s) =>
            s == Rock || s == Shale || s == DustRock || s == CoatRock ||
            s == DustShale || s == CoatShale;

        // s is the substrate. level is the frost concentration class.
        static string Frost(string s, int level)
        {
            bool shale = s == Shale || s == DustShale || s == CoatShale;
            if (level >= 2) return shale ? CoatShale : CoatRock;
            if (level == 1) return shale ? DustShale : DustRock;
            return shale ? Shale : Rock;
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

        // s is a material key. a,b,c are world corners, m.
        // outward is the desired visible direction, or zero for ordered geometry.
        // ua,ub,uc are UV repeats. na,nb,nc are optional unit shading normals.
        // ground includes this triangle in the terrain height lookup.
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

            if (Bedrock(s))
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

        // s is a material key. a,b,c are world positions, m.
        // f is the outward direction. ground selects terrain lookup.
        void Tri(string s, V a, V b, V c, V f, bool ground = false)
        {
            V n = Unit(V.Cross(b - a, c - a), Y);
            T(s, a, b, c, f, Project(a, n, s), Project(b, n, s),
              Project(c, n, s), ground: ground);
        }

        // s is a material key. a,b,c,d are perimeter corners, m.
        // f is the outward direction. ground selects terrain lookup.
        void Q(string s, V a, V b, V c, V d, V f, bool ground = false)
        {
            V n = Unit(V.Cross(b - a, d - a), Y);
            UV u = Project(a, n, s), v = Project(b, n, s);
            UV w = Project(c, n, s), z = Project(d, n, s);
            T(s, a, b, c, f, u, v, w, ground: ground);
            T(s, a, c, d, f, u, w, z, ground: ground);
        }

        // s is a material key. a,b,c,d are perimeter positions, m.
        // f is outward. u0,u1,v0,v1 are texture bounds in repeats.
        // l,r are optional shading directions.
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
            internal readonly V A, B, C; // Terrain corners, world m.

            // a,b,c are terrain corners, world m.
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
                new Dictionary<(int, int), List<GroundFace>>();

            // x is a world distance, m. Result is a signed grid index.
            static int Grid(float x) => (int)Floor(x / QueryCell);

            // a,b,c are upward-facing terrain corners, world m.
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

        // e,n are chart easting and northing, m. Result is dry ground elevation, m.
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
            internal float Top;    // Rear shoulder elevation, m.
            internal float Along;  // Cumulative shoreline distance, m.
            internal float Run;    // Effective perpendicular section width, m.
            internal int Tag;      // Following reach identifier.

            // edge,heel,back are horizontal world positions, m.
            // top is shoulder elevation, m. tag identifies the following reach.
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
            internal readonly float At;     // Mouth chainage, m.
            internal readonly float Width;  // Catchment width, m.
            internal readonly float Depth;  // Maximum incision, m.
            internal readonly float Lean;   // Horizontal displacement, m.
            internal readonly float Start;  // Lower activity limit, height fraction.
            internal readonly float End;    // Upper activity limit, height fraction.
            internal readonly int Seed;     // Local erosion variation index.
            internal readonly bool Deep;    // Principal couloir flag.

            // at,width,depth,lean are distances, m. start,end are height fractions.
            // seed identifies the channel. deep selects a principal drainage.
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
            internal float Drainage;     // Lateral distance to nearest drainage, m.
            internal float Catchment;    // Drainage basin width, m.
            internal int Region;         // Geological region index.
            internal int Seed;           // Local variation index.
            internal bool Fixed;         // Preserves a shared terminal profile.
            internal float Nose;         // Exposed buttress fraction.
            internal float Shelter;      // Large-scale snow shelter fraction.
            internal float DockZone;     // Protected waterfront influence, fraction.
            internal float Pitch;        // Local coarse fan station spacing, m.

            // d is effective horizontal run, m. y is world elevation, m.
            internal V At(float d, float y) =>
                V.Lerp(Heel, Back, Sat(d / Max(.01f, Run))) + Y * y;
        }

        sealed class Node
        {
            internal V Point;      // Shared mesh position, world m.
            internal V SnowSum;    // Accumulated snow shading direction.
            internal V RockSum;    // Accumulated rock shading direction.
            internal float U;      // Geological chainage, m.
            internal float Mark;   // Continuous snow concentration.
            internal bool Fixed;   // Holds a shared boundary during fitting.
            internal float Home;   // Elevation before slope fitting, m.
            internal float Travel = 2; // Maximum fitting displacement, m.
            internal float Lower, Upper; // Permitted elevation interval, m.
            internal float Gully;  // Drainage-floor coverage, fraction.
            internal float Ribbon; // Ledge snow supply, fraction.
            internal string Joint; // Material of the common edge ending here.
            internal int Id;       // Stable node serial number.
            internal float Height; // Relative elevation through the whole wall.
            internal float Shade;  // Shelter from prevailing wind, fraction.
            internal float Nose;   // Exposed buttress fraction.
            internal float Halo = 20; // Distance to a snow-bearing edge, m.
            internal float SumUp;  // Weighted sum of upward normal components.
            internal float Weight; // Accumulated normal weight.
            internal float BestUp; // Greatest incident upward normal component.
            internal float Debris; // Broken avalanche snow coverage, fraction.
            internal float Scar;   // Exposed fan-head rock coverage, fraction.
            internal int Region;   // Geological region index.
            internal bool Wall;    // Participates in wall weathering.
            internal bool Canon;   // Uses a canonical joint concentration.
            internal float Arc;    // Continuous horizontal texture distance, m.
            internal float JointDepth; // Local fracture indentation, m.
            internal float Wind;   // Signed windward normal contribution.
            internal float Shelter; // Signed local concavity, fraction.
            internal float Under;  // Exposure below a projecting lip, fraction.
            internal float Fan;    // Uphill position on a fan, fraction.
            internal bool CutPoint; // Already interpolated concentration sample.
            internal float ReturnArc; // Alternate U at the island chimney, m.
            internal bool SplitArc; // Has two texture coordinates at one position.
            internal V FanSum;     // Separate smooth distant fan shading direction.
            internal float Mass;   // Regional concentration displacement.
            internal float Wash;   // Dirty snow in a persistent runnel, fraction.
            internal float Dock;   // Protected waterfront influence, fraction.

            // p is a world position, m. u is chainage, m.
            // mark is retention. hold fixes fitting. id is a stable serial.
            internal Node(V p, float u, float mark, bool hold, int id)
            {
                Point = p;
                U = Arc = ReturnArc = u;
                Mark = mark;
                Fixed = hold;
                Home = p.Y;
                Id = id;
            }
        }

        sealed class Profile
        {
            internal readonly List<Node> Rows = new List<Node>(); // Ordered section samples.
            internal readonly float[] Cover = new float[Bands]; // Snow burial by bed.
            internal readonly float[] Face = new float[Bands]; // Exposed face rise, m.
            internal Station S; // Measured coastal section.
            internal bool Full; // Retain every geological contact at this section.
            internal int FanStep = 1; // Middle fan sampling stride, intervals.
            internal float FanHeight; // Height of the talus contact above the heel, m.
            internal float FanRun; // Effective run to the talus contact, m.
            internal int ToeStep = 1; // Debris sampling stride, intervals.
            internal int HeadStep = 1; // Fan-head sampling stride, intervals.
            internal bool ArcStart; // First texture column at the island chimney.
            internal float FanGrade; // Effective design grade before rounding.
            internal float RoundedHeight; // Smoothed distant contact height, m.
            internal float RoundedGrade; // Smoothed distant fan grade.
        }

        sealed class Facet
        {
            internal Node A, B, C; // Corners in outward winding order.
            internal string Stone; // Underlying material key.
            internal int Kind;     // Terrain classification index.
            internal int Layer;    // Geological interval index or boundary code.
            internal bool Fit;     // Enables bounded grade fitting.
            internal bool Buried;  // Settled snow flag.
            internal V Normal;     // Geometric unit normal.
            internal float Area;   // Three-dimensional area, square m.
            internal string Material; // Selected final material key.
            internal string Joint; // Prescribed material along a shared terminal edge.
            internal V MapAxis;    // Horizontal contour coefficients for fitting.
            internal float MapPhase; // Nominal contour difference, m.
            internal bool ReturnSide; // Incoming side of the island texture seam.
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
            internal float Rank;   // Deterministic selection priority.
        }

        readonly List<Facet> terrain = new List<Facet>(); // Terrain before emission.
        readonly List<Node> nodes = new List<Node>(); // Original and cut samples.
        readonly Dictionary<(int, int), Node> intersections =
            new Dictionary<(int, int), Node>(); // Shared intersections for one contour.
        readonly List<(V, V, V)> backs = new List<(V, V, V)>(); // Rear triangles, m.
        int serial; // Next stable terrain sample number.
        float ledgeClimate; // Fixed dimensionless ledge supply adjustment.

        // p is a world position, m. u is chainage, m.
        // mark is retention. hold preserves the position during fitting.
        Node Sample(V p, float u, float mark, bool hold = false)
        {
            Node n = new Node(p, u, mark, hold, serial++);
            nodes.Add(n);
            return n;
        }

        // a,b,c are world positions, m. Result is twice signed plan area, square m.
        static double Plan(V a, V b, V c) =>
            ((double)b.Z - a.Z) * ((double)c.X - a.X)
            - ((double)b.X - a.X) * ((double)c.Z - a.Z);

        // p is a world position, m. land is its outline index.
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

        // a,b are chart edge endpoints, world m. n is chart northing, m.
        static V AtNorth(V a, V b, float n)
        {
            V p = V.Lerp(a, b, (n - 396 - a.Z) / (b.Z - a.Z));
            p.Z = n - 396;
            return p;
        }

        // edge,back are horizontal world positions, m.
        // h is shoulder elevation, m. tag identifies the following reach.
        static Guide G(V edge, V back, float h, int tag)
        {
            float width = V.Distance(edge, back);
            return new Guide(edge, V.Lerp(edge, back, Min(.17f, 5.4f / Max(width, 1))),
                             back, h, tag);
        }

        // line is a coastal guide polyline. closed selects a cyclic island.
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

        // length is shoreline chainage, m. region selects the drainage network.
        // far selects the wider distant catchments.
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

        // cuts is the sorted drainage network. q is chainage, m.
        // Result is the first potentially relevant drainage index.
        static int FirstDrain(Drain[] cuts, float q)
        {
            int lo = 0, hi = cuts.Length;
            while (lo < hi)
            {
                int mid = (lo + hi) >> 1;
                if (cuts[mid].At < q) lo = mid + 1;
                else hi = mid;
            }
            return lo;
        }

        // cuts is the drainage network. q is chainage, m.
        // t is wall height fraction. k is the geological interval.
        // depth and notch are excavation and crest loss, m.
        // offset and width describe the nearest lower catchment, m.
        static float Channel(Drain[] cuts, float q, float t, int k,
                             out float depth, out float notch,
                             out float offset, out float width)
        {
            depth = notch = 0;
            offset = 1000;
            width = 32;
            float floor = 0;
            t = Sat(t);

            for (int i = FirstDrain(cuts, q - 62);
                 i < cuts.Length && cuts[i].At <= q + 62; i++)
            {
                Drain g = cuts[i];
                float raw = q - g.At;
                int seed = g.Seed;

                if (g.Start == 0 && Abs(raw) < Abs(offset))
                {
                    offset = raw;
                    width = 25 + 35 * H(seed, 4100);
                }

                if (!g.Deep && H(seed, 4101) < .30f) continue;
                float alive = g.Start == 0 ? 1 :
                    Ease(g.Start - .09f, g.Start + .12f, t);
                alive *= 1 - Ease(g.End - .16f, g.End + .035f, t);
                if (alive <= .001f) continue;

                float bends = 2 + Floor(3 * H(seed, 4102));
                float curve = Field(t * bends + .17f, seed + 4103)
                            - Field(.17f, seed + 4103);
                float axis = g.At + g.Lean * t
                           + curve * (1.35f + 1.8f * H(seed, 4104));
                float half = Mix(g.Deep ? 4.45f : 2.55f,
                                 g.Deep ? 3.05f : 1.45f, t);
                half *= .88f + .32f * H(seed, 4105);
                float bank = half + Mix(5.8f, 2.8f, t);
                float d = Abs(q - axis);
                float bed = 1 - Ease(.53f * half, half + 1.35f, d);
                float shape = 1 - Sat((d - half * .48f) / (bank - half * .48f));

                if (g.Deep || H(seed, 4109) > .61f)
                {
                    float fork = .24f + .29f * H(seed, 4110);
                    float u = Ease(fork, 1, t);
                    float direction = H(seed, 4111) < .5f ? -1 : 1;
                    float arm = axis + direction * u * (8 + 12 * H(seed, 4112))
                              + u * 1.8f * Field(t * 4, seed + 4113);
                    float distance = Abs(q - arm);
                    float active = Ease(fork - .05f, fork + .12f, t);
                    bed = Max(bed, active *
                        (1 - Ease(.38f * half, half + .7f, distance)));
                    shape = Max(shape, .82f * active *
                        (1 - Sat((distance - .33f * half) / Max(1, bank * .83f))));
                }

                floor = Max(floor, bed * alive);
                depth = Max(depth, g.Depth * shape * alive);
                if (g.End >= 1)
                    notch = Max(notch, shape * alive *
                        (g.Deep ? 5.6f + 5.7f * H(seed, 4115)
                                : 2.4f + 3.5f * H(seed, 4116)));
            }
            return floor;
        }

        // q is chainage, m. seed selects the coastal survey.
        // Result is regional headland prominence, fraction.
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
                best = Max(best, 1 - Ease(half, half + 54, Abs(x - centre)));
            }
            return 1 - .89f * best;
        }

        readonly struct Cape
        {
            internal readonly float Centre; // Centre chainage, m.
            internal readonly float Left, Right; // Unequal half-widths, m.
            internal readonly float Depth; // Projection beyond the regional wall, m.
            internal readonly int Seed; // Joint and block variation index.

            // centre,left,right,depth are distances, m. seed selects rock structure.
            internal Cape(float centre, float left, float right, float depth, int seed)
            {
                Centre = centre;
                Left = left;
                Right = right;
                Depth = depth;
                Seed = seed;
            }
        }

        // cuts is the drainage network. q is chainage, m.
        // far selects mainland or island prominence.
        static Cape CapeAt(Drain[] cuts, float q, bool far)
        {
            int i = Math.Min(cuts.Length - 1, FirstDrain(cuts, q));
            while (i > 0 && (cuts[i].At > q || !cuts[i].Deep)) i--;
            int j = i + 1;
            while (j < cuts.Length && !cuts[j].Deep) j++;
            if (j >= cuts.Length) return new Cape(q, 1, 1, 0, 0);

            Drain a = cuts[i], b = cuts[j];
            int seed = a.Seed + 4310;
            float span = b.At - a.At;
            float centre = a.At + span * (.37f + .26f * H(seed, 1));
            float breadth = Min(span * .94f, 54 + 59 * H(seed, 2));
            float left = Min(centre - a.At - 1, breadth * (.40f + .19f * H(seed, 3)));
            float right = Min(b.At - centre - 1, breadth - left);
            float depth = 13 + 21 * H(seed, 4);
            if (far && cuts[0].Seed == 4103)
                depth *= .45f + .75f * CoastExposure(centre, 4103);
            return new Cape(centre, Max(8, left), Max(8, right), depth, seed);
        }

        // c is a cape. x is signed distance from its axis, m.
        // tier identifies one of the four superposed plans.
        // Result is seaward projection of the unfractured block, m.
        static float BlockPlan(Cape c, float x, int tier)
        {
            int seed = c.Seed + 131 * tier;
            float moved = x - (tier == 0 ? 0 : 4.8f * R(seed, 1));
            float retreat = 0;
            for (int j = 1; j <= tier; j++)
                retreat += 3.1f + 4.8f * H(c.Seed, 7300 + j);

            float height = Max(2.2f, c.Depth - retreat);
            float left = Max(6, c.Left - tier * (1 + 2.3f * H(seed, 2)));
            float right = Max(6, c.Right - tier * (1 + 2.3f * H(seed, 3)));
            float l = Min(.54f * left, 5 + 9 * H(seed, 4));
            float r = Min(.52f * right, 5 + 11 * H(seed, 5));
            float tilt = .21f * R(seed, 6);
            float front = height + moved * tilt;
            float flankL = (moved + left) * (height - l * tilt) / Max(1, left - l);
            float flankR = (right - moved) * (height + r * tilt) / Max(1, right - r);
            float shape = Min(front, Min(flankL, flankR));

            float side = H(seed, 7) < .5f ? -1 : 1;
            float shoulder = side < 0 ? l : r;
            float truncation = height - .42f * (side * moved - shoulder * .45f);
            shape = Min(shape, truncation);

            if (H(seed, 8) > .46f)
            {
                float corner = height + .92f - .30f * (-side * moved - 3);
                shape = Min(shape, corner);
            }
            return Max(0, shape);
        }

        // c is a cape. q is chainage, m. t is relative wall height.
        // crack and chute receive joint and chimney coverage.
        // notch is local loss of block-top elevation, m.
        static float BlockCut(Cape c, float q, float t,
                              out float crack, out float chute, out float notch)
        {
            crack = chute = notch = 0;
            float x = q - c.Centre;
            if (x < -c.Left - 3 || x > c.Right + 3 || c.Depth < 4) return 0;

            float cut = 0;
            float at = -c.Left + 3.2f + 4.8f * H(c.Seed, 7400);
            for (int j = 0; j < 18 && at < c.Right - 1; j++)
            {
                int seed = c.Seed + 43 * (j + 1);
                float start = H(seed, 7401) < .48f ? 0 : .23f + .26f * H(seed, 7402);
                float end = Min(1.12f, start + .28f + .64f * H(seed, 7403));
                float alive = Ease(start - .06f, start + .025f, t)
                            * (1 - Ease(end - .045f, end + .035f, t));
                float half = .43f + 1.07f * H(seed, 7404);
                float axis = at + .68f * R(seed, 7405) * (t - .4f);
                float d = Abs(x - axis);
                float section = 1 - Sat((d - .17f * half) / (.83f * half));
                float amount = alive * section;
                crack = Max(crack, amount);
                cut = Max(cut, amount * (2 + 4 * H(seed, 7406)));
                at += 4.2f + 9.6f * H(seed, 7407);
            }

            int count = H(c.Seed, 7410) < .61f ? 1 : 2;
            for (int j = 0; j < count; j++)
            {
                int seed = c.Seed + 127 * j;
                float centre = j == 0 ? 8 * R(seed, 7411) :
                    (H(seed, 7412) < .5f ? -.53f * c.Left : .53f * c.Right);
                float half = 2.1f + 1.85f * H(seed, 7413);
                float axis = centre + 2.2f * R(seed, 7414) * (t - .5f);
                float d = Abs(x - axis);
                float floor = 1 - Ease(.48f * half, half + .93f, d);
                float bank = 1 - Sat((d - .35f * half) / (half + 1.65f));
                chute = Max(chute, floor);
                cut = Max(cut, bank * (8.1f + 3.8f * H(seed, 7415)));
                notch = Max(notch, bank * (4.3f + 4.6f * H(seed, 7416)));
            }
            return cut;
        }

        // c is a cape. q is chainage, m. t is relative height.
        // nose receives exposed mass. spur receives fracture depth, m.
        // chute receives chimney coverage. notch receives skyline loss, m.
        static float CapeShape(Cape c, float q, float t, out float nose,
                               out float spur, out float chute, out float notch)
        {
            float x = q - c.Centre;
            nose = spur = chute = notch = 0;
            if (x < -c.Left - 6 || x > c.Right + 6 || c.Depth <= 0) return 0;

            float a = Ease(.215f, .269f, t);
            float b = Ease(.464f, .519f, t);
            float d = Ease(.708f, .752f, t);
            float shape = BlockPlan(c, x, 0);
            nose = Sat(shape / Max(1, c.Depth));
            if (a > 0) shape = Mix(shape, BlockPlan(c, x, 1), a);
            if (b > 0) shape = Mix(shape, BlockPlan(c, x, 2), b);
            if (d > 0) shape = Mix(shape, BlockPlan(c, x, 3), d);
            spur = BlockCut(c, q, t, out _, out chute, out notch);
            float edge = Ease(.03f, .32f, nose);
            spur *= edge;
            chute *= edge;
            notch *= edge;
            return shape - spur;
        }

        // cuts is the drainage network. q is chainage, m. t is wall fraction.
        // far selects the survey. nose is mass fraction. spur is incision, m.
        static float Promontory(Drain[] cuts, float q, float t, bool far,
                                out float nose, out float spur)
        {
            Cape c = CapeAt(cuts, q, far);
            return CapeShape(c, q, Sat(t), out nose, out spur, out _, out _);
        }

        // s is a section. Result is a chart-anchored headland where present.
        static Cape LocalCape(Station s)
        {
            Cape result = new Cape(0, 1, 1, 0, 0);
            float best = 0;

            // p is a landmark, m. axis points in increasing chainage.
            // left,right,depth are distances, m. seed selects the joint system.
            void Anchor(V p, V axis, float left, float right, float depth, int seed)
            {
                V delta = s.Edge - p;
                float x = V.Dot(delta, axis);
                float lateral = (delta - axis * x).Length();
                float strength = 1 - Ease(9, 31, lateral);
                if (x < -left - 5 || x > right + 5 || strength <= 0) return;
                float score = strength * depth * (1 - Sat(Abs(x) / (x < 0 ? left : right)));
                if (score <= best) return;
                best = score;
                result = new Cape(s.Along - x, left, right, depth * strength, seed);
            }

            if (s.Region == 1301)
            {
                Anchor(P(212,222), Unit(new V(162,0,-62), X), 43, 48, 33, 6731);
                Anchor(P(100,545), Unit(new V(24,0,-140), -Z), 41, 38, 30, 6737);
                V[] land = IceStrait.Land[0];
                Anchor(land[4], -Z, 38, 44, 25, 4711);
                Anchor(land[16], X, 36, 37, 23, 4714);
                Anchor(land[17], Z, 32, 38, 21, 4712);
                Anchor(land[18], X, 35, 40, 23, 4713);
            }
            else if (s.Region == 7109)
            {
                V[] land = IceStrait.Land[2];
                Anchor(land[0], Z, 39, 44, 27, 4715);
                Anchor(land[1], X, 30, 36, 21, 4716);
                Anchor(land[5], -Z, 43, 45, 29, 4717);
                Anchor(land[6], -X, 31, 37, 22, 4718);
            }
            return result;
        }

        // s is a coastal section. t is relative wall elevation.
        // Result is the projection of its chart-anchored corner, m.
        static float CornerProjection(Station s, float t)
        {
            Cape c = LocalCape(s);
            return CapeShape(c, s.Along, t, out _, out _, out _, out _);
        }

        // c is the block system. q is chainage, m. nose is mass fraction.
        // Result is relative summit block elevation, m.
        static float BlockTop(Cape c, float q, float nose)
        {
            if (nose < .04f) return 0;
            float x = q - c.Centre;
            float first = -5 + 8 * R(c.Seed, 7510);
            float second = first + 12 + 10 * H(c.Seed, 7511);
            float a = 2.2f + 2.5f * H(c.Seed, 7512);
            float b = a - 3.2f - 4.7f * H(c.Seed, 7513);
            float d = b + 3.1f + 4.9f * H(c.Seed, 7514);
            float h = Mix(a, b, Ease(first - 1.4f, first + 1.4f, x));
            h = Mix(h, d, Ease(second - 1.1f, second + 1.1f, x));
            h -= 3.7f * (1 - Ease(.6f, 3.4f, Abs(x - first)));
            h -= 2.2f * (1 - Ease(.4f, 2.7f, Abs(x - second)));
            return Ease(.04f, .51f, nose) * h;
        }

        // k is a geological interval index.
        static bool MajorTerrace(int k) =>
            k == 4 || k == 8 || k == 13 || k == 17 || k == 21;

        // q is chainage, m. k is the geological interval. region is a seed.
        // Result is an independent flow termination displacement, m.
        static float BedOffset(float q, int k, int region)
        {
            int seed = region + 173 * k;
            float direction = H(seed, 14) < .5f ? -1 : 1;
            float reach = 2 + 10 * H(seed, 15);
            float phase = Turn * H(seed, 16);
            return direction * reach * (.72f + .28f * Cos(q / 43 + phase))
                 + .74f * Field(q / 9.3f, seed + 17);
        }

        // q is chainage, m. k is the geological interval. region is a geology seed.
        // Result is the surviving fraction of a discontinuous shelf.
        static float TerraceReach(float q, int k, int region)
        {
            int seed = region + 491 * k;
            float length = 52 + 27 * H(seed, 4720);
            float x = q + length * H(seed, 4721);
            int cell = (int)Floor(x / length);
            float best = 0;
            for (int j = cell - 1; j <= cell + 1; j++)
            {
                float middle = length * (j + .5f + .13f * R(j, seed + 4722));
                float half = 14 + 16 * H(j, seed + 4723);
                float fade = 5 + 9 * H(j, seed + 4724);
                best = Max(best, Ease(0, fade, half - Abs(x - middle)));
            }
            return best;
        }

        // q is chainage, m. k is a bed number. region is a geology seed.
        // far selects the more widely sampled distant ledges.
        static float LedgeStrength(float q, int k, int region, bool far)
        {
            int seed = region + 463 * k;
            float x = q + .37f * BedOffset(q, k, region);
            float interval = far ? 49 + 23 * H(seed, 4810)
                                 : 31 + 29 * H(seed, 4810);
            float coordinate = x + interval * H(seed, 4811);
            int cell = (int)Floor(coordinate / interval);
            float best = 0;

            for (int i = cell - 1; i <= cell + 1; i++)
            {
                float centre = interval * (i + .5f + .17f * R(i, seed + 4812));
                float half = Min(30, interval * (.29f + .26f * H(i, seed + 4813)));
                float fade = Min(half, 5 + 9 * H(i, seed + 4814));
                float taper = Ease(0, fade, half - Abs(coordinate - centre));
                float deposit = .78f + .46f * H(i, seed + 4815);
                float survivor = MajorTerrace(k) ? 1 :
                    Ease(.035f, .17f, H(i, seed + 4818));
                best = Max(best, taper * deposit * survivor);
            }
            if (MajorTerrace(k))
                best = Max(best, .98f * TerraceReach(q, k, region));
            float gap = Field(x / (far ? 15 : 7.4f), seed + 4819);
            float breakup = .57f + .43f * Ease(-.88f, -.27f, gap);
            return Sat(best * breakup * (1 + .16f * Field(x / 20, seed + 4816)));
        }

        // q is chainage, m. k is the bed number. region selects geology.
        // crack is local joint depth, m. Result is the remaining thin ledge.
        static float ShortLedge(float q, int k, int region, float crack)
        {
            int seed = region + 673 * k;
            float interval = 17 + 8 * H(seed, 8700);
            float x = q + interval * H(seed, 8701)
                    + 1.37f * Field(q / 11, seed + 8702);
            int cell = (int)Floor(x / interval);
            float best = 0;

            for (int j = cell - 1; j <= cell + 1; j++)
            {
                float centre = interval * (j + .5f + .14f * R(j, seed + 8703));
                float half = 2.5f + 7.5f * H(j, seed + 8704);
                float end = half - Abs(x - centre);
                float fade = Min(half, 1.4f + 2.9f * H(j, seed + 8705));
                float survive = H(j, seed + 8706) < .13f ? .13f : 1;
                best = Max(best, survive * Ease(0, fade, end));
            }

            float broken = 1 - .84f * Ease(.42f, 3.6f, crack);
            return Sat(best * broken);
        }

        // q is chainage, m. region identifies the geological province.
        // Result is regional bedding displacement, m.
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

        // cuts is the drainage network. q is chainage, m.
        // Result is the geological fault displacement, m.
        static float BeddingFault(Drain[] cuts, float q)
        {
            float h = 0;
            for (int i = FirstDrain(cuts, q - 64);
                 i < cuts.Length && cuts[i].At <= q + 64; i++)
            {
                Drain g = cuts[i];
                if (!g.Deep && H(g.Seed, 881) < .78f) continue;
                float x = q - g.At;
                float sign = H(g.Seed, 882) < .5f ? -1 : 1;
                float throwHeight = .5f + 1.5f * H(g.Seed, 883);
                float step = Ease(-2.7f, 2.7f, x) - .5f;
                h += sign * throwHeight * step * (1 - Ease(27, 64, Abs(x)));
            }
            return Max(-2, Min(2, h));
        }

        // q is chainage, m. k is flow index. region selects geology.
        // Result is independent contact displacement, m.
        static float ContactDrift(float q, int k, int region)
        {
            int seed = region + k * 353;
            float length = 26 + 34 * H(seed, 895);
            float phase = Turn * H(seed, 896);
            return .54f * Sin(Turn * q / length + phase)
                 + .32f * Field(q / 9.4f, seed + 897)
                 + .17f * Field(q / 3.9f, seed + 898);
        }

        // n is chart northing, m. Result is the harbour saddle fraction.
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
        // region is the geological survey. cuts is the drainage network.
        // hold selects a terminal section.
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
                                    out _, out float offset, out float width);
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
                crest = Max(Mix(92, 70, saddle), Min(Mix(112, 79, saddle), crest));
            }
            else crest = Max(36, Min(123, crest));

            float elevation = 2.06f + .31f * Field(q / 9, region + 111)
                                    + .12f * Field(q / 2.4f, region + 112);

            if (harbour && e > 130 && e < 158)
            {
                float pierDistance = Max(0, Max(283 - n, n - 317));
                float quayDistance = Max(0, Max(326 - n, n - 350));
                elevation = Mix(elevation, Quay - .12f, 1 - Ease(0, 6, quayDistance));
                elevation = Mix(elevation, Deck - .12f, 1 - Ease(0, 7, pierDistance));
            }
            if (dock > 0) elevation = dock - .12f;

            if (region == 1301 && e >= 959 && e <= 1171)
            {
                float hollow = 1 - Ease(12, 57, Abs(n - 164));
                bowl = Max(bowl, .71f * hollow);
            }

            return new Station
            {
                Edge = edge, Heel = heel, Back = back, Along = q,
                Run = Min(V.Distance(heel, back), Max(3, run)),
                Top = top, Crest = crest, Base = elevation, Dock = dock,
                Bowl = bowl, Channel = channel, Incision = Max(incision, highCut),
                Drainage = offset, Catchment = width, Region = region,
                Seed = region + (int)Round(q * 17), Fixed = hold,
                DockZone = harbour ? Ease(254, 275, n) * (1 - Ease(360, 385, n)) : 0
            };
        }

        // s is the measured station. cuts is the drainage network.
        // Result is the fraction of a fully developed cone head.
        static float ConeHead(Station s, Drain[] cuts)
        {
            float strongest = 0, next = 0;
            float q = s.Along;
            for (int i = FirstDrain(cuts, q - 57);
                 i < cuts.Length && cuts[i].At <= q + 57; i++)
            {
                Drain g = cuts[i];
                if (g.Start > 0 || (!g.Deep && H(g.Seed, 4101) < .30f)) continue;
                float x = q - g.At;
                float half = 11 + 25 * H(g.Seed, 4100);
                half *= x < 0 ? .73f + .49f * H(g.Seed, 7610)
                              : .73f + .49f * H(g.Seed, 7611);
                float u = Abs(x) / half;
                if (u >= 1) continue;
                float shape = Mix(1 - u, 1 - Ease(.03f, 1, u), H(g.Seed, 7612));
                float height = g.Deep ? .79f + .21f * H(g.Seed, 7613)
                                      : .38f + .56f * H(g.Seed, 7614);
                float h = height * shape;
                if (h > strongest)
                {
                    next = strongest;
                    strongest = h;
                }
                else next = Max(next, h);
            }
            return Sat(strongest + .25f * next);
        }

        // s is a measured station. cuts is the drainage network.
        // t is uphill fan fraction. Result is overlapping slide relief, m.
        static float ConeDeposit(Station s, Drain[] cuts, float t)
        {
            float first = 0, second = 0;
            float q = s.Along;
            for (int i = FirstDrain(cuts, q - 52);
                 i < cuts.Length && cuts[i].At <= q + 52; i++)
            {
                Drain g = cuts[i];
                if (g.Start > 0) continue;
                int seed = g.Seed;
                float young = H(seed, 7620);
                float spread = 18 + 24 * H(seed, 4100);
                float axis = g.At + (1 - t) * (2 + 6 * H(seed, 7621)) * R(seed, 4320);
                float x = q - axis;
                float half = spread * Mix(.75f, .13f, t) *
                             (x < 0 ? .76f + .47f * H(seed, 7622) : 1);
                float u = Abs(x) / Max(.5f, half);
                if (u >= 1.1f) continue;
                float cap = 1 - Ease(.04f, 1, u);
                float edge = 1 - Ease(.66f, .98f, u);
                float deposit = Mix(cap, .56f * cap + .44f * edge, young);
                deposit *= (g.Deep ? 2.45f : 1.42f) * (.63f + .50f * H(seed, 7623));
                if (deposit > first)
                {
                    second = first;
                    first = deposit;
                }
                else second = Max(second, deposit);
            }
            return (first + .33f * second) * Sin(PI * t);
        }

        // s is a station. t is relative fan height.
        // Result is background relief, m.
        static float FanRelief(Station s, float t)
        {
            float q = s.Along;
            int seed = s.Region + 350;
            return .16f * Noise(q / 12, t * 4.6f, seed)
                 + .11f * Noise(q / 4.1f, t * 8.7f, seed + 1);
        }

        // s is a coarse station. t is uphill fraction.
        // Only broad features capable of spanning several intervals survive.
        static float FarFan(Station s, Drain[] cuts, float t)
        {
            float q = s.Along;
            float down = 1 - t;
            float pitch = Max(s.Region == 7109 ? 5.7f : 7.3f, s.Pitch);
            float hollow = 0, shoulder = 0;

            for (int i = FirstDrain(cuts, q - 54);
                 i < cuts.Length && cuts[i].At <= q + 54; i++)
            {
                Drain g = cuts[i];
                if (g.Start > 0 || (!g.Deep && H(g.Seed, 4101) < .30f)) continue;
                int seed = g.Seed;
                float axis = g.At + down * (5.4f * R(seed, 7700)
                           + 2.3f * Field(t * 1.65f, seed + 7701));
                float half = Max(1.72f * pitch, 10.6f + 6.7f * H(seed, 7702));
                float d = Abs(q - axis) / half;
                float depth = .8f + .8f * H(seed, 7704);
                float section = 1 - Ease(.025f, 1, d);
                hollow = Max(hollow, depth * section);
                float ridge = 1 - Ease(.04f, .92f, Abs(d - 1.16f));
                shoulder = Max(shoulder, (.19f + .28f * H(seed, 7708)) * ridge);
            }

            float broad = .34f * Noise(q / 32, t * 1.7f, s.Region + 7780);
            float live = Ease(0, .105f, t) * (1 - Ease(.905f, 1, t));
            return live * (shoulder - hollow + broad);
        }

        // q is chainage, m. along is distance uphill from the heel, m.
        // seed selects one tongue. Result is individual avalanche relief, m.
        static float TongueBlocks(float q, float along, int seed)
        {
            float x = (q + .23f * along) / 4.1f;
            float y = along / 3.92f;
            int ix = (int)Floor(x), iy = (int)Floor(y);
            float best = 0;

            for (int j = iy - 1; j <= iy + 1; j++)
            for (int i = ix - 1; i <= ix + 1; i++)
            {
                int key = seed + 157 * i + 1193 * j;
                float cx = i + .5f + .24f * R(key, 7781);
                float cy = j + .5f + .25f * R(key, 7782);
                float dx = (x - cx) * 4.1f;
                float dy = (y - cy) * 3.92f;
                float rx = 1.5f + H(key, 7783);
                float ry = 1.5f + H(key, 7784);
                float d = dx * dx / (rx * rx) + dy * dy / (ry * ry);
                if (d >= 1) continue;

                float cap = 1 - d;
                float height = .8f + .8f * H(key, 7785);
                best = Max(best, height * cap * (.66f + .34f * cap));
            }

            return best;
        }

        // s is a section. height and run describe its fan, m.
        // t is uphill fraction. far selects the coarse coast.
        // debris,scar and wash receive avalanche, rib and dirty snow coverage.
        // Result is vertical relief above the underlying fan plane, m.
        static float FanShape(Station s, Drain[] cuts, float height, float run,
                              float t, bool far, out float debris, out float scar,
                              out float wash)
        {
            debris = scar = wash = 0;
            if (far) return FarFan(s, cuts, t);

            float q = s.Along;
            float down = 1 - t;
            float along = run * t;
            float headDistance = down * Sqrt(height * height + run * run);
            float hollow = 0, bank = 0, tongue = 0;
            float ribHeight = 0;

            for (int i = FirstDrain(cuts, q - 42);
                 i < cuts.Length && cuts[i].At <= q + 42; i++)
            {
                Drain g = cuts[i];
                if (g.Start > 0 || (!g.Deep && H(g.Seed, 4101) < .30f)) continue;
                int seed = g.Seed;
                float axis = g.At + down * (6.8f * R(seed, 7700)
                           + 1.5f * Field(t * 2.7f, seed + 7701));

                bool large = g.Deep || H(seed, 4100) > .56f;
                int paths = large ? 3 + (int)(3 * H(seed, 7705)) : 1;
                float spacing = 5.35f + 1.68f * H(seed, 7706);
                float spread = Mix(.81f, 1.17f, down);
                float live = Ease(.055f, .19f, t) * (1 - Ease(.94f, 1, t));

                for (int r = 0; r < paths; r++)
                {
                    int key = seed + 83 * r;
                    float side = r - .5f * (paths - 1);
                    float centre = axis + side * spacing * spread
                                 + .73f * Field(t * 2.7f, key + 7760)
                                 + .52f * R(key, 7761);
                    float half = 2.2f + 1.4f * H(key, 7702);
                    float distance = Abs(q - centre);
                    float d = distance / half;
                    float depth = .8f + .7f * H(key, 7704);
                    float cut = depth * (1 - Sat(d)) * live;
                    hollow = Max(hollow, cut);

                    float rim = 1 - Sat(Abs(distance - half) / 1.83f);
                    bank = Max(bank, (.13f + .19f * H(key, 7762)) * rim * live);

                    // Thin mineral traces survive on a few long drainage paths.
                    if (large && r == 1 && H(seed, 7763) < .23f)
                    {
                        float start = 4.5f + 4.6f * H(seed, 7764);
                        float extent = 11 + 17 * H(seed, 7765);
                        float active = Ease(start, start + 2.8f, headDistance)
                                     * (1 - Ease(start + extent - 3.1f,
                                                  start + extent, headDistance));
                        float stripe = 1 - Ease(.16f, 1.48f, distance);
                        wash = Max(wash, active * stripe);
                    }
                }

                if (headDistance > 13.5f) continue;
                int ribs = 2 + (int)(4 * H(seed, 7730));
                for (int r = 0; r < ribs; r++)
                {
                    int key = seed + 71 * r;
                    float side = (r & 1) == 0 ? -1 : 1;
                    float separation = 3.4f + 3.9f * (r / 2) + 1.6f * H(key, 7731);
                    float reachM = 3.1f + 8.8f * H(key, 7732);
                    float taper = 1 - Sat(headDistance / reachM);
                    if (taper <= 0) continue;
                    float centre = g.At + side * separation
                                 + .19f * headDistance * R(key, 7733);
                    float width = (1.45f + 1.03f * H(key, 7734))
                                * (.42f + .58f * taper);
                    float section = 1 - Sat(Abs(q - centre) / width);
                    float strength = Ease(.01f, .39f, taper) * section;
                    scar = Max(scar, strength);
                    ribHeight = Max(ribHeight, strength * (.37f + .47f * H(key, 7735)));
                }
            }

            // Each sector contributes a broad track and a separate debris tongue.
            int sector = (int)Floor(q / 39);
            for (int j = sector - 1; j <= sector + 1; j++)
            {
                int seed = s.Region + 811 * j;
                float at = 39 * (j + .5f + .24f * R(seed, 7710));
                float axis = at + down * (7 * R(seed, 7711)
                           + 1.8f * Field(t * 3, seed + 7712));
                float half = 3.55f + 3.4f * H(seed, 7713);
                float lateral = Abs(q - axis);
                if (lateral > 17) continue;
                float d = lateral / half;
                float bottom = .13f + .09f * H(seed, 7714);
                float top = .76f + .23f * H(seed, 7715);
                float live = Ease(bottom, bottom + .10f, t)
                           * (1 - Ease(top, top + .08f, t));
                float depth = .77f + .73f * H(seed, 7716);
                hollow = Max(hollow, depth * (1 - Ease(.16f, .97f, d)) * live);
                float rim = 1 - Sat(Abs(lateral - half) / 1.72f);
                bank = Max(bank, (.42f + .37f * H(seed, 7717)) * rim * live);

                if (t > .37f) continue;
                float spread = 6.15f + 6.25f * H(seed, 7740);
                float cross = lateral / spread;
                float front = 1.24f + 1.37f * H(seed, 7741)
                            + 1.52f * cross * cross
                            + .63f * Field(q / 3.4f, seed + 7718);
                float length = Max(3.4f, Min(15, run * (.19f + .07f * H(seed, 7742))));
                float side = 1 - Ease(.71f, 1.02f, cross);
                float end = Ease(front - .57f, front + .67f, along);
                float tail = 1 - Ease(front + length * .49f, front + length, along);
                float lobe = side * end * tail;
                if (lobe <= .001f) continue;

                float blocks = TongueBlocks(q, along, seed);
                float lip = (1.21f + .73f * H(seed, 7743)) *
                    (1 - Ease(.24f, 3.05f, Abs(along - front - .83f)));
                float mass = .38f + blocks + .12f * Noise(q / 3.6f, along / 3.4f,
                                                           seed + 7720);
                tongue = Max(tongue, lobe * Max(lip, mass));
                debris = Max(debris, lobe);
            }

            float lower = Ease(.005f, .085f, t);
            float upper = 1 - Ease(.94f, 1, t);
            float relief = .48f * ConeDeposit(s, cuts, t)
                         + lower * upper * (bank - hollow + FanRelief(s, t))
                         + tongue + ribHeight * (1 - Ease(.94f, 1, t));
            return relief;
        }

        // s is a section. height,run are fan dimensions, m.
        // t is uphill fraction. far selects the coarse survey.
        static float FanShape(Station s, Drain[] cuts, float height, float run,
                              float t, bool far, out float debris, out float scar) =>
            FanShape(s, cuts, height, run, t, far, out debris, out scar, out _);

        // s is a measured section. cuts supplies the drainage mouths.
        // t is uphill fraction. far selects distant features.
        // debris and scar receive the two local coverage fractions.
        static float TalusRelief(Station s, Drain[] cuts, float t, bool far,
                                 out float debris, out float scar)
        {
            float h = Max(1, .38f * (s.Crest - s.Base));
            return FanShape(s, cuts, h, h / .8f, t, far, out debris, out scar);
        }

        // s is a section. cuts supplies drainage. t is uphill fraction.
        // far selects the distant survey. Result is snow relief, m.
        static float TalusRelief(Station s, Drain[] cuts, float t, bool far) =>
            TalusRelief(s, cuts, t, far, out _, out _);

        // j is an uphill row. height is fan rise, m.
        // Result is the nonuniform fraction of the heel-to-head distance.
        static float FanFraction(int j, float height)
        {
            float toe = Min(.265f, 12.6f / Max(1, height));
            float shoulder = Max(.72f, 1 - 8.5f / Max(1, height));
            if (j <= ToeRows) return toe * j / ToeRows;
            if (j <= ShoulderRow)
                return Mix(toe, shoulder, (float)(j - ToeRows) / (ShoulderRow - ToeRows));
            return Mix(shoulder, 1, (float)(j - ShoulderRow) / (FanRows - ShoulderRow));
        }

        // p is a world position, m. u is chainage, m.
        // fill is shelter fraction. ledge is physical shelf width, m.
        // seed selects a continuous weather field.
        static float Mark(V p, float u, float fill, float ledge, int seed)
        {
            float x = u + .11f * p.X - .07f * p.Z;
            float y = p.Y;
            return .57f * (fill - .5f) + .12f * Min(2, ledge)
                 + .54f * Noise(x / 32, y / 23, seed + 1)
                 + .32f * Noise(x / 12, y / 10, seed + 2)
                 + .19f * Noise(x / 3.7f, y / 3.2f, seed + 3);
        }

        // q is chainage, m. seed selects the coastal weather pattern.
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
        // fine selects close-range frozen spray. p receives the foreshore intervals.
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

        // s is the coastal section. p receives the complete foreshore profile.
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

        // s is a section. cuts is the drainage network.
        // fine selects the existing close-range shoreline details.
        Profile MakeProfile(Station s, Drain[] cuts, bool fine)
        {
            Profile p = new Profile { S = s };
            IceFoot(s, p, fine);
            for (int j = 1; j <= FanRows + 2 * Bands; j++)
                p.Rows.Add(Sample(s.Heel + Y * s.Base, s.Along, 1, true));
            p.Rows.Add(Sample(s.Back + Y * s.Top, s.Along, 2, true));
            return p;
        }

        // p is a section. Result is the wall-toe row index.
        static int WallToe(Profile p) => FootRows + FanRows;

        // p is a section. Result is the front crest row index.
        static int WallHead(Profile p) => WallToe(p) + 2 * Bands;

        // n is a shared sample. point is its designed position, m.
        // mark is its retention value. hold fixes its fitted position.
        static void SetSample(Node n, V point, float mark, bool hold)
        {
            n.Point = point;
            n.Home = point.Y;
            n.Mark = mark;
            n.Fixed = hold;
        }

        // s is a northern mainland section. Result is regional excavation, m.
        static float NorthernCarving(Station s)
        {
            if (s.Region != 4103) return 0;
            float q = s.Along;

            // at is chainage, m. left,right are unequal basin half-widths, m.
            float Basin(float at, float left, float right)
            {
                float x = q - at;
                return 1 - Ease(.12f, 1, Abs(x) / (x < 0 ? left : right));
            }

            return 6 * Basin(706, 144, 113) + 9 * Basin(1853, 152, 129)
                 - 27 * Basin(347, 106, 83) - 32 * Basin(1518, 94, 121);
        }

        // x is chart easting, m. Result is northern front-wall elevation, m.
        static float NorthFront(float x)
        {
            float saddle = Max(1 - Ease(36, 148, Abs(x - 398)),
                           Max(1 - Ease(51, 169, Abs(x - 858)),
                           Max(1 - Ease(24, 114, Abs(x - 1165)),
                               1 - Ease(68, 189, Abs(x - 1678)))));
            float broad = 5.6f * Field(x / 177, 7810)
                        + 2.1f * Field(x / 47, 7811);
            return Max(55, Min(119, 108 + broad - 43 * saddle));
        }

        // s is a measured section. cuts supplies regional drainage.
        // far selects the distant bed spacing. Result is the dominant local cape.
        static Cape DominantCape(Station s, Drain[] cuts, bool far)
        {
            Cape a = CapeAt(cuts, s.Along, far);
            Cape b = LocalCape(s);
            if (b.Depth <= 0) return a;
            float x = s.Along - b.Centre;
            float weight = 1 - Sat(Abs(x) / (x < 0 ? b.Left : b.Right));
            float ordinary = BlockPlan(a, s.Along - a.Centre, 0);
            return weight * b.Depth + 5 > ordinary ? b : a;
        }

        // profiles are ordered distant sections. loop identifies the island.
        // Round contact heights and the underlying fan grades together.
        static void RoundFans(List<Profile> profiles, bool loop)
        {
            int count = profiles.Count - (loop ? 1 : 0);
            if (count < 4) return;

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                Station s = p.S;
                float x = s.Edge.X + 225;
                float broad = s.Region == 4103 ?
                    Ease(429, 482, x) * (1 - Ease(620, 677, x)) : 0;

                int left = i > 0 ? i - 1 : loop ? count - 1 : i;
                int right = i + 1 < count ? i + 1 : loop ? 0 : i;
                float pitch = Max(V.Distance(s.Edge, profiles[left].S.Edge),
                                  V.Distance(s.Edge, profiles[right].S.Edge));
                p.S.Pitch = pitch;

                float radius = Max(21, 3.1f * pitch) + 28 * broad;
                float sumH = p.FanHeight;
                float sumG = p.FanGrade;
                float sum = 1;

                for (int side = -1; side <= 1; side += 2)
                {
                    int previous = i;
                    float distance = 0;
                    for (int k = 1; k < count; k++)
                    {
                        int j = i + side * k;
                        if (!loop && (j < 0 || j >= count)) break;
                        j = (j + count) % count;
                        Profile other = profiles[j];
                        distance += V.Distance(profiles[previous].S.Edge, other.S.Edge);
                        if (distance >= radius) break;

                        float w = 1 - Ease(.08f, 1, distance / radius);
                        sumH += w * other.FanHeight;
                        sumG += w * other.FanGrade;
                        sum += w;
                        previous = j;
                    }
                }

                float blend = .75f + .23f * broad;
                p.RoundedHeight = Mix(p.FanHeight, sumH / sum, blend);
                p.RoundedGrade = Mix(p.FanGrade, sumG / sum, .94f + .05f * broad);
            }
        }

        // p is a measured profile. cuts supplies the drainage network.
        // low is the fraction of a rock nose descending to the water.
        // distant selects the coarse wall survey. ledgeClimate is snow supply.
        // survey measures the fan contact without creating any wall rows.
        void CarveSection(Profile p, Drain[] cuts, float low,
                          bool distant, float ledgeClimate, bool survey = false)
        {
            Station s = p.S;
            float q = s.Along;
            float north = s.Edge.Z + 396;
            int region = s.Region;
            bool harbour = HarbourStation(s);
            bool island = region == 7109;
            int root = WallToe(p);
            int stride = distant ? 2 : 1;
            int count = Bands / stride;
            float dock = s.DockZone;
            float saddle = harbour ? PierSaddle(north) : 0;

            Cape cape = DominantCape(s, cuts, distant);
            float front = CapeShape(cape, q, 0, out float nose,
                                    out float basalCut, out float mouth, out _);
            CapeShape(cape, q, 1, out _, out _, out _, out float blockNotch);
            float cone = ConeHead(s, cuts);
            float bay = Sat(.54f * (1 - nose) + .27f * cone + .23f * s.Bowl);
            float shelter = Sat(.14f + .65f * bay + .22f * mouth + .15f * s.Bowl);
            s.Nose = nose;
            s.Shelter = shelter;

            Channel(cuts, q, 1, Bands - 1, out _, out float notch, out _, out _);
            float skyline = s.Top + 1.6f + BlockTop(cape, q, nose)
                          - .76f * notch - .74f * blockNotch
                          + 1.45f * Field(q / 68, region + 4501)
                          + .57f * Field(q / 13, region + 4502);

            if (island)
                skyline = 108.2f + BlockTop(cape, q, nose)
                        + 3.7f * Field(q / 131, region + 4503)
                        - .62f * notch - .82f * blockNotch;

            if (region == 4103)
            {
                float x = s.Back.X + 225;
                float regional = NorthFront(x);
                float edge = Ease(0, 80, x) * (1 - Ease(1940, 2000, x));
                skyline = Mix(s.Top, regional + BlockTop(cape, q, nose)
                             - .61f * notch - .63f * blockNotch, edge);
                s.Top = Mix(s.Top, regional + 2.1f, edge);
            }

            if (harbour)
                skyline = Max(Mix(91, 69, saddle),
                          Min(Mix(119, 80, saddle), skyline));
            else skyline = Max(28, Min(122, skyline));

            float h = skyline - s.Base;
            float crown = Min(.105f * s.Run, Max(2.4f, .046f * s.Run));
            float room = Max(.7f, s.Run - crown);
            float fanGrade = .73f + .16f * H(cape.Seed, 7820)
                           + .055f * Field(q / 38, region + 7821);
            float natural = .245f + .23f * bay + .145f * cone
                          + .038f * Field(q / 51, region + 7822);
            float rockHead = (.405f * h - .77f * front)
                           / Max(.67f, 1 / fanGrade - .38f);
            float fanH = Mix(h * Max(.20f, Min(.60f, natural)),
                             Max(.17f * h, rockHead), Ease(.10f, .76f, nose));
            fanH += 2.1f * mouth;
            fanH = Mix(fanH, Min(fanH, 19.4f - s.Base), dock);
            fanH = Mix(fanH, Min(fanH, 2.8f + 1.6f * H(region, 4505)), low);
            fanH = Max(.48f, Min(fanH, Min(.60f * h, room * .56f)));
            if (dock > .999f) fanH = Max(fanH, 13.2f - s.Base);

            if (survey)
            {
                p.FanHeight = fanH;
                p.FanGrade = fanGrade;
                return;
            }

            if (distant && p.RoundedHeight > 0 && !s.Fixed)
            {
                fanH = Max(.48f, Min(p.RoundedHeight, Min(.60f * h, room * .56f)));
                fanGrade = Max(.61f, Min(1.02f, p.RoundedGrade));
            }

            float wallH = h - fanH;
            float reserve = Min(.39f * wallH, room * .54f);
            float fanRun = Max(.19f, Min(fanH / fanGrade, room - reserve));
            float northCut = NorthernCarving(s);
            float available = Max(.04f, room - fanRun);
            float shelterRun = .085f * Ease(.33f, .74f, bay);
            float endD = fanRun + Min(available, wallH * (.54f + .11f * bay + shelterRun)
                         + .24f * northCut + .28f * Max(0, front));
            endD = Min(room, Max(fanRun + Min(available, .27f * wallH), endD));

            p.S = s;
            p.S.Crest = skyline;
            p.FanHeight = fanH;
            p.FanRun = fanRun;
            p.Full = !distant;
            float previousY = s.Base;
            float toeActivity = 0;
            float ribActivity = 0;

            for (int j = 1; j <= FanRows; j++)
            {
                float t = FanFraction(j, fanH);
                float relief = FanShape(s, cuts, fanH, fanRun, t, distant,
                                        out float debris, out float scar, out float wash);
                float scale = Min(1, fanH / 14) * (1 - dock);
                float y = s.Base + fanH * t + relief * scale;
                float separation = Max(.002f, .062f * fanH / FanRows);
                float ceiling = s.Base + fanH - (FanRows - j) * separation;
                y = Min(ceiling, Max(previousY + separation, y));
                if (j == FanRows) y = s.Base + fanH;
                previousY = y;

                Node n = p.Rows[FootRows + j];
                SetSample(n, s.At(fanRun * t, y), 2.8f, true);
                n.Debris = debris * scale;
                n.Scar = scar * scale * (1 - .52f * s.Channel);
                n.Wash = wash * scale * Ease(19, 34, fanH);
                n.Dock = dock;
                n.Gully = j == FanRows ? Max(s.Channel, mouth) : 0;
                n.Region = region;
                n.Height = (y - s.Base) / h;
                n.Shade = shelter;
                n.Nose = nose;
                n.Fan = t;
                toeActivity = Max(toeActivity, n.Debris);
                ribActivity = Max(ribActivity, n.Scar);

                if (j == FanRows)
                {
                    n.Wall = true;
                    n.Ribbon = .85f;
                    n.Halo = 0;
                    n.JointDepth = basalCut;
                }
            }

            // Plain fan interiors release triangles for the toe and head.
            p.ToeStep = distant ? 3 : fanH < 13 || dock > .85f ? 3 :
                        toeActivity > .055f ? 1 : 3;
            p.FanStep = distant ? (island ? 2 : 4) :
                        fanH < 15 ? 4 : fanH < 29 ? 2 : 1;
            p.HeadStep = distant ? 2 : fanH < 14 ? 2 :
                         ribActivity > .08f || s.Channel > .12f ? 1 : 2;

            float[] level = new float[count + 1]; // Contact elevations above heel, m.
            float[] ledge = new float[count]; // Supporting widths, m.
            float[] apron = new float[count]; // Snow-bearing rises, m.
            float[] reach = new float[count]; // Surviving lens fractions.
            float[] gully = new float[count + 1]; // Drainage floor fractions.
            float[] incision = new float[count + 1]; // Channel incision, m.
            float[] fracture = new float[count + 1]; // Local fracture depth, m.
            float[] shape = new float[count + 1]; // Block projection, m.
            float[] minimum = new float[count]; // Mandatory positive advances, m.
            float[] distance = new float[count + 1]; // Ordered effective runs, m.
            float[] target = new float[count + 1]; // Desired effective runs, m.
            float[] ceilingD = new float[count + 1]; // Latest feasible runs, m.

            float fault = BeddingFault(cuts, q);
            float dip = BeddingDip(q, region) + .42f * fault;
            float spacing = 103f / count;
            float spacingMin = Max(.16f, Min(.32f * spacing, h / (count * 1.86f)));
            level[0] = fanH;
            shape[0] = front;
            fracture[0] = basalCut;
            gully[0] = Max(s.Channel, mouth);
            float totalCost = 0;
            float channelNeed = 0;
            float transferred = 0;

            for (int j = 1; j <= count; j++)
            {
                int k = (j - 1) * stride;
                float u = (float)j / count;
                float drift = ContactDrift(q, k, region);
                float offset = (.46f + .43f * (stride - 1)) * R(k, region + 4511);
                if (MajorTerrace(k)) offset += .76f;
                if (MajorTerrace(k + stride)) offset -= .54f;

                bool broad = MajorTerrace(k) || (stride == 2 && MajorTerrace(k + 1));
                float shift = broad ? 0 :
                    .51f * fault * R(k, region + 8710) * (1 - dock);
                float y = 5.4f + j * spacing - s.Base + dip + drift + offset + shift
                        + (h - (108.4f - s.Base)) * Pow(u, 4.7f);
                y = Min(y, h - (count - j) * spacingMin);
                y = Max(fanH, Max(level[j - 1], y));
                if (j == count) y = h;
                if (j < count && y - level[j - 1] < .38f)
                    y = level[j - 1];
                level[j] = y;

                float t = Sat((y - fanH) / Max(.01f, wallH));
                float channel = Channel(cuts, q, t, k, out float cut,
                                        out _, out _, out _);
                shape[j] = CapeShape(cape, q, t, out _, out float crack,
                                     out float chute, out _);
                fracture[j] = crack;
                gully[j] = Max(channel, chute);
                incision[j] = cut;
                float rise = y - level[j - 1];
                if (rise <= .001f) continue;

                float floor = Min(gully[j - 1], gully[j]);
                channelNeed += rise * Ease(.28f, .87f, floor);
                float strength = LedgeStrength(q, k, region, distant);
                float localHeight = (s.Base + y) / Max(1, skyline);
                float highBay = Ease(.37f, .75f, bay) * Ease(.49f, .78f, localHeight);
                float tier = 1 - Ease(.018f, .076f, Abs(t - .735f));
                float shoulder = tier * Ease(.20f, .67f, nose);
                float survivor = 1;

                if (!broad && shoulder < .35f)
                {
                    float shortLens = ShortLedge(q, k, region, crack);
                    float breakup = distant ? .64f : .79f;
                    breakup *= (1 - dock) * (1 - .53f * highBay);
                    survivor = Mix(1, shortLens, breakup);
                    if (shortLens < .025f && dock < .1f && highBay < .35f)
                        survivor *= .36f;
                    transferred += (1 - survivor) * strength * .67f;
                    strength *= survivor;
                }

                if (shoulder > .06f)
                    strength = Max(strength, shoulder *
                        (.84f + .16f * Field(q / 17, cape.Seed + 7856)));

                float supply = .91f + .29f * shelter
                             + .21f * Ease(.48f, .86f, localHeight)
                             - .09f * nose + .12f * ledgeClimate;
                float width = broad ? 3.65f + 2.33f * H(k, region + 7830)
                                    : 1.03f + 1.27f * H(k, region + 7831);
                if (stride == 2) width *= broad ? 1.13f : 1.61f;
                width *= strength * supply;
                width *= 1 + .16f * Field(q / 9.5f, region + 7832 + k);
                width = Max(width, shoulder * 5.85f);
                width = Max(width, highBay * (1.13f + 1.52f * strength) *
                                   (broad ? 1 : .32f + .68f * survivor));

                // A major shelf collects some of the neighbouring failed lenses.
                if (broad)
                {
                    width += Min(1.78f, transferred) * Ease(.15f, .65f, strength);
                    transferred = 0;
                }

                // Secondary fans descend across the broad support shelves.
                float apronFan = 0;
                if (broad || shoulder > .05f)
                {
                    int seed = region + 137 * k;
                    float sector = 27 + 22 * H(seed, 7857);
                    float phase = q / sector + H(seed, 7858);
                    int id = (int)Floor(phase);
                    float dx = Abs(Frac(phase) - .5f - .16f * R(id, seed + 7859));
                    apronFan = (1 - Sat(dx * 4.7f)) * strength;
                    width += 1.51f * apronFan;
                }

                width = Min(6, width);
                float grade = broad ? .70f + .15f * H(k, region + 7833)
                                    : .76f + .13f * H(k, region + 7834);
                float lip = .22f * Field(q / 5.7f, region + 7835 + k);
                float snowRise = Max(0, grade * width + lip * strength + .26f * apronFan);
                snowRise = Min(rise * (.78f + .11f * highBay), snowRise);
                width = Min(width, Max(.01f, snowRise) / .52f);
                if (width < .27f || snowRise < .13f) width = snowRise = 0;

                ledge[j - 1] = width;
                apron[j - 1] = snowRise;
                reach[j - 1] = Max(strength, Max(shoulder, .74f * highBay * survivor));
                totalCost += width;
            }

            // Continuous couloirs reserve a larger part of the available run.
            float channelShare = channelNeed / Max(.01f, wallH);
            float gullyRun = wallH * Mix(.57f, .99f, Ease(.18f, .85f, channelShare));
            endD = Min(room, Max(endD, fanRun + gullyRun));
            float budget = endD - fanRun;
            float rockReserve = Min(.145f * wallH, .35f * budget);
            float ledgeScale = Min(1, Max(0, budget - rockReserve) / Max(.001f, totalCost));
            float mandatory = 0;
            float accumulated = 0;
            float rockHeight = wallH;

            for (int j = 0; j < count; j++)
            {
                ledge[j] *= ledgeScale;
                apron[j] *= ledgeScale;
                accumulated += ledge[j];
                rockHeight -= apron[j];
                float rise = level[j + 1] - level[j];
                float floor = Min(gully[j], gully[j + 1]);
                float ordinary = .068f * Max(0, rise - apron[j]) + ledge[j];
                minimum[j] = Max(ordinary, .965f * rise * Ease(.38f, .88f, floor));
                mandatory += minimum[j];
            }

            if (mandatory > budget)
            {
                float compression = budget / Max(.001f, mandatory);
                for (int j = 0; j < count; j++)
                {
                    minimum[j] *= compression;
                    ledge[j] *= compression;
                    apron[j] *= compression;
                }
                accumulated *= compression;
                rockHeight = wallH;
                for (int j = 0; j < count; j++) rockHeight -= apron[j];
            }

            float rockRun = Max(.025f, (budget - accumulated) / Max(.01f, rockHeight));
            float walked = fanRun;
            distance[0] = target[0] = fanRun;
            for (int j = 1; j <= count; j++)
            {
                int k = (j - 1) * stride;
                float rise = level[j] - level[j - 1];
                if (rise <= .001f)
                {
                    target[j] = target[j - 1];
                    continue;
                }

                float t = Sat((level[j] - fanH) / Max(.01f, wallH));
                walked += (rise - apron[j - 1]) * rockRun + ledge[j - 1];
                float line = Mix(shape[0], shape[count], t);
                float block = line - shape[j];
                float bedRoughness = .29f * Field(q / 5.7f, region + 7840 + k);
                float setback = 2.8f * nose * (Ease(.68f, .755f, t) - t);
                float wall = walked + block * (.77f + .18f * nose) + setback
                           + Sin(PI * t) * (bedRoughness + .72f * incision[j]);
                float floor = fanRun + budget * t
                            + .085f * Min(budget, wallH) * Sin(PI * t);
                float blend = Ease(.18f, .86f, gully[j]);
                target[j] = Mix(wall, floor, blend);
            }

            ceilingD[count] = endD;
            for (int j = count - 1; j >= 0; j--)
                ceilingD[j] = ceilingD[j + 1] - minimum[j];

            for (int j = 1; j <= count; j++)
            {
                if (level[j] == level[j - 1])
                {
                    distance[j] = distance[j - 1];
                    continue;
                }
                float lower = distance[j - 1] + minimum[j - 1];
                distance[j] = Max(lower, Min(ceilingD[j], target[j]));
                distance[j] = Min(endD, distance[j]);
            }
            distance[count] = endD;

            for (int j = 0; j < count; j++)
            {
                int k = j * stride;
                int row = root + 2 * k;
                float y0 = level[j], y2 = level[j + 1];
                float d0 = distance[j], d2 = distance[j + 1];
                float rise = y2 - y0;
                Node foot = p.Rows[row];

                if (rise <= .001f || d2 - d0 <= .0001f)
                {
                    for (int m = 1; m <= 2 * stride; m++)
                        p.Rows[row + m] = foot;
                    for (int m = 0; m < stride; m++)
                    {
                        p.Face[k + m] = 0;
                        p.Cover[k + m] = 1;
                    }
                    continue;
                }

                float t0 = (y0 - fanH) / wallH;
                float t2 = (y2 - fanH) / wallH;
                float tMid = .5f * (t0 + t2);
                float middle = Channel(cuts, q, tMid, k, out _, out _, out _, out _);
                CapeShape(cape, q, tMid, out _, out float crackMid,
                          out float shaft, out _);
                middle = Max(middle, shaft);

                float floor = Ease(.20f, .82f, middle);
                float snowH = Min(.86f * rise, apron[j]);
                float width = Min(ledge[j], (d2 - d0) * .935f);
                bool shelf = snowH > .075f && width > .12f;
                float y1 = shelf ? y2 - snowH : y2;
                float d1 = shelf ? d2 - width : d2;

                if (floor > .08f)
                {
                    y1 = Mix(y1, (y0 + y2) * .5f, floor);
                    d1 = Mix(d1, (d0 + d2) * .5f, floor);
                    shelf = true;
                }

                if (shelf)
                {
                    float gap = Min(.035f, .17f * (d2 - d0));
                    float verticalGap = Min(.05f, .16f * rise);
                    d1 = Max(d0 + gap, Min(d2 - gap, d1));
                    y1 = Max(y0 + verticalGap, Min(y2 - verticalGap, y1));
                }

                float fill = Sat(.34f + .47f * shelter + .19f * reach[j] - .13f * nose);
                float strength = shelf ? Sat((.32f + .82f * reach[j]) *
                    Ease(.09f, .94f, d2 - d1)) : 0;

                // n is a contact. d,y are effective run and relative elevation, m.
                // g,ribbon are channel and ledge fractions. depth is joint depth, m.
                void Put(Node n, float d, float y, float g, float ribbon, float depth)
                {
                    V point = s.At(d, s.Base + y);
                    SetSample(n, point, Mark(point, q, fill, 0, region + 7850), true);
                    n.Height = Sat(y / h);
                    n.Shade = shelter;
                    n.Nose = nose;
                    n.Region = region;
                    n.Wall = true;
                    n.Gully = g;
                    n.Ribbon = ribbon;
                    n.JointDepth = depth;
                    n.Halo = g > .45f || ribbon > .47f ? 0 : 20;
                    n.Dock = dock;
                }

                for (int m = 1; m < 2 * stride - 1; m++)
                    p.Rows[row + m] = foot;

                int lipRow = row + 2 * stride - 1;
                int topRow = row + 2 * stride;
                Node lipNode = p.Rows[lipRow];
                Node topNode = p.Rows[topRow];
                if (shelf)
                {
                    float ragged = .13f * Field(q / 5.1f, region + 7851 + k);
                    Put(lipNode, d1, y1, middle, Sat(strength + ragged), crackMid);
                    Put(topNode, d2, y2, gully[j + 1],
                        Sat(strength + .16f * Field(q / 7.3f, region + 7852 + k)),
                        fracture[j + 1]);

                    float overhang = Ease(.8f, 3.7f, d2 - d1) * (1 - middle);
                    foot.Under = Max(foot.Under, overhang);
                }
                else
                {
                    Put(topNode, d2, y2, gully[j + 1], 0, fracture[j + 1]);
                    p.Rows[lipRow] = topNode;
                }

                for (int m = 0; m < stride; m++)
                {
                    p.Face[k + m] = (y1 - y0) / stride;
                    p.Cover[k + m] = fill;
                }
            }

            float backY = island ? 108.6f + 1.15f * Field(q / 138, region + 4570)
                                 : s.Top;
            Node rear = p.Rows[WallHead(p) + 1];
            SetSample(rear, s.Back + Y * backY, 2.8f, true);
            rear.Region = region;
            rear.Height = 1;
            rear.Shade = shelter;
            p.S.Top = backY;
        }

        // p is a measured profile. cuts supplies drainage. far selects survey.
        // Keep the fractured plans on the original ordered guide rays.
        static void ShapeRockFront(Profile p, Drain[] cuts, bool far)
        {
            int root = WallToe(p), head = WallHead(p);
            Station s = p.S;
            V ray = s.Back - s.Heel;
            float norm = Max(.001f, ray.LengthSquared());
            float prior = 0;
            Node previous = p.Rows[root];
            for (int j = root; j <= head; j++)
            {
                Node n = p.Rows[j];
                if (j > root && ReferenceEquals(n, previous)) continue;
                float d = V.Dot(n.Point - s.Heel, ray) * s.Run / norm;
                if (j > root && d <= prior)
                {
                    d = Min(s.Run - .001f, prior + .001f);
                    n.Point = s.At(d, n.Point.Y);
                }
                previous = n;
                prior = d;
            }
        }

        // p is a terminal or neighbouring profile. weight is the canonical fraction.
        // cuts is the original mainland drainage network.
        void CommonEnd(Profile p, float weight, Drain[] cuts)
        {
            if (weight <= 0) return;
            bool exact = weight >= .999999f;
            Station s = p.S;
            Station common = s;
            common.Fixed = true;
            common.Base = 1.82f;
            common.Dock = 0;
            common.DockZone = 0;
            common.Pitch = 0;

            if (V.DistanceSquared(s.Back, P(0,980)) < .001f)
            {
                common.Region = 1301;
                common.Along = 0;
                common.Run = Max(3, V.Distance(common.Heel, common.Back) * .91f);
                common.Seed = 1301;
                common.Drainage = 0;
                common.Catchment = 34;
                common.Channel = common.Incision = common.Bowl = 0;
                common.Top = 60;
                cuts = Drainages(1, 1301, false);
            }

            Profile model = new Profile { S = common };
            for (int j = 0; j <= FootRows + FanRows + 2 * Bands + 1; j++)
                model.Rows.Add(Sample(common.Heel + Y * common.Base, common.Along, 1, true));
            CarveSection(model, cuts, 0, false, 0);
            ShapeRockFront(model, cuts, false);

            int root = WallToe(p), head = WallHead(p);

            // j is a foot row. point is its canonical position, m.
            // mark is the canonical retention value.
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

            if (exact)
            {
                for (int j = FootRows + 1; j <= head + 1; j++)
                    p.Rows[j] = model.Rows[j];
                p.S = model.S;
                p.S.Base = common.Base;
                p.S.Fixed = true;
                p.FanHeight = model.FanHeight;
                p.FanRun = model.FanRun;
            }
            else
            {
                Node[] old = p.Rows.ToArray();
                for (int j = FootRows + 1; j <= head + 1; j++)
                {
                    Node a = old[j], b = model.Rows[j];
                    if (j > FootRows + 1 && ReferenceEquals(a, old[j - 1]) &&
                        ReferenceEquals(b, model.Rows[j - 1]))
                    {
                        p.Rows[j] = p.Rows[j - 1];
                        continue;
                    }

                    Node n = Sample(V.Lerp(a.Point, b.Point, weight), s.Along,
                                    Mix(a.Mark, b.Mark, weight), true);
                    n.Gully = Mix(a.Gully, b.Gully, weight);
                    n.Ribbon = Mix(a.Ribbon, b.Ribbon, weight);
                    n.Height = Mix(a.Height, b.Height, weight);
                    n.Shade = Mix(a.Shade, b.Shade, weight);
                    n.Nose = Mix(a.Nose, b.Nose, weight);
                    n.Halo = Mix(a.Halo, b.Halo, weight);
                    n.Debris = distant ? 0 : Mix(a.Debris, b.Debris, weight);
                    n.Scar = Mix(a.Scar, b.Scar, weight);
                    n.JointDepth = Mix(a.JointDepth, b.JointDepth, weight);
                    n.Under = Mix(a.Under, b.Under, weight);
                    n.Fan = Mix(a.Fan, b.Fan, weight);
                    n.Wash = distant ? 0 : Mix(a.Wash, b.Wash, weight);
                    n.Dock = Mix(a.Dock, b.Dock, weight);
                    n.Wall = a.Wall || b.Wall;
                    n.Region = s.Region;
                    p.Rows[j] = n;
                }
            }

            p.FanStep = p.ToeStep = p.HeadStep = 1;
            for (int k = 0; k < Bands; k++)
            {
                p.Face[k] = exact ? model.Face[k] : Mix(p.Face[k], model.Face[k], weight);
                p.Cover[k] = exact ? model.Cover[k] : Mix(p.Cover[k], model.Cover[k], weight);
            }
            p.S.Crest = p.Rows[head].Point.Y;
            p.Full = true;
            if (!exact) return;

            for (int j = 0; j <= head + 1; j++)
            {
                Node n = p.Rows[j];
                if (j > 0 && ReferenceEquals(n, p.Rows[j - 1])) continue;
                n.Canon = true;
                n.Lower = n.Upper = n.Point.Y;
                n.Wash = 0;
                if (distant) n.Debris = 0;
                if (j <= 3)
                {
                    n.Joint = Wet;
                    n.Mark = -2;
                }
                else if (j <= root || j == head + 1)
                {
                    n.Joint = Snow;
                    n.Mark = 2.8f;
                }
                else
                {
                    int k = (j - root - 1) / 2;
                    Node previous = p.Rows[j - 1];
                    float horizontal = V.Distance(Flat(n.Point), Flat(previous.Point));
                    float rise = n.Point.Y - previous.Point.Y;
                    float up = horizontal / Max(.0001f, Sqrt(horizontal * horizontal + rise * rise));
                    string stone = Substrate(k, common.Region);
                    float weather = -.16f + 1.01f * Ease(.48f, .93f, n.Height)
                                  + .49f * n.Shade + .74f * n.Gully
                                  + .29f * n.Ribbon + .12f * n.JointDepth
                                  - .43f * n.Under;
                    n.Mark = weather;
                    bool shelf = up > .84f && n.Ribbon > .35f;
                    bool chute = up > .84f && Min(n.Gully, previous.Gully) > .67f;
                    n.Joint = shelf || chute ? Snow :
                        Frost(stone, weather >= 1 ? 2 : weather >= 0 ? 1 : 0);
                    if (n.Joint == Snow) n.Mark = 2.6f;
                }
            }
        }

        // a,b are adjacent sections. Result checks the available plan diagonals.
        static bool OrderedStrip(Profile a, Profile b)
        {
            int last = WallHead(a) + 1;
            for (int j = FootRows; j < last; j++)
            {
                V p = a.Rows[j].Point, q = b.Rows[j].Point;
                V r = b.Rows[j + 1].Point, s = a.Rows[j + 1].Point;
                bool left = p == s, right = q == r;
                if (left && right) continue;
                if (left)
                {
                    if (Plan(p, q, r) <= 1e-8) return false;
                }
                else if (right)
                {
                    if (Plan(p, q, s) <= 1e-8) return false;
                }
                else
                {
                    double ac = Math.Min(Plan(p, q, r), Plan(p, r, s));
                    double bd = Math.Min(Plan(p, q, s), Plan(q, r, s));
                    if (Math.Max(ac, bd) <= 1e-8) return false;
                }
            }
            return true;
        }

        // profiles is a connected coast. loop selects a cyclic island.
        // Consolidate coincident contacts without averaging the fractured plans.
        static void RoundCoast(List<Profile> profiles, bool loop)
        {
            int count = profiles.Count - (loop ? 1 : 0);
            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                if (p.S.Fixed) continue;
                int head = WallHead(p);
                for (int j = FootRows + 1; j <= head; j++)
                {
                    Node a = p.Rows[j - 1], b = p.Rows[j];
                    if (!ReferenceEquals(a, b) && a.Point == b.Point) p.Rows[j] = a;
                }
            }
        }

        // p is a completed section. Record bounded vertical fitting intervals.
        static void PrepareTalus(Profile p)
        {
            int root = WallToe(p), head = WallHead(p);
            for (int j = root + 1; j <= head; j++)
            {
                Node a = p.Rows[j - 1], b = p.Rows[j];
                if (a.Point == b.Point) p.Rows[j] = a;
            }
            if (p.S.Fixed) return;

            for (int j = FootRows + 1; j < head; j++)
            {
                Node n = p.Rows[j];
                if (ReferenceEquals(n, p.Rows[j - 1])) continue;
                if (j > root && n.Gully < .39f && n.Ribbon < .39f) continue;
                int k = j + 1;
                while (k <= head && ReferenceEquals(n, p.Rows[k])) k++;
                if (k > head) continue;
                float below = Max(0, n.Point.Y - p.Rows[j - 1].Point.Y);
                float above = Max(0, p.Rows[k].Point.Y - n.Point.Y);
                float travel = j <= root ? .29f : n.Gully > .42f ? .88f : .39f;
                if (n.Debris > .2f) travel = .13f;
                n.Lower = n.Point.Y - Min(travel, .34f * below);
                n.Upper = n.Point.Y + Min(travel, .34f * above);
            }
        }

        // f is a fan or supported shelf triangle.
        // grade is maximum permitted rise per horizontal metre.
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

            // n is a fitted node. d is the derivative of grade with elevation.
            double Free(Node n, double d)
            {
                if (n.Upper <= n.Lower || n.Canon) return 0;
                if (d > 0 && n.Point.Y <= n.Lower + .00001f) return 0;
                if (d < 0 && n.Point.Y >= n.Upper - .00001f) return 0;
                return d;
            }

            double da = Free(a, (gx * ax + gz * az) / slope);
            double db = Free(b, (gx * bx + gz * bz) / slope);
            double dc = Free(c, (gx * cx + gz * cz) / slope);
            double norm = da * da + db * db + dc * dc;
            if (norm < 1e-14) return 0;
            double move = .76 * (slope - grade) / norm;
            double largest = Math.Max(Math.Abs(da), Math.Max(Math.Abs(db), Math.Abs(dc)));
            move = Math.Min(move, .23 / Math.Max(.000001, largest));

            // n is a fitted node. d is its grade derivative.
            void Move(Node n, double d)
            {
                if (d != 0)
                    n.Point.Y = Max(n.Lower, Min(n.Upper, n.Point.Y - (float)(move * d)));
            }

            Move(a, da);
            Move(b, db);
            Move(c, dc);
            return (float)(slope - grade);
        }

        // Fit genuine snow supports while retaining avalanche relief.
        void FinishTalus()
        {
            List<Facet> fit = new List<Facet>();
            foreach (Facet f in terrain)
            {
                if (f.Kind == 3 ||
                    ((f.Kind == 4 || f.Kind == 5) &&
                     Min(f.A.Gully, Min(f.B.Gully, f.C.Gully)) > .42f) ||
                    (f.Kind == 5 && f.A.Ribbon + f.B.Ribbon + f.C.Ribbon > 1.45f))
                {
                    float grade = f.Kind == 3 ? 2.14f : 1.23f;
                    if (Grade(f.A.Point, f.B.Point, f.C.Point) > grade * .95f)
                        fit.Add(f);
                }
            }

            for (int pass = 0; pass < 5; pass++)
            {
                float error = 0;
                for (int j = 0; j < fit.Count; j++)
                {
                    Facet f = fit[(pass & 1) == 0 ? j : fit.Count - 1 - j];
                    float grade = f.Kind == 3 ? 2.14f : 1.23f;
                    error = Max(error, SettleTalus(f, grade));
                }
                if (error < .001f) break;
            }
        }

        // p is a section. height is world elevation, m. row is a monotone cursor.
        // arc receives interpolated texture distance, m.
        // Result is the intersection of the section with a horizontal plane.
        static V AtHeight(Profile p, float height, ref int row, out float arc)
        {
            int head = WallHead(p);
            while (row < head && p.Rows[row + 1].Point.Y <= height) row++;
            Node a = p.Rows[row];
            if (row == head || height <= a.Point.Y)
            {
                arc = a.Arc;
                return Flat(a.Point);
            }
            Node b = p.Rows[row + 1];
            float t = Sat((height - a.Point.Y) / Max(.00001f, b.Point.Y - a.Point.Y));
            arc = Mix(a.Arc, b.Arc, t);
            return Flat(V.Lerp(a.Point, b.Point, t));
        }

        // profiles is the closed island. count excludes its repeated end.
        // Select a persistent, deeply incised chimney for the one UV seam.
        static int ChimneySeam(List<Profile> profiles, int count)
        {
            int root = WallToe(profiles[0]), head = WallHead(profiles[0]);
            int best = 0;
            float score = float.NegativeInfinity;

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                float depth = 0, coverage = 0, total = 0;
                for (int j = root + 1; j <= head; j++)
                {
                    Node a = p.Rows[j - 1], b = p.Rows[j];
                    if (ReferenceEquals(a, b)) continue;
                    float rise = Max(0, b.Point.Y - a.Point.Y);
                    depth += rise * Min(12, .5f * (a.JointDepth + b.JointDepth));
                    coverage += rise * Min(a.Gully, b.Gully);
                    total += rise;
                }
                float value = (depth + 4.2f * coverage) / Max(.1f, total);
                if (value > score)
                {
                    score = value;
                    best = i;
                }
            }
            return best;
        }

        // profiles is a complete reach. loop selects the cyclic survey.
        // Integrate horizontal contours from the chosen start, retaining
        // one coordinate per shared node and both sides of the closing cut.
        static void MeasureWall(List<Profile> profiles, bool loop)
        {
            int count = profiles.Count - (loop ? 1 : 0);
            if (count < 2) return;
            int root = WallToe(profiles[0]), head = WallHead(profiles[0]);
            int start = loop ? ChimneySeam(profiles, count) : 0;
            if (loop) profiles[start].ArcStart = true;
            float reference = loop ? 0 : profiles[0].S.Along;
            float origin = reference;

            for (int step = 0; step < count + (loop ? 1 : 0); step++)
            {
                int i = (start + step) % count;
                bool closing = loop && step == count;
                Profile p = profiles[i];
                Profile l = profiles[i > 0 ? i - 1 : loop ? count - 1 : 0];
                Profile r = profiles[i + 1 < count ? i + 1 : loop ? 0 : i];
                int left = FootRows, right = FootRows;
                float span = V.Distance(p.S.Edge, l.S.Edge);
                if (step > 0)
                {
                    int a = root, b = root;
                    float y = .68f * Min(l.S.Crest, p.S.Crest);
                    V u = AtHeight(l, y, ref a, out _);
                    V v = AtHeight(p, y, ref b, out _);
                    reference += Max(.35f * span, V.Distance(u, v));
                }

                V inland = Unit(p.S.Back - p.S.Heel, -X);
                float priorArc = reference;
                Node prior = null;

                for (int j = FootRows; j <= head; j++)
                {
                    Node n = p.Rows[j];
                    if (j > FootRows && ReferenceEquals(n, p.Rows[j - 1])) continue;
                    V centre = Flat(n.Point);
                    V before = AtHeight(l, n.Point.Y, ref left, out float previousArc);
                    V after = AtHeight(r, n.Point.Y, ref right, out _);
                    float distance = V.Distance(before, centre);
                    float arc = reference;

                    if (step > 0)
                    {
                        float accumulated = previousArc + distance;
                        float error = accumulated - reference;
                        arc += Max(-11, Min(11, error * .946f));
                        if (prior != null)
                        {
                            float dy = Abs(n.Point.Y - prior.Point.Y);
                            float limit = .37f + .83f * dy;
                            arc = Max(priorArc - limit, Min(priorArc + limit, arc));
                        }
                    }

                    prior = n;
                    priorArc = arc;
                    if (closing)
                    {
                        n.SplitArc = true;
                        n.ReturnArc = arc;
                        continue;
                    }

                    n.Arc = arc;
                    if (!n.Wall || n.Canon) continue;
                    V first = Unit(centre - before, V.Zero);
                    V second = Unit(after - centre, V.Zero);
                    float bend = V.Dot(first - second, inland);
                    float inset = V.Dot(centre - .5f * (before + after), inland);
                    n.Shelter = Max(-1, Min(1, .58f * bend + .21f * inset));
                }

                Node rear = p.Rows[head + 1];
                if (closing)
                {
                    rear.SplitArc = true;
                    rear.ReturnArc = p.Rows[head].ReturnArc;
                }
                else rear.Arc = p.Rows[head].Arc;
            }

            if (loop) return;

            // Both independently built reaches use the same terminal phase.
            // Distribute the difference over the full reach.
            Profile last = profiles[count - 1];
            bool north = profiles[0].S.Region == 4103;
            float targetStart = north ? -reference : origin;
            float targetEnd = north ? 0 : last.S.Along;
            float spanArc = Max(.01f, reference - origin);
            float ratio = (targetEnd - targetStart) / spanArc;

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                for (int j = FootRows; j <= head + 1; j++)
                {
                    Node n = p.Rows[j];
                    if (j > FootRows && ReferenceEquals(n, p.Rows[j - 1])) continue;
                    float arc = targetStart + (n.Arc - origin) * ratio;
                    if (i == 0) arc = targetStart;
                    if (i == count - 1) arc = targetEnd;
                    n.Arc = arc;
                }
            }
        }

        // profiles is a connected reach. cuts supplies its drainage network.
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

                        Cape c = DominantCape(s, cuts, false);
                        float front = CapeShape(c, s.Along, .10f, out float nose,
                                                out _, out _, out _);
                        float score = front + 6 * nose - 7 * ConeHead(s, cuts);
                        if (score > best)
                        {
                            best = score;
                            at = s.Along;
                        }
                    }
                    if (best > 3) low.Add(at);
                }
            }

            if (distant)
            {
                for (int i = 0; i < count; i++)
                    CarveSection(profiles[i], cuts, 0, true, ledgeClimate, true);
                RoundFans(profiles, loop);
            }

            for (int i = 0; i < count; i++)
            {
                Profile p = profiles[i];
                bool terminal = !loop && (i == 0 || i == count - 1);
                p.S.Fixed = terminal;
                float descent = 0;
                foreach (float at in low)
                    descent = Max(descent, 1 - Ease(3.8f, 17.5f, Abs(p.S.Along - at)));

                CarveSection(p, cuts, descent, distant, ledgeClimate);
                ShapeRockFront(p, cuts, distant);

                if (!loop)
                {
                    float distance = Min(p.S.Along - start, end - p.S.Along);
                    float weight = 1 - Ease(1.3f, 18, distance);
                    if (!terminal) weight = Min(.995f, weight);
                    if (weight > .002f) CommonEnd(p, weight, cuts);
                }
            }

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
                    SetSample(p.Rows[WallHead(p) + 1], back + Y * p.S.Top, 2.8f, true);
                }
            }
            MeasureWall(profiles, loop);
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

        // k is a bed number. region is a geology seed.
        static string Substrate(int k, int region) =>
            k == 4 || k == 13 || Steps[k] >= 3.7f || H(k, region) < .19f
                ? Rock : Shale;

        // a,b are vertices of a potential common section.
        static string JointMaterial(Node a, Node b)
        {
            if (a.Joint == null || b.Joint == null) return null;
            return a.Point.Y > b.Point.Y ? a.Joint : b.Joint;
        }

        // a,b,c are shared samples. stone is the substrate.
        // kind selects terrain region. layer is the geological interval.
        // fit enables bounded slope fitting.
        void Face(Node a, Node b, Node c, string stone, int kind, int layer, bool fit)
        {
            if (ReferenceEquals(a, b) || ReferenceEquals(b, c) || ReferenceEquals(c, a))
                return;
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-13f) return;
            if (kind >= 3 && Plan(a.Point, b.Point, c.Point) < 0)
                (b, c) = (c, b);

            string joint = kind < 7 ? JointMaterial(a, b) ?? JointMaterial(b, c)
                                      ?? JointMaterial(c, a) : null;
            terrain.Add(new Facet
            {
                A = a, B = b, C = c, Stone = stone, Kind = kind,
                Layer = layer, Fit = fit, Joint = joint
            });
        }

        // a,b,c,d are shared grid corners in outward order.
        // stone is the substrate. kind is the terrain class.
        // layer is the bed number. fit selects grade-aware triangulation.
        void CellFaces(Node a, Node b, Node c, Node d,
                       string stone, int kind, int layer, bool fit)
        {
            V p = a.Point, q = b.Point, r = c.Point, s = d.Point;
            if (p == s && q == r) return;
            if (p == s)
            {
                Face(a, b, c, stone, kind, layer, fit);
                return;
            }
            if (q == r)
            {
                Face(a, b, d, stone, kind, layer, fit);
                return;
            }

            double ac = Math.Min(Plan(p, q, r), Plan(p, r, s));
            double bd = Math.Min(Plan(p, q, s), Plan(q, r, s));
            bool first;
            if (kind == 0 && Max(Abs((float)ac), Abs((float)bd)) < .000001f)
                first = V.DistanceSquared(p, r) <= V.DistanceSquared(q, s);
            else if (ac <= 1e-8 || bd <= 1e-8)
                first = ac > bd;
            else if (fit)
            {
                float ga = Max(Grade(p, q, r), Grade(p, r, s));
                float gb = Max(Grade(p, q, s), Grade(q, r, s));
                first = ga + .009f * (V.Distance(p, r) - V.Distance(q, s)) <= gb;
            }
            else first = V.DistanceSquared(p, r) <= V.DistanceSquared(q, s);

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

        // p is a profile. row is its current uphill fan interval.
        // Result is the next retained interval, including each transition row.
        static int NextFan(Profile p, int row)
        {
            if (row < ToeRows) return Math.Min(ToeRows, row + p.ToeStep);
            if (row < ShoulderRow) return Math.Min(ShoulderRow, row + p.FanStep);
            return Math.Min(FanRows, row + p.HeadStep);
        }

        // a,b are neighbouring profiles. region is their geological province.
        void WallSpan(Profile a, Profile b, int region)
        {
            int first = terrain.Count;
            int toe = WallToe(a), head = WallHead(a);
            int left = 0, right = 0;
            while (left < FanRows || right < FanRows)
            {
                int l = NextFan(a, left);
                int r = NextFan(b, right);
                Node p = a.Rows[FootRows + left], q = b.Rows[FootRows + right];
                Node s = a.Rows[FootRows + l], t = b.Rows[FootRows + r];

                if (l == r && l > left && r > right)
                {
                    CellFaces(p, q, t, s, Shale, 3, -1, true);
                    left = l;
                    right = r;
                }
                else if (left < FanRows && (right == FanRows || l < r))
                {
                    Face(p, q, s, Shale, 3, -1, true);
                    left = l;
                }
                else
                {
                    Face(p, q, t, Shale, 3, -1, true);
                    right = r;
                }
            }

            for (int j = toe; j < head; j++)
            {
                int relative = j - toe;
                int bed = relative / 2;
                int kind = (relative & 1) == 0 ? 4 : 5;
                Node p = a.Rows[j], q = b.Rows[j];
                Node r = b.Rows[j + 1], s = a.Rows[j + 1];
                if (ReferenceEquals(p, s) && ReferenceEquals(q, r)) continue;
                CellFaces(p, q, r, s, Substrate(bed, region), kind, bed, true);
            }
            CellFaces(a.Rows[head], b.Rows[head], b.Rows[head + 1],
                      a.Rows[head + 1], Rock, 6, -1, true);

            // The closing span uses the second side of the same geometric nodes.
            if (b.ArcStart)
                for (int i = first; i < terrain.Count; i++)
                    terrain[i].ReturnSide = true;
        }

        // cuts is a drainage network. q is chainage, m.
        // Result is preferred distant horizontal sampling interval, m.
        static float FarSpacing(Drain[] cuts, float q)
        {
            Cape c = CapeAt(cuts, q, true);
            float x = q - c.Centre;
            float nose = Sat(BlockPlan(c, x, 0) / Max(1, c.Depth));
            float channel = Channel(cuts, q, .37f, 0, out float cut,
                                    out _, out _, out _);
            float focus = Max(.75f * nose, Max(channel, Sat(cut / 8)));
            return Mix(8.15f, 4.55f, focus);
        }

        // line is the measured outline. index selects its current guide segment.
        // cuts is the drainage network. far selects the distant survey.
        // density scales normal station spacing. Result is ordered segment fractions.
        static List<float> Stations(Guide[] line, int index, Drain[] cuts,
                                    bool far, float density)
        {
            Guide a = line[index], b = line[index + 1];
            float length = b.Along - a.Along;
            List<float> samples = new List<float>();
            float walked = 0;

            while (walked < length)
            {
                float q = a.Along + walked;
                float t = walked / Max(.001f, length);
                Station s = new Station
                {
                    Edge = V.Lerp(a.Edge, b.Edge, t), Along = q, Region = cuts[0].Seed
                };
                Cape c = DominantCape(s, cuts, far);
                float x = q - c.Centre;
                float mass = Sat(BlockPlan(c, x, 0) / Max(1, c.Depth));
                float channel = Channel(cuts, q, 0, 0, out _, out _, out _, out _);
                float step;
                if (far)
                {
                    step = FarSpacing(cuts, q);
                    if (s.Region == 7109) step *= .87f;
                }
                else
                {
                    float focus = Max(mass, channel);
                    step = Mix(a.Tag == 2 ? 2.48f : 2.16f, 1.36f, focus);
                    float n = s.Edge.Z + 396;
                    if (n >= 275 && n <= 360) step = 1.75f;
                }
                step *= density;
                float next = walked + step;
                if (length - next < .52f * step) next = length;
                samples.Add(Min(length, next));
                walked = next;
            }

            // Insert explicit joint axes and lips.
            if (!far || cuts[0].Seed == 7109)
            {
                List<float> joints = new List<float>();
                float increment = far ? 4.1f : 2.8f;
                int previousSeed = int.MinValue;
                float previousCentre = float.MinValue;
                for (float d = 0; d <= length + increment; d += increment)
                {
                    float position = Min(length, d);
                    float q = a.Along + position;
                    Station s = new Station
                    {
                        Edge = V.Lerp(a.Edge, b.Edge, position / Max(.001f, length)),
                        Along = q, Region = cuts[0].Seed
                    };
                    Cape c = DominantCape(s, cuts, far);
                    if (c.Depth < 15 || (c.Seed == previousSeed &&
                        Abs(c.Centre - previousCentre) < 4)) continue;
                    previousSeed = c.Seed;
                    previousCentre = c.Centre;

                    // at is an absolute survey chainage, m.
                    void Insert(float at)
                    {
                        float local = at - a.Along;
                        if (local > .56f && local < length - .56f) joints.Add(local);
                    }

                    float at = -c.Left + 3.2f + 4.8f * H(c.Seed, 7400);
                    for (int j = 0; j < 18 && at < c.Right - 1; j++)
                    {
                        int seed = c.Seed + 43 * (j + 1);
                        float half = .43f + 1.07f * H(seed, 7404);
                        float axis = c.Centre + at;
                        if (!far || H(seed, 7860) > .56f)
                        {
                            Insert(axis);
                            if (!far)
                            {
                                Insert(axis - Max(.78f, half));
                                Insert(axis + Max(.78f, half));
                            }
                        }
                        at += 4.2f + 9.6f * H(seed, 7407);
                    }

                    float chimney = c.Centre + 8 * R(c.Seed, 7411);
                    Insert(chimney);
                    Insert(chimney - 2.6f);
                    Insert(chimney + 2.6f);
                }

                joints.Sort();
                float spacing = (far ? 1.75f : .66f) * density;
                List<float> merged = new List<float>();
                foreach (float d in joints)
                    if (merged.Count == 0 || d - merged[merged.Count - 1] >= spacing)
                        merged.Add(d);

                foreach (float d in samples)
                {
                    int i = merged.BinarySearch(d);
                    if (i >= 0) continue;
                    i = ~i;
                    if (d == length)
                    {
                        if (i > 0 && d - merged[i - 1] < .49f)
                            merged.RemoveAt(i - 1);
                        merged.Add(length);
                        continue;
                    }
                    float minimum = far ? 2.7f * density : 1.02f * density;
                    if ((i == 0 || d - merged[i - 1] >= minimum) &&
                        (i == merged.Count || merged[i] - d >= minimum))
                        merged.Insert(i, d);
                }
                samples = merged;
            }

            if (samples.Count == 0 || samples[samples.Count - 1] != length)
                samples.Add(length);

            // Move a nearby distant sample onto a drainage mouth where the
            // adjacent intervals can retain adequate horizontal separation.
            if (far)
            {
                for (int j = 0; j + 1 < samples.Count; j++)
                {
                    float at = a.Along + samples[j];
                    int i = FirstDrain(cuts, at - 2.45f);
                    if (i >= cuts.Length || cuts[i].Start > 0) continue;
                    float next = cuts[i].At - a.Along;
                    float before = j == 0 ? 0 : samples[j - 1];
                    if (Abs(next - samples[j]) < 2.45f &&
                        next - before > 1.7f && samples[j + 1] - next > 1.7f)
                        samples[j] = next;
                }
            }

            for (int j = 0; j < samples.Count; j++)
                samples[j] = samples[j] == length ? 1 : samples[j] / length;
            return samples;
        }

        // line is a coastal polyline. region is the survey seed.
        // closed selects a cyclic island. density scales horizontal spacing.
        // rear receives exact shared shoulder vertices for each guide segment.
        void Cliffs(Guide[] line, int region, bool closed, float density,
                    List<Node>[] rear)
        {
            Measure(line, closed);
            Drain[] cuts = Drainages(line[line.Length - 1].Along, region, region != 1301);
            List<Profile> reach = new List<Profile>();
            Profile firstIsland = null;
            Profile previous = null;

            // p is a profile shared by consecutive terrain spans.
            void Add(Profile p)
            {
                reach.Add(p);
                previous = p;
            }

            // Complete the ordered geometry before material subdivision.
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

                List<float> fractions = Stations(line, i, cuts, distant, density);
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

        // a,b,c are world corners, m. Result is rise per horizontal metre.
        static float Grade(V a, V b, V c)
        {
            V n = V.Cross(b - a, c - a);
            return Sqrt(n.X * n.X + n.Z * n.Z) / Max(.000001f, Abs(n.Y));
        }

        // f is an ordered terrain facet. Result is its geometric unit normal.
        static V Geometric(Facet f) =>
            Unit(V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point), Y);

        // f is a finished terrain facet. Result identifies an exposed bed.
        static bool Exposed(Facet f) =>
            (f.Kind == 4 || f.Kind == 5) && !f.Buried;

        // One horizontal unit-distance constraint on three shared U values.
        readonly struct ArcFit
        {
            internal readonly int A, B, C; // Coordinate indices.
            internal readonly float X, Y, Z; // Normalised contour coefficients.
            internal readonly float Length; // Nominal coordinate difference, m.
            internal readonly float Inverse; // Reciprocal free coefficient norm.
            internal readonly int Free; // Movable corner bit mask.

            // a,b,c are shared coordinate indices. axis contains coefficients.
            // length is nominal contour difference, m. free selects movable corners.
            internal ArcFit(int a, int b, int c, V axis, float length, int free)
            {
                A = a;
                B = b;
                C = c;
                X = axis.X;
                Y = axis.Y;
                Z = axis.Z;
                Length = length;
                Free = free;
                float norm = ((free & 1) != 0 ? X * X : 0)
                           + ((free & 2) != 0 ? Y * Y : 0)
                           + ((free & 4) != 0 ? Z * Z : 0);
                Inverse = norm > .00001f ? 1 / norm : 0;
            }

            // values are horizontal texture distances, m.
            // min,max bound the acceptable contour scale.
            internal void Fit(float[] values, float min, float max, float strength)
            {
                float a = values[A];
                float d = Y * (values[B] - a) + Z * (values[C] - a);
                float low = Length * min, high = Length * max;
                if (d >= low && d <= high) return;

                float move = ((d < low ? low : high) - d) * Inverse * strength;
                if ((Free & 1) != 0) values[A] += X * move;
                if ((Free & 2) != 0) values[B] += Y * move;
                if ((Free & 4) != 0) values[C] += Z * move;
            }
        }

        // f is an original fitted facet. cross is its geometric area vector.
        // The elevation terms measure U along the horizontal intersection
        // of the facet, including flanks perpendicular to the survey chain.
        static bool BedProjection(Facet f, V cross)
        {
            float ab = f.B.Point.Y - f.A.Point.Y;
            float ac = f.C.Point.Y - f.A.Point.Y;
            V axis = new V(ab - ac, ac, -ab);
            float norm = axis.LengthSquared();
            float horizontal = cross.X * cross.X + cross.Z * cross.Z;
            if (norm < 1e-10f || horizontal < 1e-12f) return false;

            float inverse = 1 / Sqrt(norm);
            axis *= inverse;
            float length = Sqrt(horizontal) * inverse;

            if (f.Kind == 6)
            {
                float a = ArcOf(f.A, f.ReturnSide);
                float difference = axis.Y * (ArcOf(f.B, f.ReturnSide) - a)
                                 + axis.Z * (ArcOf(f.C, f.ReturnSide) - a);
                if (difference < 0) axis = -axis;
            }

            f.MapAxis = axis;
            f.MapPhase = length;
            return true;
        }

        // n is a shared node. other selects the incoming side of the island cut.
        static float ArcOf(Node n, bool other) =>
            other && n.SplitArc ? n.ReturnArc : n.Arc;

        // Adjust shared horizontal coordinates before any material cuts.
        // Alternating traversal removes a preferred direction along the wall.
        // The first two sweeps favour nominal scale and the later sweeps
        // concentrate on excursions outside the accepted interval.
        void RelaxBedCoordinates()
        {
            int size = serial;
            float[] values = new float[distant ? size * 2 : size];
            foreach (Node n in nodes)
            {
                values[n.Id] = n.Arc;
                if (n.SplitArc) values[n.Id + size] = n.ReturnArc;
            }

            ArcFit[] fits = new ArcFit[terrain.Count];
            int count = 0;

            // n is an original corner. other selects the return coordinate.
            int Index(Node n, bool other) =>
                other && n.SplitArc ? n.Id + size : n.Id;

            foreach (Facet f in terrain)
            {
                if (f.MapPhase <= .00001f) continue;
                if (f.Kind == 3 && f.A.Scar + f.B.Scar + f.C.Scar < .015f &&
                    f.A.Wash + f.B.Wash + f.C.Wash < .015f &&
                    f.Normal.Y >= ConeUp) continue;
                if (f.Kind == 6 && f.Normal.Y >= SnowUp) continue;
                if (f.Kind == 7 && f.Normal.Y > .92f) continue;

                int free = (f.A.Canon ? 0 : 1) | (f.B.Canon ? 0 : 2)
                         | (f.C.Canon ? 0 : 4);
                if (free == 0) continue;

                bool side = f.ReturnSide;
                fits[count++] = new ArcFit(Index(f.A, side), Index(f.B, side),
                    Index(f.C, side), f.MapAxis, f.MapPhase, free);
            }

            for (int pass = 0; pass < 8; pass++)
            {
                float low = pass < 2 ? .86f : ArcMin + .035f;
                float high = pass < 2 ? 1.23f : ArcMax - .045f;
                float strength = pass < 2 ? .61f : .98f;
                if ((pass & 1) == 0)
                {
                    for (int j = 0; j < count; j++)
                        fits[j].Fit(values, low, high, strength);
                }
                else
                {
                    for (int j = count - 1; j >= 0; j--)
                        fits[j].Fit(values, low, high, strength);
                }
            }

            foreach (Node n in nodes)
            {
                n.Arc = values[n.Id];
                n.ReturnArc = n.SplitArc ? values[n.Id + size] : n.Arc;
            }
        }

        // a,b are neighbours. Propagate physical distance to a snow edge, m.
        static void Spread(Node a, Node b)
        {
            if (!a.Wall || !b.Wall || (a.Halo >= 4 && b.Halo >= 4)) return;
            float run = V.Distance(a.Point, b.Point);
            a.Halo = Min(a.Halo, b.Halo + run);
            b.Halo = Min(b.Halo, a.Halo + run);
        }

        // n is a terrain sample. normal is its incident unit normal.
        // w is a bounded face-size weight.
        static void Support(Node n, V normal, float w)
        {
            n.SumUp += normal.Y * w;
            n.Weight += w;
            n.BestUp = Max(n.BestUp, normal.Y);
            n.Wind += (.826f * normal.X - .564f * normal.Z) * w;
        }

        // q and height are alongshore distance and elevation, m.
        // seed selects a regional pattern. Result is signed concentration.
        static float RegionalWeather(float q, float height, int seed)
        {
            float warp = 9.4f * Field(height / 38, seed + 8800);
            float lift = 5.7f * Field(q / 79, seed + 8801);
            float x = q + warp;
            float y = height + lift;
            float broad = Noise(x / 69, y / 36, seed + 8802);
            float secondary = Noise(x / 103, y / 43, seed + 8803);
            float medium = Noise(x / 46, y / 27, seed + 8804);
            return Max(-1, Min(1, 1.49f * broad + .68f * secondary + .39f * medium));
        }

        // Construct a continuous concentration field. Steep faces remain
        // eligible for both frost materials regardless of inclination.
        void Weather()
        {
            foreach (Facet f in terrain)
            {
                V cross = V.Cross(f.B.Point - f.A.Point, f.C.Point - f.A.Point);
                f.Normal = Unit(cross, Y);
                f.Area = .5f * cross.Length();
                if (f.Kind < 3) continue;
                if (Bedrock(f.Stone)) BedProjection(f, cross);
                float w = Min(2.1f, Sqrt(Max(.001f, f.Area)));
                Support(f.A, f.Normal, w);
                Support(f.B, f.Normal, w);
                Support(f.C, f.Normal, w);

                if (distant && f.Kind == 3)
                {
                    V normal = f.Normal * w;
                    f.A.FanSum += normal;
                    f.B.FanSum += normal;
                    f.C.FanSum += normal;
                }
            }

            RelaxBedCoordinates();

            for (int pass = 0; pass < 2; pass++)
            {
                for (int j = 0; j < terrain.Count; j++)
                {
                    Facet f = terrain[pass == 0 ? j : terrain.Count - 1 - j];
                    if (f.Kind != 4 && f.Kind != 5) continue;
                    Spread(f.A, f.B);
                    Spread(f.B, f.C);
                    Spread(f.C, f.A);
                }
            }

            foreach (Node n in nodes)
            {
                if (n.Canon || !n.Wall || n.Weight <= 0) continue;
                float up = n.SumUp / n.Weight;
                float wind = n.Wind / n.Weight;
                float height = n.Point.Y;
                float q = n.U;
                int seed = n.Region;
                float joint = Ease(.35f, 4.7f, n.JointDepth);
                float shelter = Sat(.71f * n.Shade + .45f * Max(0, n.Shelter)
                                  + .51f * joint + .39f * n.Gully);
                float crest = Ease(.60f, .94f, n.Height);
                float steep = 1 - Ease(.17f, .59f, up);
                float windward = Ease(-.17f, .82f, wind);
                float convex = Max(0, -n.Shelter);
                float scour = steep * (.36f + .77f * windward + .69f * convex)
                            * (1 - .84f * joint) * (1 - .78f * n.Gully);

                float offset = 3.7f * Field(height / 23, seed + 8510)
                             + 1.35f * Noise(q / 13, height / 16, seed + 8511);
                float block = Noise((q + offset) / 19, height / 39, seed + 8512);
                float small = Noise((q + offset) / 5.4f, height / 12, seed + 8513);
                float weather = .66f * n.Mark + .62f * block + .29f * small;
                float support = Ease(.18f, .69f, up);
                float background = -.34f + .84f * crest + .93f * shelter
                                 + .70f * support + .65f * n.Shelter
                                 + .82f * joint - 1.23f * scour
                                 - .43f * n.Under + weather;

                float width = .64f + 2.27f * Sat(.57f * shelter + .26f * crest
                                              + .17f * n.Gully);
                float halo = 1 - Ease(.06f, width, n.Halo);
                float plaster = 1.07f + .39f * shelter + .29f * weather
                              - .39f * scour;
                float value = Mix(background, Max(background, plaster), halo * .76f);

                float channel = 2.18f + 2.43f * (n.Gully - .39f)
                              + .19f * weather + .19f * support;
                float lens = 1.57f + 1.29f * n.Ribbon + .36f * support
                           + .17f * weather + .12f * crest;

                if (n.Ribbon > .02f)
                    value = Max(value, Mix(background, lens,
                                Ease(.025f, .44f, n.Ribbon)));
                if (n.Gully > .04f)
                    value = Max(value, Mix(background, channel,
                                Ease(.045f, .37f, n.Gully)));

                float bay = Ease(.50f, .79f, n.Shade) * Ease(.48f, .72f, n.Height);
                value = Max(value, Mix(background,
                    2.46f + .34f * weather + .21f * support, bay));

                if (n.Fan > .99f)
                    value = Max(value, 2.65f - 3.33f * Ease(.16f, .62f, n.Scar));

                if (n.Scar > .10f)
                    value = Mix(value, -.69f + .29f * weather,
                                Ease(.10f, .59f, n.Scar));

                n.Mark = Max(-1.6f, Min(3.35f, value));

                // A single broad weather pattern persists across several beds.
                // Genuine shelves, chimneys and the working harbour retain snow.
                float slow = RegionalWeather(q, height, seed);
                float aspect = .37f * (shelter - .43f)
                             - .42f * (n.Nose - .39f) - .24f * (scour - .42f);
                float occupied = Max(Ease(.36f, .86f, n.Gully),
                    Ease(.51f, .91f, n.Ribbon) * Ease(.39f, .72f, up));
                float keep = (1 - .88f * occupied) * (1 - n.Dock);
                if (n.Fan > .99f || n.Scar > .12f) keep = 0;
                n.Mass = (1.52f * slow + aspect) * keep;
            }

            BalanceMasses();
            BalanceSnow();
        }

        // Measure area at the two original frost thresholds, then redistribute
        // that area over the larger weather masses without changing the tiles.
        void BalanceMasses()
        {
            const int bins = 192; // Histogram resolution in concentration units.
            float[] distribution = new float[bins];
            double bare = 0, light = 0, total = 0;

            // old is original concentration. value includes regional exposure.
            // area is the sampled wall area, square m.
            void Add(float old, float value, float area)
            {
                if (old < 0) bare += area;
                if (old < 1) light += area;
                total += area;
                int i = Math.Max(0, Math.Min(bins - 1, (int)((value + 4) * 20)));
                distribution[i] += area;
            }

            foreach (Facet f in terrain)
            {
                if ((f.Kind != 4 && f.Kind != 5) || f.Joint != null) continue;
                float mean = (f.A.Mark + f.B.Mark + f.C.Mark) / 3;
                float delta = (f.A.Mass + f.B.Mass + f.C.Mass) / 3;
                float area = f.Area / 3;

                // n is one shared corner of the original face.
                void Corner(Node n)
                {
                    float old = Mix(mean, n.Mark, .5f);
                    Add(old, old + Mix(delta, n.Mass, .5f), area);
                }

                Corner(f.A);
                Corner(f.B);
                Corner(f.C);
            }

            if (total <= 0) return;

            // wanted is area below the requested material threshold, square m.
            float Quantile(double wanted)
            {
                double sum = 0;
                for (int i = 0; i < bins; i++)
                {
                    float weight = distribution[i];
                    if (weight > 0 && sum + weight >= wanted)
                        return (i + (float)((wanted - sum) / weight)) / 20 - 4;
                    sum += weight;
                }
                return 4;
            }

            float zero = Max(-.76f, Min(.76f, Quantile(bare)));
            float one = Max(zero + .43f, Min(1.78f, Quantile(light)));
            float span = one - zero;

            foreach (Node n in nodes)
            {
                if (!n.Wall || n.Canon || n.Weight <= 0 || n.Fan > .99f ||
                    n.Scar > .12f || n.Dock >= .999f) continue;

                float v = n.Mark + n.Mass;
                float mapped = v < zero ? v - zero :
                    v < one ? (v - zero) / span :
                    v < 2.65f ? 1 + (v - one) * 1.65f / (2.65f - one) : v;
                float influence = 1 - n.Dock;
                n.Mark = Max(-2.6f, Min(4.1f, Mix(n.Mark, mapped, influence)));
            }
        }

        // Estimate the supported concentration distribution in a single pass.
        // The adjustment leaves every position, physical slope and joint fixed.
        void BalanceSnow()
        {
            const int bins = 128; // Number of concentration histogram cells.
            float[] histogram = new float[bins]; // Eligible wall area, square m.
            double total = 0, eligible = 0;

            // value is a concentration. area is its sample weight, square m.
            void Add(float value, float area)
            {
                int i = Math.Max(0, Math.Min(bins - 1, (int)((value + 1.6f) * 25)));
                histogram[i] += area;
            }

            foreach (Facet f in terrain)
            {
                if (f.Kind != 4 && f.Kind != 5) continue;
                total += f.Area;
                if (f.Normal.Y < SnowUp + .00005f || f.Joint != null) continue;
                eligible += f.Area;
                float mean = (f.A.Mark + f.B.Mark + f.C.Mark) / 3;
                float area = f.Area / 3;
                Add(Mix(mean, f.A.Mark, .5f), area);
                Add(Mix(mean, f.B.Mark, .5f), area);
                Add(Mix(mean, f.C.Mark, .5f), area);
            }

            double wanted = Math.Min(.301 * total, eligible * .955);
            if (wanted <= 0) return;
            double sum = 0;
            float threshold = 2;
            for (int i = bins - 1; i >= 0; i--)
            {
                if (sum + histogram[i] >= wanted && histogram[i] > 0)
                {
                    float fraction = (float)((wanted - sum) / histogram[i]);
                    threshold = (i + 1 - fraction) / 25 - 1.6f;
                    break;
                }
                sum += histogram[i];
            }

            float correction = Max(-.23f, Min(.72f, 2 - threshold));
            foreach (Node n in nodes)
            {
                if (!n.Wall || n.Canon || n.Weight <= 0 || n.Scar > .24f) continue;
                float support = Ease(.48f, .72f, n.BestUp);
                float amount = support * Ease(.36f, 1.48f, n.Mark);
                n.Mark += correction * amount;
            }
        }

        // f is a finished face. n is a shared corner.
        // The ice foot retains its own continuous mark. Cut nodes already
        // contain the interpolated concentration coordinate.
        static float Retention(Facet f, Node n)
        {
            if (f.Kind < 2) return -2;
            if (f.Kind == 2) return n.Wall ? n.Mark : 2 + n.Mark;
            if (f.Kind == 3 && !n.Wall)
            {
                float snow = 2.75f - 3.48f * Ease(.10f, .58f, n.Scar);
                if (n.Wash > 0)
                    snow = Min(snow, 2.75f - 1.09f * Ease(.12f, .98f, n.Wash));
                return snow;
            }
            if (f.Kind == 6 && !n.Wall) return 2.8f;
            return n.Mark;
        }

        // f is a material triangle. a,b,c receive its snow contour offsets.
        static int Coverage(Facet f, out float a, out float b, out float c)
        {
            a = Retention(f, f.A) - 2;
            b = Retention(f, f.B) - 2;
            c = Retention(f, f.C) - 2;
            return (a >= 0 ? 1 : 0) + (b >= 0 ? 1 : 0) + (c >= 0 ? 1 : 0);
        }

        sealed class EdgeCut
        {
            internal Node A, B; // Original edge endpoints.
            internal float X, Y; // Signed concentration offsets.
            internal float Priority; // Relative visual importance.
            internal int Cost; // Incident triangle count.
            internal bool Wanted; // At least one side requires this contour.
            internal int Next = -1; // Next candidate in the priority bucket.
        }

        // a,b are edge samples. Result is the canonical undirected edge key.
        static (int, int) EdgeKey(Node a, Node b) =>
            a.Id < b.Id ? (a.Id, b.Id) : (b.Id, a.Id);

        // a,b are endpoints of a previously intersected terrain edge.
        Node Crossing(Node a, Node b)
        {
            intersections.TryGetValue(EdgeKey(a, b), out Node n);
            return n;
        }

        // a,b are original edge endpoints. x,y are signed contour offsets.
        // level identifies the current concentration boundary.
        Node Cut(Node a, Node b, float x, float y, float level)
        {
            if (a.Id > b.Id) return Cut(b, a, y, x, level);
            var key = (a.Id, b.Id);
            if (intersections.TryGetValue(key, out Node previous)) return previous;
            float t = Max(.035f, Min(.965f, x / (x - y)));
            V point = V.Lerp(a.Point, b.Point, t);
            Node n = Sample(point, Mix(a.U, b.U, t), level, a.Fixed && b.Fixed);
            n.Home = Mix(a.Home, b.Home, t);
            n.Travel = Min(a.Travel, b.Travel);
            n.Gully = Mix(a.Gully, b.Gully, t);
            n.Ribbon = Mix(a.Ribbon, b.Ribbon, t);
            n.Height = Mix(a.Height, b.Height, t);
            n.Shade = Mix(a.Shade, b.Shade, t);
            n.Nose = Mix(a.Nose, b.Nose, t);
            n.Halo = Mix(a.Halo, b.Halo, t);
            n.Debris = Mix(a.Debris, b.Debris, t);
            n.Scar = Mix(a.Scar, b.Scar, t);
            n.Wash = Mix(a.Wash, b.Wash, t);
            n.Dock = Mix(a.Dock, b.Dock, t);
            n.Arc = Mix(a.Arc, b.Arc, t);
            n.SplitArc = a.SplitArc || b.SplitArc;
            n.ReturnArc = n.SplitArc ?
                Mix(ArcOf(a, true), ArcOf(b, true), t) : n.Arc;
            n.Fan = Mix(a.Fan, b.Fan, t);
            if (distant) n.FanSum = V.Lerp(a.FanSum, b.FanSum, t);
            n.Region = a.Region;
            n.Wall = true;
            n.CutPoint = true;
            intersections.Add(key, n);
            return n;
        }

        // a,b are edge endpoints. x,y are signed snow retention values.
        Node Cut(Node a, Node b, float x, float y) => Cut(a, b, x, y, 2);

        // result receives the subdivision. f is the original face.
        // a,b,c are its new shared corners in parent winding order.
        static void Fragment(List<Facet> result, Facet f, Node a, Node b, Node c)
        {
            if (ReferenceEquals(a, b) || ReferenceEquals(b, c) || ReferenceEquals(c, a))
                return;
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-13f) return;
            V normal = Unit(cross, f.Normal);
            if (V.Dot(normal, f.Normal) < 0)
            {
                (b, c) = (c, b);
                normal = -normal;
            }
            result.Add(new Facet
            {
                A = a, B = b, C = c, Kind = f.Kind, Layer = f.Layer,
                Stone = f.Stone, Fit = f.Fit, Area = cross.Length() * .5f,
                Normal = normal, MapAxis = f.MapAxis, MapPhase = f.MapPhase,
                ReturnSide = f.ReturnSide,
                Joint = f.Joint == null ? null :
                    JointMaterial(a, b) ?? JointMaterial(b, c) ?? JointMaterial(c, a)
            });
        }

        // result receives the conforming subdivision of f.
        // Every intersection requested by either incident face is retained.
        void ClipFacet(List<Facet> result, Facet f)
        {
            Node a = f.A, b = f.B, c = f.C;
            Node ab = Crossing(a, b), bc = Crossing(b, c), ca = Crossing(c, a);
            int cuts = (ab == null ? 0 : 1) + (bc == null ? 0 : 1)
                     + (ca == null ? 0 : 1);

            if (cuts == 0)
            {
                result.Add(f);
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
                Fragment(result, f, a, ab, c);
                Fragment(result, f, ab, b, c);
                return;
            }

            if (cuts == 2)
            {
                if (ab == null)
                {
                    (a, b, c) = (c, a, b);
                    (ab, bc, ca) = (ca, ab, bc);
                }
                else if (ca == null)
                {
                    (a, b, c) = (b, c, a);
                    (ab, bc, ca) = (bc, ca, ab);
                }

                Fragment(result, f, a, ab, ca);
                if (V.DistanceSquared(ab.Point, c.Point) <=
                    V.DistanceSquared(b.Point, ca.Point))
                {
                    Fragment(result, f, ab, b, c);
                    Fragment(result, f, ab, c, ca);
                }
                else
                {
                    Fragment(result, f, ab, b, ca);
                    Fragment(result, f, b, c, ca);
                }
                return;
            }

            Fragment(result, f, a, ab, ca);
            Fragment(result, f, ab, b, bc);
            Fragment(result, f, ca, bc, c);
            Fragment(result, f, ab, bc, ca);
        }

        // level is a concentration boundary. allowance is the available
        // number of additional triangles for this conforming subdivision.
        void ClipTerrain(float level, int allowance)
        {
            if (allowance < 2) return;
            intersections.Clear();
            Dictionary<(int, int), EdgeCut> requests =
                new Dictionary<(int, int), EdgeCut>();
            List<EdgeCut> ordered = new List<EdgeCut>();
            bool[] touched = new bool[serial]; // Original nodes adjoining a candidate.

            // a,b are edge endpoints. x,y are their contour offsets.
            // f is the incident face requesting a material boundary.
            void Request(Node a, Node b, float x, float y, Facet f)
            {
                if (a.Canon && b.Canon) return;
                if (x * y >= 0 || Abs(x) < .0001f || Abs(y) < .0001f) return;
                float length2 = V.DistanceSquared(a.Point, b.Point);
                if (level < 2 && length2 < .32f &&
                    Max(a.Gully, b.Gully) < .26f) return;

                var key = EdgeKey(a, b);
                if (!requests.TryGetValue(key, out EdgeCut edge))
                {
                    edge = new EdgeCut { A = a, B = b, X = x, Y = y, Wanted = true };
                    requests.Add(key, edge);
                    ordered.Add(edge);
                    touched[a.Id] = touched[b.Id] = true;
                }

                float length = Sqrt(length2);
                float balance = 2 * Min(Abs(x), Abs(y)) / Max(.001f, Abs(x - y));
                float priority = Min(8, length) * (.35f + .65f * balance);
                priority *= 1 + .71f * Max(a.Gully, b.Gully);
                if (f.Kind == 5) priority *= 1.22f;
                if (f.Kind == 2) priority += 100;
                if (f.Kind == 3) priority *= .81f;
                if (level < 2 && length < 1.5f)
                    priority *= .18f + .82f * Ease(.45f, 1.5f, length);
                edge.Priority = Max(edge.Priority, priority);
            }

            foreach (Facet f in terrain)
            {
                if (f.Kind < 2 || f.Joint != null) continue;
                if (level >= 2)
                {
                    if (f.Normal.Y < SnowLimit(f)) continue;
                }
                else if (f.Kind < 3) continue;

                float a = Retention(f, f.A) - level;
                float b = Retention(f, f.B) - level;
                float c = Retention(f, f.C) - level;
                if (Min(a, Min(b, c)) >= 0 || Max(a, Max(b, c)) <= 0) continue;
                Request(f.A, f.B, a, b, f);
                Request(f.B, f.C, b, c, f);
                Request(f.C, f.A, c, a, f);
            }

            if (ordered.Count == 0) return;

            // Count both incident faces even where only one permits snow.
            foreach (Facet f in terrain)
            {
                bool a = touched[f.A.Id], b = touched[f.B.Id], c = touched[f.C.Id];
                if (a && b && requests.TryGetValue(EdgeKey(f.A, f.B), out EdgeCut ab))
                    ab.Cost++;
                if (b && c && requests.TryGetValue(EdgeKey(f.B, f.C), out EdgeCut bc))
                    bc.Cost++;
                if (c && a && requests.TryGetValue(EdgeKey(f.C, f.A), out EdgeCut ca))
                    ca.Cost++;
            }

            // Fixed buckets avoid a comparison sort on every concentration pass.
            const int buckets = 257; // Priority groups, including the waterline.
            int[] first = new int[buckets]; // One-based indices into the candidate list.
            for (int i = ordered.Count - 1; i >= 0; i--)
            {
                EdgeCut edge = ordered[i];
                int rank = edge.Priority >= 100 ? buckets - 1 :
                    Math.Min(buckets - 2, (int)(edge.Priority * 15));
                edge.Next = first[rank] - 1;
                first[rank] = i + 1;
            }

            int used = 0;
            for (int rank = buckets - 1; rank >= 0 && used < allowance; rank--)
            {
                for (int i = first[rank] - 1; i >= 0; i = ordered[i].Next)
                {
                    EdgeCut edge = ordered[i];
                    if (edge.Cost <= 0 || used + edge.Cost > allowance) continue;
                    Cut(edge.A, edge.B, edge.X, edge.Y, level);
                    used += edge.Cost;
                }
            }
            if (used == 0) return;

            List<Facet> clipped = new List<Facet>(terrain.Count + used);
            foreach (Facet f in terrain)
            {
                bool a = touched[f.A.Id], b = touched[f.B.Id], c = touched[f.C.Id];
                if ((a && b) || (b && c) || (c && a)) ClipFacet(clipped, f);
                else clipped.Add(f);
            }
            terrain.Clear();
            terrain.AddRange(clipped);
            intersections.Clear();
        }

        // f is a final material fragment. Result is the physical surface key.
        static string SurfaceOf(Facet f)
        {
            float up = f.Normal.Y;
            float mark = (Retention(f, f.A) + Retention(f, f.B) + Retention(f, f.C)) / 3;
            if (f.Joint != null)
            {
                if (f.Joint == Snow && up < SnowLimit(f))
                    return Bedrock(f.Stone) ? Frost(f.Stone, 2) : f.Stone;
                return f.Joint;
            }
            if (f.Kind < 2) return f.Stone;
            if (f.Kind == 2)
                return mark >= 2 && up >= SnowLimit(f) ? Snow : f.Stone;
            if (f.Kind == 6 && up >= SnowLimit(f)) return Snow;
            if (mark >= 2 && up >= SnowLimit(f) + .00005f) return Snow;
            if (!Bedrock(f.Stone)) return f.Stone;
            return Frost(f.Stone, mark >= 1 ? 2 : mark >= 0 ? 1 : 0);
        }

        // allowance is the terrain triangle budget after chart closure.
        // The waterline and settled snow precede both frost contours.
        void CleanIslands(int allowance)
        {
            Weather();
            int free = MaxInt(0, allowance - terrain.Count - backs.Count);
            ClipTerrain(2, (int)(free * .59f));
            free = MaxInt(0, allowance - terrain.Count - backs.Count);
            ClipTerrain(1, (int)(free * .56f));
            free = MaxInt(0, allowance - terrain.Count - backs.Count);
            ClipTerrain(0, free);

            foreach (Facet f in terrain)
            {
                f.Normal = Geometric(f);
                f.Material = SurfaceOf(f);
                f.Buried = f.Material == Snow;
            }

            Dictionary<(int, int), int> edges = new Dictionary<(int, int), int>();
            int[] parent = new int[terrain.Count]; // Edge-connected snow components.
            float[] area = new float[terrain.Count]; // Component area, square m.
            float[] low = new float[terrain.Count]; // Lowest elevation, m.
            float[] high = new float[terrain.Count]; // Highest elevation, m.
            float[] left = new float[terrain.Count]; // First chainage, m.
            float[] right = new float[terrain.Count]; // Last chainage, m.
            bool[] protectedSnow = new bool[terrain.Count]; // Cone, gully or joint contact.

            // i is a terrain triangle index. Result is its component root.
            int Root(int i)
            {
                while (parent[i] != i)
                {
                    parent[i] = parent[parent[i]];
                    i = parent[i];
                }
                return i;
            }

            // a,b are shared endpoints. i identifies the incident snow triangle.
            void Join(Node a, Node b, int i)
            {
                var key = EdgeKey(a, b);
                if (!edges.TryGetValue(key, out int j))
                {
                    edges.Add(key, i);
                    return;
                }
                int u = Root(i), v = Root(j);
                if (u != v) parent[u] = v;
            }

            for (int i = 0; i < terrain.Count; i++)
            {
                Facet f = terrain[i];
                parent[i] = i;
                low[i] = left[i] = float.MaxValue;
                high[i] = right[i] = float.MinValue;
                if (!f.Buried || f.Kind < 3) continue;
                Join(f.A, f.B, i);
                Join(f.B, f.C, i);
                Join(f.C, f.A, i);
            }

            for (int i = 0; i < terrain.Count; i++)
            {
                Facet f = terrain[i];
                if (!f.Buried || f.Kind < 3) continue;
                int r = Root(i);
                area[r] += f.Area;
                low[r] = Min(low[r], Min(f.A.Point.Y, Min(f.B.Point.Y, f.C.Point.Y)));
                high[r] = Max(high[r], Max(f.A.Point.Y, Max(f.B.Point.Y, f.C.Point.Y)));
                left[r] = Min(left[r], Min(f.A.U, Min(f.B.U, f.C.U)));
                right[r] = Max(right[r], Max(f.A.U, Max(f.B.U, f.C.U)));
                if (f.Kind == 3 || f.Kind == 6 || f.Kind == 7 || f.Joint != null ||
                    Max(f.A.Gully, Max(f.B.Gully, f.C.Gully)) > .42f)
                    protectedSnow[r] = true;
            }

            for (int i = 0; i < terrain.Count; i++)
            {
                Facet f = terrain[i];
                if (!f.Buried || f.Kind < 3) continue;
                int r = Root(i);
                float vertical = high[r] - low[r];
                float horizontal = right[r] - left[r];
                if (!protectedSnow[r] && area[r] < 2.6f &&
                    horizontal < 3.5f * Max(.12f, vertical))
                {
                    f.Buried = false;
                    f.Material = Frost(f.Stone, 2);
                }
            }
        }

        // a,b are signed integer values. Result is their maximum.
        static int MaxInt(int a, int b) => a > b ? a : b;

        // Count the finished mesh and accumulate separate snow and rock normals.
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
                if (f.Material == null) f.Material = SurfaceOf(f);
                if (f.Material == Snow && f.Normal.Y < SnowLimit(f))
                    f.Material = Bedrock(f.Stone) ? Frost(f.Stone, 2) : f.Stone;
                f.Buried = f.Material == Snow;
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

        // material is the final key. a,b,c are shared samples. f is the parent facet.
        void TerrainTriangle(string material, Node a, Node b, Node c, Facet f)
        {
            V cross = V.Cross(b.Point - a.Point, c.Point - a.Point);
            if (cross.LengthSquared() < 1e-13f) return;
            V face = Unit(cross, f.Normal);
            if (material == Snow && face.Y < SnowLimit(f))
                material = Bedrock(f.Stone) ? Frost(f.Stone, 2) : f.Stone;
            bool snow = material == Snow;
            bool smoothFan = distant && snow && f.Kind == 3;
            float debris = (a.Debris + b.Debris + c.Debris) / 3;
            float blend = snow ? (f.Kind == 3 ?
                Mix(.55f, .035f, Ease(.035f, .60f, debris)) : .65f)
                : material == Wet ? .32f : .16f;

            // p is a shared terrain node. Result is a unit shading direction.
            V NormalAt(Node p)
            {
                if (smoothFan)
                    return Unit(p.FanSum, Unit(p.SnowSum, face));
                V smooth = Unit(snow ? p.SnowSum : p.RockSum, face);
                if (!snow && V.Dot(face, smooth) < .77f) return face;
                return V.Lerp(face, smooth, blend);
            }

            // p is a shared terrain node. Result is a texture coordinate in repeats.
            UV Map(Node p)
            {
                if (Bedrock(material))
                    return new UV(ArcOf(p, f.ReturnSide), p.Point.Y) / Scale(material);
                if (smoothFan)
                    return new UV(p.Point.X + .213f * p.Point.Z,
                                  p.Point.Z - .213f * p.Point.X) / Scale(Snow);
                return Project(p.Point, face, material);
            }

            T(material, a.Point, b.Point, c.Point, V.Zero,
              Map(a), Map(b), Map(c), NormalAt(a), NormalAt(b), NormalAt(c), true);
        }

        // f is one fitted and material-clipped terrain triangle.
        void Emit(Facet f) =>
            TerrainTriangle(f.Material ?? (f.Buried ? Snow : f.Stone), f.A, f.B, f.C, f);

        // a,b,c are rear terrain corners, world m. Winding follows land in plan.
        void InlandTriangle(V a, V b, V c)
        {
            double plan = Plan(a, b, c);
            if (Math.Abs(plan) < .00001) return;
            if (plan < 0) (b, c) = (c, b);
            backs.Add((a, b, c));
        }

        // p is a rear island sample. centre is the plateau centre, world m.
        // t is inward radial fraction.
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

        // bank is a continuous island shoulder. centre is the plateau centre, m.
        // One inner ring preserves every shoulder edge and shares radial ends.
        void IslandPlateau(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;
            int last = bank.Count - 1;
            V[] inner = new V[last + 1]; // Inset plateau ring, world m.
            V summit = PlateauPoint(centre, centre, 1);
            for (int i = 0; i <= last; i++)
                inner[i] = PlateauPoint(bank[i].Point, centre, .49f);

            for (int i = 0; i < last; i++)
            {
                V a = bank[i].Point, b = bank[i + 1].Point;
                InlandTriangle(a, b, inner[i + 1]);
                InlandTriangle(a, inner[i + 1], inner[i]);
                InlandTriangle(inner[i], inner[i + 1], summit);
            }
        }

        // bank is a mainland shoulder. centre is its interior anchor, world m.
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
                if (i == 0) InlandTriangle(p, q, r);
                else if (i + 1 == last) InlandTriangle(p, q, s);
                else
                {
                    InlandTriangle(p, q, r);
                    InlandTriangle(p, r, s);
                }
                InlandTriangle(centre, s, r);
            }
        }

        // bank is a sampled rear guide. centre is its interior sector anchor, m.
        void JoinBanks(List<Node> bank, V centre)
        {
            if (bank == null || bank.Count < 2) return;
            if (Flat(centre) == P(970,561)) IslandPlateau(bank, centre);
            else MainlandShoulder(bank, centre);
        }

        // The northern skyline is a surveyed sequence of unequal basalt masses.
        // Each pair gives chart easting and crest elevation, m.
        static readonly UV[] RidgeProfile =
        {
            new UV(0,91), new UV(51,108), new UV(110,145),
            new UV(135,148), new UV(163,174), new UV(202,176),
            new UV(239,174), new UV(258,154), new UV(277,151),
            new UV(316,109), new UV(361,86), new UV(417,83),

            new UV(449,106), new UV(477,144), new UV(486,167),
            new UV(509,169), new UV(530,209), new UV(544,229),
            new UV(582,231), new UV(628,230), new UV(679,232),
            new UV(697,226), new UV(709,198), new UV(741,195),
            new UV(753,170), new UV(773,168), new UV(805,120),
            new UV(846,91), new UV(887,87),

            new UV(933,101), new UV(974,130), new UV(994,131),
            new UV(1011,150), new UV(1025,181), new UV(1032,184),
            new UV(1045,154), new UV(1066,139), new UV(1085,112),
            new UV(1127,90), new UV(1169,86),

            new UV(1193,112), new UV(1228,137), new UV(1249,163),
            new UV(1292,174), new UV(1334,181), new UV(1376,183),
            new UV(1417,198), new UV(1456,202), new UV(1482,201),
            new UV(1497,184), new UV(1519,180), new UV(1531,159),
            new UV(1562,157), new UV(1607,113), new UV(1656,86),
            new UV(1723,86), new UV(1783,105),

            new UV(1820,120), new UV(1841,152), new UV(1883,155),
            new UV(1905,151), new UV(1944,126), new UV(2000,96)
        };

        // x is chart easting, m. Result is the irregular northern crest, m.
        static float RidgeHeight(float x)
        {
            int lo = 0, hi = RidgeProfile.Length - 1;
            while (hi - lo > 1)
            {
                int mid = (lo + hi) >> 1;
                if (RidgeProfile[mid].X <= x) lo = mid;
                else hi = mid;
            }
            UV a = RidgeProfile[lo], b = RidgeProfile[hi];
            float t = Sat((x - a.X) / Max(.01f, b.X - a.X));
            float height = Mix(a.Y, b.Y, t);
            float rough = 1.72f * Field(x / 24, 7901)
                        + .81f * Field(x / 8.7f, 7902);
            float notch = 1 - Ease(1.8f, 9.6f, Abs(x - 617));
            return Min(235, height + rough - 5.8f * notch);
        }

        // x is chart easting, m. t is fractional ridge climb.
        // head receives convex relief, m. trough receives incision, m.
        // Result is exposed buttress coverage, fraction.
        static float RidgeRib(float x, float t, out float head, out float trough)
        {
            head = trough = 0;
            float exposure = 0;
            int cell = (int)Floor(x / 91);
            for (int j = cell - 1; j <= cell + 1; j++)
            {
                float centre = 91 * (j + .5f + .31f * R(j, 7930));
                float axis = centre + (1 - t) * 35 * R(j, 7931)
                           + 4.6f * Field(t * 3, 7945 + j);
                float width = 12 + 35 * H(j, 7932);
                float start = .08f + .40f * H(j, 7933);
                float end = .67f + .48f * H(j, 7934);
                float live = Ease(start - .11f, start + .07f, t)
                           * (1 - Ease(end - .045f, end + .12f, t));
                float d = Abs(x - axis) / width;
                float plane = 1 - Sat((d - .23f) / .83f);
                float strength = .35f + .65f * H(j, 7935);
                float rock = plane * live * strength;
                exposure = Max(exposure, rock);
                head = Max(head, rock * (7.4f + 13.1f * H(j, 7936)));
                float channel = Abs(x - axis - width * 1.14f);
                trough = Max(trough, (1 - Ease(2.6f, 12 + 10 * H(j, 7937), channel))
                             * (6.2f + 9.7f * H(j, 7938)));
            }
            return exposure;
        }

        // banks contains the connected rear shoulder of the northern mainland.
        void NorthernRidge(List<Node>[] banks)
        {
            float[] advance = { 0, .082f, .125f, .236f, .274f, .399f,
                                .444f, .591f, .633f, .776f, .804f, 1 };
            // Nominal horizontal fractions of the rear climb.
            float[] rise = { 0, .095f, .225f, .296f, .427f, .51f,
                             .645f, .715f, .815f, .85f, .978f, 1 };
            // Nominal elevation fractions of the rear climb.
            int rows = advance.Length - 1;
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
                    float summit = Min(235, Max(p.Y + 3, RidgeHeight(x)));
                    float climb = summit - p.Y;
                    float cliff = Min(.34f * climb,
                        15 + 25 * (.5f + .5f * Field(x / 113, 7950)));
                    float lowerTop = summit - cliff;
                    float apron = .55f + .21f * Field(x / 152, 7951);
                    float plateau = .79f + .10f * Field(x / 178, 7952);
                    Node[] line = new Node[rows + 1];
                    line[0] = front;

                    for (int j = 1; j <= rows; j++)
                    {
                        float t = rise[j];
                        float rock = RidgeRib(x, t, out float head, out float trough);
                        float gully = Sat(trough / 11);
                        float wave = Noise(x / 41, t * 4.1f, 7940);
                        float survival = Ease(-.64f, .47f,
                            Field(x / (31 + 9 * (j % 3)), 7960 + j / 2))
                            * (1 - .91f * gully);
                        float tier = Mix(advance[j], rise[j], 1 - survival);
                        float y;

                        if (j < rows - 2)
                        {
                            float lift = Mix(advance[j], rise[j], survival);
                            lift = Sat(lift / rise[rows - 2]);
                            y = Mix(p.Y, lowerTop, lift);
                            y += (head - trough + 3.2f * wave) * Sin(PI * t);
                        }
                        else if (j == rows - 2)
                            y = lowerTop + .22f * head - .49f * trough;
                        else if (j == rows - 1)
                            y = summit - Min(2.6f, .08f * cliff) - .21f * trough;
                        else y = summit;

                        float remaining = (rows - j) * .08f;
                        y = Min(summit - remaining, Max(line[j - 1].Point.Y + .08f, y));
                        if (j == rows) y = summit;

                        float horizontal = tier * (.77f + .27f * apron);
                        if (j == rows - 2) horizontal = plateau - .046f - .042f * gully;
                        if (j == rows - 1) horizontal = plateau + .055f * gully;
                        float shift = (-.064f * rock + .037f * gully + .019f * wave)
                                    * run * Sin(PI * t);
                        float minimum = line[j - 1].Point.Z + .006f * run;
                        float maximum = p.Z + run - (rows - j) * .006f * run;
                        float z = j == rows ? p.Z + run :
                            Max(minimum, Min(maximum, p.Z + horizontal * run + shift));
                        V point = new V(p.X, Min(235, y), z);

                        float supply = 1.27f + 1.56f * gully - 1.68f * rock
                                     + .81f * Noise(x / 52, y / 37, 7941)
                                     + .31f * Noise(x / 13, y / 12, 7942);
                        supply += .94f * (1 - survival);

                        // The summit cliff is one broad exposed rock unit.
                        // Deep drainage cuts interrupt it and feed white shoulders.
                        float mass = RegionalWeather(x, y, 4103);
                        float cap = Ease(29, 67, climb);
                        supply += .73f * mass;
                        if (j == rows - 3 || j == rows - 4)
                        {
                            float shoulder = 2.94f + .37f * mass
                                           - .78f * rock + .52f * gully;
                            supply = Mix(supply, shoulder, .88f * cap);
                        }
                        else if (j == rows - 2 || j == rows - 1)
                        {
                            float dark = (j == rows - 2 ? -.31f : -.82f)
                                       + .54f * mass - .46f * rock
                                       + 3.64f * Ease(.32f, .93f, gully);
                            supply = Mix(supply, dark, cap);
                        }
                        if (j == rows) supply = 2.8f;

                        Node n = Sample(point, front.U, supply, true);
                        n.Arc = Mix(front.Arc, -x, Ease(0, .58f, t));
                        n.Region = 4103;
                        n.Height = t;
                        n.Shade = 1 - rock;
                        n.Gully = gully;
                        line[j] = n;
                    }
                    if (previous != null)
                    {
                        for (int j = 0; j < rows; j++)
                            CellFaces(previous[j], line[j], line[j + 1], previous[j + 1],
                                      Rock, 7, -1, true);
                    }
                    previous = line;
                }
            }
        }

        // density is the dimensionless horizontal station spacing multiplier.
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

        // Result is the pure snow fraction of the exposed wall by surface area.
        float WallSnowFraction()
        {
            double total = 0, snow = 0;
            foreach (Facet f in terrain)
            {
                if (f.Kind != 4 && f.Kind != 5) continue;
                total += f.Area;
                if (f.Buried && f.Normal.Y >= SnowLimit(f)) snow += f.Area;
            }
            return total > 0 ? (float)(snow / total) : 0;
        }

        // a,b are adjoining rear boundary points, world m.
        // Result identifies the chart perimeter.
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

        // allowance is the available terrain triangle count, including rear closure.
        void Coast(int allowance)
        {
            float density = 1;
            int iceStart = iceSites.Count;
            ledgeClimate = .17f;

            while (true)
            {
                terrain.Clear();
                nodes.Clear();
                backs.Clear();
                sites.Clear();
                intersections.Clear();
                iceSites.RemoveRange(iceStart, iceSites.Count - iceStart);
                serial = 0;

                Mainland(density);
                FinishTalus();
                CloseChart();

                int raw = terrain.Count + backs.Count;
                if (raw <= allowance)
                {
                    int target = distant ? Math.Min(allowance, 116000)
                                         : Math.Min(allowance, Limit - triangles - 20200);
                    target = Math.Max(raw, target);
                    CleanIslands(target);
                    if (Candidate() <= allowance) break;
                }

                // The emergency fallback depends only on uncut geometry.
                density *= Max(1.07f, (float)raw / Max(1, allowance) * 1.055f);
            }

            foreach (Facet f in terrain) Emit(f);
            foreach (var triangle in backs)
            {
                V a = triangle.Item1, b = triangle.Item2, c = triangle.Item3;
                bool rim = Math.Abs(Plan(a, b, c)) < .000001;
                string material = !rim && Grade(a, b, c) <= SnowGrade ? Snow : Rock;
                Tri(material, a, b, c, rim ? V.Zero : Y, true);
            }

            terrain.Clear();
            nodes.Clear();
            backs.Clear();
            intersections.Clear();
        }

// ==== HARBOUR
        // p is the block contact point, m. along,inland are horizontal unit axes.
        // size is the long radius, m. seed selects the shape. ground selects lookup.
        void FallenBlock(V p, V along, V inland, float size, int seed, bool ground)
        {
            const int sides = 6; // Number of irregular block outline corners.
            float angle = Turn * H(seed, 540); // Rotation, rad.
            V u = along * Cos(angle) + inland * Sin(angle); // Long axis.
            V v = inland * Cos(angle) - along * Sin(angle); // Short axis.
            float depth = size * (.65f + .25f * H(seed, 541)); // Short radius, m.
            float height = size * (.62f + .38f * H(seed, 542)); // Height, m.
            float tilt = .10f * R(seed, 543); // Top gradient.
            float phase = Turn * H(seed, 544); // Outline phase, rad.
            float cap = .09f + .15f * H(seed, 545); // Snow depth, m.
            bool capped = !ground || H(seed, 546) > .26f; // Snow cover.
            V[] lower = new V[sides], waist = new V[sides]; // Lower rings, m.
            V[] rim = new V[sides], snow = new V[sides]; // Upper rings, m.
            V bottom = p - Y * (height * 1.16f); // Buried tip, m.
            V top = p + u * (.055f * size) + Y * (height * .77f + cap); // Crown, m.

            for (int i = 0; i < sides; i++) // Outline corner.
            {
                float a = phase + Turn * i / sides + .12f * R(seed, 550 + i); // Rad.
                float rough = .79f + .20f * H(seed, 560 + i); // Radius fraction.
                V arm = (u * (size * Cos(a)) + v * (depth * Sin(a))) * rough; // m.
                float cut = .63f + .16f * H(seed, 570 + i); // Rim fraction.
                lower[i] = bottom + arm * .68f;
                waist[i] = p + arm + Y * (height * (.02f + .16f * H(seed, 580 + i)));
                rim[i] = p + arm * cut + u * (.055f * size)
                       + Y * (height * (.47f + .14f * H(seed, 590 + i))
                            + tilt * V.Dot(arm, u));
                snow[i] = rim[i] + Y * cap - arm * .14f;
            }

            string stone = ground && p.Y < 3 ? Wet : H(seed, 600) > .58f ? Shale : Rock; // Key.
            for (int i = 0; i < sides; i++) // Outline face.
            {
                int k = (i + 1) % sides; // Next corner.
                V f = Flat((waist[i] + waist[k]) * .5f - p); // Outward vector.
                Q(stone, lower[i], lower[k], waist[k], waist[i], f, ground);
                Q(stone, waist[i], waist[k], rim[k], rim[i],
                  f + Y * (.35f * size), ground);
                if (capped)
                {
                    Q(Ice, rim[i], rim[k], snow[k], snow[i],
                      f + Y * (.18f * size), ground);
                    V normal = Unit(V.Cross(snow[i] - top, snow[k] - top), Y); // Face normal.
                    string material = Abs(normal.Y) >= SnowUp ? Snow : Ice; // Key.
                    V ni = Unit(Y + Flat(snow[i] - p) * (.56f / size), Y); // Rim normal.
                    V nk = Unit(Y + Flat(snow[k] - p) * (.56f / size), Y); // Rim normal.
                    T(material, top, snow[i], snow[k], Y,
                      Project(top, Y, material), Project(snow[i], Y, material),
                      Project(snow[k], Y, material), Y, ni, nk, ground);
                }
                else
                    Tri(stone, top - Y * cap, rim[i], rim[k], Y, ground);
                Tri(stone, bottom, lower[k], lower[i], -Y);
            }
        }

        const float HeadCut = 208.7f; // Removable bay boundary, chart m.
        const float Skin = .007f; // Minimum exposed deposit thickness, m.
        const float WharfArea = 4e-10f; // Minimum squared double-area, m to fourth power.

        // e,n are chart coordinates, m. y is elevation, m.
        static V WharfPoint(float e, float n, float y) => P(e,n)+Y*y;

        // a,b,c are triangle vertices, m. Result selects a usable face.
        static bool WharfFace(V a, V b, V c) =>
            V.Cross(b-a,c-a).LengthSquared()>WharfArea;

        // s is a material. a,b are endpoints, m. r is radius, m. sides is facet count.
        void Rod(string s, V a, V b, float r, int sides = 6)
        {
            Cylinder(s,a,b,r,r,sides);
        }

        // s is the material. a,b are endpoints, m. r is section radius, m.
        void LightRod(string s, V a, V b, float r)
        {
            V axis = Unit(b-a,Y); // Long axis.
            V u = Unit(V.Cross(axis,Abs(axis.Y)>.92f ? Z:Y),X); // Section axis.
            V v = V.Cross(axis,u); // Second section axis.
            V p = u*r, q = (v*.8660254f-u*.5f)*r; // Section corners, m.
            V t = (-v*.8660254f-u*.5f)*r; // Third corner, m.
            Q(s,a+p,a+q,b+q,b+p,p+q);
            Q(s,a+q,a+t,b+t,b+q,q+t);
            Q(s,a+t,a+p,b+p,b+t,t+p);
            Tri(s,a+p,a+q,a+t,-axis);
            Tri(s,b+p,b+q,b+t,axis);
        }

        // a,b are endpoints, m. sag,r are midpoint drop and radius, m.
        // count is interval count. s is a material.
        void Cable(V a, V b, float sag, float r, int count, string s = Steel)
        {
            V last = a; // Previous point, m.
            for (int i = 1; i <= count; i++) // Cable interval.
            {
                float t = (float)i/count; // Span fraction.
                V p = V.Lerp(a,b,t)-Y*(4*sag*t*(1-t)); // m.
                LightRod(s,last,p,r*1.28f);
                last = p;
            }
        }

        // s is material. a,b,c are corners, m. f is outside.
        // na,nb,nc are vertex shading normals.
        void SoftTri(string s, V a, V b, V c, V f, V na, V nb, V nc)
        {
            if (!WharfFace(a,b,c)) return;
            T(s,a,b,c,f,Project(a,Y,s),Project(b,Y,s),Project(c,Y,s),na,nb,nc);
        }

        // s is material. a,b,c,d are perimeter vertices, m.
        // f is outside. na,nb,nc,nd are shading directions.
        void SoftQuad(string s, V a, V b, V c, V d, V f,
                      V na, V nb, V nc, V nd)
        {
            SoftTri(s,a,b,c,f,na,nb,nc);
            SoftTri(s,a,c,d,f,na,nc,nd);
        }

        // s is material. a,b,c,d are perimeter vertices, m. f is outside.
        void WharfQuad(string s, V a, V b, V c, V d, V f)
        {
            if (WharfFace(a,b,c)) Tri(s,a,b,c,f);
            if (WharfFace(a,c,d)) Tri(s,a,c,d,f);
        }

        // g is a rectangular position grid, m. i,j are sample indices.
        // up is the preferred outward unit normal.
        static V GridNormal(V[,] g, int i, int j, V up)
        {
            int nx = g.GetLength(0), nz = g.GetLength(1); // Sample counts.
            V a = g[Math.Min(nx-1,i+1),j]-g[Math.Max(0,i-1),j]; // Tangent, m.
            V b = g[i,Math.Min(nz-1,j+1)]-g[i,Math.Max(0,j-1)]; // Tangent, m.
            V normal = Unit(V.Cross(a,b),up); // Surface normal.
            return V.Dot(normal,up)<0 ? -normal:normal;
        }

        // top,bottom are shell grids, m. up is the preferred upper normal.
        // cut0,cut1 delimit an omitted first-row interval. s is the finish.
        void SnowSheet(V[,] top, V[,] bottom, V up, int cut0 = -1,
                       int cut1 = -1, string s = Snow)
        {
            int nx = top.GetLength(0), nz = top.GetLength(1); // Grid dimensions.
            V[,] normals = new V[nx,nz]; // Shading normals.
            for (int i = 0; i < nx; i++) // First sample.
            for (int j = 0; j < nz; j++) // Second sample.
                normals[i,j] = GridNormal(top,i,j,up);

            // x,z are cell indices.
            bool Present(int x, int z) =>
                x>=0 && z>=0 && x<nx-1 && z<nz-1 &&
                !(z==0 && x>=cut0 && x<cut1);

            // x,z,k,l are endpoint indices. inside is an interior point, m.
            void Rim(int x, int z, int k, int l, V inside)
            {
                V first = top[x,z], second = top[k,l]; // Upper edge, m.
                V third = bottom[k,l], fourth = bottom[x,z]; // Lower edge, m.
                if (V.DistanceSquared(first,second)<1e-8f) return;
                V outside = Unit(V.Cross(second-first,up),X); // Edge normal.
                if (V.Dot(outside,(first+second)*.5f-inside)<0) outside = -outside;
                SoftQuad(s,first,second,third,fourth,outside,
                         Unit(outside+normals[x,z]*.42f,outside),
                         Unit(outside+normals[k,l]*.42f,outside),outside,outside);
            }

            for (int i = 0; i < nx-1; i++) // First interval.
            for (int j = 0; j < nz-1; j++) // Second interval.
            {
                if (!Present(i,j)) continue;
                V a = top[i,j], b = top[i+1,j]; // Upper corners, m.
                V c = top[i+1,j+1], d = top[i,j+1]; // Upper corners, m.
                V middle = (a+b+c+d)*.25f; // Cell centre, m.
                SoftQuad(s,a,b,c,d,up,normals[i,j],normals[i+1,j],
                         normals[i+1,j+1],normals[i,j+1]);
                WharfQuad(s,bottom[i,j],bottom[i+1,j],
                          bottom[i+1,j+1],bottom[i,j+1],-up);
                if (!Present(i,j-1)) Rim(i,j,i+1,j,middle);
                if (!Present(i+1,j)) Rim(i+1,j,i+1,j+1,middle);
                if (!Present(i,j+1)) Rim(i+1,j+1,i,j+1,middle);
                if (!Present(i-1,j)) Rim(i,j+1,i,j,middle);
            }
        }

        // p is the support centre, m. u,v are horizontal unit axes.
        // a,b are plan radii, m. h is crown height, m. seed selects variation.
        // s is the covering material. sides is perimeter sample count.
        void Cushion(V p, V u, V v, float a, float b, float h, int seed,
                     string s = Snow, int sides = 10)
        {
            V[] foot = new V[sides], shoulder = new V[sides]; // Rim positions, m.
            V[] nf = new V[sides], ns = new V[sides]; // Rim normals.
            V crown = p+Y*h-u*(.065f*a)+v*(.072f*b); // Crown, m.
            V bottom = p-Y*Min(.075f,h*.34f); // Underside, m.
            for (int i = 0; i < sides; i++) // Perimeter station.
            {
                float t = Turn*i/sides; // Rad.
                float c = Cos(t), d = Sin(t); // Circular coordinate.
                float x = MathF.CopySign(Pow(Abs(c),.69f),c); // Rounded coordinate.
                float z = MathF.CopySign(Pow(Abs(d),.69f),d); // Rounded coordinate.
                float swell = .969f+.031f*R(seed,i+31); // Radius multiplier.
                V arm = (u*(a*x)+v*(b*z))*swell; // Radius vector, m.
                V radial = Unit(u*(c/a)+v*(d/b),u); // Ellipse normal.
                float sag = Min(.089f,h*.29f)*(.58f+.42f*H(seed,i+41)); // m.
                foot[i] = p+arm-Y*sag;
                shoulder[i] = p+arm*(.77f+.043f*R(seed,i+51))
                            +Y*(h*(.63f+.072f*R(seed,i+61)));
                nf[i] = Unit(radial+Y*.22f,Y);
                ns[i] = Unit(Y+radial*(.43f+.29f*Min(1,h/Min(a,b))),Y);
            }
            for (int i = 0; i < sides; i++) // Perimeter interval.
            {
                int k = (i+1)%sides; // Next sample.
                V f = Flat(foot[i]+foot[k]-2*p); // Outside.
                SoftQuad(s,foot[i],foot[k],shoulder[k],shoulder[i],f+Y*h,
                         nf[i],nf[k],ns[k],ns[i]);
                SoftTri(s,crown,shoulder[i],shoulder[k],Y,Y,ns[i],ns[k]);
                if (WharfFace(bottom,foot[k],foot[i]))
                    Tri(s,bottom,foot[k],foot[i],-Y);
            }
        }

        // p is the object centre, m. a,b are radii, m.
        // h is the lee deposit depth, m. seed selects outline.
        void Lee(V p, float a, float b, float h, int seed)
        {
            Cushion(p-X*(.53f*a)+Z*(.73f*b)+Y*.026f,
                    X,Z,a*.86f+.24f,b*.71f+.23f,h,seed);
            Cushion(p-X*(.91f*a)+Z*(.13f*b)+Y*.023f,
                    X,Z,.42f+.29f*a,.65f*b+.25f,h*.7f,seed+1,Snow,8);
        }

        // a,c are opposite floor corners, m. y is elevation, m.
        // seed selects board batches. head selects the removable bay.
        void BoardFloor(V a, V c, float y, int seed, bool head = false)
        {
            float width = c.X-a.X, depth = c.Z-a.Z; // Floor dimensions, m.
            float bottom = y-(y==Deck ? .202f:.184f); // Underside, m.
            float sub = y-.035f; // Joint recess, m.
            V centre = (a+c)*.5f; // Centre, m.
            Box(Pile,centre+Y*((bottom+sub)*.5f),
                width-.003f,sub-bottom,depth-.003f);
            int rows = Math.Max(1,(int)Round(depth/.18f)); // Board count.
            float pitch = depth/rows; // Board width, m.
            int row = 0, band = 0; // Board and batch indices.
            while (row<rows)
            {
                int count = Math.Min(rows-row,13+(int)(7*H(seed,band+11))); // Boards.
                float lo = a.Z+pitch*row, hi = a.Z+pitch*(row+count); // m.
                int bays = head ? 1:Math.Max(1,(int)Round(width/6.53f)); // Sections.
                float left = a.X; // Previous joint, m.
                for (int i = 0; i < bays; i++) // Longitudinal section.
                {
                    int key = seed+band*137+i*17; // Variation index.
                    float right = i+1==bays ? c.X:
                        a.X+width*(i+1)/bays+.54f*R(key,26); // Joint, m.
                    float l = left+.007f, r = right-.007f; // Recessed ends, m.
                    float south = lo+.0015f, north = hi-.0015f; // Side edges, m.
                    V p = new V(l,y,south), q = new V(l,y,north); // West corners, m.
                    V w = new V(r,y,north), t = new V(r,y,south); // East corners, m.
                    V down = Y*.039f; // Plank depth, m.
                    float u = Floor(H(key,27)*24)/24f; // First board, repeats.
                    float v = H(key,28)*2.7f; // Grain offset, repeats.
                    float length = (r-l)/WorksScale(Planks); // Grain length, repeats.
                    Sheet(Planks,p,q,w,t,Y,u,u+count/24f,v,v+length);
                    Q(Pile,p,t,t-down,p-down,-Z);
                    Q(Pile,q,w,w-down,q-down,Z);
                    Q(Wood,p,q,q-down,p-down,-X);
                    Q(Wood,t,w,w-down,t-down,X);
                    Q(Pile,p-down,q-down,w-down,t-down,-Y);
                    left = right;
                }
                row += count;
                band++;
            }
        }

        struct WharfSnow
        {
            internal V Point; // Surface point, world m.
            internal float Cover; // Bare-board margin, m.
            internal float Wear; // Traffic margin, m.
            internal float Glaze; // Glazed-ice margin, m.
        }

        // a,b are field samples. t is an interpolation fraction.
        static WharfSnow SnowMix(WharfSnow a, WharfSnow b, float t)
        {
            return new WharfSnow
            {
                Point = V.Lerp(a.Point,b.Point,t),
                Cover = Mix(a.Cover,b.Cover,t),
                Wear = Mix(a.Wear,b.Wear,t),
                Glaze = Mix(a.Glaze,b.Glaze,t)
            };
        }

        // a is a sample. channel selects its signed distance, m.
        static float SnowValue(WharfSnow a, int channel) =>
            channel==0 ? a.Cover:channel==1 ? a.Wear:a.Glaze;

        // a,b straddle a contour. channel selects its field. floor is elevation, m.
        static WharfSnow SnowCross(WharfSnow a, WharfSnow b, int channel, float floor)
        {
            float d = SnowValue(a,channel), e = SnowValue(b,channel); // Distances, m.
            float t = Sat(d/(d-e)); // Intersection fraction.
            if (t<.0007f) t = 0;
            if (t>.9993f) t = 1;
            WharfSnow p = SnowMix(a,b,t); // Intersection.
            if (channel==0)
            {
                p.Point.Y = floor+Skin;
                p.Cover = 0;
                p.Wear = Max(.43f,p.Wear);
            }
            return p;
        }

        // e is chart easting, m. Result is lane northing, m.
        static float LaneNorth(float e)
        {
            float t = Sat((208-e)/77); // Shoreward fraction.
            return 300+2*t+Sin(PI*t)*(.74f*Sin(4.7f*t+.31f)+.32f*Sin(11*t));
        }

        // n is chart northing, m. Result is branch easting, m.
        static float BranchEast(float n) => 184.72f+.49f*Sin((n-300)*.21f);

        // p is a world point, m. s is a surface key.
        static UV WharfUV(V p, string s)
        {
            if (s!=Trodden) return Project(p,Y,s);
            float e = p.X+225, n = p.Z+396; // Chart coordinates, m.
            float d = n-LaneNorth(e), b = e-BranchEast(n); // Traffic offsets, m.
            if (n<320 && Abs(d)<2.7f)
                return new UV(e/5.76f,.5f+d/5.76f);
            if (n>302 && n<320 && Abs(b)<2.7f)
                return new UV(n/5.76f,.5f+b/5.76f);
            return Project(p,Y,s);
        }

        // e,n are chart coordinates, m. Result is wind deposit depth, m.
        static float HeadWave(float e, float n)
        {
            float along = (n-e)*.70710678f; // Along-wind coordinate, m.
            float cross = (n+e)*.70710678f; // Crosswind coordinate, m.
            float phase = cross/2.18f+.113f*Field(along*.41f,2771); // Cycles.
            float ripple = .5f+.5f*Sin(Turn*phase); // Small ridge fraction.
            float dune = Ease(-.51f,.82f,Noise(along*.34f,cross*.68f,2772)); // Dune fraction.
            return .031f+.061f*dune+.033f*ripple+.009f*Field(along*.9f,2773);
        }

        // p is an exposed surface point, m. fallback is a unit normal.
        static V HeadNormal(V p, V fallback)
        {
            float e = p.X+225, n = p.Z+396; // Chart coordinates, m.
            if (e<HeadCut || n>320) return fallback;
            float dx = (HeadWave(e+.065f,n)-HeadWave(e-.065f,n))/.13f; // East grade.
            float dz = (HeadWave(e,n+.065f)-HeadWave(e,n-.065f))/.13f; // North grade.
            float fade = Ease(.012f,.049f,p.Y-Deck); // Deposit fraction.
            return Unit(V.Lerp(fallback,Unit(Y-X*dx-Z*dz,Y),fade),Y);
        }

        // a,b,c are field vertices. s is the selected surface.
        void SnowFace(WharfSnow a, WharfSnow b, WharfSnow c, string s)
        {
            if (!WharfFace(a.Point,b.Point,c.Point)) return;
            V f = Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
            if (f.Y<0) f = -f;
            V normal = Unit(Y*.64f+f*.36f,Y); // Packed-snow normal.
            T(s,a.Point,b.Point,c.Point,Y,WharfUV(a.Point,s),
              WharfUV(b.Point,s),WharfUV(c.Point,s),
              HeadNormal(a.Point,normal),HeadNormal(b.Point,normal),
              HeadNormal(c.Point,normal));
        }

        // a,b are deposit rim samples. f is outside. y is floor elevation, m.
        void SnowSkirt(WharfSnow a, WharfSnow b, V f, float y)
        {
            V p = a.Point, q = b.Point; // Upper edge, m.
            if (V.DistanceSquared(Flat(p),Flat(q))<.000002f) return;
            V l = Flat(p)+Y*(y-.009f), r = Flat(q)+Y*(y-.009f); // Embedded edge, m.
            WharfQuad(Snow,p,q,r,l,f);
        }

        // a,b,c are field vertices. y is floor elevation, m. stage selects contour.
        void SnowTriangle(WharfSnow a, WharfSnow b, WharfSnow c, float y, int stage = 0)
        {
            if (!WharfFace(a.Point,b.Point,c.Point)) return;
            if (stage==3)
            {
                SnowFace(a,b,c,Ice);
                return;
            }
            bool ia = SnowValue(a,stage)>0; // First classification.
            bool ib = SnowValue(b,stage)>0; // Second classification.
            bool ic = SnowValue(c,stage)>0; // Third classification.
            int n = (ia ? 1:0)+(ib ? 1:0)+(ic ? 1:0); // Inside count.
            string outside = stage==1 ? Snow:Trodden; // Exterior material.
            if (n==0)
            {
                if (stage!=0) SnowFace(a,b,c,outside);
                return;
            }
            if (n==3)
            {
                SnowTriangle(a,b,c,y,stage+1);
                return;
            }
            bool lone = n==1; // Isolated vertex classification.
            if (ib==lone) (a,b,c) = (b,c,a);
            else if (ic==lone) (a,b,c) = (c,a,b);
            WharfSnow p = SnowCross(a,b,stage,y); // First intersection.
            WharfSnow q = SnowCross(a,c,stage,y); // Second intersection.
            float span = V.Distance(Flat(p.Point),Flat(q.Point)); // Contour length, m.
            bool broken = stage<2 && span>(stage==0 ? .54f:.91f)
                       && p.Point.X<HeadCut-225-.12f; // Interior contour refinement.
            if (broken)
            {
                WharfSnow m = SnowMix(p,q,.5f); // Contour midpoint.
                float noise = Noise(m.Point.X*1.31f,m.Point.Z*3.13f,2781); // Edge variation.
                WharfSnow towards = noise>0 ? a:
                    Abs(b.Point.X-m.Point.X)>Abs(c.Point.X-m.Point.X) ? b:c; // Inward sample.
                float fraction = .14f+.24f*Abs(noise); // Interior displacement fraction.
                m = SnowMix(m,towards,fraction);
                if (stage==0)
                {
                    m.Point.Y = y+Skin;
                    m.Cover = 0;
                    m.Wear = Max(.43f,m.Wear);
                    V first = Flat((p.Point+m.Point)*.5f-a.Point); // First edge direction.
                    V second = Flat((m.Point+q.Point)*.5f-a.Point); // Second edge direction.
                    SnowSkirt(p,m,lone ? first:-first,y);
                    SnowSkirt(m,q,lone ? second:-second,y);
                }
                else m.Wear = 0;
                if (lone)
                {
                    SnowTriangle(a,p,m,y,stage+1);
                    SnowTriangle(a,m,q,y,stage+1);
                    if (stage!=0)
                    {
                        SnowFace(p,b,m,outside);
                        SnowFace(b,c,m,outside);
                        SnowFace(c,q,m,outside);
                    }
                }
                else
                {
                    SnowTriangle(p,b,m,y,stage+1);
                    SnowTriangle(b,c,m,y,stage+1);
                    SnowTriangle(c,q,m,y,stage+1);
                    if (stage!=0)
                    {
                        SnowFace(a,p,m,outside);
                        SnowFace(a,m,q,outside);
                    }
                }
                return;
            }
            if (stage==0)
            {
                V f = Flat((p.Point+q.Point)*.5f-a.Point); // Outside direction.
                SnowSkirt(p,q,lone ? f:-f,y);
            }
            if (lone)
            {
                SnowTriangle(a,p,q,y,stage+1);
                if (stage!=0)
                {
                    SnowFace(p,b,c,outside);
                    SnowFace(p,c,q,outside);
                }
            }
            else
            {
                SnowTriangle(p,b,c,y,stage+1);
                SnowTriangle(p,c,q,y,stage+1);
                if (stage!=0) SnowFace(a,p,q,outside);
            }
        }

        // a,b are edge samples. f is outward. y is floor elevation, m.
        void BorderSnow(WharfSnow a, WharfSnow b, V f, float y)
        {
            if (a.Cover<=0 && b.Cover<=0) return;
            if (a.Cover<=0) a = SnowCross(a,b,0,y);
            if (b.Cover<=0) b = SnowCross(a,b,0,y);
            SnowSkirt(a,b,f,y);
        }

        // e,n and x,z are chart point and patch centre, m. a,b are radii, m.
        static float WorkPatch(float e, float n, float x, float z, float a, float b)
        {
            float u = (e-x)/a, v = (n-z)/b; // Normalised displacement.
            return (Sqrt(u*u+v*v)-1)*Min(a,b);
        }

        // e,n are chart coordinates, m. quay selects the upper working floor.
        static WharfSnow SnowSample(float e, float n, bool quay)
        {
            float y = quay ? Quay:Deck; // Support elevation, m.
            float broad = Noise(e*.116f,n*.123f,2701); // Large deposits.
            float grain = Noise(e*.73f,n*.69f,2702); // Edge variation.
            float scuff = Noise(e*.32f,n*.46f,2703); // Traffic variation.
            float finger = Noise(e*.29f,n*2.38f,2704); // Board-aligned tongues.
            float bay = Noise(e*.57f,n*.84f,2705); // Scalloped edge field.
            float cover, wear, glaze, h; // Signed distances and depth, m.
            if (quay)
            {
                float edge = Min(Min(n-326,350-n),Min(e-128,187-e)); // m.
                float track = Abs(n-330.1f-.55f*Sin(e*.21f)); // m.
                float slip = Abs(e-146); // m.
                wear = Max(1.67f-track,Min(2.35f-slip,334-n))+.19f*grain;
                cover = .13f+.78f*broad+.49f*grain-.24f*wear+.22f*finger+.17f*bay;
                cover = Max(cover,1.22f-edge+.32f*scuff);
                cover = Max(cover,132.2f-e+.34f*grain);
                cover = Max(cover,n-346.9f+.54f*broad);
                cover = Min(cover,WorkPatch(e,n,182,330.6f,3.4f,3.1f)+.3f*scuff);
                cover = Min(cover,Max(slip-1.36f,n-330.9f)+.17f*grain);
                wear = Max(wear,.74f+.23f*grain-cover);
                glaze = .67f*scuff+.19f*grain-.56f;
                h = Mix(.046f+.012f*scuff,.17f+.061f*broad+.025f*grain,
                        Ease(-.41f,.61f,-wear));
            }
            else
            {
                float d = n-LaneNorth(e); // Main lane offset, m.
                float b = e-BranchEast(n); // Branch offset, m.
                float main = 1.86f-Abs(d); // Main lane margin, m.
                float branch = Min(1.7f-Abs(b),n-299.7f); // Branch margin, m.
                float traffic = Max(main,branch); // Traffic envelope, m.
                float rut = Min(Abs(Abs(d)-.78f),
                                n>300 ? Abs(Abs(b)-.78f):20); // Rut distance, m.
                float raised = 1-Ease(.031f,.126f,Abs(rut-.186f)); // Shoulder fraction.
                float trough = 1-Ease(.053f,.139f,rut); // Wheel compression.
                float pad = WorkPatch(e,n,198.4f,288.7f,8.1f,3.72f); // Gear apron, m.
                pad = Min(pad,WorkPatch(e,n,197.1f,312.1f,7.24f,3.63f));
                pad = Min(pad,WorkPatch(e,n,168.8f,287.6f,7.25f,3.63f));
                pad = Min(pad,WorkPatch(e,n,170.4f,312.6f,10.3f,3.24f));
                pad = Min(pad,WorkPatch(e,n,146.2f,287.4f,7.12f,3.29f));
                pad = Min(pad,WorkPatch(e,n,204.8f,300,4.47f,2.73f));
                pad = Min(pad,WorkPatch(e,n,151.8f,301.5f,3.66f,1.72f));
                pad = Min(pad,WorkPatch(e,n,180.6f,300.4f,2.43f,1.51f));
                cover = Min(pad+.52f*grain+.34f*scuff+.42f*finger+.39f*bay,
                            1.08f+1.12f*broad+.41f*scuff+.26f*grain+.24f*finger);
                cover = Min(cover,1.34f-.48f*Max(traffic,0)+.52f*scuff+.22f*grain);
                cover = Max(cover,.71f-Min(n-283,317-n)+.28f*grain);
                cover = Max(cover,132.4f-e+.48f*scuff);
                wear = Max(traffic+.12f*grain+.078f*scuff,
                           .79f+.24f*grain+.19f*finger+.12f*bay-cover);
                glaze = .59f*scuff+.22f*grain-.57f+.18f*trough;
                float packed = .061f+.009f*scuff+.007f*grain
                             -.039f*trough+.046f*raised; // m.
                float clean = .151f+.058f*broad+.032f*grain; // m.
                h = Mix(packed,clean,Ease(-.34f,.62f,-wear));
                float head = Ease(207.1f,HeadCut,e); // Head transition.
                float step = WorkPatch(e,n,212.6f,300,2.41f,3.97f)
                           +.28f*grain+.24f*finger+.18f*bay; // Footfall margin, m.
                float inset = .275f+.16f*Field(n*.91f,2710)
                             +.054f*Field(n*2.7f,2711); // Edge setback, m.
                float front = 213.68f-e-inset; // Head margin, m.
                float headCover = Min(step,front*2.8f); // Head deposit, m.
                float headWear = .74f+.18f*grain-step; // Berth traffic, m.
                float headDepth = Max(.03f,Min(.14f,HeadWave(e,n))); // m.
                headDepth = Mix(headDepth,.033f+.009f*scuff,Ease(-.12f,.62f,headWear));
                h = Mix(h,headDepth,head);
                cover = Mix(cover,headCover,head);
                wear = Mix(wear,headWear,head);
                glaze = Mix(glaze,-1,head);
            }
            h = Mix(Skin,Max(Skin,Min(.25f,h)),Ease(0,.67f,cover));
            return new WharfSnow
            {
                Point = WharfPoint(e,n,y+h), Cover = cover, Wear = wear, Glaze = glaze
            };
        }

        // lo,hi are chart limits, m. focus is lane centre, m.
        // fine selects tyre samples. head selects east-edge spacing.
        static List<float> SnowAxis(float lo, float hi, float focus, bool fine,
                                   bool head = false)
        {
            var axis = new List<float>(84); // Chart positions, m.
            axis.Add(lo);
            axis.Add(lo+.29f);
            float start = lo+.29f, finish = hi-(head ? .58f:.29f); // Interior, m.
            // a,b are interval bounds, m.
            void Fill(float a, float b)
            {
                if (b<=a) return;
                int count = Math.Max(1,(int)Ceiling((b-a)/(head ? .49f:1.44f))); // Intervals.
                for (int k = 1; k <= count; k++) // Interior sample.
                    axis.Add(Mix(a,b,(float)k/count));
            }
            if (fine && focus-3>start && focus+3<finish)
            {
                Fill(start,focus-3);
                float[] offsets = { -2.28f,-1.87f,-1.42f,-1.12f,-.97f,-.78f,
                    -.59f,-.41f,0,.41f,.59f,.78f,.97f,1.12f,1.42f,1.87f,2.28f,3 }; // m.
                for (int i = 0; i < offsets.Length; i++) // Wheel sample.
                    axis.Add(focus+offsets[i]);
                Fill(focus+3,finish);
            }
            else Fill(start,finish);
            if (head)
            {
                axis.Add(hi-.31f);
                axis.Add(hi-.104f);
            }
            axis.Add(hi);
            return axis;
        }

        // p is a bare-board location, m. seed selects the detached deposit.
        void SnowIsland(V p, int seed)
        {
            const int sides = 11; // Perimeter samples.
            float a = .24f+.52f*H(seed,1); // Along-board radius, m.
            float b = .1f+.2f*H(seed,2); // Cross-board radius, m.
            V crown = p+Y*(.016f+.014f*H(seed,3)); // Thin middle, m.
            V[] rim = new V[sides]; // Ragged edge on the boards, m.
            for (int i = 0; i < sides; i++) // Perimeter station.
            {
                float t = Turn*i/sides; // Rad.
                float reach = .48f+.52f*H(seed,i+61); // Radius multiplier.
                rim[i] = p+X*(a*reach*Cos(t))+Z*(b*reach*Sin(t))+Y*.007f;
            }
            for (int i = 0; i < sides; i++) // Perimeter interval.
                Tri(Snow,crown,rim[i],rim[(i+1)%sides],Y);
        }

        // a,c are opposite floor corners, m. quay and head select the floor region.
        void SnowFloor(V a, V c, bool quay, bool head)
        {
            float west = a.X+225, east = c.X+225; // Chart eastings, m.
            float south = a.Z+396, north = c.Z+396; // Chart northings, m.
            float y = quay ? Quay:Deck; // Floor elevation, m.
            List<float> xs = SnowAxis(west,east,184.72f,!quay&&!head,head); // m.
            List<float> zs = SnowAxis(south,north,300,!quay); // m.
            int nx = xs.Count, nz = zs.Count; // Grid dimensions.
            WharfSnow[,] grid = new WharfSnow[nx,nz]; // Surface samples.
            int islands = 0, holes = 0; // Small exposure counts.
            for (int i = 0; i < nx; i++) // East sample.
            for (int j = 0; j < nz; j++) // North sample.
            {
                float e = xs[i], n = zs[j]; // Chart point, m.
                if (!quay)
                {
                    n += (LaneNorth(e)-300)*(1-Ease(3,12,Abs(n-300)));
                    if (!head)
                        e += (BranchEast(n)-184.72f)*(1-Ease(3,10,Abs(e-184.72f)));
                }
                WharfSnow sample = SnowSample(e,n,quay); // Deposit sample.
                int key = i*197+j*17+(quay ? 11500:head ? 12300:13100); // Variation index.
                bool interior = i>1 && i<nx-2 && j>1 && j<nz-2; // Interior station.
                if (interior && !head && sample.Cover>.28f && sample.Cover<.97f &&
                    H(key,51)>.978f && holes<(quay ? 4:13))
                {
                    sample.Cover = -.073f-.087f*H(key,52);
                    sample.Wear = .69f;
                    sample.Point.Y = y+Skin;
                    holes++;
                }
                if (interior && sample.Cover<-.15f && sample.Cover>-.74f &&
                    H(key,53)>.81f && islands<(quay ? 7:head ? 5:25))
                {
                    SnowIsland(WharfPoint(e,n,y),key);
                    islands++;
                }
                grid[i,j] = sample;
            }
            for (int i = 0; i < nx-1; i++) // East interval.
            for (int j = 0; j < nz-1; j++) // North interval.
            {
                WharfSnow p = grid[i,j], q = grid[i+1,j]; // South samples.
                WharfSnow r = grid[i+1,j+1], t = grid[i,j+1]; // North samples.
                if (head && zs[j+1]-zs[j]>1.03f)
                {
                    WharfSnow left = SnowMix(p,t,.5f); // Western midpoint.
                    WharfSnow right = SnowMix(q,r,.5f); // Eastern midpoint.
                    if (i>0)
                        left = SnowSample(left.Point.X+225,left.Point.Z+396,false);
                    right = SnowSample(right.Point.X+225,right.Point.Z+396,false);
                    SnowTriangle(p,q,right,y);
                    SnowTriangle(p,right,left,y);
                    SnowTriangle(left,right,r,y);
                    SnowTriangle(left,r,t,y);
                    if (i==nx-2)
                    {
                        BorderSnow(q,right,X,y);
                        BorderSnow(right,r,X,y);
                    }
                }
                else
                {
                    if (((i+j)&1)==0)
                    {
                        SnowTriangle(p,q,r,y);
                        SnowTriangle(p,r,t,y);
                    }
                    else
                    {
                        SnowTriangle(p,q,t,y);
                        SnowTriangle(q,r,t,y);
                    }
                    if (i==nx-2 && (head||quay)) BorderSnow(q,r,X,y);
                }
                if (j==0) BorderSnow(p,q,-Z,y);
                if (j==nz-2) BorderSnow(t,r,Z,y);
                if (i==0 && !head) BorderSnow(p,t,-X,y);
            }
        }

        // p is the embedded block centre, m. r is radius, m.
        // seed selects a tilted irregular eight-face fragment.
        void PloughBlock(V p, float r, int seed)
        {
            float angle = Turn*H(seed,1); // Rad.
            V u = X*Cos(angle)+Z*Sin(angle), v = Z*Cos(angle)-X*Sin(angle); // Axes.
            V high = p+Y*(r*.78f)+u*(r*.29f)+v*(r*.18f); // Upper corner, m.
            V low = p-Y*(r*.74f)-u*(r*.13f); // Embedded tip, m.
            V[] rim = new V[4]; // Broken perimeter, m.
            for (int i = 0; i < 4; i++) // Fragment corner.
            {
                float t = Turn*i/4+.14f*R(seed,i+2); // Rad.
                rim[i] = p+(u*Cos(t)+v*(.72f*Sin(t)))*r*(.79f+.2f*H(seed,i+6))
                       +Y*(r*(.08f+.34f*R(seed,i+11)));
            }
            for (int i = 0; i < 4; i++) // Fragment side.
            {
                int k = (i+1)%4; // Next corner.
                V f = Flat(rim[i]+rim[k]-2*p); // Outside.
                Tri(Snow,high,rim[i],rim[k],f+Y*r);
                Tri(Snow,low,rim[k],rim[i],f-Y*r);
            }
        }

        // e is the centre easting, m. sign selects the lane side.
        // count is fragment count. seed selects the cluster.
        void BlockCluster(float e, float sign, int count, int seed)
        {
            for (int i = 0; i < count; i++) // Fragment.
            {
                float x = e+1.08f*R(seed,i+1); // Chart easting, m.
                float z = LaneNorth(x)+sign*(2.06f+.41f*H(seed,i+21)); // Chart northing, m.
                float r = .081f+.17f*H(seed,i+41); // Radius, m.
                WharfSnow field = SnowSample(x,z,false); // Local snow support.
                float support = field.Cover>0 ? field.Point.Y:Deck; // Elevation, m.
                PloughBlock(WharfPoint(x,z,support-.019f),r,seed*13+i);
            }
        }

        // a,b are crest endpoints, m. f points away from the lane.
        // spread and rise are profile dimensions, m. seed selects shape.
        // lane selects a wandering traffic-side profile.
        void SnowBank(V a, V b, V f, float spread, float rise, int seed,
                      bool lane = false)
        {
            float length = V.Distance(a,b); // m.
            int count = Math.Max(4,(int)Ceiling(length/(lane ? .89f:1.05f))); // Intervals.
            float[] offset = { -.74f,-.48f,-.24f,0,.37f,.86f,1.48f }; // Width fractions.
            float[] height = { 0,.31f,.81f,1,.85f,.37f,0 }; // Depth fractions.
            V[,] g = new V[count+1,7]; // Deposit positions, m.
            V[,] normal = new V[count+1,7]; // Shading normals.
            for (int i = 0; i <= count; i++) // Crest station.
            {
                float t = (float)i/count, d = length*t; // Fraction and distance, m.
                float fade = Ease(0,Min(2.38f,length*.33f),Min(d,length-d)); // End taper.
                float h = rise*fade*(.88f+.117f*Field(d/2.31f,seed)
                          +.084f*Field(d/.92f,seed+1)); // Crest depth, m.
                float w = spread*(.92f+.15f*Field(d/2.71f,seed+2)); // Half-width, m.
                V p = V.Lerp(a,b,t); // Nominal crest, m.
                if (lane)
                {
                    float wander = .39f+.61f*Field(d/3.13f,seed+3)
                                 +.26f*Field(d/1.83f,seed+4); // m.
                    p += f*Max(-.22f,Min(1.34f,wander));
                    w *= 1+.31f*(1-fade);
                }
                else p += f*(.14f*Field(d/1.69f,seed+3));
                for (int j = 0; j < 7; j++) // Cross-section sample.
                {
                    float rough = j==1 || j==2 ? .057f*R(seed+i,j+9):0; // Broken face.
                    float edge = j==0 || j==6 ? .17f*Field(d,seed+j+6):0; // m.
                    V q = p+f*(w*offset[j]+edge); // Plan position at floor, m.
                    float baseDepth = .012f; // Local base depth, m.
                    if (lane)
                    {
                        WharfSnow field = SnowSample(q.X+225,q.Z+396,false); // Support.
                        float support = field.Cover>0 ? field.Point.Y-Deck:0; // Depth, m.
                        float blend = j==0 || j==6 ? 1:j==1 || j==5 ? .82f:.51f; // Blend.
                        baseDepth = Max(.007f,support*blend-.026f);
                    }
                    g[i,j] = q+Y*(baseDepth+h*Max(0,height[j]+rough));
                }
            }
            for (int i = 0; i <= count; i++) // Longitudinal sample.
            for (int j = 0; j < 7; j++) // Cross-bank sample.
            {
                V n = GridNormal(g,i,j,Y); // Geometric normal.
                normal[i,j] = j==0 || j==6 ? Unit(n+Y*4,Y):n;
            }
            for (int i = 0; i < count; i++) // Bank interval.
            {
                for (int j = 0; j < 6; j++) // Rounded profile.
                    SoftQuad(Snow,g[i,j],g[i+1,j],g[i+1,j+1],g[i,j+1],Y,
                             normal[i,j],normal[i+1,j],normal[i+1,j+1],normal[i,j+1]);
                for (int k = 0; k < 2; k++) // Buried side.
                {
                    int j = k*6; // Edge index.
                    V p = g[i,j], q = g[i+1,j]; // Rim, m.
                    V lowerP = Flat(p)+Y*(a.Y-.057f); // Embedded corner, m.
                    V lowerQ = Flat(q)+Y*(a.Y-.057f); // Embedded corner, m.
                    WharfQuad(Snow,p,q,lowerQ,lowerP,f*(2*k-1));
                }
                V drop = Y*(a.Y-.057f); // Base elevation vector, m.
                WharfQuad(Snow,Flat(g[i,0])+drop,Flat(g[i,6])+drop,
                          Flat(g[i+1,6])+drop,Flat(g[i+1,0])+drop,-Y);
            }
            for (int k = 0; k < 2; k++) // Bank end.
            {
                int i = k*count; // End station.
                V fwd = Unit(b-a,X)*(2*k-1); // Outside direction.
                for (int j = 0; j < 6; j++) // End profile interval.
                {
                    V p = g[i,j], q = g[i,j+1]; // Upper edge, m.
                    WharfQuad(Snow,p,q,Flat(q)+Y*(a.Y-.057f),
                              Flat(p)+Y*(a.Y-.057f),fwd);
                }
            }
        }

        // Interrupted plough runs and five isolated groups of broken snow.
        void PierBanks()
        {
            float[] south = { 132,144,147.4f,151.2f,154,166.8f,170.6f,181.7f,
                              185.3f,194.6f,198.7f,206.4f }; // Eastings, m.
            float[] north = { 131.7f,137.2f,140.1f,153.6f,158.1f,166.1f,
                              169.2f,179.6f,190.2f,194.1f,197.3f,206.6f }; // Eastings, m.
            float[] heights = { .29f,.69f,.24f,1.4f,.34f,.83f,
                                .62f,.23f,.97f,.39f,.31f,.88f }; // Crest heights, m.
            float[] gaps = { 2.82f,3.31f,2.71f,3.04f,3.45f,2.83f,
                             3.29f,2.82f,3.53f,2.91f,3.36f,2.77f }; // Lane offsets, m.
            for (int side = 0; side < 2; side++) // Traffic shoulder.
            {
                float sign = 2*side-1; // Northing sign.
                float[] ends = side==0 ? south:north; // Run limits, m.
                for (int i = 0; i < ends.Length; i+=2) // Plough run.
                {
                    float a = ends[i], b = ends[i+1]; // Eastings, m.
                    int key = 3101+side*31+i; // Variation index.
                    int indexRun = side*6+i/2; // Profile index.
                    float width = .77f+.42f*H(key,5); // Half-width, m.
                    V p = WharfPoint(a,LaneNorth(a)+sign*gaps[indexRun],Deck); // m.
                    V q = WharfPoint(b,LaneNorth(b)+sign*
                                    (gaps[indexRun]+.29f*R(key,9)),Deck); // m.
                    SnowBank(p,q,Z*sign,width,heights[indexRun],key,true);
                }
                float start = 303.52f; // Branch start, m.
                float finish = side==0 ? 315.55f:309.55f; // Branch end, m.
                SnowBank(WharfPoint(BranchEast(start)+sign*2.76f,start,Deck),
                         WharfPoint(BranchEast(finish)+sign*2.74f,finish,Deck),
                         X*sign,.82f,side==0 ? .76f:.51f,3230+side,true);
            }
            BlockCluster(148.9f,-1,5,3281);
            BlockCluster(161.4f,1,6,3282);
            BlockCluster(177.9f,-1,8,3283);
            BlockCluster(193.1f,1,4,3284);
            BlockCluster(202.7f,-1,5,3285);
            SnowBank(WharfPoint(131.5f,284.6f,Deck),WharfPoint(139,284.6f,Deck),
                     Z,.88f,1.07f,3260);
            SnowBank(WharfPoint(132,315.13f,Deck),WharfPoint(145.3f,315.13f,Deck),
                     Z,1.01f,1.1f,3261);
            SnowBank(WharfPoint(148.6f,315.61f,Deck),WharfPoint(154.9f,315.61f,Deck),
                     -Z,.84f,.61f,3264);
            SnowBank(WharfPoint(203.4f,315.48f,Deck),WharfPoint(207.1f,315.48f,Deck),
                     -Z,.77f,.84f,3262);
            Cushion(WharfPoint(206.21f,284.83f,Deck+.031f),X,Z,1.79f,1.32f,.79f,3263);
        }

        // site is a frozen spray attachment with dimensions in m.
        void Icicle(IceSite site)
        {
            const int sides = 4; // Droplet facets.
            V p = site.Point; // Root, m.
            float r = site.Radius, h = site.Length; // Radius and length, m.
            V bend = site.Along * (.025f * R(site.Seed, 401))
                   + site.Outer * (.013f + .021f * H(site.Seed, 402)); // m.
            V neck = p - Y * (h * .38f) + bend * .63f; // m.
            V tip = p - Y * h + bend; // m.
            float angle = Turn * H(site.Seed, 403); // Rad.
            for (int i = 0; i < sides; i++) // Facet.
            {
                float a = angle + Turn * i / sides; // Rad.
                float b = angle + Turn * ((i + 1) % sides) / sides; // Rad.
                V l = site.Along * Cos(a) + site.Outer * Sin(a); // Radial direction.
                V t = site.Along * Cos(b) + site.Outer * Sin(b); // Radial direction.
                V q = p + l * r + Y * .037f; // m.
                V w = p + t * r + Y * .037f; // m.
                V e = neck + t * (r * .53f); // m.
                V z = neck + l * (r * .53f); // m.
                Q(Ice, q, w, e, z, l + t);
                Tri(Ice, z, e, tip, l + t);
                Tri(Ice, p + Y * .037f, q, w, Y);
            }
        }

        // a,b are deck-edge corners, m. f is the outside direction.
        // pitch is group spacing, m. teeth is group size. seed selects shapes.
        void DockFringe(V a, V b, V f, float pitch, int teeth, int seed)
        {
            float length = V.Distance(a,b); // m.
            V axis = Unit(b-a,X); // Edge direction.
            int count = Math.Max(1,(int)Floor(length/pitch)); // Spray groups.
            for (int i = 0; i < count; i++) // Spray group.
            {
                int key = seed*113+i; // Variation index.
                float t = (i+.5f+.11f*R(key,1))/count; // Edge fraction.
                int n = teeth-(i%5==3 ? 2:0); // Droplet count.
                float step = .108f+.041f*H(key,2); // Root spacing, m.
                V p = V.Lerp(a,b,t)+f*.022f-Y*.031f; // Root, m.
                float span = (n-1)*step*.53f; // Half-length, m.
                Cylinder(Ice,p-axis*span,p+axis*span,.046f,.058f,4);
                for (int j = 0; j < n; j++) // Droplet.
                {
                    int id = key*13+j; // Shape index.
                    float x = (j-(n-1)*.5f)*step+.014f*R(id,3); // m.
                    dockIce.Add(new IceSite
                    {
                        Point = p+axis*x+f*(.013f*H(id,4)),
                        Along = axis, Outer = f,
                        Radius = .032f+.047f*H(id,5),
                        Length = j==n/2 ? .52f+.35f*H(id,6):.095f+.34f*H(id,7),
                        Seed = id, Rank = H(id,8)
                    });
                }
            }
        }

        // p is pile centre, m. top,radius are elevation and timber radius, m.
        // seed selects the cap.
        void TimberPile(V p, float top, float radius, int seed)
        {
            Cylinder(Pile,p+Y*Bed,p+Y*top,radius*1.08f,radius,6,false);
            float strap = top-.115f; // Band elevation, m.
            Cylinder(Steel,p+Y*strap,p+Y*(strap+.069f),
                     radius*1.039f,radius*1.039f,6,false);
            if (top>Deck+.1f)
                Drum(Snow,p+Y*(top-.009f),radius*.99f,radius*.72f,
                     .06f+.038f*H(seed,450),6);
        }

        // p is pile centre, m. f is outward. r is timber radius, m.
        // seed selects the frozen sleeve.
        void SpraySleeve(V p, V f, float r, int seed)
        {
            const int sides = 7; // Sleeve facets.
            V u = V.Cross(Y,f); // Tangential direction.
            V[] a = new V[sides], b = new V[sides], c = new V[sides]; // Rings, m.
            for (int i = 0; i < sides; i++) // Sleeve sample.
            {
                float t = Turn*i/sides; // Rad.
                V arm = f*Cos(t)+u*Sin(t); // Radius direction.
                float h = .29f+.16f*H(seed,1)+.038f*R(seed,i+3); // m.
                a[i] = p+arm*(r*1.06f+.034f)-Y*.064f;
                b[i] = p+arm*(r*1.06f+.047f)+Y*(.127f+.026f*R(seed,i+9));
                c[i] = p+arm*(r*1.04f+.021f)+Y*h;
            }
            for (int i = 0; i < sides; i++) // Sleeve face.
            {
                int k = (i+1)%sides; // Next sample.
                V outwards = Flat(a[i]+a[k]-2*p); // Outer direction.
                Q(Ice,a[i],a[k],b[k],b[i],outwards);
                Q(Ice,b[i],b[k],c[k],c[i],outwards);
                Tri(Ice,p+Y*.238f,c[i],c[k],Y);
                Tri(Ice,p-Y*.064f,a[k],a[i],-Y);
            }
            for (int i = 0; i < 2; i++) // Low spray teeth.
            {
                V outwards = Unit(f+u*(.58f*(2*i-1)),f); // Direction.
                Icicle(new IceSite
                {
                    Point = p+outwards*(r+.039f)+Y*.108f,
                    Along = V.Cross(Y,outwards), Outer = outwards,
                    Radius = .032f, Length = .12f+.17f*H(seed,i+25),
                    Seed = seed*37+i
                });
            }
        }

        // a,b are original outline endpoints, m. f is outward.
        // count,seed preserve original pile stations. quay,front select dimensions.
        // part selects unsplit edge, pier body or removable head.
        void FenderLine(V a, V b, V f, int count, int seed, bool quay,
                        bool front, int part)
        {
            V along = Unit(b-a,X); // Edge direction.
            float cut = HeadCut-225; // World easting, m.
            V last = V.Zero; // Previous pile, m.
            for (int i = 0; i < count; i++) // Original pile station.
            {
                V p = V.Lerp(a,b,(i+.5f)/count)+f*(quay ? .045f:.047f); // m.
                bool use = part==0 || (part==1 ? p.X<cut:p.X>=cut); // Selected bay.
                float r = quay ? .245f:(front ? .247f:.214f)+.039f*H(i,seed+1); // m.
                float top = quay ? 1.24f:i%4==1 ? .91f+.19f*H(i,seed+2):.52f; // m.
                if (use)
                {
                    TimberPile(p,top,r,seed+i);
                    if ((i+seed)%4==0) SpraySleeve(p,f,r,seed+i);
                    if (!quay && (front || i%3==1))
                    {
                        V o = p+f*.251f; // Fender centre, m.
                        Solid(Wood,o-Y*.22f,along*.165f,Y*.842f,f*.071f);
                        Solid(Steel,o+Y*.347f+f*.072f,along*.136f,Y*.037f,f*.016f);
                    }
                }
                if (!quay && i>0)
                {
                    V l = last-f*.09f+Y*((i&1)==0 ? .31f:-1.18f); // m.
                    V rgt = p-f*.09f+Y*((i&1)==0 ? -1.18f:.31f); // m.
                    bool draw = part==0 || (part==1 ? l.X<cut:rgt.X>cut); // Bay.
                    if (draw)
                    {
                        if (part!=0 && l.X<cut && rgt.X>cut)
                        {
                            V split = V.Lerp(l,rgt,(cut-l.X)/(rgt.X-l.X)); // m.
                            if (part==1) rgt = split-X*.052f;
                            else l = split+X*.052f;
                        }
                        Beam(Pile,l,rgt,.17f,.18f);
                    }
                }
                last = p;
            }
        }

        // a,b are edge endpoints, m. f is outside. quay selects the wharf structure.
        void EdgeRail(V a, V b, V f, bool quay)
        {
            V along = Unit(b-a,X); // Rail axis.
            V middle = (a+b)*.5f-f*(quay ? .116f:.12f); // m.
            float half = V.Distance(a,b)*.5f-.002f; // Half-length, m.
            Solid(Pile,middle+Y*(quay ? .871f:.244f),along*half,
                  Y*(quay ? .154f:.144f),f*(quay ? .115f:.133f));
        }

        // p is the bollard foot, m.
        void Bollard(V p)
        {
            Box(Steel,p+Y*.052f,.67f,.104f,.55f);
            Drum(Rust,p+Y*.096f,.178f,.151f,.397f,10);
            Drum(Steel,p+Y*.486f,.215f,.236f,.094f,10);
            for (int i = 0; i < 4; i++) // Base fastener.
            {
                float x = (i&1)==0 ? -.237f:.237f; // m.
                float z = (i&2)==0 ? -.18f:.18f; // m.
                Drum(Rust,p+X*x+Z*z+Y*.098f,.034f,.034f,.039f,5);
            }
        }

        // p is the post foot, m. arm is the inward direction.
        void YardLight(V p, V arm)
        {
            Drum(Pile,p,.213f,.164f,.43f,8);
            Drum(Steel,p+Y*.39f,.108f,.071f,5.03f,9);
            V o = p+Y*5.24f+arm*.94f; // Lantern canopy, m.
            Beam(Steel,p+Y*5.24f,o,.094f,.094f);
            Beam(Rust,p+Y*4.65f,o-arm*.16f,.053f,.053f);
            Drum(Steel,o-Y*.21f,.365f,.082f,.21f,10);
            Drum(Lamp,o-Y*.49f,.178f,.224f,.283f,10);
            Drum(Steel,o-Y*.535f,.20f,.20f,.048f,10);
            for (int i = 0; i < 4; i++) // Lantern guard.
            {
                float t = Turn*i/4; // Rad.
                V f = X*Cos(t)+Z*Sin(t); // Radius direction.
                Beam(Steel,o+f*.193f-Y*.50f,o+f*.232f-Y*.204f,.019f,.019f);
            }
        }

        // a,b,c,d are bearer region corners, m.
        void UnderDeck(V a, V b, V c, V d)
        {
            for (int i = 0; i < 5; i++) // Original bearer.
            {
                float t = (i+.5f)/5; // Cross-deck fraction.
                Beam(Pile,V.Lerp(a,d,t)+Y*.302f,V.Lerp(b,c,t)+Y*.302f,.255f,.266f);
            }
        }

        // Removable deck, deposit, ice, piles and bollards.
        void PierHead()
        {
            V[] o = IceStrait.Land[3]; // Original outline, m.
            V a = new V(HeadCut-225,0,o[0].Z), d = new V(HeadCut-225,0,o[3].Z); // m.
            V b = o[1], c = o[2]; // East corners, m.
            BoardFloor(a,c,Deck,4030,true);
            SnowFloor(a,c,false,true);
            UnderDeck(a+X*.002f,b,c,d+X*.002f);
            FenderLine(o[0],b,-Z,19,521,false,false,2);
            FenderLine(o[3],c,Z,19,541,false,false,2);
            FenderLine(b,c,X,10,561,false,true,0);
            EdgeRail(a,b,-Z,false);
            EdgeRail(d,c,Z,false);
            EdgeRail(b,c,X,false);
            DockFringe(a+Y*Deck,b+Y*Deck,-Z,1.8f,7,537);
            DockFringe(d+Y*Deck,c+Y*Deck,Z,2.1f,6,557);
            DockFringe(b+Y*Deck,c+Y*Deck,X,1.88f,8,577);
            for (int i = 0; i < 3; i++) // Original bollard.
                Bollard(WharfPoint(212.56f,287.6f+i*12.4f,Deck));
        }

        // p is a box base, m. u,v are plan axes. w,d,h are dimensions, m.
        // s is rim finish. cap selects exposed boxes. seed selects snow.
        void FishBox(V p, V u, V v, float w, float d, float h,
                     string s, bool cap, int seed)
        {
            V o = p+Y*(h*.5f); // Box centre, m.
            Solid(Planks,o,u*(w*.48f),Y*(h*.47f),v*(d*.48f));
            Solid(Pile,p+Y*.042f,u*(w*.505f),Y*.039f,v*(d*.505f));
            V rim = p+Y*(h-.073f); // Upper batten centre, m.
            V a = u*(w*.506f), b = v*(d*.506f), c = Y*.068f; // Batten half-axes, m.
            string band = s==Wood ? White:s; // Weathered band finish.
            for (int i = 0; i < 2; i++) // Opposite sides.
            {
                float sign = 2*i-1; // Face sign.
                V q = rim+b*sign, t = rim+a*sign; // Face centres, m.
                Sheet(band,q-a-c,q+a-c,q+a+c,q-a+c,v*sign,
                      .1f,.1f+w/Scale(band),.112f,.173f);
                Sheet(band,t-b-c,t+b-c,t+b+c,t-b+c,u*sign,
                      .2f,.2f+d/Scale(band),.112f,.173f);
                Solid(Pile,o+u*(sign*w*.425f)-v*(d*.485f),
                      u*.035f,Y*(h*.46f),v*.027f);
            }
            Panel(Planks,rim+c,a,b,Y);
            Panel(Planks,rim-c,a,b,-Y);
            if (cap)
                Cushion(p+Y*(h-.004f),u,v,w*.546f,d*.557f,
                        .147f+.105f*H(seed,6),seed,Snow,10);
        }

        // p is stack base, m. levels is box count. seed selects offsets.
        // w,d are dimensions, m.
        void BoxStack(V p, int levels, int seed, float w = 1.13f, float d = .79f)
        {
            const float h = .56f; // Box height, m.
            for (int i = 0; i < levels; i++) // Stack level.
            {
                float t = .13f*R(seed,i+1); // Rad.
                V u = X*Cos(t)+Z*Sin(t), v = Z*Cos(t)-X*Sin(t); // Box axes.
                V q = p+Y*(i*(h-.009f))+u*(.046f*R(seed,i+7)); // m.
                string s = (seed+i)%4==0 ? Red:(seed+i)%3==0 ? Yellow:Wood; // Finish.
                FishBox(q,u,v,w,d,h,s,i==levels-1,seed+i*31);
            }
        }

        // p is float centre, m. r is radius, m. s is finish.
        void FloatBall(V p, float r, string s)
        {
            const int count = 6; // Circumference samples.
            V[] lo = new V[count], hi = new V[count]; // Shoulder rings, m.
            for (int i = 0; i < count; i++) // Float station.
            {
                V arm = (X*Cos(Turn*i/count)+Z*Sin(Turn*i/count))*(r*.91f); // m.
                lo[i] = p+arm-Y*(r*.39f);
                hi[i] = p+arm+Y*(r*.39f);
            }
            for (int i = 0; i < count; i++) // Float face.
            {
                int j = (i+1)%count; // Next station.
                V f = Flat(lo[i]+lo[j]-2*p); // Outside direction.
                Q(s,lo[i],lo[j],hi[j],hi[i],f);
                Tri(s,p+Y*r,hi[i],hi[j],Y);
                Tri(s,p-Y*r,lo[j],lo[i],-Y);
            }
        }

        // p is coil centre, m. radius is outer radius, m. seed selects lay.
        void RopeCoil(V p, float radius, int seed)
        {
            for (int i = 0; i < 4; i++) // Rope turn.
            {
                float r = radius-.067f*(i%2); // Turn radius, m.
                V o = p+Y*(.046f+.063f*(i/2))+X*(.018f*R(seed,i)); // m.
                Loop(Wood,o,X,Z,r,r*.81f,.037f,11,3);
            }
            Cable(p+X*radius+Y*.09f,p+X*(radius+.82f)+Z*.42f+Y*.067f,
                  .025f,.027f,4,Wood);
        }

        // a,b are rail endpoints, m. depth is hanging length, m.
        // seed selects folds. brown selects a hemp net.
        void HungNet(V a, V b, float depth, int seed, bool brown)
        {
            const int count = 10; // Fold intervals.
            V u = Unit(b-a,X); // Rail axis.
            V f = Unit(V.Cross(Y,u),-Z); // Facing axis.
            V[,] g = new V[count+1,6]; // Closed drape, m.
            float phase = Turn*H(seed,1); // Fold phase, rad.
            string s = brown ? Wood:Net; // Finish.
            for (int i = 0; i <= count; i++) // Rail station.
            {
                float t = (float)i/count; // Rail fraction.
                float fold = .136f*Sin(13.7f*t+phase)+.077f*Sin(24*t+phase*.61f); // m.
                float sag = .17f*Sin(PI*t)+.039f*Sin(8*t+phase); // m.
                V top = V.Lerp(a,b,t)-Y*sag; // Rail contact, m.
                float drop = depth*(.79f+.14f*Sin(PI*t)+.105f*Sin(5.2f*t+phase)); // m.
                float toeY = Max(Deck+.084f,top.Y-drop); // Lower edge, m.
                V toe = Flat(top)+Y*toeY+f*(.38f+.19f*Sin(5*t+phase)); // m.
                g[i,0] = top-f*.15f+Y*.068f;
                g[i,1] = top+f*.135f+Y*.071f;
                g[i,2] = V.Lerp(top,toe,.49f)+f*(.24f+fold);
                g[i,3] = toe+f*(.139f+fold*.54f);
                g[i,4] = toe+f*(.034f+fold*.54f)+Y*.041f;
                g[i,5] = V.Lerp(top,toe,.49f)+f*(.096f+fold);
            }
            for (int i = 0; i < count; i++) // Fold interval.
            for (int j = 0; j < 6; j++) // Drape face.
            {
                int k = (j+1)%6; // Next section vertex.
                V outwards = j==0 ? Y:j==3 ? -Y:j<3 ? f:-f; // Outside.
                V n0 = Unit(outwards+u*(.28f*Cos(13.7f*i/count+phase)),outwards); // Normal.
                V n1 = Unit(outwards+u*(.28f*Cos(13.7f*(i+1)/count+phase)),outwards); // Normal.
                float x0 = i*.244f/Scale(s), x1 = (i+1)*.244f/Scale(s); // Repeats.
                Sheet(s,g[i,j],g[i+1,j],g[i+1,k],g[i,k],outwards,
                      x0,x1,0,V.Distance(g[i,j],g[i,k])/Scale(s),n0,n1);
            }
            for (int k = 0; k < 2; k++) // End closure.
            {
                int i = k*count; // Station.
                V outwards = u*(2*k-1); // End direction.
                WharfQuad(s,g[i,0],g[i,1],g[i,2],g[i,5],outwards);
                WharfQuad(s,g[i,5],g[i,2],g[i,3],g[i,4],outwards);
            }
        }

        // p is west rack foot, m. height is rail elevation above deck, m.
        // seed selects net bundles.
        void NetRack(V p, float height, int seed)
        {
            for (int i = 0; i < 5; i++) // Rack bent.
            {
                V foot = p+X*(2.58f*i); // m.
                V top = foot+Y*(height+.31f+.08f*R(i,seed))-Z*.09f; // m.
                Beam(Pile,foot-Y*.017f,top,.201f,.201f);
                Beam(Wood,foot+Z*.73f,top-Y*1.12f,.113f,.137f);
                Cushion(top,X,Z,.15f,.15f,.115f,seed+5+i,Snow,7);
                if (i==4) continue;
                V a = foot+Y*height-Z*.085f; // Rail end, m.
                V b = a+X*2.58f; // Rail end, m.
                Rod(Wood,a-X*.12f,b+X*.12f,.098f);
                Rod(Pile,a-Y*1.36f,b-Y*1.36f,.062f,5);
                if ((seed+i)%4==0)
                {
                    Cushion((a+b)*.5f-Y*.49f,X,Z,1.12f,.49f,.66f,seed+21+i,Net);
                    Cushion((a+b)*.5f+Y*.103f,X,Z,.93f,.39f,.21f,seed+28+i);
                    HungNet(a+X*.39f,b-X*.58f,1.57f,seed+i*9,true);
                }
                else
                {
                    float depth = 1.91f+1.18f*H(seed,i+31); // Hanging length, m.
                    HungNet(a+X*.071f,b-X*.082f,depth,seed+i*9,(seed+i)%5==1);
                    Cushion((a+b)*.5f+Y*.094f,X,Z,1.34f,.2f,.15f,seed+39+i);
                }
                for (int j = 0; j < 3; j++) // Cork line.
                {
                    V q = V.Lerp(a,b,(j+.53f)/3)-Z*.22f-Y*.2f; // m.
                    FloatBall(q,.143f,(j+i)%3==0 ? Red:Yellow);
                }
            }
        }

        // p is bundle centre, m. a,b,h are plan radii and top height, m.
        // seed selects folds in the half-cover.
        void NetCover(V p, float a, float b, float h, int seed)
        {
            const int nx = 6, nz = 5; // Cover samples per axis.
            V[,] top = new V[nx,nz], bottom = new V[nx,nz]; // Folded fabric, m.
            for (int i = 0; i < nx; i++) // Longitudinal fold.
            for (int j = 0; j < nz; j++) // Crosswise station.
            {
                float x = Mix(-.97f,.31f,i/(nx-1f)); // Length fraction.
                float z = Mix(-.94f,.94f,j/(nz-1f)); // Width fraction.
                float edge = Max(Abs(x),Abs(z)); // Distance across cover.
                float fold = .065f*Sin(i*2.74f+j*.61f+seed); // m.
                float y = h*(1.045f-.47f*edge*edge)+fold; // Cover elevation, m.
                V q = p+X*(x*a)+Z*(z*b)+Y*y; // m.
                top[i,j] = q;
                bottom[i,j] = q-Y*.027f;
            }
            SnowSheet(top,bottom,Y,-1,-1,Tarred);
            for (int i = 0; i < 2; i++) // Tie-down rope.
            {
                int k = i==0 ? 1:4; // Cover station.
                V last = p+X*((i==0 ? -.72f:.07f)*a)-Z*(b+.09f)+Y*.08f; // m.
                for (int j = 0; j < nz; j++) // Rope interval.
                {
                    V q = top[k,j]+Y*.029f; // m.
                    LightRod(Wood,last,q,.027f);
                    last = q;
                }
                LightRod(Wood,last,Flat(last)+Z*.137f+Y*(p.Y+.071f),.027f);
            }
        }

        // Parallel drying racks and seven individually shaped bundles.
        void NetYard()
        {
            NetRack(WharfPoint(193.12f,284.81f,Deck),2.91f,4310);
            NetRack(WharfPoint(190.83f,288.63f,Deck),3.27f,4341);
            float[] east = { 192.08f,195.01f,198.74f,202.02f,193.34f,196.3f,199.43f }; // m.
            float[] north = { 286.58f,286.71f,286.46f,286.74f,290.26f,290.71f,290.39f }; // m.
            float[] heights = { .71f,1.31f,.92f,1.46f,1.14f,.69f,1.03f }; // m.
            float[] radii = { 1.58f,1.72f,1.39f,1.64f,1.84f,1.56f,1.77f }; // m.
            for (int i = 0; i < 7; i++) // Net bundle.
            {
                V q = WharfPoint(east[i],north[i],Deck); // Centre, m.
                float h = heights[i], a = radii[i]; // Height and radius, m.
                float b = i==0 || i==5 ? .72f:.89f+.15f*H(i,4369); // Width radius, m.
                float angle = .23f*R(i,4370); // Rad.
                V u = X*Cos(angle)+Z*Sin(angle), v = Z*Cos(angle)-X*Sin(angle); // Axes.
                bool tarp = i==1 || i==6; // Covered bundle.
                Cushion(q+Y*.036f,u,v,a,b,h*.82f,4374+i,Net,11);
                Cushion(q+Y*(h*.34f)+u*(.38f*R(i,4376))+v*(.17f*R(i,4377)),
                        u,v,a*(.59f+.2f*H(i,4380)),b*.8f,h*.68f,4381+i,Net,10);
                if (tarp) NetCover(q,a,b,h,4390+i);
                V cap = q+Y*(h*.905f)-u*(a*(tarp ? .34f:.13f))+v*.083f; // m.
                Cushion(cap,u,v,a*(tarp ? .49f:.67f),b*.73f,
                        .126f+.137f*H(i,4387),4388+i,Snow,10);
                if (i%2==0) Lee(q,a,b,.39f,4400+i*3);
            }
            for (int i = 0; i < 3; i++) // Float bunch.
            {
                V q = WharfPoint(i==0 ? 193.13f:i==1 ? 201.94f:198.19f,
                                  i==0 ? 287.44f:i==1 ? 287.66f:291.27f,Deck); // m.
                for (int j = 0; j < 4; j++) // Float.
                {
                    V arm = X*((j%3-1)*.293f)+Z*(.086f*R(i,j+8)); // m.
                    FloatBall(q+arm+Y*(j==3 ? .415f:.174f),
                              .158f+.019f*H(i,j+14),(i+j)%3==0 ? Yellow:Red);
                }
                Cable(q-X*.42f+Y*.22f,q+X*.51f+Y*.26f,.12f,.021f,4,Wood);
            }
            RopeCoil(WharfPoint(204.61f,287.89f,Deck+.026f),.66f,4410);
            RopeCoil(WharfPoint(204.73f,286.53f,Deck+.034f),.46f,4411);
            BoxStack(WharfPoint(190.34f,285.52f,Deck),3,4420);
            BoxStack(WharfPoint(189.17f,285.6f,Deck),2,4423);
            Lee(WharfPoint(195.6f,288.8f,Deck),4.31f,.73f,.63f,4430);
        }

        // p is pot base, m. t is basket rotation, rad. cap selects the top basket.
        // seed selects its accumulation.
        void CrabPot(V p, float t, bool cap, int seed)
        {
            const float h = .79f; // Basket height, m.
            const float r = .81f; // Lower radius, m.
            const float top = .611f; // Upper radius, m.
            const int count = 8; // Frame bays.
            V[] a = new V[count], b = new V[count]; // Hoop vertices, m.
            for (int i = 0; i < count; i++) // Hoop station.
            {
                float angle = t+Turn*i/count; // Rad.
                V f = X*Cos(angle)+Z*Sin(angle); // Radius direction.
                a[i] = p+f*r+Y*.051f;
                b[i] = p+f*top+Y*(h-.039f);
            }
            Loop(Steel,p+Y*.051f,X,Z,r,r,.044f,8,3);
            Loop(Steel,p+Y*(h-.039f),X,Z,top,top,.041f,8,3);
            for (int i = 0; i < count; i++) // Open basket bay.
            {
                int k = (i+1)%count; // Next bay.
                LightRod(Pile,a[i],b[i],.034f);
                LightRod(Net,a[i],b[k],.023f);
                if ((i&1)==0) LightRod(Net,a[k],b[i],.021f);
            }
            Loop(Net,p+Y*.381f,X,Z,.716f,.716f,.028f,8,3);
            if (cap)
            {
                Loop(Wood,p+Y*(h-.012f),X,Z,.231f,.231f,.035f,8,3);
                for (int i = 0; i < 4; i++) // Top spokes.
                {
                    V f = Unit(Flat(b[2*i]-p),X); // Radius direction.
                    LightRod(Net,b[2*i],p+f*.228f+Y*(h-.012f),.028f);
                }
                Cushion(p+Y*(h-.013f)-X*.042f,X,Z,.695f,.684f,.247f,seed);
            }
        }

        // Five stacks in three staggered ranks, sixteen open crab pots.
        void PotYard()
        {
            float[] east = { 193.14f,195.02f,194.09f,196.01f,195.14f }; // Chart m.
            float[] north = { 315.47f,315.4f,313.78f,313.64f,312.03f }; // Chart m.
            for (int i = 0; i < east.Length; i++) // Pot stack.
            {
                V p = WharfPoint(east[i],north[i],Deck); // Base, m.
                int levels = i==1 ? 4:3; // Basket count.
                for (int k = 0; k < levels; k++) // Basket level.
                {
                    V q = p+Y*(k*.776f)+X*(k*.036f*R(i,4510+k))
                          +Z*(k*.029f*R(i,4519+k)); // m.
                    CrabPot(q,.22f*i+.17f*k,k==levels-1,4520+7*i+k);
                }
                Lee(p,.82f,.72f,.41f+.17f*H(i,4521),4530+i*3);
            }
            for (int i = 0; i < 5; i++) // First fish-box rank.
            {
                V p = WharfPoint(197.37f+1.27f*i,315.21f-.13f*(i%2),Deck); // m.
                BoxStack(p,2+(i%3==1 ? 1:0),4550+i*5);
            }
            for (int i = 0; i < 4; i++) // Second fish-box rank.
                BoxStack(WharfPoint(197.67f+i*1.31f,314.16f,Deck),
                         i%2==0 ? 3:2,4590+i*7);
            BoxStack(WharfPoint(201.82f,313.11f,Deck),2,4582);
            RopeCoil(WharfPoint(198.42f,312.71f,Deck+.036f),.55f,4584);
            Lee(WharfPoint(200.1f,315.1f,Deck),2.86f,.75f,.51f,4598);
        }

        // p is barrel base, m. seed selects finish. lying selects horizontal storage.
        void OilBarrel(V p, int seed, bool lying = false)
        {
            string s = seed%3==0 ? Steel:Red; // Finish.
            V axis = lying ? X:Y; // Barrel axis.
            V o = lying ? p-X*.47f+Y*.339f:p; // First end, m.
            Rod(s,o,o+axis*.94f,.322f,8);
            for (int i = 0; i < 3; i++) // Rolled hoop.
            {
                float d = .067f+.407f*i; // Axial offset, m.
                Rod(Steel,o+axis*d,o+axis*(d+.041f),.338f,8);
            }
            if (lying)
                Cushion(p+Y*.618f,X,Z,.503f,.261f,.155f,seed,Snow,8);
            else
            {
                Drum(Steel,p+Y*.925f+X*.16f,.055f,.052f,.056f,5);
                Cushion(p+Y*.928f,X,Z,.36f,.35f,.115f+.08f*H(seed,1),seed,Snow,8);
            }
        }

        // o is the tank axis centre, m. seed selects its iron UV offset.
        void TankShell(V o, int seed)
        {
            const int sides = 16; // Smooth circumference samples.
            float[] x = { -2.49f,-2.435f,-2.318f,-2.175f,2.175f,2.318f,2.435f,2.49f }; // m.
            float[] radius = { .23f,.64f,.924f,1.02f,1.02f,.924f,.64f,.23f }; // m.
            float[] axial = { -.984f,-.86f,-.49f,0,0,.49f,.86f,.984f }; // Axial normals.
            V[,] g = new V[8,sides], normals = new V[8,sides]; // Rings, m, and normals.
            for (int i = 0; i < 8; i++) // Axial station.
            for (int j = 0; j < sides; j++) // Circumference station.
            {
                float angle = Turn*j/sides; // Rad.
                V f = Y*Cos(angle)+Z*Sin(angle); // Radial direction.
                g[i,j] = o+X*x[i]+f*radius[i];
                normals[i,j] = Unit(X*axial[i]+f*Sqrt(Max(0,1-axial[i]*axial[i])),f);
            }
            float offset = H(seed,22); // Iron texture phase, repeats.
            for (int i = 0; i < 7; i++) // Axial interval.
            for (int j = 0; j < sides; j++) // Circumference interval.
            {
                int k = (j+1)%sides; // Next station.
                V a = g[i,j], b = g[i,k], c = g[i+1,k], d = g[i+1,j]; // m.
                V na = normals[i,j], nb = normals[i,k]; // Near normals.
                V nc = normals[i+1,k], nd = normals[i+1,j]; // Far normals.
                V f = na+nb+nc+nd; // Desired outside.
                float u0 = offset+j*5.5f/sides, u1 = offset+(j+1)*5.5f/sides; // Repeats.
                float v0 = x[i]*.92f, v1 = x[i+1]*.92f; // Repeats.
                if (i!=3) // Dished ends are mapped flat, so the finish has no star.
                {
                    V end = X*(i<3 ? -1:1); // End direction.
                    UV ua = Project(a,end,Steel), uc = Project(c,end,Steel); // Repeats.
                    T(Steel,a,b,c,f,ua,Project(b,end,Steel),uc,na,nb,nc);
                    T(Steel,a,c,d,f,ua,uc,Project(d,end,Steel),na,nc,nd);
                    continue;
                }
                T(Steel,a,b,c,f,new UV(u0,v0),new UV(u1,v0),new UV(u1,v1),na,nb,nc);
                T(Steel,a,c,d,f,new UV(u0,v0),new UV(u1,v1),new UV(u0,v1),na,nc,nd);
            }
            for (int end = 0; end < 2; end++) // Dished head.
            {
                int ring = end*7; // End ring index.
                V f = X*(2*end-1); // Outward direction.
                V centre = o+f*2.501f; // End centre, m.
                for (int j = 0; j < sides; j++) // Head sector.
                {
                    int k = (j+1)%sides; // Next station.
                    V a = g[ring,j], b = g[ring,k]; // m.
                    T(Steel,centre,a,b,f,Project(centre,f,Steel),Project(a,f,Steel),
                      Project(b,f,Steel),f,normals[ring,j],normals[ring,k]);
                }
            }
        }

        // p is the tank stand centre on deck, m. seed selects the deposit.
        void FuelTank(V p, int seed)
        {
            for (int i = 0; i < 2; i++) // Stand bent.
            {
                V foot = p+X*((2*i-1)*1.53f); // m.
                for (int j = 0; j < 2; j++) // Stand leg.
                {
                    V q = foot+Z*((2*j-1)*.78f); // m.
                    Box(Pile,q+Y*.68f,.24f,1.39f,.24f);
                }
                Beam(Wood,foot-Z*1.05f+Y*1.29f,foot+Z*1.05f+Y*1.29f,.24f,.26f);
                Beam(Pile,foot-Z*.76f+Y*.16f,foot+Z*.76f+Y*1.27f,.14f,.15f);
            }
            for (int i = 0; i < 2; i++) // Longitudinal rails.
            {
                V q = p+Z*((2*i-1)*.55f)+Y*1.42f; // m.
                Beam(Wood,q-X*2.22f,q+X*2.22f,.23f,.21f);
            }
            V centre = p+Y*2.34f; // Tank axis, m.
            TankShell(centre,seed);
            for (int i = 0; i < 3; i++) // Tank strap.
            {
                float x = (i-1)*1.73f; // Offset, m.
                Rod(Pile,centre+X*(x-.052f),centre+X*(x+.052f),1.044f,16);
            }
            V filler = centre-X*1.32f+Y*.94f; // Filler base, m.
            Drum(Steel,filler,.24f,.22f,.41f,10);
            Drum(Steel,filler+Y*.385f,.28f,.269f,.091f,10);
            Beam(Steel,filler-X*.129f+Y*.51f,filler+X*.129f+Y*.51f,.061f,.058f);
            Cushion(centre+Y*.909f-X*.16f,X,Z,2.37f,.76f,.41f,seed,Snow,12);
            V ladder = p+X*1.27f+Z*1.064f; // Ladder centre, m.
            for (int i = 0; i < 2; i++) // Ladder rail.
            {
                V q = ladder+X*((2*i-1)*.254f); // m.
                Rod(Steel,q+Y*.17f,q+Y*3.62f,.036f,5);
                Rod(Steel,q+Y*3.62f,q-Z*.76f+Y*3.62f,.036f,5);
                Rod(Steel,q-Z*.76f+Y*3.62f,q-Z*.76f+Y*3.29f,.036f,5);
            }
            for (int i = 0; i < 9; i++) // Ladder rung.
            {
                V q = ladder+Y*(.34f+.33f*i); // m.
                LightRod(Steel,q-X*.258f,q+X*.258f,.034f);
            }
            Lee(p,2.39f,1.17f,.76f,seed+1);
        }

        // Twin tanks, pump, twelve drums and the watchman's stove hut.
        void FuelYard()
        {
            V p = WharfPoint(167.6f,285.74f,Deck); // First stand, m.
            FuelTank(p,4641);
            FuelTank(WharfPoint(167.07f,288.49f,Deck),4645);
            for (int i = 0; i < 9; i++) // Standing drums.
            {
                float e = 170.92f+(i%5)*.735f; // Chart m.
                float n = 284.41f+(i/5)*.793f+.032f*R(i,4650); // Chart m.
                OilBarrel(WharfPoint(e,n,Deck),4651+i);
            }
            for (int i = 0; i < 3; i++) // Horizontal barrels.
            {
                V q = WharfPoint(172.43f+i*1.12f,286.63f,Deck); // m.
                OilBarrel(q,4664+i,true);
                for (int k = 0; k < 2; k++) // Timber chock.
                    Box(Pile,q+Z*((2*k-1)*.296f)+Y*.079f,.76f,.164f,.123f);
            }
            V pump = WharfPoint(170.62f,286.36f,Deck); // Pump foot, m.
            Drum(Steel,pump,.21f,.15f,.38f,8);
            Drum(Red,pump+Y*.34f,.12f,.137f,1.28f,8);
            V axle = pump+Y*1.58f; // Handle pivot, m.
            Rod(Steel,axle-Z*.23f,axle+Z*.23f,.117f);
            Beam(Steel,axle-X*.19f,axle+X*.61f+Y*.32f,.063f,.075f);
            Rod(Wood,axle+X*.56f+Y*.31f,axle+X*.9f+Y*.45f,.061f);
            Rod(Steel,p+X*2.18f+Y*1.9f,pump+Y*1.08f,.068f);
            Cable(pump+Y*1.24f+Z*.08f,pump+X*.82f+Y*.59f,.62f,.042f,7);
            Lee(WharfPoint(172,285,Deck),1.54f,.85f,.47f,4684);
            V hut = WharfPoint(157.34f,286.37f,Deck); // Watch hut, m.
            Box(Stone,hut+Y*.13f,3.08f,.31f,2.48f);
            GableShell(hut,X,Z,1.5f,1.2f,2.57f,.94f,Red,White);
            WinterRoof(hut,X,Z,1.5f,1.2f,2.57f,.94f,4688,false,false);
            WorkDoor(hut+X*1.5f+Y*.123f,Z,X,.94f,2.01f,false,Pile);
            WorkWindow(hut-Z*1.2f+Y*1.48f,X,-Z,.93f,.98f,true);
            Chimney(hut-X*.61f+Z*.31f+Y*3.08f,1.58f);
            Lee(hut,1.5f,1.2f,.57f,4690);
        }

        // p is boat centre on deck, m. length,beam are dimensions, m.
        // angle is heading offset, rad. inverted selects the upturned skiff.
        // seed selects hull finish and snow.
        void ShoreBoat(V p, float length, float beam, float angle, bool inverted, int seed)
        {
            const int count = 11; // Hull intervals.
            const int last = 9; // Keel section index.
            V u = X*Cos(angle)+Z*Sin(angle), v = Z*Cos(angle)-X*Sin(angle); // Boat axes.
            V[,,] g = new V[count+1,2,last+1]; // Lapped half-sections, m.
            V[,] snow = new V[count+1,5], underside = new V[count+1,5]; // Cover grids, m.
            float baseY = inverted ? 1.03f:.68f; // Hull seat, m.
            string hull = seed==4761 ? Tarred:White; // Main hull finish.
            float[] widths = { 1,.967f,.928f,.854f,.81f,.677f,.635f,.411f,.371f,0 }; // Beam fractions.
            float[] depths = { 0,.179f,.179f,.411f,.411f,.643f,.643f,.853f,.853f,1 }; // Depth fractions.
            for (int i = 0; i <= count; i++) // Hull station.
            {
                float t = (float)i/count; // Stern-to-bow fraction.
                float x = length*(t-.5f); // Axial offset, m.
                float w = beam*.5f*(.69f+.31f*Sin(PI*t))*
                          (1-.91f*Ease(.65f,1,t)); // Half-beam, m.
                float sheer = .13f*(1-t)+.38f*t*t*t; // Gunwale rise, m.
                float h = .91f-.27f*Ease(.75f,1,t); // Hull depth, m.
                V o = p+u*x+Y*baseY; // Station origin, m.
                V gun = o+Y*(inverted ? -.23f*sheer:h+sheer); // Rail centre, m.
                V keel = o+Y*(inverted ? h+.18f*sheer:.16f*sheer); // Keel, m.
                for (int side = 0; side < 2; side++) // Hull side.
                for (int j = 0; j <= last; j++) // Strake boundary.
                {
                    float sign = 2*side-1; // Transverse sign.
                    g[i,side,j] = V.Lerp(gun,keel,depths[j])+v*(sign*w*widths[j]);
                }
                float thick = .22f+.052f*Field(t*3.9f,seed); // Crown depth, m.
                float end = .041f*Sin(PI*t); // Accumulation, m.
                for (int j = 0; j < 5; j++) // Snow cross-section.
                {
                    float q = (j-2)*.5f; // Transverse fraction.
                    float arch = 1-q*q; // Crown fraction.
                    float width = inverted ? w*.84f:w+.061f; // Radius, m.
                    V root = (inverted ? keel:gun)+v*(q*width); // m.
                    float lip = inverted ? -.31f*q*q:-.058f*q*q; // Edge sag, m.
                    float crown = .094f+thick*arch+end+.027f*q; // Depth, m.
                    underside[i,j] = root+Y*(lip-.042f);
                    snow[i,j] = root+Y*(lip+crown);
                }
            }
            for (int i = 0; i < count; i++) // Hull interval.
            {
                for (int side = 0; side < 2; side++) // Planked side.
                {
                    V lateral = v*(2*side-1); // Side direction.
                    for (int j = 0; j < last; j++) // Plank or lap face.
                    {
                        bool lap = (j&1)!=0; // Exposed plank underside.
                        V f = lap ? Y*(inverted ? 1:-1):
                              lateral+Y*((inverted ? 1:-1)*(.13f+.092f*j)); // Outside.
                        V a = g[i,side,j], b = g[i+1,side,j]; // First boundary, m.
                        V c = g[i+1,side,j+1], d = g[i,side,j+1]; // Next boundary, m.
                        string finish = lap ? Pile:j==0 && !inverted ? Red:hull; // Strake key.
                        float s0 = length*i/(count*Scale(finish)); // Longitudinal repeats.
                        float s1 = length*(i+1)/(count*Scale(finish)); // Repeats.
                        if (finish==Red)
                            Sheet(finish,a,b,c,d,f,s0,s1,.105f,.166f);
                        else
                        {
                            float phase = .17f+j*.112f; // Board grain phase, repeats.
                            T(finish,a,b,c,f,new UV(phase,s0),new UV(phase,s1),
                              new UV(phase+.042f,s1));
                            T(finish,a,c,d,f,new UV(phase,s0),new UV(phase+.042f,s1),
                              new UV(phase+.042f,s0));
                        }
                    }
                    Beam(Wood,g[i,side,0],g[i+1,side,0],.084f,.093f);
                }
                Q(Tarred,g[i,0,0],g[i+1,0,0],g[i+1,1,0],g[i,1,0],
                  Y*(inverted ? -1:1));
                Beam(Pile,g[i,0,last],g[i+1,0,last],.113f,.129f);
            }
            SnowSheet(snow,underside,Y);
            for (int side = 0; side < 2; side++) // Stem and transom.
            {
                int i = side*count; // End station.
                V f = u*(2*side-1); // End direction.
                for (int j = 0; j < last; j+=2) // End planking.
                {
                    int k = j+1; // Lower boundary.
                    if (k==last)
                        Tri(hull,g[i,0,j],g[i,1,j],g[i,0,k],f);
                    else
                        WharfQuad(hull,g[i,0,j],g[i,1,j],g[i,1,k],g[i,0,k],f);
                }
                V gun = (g[i,0,0]+g[i,1,0])*.5f; // Centre of rail, m.
                Beam(Pile,gun+f*.034f,g[i,0,last]+f*.027f,.113f,.116f);
            }
            for (int i = 0; i < 2; i++) // Trestle or cradle.
            {
                V foot = p+u*((2*i-1)*length*.245f); // m.
                float w = beam*.48f; // Cradle half-width, m.
                Beam(Pile,foot-v*(w+.11f)+Y*.13f,foot+v*(w+.11f)+Y*.13f,.21f,.19f);
                if (inverted)
                {
                    Beam(Wood,foot-v*(w+.04f)+Y*.974f,
                         foot+v*(w+.04f)+Y*.974f,.18f,.17f);
                    for (int k = 0; k < 2; k++) // Splayed leg.
                        Beam(Pile,foot+v*((2*k-1)*w)+Y*.08f,
                             foot+v*((2*k-1)*w*.65f)+Y*.97f,.145f,.15f);
                }
                else
                {
                    for (int k = 0; k < 2; k++) // Cradle arm.
                        Beam(Wood,foot+v*((2*k-1)*w)+Y*.1f,
                             foot+v*((2*k-1)*w*.72f)+Y*1.25f,.19f,.19f);
                    Beam(Pile,foot-v*.44f+Y*.61f,foot+v*.44f+Y*.61f,.24f,.21f);
                }
                Cushion(foot+Y*.19f,u,v,.42f,w+.13f,.21f,seed+41+i);
            }
            Lee(p,length*.43f,beam*.41f,.59f,seed+61);
        }

        // Three wintering hulls and repair stores.
        void BoatYard()
        {
            ShoreBoat(WharfPoint(166.9f,314.65f,Deck),6.18f,2.17f,.071f,true,4701);
            ShoreBoat(WharfPoint(175.2f,314.55f,Deck),7.52f,2.42f,-.083f,false,4741);
            ShoreBoat(WharfPoint(160.47f,314.49f,Deck),5.11f,1.89f,-.097f,true,4761);
            BoxStack(WharfPoint(180.42f,315.12f,Deck),2,4781);
            RopeCoil(WharfPoint(179.53f,313.37f,Deck+.029f),.49f,4782);
        }

        // p is the sledge centre on its runners, m.
        void CargoSledge(V p)
        {
            for (int i = 0; i < 2; i++) // Runner.
            {
                V q = p+Z*((2*i-1)*.54f); // Runner centre, m.
                Beam(Wood,q-X*1.45f+Y*.14f,q+X*1.28f+Y*.14f,.138f,.24f);
                Beam(Wood,q+X*1.24f+Y*.14f,q+X*1.61f+Y*.43f,.137f,.21f);
                Beam(Pile,q-X*1.38f+Y*.022f,q+X*1.28f+Y*.022f,.123f,.041f);
                Beam(Wood,q-X*1.22f+Y*.29f,q-X*1.44f+Y*1.62f,.113f,.106f);
            }
            for (int i = 0; i < 12; i++) // Bed plank.
                Box(Wood,p+X*(-1.26f+.22f*i)+Y*.322f,.209f,.097f,1.32f);
            Beam(Wood,p-X*1.42f-Z*.62f+Y*1.47f,p-X*1.42f+Z*.62f+Y*1.47f,.126f,.16f);
            for (int i = 0; i < 2; i++) // Lashing.
            {
                float sign = 2*i-1; // Side sign.
                Beam(Wood,p-X*1.24f+Z*(sign*.54f)+Y*.41f,
                     p-X*1.4f-Z*(sign*.54f)+Y*1.38f,.024f,.024f);
            }
            Cushion(p+Y*.361f-X*.12f,X,Z,1.32f,.67f,.17f,4811);
            Lee(p,1.32f,.62f,.33f,4812);
        }

        // p is the cart axle projection, m.
        void Handcart(V p)
        {
            V axle = p+Y*.46f; // Wheel axis, m.
            Rod(Steel,axle-Z*.85f,axle+Z*.85f,.071f);
            for (int i = 0; i < 2; i++) // Wheel and handle.
            {
                float sign = 2*i-1; // Side sign.
                V o = axle+Z*(sign*.74f); // Hub, m.
                Loop(Pile,o,X,Y,.426f,.426f,.058f,12,4);
                for (int j = 0; j < 4; j++) // Spoke pair.
                {
                    float t = PI*j/4; // Rad.
                    V arm = (X*Cos(t)+Y*Sin(t))*.413f; // Half-spoke, m.
                    Beam(Wood,o-arm,o+arm,.042f,.046f);
                }
                Rod(Steel,o-Z*.094f,o+Z*.094f,.106f);
                Beam(Wood,p+Z*(sign*.48f)+X*.69f+Y*.67f,
                     p+Z*(sign*.48f)-X*2.31f+Y*.19f,.087f,.092f);
                Box(Wood,p+Z*(sign*.56f)+Y*.95f,1.65f,.43f,.087f);
            }
            Box(Wood,p+Y*.693f,1.73f,.119f,1.2f);
            Box(Wood,p+X*.796f+Y*.93f,.114f,.47f,1.14f);
            Cushion(p+Y*1.017f,X,Z,.86f,.64f,.29f,4820);
            Lee(p,.98f,.78f,.41f,4822);
        }

        // Four courses of six-metre logs and adjacent transport gear.
        void TimberYard()
        {
            V p = WharfPoint(142.54f,285.54f,Deck); // Stack centre, m.
            for (int j = 0; j < 4; j++) // Log course.
            for (int i = 0; i < 7-j%2; i++) // Log station.
            {
                float length = 6+.29f*R(j,4830+i); // m.
                float radius = .184f+.012f*R(i,4835+j); // m.
                V q = p+X*(.117f*R(i,4840+j))+Z*((i-3+.5f*(j%2))*.367f)
                      +Y*(.195f+j*.328f); // m.
                Cylinder((i+j)%3==0 ? Pile:Wood,q-X*(length*.5f),
                         q+X*(length*.5f),radius,radius*.946f,7,false);
            }
            for (int i = 0; i < 2; i++) // Retaining stake.
            for (int j = 0; j < 2; j++) // Opposite side.
            {
                V q = p+X*((2*i-1)*2.49f)+Z*((2*j-1)*1.31f); // m.
                Beam(Pile,q,q+Y*1.59f,.145f,.156f);
            }
            Cushion(p+Y*1.295f,X,Z,3.09f,1.29f,.39f,4851,Snow,12);
            Lee(p,2.91f,1.18f,.66f,4856);
            CargoSledge(WharfPoint(148.07f,285.21f,Deck));
            Handcart(WharfPoint(152.44f,285.64f,Deck));
            BoxStack(WharfPoint(146.5f,286.81f,Deck),2,4870);
            BoxStack(WharfPoint(147.87f,287.13f,Deck),3,4873);
        }

        // p is the derrick heel, world m.
        void PierDerrick(V p)
        {
            V axis = Unit(X*.93f+Z*.37f,X); // Jib bearing.
            V top = p+Y*7.06f; // Mast crown, m.
            V heel = p+Y*1.52f; // Pivot, m.
            V end = p+axis*4.36f+Y*5.43f; // Head sheave, m.
            Box(Pile,p+Y*.132f,1.69f,.265f,1.49f);
            Cylinder(Pile,p+Y*.19f,top,.229f,.147f,8,false);
            for (int i = 0; i < 2; i++) // Mast knee.
            {
                V q = p-X*.56f+Z*((2*i-1)*.61f)+Y*.22f; // m.
                Beam(Wood,q,p+Y*2.87f,.156f,.17f);
                Rod(Steel,p+Y*(.49f+i*5.98f),p+Y*(.61f+i*5.98f),.232f,8);
            }
            Beam(Wood,heel,end,.236f,.27f);
            Beam(Pile,heel+Y*.19f,end+Y*.19f,.108f,.129f);
            Rod(Steel,top-Y*.17f,end+Y*.13f,.036f,5);
            Rod(Steel,top-Y*.12f,p-X*.68f-Z*.58f+Y*.19f,.032f,5);
            Rod(Steel,top-Y*.17f,p-X*.64f+Z*.57f+Y*.19f,.032f,5);
            V cross = Unit(V.Cross(Y,axis),Z); // Sheave axle direction.
            Rod(Steel,end-cross*.119f,end+cross*.119f,.287f,10);
            V hook = end+axis*.21f-Y*3.33f; // Hook centre, m.
            Rod(Steel,end+axis*.21f,hook,.025f,5);
            Loop(Steel,hook-Y*.131f,axis,Y,.112f,.168f,.031f,9,4);
            V drum = p+X*.451f+Y*1.036f; // Hand winch, m.
            Rod(Rust,drum-Z*.392f,drum+Z*.392f,.238f,9);
            for (int i = 0; i < 2; i++) // Drum cheek.
            {
                V q = drum+Z*((2*i-1)*.33f); // m.
                Rod(Steel,q-Z*.04f,q+Z*.04f,.315f,9);
            }
            Rod(Steel,drum+Y*.203f,top-X*.099f,.027f,5);
            Cushion(top+Y*.014f,X,Z,.219f,.208f,.127f,4890,Snow,8);
            Lee(p,.78f,.74f,.47f,4891);
        }

        // Original pier, working groups and independent fitting bay.
        void Pier()
        {
            V[] o = IceStrait.Land[3]; // Original outline, m.
            V a = o[0], d = o[3]; // Shore corners, m.
            V b = new V(HeadCut-225,0,a.Z), c = new V(HeadCut-225,0,d.Z); // Split, m.
            BoardFloor(a,c,Deck,4001);
            SnowFloor(a,c,false,false);
            UnderDeck(a,b-X*.002f,c-X*.002f,d);
            for (int i = 0; i < 8; i++) // Original inner pile.
                TimberPile(P(145+(i%4)*19.5f,293+(i/4)*14),.415f,.235f,510+i);
            FenderLine(a,o[1],-Z,19,521,false,false,1);
            FenderLine(d,o[2],Z,19,541,false,false,1);
            EdgeRail(a,b,-Z,false);
            EdgeRail(d,c,Z,false);
            DockFringe(a+Y*Deck,b+Y*Deck,-Z,5.91f,4,537);
            DockFringe(d+Y*Deck,c+Y*Deck,Z,6.19f,4,557);
            YardLight(WharfPoint(190.3f,315.84f,Deck),-Z);
            YardLight(WharfPoint(158.2f,284.14f,Deck),Z);
            PierBanks();
            NetYard();
            PotYard();
            FuelYard();
            BoatYard();
            TimberYard();
            PierDerrick(WharfPoint(188.14f,313.02f,Deck));
            PierHead();
            YardLight(WharfPoint(211.55f,284.16f,Deck),Z);
        }

        // Draw the queued waterfront attachments once.
        void WaterfrontIce()
        {
            foreach (IceSite site in dockIce) // Frozen attachment.
                Icicle(site);
        }

        // o is window centre, m. u,f are wall and outside axes.
        // w,h are dimensions, m. lit selects occupied glazing.
        void WorkWindow(V o, V u, V f, float w, float h, bool lit)
        {
            V p = o+f*.045f; // Frame centre, m.
            Solid(Pile,p,u*(w*.5f+.087f),Y*(h*.5f+.087f),f*.059f);
            Solid(lit ? Lamp:Steel,p+f*.064f,u*(w*.5f),Y*(h*.5f),f*.017f);
            for (int i = 0; i < 2; i++) // Frame sides.
            {
                float sign = 2*i-1; // Side sign.
                Solid(White,p+f*.094f+u*(sign*(w*.5f+.029f)),
                      u*.039f,Y*(h*.5f+.079f),f*.037f);
                Solid(White,p+f*.092f+Y*(sign*(h*.5f+.033f)),
                      u*(w*.5f+.073f),Y*.038f,f*.039f);
            }
            Solid(Pile,p+f*.094f,u*.019f,Y*(h*.5f),f*.026f);
            Solid(Pile,p+f*.101f,u*(w*.5f),Y*.019f,f*.025f);
            Solid(Wood,p+f*.133f-Y*(h*.5f+.105f),
                  u*(w*.5f+.127f),Y*.039f,f*.122f);
            Cushion(p+f*.151f-Y*(h*.5f+.066f),u,f,w*.55f+.061f,.117f,.071f,
                    (int)(o.X*37+o.Z*11),Snow,7);
        }

        // p is threshold centre, m. u,f are wall and outside axes.
        // w,h are dimensions, m. doubleLeaf selects paired doors. s is finish.
        void WorkDoor(V p, V u, V f, float w, float h, bool doubleLeaf, string s)
        {
            V o = p+Y*(h*.5f)+f*.063f; // Door centre, m.
            Solid(s,o,u*(w*.5f),Y*(h*.5f),f*.076f);
            for (int i = 0; i < 2; i++) // Jamb.
            {
                float sign = 2*i-1; // Side sign.
                Solid(Wood,o+u*(sign*(w*.5f+.073f))+f*.046f,
                      u*.068f,Y*(h*.5f+.055f),f*.094f);
                for (int j = 0; j < 2; j++) // Hinge strap.
                {
                    float y = (2*j-1)*h*.32f; // m.
                    Solid(Steel,o+u*(sign*w*.363f)+Y*y+f*.093f,
                          u*(w*.139f),Y*.034f,f*.024f);
                }
            }
            Solid(Wood,o+Y*(h*.5f+.087f)+f*.052f,
                  u*(w*.5f+.164f),Y*.082f,f*.104f);
            if (doubleLeaf)
            {
                Solid(Pile,o+f*.096f,u*.053f,Y*(h*.494f),f*.051f);
                for (int i = 0; i < 2; i++) // Door brace.
                {
                    float sign = 2*i-1; // Leaf sign.
                    Beam(Wood,o+u*(sign*w*.041f)-Y*(h*.414f)+f*.13f,
                         o+u*(sign*w*.45f)+Y*(h*.414f)+f*.13f,.114f,.073f);
                }
            }
            Solid(Steel,o+u*(w*.23f)-Y*.08f+f*.15f,u*.046f,Y*.116f,f*.046f);
        }

        // low,high are eave and ridge centres, m. u is ridge axis.
        // length is half-length, m. seed selects snow. slip selects exposed roofing.
        // lee is exposure fraction. single selects a shelter. blown selects village scour.
        void RoofDeposit(V low, V high, V u, float length, int seed,
                         bool slip, float lee, bool single, bool blown = false)
        {
            int count = Math.Max(6,(int)Ceiling(2*length/.87f)); // Eave intervals.
            V slope = high-low; // Uphill vector, m.
            V f = Unit(Flat(low-high),Z); // Eave direction.
            V normal = Unit(Y+f*(slope.Y/Max(.1f,Flat(slope).Length())),Y); // Roof normal.
            V[,] top = new V[count+1,4], bottom = new V[count+1,4]; // Snow shell, m.
            int cut0 = -1, cut1 = -1; // Slipped interval.
            if (slip)
            {
                cut0 = seed%2==0 ? count/5:count*3/5;
                cut1 = Math.Min(count-1,cut0+(seed%2==0 ? 3:4));
            }
            if (single)
            {
                cut0 = count-2;
                cut1 = count;
            }
            for (int i = 0; i <= count; i++) // Eave station.
            {
                float t = (float)i/count; // Length fraction.
                float x = Mix(-length,length,t); // Station, m.
                float wave = Field(x*.57f,seed); // Cover modulation.
                float line = single ? .21f+.037f*Field(x,seed+11):
                             .34f+.076f*Field(x*.76f,seed+11); // Slip fraction.
                float over = .084f+.122f*lee+.034f*wave; // Overhang, m.
                float limit = blown ? .706f+.071f*Field(x*.76f,seed+23)
                                    +.035f*R(seed,i+37):1; // Ridge cover fraction.
                for (int j = 0; j < 4; j++) // Slope station.
                {
                    float r = j==0 ? 0:j==1 ? line:j==2 ? .713f:1; // Slope fraction.
                    float station = x; // Along-ridge coordinate, m.
                    if (blown)
                    {
                        float verge = .13f+.044f*Field(j*.81f,seed+29); // Bare verge fraction.
                        station = Mix(-length+2*length*verge,length,t);
                        r *= limit;
                    }
                    V p = low+u*station+slope*r; // Roof-plane point, m.
                    float thickness = .171f+.113f*lee+.036f*wave+
                                      .033f*Sin(PI*t)+.029f*Sin(PI*r); // m.
                    if (j==0)
                    {
                        p += f*over;
                        p -= Y*(over*.28f);
                        thickness *= .84f;
                    }
                    if (j==1 && cut0>=0 && i>=cut0 && i<=cut1)
                        thickness = .157f+.032f*Field(x*1.23f,seed+19);
                    if (j==3 && !single)
                        thickness = blown ? .109f+.035f*wave:
                                    .236f+.027f*Field(x*.39f,seed/2+53);
                    if (blown && i==0) thickness *= .76f;
                    bottom[i,j] = p-normal*.012f;
                    top[i,j] = p+Y*thickness;
                }
            }
            SnowSheet(top,bottom,normal,cut0,cut1);
        }

        // p is wall threshold, m. u,f are wall and outside axes.
        // w is porch width, m. seed selects cover.
        void Porch(V p, V u, V f, float w, int seed)
        {
            for (int i = 0; i < 3; i++) // Stair tread.
            {
                float d = .95f-i*.29f, h = .105f+i*.095f; // Depth and height, m.
                Solid(Wood,p+f*d+Y*(h*.5f),u*(w*.51f),Y*(h*.5f),f*.166f);
            }
            V edge = p+f*1.14f+Y*2.57f; // Canopy eave, m.
            V back = p-f*.045f+Y*2.94f; // Wall flashing, m.
            V normal = Unit(Y+f*.31f,Y); // Canopy normal.
            Solid(Roof,(edge+back)*.5f,u*(w*.64f),(back-edge)*.5f,normal*.067f);
            for (int i = 0; i < 2; i++) // Porch knee.
            {
                V q = p+u*((2*i-1)*w*.49f); // Wall bracket, m.
                Beam(Wood,q+Y*1.94f,q+f*.92f+Y*2.59f,.112f,.117f);
            }
            V[,] cap = new V[4,3], baseGrid = new V[4,3]; // Canopy cap, m.
            for (int i = 0; i < 4; i++) // Width station.
            for (int j = 0; j < 3; j++) // Depth station.
            {
                V q = V.Lerp(edge,back,j*.5f)+u*((i/3f-.5f)*w*1.33f); // m.
                baseGrid[i,j] = q+normal*.054f;
                cap[i,j] = q+normal*(.179f+.058f*Sin(PI*i/3)+.031f*H(seed,i+j*4));
            }
            SnowSheet(cap,baseGrid,normal);
            Cushion(p-u*(w*.46f)+f*.74f+Y*.17f,u,f,.35f,.56f,.18f,seed+1,Snow,8);
        }

        // p is wall mount, m. f is outward.
        void WallLight(V p, V f)
        {
            V o = p+f*.44f; // Canopy centre, m.
            Beam(Steel,p+Y*.15f,o+Y*.15f,.052f,.052f);
            Drum(Steel,o,.256f,.071f,.16f,8);
            Drum(Lamp,o-Y*.22f,.122f,.15f,.225f,8);
            Drum(Steel,o-Y*.25f,.143f,.143f,.038f,8);
        }

        // o is floor centre, m. u,v are ridge and cross-ridge axes.
        // l,w are half-dimensions, m. wall,rise are vertical dimensions, m.
        // seed selects deposits. local selects village detailing.
        // slip selects quay slides. blown selects a wind-scoured cottage.
        void WinterRoof(V o, V u, V v, float l, float w, float wall,
                        float rise, int seed, bool local, bool slip, bool blown = false)
        {
            float length = l+.31f, width = w+.32f; // Roof half-dimensions, m.
            float pitch = rise/w; // Rise per metre.
            float ridge = wall+rise, eave = wall-.32f*pitch; // Heights, m.
            for (int side = 0; side < 2; side++) // Roof plane.
            {
                V f = v*(2*side-1); // Eave direction.
                V low = o+f*width+Y*eave, high = o+Y*ridge; // Slope endpoints, m.
                V normal = Unit(Y+f*pitch,Y); // Roof normal.
                float lee = Sat(.5f+.5f*V.Dot(f,Unit(Z-X,Z))); // Exposure.
                string finish = local && seed%3==0 ? Tarred:Roof; // Visible roof finish.
                Solid(finish,(low+high)*.5f-normal*.069f,
                      u*length,(high-low)*.5f,normal*.073f);
                Beam(local ? Tarred:Wood,low-u*length-Y*.088f,
                     low+u*length-Y*.088f,.154f,local ? .172f:.19f);
                Beam(Steel,low-u*length+f*.106f-Y*.094f,
                     low+u*length+f*.106f-Y*.094f,.116f,.129f);
                if (local)
                    Solid(Pile,low+f*.075f-Y*.041f,u*length,Y*.035f,f*.119f);
                int shape = seed*2+side; // Independent plane seed.
                if (seed==771 && side==0) shape++;
                bool scour = blown && side==1; // Street-facing exposure.
                RoofDeposit(low,high,u,length,shape,slip&&side==0,lee,false,scour);
                for (int k = 0; k < 2; k++) // Gable fascia.
                {
                    V end = u*((2*k-1)*length); // Gable offset, m.
                    Beam(local ? Tarred:White,low+end-Y*.04f,
                         high+end-Y*.04f,.144f,local ? .172f:.163f);
                }
                int teeth = local ? 3:6; // Gutter attachments.
                for (int i = 0; i < teeth; i++) // Gutter tooth.
                {
                    int id = seed*107+side*19+i; // Shape index.
                    float t = (i+.22f+.53f*H(id,7))/teeth; // Eave fraction.
                    IceSite site = new IceSite
                    {
                        Point = low+u*Mix(-length,length,t)+f*.139f-Y*.117f,
                        Along = u, Outer = f, Radius = .026f+.034f*H(id,8),
                        Length = .142f+.42f*H(id,9), Seed = id, Rank = H(id,10)
                    }; // Frozen attachment.
                    if (local) Icicle(site);
                    else iceSites.Add(site);
                }
            }
        }

        // o is wall base centre, m. u,v are horizontal axes.
        // l,w are half-dimensions, m. wall,rise are facade heights, m.
        // s,trim are siding and corner finishes.
        void GableShell(V o, V u, V v, float l, float w, float wall, float rise,
                        string s, string trim)
        {
            float scale = Scale(s); // Texture width, m.
            for (int i = 0; i < 2; i++) // Opposite facades.
            {
                float sign = 2*i-1; // Face sign.
                V f = v*sign, g = u*sign; // Outward axes.
                V p = o+f*w, q = o+g*l; // Wall origins, m.
                Sheet(s,p-u*l,p+u*l,p+u*l+Y*wall,p-u*l+Y*wall,
                      f,0,2*l/scale,0,wall/scale);
                Sheet(s,q-v*w,q+v*w,q+v*w+Y*wall,q-v*w+Y*wall,
                      g,0,2*w/scale,0,wall/scale);
                T(s,q-v*w+Y*wall,q+v*w+Y*wall,q+Y*(wall+rise),g,
                  new UV(0,wall/scale),new UV(2*w/scale,wall/scale),
                  new UV(w/scale,(wall+rise)/scale));
                Solid(Pile,p+f*.025f+Y*.14f,u*l,Y*.096f,f*.054f);
                Solid(trim,p+f*.031f+Y*(wall-.13f),u*l,Y*.078f,f*.062f);
                for (int j = 0; j < 2; j++) // Corner board.
                {
                    V corner = q+v*((2*j-1)*w); // m.
                    Solid(trim,corner+Y*(wall*.5f),u*.086f,Y*(wall*.5f),v*.086f);
                }
                Q(s,o-u*l+Y*(wall+rise),o+u*l+Y*(wall+rise),
                  p+u*l+Y*wall,p-u*l+Y*wall,Y+f);
            }
            Panel(Pile,o,u*l,v*w,-Y);
        }

        // p is chimney penetration, m. h is exposed height, m.
        void Chimney(V p, float h)
        {
            Drum(Rust,p-Y*.16f,.272f,.202f,.48f,8);
            Drum(Steel,p+Y*.26f,.152f,.152f,h-.24f,8);
            Drum(Rust,p+Y*(h-.058f),.19f,.19f,.121f,8);
            Drum(Steel,p+Y*(h+.051f),.244f,.116f,.139f,8);
        }

        // o is floor centre, m. u,v are ridge and cross-ridge axes.
        // length,width,wall,rise are dimensions, m. s is siding.
        // kind selects shed, boathouse, packing house or office.
        // seed selects weathering. lit selects occupied windows.
        void HarbourHouse(V o, V u, V v, float length, float width, float wall,
                          float rise, string s, int kind, int seed, bool lit)
        {
            float l = length*.5f, w = width*.5f; // Half-dimensions, m.
            string trim = s==White ? Pile:White; // Corner finish.
            V front = o+u*l; // Gable centre, m.
            float footing = kind==4 ? .31f:.16f; // Stone exposure, m.
            Solid(Stone,o+Y*(footing*.5f-.024f),
                  u*(l+.111f),Y*(footing*.5f+.071f),v*(w+.111f));
            GableShell(o,u,v,l,w,wall,rise,s,trim);
            WinterRoof(o,u,v,l,w,wall,rise,seed,false,kind==1 || kind==3);
            for (int i = 0; i < 2; i++) // Long side.
            {
                V f = v*(2*i-1); // Outside direction.
                V p = o+f*w; // Wall base, m.
                if (kind==3 || kind==4)
                {
                    for (int k = 0; k < 2; k++) // Ground-floor window.
                    {
                        V q = p+u*((2*k-1)*l*.47f)+Y*(kind==3 ? 1.98f:1.69f); // m.
                        WorkWindow(q,u,f,kind==3 ? 1.36f:1.04f,
                                   kind==3 ? 1.43f:1.17f,lit);
                    }
                    if (kind==3) WorkWindow(p+Y*4.39f,u,f,1.16f,.78f,false);
                }
                float h = V.Dot(f,Z-X)>0 ? .7f:.44f; // Deposit height, m.
                Cushion(p+f*.19f+Y*.037f,u,f,l*.97f,.72f,h,seed+82+i,Snow,12);
            }
            if (kind==2)
            {
                WorkDoor(front+Y*.085f,v,u,4.78f,3.84f,true,Pile);
                Beam(Steel,front-v*2.77f+Y*4.14f+u*.19f,
                     front+v*2.77f+Y*4.14f+u*.19f,.163f,.176f);
                WorkWindow(front+Y*5.06f,v,u,1.07f,.71f,false);
                WorkWindow(o+v*w+Y*2.67f,u,v,1.16f,.92f,false);
            }
            else if (kind==1)
            {
                WorkDoor(front+Y*.08f,v,u,2.81f,2.83f,true,Pile);
                Beam(Steel,front-v*1.93f+Y*3.1f+u*.17f,
                     front+v*1.93f+Y*3.1f+u*.17f,.11f,.13f);
            }
            else if (kind==3)
            {
                WorkDoor(front+Y*.12f,v,u,2.49f,2.91f,true,Tarred);
                WorkDoor(front+Y*3.68f,v,u,1.87f,1.94f,true,Red);
                V beam = front+Y*6.04f; // Hoist root, m.
                Beam(Pile,beam-u*.42f,beam+u*1.86f,.23f,.23f);
                Beam(Pile,beam-Y*.69f,beam+u*1.36f,.131f,.147f);
                V wheel = beam+u*1.64f-Y*.21f; // Sheave, m.
                Rod(Steel,wheel-v*.072f,wheel+v*.072f,.23f,10);
                Rod(Steel,wheel+u*.17f,wheel+u*.17f-Y*2.67f,.023f,5);
                Loop(Steel,wheel+u*.17f-Y*2.78f,u,Y,.088f,.135f,.024f,9,4);
                Cushion(beam+u*.81f+Y*.114f,u,v,1.01f,.148f,.11f,seed+90);
            }
            else
            {
                V door = front-v*.61f; // Threshold, m.
                WorkDoor(door+Y*.219f,v,u,1.13f,2.19f,false,Pile);
                WorkWindow(front+v*(w*.54f)+Y*1.69f,v,u,.91f,1.16f,lit);
                Porch(door,v,u,1.69f,seed+102);
                WallLight(door+Y*2.81f,u);
            }
            if (kind==3 || kind==4)
            {
                float offset = kind==4 ? .89f:w*.28f; // Chimney offset, m.
                float x = kind==4 ? -1.94f:-l*.39f; // Ridge position, m.
                Chimney(o+u*x+v*offset+Y*(wall+rise-rise*offset/w-.13f),
                        kind==3 ? 2.36f:2.15f);
            }
        }

        // Rails and rollers descending to the quay's south face.
        void BoatSlip()
        {
            V high = WharfPoint(146,330.51f,Quay+.39f); // Shed sill, m.
            V low = WharfPoint(146,326.08f,Quay+.047f); // Edge, m.
            for (int i = 0; i < 2; i++) // Rail.
            {
                V arm = X*((2*i-1)*1.43f); // Lateral offset, m.
                Beam(Pile,high+arm-Y*.116f,low+arm-Y*.116f,.273f,.237f);
                Beam(Steel,high+arm,low+arm,.138f,.14f);
                Beam(Steel,low+arm,low+arm-Z*.29f-Y*.74f,.137f,.144f);
            }
            for (int i = 0; i < 7; i++) // Roller station.
            {
                V p = V.Lerp(high,low,(i+.37f)/7); // m.
                Beam(Pile,p-X*1.77f-Y*.153f,p+X*1.77f-Y*.153f,.182f,.182f);
                Rod(Steel,p-X*1.32f+Y*.084f,p+X*1.32f+Y*.084f,.112f,8);
                for (int k = 0; k < 2; k++) // Roller bearing.
                    Box(Rust,p+X*((2*k-1)*1.32f)+Y*.067f,.183f,.256f,.232f);
            }
        }

        // o is centre on deck, m. length,width are dimensions, m.
        // open selects the box shelter. seed selects snow.
        void LeanRoof(V o, float length, float width, bool open, int seed)
        {
            float l = length*.5f, w = width*.5f; // Half-dimensions, m.
            float h = open ? 3.57f:3.18f; // High wall, m.
            float drop = open ? .63f:.89f; // Roof drop, m.
            V high = o+Z*(w+.24f)+Y*h; // Back eave, m.
            V low = o-Z*(w+.24f)+Y*(h-drop); // Front eave, m.
            V normal = Unit(Y-Z*(drop/(width+.48f)),Y); // Roof normal.
            Solid(Roof,(high+low)*.5f,X*(l+.28f),(high-low)*.5f,normal*.078f);
            Beam(White,low-X*(l+.29f),low+X*(l+.29f),.157f,.183f);
            Beam(Steel,low-X*l-Z*.103f,low+X*l-Z*.103f,.107f,.114f);
            RoofDeposit(low+normal*.079f,high+normal*.079f,X,l+.28f,seed,false,.74f,open);
            if (open)
            {
                Solid(Tarred,o+Z*w+Y*(h*.47f),X*l,Y*(h*.48f),Z*.083f);
                for (int i = 0; i < 4; i++) // Shelter bent.
                {
                    float x = Mix(-l,l,i/3f); // Position, m.
                    V foot = o+X*x-Z*w; // Post, m.
                    V top = foot+Y*(h-drop); // m.
                    Beam(White,foot,top,.172f,.172f);
                    Beam(White,top-Y*.63f,top+X*(i==3 ? -.56f:.56f),.108f,.117f);
                    Beam(Wood,top,high+X*x,.142f,.184f);
                }
                for (int i = 0; i < 4; i++) // Stored boxes.
                    BoxStack(o+X*(-2.35f+1.44f*i)+Z*.26f,2+(i%2),seed+i*4);
                BoxStack(o-X*1.46f-Z*1.19f,2,seed+27);
            }
            else
            {
                Box(Stone,o+Y*.109f,length+.13f,.27f,width+.13f);
                Box(Red,o+Y*((h-drop)*.5f),length,h-drop,width);
                for (int i = 0; i < 2; i++) // Sloping end.
                {
                    V f = X*(2*i-1); // Outside.
                    V p = o+f*l+Y*(h-drop); // m.
                    Tri(Red,p-Z*w,p+Z*w,p+Z*w+Y*(drop-.055f),f);
                    Beam(White,o+f*l-Z*w,o+f*l-Z*w+Y*(h-drop),.149f,.149f);
                }
                Q(Red,o-X*l+Z*w+Y*(h-drop),o+X*l+Z*w+Y*(h-drop),
                  o+X*l+Z*w+Y*(h-.055f),o-X*l+Z*w+Y*(h-.055f),Z);
                WorkDoor(o-Z*w+Y*.13f,X,-Z,1.35f,1.91f,false,Pile);
            }
            for (int i = 0; i < 6; i++) // Gutter tooth.
                iceSites.Add(new IceSite
                {
                    Point = low+X*Mix(-l,l,(i+.46f)/6)-Z*.124f-Y*.056f,
                    Along = X, Outer = -Z, Radius = .033f,
                    Length = .16f+.31f*H(seed,i+11), Seed = seed*17+i
                });
            Lee(o,l,w,.61f,seed+32);
        }

        // Landing, stores and bench at the yellow house's east gable.
        void OfficeFront()
        {
            V o = WharfPoint(179.6f,343.65f,Quay); // Original office centre, m.
            V door = o+X*4.5f-Z*.61f; // Threshold, m.
            for (int i = 0; i < 2; i++) // Porch post.
            {
                V p = door+X*1.02f+Z*((2*i-1)*.84f); // m.
                Beam(White,p+Y*.051f,p+Y*2.59f,.121f,.121f);
            }
            V bench = WharfPoint(184.79f,345.48f,Quay); // Bench centre, m.
            Box(Wood,bench+Y*.51f,.57f,.116f,1.62f);
            for (int i = 0; i < 2; i++) // Bench leg.
                Box(Pile,bench+Z*((2*i-1)*.62f)+Y*.257f,.45f,.514f,.129f);
            Cushion(bench+Y*.562f,X,Z,.31f,.86f,.143f,5381,Snow,8);
            V wood = WharfPoint(184.77f,341.27f,Quay); // Firewood centre, m.
            for (int i = 0; i < 4; i++) // Firewood course.
            for (int j = 0; j < 4; j++) // Split log.
            {
                V p = wood+Z*((j-1.5f)*.217f)+Y*(.113f+i*.197f); // m.
                Rod((i+j)%3==0 ? Pile:Wood,p-X*.43f,p+X*.43f,.112f,5);
            }
            Cushion(wood+Y*.786f,X,Z,.496f,.56f,.24f,5382);
            OilBarrel(WharfPoint(185.89f,340.91f,Quay),5383);
            OilBarrel(WharfPoint(186.17f,341.69f,Quay),5384);
            Cushion(WharfPoint(184.1f,346.69f,Quay+.046f),X,Z,1.74f,.93f,.81f,5385);
            Chimney(o+X*2.77f-Z*.53f+Y*4.67f,1.59f);
        }

        // Firewood lean-to, packing-house ladder and quay work apron.
        void QuayStores()
        {
            V wall = WharfPoint(179.51f,340.65f,Quay); // South wall centre, m.
            V high = wall+Y*2.63f; // Roof attachment, m.
            V low = wall-Z*1.65f+Y*2.16f; // Outer eave, m.
            V normal = Unit(Y-Z*.285f,Y); // Roof normal.
            Solid(Roof,(high+low)*.5f,X*1.82f,(high-low)*.5f,normal*.067f);
            RoofDeposit(low+normal*.071f,high+normal*.071f,X,1.82f,5391,false,.43f,false);
            Beam(Pile,low-X*1.85f,low+X*1.85f,.15f,.17f);
            for (int i = 0; i < 2; i++) // Lean-to support.
            {
                V q = low+X*((2*i-1)*1.67f); // Post top, m.
                Beam(Wood,Flat(q)+Y*Quay,q,.153f,.153f);
                Beam(Pile,q-Y*.49f,q+Z*.56f+Y*.16f,.104f,.106f);
            }
            for (int i = 0; i < 5; i++) // Log course.
            for (int j = 0; j < 8; j++) // Firewood billet.
            {
                V p = wall+X*((j-3.5f)*.34f)+Y*(.184f+i*.304f)-Z*.84f; // m.
                float r = .161f+.013f*R(i,5401+j); // Radius, m.
                float length = .49f+.084f*R(j,5406+i); // Half-length, m.
                Rod((i+j)%3==0 ? Pile:Wood,p-Z*length,p+Z*length,r,5);
            }
            Cushion(wall-Z*.86f+Y*1.527f,X,Z,1.46f,.61f,.19f,5409);
            OilBarrel(WharfPoint(182.11f,339.87f,Quay),5410);
            OilBarrel(WharfPoint(182.86f,339.76f,Quay),5411);
            BoxStack(WharfPoint(176.29f,334.72f,Quay),3,5412);
            BoxStack(WharfPoint(177.56f,334.84f,Quay),2,5413);
            Lee(WharfPoint(176.88f,334.82f,Quay),1.13f,.62f,.52f,5414);
            V foot = WharfPoint(163.29f,347.68f,Quay); // Packing-house ladder foot, m.
            V top = WharfPoint(162.53f,347.68f,Quay+5.81f); // Ladder head, m.
            for (int i = 0; i < 2; i++) // Ladder rail.
            {
                V arm = Z*((2*i-1)*.29f); // Rail offset, m.
                Beam(Pile,foot+arm,top+arm,.087f,.091f);
            }
            for (int i = 0; i < 16; i++) // Ladder rung.
            {
                V p = V.Lerp(foot,top,(i+.69f)/16); // m.
                Beam(Wood,p-Z*.316f,p+Z*.316f,.056f,.058f);
            }
            SnowBank(WharfPoint(175.49f,347.93f,Quay),
                     WharfPoint(184.62f,348.16f,Quay),-Z,.92f,.87f,5415);
        }

        // p is the original winch mounting centre, m.
        void Winch(V p)
        {
            V centre = p+Y*1.96f; // Drum axis, m.
            Box(Pile,p+Y*.125f,4.17f,.25f,3.04f);
            for (int side = 0; side < 2; side++) // Bearing stand.
            {
                float sign = 2*side-1; // East sign.
                V foot = p+X*(sign*1.36f); // m.
                V axle = centre+X*(sign*1.36f); // m.
                Box(Rust,foot+Y*.315f,.49f,.18f,2.69f);
                Beam(Rust,foot-Z*.92f+Y*.34f,axle,.224f,.235f);
                Beam(Rust,foot+Z*.92f+Y*.34f,axle,.224f,.235f);
                Box(Steel,axle,.39f,.44f,.55f);
                Rod(Rust,axle-X*.27f,axle+X*.27f,.247f,10);
                for (int j = 0; j < 3; j++) // Base fastener.
                {
                    V q = foot+X*(sign*.244f)+Z*((j-1)*.81f)+Y*.32f; // m.
                    Cylinder(Steel,q,q+X*(sign*.041f),.044f,.033f,5,false);
                }
            }
            Rod(Steel,centre-X*1.81f,centre+X*1.81f,.147f,10);
            Rod(Rust,centre-X*.87f,centre+X*.87f,.689f,16);
            for (int side = 0; side < 2; side++) // Drum wheel.
            {
                float sign = 2*side-1; // Side sign.
                V wheel = centre+X*(.94f*sign); // Wheel centre, m.
                Loop(Rust,wheel,Y,Z,1.119f,1.119f,.081f,22,5);
                Rod(Rust,wheel-X*.105f,wheel+X*.105f,.245f,10);
                for (int i = 0; i < 10; i++) // Spoke.
                {
                    float t = Turn*i/10; // Rad.
                    V f = Y*Cos(t)+Z*Sin(t); // Radial direction.
                    V tangent = -Y*Sin(t)+Z*Cos(t); // Tangent.
                    Solid(Rust,wheel+f*.675f,X*.054f,f*.452f,tangent*.046f);
                    V q = wheel+f*.99f+X*(sign*.055f); // Fastener, m.
                    Cylinder(Steel,q,q+X*(sign*.041f),.044f,.033f,4,false);
                }
            }
            for (int i = 0; i < 8; i++) // Cable turn.
            {
                float x = -.765f+i*.2185f; // Offset, m.
                Loop(i%3==0 ? Rust:Steel,centre+X*x,Y,Z,.737f,.737f,.049f,15,3);
            }
            V baseCentre = p+Z*2.31f; // Tower foot, m.
            V topCentre = baseCentre+Y*7.97f; // Tower crown, m.
            V[] lower = new V[4], upper = new V[4]; // Tower corners, m.
            for (int i = 0; i < 4; i++) // Tower leg.
            {
                float x = (i&1)==0 ? -1:1, z = (i&2)==0 ? -1:1; // Corner signs.
                lower[i] = baseCentre+X*(x*1.28f)+Z*(z*.76f);
                upper[i] = topCentre+X*(x*.65f)+Z*(z*.47f);
                Box(Rust,lower[i]+Y*.094f,.54f,.188f,.52f);
                Beam(Rust,lower[i]+Y*.12f,upper[i],.192f,.197f);
            }
            for (int i = 0; i < 4; i++) // Tower face.
            {
                int j = i==0 ? 1:i==1 ? 3:i==3 ? 2:0; // Adjacent leg.
                for (int k = 0; k < 3; k++) // Braced tier.
                {
                    float t0 = k/3f, t1 = (k+1)/3f; // Height fractions.
                    V a = V.Lerp(lower[i],upper[i],t0); // m.
                    V b = V.Lerp(lower[j],upper[j],t0); // m.
                    V c = V.Lerp(lower[j],upper[j],t1); // m.
                    V d = V.Lerp(lower[i],upper[i],t1); // m.
                    Beam(Rust,d,c,.142f,.148f);
                    Beam(Rust,a,c,.092f,.105f);
                    if (k!=1 || i==0 || i==3) Beam(Rust,b,d,.089f,.101f);
                    V f = Unit(Flat((a+b)*.5f-baseCentre),X); // Outside.
                    V plate = d+f*.107f; // Gusset, m.
                    V along = Unit(Flat(c-d),Z); // Plate axis.
                    Solid(Rust,plate,along*.169f,Y*.172f,f*.023f);
                }
            }
            Rod(Steel,topCentre-X*.87f,topCentre+X*.87f,.116f,10);
            Loop(Rust,topCentre,Y,Z,.31f,.31f,.072f,12,5);
            V roller = WharfPoint(182.2f,326.36f,2.13f); // Fairlead, m.
            for (int i = 0; i < 2; i++) // Bearing.
            {
                V support = roller+X*((2*i-1)*.42f); // m.
                Box(Rust,support-Y*.385f+Z*.038f,.152f,.81f,.41f);
                Rod(Steel,support-X*.1f,support+X*.1f,.121f,8);
            }
            Rod(Rust,roller-X*.354f,roller+X*.354f,.293f,14);
            Rod(Steel,roller-X*.53f,roller+X*.53f,.091f,10);
            Chain(centre,roller);
            Cushion(p-X*1.77f+Z*.82f+Y*.247f,X,Z,.49f,.68f,.23f,4920);
            Cushion(p+X*1.81f+Z*.83f+Y*.247f,X,Z,.42f,.71f,.19f,4921);
        }

        // drum and roller are original winch and fairlead centres, m.
        void Chain(V drum, V roller)
        {
            const float radius = .428f; // Roller centreline radius, m.
            const float pitch = .173f; // Nominal link pitch, m.
            const float bottom = -1.31f; // Submerged termination, m.
            V start = drum-Y*.758f; // Initial link centre, m.
            V crown = roller+Y*radius, drop = roller-Z*radius; // Tangent points, m.
            float lead = V.Distance(start,crown); // Straight run, m.
            float bend = PI*.5f*radius, fall = drop.Y-bottom; // Bend and drop, m.
            float total = lead+bend+fall; // Developed length, m.
            int links = (int)Ceiling(total/pitch); // Link intervals.
            // d is developed distance, m. tangent receives direction of travel.
            V At(float d, out V tangent)
            {
                if (d<=lead)
                {
                    tangent = Unit(crown-start,-Z);
                    return V.Lerp(start,crown,d/lead);
                }
                if (d<=lead+bend)
                {
                    float t = (d-lead)/radius; // Rad.
                    tangent = -Y*Sin(t)-Z*Cos(t);
                    return roller+Y*(radius*Cos(t))-Z*(radius*Sin(t));
                }
                tangent = -Y;
                return drop-Y*(d-lead-bend);
            }
            for (int i = 0; i <= links; i++) // Chain link.
            {
                V p = At(total*i/links,out V tangent); // Link centre, m, and tangent.
                V cross = Unit(V.Cross(tangent,X),Z); // Transverse axis.
                V width = (i&1)==0 ? X:cross; // Alternating link direction.
                Loop(i%5==0 ? Rust:Steel,p,tangent,width,.121f,.064f,.022f,8,4);
            }
        }

        // p is the original windsock mast foot, m.
        void Windsock(V p)
        {
            const int spans = 9; // Longitudinal intervals.
            const int sides = 10; // Fabric facets.
            const float height = 12; // Mast height above deck, m.
            Drum(Steel,p,.142f,.067f,height,9);
            Drum(Rust,p,.212f,.168f,.51f,9);
            V wind = Unit(-X*.94f-Z*.342f,-X); // Wind direction.
            V side = V.Cross(Y,wind); // Lateral direction.
            V pivot = p+Y*(height-.29f); // Pivot, m.
            V start = pivot+wind*.51f; // Mouth centre, m.
            Beam(Steel,pivot+Y*.16f,start+Y*.298f,.043f,.043f);
            Beam(Steel,pivot-Y*.16f,start-Y*.298f,.043f,.043f);
            Loop(Steel,start,side,Y,.302f,.302f,.022f,12,4);
            V[,] grid = new V[spans+1,sides]; // Fabric vertices, m.
            V[] centres = new V[spans+1]; // Centreline, m.
            for (int i = 0; i <= spans; i++) // Fabric station.
            {
                float t = (float)i/spans; // Length fraction.
                float sag = -.49f*t+.131f*Sin(t*8.1f); // m.
                float sweep = .18f*Sin(t*5.7f)+.089f*Sin(t*12.3f); // m.
                V centre = start+wind*(t*4.38f)+Y*sag+side*sweep; // m.
                centres[i] = centre;
                float radius = Mix(.302f,.103f,t); // m.
                for (int j = 0; j < sides; j++) // Circumference sample.
                {
                    float a = Turn*j/sides; // Rad.
                    float ripple = 1+.052f*Sin(3*a+t*11.2f); // Radius multiplier.
                    grid[i,j] = centre+(side*Cos(a)+Y*Sin(a))*(radius*ripple);
                }
            }
            for (int i = 0; i < spans; i++) // Fabric interval.
            for (int j = 0; j < sides; j++) // Fabric face.
            {
                int k = (j+1)%sides; // Next vertex.
                V a = grid[i,j], b = grid[i,k]; // Near rim, m.
                V c = grid[i+1,k], d = grid[i+1,j]; // Far rim, m.
                V f = a+b+c+d-2*(centres[i]+centres[i+1]); // Outside vector.
                float u0 = i*4.38f/(spans*Scale(Cloth)); // Repeats.
                float u1 = (i+1)*4.38f/(spans*Scale(Cloth)); // Repeats.
                float v0 = (float)j/sides, v1 = (float)(j+1)/sides; // Repeats.
                Sheet(Cloth,a,d,c,b,f,u0,u1,v0,v1);
                Sheet(Cloth,a,d,c,b,-f,u0,u1,v0,v1);
            }
        }

        // e is chart easting, m. a,b are northing limits, m.
        // y is deck elevation, m. seed selects stone shapes.
        void Revetment(float e, float a, float b, float y, int seed)
        {
            int count = Math.Max(3,(int)Ceiling((b-a)/1.83f)); // Stone stations.
            for (int i = 0; i < count; i++) // Revetment stone.
            {
                float t = (i+.5f)/count; // Along-edge fraction.
                float size = .76f+.49f*H(seed,i+1); // Radius, m.
                V p = WharfPoint(e+.31f*R(seed,i+4),Mix(a,b,t),
                                 y+.08f+.19f*H(seed,i+14)); // m.
                FallenBlock(p,Z,-X,size,seed*19+i,false);
                if (i%3==0) Box(Pile,p+X*.73f-Y*.23f,.235f,1.78f,.235f);
            }
            Beam(Pile,WharfPoint(e+.62f,a,y+.24f),
                 WharfPoint(e+.62f,b,y+.28f),.24f,.26f);
            SnowBank(WharfPoint(e-.18f,a,y),WharfPoint(e-.18f,b,y),
                     -X,1.14f,1.09f,seed+44);
        }

        // Shore drifts and retained quay backshore.
        void Backshore()
        {
            Revetment(130.12f,284.6f,298.57f,Deck,5101);
            Revetment(130.12f,305.2f,315.54f,Deck,5121);
            Revetment(128.8f,327.6f,332.2f,Quay,5141);
            Revetment(128.8f,336.8f,348.43f,Quay,5161);
            SnowBank(WharfPoint(131.6f,348.31f,Quay),WharfPoint(151.5f,348.31f,Quay),
                     -Z,1.03f,1.13f,5191);
            SnowBank(WharfPoint(164.6f,348.42f,Quay),WharfPoint(185.6f,348.42f,Quay),
                     -Z,1.01f,1.04f,5192);
            for (int i = 0; i < 6; i++) // Backshore stone.
            {
                V p = WharfPoint(131.3f+1.48f*i,346.6f+.52f*R(i,5193),Quay+.19f); // m.
                FallenBlock(p,X,Z,.82f+.51f*H(i,5194),5200+i,false);
            }
            for (int i = 0; i < 4; i++) // Quay access step.
            {
                V p = WharfPoint(130.24f-.43f*i,334.52f,Quay+.074f*i); // m.
                Box(Wood,p,.48f,.23f+.068f*i,2.06f);
                Cushion(p+Y*(.105f+.034f*i)+Z*.79f,X,Z,.24f,.28f,.11f,5210+i,Snow,7);
            }
        }

        // Original quay outline, working buildings and machinery.
        void HarbourWorks()
        {
            V[] o = IceStrait.Land[4]; // Original corners, m.
            V a = o[0], b = o[1], c = o[2], d = o[3]; // m.
            V centre = (a+c)*.5f; // Quay centre, m.
            float width = V.Distance(a,b), depth = V.Distance(b,c); // m.
            Box(Wet,centre+Y*((Bed+.95f)*.5f),width-.32f,.95f-Bed,depth-.32f);
            Box(Pile,centre+Y*1.025f,width,.31f,depth);
            BoardFloor(a,c,Quay,5300);
            SnowFloor(a,c,true,false);
            for (int i = 0; i < 3; i++) // Water edge.
            {
                V l = i==0 ? a:i==1 ? b:d; // Start, m.
                V r = i==0 ? b:c; // End, m.
                V f = i==0 ? -Z:i==1 ? X:Z; // Outside axis.
                int count = Math.Max(2,(int)Ceiling(V.Distance(l,r)/4.5f)); // Piles.
                FenderLine(l,r,f,count,610+i*10,true,false,0);
                EdgeRail(l,r,f,true);
                DockFringe(l+Y*Quay,r+Y*Quay,f,i==2 ? 7.1f:4.09f,
                           i==2 ? 4:5,610+i*10);
            }
            HarbourHouse(WharfPoint(179.6f,343.65f,Quay),X,Z,
                         9,6,3.43f,1.69f,Yellow,4,701,true);
            HarbourHouse(WharfPoint(157.8f,337.56f,Quay),X,Z,
                         10.6f,6.67f,3.46f,1.41f,Red,1,731,false);
            HarbourHouse(WharfPoint(146,336.43f,Quay),-Z,X,
                         11.86f,8,4.52f,2.63f,Tarred,2,751,false);
            HarbourHouse(WharfPoint(157.1f,345.67f,Quay),X,Z,
                         10.5f,5.8f,5.39f,2.12f,White,3,771,false);
            LeanRoof(WharfPoint(140.48f,336.3f,Quay),3.02f,5.21f,false,790);
            LeanRoof(WharfPoint(169.35f,336.53f,Quay),6.72f,4.48f,true,810);
            BoatSlip();
            OfficeFront();
            QuayStores();
            Winch(WharfPoint(182.2f,330.43f,Quay));
            Windsock(WharfPoint(171.7f,345.8f,Quay));
            Backshore();
            BoxStack(WharfPoint(165.04f,332.51f,Quay),2,5350);
            BoxStack(WharfPoint(166.32f,332.44f,Quay),3,5351);
            RopeCoil(WharfPoint(150.77f,329.1f,Quay+.041f),.58f,5352);
            Cushion(WharfPoint(135.1f,342.4f,Quay+.033f),X,Z,3.6f,1.93f,.89f,5353);
        }

        // s is a harbour surface key. Result is tile width, m.
        static float WorksScale(string s)
        {
            switch (s)
            {
                case Trodden: return 5.76f;
                case Planks: return 4.32f;
                case Tarred: return 3.42f;
                case White: return 3.42f;
                case Stone: return 3.86f;
                case Net: return 1.46f;
                default: return 3.4f;
            }
        }

        // o is cottage floor centre, m. u,v are ridge and lateral axes.
        // length,width,wall,rise are dimensions, m. s is siding.
        // seed selects details. lit,gable,store,blown select facade and roof treatments.
        void Cottage(V o, V u, V v, float length, float width, float wall,
                     float rise, string s, int seed, bool lit, bool gable,
                     bool store, bool blown)
        {
            float l = length*.5f, w = width*.5f; // Half-dimensions, m.
            V f = gable ? u:v; // Street-facing axis.
            V along = gable ? v:u; // Facade axis.
            float half = gable ? w:l; // Facade half-width, m.
            V front = o+f*(gable ? l:w); // Street facade, m.
            string trim = s==White ? Pile:White; // Trim finish.
            GableShell(o,u,v,l,w,wall,rise,s,trim);
            WinterRoof(o,u,v,l,w,wall,rise,seed,true,false,blown);
            if (store)
            {
                WorkDoor(front+Y*.081f,along,f,2.26f,2.23f,true,Pile);
                WorkWindow(front+along*(half-.71f)+Y*1.68f,along,f,.67f,.78f,false);
                return;
            }
            float doorOffset = gable ? -.61f:length>6.6f ? -.59f:-.82f; // m.
            V door = front+along*doorOffset; // Threshold, m.
            WorkDoor(door+Y*.075f,along,f,1.01f,2.07f,false,s==White ? Red:Pile);
            WorkWindow(front+along*(half*.56f)+Y*1.51f,along,f,.94f,1.12f,lit);
            if (!gable && length>6.6f)
                WorkWindow(front-along*(half*.67f)+Y*1.58f,along,f,.91f,1.09f,lit);
            V end = gable ? o+v*w:o+u*l; // Secondary facade, m.
            V endAxis = gable ? u:v, endFace = gable ? v:u; // Wall axes.
            WorkWindow(end+Y*1.62f,endAxis,endFace,.93f,1.08f,false);
            if (gable)
                WorkWindow(front+Y*(wall+.49f),along,f,
                           wall>3.7f ? 1.01f:.78f,wall>3.7f ? 1.04f:.8f,lit);
            else if (rise>1.84f)
                WorkWindow(o+u*l+Y*(wall+.52f),v,u,.68f,.71f,false);
            if (wall>3.15f)
                Porch(door-Y*.18f,along,f,1.43f,seed+4);
            else
            {
                V low = door+f*.83f+Y*2.26f; // Canopy lip, m.
                V high = door+Y*2.59f; // Wall contact, m.
                V up = Unit(Y+f*.39f,Y); // Roof normal.
                Solid(Roof,(low+high)*.5f,along*.86f,(high-low)*.5f,up*.063f);
                Cushion((low+high)*.5f+Y*.096f,along,f,.89f,.47f,.19f,seed+5,Snow,8);
            }
            float x = seed%2==0 ? -.47f*l:.33f*l; // Chimney station, m.
            Chimney(o+u*x-v*.38f+Y*(wall+rise-rise*.38f/w-.13f),
                    1.31f+.45f*H(seed,14));
        }

        // Terrain queries remain in this post-coast stage.
        void Settlement()
        {
            V[] sitesLocal =
            {
                P(123.08f,288.21f),P(127.12f,294.83f),P(123.58f,310.12f),
                P(114.61f,302.54f),P(124.53f,355.28f),P(132.64f,359.76f)
            }; // Cottage centres, world m.
            float[] angles = { .046f,-.043f,-.069f,0,.173f,-.156f }; // Rotations, rad.
            float[] lengths = { 7.12f,5.57f,8.36f,6.37f,8.19f,6.66f }; // Ridge lengths, m.
            float[] widths = { 4.36f,4.21f,4.83f,4.42f,4.91f,4.37f }; // Depths, m.
            float[] walls = { 3.34f,2.87f,3.91f,3.09f,3.61f,2.94f }; // Wall heights, m.
            float[] rises = { 2.13f,1.47f,2.17f,2.06f,2.37f,1.62f }; // Gable rises, m.
            string[] paints = { Tarred,Red,White,Yellow,Red,Tarred }; // Siding keys.
            V[] service = new V[6]; // Service attachments, m.
            V upperDoor = V.Zero; // Elevated house threshold, m.

            // a,b are wall endpoints, m. f points away from the wall.
            // depth,rise are drift dimensions, m. seed selects its profile.
            void Apron(V a, V b, V f, float depth, float rise, int seed)
            {
                float spanLength = V.Distance(a,b); // Wall span, m.
                if (spanLength<.09f) return;
                int count = Math.Max(3,(int)Ceiling(spanLength/1.19f)); // Intervals.
                V[,] g = new V[count+1,4], under = new V[count+1,4]; // Apron shell, m.
                for (int ai = 0; ai <= count; ai++) // Wall station.
                {
                    float fraction = (float)ai/count; // Length fraction.
                    V contact = V.Lerp(a,b,fraction); // Wall contact, m.
                    float spread = depth*(.86f+.14f*Field(fraction*4,seed)); // m.
                    float wallGround = index.At(Flat(contact)); // Terrain at wall, m.
                    float crown = Max(wallGround+.12f,contact.Y+rise*
                        (.82f+.16f*Field(fraction*3,seed+1))); // Crown elevation, m.
                    for (int aj = 0; aj < 4; aj++) // Apron section.
                    {
                        float r = aj==0 ? 0:aj==1 ? .27f:aj==2 ? .61f:1; // Spread fraction.
                        V sample = Flat(contact)+f*(spread*r-.061f); // Plan point, m.
                        float land = index.At(sample); // Local terrain, m.
                        float surface = Mix(crown,land-.047f,Ease(0,1,r)); // m.
                        if (aj<3) surface = Max(surface,land+.043f);
                        g[ai,aj] = sample+Y*surface;
                        under[ai,aj] = sample+Y*(Min(surface,land)-.23f);
                    }
                }
                SnowSheet(g,under,Y);
            }

            // Search the toe for a street edge near the desired 3.65 m floor.
            float best = float.MaxValue; // Site error, m.
            for (int trial = 0; trial <= 48; trial++) // Candidate station.
            {
                float candidate = 119.3f-trial*.16f; // Street-edge easting, m.
                V southFoot = P(candidate,302.54f-lengths[3]*.5f); // m.
                V northFoot = P(candidate,302.54f+lengths[3]*.5f); // m.
                float southHeight = index.At(southFoot); // South front ground, m.
                float northHeight = index.At(northFoot); // North front ground, m.
                float middleHeight = index.At(P(candidate,302.54f)); // Centre ground, m.
                float predicted = Max(southHeight,northHeight)+.5f; // Floor, m.
                float score = Abs(predicted-3.65f)+
                              1.7f*Abs(southHeight-northHeight)+
                              1.2f*Max(0,middleHeight-predicted+.16f)+
                              4*Max(0,3-predicted)+4*Max(0,predicted-4.5f); // m.
                if (score<best)
                {
                    best = score;
                    sitesLocal[3] = P(candidate-widths[3]*.5f,302.54f);
                }
            }

            for (int i = 0; i < sitesLocal.Length; i++) // Cottage.
            {
                bool gable = i==0 || i==2; // Sea-facing gable.
                bool store = i==5; // Unheated dark store.
                bool elevated = i==3; // Single house cut into the toe.
                float angle = angles[i]; // Rad.
                V u = gable ? X*Cos(angle)-Z*Sin(angle):
                              Z*Cos(angle)+X*Sin(angle); // Ridge direction.
                V v = gable ? Z*Cos(angle)+X*Sin(angle):
                              X*Cos(angle)-Z*Sin(angle); // Cross-ridge direction.
                float l = lengths[i]*.5f, w = widths[i]*.5f; // Half-dimensions, m.
                V origin = sitesLocal[i]; // Plan centre, m.
                float frontLow = float.MaxValue, frontHigh = float.MinValue; // Front ground, m.
                float low = float.MaxValue, high = float.MinValue; // Corner extrema, m.
                for (int j = 0; j < 4; j++) // Wall corner.
                {
                    float along = (j&1)==0 ? -l:l; // Ridge offset, m.
                    float side = (j&2)==0 ? -w:w; // Lateral offset, m.
                    V q = origin+u*along+v*side; // Corner, m.
                    float corner = index.At(q); // Approved ground, m.
                    low = Min(low,corner);
                    high = Max(high,corner);
                    if (gable ? along>0:side>0)
                    {
                        frontLow = Min(frontLow,corner);
                        frontHigh = Max(frontHigh,corner);
                    }
                }
                float desired = Max(frontHigh+.39f,Min(high+.12f,frontHigh+.55f)); // m.
                float floor = Min(frontLow+1.18f,desired); // Street floor, m.
                if (elevated)
                    floor = Min(frontLow+1.35f,Max(3,Min(4.5f,frontHigh+.5f)));
                float bottom = low-.4f; // Buried footing base, m.
                V o = origin+Y*floor; // Floor centre, m.
                Solid(Stone,origin+Y*((bottom+floor)*.5f),
                      u*(l+.051f),Y*((floor-bottom)*.5f),v*(w+.061f));
                Solid(Pile,o-Y*.038f,u*(l+.097f),Y*.087f,v*(w+.105f));
                int seed = 5510+i*71; // Building variation.
                Cottage(o,u,v,lengths[i],widths[i],walls[i],rises[i],paints[i],
                        seed,i==1 || i==4,gable,store,!gable);

                V street = gable ? u:v; // Downhill facade direction.
                V facade = gable ? v:u; // Along-facade direction.
                float half = gable ? w:l; // Street facade half-width, m.
                float halfDepth = gable ? l:w; // Building half-depth, m.
                V front = o+street*halfDepth, back = o-street*halfDepth; // Facades, m.
                service[i] = front+street*.119f+facade*(half-.42f)+Y*(walls[i]-.29f);
                float doorOffset = store ? 0:gable ? -.61f:lengths[i]>6.6f ? -.59f:-.82f; // m.
                V door = front+facade*doorOffset; // Threshold, m.
                float clearance = store ? 1.29f:.78f; // Door clearance, m.
                Apron(back-facade*half,back+facade*half,-street,
                      elevated ? 2.01f:1.64f,1.21f,seed+11);
                Apron(front-facade*half,door-facade*clearance,street,
                      elevated ? 1.61f:.89f,.47f,seed+12);
                Apron(door+facade*clearance,front+facade*half,street,
                      elevated ? 1.68f:1.02f,.57f,seed+13);
                Apron(back-facade*half,front-facade*half,-facade,
                      elevated ? 1.84f:1.09f,.69f,seed+14);
                Apron(back+facade*half,front+facade*half,facade,
                      elevated ? 1.91f:1.13f,.83f,seed+15);
                V landing = Flat(door)+street*.89f; // Lower step, m.
                float ground = index.At(landing); // Landing ground, m.
                float difference = Max(.11f,floor+.074f-ground); // Flight rise, m.
                int steps = Math.Max(1,Math.Min(6,(int)Ceiling(difference/.192f))); // Treads.
                if (elevated)
                {
                    upperDoor = door;
                    V[,] terrace = new V[7,4], baseGrid = new V[7,4]; // Shoulder grids, m.
                    for (int ti = 0; ti < 7; ti++) // Terrace width station.
                    for (int tj = 0; tj < 4; tj++) // Terrace depth station.
                    {
                        float lateral = (ti-3)*1.01f; // Along-facade offset, m.
                        float distance = tj*.72f; // Downhill distance, m.
                        V plan = Flat(front)+facade*lateral+street*distance; // m.
                        float original = index.At(plan); // Existing slope, m.
                        float blend = Max(Ease(.82f,2.16f,distance),
                                          Ease(2.05f,3.03f,Abs(lateral))); // Edge taper.
                        float seat = Mix(floor-.081f,original-.032f,blend); // Terrace, m.
                        terrace[ti,tj] = plan+Y*Max(original-.032f,seat);
                        baseGrid[ti,tj] = plan+Y*(Min(original,seat)-.21f);
                    }
                    SnowSheet(terrace,baseGrid,Y);
                }
                else
                {
                    for (int j = 0; j < steps; j++) // Short entrance step.
                    {
                        float t = (j+1f)/steps; // Rise fraction.
                        float y = Mix(ground,floor+.074f,t); // Tread elevation, m.
                        V q = Flat(door)+street*(.24f+(steps-j-1)*.283f)+Y*(y-.074f); // m.
                        Solid(Wood,q,facade*.667f,Y*.074f,street*.156f);
                    }
                }
                if (i==2 || i==4)
                {
                    V centre = o-u*(l+1.12f)-v*.12f; // Attached store, m.
                    float baseY = index.At(Flat(centre)); // Ground, m.
                    float h = Max(1.78f,floor+2.17f-baseY); // Store height, m.
                    V basePoint = Flat(centre)+Y*(baseY-.19f); // Embedded base, m.
                    Solid(Tarred,basePoint+Y*(h*.5f),u*1.13f,Y*(h*.5f),v*1.38f);
                    V upper = basePoint+u*1.14f+Y*(h+.48f); // Wall flashing, m.
                    V lower = basePoint-u*1.32f+Y*h; // Low eave, m.
                    V normal = Unit(Y-u*.195f,Y); // Roof normal.
                    Solid(Roof,(upper+lower)*.5f,v*1.53f,(upper-lower)*.5f,normal*.069f);
                    RoofDeposit(lower+normal*.074f,upper+normal*.074f,
                                v,1.53f,seed+23,false,.67f,false);
                    WorkDoor(basePoint+v*1.38f+Y*.22f,u,v,.95f,1.55f,false,Wood);
                    Apron(basePoint-u*1.13f-v*1.38f,basePoint-u*1.13f+v*1.38f,
                          -u,.91f,.78f,seed+24);
                }
            }

            V rack = P(123.54f,343.27f); // Drying rack midpoint, m.
            V[] peaks = new V[6]; // A-frame apex positions, m.
            V[,] shoulders = new V[6,2]; // Side supports, m.
            for (int i = 0; i < 6; i++) // Drying bent.
            {
                V centre = rack+Z*((i-2.5f)*1.82f)+X*(.077f*i); // m.
                V a = centre-X*1.26f, b = centre+X*1.26f; // Foot locations, m.
                float ha = index.At(a), hb = index.At(b); // Ground elevations, m.
                a += Y*(ha-.28f);
                b += Y*(hb-.28f);
                V top = centre+Y*(Max(ha,hb)+3.15f); // Apex, m.
                peaks[i] = top;
                Beam(Pile,a,top+X*.061f+Y*.1f,.134f,.143f);
                Beam(Pile,b,top-X*.061f+Y*.1f,.134f,.143f);
                shoulders[i,0] = V.Lerp(a,top,.67f);
                shoulders[i,1] = V.Lerp(b,top,.67f);
                Beam(Wood,shoulders[i,0]-X*.112f,shoulders[i,1]+X*.112f,.12f,.121f);
                for (int j = 0; j < 2; j++) // Foot drift.
                {
                    V q = j==0 ? a:b; // Embedded foot, m.
                    Cushion(q+Y*.23f,X,Z,.61f,.69f,.46f,5610+i*3+j,Snow,7);
                }
                if (i>0)
                {
                    Rod(Wood,peaks[i-1],peaks[i],.092f,6);
                    for (int j = 0; j < 2; j++) // Long drying pole.
                        Rod(Wood,shoulders[i-1,j],shoulders[i,j],.076f,6);
                }
            }

            V[] poles = { P(129.62f,299.06f),P(121.13f,301.16f),
                          P(127.89f,315.86f),P(127.58f,334.89f),
                          P(127.65f,347.73f),P(129.01f,354.74f) }; // Pole stations, m.
            V[] wire = new V[poles.Length]; // Crossarm centres, m.
            for (int i = 0; i < poles.Length; i++) // Power pole.
            {
                V p = poles[i]; // Plan centre, m.
                float h = index.At(p); // Ground elevation, m.
                V basePoint = p+Y*(h-.52f); // Embedded base, m.
                V top = p+Y*(h+6.76f+.42f*H(i,5651))
                      -X*(.19f+.27f*H(i,5652))+Z*(.26f*R(i,5653)); // Crown, m.
                Cylinder(Pile,basePoint,top,.155f,.093f,7,false);
                wire[i] = top-Y*.31f;
                Beam(Wood,wire[i]-X*.79f,wire[i]+X*.79f,.12f,.148f);
                for (int k = 0; k < 2; k++) // Stand-off.
                {
                    V q = wire[i]+X*((2*k-1)*.61f); // m.
                    Drum(White,q+Y*.047f,.067f,.058f,.176f,6);
                    if (i>0)
                        Cable(wire[i-1]+X*((2*k-1)*.61f)+Y*.202f,
                              q+Y*.202f,.63f+.32f*H(i,5664+k),.018f,7);
                }
                Cushion(p+Y*(h-.07f),X,Z,.82f,.76f,.49f,5670+i,Snow,8);
            }
            int[] connections = { 1,0,2,1,5,5 }; // Service pole indices.
            for (int i = 0; i < service.Length; i++) // Service drop.
                Cable(wire[connections[i]]+Y*.16f,service[i],.49f,.017f,5);
            Cable(wire[3]+Y*.13f,WharfPoint(142.01f,336.2f,Quay+4.28f),.85f,.019f,8);
            Cable(wire[4]+Y*.13f,WharfPoint(151.86f,345.67f,Quay+5.17f),1.1f,.019f,9);

            const int runs = 23; // Shore path intervals.
            V[,] path = new V[runs+1,5], bed = new V[runs+1,5]; // Path grids, m.
            V pathStart = P(131.13f,302.04f); // Deck landing, m.
            V pathEnd = Flat(upperDoor)+X*.81f; // Upper landing, m.
            V[] centres = new V[runs+1]; // Path centreline, m.
            for (int i = 0; i <= runs; i++) // Path station.
            {
                float t = (float)i/runs; // Shoreward fraction.
                V plan = V.Lerp(pathStart,pathEnd,t)+Z*(1.81f*Sin(PI*t)-.57f*Sin(Turn*t)); // m.
                float land = index.At(plan); // Centre ground, m.
                float seat = Mix(land+.051f,upperDoor.Y-.058f,Ease(.79f,1,t)); // m.
                centres[i] = plan+Y*Max(land+.035f,seat);
                for (int j = 0; j < 5; j++) // Cross-path sample.
                {
                    float offset = (j-2)*.421f; // Lateral offset, m.
                    V q = plan+Z*offset; // Plan sample, m.
                    float original = index.At(q); // Local ground, m.
                    float road = Mix(Deck+.065f,original+.055f,Ease(0,.2f,t)); // m.
                    road = Max(road,seat-.03f);
                    path[i,j] = q+Y*(Max(original+.029f,road)+.012f*R(i,5690+j)
                              +(j==0 || j==4 ? .047f:0));
                    bed[i,j] = q+Y*(original-.21f);
                }
            }
            SnowSheet(path,bed,Y,-1,-1,Trodden);
            for (int i = 1; i <= runs; i++) // Uphill stair interval.
            {
                V first = centres[i-1], second = centres[i]; // Path endpoints, m.
                float dh = second.Y-first.Y; // Rise, m.
                if (dh<.125f) continue;
                int steps = Math.Min(4,(int)Ceiling(dh/.19f)); // Short treads.
                V direction = Unit(Flat(second-first),-X); // Flight axis.
                V lateral = Unit(V.Cross(Y,direction),Z); // Tread direction.
                float length = Flat(second-first).Length()/steps; // Going, m.
                for (int j = 0; j < steps; j++) // Step.
                {
                    float t = (j+.5f)/steps; // Flight fraction.
                    V q = V.Lerp(first,second,t)+Y*(dh/(2*steps)+.047f); // m.
                    Solid(Wood,q,direction*(length*.515f),Y*.063f,lateral*.66f);
                }
            }

            V previous = V.Zero; // Previous fence station, m.
            for (int i = 0; i < 6; i++) // Fence post.
            {
                V q = P(119.68f+.37f*Sin(i*.91f),315.7f+i*2.21f); // m.
                float h = index.At(q); // Ground elevation, m.
                V top = q+Y*(h+1.37f+.21f*R(i,5700))-X*.095f; // Post crown, m.
                Beam(Pile,q+Y*(h-.29f),top,.137f,.145f);
                if (i>0)
                {
                    Beam(Wood,previous-Y*.29f,top-Y*.29f,.081f,.132f);
                    Beam(Wood,previous-Y*.76f,top-Y*.76f,.073f,.099f);
                }
                Cushion(top,X,Z,.115f,.11f,.087f,5701+i,Snow,6);
                previous = top;
            }

            V rampA = WharfPoint(131.4f,302.05f,Deck+.04f); // Deck landing, m.
            V rampB = P(127.32f,302.72f); // Bank landing, m.
            rampB += Y*(index.At(rampB)+.132f);
            V across = Unit(V.Cross(Y,rampB-rampA),Z); // Ramp width direction.
            V normalRamp = Unit(V.Cross(rampB-rampA,across),Y); // Ramp normal.
            if (normalRamp.Y<0) normalRamp = -normalRamp;
            Solid(Planks,(rampA+rampB)*.5f,across*1.18f,
                  (rampB-rampA)*.5f,normalRamp*.093f);
            for (int i = 0; i < 2; i++) // Ramp kerb.
            {
                V arm = across*((2*i-1)*1.11f); // m.
                Beam(Pile,rampA+arm+Y*.118f,rampB+arm+Y*.118f,.14f,.156f);
            }
            for (int i = 0; i < 6; i++) // Shore step.
            {
                float t = (i+.5f)/6; // Flight fraction.
                V q = V.Lerp(rampA,rampB,t)+across*2.04f; // m.
                q.Y = Max(q.Y,index.At(Flat(q))+.105f);
                Solid(Wood,q,X*.351f,Y*.093f,Z*.68f);
                Cushion(q+Z*.48f+Y*.082f,X,Z,.29f,.21f,.14f,5710+i,Snow,7);
            }
        }

// ==== END HARBOUR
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
            const int maxIce = 358;   // Optional shore icicle count.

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
                foreach (IceSite site in iceSites) Icicle(site);
                iceSites.Clear();

                // The coast's own budget counts from a fixed number, so the
                // approved coast stays the same whatever the harbour uses.
                int works = triangles;
                triangles = CoastStart;
                Coast(Limit - triangles - 15400);
                Details();
                triangles = works;
                Settlement();
                if (triangles > WorksLimit)
                    throw new InvalidOperationException("Harbour mesh budget exceeded.");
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
            public readonly byte[] Mask = new byte[Size * Size * 4]; // Metallic, AO, detail, smoothness.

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

            // u,v are coordinates in repeats. nx,ny are lattice periods per tile.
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
                internal static readonly float[] Body = new float[Size * Size]; // Mineral patches.
                internal static readonly float[] Chip = new float[Size * Size]; // Broken flakes.
                internal static readonly float[] Fine = new float[Size * Size]; // Fine granular relief.
                internal static readonly float[] Grain = new float[Size * Size]; // Pixel grain.
                internal static readonly float[] Run = new float[Size * Size]; // Water streaks.
                internal static readonly float[] Fibre = new float[Size * Size]; // Vertical fibres.
                internal static readonly float[] Beds = new float[Size * Size]; // Thin laminations.
                internal static readonly float[] Joint = new float[Size * Size]; // Broken seams.
                internal static readonly float[] Split = new float[Size * Size]; // Vertical cracks.
                internal static readonly float[] Drift = new float[Size * Size]; // Wind-packed deposits.
                internal static readonly float[] Warp = new float[Size * Size]; // Texture displacement.
                internal static readonly float[] Shelf = new float[Size * Size]; // Original snow deposits.
                internal static readonly float[] Slab = new float[Size * Size]; // Flow composition.
                internal static readonly float[] Dust = new float[Size * Size]; // Original snow specks.
                internal static readonly float[] Rough = new float[Size * Size]; // Bed friability.
                internal static readonly float[] FrostField = new float[Size * Size]; // Snow affinity.
                internal static readonly float LightThreshold; // Affinity at 20 percent coverage.
                internal static readonly float HeavyThreshold; // Affinity at 59 percent coverage.

                // Exposed ledge strength for each existing basalt contact.
                // Neighbouring strong courses form groups separated by bare rock.
                static readonly float[] Courses =
                {
                    .96f,.34f,.04f,.07f,.42f,
                    .92f,.82f,.35f,.06f,.03f,
                    .98f,.45f,.27f,.89f,.08f,
                    .03f,.31f,.97f,.86f,.37f,
                    .04f,.08f,.93f,.42f,.28f
                };

                // u,v are periodic coordinates. grain,chip,fine are mineral fractions.
                // joint,split,shelf,slab,dust,rough receive original material fractions.
                // affinity is the independent frost adhesion field.
                static void Basalt(float u, float v, float grain, float chip, float fine,
                                   out float joint, out float split, out float shelf,
                                   out float slab, out float dust, out float rough,
                                   out float affinity)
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

                    // The original mineral outputs above remain independent.
                    // Warped shelter patches interrupt and bridge individual beds.
                    float px = u + .037f * (w - .5f) + .013f * (chip - .5f);
                    float py = v + .033f * (z - .5f) + .018f * (body - .5f);
                    float patch = .59f * Tile(px, py, 6, 7, 8110)
                                + .26f * Tile(py, px, 13, 16, 8111)
                                + .15f * broken;
                    float packed = Ease(.25f, .76f, patch);
                    float scour = 1 - Ease(.19f, .43f, patch);
                    float ragged = .14f * (chip - .5f)
                                 + .076f * (fine - .5f)
                                 + .069f * (erosion - .5f)
                                 + .026f * (grain - .5f);
                    float weight = Courses[layer];
                    float yLocal = relative + ragged;
                    float cap = Cap(u, yLocal, layer, weight, 8120);
                    float thin = 0;

                    // Only selected rough beds carry closely spaced subsidiary lines.
                    if (weight > .23f && H(layer, 8130) > .43f)
                    {
                        float offset = .13f + .19f * H(layer, 8131);
                        thin = Cap(u, yLocal - offset, layer, .34f, 8132);
                        if (weight > .79f)
                            thin = Max(thin,
                                Cap(u, yLocal + offset * .74f, layer, .26f, 8140));
                    }

                    float seam = Max(cap, .75f * thin);
                    float edge = 1 - Ease(.018f, .135f, Abs(yLocal - .03f));
                    float hanging = (1 - Ease(.015f, .35f, Abs(yLocal + .12f)))
                                  * Ease(.47f, .76f, .60f * chip + .40f * fracture)
                                  * weight;
                    float flecks = Ease(.53f, .84f,
                        .36f * fine + .30f * grain + .21f * chip + .13f * erosion);
                    float mineralDust = .46f * crumble + .26f * fine
                                      + .17f * grain + .11f * erosion;
                    float snow = (.47f * seam + .105f * weight * edge
                                + .14f * hanging) * (1 - .88f * scour);
                    float veil = .38f * packed + .095f * cloud
                               + .125f * mineralDust + .075f * flecks * packed;
                    float brokenEdge = .067f * (grain - .5f) + .053f * (fine - .5f);
                    affinity = Sat(.035f + snow + veil + brokenEdge
                                 + .14f * Max(joint, split) - .11f * scour);
                }

                // u is horizontal tile phase. y is signed bed distance in courses.
                // layer is the contact number. weight selects its carrying strength.
                // seed identifies the irregular family of tapered deposits.
                static float Cap(float u, float y, int layer, float weight, int seed)
                {
                    if (weight < .10f || Abs(y) > .52f) return 0;
                    int cells = 4 + (int)(7 * H(layer, seed));
                    float phase = Frac(u + H(layer, seed + 1)) * cells;
                    int cell = (int)Floor(phase);
                    float best = 0;

                    for (int j = cell - 1; j <= cell + 1; j++)
                    {
                        int id = layer * 53 + (j + cells) % cells;
                        float centre = j + .5f + .25f * R(id, seed + 2);
                        float half = .095f + .47f * H(id, seed + 3);
                        float x = Abs(phase - centre) / half;
                        if (x >= 1.12f) continue;
                        float taper = 1 - Ease(.05f, 1.10f, x);
                        float width = .024f + .35f * weight * H(id, seed + 4);
                        float offset = .026f + .047f * R(id, seed + 5);
                        float distance = Abs(y - offset);
                        float thickness = width * (.08f + .92f * taper);
                        float strip = 1 - Ease(.035f * thickness, thickness, distance);
                        float supply = .51f + .49f * H(id, seed + 6);
                        float survivor = Ease(.08f, .27f, H(id, seed + 7));
                        best = Max(best, strip * supply * survivor *
                            (.19f + .81f * taper) * (.48f + .63f * weight));
                    }
                    return best;
                }

                // Stamp periodic inclined snow-filled fractures and the fine
                // deposits immediately below their lower ends. Distances are
                // measured in metres on an intermediate 21 m basalt tile.
                static void Fractures()
                {
                    const float tile = 21; // Representative physical tile width, m.
                    const float pixels = Size / tile; // Pixel density, pixels per m.
                    for (int j = 0; j < 39; j++)
                    {
                        int seed = 8600 + 73 * j;
                        float x = tile * H(seed, 1);
                        float y = tile * H(seed, 2);
                        float length = 1 + 2.94f * H(seed, 3);
                        float width = .052f + .097f * H(seed, 4);
                        float lean = .49f * R(seed, 5);
                        float bend = .13f * R(seed, 6);
                        float fan = .31f + .76f * H(seed, 7);
                        int first = (int)Floor((y - length - fan) * pixels);
                        int last = (int)Ceiling((y + .15f) * pixels);

                        for (int row = first; row <= last; row++)
                        {
                            float down = y - (row + .5f) / pixels;
                            float t = Sat(down / length);
                            float axis = x + lean * length * t
                                       + bend * Sin(PI * t)
                                       + .045f * Field(down / .36f, seed + 8);
                            float below = Max(0, down - length);
                            float spread = width + .61f * below;
                            int left = (int)Floor((axis - spread - .12f) * pixels);
                            int right = (int)Ceiling((axis + spread + .12f) * pixels);
                            int v = (row % Size + Size) % Size;

                            for (int column = left; column <= right; column++)
                            {
                                int u = (column % Size + Size) % Size;
                                int q = v * Size + u;
                                float rough = .047f * (Chip[q] - .5f)
                                            + .028f * (Fine[q] - .5f);
                                float d = Abs((column + .5f) / pixels - axis + rough);
                                float coverage;

                                if (down <= length)
                                {
                                    float edge = width * (.48f + .52f * Sin(PI * t));
                                    float start = Ease(-.06f, .22f, down);
                                    coverage = start * (1 - Ease(.15f * edge, edge, d));
                                }
                                else
                                {
                                    float plume = 1 - Ease(.02f, fan, below);
                                    coverage = plume * (1 - Ease(.10f * spread, spread, d))
                                             * (.32f + .56f * Fine[q] + .12f * Grain[q]);
                                }

                                float shelter = .64f + .36f * Body[q];
                                float value = FrostField[q];
                                FrostField[q] = Sat(value + (.41f + .18f * Grain[q])
                                                  * coverage * shelter);
                            }
                        }
                    }
                }

                // histogram is the affinity distribution. cover is target area fraction.
                // Result is a deterministic material threshold.
                static float Threshold(int[] histogram, float cover)
                {
                    int wanted = (int)(Size * Size * cover);
                    int sum = 0;
                    for (int i = histogram.Length - 1; i >= 0; i--)
                    {
                        sum += histogram[i];
                        if (sum >= wanted)
                            return (i + .5f) / histogram.Length;
                    }
                    return 0;
                }

                static Fields()
                {
                    int[] histogram = new int[2048]; // Distribution of frost affinity.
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
                               out float slab, out float dust, out float rough,
                               out float affinity);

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
                        FrostField[q] = affinity;
                    }

                    Fractures();
                    for (int i = 0; i < FrostField.Length; i++)
                        histogram[Math.Min(histogram.Length - 1,
                            (int)(FrostField[i] * histogram.Length))]++;

                    LightThreshold = Threshold(histogram, .20f);
                    HeavyThreshold = Threshold(histogram, .59f);
                }
            }

// ==== TEXTURES
            // surface is a harbour material key. u,v are tile coordinates, repeats.
            // q is the Fields pixel index. colour is sRGB. h is relief, m.
            // metal,ao,gloss are metallic, ambient occlusion and smoothness fractions.
            static void WorksTexel(string surface, float u, float v, int q, out V colour,
                                   out float h, out float metal, out float ao, out float gloss)
            {
                float broad = Fields.Broad[q], body = Fields.Body[q]; // Large-scale fractions.
                float fine = Fields.Fine[q], grain = Fields.Grain[q]; // Grain fractions.
                float chip = Fields.Chip[q], warp = Fields.Warp[q]; // Detail and displacement.
                float fibre = Fields.Fibre[q], run = Fields.Run[q]; // Directional fractions.
                float drift = Fields.Drift[q]; // Wind deposit fraction.
                metal = 0;
                ao = 1;
                gloss = .22f;
                h = 0;
                colour = RGB(128,122,112);

                if (surface==Trodden)
                {
                    float grit = Tile(u+.014f*body,v+.009f*warp,29,37,6101); // Aggregate.
                    float tread = Tile(u+.017f*warp,v+.018f*chip,34,17,6102); // Compaction.
                    float soil = Ease(.29f,.77f,.39f*broad+.28f*body+
                                       .19f*grit+.14f*grain); // Entrained dirt.
                    float wet = Ease(.48f,.79f,.43f*drift+.31f*tread+.26f*fine); // Ice.
                    float crystal = Ease(.68f,.92f,.61f*grain+.39f*chip); // Snow grains.
                    float centre = 1-Ease(.047f,.33f,Seam(v-.5f+
                                   .018f*(broad-.5f))); // Broad compaction.
                    float value = .492f-.092f*soil-.033f*wet-.066f*centre+
                                  .043f*(tread-.5f)+.023f*(grain-.5f); // Linear brightness.
                    value = Max(.343f,Min(.507f,value));
                    colour = new V(Encode(value+.029f*soil+.009f*centre),
                                   Encode(value-.008f*soil),
                                   Encode(value-.051f*soil-.018f*centre+.019f*wet));
                    h = .014f*(body-.5f)+.008f*(tread-.5f)+.005f*(grit-.5f)
                      + .0027f*(fine-.5f)+.0012f*(grain-.5f)-.006f*wet;
                    ao = .938f+.046f*body-.07f*soil;
                    gloss = .24f+.36f*wet+.078f*crystal;
                    return;
                }

                if (surface==Planks || surface==Tarred || surface==White)
                {
                    bool deck = surface==Planks; // Weathered boarding.
                    bool black = surface==Tarred; // Tar finish.
                    int boards = deck ? 24:19; // Boards per repeat.
                    float plank = Frac(u)*boards; // Board coordinate.
                    int board = (int)Floor(plank); // Board index.
                    float age = H(board,deck ? 6201:6202); // Board age.
                    float joint = 1-Ease(.005f,.037f,Seam(plank)); // Board edge.
                    float bevel = 1-Ease(.021f,.084f,Seam(plank)); // Edge rounding.
                    float longGrain = Tile(u+.0021f*warp,v,187,6,6203); // Fibres.
                    float fibreWave = .5f+.5f*Sin(Turn*(217*u+.23f*warp+
                                      .091f*body+.053f*chip)); // Wood figure.
                    float bleach = .37f*run+.26f*fibre+.23f*longGrain+.14f*body; // Weathering.
                    float wear = Ease(.49f,.79f,.31f*chip+.27f*fine+
                                      .24f*run+.18f*grain); // Paint wear.
                    float value; // Linear middle-channel brightness.
                    if (deck)
                    {
                        float replacement = age>.86f ? .038f:age<.15f ? -.034f:0; // Tone.
                        float wash = Tile(u+.009f*warp,v,19,3,6207); // Wet wood variation.
                        value = .151f+.049f*(age-.5f)+replacement
                              + .037f*(bleach-.5f)+.018f*(fibreWave-.5f)
                              + .014f*(grain-.5f)+.018f*(longGrain-.5f)
                              + .023f*(wash-.5f);
                        value = Max(.103f,Min(.221f,value));
                        value *= 1-.53f*joint-.079f*bevel;
                        colour = new V(Encode(value*1.104f),
                                       Encode(value),Encode(value*.868f));
                        gloss = .19f+.14f*run+.061f*wash-.059f*joint;
                    }
                    else if (black)
                    {
                        value = .028f+.011f*(age-.5f)+.012f*(bleach-.5f)
                              + .008f*(longGrain-.5f)+.004f*(grain-.5f)+.009f*wear;
                        value = Max(.015f,Min(.046f,value))*(1-.47f*joint);
                        colour = new V(Encode(value*.97f),
                                       Encode(value),Encode(value*1.03f));
                        gloss = .25f+.16f*run-.09f*wear-.06f*joint;
                    }
                    else
                    {
                        value = .496f+.064f*(age-.5f)+.073f*(bleach-.5f)
                              + .031f*(fibreWave-.5f)+.019f*(grain-.5f)-.067f*wear;
                        value = Max(.389f,Min(.575f,value))*(1-.39f*joint-.06f*bevel);
                        colour = new V(Encode(value*1.014f),
                                       Encode(value),Encode(value*.953f));
                        gloss = .23f+.09f*run-.087f*wear-.052f*joint;
                    }
                    h = .002f*(longGrain-.5f)+.0014f*(fibreWave-.5f)
                      + .001f*(grain-.5f)+.0011f*(grain-.5f)
                      - .0064f*joint-.0023f*bevel-(deck ? 0:.0011f*wear);
                    ao = .986f-.39f*joint-.072f*bevel-.041f*wear;
                    return;
                }

                if (surface==Stone)
                {
                    const int rows = 9; // Masonry courses per repeat.
                    float y = Frac(v)*rows+.074f*(warp-.5f)+.033f*(chip-.5f); // Course.
                    int row = ((int)Floor(y)%rows+rows)%rows; // Wrapped course.
                    int blocks = 5+(int)(3*H(row,6301)); // Stones per course.
                    float x = Frac(u)*blocks+H(row,6302)*2.37f+
                              .052f*(body-.5f)+.027f*(chip-.5f); // Stone coordinate.
                    int block = ((int)Floor(x)%blocks+blocks)%blocks; // Wrapped stone.
                    float dx = Seam(x)/blocks, dy = Seam(y)/rows; // Edge distances, repeats.
                    float edge = Min(dx,dy); // Mortar distance, repeats.
                    float mortar = 1-Ease(.0018f,.0067f,edge); // Mortar fraction.
                    float shoulder = 1-Ease(.004f,.016f,edge); // Worn edge.
                    float rock = H(block+6340,row+6320); // Block tone.
                    float salt = Ease(.54f,.79f,.43f*body+.32f*chip+.25f*fine); // Mineral bloom.
                    float value = .112f+.094f*rock+.059f*(broad-.5f)
                                + .055f*(chip-.5f)+.027f*(grain-.5f)+.041f*salt; // Linear value.
                    value = Mix(Max(.061f,value),.071f+.032f*body,mortar);
                    colour = new V(Encode(value*1.023f),
                                   Encode(value),Encode(value*.934f));
                    h = .009f*(rock-.5f)*(1-mortar)+.007f*(chip-.5f)
                      + .0033f*(fine-.5f)+.0015f*(grain-.5f)
                      - .021f*mortar-.009f*shoulder;
                    ao = .95f-.35f*mortar-.13f*shoulder;
                    gloss = .16f+.088f*run-.073f*mortar;
                    return;
                }

                if (surface==Net)
                {
                    float a = 22*u+20*v+.16f*warp+.071f*body; // Twine phase, cycles.
                    float b = 22*u-20*v+.17f*warp-.082f*chip; // Opposite phase, cycles.
                    float first = 1-Ease(.023f,.093f,Seam(a)); // First twine.
                    float second = 1-Ease(.023f,.093f,Seam(b)); // Second twine.
                    float knot = first*second; // Knot density.
                    float thread = Max(first,second); // Cord fraction.
                    float twist = .5f+.5f*Sin(Turn*(103*u+79*v+.14f*warp)); // Fibre twist.
                    float depth = .48f*body+.31f*broad+.21f*chip; // Fold shading.
                    float hemp = Ease(.53f,.81f,.44f*broad+.28f*run+.28f*body); // Old fibres.
                    V dark = RGB(25,43,47); // Wet net sRGB.
                    V green = RGB(62,94,96); // Faded twine sRGB.
                    V rope = RGB(111,121,105); // Abraded knots sRGB.
                    V brown = RGB(104,86,64); // Hemp sRGB.
                    colour = V.Lerp(dark,green,.28f+.58f*depth);
                    colour = V.Lerp(colour,brown,.38f*hemp);
                    colour = V.Lerp(colour,rope,.46f*thread+.27f*knot);
                    colour *= .81f+.16f*fine+.084f*twist+.093f*grain;
                    h = .0049f*thread+.0027f*knot+.00086f*twist
                      + .0026f*(chip-.5f)+.00091f*(grain-.5f);
                    ao = .69f+.22f*thread+.069f*body;
                    gloss = .17f+.096f*run+.039f*thread;
                    return;
                }
            }

// ==== END TEXTURES
            // surface is one registered non-emissive material key.
            public Maps(string surface)
            {
                if (Array.IndexOf(Surfaces, surface) < 0)
                    throw new ArgumentException("Unknown Ice Strait material.", nameof(surface));

                const int n = Size; // Texture side length, pixels.
                float[] relief = new float[n * n]; // Physical relief, m.
                float scale = Scale(surface);
                V baseColour = RGB(59, 55, 50);
                int kind = 0; // Material family index.
                int frost = 0; // Added bedrock frost concentration class.

                switch (surface)
                {
                    case DustRock:
                        frost = 1;
                        baseColour = RGB(55, 52, 49);
                        break;
                    case CoatRock:
                        frost = 2;
                        baseColour = RGB(55, 52, 49);
                        break;
                    case DustShale:
                        frost = 1;
                        baseColour = RGB(63, 58, 53);
                        break;
                    case CoatShale:
                        frost = 2;
                        baseColour = RGB(63, 58, 53);
                        break;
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
                    case Trodden:
                    case Planks:
                    case Tarred:
                    case White:
                    case Stone:
                    case Net:
                        kind = 9;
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
                    float h = 0; // Physical relief, m.
                    V colour = baseColour;

                    switch (kind)
                    {
                        case 0:
                        {
                            bool shale = surface == Shale || surface == DustShale ||
                                         surface == CoatShale;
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

                            if (frost != 0)
                            {
                                float threshold = frost == 1 ? Fields.LightThreshold :
                                                              Fields.HeavyThreshold;
                                float affinity = Fields.FrostField[q];
                                float edge = Ease(threshold - .046f, threshold + .048f,
                                                  affinity);
                                float veil = Ease(threshold - .145f, threshold + .067f,
                                                  affinity);
                                float packed = Ease(threshold, threshold + .18f, affinity);
                                float cap = Sat(.72f * edge + .28f * veil);
                                float brightness = .594f + .049f * (drift - .5f)
                                                 + .030f * (fine - .5f)
                                                 + .014f * (grain - .5f)
                                                 + .023f * packed;
                                V frostColour = new V(Encode(brightness - .029f),
                                                       Encode(brightness),
                                                       Encode(brightness + .029f));
                                colour = V.Lerp(colour, frostColour, cap);
                                float lift = frost == 1 ? .008f : .013f;
                                h += cap * (lift + .006f * packed
                                   + .0025f * (fine - .5f) + .006f * fracture);
                                ao = Mix(ao, .965f + .019f * body, cap);
                                gloss = Mix(gloss, .195f + .064f * drift, cap);
                            }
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
                                    float frostAmount = Ease(.60f, .81f,
                                        .42f * broad + .29f * run + .19f * chip + .1f * fine);
                                    colour = V.Lerp(colour, RGB(194, 198, 194), .31f * frostAmount);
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

                        case 9:
                            WorksTexel(surface, u, v, q, out colour, out h,
                                       out metal, out ao, out gloss);
                            break;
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

                float separation = 2 * scale / n; // Central difference separation, m.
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
