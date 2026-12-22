using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;
using UV = System.Numerics.Vector2;

namespace Minnow
{
    // SoundingArt.cs
    // Hull world metres. East is +X, north is +Z, up is +Y.
    // Geometry is authored at dead low water.
    public sealed class SoundingArt
    {
        public const string Lamp = "FFD588";     // Amber emission, hexadecimal sRGB.
        public const string BlueLamp = "6FB2FF"; // Survey emission, hexadecimal sRGB.

        const string Mud = "BlackSilt";           // Submerged rock and mud.
        const string Weed = "Rockweed";           // Intertidal vegetation.
        const string Wet = "WetConglomerate";     // Washed red rock.
        const string Salt = "BarnacleEdge";       // Shell-covered upper shore.
        const string Lime = "SaltRim";            // Dried high-water deposit.
        const string Rock = "FundyConglomerate";  // Resistant conglomerate.
        const string Sand = "RedSandstone";       // Sandstone and eroding fans.
        const string Scar = "FreshBreak";         // Freshly exposed mineral.
        const string Soil = "RootMat";            // Earth and roots.
        const string Fir = "BlackSpruce";         // Evergreen foliage.
        const string Wood = "WeatheredTimber";    // Logs and old timber.
        const string Plank = "DeckPlanking";      // Walking boards.
        const string Iron = "MarineSteel";        // Exposed steel.
        const string Zinc = "GalvanizedSheet";    // Corrugated metal.
        const string White = "ChalkPaint";        // White clapboard.
        const string Ochre = "MustardPaint";      // Ochre clapboard.
        const string Green = "HarbourGreen";      // Green clapboard.
        const string Red = "OxidePaint";          // Faded red clapboard.
        const string Glass = "ColdGlass";         // Unlit glazing.
        const string Rubber = "FenderRubber";     // Tyres and seals.
        const string Rope = "TarredLine";         // Cordage and fishing net.
        const string Brick = "ChimneyBrick";      // Fired brick.

        public static readonly string[] Surfaces =
        {
            Mud, Weed, Wet, Salt, Lime, Rock, Sand, Scar, Soil, Fir,
            Wood, Plank, Iron, Zinc, White, Ochre, Green, Red,
            Glass, Rubber, Rope, Brick
        }; // Non-emissive texture keys in generation order.

        static readonly V X = V.UnitX; // East unit vector.
        static readonly V Y = V.UnitY; // Up unit vector.
        static readonly V Z = V.UnitZ; // North unit vector.

        const float Tau = 2 * PI;              // Full revolution, radians.
        const float High = SoundingWater.Tide; // High-water elevation, m.
        const float Rim = High + .5f;          // Upper salt boundary, m.
        const float Bottom = -4.2f;            // Buried mesh termination, m.
        const float Deck = .65f;               // Floating walking surface, m.
        const float Cell = 128;                // Spatial bucket side, m.
        const int Limit = 300000;              // Absolute triangle ceiling.
        const int Target = 296000;             // Preferred final triangle count.
        const int WetRows = 10;                // Intertidal sample count.
        const int DryRows = 14;                // Above-tide sample count.
        const int Rows = WetRows + DryRows;    // Shared coast profile length.

        public sealed class Piece
        {
            public string Surface;                  // Material or emission key.
            public string Group;                    // Independent motion group.
            public List<V> Points = new List<V>();  // Triangle positions, world m.
            public List<V> Normals = new List<V>(); // Unit shading normals.
            public List<UV> Uv = new List<UV>();    // Texture coordinates, repeats.
            internal V Low, High;                   // Spatial bounds, world m.
        }

        public readonly List<Piece> Pieces = new List<Piece>(); // Output streams.

        readonly Dictionary<(string, string, int, int), Piece> buckets =
            new Dictionary<(string, string, int, int), Piece>(); // Active spatial buckets.

        readonly List<Plant> forest = new List<Plant>(); // Main forest seats.
        readonly List<Plant> extras = new List<Plant>(); // Additional tree candidates.
        readonly List<Fall> falls = new List<Fall>(); // Large rooted block candidates.
        readonly List<Fall> fans = new List<Fall>(); // Gully rubble candidates.
        readonly List<Fall> mounds = new List<Fall>(); // Rounded weed mound candidates.
        readonly List<Tangle> tangles = new List<Tangle>(); // Attached weed candidates.

        string group = "Shore"; // Current rigid group.
        int triangles;          // Completed triangle count.
        bool local;             // House-local transform enabled.
        V origin;               // House pivot, world m.
        V ex, ey, ez;           // House-local unit basis.
        bool onPot;             // Charted flowerpot confinement enabled.
        V potOrigin;            // Current flowerpot centre, world m.
        float potRadius;        // Current charted radius, m.
        float potHeight;        // Current charted height, m.

        // e,n are chart coordinates, m.
        static V P(float e, float n) => SoundingWater.P(e, n);

        // p is a world point, m. Result is its sea-level projection.
        static V Flat(V p) => new V(p.X, 0, p.Z);

        // x is dimensionless. Result is a bounded fraction.
        static float Sat(float x) => Max(0, Min(1, x));

        // a,b have matching units. t is an interpolation fraction.
        static float L(float a, float b, float t) => a + (b - a) * t;

        // a,b,x have matching units. Result is a smooth interpolation fraction.
        static float S(float a, float b, float x)
        {
            float t = Sat((x - a) / (b - a)); // Interval fraction.
            return t * t * (3 - 2 * t);
        }

        // x is a phase, cycles.
        static float F(float x) => x - Floor(x);

        // angle is a clockwise bearing from north, radians.
        static V Rad(float angle) => X * Sin(angle) + Z * Cos(angle);

        // v is a direction. fallback is used for negligible magnitude.
        static V Unit(V v, V fallback)
        {
            float q = v.LengthSquared(); // Squared vector magnitude.
            return q > 1e-14f ? v / Sqrt(q) : fallback;
        }

        // a,b are integer sample coordinates.
        static float H(int a, int b)
        {
            unchecked
            {
                uint q = (uint)a * 0x9e3779b9u + (uint)b * 0x85ebca6bu +
                         0x27d4eb2du; // Deterministic seed bits.
                q ^= q >> 16;
                q *= 0x7feb352du;
                q ^= q >> 15;
                q *= 0x846ca68bu;
                q ^= q >> 16;
                return (q & 0xffffffu) / 16777216f;
            }
        }

        // a,b are integer sample coordinates. Result is a signed fraction.
        static float R(int a, int b) => 2 * H(a, b) - 1;

        // x,z are lattice coordinates. seed selects the continuous field.
        static float Noise(float x, float z, int seed)
        {
            int i = (int)Floor(x), j = (int)Floor(z); // Lower lattice indices.
            float u = F(x), v = F(z); // Interpolation fractions.
            u *= u * (3 - 2 * u);
            v *= v * (3 - 2 * v);
            int k = unchecked(seed + j * 7919); // First row seed.
            return L(L(R(i, k), R(i + 1, k), u),
                     L(R(i, k + 7919), R(i + 1, k + 7919), u), v);
        }

        // p is a world point, m. size is correlation distance, m.
        // seed selects an independent world-space field.
        static float Field(V p, float size, int seed) =>
            Noise((p.X + .317f * p.Z) / size,
                  (p.Z - .241f * p.X) / size, seed);

        // p is a world point, m. size is correlation distance, m.
        // seed selects a three-dimensional field.
        static float Volume(V p, float size, int seed)
        {
            float x = (p.X + .31f * p.Z) / size; // First lattice coordinate.
            float z = (p.Z - .23f * p.X) / size; // Second lattice coordinate.
            float y = p.Y / size; // Vertical lattice coordinate.
            int j = (int)Floor(y); // Lower vertical plane.
            float t = F(y); // Vertical interpolation fraction.
            return L(Noise(x, z, seed + j * 353),
                     Noise(x, z, seed + (j + 1) * 353), t * t * (3 - 2 * t));
        }

        // p is a local position, m.
        V World(V p) => origin + ex * p.X + ey * p.Y + ez * p.Z;

        // n is a local direction.
        V Rotate(V n) => ex * n.X + ey * n.Y + ez * n.Z;

        // o is the charted centre, m. p is a proposed point, m. r is radius, m.
        static V Confine(V o, V p, float r)
        {
            V d = Flat(p - o); // Horizontal displacement, m.
            float length = d.Length(); // Actual reach, m.
            if (length <= r) return p;
            return o + d * (r / length) + Y * p.Y;
        }

        // p is a flowerpot vertex, m.
        V PotPoint(V p)
        {
            p = Confine(potOrigin, p, potRadius - .006f);
            p.Y = Min(p.Y, potHeight);
            return p;
        }

        // s is a surface key. Result is physical tile width, m.
        static float Scale(string s)
        {
            switch (s)
            {
                case Rock: return 7.35f;
                case Sand: return 8.13f;
                case Scar: return 6.57f;
                case Wet: return 5.43f;
                case Mud: return 4.63f;
                case Salt: case Lime: return 3.71f;
                case Weed: return 3.26f;
                case Soil: return 3.82f;
                case Fir: return 2.27f;
                case Wood: return 1.72f;
                case Plank: return 3.12f;
                case Zinc: return 2.88f;
                case White: case Ochre: case Red: case Green: return 3.2f;
                case Rope: return .42f;
                case Rubber: return .87f;
                case Brick: return 1.2f;
                default: return 1.66f;
            }
        }

        // s is a material. p is a position, m. n is a projection normal.
        static UV Map(string s, V p, V n)
        {
            float k = Scale(s); // Tile width, m.
            float x = Abs(n.X), y = Abs(n.Y), z = Abs(n.Z); // Projection weights.
            bool top = y >= Max(x, z); // Horizontal projection flag.
            float u = top ? p.X : x > z ? p.Z : p.X; // First distance, m.
            float v = top ? p.Z : p.Y; // Second distance, m.
            bool stone = s == Rock || s == Sand || s == Scar || s == Wet ||
                         s == Mud || s == Salt || s == Lime || s == Weed || s == Soil;
            // Natural-surface projection flag.
            if (stone)
            {
                float a = .36f * Sin(.097f * p.X + .123f * p.Z + .21f * p.Y) +
                          .13f * Sin(.41f * p.X - .29f * p.Z); // Domain displacement, m.
                float b = .21f * Sin(.32f * u + .18f * v) +
                          .11f * Sin(.61f * v - .23f * u); // Secondary displacement, m.
                if (top) return new UV(u + .239f * v + a, v - .239f * u + b) / k;
                float dip = s == Rock || s == Sand || s == Scar ?
                            .087f * p.X - .061f * p.Z : 0; // Fine bedding offset, m.
                return new UV(u + a + .043f * v, v + b + dip) / k;
            }
            return new UV(u, v) / k;
        }

        // s is a material. a,b,c are world triangle corners, m.
        Piece Bucket(string s, V a, V b, V c)
        {
            V mid = (a + b + c) / 3; // Triangle centroid, m.
            var key = (group, s, (int)Floor(mid.X / Cell), (int)Floor(mid.Z / Cell));
            // Spatial material key.
            V lo = V.Min(a, V.Min(b, c)), hi = V.Max(a, V.Max(b, c)); // Bounds, m.
            Piece stream; // Destination stream.
            if (buckets.TryGetValue(key, out stream))
            {
                V low = V.Min(lo, stream.Low), high = V.Max(hi, stream.High);
                // Proposed merged bounds, m.
                if ((high - low).LengthSquared() <= 299.5f * 299.5f)
                {
                    stream.Low = low;
                    stream.High = high;
                    return stream;
                }
            }
            stream = new Piece { Surface = s, Group = group, Low = lo, High = hi };
            buckets[key] = stream;
            Pieces.Add(stream);
            return stream;
        }

        // stream is a mesh. p is a point, m. n,f are shading and face directions.
        // uv is a texture coordinate, repeats.
        static void Put(Piece stream, V p, V n, V f, UV uv)
        {
            V normal = Unit(n, f); // Shading unit normal.
            stream.Points.Add(p);
            stream.Normals.Add(V.Dot(normal, f) > .28f ? normal : f);
            stream.Uv.Add(uv);
        }

        // s is a surface. a,b,c are positions, m. f points to the open side.
        // ua,ub,uc are UV coordinates, repeats. na,nb,nc are shading directions.
        void T(string s, V a, V b, V c, V f, UV ua, UV ub, UV uc,
               V na = default, V nb = default, V nc = default)
        {
            if (onPot)
            {
                a = PotPoint(a); b = PotPoint(b); c = PotPoint(c);
            }
            V cross = V.Cross(b - a, c - a); // Oriented doubled area, square m.
            if (cross.LengthSquared() < 1e-12f) return;
            if (V.Dot(cross, f) < 0)
            {
                (b, c) = (c, b);
                (ub, uc) = (uc, ub);
                (nb, nc) = (nc, nb);
                cross = -cross;
            }
            V face = Unit(cross, Y); // Geometric unit normal.
            if (local)
            {
                a = World(a); b = World(b); c = World(c);
                na = Rotate(na); nb = Rotate(nb); nc = Rotate(nc);
                face = Rotate(face);
            }
            Piece stream = Bucket(s, a, b, c); // Destination mesh.
            Put(stream, a, na, face, ua);
            Put(stream, b, nb, face, ub);
            Put(stream, c, nc, face, uc);
            triangles++;
        }

        // s is a surface. a,b,c are corners, m. f is the visible direction.
        void Tri(string s, V a, V b, V c, V f)
        {
            V n = Unit(V.Cross(b - a, c - a), Y); // Projection normal.
            T(s, a, b, c, f, Map(s, a, n), Map(s, b, n), Map(s, c, n));
        }

        // s is a surface. a,b,c,d are perimeter points, m.
        // f is the open side, or zero to preserve the supplied winding.
        void Q(string s, V a, V b, V c, V d, V f)
        {
            V n = Unit(V.Cross(b - a, d - a), Y); // Common projection normal.
            UV u = Map(s, a, n), v = Map(s, b, n); // First edge, repeats.
            UV w = Map(s, c, n), z = Map(s, d, n); // Opposite edge, repeats.
            T(s, a, b, c, f, u, v, w);
            T(s, a, c, d, f, u, w, z);
        }

        // s is a surface. o is a centre, m. a,b are half-axes, m. f is the open side.
        void Panel(string s, V o, V a, V b, V f)
        {
            float k = Scale(s); // Repeat width, m.
            float u = F(o.X * .137f + o.Z * .087f); // U phase, repeats.
            float v = F(o.Y * .191f + o.X * .043f); // V phase, repeats.
            float w = 2 * a.Length() / k, h = 2 * b.Length() / k; // Spans, repeats.
            V p = o - a - b, q = o + a - b; // First edge, m.
            V r = o + a + b, t = o - a + b; // Opposite edge, m.
            T(s, p, q, r, f, new UV(u, v), new UV(u + w, v), new UV(u + w, v + h));
            T(s, p, r, t, f, new UV(u, v), new UV(u + w, v + h), new UV(u, v + h));
        }

        // s is a surface. o is the centre, m. a,b,c are solid half-axes, m.
        void Solid(string s, V o, V a, V b, V c)
        {
            Panel(s, o + a, c, b, a); Panel(s, o - a, c, b, -a);
            Panel(s, o + b, a, c, b); Panel(s, o - b, a, c, -b);
            Panel(s, o + c, a, b, c); Panel(s, o - c, a, b, -c);
        }

        // s is a surface. p is a centre, m. w,h,d are full dimensions, m.
        void Box(string s, V p, float w, float h, float d) =>
            Solid(s, p, X * (w * .5f), Y * (h * .5f), Z * (d * .5f));

        // s is a surface. a,b are beam ends, m. w,d are section dimensions, m.
        void Beam(string s, V a, V b, float w, float d)
        {
            V t = Unit(b - a, Y); // Longitudinal unit axis.
            V u = Unit(V.Cross(t, Abs(t.Y) > .94f ? Z : Y), X); // First section axis.
            V v = V.Cross(t, u); // Other section axis.
            Solid(s, (a + b) * .5f, u * (w * .5f), (b - a) * .5f, v * (d * .5f));
        }

        // s is a surface. a,b are rod ends, m. r,t are end radii, m.
        // n is the side count. caps selects closed ends.
        void Rod(string s, V a, V b, float r, float t, int n, bool caps = true)
        {
            V axis = Unit(b - a, Y); // Rod unit axis.
            V u = Unit(V.Cross(axis, Abs(axis.Y) > .93f ? Z : Y), X); // Section axis.
            V v = V.Cross(axis, u); // Second section axis.
            float k = Scale(s); // Tile width, m.
            float h = V.Distance(a, b); // Rod length, m.
            float w = PI * (r + t) / k; // Mean circumference, repeats.
            float slope = (r - t) / Max(.001f, h); // Radius gradient, m/m.
            for (int i = 0; i < n; i++) // i is a section interval.
            {
                float g = Tau * i / n, j = Tau * ((i + 1) % n) / n; // Angles, radians.
                V l = u * Cos(g) + v * Sin(g), m = u * Cos(j) + v * Sin(j);
                // Adjacent radial units.
                V p = a + l * r, q = a + m * r; // Lower edge, m.
                V x = b + m * t, y = b + l * t; // Upper edge, m.
                V nl = l + axis * slope, nr = m + axis * slope; // Smooth normals.
                float left = w * i / n, right = w * (i + 1) / n; // U bounds, repeats.
                T(s, p, q, x, l + m, new UV(left, 0), new UV(right, 0),
                  new UV(right, h / k), nl, nr, nr);
                T(s, p, x, y, l + m, new UV(left, 0), new UV(right, h / k),
                  new UV(left, h / k), nl, nr, nl);
                if (caps)
                {
                    Tri(s, a, q, p, -axis);
                    Tri(s, b, y, x, axis);
                }
            }
        }

        // s is a surface. p is a base, m. r,t are radii, m.
        // h is height, m. n is the side count.
        void Drum(string s, V p, float r, float t, float h, int n) =>
            Rod(s, p, p + Y * h, r, t, n);

        // s is a surface. p is a centre, m. a,b are plane unit axes.
        // r,t are ring and section radii, m. n,m are segment counts.
        void Ring(string s, V p, V a, V b, float r, float t, int n, int m)
        {
            V axis = Unit(V.Cross(a, b), Y); // Ring unit axis.
            for (int i = 0; i < n; i++) // i is a ring interval.
            {
                float x = Tau * i / n, y = Tau * ((i + 1) % n) / n; // Bearings, radians.
                V u = a * Cos(x) + b * Sin(x), v = a * Cos(y) + b * Sin(y);
                // Adjacent radial units.
                for (int j = 0; j < m; j++) // j is a section interval.
                {
                    float g = Tau * j / m, h = Tau * ((j + 1) % m) / m;
                    // Section angles, radians.
                    V l = u * Cos(g) + axis * Sin(g), e = v * Cos(g) + axis * Sin(g);
                    V f = v * Cos(h) + axis * Sin(h), d = u * Cos(h) + axis * Sin(h);
                    // Four section normals.
                    Q(s, p + u * r + l * t, p + v * r + e * t,
                      p + v * r + f * t, p + u * r + d * t, l + e + f + d);
                }
            }
        }

        // a,b are edge points, m. y is the desired intersection height, m.
        static V AtHeight(V a, V b, float y)
        {
            if (a.Y == y) return a;
            if (b.Y == y) return b;
            if (a.Y > b.Y) (a, b) = (b, a);
            V p = V.Lerp(a, b, (y - a.Y) / (b.Y - a.Y)); // Intersection, m.
            p.Y = y;
            return p;
        }

        struct Sample
        {
            internal V P;             // World position, m.
            internal V N;             // Proposed shared shading direction.
            internal float MudEdge;   // Signed mud extent, m.
            internal float WeedEdge;  // Signed vegetation extent, m.
            internal float ShellEdge; // Signed shell extent, m.
        }

        // p is a surface point, m. ledge is support for vegetation, fraction.
        // normal is the proposed smooth shading direction.
        static Sample TideSample(V p, float ledge, V normal = default)
        {
            float coarse = Field(p, 6.2f, 41); // Patch-scale vegetation field.
            float fine = Volume(p, 1.79f, 42); // Ragged edge field.
            float strand = Noise((p.X + .63f * p.Z) / 1.19f,
                                 (p.Y + .31f * p.Z) / 4.3f, 43);
            // Long hanging weed field.
            float weed = L(3.03f, 6.04f, ledge) + .79f * coarse +
                         .61f * fine + .39f * strand; // Weed boundary, m.
            float salt = 9.97f + .92f * Volume(p, 3.79f, 45) +
                         .81f * Volume(p, 1.23f, 46); // Shell boundary, m.
            float mud = .53f + .34f * Field(p, 3.8f, 47) + .23f * fine;
            // Wet black substrate boundary, m.
            return new Sample
            {
                P = p, N = normal,
                MudEdge = mud - p.Y,
                WeedEdge = Max(1.91f, Min(7.13f, weed)) - p.Y,
                ShellEdge = p.Y - Max(8.51f, Min(11.28f, salt))
            };
        }

        // a,b are tidal samples. t is the edge interpolation fraction.
        static Sample Between(Sample a, Sample b, float t)
        {
            return new Sample
            {
                P = V.Lerp(a.P, b.P, t), N = V.Lerp(a.N, b.N, t),
                MudEdge = L(a.MudEdge, b.MudEdge, t),
                WeedEdge = L(a.WeedEdge, b.WeedEdge, t),
                ShellEdge = L(a.ShellEdge, b.ShellEdge, t)
            };
        }

        // a is a surface sample. mode selects a signed coverage field.
        static float Value(Sample a, int mode)
        {
            switch (mode)
            {
                case 0: return a.MudEdge;
                case 1: return a.WeedEdge;
                case 2: return a.ShellEdge;
                case 3: return a.P.Y - High;
                default: return a.P.Y - Rim;
            }
        }

        // a,b are edge samples. mode selects the contour.
        static Sample Crossing(Sample a, Sample b, int mode)
        {
            float x = Value(a, mode), y = Value(b, mode); // Signed edge values, m.
            if (x == 0) return a;
            if (y == 0) return b;
            if (x < 0)
            {
                (a, b) = (b, a);
                (x, y) = (y, x);
            }
            Sample p = Between(a, b, Sat(x / (x - y))); // Canonical edge intersection.
            if (mode == 4) p.P.Y = Rim;
            if (mode == 3) p.P.Y = High;
            if (mode == 2) p.ShellEdge = 0;
            if (mode == 1) p.WeedEdge = 0;
            if (mode == 0) p.MudEdge = 0;
            return p;
        }

        // mat is the finish. a,b,c are tidal samples. f is the visible side.
        void Skin(string mat, Sample a, Sample b, Sample c, V f)
        {
            V face = Unit(V.Cross(b.P - a.P, c.P - a.P), Y); // Geometric normal.
            if (V.Dot(face, f) < 0) face = -face;
            float blend = mat == Weed || mat == Mud ? .59f : .07f;
            // Shared-normal contribution.
            V na = V.Lerp(face, Unit(a.N, face), blend); // First shading normal.
            V nb = V.Lerp(face, Unit(b.N, face), blend); // Second shading normal.
            V nc = V.Lerp(face, Unit(c.N, face), blend); // Third shading normal.
            T(mat, a.P, b.P, c.P, f, Map(mat, a.P, face),
              Map(mat, b.P, face), Map(mat, c.P, face), na, nb, nc);
        }

        // dry is the upper finish. a,b,c are surface samples. f is the visible side.
        // mode selects the next descending coverage boundary.
        void TideTriangle(string dry, Sample a, Sample b, Sample c, V f, int mode = 4)
        {
            if (mode < 0)
            {
                Skin(Wet, a, b, c, f);
                return;
            }
            float x = Value(a, mode), y = Value(b, mode), z = Value(c, mode);
            // Signed coverage values, m.
            bool l = x >= 0, m = y >= 0, r = z >= 0; // Coverage flags.
            string cover = mode == 4 ? dry : mode == 3 ? Lime :
                           mode == 2 ? Salt : mode == 1 ? Weed : Mud;
            // Finish on the positive side.
            if (l == m && m == r)
            {
                if (l)
                {
                    if (mode == 1) MudClip(a, b, c, f);
                    else Skin(cover, a, b, c, f);
                }
                else TideTriangle(dry, a, b, c, f, mode - 1);
                return;
            }
            if (l == m)
            {
                (a, b, c) = (c, a, b);
                (x, y, z) = (z, x, y);
            }
            else if (l == r)
            {
                (a, b, c) = (b, c, a);
                (x, y, z) = (y, z, x);
            }
            Sample ab = Crossing(a, b, mode), ac = Crossing(a, c, mode);
            // Shared contour intersections.

            // p,q,t are clipped samples. positive selects the covered side.
            void Emit(Sample p, Sample q, Sample t, bool positive)
            {
                if (!positive) TideTriangle(dry, p, q, t, f, mode - 1);
                else if (mode == 1) MudClip(p, q, t, f);
                else Skin(cover, p, q, t, f);
            }

            Emit(a, ab, ac, x >= 0);
            Emit(ab, b, c, x < 0);
            Emit(ab, c, ac, x < 0);
        }

        // a,b,c are weed-bearing samples. f is the visible direction.
        void MudClip(Sample a, Sample b, Sample c, V f)
        {
            bool l = a.MudEdge >= 0, m = b.MudEdge >= 0, r = c.MudEdge >= 0;
            // Substrate membership.
            if (l == m && m == r)
            {
                Skin(l ? Mud : Weed, a, b, c, f);
                return;
            }
            if (l == m) (a, b, c) = (c, a, b);
            else if (l == r) (a, b, c) = (b, c, a);
            Sample p = Crossing(a, b, 0), q = Crossing(a, c, 0);
            // Shared mud contour intersections.
            string one = a.MudEdge >= 0 ? Mud : Weed;
            string two = a.MudEdge >= 0 ? Weed : Mud;
            // Opposing substrate finishes.
            Skin(one, a, p, q, f);
            Skin(two, p, b, c, f);
            Skin(two, p, c, q, f);
        }

        // dry is the upper material. a,b,c,d are surface samples. f is the visible side.
        void TideQuad(string dry, Sample a, Sample b, Sample c, Sample d, V f)
        {
            TideTriangle(dry, a, b, c, f);
            TideTriangle(dry, a, c, d, f);
        }

        // y is elevation, m. dry is the above-tide finish.
        static string Band(float y, string dry)
        {
            if (y < .64f) return Mud;
            if (y < 5.31f) return Weed;
            if (y < 10.34f) return Wet;
            if (y < High) return Salt;
            if (y < Rim) return Lime;
            return dry;
        }

        // a,b are brace ends, m. size is section width, m.
        void TidalBrace(V a, V b, float size)
        {
            if (a.Y > b.Y) (a, b) = (b, a);
            V axis = Unit(b - a, Y); // Brace axis.
            V u = Unit(V.Cross(axis, Y), X) * (.5f * size); // First half-section, m.
            V v = Unit(V.Cross(axis, u), Z) * (.5f * size); // Second half-section, m.
            V[] offset = { -u - v, u - v, u + v, -u + v }; // Section offsets, m.
            float[] planes = { .64f, 5.31f, 10.34f, High, Rim }; // Stain heights, m.
            for (int i = 0; i < 4; i++) // i is a brace face.
            {
                V l = offset[i], r = offset[(i + 1) % 4]; // Face offsets, m.
                V p = a + l, q = a + r; // Initial face edge, m.
                V x = b + l, y = b + r; // Terminal face edge, m.
                V f = l + r; // Exterior direction.
                for (int j = 0; j < planes.Length; j++) // j is a stain transition.
                {
                    float h = planes[j]; // Transition elevation, m.
                    if (h <= Max(p.Y, q.Y) || h >= Min(x.Y, y.Y)) continue;
                    V e = AtHeight(p, x, h), g = AtHeight(q, y, h); // New edge, m.
                    Q(Band((p.Y + h) * .5f, Wood), p, q, g, e, f);
                    p = e; q = g;
                }
                Q(Band((p.Y + x.Y) * .5f, Wood), p, q, y, x, f);
            }
            Q(Band(a.Y, Wood), a - u - v, a + u - v, a + u + v, a - u + v, -axis);
            Q(Band(b.Y, Wood), b - u - v, b + u - v, b + u + v, b - u + v, axis);
        }

        // p is a pile axis, m. top is elevation, m. r is radius, m.
        // lean is head displacement, m. dry is the upper finish.
        // n is the side count. guide selects steel without the shell band.
        void Pile(V p, float top, float r, V lean, string dry, int n, bool guide = false)
        {
            float weed = 4.83f + .91f * Field(p, 4.7f, 51); // Vegetation limit, m.
            float shell = 9.97f + .74f * Field(p, 3.4f, 52); // Shell limit, m.
            float[] levels = { Bottom, .67f, weed, shell, High, Rim, top };
            // Candidate ring elevations, m.
            float previous = Bottom; // Previous elevation, m.
            for (int j = 1; j < levels.Length; j++) // j is a vertical interval.
            {
                float h = Min(top, levels[j]); // Interval top, m.
                if (h <= previous) continue;
                float a = (previous - Bottom) / (top - Bottom); // Lower lean fraction.
                float b = (h - Bottom) / (top - Bottom); // Upper lean fraction.
                V l = p + lean * a + Y * previous, u = p + lean * b + Y * h;
                // Section centres, m.
                float ra = r * (1.04f - .09f * a), rb = r * (1.04f - .09f * b);
                // Section radii, m.
                string mat = j == 1 ? Mud : j == 2 ? Weed : guide ? Iron :
                             j == 3 ? Wet : j == 4 ? Salt : j == 5 ? Lime : dry;
                // Exposed pile surface.
                for (int i = 0; i < n; i++) // i is a section edge.
                {
                    V f = Rad(Tau * i / n), g = Rad(Tau * ((i + 1) % n) / n);
                    // Adjacent radial unit directions.
                    V x = l + f * ra, y = l + g * ra; // Lower corners, m.
                    V z = u + g * rb, w = u + f * rb; // Upper corners, m.
                    Q(mat, x, y, z, w, f + g);
                    if (previous == Bottom) Tri(Mud, l, y, x, -Y);
                    if (h == top) Tri(mat, u, w, z, Y);
                }
                previous = h;
                if (h == top) break;
            }
        }

        // Every coast station owns exactly Rows vertices.
        // Both neighbouring intervals use this same station object.
        sealed class Reach
        {
            internal V A, B;       // Chart edge endpoints, m.
            internal V GA, GB;     // Interior boundary endpoints, m.
            internal float DA, DB; // Interior guide distances, m.
            internal float Length; // Chart edge length, m.
            internal int Id;       // Original polygon edge number.
            internal bool Island;  // Island formation flag.
            internal bool Border;  // Artificial chart closure flag.
            internal bool Old;     // Old Harbor terrace flag.
            internal bool Far;     // Distant-coast sampling flag.
            internal bool Gully;   // Major drainage site flag.
            internal bool Cave;    // Sea-cave site flag.

            // x is chart-edge distance, m.
            internal V Edge(float x) => V.Lerp(A, B, Sat(x / Length));

            // x is chart-edge distance, m.
            internal float Depth(float x) => L(DA, DB, Sat(x / Length));

            // x is chart-edge distance, m.
            internal V Guide(float x) => V.Lerp(GA, GB, Sat(x / Length));

            // x,d,y are alongshore, inland and vertical coordinates, m.
            internal V At(float x, float d, float y)
            {
                V edge = Edge(x); // Exact chart anchor, m.
                V back = Flat(Guide(x)); // Interior guide, m.
                return V.Lerp(edge, back, Sat(d / Depth(x))) + Y * y;
            }
        }

        sealed class Fault
        {
            internal Reach Coast;     // Supporting chart edge.
            internal float A, B;      // Formation limits along the edge, m.
            internal float Height;    // Nominal block crest elevation, m.
            internal V Datum;         // Bedding origin, world m.
            internal V Gradient;      // Common bed-plane gradient, m/m.
            internal float Throw;     // Fault displacement, m.
            internal int Seed;        // Formation variation identifier.
            internal int StrongA;     // First resistant lower contact index.
            internal int StrongB;     // Second resistant lower contact index.
            internal int StrongC;     // Optional third contact index.
            internal int SandRow;     // Occasional sandstone row, or -1.
            internal bool Valley;     // Eroded gully flag.
            internal bool Cavern;     // Cave-mouth flag.
        }

        sealed class Toe
        {
            internal Fault Block;     // Parent geological formation.
            internal float A, B;      // Buttress limits, m.
            internal float Front;     // Nominal nose setback, m.
            internal float Depth;     // Nose-to-cleft relief, m.
            internal float Power;     // Flank curvature exponent.
            internal float Shift;     // Relative nose displacement.
            internal float Waist;     // Deepest undercut elevation, m.
            internal float Belly;     // Overhang reach, m.
            internal float Lean;      // Upper retreat gradient, m/m.
            internal float Round;     // Rounded crest thickness, m.
            internal float Rise;      // Weed hump height, m.
            internal float Spread;    // Weed hump depth, m.
            internal float Crest;     // Local crest offset, m.
            internal float Gap;       // Gap half-width, m.
            internal int Seed;        // Buttress variation identifier.
        }

        sealed class Section
        {
            internal Reach Coast;      // Chart edge supporting this profile.
            internal Toe Toe;          // Controlling buttress.
            internal float X;          // Position on chart edge, m.
            internal float Gap;        // Cleft strength, fraction.
            internal float Valley;     // Drainage depth, fraction.
            internal float Elevation;  // Final crest elevation, m.
            internal float TopDepth;   // Soil-edge inland coordinate, m.
            internal float CaveU;      // Signed cave-mouth coordinate.
            internal bool Mouth;       // Cave-mouth membership.
            internal int CaveId;       // Cave identity, zero outside openings.
            internal int Seed;         // Stable section identifier.
            internal V[] Point = new V[Rows]; // Shared rock profile, m.
            internal Sample[] Tide = new Sample[WetRows]; // Shared tidal samples.
            internal V Rear;           // Interior terrain contact, m.
            internal V Seat;           // Foreground forest seat, m.
            internal V Back;           // Rear forest seat, m.

            // d,y are inward coordinate and elevation, m.
            internal V At(float d, float y) => Coast.At(X, d, y);
        }

        struct Plant
        {
            internal V Root;       // Actual terrain contact, m.
            internal float Size;   // Tree height, m.
            internal float Radius; // Crown radius, m.
            internal int Seed;     // Variation identity.
            internal bool Dead;    // Exposed snag flag.
        }

        struct Fall
        {
            internal V Root;       // Supporting terrain contact, m.
            internal V Tangent;    // Long horizontal unit direction.
            internal float Size;   // Plan radius, m.
            internal float Rise;   // Full height, m.
            internal int Seed;     // Variation identity.
            internal bool Fresh;   // Freshly broken mineral flag.
            internal bool Cluster; // Gap-group membership.
        }

        struct Tangle
        {
            internal V Root;       // Surface attachment, m.
            internal V Tangent;    // Horizontal ledge tangent.
            internal V Out;        // Exposed unit direction.
            internal float Length; // Hanging length, m.
            internal int Seed;     // Variation identifier.
        }

        // p is a world point, m. Result is the Split influence.
        static float Split(V p)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            float x = (q.X - 846) / 162, z = (q.Z - 834) / 222;
            // Normalized offset from the cape spine.
            return 1 - S(.19f, 1, Sqrt(x * x + z * z));
        }

        // p is a world position, m. island selects Weir Island.
        static float LandHeight(V p, bool island)
        {
            float h = (island ? 41 : 44) + 12 * Field(p, 112, 100) +
                      6 * Field(p, 55, 101); // Regional elevation, m.
            h = Max(29, Min(56, h));
            return island ? h : L(h, 85 + 3 * Field(p, 47, 102), Split(p));
        }

        // polygon is the clockwise chart outline, m. i is a corner number.
        static V Miter(V[] polygon, int i)
        {
            int n = polygon.Length; // Polygon corner count.
            V a = Unit(polygon[i] - polygon[(i + n - 1) % n], X);
            // Incoming unit tangent.
            V b = Unit(polygon[(i + 1) % n] - polygon[i], Z);
            // Outgoing unit tangent.
            return (V.Cross(Y, a) + V.Cross(Y, b)) / Max(.32f, 1 + V.Dot(a, b));
        }

        // p is a chart corner, m. island selects the island polygon.
        static float GuideDepth(V p, bool island)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            if (island) return 25.2f;
            if (q.X < .1f) return 7.2f;
            if (q.X >= 419 && q.X <= 641 && q.Z >= 1059) return 40.5f;
            if (q.X >= 829 && q.X <= 871 && q.Z <= 771) return 17.7f;
            if (q.X < 90) return 23.5f;
            if ((Abs(q.X - 180) < .1f && Abs(q.Z - 830) < .1f) ||
                (Abs(q.X - 250) < .1f && Abs(q.Z - 930) < .1f) ||
                (Abs(q.X - 960) < .1f && Abs(q.Z - 1210) < .1f) ||
                (Abs(q.X - 1120) < .1f && Abs(q.Z - 1260) < .1f))
                return 54;
            return 26.8f;
        }

        // outline is the original chart polygon, m. island selects the formation.
        // guides receives the clockwise interior boundary, m.
        static List<Reach> Reaches(V[] outline, bool island, V[] guides)
        {
            int n = outline.Length; // Chart corner count.
            V[] p = new V[n]; // Clockwise work polygon, m.
            float[] depth = new float[n]; // Interior guide coordinates, m.
            for (int i = 0; i < n; i++) // i is an outline vertex.
                p[i] = island ? outline[i] : outline[n - 1 - i];

            for (int i = 0; i < n; i++) // i is an inset vertex.
            {
                depth[i] = GuideDepth(p[i], island);
                V q = p[i] + Miter(p, i) * depth[i]; // Upland plan point, m.
                float h = LandHeight(q, island) + 1.8f; // Interior elevation, m.
                V en = SoundingWater.EN(p[i]); // Chart vertex, m.
                if (!island && en.X >= 419 && en.X <= 641 && en.Z >= 1059) h = 26.4f;
                if (depth[i] > 50) h = 34.8f;
                guides[i] = q + Y * h;
            }

            var result = new List<Reach>(); // Ordered chart reaches.
            for (int i = 0; i < n; i++) // i is a clockwise edge.
            {
                int j = (i + 1) % n; // Next corner.
                int id = island ? i : (n - 2 - i + n) % n; // Original edge number.
                V q = SoundingWater.EN((p[i] + p[j]) * .5f); // Chart midpoint, m.
                bool border = !island && (q.X < .1f || q.Z < .1f ||
                              q.Z > SoundingWater.Height - .1f); // Artificial boundary.
                bool far = island ? id >= 4 : q.X > 1000 || q.Z < 130;
                // Distant resolution flag.
                result.Add(new Reach
                {
                    A = p[i], B = p[j], GA = guides[i], GB = guides[j],
                    DA = depth[i], DB = depth[j], Length = V.Distance(p[i], p[j]),
                    Id = id, Island = island, Border = border, Far = far,
                    Old = !island && (id == 14 || id == 15),
                    Gully = !island && (id == 11 || id == 24),
                    Cave = island ? id == 2 : id == 6 || id == 12 || id == 20
                });
            }
            return result;
        }

        // coast is the chart reach. Result is the independent buttress sequence.
        static List<Toe> Buttresses(Reach coast)
        {
            var result = new List<Toe>(); // Ordered buttress controls.
            int seed = (coast.Island ? 9000 : 1000) + coast.Id * 103;
            // Stable formation seed.
            int count = Math.Max(1, (int)Round(coast.Length / 36.5f));
            // Fault-block count.
            if (coast.Gully || coast.Cave) count = Math.Max(2, count);
            float[] weights = new float[count]; // Relative fault widths.
            float sum = 0; // Width weight sum.
            for (int i = 0; i < count; i++) // i is a fault-block index.
            {
                weights[i] = .78f + .44f * H(seed, i + 110);
                sum += weights[i];
            }
            float previous = 0, start = 0; // Previous crest and block start, m.
            for (int i = 0; i < count; i++) // i is a geological block.
            {
                int key = seed + 13 * i; // Block identity.
                float end = i == count - 1 ? coast.Length :
                            start + coast.Length * weights[i] / sum; // Block end, m.
                float length = end - start; // Block width, m.
                V datum = coast.Edge((start + end) * .5f); // Geological reference, m.
                float regional = LandHeight(datum, coast.Island); // Regional crest, m.
                float step = 2.11f + 5.67f * H(key, 121); // Fault crest step, m.
                float direction = previous > regional + 3 ? -1 :
                                  previous < regional - 3 ? 1 :
                                  R(key, 122) > 0 ? 1 : -1; // Step direction.
                float crest = previous == 0 ? regional + 2.73f * R(key, 123) :
                              previous + direction * step; // Proposed crest, m.
                float ceiling = coast.Island ? 59 : 59 + 30 * Split(datum);
                // Regional height ceiling, m.
                crest = Max(26, Min(ceiling, crest));
                if (coast.Old) crest = 24.3f + 3.34f * H(key, 124);
                float tilt = (4.21f + 7.63f * H(key, 125)) * PI / 180;
                // Bed-plane inclination, radians.
                var block = new Fault
                {
                    Coast = coast, A = start, B = end, Height = crest,
                    Datum = datum, Gradient = Rad(Tau * H(key, 126)) * Tan(tilt),
                    Throw = (1.12f + 3.71f * H(key, 127)) *
                            (H(key, 128) > .5f ? 1 : -1),
                    Seed = key, StrongA = 2, StrongB = 7,
                    StrongC = H(key, 129) < .43f ? 10 : -1,
                    SandRow = H(key, 130) < .31f ? 3 + (int)(6 * H(key, 131)) : -1,
                    Valley = coast.Gully && i == count / 2,
                    Cavern = coast.Cave && i == count / 2
                }; // Shared fault-block description.

                int n = Math.Max(2, Math.Min(4, (int)Round(length /
                        (11.6f + 3.33f * H(key, 132))))); // Buttress count.
                if (length < 17) n = 1;
                float[] widths = new float[n]; // Relative buttress widths.
                float total = 0; // Running weight sum.
                for (int j = 0; j < n; j++) // j is a rounded buttress.
                {
                    widths[j] = .76f + .48f * H(key, j + 140);
                    total += widths[j];
                }
                float x = start; // Current front limit, m.
                for (int j = 0; j < n; j++) // j is a plan lobe.
                {
                    int id = key * 11 + j; // Buttress identity.
                    float right = j == n - 1 ? end : x + length * widths[j] / total;
                    // Right cleft coordinate, m.
                    V p = coast.Edge((x + right) * .5f); // World plan sample, m.
                    float baseSet = 6.09f + 4.48f * H(id, 151) +
                                    .67f * Field(p, 48, 152); // Nose setback, m.
                    if (coast.Old) baseSet = 22.7f + 3.41f * H(id, 153);
                    result.Add(new Toe
                    {
                        Block = block, A = x, B = right, Seed = id,
                        Front = baseSet, Depth = 3.61f + 4.26f * H(id, 154),
                        Power = 2.23f + 1.71f * H(id, 155),
                        Shift = .34f * R(id, 156),
                        Waist = 4.18f + 2.51f * H(id, 157),
                        Belly = 1.58f + 2.37f * H(id, 158),
                        Lean = Tan((5.08f + 9.71f * H(id, 159)) * PI / 180),
                        Round = 3.13f + 2.73f * H(id, 160),
                        Rise = 2.09f + 1.37f * H(id, 161),
                        Spread = 4.09f + 2.73f * H(id, 162),
                        Crest = 1.32f * R(id, 163),
                        Gap = H(id, 164) < .13f ? 2.39f : .57f + .84f * H(id, 165)
                    });
                    x = right;
                }
                previous = crest;
                start = end;
            }
            return result;
        }

        // toe is a rounded rock front. x is chart edge distance, m.
        // Result is the signed normalized coordinate around the shifted nose.
        static float Nose(Toe toe, float x)
        {
            float u = 2 * Sat((x - toe.A) / (toe.B - toe.A)) - 1;
            // Unshifted normalized coordinate.
            return u < toe.Shift ? (u - toe.Shift) / (1 + toe.Shift) :
                                   (u - toe.Shift) / (1 - toe.Shift);
        }

        // toe is a rounded rock front. x is chart edge distance, m.
        static float Cleft(Toe toe, float x)
        {
            float d = Min(x - toe.A, toe.B - x); // Distance to the nearer cleft, m.
            return 1 - S(.025f, toe.Gap + 1.14f, d);
        }

        // b is a geological block. x is chart edge distance, m.
        static float Valley(Fault b, float x)
        {
            if (!b.Valley) return 0;
            float centre = (b.A + b.B) * .5f; // Valley axis, m.
            float half = Min(15.4f, (b.B - b.A) * .47f); // Valley half-width, m.
            return 1 - S(.34f, 1, Abs(x - centre) / half);
        }

        // s is a coast station. The fan continues from sea to its own crest.
        static void FanProfile(Section s)
        {
            Reach coast = s.Coast; // Supporting chart reach.
            Fault block = s.Toe.Block; // Drainage formation.
            float x = s.X; // Chart edge distance, m.
            float valley = s.Valley; // Valley interpolation weight.
            float centre = (block.A + block.B) * .5f; // Drainage axis, m.
            float u = (x - centre) / Max(1, (block.B - block.A) * .5f);
            // Normalized transverse coordinate.
            float slope = Tan((34.3f + 2.31f * H(block.Seed, 170)) * PI / 180);
            // Talus gradient, m/m.
            float toe = .29f + .17f * Field(coast.Edge(x), 4.5f, 171);
            // Waterline setback, m.
            float reach = Min(coast.Depth(x) - 4.7f, 46.3f + 1.8f * Field(coast.Edge(x), 12, 172));
            // Full fan run, m.
            float runnel = 0; // Shallow drainage channel incision, m.
            for (int j = 0; j < 4; j++) // j is a runnel.
            {
                float axis = -.63f + j * .41f + .069f * R(block.Seed, j + 173);
                // Local channel coordinate.
                runnel += .61f * (1 - S(.021f, .109f, Abs(u - axis)));
            }
            float endHeight = (reach - toe) * slope; // Natural fan crest, m.
            for (int j = 1; j < Rows; j++) // j is a continuous fan sample.
            {
                float y; // Fan elevation, m.
                if (j < WetRows)
                {
                    float[] lower = { 0, 0, 1.21f, 2.78f, 4.12f,
                                      6.13f, 8.55f, 10.73f, High, Rim };
                    // Tidal sampling elevations, m.
                    y = lower[j];
                }
                else
                {
                    float t = (j - WetRows + 1f) / DryRows; // Upper talus fraction.
                    y = L(Rim, endHeight, t);
                }
                float t0 = Sat(y / Max(.1f, endHeight)); // Overall slope fraction.
                float d = toe + y / slope + runnel * 1.22f * Sin(PI * t0);
                // Channel-adjusted inland distance, m.
                V valleyPoint = s.At(d, y); // Physical fan point, m.
                s.Point[j] = V.Lerp(s.Point[j], valleyPoint, valley);
            }
            s.Elevation = s.Point[Rows - 1].Y;
            s.TopDepth = L(s.TopDepth, reach, valley);
        }

        // s is a shared station. The village bank and terrace occupy the same grid.
        static void VillageProfile(Section s)
        {
            float x = s.X; // Chart edge distance, m.
            Reach coast = s.Coast; // Village edge.
            V p = coast.Edge(x); // Chart plan sample, m.
            float bank = 10.11f + .33f * Field(p, 13, 182); // Terrace lip coordinate, m.
            float toe = .36f + .13f * Field(p, 4.1f, 183); // Waterline setback, m.
            float[] levels = { 0, 0, .76f, 2.37f, 4.26f,
                               6.18f, 8.86f, 10.72f, High, Rim };
            // Village bank sampling levels, m.
            for (int j = 1; j < WetRows; j++) // j is an intertidal terrace row.
            {
                float y = levels[j]; // Bank elevation, m.
                float d = L(toe, bank, y / 12.7f); // Bank setback, m.
                s.Point[j] = s.At(d, y);
            }
            s.Point[10] = s.At(bank, 12.7f);
            s.Point[11] = s.At(15.2f, 13.57f);
            s.Point[12] = s.At(20.7f, 14.53f);
            s.Point[13] = s.At(22.9f, 15);
            float flank = Pow(Abs(Nose(s.Toe, x)), s.Toe.Power); // Buttress flank weight.
            float front = Max(23.7f, s.Toe.Front + 3.13f * flank);
            // Village cliff setback, m.
            float h = Max(23.4f, Min(28, s.Toe.Block.Height + s.Toe.Crest -
                          1.76f * s.Gap)); // Local village crest, m.
            for (int j = 14; j < Rows; j++) // j is a low-cliff row.
            {
                float t = (j - 13f) / (Rows - 14 + 1); // Upper cliff fraction.
                float y = L(15, h, t); // Surface elevation, m.
                V q = s.At(front, y); // World geology sample, m.
                float d = front + 2.43f * t + 2.39f * S(.73f, 1, t) +
                          .43f * Volume(q, 3.2f, 184); // Weathered setback, m.
                s.Point[j] = s.At(d, y);
                if (j == Rows - 1) s.TopDepth = d;
            }
            s.Elevation = h;
        }

        // toe is the buttress. x is chart-edge distance, m.
        // seed is a stable column identity. cave identifies its optional mouth.
        // opening is the signed cave coordinate.
        static Section Profile(Toe toe, float x, int seed, int cave, float opening)
        {
            Fault b = toe.Block; // Parent fault block.
            Reach coast = b.Coast; // Chart reach.
            V edge = coast.Edge(x); // Waterline anchor, m.
            float limit = coast.Depth(x); // Available inland distance, m.
            float u = Nose(toe, x); // Signed nose coordinate.
            float flank = Pow(Abs(u), toe.Power); // Rounded buttress flank.
            float gap = Cleft(toe, x); // Narrow cleft strength.
            float valley = Valley(b, x); // Eroded fan fraction.
            float fine = Field(edge, 3.37f, 190); // Close rock displacement.
            float broad = Field(edge, 15.3f, 191); // Local buttress displacement.
            float face = toe.Front + toe.Depth * flank + .29f * fine;
            // Rounded nose-to-cleft plan setback, m.
            face = Max(5.06f, Min(limit - 4.47f, face));
            float hollow = toe.Belly * (1 - .63f * gap); // Waist erosion, m.
            float foot = .21f + .36f * (1 + fine); // Waterline depth, m.
            float spread = Min(face - .31f, toe.Spread * (1 - .41f * gap));
            // Rounded apron depth, m.
            float hump = L(toe.Rise, .38f + .17f * broad, gap) +
                         .18f * fine * (1 - gap); // Apron crest height, m.
            float waist = Max(hump + 1.09f, toe.Waist + .28f * fine);
            // Waist elevation, m.
            float h = b.Height + toe.Crest + .61f * Field(edge, 9.1f, 192) -
                      gap * (3.11f + 4.23f * H(toe.Seed, 193));
            // Cleft-cut soil elevation, m.
            h = Max(20.3f, Min(coast.Island ? 60 : 60 + 30 * Split(edge), h));
            float support = 1 - .76f * gap; // Surviving ledge fraction.
            var s = new Section
            {
                Coast = coast, Toe = toe, X = x, Seed = seed,
                Gap = gap, Valley = valley, Elevation = h,
                Rear = coast.Guide(x), Mouth = cave != 0, CaveId = cave,
                CaveU = opening
            }; // Shared coast profile.
            V[] p = s.Point; // Physical grid column, m.
            p[0] = s.At(.032f, Bottom);
            p[1] = s.At(foot, 0);
            p[2] = s.At(L(foot, spread, .32f), hump * .67f);
            p[3] = s.At(L(foot, spread, .69f), hump);
            p[4] = s.At(Max(spread, face - .71f), Max(.27f, hump * .77f));
            p[5] = s.At(Min(limit - 1.67f, face + hollow), waist);
            p[6] = s.At(Min(limit - 1.83f, face + hollow * .67f),
                        Max(waist + .42f, 8.12f + .52f * fine));
            p[7] = s.At(face + .14f * hollow, 10.34f + .49f * broad);
            p[8] = s.At(face - .23f * support, High);
            p[9] = s.At(face - .36f * support, Rim);

            if (s.Mouth)
            {
                float vault = 3.27f + 6.21f * Sqrt(Max(0, 1 - opening * opening)) +
                              .17f * fine; // Eroded intrados elevation, m.
                p[2] = s.At(L(foot, face, .35f), .21f);
                p[3] = s.At(L(foot, face, .76f), .32f + .07f * fine);
                p[4] = s.At(face, .46f + .09f * broad);
                p[5] = s.At(face + .12f, L(p[4].Y, vault, .51f));
                p[6] = s.At(face - .09f, vault);
                p[7] = s.At(face - .31f, L(vault, High, .63f));
            }

            float previous = Rim; // Previously accepted bed height, m.
            float dry = h - Rim; // Dry rock height, m.
            float dip = V.Dot(Flat(edge - b.Datum), b.Gradient) + b.Throw * .41f;
            // Common planar contact displacement, m.
            float retreat = Min(Max(1.11f, limit - face - 3.81f), dry * toe.Lean);
            // Total upper rock lean, m.
            float lastDepth = face; // Prior row setback, m.

            for (int j = 0; j < DryRows; j++) // j is a dry rock row.
            {
                int k = WetRows + j; // Absolute profile row index.
                bool ledge = j == b.StrongA || j == b.StrongB || j == b.StrongC;
                // Resistant lower contact.
                bool lip = j - 1 == b.StrongA || j - 1 == b.StrongB ||
                           j - 1 == b.StrongC; // Projecting upper lip.
                float t = (j + 1f) / DryRows; // Nominal dry-height fraction.
                float jitter = .023f * R(b.Seed, j + 200); // Unequal course spacing.
                float y = Rim + dry * (t + jitter) +
                          dip * 4 * t * (1 - t); // Inclined planar row, m.
                if (lip) y = previous + .22f + .16f * H(b.Seed, j + 218);
                float ceiling = h - (DryRows - 1 - j) * .24f; // Remaining crest room, m.
                y = Max(previous + .13f, Min(ceiling, y));
                if (j == DryRows - 1) y = h;
                float fraction = Sat((y - Rim) / dry); // Actual dry-height fraction.
                V q = s.At(face + retreat * fraction, y); // Actual world rock sample, m.
                float course = (.11f + .77f * H(b.Seed, j + 232)) *
                               R(b.Seed, j + 251); // Signed bedding relief, m.
                float fade = .21f + .79f * S(-.68f, .57f,
                             Field(q, 5.1f + 3.71f * H(b.Seed, j + 270), 291 + j));
                // Along-bed erosion fraction.
                float rough = .42f * Volume(q, 3.19f, 310) +
                              .19f * Volume(q, 2.13f, 311); // Fine surface relief, m.
                float rounding = S(h - toe.Round, h, y); // Upper rounded shoulder weight.
                float curvature = (1.71f + .73f * H(toe.Seed, 312)) *
                                  rounding * rounding; // Inward crest roll, m.
                float d = face + retreat * fraction + curvature +
                          support * (course * fade + rough);
                // Actual inland coordinate, m.
                if (ledge) d += .48f * support * fade;
                if (lip)
                {
                    float strength = .83f + .73f * H(b.Seed, j + 313);
                    // Projecting resistant lip depth, m.
                    d = lastDepth - strength * support * (.43f + .57f * fade);
                }
                d = Max(.71f, Min(limit - 1.73f, d));
                p[k] = s.At(d, y);
                previous = y;
                lastDepth = d;
            }
            s.TopDepth = lastDepth;
            if (coast.Old) VillageProfile(s);
            else if (valley > 0) FanProfile(s);
            return s;
        }

        // section is an artificial chart closure profile.
        // coast is a sealed map edge. x is along-edge distance, m. seed is its identity.
        static Section BoundaryProfile(Reach coast, float x, int seed)
        {
            var section = new Section
            {
                Coast = coast, X = x, Seed = seed, Rear = coast.Guide(x)
            }; // Chart-boundary column.
            float h = section.Rear.Y; // Boundary elevation, m.
            float[] heights = { Bottom, 0, .74f, 1.41f, 2.17f, 5.13f,
                                8.37f, 10.48f, High, Rim };
            // Intertidal profile elevations, m.
            for (int j = 0; j < Rows; j++) // j is a shared boundary row.
            {
                float y = j < WetRows ? heights[j] :
                          L(Rim, h, (j - WetRows + 1f) / DryRows);
                // Physical height, m.
                section.Point[j] = coast.At(x, .18f + .27f * Sat(y / h), y);
            }
            section.Elevation = h;
            section.TopDepth = .45f;
            return section;
        }

        // line receives samples. toe is the current rounded front.
        // spacing is the sampling multiplier. serial is the next stable identity.
        static void SampleToe(List<Section> line, Toe toe, float spacing, ref int serial)
        {
            Fault block = toe.Block; // Parent formation.
            Reach coast = block.Coast; // Chart edge.
            float width = toe.B - toe.A; // Buttress width, m.
            float step = (coast.Far ? 3.51f : 1.87f) * spacing;
            // Nominal longitudinal sampling interval, m.
            int n = Math.Max(coast.Far ? 4 : 5, (int)Ceiling(width / step));
            // Buttress sample count.
            float centre = (block.A + block.B) * .5f; // Cave axis, m.
            float half = Min((block.B - block.A) * .34f,
                             4.71f + 2.42f * H(block.Seed, 322)); // Cave half-width, m.
            var samples = new List<float>(); // Alongshore coordinates, m.
            for (int i = 0; i < n; i++) // i is a plan sample.
            {
                float t = (float)i / n; // Uniform sample fraction.
                float shaped = t - .043f * Sin(Tau * t); // Flank-biased fraction.
                float jitter = i == 0 ? 0 : .083f * R(toe.Seed, i + 325) / n;
                // Irregular spacing fraction.
                samples.Add(L(toe.A, toe.B, Sat(shaped + jitter)));
            }
            if (block.Cavern)
            {
                for (int i = 0; i <= 8; i++) // i is an arch boundary sample.
                {
                    float x = centre + half * (i / 4f - 1); // Arch sample coordinate, m.
                    if (x >= toe.A && x < toe.B) samples.Add(x);
                }
            }
            samples.Sort();
            float previous = -100; // Last accepted sample coordinate, m.
            for (int i = 0; i < samples.Count; i++) // i is a proposed grid column.
            {
                float x = samples[i]; // Chart-edge coordinate, m.
                float u = (x - centre) / Max(.1f, half); // Signed mouth coordinate.
                bool mouth = block.Cavern && Abs(u) <= 1.0001f;
                // Cave membership flag.
                if (x - previous < .071f) continue;
                if (toe.B - x < .036f) continue;
                int cave = mouth ? (coast.Island ? 100 : 1) + coast.Id : 0;
                // Unique cave identifier.
                line.Add(Profile(toe, x, serial++, cave, Max(-1, Min(1, u))));
                previous = x;
            }
        }

        // line is the complete clockwise grid. Each station is sampled once.
        static void Prepare(List<Section> line)
        {
            int n = line.Count; // Unique perimeter station count.
            for (int i = 0; i < n; i++) // i is a shared grid station.
            {
                Section s = line[i], l = line[(i + n - 1) % n], r = line[(i + 1) % n];
                // Current and neighbouring columns.
                for (int j = 0; j < WetRows; j++) // j is a tidal row.
                {
                    V along = r.Point[j] - l.Point[j]; // Alongshore derivative, m.
                    V across = s.Point[Math.Min(Rows - 1, j + 1)] -
                               s.Point[Math.Max(0, j - 1)]; // Profile derivative, m.
                    V normal = Unit(V.Cross(along, across), Y); // Shared normal.
                    float support = Sat(.16f + .8f * Max(0, normal.Y) +
                                        .11f * (1 - s.Gap)); // Weed support.
                    if (j <= 3) support = Max(.83f, support);
                    if (j == 4) support = Max(.47f, support);
                    s.Tide[j] = TideSample(s.Point[j], support, normal);
                }
                V top = s.Point[Rows - 1]; // Soil contact, m.
                float room = Max(.1f, Flat(s.Rear - top).Length()); // Inland room, m.
                float t = Min(.48f, (.58f + 1.31f * H(s.Seed, 341)) / room);
                // First forest-row fraction.
                float u = Min(.88f, t + (2.21f + .81f * H(s.Seed, 342)) / room);
                // Second forest-row fraction.
                s.Seat = V.Lerp(top, s.Rear, t);
                s.Back = V.Lerp(top, s.Rear, u);
            }
        }

        // a,b are adjacent columns. All faces follow the same clockwise grid winding.
        void GridCell(Section a, Section b)
        {
            bool mouth = a.Mouth && b.Mouth && a.CaveId == b.CaveId;
            // Open excavation flag.
            bool border = a.Coast.Border && b.Coast.Border; // Remote closure flag.
            for (int j = 0; j + 1 < WetRows; j++) // j is a wet cell row.
            {
                if (mouth && (j == 4 || j == 5)) continue;
                TideQuad(Rock, a.Tide[j], b.Tide[j], b.Tide[j + 1],
                         a.Tide[j + 1], V.Zero);
            }
            for (int j = WetRows - 1; j + 1 < Rows; j++) // j is a dry row.
            {
                V p = a.Point[j], q = b.Point[j]; // Lower edge, m.
                V r = b.Point[j + 1], t = a.Point[j + 1]; // Upper edge, m.
                float valley = (a.Valley + b.Valley) * .5f; // Valley coverage.
                string mat = Rock; // Dry mineral.
                if (j == Rows - 2) mat = Soil;
                else if (valley > .37f)
                    mat = Field((p + q + r + t) * .25f, 7.1f, 350) > -.52f ? Sand : Rock;
                else if (a.Coast.Old && b.Coast.Old && j >= 9 && j < 13)
                    mat = j == 9 ? Rock : Soil;
                else if (a.Toe != null && b.Toe != null &&
                         a.Toe.Block == b.Toe.Block && a.Toe.Block.SandRow == j - WetRows)
                    mat = Sand;
                if (border) mat = Soil;
                if (((a.Seed + j) & 1) == 0)
                {
                    Tri(mat, p, q, r, V.Zero);
                    Tri(mat, p, r, t, V.Zero);
                }
                else
                {
                    Tri(mat, p, q, t, V.Zero);
                    Tri(mat, q, r, t, V.Zero);
                }
            }
            V l = a.Point[Rows - 1], right = b.Point[Rows - 1]; // Soil edge, m.
            Q(Soil, l, right, b.Seat, a.Seat, Y);
            Q(Soil, a.Seat, b.Seat, b.Back, a.Back, Y);
            Q(Soil, a.Back, b.Back, b.Rear, a.Rear, Y);
        }

        // mouth is the ordered sequence of actual open wall stations.
        void Cave(List<Section> mouth)
        {
            if (mouth.Count < 3) return;
            const int steps = 5; // Inward excavation intervals.
            int n = mouth.Count, last = n - 1; // Mouth count and terminal index.
            V t = Unit(Flat(mouth[last].Point[4] - mouth[0].Point[4]), X);
            // Across-mouth direction.
            V f = V.Cross(t, Y); // Seaward direction.
            float depth = 10.47f + 1.93f * H(mouth[0].Seed, 360); // Passage depth, m.
            V[,] floor = new V[steps + 1, n], roof = new V[steps + 1, n];
            // Shared floor and roof grids, m.
            V[,] left = new V[steps + 1, 3], right = new V[steps + 1, 3];
            // Jamb profiles, m.
            for (int j = 0; j <= steps; j++) // j is a passage cross-section.
            {
                float u = (float)j / steps; // Depth fraction.
                for (int i = 0; i < n; i++) // i is a transverse station.
                {
                    Section s = mouth[i]; // Actual mouth station.
                    V shift = -f * (depth * u) - t * (s.CaveU * u * 1.54f) +
                              t * (.31f * Sin(PI * u)); // Narrowing displacement, m.
                    floor[j, i] = s.Point[4] + shift - Y * (1.17f * S(0, 1, u));
                    roof[j, i] = s.Point[6] + shift -
                                 Y * (u * (1.78f + .47f * Abs(s.CaveU)) +
                                 .21f * Sin(PI * u) * R(s.Seed, 361 + j));
                }
                for (int k = 0; k < 3; k++) // k is a jamb vertex.
                {
                    left[j, k] = V.Lerp(floor[j, 0], roof[j, 0], k * .5f);
                    right[j, k] = V.Lerp(floor[j, last], roof[j, last], k * .5f);
                    if (j == 0)
                    {
                        left[j, k] = mouth[0].Point[4 + k];
                        right[j, k] = mouth[last].Point[4 + k];
                    }
                }
            }
            for (int j = 0; j < steps; j++) // j is an excavation strip.
            {
                string mat = j == 0 ? Wet : Mud; // Darkening cave finish.
                for (int i = 0; i < last; i++) // i is a vault interval.
                {
                    Q(mat, roof[j, i], roof[j, i + 1], roof[j + 1, i + 1],
                      roof[j + 1, i], -Y);
                    Q(Mud, floor[j, i], floor[j, i + 1], floor[j + 1, i + 1],
                      floor[j + 1, i], Y);
                }
                for (int k = 0; k < 2; k++) // k is a jamb interval.
                {
                    Q(mat, left[j, k], left[j + 1, k],
                      left[j + 1, k + 1], left[j, k + 1], t);
                    Q(mat, right[j, k], right[j + 1, k],
                      right[j + 1, k + 1], right[j, k + 1], -t);
                }
            }
            for (int i = 0; i < last; i++) // i is a back-wall interval.
                Q(Mud, floor[steps, i], floor[steps, i + 1],
                  roof[steps, i + 1], roof[steps, i], f);
        }

        // a,b,c are plan points, m. Result is signed doubled area, square m.
        static float Turn2(V a, V b, V c) =>
            (b.X - a.X) * (c.Z - a.Z) - (b.Z - a.Z) * (c.X - a.X);

        // p is a plan point, m. a,b,c form a clockwise triangle, m.
        static bool InsideTriangle(V p, V a, V b, V c) =>
            Turn2(a, b, p) <= .001f && Turn2(b, c, p) <= .001f &&
            Turn2(c, a, p) <= .001f;

        // a,b,c are terrain points, m. depth is the subdivision level.
        void Interior(V a, V b, V c, int depth)
        {
            float ab = V.DistanceSquared(a, b), bc = V.DistanceSquared(b, c);
            // First squared edge lengths, square m.
            float ca = V.DistanceSquared(c, a); // Remaining squared length, square m.
            if (Max(ab, Max(bc, ca)) > 164 * 164 && depth < 16)
            {
                if (bc >= ab && bc >= ca) (a, b, c) = (b, c, a);
                else if (ca >= ab && ca >= bc) (a, b, c) = (c, a, b);
                V m = (a + b) * .5f; // Coplanar splitting point, m.
                Interior(a, m, c, depth + 1);
                Interior(m, b, c, depth + 1);
                return;
            }
            Tri(Soil, a, b, c, Y);
        }

        // ring is the simple clockwise interior boundary, m.
        void FillInterior(V[] ring)
        {
            var left = new List<int>(); // Remaining polygon vertices.
            for (int i = 0; i < ring.Length; i++) left.Add(i); // i is a corner.
            while (left.Count > 3)
            {
                int chosen = -1; // Selected ear index.
                float best = float.MaxValue; // Shortest diagonal, square m.
                for (int i = 0; i < left.Count; i++) // i is a candidate ear.
                {
                    int l = left[(i + left.Count - 1) % left.Count]; // Previous corner.
                    int k = left[i], r = left[(i + 1) % left.Count]; // Current and next.
                    V a = ring[l], b = ring[k], c = ring[r]; // Ear corners, m.
                    if (Turn2(a, b, c) >= -.001f) continue;
                    bool occupied = false; // Interior vertex flag.
                    for (int j = 0; j < left.Count; j++) // j is a containment test.
                    {
                        int test = left[j]; // Tested corner.
                        if (test == l || test == k || test == r) continue;
                        if (InsideTriangle(ring[test], a, b, c))
                        {
                            occupied = true;
                            break;
                        }
                    }
                    float cost = V.DistanceSquared(a, c); // Diagonal cost, square m.
                    if (!occupied && cost < best) { best = cost; chosen = i; }
                }
                if (chosen < 0)
                    throw new InvalidOperationException("Invalid inland Sounding polygon.");
                int n = left.Count; // Remaining vertex count.
                Interior(ring[left[(chosen + n - 1) % n]], ring[left[chosen]],
                         ring[left[(chosen + 1) % n]], 0);
                left.RemoveAt(chosen);
            }
            Interior(ring[left[0]], ring[left[1]], ring[left[2]], 0);
        }

        // a,b are supporting columns. j is the lower grid row.
        // x,y are plan interpolation fractions within the grid cell.
        static V Seat(Section a, Section b, int j, float x, float y)
        {
            V l = a.Point[j], r = b.Point[j]; // Lower cell edge, m.
            V u = a.Point[j + 1], v = b.Point[j + 1]; // Upper edge, m.
            bool diagonal = j < WetRows - 1 || ((a.Seed + j) & 1) == 0;
            // Actual cell splitting diagonal.
            if (diagonal)
                return x >= y ? l * (1 - x) + r * (x - y) + v * y :
                                l * (1 - y) + v * x + u * (y - x);
            return x + y <= 1 ? l * (1 - x - y) + r * x + u * y :
                                r * (1 - y) + v * (x + y - 1) + u * (1 - x);
        }

        // a,b are supporting coast columns. bank is the collision outline, m.
        void FootDetail(Section a, Section b, V[] bank)
        {
            if (a.Coast.Border || b.Coast.Border || a.Mouth || b.Mouth) return;
            V t = Unit(Flat(b.Point[1] - a.Point[1]), X); // Shore tangent.
            V f = V.Cross(t, Y); // Seaward unit direction.
            int seed = a.Seed; // Candidate identity.
            float gap = Max(a.Gap, b.Gap); // Nearby cleft strength.
            bool fan = a.Valley > .28f || b.Valley > .28f || a.Coast.Old;
            // Rubble-bearing slope flag.
            int count = fan ? 4 : 1; // Candidate count.
            for (int i = 0; i < count; i++) // i is a rooted candidate.
            {
                int key = seed * 13 + i; // Stable fragment identity.
                int j = fan ? 1 + (int)(H(key, 371) *
                        (a.Coast.Old ? 8 : Rows - 3)) : H(key, 372) < .57f ? 2 : 3;
                // Supporting slope interval.
                float x = .14f + .72f * H(key, 373); // Alongshore seat fraction.
                float y = .14f + .71f * H(key, 374); // Inward seat fraction.
                V root = Seat(a, b, j, x, y); // Exact triangle contact, m.
                float room = -BellWater.Gap(Flat(root), bank); // Land clearance, m.
                float size = Min(room * .77f, fan ? .31f + 1.09f * H(key, 375) :
                                 .87f + 1.04f * H(key, 376)); // Safe half-width, m.
                if (size < .24f) continue;
                var job = new Fall
                {
                    Root = root, Tangent = t, Size = size,
                    Rise = size * (.67f + .82f * H(key, 377)),
                    Seed = key, Cluster = gap > .46f,
                    Fresh = root.Y > Rim && H(key, 378) < .19f
                }; // Rooted angular fall.
                if (fan) fans.Add(job);
                else if (size >= .74f) falls.Add(job);
            }

            if (!fan && H(seed, 379) < .56f)
            {
                V p = Seat(a, b, 2, .47f, .61f); // Apron contact, m.
                float room = -BellWater.Gap(Flat(p), bank); // Plan clearance, m.
                if (room > .76f)
                    mounds.Add(new Fall
                    {
                        Root = p, Tangent = t,
                        Size = Min(room * .77f, .74f + 1.33f * H(seed, 380)),
                        Rise = .48f + .94f * H(seed, 381), Seed = seed
                    });
                V q = Seat(a, b, 4, .48f, .22f); // Hanging weed attachment, m.
                if (TideSample(q, .72f).WeedEdge > -.32f)
                    tangles.Add(new Tangle
                    {
                        Root = q, Tangent = t, Out = f,
                        Length = .67f + 1.48f * H(seed, 382), Seed = seed
                    });
            }

            if (a.Valley > .47f && b.Valley > .47f)
            {
                int j = 13 + (int)(8 * H(seed, 383)); // Upper gully slope row.
                V root = Seat(a, b, j, .47f, .57f); // Natural vegetation seat, m.
                extras.Add(new Plant
                {
                    Root = root, Size = 2.04f + 3.91f * H(seed, 384),
                    Radius = 1.01f + .73f * H(seed, 385), Seed = seed
                });
            }
        }

        // line is a complete perimeter. row selects one staggered forest row.
        void ForestRow(List<Section> line, int row)
        {
            float carry = row == 0 ? .41f : 1.83f; // Distance to service, m.
            float gap = 2.51f + .91f * H(row, 400); // Initial tree separation, m.
            int serial = row * 70000; // Independent row identity.
            for (int i = 0; i < line.Count; i++) // i is a soil-edge interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count]; // Supporting stations.
                if (a.Coast.Border || b.Coast.Border || (row == 1 && a.Coast.Far))
                    continue;
                V p = row == 0 ? a.Seat : a.Back, q = row == 0 ? b.Seat : b.Back;
                // Actual terrain edge, m.
                float length = Flat(b.Point[1] - a.Point[1]).Length();
                // Chart-space distribution length, m.
                if (length < .01f) continue;
                float cursor = 0; // Distance traversed in this interval, m.
                while (cursor + gap - carry <= length)
                {
                    cursor += gap - carry;
                    int key = serial++ + a.Seed * 7; // Tree variation identity.
                    float t = Sat(cursor / length); // Root fraction.
                    V root = V.Lerp(p, q, t); // Exact supporting edge contact, m.
                    float size = 7.31f + 4.97f * H(key, 401) +
                                 .82f * Field(root, 21, 402); // Spruce height, m.
                    if (row == 1) size += .61f;
                    if (a.Valley > .51f || b.Valley > .51f) size *= .74f;
                    forest.Add(new Plant
                    {
                        Root = root, Size = size, Radius = 1.57f + .73f * H(key, 403),
                        Seed = key
                    });
                    carry = 0;
                    gap = 2.51f + .94f * H(key, 404);
                }
                carry += length - cursor;
                if (row == 0 && H(a.Seed, 405) < .22f)
                {
                    V root = a.Point[Rows - 1] * .29f +
                             b.Point[Rows - 1] * .32f + b.Seat * .39f;
                    // Foreground soil triangle contact, m.
                    extras.Add(new Plant
                    {
                        Root = root, Size = 3.71f + 5.91f * H(a.Seed, 406),
                        Radius = 1.12f + .71f * H(a.Seed, 407),
                        Seed = a.Seed, Dead = H(a.Seed, 408) < .27f
                    });
                }
            }
        }

        // outline is an unchanged chart polygon, m. island selects the formation.
        // spacing is the overall geological sampling multiplier.
        void Cliff(V[] outline, bool island, float spacing)
        {
            V[] guides = new V[outline.Length]; // Interior terrain outline, m.
            List<Reach> reaches = Reaches(outline, island, guides);
            // Clockwise chart sequence.
            var line = new List<Section>(); // Single connected perimeter grid.
            int serial = island ? 90000 : 1000; // Stable first section identity.
            foreach (Reach coast in reaches) // coast is a chart edge.
            {
                if (coast.Border)
                {
                    int n = Math.Max(1, (int)Ceiling(coast.Length / 61));
                    // Closure subdivisions.
                    for (int j = 0; j < n; j++) // j is a closure sample.
                        line.Add(BoundaryProfile(coast, coast.Length * j / n, serial++));
                    continue;
                }
                List<Toe> toes = Buttresses(coast); // Ordered rounded fronts.
                foreach (Toe toe in toes) // toe is a geological buttress.
                    SampleToe(line, toe, spacing, ref serial);
            }
            Prepare(line);
            var caves = new Dictionary<int, List<Section>>(); // Ordered cave mouth samples.
            for (int i = 0; i < line.Count; i++) // i is a perimeter interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count]; // Shared columns.
                GridCell(a, b);
                FootDetail(a, b, outline);
                if (a.Mouth)
                {
                    List<Section> mouth; // Current cave boundary.
                    if (!caves.TryGetValue(a.CaveId, out mouth))
                    {
                        mouth = new List<Section>();
                        caves.Add(a.CaveId, mouth);
                    }
                    mouth.Add(a);
                }
            }
            foreach (KeyValuePair<int, List<Section>> item in caves)
                // item is a complete excavated cave boundary.
                Cave(item.Value);
            ForestRow(line, 0);
            ForestRow(line, 1);
            FillInterior(guides);
        }

        // p is the crown base, m. h is height, m. r is radius, m.
        // seed is the tree identity. wind is the leader displacement, m.
        // Each closed two-tier tree uses twenty triangles.
        void Crown(V p, float h, float r, int seed, V wind)
        {
            const int sides = 5; // Branch directions per whorl.
            for (int j = 0; j < 2; j++) // j is a foliage whorl.
            {
                float low = j == 0 ? -.037f : .346f; // Whorl base fraction.
                float high = j == 0 ? .781f : 1; // Leader fraction.
                float radius = r * (j == 0 ? 1 : .73f); // Whorl radius, m.
                V centre = p + Y * (low * h) + wind * (low * low);
                // Whorl collar, m.
                V apex = p + Y * (high * h) + wind * (high * high);
                // Wind-bent whorl apex, m.
                float angle = Tau * H(seed, 420 + j); // Initial bearing, radians.
                V[] edge = new V[sides]; // Irregular branch tips, m.
                for (int i = 0; i < sides; i++) // i is a branch direction.
                {
                    V f = Rad(angle + Tau * (i + .12f * R(seed + j, i + 421)) / sides);
                    // Branch radial direction.
                    float reach = radius * (.77f + .37f * H(seed + j * 13, i + 430));
                    // Branch reach, m.
                    edge[i] = centre + f * reach + Y * (.052f * h * R(seed + j, i + 440));
                }
                for (int i = 0; i < sides; i++) // i is a closed crown sector.
                {
                    V a = edge[i], b = edge[(i + 1) % sides]; // Neighbouring branch ends, m.
                    V f = Flat((a + b) * .5f - centre); // Exposed direction.
                    Tri(Fir, a, b, apex, f);
                    Tri(Fir, a, b, centre + Y * (.023f * h), -Y);
                }
            }
        }

        // job is a rooted tree. detail selects additional visible branches and roots.
        void Spruce(Plant job, bool detail)
        {
            V p = job.Root; // Soil contact, m.
            float h = job.Size; // Tree height, m.
            int seed = job.Seed; // Variation identity.
            V direction = Unit(X * (.71f + .32f * R(seed, 451)) +
                               Z * (.31f + .47f * R(seed, 452)), X);
            // Wind unit direction.
            V wind = direction * (h * (.047f + .121f * H(seed, 453)));
            // Leader displacement, m.
            if (job.Dead)
            {
                V tip = p + Y * h + wind; // Dead leader, m.
                Rod(Wood, p - Y * .32f, tip, h * .017f, .027f, 3, false);
                for (int i = 0; i < 5; i++) // i is a dead side branch.
                {
                    V a = V.Lerp(p, tip, .27f + .124f * i); // Branch collar, m.
                    V b = a + Rad(i * 2.37f + H(seed, 454)) *
                          (job.Radius * (.41f + .51f * H(seed, i + 455))) + Y * (.073f * h);
                    // Broken branch end, m.
                    Rod(Wood, a, b, .044f, .008f, 3, false);
                }
                return;
            }
            if (onPot)
            {
                V outward = Unit(Flat(p - potOrigin), direction); // Summit radial direction.
                wind += outward * (.12f * h);
            }
            Crown(p, h, job.Radius, seed, wind);
            if (!detail) return;
            V stem = p + Y * (.68f * h) + wind * .45f; // Trunk termination, m.
            Rod(Wood, p - Y * .29f, stem, h * .017f, h * .007f, 4, false);
            for (int j = 0; j < 3; j++) // j is a side spray.
            {
                float t = .22f + j * .18f; // Stem attachment fraction.
                V f = Rad(Tau * H(seed, j + 463)); // Branch bearing.
                V a = V.Lerp(p, stem, t); // Branch root, m.
                V b = a + f * (job.Radius * .78f) - Y * .17f; // Branch end, m.
                V w = V.Cross(f, Y) * (job.Radius * .39f); // Branch half-width, m.
                V c = a + Y * (.27f * h); // Upper leaf fan, m.
                Tri(Fir, a - w, b, c, f);
                Tri(Fir, b, a + w, c, f);
                Tri(Fir, a - w, a + w, b, -Y);
            }
        }

        // job is a terrain contact. weed selects a vegetation-covered mound.
        void Boulder(Fall job, bool weed)
        {
            int n = weed ? 7 : 8; // Plan corner count.
            int seed = job.Seed; // Fragment identity.
            float r = job.Size, h = job.Rise; // Nominal half-width and full height, m.
            V p = job.Root; // Actual slope contact, m.
            float turn = .83f * R(seed, 470); // Block rotation, radians.
            V t = job.Tangent * Cos(turn) + V.Cross(job.Tangent, Y) * Sin(turn);
            // Major horizontal unit axis.
            V f = V.Cross(t, Y); // Minor horizontal unit axis.
            float aspect = .47f + .37f * H(seed, 471); // Minor-to-major ratio.
            float slope = .16f * R(seed, 472); // Broken summit tilt, m/m.
            V[] low = new V[n], mid = new V[n], top = new V[n];
            // Buried, shoulder and upper outlines, m.
            V below = p - Y * (.39f * h); // Buried underside centre, m.
            V crown = p + Y * (.67f * h) + t * (.13f * r * R(seed, 473));
            // Upper cap centre, m.
            for (int i = 0; i < n; i++) // i is a fragment corner.
            {
                float angle = Tau * (i + .074f * R(seed, i + 474)) / n;
                // Corner bearing, radians.
                float x = Cos(angle), z = Sin(angle); // Plan components.
                float box = weed ? 1 : .78f / Max(.001f, Max(Abs(x), Abs(z)));
                // Box-cut corner radius multiplier.
                V arm = (t * x + f * (z * aspect)) *
                        (r * box * (.81f + .15f * H(seed, i + 484)));
                // Angular plan arm, m.
                low[i] = below + arm * .94f;
                mid[i] = p + arm + Y * (h * (.13f + .14f * H(seed, i + 494)));
                float retreat = weed ? .61f : .74f + .21f * H(seed, i + 504);
                // Summit radius fraction.
                top[i] = p + arm * retreat +
                         Y * (h * (.51f + .14f * H(seed, i + 514)) +
                         slope * V.Dot(arm, t));
            }
            for (int i = 0; i < n; i++) // i is a fragment facet.
            {
                int j = (i + 1) % n; // Following plan corner.
                V outward = Unit(Flat(mid[i] + mid[j] - 2 * p), X);
                // Exposed direction.
                if (weed)
                {
                    V l = Unit(Flat(mid[i] - p) + Y * .23f, Y);
                    V m = Unit(Flat(mid[j] - p) + Y * .23f, Y);
                    // Rounded lower flank normals.
                    V u = Unit(l + Y, Y), v = Unit(m + Y, Y); // Upper normals.
                    Q(Weed, low[i], low[j], mid[j], mid[i], outward);
                    T(Weed, mid[i], mid[j], top[j], outward,
                      Map(Weed, mid[i], outward), Map(Weed, mid[j], outward),
                      Map(Weed, top[j], outward), l, m, v);
                    T(Weed, mid[i], top[j], top[i], outward,
                      Map(Weed, mid[i], outward), Map(Weed, top[j], outward),
                      Map(Weed, top[i], outward), l, v, u);
                    T(Weed, top[i], top[j], crown, Y,
                      Map(Weed, top[i], Y), Map(Weed, top[j], Y),
                      Map(Weed, crown, Y), u, v, Y);
                    Tri(Mud, below, low[j], low[i], -Y);
                }
                else
                {
                    string dry = job.Fresh ? Scar : Rock; // Dry fracture finish.
                    Sample a = TideSample(low[i], .13f), b = TideSample(low[j], .13f);
                    Sample c = TideSample(mid[j], .28f), d = TideSample(mid[i], .28f);
                    Sample e = TideSample(top[j], .73f), g = TideSample(top[i], .73f);
                    // Shared angular block samples.
                    TideQuad(dry, a, b, c, d, outward);
                    TideQuad(dry, d, c, e, g, outward);
                    TideTriangle(dry, g, e, TideSample(crown, .86f), Y);
                    Tri(Band(below.Y, dry), below, low[j], low[i], -Y);
                }
            }
        }

        // job is an attached weed clump.
        void Fronds(Tangle job)
        {
            for (int i = 0; i < 4; i++) // i is a hanging blade.
            {
                int seed = job.Seed * 7 + i; // Blade identity.
                float length = job.Length * (.47f + .57f * H(seed, 530)); // Length, m.
                V p = job.Root + job.Tangent * ((i - 1.5f) * .114f); // Attachment, m.
                V q = p + job.Out * .16f - Y * (.39f * length); // Upper bend, m.
                V r = p + job.Out * .091f - Y * length +
                      job.Tangent * (.17f * R(seed, 531)); // Tip, m.
                V w = job.Tangent * (.045f + .043f * H(seed, 532)); // Half-width, m.
                Q(Weed, p - w, p + w, q + w, q - w, job.Out);
                Q(Weed, p - w, p + w, q + w, q - w, -job.Out);
                Tri(Weed, q - w, q + w, r, job.Out);
                Tri(Weed, q - w, q + w, r, -job.Out);
            }
        }

        // A pot key is an independently placed, turned elliptical outline.
        struct PotKey
        {
            internal float Height; // Nominal elevation, m.
            internal float Reach;  // Major support radius, fraction of chart radius.
            internal float Aspect; // Minor-to-major ratio.
            internal float Turn;   // Local bearing offset, radians.
            internal float Along;  // Long-axis centre offset, radius fraction.
            internal float Across; // Cross-axis centre offset, radius fraction.

            // y is elevation, m. r,a are reach and aspect fractions.
            // turn is radians. along,across are centre offsets in radius fractions.
            internal PotKey(float y, float r, float a, float turn, float along, float across)
            {
                Height = y; Reach = r; Aspect = a;
                Turn = turn; Along = along; Across = across;
            }
        }

        // id is the chart index. h is rock height, m. waist is neck elevation, m.
        // smaller selects the secondary head of a twin.
        static PotKey[] PotKeys(int id, float h, float waist, bool smaller)
        {
            int[] types = { 0, 3, 2, 1, 0, 2, 1, 0, 1 };
            // Anvil, twin, slab and hood assignments.
            int kind = types[id]; // Landmark character.
            int seed = 17000 + id * 113 + (smaller ? 23 : 0); // Outline seed.
            float brow = Min(8.81f, Max(7.02f, h * .36f)); // Lower brow elevation, m.
            float belly = Max(brow + .69f, h * .45f); // Maximum-head elevation, m.
            float shoulder = Max(belly + .86f, h * .78f); // Upper shoulder height, m.
            float neck = kind == 1 ? .566f : kind == 2 ? .518f : .474f;
            // Neck radius fraction.
            float aspect = kind == 2 ? .55f : kind == 1 ? .89f :
                           kind == 3 ? .77f : .71f; // Main aspect.
            float lean = id == 4 ? .238f : kind == 0 ? .193f :
                         kind == 2 ? .158f : .098f; // Head translation fraction.
            float turn = .17f * R(seed, 541); // Initial axis rotation, radians.
            float drift = .13f * R(seed, 542); // Cross-axis drift, radius fraction.
            return new[]
            {
                new PotKey(waist, neck, .84f, -.14f + turn, -.047f, -.024f),
                new PotKey(brow, kind == 1 ? .759f : .782f,
                    Min(.91f, aspect + .073f), turn,
                    kind == 0 ? .173f : .129f, drift * .37f),
                new PotKey(belly, kind == 2 ? .908f : .883f, aspect,
                    turn + .119f * R(seed, 543), lean * .71f, drift),
                new PotKey(shoulder, kind == 1 ? .788f : .741f,
                    Min(.9f, aspect + .071f), turn + .27f * R(seed, 544),
                    lean, drift * .69f),
                new PotKey(h, kind == 2 ? .526f : kind == 1 ? .487f : .554f,
                    Min(.88f, aspect + .11f), turn + .41f * R(seed, 545),
                    lean * .87f, drift * .31f)
            };
        }

        // key is an exterior outline. axis,side are local unit axes.
        // angle is local bearing, radians. radius is chart reach, m.
        static V Outline(PotKey key, V axis, V side, float angle, float radius)
        {
            V a = axis * Cos(key.Turn) + side * Sin(key.Turn);
            V b = side * Cos(key.Turn) - axis * Sin(key.Turn);
            // Turned ellipse unit axes.
            float x = Cos(angle), z = Sin(angle); // Parametric ellipse components.
            return radius * (axis * key.Along + side * key.Across +
                   a * (key.Reach * x) + b * (key.Reach * key.Aspect * z));
        }

        // keys are ordered outline controls. y is elevation, m.
        // axis,side are local axes. angle is radians. radius is chart reach, m.
        static V PotOutline(PotKey[] keys, float y, V axis, V side,
                            float angle, float radius)
        {
            int j = 0; // Lower outline key.
            while (j + 2 < keys.Length && y > keys[j + 1].Height) j++;
            float t = S(keys[j].Height, keys[j + 1].Height, y); // Smoothed key fraction.
            return V.Lerp(Outline(keys[j], axis, side, angle, radius),
                          Outline(keys[j + 1], axis, side, angle, radius), t);
        }

        // a,b are angles, radians.
        static float AngleDistance(float a, float b) =>
            Abs(Atan2(Sin(a - b), Cos(a - b)));

        // angle,centre,width are angular coordinates, radians.
        static float Bite(float angle, float centre, float width) =>
            1 - S(.19f, 1, AngleDistance(angle, centre) / width);

        // mark is a charted flowerpot. id identifies its independent silhouette.
        void Pot(SoundingWater.Mark mark, int id)
        {
            int n = id == 4 ? 36 : 28; // Complete angular sample count.
            int seed = 21000 + 173 * id; // Morphology seed.
            V o = mark.Point; // Chart centre, m.
            float r = mark.Radius, h = mark.Tall; // Limiting dimensions, m.
            bool twin = id == 1 || id == 4; // Two separate heads on a common foot.
            float[] bearings = { .34f, 1.33f, 2.83f, 4.16f, 5.51f,
                                 .89f, 3.34f, 2.19f, 4.78f };
            // Principal lean bearings, radians.
            float[] inclines = { 14, 23, 17, 11, 25, 19, 13, 21, 16 };
            // Bed inclinations, degrees.
            V axis = Rad(bearings[id]), side = V.Cross(Y, axis);
            // Main and cross-stack unit directions.
            V gradient = Rad(bearings[id] + .71f + .83f * H(seed, 550)) *
                         Tan(inclines[id] * PI / 180); // Bed slope, m/m.
            float neck = 4.47f + .63f * H(seed, 551); // Upper waist elevation, m.
            float neckBase = 3.04f + .53f * H(seed, 552); // Lower waist elevation, m.
            float roll = 2.13f + 2.62f * H(seed, 553); // Total summit tilt, m.
            int treeCount = id == 4 ? 12 : 8 + (int)(5 * H(seed, 554));
            // Summit tree population.
            PotKey[] primary = PotKeys(id, h, neck, false); // Main keyed outlines.
            V[,] baseMesh = new V[5, n]; // Common submerged skirt and waist, m.
            Sample[,] baseWet = new Sample[5, n]; // Shared skirt tidal samples.
            onPot = true;
            potOrigin = o;
            potRadius = r;
            potHeight = h + 9;

            for (int i = 0; i < n; i++) // i is a common skirt ray.
            {
                float angle = -PI * .5f + Tau * i / n; // Ray angle, radians.
                V ray = axis * Cos(angle) + side * Sin(angle); // Radial direction.
                V q = o + ray * (.81f * r); // World-space sample, m.
                float irregular = .071f * Field(q, 3.17f, 560) +
                                  .049f * Field(q, 1.43f, 561); // Plan relief fraction.
                float root = r * (.77f + irregular); // Foot radius, m.
                V waist = Outline(primary[0], axis, side, angle, r);
                // Keyed common waist offset, m.
                V ground = ray * root - axis * (.041f * r); // Skirt plan offset, m.
                float crest = 1.13f + .52f * Field(q, 2.19f, 562); // Raised skirt height, m.
                baseMesh[0, i] = PotPoint(o + ground * .96f + Y * Bottom);
                baseMesh[1, i] = PotPoint(o + ground);
                baseMesh[2, i] = PotPoint(o + ground * .94f + Y * crest);
                baseMesh[3, i] = PotPoint(o + waist * (1.07f + .041f * irregular) +
                                         Y * neckBase);
                baseMesh[4, i] = PotPoint(o + waist + Y * neck);
                for (int j = 0; j < 5; j++) // j is a common skirt row.
                    baseWet[j, i] = TideSample(baseMesh[j, i], j < 3 ? .97f : .34f, ray);
            }

            for (int i = 0; i < n; i++) // i is a shared skirt interval.
            {
                int k = (i + 1) % n; // Following ray.
                for (int j = 0; j < 4; j++) // j is a skirt face.
                    TideQuad(Rock, baseWet[j, i], baseWet[j, k],
                             baseWet[j + 1, k], baseWet[j + 1, i], V.Zero);
                Tri(Mud, o + Y * Bottom, baseMesh[0, i], baseMesh[0, k], -Y);
                if (i % 3 == 0)
                {
                    V p = baseMesh[1, i] * .18f + baseMesh[2, i] * .49f +
                          baseMesh[2, k] * .33f; // Rooted apron mound, m.
                    float room = r - Flat(p - o).Length(); // Chart clearance, m.
                    if (room > .52f)
                        Boulder(new Fall
                        {
                            Root = p, Tangent = Unit(Flat(baseMesh[2, k] - baseMesh[2, i]), X),
                            Size = Min(room * .79f, .81f + .67f * H(seed, i + 565)),
                            Rise = .61f + .79f * H(seed, i + 566), Seed = seed + i
                        }, true);
                }
            }

            int parts = twin ? 2 : 1; // Number of separate heads.
            int planted = 0; // Assigned tree count.
            for (int part = 0; part < parts; part++) // part is a head identity.
            {
                bool smaller = part == 1; // Secondary lower head.
                float height = smaller ? h - (4.21f + 3.53f * H(seed, 567)) : h;
                // Local summit ceiling, m.
                float sign = smaller ? -1 : 1; // Crack-side sign.
                int sectors = twin ? n / 2 : n; // Exterior arc intervals.
                int count = twin ? sectors + 1 : sectors; // Unique arc vertices.
                int courses = height > 27 ? 4 : 3; // Diagonal erosional ledges.
                int rows = 7 + 3 * courses; // Total head ring count.
                PotKey[] keys = smaller ? PotKeys(id, height, neck, true) : primary;
                // Five independent controls for this head.
                V[,] mesh = new V[rows, count]; // Shared head profile, m.
                Sample[,] wet = new Sample[rows, count]; // Tidal surface samples.
                V[] cap = new V[count]; // Rounded summit perimeter, m.
                float gap = id == 4 ? .53f : .37f; // Upper fissure half-width, m.

                for (int i = 0; i < count; i++) // i is a head ray.
                {
                    int baseIndex = (i + part * sectors) % n; // Shared waist index.
                    float angle = -PI * .5f + Tau * baseIndex / n; // Plan bearing, radians.
                    V ray = axis * Cos(angle) + side * Sin(angle); // Radial direction.
                    V sample = o + ray * (.76f * r); // Mineral sample, m.
                    float localTilt = .5f + .5f * Cos(angle - .61f);
                    // Relative summit height.
                    float top = height - .31f - roll * (1 - localTilt) -
                                .23f * Field(sample, 2.63f, 570);
                    // Slanting outer summit height, m.
                    top = Max(keys[1].Height + 2.1f, Min(height - .17f, top));
                    float shoulder = Min(top - .57f, keys[3].Height);
                    // Local upper shoulder elevation, m.
                    float brow = keys[1].Height; // Lower overhang elevation, m.
                    float angleBite = .96f * Bite(angle, .47f + id * 1.71f, .37f) +
                                      .83f * Bite(angle, 3.23f + id * .93f, .43f);
                    // Irregular missing sectors, m.
                    float crack = .87f * Bite(angle, 1.47f + id * .81f, .17f);
                    // Secondary vertical fracture depth, m.

                    // y is elevation, m. groove is local radial erosion, m.
                    V Shape(float y, float groove)
                    {
                        V plan = PotOutline(keys, y, axis, side, angle, r);
                        // Key-interpolated shape, m.
                        float t = S(neck, brow + .63f, y); // Head development.
                        float relief = .37f * Volume(o + plan + Y * y, 3.21f, 571) +
                                       .17f * Volume(o + plan + Y * y, 2.17f, 572);
                        // Angular weathering, m.
                        float loss = t * (angleBite * (.47f + .53f *
                                     S(.27f, .71f, y / height)) + crack + groove - relief);
                        // Local fractured retreat, m.
                        plan -= ray * loss;
                        if (twin)
                        {
                            float along = V.Dot(plan, axis); // Distance along crack normal, m.
                            float across = V.Dot(plan, side); // Position along fissure, m.
                            float seam = sign * (gap + .16f * Sin(y * .67f + id)) *
                                         S(neck, brow, y); // Opening displacement, m.
                            float baseAlong = V.Dot(Flat(baseMesh[4, baseIndex] - o), axis);
                            // Exact initial crack coordinate, m.
                            float strength = S(neck, brow + .43f, y);
                            // Transition from the single waist to split heads.
                            float distance = Abs(along) * (smaller ? .82f : .97f);
                            // Independent lobe reach, m.
                            float rimWeight = Pow(Abs(Cos(angle)), .83f);
                            // Distance from fissure endpoints.
                            float branch = seam + sign * distance * rimWeight;
                            // Open lobe coordinate, m.
                            along = L(baseAlong, branch, strength);
                            across *= L(1, smaller ? .78f : .94f, strength);
                            plan = axis * along + side * across;
                        }
                        return PotPoint(o + plan + Y * y);
                    }

                    mesh[0, i] = baseMesh[4, baseIndex];
                    mesh[1, i] = Shape(L(neck, brow, .41f), .11f);
                    mesh[2, i] = Shape(brow, 0);
                    float last = brow; // Last accepted geological elevation, m.
                    float extent = Max(.8f, shoulder - brow); // Ledge-bearing height, m.
                    for (int j = 0; j < courses; j++) // j is an inclined ledge.
                    {
                        int k = 3 + j * 3; // First contact row.
                        float t = (j + .64f) / (courses + .47f); // Nominal course fraction.
                        V plan = PotOutline(keys, L(brow, shoulder, t), axis, side, angle, r);
                        // Actual bed-plane sample, m.
                        float dip = V.Dot(plan, gradient); // Inclined contact shift, m.
                        float y = brow + extent * t + dip * (.37f + .29f * Sin(PI * t));
                        // Proposed ledge elevation, m.
                        float ceiling = shoulder - .23f - .39f * (courses - j - 1);
                        // Remaining height room, m.
                        y = Max(last + .055f, Min(ceiling, y));
                        float survival = S(-.56f, .48f, Field(o + plan, 5.42f, 580 + j));
                        // Persistent along-bed erosion weight.
                        float cut = (.32f + .46f * H(seed, j + 585)) *
                                    (.13f + .87f * survival); // Ledge depth, m.
                        mesh[k, i] = Shape(y, cut * .39f);
                        mesh[k + 1, i] = Shape(y + .114f, -cut * .61f);
                        mesh[k + 2, i] = Shape(y + .267f, .13f * cut);
                        last = y + .267f;
                    }
                    int lastRow = rows - 1; // Summit row number.
                    float upper = Max(last + .06f, shoulder); // Shoulder elevation, m.
                    float end = Max(upper + .24f, top); // Upper rounded rim, m.
                    mesh[lastRow - 3, i] = Shape(upper, 0);
                    mesh[lastRow - 2, i] = Shape(L(upper, end, .51f), .13f);
                    mesh[lastRow - 1, i] = Shape(L(upper, end, .86f), .24f);
                    mesh[lastRow, i] = Shape(end, .37f);
                    cap[i] = mesh[lastRow, i];

                    for (int j = 0; j < rows; j++) // j is a head contour sample.
                    {
                        V p = mesh[j, i]; // Physical sample, m.
                        wet[j, i] = TideSample(p, j < 2 ? .21f : .14f, Unit(Flat(p - o), ray));
                    }
                    wet[0, i] = baseWet[4, baseIndex];
                }

                for (int j = 0; j + 1 < rows; j++) // j is a head row.
                for (int i = 0; i < sectors; i++) // i is an exterior interval.
                {
                    int k = (i + 1) % count; // Following arc ray.
                    V a = mesh[j, i], b = mesh[j, k]; // Lower edge, m.
                    V c = mesh[j + 1, k], d = mesh[j + 1, i]; // Upper edge, m.
                    string mat = j == rows - 2 ? Soil : Rock; // Exposed finish.
                    if (Min(Min(a.Y, b.Y), Min(c.Y, d.Y)) >= Rim)
                        Q(mat, a, b, c, d, V.Zero);
                    else
                        TideQuad(mat, wet[j, i], wet[j, k], wet[j + 1, k],
                                 wet[j + 1, i], V.Zero);
                }

                if (twin)
                {
                    for (int j = 0; j + 1 < rows; j++) // j is a fissure interval.
                    {
                        int k = count - 1; // Far edge of the open fissure.
                        TideQuad(Rock, wet[j, k], wet[j, 0],
                                 wet[j + 1, 0], wet[j + 1, k], -axis * sign);
                    }
                }

                V centre = o + axis * (twin ? sign * r * .23f : keys[4].Along * r) +
                           side * (keys[4].Across * r) + Y * (height - 1.19f);
                // Interior soil crown point, m.
                centre = PotPoint(centre);
                V[] inner = new V[count]; // Smaller supporting soil outline, m.
                for (int i = 0; i < count; i++) // i is a soil rim point.
                {
                    inner[i] = V.Lerp(centre, cap[i], .67f);
                    inner[i].Y += .19f;
                    inner[i] = PotPoint(inner[i]);
                }
                for (int i = 0; i < sectors; i++) // i is a soil cap sector.
                {
                    int k = (i + 1) % count; // Following ray.
                    Q(Soil, cap[i], cap[k], inner[k], inner[i], Y);
                    Tri(Soil, centre, inner[i], inner[k], Y);
                    if (i % 3 == 0)
                    {
                        V p = V.Lerp(inner[i], cap[i], .43f); // Root collar, m.
                        V q = cap[i] - Y * (.49f + .76f * H(seed, i + 601));
                        // Hanging root, m.
                        Rod(Wood, p + Y * .13f, q, .087f, .021f, 3, false);
                    }
                }
                if (twin)
                {
                    int k = count - 1; // Opposite crack rim.
                    Q(Soil, cap[k], cap[0], inner[0], inner[k], Y);
                    Tri(Soil, centre, inner[k], inner[0], Y);
                }

                int number = twin ? part == 0 ? (treeCount + 1) / 2 : treeCount / 2 :
                             treeCount; // Tree count for this head.
                for (int i = 0; i < number; i++) // i is a crown tree.
                {
                    int key = seed + planted++ * 31; // Tree identity.
                    int j = Math.Min(sectors - 1, (int)((i + .17f +
                            .63f * H(key, 605)) * sectors / number)); // Root sector.
                    int k = (j + 1) % count; // Opposite supporting point.
                    float t = .34f + .61f * H(key, 606); // Radial seat fraction.
                    V root = centre * (1 - t) + (cap[j] + cap[k]) * (.5f * t);
                    // Summit root position, m.
                    float available = 8.6f; // Chart headroom, m.
                    float treeHeight = Min(available, 4.31f + 3.93f * H(key, 607));
                    // Wind-pruned height, m.
                    Spruce(new Plant
                    {
                        Root = root - Y * .13f, Size = treeHeight,
                        Radius = Min(1.79f, .67f + .31f * treeHeight),
                        Seed = key
                    }, true);
                }
                int shrubs = twin ? 6 : 11; // Low crown clump population.
                for (int i = 0; i < shrubs; i++) // i is an understory clump.
                {
                    int j = i * sectors / shrubs; // Supporting sector.
                    V root = V.Lerp(centre, cap[j], .72f); // Soil contact, m.
                    float size = .81f + .96f * H(seed + i, 608);
                    // Shrub height, m.
                    if (size > .11f)
                        Crown(root - Y * .18f, size, .71f + .61f * H(seed + i, 609),
                              seed + i * 17, axis * .17f);
                }
            }
            onPot = false;
        }

        // p is a window centre, m. u,f are tangent and exterior unit directions.
        // w,h are dimensions, m. lit selects warm emission.
        void Window(V p, V u, V f, float w, float h, bool lit)
        {
            V c = p + f * .048f; // Glazing centre, m.
            Panel(lit ? Lamp : Glass, c, u * (w * .5f), Y * (h * .5f), f);
            for (int i = -1; i <= 1; i += 2) // i is the frame side sign.
            {
                Solid(White, c + u * (i * (w * .5f + .036f)),
                      u * .046f, Y * (h * .5f + .085f), f * .053f);
                Solid(White, c + Y * (i * (h * .5f + .035f)),
                      u * (w * .5f + .079f), Y * .042f, f * .054f);
            }
            Panel(White, c + f * .018f, u * .021f, Y * (h * .5f), f);
            Panel(White, c + f * .021f, u * (w * .5f), Y * .022f, f);
            Solid(Wood, c - Y * (h * .5f + .112f),
                  u * (w * .5f + .12f), Y * .043f, f * .118f);
        }

        // p is an entrance foot, m. u,f are tangent and exterior unit directions.
        // colour is the door finish.
        void Door(V p, V u, V f, string colour)
        {
            V o = p + Y * 1.04f + f * .061f; // Door centre, m.
            Solid(colour, o, u * .51f, Y * 1.04f, f * .053f);
            for (int i = -1; i <= 1; i += 2) // i is a jamb sign.
                Solid(White, o + u * (.565f * i), u * .055f, Y * 1.1f, f * .064f);
            Solid(White, o + Y * 1.1f, u * .62f, Y * .061f, f * .067f);
            Panel(Glass, o + Y * .48f + f * .061f, u * .31f, Y * .29f, f);
            Solid(Iron, o - u * .37f - Y * .09f + f * .082f,
                  u * .047f, Y * .086f, f * .057f);
        }

        // p is floor centre, m. w,d are half-spans, m.
        // wall,rise are wall and roof heights, m. mat is the siding.
        // id selects the house arrangement. hut selects the survey station.
        void Building(V p, float w, float d, float wall, float rise,
                      string mat, int id, bool hut)
        {
            float over = hut ? .36f : .24f; // Eave extension, m.
            float edge = wall - rise * over / d; // Eave elevation, m.
            float ridge = wall + rise; // Ridge elevation, m.
            int floors = hut ? 1 : 2; // Occupied storeys.
            bool hip = !hut && id == 0; // Low hipped roof flag.
            float ridgeHalf = hip ? w * .41f : w + over; // Half-ridge length, m.
            Q(Wood, p - X * w - Z * d, p + X * w - Z * d,
              p + X * w + Z * d, p - X * w + Z * d, -Y);
            for (int sign = -1; sign <= 1; sign += 2) // sign selects opposing walls.
            {
                V f = Z * sign; // Long-wall exterior direction.
                V foot = p + f * d; // Wall foot, m.
                Panel(mat, foot + Y * (wall * .5f), X * w, Y * (wall * .5f), f);
                Solid(White, foot + Y * (wall - .08f), X * w, Y * .078f, f * .07f);
                Solid(Wood, foot + Y * .126f, X * w, Y * .117f, f * .076f);
                if (!hut)
                {
                    Panel(Wood, foot + Y * .324f + f * .012f, X * w, Y * .112f, f);
                    Panel(Wood, foot + Y * .515f + f * .013f,
                          X * (w * .74f), Y * .072f, f);
                }
                int bays = hut ? 3 : id == 2 ? 4 : 3; // Facade bays.
                for (int floor = 0; floor < floors; floor++) // floor is a storey.
                for (int i = 0; i < bays; i++) // i is a window bay.
                {
                    float at = 2 * w * ((i + .5f) / bays - .5f); // Bay centre, m.
                    float y = hut ? 1.74f : 1.49f + floor * 2.52f; // Glazing elevation, m.
                    bool entry = floor == 0 && sign < 0 && i == (hut ? 0 : 1);
                    // Front entrance flag.
                    if (entry) Door(foot + X * at, X, f, hut ? Iron : Red);
                    else
                    {
                        bool lit = sign < 0 && i == bays - 1 &&
                                   (hut || floor == id % 2 || (id == 3 && floor == 0));
                        // Occupied glazing selection.
                        V q = foot + X * at + Y * y; // Window centre, m.
                        Window(q, X, f, hut ? 1.33f : .87f, hut ? 1.21f : 1.13f, lit);
                        if (!hut && id == 2 && sign < 0 && i == 0 && floor == 1)
                        {
                            for (int j = -1; j <= 1; j++) // j is a nailed cover board.
                                Solid(Wood, q + f * .157f + Y * (.32f * j),
                                      X * .59f, Y * .137f, f * .041f);
                        }
                    }
                }
                V low = p + f * (d + over) + Y * edge; // Eave centre, m.
                V high = p + Y * ridge; // Ridge centre, m.
                V normal = Unit(Y + f * (rise / d), Y); // Exterior normal.
                if (hip)
                {
                    Q(Zinc, low - X * (w + over), low + X * (w + over),
                      high + X * ridgeHalf, high - X * ridgeHalf, normal);
                }
                else
                    Solid(Zinc, (low + high) * .5f - normal * .045f,
                          X * (w + over), (high - low) * .5f, normal * .054f);
                Beam(Iron, low - X * (w + over), low + X * (w + over), .121f, .13f);

                V end = X * sign; // Gable exterior direction.
                V centre = p + end * w; // End-wall foot, m.
                Panel(mat, centre + Y * (wall * .5f), Z * d, Y * (wall * .5f), end);
                if (!hut)
                    Panel(Wood, centre + Y * .276f + end * .012f,
                          Z * d, Y * .19f, end);
                V left = centre - Z * d + Y * wall, right = centre + Z * d + Y * wall;
                // Gable base corners, m.
                V apex = centre + Y * ridge; // Gable crest, m.
                if (hip)
                {
                    V a = p + end * (w + over) - Z * (d + over) + Y * edge;
                    V b = p + end * (w + over) + Z * (d + over) + Y * edge;
                    // Hipped eave corners, m.
                    V c = p + end * ridgeHalf + Y * ridge; // Hip ridge termination, m.
                    Tri(Zinc, a, b, c, end + Y);
                    Beam(Iron, a, b, .112f, .123f);
                    Beam(Iron, a, c, .084f, .091f);
                    Beam(Iron, b, c, .084f, .091f);
                }
                else Tri(mat, left, right, apex, end);
                for (int j = -1; j <= 1; j += 2) // j is a corner sign.
                {
                    V corner = centre + Z * (j * d); // Corner foot, m.
                    Box(White, corner + Y * (wall * .5f), .146f, wall, .146f);
                    if (!hip)
                        Beam(White, p + end * (w + over) + Z * (j * (d + over)) + Y * edge,
                             p + end * (w + over) + Y * ridge, .121f, .133f);
                }
                if (hut)
                    Window(centre + Y * 1.68f, Z, end, 1.18f, 1.07f, sign > 0);
                else
                {
                    for (int floor = 0; floor < 2; floor++) // floor is an end-wall storey.
                    for (int i = -1; i <= 1; i += 2) // i is a window-column sign.
                        Window(centre + Z * (i * d * .46f) + Y * (1.49f + 2.52f * floor),
                               Z, end, .81f, 1.09f, false);
                }
            }
            Beam(Iron, p - X * ridgeHalf + Y * ridge,
                 p + X * ridgeHalf + Y * ridge, .152f, .148f);
            if (hut)
            {
                V flue = p - X * (w * .59f) + Z * .64f + Y * (ridge - .42f);
                // Stove flue base, m.
                Drum(Iron, flue, .144f, .144f, 1.28f, 8);
                Drum(Zinc, flue + Y * 1.26f, .223f, .16f, .12f, 8);
            }
            else
            {
                V flue = p + X * (w * (id % 2 == 0 ? -.52f : .43f)) +
                         Z * (.42f + .11f * (id % 3)) + Y * (ridge - .41f);
                // Chimney penetration point, m.
                Box(Brick, flue + Y * .82f, .59f, 1.77f, .54f);
                Box(Brick, flue + Y * 1.72f, .72f, .15f, .67f);
                Box(Iron, flue + Y * 1.806f, .39f, .037f, .31f);
                if (id == 4)
                    Rod(Iron, flue + Y * 1.79f, flue + Y * 2.62f + X * .24f,
                        .098f, .086f, 7);
            }
        }

        // p is an amber light mounting point, m. f is its horizontal arm direction.
        void YardLamp(V p, V f)
        {
            Drum(Iron, p, .126f, .067f, 5.23f, 7);
            Drum(Iron, p, .23f, .18f, .27f, 7);
            V q = p + Y * 5.16f + f * .91f; // Shade suspension point, m.
            Beam(Iron, p + Y * 5.16f, q, .088f, .091f);
            Beam(Iron, p + Y * 4.53f, q - f * .17f, .051f, .049f);
            Drum(Iron, q - Y * .21f, .354f, .136f, .21f, 8);
            Drum(Lamp, q - Y * .438f, .228f, .257f, .23f, 8);
            Drum(Iron, q - Y * .471f, .249f, .249f, .034f, 8);
        }

        // p is a deck attachment point, m.
        void Bollard(V p)
        {
            Box(Iron, p + Y * .057f, .68f, .114f, .62f);
            Drum(Iron, p + Y * .105f, .181f, .153f, .44f, 10);
            Drum(Iron, p + Y * .533f, .259f, .259f, .086f, 10);
            Rod(Iron, p - Z * .32f + Y * .433f, p + Z * .32f + Y * .433f,
                .073f, .073f, 7);
        }

        // p is a paired frame centre, m. f points away from the pontoon.
        void Guide(V p, V f)
        {
            V t = V.Cross(Y, f); // Along-deck direction.
            group = "Shore";
            for (int i = -1; i <= 1; i += 2) // i selects a steel leg.
            {
                V q = p + t * (i * 1.41f); // Guide axis, m.
                Pile(q, 14.6f, .17f, V.Zero, Iron, 8, true);
            }
            Beam(Iron, p - t * 1.58f + Y * 14.47f,
                 p + t * 1.58f + Y * 14.47f, .234f, .26f);
            group = "Station";
            for (int i = -1; i <= 1; i += 2) // i selects a sliding collar.
            {
                V q = p + t * (i * 1.41f); // Collar axis, m.
                V c = q + Y * .323f; // Upper collar centre, m.
                Ring(Iron, c, X, Z, .215f, .035f, 9, 4);
                Ring(Iron, c - Y * .31f, X, Z, .215f, .035f, 9, 4);
                for (int j = -1; j <= 1; j += 2) // j selects a collar side.
                {
                    V a = c + t * (.208f * j); // Collar side, m.
                    Beam(Iron, a + Y * .06f, a - Y * .37f, .061f, .062f);
                    Beam(Iron, a - Y * .11f, a - f * .57f - Y * .11f, .105f, .105f);
                }
            }
        }

        // index selects a charted pier or quay rectangle.
        void Pontoon(int index)
        {
            V[] edge = SoundingWater.Land[index]; // Charted rectangle, m.
            V a = edge[0], c = edge[2]; // Southwest and northeast corners, m.
            V m = (a + c) * .5f; // Floating centre, m.
            float w = c.X - a.X, d = c.Z - a.Z; // Rectangle spans, m.
            bool pier = index == 2; // Berthing structure flag.
            group = "Station";
            Box(Plank, m + Y * (Deck - .105f), w, .21f, d);
            V hull = m - X * (pier ? .146f : 0); // Hull plan centre, m.
            float hullWidth = w - (pier ? .63f : .34f); // Hull width, m.
            Box(Iron, hull - Y * .23f, hullWidth, 1.34f, d - .32f);
            Box(Mud, hull - Y * .37f, hullWidth + .033f, .91f, d - .29f);
            int count = pier ? 8 : 6; // Compartment count.
            for (int i = 0; i < count; i++) // i is a transverse stiffener.
            {
                float x = (i + .5f) / count * (w - 1) - (w - 1) * .5f;
                // Longitudinal location, m.
                Box(Wood, m + X * x + Y * .337f, .23f, .217f, d - .04f);
            }
            for (int sign = -1; sign <= 1; sign += 2) // sign selects a long side.
            {
                V f = Z * sign; // Outboard direction.
                Box(Wood, m + f * (d * .5f - .139f) + Y * .218f,
                    w - .13f, .434f, .247f);
                int frames = pier ? 2 : 1; // Guide frames per side.
                for (int i = 0; i < frames; i++) // i is a guide-frame station.
                {
                    float u = (i + .5f) / frames - .5f; // Relative deck coordinate.
                    V p = m + X * (u * (w - 5)) + f * (d * .5f + .244f);
                    // Frame centre, m.
                    Guide(p, f);
                }
            }
            if (pier)
            {
                for (int i = 0; i < 3; i++) // i is an east-face bollard.
                    Bollard(P(212.76f, 287.8f + 12.2f * i) + Y * Deck);
                for (int i = 0; i < 6; i++) // i is a hanging tyre.
                {
                    V p = P(213.49f, 285.57f + i * 5.75f) - Y * .063f;
                    // Recessed tyre centre, m.
                    Ring(Rubber, p, Y, Z, .441f, .132f, 14, 6);
                    for (int j = -1; j <= 1; j += 2) // j is a suspension line.
                        Beam(Rope, p + Y * .39f + Z * (.17f * j),
                             p - X * .31f + Y * .572f + Z * (.24f * j), .043f, .043f);
                }
                YardLamp(P(143, 284.4f) + Y * Deck, Z);
                YardLamp(P(175, 315.6f) + Y * Deck, -Z);
                YardLamp(P(206.4f, 284.4f) + Y * Deck, Z);
            }
        }

        // p is the survey mast base, m.
        void SurveyMast(V p)
        {
            const int levels = 8; // Braced lift count.
            const float height = 15.5f; // Crossbar elevation above deck, m.
            V[] feet = new V[4], tops = new V[4]; // Leg endpoints, m.
            for (int i = 0; i < 4; i++) // i is a mast leg.
            {
                V f = Rad(PI * .25f + i * PI * .5f); // Diagonal unit direction.
                feet[i] = p + f * .89f;
                tops[i] = p + f * .248f + Y * height;
                Rod(Iron, feet[i], tops[i], .104f, .069f, 6);
                Box(Iron, feet[i] + Y * .075f, .41f, .15f, .41f);
            }
            for (int j = 0; j < levels; j++) // j is a mast lift.
            for (int i = 0; i < 4; i++) // i is a lattice face.
            {
                int k = (i + 1) % 4; // Next leg.
                float u = (float)j / levels, v = (float)(j + 1) / levels;
                // Lift fractions.
                V a = V.Lerp(feet[i], tops[i], u), b = V.Lerp(feet[k], tops[k], u);
                // Lower corners, m.
                V c = V.Lerp(feet[k], tops[k], v), d = V.Lerp(feet[i], tops[i], v);
                // Upper corners, m.
                Beam(Iron, a, b, .085f, .085f);
                Beam(Iron, a, c, .055f, .055f);
                Beam(Iron, b, d, .055f, .055f);
            }
            V bar = p + Y * height; // Crossbar centre, m.
            Beam(Iron, bar - X * 3.25f, bar + X * 3.25f, .197f, .217f);
            for (int i = 0; i < 4; i++) // i is a blue survey lamp.
            {
                V q = bar + X * ((i - 1.5f) * 1.91f); // Lamp mounting point, m.
                Drum(Iron, q, .108f, .108f, .237f, 6);
                Drum(BlueLamp, q + Y * .23f, .225f, .204f, .291f, 8);
                Drum(Iron, q + Y * .52f, .231f, .231f, .032f, 8);
            }
            for (int i = -1; i <= 1; i += 2) // i selects a guy-wire side.
            {
                V q = p + X * (i * 4.59f) + Z * 1.31f; // Deck fastening, m.
                Rod(Iron, p + Y * 11.6f, q, .026f, .026f, 4, false);
                Box(Iron, q + Y * .068f, .31f, .136f, .32f);
            }
        }

        // p is the winch mounting point, m.
        void Winch(V p)
        {
            Box(Iron, p + Y * .115f, 2.41f, .23f, 1.41f);
            V axle = p + Y * .84f; // Drum axis centre, m.
            for (int i = -1; i <= 1; i += 2) // i selects a drum end.
            {
                V q = axle + X * (.804f * i); // Bearing centre, m.
                Box(Iron, q - Y * .302f, .166f, 1.09f, .99f);
                Rod(Iron, q - X * .061f, q + X * .061f, .602f, .602f, 12);
            }
            Rod(Rope, axle - X * .741f, axle + X * .741f, .433f, .433f, 14);
            Rod(Iron, axle + X * .88f, axle + X * 1.27f, .29f, .23f, 9);
            Box(Green, p + X * 1.15f + Y * .48f, .63f, .65f, .67f);
            Beam(Iron, p + X * 1.14f + Y * .79f, p + X * 1.19f + Y * 1.24f,
                 .054f, .054f);
        }

        // p is a crate foot, m. id selects dimensions and finish.
        void Crate(V p, int id)
        {
            float w = 1.05f + .48f * H(id, 760); // Width, m.
            float d = .84f + .28f * H(id, 761); // Depth, m.
            float h = .76f + .39f * H(id, 762); // Height, m.
            Box(id % 3 == 0 ? Green : Wood, p + Y * (.5f * h), w, h, d);
            for (int i = -1; i <= 1; i += 2) // i selects a crate band.
            {
                V q = p + X * (i * w * .343f); // Band foot, m.
                Box(Iron, q + Y * (h + .014f), .055f, .032f, d + .047f);
                Box(Iron, q + Y * (h * .5f) - Z * (.5f * d + .017f), .055f, h, .032f);
                Box(Iron, q + Y * (h * .5f) + Z * (.5f * d + .017f), .055f, h, .032f);
            }
            Box(White, p + Y * (.63f * h) - Z * (.5f * d + .021f), .31f, .193f, .025f);
        }

        // Additional west-end pier equipment stays clear of the berthing lane.
        void PierGear()
        {
            for (int stack = 0; stack < 2; stack++) // stack is an equipment pile.
            for (int i = 0; i < 4; i++) // i is a bottom-tier case.
            {
                int id = 1220 + stack * 10 + i; // Equipment identity.
                V p = P(149.1f + stack * 13.7f + (i % 2) * 1.71f,
                        287.41f + (i / 2) * 1.39f) + Y * Deck;
                // Crate support, m.
                Crate(p, id);
                if (i != 3)
                    Crate(p + Y * (.79f + .39f * H(id, 762)), id + 31);
            }
            V coil = P(173.7f, 287.29f) + Y * (Deck + .061f); // Rope coil axis, m.
            for (int i = 0; i < 4; i++) // i is a rope turn.
                Ring(Rope, coil, X, Z, .39f + .113f * i, .054f, 14, 4);

            V p0 = P(135.11f, 310.71f) + Y * Deck; // Crane pedestal foot, m.
            V pivot = p0 + Y * 3.23f; // Crane slew bearing, m.
            V tip = pivot + X * 4.83f + Y * 2.18f; // Jib termination, m.
            Box(Iron, p0 + Y * .13f, 1.24f, .26f, 1.21f);
            Drum(Iron, p0 + Y * .24f, .39f, .27f, 3.04f, 9);
            Beam(Ochre, pivot, tip, .291f, .34f);
            Beam(Iron, pivot + Y * .88f, tip, .067f, .067f);
            Beam(Iron, pivot - Y * .11f, pivot + Y * .91f, .14f, .17f);
            Beam(Iron, pivot - Y * .92f, V.Lerp(pivot, tip, .49f), .116f, .128f);
            Rod(Iron, tip - Z * .17f, tip + Z * .17f, .174f, .174f, 8);
            Rod(Rope, tip, tip - Y * 2.37f, .028f, .028f, 4, false);
            Ring(Iron, tip - Y * 2.46f, X, Y, .146f, .036f, 9, 4);
        }

        // The two pontoons share an independently moving station transform.
        void Station()
        {
            Pontoon(2);
            Pontoon(3);
            group = "Station";
            Building(P(163.2f, 339.3f) + Y * Deck, 4.5f, 3, 3.41f, 1.02f, Zinc, 0, true);
            SurveyMast(P(175.7f, 340.4f) + Y * Deck);
            Winch(P(181.42f, 330.17f) + Y * Deck);
            for (int i = 0; i < 7; i++) // i is an equipment crate.
            {
                V p = P(153.4f + (i % 4) * 1.83f, 329.25f + (i / 4) * 1.54f);
                // Crate seat, m.
                int id = i + 811; // Crate variation key.
                Crate(p + Y * Deck, id);
                if (i == 1 || i == 5)
                    Crate(p + Y * (Deck + .79f + .39f * H(id, 762)), id + 31);
            }
            for (int i = 0; i < 3; i++) // i is a cable coil.
            {
                V p = P(172.3f + i * 1.67f, 330.31f) + Y * (Deck + .046f);
                // Coil axis point, m.
                for (int j = 0; j < 3; j++) // j is a concentric turn.
                    Ring(Rope, p, X, Z, .242f + j * .088f, .042f, 13, 4);
            }
            V drum = P(165.2f, 330.17f) + Y * (Deck + .61f); // Spare cable drum, m.
            Rod(Rope, drum - X * .52f, drum + X * .52f, .42f, .42f, 12);
            for (int i = -1; i <= 1; i += 2) // i selects a drum flange.
                Rod(Wood, drum + X * (.53f * i), drum + X * (.61f * i), .61f, .61f, 12);
            for (int i = 0; i < 12; i++) // i is a rear railing post.
            {
                V p = P(150.4f + i * 3.2f, 349.62f) + Y * Deck;
                // Handrail attachment, m.
                Box(Iron, p + Y * .54f, .081f, 1.08f, .081f);
                if (i < 11)
                {
                    Beam(Iron, p + Y * 1.07f, p + X * 3.2f + Y * 1.07f, .077f, .077f);
                    Beam(Iron, p + Y * .55f, p + X * 3.2f + Y * .55f, .055f, .055f);
                }
            }
            PierGear();
        }

        // Fixed timber approach and its independently articulated ramp.
        void Trestle()
        {
            group = "Shore";
            V[] land = SoundingWater.Land[4]; // Chart rectangle, m.
            float south = SoundingWater.EN(land[0]).Z; // South chart northing, m.
            float north = SoundingWater.EN(land[2]).Z; // North chart northing, m.
            const float top = 14; // Walking elevation, m.
            const int bays = 24; // Timber span count.
            float span = (north - south) / bays; // Span length, m.
            for (int i = 0; i < bays; i++) // i is an approach span.
            {
                float z = south + (i + .5f) * span; // Span midpoint northing, m.
                Box(Plank, P(144, z) + Y * (top - .14f), 8, .28f, span);
                for (int j = -1; j <= 1; j += 2) // j selects a longitudinal beam.
                {
                    float x = 144 + j * 3.13f; // Beam easting, m.
                    Box(Wood, P(x, z) + Y * 13.41f, .47f, .61f, span);
                    Box(Wood, P(144 + j * 3.79f, z) + Y * 15.08f, .112f, .119f, span);
                    Box(Wood, P(144 + j * 3.79f, z) + Y * 14.57f, .095f, .091f, span);
                }
                if ((i & 1) == 0) YardLamp(P(140.69f, z) + Y * top, X);
            }
            for (int i = 0; i <= bays; i++) // i is a pile bent.
            {
                float n = south + i * span; // Bent northing, m.
                n = Max(south + .34f, Min(north - .34f, n));
                V a = P(140.88f, n), b = P(147.12f, n); // Pile axes, m.
                Pile(a, 13.43f, .264f, X * .16f, Wood, 7);
                Pile(b, 13.43f, .264f, -X * .16f, Wood, 7);
                Box(Wood, P(144, n) + Y * 13.19f, 7.82f, .39f, .48f);
                TidalBrace(a + Y * .59f + Z * .13f, b + Y * 12.89f + Z * .13f, .217f);
                TidalBrace(b + Y * .59f - Z * .13f, a + Y * 12.89f - Z * .13f, .217f);
                for (int side = -1; side <= 1; side += 2) // side selects railing.
                {
                    V post = P(144 + 3.79f * side, n); // Railing axis, m.
                    Box(Wood, post + Y * 14.57f, .143f, 1.14f, .143f);
                }
                if (i == bays) continue;
                float next = Min(north - .34f, south + (i + 1) * span);
                // Following bent northing, m.
                V l = P(147.12f, n), r = P(147.12f, next); // Longitudinal brace feet, m.
                TidalBrace(l + Y * 1.21f, r + Y * 12.86f, .199f);
                TidalBrace(r + Y * 1.21f - X * .23f, l + Y * 12.86f - X * .23f, .199f);
            }

            group = "Gangway";
            V high = P(144, 350) + Y * 14; // Unchanged upper hinge centre, m.
            V low = P(144, 331.25f) + Y * Deck; // Unchanged rolling foot, m.
            V along = Unit(high - low, Z); // Uphill unit direction.
            V normal = Unit(V.Cross(along, X), Y); // Walking surface normal.
            float length = V.Distance(high, low); // Unchanged ramp length, m.
            Solid(Plank, (high + low) * .5f - normal * .095f,
                  X * 1.63f, along * (length * .5f), normal * .095f);
            for (int side = -1; side <= 1; side += 2) // side selects a ramp truss.
            {
                V offset = X * (1.57f * side); // Truss offset, m.
                V a = low + offset, b = high + offset; // Truss ends, m.
                Beam(Iron, a - Y * .26f, b - Y * .26f, .18f, .25f);
                Beam(Iron, a + Y * 1.16f, b + Y * 1.16f, .09f, .11f);
                for (int i = 0; i < 12; i++) // i is a truss interval.
                {
                    V l = V.Lerp(a, b, i / 12f), r = V.Lerp(a, b, (i + 1) / 12f);
                    // Brace roots, m.
                    Beam(Iron, l - Y * .17f, l + Y * 1.16f, .074f, .074f);
                    Beam(Iron, l + Y * (i % 2 == 0 ? .11f : 1.06f),
                         r + Y * (i % 2 == 0 ? 1.06f : .11f), .056f, .056f);
                }
            }
            Rod(Iron, high - X * 1.91f, high + X * 1.91f, .147f, .147f, 9);
            Rod(Rubber, low - X * 1.73f + Y * .125f, low + X * 1.73f + Y * .125f,
                .125f, .125f, 9);
            group = "Shore";
        }

        // a,b are cable ends, m. sag is midspan drop, m. r is radius, m.
        // n is the segment count. s is the finish.
        void Cable(V a, V b, float sag, float r, int n, string s)
        {
            V previous = a; // Previous cable point, m.
            for (int i = 1; i <= n; i++) // i is the next cable station.
            {
                float t = (float)i / n; // Span fraction.
                V p = V.Lerp(a, b, t) - Y * (4 * sag * t * (1 - t)); // Cable point, m.
                Rod(s, previous, p, r, r, 4, false);
                previous = p;
            }
        }

        // mark is a charted house. id is its independent group index.
        void House(SoundingWater.Mark mark, int id)
        {
            string[] finishes = { White, Ochre, Green, Red, White }; // Siding finishes.
            float[] angles = { .19f, -.41f, .72f, -.17f, .48f }; // Yaw angles, radians.
            float[] widths = { 3.62f, 3.86f, 4.03f, 3.47f, 3.78f }; // Half-lengths, m.
            float[] depths = { 3.02f, 2.83f, 3.19f, 3.32f, 2.94f }; // Half-depths, m.
            float[] rises = { 1.04f, 1.65f, 1.82f, 1.43f, 1.13f }; // Roof rises, m.
            group = "House" + id;
            origin = mark.Point;
            V forward = Rad(angles[id]); // Nominal northward axis.
            V right = V.Cross(Y, forward); // Nominal eastward axis.
            float roll = .031f + .008f * H(id, 800); // Across-raft grade, m/m.
            float pitch = (id % 2 == 0 ? 1 : -1) * (.037f + .009f * H(id, 801));
            // Fore-and-aft grade, m/m.
            ex = Unit(right - Y * roll, X);
            ez = Unit(forward + Y * pitch, Z);
            ey = Unit(V.Cross(ez, ex), Y);
            ez = Unit(V.Cross(ex, ey), Z);
            local = true;
            float w = widths[id], d = depths[id]; // House half-spans, m.
            float raft = 5.08f + .19f * H(id, 802); // Raft half-length, m.
            float width = 4.25f + .13f * H(id, 803); // Raft half-width, m.
            for (int i = 0; i < 13; i++) // i is a lower raft log.
            {
                float z = (i - 6) * (width / 6); // Log offset, m.
                float r = .274f + .051f * H(id, i + 805); // Log radius, m.
                float x = raft - .32f * H(id, i + 825); // Half-length, m.
                Rod(Wood, new V(-x, -.198f, z), new V(x, -.198f, z), r, r * .91f, 6);
            }
            for (int i = 0; i < 11; i++) // i is a crossed upper raft log.
            {
                float x = (i - 5) * .941f; // Log position, m.
                float r = .253f + .064f * H(id, i + 838); // Upper log radius, m.
                Rod(Wood, new V(x, .298f, -width), new V(x, .298f, width),
                    r, r * .94f, 6);
            }
            for (int i = -1; i <= 1; i += 2) // i selects a buoyancy barrel row.
            {
                float z = i * (width + .29f); // Barrel axis offset, m.
                for (int j = 0; j < 5; j++) // j is a flotation barrel.
                {
                    float x = (j - 2) * 1.93f; // Barrel location, m.
                    V p = new V(x, -.013f, z); // Barrel centre, m.
                    Rod(Iron, p - X * .614f, p + X * .614f, .384f, .384f, 9);
                    for (int k = -1; k <= 1; k += 2) // k selects a barrel hoop.
                        Ring(Rubber, p + X * (.39f * k), Y, Z, .389f, .031f, 8, 3);
                    Beam(Rope, p - X * .51f + Y * .31f - Z * (.31f * i),
                         p + X * .51f + Y * .31f + Z * (.21f * i), .047f, .047f);
                }
                Box(Wood, new V(i * 3.59f, .457f, 0), .286f, .252f, width * 2 + .63f);
            }
            Box(Plank, new V(0, .637f, 0), 2 * w + .57f, .185f, 2 * d + .68f);
            float wall = 5.09f + .19f * H(id, 844); // Two-storey wall height, m.
            Building(Y * .7295f, w, d, wall, rises[id], finishes[id], id, false);
            for (int sign = -1; sign <= 1; sign += 2) // sign selects a towing leg.
            {
                V a = new V(sign * 3.78f, .41f, -width + .1f); // Bridle anchor, m.
                V b = new V(0, -.03f, -7.22f); // Towing eye, m.
                Cable(a, b, .34f, .043f, 7, Rope);
                V q = new V(sign * 4.73f, .21f, width - .21f); // Chain fastening, m.
                for (int j = 0; j < 8; j++) // j is an individual chain link.
                {
                    V c = q + Z * (.081f * j) - Y * (.122f * j); // Link centre, m.
                    V h = j % 2 == 0 ? X : Z; // Alternating link plane.
                    Ring(Iron, c, Y, h, .084f, .019f, 6, 3);
                }
            }
            Ring(Iron, new V(0, -.03f, -7.22f), X, Z, .141f, .032f, 8, 4);
            local = false;
            group = "Shore";
        }

        // e is chart easting, m. inward is the terrace coordinate, m.
        // y is elevation, m. The chart miters match the terrain's inner guides.
        static V OldPoint(float e, float inward, float y)
        {
            V[] polygon = SoundingWater.Land[0]; // Original chart polygon, m.
            int i = e <= 560 ? 14 : 15; // Village shore edge.
            V a = polygon[i], b = polygon[i + 1]; // Bank endpoints, m.
            V before = Unit(a - polygon[i - 1], X); // Incoming tangent.
            V along = Unit(b - a, X); // Bank tangent.
            V after = Unit(polygon[i + 2] - b, X); // Following tangent.
            V ia = (V.Cross(before, Y) + V.Cross(along, Y)) /
                   Max(.32f, 1 + V.Dot(before, along)); // Left miter.
            V ib = (V.Cross(along, Y) + V.Cross(after, Y)) /
                   Max(.32f, 1 + V.Dot(along, after)); // Right miter.
            float t = (e - SoundingWater.EN(a).X) /
                      (SoundingWater.EN(b).X - SoundingWater.EN(a).X);
            // Fraction of the village frontage.
            return V.Lerp(a, b, t) + V.Lerp(ia, ib, t) * inward + Y * y;
        }

        // d is the village inland coordinate, m. Result is the approximate grade, m.
        static float OldGrade(float d) =>
            d < 10.1f ? 12.7f * Sat((d - .36f) / 9.74f) :
                        L(12.7f, 15, Sat((d - 10.1f) / 12.8f));

        // An empty timber frame, foundation rows and a descending launch slip.
        void OldHarbor()
        {
            group = "Shore";
            float[] sites = { 444, 469, 497, 527, 582 }; // Foundation centre eastings, m.
            for (int i = 0; i < sites.Length; i++) // i is a vanished building footprint.
            {
                float e = sites[i]; // Foundation easting, m.
                V[,] tops = new V[2, 4]; // Remaining sill contacts, m.
                for (int row = 0; row < 2; row++) // row is a sill line.
                for (int j = 0; j < 4; j++) // j is a surviving support.
                {
                    int seed = i * 19 + row * 5 + j; // Post variation identity.
                    float x = e + (j - 1.5f) * 2.48f; // Chart easting, m.
                    float d = 11.38f + row * 5.16f; // Terrace setback, m.
                    float ground = OldGrade(d); // Ground elevation, m.
                    float h = i == 2 ? 15.27f : ground + 1.62f + 1.16f * H(seed, 850);
                    // Broken post head elevation, m.
                    V a = OldPoint(x, d, ground - .59f); // Buried post base, m.
                    V b = OldPoint(x, d, h) + X * (.16f * R(seed, 851)) +
                          Z * (.17f * R(seed, 852)); // Leaning head, m.
                    tops[row, j] = b;
                    Rod(Wood, a, b, .188f, .162f, 6);
                    if (seed % 3 == 0)
                        Box(Iron, b + Y * .057f, .061f, .138f, .057f);
                }

                if (i == 2)
                {
                    for (int row = 0; row < 2; row++) // row selects a sill.
                        Beam(Wood, tops[row, 0], tops[row, 3], .29f, .31f);
                    for (int j = 0; j < 4; j++) // j is a remaining floor beam.
                        Beam(Wood, tops[0, j] + Y * .13f,
                             tops[1, j] + Y * .13f, .218f, .241f);
                    for (int end = 0; end < 2; end++) // end selects a surviving bent.
                    {
                        int j = end == 0 ? 0 : 3; // Corner index.
                        V a = tops[0, j], b = tops[1, j]; // Lower frame corners, m.
                        V l = a + Y * 3.91f, r = b + Y * 3.91f; // Wall plate ends, m.
                        V ridge = (l + r) * .5f + Y * 1.49f; // Rafter peak, m.
                        Beam(Wood, a, l, .27f, .28f);
                        Beam(Wood, b, r, .27f, .28f);
                        Beam(Wood, l, r, .21f, .24f);
                        Beam(Wood, l, ridge, .19f, .22f);
                        Beam(Wood, r, ridge, .19f, .22f);
                        Beam(Wood, a + Y * 2.29f, V.Lerp(l, r, .26f), .14f, .17f);
                    }
                    for (int row = 0; row < 2; row++) // row selects a long wall plate.
                        Beam(Wood, tops[row, 0] + Y * 3.91f,
                             tops[row, 3] + Y * 3.91f, .23f, .26f);
                }

                V t = Unit(OldPoint(e + 1, 11, 0) - OldPoint(e, 11, 0), X);
                // Along-bank direction.
                const int steps = 22; // Remaining tread count.
                V first = V.Zero, last = V.Zero; // Stringer endpoints, m.
                for (int j = 0; j < steps; j++) // j is a descending tread.
                {
                    float u = j / (steps - 1f); // Stair progression.
                    float d = L(10.61f, 4.72f, u); // Bank setback, m.
                    float h = L(13.12f, 7.12f, u); // Tread elevation, m.
                    V p = OldPoint(e, d, h); // Tread centre, m.
                    V f = Unit(Flat(OldPoint(e, d - .21f, 0) - OldPoint(e, d, 0)), -Z);
                    // Descending plan direction.
                    Solid(Band(h, Wood), p, t * .98f, Y * .064f, f * .17f);
                    if (j == 0) first = p;
                    if (j == steps - 1) last = p;
                }
                for (int j = -1; j <= 1; j += 2) // j selects a visible stair side.
                    TidalBrace(first + t * (.83f * j) - Y * .19f,
                               last + t * (.83f * j) - Y * .19f, .217f);
            }

            V left = OldPoint(601, 1.23f, OldGrade(1.23f) + .46f);
            V right = OldPoint(606, 1.23f, OldGrade(1.23f) + .33f);
            // Lower slipway ends, m.
            V a1 = OldPoint(601, 10.17f, 13.23f), b1 = OldPoint(606, 10.17f, 13.06f);
            // Upper slipway ends, m.
            TidalBrace(left, a1, .31f);
            TidalBrace(right, b1, .31f);
            for (int i = 0; i <= 19; i++) // i is a slipway sleeper.
            {
                if (i == 3 || i == 4 || i == 12 || i == 15) continue;
                float t = i / 19f; // Slipway fraction.
                TidalBrace(V.Lerp(left, a1, t), V.Lerp(right, b1, t), .224f);
            }
            for (int i = 0; i < 6; i++) // i is a remaining mooring post.
            {
                float e = 435 + 31.7f * i; // Chart easting, m.
                float d = 5.37f + 3.13f * H(i, 860); // Bank coordinate, m.
                Pile(OldPoint(e, d, 0), 12.81f + .97f * H(i, 861),
                     .236f, X * (.29f * R(i, 862)), Wood, 6);
            }
        }

        // a,b are thread ends, m. f is the outward direction.
        // width is physical thread width, m.
        void Yarn(V a, V b, V f, float width)
        {
            V w = Unit(V.Cross(b - a, f), Y) * (.5f * width); // Thread half-width, m.
            Q(Rope, a - w, a + w, b + w, b - w, f);
            Q(Rope, a - w, a + w, b + w, b - w, -f);
        }

        // mark is a charted weir. id selects orientation and variation.
        void Weir(SoundingWater.Mark mark, int id)
        {
            const int n = 37; // Stake count.
            float gap = .39f + .081f * id; // Entrance angular width, radians.
            float start = 1.34f + id * 2.21f; // Entrance orientation, radians.
            int seed = 24000 + id * 200; // Stable weir identity.
            V[] foot = new V[n], head = new V[n]; // Stake endpoints, m.
            float[] weights = new float[n - 1]; // Natural spacing weights, m.
            float sum = 0; // Weight sum, m.
            for (int i = 0; i < n - 1; i++) // i is a spacing interval.
            {
                weights[i] = 1.08f + 4.79f * H(seed, i + 900);
                sum += weights[i];
            }
            float cursor = 0; // Accumulated spacing weight, m.
            for (int i = 0; i < n; i++) // i is a weir stake.
            {
                float angle = start + gap * .5f + (Tau - gap) * cursor / sum;
                // Stake plan bearing, radians.
                V f = Rad(angle), t = V.Cross(Y, f); // Local radial and tangent units.
                float r = mark.Radius - .74f - .71f * H(seed, i + 941); // Foot radius, m.
                V p = mark.Point + f * r; // Stake position, m.
                float h = 9.13f + 5.83f * H(seed, i + 981); // Uneven top height, m.
                float lean = Tan((1.4f + 6.49f * H(seed, i + 1021)) * PI / 180) *
                             (h - Bottom); // Horizontal head displacement, m.
                V direction = Unit(t * R(seed, i + 1061) -
                                   f * (.16f + .84f * H(seed, i + 1101)), -f);
                // Inward-biased lean direction.
                V q = Confine(mark.Point, p + direction * lean + Y * h,
                              mark.Radius - .17f); // Confined head, m.
                foot[i] = p + Y * Bottom;
                head[i] = q;
                Pile(p, h, .071f + .037f * H(seed, i + 1141), Flat(q - p), Wood, 5);
                if (i < n - 1) cursor += weights[i];
            }

            // i is a stake index. y is attachment elevation, m.
            V On(int i, float y) => AtHeight(foot[i], head[i], Min(head[i].Y - .1f, y));

            for (int i = 0; i < n - 1; i++) // i is a closed span.
            {
                int j = i + 1; // Following stake.
                float h = Min(Min(head[i].Y, head[j].Y) - .31f,
                              9.43f + .51f * R(seed, i + 1190));
                // Rail attachment elevation, m.
                V a = On(i, h), b = On(j, h - .21f * H(seed, i + 1230));
                // Uneven upper rail ends, m.
                V f = Unit(Flat((a + b) * .5f - mark.Point), X);
                // Local outward direction.
                Rod(Wet, a, b, .056f, .048f, 5, false);
                if (H(seed, i + 1270) > .37f)
                {
                    float y = 5.17f + 1.67f * H(seed, i + 1310);
                    // Broken second-rail elevation, m.
                    Rod(Weed, On(i, y), On(j, y + .21f * R(seed, i + 1350)),
                        .046f, .039f, 4, false);
                }
                if (H(seed, i + 1390) < .27f) continue;
                float sag = .66f + 1.23f * H(seed, i + 1430); // Headrope sag, m.

                // t is horizontal span fraction. v is vertical mesh fraction.
                V Net(float t, float v)
                {
                    float bow = 4 * t * (1 - t); // Sag weight.
                    float y = L(2.08f, h, v) - sag * bow * (.03f + .97f * v);
                    // Mesh elevation, m.
                    return V.Lerp(On(i, y), On(j, y), t) - f * (.34f * bow * Sin(PI * v));
                }

                int columns = V.Distance(a, b) > 3.4f ? 3 : 2; // Mesh divisions.
                const int rows = 3; // Vertical mesh intervals.
                for (int k = 0; k < columns; k++) // k is a mesh column.
                {
                    float x = (float)k / columns, y = (float)(k + 1) / columns;
                    // Column bounds, fractions.
                    Yarn(Net(x, 1), Net(y, 1), f, .034f);
                    Yarn(Net(x, 0), Net(y, 0), f, .024f);
                    for (int row = 0; row < rows; row++) // row is a net row.
                    {
                        float low = (float)row / rows, high = (float)(row + 1) / rows;
                        // Vertical mesh bounds, fractions.
                        Yarn(Net(x, low), Net(y, high), f, .011f);
                        Yarn(Net(y, low), Net(x, high), f, .011f);
                    }
                }
            }
        }

        // jobs is a candidate list. number is the requested population.
        // clustered selects gap groups. weed selects lower-cost vegetation mounds.
        void Distribute(List<Fall> jobs, int number, bool clustered, bool weed)
        {
            int available = 0; // Eligible candidate count.
            for (int i = 0; i < jobs.Count; i++) // i is a candidate.
                if (jobs[i].Cluster == clustered) available++;
            if (number <= 0 || available == 0) return;
            float rate = Min(1, (float)number / available); // Selection fraction.
            float carry = .43f; // Deterministic allocation accumulator.
            for (int i = 0; i < jobs.Count; i++) // i is a candidate seat.
            {
                Fall job = jobs[i]; // Rooted block specification.
                if (job.Cluster != clustered) continue;
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + (weed ? 42 : 512) > Target) break;
                Boulder(job, weed);
            }
        }

        // Grouped falls use actual neighbouring grid contacts.
        void GapFalls()
        {
            int groups = 0; // Completed rockfall group count.
            int last = -100; // Previous group candidate index.
            for (int i = 0; i < falls.Count && groups < 10; i++) // i is a group anchor.
            {
                Fall root = falls[i]; // Gap-mouth anchor.
                if (!root.Cluster || i - last < 17 || H(root.Seed, 1501) > .19f) continue;
                int n = 3 + (int)(3 * H(root.Seed, 1502)); // Group size.
                int emitted = 0; // Completed members.
                for (int j = 0; j < n; j++) // j is a group member.
                {
                    int k = i + (j % 2 == 0 ? j / 2 : -(j + 1) / 2);
                    // Nearby actual slope contact index.
                    if (k < 0 || k >= falls.Count) continue;
                    Fall q = falls[k]; // Adjacent rooted candidate.
                    if (V.DistanceSquared(root.Root, q.Root) > 11 * 11) continue;
                    if (triangles + 512 > Target) return;
                    Boulder(q, false);
                    emitted++;
                }
                if (emitted > 0)
                {
                    last = i;
                    groups++;
                }
            }
        }

        // Allocate full trees and embedded fragments without cutting any object open.
        void Detail()
        {
            int available = Math.Max(0, Target - triangles); // Remaining triangle capacity.
            int count = Math.Min(forest.Count, Math.Max(0, (available - 12700) / 20));
            // Main forest population.
            float rate = Min(1, (float)count / Math.Max(1, forest.Count));
            // Uniform forest sampling fraction.
            float carry = .51f; // Spatial allocation accumulator.
            for (int i = 0; i < forest.Count; i++) // i is a main-row tree.
            {
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + 20 > Target) break;
                Spruce(forest[i], false);
            }

            GapFalls();
            Distribute(falls, 39, false, false);
            available = Math.Max(0, Target - triangles);
            int rubble = Math.Min(220, (int)(available * .31f / 71));
            // Additional fan fragment population.
            Distribute(fans, rubble, false, false);
            Distribute(fans, rubble / 3, true, false);

            available = Math.Max(0, Target - triangles);
            int amount = (int)(available * .42f / 42); // Additional weed mounds.
            Distribute(mounds, amount, false, true);

            available = Math.Max(0, Target - triangles);
            rate = Min(1, available * .62f / Math.Max(1, extras.Count * 40));
            // Foreground tree fraction.
            carry = .37f;
            for (int i = 0; i < extras.Count; i++) // i is a foreground tree.
            {
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + 40 > Target) break;
                Spruce(extras[i], true);
            }

            available = Math.Max(0, Target - triangles);
            rate = Min(1, (float)available / Math.Max(1, tangles.Count * 24));
            carry = .43f;
            for (int i = 0; i < tangles.Count; i++) // i is an attached weed clump.
            {
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + 24 > Target) break;
                Fronds(tangles[i]);
            }

            // Remaining capacity is spent on distinct small shrubs below the tree line.
            for (int i = 0; i < extras.Count && triangles + 20 <= Target; i++)
                // i is a sheltered understorey contact.
            {
                Plant q = extras[i]; // Rooted shrub specification.
                if (q.Dead) continue;
                Crown(q.Root - Y * .14f, 1.71f + 1.43f * H(q.Seed, 1510),
                      1.12f + .67f * H(q.Seed, 1511), q.Seed + 30001, X * .19f);
            }
        }

        // Fixed structures and pots are retained across deterministic coast resolution passes.
        public SoundingArt()
        {
            Station();
            Trestle();
            OldHarbor();
            for (int i = 0; i < SoundingWater.Houses.Length; i++) // i is a house.
                House(SoundingWater.Houses[i], i);
            group = "Shore";
            for (int i = 0; i < SoundingWater.Weirs.Length; i++) // i is a weir.
                Weir(SoundingWater.Weirs[i], i);
            for (int i = 0; i < SoundingWater.Pots.Length; i++) // i is a flowerpot.
                Pot(SoundingWater.Pots[i], i);

            int permanent = Pieces.Count; // Fixed object stream count.
            int fixedTriangles = triangles; // Fixed object triangle cost.
            float spacing = 1; // Initial chart sampling multiplier.
            for (int pass = 0; pass < 5; pass++) // pass is a complete coast resolution attempt.
            {
                buckets.Clear();
                if (Pieces.Count > permanent)
                    Pieces.RemoveRange(permanent, Pieces.Count - permanent);
                triangles = fixedTriangles;
                forest.Clear();
                extras.Clear();
                falls.Clear();
                fans.Clear();
                mounds.Clear();
                tangles.Clear();

                Cliff(SoundingWater.Land[0], false, spacing);
                Cliff(SoundingWater.Land[1], true, spacing);
                int reserve = Math.Min(61000, forest.Count * 20) + 14000;
                // Desired forest and rockfall reserve, triangles.
                int cutoff = Math.Min(235000, Target - reserve);
                // Mandatory geometry ceiling before detail, triangles.
                if (triangles <= cutoff) break;
                float ratio = (triangles - fixedTriangles) /
                              Max(1f, cutoff - fixedTriangles);
                // Required geometric sampling reduction.
                spacing *= Max(1.11f, ratio * 1.06f);
            }
            if (triangles > Limit)
                throw new InvalidOperationException("Sounding mandatory geometry exceeds budget.");
            Detail();
            forest.Clear();
            extras.Clear();
            falls.Clear();
            fans.Clear();
            mounds.Clear();
            tangles.Clear();
            buckets.Clear();
        }

        // Shared wrapped microstructure. Colour is sRGB.
        // The normal map and all mask channels are linear.
        public sealed class Maps
        {
            public const int Size = 1024; // Tile resolution, pixels.
            public readonly byte[] Colour = new byte[Size * Size * 4]; // Albedo RGBA.
            public readonly byte[] Normal = new byte[Size * Size * 4]; // Tangent normal RGBA.
            public readonly byte[] Mask = new byte[Size * Size * 4]; // Metal, AO, detail, smoothness.

            // x is a normalized channel.
            static byte Byte(float x) => (byte)(Sat(x) * 255 + .5f);

            // r,g,b are sRGB byte values.
            static V RGB(float r, float g, float b) => new V(r, g, b) / 255;

            // x is a periodic coordinate, cycles.
            static float Seam(float x) => Abs(F(x + .5f) - .5f);

            // u,v are tile coordinates, repeats. nx,ny are integer periods.
            // seed selects an independent toroidal field.
            static float Tile(float u, float v, int nx, int ny, int seed)
            {
                float x = F(u) * nx, y = F(v) * ny; // Wrapped lattice coordinates.
                int i = (int)x, j = (int)y; // Lower sample indices.
                int a = (i + 1) % nx, b = (j + 1) % ny; // Wrapped neighbour indices.
                float p = F(x), q = F(y); // Local interpolation fractions.
                p *= p * (3 - 2 * p);
                q *= q * (3 - 2 * q);
                return L(L(H(i + seed, j), H(a + seed, j), p),
                         L(H(i + seed, b), H(a + seed, b), p), q);
            }

            static class Grain
            {
                internal static readonly float[] Chip = new float[Size * Size];
                // Fine aggregate variation, fraction.
                internal static readonly float[] Sanding = new float[Size * Size];
                // Fine sediment and grain, fraction.
                internal static readonly float[] Matrix = new float[Size * Size];
                // Mineral matrix variation, fraction.
                internal static readonly float[] Streak = new float[Size * Size];
                // Long narrow runoff fibres, fraction.
                internal static readonly float[] Layer = new float[Size * Size];
                // Fine bedding variation, fraction.
                internal static readonly float[] Fibre = new float[Size * Size];
                // Organic fibres, fraction.
                internal static readonly float[] Clast = new float[Size * Size];
                // Signed embedded-pebble brightness.
                internal static readonly float[] Relief = new float[Size * Size];
                // Embedded aggregate relief, m.
                internal static readonly float[] Shell = new float[Size * Size];
                // Barnacle cup wall coverage.
                internal static readonly float[] Hollow = new float[Size * Size];
                // Dark shell aperture coverage.

                // count is particle population. small,large are radii, pixels.
                // seed selects a population. shell selects barnacle cup geometry.
                static void Particles(int count, float small, float large, int seed, bool shell)
                {
                    for (int i = 0; i < count; i++) // i is a particle.
                    {
                        int id = seed + i * 11; // Stable particle identity.
                        float x = Size * H(id, 1), y = Size * H(id, 2); // Centre, pixels.
                        float q = H(id, 3); // Size sample.
                        float r = L(small, large, q * q); // Major radius, pixels.
                        float t = r * (.52f + .46f * H(id, 4)); // Minor radius, pixels.
                        float angle = Tau * H(id, 5); // Particle angle, radians.
                        float ca = Cos(angle), sa = Sin(angle); // Rotation coefficients.
                        float tone = R(id, 6) * .47f + .062f; // Mineral tint.
                        float lift = .0015f + .00082f * r; // Maximum relief, m.
                        float bevel = .79f + .19f * H(id, 7); // Corner truncation.
                        int extent = (int)Ceiling(r + 1); // Bounding radius, pixels.
                        for (int j = (int)y - extent; j <= (int)y + extent; j++) // j is a row.
                        for (int k = (int)x - extent; k <= (int)x + extent; k++) // k is a column.
                        {
                            float dx = k + .5f - x, dy = j + .5f - y; // Offsets, pixels.
                            float u = (dx * ca + dy * sa) / r; // Major-axis fraction.
                            float v = (dy * ca - dx * sa) / t; // Minor-axis fraction.
                            float d = shell ? Sqrt(u * u + v * v) :
                                Max(Max(Abs(u), Abs(v)),
                                    Max(Abs(.72f * u + .69f * v) / bevel,
                                        Abs(.78f * v - .63f * u) / .93f));
                            // Normalized particle distance.
                            if (d > 1.14f) continue;
                            int at = (j & (Size - 1)) * Size + (k & (Size - 1));
                            // Wrapped destination texel.
                            float cover = 1 - S(.82f, 1.11f, d); // Edge coverage.
                            if (shell)
                            {
                                float cup = 1 - S(.19f, .48f, d); // Aperture coverage.
                                Shell[at] = Max(Shell[at], cover * (1 - .62f * cup));
                                Hollow[at] = Max(Hollow[at], cup);
                            }
                            else
                            {
                                float rim = S(.71f, .91f, d) * cover; // Recessed boundary.
                                Clast[at] = L(Clast[at], tone, cover) - .17f * rim;
                                Relief[at] = L(Relief[at], lift * (1 - .43f * d), cover)
                                           - .0028f * rim;
                            }
                        }
                    }
                }

                static Grain()
                {
                    for (int j = 0; j < Size; j++) // j is a texture row, pixels.
                    for (int i = 0; i < Size; i++) // i is a texture column, pixels.
                    {
                        int k = j * Size + i; // Scalar texel index.
                        float u = (i + .5f) / Size, v = (j + .5f) / Size;
                        // Texel coordinate, repeats.
                        float a = Tile(u, v, 31, 29, 15); // Medium displacement field.
                        float b = Tile(u, v, 71, 67, 29); // Fine displacement field.
                        float x = u + .009f * (a - .5f) + .003f * (b - .5f);
                        // Warped U, repeats.
                        float y = v + .007f * (b - .5f) + .003f * (a - .5f);
                        // Warped V, repeats.
                        Matrix[k] = .59f * a + .41f * b;
                        Chip[k] = Tile(x, y, 147, 139, 43);
                        Sanding[k] = .52f * Tile(x, y, 319, 307, 58) +
                                     .48f * H(i + 113, j + 71);
                        Streak[k] = .66f * Tile(u + .003f * a, v, 159, 17, 72) +
                                    .34f * Tile(u + .001f * b, v, 293, 37, 91);
                        Layer[k] = Tile(u, v + .004f * a + .001f * b, 26, 187, 105);
                        Fibre[k] = Tile(u + .004f * a, v + .002f * b, 367, 83, 119);
                    }
                    Particles(810, 3.8f, 14.3f, 100001, false);
                    Particles(6800, 1.1f, 4.7f, 200003, false);
                    Particles(15200, .74f, 3.71f, 300007, true);
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                int kind = Array.IndexOf(Surfaces, surface); // Material index.
                if (kind < 0)
                    throw new ArgumentException("Unknown Sounding surface.", nameof(surface));

                const int n = Size; // Texture side length, pixels.
                float[] height = new float[n * n]; // Surface displacement, m.
                float scale = Scale(surface); // Physical repeat width, m.
                V baseColour; // Base albedo, normalized sRGB.
                switch (surface)
                {
                    case Mud: baseColour = RGB(26, 29, 28); break;
                    case Weed: baseColour = RGB(54, 58, 34); break;
                    case Wet: baseColour = RGB(61, 43, 39); break;
                    case Salt: baseColour = RGB(126, 114, 95); break;
                    case Lime: baseColour = RGB(169, 154, 130); break;
                    case Rock: baseColour = RGB(86, 57, 46); break;
                    case Sand: baseColour = RGB(96, 61, 46); break;
                    case Scar: baseColour = RGB(98, 64, 52); break;
                    case Soil: baseColour = RGB(41, 34, 25); break;
                    case Fir: baseColour = RGB(30, 47, 36); break;
                    case Wood: baseColour = RGB(88, 77, 65); break;
                    case Plank: baseColour = RGB(127, 115, 99); break;
                    case Iron: baseColour = RGB(57, 63, 65); break;
                    case Zinc: baseColour = RGB(83, 92, 95); break;
                    case White: baseColour = RGB(188, 188, 176); break;
                    case Ochre: baseColour = RGB(153, 129, 85); break;
                    case Green: baseColour = RGB(70, 97, 84); break;
                    case Red: baseColour = RGB(122, 72, 64); break;
                    case Glass: baseColour = RGB(29, 46, 55); break;
                    case Rubber: baseColour = RGB(31, 33, 34); break;
                    case Rope: baseColour = RGB(88, 79, 59); break;
                    default: baseColour = RGB(116, 65, 49); break;
                }

                for (int j = 0; j < n; j++) // j is a texture row, pixels.
                for (int i = 0; i < n; i++) // i is a texture column, pixels.
                {
                    int q = j * n + i, k = 4 * q; // Texel and channel indices.
                    float u = (i + .5f) / n, v = (j + .5f) / n; // Texel centre, repeats.
                    float chip = Grain.Chip[q], grit = Grain.Sanding[q]; // Aggregate samples.
                    float body = Grain.Matrix[q], rain = Grain.Streak[q]; // Matrix and runoff.
                    float layer = Grain.Layer[q], fibre = Grain.Fibre[q]; // Sediment and fibres.
                    float stone = Grain.Clast[q]; // Embedded pebble tint.
                    float shell = Grain.Shell[q], hole = Grain.Hollow[q]; // Barnacle structure.
                    float grain = .43f * chip + .34f * grit + .23f * body;
                    // Composite microstructure.
                    float light = 1 + .25f * (chip - .5f) + .26f * (grit - .5f) +
                                  .17f * (body - .5f); // Microcontrast multiplier.
                    float metal = 0, ao = 1, smooth = .24f; // HDRP mask fractions.
                    float relief = 0; // Physical surface relief, m.
                    V colour = baseColour; // Current normalized sRGB albedo.

                    switch (kind)
                    {
                        case 0:
                        {
                            float slime = S(.51f, .77f, .61f * rain + .39f * body);
                            // Thin organic film fraction.
                            colour = V.Lerp(baseColour * light, RGB(37, 42, 31), slime * .49f);
                            colour *= 1 + .19f * stone;
                            relief = .0023f * (grit - .5f) + .0038f * (chip - .5f) +
                                     .38f * Grain.Relief[q];
                            smooth = .39f + .13f * rain - .09f * chip;
                            ao = .81f + .14f * grain;
                            break;
                        }
                        case 1:
                        {
                            float blade = .51f * fibre + .31f * rain + .18f * body;
                            // Hanging strand coverage.
                            float gold = S(.47f, .74f, blade); // Yellow-brown tips.
                            float bare = S(.65f, .86f, .63f * chip + .37f * body);
                            // Exposed substrate fraction.
                            colour = V.Lerp(RGB(32, 42, 28), RGB(91, 83, 42), gold);
                            colour = V.Lerp(colour, RGB(50, 40, 35), bare);
                            colour *= .72f + .39f * grain + .15f * fibre;
                            relief = .014f * (blade - .5f) + .007f * (chip - .5f) +
                                     .002f * (grit - .5f) - .004f * bare;
                            ao = .59f + .38f * blade;
                            smooth = Min(.45f, .25f + .19f * rain);
                            break;
                        }
                        case 2:
                        case 3:
                        case 4:
                        {
                            bool wet = kind == 2; // Washed sediment flag.
                            float growth = S(.43f, .73f, .51f * rain + .49f * body);
                            // Fine runoff coverage.
                            float deposit = shell * (wet ? .37f : .89f);
                            // Shell wall coverage.
                            float stain = wet ? S(.58f, .79f, .68f * rain + .32f * fibre) : 0;
                            // Thin green algae fraction.
                            colour = baseColour * (light + .19f * stone -
                                     .09f * growth + .08f * (layer - .5f));
                            colour = V.Lerp(colour, RGB(47, 62, 39), stain * .59f);
                            colour = V.Lerp(colour, RGB(186, 173, 145) *
                                            (.78f + .34f * grit), deposit);
                            colour *= 1 - .41f * hole;
                            relief = .0031f * (chip - .5f) + .0016f * (grit - .5f) +
                                     Grain.Relief[q] * (wet ? .38f : .56f) +
                                     .0063f * deposit - .0037f * hole;
                            ao = .96f - .39f * hole - .14f * (1 - chip);
                            smooth = wet ? Min(.55f, .36f + .19f * rain - .15f * deposit) :
                                           .19f + .14f * rain - .07f * shell;
                            break;
                        }
                        case 5:
                        case 6:
                        case 7:
                        {
                            float amount = kind == 6 ? .21f : kind == 7 ? .79f : 1;
                            // Coarse aggregate presence.
                            float bed = .13f * (layer - .5f) + .068f * (rain - .5f);
                            // Fine bedding brightness.
                            float pit = S(.69f, .88f, .63f * grit + .37f * chip);
                            // Recessed grain fraction.
                            float dark = S(.56f, .81f, .43f * rain + .57f * body);
                            // Short-range mineral stain coverage.
                            colour = baseColour * (light + bed + amount * stone -
                                     .12f * dark - .24f * pit);
                            colour += RGB(22, 23, 22) * (amount * Max(0, stone));
                            colour = V.Lerp(colour, RGB(73, 56, 49), .08f * dark);
                            relief = .0035f * (chip - .5f) + .0018f * (grit - .5f)
                                   + .0047f * (body - .5f) + .0043f * (layer - .5f)
                                   + amount * Grain.Relief[q] - .0039f * pit;
                            ao = .97f - .29f * pit - .19f * Max(0, -stone);
                            smooth = .104f + .109f * grain + .083f * Max(0, stone);
                            break;
                        }
                        case 8:
                        {
                            float moss = S(.42f, .76f, .51f * body + .29f * fibre + .2f * chip);
                            // Moss coverage.
                            colour = V.Lerp(baseColour, RGB(44, 51, 31), moss);
                            colour *= .67f + .57f * grain + .11f * layer;
                            relief = .011f * (body - .5f) + .008f * (chip - .5f)
                                   + .004f * (grit - .5f) + .004f * moss;
                            ao = .64f + .26f * grain;
                            smooth = .13f + .11f * rain;
                            break;
                        }
                        case 9:
                        {
                            float needles = .53f * fibre + .31f * chip + .16f * grit;
                            // Needle illumination field.
                            float tip = S(.58f, .81f, .46f * needles + .54f * body);
                            // Young foliage fraction.
                            colour = V.Lerp(baseColour, RGB(53, 73, 46), tip * .67f);
                            colour *= .75f + .47f * needles + .072f * rain;
                            relief = .0041f * (needles - .5f) + .0033f * (chip - .5f);
                            ao = .67f + .28f * needles;
                            smooth = .12f + .09f * rain;
                            break;
                        }
                        case 10:
                        case 11:
                        {
                            bool boards = kind == 11; // Sawn deck flag.
                            float plank = u * 16; // Board coordinate, cycles.
                            float joint = boards ? 1 - S(.012f, .041f, Seam(plank)) : 0;
                            // Board gap coverage.
                            float variation = boards ? H((int)Floor(plank), 903) : .5f;
                            // Individual board tint.
                            float ring = .5f + .5f * Cos(Tau * (93 * u + .38f * body +
                                         .17f * rain)); // Growth ring variation.
                            float check = (1 - S(.009f, .048f, Seam(37 * u + .29f * body))) *
                                          S(.48f, .79f, rain); // Timber crack coverage.
                            float grey = S(.36f, .77f, .58f * rain + .42f * fibre);
                            // Exposure bleaching.
                            colour = V.Lerp(baseColour, RGB(151, 145, 130), grey * .43f);
                            colour *= .72f + .16f * variation + .18f * fibre +
                                      .11f * ring + .07f * grit - .44f * joint - .27f * check;
                            relief = .0021f * (fibre - .5f) + .0016f * (ring - .5f)
                                   + .0009f * (grit - .5f) - .007f * joint - .0031f * check;
                            ao = 1 - .46f * joint - .23f * check;
                            smooth = .21f + .17f * rain;
                            break;
                        }
                        case 12:
                        {
                            float rust = S(.46f, .73f, .49f * rain + .31f * body +
                                         .2f * grit); // Oxidation fraction.
                            colour = V.Lerp(baseColour * (.83f + .34f * grain),
                                            RGB(103, 61, 39), rust * .88f);
                            relief = .0009f * (chip - .5f) + .0016f * rust;
                            metal = .76f * (1 - rust);
                            ao = .95f - .13f * rust;
                            smooth = .39f + .16f * rain - .28f * rust;
                            break;
                        }
                        case 13:
                        {
                            float wave = .5f + .5f * Cos(Tau * 32 * u);
                            // Corrugation profile.
                            float lap = 1 - S(.005f, .021f, Seam(3 * u)); // Sheet joint.
                            float dx = Seam(8 * u), dy = Seam(4 * v); // Fastener phases.
                            float bolt = 1 - S(.0004f, .0024f, dx * dx + dy * dy);
                            // Fastener coverage.
                            float rust = S(.48f, .75f, .58f * rain + .24f * body +
                                         .18f * grit + .16f * lap); // Rust streak fraction.
                            colour = baseColour * (.76f + .17f * wave + .12f * grain +
                                                  .09f * rain - .19f * lap);
                            colour = V.Lerp(colour, RGB(111, 65, 43), rust * .89f);
                            colour = V.Lerp(colour, RGB(68, 70, 67), bolt);
                            relief = .015f * wave + .0028f * lap + .0021f * bolt
                                   + .0007f * (grit - .5f) + .001f * rust;
                            metal = .51f * (1 - rust);
                            ao = .91f + .08f * wave - .14f * lap;
                            smooth = .28f + .16f * wave + .09f * rain - .21f * rust;
                            break;
                        }
                        case 14:
                        case 15:
                        case 16:
                        case 17:
                        {
                            float course = 20 * v; // Clapboard coordinate, cycles.
                            int row = (int)Floor(course); // Board row index.
                            float seam = 1 - S(.009f, .052f, Seam(course));
                            // Horizontal lap coverage.
                            float lap = F(course); // Board bevel fraction.
                            float tint = H(row, kind * 73); // Individual board variation.
                            float peel = S(.57f, .79f, .41f * chip + .31f * grit +
                                         .28f * rain + .14f * seam); // Paint loss fraction.
                            float chalk = S(.39f, .76f, .63f * rain + .37f * body);
                            // Paint chalking fraction.
                            float leak = S(.55f, .78f, .76f * rain + .24f * fibre);
                            // Vertical runoff fraction.
                            colour = V.Lerp(baseColour, RGB(184, 179, 162), .22f * chalk);
                            colour *= .87f + .107f * tint + .064f * lap +
                                      .071f * grain - .27f * seam - .17f * leak;
                            colour = V.Lerp(colour, RGB(112, 103, 89), peel * .81f);
                            relief = .0061f * lap - .002f * seam -
                                     .0012f * peel + .0007f * (grit - .5f);
                            ao = .99f - .32f * seam;
                            smooth = .23f + .12f * rain - .14f * peel;
                            break;
                        }
                        case 18:
                        {
                            float film = S(.38f, .78f, .7f * rain + .3f * body);
                            // Salt-film coverage.
                            colour = V.Lerp(baseColour, RGB(70, 88, 91), film * .53f);
                            relief = .00012f * (chip - .5f);
                            smooth = .91f - .29f * film;
                            break;
                        }
                        case 19:
                        {
                            float groove = 1 - S(.014f, .092f,
                                Seam(11 * u + .21f * Sin(Tau * 7 * v)));
                            // Tyre tread coverage.
                            colour = baseColour * (.77f + .39f * grain - .22f * groove);
                            relief = .00071f * (grit - .5f) - .0035f * groove;
                            ao = .98f - .19f * groove;
                            smooth = .23f + .19f * rain;
                            break;
                        }
                        case 20:
                        {
                            float strand = .5f + .5f * Cos(Tau * (13 * u + 5 * v));
                            // Primary rope twist fraction.
                            float yarn = .5f + .5f * Cos(Tau * (47 * u + 19 * v +
                                         .13f * body)); // Fine yarn twist fraction.
                            colour = baseColour * (.58f + .24f * strand + .13f * yarn +
                                                  .19f * grain);
                            relief = .0025f * strand + .00062f * yarn + .00031f * grit;
                            ao = .76f + .23f * strand;
                            smooth = .19f + .13f * rain;
                            break;
                        }
                        default:
                        {
                            float course = 16 * v; // Brick course coordinate, cycles.
                            int row = (int)Floor(course); // Brick course number.
                            float x = 5 * u + (row % 2) * .5f;
                            // Staggered brick coordinate, cycles.
                            float mortar = Max(1 - S(.016f, .067f, Seam(course)),
                                               1 - S(.008f, .023f, Seam(x)));
                            // Mortar fraction.
                            float tint = H(((int)Floor(x)) % 5, row + 960);
                            // Individual brick tint.
                            colour = V.Lerp(baseColour * (.79f + .23f * tint + .17f * grain),
                                            RGB(151, 139, 119), mortar);
                            relief = .0017f * (chip - .5f) - .0051f * mortar;
                            ao = .97f - .26f * mortar;
                            smooth = .16f + .1f * rain;
                            break;
                        }
                    }

                    height[q] = relief;
                    Colour[k] = Byte(colour.X);
                    Colour[k + 1] = Byte(colour.Y);
                    Colour[k + 2] = Byte(colour.Z);
                    Colour[k + 3] = 255;
                    Mask[k] = Byte(metal);
                    Mask[k + 1] = Byte(ao);
                    Mask[k + 2] = 255;
                    Mask[k + 3] = Byte(smooth);
                }

                float dz = 2 * scale / n; // Physical derivative baseline, m.
                for (int j = 0; j < n; j++) // j is a normal-map row, pixels.
                {
                    int up = ((j + 1) & (n - 1)) * n; // Wrapped next row.
                    int down = ((j + n - 1) & (n - 1)) * n; // Wrapped previous row.
                    for (int i = 0; i < n; i++) // i is a normal-map column, pixels.
                    {
                        int q = j * n + i, k = 4 * q; // Texel and byte indices.
                        float dx = height[j * n + ((i + n - 1) & (n - 1))] -
                                   height[j * n + ((i + 1) & (n - 1))];
                        // Horizontal relief difference, m.
                        float dy = height[down + i] - height[up + i];
                        // Vertical relief difference, m.
                        V normal = Unit(new V(dx, dy, dz), Z); // Tangent-space unit normal.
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
