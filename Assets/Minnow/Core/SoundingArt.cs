using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;
using UV = System.Numerics.Vector2;

namespace Minnow
{
    // SoundingArt.cs
    // Hull world metres. East is +X, north is +Z, up is +Y.
    // All geometry is authored at dead low water.
    public sealed class SoundingArt
    {
        public const string Lamp = "FFD588";     // Amber emission, hexadecimal sRGB.
        public const string BlueLamp = "6FB2FF"; // Survey emission, hexadecimal sRGB.

        const string Mud = "BlackSilt";          // Submerged rock and mud.
        const string Weed = "Rockweed";          // Intertidal vegetation.
        const string Wet = "WetConglomerate";    // Washed red rock.
        const string Salt = "BarnacleEdge";      // Shell-covered upper shore.
        const string Lime = "SaltRim";           // Dried high-water deposit.
        const string Rock = "FundyConglomerate"; // Coarse red conglomerate.
        const string Sand = "RedSandstone";      // Softer red sediment.
        const string Scar = "FreshBreak";        // Fresh mineral exposure.
        const string Soil = "RootMat";           // Earth and roots.
        const string Fir = "BlackSpruce";        // Evergreen foliage.
        const string Wood = "WeatheredTimber";   // Logs and old timber.
        const string Plank = "DeckPlanking";     // Walking boards.
        const string Iron = "MarineSteel";       // Exposed steel.
        const string Zinc = "GalvanizedSheet";   // Corrugated metal.
        const string White = "ChalkPaint";       // White clapboard.
        const string Ochre = "MustardPaint";     // Ochre clapboard.
        const string Green = "HarbourGreen";     // Green clapboard.
        const string Red = "OxidePaint";         // Faded red clapboard.
        const string Glass = "ColdGlass";        // Unlit glazing.
        const string Rubber = "FenderRubber";    // Tyres and seals.
        const string Rope = "TarredLine";        // Cordage and fishing net.
        const string Brick = "ChimneyBrick";     // Fired brick.
        const string Basalt = "Basalt";          // Dark volcanic cap.
        const string Scree = "RedScree";         // Broken, loose sediment.

        public static readonly string[] Surfaces =
        {
            Mud, Weed, Wet, Salt, Lime, Rock, Sand, Scar, Soil, Fir,
            Wood, Plank, Iron, Zinc, White, Ochre, Green, Red,
            Glass, Rubber, Rope, Brick, Basalt, Scree
        }; // Non-emissive material keys.

        static readonly V X = V.UnitX; // East unit vector.
        static readonly V Y = V.UnitY; // Up unit vector.
        static readonly V Z = V.UnitZ; // North unit vector.

        const float Tau = 2 * PI;              // Full revolution, radians.
        const float High = SoundingWater.Tide; // High-water elevation, m.
        const float Rim = High + .5f;          // Upper salt boundary, m.
        const float Bottom = -4.2f;            // Buried mesh termination, m.
        const float Deck = .65f;               // Floating walking surface, m.
        const float Cell = 128;                // Spatial bucket side, m.
        const int Limit = 400000;              // Absolute triangle ceiling.
        const int Target = 399840;             // Working triangle ceiling.
        const int WetRows = 15;                // Intertidal profile sample count.
        const int BedCount = 96;               // Continuous sedimentary couplets.
        const int BedRows = 6;                 // Three interior rows and three contacts.
        const int CapRows = 8;                 // Volcanic and soil profile samples.
        const int FanRows = 8;                 // Rubble surface sample count.
        const float ContactHeight = 59.3f;     // Volcanic contact at geological datum, m.
        const float WeedLow = .4f;             // Lower blanket elevation, m.
        const float WeedHigh = 5.5f;           // Upper blanket envelope, m.
        const float TreeGrade = .70020754f;    // Tangent of 35 degrees, m/m.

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
            new Dictionary<(string, string, int, int), Piece>(); // Spatial material lookup.

        readonly List<Plant> forest = new List<Plant>(); // Foreground spruce seats.
        readonly List<Plant> canopy = new List<Plant>(); // Inland canopy seats.
        readonly List<Fall> falls = new List<Fall>(); // Intertidal blocks.
        readonly List<Fall> fans = new List<Fall>(); // Essential grouped rockfalls.
        readonly List<Fall> chips = new List<Fall>(); // Smaller slope fragments.
        readonly List<Mound[]> mounds = new List<Mound[]>(); // Complete weed colonies.
        readonly Bed[] beds = new Bed[BedCount]; // Global geological sequence.

        string group = "Shore"; // Current rigid group.
        int triangles;          // Completed triangle count.
        bool local;             // House-local transform enabled.
        V origin;               // House pivot, world m.
        V ex, ey, ez;           // House-local unit basis.
        bool onPot;             // Flowerpot confinement flag.
        V potOrigin;            // Current flowerpot centre, world m.
        float potRadius;        // Charted flowerpot radius, m.
        float potHeight;        // Permitted flowerpot height with trees, m.

        // e,n are chart coordinates, m.
        static V P(float e, float n) => SoundingWater.P(e, n);

        // p is a world point, m. Return its sea-level projection.
        static V Flat(V p) => new V(p.X, 0, p.Z);

        // x is dimensionless. Return a bounded fraction.
        static float Sat(float x) => Max(0, Min(1, x));

        // a,b have matching units. t is an interpolation fraction.
        static float L(float a, float b, float t) => a + (b - a) * t;

        // a,b,x have matching units. Return a smooth interval fraction.
        static float S(float a, float b, float x)
        {
            float t = Sat((x - a) / (b - a)); // Interval fraction.
            return t * t * (3 - 2 * t);
        }

        // x is a phase, cycles.
        static float F(float x) => x - Floor(x);

        // angle is a clockwise bearing from north, radians.
        static V Rad(float angle) => X * Sin(angle) + Z * Cos(angle);

        // v is a direction. fallback handles negligible magnitude.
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

        // a,b are integer sample coordinates. Return a signed fraction.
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

        // p is a house-local position, m.
        V World(V p) => origin + ex * p.X + ey * p.Y + ez * p.Z;

        // n is a house-local direction.
        V Rotate(V n) => ex * n.X + ey * n.Y + ez * n.Z;

        // o is a charted centre, m. p is a proposed point, m. r is radius, m.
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

        // s is a material key. Return physical tile width, m.
        static float Scale(string s)
        {
            switch (s)
            {
                case Rock: return 7.35f;
                case Sand: return 8.13f;
                case Scar: return 6.57f;
                case Basalt: return 6.81f;
                case Scree: return 5.89f;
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

        // p is a world point, m. Return the regional bed-plane elevation, m.
        // The gradient changes slowly, including across chart vertices.
        static float Dip(V p) =>
            .046f * p.X - .078f * p.Z +
            4.1f * Sin(.0031f * p.X + .0013f * p.Z) +
            2.6f * Sin(.0023f * p.Z - .0011f * p.X);

        // s is a material. p is a world point, m. n is a projection normal.
        static UV Map(string s, V p, V n)
        {
            float k = Scale(s); // Physical repeat width, m.
            float x = Abs(n.X), y = Abs(n.Y), z = Abs(n.Z); // Projection weights.
            bool top = y >= Max(x, z); // Horizontal projection flag.
            float u = top ? p.X : x > z ? p.Z : p.X; // First distance, m.
            float v = top ? p.Z : p.Y; // Second distance, m.
            bool stone = s == Rock || s == Sand || s == Scar || s == Wet ||
                         s == Mud || s == Salt || s == Lime || s == Weed ||
                         s == Soil || s == Basalt || s == Scree; // Natural finish flag.
            if (stone)
            {
                float a = .36f * Sin(.097f * p.X + .123f * p.Z + .21f * p.Y) +
                          .13f * Sin(.41f * p.X - .29f * p.Z); // Domain displacement, m.
                float b = .13f * Sin(.32f * u + .18f * v) +
                          .07f * Sin(.61f * v - .23f * u); // Secondary displacement, m.
                if (top) return new UV(u + .239f * v + a, v - .239f * u + b) / k;
                if (s == Rock || s == Sand)
                    return new UV(u + a + .043f * p.Y, p.Y) / k;
                float offset = s == Scar ? Dip(p) : 0; // Geological offset, m.
                return new UV(u + a + .043f * v, v + b - offset) / k;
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
        // f is the open side, or zero to preserve supplied winding.
        void Q(string s, V a, V b, V c, V d, V f)
        {
            V n = Unit(V.Cross(b - a, d - a), Unit(V.Cross(c - a, d - a), Y));
            // Common projection normal.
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
            internal V N;             // Proposed shading direction.
            internal float MudEdge;   // Signed mud extent, m.
            internal float WeedEdge;  // Signed weed extent, m.
            internal float ShellEdge; // Signed shell extent, m.
        }

        // p is a rock point, m. ledge is vegetation support, fraction.
        // normal is the proposed shared shading direction.
        static Sample TideSample(V p, float ledge, V normal = default)
        {
            float bed = Field(p, 5.3f, 41); // Broad weed persistence.
            float tuft = Volume(p, 1.38f, 42); // Small weed-clump field.
            float strand = Noise((p.X + .63f * p.Z) / .83f,
                                 (p.Y + .31f * p.Z) / 3.7f, 43);
            // Hanging strand field.
            float crown = Max(2.5f, Min(WeedHigh,
                          3.46f + 1.12f * ledge + 1.17f * bed +
                          .57f * tuft + .32f * strand));
            // Upper weed contour before exposed windows, m.
            float pocket = .72f * Field(p, 3.14f, 44) +
                           .28f * Volume(p, 2.43f, 144);
            // Washed-out pockets in the continuous blanket.
            float bare = S(.225f, .56f, pocket); // Exposed fraction.
            float weed = crown - 4.93f * bare; // Local weed boundary, m.
            float salt = 10.79f + 1.09f * Volume(p, 4.19f, 45) +
                         .72f * Volume(p, 1.23f, 46); // Shell boundary, m.
            float mud = WeedLow + .19f * Field(p, 5.1f, 47) + .069f * tuft;
            // Wet substrate boundary, m.
            return new Sample
            {
                P = p, N = normal,
                MudEdge = mud - p.Y,
                WeedEdge = weed - p.Y,
                ShellEdge = p.Y - Max(9.14f, Min(11.93f, salt))
            };
        }

        // a,b are tidal samples. t is an edge fraction.
        static Sample Between(Sample a, Sample b, float t) =>
            new Sample
            {
                P = V.Lerp(a.P, b.P, t), N = V.Lerp(a.N, b.N, t),
                MudEdge = L(a.MudEdge, b.MudEdge, t),
                WeedEdge = L(a.WeedEdge, b.WeedEdge, t),
                ShellEdge = L(a.ShellEdge, b.ShellEdge, t)
            };

        // a is a sample. mode identifies a coverage boundary.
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

        // a,b are edge samples. mode identifies the contour.
        static Sample Crossing(Sample a, Sample b, int mode)
        {
            float x = Value(a, mode), y = Value(b, mode); // Signed coverage, m.
            if (x == 0) return a;
            if (y == 0) return b;
            if (x < 0)
            {
                (a, b) = (b, a);
                (x, y) = (y, x);
            }
            Sample p = Between(a, b, Sat(x / (x - y))); // Shared intersection.
            if (mode == 4) p.P.Y = Rim;
            if (mode == 3) p.P.Y = High;
            if (mode == 2) p.ShellEdge = 0;
            if (mode == 1) p.WeedEdge = 0;
            if (mode == 0) p.MudEdge = 0;
            return p;
        }

        // mat is the finish. a,b,c are tidal samples. f is the open direction.
        void Skin(string mat, Sample a, Sample b, Sample c, V f)
        {
            V face = Unit(V.Cross(b.P - a.P, c.P - a.P), Y); // Geometric normal.
            if (V.Dot(face, f) < 0) face = -face;
            float blend = mat == Weed ? .78f : mat == Mud ? .41f :
                          mat == Wet ? .68f : .13f;
            // Shared normal contribution.
            V na = V.Lerp(face, Unit(a.N, face), blend); // First shading normal.
            V nb = V.Lerp(face, Unit(b.N, face), blend); // Second shading normal.
            V nc = V.Lerp(face, Unit(c.N, face), blend); // Third shading normal.
            T(mat, a.P, b.P, c.P, f, Map(mat, a.P, face),
              Map(mat, b.P, face), Map(mat, c.P, face), na, nb, nc);
        }

        // dry is the upper finish. a,b,c are surface samples. f is the open side.
        // mode identifies the next descending coverage boundary.
        void TideTriangle(string dry, Sample a, Sample b, Sample c, V f, int mode = 4)
        {
            if (a.P == b.P || b.P == c.P || c.P == a.P) return;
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
            if (l && m && r)
            {
                if (mode == 1) MudClip(a, b, c, f);
                else Skin(cover, a, b, c, f);
                return;
            }
            if (x <= 0 && y <= 0 && z <= 0)
            {
                TideTriangle(dry, a, b, c, f, mode - 1);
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

        // a,b,c are weed-bearing samples. f is the open direction.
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
            // Shared mud intersections.
            string one = a.MudEdge >= 0 ? Mud : Weed; // Isolated finish.
            string two = a.MudEdge >= 0 ? Weed : Mud; // Remaining finish.
            Skin(one, a, p, q, f);
            Skin(two, p, b, c, f);
            Skin(two, p, c, q, f);
        }

        // dry is the upper finish. a,b,c,d are surface samples. f is the open side.
        void TideQuad(string dry, Sample a, Sample b, Sample c, Sample d, V f)
        {
            TideTriangle(dry, a, b, c, f);
            TideTriangle(dry, a, c, d, f);
        }

        // y is elevation, m. dry is the upper finish.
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
        // n is the side count. guide selects a cylindrical steel pile.
        void Pile(V p, float top, float r, V lean, string dry, int n, bool guide = false)
        {
            float weed = 5.09f + .91f * Field(p, 4.7f, 51); // Weed limit, m.
            float shell = 10.31f + .74f * Field(p, 3.4f, 52); // Shell limit, m.
            float[] levels = { Bottom, .67f, weed, shell, High, Rim, top };
            // Ring elevations, m.
            float previous = Bottom; // Previous elevation, m.
            for (int j = 1; j < levels.Length; j++) // j is a vertical interval.
            {
                float h = Min(top, levels[j]); // Interval top, m.
                if (h <= previous) continue;
                float a = (previous - Bottom) / (top - Bottom); // Lower lean fraction.
                float b = (h - Bottom) / (top - Bottom); // Upper lean fraction.
                V l = p + lean * a + Y * previous, u = p + lean * b + Y * h;
                // Section centres, m.
                float ra = guide ? r : r * (1.04f - .09f * a); // Lower radius, m.
                float rb = guide ? r : r * (1.04f - .09f * b); // Upper radius, m.
                string mat = j == 1 ? Mud : j == 2 ? Weed :
                             j == 3 ? (guide ? Iron : Wet) :
                             j == 4 ? Salt : j == 5 ? Lime : dry; // Pile finish.
                for (int i = 0; i < n; i++) // i is a section edge.
                {
                    V f = Rad(Tau * i / n), g = Rad(Tau * ((i + 1) % n) / n);
                    // Radial unit directions.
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

        // Geological contacts retain a single index around the whole chart.
        struct Bed
        {
            internal float Floor;      // Lower geological contact, m.
            internal float Soft;       // Soft sediment thickness, m.
            internal float Hard;       // Resistant interval thickness, m.
            internal float Width;      // Plan correlation distance, m.
            internal float Projection; // Intact ledge projection, m.
            internal int Seed;         // Mineral field identity.
            internal bool Sandy;       // Fine-grained interval flag.
            internal bool Lens;        // Discontinuous resistant interval flag.
            internal bool Double;      // Split ledge flag.
            internal bool Strong;      // Long projecting resistant bed.
        }

        // Thin sets alternate with single massive deposits.
        // All dimensions are geological metres before erosion.
        void MakeBeds()
        {
            float y = -185; // Initial geological elevation, m.
            int thin = 0; // Remaining thin intervals in the current set.
            for (int i = 0; i < BedCount; i++) // i is a geological couplet.
            {
                bool massive = thin == 0 && H(i, 1620) < .49f;
                // Massive sediment emplacement flag.
                if (massive) thin = 1 + (int)(3 * H(i, 1626));
                float soft = massive ? 8.03f + 3.94f * H(i, 1621) :
                             thin > 0 ? 1.51f + 1.47f * H(i, 1621) :
                             3.1f + 3.91f * H(i, 1621);
                // Soft bed thickness, m.
                if (!massive && thin > 0) thin--;
                float hard = .31f + 1.87f * H(i, 1622); // Resistant thickness, m.
                bool strong = i % 3 == (int)(3 * H(i / 3, 1628));
                // One persistent bed in each irregular three-couplet set.
                beds[i] = new Bed
                {
                    Floor = y, Soft = soft, Hard = hard,
                    Width = 8.2f + 31.6f * H(i, 1623),
                    Projection = strong ? 1.53f + 1.04f * H(i, 1624) :
                                          .53f + 1.94f * H(i, 1624),
                    Seed = 19031 + i * 101,
                    Sandy = (i & 1) != 0,
                    Lens = !strong && i % 3 == 1,
                    Double = !strong && hard > 1.23f && H(i, 1627) < .28f,
                    Strong = strong
                };
                y += soft + hard;
            }
        }

        sealed class Reach
        {
            internal V A, B;        // Chart edge endpoints, m.
            internal V GA, GB;      // Interior boundary endpoints, m.
            internal float DA, DB;  // Guide setbacks, m.
            internal float Length;  // Chart edge length, m.
            internal int Id;        // Original polygon edge number.
            internal int Seed;      // Stable reach identity.
            internal bool Island;   // Island formation flag.
            internal bool Border;   // Artificial chart closure flag.
            internal bool Old;      // Village terrace flag.
            internal bool Gully;    // Major drainage flag.
            internal bool Cave;     // Sea-cave flag.
            internal bool Collapse; // Rockfall frontage flag.
            internal bool Remote;   // Lower-priority coast sampling flag.
            internal float Throw;   // Initial cumulative fault throw, m.
            internal float FaultX;  // Fault position along this edge, m.
            internal float Change;  // Signed displacement across the fault, m.
            internal float Bay;     // Additional bay recession, m.
            internal float Slot;    // Fault notch half-width, m.
            internal float Cut;     // Fault notch depth, m.
            internal readonly List<Plane> Faces = new List<Plane>(); // Plan facets.
            internal readonly List<Cone> Cones = new List<Cone>(); // Local falls.
            internal readonly List<Fracture> Joints = new List<Fracture>(); // Local breaks.

            // x is distance along the original chart edge, m.
            internal V Edge(float x) => V.Lerp(A, B, Sat(x / Length));

            // x is distance along the original chart edge, m.
            internal float Depth(float x) => L(DA, DB, Sat(x / Length));

            // x is distance along the original chart edge, m.
            internal V Guide(float x) => V.Lerp(GA, GB, Sat(x / Length));

            // x,d,y are alongshore, inland and vertical coordinates, m.
            internal V At(float x, float d, float y)
            {
                V a = Edge(x); // Chart anchor, m.
                V b = Flat(Guide(x)); // Upland anchor, m.
                return V.Lerp(a, b, Sat(d / Depth(x))) + Y * y;
            }
        }

        struct Plane
        {
            internal float A, B;  // Alongshore facet limits, m.
            internal float D0,D1; // Setbacks at the two ends, m.
            internal float Bow;   // Slight central hollow, m.
            internal bool Corner; // Short return between the broad faces.
        }

        sealed class Cone
        {
            internal float Centre; // Centre of rubble toe along chart edge, m.
            internal float Half;   // Lower half-width, m.
            internal float Throat; // Upper half-width, m.
            internal float Rise;   // Height above the salt rim, m.
            internal float Grade;  // Natural slope, m/m.
            internal float Shift;  // Lateral shift of the throat, m.
            internal float Bite;   // Fresh headwall excavation, m.
            internal float Reach;  // Vertical extent of fresh break, m.
            internal int Seed;     // Individual rockfall identity.
        }

        struct Fracture
        {
            internal float X;      // Position along the reach, m.
            internal float Width;  // Lower aperture or step width, m.
            internal float Depth;  // Recession of the exposed block, m.
            internal float Run;    // Length of displaced bedding, m.
            internal int First;    // First affected couplet.
            internal int Count;    // Number of affected couplets.
            internal int Kind;     // Step, open crack or lost corner.
        }

        sealed class Section
        {
            internal Reach Coast;     // Supporting chart reach.
            internal float X;         // Chart-edge coordinate, m.
            internal float Front;     // Face coordinate at the salt rim, m.
            internal float Height;    // Soil crest elevation, m.
            internal float RedTop;    // Upper red sediment elevation, m.
            internal float Start;     // Lower exposed sediment elevation, m.
            internal float Throw;     // Local cumulative fault displacement, m.
            internal float Channel;   // Major gully fraction.
            internal float Cap;       // Volcanic thickness, m.
            internal float Drift;     // Allowed alongshore sample drift, m.
            internal float CaveU;     // Signed vault coordinate.
            internal float FaultCut;  // Local fault excavation, m.
            internal float FanRise;   // Actual local rubble height, m.
            internal float FanDepth;  // Recession at rubble summit, m.
            internal float FanU;      // Signed transverse cone fraction.
            internal float Hump;      // Broad foot uplift, m.
            internal float Slip;      // Slipway cutting fraction.
            internal Cone Fall;       // Dominant local rubble cone.
            internal int CaveId;      // Shared opening identifier or zero.
            internal int Seed;        // Stable section identifier.
            internal bool Corner;     // Chart or principal plan corner.
            internal bool Fault;      // Inner fault back-wall station.
            internal V Rear;          // Upland boundary, m.
            internal V Seat, Back;    // Foreground and inland forest seats, m.
            internal V Lower, Upper;  // Sedimentary interval endpoints, m.
            internal int First, Last; // Active geological couplet bounds.
            internal V[] Dry;         // Active local bed contacts, m.
            internal V[] Stone = new V[WetRows]; // Tidal profile, m.
            internal Sample[] Tide = new Sample[WetRows]; // Shared tidal contours.
            internal V[] Fan = new V[FanRows]; // Rubble profile, m.
            internal V[] Top = new V[CapRows]; // Volcanic and soil contacts, m.

            // d,y are setback and elevation, m.
            internal V At(float d, float y) => Coast.At(X, d, y);

            // k is a global contact index. Unused rows collapse exactly.
            internal V Contact(int k)
            {
                if (k < BedRows * First) return Lower;
                if (k >= BedRows * (Last + 1)) return Upper;
                return Dry[k - BedRows * First];
            }
        }

        struct Plant
        {
            internal V Root;       // Terrain contact, m.
            internal float Size;   // Tree height, m.
            internal float Radius; // Crown radius, m.
            internal int Seed;     // Variation identity.
            internal bool Dead;    // Exposed snag flag.
        }

        struct Fall
        {
            internal V Root;       // Supporting terrain contact, m.
            internal V Tangent;    // Horizontal major direction.
            internal float Size;   // Plan radius, m.
            internal float Rise;   // Full height, m.
            internal int Seed;     // Variation identity.
            internal bool Dark;    // Volcanic block flag.
            internal bool Rubble;  // Fresh loose cone block.
        }

        struct Mound
        {
            internal V Root;       // Ledge attachment, m.
            internal V Tangent;    // Alongshore unit direction.
            internal V Out;        // Seaward unit direction.
            internal float Radius; // Alongshore radius, m.
            internal float Reach;  // Seaward radius, m.
            internal float Rise;   // Height above the attachment, m.
            internal int Seed;     // Clump identity.
        }

        // p is a world point, m. Result is the Split influence.
        static float Split(V p)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            float x = (q.X - 846) / 162, z = (q.Z - 834) / 222;
            // Normalized cape offset.
            return 1 - S(.19f, 1, Sqrt(x * x + z * z));
        }

        // p is a world point, m. Return inland distance from the terminal face, m.
        static float TipDistance(V p)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            return .9701425f * (q.Z - 760) - .2425356f * (q.X - 830);
        }

        // p is a world position, m. island selects Weir Island.
        static float LandHeight(V p, bool island)
        {
            float h = (island ? 40 : 45) + 10.8f * Field(p, 132, 100) +
                      4.1f * Field(p, 71, 101); // Regional crest, m.
            h = Max(29, Min(57, h));
            if (island) return h;
            float cape = Split(p); // Cape influence.
            float ordinary = L(h, 86.5f + 2.4f * Field(p, 93, 102), cape);
            // Unbroken regional crest, m.
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            if (q.X < 779 || q.X > 889 || q.Z > 827) return ordinary;
            float d = TipDistance(p) + 1.27f * Field(p, 11.3f, 103) +
                      .61f * Field(p, 4.6f, 105);
            // Inland coordinate with broken step edges, m.
            float steps = 20.4f + 17.7f * S(10.7f, 13.1f, d) +
                          21.8f * S(24.2f, 27.1f, d) +
                          25.4f * S(40.6f, 44.9f, d);
            // Three surviving terminal platforms, m.
            return Min(ordinary, steps + 1.13f * Field(p, 17.3f, 104) +
                       .74f * Field(p, 4.7f, 106));
        }

        // polygon is the clockwise chart outline, m. i is a corner index.
        static V Miter(V[] polygon, int i)
        {
            int n = polygon.Length; // Polygon corner count.
            V a = Unit(polygon[i] - polygon[(i + n - 1) % n], X); // Incoming tangent.
            V b = Unit(polygon[(i + 1) % n] - polygon[i], Z); // Outgoing tangent.
            return (V.Cross(Y, a) + V.Cross(Y, b)) / Max(.32f, 1 + V.Dot(a, b));
        }

        // p is a chart corner, m. island selects the island polygon.
        static float GuideDepth(V p, bool island)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            if (island)
                return q.X >= 619 && q.X <= 741 && q.Z >= 259 ? 47 : 36;
            if (q.X < .1f) return 7.2f;
            if (q.X >= 419 && q.X <= 641 && q.Z >= 1059) return 40.5f;
            if (q.X >= 829 && q.X <= 871 && q.Z <= 771) return 17.7f;
            if (q.X < 90) return 29;
            if (q.Z < .1f) return 23;
            if ((Abs(q.X - 180) < .1f && Abs(q.Z - 830) < .1f) ||
                (Abs(q.X - 250) < .1f && Abs(q.Z - 930) < .1f) ||
                (Abs(q.X - 960) < .1f && Abs(q.Z - 1210) < .1f) ||
                (Abs(q.X - 1120) < .1f && Abs(q.Z - 1260) < .1f))
                return 54;
            return 37;
        }

        // r is a chart reach. Return signed vertical displacement, m.
        static float FaultChange(Reach r)
        {
            if (r.Island)
            {
                if (r.Id == 1) return 4.3f;
                if (r.Id == 6) return -4.3f;
                return 0;
            }
            switch (r.Id)
            {
                case 3: return 3.8f;
                case 8: return -5.4f;
                case 12: return 2.9f;
                case 17: return -3.6f;
                case 21: return 5.7f;
                case 25: return -3.4f;
                default: return 0;
            }
        }

        // r is a chart reach. Return designated rockfall frontage membership.
        static bool HasFall(Reach r)
        {
            if (r.Island)
                return r.Id == 0 || r.Id == 1 || r.Id == 3 ||
                       r.Id == 6 || r.Id == 8;
            switch (r.Id)
            {
                case 2: case 4: case 7: case 10: case 11: case 13:
                case 16: case 17: case 18: case 21: case 23: case 24: case 26:
                    return true;
                default: return false;
            }
        }

        // r is a chart edge. Construct broad planes and short angular returns.
        static void MakeFaces(Reach r)
        {
            if (!r.Island && r.Id == 18)
            {
                // Clockwise from the tip. Two returns divide the southern wall.
                r.Faces.Add(new Plane { A = 0, B = 24.7f, D0 = 4.8f, D1 = 5.4f, Bow = .63f });
                r.Faces.Add(new Plane { A = 24.7f, B = 28.1f, D0 = 5.4f, D1 = 11.8f, Corner = true });
                r.Faces.Add(new Plane { A = 28.1f, B = 71.9f, D0 = 11.8f, D1 = 10.7f, Bow = 1.13f });
                r.Faces.Add(new Plane { A = 71.9f, B = 75.6f, D0 = 10.7f, D1 = 4.1f, Corner = true });
                r.Faces.Add(new Plane { A = 75.6f, B = r.Length, D0 = 4.1f, D1 = 5.1f, Bow = .39f });
                return;
            }
            if (!r.Island && r.Id == 17)
            {
                // The long southern face continues around the chart vertex.
                r.Faces.Add(new Plane { A = 0, B = 56.7f, D0 = 5.1f, D1 = 6.7f, Bow = 1.09f });
                r.Faces.Add(new Plane { A = 56.7f, B = 61.2f, D0 = 6.7f, D1 = 12.3f, Corner = true });
                r.Faces.Add(new Plane { A = 61.2f, B = r.Length, D0 = 12.3f, D1 = 7.3f, Bow = 1.56f });
                return;
            }
            if (!r.Island && r.Id == 19)
            {
                r.Faces.Add(new Plane { A = 0, B = r.Length, D0 = 4.7f, D1 = 5.2f, Bow = .94f });
                return;
            }
            float x = 0; // Current facet start, m.
            int i = 0; // Facet identity.
            float depth = 3.4f + 4.9f * H(r.Seed, 130); // Initial recession, m.
            while (x < r.Length - .01f)
            {
                int key = r.Seed + i * 71; // Facet seed.
                float remain = r.Length - x; // Unassigned frontage, m.
                float width = 18.4f + 56.1f * H(key, 131); // Broad plane width, m.
                float turn = 2.4f + 4.1f * H(key, 132); // Return width, m.
                if (remain <= 75 && (remain < 42 || H(key, 133) < .57f))
                    width = remain;
                else if (remain - width - turn < 18)
                    width = remain > 42 ? remain - turn - 18.3f : remain;
                width = Min(remain, Max(18, width));
                if (remain - width < 20) width = remain;
                float end = x + width; // Facet end, m.
                float back = Max(2.1f, depth + 2.3f * R(key, 134)); // End setback, m.
                r.Faces.Add(new Plane
                {
                    A = x, B = end, D0 = depth, D1 = back,
                    Bow = .12f + 1.13f * H(key, 135)
                });
                if (end >= r.Length - .01f) break;
                float amount = 4.07f + 9.87f * H(key, 136); // Corner step, m.
                float next = back > 10 ? back - amount : back + amount;
                // Next facet recession, m.
                if (next < 2.1f) next = back + Min(amount, 8.3f);
                if (next > 19.7f) next = Max(2.1f, back - amount);
                float right = Min(r.Length, end + turn); // Return end, m.
                r.Faces.Add(new Plane
                {
                    A = end, B = right, D0 = back, D1 = next, Corner = true
                });
                x = right;
                depth = next;
                i++;
            }
        }

        // r is a reach. x is alongshore distance, m.
        // Return the principal plane recession, m.
        static float Plan(Reach r, float x)
        {
            float d = 4; // Fallback setback, m.
            foreach (Plane face in r.Faces) // face is a plan interval.
            {
                if (x > face.B + .001f) continue;
                float t = Sat((x - face.A) / Max(.01f, face.B - face.A));
                // Local plane fraction.
                d = L(face.D0, face.D1, t) + face.Bow * 4 * t * (1 - t);
                break;
            }
            float u = x / r.Length; // Edge fraction.
            float bay = S(.08f, .38f, u) * (1 - S(.64f, .94f, u));
            // Broad bay interior weight.
            V p = r.Edge(x); // World sampling point, m.
            float corner = S(0, 7.4f, Min(x, r.Length - x)); // Corner blend.
            float shared = 5.1f + 2.4f * Field(p, 57, 141); // Shared corner recession, m.
            return L(shared, d + r.Bay * bay, corner);
        }

        // r is a reach. x is chart-edge coordinate, m.
        static float Drainage(Reach r, float x)
        {
            if (!r.Gully && !(r.Island && r.Id == 1)) return 0;
            float centre = r.Length * (.47f + .07f * R(r.Seed, 142)); // Gully axis, m.
            float half = r.Length * .19f; // Drainage half-width, m.
            return 1 - S(.12f, 1, Abs(x - centre) / half);
        }

        // r is a reach. Add individual tapered failures to the existing plan.
        static void MakeCones(Reach r)
        {
            if (!r.Collapse || r.Border || r.Old) return;
            int count = r.Gully ? 1 : r.Length >= 118 ? 3 : 2; // Cone count.
            float[] widths = new float[count]; // Toe widths, m.
            float total = 0; // Combined frontage, m.
            for (int i = 0; i < count; i++) // i is a local failure.
            {
                widths[i] = r.Gully ? Min(57, .49f * r.Length) :
                            16.1f + 17.8f * H(r.Seed, 261 + i);
                total += widths[i];
            }
            bool overlap = count == 3 && H(r.Seed, 268) < .31f; // Joined pair flag.
            float separation = 15.2f + 4.3f * H(r.Seed, 269); // Intact wall length, m.
            float gaps = (count - 1) * separation; // Total inter-fan spacing, m.
            if (overlap) gaps -= separation + 3.2f;
            float scale = Min(1, (r.Length - 12 - gaps) / Max(1, total));
            // Available toe-width fraction.
            total = 0;
            for (int i = 0; i < count; i++) // i is a fitted cone.
            {
                widths[i] = Max(12, widths[i] * scale);
                total += widths[i];
            }
            float cursor = Max(3.1f, (r.Length - total - gaps) * .5f);
            // Leading intact frontage, m.
            for (int i = 0; i < count; i++) // i is a fitted failure.
            {
                int seed = r.Seed * 17 + i * 131; // Failure identity.
                float half = widths[i] * .5f; // Toe half-width, m.
                float centre = cursor + half; // Toe centre, m.
                if (r.Gully) centre = r.Length * (.47f + .07f * R(r.Seed, 142));
                float grade = Tan((30.6f + 6.9f * H(seed, 270)) * PI / 180);
                // Repose gradient, m/m.
                float room = r.Depth(centre) - 4.1f; // Maximum available recession, m.
                float start = Min(Plan(r, centre), Max(2, room - 12));
                // Proposed toe recession, m.
                float height = Min(8.2f + 15.7f * H(seed, 271),
                                   Max(8, (room - start) * grade));
                // Proposed cone height, m.
                r.Cones.Add(new Cone
                {
                    Centre = centre, Half = half,
                    Throat = 1.52f + 2.44f * H(seed, 272),
                    Rise = height, Grade = grade,
                    Shift = half * .21f * R(seed, 273),
                    Bite = 1.06f + 1.41f * H(seed, 274),
                    Reach = 8.3f + 9.2f * H(seed, 275),
                    Seed = seed
                });
                cursor += widths[i] + (overlap && i == 0 ? -3.2f : separation);
            }
        }

        // r is a reach. The fracture indices belong to the global sequence.
        void MakeJoints(Reach r)
        {
            if (r.Border || r.Old) return;
            float x = 8.3f + 10.1f * H(r.Seed, 280); // Initial joint coordinate, m.
            int number = 0; // Local joint identity.
            while (x < r.Length - 5)
            {
                int key = r.Seed * 37 + number; // Joint seed.
                V p = r.Edge(x); // Geological anchor, m.
                float h = LandHeight(p, r.Island); // Local crest, m.
                float y = L(Rim + 2, Max(Rim + 3, h - 3), H(key, 281));
                // Selected fracture elevation, m.
                float datum = y - Dip(p) - r.Throw -
                              (x > r.FaultX ? r.Change : 0); // Geological height, m.
                int first = 0; // Host bed index.
                while (first + 1 < BedCount && beds[first + 1].Floor < datum) first++;
                float choice = H(key, 282); // Fracture family selection.
                int kind = choice < .64f ? 0 : choice < .86f ? 1 : 2;
                // Hairline step, open fissure or lost corner.
                if (r.Change == 0 || Abs(x - r.FaultX) > 4)
                    r.Joints.Add(new Fracture
                    {
                        X = x, Kind = kind, First = first,
                        Count = kind == 1 ? 2 + (int)(2 * H(key, 283)) : 1,
                        Width = kind == 0 ? .18f : .41f + .77f * H(key, 284),
                        Depth = kind == 0 ? .31f + .57f * H(key, 285) :
                                .74f + 1.47f * H(key, 286),
                        Run = 4.1f + 10.8f * H(key, 287)
                    });
                number++;
                x += 9.2f + 20.4f * H(key, 288);
            }
        }

        // outline is the unchanged chart polygon, m. island selects the formation.
        // guides receives the clockwise interior terrain boundary, m.
        List<Reach> Reaches(V[] outline, bool island, V[] guides)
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
            float displacement = 0; // Accumulated fault throw, m.
            for (int i = 0; i < n; i++) // i is a clockwise chart edge.
            {
                int j = (i + 1) % n; // Following corner.
                int id = island ? i : (n - 2 - i + n) % n; // Original edge index.
                V q = SoundingWater.EN((p[i] + p[j]) * .5f); // Chart midpoint, m.
                bool border = !island && (q.X < .1f || q.Z < .1f ||
                              q.Z > SoundingWater.Height - .1f); // Chart closure.
                var r = new Reach
                {
                    A = p[i], B = p[j], GA = guides[i], GB = guides[j],
                    DA = depth[i], DB = depth[j], Length = V.Distance(p[i], p[j]),
                    Id = id, Island = island, Border = border,
                    Seed = (island ? 9000 : 1000) + id * 103,
                    Old = !island && (id == 14 || id == 15),
                    Gully = !island && (id == 11 || id == 24),
                    Cave = island ? id == 2 : id == 6 || id == 12 || id == 20,
                    Bay = island ? (id == 1 ? 17 : 0) :
                          id == 11 ? 19 : id == 24 ? 21 : 0,
                    Throw = displacement,
                    Remote = island ? id >= 4 && id <= 9 : q.X > 1000
                }; // Geological chart reach.
                r.Collapse = HasFall(r);
                r.Change = FaultChange(r);
                r.FaultX = r.Length * (.33f + .34f * H(r.Seed, 139));
                r.Slot = .53f + .69f * H(r.Seed, 290);
                r.Cut = 1.11f + 1.82f * H(r.Seed, 291);
                displacement += r.Change;
                MakeFaces(r);
                MakeCones(r);
                MakeJoints(r);
                result.Add(r);
            }
            return result;
        }

        // s is a coast station. x,d,y are alongshore, inland and vertical metres.
        static V RockPoint(Section s, float x, float d, float y)
        {
            float limit = s.Coast.Depth(x); // Available setback, m.
            return s.Coast.At(x, Max(.095f, Min(limit - .72f, d)), y);
        }

        // c is a rockfall. x is a chart-edge coordinate, m.
        // Return the height of its tapered upper perimeter above the rim, m.
        static float ConeHeight(Cone c, float x)
        {
            float dx = x - c.Centre; // Transverse distance from toe centre, m.
            if (Abs(dx) >= c.Half) return 0;
            float left = c.Centre - c.Half; // Left toe coordinate, m.
            float right = c.Centre + c.Half; // Right toe coordinate, m.
            float a = c.Centre + c.Shift - c.Throat; // Left throat coordinate, m.
            float b = c.Centre + c.Shift + c.Throat; // Right throat coordinate, m.
            float t = x < a ? Sat((x - left) / Max(.1f, a - left)) :
                      x > b ? Sat((right - x) / Max(.1f, right - b)) : 1;
            // Transverse taper.
            return c.Rise * t * (1.12f - .12f * t);
        }

        // s is a coast station. Find the tallest local cone at this station.
        static void ChooseCone(Section s)
        {
            if (s.Coast.Border || s.Coast.Old || s.CaveId != 0) return;
            foreach (Cone c in s.Coast.Cones) // c is a local failure.
            {
                float rise = ConeHeight(c, s.X); // Local rubble rise, m.
                if (rise <= s.FanRise) continue;
                s.Fall = c;
                s.FanRise = rise;
                s.FanU = (s.X - c.Centre) / c.Half;
            }
            if (s.Fall == null) return;
            float room = s.Coast.Depth(s.X) - 3.6f - s.Front;
            // Available dry recession, m.
            float ceiling = Max(0, s.RedTop - Rim - 1.3f); // Exposed rock allowance, m.
            s.FanRise = Min(s.FanRise, Min(ceiling, Max(0, room * s.Fall.Grade)));
            if (s.FanRise < .13f)
            {
                s.FanRise = 0;
                s.Fall = null;
            }
        }

        // r is a reach. p is a world anchor, m. family selects a notch horizon.
        // offset receives the local change in bed elevation, m.
        static float Notch(Reach r, V p, int family, out float offset)
        {
            V tangent = Unit(r.B - r.A, X); // Geological traverse direction.
            int seed = 5107 + family * 397; // Independent notch identity.
            float span = 43 + 6 * H(family, 5110); // Mean separation, m.
            float u = V.Dot(p, tangent) + 37 * H(r.Seed, seed);
            // Projected world coordinate, m.
            int id = (int)Floor(u / span); // Local rock interval.
            float width = 7.1f + 18.7f * H(id, seed + r.Seed);
            // Surviving notch length, m.
            float centre = (id + .5f) * span +
                           (span - width - 4) * .39f * R(id, seed + 1);
            // Centre of intact undercut, m.
            float dx = u - centre; // Distance from undercut centre, m.
            V anchor = p - tangent * dx; // World centre of the notch, m.
            float dip = Dip(p) - Dip(anchor); // Local geological change, m.
            offset = Max(-.71f, Min(.71f, .49f * R(id, seed + 2) +
                         .74f * dip + .19f * Field(p, 7.1f, seed + 3)));
            float edge = .5f * width - Abs(dx); // Interior distance, m.
            return S(0, Min(2.3f, .19f * width), edge);
        }

        // s is an intertidal station. Dry failures terminate at the salt rim.
        static void WetWall(Section s)
        {
            Reach r = s.Coast; // Supporting chart edge.
            float x = s.X; // Alongshore coordinate, m.
            V p = r.Edge(x); // World erosion anchor, m.
            float fine = Field(p, 1.83f, 150); // Fine erosion field.
            float broad = Field(p, 8.7f, 151); // Broad shelf field.
            float foot = .35f + .23f * fine; // Waterline recession, m.
            float front = r.Old ? 9.94f : s.Front; // Upper wall setback, m.
            float hollow = 1.89f + 2.61f * S(-.73f, .72f, Field(p, 12.7f, 152));
            // Wave-cut recess, m.
            float shelf = .27f + .64f * S(-.56f, .61f, Field(p, 3.83f, 153));
            // Surviving shelf fraction.
            float notchA = Notch(r, p, 0, out float da); // Lower cut and height drift, m.
            float notchB = Notch(r, p, 1, out float db); // Upper cut and height drift, m.
            float notchC = Notch(r, p, 2, out float dc); // Middle cut and height drift, m.
            float hump = .4f + .9f * S(-.61f, .62f,
                         .71f * Field(p, 5, 155) + .39f * Field(p, 2.2f, 156));
            // Connected weed-bearing boulder relief, m.
            s.Hump = hump;
            float cleft = S(.42f, .78f, Field(p, 2.8f, 157)) *
                          S(-.13f, .49f, Field(p, 13.7f, 158));
            // Narrow vertical fracture coverage.
            float hole = S(.32f, .73f, Field(p, 4.17f, 161)) *
                         S(.03f, .53f, Field(p, 8.7f, 162));
            // Isolated wave-excavated pocket coverage.
            float shell = 10.79f + .79f * Field(p, 3.4f, 159) +
                          .37f * Field(p, 1.7f, 160); // Shell-edge elevation, m.
            float lower = 5.32f + da; // Lower notch horizon, m.
            float middle = Max(lower + .63f, 7.03f + dc); // Middle horizon, m.
            float upper = Max(middle + .64f, 8.77f + db); // Upper horizon, m.
            float[] y =
            {
                Bottom, WeedLow,
                .53f + hump,
                1.16f + hump + .11f * broad,
                1.86f + hump + .17f * fine,
                2.79f + hump + .15f * broad,
                lower, lower + .29f * notchA,
                middle, middle + .26f * notchC,
                upper, upper + .34f * notchB,
                Max(upper + .44f, Min(11.86f, shell)), High, Rim
            }; // Ordered tidal sampling elevations, m.
            float[] d = new float[WetRows]; // Wave-eroded setbacks, m.
            d[0] = .11f;
            d[1] = foot;
            d[2] = L(foot, front, .15f + .06f * shelf);
            d[3] = L(foot, front, .31f + .11f * shelf);
            d[4] = L(foot, front, .49f + .12f * shelf);
            d[5] = L(foot, front, .79f + .13f * shelf) + .17f * hollow;
            for (int j = 6; j < WetRows; j++) // j is a worn-wall profile row.
            {
                float v = Sat((y[j] - 3.35f) / (Rim - 3.35f));
                // Relative height through the concavity.
                float curve = Sin(PI * v); // Continuous hollow profile.
                float a = S(3.81f, 6.07f, y[j]) * (1 - S(7.1f, 9.61f, y[j]));
                // Excavated pocket depth fraction.
                d[j] = front + hollow * curve * curve +
                       cleft * 2.37f * curve + hole * 2.94f * a;
            }
            d[6] += .72f * notchA;
            d[7] -= .59f * notchA;
            d[8] += .56f * notchC;
            d[9] -= .48f * notchC;
            d[10] += .81f * notchB;
            d[11] -= .63f * notchB;
            d[13] = front + .08f;
            d[14] = front;
            if (s.CaveId != 0)
            {
                float vault = 3.76f + 5.94f * Sqrt(Max(0, 1 - s.CaveU * s.CaveU))
                              + .12f * fine; // Intrados elevation, m.
                y[1] = .04f;
                y[2] = .17f;
                y[3] = .29f;
                y[4] = .41f + .07f * fine;
                y[5] = L(y[4], vault, .5f);
                y[6] = vault;
                d[2] = L(foot, front, .31f);
                d[3] = L(foot, front, .68f);
                d[4] = front + .27f;
                d[5] = front + .19f;
                d[6] = front - .07f;
                for (int i = 7; i < 13; i++) // i is a vault shoulder row.
                {
                    float t = (i - 6) / 7f; // Shoulder fraction.
                    y[i] = L(vault, High, t);
                    d[i] = front - .11f + .19f * Sin(PI * t);
                }
            }
            for (int i = 0; i < WetRows; i++) // i is a tidal row.
            {
                float depth = d[i]; // Final inland coordinate, m.
                if (i > 1 && i < 13 && s.CaveId == 0)
                    depth += .21f * Volume(p + Y * y[i], 3.37f, 154);
                if (i >= 3) depth += s.FaultCut * S(1, 5, y[i]);
                if (r.Old && i > 1)
                {
                    float grade = L(foot, 10.11f, Sat(y[i] / 12.7f));
                    // Original terrace bank coordinate, m.
                    float worn = grade + .39f * (depth - front) *
                                 S(2.7f, 5, y[i]) + .17f * broad;
                    // Reduced-depth wave erosion, m.
                    float slot = .41f + 12.46f * Sat(y[i] / 13.21f);
                    // Recess beneath the launch rails, m.
                    depth = L(worn, Max(worn, slot + .71f), s.Slip);
                    if (i == WetRows - 1) depth = L(10.04f, 12.71f, s.Slip);
                }
                if (r.Border)
                    depth = .18f + .27f * Sat(y[i] / Max(1, s.Height));
                s.Stone[i] = RockPoint(s, x, depth, y[i]);
            }
            if (s.CaveId == 0)
            {
                if (notchA == 0) s.Stone[7] = s.Stone[6];
                if (notchC == 0) s.Stone[9] = s.Stone[8];
                if (notchB == 0) s.Stone[11] = s.Stone[10];
            }
            s.Lower = r.Old ? s.At(22.9f, 15) : s.Stone[WetRows - 1];
        }

        // line is the connected clockwise shoreline.
        // Shared samples keep each cut continuous across triangle boundaries.
        static void Prepare(List<Section> line)
        {
            for (int i = 0; i < line.Count; i++) // i is a shoreline profile.
            {
                Section s = line[i]; // Current profile.
                Section a = line[(i + line.Count - 1) % line.Count];
                Section b = line[(i + 1) % line.Count]; // Neighbouring profiles.
                for (int j = 0; j < WetRows; j++) // j is an intertidal sample.
                {
                    V p = s.Stone[j]; // World-space rock point, m.
                    int low = Math.Max(0, j - 1); // Lower neighbouring row.
                    int high = Math.Min(WetRows - 1, j + 1); // Upper neighbouring row.
                    while (low > 0 && s.Stone[low] == p) low--;
                    while (high + 1 < WetRows && s.Stone[high] == p) high++;
                    V across = b.Stone[j] - a.Stone[j]; // Alongshore chord, m.
                    V rise = s.Stone[high] - s.Stone[low]; // Profile chord, m.
                    V normal = Unit(V.Cross(across, rise),
                                    Unit(Flat(s.Coast.Edge(s.X) - s.Rear), X));
                    // Averaged open-side normal.
                    float ledge = Sat(.49f + .51f * normal.Y +
                                  .18f * (s.Hump - .82f));
                    // Substrate support fraction.
                    Sample tide = TideSample(p, ledge, normal); // Shared tidal sample.
                    if (s.CaveId == 0)
                    {
                        tide.MudEdge = WeedLow - p.Y;
                        tide.ShellEdge = p.Y - s.Stone[12].Y;
                    }
                    if (s.Coast.Old && s.Slip > .01f && p.Y < WeedHigh)
                        tide.WeedEdge = L(tide.WeedEdge, WeedHigh - p.Y, s.Slip);
                    s.Tide[j] = tide;
                }
            }
        }

        // s is a coast station. Build dry rubble directly between its two
        // shared contacts, leaving the wave-cut wall below the rim untouched.
        static void FanSurface(Section s)
        {
            V foot = s.Lower; // Actual salt-rim contact, m.
            s.Fan[0] = foot;
            if (s.Fall == null || s.FanRise <= 0)
            {
                for (int j = 1; j < FanRows; j++) s.Fan[j] = foot; // j is a collapsed row.
                s.FanDepth = s.Front + s.FaultCut;
                return;
            }
            Cone c = s.Fall; // Dominant cone at this column.
            float h = s.FanRise; // Local cone height, m.
            float u = s.FanU; // Signed toe coordinate.
            float run = h / c.Grade; // Repose run, m.
            float baseDepth = s.Front + s.FaultCut; // Toe recession, m.
            float[] levels = { 0, .083f, .18f, .31f, .48f, .67f, .84f, 1 };
            // Sampling fractions biased towards the block apron.
            for (int j = 1; j < FanRows; j++) // j is a radial rubble sample.
            {
                float t = levels[j]; // Local vertical fraction.
                float y = Rim + h * t; // Surface elevation, m.
                float d = baseDepth + run * t; // Nominal surface setback, m.
                V q = s.At(d, y); // World-space erosion anchor, m.
                float spread = 1 - .71f * t; // Downhill channel spreading.
                float channel = 0; // Runnel depth, m.
                for (int k = 0; k < 3; k++) // k is a radiating runnel.
                {
                    float axis = ((k - 1) * .52f + .13f * R(c.Seed, 300 + k)) *
                                 spread + t * c.Shift / c.Half;
                    // Local channel axis, fraction.
                    float width = .047f + .052f * (1 - t); // Channel half-width fraction.
                    channel += (1 - S(.012f, width, Abs(u - axis))) *
                               (.58f + .77f * H(c.Seed, 304 + k));
                }
                float rough = 1.19f * Volume(q, 5.3f, c.Seed + 310) +
                              .57f * Volume(q, 3.07f, c.Seed + 311);
                // Local roughness, m.
                float bulge = (1 - u * u) * (1.04f + .91f * H(c.Seed, 312));
                // Seaward convexity of the cone, m.
                float weight = Min(1, h / 3.4f) * Sin(PI * t);
                // Fade at welded perimeter.
                d += weight * (rough + channel - bulge);
                s.Fan[j] = RockPoint(s, s.X, d, y);
            }
            s.Start = Rim + h;
            s.FanDepth = baseDepth + run;
            s.Lower = s.Fan[FanRows - 1];
        }

        // s is a coast station. y is elevation, m. Return a signed distance-like
        // field measured from the ragged diagonal outline of a fresh headwall.
        static float BreakField(Section s, float y)
        {
            float best = -100; // Best signed coverage, m.
            foreach (Cone c in s.Coast.Cones) // c is a potential headwall.
            {
                float top = Rim + c.Rise; // Nominal throat elevation, m.
                float v = (y - top) / c.Reach; // Vertical fracture coordinate.
                float axis = c.Centre + c.Shift + v * (.19f * c.Half);
                // Oblique headwall centre, m.
                float width = c.Throat + .24f * c.Half * (1 - Sat(v));
                // Variable exposed half-width, m.
                V p = s.Coast.Edge(s.X) + Y * y; // World erosion sample, m.
                float rough = .83f * Volume(p, 3.73f, c.Seed + 320) +
                              .47f * Volume(p, 1.89f, c.Seed + 321);
                // Broken perimeter relief, m.
                float horizontal = width - Abs(s.X - axis) + rough;
                // Signed transverse distance, m.
                float bottom = y - top + 1.57f + .24f * (s.X - axis);
                // Inclined lower boundary distance, m.
                float upper = top + c.Reach - y - .33f * (s.X - axis) + rough;
                // Inclined upper boundary distance, m.
                best = Max(best, Min(horizontal, Min(bottom, upper)));
            }
            return best;
        }

        // s is a coast station. y is elevation, m.
        static float BiteDepth(Section s, float y)
        {
            if (s.Coast.Cones.Count == 0) return 0;
            float field = BreakField(s, y); // Signed headwall outline, m.
            float depth = 1.27f; // Default excavation depth, m.
            foreach (Cone c in s.Coast.Cones) // c is a local failure.
                if (Abs(s.X - c.Centre) < c.Half) depth = c.Bite;
            return depth * S(-1.4f, .36f, field);
        }

        // s is a profile. index is a geological couplet number.
        // phase identifies the lower contact, lip or top.
        static float JointDepth(Section s, int index, int phase)
        {
            float result = 0; // Additional recession, m.
            foreach (Fracture j in s.Coast.Joints) // j is an individual fracture.
            {
                if (index < j.First || index >= j.First + j.Count) continue;
                float x = s.X - j.X; // Alongshore offset, m.
                float t = (index - j.First + .42f * phase) / Max(1, j.Count);
                // Relative fracture height.
                if (j.Kind == 0)
                {
                    float step = S(-j.Width, 0, x) * (1 - S(j.Run * .68f, j.Run, x));
                    // One displaced side with a long return.
                    result += j.Depth * step;
                }
                else if (j.Kind == 1)
                {
                    float width = j.Width * (.59f - .31f * Sat(t)); // Half-aperture, m.
                    result += j.Depth * (1 - S(width * .26f, width + .13f, Abs(x)));
                }
                else
                {
                    float extent = j.Run * .39f; // Lost corner length, m.
                    float weight = 1 - S(.14f, extent, Abs(x));
                    // Fracture plan coverage.
                    result += j.Depth * weight * (phase == 0 ? 1 : phase == 1 ? .43f : .08f);
                }
            }
            return result;
        }

        // s is a coast profile. y is elevation, m. x is alongshore distance, m.
        // Return the broad red-wall recession above the local cone, m.
        static float RegionalDepth(Section s, float x, float y)
        {
            Reach r = s.Coast; // Supporting chart reach.
            float height = Max(0, y - s.Start); // Height above exposed base, m.
            float room = Max(.1f, r.Depth(x) - s.FanDepth - 2.3f);
            // Available upper recession, m.
            float grade = Min(.24f, room / Max(1, s.RedTop - s.Start));
            // Overall retreat gradient, m/m.
            float d = s.FanDepth + height * grade; // Initial recession, m.
            if (!r.Island && (r.Id == 17 || r.Id == 18 || r.Id == 19))
            {
                float broad = s.Front + s.FaultCut +
                              Min(.177f * Max(0, y - Rim),
                                  Max(.2f, r.Depth(x) - s.Front - 3.7f));
                // Broad face continued behind local collapse, m.
                d = L(d, broad, S(0, 12.7f, height));
            }
            if (r.Old) d = 23.7f + .29f * height;
            return d;
        }

        // s is a coast station. bed is the global geological interval.
        // index is its sequence number. y,x are elevation and alongshore distance, m.
        // phase selects undercut, lip or upper contact. strength is remaining ledge fraction.
        static V BedPoint(Section s, Bed bed, int index, float y, float x,
                          int phase, float strength)
        {
            if (y <= s.Start + .001f) return s.Lower;
            if (y >= s.RedTop - .001f) return s.Upper;
            Reach r = s.Coast; // Supporting reach.
            float regional = RegionalDepth(s, x, y); // Mean face setback, m.
            V sample = r.At(x, regional, y); // Actual world erosion sample, m.
            float body = Field(sample, bed.Width, bed.Seed); // Independent bed plan.
            float small = Field(sample, 8.3f, bed.Seed + 1); // Local weathering.
            float retreat = 1.08f * body + .47f * small; // Bed-specific setback, m.
            float lip = bed.Projection * strength; // Surviving ledge depth, m.
            float rough = .29f * Volume(sample, 2.47f, bed.Seed + 3) +
                          .15f * Volume(sample, 1.39f, bed.Seed + 4) +
                          .63f * Volume(sample, 7.37f, bed.Seed + 5);
            // Short-range and broad rock relief, m.
            float broken = S(.07f, .55f, Field(sample, 2.27f, bed.Seed + 33));
            // Crumbled front coverage.
            float loss = bed.Strong ? 0 :
                         (.41f + 1.07f * H(index, 334)) * broken * strength;
            // Lost projecting rock, m.
            float relief = retreat + rough; // Contact relief, m.
            if (phase == 0) relief += .51f * lip;
            else if (phase == 1) relief += -.49f * lip + loss;
            else relief += -.19f * lip + .63f * loss;
            relief += JointDepth(s, index, phase);
            relief += BiteDepth(s, y);
            if (s.Channel > 0)
                relief += s.Channel * (.93f + .53f * Field(sample, 6.3f, 156));
            float d = regional + relief * (r.Old ? .49f : 1);
            // Final weathered contact recession, m.
            if (r.Border) d = .45f;
            return RockPoint(s, x, d, y);
        }

        // s is a coast station. bed describes the resistant horizon.
        // q is the contact anchor in world metres.
        static float LongLedge(Section s, Bed bed, V q)
        {
            V tangent = Unit(s.Coast.B - s.Coast.A, X); // Local traverse direction.
            float length = 48 + 64 * H(bed.Seed, 341); // Intact run length, m.
            float gap = 12.3f + 21.7f * H(bed.Seed, 342); // Eroded gap length, m.
            float period = length + gap; // Combined traverse length, m.
            float coordinate = V.Dot(q, tangent) + period * H(bed.Seed, 343) +
                               2.7f * Field(q, 36.3f, bed.Seed + 344);
            // World-space mineral traverse, m.
            float u = F(coordinate / period) * period; // Position in exposure, m.
            float intact = S(0, 3.21f, u) * (1 - S(length - 3.1f, length, u));
            // Continuous projecting reach.
            float remnant = .09f + .14f * S(-.5f, .44f,
                            Field(q, 9.1f, bed.Seed + 345));
            // Residual mineral fraction in the gaps.
            return L(remnant, 1, intact);
        }

        // s is a profile. a,b are lower and upper soft-bed contacts, m.
        // bed is its mineral interval. row and count identify interior samples.
        static V SoftPoint(Section s, V a, V b, Bed bed, int row, int count)
        {
            int key = bed.Seed + row * 83; // Independent interior-row identity.
            float t = (row + 1f) / (count + 1); // Nominal contact fraction.
            float jitter = count == 3 ? .031f : .047f; // Vertical fraction allowance.
            t += jitter * R(s.Seed, key + 601);
            V p = V.Lerp(a, b, t); // Interpolated inner contact, m.
            V inland = Unit(Flat(s.Rear - s.Coast.Edge(s.X)), Z);
            // Local retreat direction.
            V tangent = Unit(s.Coast.B - s.Coast.A, X); // Alongshore direction.
            float shift = s.Drift * R(s.Seed, key + 603);
            // Independent alongshore shift, m.
            float relief = .81f * Volume(p, 7.83f, bed.Seed + 610) +
                           .28f * Volume(p, 2.47f, key + 611) +
                           .13f * Volume(p, 1.69f, key + 612);
            // Independent soft-rock relief, m.
            float weight = Sin(PI * t) * (s.Coast.Old ? .46f : 1);
            // Welded contact weight.
            if (s.Coast.Border) return p;
            float d = V.Dot(Flat(p - s.Coast.Edge(s.X)), inland);
            // Current setback projected on the guide, m.
            float room = Flat(s.Rear - s.Coast.Edge(s.X)).Length();
            // Safe guide-ray extent, m.
            float movement = Max(.17f - d, Min(room - d - .71f, relief * weight));
            // Confined change in recession, m.
            return p + inland * movement + tangent * shift;
        }

        // s is a profile. datum is the geological volcanic contact, m.
        static float CapContact(Section s, float datum)
        {
            float top = s.Height - .67f; // Bedrock summit, m.
            if (!s.Coast.Island && (s.Coast.Id == 17 || s.Coast.Id == 18 ||
                s.Coast.Id == 20) && s.Height > 63)
            {
                float ratio = .291f + .026f * Field(s.Coast.Edge(s.X), 49.7f, 348);
                // Local volcanic share of the exposed cliff.
                float desired = top - ratio * s.Height; // Regional cap contact, m.
                datum = Max(top - .35f * s.Height,
                            Min(top - .25f * s.Height, L(datum, desired, .56f)));
            }
            return Max(s.Start, Min(top, datum));
        }

        // s is a coast station. Clip the global geological sequence at the
        // local cone perimeter and at the fixed volcanic contact.
        void Sediment(Section s)
        {
            Reach r = s.Coast; // Supporting reach.
            V p = r.Edge(s.X); // World anchor, m.
            float room = r.Depth(s.X) - s.FanDepth - 2.1f; // Retreat allowance, m.
            float retreat = Min(Max(.3f, room), Max(0, s.RedTop - s.Start) * .245f);
            // Upper wall retreat, m.
            float end = s.FanDepth + retreat + .48f * Field(p, 12.1f, 157);
            // Upper red contact setback, m.
            if (!r.Island && (r.Id == 17 || r.Id == 18 || r.Id == 19))
                end = RegionalDepth(s, s.X, s.RedTop) + .48f * Field(p, 12.1f, 157);
            if (r.Old) end = 23.7f + .29f * (s.RedTop - 15);
            if (r.Border) end = .45f;
            if (s.Cap > .01f)
            {
                float datum = ContactHeight + Dip(r.At(s.X, end, 0)) + s.Throw;
                // Actual volcanic contact, m.
                s.RedTop = CapContact(s, datum);
                s.Cap = Max(0, s.Height - .67f - s.RedTop);
            }
            s.Upper = RockPoint(s, s.X, end, s.RedTop);

            float plane = Dip(r.At(s.X, s.FanDepth + retreat * .43f, 0)) + s.Throw;
            // Regional geological elevation offset, m.
            int first = 0; // First potentially visible couplet.
            while (first + 1 < BedCount &&
                   beds[first + 1].Floor + plane < s.Start - 2.3f) first++;
            int last = first; // Last potentially visible couplet.
            while (last + 1 < BedCount &&
                   beds[last + 1].Floor + plane < s.RedTop + 2.3f) last++;
            s.First = first;
            s.Last = last;
            s.Dry = new V[BedRows * (last - first + 1)];
            float previous = s.Start; // Last accepted geological elevation, m.
            V prior = s.Lower; // Previous upper resistant contact, m.

            for (int i = first; i <= last; i++) // i is a global couplet.
            {
                Bed b = beds[i]; // Geological interval.
                int k = BedRows * (i - first); // Local contact offset.
                float shift = s.Drift * R(s.Seed, b.Seed + 8);
                // Independent horizontal sampling movement, m.
                float x = s.X + shift; // Contact coordinate, m.
                float t = Sat((b.Floor + plane - s.Start) /
                              Max(1, s.RedTop - s.Start)); // Nominal wall fraction.
                V q = r.At(x, s.FanDepth + retreat * t, 0); // World contact anchor, m.
                float sag = .46f * Field(q, 34.7f, b.Seed + 9) +
                            .17f * Field(q, 13.1f, b.Seed + 10);
                // Local sediment sag, m.
                float y = b.Floor + b.Soft + Dip(q) + s.Throw + sag;
                // Undercut elevation, m.
                float lens = Field(q, 28.4f, b.Seed + 12) +
                             .27f * Field(q, 9.7f, b.Seed + 11);
                // Along-bed persistence.
                float strength = b.Lens ? S(-.11f, .47f, lens) :
                                 .21f + .79f * S(-.64f, .43f, lens);
                // Resistant mineral survival fraction.
                float breakage = S(.18f, .61f, Field(q, 2.43f, b.Seed + 17));
                // Local missing fragment fraction.
                strength *= 1 - .87f * breakage;
                if (b.Strong) strength = LongLedge(s, b, q);
                float hard = b.Hard * strength; // Surviving resistant thickness, m.
                float opening = Min(b.Strong ? .29f : .17f, .24f * hard);
                // Undercut opening height, m.
                y = Max(previous, y);
                V under = BedPoint(s, b, i, y, x, 0, strength);
                // Lower resistant contact, m.
                V lip = BedPoint(s, b, i, y + opening, x, 1, strength);
                // Projecting lower edge, m.
                V top = BedPoint(s, b, i, y + hard,
                                 s.X + shift * .71f, 2, strength);
                // Upper resistant contact, m.
                if (hard < .055f) lip = top = under;
                if (b.Strong && strength > .99f && under != s.Lower &&
                    lip != s.Upper && !r.Border)
                {
                    V inland = Unit(Flat(r.Guide(x) - r.Edge(x)), Z);
                    // Local inward unit direction.
                    float depth = V.Dot(Flat(under - r.Edge(x)), inland);
                    // Actual back-wall setback, m.
                    float reach = Min(depth - .15f, b.Projection * (r.Old ? .49f : 1));
                    // Surviving physical projection, m.
                    if (reach > 0)
                        lip = under - inland * reach + Y * opening;
                }
                float thickness = under.Y - prior.Y; // Exposed soft thickness, m.
                int inner = r.Border || thickness <= 4 ? 0 : thickness > 8.7f ? 3 : 2;
                // Number of uneven interior rows.
                for (int j = 0; j < 3; j++) // j is a potential inner row.
                {
                    if (j < inner)
                        s.Dry[k + j] = SoftPoint(s, prior, under, b, j, inner);
                    else s.Dry[k + j] = under;
                }
                s.Dry[k + 3] = under;
                s.Dry[k + 4] = lip;
                s.Dry[k + 5] = top;
                prior = top;
                previous = Min(s.RedTop, y + hard);
            }
        }

        // s is a coast profile. The volcanic cap is divided into independently
        // offset block courses. All courses terminate against the soil.
        static void Summit(Section s)
        {
            Reach r = s.Coast; // Supporting reach.
            V p = r.Edge(s.X); // World sampling anchor, m.
            float depth = r.Depth(s.X); // Inland allowance, m.
            float denom = Max(.01f, Flat(r.Guide(s.X) - p).Length());
            // Physical guide ray length, m.
            float baseDepth = Flat(s.Upper - p).Length() * depth / denom;
            // Red contact recession, m.
            float cap = s.Cap; // Volcanic thickness, m.
            float top = s.Height - .67f; // Bedrock summit, m.
            float mineral = S(-.41f, .18f, Field(s.Upper, 9.31f, 350));
            // Pale mineral survival fraction.
            float contact = Min(cap, (.32f + .55f *
                            S(-.57f, .62f, Field(s.Upper, 17.7f, 351))) * mineral);
            // Pale contact thickness, m.
            s.Top[0] = s.Upper;
            if (cap > .03f)
            {
                s.Top[1] = RockPoint(s, s.X, baseDepth, s.RedTop + contact);
                float previous = s.RedTop + contact; // Last cap elevation, m.
                for (int j = 2; j < CapRows - 1; j++) // j is a volcanic block course.
                {
                    int key = 370 + j * 31; // Independent block field.
                    float size = 3.3f + 5.51f * H(j, 352); // Block width, m.
                    float x = s.X + s.Drift * .71f * R(s.Seed, key);
                    // Staggered cap sample, m.
                    V q = r.At(x, baseDepth, 0); // World plan coordinate, m.
                    float thickness = 3.17f + 4.83f * H(j, 353);
                    // Block course height, m.
                    float y = j == CapRows - 2 ? top :
                              Min(top, previous + thickness +
                              .47f * Field(q, 12.1f, key + 1)); // Upper contact, m.
                    float field = Field(q, size, key + 2); // Individual block recession.
                    float block = 1.89f * field + .71f * Field(q, 4.1f, key + 3);
                    // Flat-sided block offset, m.
                    float notch = 2.81f * S(.34f, .71f, Field(q, 6.2f, key + 4));
                    // Deep broken aperture, m.
                    float d = baseDepth + .034f * (y - s.RedTop) +
                              block + notch + .29f * Volume(q + Y * y, 2.9f, key + 5);
                    // Volcanic setback, m.
                    if (y <= previous + .01f)
                        s.Top[j] = s.Top[j - 1];
                    else s.Top[j] = RockPoint(s, x, d, y);
                    previous = y;
                }
            }
            else
            {
                for (int j = 1; j < CapRows - 1; j++) // j is a collapsed cap row.
                    s.Top[j] = s.Upper;
            }
            V last = s.Top[CapRows - 2]; // Last rock vertex, m.
            float d0 = Flat(last - p).Length() * depth / denom;
            // Rock edge setback, m.
            s.Top[CapRows - 1] = RockPoint(s, s.X, d0 + .43f, s.Height);
            V lip = s.Top[CapRows - 1]; // Soil edge, m.
            float distance = Max(.01f, Flat(s.Rear - lip).Length()); // Forest room, m.
            float a = Min(.46f, (.62f + 1.41f * H(s.Seed, 171)) / distance);
            // Front forest fraction.
            if (s.Cap > .3f) a = Min(.72f, Max(a, 4.13f / distance));
            float b = Min(.93f, a + (2.63f + 1.57f * H(s.Seed, 172)) / distance);
            // Rear forest fraction.
            s.Seat = V.Lerp(lip, s.Rear, a);
            s.Back = V.Lerp(lip, s.Rear, b);
            if (Terminal(s))
            {
                float room = Flat(s.Rear - lip).Length(); // Exposed bench width, m.
                float first = Min(.44f, 3.71f / Max(.1f, room)); // First rock bench.
                float second = Max(first, Min(.86f, first + 1.43f / Max(.1f, room)));
                // Broken inland riser.
                s.Seat = V.Lerp(lip, s.Rear, first);
                s.Back = V.Lerp(lip, s.Rear, second);
                s.Seat.Y = L(lip.Y, s.Rear.Y, .09f) + .49f * Field(s.Seat, 3.13f, 354);
                s.Back.Y = L(lip.Y, s.Rear.Y, .83f) + .76f * Field(s.Back, 4.17f, 355);
            }
        }

        // s is a profile. Return membership in the exposed terminal platforms.
        static bool Terminal(Section s)
        {
            Reach r = s.Coast; // Supporting reach.
            return !r.Island && (r.Id == 18 || r.Id == 19 || r.Id == 20) &&
                   TipDistance(r.Edge(s.X)) < 46.7f;
        }

        // r is a chart reach. x is alongshore distance, m.
        // seed is the sample identity. corner locks a principal plan break.
        // fault identifies a notch back. drift is row movement allowance, m.
        Section Wall(Reach r, float x, int seed, bool corner, bool fault, float drift)
        {
            V p = r.Edge(x); // World shoreline anchor, m.
            float limit = r.Depth(x); // Available inland coordinate, m.
            float gully = Drainage(r, x); // Gully membership.
            float height = LandHeight(p, r.Island) -
                           gully * (9.1f + 3.73f * H(r.Seed, 174));
            // Regional crest, m.
            if (r.Old) height = 26.1f + 1.53f * Field(p, 83, 175);
            if (r.Border) height = r.Guide(x).Y;
            bool tip = !r.Island && (r.Id == 18 || r.Id == 19 || r.Id == 20);
            // Terminal platform province.
            height = Max(tip ? 19.4f : 25, Min(90, height));
            float front = Plan(r, x); // Principal face recession, m.
            front = Max(1.94f, Min(limit - 5.3f, front));
            if (r.Old) front = 23.7f;
            if (r.Border) front = .45f;

            float centre = r.Length * .54f; // Cave axis, m.
            float half = 5.31f + 1.73f * H(r.Seed, 180); // Cave half-width, m.
            float u = (x - centre) / half; // Normalized arch coordinate.
            bool mouth = r.Cave && Abs(u) <= 1.0001f; // Opening membership.
            if (r.Cave)
            {
                float w = 1 - S(half, half + 5.3f, Abs(x - centre));
                // Cave shoulder fraction.
                front = L(front, Min(6.1f, limit - 9.3f), w);
            }
            float displacement = r.Throw + (x > r.FaultX ? r.Change : 0);
            // Cumulative fault throw, m.
            float cut = r.Change == 0 ? 0 :
                        r.Cut * (1 - S(r.Slot * .26f, r.Slot, Abs(x - r.FaultX)));
            // Fault notch recession, m.
            bool volcanic = !r.Island && !r.Border && !r.Old &&
                            r.Id >= 16 && r.Id <= 22 && Split(p) > .025f;
            // Geographic extent of the volcanic outcrop.
            float contact = ContactHeight + Dip(r.At(x, front + 4, 0)) + displacement;
            // Fixed geological contact elevation, m.
            float red = volcanic ? Min(height - .67f, contact) : height - .67f;
            // Exposed red sediment ceiling, m.
            if (volcanic && height > 63 && (r.Id == 17 || r.Id == 18 || r.Id == 20))
                red = Min(red, height * .75f - .67f);
            red = Max(Rim + .2f, red);
            float east = SoundingWater.EN(p).X; // Chart easting, m.
            var s = new Section
            {
                Coast = r, X = x, Seed = seed, Front = front, Height = height,
                RedTop = red, Start = r.Old ? 15 : Rim,
                Cap = Max(0, height - .67f - red),
                Channel = gully, Throw = displacement, FaultCut = cut,
                Corner = corner, Fault = fault,
                Drift = corner || fault || mouth || r.Border ? 0 : drift,
                Rear = r.Guide(x), CaveU = Max(-1, Min(1, u)),
                CaveId = mouth ? (r.Island ? 100 : 1) + r.Id : 0,
                Slip = r.Old ? 1 - S(4.2f, 8.1f, Abs(east - 553.6f)) : 0
            }; // Connected coast profile.
            ChooseCone(s);
            WetWall(s);
            FanSurface(s);
            Sediment(s);
            Summit(s);
            return s;
        }

        // line receives clockwise samples. r is a chart reach.
        // spacing scales remote intervals. serial is a stable identity counter.
        void SampleReach(List<Section> line, Reach r, float spacing, ref int serial)
        {
            var points = new List<float>(); // Forced coordinates, m.
            points.Add(0);
            if (!r.Border)
            {
                foreach (Plane face in r.Faces) // face is a principal plan facet.
                {
                    if (face.A > .01f) points.Add(face.A);
                    if (face.B < r.Length - .01f) points.Add(face.B);
                }
                foreach (Cone c in r.Cones) // c is a local collapse.
                {
                    points.Add(c.Centre - c.Half);
                    points.Add(c.Centre + c.Half);
                    points.Add(c.Centre + c.Shift - c.Throat);
                    points.Add(c.Centre + c.Shift + c.Throat);
                    points.Add(c.Centre);
                }
                foreach (Fracture j in r.Joints) // j is a localized joint.
                {
                    points.Add(j.X - j.Width * .57f);
                    points.Add(j.X);
                    if (j.Kind == 1) points.Add(j.X + j.Width * .57f);
                }
                if (r.Change != 0)
                {
                    points.Add(r.FaultX - r.Slot);
                    points.Add(r.FaultX - r.Slot * .26f);
                    points.Add(r.FaultX + r.Slot * .26f);
                    points.Add(r.FaultX + r.Slot);
                }
                if (r.Cave)
                {
                    float half = 5.31f + 1.73f * H(r.Seed, 180); // Arch half-width, m.
                    for (int i = 0; i <= 10; i++) // i is an arch station.
                        points.Add(r.Length * .54f + half * (i / 5f - 1));
                }
                if (!r.Island && (r.Id == 18 || r.Id == 20))
                {
                    float a = TipDistance(r.A), b = TipDistance(r.B);
                    // Inland coordinates of the terminal reach ends, m.
                    float[] steps = { 10.7f, 13.1f, 24.2f, 27.1f, 40.6f, 44.9f };
                    // Platform and riser boundaries, m.
                    foreach (float d in steps) // d is a terminal step coordinate, m.
                    {
                        float t = (d - a) / (b - a); // Reach fraction.
                        if (t > 0 && t < 1) points.Add(t * r.Length);
                    }
                }
                if (r.Old && r.Id == 14)
                {
                    float[] edges = { 545.5f, 549.4f, 553.6f, 557.8f, 559.7f };
                    // Slipway cut boundaries, chart metres east.
                    foreach (float e in edges) // e is a cutting station, m.
                        points.Add((560 - e) * r.Length / 140);
                }
            }
            points.Add(r.Length);
            points.Sort();
            var anchors = new List<float>(); // Unique geometric coordinates, m.
            foreach (float x in points) // x is a proposed shore coordinate, m.
            {
                if (x < 0 || x > r.Length) continue;
                if (r.Change != 0 && Abs(x - r.FaultX) < r.Slot * .255f) continue;
                if (anchors.Count == 0 || x - anchors[anchors.Count - 1] > .035f)
                    anchors.Add(x);
            }
            if (anchors[anchors.Count - 1] < r.Length) anchors.Add(r.Length);

            for (int i = 0; i + 1 < anchors.Count; i++) // i is a forced interval.
            {
                float a = anchors[i], b = anchors[i + 1]; // Interval limits, m.
                float mid = (a + b) * .5f; // Midpoint, m.
                bool fan = false; // Protected rubble resolution flag.
                foreach (Cone c in r.Cones) // c is an individual cone.
                    if (Abs(mid - c.Centre) < c.Half) fan = true;
                float factor = Max(1, spacing / 1.66f); // Fallback sampling multiplier.
                float step = r.Border ? 48 : fan ? 2.19f * Min(1.55f, factor) :
                             r.Remote ? 3.11f * spacing :
                             3.17f * Min(2.13f, factor);
                // Alongshore sampling distance, m.
                int n = Math.Max(1, (int)Ceiling((b - a) / step)); // Sample count.
                float width = (b - a) / n; // Mean sample spacing, m.
                for (int j = 0; j < n; j++) // j is a local sample.
                {
                    float x = a + (j + (j == 0 ? 0 : .13f * R(r.Seed + i, j + 182)))
                              * width; // Alongshore position, m.
                    bool fault = r.Change != 0 &&
                                 Abs(Abs(x - r.FaultX) - r.Slot * .26f) < .045f;
                    // Inner notch station flag.
                    line.Add(Wall(r, x, serial++, j == 0, fault, width * .29f));
                }
            }
        }

        // a,b are adjacent sections. Fill the old village terrace where needed.
        void Terrace(Section a, Section b)
        {
            V p = a.Stone[WetRows - 1], q = b.Stone[WetRows - 1]; // Rim edge, m.
            V l = a.Coast.Old ? a.At(L(10.11f, 12.86f, a.Slip), 12.7f) : p;
            // First lip, m.
            V r = b.Coast.Old ? b.At(L(10.11f, 12.86f, b.Slip), 12.7f) : q;
            // Second lip, m.
            V u = a.Coast.Old ? a.At(15.2f, 13.57f) : p; // First terrace, m.
            V v = b.Coast.Old ? b.At(15.2f, 13.57f) : q; // Second terrace, m.
            V m = a.Coast.Old ? a.At(20.7f, 14.53f) : p; // First back edge, m.
            V n = b.Coast.Old ? b.At(20.7f, 14.53f) : q; // Second back edge, m.
            Q(Rock, p, q, r, l, V.Zero);
            Q(Soil, l, r, v, u, V.Zero);
            Q(Soil, u, v, n, m, V.Zero);
            Q(Soil, m, n, b.Lower, a.Lower, V.Zero);
        }

        // p,q,r,t are clockwise wall corners, m. u,v are surface fractions.
        static V Patch(V p, V q, V r, V t, float u, float v) =>
            V.Lerp(V.Lerp(p, q, u), V.Lerp(t, r, u), v);

        // a,b are triangle corners, m. x,y are signed contour distances, m.
        static V MineralCrossing(V a, V b, float x, float y)
        {
            if (x == 0) return a;
            if (y == 0) return b;
            if (x < 0)
            {
                (a, b) = (b, a);
                (x, y) = (y, x);
            }
            return V.Lerp(a, b, Sat(x / (x - y)));
        }

        // mat is the surrounding sediment. a,b,c are actual triangle vertices, m.
        // x,y,z are the signed fresh-break field at those vertices, m.
        // The cut edge follows the interpolated contour through the triangles.
        void MineralTriangle(string mat, V a, V b, V c, float x, float y, float z)
        {
            bool l = x >= 0, m = y >= 0, r = z >= 0; // Headwall coverage flags.
            if (l == m && m == r)
            {
                Tri(l ? Scar : mat, a, b, c, V.Zero);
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
            V p = MineralCrossing(a, b, x, y); // First cut vertex, m.
            V q = MineralCrossing(a, c, x, z); // Second cut vertex, m.
            string one = x >= 0 ? Scar : mat; // Isolated triangle finish.
            string two = x >= 0 ? mat : Scar; // Remaining polygon finish.
            Tri(one, a, p, q, V.Zero);
            Tri(two, p, b, c, V.Zero);
            Tri(two, p, c, q, V.Zero);
        }

        // mat is the bed finish. p,q,r,t are clockwise contact vertices, m.
        // seed selects local relief. inward is the local inland unit direction.
        void BrokenFace(string mat, V p, V q, V r, V t, int seed, V inward)
        {
            float u = .29f + .41f * H(seed, 196); // Interior horizontal fraction.
            float v = .31f + .39f * H(seed, 197); // Interior vertical fraction.
            V centre = Patch(p, q, r, t, u, v); // Undisplaced interior point, m.
            float amplitude = .16f + .44f * H(seed, 198); // Erosion amplitude, m.
            centre += inward * (amplitude * Volume(centre, 1.73f, 199));
            Tri(mat, p, q, centre, V.Zero);
            Tri(mat, q, r, centre, V.Zero);
            Tri(mat, r, t, centre, V.Zero);
            Tri(mat, t, p, centre, V.Zero);
        }

        // a,b are adjacent profiles. k is the lower global contact index.
        // p,q,r,t are the four corresponding physical corners, m.
        void Course(Section a, Section b, int k, V p, V q, V r, V t)
        {
            if (p == t && q == r) return;
            int index = Math.Max(0, Math.Min(BedCount - 1, (k + 1) / BedRows));
            // Geological interval identity.
            int phase = ((k % BedRows) + BedRows) % BedRows;
            // Contact interval identity.
            Bed bed = beds[index]; // Global geological description.
            V centre = (p + q + r + t) * .25f; // World mineral sample, m.
            bool soft = phase < 3 || phase == 5; // Soft interval membership.
            string mat = soft && bed.Sandy ? Sand : Rock; // Sediment finish.
            if (a.Coast.Border && b.Coast.Border) mat = Soil;
            int seed = a.Seed * 97 + k * 31; // Local relief identity.
            V inward = Unit(Flat(a.Rear + b.Rear - p - q), Z); // Inland unit axis.
            float height = Min(t.Y - p.Y, r.Y - q.Y); // Shared interval height, m.
            float width = Flat(q - p).Length(); // Lower interval width, m.

            if (a.Coast.Cones.Count != 0 || b.Coast.Cones.Count != 0)
            {
                float x = BreakField(a, p.Y), y = BreakField(b, q.Y);
                // Lower signed fracture distances, m.
                float z = BreakField(b, r.Y), w = BreakField(a, t.Y);
                // Upper signed fracture distances, m.
                if (Max(Max(x, y), Max(z, w)) >= 0)
                {
                    MineralTriangle(mat, p, q, r, x, y, z);
                    MineralTriangle(mat, p, r, t, x, z, w);
                    return;
                }
            }

            if (phase == 4 && bed.Double && height > .71f &&
                Field(centre, 17.4f, bed.Seed + 54) > -.21f)
            {
                V l = V.Lerp(p, t, .47f) + inward * .23f; // Split left contact, m.
                V m = V.Lerp(q, r, .47f) + inward * .23f; // Split right contact, m.
                Q(mat, p, q, m, l, V.Zero);
                Q(mat, l, m, r, t, V.Zero);
                return;
            }
            if (soft && height > 2.1f && width > .83f &&
                !a.Coast.Border && !b.Coast.Border &&
                H(seed, 202) < .17f)
            {
                BrokenFace(mat, p, q, r, t, seed, inward);
                return;
            }
            if ((seed & 1) == 0) Q(mat, p, q, r, t, V.Zero);
            else
            {
                Tri(mat, p, q, t, V.Zero);
                Tri(mat, q, r, t, V.Zero);
            }
        }

        // s is one complete exposed fault margin.
        static List<V> FaultMargin(Section s)
        {
            var result = new List<V>(); // Ordered fault-margin vertices, m.
            result.Add(s.Lower);
            for (int i = 0; i < s.Dry.Length; i++) // i is a sedimentary contact.
            {
                V p = s.Dry[i]; // Actual margin point, m.
                if (p != result[result.Count - 1]) result.Add(p);
            }
            for (int i = 0; i < CapRows; i++) // i is a summit contact.
            {
                V p = s.Top[i]; // Actual cap point, m.
                if (p != result[result.Count - 1]) result.Add(p);
            }
            return result;
        }

        // a,b are the two inner edges of the eroded fault.
        // Advance by elevation, so thrown contacts never cross each other.
        void FaultWall(Section a, Section b)
        {
            List<V> left = FaultMargin(a), right = FaultMargin(b);
            // Actual ordered margins, m.
            int i = 0, j = 0; // Current vertices on the two margins.
            V outward = Unit(Flat(a.Coast.Edge(a.X) - a.Rear), X);
            // Open side of the fault back.
            while (i + 1 < left.Count || j + 1 < right.Count)
            {
                V p = left[i], q = right[j]; // Current bridge edge, m.
                bool advance = j + 1 >= right.Count ||
                               (i + 1 < left.Count && left[i + 1].Y <= right[j + 1].Y);
                // Lower next contact selection.
                V next = advance ? left[i + 1] : right[j + 1]; // Next bridge vertex, m.
                float y = (p.Y + q.Y + next.Y) / 3; // Triangle centroid height, m.
                string mat = y > Max(a.RedTop, b.RedTop) ? Basalt :
                             y < Max(a.Start, b.Start) + 2.2f ? Scree : Rock;
                // Fault-wall mineral.
                Tri(mat, p, q, next, outward);
                if (advance) i++;
                else j++;
            }
        }

        // a,b are neighbouring clockwise stations.
        void GridCell(Section a, Section b)
        {
            bool mouth = a.CaveId != 0 && a.CaveId == b.CaveId;
            // Open vault membership.
            for (int j = 0; j + 1 < WetRows; j++) // j is a tidal interval.
            {
                if (mouth && (j == 4 || j == 5)) continue;
                if (a.Stone[j] == a.Stone[j + 1] &&
                    b.Stone[j] == b.Stone[j + 1]) continue;
                TideQuad(Rock, a.Tide[j], b.Tide[j],
                         b.Tide[j + 1], a.Tide[j + 1], V.Zero);
            }

            if (a.Coast.Old || b.Coast.Old) Terrace(a, b);
            if (a.FanRise > 0 || b.FanRise > 0)
            {
                for (int j = 0; j + 1 < FanRows; j++) // j is a dry cone interval.
                {
                    V p = a.Fan[j], q = b.Fan[j]; // Lower edge, m.
                    V r = b.Fan[j + 1], t = a.Fan[j + 1]; // Upper edge, m.
                    Q(Scree, p, q, r, t, V.Zero);
                }
            }

            bool fault = a.Fault && b.Fault && a.Coast == b.Coast &&
                         a.X < a.Coast.FaultX && b.X > a.Coast.FaultX;
            // Opposite margins of the fault slot.
            if (fault) FaultWall(a, b);
            else
            {
                int first = BedRows * Math.Min(a.First, b.First) - 1;
                // Lower contact bound.
                int last = BedRows * (Math.Max(a.Last, b.Last) + 1);
                // Upper contact bound.
                V p = a.Lower, q = b.Lower; // Initial lower contact edge, m.
                for (int k = first; k < last; k++) // k is a geological interval.
                {
                    V t = a.Contact(k + 1), r = b.Contact(k + 1); // Upper contacts, m.
                    Course(a, b, k, p, q, r, t);
                    p = t;
                    q = r;
                }

                for (int j = 0; j < CapRows - 1; j++) // j is a summit interval.
                {
                    V l = a.Top[j], r = b.Top[j]; // Lower volcanic edge, m.
                    V u = a.Top[j + 1], v = b.Top[j + 1]; // Upper edge, m.
                    if (l == u && r == v) continue;
                    string mat = j == CapRows - 2 ? Soil : j == 0 ? Salt : Basalt;
                    // Volcanic contact or massive cap finish.
                    if (j == 0 && Field((l + r) * .5f, 7.19f, 403) < -.29f)
                        mat = Basalt;
                    if (j == CapRows - 2 && (Terminal(a) || Terminal(b)))
                        mat = Max(a.Cap, b.Cap) > .3f ? Basalt : Rock;
                    Q(mat, l, r, v, u, V.Zero);
                }
            }

            V left = a.Top[CapRows - 1], right = b.Top[CapRows - 1];
            // Soil contact edge, m.
            if (Terminal(a) || Terminal(b))
            {
                float datum = ContactHeight + Dip((left + right) * .5f) +
                              (a.Throw + b.Throw) * .5f;
                // Local volcanic contact, m.
                string low = (left.Y + right.Y) * .5f >= datum ? Basalt : Rock;
                // Exposed leading bench mineral.
                string high = (a.Back.Y + b.Back.Y) * .5f >= datum ? Basalt : Rock;
                // Exposed rear bench mineral.
                Q(low, left, right, b.Seat, a.Seat, Y);
                Q(high, a.Seat, b.Seat, b.Back, a.Back, Y);
                Q(high, a.Back, b.Back, b.Rear, a.Rear, Y);
            }
            else
            {
                Q(Soil, left, right, b.Seat, a.Seat, Y);
                Q(Soil, a.Seat, b.Seat, b.Back, a.Back, Y);
                Q(Soil, a.Back, b.Back, b.Rear, a.Rear, Y);
            }
        }

        // mouth is the ordered set of actual open wall stations.
        // The same three vertices form each jamb and the adjacent exterior wall.
        // A shared middle row closes the back against both jambs.
        void Cave(List<Section> mouth)
        {
            if (mouth.Count < 3) return;
            const int steps = 5; // Inward excavation intervals.
            int n = mouth.Count, last = n - 1; // Mouth count and terminal index.
            V tangent = Unit(Flat(mouth[last].Stone[4] - mouth[0].Stone[4]), X);
            // Across-mouth unit direction.
            V face = V.Cross(tangent, Y); // Seaward unit direction.
            V[,,] mesh = new V[steps + 1, n, 3]; // Floor, jamb and roof points, m.
            for (int j = 0; j <= steps; j++) // j is an excavation station.
            {
                float u = (float)j / steps; // Inward travel fraction.
                for (int i = 0; i < n; i++) // i is a transverse station.
                {
                    Section s = mouth[i]; // Exterior profile.
                    float x = s.X - s.CaveU * 1.37f * u; // Narrowed passage coordinate, m.
                    float depth = Min(10.7f, s.Coast.Depth(x) - s.Front - 1.3f);
                    // Safe excavation distance, m.
                    float floor = s.Stone[4].Y - 1.23f * S(0, 1, u); // Floor elevation, m.
                    float roof = s.Stone[6].Y -
                                 u * (1.52f + .43f * Abs(s.CaveU)) +
                                 .19f * Sin(PI * u) * R(s.Seed, 210 + j);
                    // Intrados elevation, m.
                    for (int k = 0; k < 3; k++) // k is a vertical passage sample.
                    {
                        float h = L(floor, roof, k * .5f); // Passage elevation, m.
                        float d = s.Front + depth * u + .16f * (1 - k);
                        // Passage setback, m.
                        mesh[j, i, k] = j == 0 ? s.Stone[4 + k] :
                                        s.Coast.At(x, d, h);
                    }
                }
            }
            for (int j = 0; j < steps; j++) // j is an excavation strip.
            {
                string mat = j == 0 ? Wet : Mud; // Darkening interior finish.
                for (int i = 0; i < last; i++) // i is a transverse interval.
                {
                    Q(mat, mesh[j, i, 2], mesh[j, i + 1, 2],
                      mesh[j + 1, i + 1, 2], mesh[j + 1, i, 2], -Y);
                    Q(Mud, mesh[j, i, 0], mesh[j, i + 1, 0],
                      mesh[j + 1, i + 1, 0], mesh[j + 1, i, 0], Y);
                }
                for (int k = 0; k < 2; k++) // k is a jamb interval.
                {
                    Q(mat, mesh[j, 0, k], mesh[j + 1, 0, k],
                      mesh[j + 1, 0, k + 1], mesh[j, 0, k + 1], tangent);
                    Q(mat, mesh[j, last, k], mesh[j + 1, last, k],
                      mesh[j + 1, last, k + 1], mesh[j, last, k + 1], -tangent);
                }
            }
            for (int i = 0; i < last; i++) // i is a back-wall interval.
            for (int k = 0; k < 2; k++) // k is a back-wall vertical strip.
                Q(Mud, mesh[steps, i, k], mesh[steps, i + 1, k],
                  mesh[steps, i + 1, k + 1], mesh[steps, i, k + 1], face);
        }

        // a,b,c are plan points, m. Return signed doubled area, square m.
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
            float ca = V.DistanceSquared(c, a); // Remaining edge length squared, square m.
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

        // p,q,r,t are the actual paired triangle corners, m.
        // x,y are alongshore and vertical surface fractions.
        static V Seat(V p, V q, V r, V t, float x, float y) =>
            x >= y ? p * (1 - x) + q * (x - y) + r * y :
                     p * (1 - y) + r * x + t * (y - x);

        // a,b are supporting columns. j selects a tidal surface interval.
        // x,y are alongshore and profile fractions.
        static V Seat(Section a, Section b, int j, float x, float y) =>
            Seat(a.Stone[j], b.Stone[j], b.Stone[j + 1], a.Stone[j + 1], x, y);

        // a,b are supporting profiles. j is the shelf interval.
        // u,v are local triangle coordinates. Return signed weed coverage, m.
        static float WeedSeat(Section a, Section b, int j, float u, float v)
        {
            float p = a.Tide[j].WeedEdge, q = b.Tide[j].WeedEdge;
            // Lower contour values, m.
            float r = b.Tide[j + 1].WeedEdge, t = a.Tide[j + 1].WeedEdge;
            // Upper contour values, m.
            return u >= v ? p * (1 - u) + q * (u - v) + r * v :
                            p * (1 - v) + r * u + t * (v - u);
        }

        // line is a clockwise coast. start is a colony's first supporting interval.
        // bank is the corresponding collision polygon, m.
        void WeedColony(List<Section> line, int start, V[] bank)
        {
            Section first = line[start]; // Colony's first supporting profile.
            if (first.Coast.Border || first.CaveId != 0 || first.Hump < .79f ||
                first.Slip > .1f || H(first.Seed, 400) > .34f) return;
            int seed = first.Seed * 19; // Colony identity.
            int count = 4 + (int)(6 * H(seed, 401)); // Overlapping cushion count.
            float radius = 1.09f + 1.31f * H(seed, 402); // Mean plan radius, m.
            float distance = .41f; // Travel within supporting interval, m.
            int at = start; // Current supporting interval.
            var colony = new List<Mound>(count); // Complete connected colony.
            for (int i = 0; i < count; i++) // i is a cushion in the colony.
            {
                int key = seed + i * 37; // Individual cushion identity.
                Section a = line[at], b = line[(at + 1) % line.Count];
                // Bracketing shoreline profiles.
                float length = Flat(b.Stone[3] - a.Stone[3]).Length();
                // Supporting chord length, m.
                int traversed = 0; // Interval advance count.
                while (distance > length && traversed++ < 12)
                {
                    distance -= length;
                    at = (at + 1) % line.Count;
                    a = line[at]; b = line[(at + 1) % line.Count];
                    length = Flat(b.Stone[3] - a.Stone[3]).Length();
                }
                if (length < .05f || a.Coast != first.Coast || b.Coast != first.Coast ||
                    a.CaveId != 0 || b.CaveId != 0 || Max(a.Slip, b.Slip) > .1f) break;
                float u = Sat(distance / length); // Alongshore seat fraction.
                float v = .23f + .43f * H(key, 403); // Shelf seat fraction.
                float hump = L(a.Hump, b.Hump, u); // Supporting uplift, m.
                if (hump < .61f || WeedSeat(a, b, 2, u, v) < .59f) break;
                V p = Seat(a, b, 2, u, v); // Actual substrate attachment, m.
                V t = Unit(Flat(b.Stone[3] - a.Stone[3]), X);
                // Local blanket direction.
                V f = V.Cross(t, Y); // Local seaward unit axis.
                float room = -BellWater.Gap(Flat(p), bank); // Safe plan radius, m.
                float size = Min(2.5f, radius * (.89f + .21f * H(key, 404)));
                // Individual alongshore radius, m.
                float reach = Min(.77f * room, size * (.43f + .23f * H(key, 405)));
                // Individual cross-shelf radius, m.
                if (size < 1 || reach < .39f || room < 1.09f) break;
                float rise = Min(.47f, size * (.19f + .13f * H(key, 406)));
                // Low blanket thickness, m.
                bool inside = true; // Entire proposed shoulder is weed-bearing.
                for (int k = 0; k < 6; k++) // k is a shoulder test direction.
                {
                    float angle = Tau * k / 6; // Bearing, radians.
                    V q = p + t * (size * Cos(angle)) + f * (reach * Sin(angle));
                    // Proposed outer shoulder, m.
                    q.Y += rise;
                    if (BellWater.Gap(Flat(q), bank) > -.08f ||
                        TideSample(q, .87f).WeedEdge < .05f)
                    {
                        inside = false;
                        break;
                    }
                }
                if (!inside) break;
                colony.Add(new Mound
                {
                    Root = p, Tangent = t, Out = f, Radius = size, Reach = reach,
                    Rise = rise, Seed = key
                });
                distance += size * (.83f + .23f * H(key, 407));
            }
            if (colony.Count >= 4) mounds.Add(colony.ToArray());
        }

        // a,b are adjacent coast samples. bank is their collision polygon, m.
        void FootDetail(Section a, Section b, V[] bank)
        {
            if (a.Coast.Border || b.Coast.Border || a.CaveId != 0 || b.CaveId != 0)
                return;
            V t = Unit(Flat(b.Stone[1] - a.Stone[1]), X); // Coast tangent.
            int seed = a.Seed; // Stable detail identity.
            float width = Flat(b.Stone[1] - a.Stone[1]).Length(); // Interval width, m.
            if (width < .29f) return;
            bool tongue = (a.FanRise > 1 || b.FanRise > 1) &&
                          H(seed, 413) < .49f; // Washed low block tongue.
            if ((tongue || H(seed, 414) < .17f) && Max(a.Slip, b.Slip) < .1f)
            {
                int j = H(seed, 415) < .68f ? 3 : 4; // Rock shelf index.
                V p = Seat(a, b, j, .23f + .54f * H(seed, 416), .44f);
                // Exact bedrock contact, m.
                float room = -BellWater.Gap(Flat(p), bank); // Chart clearance, m.
                float radius = Min(room * .67f, .47f + 1.38f * H(seed, 417));
                // Safe stone radius, m.
                if (radius > .33f)
                    falls.Add(new Fall
                    {
                        Root = p, Tangent = t, Size = radius,
                        Rise = Min(Max(.31f, 4 - p.Y), radius * .93f),
                        Seed = seed, Dark = a.Cap > 3 && H(seed, 418) < .42f
                    });
            }

            if (a.FanRise > .43f || b.FanRise > .43f)
            {
                int n = 1 + (int)(2 * H(seed, 419)); // Small slope fragments.
                for (int i = 0; i < n; i++) // i is a slope seat.
                {
                    float level = Pow(H(seed + i, 420), 1.71f); // Uphill placement fraction.
                    int j = Math.Min(FanRows - 2, (int)(level * (FanRows - 1)));
                    // Dry rubble interval.
                    V p = Seat(a.Fan[j], b.Fan[j], b.Fan[j + 1], a.Fan[j + 1],
                               .24f + .51f * H(seed + i, 421), .47f);
                    // Actual rubble contact, m.
                    float room = -BellWater.Gap(Flat(p), bank); // Chart clearance, m.
                    float size = Min(.58f * room,
                                 .25f + 1.17f * H(seed + i, 422) * (1 - .73f * level));
                    // Fragment radius, m.
                    if (size < .25f) continue;
                    chips.Add(new Fall
                    {
                        Root = p, Tangent = t, Size = size,
                        Rise = size * (.89f + .53f * H(seed + i, 423)),
                        Seed = seed * 73 + i, Rubble = true
                    });
                }
            }

            if (a.Cap > 3 && b.Cap > 3 && Field(a.Upper, 14.7f, 424) > .27f)
            {
                V p = V.Lerp(a.Upper, b.Upper, .43f); // Red ledge contact, m.
                float size = .56f + 1.14f * H(seed, 425); // Fallen basalt radius, m.
                fans.Add(new Fall
                {
                    Root = p, Tangent = t, Size = size, Rise = 1.21f * size,
                    Seed = seed + 51000, Dark = true
                });
            }

            if ((Terminal(a) || Terminal(b)) && H(seed, 428) < .46f)
            {
                V p = V.Lerp(a.Seat, b.Seat, .23f + .53f * H(seed, 429));
                // Broken bench contact, m.
                float size = .77f + 1.34f * H(seed, 430); // Slab radius, m.
                fans.Add(new Fall
                {
                    Root = p, Tangent = t, Size = size, Rise = size * .81f,
                    Seed = seed + 61000,
                    Dark = p.Y > ContactHeight + Dip(p) + a.Throw
                });
            }

            if (a.Fault || b.Fault)
            {
                for (int i = 0; i < 3; i++) // i is a fault-floor fragment.
                {
                    V p = V.Lerp(a.Lower, b.Lower, (i + .5f) / 3);
                    // Fault floor contact, m.
                    float size = .37f + .49f * H(seed, 426 + i); // Radius, m.
                    fans.Add(new Fall
                    {
                        Root = p, Tangent = t, Size = size, Rise = size * 1.27f,
                        Seed = seed * 3 + i
                    });
                }
            }
        }

        // line is a reach's actual coastline samples. c is a rubble cone.
        // Return a point on the exact supporting triangle at x metres alongshore
        // and y metres above the dry toe.
        static V FanSeat(List<Section> line, Cone c, float x, float y)
        {
            Section a = line[0], b = line[line.Count - 1]; // Bracketing profiles.
            for (int i = 0; i + 1 < line.Count; i++) // i is an interval.
            {
                if (x < line[i].X || x > line[i + 1].X) continue;
                a = line[i];
                b = line[i + 1];
                break;
            }
            float t = Sat((x - a.X) / Max(.001f, b.X - a.X));
            // Alongshore interpolation fraction.
            float desired = Rim + Min(y, L(a.FanRise, b.FanRise, t) * .91f);
            // Requested contact elevation, m.
            for (int j = 0; j + 1 < FanRows; j++) // j is a slope interval.
            {
                V p = a.Fan[j], q = b.Fan[j]; // Lower edge, m.
                V r = b.Fan[j + 1], u = a.Fan[j + 1]; // Upper edge, m.
                float low = L(p.Y, q.Y, t), high = L(u.Y, r.Y, t);
                // Interpolated interval limits, m.
                if (desired > high && j + 2 < FanRows) continue;
                float diagonal = L(p.Y, r.Y, t); // Elevation on actual diagonal, m.
                float v = desired <= diagonal ?
                          (desired - low) / Max(.001f, r.Y - q.Y) :
                          t + (desired - diagonal) / Max(.001f, u.Y - p.Y);
                // Vertical fraction on the actual supporting triangle.
                return Seat(p, q, r, u, t, Sat(v));
            }
            return V.Lerp(a.Lower, b.Lower, t);
        }

        // line contains the stations of one reach. bank is its collision polygon, m.
        void RockfallGroups(List<Section> line, V[] bank)
        {
            if (line.Count < 2) return;
            Reach r = line[0].Coast; // Supporting chart reach.
            V tangent = Unit(r.B - r.A, X); // Alongshore block direction.
            foreach (Cone c in r.Cones) // c is a dry failure.
            {
                int groups = c.Half > 13 ? 3 : 2; // Touching block groups.
                for (int g = 0; g < groups; g++) // g is a cluster.
                {
                    int seed = c.Seed * 17 + g * 53; // Cluster identity.
                    float centre = c.Centre + c.Half *
                                   L(-.52f, .52f, (g + .5f) / groups * 1.4f - .2f);
                    // Cluster centre, m.
                    int count = 6 + (int)(8 * H(seed, 431)); // Cluster stone count.
                    for (int i = 0; i < count; i++) // i is a touching block.
                    {
                        int key = seed + i * 31; // Block identity.
                        float level = i == 0 ? .044f :
                                      .87f * Pow(H(key, 433), 2.19f);
                        // Uphill placement biased to the foot.
                        float x = L(centre, c.Centre + c.Shift, level) +
                                  (3.37f - 1.61f * level) * R(key, 432);
                        // Scattered contact coordinate, m.
                        x = Max(c.Centre - c.Half * .87f,
                                Min(c.Centre + c.Half * .87f, x));
                        float y = .41f + level * c.Rise; // Height above the toe, m.
                        V p = FanSeat(line, c, x, y); // Actual terrain contact, m.
                        float room = -BellWater.Gap(Flat(p), bank); // Clearance, m.
                        float radius = i == 0 ? 1.59f + .41f * H(key, 434) :
                                       .25f + 1.63f * Pow(H(key, 434), 1.49f) *
                                       (1 - .83f * level);
                        // Half-width before clearance, m.
                        float size = Min(.57f * room, radius); // Safe half-width, m.
                        if (size < .25f) continue;
                        fans.Add(new Fall
                        {
                            Root = p, Tangent = tangent, Size = size,
                            Rise = size * (.81f + .67f * H(key, 435)),
                            Seed = key, Rubble = true
                        });
                    }
                }
            }
            if (!r.Island && r.Id == 19)
            {
                int i = line.Count / 2; // Central terminal platform sample.
                V p = line[i].Stone[4]; // Fallen slab support, m.
                float room = -BellWater.Gap(Flat(p), bank); // Plan clearance, m.
                fans.Add(new Fall
                {
                    Root = p, Tangent = tangent,
                    Size = Min(3.71f, room * .61f), Rise = 2.34f,
                    Seed = 78321, Dark = true
                });
            }
        }

        // p,q,r are the corners of a potential tree-supporting triangle, m.
        static bool Gentle(V p, V q, V r)
        {
            V normal = V.Cross(q - p, r - p); // Doubled area vector, square m.
            float horizontal = Flat(normal).Length(); // Horizontal component, square m.
            return Abs(normal.Y) > .0001f && horizontal <= TreeGrade * Abs(normal.Y);
        }

        // line is a complete perimeter. row is the foreground or inland row index.
        void ForestRow(List<Section> line, int row)
        {
            float carry = row == 0 ? .41f : 1.51f; // Distance since last tree, m.
            float gap = row == 0 ? 2.13f : 2.47f; // Next tree separation, m.
            int serial = row * 70000; // Independent row identity.
            int remaining = 5 + (int)(8 * H(row, 239)); // Trees left in this stand.
            for (int i = 0; i < line.Count; i++) // i is a terrain interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count]; // Supporting stations.
                if (a.Coast.Border || b.Coast.Border) continue;
                V p = row == 0 ? a.Seat : a.Back, q = row == 0 ? b.Seat : b.Back;
                // Actual terrain contacts, m.
                V lower = row == 0 ? a.Top[CapRows - 1] : a.Seat;
                V upper = row == 0 ? b.Back : b.Rear;
                // Neighbouring terrain triangle vertices, m.
                bool slope = Gentle(lower, q, p) && Gentle(p, q, upper);
                // Both sides of the root line have acceptable grade.
                bool tip = Terminal(a) || Terminal(b); // Exposed terminal platform.
                float length = Flat(q - p).Length(); // Supporting edge length, m.
                if (length < .01f) continue;
                float cursor = 0; // Traversed distance, m.
                while (cursor + gap - carry <= length)
                {
                    cursor += gap - carry;
                    int key = serial++ + a.Seed * 7; // Tree variation identity.
                    float t = Sat(cursor / length); // Root fraction.
                    V root = V.Lerp(p, q, t); // Terrain contact, m.
                    float stand = Field(root, 27.7f, 240); // Forest grouping.
                    float exposure = Field(root, 9.3f, 241); // Local exposure.
                    float size = 7.31f + 7.83f * H(key, 242); // Proposed height, m.
                    size = Max(6.1f, Min(16, size + 2.1f * stand));
                    if (row == 1) size = Max(7, Min(16, size + 1.71f));
                    if (a.Channel > .37f || b.Channel > .37f) size *= .79f;
                    bool dead = row == 0 && H(key, 243) <
                                .037f + .067f * Max(0, exposure); // Snag flag.
                    bool clear = slope && (!tip || (row == 1 && H(key, 244) < .13f));
                    // Root eligibility on exposed rock.
                    if (Max(a.Cap, b.Cap) > .3f)
                    {
                        V lip = V.Lerp(a.Top[CapRows - 1], b.Top[CapRows - 1], t);
                        // Local basalt crest, m.
                        if (Flat(root - lip).Length() < 3.37f ||
                            root.Y < lip.Y - .83f) clear = false;
                    }
                    if (clear)
                    {
                        var tree = new Plant
                        {
                            Root = root, Size = Max(4, size),
                            Radius = size * (.169f + .019f * H(key, 245)),
                            Seed = key, Dead = dead
                        }; // Rooted tree description.
                        if (row == 0) forest.Add(tree);
                        else canopy.Add(tree);
                    }
                    carry = 0;
                    remaining--;
                    if (remaining == 0)
                    {
                        gap = 6 + 9 * H(key, 246);
                        remaining = 5 + (int)(8 * H(key, 247));
                    }
                    else
                    {
                        gap = (row == 0 ? 1.77f : 1.93f) + .81f * H(key, 248);
                        gap *= 1 - .13f * stand;
                    }
                }
                carry += length - cursor;
            }
        }

        // outline is the unchanged chart polygon, m. island selects the formation.
        // spacing scales the coast sampling distance.
        void Cliff(V[] outline, bool island, float spacing)
        {
            V[] guides = new V[outline.Length]; // Interior boundary, m.
            List<Reach> reaches = Reaches(outline, island, guides); // Clockwise reaches.
            var line = new List<Section>(); // Connected perimeter sample sequence.
            int serial = island ? 90000 : 1000; // First stable sample identity.
            foreach (Reach r in reaches) // r is a chart reach.
            {
                int start = line.Count; // First reach sample index.
                SampleReach(line, r, spacing, ref serial);
                if (r.Cones.Count > 0 || (!r.Island && r.Id == 19))
                {
                    List<Section> localLine = line.GetRange(start, line.Count - start);
                    // Actual local terrain profiles.
                    RockfallGroups(localLine, outline);
                }
            }
            Prepare(line);
            var caves = new Dictionary<int, List<Section>>(); // Opening boundaries.
            for (int i = 0; i < line.Count; i++) // i is a perimeter interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count]; // Shared stations.
                GridCell(a, b);
                FootDetail(a, b, outline);
                WeedColony(line, i, outline);
                if (a.CaveId != 0)
                {
                    List<Section> mouth; // Ordered vault samples.
                    if (!caves.TryGetValue(a.CaveId, out mouth))
                    {
                        mouth = new List<Section>();
                        caves.Add(a.CaveId, mouth);
                    }
                    mouth.Add(a);
                }
            }
            foreach (KeyValuePair<int, List<Section>> item in caves)
                // item is a complete excavated cave.
                Cave(item.Value);
            ForestRow(line, 0);
            ForestRow(line, 1);
            FillInterior(guides);
        }

        // p is a crown base, m. h is height, m. r is radius, m.
        // seed identifies a tree. wind is the leader displacement, m.
        // A closed irregular whorl is used for the more distant canopy.
        void Crown(V p, float h, float r, int seed, V wind)
        {
            const int sides = 4; // Branch directions per whorl.
            r = Min(r, .19f * h);
            for (int j = 0; j < 2; j++) // j is a foliage whorl.
            {
                float low = j == 0 ? -.04f : .34f; // Lower collar fraction.
                float high = j == 0 ? .74f : 1; // Leader fraction.
                float radius = r * (j == 0 ? 1 : .71f); // Whorl radius, m.
                V centre = p + Y * (low * h) + wind * (low * low); // Collar, m.
                V apex = p + Y * (high * h) + wind * (high * high); // Leader, m.
                float angle = Tau * H(seed, 420 + j); // Bearing, radians.
                V[] edge = new V[sides]; // Drooping branch tips, m.
                for (int i = 0; i < sides; i++) // i is a branch direction.
                {
                    V f = Rad(angle + Tau * (i + .12f * R(seed + j, i + 421)) / sides);
                    // Branch radial direction.
                    float reach = radius * (.67f + .51f * H(seed + j * 13, i + 430));
                    // Branch reach, m.
                    edge[i] = centre + f * reach - Y * (.113f * h * H(seed + j, i + 440));
                }
                for (int i = 0; i < sides; i++) // i is a crown sector.
                {
                    V a = edge[i], b = edge[(i + 1) % sides]; // Adjacent tips, m.
                    V f = Flat((a + b) * .5f - centre); // Exterior direction.
                    Tri(Fir, a, b, apex, f);
                    Tri(Fir, a, b, centre + Y * (.061f * h), -Y);
                }
            }
        }

        // job is a rooted tree. detail selects a foreground silhouette.
        void Spruce(Plant job, bool detail)
        {
            V p = job.Root; // Soil contact, m.
            float h = job.Size; // Tree height, m.
            int seed = job.Seed; // Variation identity.
            V direction = Unit(X * (.71f + .32f * R(seed, 451)) +
                               Z * (.31f + .47f * R(seed, 452)), X);
            // Wind unit direction.
            V wind = direction * (h * (.021f + .147f * H(seed, 453)));
            // Leader displacement, m.
            if (job.Dead)
            {
                V tip = p + Y * h + wind; // Dead leader, m.
                Rod(Wood, p - Y * .32f, tip, h * .017f, .027f, 3);
                for (int i = 0; i < 5; i++) // i is a dead branch.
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
                V outward = Unit(Flat(p - potOrigin), direction); // Summit radial unit.
                wind += outward * (.12f * h);
            }
            if (!detail)
            {
                Crown(p, h, job.Radius * 1.26f, seed, wind);
                return;
            }
            float bare = .13f + .19f * H(seed, 460); // Bare trunk fraction.
            bool broken = H(seed, 461) < .117f; // Broken leader flag.
            V stem = p + Y * (.84f * h) + wind * .71f; // Trunk termination, m.
            Rod(Wood, p - Y * .29f, stem, h * .014f, h * .004f, 3, false);
            int whorls = 3 + (H(seed, 462) < .47f ? 1 : 0); // Branch tier count.
            for (int j = 0; j < whorls; j++) // j is a drooping branch tier.
            {
                float t = (float)j / whorls; // Tier fraction.
                float low = L(bare, .93f, t) + .023f * R(seed, 463 + j);
                // Lower collar fraction.
                float high = j == whorls - 1 ? (broken ? .88f : 1) :
                             Min(1, low + .42f); // Tier leader fraction.
                float radius = job.Radius * (1 - .67f * t) *
                               (.83f + .33f * H(seed, 470 + j)); // Tier radius, m.
                V centre = p + Y * (h * low) + wind * (low * low); // Collar, m.
                V apex = p + Y * (h * high) + wind * (high * high); // Tier tip, m.
                float angle = Tau * H(seed, 480 + j); // Tier bearing, radians.
                V[] tips = new V[4]; // Four unequal drooping sprays, m.
                for (int i = 0; i < 4; i++) // i is a branch sector.
                {
                    int key = seed + i * 17 + j * 113; // Branch identity.
                    V f = Rad(angle + i * PI * .5f + .21f * R(key, 481));
                    // Spray direction.
                    float reach = Min(.224f * h,
                                      radius * (.67f + .53f * H(key, 482)));
                    // Crown-limited reach, m.
                    tips[i] = centre + f * reach - Y * (h * (.026f + .079f * H(key, 483)));
                }
                for (int i = 0; i < 4; i++) // i is a tier facet.
                {
                    V a = tips[i], b = tips[(i + 1) % 4]; // Adjacent tips, m.
                    Tri(Fir, a, b, apex, Flat(a + b - 2 * centre));
                    Tri(Fir, a, b, centre + Y * (.067f * h), -Y);
                }
            }
            if (broken)
                Rod(Wood, stem - Y * (.09f * h), p + Y * h + wind,
                    .061f, .039f, 3);
        }

        // job is an embedded angular fragment. weed selects a fouled low block.
        // A closed five-sided block has sixteen triangles before tidal clipping.
        void Boulder(Fall job, bool weed)
        {
            const int n = 5; // Plan corner count.
            int seed = job.Seed; // Fragment identity.
            float r = job.Size, h = job.Rise; // Half-width and total height, m.
            if (r < .05f || h < .05f) return;
            V p = job.Root; // Actual terrain contact, m.
            float turn = .83f * R(seed, 490); // Block rotation, radians.
            V t = job.Tangent * Cos(turn) + V.Cross(job.Tangent, Y) * Sin(turn);
            // Major horizontal unit axis.
            V f = V.Cross(t, Y); // Minor horizontal unit axis.
            float aspect = .57f + .37f * H(seed, 491); // Plan aspect.
            float slope = .21f * R(seed, 492); // Broken summit tilt, m/m.
            V axis = Rad(Tau * H(seed, 493)); // Random horizontal rotation axis.
            float tilt = (job.Rubble ? 10 + 30 * H(seed, 533) :
                         7 + 18 * H(seed, 533)) * PI / 180;
            // Rotation around the horizontal axis, radians.
            float co = Cos(tilt), si = Sin(tilt); // Rotation coefficients.

            // v is an unrotated block offset, m.
            V Turn(V v) => v * co + V.Cross(axis, v) * si +
                           axis * (V.Dot(axis, v) * (1 - co));

            V[] low = new V[n], top = new V[n]; // Buried and upper outlines, m.
            float lowest = float.MaxValue; // Lowest block vertex, m.
            float highest = float.MinValue; // Highest block vertex, m.
            for (int i = 0; i < n; i++) // i is a fragment corner.
            {
                float angle = Tau * (i + .071f * R(seed, i + 494)) / n;
                // Corner bearing, radians.
                float x = Cos(angle), z = Sin(angle); // Plan components.
                float box = (job.Rubble ? .91f : .75f) /
                            Max(.001f, Max(Abs(x), Abs(z)));
                // Angular radius multiplier.
                V arm = (t * x + f * (z * aspect)) *
                        (r * box * (.83f + .16f * H(seed, i + 504)));
                // Angular block arm, m.
                float burial = job.Rubble ? .333333f : .52f; // Buried height fraction.
                low[i] = p + Turn(arm - Y * (burial * h));
                top[i] = p + Turn(arm * (.61f + .32f * H(seed, i + 514)) +
                         Y * ((1 - burial + .13f * R(seed, i + 524)) * h +
                              slope * V.Dot(arm, t)));
                lowest = Min(lowest, Min(low[i].Y, top[i].Y));
                highest = Max(highest, Max(low[i].Y, top[i].Y));
            }
            string dry = job.Dark ? Basalt : Rock; // Upper fracture finish.
            bool clip = lowest < Rim && highest > 9.4f; // High-water clipping flag.
            string mat = lowest >= Rim ? dry : weed ? Weed :
                         highest < .43f ? Mud : Wet; // Local block finish.
            V up = Turn(Y); // Tilted summit normal.
            for (int i = 0; i < n; i++) // i is a block side.
            {
                int j = (i + 1) % n; // Following plan corner.
                V radial = low[i] + low[j] - 2 * p; // Side midpoint offset, m.
                V outward = Unit(radial - up * V.Dot(radial, up), t);
                // Exterior direction in the tilted section.
                if (clip)
                    TideQuad(dry, TideSample(low[i], .12f), TideSample(low[j], .12f),
                             TideSample(top[j], .32f), TideSample(top[i], .32f), outward);
                else Q(mat, low[i], low[j], top[j], top[i], outward);
            }
            for (int i = 1; i + 1 < n; i++) // i is a cap triangle.
            {
                if (clip)
                {
                    TideTriangle(dry, TideSample(top[0], .41f),
                                 TideSample(top[i], .41f), TideSample(top[i + 1], .41f), up);
                    TideTriangle(dry, TideSample(low[0], .12f),
                                 TideSample(low[i], .12f), TideSample(low[i + 1], .12f), -up);
                }
                else
                {
                    Tri(mat, top[0], top[i], top[i + 1], up);
                    Tri(mat, low[0], low[i], low[i + 1], -up);
                }
            }
        }

        // job is one flattened member of a rooted weed colony.
        // An irregular skirt and a displaced ridge prevent a spherical silhouette.
        void Cushion(Mound job)
        {
            const int n = 6; // Rough perimeter sample count.
            V p = job.Root; // Substrate attachment, m.
            V t = job.Tangent, f = job.Out; // Shelf and seaward directions.
            float h = Min(job.Rise, .39f * job.Radius); // Exposed thickness, m.
            V[] edge = new V[n]; // Irregular hanging edge, m.
            V ridge = p + Y * h - f * (.21f * job.Reach) +
                      t * (.17f * job.Radius * R(job.Seed, 529));
            // Off-centre low ridge, m.
            V bottom = p - Y * (.53f * h); // Buried root, m.
            for (int i = 0; i < n; i++) // i is an outer spray.
            {
                float angle = Tau * (i + .091f * R(job.Seed, 530 + i)) / n;
                // Bearing, radians.
                float x = Cos(angle), z = Sin(angle); // Plan components.
                float reach = .84f + .16f * H(job.Seed, 540 + i);
                // Broken perimeter fraction.
                V arm = (t * (x * job.Radius) + f * (z * job.Reach)) * reach;
                // Irregular horizontal arm, m.
                float hang = .13f + .39f * Max(0, z) + .14f * R(job.Seed, 550 + i);
                // Downhill drape fraction.
                edge[i] = p + arm - Y * (h * hang);
            }
            for (int i = 0; i < n; i++) // i is a blanket sector.
            {
                int j = (i + 1) % n; // Following perimeter sample.
                V a = edge[i], b = edge[j]; // Outer edge, m.
                Tri(Weed, a, b, ridge, Y);
                Tri(Weed, a, b, bottom, -Y);
            }
        }

        // A pot key is an independently placed, turned elliptical outline.
        struct PotKey
        {
            internal float Height; // Nominal elevation, m.
            internal float Reach;  // Major support radius, fraction of chart radius.
            internal float Aspect; // Minor-to-major ratio.
            internal float Turn;   // Bearing offset, radians.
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
            int treeCount = id == 4 ? 9 : 6 + (int)(4 * H(seed, 554));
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
                float crest = 1.13f + .52f * Field(q, 2.19f, 562) +
                              .37f * Field(q, 5, 563); // Raised skirt height, m.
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
                if (i % 4 == 0)
                {
                    V p = baseMesh[2, i] * .61f + baseMesh[2, k] * .23f +
                          baseMesh[3, i] * .16f; // Rooted apron block, m.
                    float room = r - Flat(p - o).Length(); // Chart clearance, m.
                    V tangent = Unit(Flat(baseMesh[2, k] - baseMesh[2, i]), X);
                    // Skirt tangent.
                    if (room > .52f)
                        Boulder(new Fall
                        {
                            Root = p, Tangent = tangent,
                            Size = Min(room * .69f, .71f + .91f * H(seed, i + 565)),
                            Rise = .43f + .67f * H(seed, i + 566), Seed = seed + i
                        }, baseWet[2, i].WeedEdge > .65f);
                }
            }

            for (int g = 0; g < 2; g++) // g is a connected skirt colony.
            {
                int start = (int)(n * H(seed + g, 568)); // First skirt ray.
                var cluster = new List<Mound>(); // Complete apron colony.
                int number = 4 + (int)(4 * H(seed + g, 569)); // Desired cushion count.
                for (int j = 0; j < number; j++) // j is a neighbouring weed cushion.
                {
                    int i = (start + j) % n, k = (i + 1) % n; // Supporting rays.
                    V p = .72f * baseMesh[2, i] + .28f * baseMesh[3, i];
                    // Rooted weed attachment, m.
                    float room = r - Flat(p - o).Length(); // Chart clearance, m.
                    float radius = Min(2.5f, Max(1.03f,
                                   Flat(baseMesh[2, k] - baseMesh[2, i]).Length() * 1.09f));
                    // Overlapping cushion radius, m.
                    V tangent = Unit(Flat(baseMesh[2, k] - baseMesh[2, i]), X);
                    // Local skirt tangent.
                    V outward = Unit(Flat(p - o), Z); // Local seaward direction.
                    float reach = Min(.61f * room, .59f * radius); // Radial reach, m.
                    if (baseWet[2, i].WeedEdge < .67f || room < .73f ||
                        TideSample(p + Y * .39f, .83f).WeedEdge < .13f ||
                        TideSample(p + tangent * radius, .83f).WeedEdge < .1f ||
                        TideSample(p - tangent * radius, .83f).WeedEdge < .1f) break;
                    cluster.Add(new Mound
                    {
                        Root = p, Tangent = tangent, Out = outward,
                        Radius = radius, Reach = reach,
                        Rise = .21f + .17f * H(seed + i, 566), Seed = seed + i
                    });
                }
                if (cluster.Count >= 4)
                    foreach (Mound mound in cluster) // mound is a connected skirt member.
                        Cushion(mound);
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
                int courses = height > 27 ? 4 : 3; // Inclined resistant contacts.
                int rows = 7 + 3 * courses; // Head profile sample count.
                PotKey[] keys = smaller ? PotKeys(id, height, neck, true) : primary;
                // Five outline controls.
                V[,] mesh = new V[rows, count]; // Shared head profile, m.
                Sample[,] wet = new Sample[rows, count]; // Tidal surface samples.
                V[] cap = new V[count]; // Summit perimeter, m.
                float gap = id == 4 ? .53f : .37f; // Upper fissure half-width, m.

                for (int i = 0; i < count; i++) // i is a head ray.
                {
                    int baseIndex = (i + part * sectors) % n; // Shared waist index.
                    float angle = -PI * .5f + Tau * baseIndex / n; // Bearing, radians.
                    V ray = axis * Cos(angle) + side * Sin(angle); // Radial direction.
                    V sample = o + ray * (.76f * r); // Mineral sample, m.
                    float localTilt = .5f + .5f * Cos(angle - .61f);
                    // Relative summit height.
                    float top = height - .31f - roll * (1 - localTilt) -
                                .23f * Field(sample, 2.63f, 570);
                    // Slanting outer summit height, m.
                    top = Max(keys[1].Height + 2.1f, Min(height - .17f, top));
                    float shoulder = Min(top - .57f, keys[3].Height);
                    // Upper shoulder elevation, m.
                    float brow = twin ? 9 : keys[1].Height; // Shared split elevation, m.
                    float angleBite = .96f * Bite(angle, .47f + id * 1.71f, .37f) +
                                      .83f * Bite(angle, 3.23f + id * .93f, .43f);
                    // Irregular missing sectors, m.

                    // y is elevation, m. groove is local radial erosion, m.
                    V Shape(float y, float groove)
                    {
                        V plan = PotOutline(keys, y, axis, side, angle, r);
                        // Key-interpolated shape, m.
                        float t = S(neck, brow + .63f, y); // Head development.
                        float relief = .37f * Volume(o + plan + Y * y, 3.21f, 571) +
                                       .19f * Volume(o + plan + Y * y, 1.63f, 572);
                        // Angular weathering, m.
                        float crack = .87f * Bite(angle, 1.47f + id * .81f +
                                      .19f * Sin(y * .43f), .17f) *
                                      S(.24f, .66f, y / height); // Broken fracture, m.
                        float loss = t * (angleBite * (.47f + .53f *
                                     S(.27f, .71f, y / height)) + crack + groove - relief);
                        // Local fractured retreat, m.
                        plan -= ray * loss;
                        if (twin)
                        {
                            V waist = Flat(baseMesh[4, baseIndex] - o);
                            // Common neck offset, m.
                            V common = PotOutline(primary, Min(y, 9), axis, side, angle, r);
                            // Single lower head outline, m.
                            float develop = S(neck, 9, y); // Common neck expansion.
                            float opening = S(9, 11.71f, y); // Fissure growth fraction.
                            float seam = sign * (gap + .16f * Sin(y * .67f + id)) * opening;
                            // Crack-normal displacement, m.
                            float along = V.Dot(plan, axis); // Head-axis coordinate, m.
                            float across = V.Dot(plan, side); // Transverse coordinate, m.
                            float initial = V.Dot(waist, side); // Waist transverse coordinate, m.
                            float rimWeight = Pow(Abs(Cos(angle)), .83f);
                            // Distance from fissure endpoints.
                            float branch = seam + sign * Abs(along) *
                                           (smaller ? .82f : .97f) * rimWeight;
                            // Independent upper lobe coordinate, m.
                            float baseAlong = V.Dot(waist, axis); // Shared neck coordinate, m.
                            float commonAlong = L(baseAlong, V.Dot(common, axis), develop);
                            // Continuous exterior neck coordinate, m.
                            float commonAcross = L(initial, V.Dot(common, side), develop);
                            // Common transverse expansion, m.
                            along = L(commonAlong, branch, opening);
                            across = L(commonAcross,
                                       across * (smaller ? .78f : .94f), opening);
                            if (i == 0 || i == count - 1)
                            {
                                int near = i == 0 ? (baseIndex + 1) % n :
                                           (baseIndex + n - 1) % n;
                                // Immediately adjacent exterior ray.
                                float neighbour = -PI * .5f + Tau * near / n;
                                // Adjacent ray angle, radians.
                                float start = V.Dot(Flat(baseMesh[4, near] - o), side);
                                // Neighbour's common waist coordinate, m.
                                V next = PotOutline(keys, y, axis, side, neighbour, r);
                                // Neighbour's upper outline, m.
                                float ratio = V.Dot(next, side) / 
                                              (Abs(start) < .001f ? 1 : start);
                                // Neighbour's transverse scale.
                                float factor = Max(.46f, Min(2.37f, ratio)) *
                                               (smaller ? .78f : .94f);
                                // Confined head expansion ratio.
                                float shared = V.Dot(PotOutline(primary, Min(y, 9),
                                               axis, side, angle, r), side);
                                // Identical endpoint below the fissure, m.
                                across = L(L(initial, shared, develop), initial * factor, opening);
                                along = L(commonAlong, seam, opening);
                            }
                            plan = axis * along + side * across;
                        }
                        return PotPoint(o + plan + Y * y);
                    }

                    mesh[0, i] = baseMesh[4, baseIndex];
                    mesh[1, i] = Shape(L(neck, brow, .41f), .11f);
                    mesh[2, i] = Shape(brow, 0);
                    float last = brow; // Last accepted geological elevation, m.
                    float extent = Max(.8f, shoulder - brow); // Ledge-bearing height, m.
                    for (int j = 0; j < courses; j++) // j is an inclined bed.
                    {
                        int k = 3 + j * 3; // First contact row.
                        Bed bed = beds[32 + id + j]; // Resistant mineral interval.
                        float t = (j + .59f + .19f * R(seed, j + 578)) /
                                  (courses + .47f); // Nominal contact fraction.
                        V plan = PotOutline(keys, L(brow, shoulder, t), axis, side, angle, r);
                        // Actual bed sample, m.
                        float dip = V.Dot(plan, gradient); // Tilted contact shift, m/m.
                        float start = Tau * H(seed + part, j + 581); // Arc bearing, radians.
                        float arc = AngleDistance(angle, start); // Angular offset, radians.
                        float length = 1.09f + .43f * H(seed, j + 582);
                        // Main surviving half-arc, radians.
                        float first = 1 - S(length - .31f, length, arc);
                        // Main exposed ledge fraction.
                        float second = 1 - S(.37f, .76f,
                            AngleDistance(angle, start + 3.31f)); // Secondary fragment.
                        float survival = Max(first, second * .67f) *
                                         S(-.61f, .29f, Field(o + plan, 4.38f,
                                         bed.Seed + 1) + .17f);
                        // Local surviving hard rock.
                        float y = brow + extent * t + dip * (.52f + .27f * Sin(PI * t)) +
                                  .26f * Field(o + plan, 4.7f, bed.Seed) +
                                  second * (.41f + .29f * H(seed, j + 583));
                        // Proposed ledge elevation, m.
                        float ceiling = shoulder - .47f - .53f * (courses - j - 1);
                        // Remaining elevation allowance, m.
                        y = Max(last + .041f, Min(ceiling, y));
                        float cut = (.32f + .46f * H(seed, j + 585)) * survival;
                        // Ledge depth, m.
                        float thick = Min(.43f, bed.Hard * .41f) * survival;
                        // Surviving hard-bed thickness, m.
                        mesh[k, i] = Shape(y, cut * .39f);
                        mesh[k + 1, i] = Shape(y + .31f * thick, -cut * .61f);
                        mesh[k + 2, i] = Shape(y + thick, -.09f * cut);
                        if (survival < .045f)
                            mesh[k + 1, i] = mesh[k + 2, i] = mesh[k, i];
                        last = y + thick;
                    }
                    int lastRow = rows - 1; // Summit row index.
                    float upper = Max(last + .06f, shoulder); // Shoulder elevation, m.
                    float end = Max(upper + .24f, top); // Upper summit elevation, m.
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
                    string mat = j == rows - 2 ? Soil :
                                 j >= 2 && j % 3 == 2 &&
                                 Field((a + b + c + d) * .25f, 7, 589 + j) > .29f ?
                                 Sand : Rock; // Exposed mineral.
                    if (Min(Min(a.Y, b.Y), Min(c.Y, d.Y)) >= Rim)
                        Q(mat, a, b, c, d, V.Zero);
                    else
                        TideQuad(mat, wet[j, i], wet[j, k], wet[j + 1, k],
                                 wet[j + 1, i], V.Zero);
                }

                if (twin)
                {
                    for (int j = 2; j + 1 < rows; j++) // j is a fissure interval above 9 m.
                    {
                        int k = count - 1; // Opposite fissure edge.
                        TideQuad(Rock, wet[j, k], wet[j, 0],
                                 wet[j + 1, 0], wet[j + 1, k], -axis * sign);
                    }
                }

                V centre = o + axis * (twin ? sign * r * .23f : keys[4].Along * r) +
                           side * (keys[4].Across * r) + Y * (height - 1.19f);
                // Interior soil crown, m.
                centre = PotPoint(centre);
                V[] inner = new V[count]; // Smaller soil outline, m.
                for (int i = 0; i < count; i++) // i is a soil rim point.
                {
                    inner[i] = V.Lerp(centre, cap[i], .67f);
                    inner[i].Y += .19f;
                    inner[i] = PotPoint(inner[i]);
                }
                for (int i = 0; i < sectors; i++) // i is a soil sector.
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
                int shrubs = twin ? 6 : 11; // Understorey clump population.
                for (int i = 0; i < shrubs; i++) // i is an understorey clump.
                {
                    int j = i * sectors / shrubs; // Supporting sector.
                    V root = V.Lerp(centre, cap[j], .72f); // Soil contact, m.
                    float size = .81f + .96f * H(seed + i, 608); // Shrub height, m.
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
                        bool lit = !hut && sign < 0 && i == bays - 1 &&
                                   (floor == id % 2 || (id == 3 && floor == 0));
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
                    Window(centre + Y * 1.68f, Z, end, 1.71f, 1.39f, sign > 0);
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

        // p is a guide pile axis, m. f is the outboard unit direction.
        void Guide(V p, V f)
        {
            V t = V.Cross(Y, f); // Along-deck unit direction.
            group = "Shore";
            Pile(p, 16, .194f, V.Zero, Iron, 10, true);
            group = "Station";
            V c = p + Y * .323f; // Upper sliding collar centre, m.
            Ring(Iron, c, X, Z, .233f, .036f, 10, 4);
            Ring(Iron, c - Y * .31f, X, Z, .233f, .036f, 10, 4);
            for (int j = -1; j <= 1; j += 2) // j selects a collar side.
            {
                V a = c + t * (.227f * j); // Collar side, m.
                Beam(Iron, a + Y * .06f, a - Y * .37f, .061f, .062f);
                Beam(Iron, a - Y * .11f, a - f * .57f - Y * .11f, .105f, .105f);
            }
        }

        // index selects the charted pier or quay rectangle.
        void Pontoon(int index)
        {
            V[] edge = SoundingWater.Land[index]; // Charted rectangle, m.
            V a = edge[0], c = edge[2]; // Southwest and northeast corners, m.
            V m = (a + c) * .5f; // Floating centre, m.
            float w = c.X - a.X, d = c.Z - a.Z; // Rectangle spans, m.
            bool pier = index == 2; // Berthing structure flag.
            group = "Station";
            Box(Plank, m + Y * (Deck - .105f), w, .21f, d);
            V hull = m - X * (pier ? .146f : 0); // Hull centre, m.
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
                int guides = pier ? 3 : 2; // Independent guide pile count.
                for (int i = 0; i < guides; i++) // i is a guide position.
                {
                    float u = (float)i / (guides - 1) - .5f; // Relative coordinate.
                    V p = m + X * (u * (w - 11.2f)) + f * (d * .5f + .244f);
                    // Guide axis, m.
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
            const float height = 16; // Crossbar elevation above deck, m.
            V[] feet = new V[4], tops = new V[4]; // Leg endpoints, m.
            for (int i = 0; i < 4; i++) // i is a mast leg.
            {
                V f = Rad(PI * .25f + i * PI * .5f); // Diagonal unit direction.
                feet[i] = p + f * 1.08f;
                tops[i] = p + f * .34f + Y * height;
                Rod(Iron, feet[i], tops[i], .129f, .084f, 6);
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
                Beam(Iron, a, b, .104f, .104f);
                Beam(Iron, a, c, .071f, .071f);
                Beam(Iron, b, d, .071f, .071f);
            }
            V bar = p + Y * height; // Crossbar centre, m.
            V across = Unit(Z + X * .38f, Z); // Crossbar bearing toward the berth.
            Beam(Iron, bar - across * 3.71f, bar + across * 3.71f, .239f, .263f);
            for (int i = 0; i < 4; i++) // i is a blue survey lamp.
            {
                V q = bar + across * ((i - 1.5f) * 2.13f); // Lamp mounting point, m.
                Drum(Iron, q, .12f, .12f, .27f, 6);
                Drum(BlueLamp, q + Y * .26f, .283f, .264f, .36f, 8);
                Drum(Iron, q + Y * .62f, .291f, .291f, .043f, 8);
            }
            for (int i = -1; i <= 1; i += 2) // i selects a guy-wire side.
            for (int j = -1; j <= 1; j += 2) // j selects a north or south fastening.
            {
                V q = p + X * (i * 5.31f) + Z * (j * 2.44f); // Deck fastening, m.
                Rod(Iron, p + Y * 13.37f, q, .037f, .037f, 4, false);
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

        // a,b are deck-edge rail endpoints, m. n is the interval count.
        void Rail(V a, V b, int n)
        {
            for (int i = 0; i <= n; i++) // i is a stanchion.
            {
                V p = V.Lerp(a, b, (float)i / n); // Stanchion foot, m.
                Box(Iron, p + Y * .56f, .092f, 1.12f, .092f);
            }
            Beam(Iron, a + Y * 1.09f, b + Y * 1.09f, .091f, .091f);
            Beam(Iron, a + Y * .56f, b + Y * .56f, .064f, .064f);
            Beam(Wood, a + Y * .096f, b + Y * .096f, .149f, .123f);
        }

        // The two pontoons share an independently moving station transform.
        void Station()
        {
            Pontoon(2);
            Pontoon(3);
            group = "Station";

            // The central east-west passage occupies northings 336.5 to 339.5 m.
            Building(P(163.2f, 344.1f) + Y * Deck, 4.5f, 3, 3.41f, 1.02f, Zinc, 0, true);
            SurveyMast(P(176.8f, 344.1f) + Y * Deck);
            Winch(P(181.42f, 330.17f) + Y * Deck);
            for (int i = 0; i < 7; i++) // i is an instrument crate.
            {
                V p = P(153.4f + (i % 4) * 1.83f, 329.25f + (i / 4) * 1.54f);
                // Crate seat, m.
                int id = i + 811; // Crate variation identity.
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
            for (int i = 0; i < 5; i++) // i is an upright stores drum.
            {
                V p = P(151.3f + (i % 3) * 1.12f, 344.1f + (i / 3) * 1.14f) + Y * Deck;
                // Drum foot, m.
                Drum(i % 2 == 0 ? Red : Green, p, .42f, .42f, 1.17f, 9);
                Ring(Iron, p + Y * .24f, X, Z, .424f, .031f, 9, 3);
                Ring(Iron, p + Y * .94f, X, Z, .424f, .031f, 9, 3);
            }
            Rail(P(150.4f, 349.62f) + Y * Deck, P(185.6f, 349.62f) + Y * Deck, 11);
            Rail(P(128.7f, 326.48f) + Y * Deck, P(139.4f, 326.48f) + Y * Deck, 4);
            Rail(P(148.4f, 326.48f) + Y * Deck, P(184.9f, 326.48f) + Y * Deck, 12);
            Rail(P(186.55f, 326.8f) + Y * Deck, P(186.55f, 335.6f) + Y * Deck, 3);
            Rail(P(186.55f, 340.4f) + Y * Deck, P(186.55f, 349.2f) + Y * Deck, 3);
            YardLamp(P(130.1f, 327.2f) + Y * Deck, X);
            YardLamp(P(155.3f, 348.8f) + Y * Deck, -Z);
            YardLamp(P(185.1f, 327.3f) + Y * Deck, -X);
            PierGear();
        }

        // Fixed timber approach and independently articulated ramp.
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
            V high = P(144, 350) + Y * 14; // Upper hinge centre, m.
            V low = P(144, 331.25f) + Y * Deck; // Rolling foot, m.
            V along = Unit(high - low, Z); // Uphill unit direction.
            V normal = Unit(V.Cross(along, X), Y); // Walking surface normal.
            float length = V.Distance(high, low); // Ramp length, m.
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

        // e is chart easting, m. inward is terrace coordinate, m.
        // y is elevation, m. The miters match the terrain guides.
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
            // Village frontage fraction.
            return V.Lerp(a, b, t) + V.Lerp(ia, ib, t) * inward + Y * y;
        }

        // d is village setback, m. Return approximate ground elevation, m.
        static float OldGrade(float d) =>
            d < 10.1f ? 12.7f * Sat((d - .36f) / 9.74f) :
                        L(12.7f, 15, Sat((d - 10.1f) / 12.8f));

        // e is the easting of an empty foundation, m.
        // A diagonal flight provides usable treads despite the steep bank.
        void OldStairs(float e)
        {
            V along = Unit(OldPoint(e + 1, 0, 0) - OldPoint(e, 0, 0), X);
            // Alongshore unit direction.
            V outboard = Unit(Flat(OldPoint(e, 0, 0) - OldPoint(e, 1, 0)), -Z);
            // Local seaward direction.
            V high = OldPoint(e, 10.21f, 13.17f); // Terrace landing, m.
            V low = OldPoint(e, 3.31f, 4.71f) + along * 10.7f;
            // Lower landing, m.
            V direction = Unit(Flat(low - high), outboard); // Descent direction.
            V across = Unit(V.Cross(Y, direction), along); // Tread width direction.
            const int n = 39; // Tread count.
            float tread = Flat(low - high).Length() / n; // Horizontal tread depth, m.
            for (int i = 0; i < n; i++) // i is a tread.
            {
                float t = (i + .5f) / n; // Flight progression.
                V p = V.Lerp(high, low, t); // Tread centre, m.
                Solid(Wood, p, across, Y * .079f, direction * (.54f * tread));
            }
            for (int side = -1; side <= 1; side += 2) // side selects a stringer.
            {
                V offset = across * (.89f * side); // Stringer offset, m.
                TidalBrace(high + offset - Y * .21f, low + offset - Y * .21f, .29f);
                for (int i = 0; i <= 4; i++) // i is a surviving railing post.
                {
                    V p = V.Lerp(high, low, i / 4f) + offset; // Post foot, m.
                    Beam(Wood, p, p + Y * .98f, .118f, .118f);
                }
                Beam(Wood, high + offset + Y * .98f,
                     low + offset + Y * .98f, .129f, .13f);
            }
        }

        // Five-metre timber slipway between the two eastern foundations.
        void Slipway()
        {
            V bank = Unit(OldPoint(556, 0, 0) - OldPoint(555, 0, 0), X);
            // Alongshore direction.
            V outward = V.Cross(Y, bank); // Perpendicular seaward direction.
            float angle = 15 * PI / 180; // Sideways inclination, radians.
            V downhill = outward * Cos(angle) - bank * Sin(angle);
            // Horizontal descent direction.
            V a = OldPoint(555, 13.07f, 13.19f); // Terrace landing, m.
            float run = 12; // Horizontal run inside bank, m.
            V b = a + downhill * run - Y * (run * Tan(39.9f * PI / 180));
            // Lower bank anchor, m.
            V direction = Unit(b - a, -Z); // Downhill unit direction.
            V across = Unit(V.Cross(Y, direction), X); // Width direction.
            V normal = Unit(V.Cross(direction, across), Y); // Upper deck direction.
            if (normal.Y < 0) normal = -normal;
            float length = V.Distance(a, b); // Inclined slipway length, m.
            const int n = 53; // Plank positions.
            for (int i = 0; i < n; i++) // i is a transverse plank.
            {
                if (i == 7 || i == 8 || i == 19 || i == 31 || i == 39 || i == 46)
                    continue;
                float t = (i + .5f) / n; // Inclined progression.
                V p = V.Lerp(a, b, t); // Plank centre, m.
                string mat = t >= .666667f ? Weed : Band(p.Y, Wood);
                // Fouled launch timber.
                Solid(mat, p, across * 2.5f, normal * .097f,
                      direction * (length * .469f / n));
            }
            for (int i = -1; i <= 1; i++) // i is a longitudinal bearer.
            {
                V offset = across * (i * 2.13f) - normal * .24f;
                // Main bearer offset, m.
                TidalBrace(a + offset, b + offset, .39f);
                if (i == 0) continue;
                V rail = across * (i * 1.83f) + normal * .22f;
                // Iron launch-rail offset, m.
                V stain = V.Lerp(a, b, .666667f); // Upper edge of fouled rail, m.
                Beam(Iron, a + rail, stain + rail, .17f, .23f);
                Beam(Weed, stain + rail, b + rail, .17f, .23f);
                for (int j = 0; j <= 6; j++) // j is a support bent.
                {
                    float t = j / 6f; // Progress along the ways.
                    V p = V.Lerp(a, b, t) + offset; // Bearer contact, m.
                    Pile(Flat(p), p.Y + .11f, .23f, V.Zero, Wood, 6);
                }
            }
        }

        // Surviving foundations, two incomplete timber frames and the launch slip.
        void OldHarbor()
        {
            group = "Shore";
            float[] sites = { 444, 469, 497, 527, 582 }; // Foundation centre eastings, m.
            for (int i = 0; i < sites.Length; i++) // i is a vanished building footprint.
            {
                float e = sites[i]; // Foundation easting, m.
                bool frame = i == 1 || i == 3; // Surviving frame flag.
                V[,] tops = new V[2, 4]; // Remaining sill contacts, m.
                for (int row = 0; row < 2; row++) // row is a sill line.
                for (int j = 0; j < 4; j++) // j is a surviving support.
                {
                    int seed = i * 19 + row * 5 + j; // Post variation identity.
                    float x = e + (j - 1.5f) * 2.48f; // Chart easting, m.
                    float d = 11.38f + row * 5.16f; // Terrace setback, m.
                    float ground = OldGrade(d); // Ground elevation, m.
                    float h = frame ? 15.67f : ground + 1.62f + 1.16f * H(seed, 850);
                    // Broken post head elevation, m.
                    V a = OldPoint(x, d, ground - .59f); // Buried post base, m.
                    V b = OldPoint(x, d, h) + X * (.16f * R(seed, 851)) +
                          Z * (.17f * R(seed, 852)); // Leaning head, m.
                    tops[row, j] = b;
                    float size = .37f + .12f * H(seed, 853); // Timber section width, m.
                    Beam(Wood, a, b, size, size);
                    if (seed % 3 == 0)
                        Box(Iron, b + Y * .057f, .061f, .138f, .057f);
                }

                if (frame)
                {
                    for (int row = 0; row < 2; row++) // row selects a sill.
                        Beam(Wood, tops[row, 0], tops[row, 3], .39f, .41f);
                    for (int j = 0; j < 4; j++) // j is a remaining floor beam.
                        Beam(Wood, tops[0, j] + Y * .13f,
                             tops[1, j] + Y * .13f, .298f, .321f);
                    for (int end = 0; end < 2; end++) // end selects a surviving bent.
                    {
                        int j = end == 0 ? 0 : 3; // Corner index.
                        V a = tops[0, j], b = tops[1, j]; // Lower frame corners, m.
                        V l = a + Y * 4.43f, r = b + Y * 4.43f; // Wall plate ends, m.
                        V ridge = (l + r) * .5f + Y * 1.89f; // Rafter peak, m.
                        bool missing = (i == 1 && end == 1) || (i == 3 && end == 0);
                        // Broken rear corner flag.
                        Beam(Wood, a, l, .41f, .43f);
                        Beam(Wood, b, missing ? V.Lerp(b, r, .51f) : r, .41f, .43f);
                        if (!missing)
                        {
                            Beam(Wood, l, r, .29f, .31f);
                            Beam(Wood, l, ridge, .26f, .29f);
                            Beam(Wood, r, ridge, .26f, .29f);
                        }
                        else Beam(Wood, l, V.Lerp(l, ridge, .57f), .24f, .27f);
                        Beam(Wood, a + Y * 2.29f, V.Lerp(a, r, .26f), .19f, .23f);
                    }
                    Beam(Wood, tops[0, 0] + Y * 4.43f,
                         tops[0, 3] + Y * 4.43f, .31f, .34f);
                    Beam(Wood, tops[0, 1], tops[0, 2] + Y * 4.43f, .24f, .23f);
                }
                OldStairs(e);
            }
            Slipway();
            for (int i = 0; i < 6; i++) // i is an old mooring post.
            {
                float e = 435 + 31.7f * i; // Chart easting, m.
                float d = 5.37f + 3.13f * H(i, 860); // Bank coordinate, m.
                Pile(OldPoint(e, d, 0), 12.81f + .97f * H(i, 861),
                     .248f, X * (.29f * R(i, 862)), Wood, 6);
            }
        }

        // a,b are thread ends, m. f is the intended outward unit direction.
        // width is thread width, m. mat is cordage or attached weed.
        // The two faces use explicit reverse winding and separate physical planes.
        void Yarn(V a, V b, V f, float width, string mat = Rope)
        {
            V axis = Unit(b - a, Y); // Strand axis.
            V fallback = Unit(V.Cross(axis, Abs(axis.Y) > .9f ? X : Y), Z);
            // Stable transverse direction for an end-on strand.
            V across = Unit(V.Cross(axis, f), fallback); // Transverse strip direction.
            V normal = Unit(V.Cross(across, axis), f); // True plane normal.
            if (V.Dot(normal, f) < 0)
            {
                across = -across;
                normal = -normal;
            }
            V w = across * (.5f * width); // Half-width, m.
            V offset = normal * .005f; // Half of the face separation, m.
            V p = a - w, q = a + w, r = b + w, t = b - w;
            // Common strand perimeter, m.
            Q(mat, p + offset, q + offset, r + offset, t + offset, V.Zero);
            Q(mat, p - offset, t - offset, r - offset, q - offset, V.Zero);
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
                float h = 13.01f + 1.97f * H(seed, i + 981); // Stake height, m.
                float lean = Tan((1.4f + 6.49f * H(seed, i + 1021)) * PI / 180) *
                             (h - Bottom); // Horizontal head displacement, m.
                V direction = Unit(t * R(seed, i + 1061) -
                                   f * (.16f + .84f * H(seed, i + 1101)), -f);
                // Inward-biased lean direction.
                V q = Confine(mark.Point, p + direction * lean + Y * h,
                              mark.Radius - .17f); // Confined head, m.
                foot[i] = p + Y * Bottom;
                head[i] = q;
                Pile(p, h, .087f + .041f * H(seed, i + 1141), Flat(q - p), Wood, 5);
                if (i < n - 1) cursor += weights[i];
            }

            // i is a stake index. y is attachment elevation, m.
            V On(int i, float y) => AtHeight(foot[i], head[i], Min(head[i].Y - .1f, y));

            for (int i = 0; i < n - 1; i++) // i is a closed span.
            {
                int j = i + 1; // Following stake.
                float h = 9.43f + .51f * R(seed, i + 1190); // Rail elevation, m.
                V a = On(i, h), b = On(j, h - .21f * H(seed, i + 1230));
                // Uneven upper rail ends, m.
                V f = Unit(Flat((a + b) * .5f - mark.Point), X);
                // Local outward direction.
                Rod(Wet, a, b, .071f, .059f, 5, false);
                if (H(seed, i + 1270) > .37f)
                {
                    float y = 5.17f + 1.67f * H(seed, i + 1310);
                    // Broken second-rail elevation, m.
                    Rod(Weed, On(i, y), On(j, y + .21f * R(seed, i + 1350)),
                        .062f, .051f, 4, false);
                }
                if (H(seed, i + 1390) < .093f) continue;
                float sag = .81f + 1.49f * H(seed, i + 1430); // Headrope sag, m.

                // t is horizontal span fraction. v is vertical mesh fraction.
                V Net(float t, float v)
                {
                    float bow = 4 * t * (1 - t); // Sag weight.
                    float y = L(2.33f, h, v) - sag * bow * (.13f + .87f * v);
                    // Mesh elevation, m.
                    return V.Lerp(On(i, y), On(j, y), t) -
                           f * (.51f * bow * Sin(PI * v));
                }

                int columns = V.Distance(a, b) > 3.4f ? 5 : 3; // Mesh divisions.
                const int rows = 5; // Vertical mesh intervals.
                for (int k = 0; k < columns; k++) // k is a mesh column.
                {
                    float x = (float)k / columns, y = (float)(k + 1) / columns;
                    // Column bounds, fractions.
                    Yarn(Net(x, 1), Net(y, 1), f, .093f);
                    Yarn(Net(x, 0), Net(y, 0), f, .081f, Weed);
                    for (int row = 0; row < rows; row++) // row is a net row.
                    {
                        float low = (float)row / rows, high = (float)(row + 1) / rows;
                        // Vertical mesh bounds, fractions.
                        string mat = row < 2 && H(seed + i, k * 9 + row) < .73f ?
                                     Weed : Rope; // Fouled lower net finish.
                        Yarn(Net(x, low), Net(y, high), f, .039f, mat);
                        Yarn(Net(y, low), Net(x, high), f, .039f, mat);
                        if (row == 1 || row == 3)
                            Yarn(Net(x, low), Net(y, low), f, .043f, mat);
                    }
                    if (H(seed + i, k + 1450) < .69f)
                    {
                        V p = Net((x + y) * .5f, .24f); // Weed attachment, m.
                        V q = p - Y * (.47f + .91f * H(seed + i, k + 1460));
                        // Hanging lower spray, m.
                        Yarn(p, q, f, .12f + .14f * H(seed + i, k + 1470), Weed);
                    }
                }
            }
        }

        // jobs is a set of terrain-rooted trees. detailed selects foreground crowns.
        // allowance is the available triangle count for this population.
        void Trees(List<Plant> jobs, bool detailed, int allowance)
        {
            int end = Math.Min(Target, triangles + allowance); // Population ceiling.
            int simple = 16; // Triangle cost of a distant tree.
            float rate = Min(1, (float)allowance / Max(1, jobs.Count * simple));
            // Spatial sampling fraction if even simple trees exhaust the budget.
            float carry = .39f; // Deterministic distribution accumulator.
            int remaining = jobs.Count; // Unprocessed tree sites.
            foreach (Plant job in jobs) // job is a terrain-rooted tree.
            {
                remaining--;
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + simple > end) break;
                int reserve = (int)(remaining * rate) * simple;
                // Triangle allowance held for remaining crowns.
                bool full = detailed && triangles + 52 + reserve <= end;
                // Foreground detail can be paid without losing the stand.
                if (full) Spruce(job, true);
                else
                {
                    Plant tree = job; // Simplified living silhouette.
                    tree.Dead = false;
                    Spruce(tree, false);
                }
            }
        }

        // jobs is a set of embedded fragments. allowance is a triangle allocation.
        // weed permits fouled intertidal blocks.
        void Blocks(List<Fall> jobs, int allowance, bool weed)
        {
            int end = Math.Min(Target, triangles + allowance); // Population ceiling.
            float rate = Min(1, (float)allowance / Max(1, jobs.Count * 19));
            // Spatial sampling fraction.
            float carry = .43f; // Spatial distribution accumulator.
            foreach (Fall job in jobs) // job is an embedded fragment.
            {
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + 240 > end) break;
                Boulder(job, weed && job.Root.Y < 3.71f &&
                        TideSample(job.Root, .81f).WeedEdge > job.Rise * .71f);
            }
        }

        // allowance is a complete-colony triangle allocation.
        void WeedMounds(int allowance)
        {
            int total = 0; // Candidate triangle cost.
            foreach (Mound[] colony in mounds) // colony is one connected blanket.
                total += colony.Length * 12;
            float rate = Min(1, (float)allowance / Math.Max(1, total));
            // Spatial sampling fraction.
            float carry = .51f; // Spatial distribution accumulator.
            int end = Math.Min(Target, triangles + allowance); // Population ceiling.
            foreach (Mound[] colony in mounds) // colony is an indivisible weed group.
            {
                carry += rate;
                if (carry < 1) continue;
                carry -= 1;
                if (triangles + colony.Length * 12 > end) continue;
                foreach (Mound job in colony) // job is a connected cushion.
                    Cushion(job);
            }
        }

        // Preserve both forest rows before assigning spare triangles to small rock.
        void Detail()
        {
            int available = Math.Max(0, Target - triangles); // Remaining triangles.
            int reserve = Math.Min(available, 16 * (forest.Count + canopy.Count));
            // Minimum complete forest allowance, triangles.
            int extra = Math.Max(0, available - reserve); // Additional detail allowance.
            int weed = Math.Min(12500, (int)(extra * .29f));
            // Complete weed-colony allowance, triangles.
            WeedMounds(weed);
            available = Math.Max(0, Target - triangles);
            int rear = Math.Min(canopy.Count * 16, (int)(available * .39f));
            // Inland forest reserve, triangles.
            int fragments = Math.Min(11500, Math.Max(0, available - reserve) / 3);
            // Optional broken-stone allowance, triangles.
            int front = Math.Max(0, available - rear - fragments);
            // Foreground allowance including the 9,000-triangle wet-detail transfer.
            Trees(forest, true, front);
            available = Math.Max(0, Target - triangles);
            Trees(canopy, false, Math.Min(available, canopy.Count * 16));
            available = Math.Max(0, Target - triangles);
            Blocks(chips, (int)(available * .67f), false);
            available = Math.Max(0, Target - triangles);
            Blocks(falls, available, true);

            for (int i = 0; i < forest.Count && triangles + 16 <= Target; i++)
                // i is a sheltered understorey site.
            {
                Plant q = forest[i]; // Forest seat.
                if (q.Dead || H(q.Seed, 1510) < .44f) continue;
                Crown(q.Root - Y * .14f, 1.71f + 1.43f * H(q.Seed, 1511),
                      1.12f + .67f * H(q.Seed, 1512), q.Seed + 30001, X * .19f);
            }
        }

        // Reset only coast-dependent candidates between remote-density attempts.
        void ClearCandidates()
        {
            forest.Clear();
            canopy.Clear();
            falls.Clear();
            fans.Clear();
            chips.Clear();
            mounds.Clear();
        }

        // Fixed models survive deterministic changes of remote coast density.
        public SoundingArt()
        {
            MakeBeds();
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

            int permanent = Pieces.Count; // Permanent object stream count.
            int fixedTriangles = triangles; // Permanent object triangle cost.
            float spacing = 1.66f; // Initial remote coast multiplier.
            for (int pass = 0; pass < 3; pass++) // pass is a remote-density attempt.
            {
                buckets.Clear();
                if (Pieces.Count > permanent)
                    Pieces.RemoveRange(permanent, Pieces.Count - permanent);
                triangles = fixedTriangles;
                ClearCandidates();
                Cliff(SoundingWater.Land[0], false, spacing);
                Cliff(SoundingWater.Land[1], true, spacing);
                foreach (Fall job in fans) // job is an essential grouped failure block.
                    Boulder(job, false);
                int reserve = Math.Min(70000, forest.Count * 35) +
                              Math.Min(28000, canopy.Count * 16) + 13000;
                // Desired foreground, canopy and rooted weed allowance, triangles.
                if (triangles + reserve <= Target) break;
                spacing *= 1.41f;
            }
            if (triangles > Limit)
                throw new InvalidOperationException("Sounding mandatory geometry exceeds budget.");
            Detail();
            if (triangles > Limit)
                throw new InvalidOperationException("Sounding detail exceeds budget.");
            ClearCandidates();
            buckets.Clear();
        }

        // Shared wrapped microstructure. Colour is sRGB.
        // Normal and mask channels are linear.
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

            // v is tile height, repeats. sand selects the sandstone sequence.
            // Thin laminae remain horizontal in world-height projection.
            static float Lamination(float v, bool sand)
            {
                if (sand)
                    return .041f * (1 - S(.0017f, .0063f, Seam(v - .093f))) -
                           .033f * (1 - S(.0021f, .0087f, Seam(v - .241f))) +
                           .027f * (1 - S(.0014f, .0047f, Seam(v - .296f))) -
                           .049f * (1 - S(.0027f, .0091f, Seam(v - .617f))) +
                           .034f * (1 - S(.0016f, .0053f, Seam(v - .873f)));
                return -.043f * (1 - S(.0021f, .0073f, Seam(v - .137f))) +
                        .037f * (1 - S(.0017f, .0061f, Seam(v - .324f))) -
                        .028f * (1 - S(.0013f, .0047f, Seam(v - .358f))) +
                        .047f * (1 - S(.0024f, .0081f, Seam(v - .749f)));
            }

            // u,v are tile coordinates, repeats. nx,ny are integer periods.
            // seed selects an independent toroidal field.
            static float Tile(float u, float v, int nx, int ny, int seed)
            {
                float x = F(u) * nx, y = F(v) * ny; // Wrapped lattice coordinates.
                int i = (int)x, j = (int)y; // Lower sample indices.
                int a = (i + 1) % nx, b = (j + 1) % ny; // Wrapped neighbours.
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
                internal static readonly V[] Mineral = new V[Size * Size];
                // Individual aggregate albedo, normalized sRGB.
                internal static readonly float[] Cover = new float[Size * Size];
                // Individual aggregate coverage, fraction.
                internal static readonly float[] Pit = new float[Size * Size];
                // Lost aggregate aperture, fraction.
                internal static readonly float[] Relief = new float[Size * Size];
                // Embedded aggregate relief, m.
                internal static readonly float[] Shell = new float[Size * Size];
                // Barnacle cup wall coverage.
                internal static readonly float[] Hollow = new float[Size * Size];
                // Dark shell aperture coverage.

                // id is a stable aggregate identity.
                static V Pebble(int id)
                {
                    float t = H(id, 17); // Mineral family sample.
                    V c = t < .18f ? RGB(115, 97, 83) :
                          t < .34f ? RGB(62, 51, 46) :
                          t < .49f ? RGB(111, 77, 64) :
                          t < .63f ? RGB(129, 103, 88) :
                          t < .78f ? RGB(77, 68, 62) :
                          t < .91f ? RGB(93, 60, 52) : RGB(139, 119, 103);
                    // Weathered quartz, shale, feldspar and redstone albedo.
                    return c * (.83f + .29f * H(id, 18));
                }

                // count is particle population. small,large are radii, pixels.
                // seed selects a population. shell selects barnacle cups.
                static void Particles(int count, float small, float large, int seed, bool shell)
                {
                    for (int i = 0; i < count; i++) // i is a particle.
                    {
                        int id = seed + i * 11; // Particle identity.
                        float x = Size * H(id, 1), y = Size * H(id, 2); // Centre, pixels.
                        float q = H(id, 3); // Size sample.
                        float r = L(small, large, q * q); // Major radius, pixels.
                        float t = r * (.57f + .41f * H(id, 4)); // Minor radius, pixels.
                        float angle = Tau * H(id, 5); // Particle angle, radians.
                        float ca = Cos(angle), sa = Sin(angle); // Rotation coefficients.
                        float tone = R(id, 6) * .47f + .062f; // Mineral tint.
                        float lift = .0014f + .00117f * r; // Maximum relief, m.
                        float bevel = .81f + .17f * H(id, 7); // Corner truncation.
                        bool missing = !shell && H(id, 8) < .113f; // Lost stone flag.
                        V colour = Pebble(id); // Aggregate albedo.
                        int extent = (int)Ceiling(r + 1); // Bounding radius, pixels.
                        for (int j = (int)y - extent; j <= (int)y + extent; j++) // j is a row.
                        for (int k = (int)x - extent; k <= (int)x + extent; k++) // k is a column.
                        {
                            float dx = k + .5f - x, dy = j + .5f - y; // Offsets, pixels.
                            float u = (dx * ca + dy * sa) / r; // Major-axis fraction.
                            float v = (dy * ca - dx * sa) / t; // Minor-axis fraction.
                            float round = Sqrt(u * u + v * v); // Rounded radial coordinate.
                            float angular = Max(Max(Abs(u), Abs(v)),
                                Max(Abs(.72f * u + .69f * v) / bevel,
                                    Abs(.78f * v - .63f * u) / .93f));
                            // Angular radial coordinate.
                            float d = shell ? round : L(round, angular, .53f);
                            // Normalized aggregate distance.
                            if (d > 1.14f) continue;
                            int at = (j & (Size - 1)) * Size + (k & (Size - 1));
                            // Wrapped destination texel.
                            float cover = 1 - S(.81f, 1.09f, d); // Edge coverage.
                            if (shell)
                            {
                                float cup = 1 - S(.19f, .48f, d); // Aperture coverage.
                                Shell[at] = Max(Shell[at], cover * (1 - .62f * cup));
                                Hollow[at] = Max(Hollow[at], cup);
                            }
                            else
                            {
                                float rim = S(.69f, .91f, d) * cover; // Recessed boundary.
                                float depth = missing ? -lift * (1 - .41f * d) :
                                              lift * (1 - .56f * d * d);
                                // Stone or socket displacement, m.
                                Clast[at] = L(Clast[at], tone, cover) - .17f * rim;
                                Mineral[at] = V.Lerp(Mineral[at], colour, cover);
                                Cover[at] = L(Cover[at], missing ? 0 : 1, cover);
                                Pit[at] = L(Pit[at], missing ? 1 : 0, cover);
                                Relief[at] = L(Relief[at], depth, cover) - .0028f * rim;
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
                        // Texel coordinates, repeats.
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
                        Layer[k] = Tile(u, v + .0027f * a + .001f * b, 17, 211, 105);
                        Fibre[k] = Tile(u + .004f * a, v + .002f * b, 367, 83, 119);
                    }

                    // At the conglomerate repeat width these diameters span 2 to 20 cm.
                    Particles(15300, 1.4f, 4.7f, 200003, false);
                    Particles(1880, 4.3f, 13.93f, 100001, false);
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
                    case Mud: baseColour = RGB(25, 27, 26); break;
                    case Weed: baseColour = RGB(42, 41, 28); break;
                    case Wet: baseColour = RGB(61, 43, 39); break;
                    case Salt: baseColour = RGB(115, 101, 86); break;
                    case Lime: baseColour = RGB(161, 148, 126); break;
                    case Rock: baseColour = RGB(92, 62, 53); break;
                    case Sand: baseColour = RGB(104, 70, 59); break;
                    case Scar: baseColour = RGB(107, 71, 59); break;
                    case Basalt: baseColour = RGB(48, 44, 42); break;
                    case Scree: baseColour = RGB(94, 65, 55); break;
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

                float[] lamina = new float[n]; // Horizontal mineral contrast by texel row.
                if (kind == 5 || kind == 6)
                    for (int j = 0; j < n; j++) // j is a sediment tile row.
                        lamina[j] = Lamination((j + .5f) / n, kind == 6);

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
                    float metal = 0, ao = 1, smooth = .24f; // Mask fractions.
                    float relief = 0; // Physical displacement, m.
                    V colour = baseColour; // Current normalized sRGB albedo.

                    switch (kind)
                    {
                        case 0:
                        {
                            float slime = S(.51f, .77f, .61f * rain + .39f * body);
                            // Thin organic film coverage.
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
                            float blade = .57f * fibre + .29f * rain + .14f * body;
                            // Hanging blade density.
                            float tip = S(.625f, .711f, blade); // Lighter strand coverage.
                            float bare = S(.65f, .86f, .63f * chip + .37f * body);
                            // Wet rock between blades.
                            colour = baseColour * (.72f + .37f * blade + .083f * grit);
                            colour = V.Lerp(colour, RGB(48, 46, 30), tip);
                            colour = V.Lerp(colour, RGB(29, 29, 24), bare);
                            colour = V.Min(colour, RGB(48, 46, 30));
                            relief = .023f * (blade - .5f) + .009f * (chip - .5f) +
                                     .0031f * (grit - .5f) - .0053f * bare;
                            ao = .61f + .33f * blade;
                            smooth = .12f + .097f * rain;
                            break;
                        }
                        case 2:
                        case 3:
                        case 4:
                        {
                            bool wet = kind == 2; // Washed rock flag.
                            float growth = S(.43f, .73f, .51f * rain + .49f * body);
                            // Runoff coverage.
                            float deposit = shell * (wet ? .37f : .89f);
                            // Shell wall coverage.
                            float stain = S(.52f, .76f, .68f * rain + .32f * fibre);
                            // Thin algae and washed channels.
                            colour = baseColour * (light + .13f * stone -
                                     .09f * growth + .08f * (layer - .5f));
                            colour = V.Lerp(colour, wet ? RGB(47, 54, 37) :
                                            RGB(77, 58, 48),
                                            stain * (wet ? .53f : kind == 3 ? .65f : .27f));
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
                        case 23:
                        {
                            float amount = kind == 6 ? .31f : kind == 7 ? .63f :
                                           kind == 23 ? .91f : 1;
                            // Coarse aggregate presence.
                            float lens = S(.67f, .84f, layer); // Thin sandy lamina.
                            float damp = S(.53f, .79f, .77f * rain + .23f * body);
                            // Faint vertical damp coverage.
                            float pit = Grain.Pit[q] * amount; // Lost stone aperture.
                            float cover = Grain.Cover[q] * amount * (1 - .61f * lens);
                            // Embedded stone coverage.
                            V matrix = baseColour * (light + .107f * (layer - .5f) -
                                       .083f * damp); // Red cement albedo.
                            matrix = V.Lerp(matrix, RGB(123, 91, 76),
                                            lens * (kind == 6 ? .27f : .21f));
                            V mineral = Grain.Mineral[q] * (.87f + .23f * grit);
                            // Weathered clast albedo.
                            colour = V.Lerp(matrix, mineral, .57f * cover);
                            colour *= (1 - .41f * pit) * (1 + lamina[j]);
                            relief = .0031f * (chip - .5f) + .0018f * (grit - .5f) +
                                     .0034f * (body - .5f) + .0023f * (layer - .5f) +
                                     amount * Grain.Relief[q] * (kind == 23 ? 1.39f : 1) +
                                     .009f * lamina[j];
                            ao = .97f - .43f * pit - .09f * Max(0, -stone);
                            smooth = .109f + .089f * grain + .093f * cover + .084f * damp;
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
                            // Young foliage coverage.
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
                                         .2f * grit); // Oxidation coverage.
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
                                         .18f * grit + .16f * lap); // Rust coverage.
                            colour = baseColour * (.76f + .17f * wave + .12f * body +
                                                  .09f * rain - .19f * lap);
                            colour = V.Lerp(colour, RGB(111, 65, 43), rust * .89f);
                            colour = V.Lerp(colour, RGB(68, 70, 67), bolt);
                            relief = .015f * wave + .0028f * lap + .0021f * bolt
                                   + .0007f * (grit - .5f) + .001f * rust;
                            metal = .51f * (1 - rust);
                            ao = .91f + .08f * wave - .14f * lap;
                            smooth = .28f + .16f * wave - .21f * rust;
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
                                         .28f * rain + .14f * seam); // Paint loss coverage.
                            float chalk = S(.39f, .76f, .63f * rain + .37f * body);
                            // Paint chalking coverage.
                            float leak = S(.55f, .78f, .76f * rain + .24f * fibre);
                            // Vertical runoff coverage.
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
                        case 22:
                        {
                            float crystal = S(.63f, .87f, .62f * grit + .38f * chip);
                            // Small mineral inclusions.
                            float damp = S(.53f, .79f, .71f * rain + .29f * body);
                            // Damp basalt coverage.
                            colour = baseColour * (light - .13f * damp);
                            colour = V.Lerp(colour, RGB(92, 88, 78), crystal * .61f);
                            relief = .0043f * (chip - .5f) + .0027f * (grit - .5f)
                                   + .0051f * (body - .5f) + .0021f * crystal;
                            ao = .81f + .16f * grain;
                            smooth = .13f + .14f * rain;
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
                            // Mortar coverage.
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
