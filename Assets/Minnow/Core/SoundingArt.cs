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
        const float Rim = High + .7f;          // Level upper edge of dried salt, m.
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
        readonly Bed[] beds = new Bed[BedCount]; // Global geological sequence.

        readonly Dictionary<(Section, int), V[]> cuts =
            new Dictionary<(Section, int), V[]>(); // Additional shared bed-edge samples, m.

        readonly List<Fleece> fleece = new List<Fleece>(); // Complete intertidal colonies awaiting their relief.



        sealed class Fleece
        {
            internal readonly List<Drape> Fringe = new List<Drape>(); // Free lower skirts.
            internal readonly List<Drape> Body = new List<Drape>(); // Overlapping upper growth.
            internal readonly List<Drape> Ledges = new List<Drape>(); // Growth on projecting stones.
            internal int Seed; // Colony variation identity.
        }

        struct Drape
        {
            internal V Root;    // Upper attachment, m.
            internal V Middle;  // Substrate below the attachment, m.
            internal V End;     // Rock beneath the hanging fringe, m.
            internal V Along;   // Horizontal ledge direction.
            internal V Out;     // Seaward direction.
            internal float W;   // Full width, m.
            internal float H;   // Fleece thickness, m.
            internal int Seed;  // Individual spray identity.
            internal V[] Bank;  // Containing land polygon, m, or null on a pot.
        }

        const int WeedLimit = 68000; // Maximum combined Rockweed triangle count.
        const int ForestTarget = 48800; // Desired combined foliage population, triangles.
        const float TurnLimit = .43633231f; // Maximum weed bearing variation, radians.

        const float ShelfTop = 5.84f; // Highest ordinary rockweed attachment, m.
        const float GrowthStep = 1.36f; // Maximum unresolved growth contour span, m.

        readonly Dictionary<(int, V), V> bedNormals =
            new Dictionary<(int, V), V>(); // Accumulated normals by bed and world vertex.

        readonly List<(string Mat, V A, V B, V C, int Region)> softFaces =
            new List<(string, V, V, V, int)>(); // Sandstone faces awaiting shared normals.

        // p is a substrate position in world metres.
        // Return the signed relief of the intertidal shelf, m.
        static float ShelfField(V p)
        {
            float large = Field(p, 7.03f, 7101); // Broad surviving rock ribs.
            float middle = Volume(p, 3.07f, 7102); // Broken blocks.
            float fine = Volume(p, 1.41f, 7103); // Individual hollows and knobs.
            return Max(-1.19f, Min(1.19f,
                   1.13f * large + .81f * middle + .53f * fine));
        }

        // p is a world attachment, m. stone is additional boulder support, fraction.
        // Positive values carry rockweed. All scales are measured in world metres.
        static float WrackField(V p, float stone = 0)
        {
            V q = p + X * (.41f * p.Y) - Z * (.29f * p.Y);
            // Inclined attachment domain, m.
            float broad = .73f * Field(q, 6.1f, 7110) +
                          .27f * Volume(p, 6.1f, 7111);
            // Persistent moisture and sheltered frontage.
            float pocket = Volume(q, 2.3f, 7112); // Washed pockets.
            float tuft = Volume(p, .91f, 7113); // Individual torn margins.
            float ledge = S(-.43f, .77f, ShelfField(p));
            // Surviving rock support fraction.
            float exposure = S(3.6f, 5.8f, p.Y); // Desiccation above the lower shelf.
            float score = .294f + broad + .55f * pocket + .31f * tuft +
                          .137f * ledge + .19f * stone - exposure;
            // Signed attachment strength.
            return Min(score, (ShelfTop - p.Y) * 1.37f);
        }

        // s is a coastal section. Return membership in the near western cliffs.
        static bool WestBed(Section s) =>
            !s.Coast.Island && !s.Coast.Old &&
            s.Coast.Id >= 9 && s.Coast.Id <= 11;

        // p is a world point, m. Return the sheltered village turf mixture.
        static float TurfColour(V p)
        {
            float earth = Field(p, 6.73f, 7120); // Broad soil exposure.
            float straw = Field(p, 2.83f, 7121); // Small dry-grass stands.
            float fibre = Field(p, 1.17f, 7122); // Frayed stand margins.
            return Sat(.47f + .57f * earth + .34f * straw + .21f * fibre);
        }

        // r is a chart reach. x is distance from its clockwise start, m.
        static bool CloseShore(Reach r, float x)
        {
            V q = SoundingWater.EN(r.Edge(x)); // Chart coordinate, m.
            if (r.Island)
                return (r.Id == 1 || r.Id == 2) && q.X >= 680 && q.X <= 820;
            if (r.Id >= 9 && r.Id <= 11) return true;
            if (r.Id == 14 || r.Id == 15) return q.X >= 420 && q.X <= 600;
            if (r.Id == 18) return q.X >= 770;
            if (r.Id == 19) return true;
            return r.Id == 20 && TipDistance(r.Edge(x)) <= 60;
        }

        // s is a connected shoreline section.
        static bool CloseShore(Section s) => s.Close;

        // p is a world point, m. Return nearest charted route distance, m.
        static float SailingDistance(V p)
        {
            p = Flat(p);
            float best = float.MaxValue; // Nearest route distance, m.
            foreach (V[] route in SoundingWater.Routes) // route is a sailing polyline.
                for (int i = 1; i < route.Length; i++) // i is a route segment end.
                    best = Min(best, BellWater.Edge(p, Flat(route[i - 1]), Flat(route[i])));
            return best;
        }

        // r is a shore reach. x is its clockwise coordinate, m.
        static float CapeWeight(Reach r, float x)
        {
            if (r.Island || r.Id < 18 || r.Id > 20) return 0;
            return 1 - S(48, 79, TipDistance(r.Edge(x)));
        }

        // p is a chart-edge point in world metres.
        // Return the across-cape coordinate, m, increasing towards the east.
        static float CapeAcross(V p)
        {
            V q = SoundingWater.EN(p); // Chart coordinates, m.
            return .9701425f * (q.X - 830) + .2425356f * (q.Z - 760);
        }

        // p is a world point, m. Return terminal cap loss, m.
        static float CrownLoss(V p)
        {
            float u = CapeAcross(p); // Across-cape distance, m.
            float a = 1 - S(1.21f, 3.18f, Abs(u - 8.63f));
            float b = 1 - S(1.73f, 3.87f, Abs(u - 29.41f));
            // Two missing crest blocks.
            float slots = S(.17f, .61f, Field(p, 3.87f, 6011));
            // Shorter frost notches.
            float extent = 1 - S(37, 68, TipDistance(p));
            // Terminal exposure.
            return extent * Max(Max(5.87f * a, 5.13f * b),
                               slots * (2.13f + 2.61f * S(-.61f, .51f,
                               Field(p, 8.41f, 6012))));
        }

        // s is a connected profile. Return lower-riser corner loss, m.
        // y is the sampled elevation, m.
        static float MissingCorner(Section s, float y)
        {
            if (s.Cape <= 0) return 0;
            V p = s.Coast.Edge(s.X); // Chart anchor, m.
            float u = CapeAcross(p); // World transverse coordinate, m.
            float axis = 5.13f + .19f * (y - 20.3f);
            // Oblique broken corner centre, m.
            float side = 1 - S(2.41f, 3.37f, Abs(u - axis));
            // Six-metre opening envelope.
            float floor = 16.61f + .13f * u; // Inclined floor, m.
            float rise = S(floor - .17f, floor + .23f, y) *
                         (1 - S(floor + 4.61f, floor + 5.21f, y));
            // Five-metre broken height envelope.
            float face = 1 - S(3, 12, Abs(TipDistance(p)));
            // End face membership.
            return s.Cape * face * side * rise *
                   (2.81f + .57f * Volume(p + Y * y, 2.17f, 6013));
        }

        // p is a world-space rock position, m.
        static float ShellFloor(V p)
        {
            float patch = Field(p, 4.7f, 4601); // Surviving shell sheet.
            float drip = Field(p, .91f, 4602); // Individual downward streaks.
            float gap = S(.19f, .65f, Field(p, 2.13f, 4603)); // Washed gap fraction.
            float thickness = .91f + .38f * patch +
                              .59f * S(.04f, .69f, drip) - .65f * gap;
            // Local shell thickness, m.
            return Rim - Max(.4f, Min(1.6f, thickness));
        }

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
            float x = Abs(n.X), y = Abs(n.Y), z = Abs(n.Z);
            // Absolute projection weights.
            bool top = y >= Max(x, z); // Horizontal projection flag.
            float u = top ? p.X : x > z ? p.Z : p.X; // First distance, m.
            float v = top ? p.Z : p.Y; // Second distance, m.
            bool stone = s == Rock || s == Sand || s == Scar || s == Wet ||
                         s == Mud || s == Salt || s == Lime || s == Weed ||
                         s == Soil || s == Basalt || s == Scree;
            // Natural surface flag.
            if (stone)
            {
                float a = .36f * Sin(.097f * p.X + .123f * p.Z + .21f * p.Y) +
                          .13f * Sin(.41f * p.X - .29f * p.Z);
                // Domain displacement, m.
                float b = .13f * Sin(.32f * u + .18f * v) +
                          .07f * Sin(.61f * v - .23f * u);
                // Secondary displacement, m.
                if (s == Soil)
                {
                    V en = SoundingWater.EN(p); // Chart position, m.
                    bool village = en.X >= 406 && en.X <= 654 &&
                                   en.Z >= 1052 && en.Z <= 1184 &&
                                   p.Y >= 12.3f && p.Y <= 28.7f;
                    // Old Harbor grass and terrace membership.
                    float horizontal = (u + .239f * v + a) / k;
                    // Root and blade traverse, repeats.
                    float vertical = (v - .239f * u + b) / k;
                    // Original soil texture ordinate, repeats.
                    if (!village)
                        return new UV(horizontal, .046f + .357f * F(vertical));
                    float mixture = TurfColour(p); // Local brown-to-straw mixture.
                    float ordinate = .505f + .387f * mixture +
                                     .017f * Sin(3.73f * vertical);
                    // Village palette ordinate, repeats.
                    return new UV(horizontal, ordinate);
                }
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
            float felt = Field(p, 5.3f, 41); // Broad blanket persistence.
            float tuft = Volume(p, 1.38f, 42); // Local attachment field.
            float strand = Noise((p.X + .63f * p.Z) / .83f,
                                 (p.Y + .31f * p.Z) / 3.7f, 43);
            // Vertical weed streaks.
            float crown = Max(2.3f, Min(WeedHigh,
                          3.31f + 1.17f * ledge + 1.21f * felt +
                          .63f * tuft + .43f * strand));
            // Outer weed contour elevation, m.
            float pocket = .72f * Field(p, 3.14f, 44) +
                           .28f * Volume(p, 2.43f, 144);
            // Washed substrate exposure.
            float weed = crown - 5.21f * S(.17f, .54f, pocket);
            // Remaining weed boundary, m.
            float mud = .62f + .19f * Field(p, 5.1f, 47) + .09f * tuft;
            // Dark lower fringe elevation, m.
            return new Sample
            {
                P = p, N = normal,
                MudEdge = mud - p.Y,
                WeedEdge = weed - p.Y,
                ShellEdge = p.Y - ShellFloor(p)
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
                case 3: return Min(a.P.Y - High, a.ShellEdge);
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
            if (mode == 3)
            {
                float sea = a.P.Y - High; // First high-water distance, m.
                float other = b.P.Y - High; // Second high-water distance, m.
                float tide = other < 0 ? Sat(sea / (sea - other)) : 1;
                // Crossing fraction at the level tide.
                float shell = b.ShellEdge < 0 ?
                              Sat(a.ShellEdge / (a.ShellEdge - b.ShellEdge)) : 1;
                // Crossing fraction at the shell margin.
                p = Between(a, b, Min(tide, shell));
                if (tide <= shell) p.P.Y = High;
                else p.ShellEdge = 0;
            }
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
            if (y < High + .5f) return Lime;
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
            float[] planes = { .64f, 5.31f, 10.34f, High, High + .5f }; // Stain heights, m.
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
            float[] levels = { Bottom, .67f, weed, shell, High, High + .5f, top };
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
            internal float Route;     // Distance to the nearest sailing route, m.
            internal float Cape;      // Terminal erosion influence.
            internal float Traverse;  // Projected world geological traverse, m.
            internal float Blanket;   // Local upper weed edge, m.
            internal Cone Fall;       // Dominant local rubble cone.
            internal int CaveId;      // Shared opening identifier or zero.
            internal int Seed;        // Stable section identifier.
            internal bool Corner;     // Chart or principal plan corner.
            internal bool Fault;      // Inner fault back-wall station.
            internal bool Close;      // Boat-level detail eligibility.
            internal bool Coarse;     // Distant rock simplification eligibility.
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
            float cape = Split(p); // Cape province fraction.
            float ridge = 86.5f + 2.4f * Field(p, 93, 102);
            // Unbroken inland ridge elevation, m.
            V q = SoundingWater.EN(p); // Chart position, m.
            if (q.X >= 765 && q.X <= 892 && q.Z < 867)
            {
                float w = 1 - S(48, 89, TipDistance(p)); // Terminal influence.
                float fracture = Field(p, 8.7f, 103); // Cap block exposure.
                float step = fracture < -.32f ? -2.2f :
                             fracture > .37f ? 1.6f : 0; // Broken cap step, m.
                float edge = 81.9f + 1.37f * Field(p, 23.1f, 104) +
                             .69f * Field(p, 3.7f, 106) + step;
                // Terminal basalt crest, m.
                ridge = L(ridge, edge, w);
            }
            return L(h, ridge, cape);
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

        // reaches are clockwise coast strips. guides is their shared inland ring, m.
        static void CapeGuides(List<Reach> reaches, V[] guides)
        {
            for (int i = 0; i < reaches.Count; i++) // i is a guide corner.
            {
                Reach r = reaches[i]; // Outgoing strip.
                if (r.Island || (r.Id != 19 && r.Id != 18)) continue;
                V q = r.Id == 19 ? P(841, 817) : P(819, 814);
                // Inland end of the exposed ridge, m.
                float crest = r.Id == 19 ? 78.3f : 80.1f;
                // Broken inland ridge elevation, m.
                guides[i] = q + Y * (crest + 1.3f * Field(q, 12.7f, 4700));
            }
            for (int i = 0; i < reaches.Count; i++) // i is a terminal strip.
            {
                Reach r = reaches[i]; // Connected coast reach.
                if (r.Island || r.Id < 18 || r.Id > 20) continue;
                r.GA = guides[i];
                r.GB = guides[(i + 1) % guides.Length];
                if (r.Id == 18 || r.Id == 19) r.DA = 50;
                if (r.Id == 19 || r.Id == 20) r.DB = 50;
            }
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
            Reach r = s.Coast; // Supporting shore.
            float x = s.X; // Alongshore position, m.
            V p = r.Edge(x); // Chart anchor, m.
            float fine = Field(p, 1.83f, 150); // Local bedrock variation.
            float broad = Field(p, 8.7f, 151); // Shelf-scale erosion.
            float foot = .32f + .19f * fine; // Waterline setback, m.
            float front = r.Old ? 9.62f + 1.31f * Field(p, 9.4f, 4701) +
                          .58f * fine : s.Front; // High-water setback, m.
            float shelf = S(-.57f, .58f, Field(p, 3.83f, 153));
            // Resistant shelf survival.
            float a = Notch(r, p, 0, out float da); // Lower ledge and dip, m.
            float b = Notch(r, p, 1, out float db); // Upper ledge and dip, m.
            float c = Notch(r, p, 2, out float dc); // Middle ledge and dip, m.
            float hump = .42f + .96f * S(-.61f, .62f,
                         .71f * Field(p, 5, 155) + .39f * Field(p, 2.2f, 156));
            // Raised boulder shelf height, m.
            s.Hump = hump;
            float split = CapeWeight(r, x); // Terminal notch influence.
            float throat = !r.Island && r.Id == 19 ?
                           1 - S(5.3f, 12.7f, Abs(x - .47f * r.Length)) : 0;
            // Single principal wave notch across the terminal face.
            float lower = 5.28f + da * .73f; // Lower contact, m.
            float middle = Max(lower + .79f, 7.13f + dc * .71f);
            // Middle contact, m.
            float upper = Max(middle + .81f, 9.01f + db * .79f);
            // Upper contact, m.
            float shell = ShellFloor(p); // Lower salt edge, m.
            a *= .21f + .79f * S(-.49f, .29f, Field(p, 3.17f, 4702));
            b *= .19f + .81f * S(-.43f, .39f, Field(p, 4.21f, 4703));
            c *= .17f + .83f * S(-.31f, .54f, Field(p, 2.87f, 4704));
            float[] y =
            {
                Bottom, WeedLow, .57f + hump, 1.14f + hump + .11f * broad,
                1.92f + hump + .13f * fine, 2.87f + hump + .13f * broad,
                lower, lower + .19f + .39f * a,
                middle, middle + .17f + .42f * c,
                upper, upper + .21f + .47f * b,
                Min(High, shell), Max(High, shell), Rim
            }; // Ordered profile elevations, m.
            float[] d = new float[WetRows]; // Physical profile recessions, m.
            d[0] = .11f;
            d[1] = foot;
            d[2] = L(foot, front, .14f + .057f * shelf);
            d[3] = L(foot, front, .29f + .12f * shelf);
            d[4] = L(foot, front, .46f + .14f * shelf);
            d[5] = L(foot, front, .77f + .12f * shelf) + .49f;
            float recess = 1.19f + 2.16f * S(-.67f, .68f, Field(p, 12.7f, 152));
            // Broad wave excavation, m.
            float seam = 1.31f * S(.24f, .67f, Field(p, 1.77f, 4705));
            // Vertical washed fissure, m.
            float rib = 1.19f * S(.09f, .62f, Field(p, 3.81f, 4706));
            // Surviving blunt rib projection, m.
            for (int j = 6; j < 12; j++) // j is a wet-rock contact.
            {
                V q = p + Y * y[j]; // World erosion coordinate, m.
                float hollow = .51f + 1.48f *
                               S(-.33f, .57f, Volume(q, 2.37f, 4707));
                // Individual wave pocket depth, m.
                float broken = .49f * Volume(q, 1.16f, 4708) +
                               .32f * Volume(q, 3.31f, 4709);
                // Angular wall relief, m.
                float weight = j < 8 ? .69f : j < 10 ? 1 : .57f;
                // Broad excavation exposure.
                float deep = j < 8 ? 1.76f : j < 10 ? 4.21f : 2.93f;
                // Terminal notch recession, m.
                d[j] = front + recess * weight + hollow + broken +
                       seam - rib + throat * deep + .37f * split;
            }
            d[6] += .79f * a;
            d[7] -= .74f * a;
            d[8] += .83f * c;
            d[9] -= .69f * c;
            d[10] += .91f * b + 1.21f * throat;
            d[11] -= .81f * b + .71f * throat;
            d[12] = front + .49f + .61f * fine + .24f * seam;
            d[13] = front + .13f + .17f * fine;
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
                for (int j = 7; j < 13; j++) // j is a vault shoulder.
                {
                    float t = (j - 6) / 7f; // Shoulder fraction.
                    y[j] = L(vault, High, t);
                    d[j] = front - .11f + .19f * Sin(PI * t);
                }
                y[13] = High;
            }

            for (int j = 0; j < WetRows; j++) // j is a tidal row.
            {
                float depth = d[j]; // Final recession, m.
                if (j > 1 && j < 6 && s.CaveId == 0)
                    depth += .24f * Volume(p + Y * y[j], 2.19f, 154);
                if (j >= 3) depth += s.FaultCut * S(1, 5, y[j]);
                if (r.Old && j > 1)
                {
                    float grade = L(foot, front, Sat(y[j] / Rim));
                    // Eroded bank setback, m.
                    float weight = S(1.3f, 5, y[j]) * (1 - S(10, Rim, y[j]));
                    // Local excavation envelope.
                    float bank = grade + weight * (.53f * (depth - front) +
                                 .57f * fine) + .37f * broad * Sin(PI * y[j] / Rim);
                    // Broken village bank recession, m.
                    float slot = 1.69f + 11.91f * Sat((y[j] - .37f) / 12.33f);
                    // Excavation behind the launch ways, m.
                    depth = L(bank, Max(bank, slot), s.Slip);
                    if (j == WetRows - 1) depth = L(front, 13.6f, s.Slip);
                }
                if (r.Border) depth = .18f + .27f * Sat(y[j] / Max(1, s.Height));
                s.Stone[j] = RockPoint(s, x, depth, y[j]);
            }
            s.Lower = r.Old ? OldGround(SoundingWater.EN(p).X, 34.1f) :
                              s.Stone[WetRows - 1];
        }

        // line is the connected clockwise shoreline.
        // Shared samples keep each cut continuous across triangle boundaries.
        static void Prepare(List<Section> line)
        {
            for (int i = 0; i < line.Count; i++) // i is a shoreline profile.
            {
                Section s = line[i]; // Current profile.
                Section a = line[(i + line.Count - 1) % line.Count];
                Section b = line[(i + 1) % line.Count];
                // Adjacent profiles.
                float shell = ShellFloor(s.Coast.Edge(s.X));
                // Local shell margin, m.
                for (int j = 0; j < WetRows; j++) // j is a tidal contact.
                {
                    V p = s.Stone[j]; // Rock position, m.
                    int low = Math.Max(0, j - 1); // Lower neighbouring contact.
                    int high = Math.Min(WetRows - 1, j + 1); // Upper contact.
                    while (low > 0 && s.Stone[low] == p) low--;
                    while (high + 1 < WetRows && s.Stone[high] == p) high++;
                    V across = b.Stone[j] - a.Stone[j]; // Alongshore chord, m.
                    V rise = s.Stone[high] - s.Stone[low]; // Profile chord, m.
                    V normal = Unit(V.Cross(across, rise),
                                    Unit(Flat(s.Coast.Edge(s.X) - s.Rear), X));
                    // Shared exterior shading direction.
                    float ledge = Sat(.49f + .51f * normal.Y +
                                  .18f * (s.Hump - .82f));
                    // Attachment support fraction.
                    Sample tide = TideSample(p, ledge, normal);
                    // General tidal coverage.
                    if (s.CaveId == 0 && !s.Coast.Border)
                    {
                        tide.MudEdge = s.Stone[1].Y - p.Y;
                        tide.WeedEdge = j == 0 ? -1 : WrackField(p);
                        tide.ShellEdge = p.Y - shell;
                        if (s.Slip > .01f)
                            tide.WeedEdge -= 1.31f * s.Slip *
                                             S(.41f, 2.67f, p.Y);
                    }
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
                if (y < top - 9 || y > top + c.Reach + 9 ||
                    Abs(s.X - c.Centre) > c.Half + 9) continue;
                float v = (y - top) / c.Reach; // Vertical fracture coordinate.
                float axis = c.Centre + c.Shift + v * (.19f * c.Half);
                // Oblique headwall centre, m.
                float width = c.Throat + .24f * c.Half * (1 - Sat(v));
                // Variable exposed half-width, m.
                if (Abs(s.X - axis) > width + 1.4f) continue;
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
                if (index < j.First || index >= j.First + Math.Min(2, j.Count))
                    continue;
                float x = s.X - j.X; // Alongshore offset, m.
                float t = (index - j.First + .42f * phase) / Max(1, j.Count);
                // Relative fracture height.
                if (j.Kind == 0)
                {
                    float step = S(-j.Width, 0, x) *
                                 (1 - S(j.Run * .68f, j.Run, x));
                    // Displaced side with a long return.
                    result += j.Depth * step;
                }
                else if (j.Kind == 1)
                {
                    float width = j.Width * (.59f - .31f * Sat(t));
                    // Half-aperture, m.
                    result += j.Depth * (1 - S(width * .26f, width + .13f, Abs(x)));
                }
                else
                {
                    float extent = j.Run * .39f; // Lost corner length, m.
                    float weight = 1 - S(.14f, extent, Abs(x));
                    // Fracture plan coverage.
                    result += j.Depth * weight *
                              (phase == 0 ? 1 : phase == 1 ? .43f : .08f);
                }
            }
            return result * (1 - .69f * s.Cape);
        }

        // s is a profile. bed is the host sediment.
        // p is a world contact, m. Return irregular bed-edge loss.
        static float EdgeLoss(Section s, Bed bed, V p)
        {
            V tangent = Unit(s.Coast.B - s.Coast.A, X); // World traverse direction.
            float distance = V.Dot(p, tangent); // Projected world coordinate, m.
            float cross = V.Dot(p, V.Cross(tangent, Y));
            // World transverse coordinate, m.
            float x = distance + 2.17f * Field(p, 9.71f, bed.Seed + 701) +
                      .31f * cross; // Warped mineral traverse, m.
            const float period = 6.71f; // Mean surviving fragment period, m.
            float u = x / period + H(bed.Seed, 702); // Fragment coordinate.
            int id = (int)Floor(u); // Fragment identity.
            float width = .31f + 3.67f * H(id, bed.Seed + 703);
            // Broken frontage, m.
            float centre = .5f + .17f * R(id, bed.Seed + 704);
            // Fracture centre within the interval.
            float d = Abs(F(u) - centre) * period; // Distance to fracture, m.
            float blunt = H(id, bed.Seed + 705) < .5f ? .73f : .093f;
            // Surviving flat-width fraction.
            float chip = 1 - S(.5f * width * blunt,
                               .5f * width + .083f, d);
            // Crumbled contact coverage.
            float whole = S(-.31f, .27f, Field(p, 12.71f, bed.Seed + 706));
            // Survival of the intact long edge.
            return chip * (1 - .91f * whole);
        }

        // s is a coast profile. y is elevation, m. x is alongshore distance, m.
        // Return the broad red-wall recession above the local cone, m.
        static float RegionalDepth(Section s, float x, float y)
        {
            Reach r = s.Coast; // Supporting chart reach.
            float height = Max(0, y - s.Start); // Exposed height, m.
            float room = Max(.1f, r.Depth(x) - s.FanDepth - 2.3f);
            // Remaining inland space, m.
            float grade = Min(.24f, room / Max(1, s.RedTop - s.Start));
            // Mean erosion gradient, m/m.
            float d = s.FanDepth + height * grade; // Initial recession, m.
            if (!r.Island && (r.Id == 17 || r.Id == 18 || r.Id == 19))
            {
                float broad = s.Front + s.FaultCut +
                              Min(.177f * Max(0, y - Rim),
                                  Max(.2f, r.Depth(x) - s.Front - 3.7f));
                // Face continuing behind old rockfall, m.
                d = L(d, broad, S(0, 12.7f, height));
            }
            if (r.Old) d = 34.1f + .39f * height;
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
            int key = bed.Seed + row * 83; // Independent panel identity.
            float t = (row + 1f) / (count + 1); // Interior height fraction.
            t += (count == 3 ? .039f : .057f) * R(s.Seed, key + 601);
            V p = V.Lerp(a, b, t); // Interior sediment contact, m.
            if (s.Coast.Border) return p;
            V edge = s.Coast.Edge(s.X); // Shore anchor, m.
            V inland = Unit(Flat(s.Rear - edge), Z); // Local retreat direction.
            V tangent = Unit(s.Coast.B - s.Coast.A, X); // Alongshore direction.
            float shift = s.Drift * R(s.Seed, key + 603); // Alongshore shift, m.
            float body = .61f * Volume(p, 7.83f, bed.Seed + 610) +
                         .37f * Volume(p, 2.47f, key + 611);
            // Soft deposit relief, m.
            float hollow = S(.14f, .61f, Volume(p, 1.91f, key + 612));
            // Local pocket fraction.
            float block = S(.31f, .67f, Field(p, 2.71f, key + 614)) *
                          S(-.17f, .37f, Volume(p, 3.17f, key + 615));
            // Missing sandstone panel coverage.
            float relief = body + (s.Close ? .57f * hollow + .83f * block :
                                    .17f * hollow);
            // Angular face recession, m.
            float weight = Sin(PI * t) * (s.Coast.Old ? .39f : 1);
            // Welded contact envelope.
            float d = V.Dot(Flat(p - edge), inland); // Existing setback, m.
            float room = Flat(s.Rear - edge).Length(); // Physical guide length, m.
            float movement = Max(.17f - d, Min(room - d - .71f, relief * weight));
            // Confined additional retreat, m.
            return p + inland * movement + tangent * shift;
        }

        // s is a profile. datum is the geological volcanic contact, m.
        static float CapContact(Section s, float datum)
        {
            float top = s.Height - .67f; // Bedrock summit, m.
            Reach r = s.Coast; // Supporting chart reach.
            V p = r.Edge(s.X); // Geological anchor, m.
            if (!r.Island && (r.Id == 17 || r.Id == 18 || r.Id == 20) &&
                s.Height > 63)
            {
                float ratio = .291f + .026f * Field(p, 49.7f, 348);
                // Inland volcanic thickness fraction.
                float desired = top - ratio * s.Height; // Inland contact, m.
                datum = Max(top - .35f * s.Height,
                            Min(top - .25f * s.Height, L(datum, desired, .56f)));
            }
            if (s.Cape > 0)
            {
                float side = Sat((CapeAcross(p) + 2) / 45);
                // Position across the exposed cap.
                float contact = 69.71f - 3.31f * side +
                                .73f * Field(p, 12.3f, 6014) +
                                .37f * Field(p, 3.7f, 6015);
                // Third bench head, m.
                datum = L(datum, Min(top - 3.13f, contact), s.Cape);
            }
            return Max(s.Start, Min(top, datum));
        }

        struct RidgeCut
        {
            internal float Weight; // Influence of terminal erosion.
            internal float First;  // First bench lower elevation, m.
            internal float Second; // Second bench lower elevation, m.
            internal float Third;  // Cap apron lower elevation, m.
            internal float A,B,C;  // Three exposed bench widths along the guide, m.
            internal float U,V,W;  // Three bench rises, m.
            internal float Scale;  // Geological-to-guide distance ratio.
            internal float Start;  // Exposed base setback, m.
            internal float Grade;  // Mean riser retreat, m/m.
        }

        // s is a coast section. Return its three independent erosion fronts.
        static RidgeCut Ridge(Section s)
        {
            Reach r = s.Coast; // Supporting reach.
            V p = r.Edge(s.X); // World anchor, m.
            float weight = s.Cape; // Terminal exposure.
            if (weight <= 0) return default;
            float u = CapeAcross(p); // Across-cape coordinate, m.
            float side = Sat((u + 2.3f) / 45.7f);
            // Normalized terminal traverse.
            float distance = Flat(s.Rear - p).Length(); // Physical guide length, m.
            float scale = r.Depth(s.X) / Max(1, distance); // Guide units per metre.
            float first = 8.31f + 3.71f * side +
                          1.71f * Field(p, 9.13f, 4714);
            // Lower bench width, m.
            float second = 13.27f - 4.17f * side +
                           1.93f * Field(p, 12.7f, 4715);
            // Middle bench width, m.
            float third = 9.13f + 2.17f * Field(p, 16.7f, 4716) +
                          1.37f * Field(p, 4.13f, 4717);
            // Upper bench width, m.
            first = Max(6.1f, Min(13.9f, first));
            second = Max(6.1f, Min(13.9f, second));
            third = Max(6.1f, Min(13.9f, third));
            float cleft = (1 - S(1.11f, 3.21f, Abs(u - 22.17f))) *
                          (1 - S(6, 19, Abs(TipDistance(p))));
            // Deep transverse breach in the middle bench.
            float available = Max(0, distance - s.FanDepth / scale - 7.13f);
            // Physical room between the wave wall and ridge, m.
            float fit = Min(1, available / Max(1, first + second + third));
            // Side-face compression at the inland guide.
            first *= fit;
            second *= fit;
            third *= fit;
            float a = 30.61f - 3.71f * side +
                      .47f * Field(p, 12.1f, 4718) +
                      .27f * Field(p, 3.71f, 4719);
            // Lower platform elevation, m.
            float b = 46.61f + 4.23f * side +
                      .71f * Field(p, 15.3f, 4720) - 7.71f * cleft;
            // Middle platform elevation with its cut-through, m.
            float riseA = Max(.17f, first * (.193f +
                          .043f * Field(p, 9.73f, 4721)));
            float riseB = Max(.17f, second * (.217f +
                          .047f * Field(p, 7.71f, 4722)));
            float riseC = Max(.17f, third * (.207f +
                          .053f * Field(p, 11.3f, 4723)));
            // Uphill rises across the three seaward-sloping platforms, m.
            return new RidgeCut
            {
                Weight = weight, First = a, Second = b,
                Third = s.RedTop - riseC,
                A = first, B = second, C = third,
                U = riseA, V = riseB, W = riseC,
                Scale = scale, Start = s.FanDepth,
                Grade = .061f + .017f * Field(p, 13.9f, 4724)
            };
        }

        // s is a terminal profile. y is elevation, m.
        // Return the signed distance inside the southwest-facing loss, m.
        static float CornerField(Section s, float y)
        {
            if (s.Coast.Island || s.Coast.Id != 18 ||
                s.Cape < .51f || s.X < 7 || s.X > 33) return -100;
            RidgeCut cut = Ridge(s); // Actual supporting lower platform.
            V edge = s.Coast.Edge(s.X); // World fracture anchor, m.
            float floor = cut.First + cut.U; // Lower corner elevation, m.
            float h = y - floor; // Height through the failed block, m.
            float axis = 18.71f + .113f * h; // Inclined fracture axis, m.
            float side = 5.53f - Abs(s.X - axis) +
                         .41f * Volume(edge + Y * y, 2.73f, 7433);
            // Signed lateral extent, m.
            float top = 12.03f - h - .091f * (s.X - axis) +
                        .37f * Field(edge, 3.17f, 7434);
            // Ragged upper loss margin, m.
            return Min(side, Min(h, top));
        }

        // cut is the terminal erosion profile. y is elevation, m.
        static float BenchRun(RidgeCut cut, float y) =>
            cut.A * Sat((y - cut.First) / cut.U) +
            cut.B * Sat((y - cut.Second) / cut.V) +
            cut.C * Sat((y - cut.Third) / cut.W);

        // cut describes the erosion fronts. y is elevation, m.
        static bool OnBench(RidgeCut cut, float y) =>
            cut.Weight > .18f &&
            ((y >= cut.First && y <= cut.First + cut.U) ||
             (y >= cut.Second && y <= cut.Second + cut.V) ||
             (y >= cut.Third && y <= cut.Third + cut.W));

        // s is the support. cut describes its exposed benches. p is a bed vertex, m.
        static V CutRidge(Section s, RidgeCut cut, V p)
        {
            if (cut.Weight <= 0 || p.Y <= s.Start + .0001f) return p;
            V edge = s.Coast.Edge(s.X); // Chart anchor, m.
            V ray = Flat(s.Rear - edge); // Inland guide, m.
            float len = Max(.1f, ray.Length()); // Guide length, m.
            V inland = ray / len; // Inland direction.
            float old = V.Dot(Flat(p - edge), inland); // Original setback, m.
            float mean = RegionalDepth(s, s.X, p.Y) / cut.Scale;
            // Regional sediment recession, m.
            float relief = Max(-1.71f, Min(1.93f, old - mean));
            // Surviving local mineral relief, m.
            float y = p.Y; // World elevation, m.
            float run = BenchRun(cut, y) - BenchRun(cut, s.Start);
            // Cumulative exposed bench width, m.
            float baseDepth = cut.Start / cut.Scale; // Actual rim setback, m.
            float blend = S(s.Start, s.Start + 6.1f, y);
            // Loss of inherited wave-wall folds.
            float plane = 5.67f + 1.31f * Field(edge, 19.7f, 6020);
            // Broad undisturbed terminal face, m.
            float originDepth = L(baseDepth, plane, blend);
            // Riser origin after the lower rock has broken, m.
            float fracture = .37f * Volume(p, 3.17f, 4725) +
                             .21f * Volume(p, 1.37f, 4726);
            // Short-range face irregularity, m.
            float target = originDepth + cut.Grade * (y - s.Start) +
                           run + (.73f * relief + fracture) *
                           S(0, 2.1f, y - s.Start);
            // Three-riser recession, m.
            target += MissingCorner(s, y);
            if (OnBench(cut, y))
                target += .23f * Volume(p, 2.13f, 4727);
            target = Max(.37f, Min(len - 3.17f, target));
            return p + inland * ((target - old) * cut.Weight);
        }

        // p is a shoreline anchor, m. t is the alongshore unit direction.
        // Return a continuously warped geological traverse, in joint intervals.
        static float JointTraverse(V p, V t)
        {
            float u = V.Dot(p, t); // Projected world traverse, m.
            float v = V.Dot(p, V.Cross(t, Y)); // World transverse coordinate, m.
            return u / 5.17f +
                   .39f * Sin(u * .181f + v * .047f) +
                   .13f * Sin(u * .391f - v * .019f);
        }

        // index is the independently exposed bed number.
        // Return a cumulative transverse staggering, in joint intervals.
        static float JointPhase(int index)
        {
            return .5f * index + .071f * R(index, 6021);
        }

        // s is a cliff profile. index is an independent bed identity.
        // y is elevation, m. Return joint and block recession, m.
        static float BlockRelief(Section s, int index, float y)
        {
            float u = s.Traverse + JointPhase(index); // Staggered joint coordinate.
            int block = (int)Floor(u); // Local block identity.
            float f = F(u); // Position in the block.
            int key = 6107 + index * 157; // Independent fracture seed.
            float left = .31f + .86f * H(block, key);
            float right = .31f + .86f * H(block + 1, key);
            // Fracture depths at the two ends, m.
            float width = .093f + .067f * H(block, key + 1);
            // Joint return width, fraction of interval.
            float recess = left * (1 - S(.023f, width, f)) +
                           right * S(1 - width, .977f, f);
            // Sharp returns into this block, m.
            float plane = .47f * R(block, key + 2) +
                          .31f * R(block, key + 3) * (2 * f - 1);
            // Individual block setback and tilt, m.
            V p = s.Coast.Edge(s.X) + Y * y; // Physical weathering sample, m.
            float hollow = S(.17f, .61f, Volume(p, 2.31f, key + 4));
            // Local water pocket.
            return plane + recess + .43f * hollow;
        }

        // s is a profile. y is elevation, m. Return a staggered lower-riser bed.
        static int RiserIndex(Section s, float y)
        {
            V p = s.Coast.Edge(s.X); // World geological anchor, m.
            float fall = .033f * CapeAcross(p) + .27f * Field(p, 8.7f, 6022);
            // Oblique change in local bedding, m.
            float h = y + fall; // Height at the lower-riser datum, m.
            return h < 16.37f ? 0 : h < 20.63f ? 1 : h < 24.81f ? 2 : 3;
        }

        // s is a profile. k is the geological contact identity.
        // cut is the local bench geometry. p is a shaped rock point, m.
        static V ErodePanel(Section s, int k, RidgeCut cut, V p)
        {
            if (s.Coast.Border || s.Coast.Old || p.Y <= s.Start + .003f ||
                p.Y >= s.RedTop - .003f) return p;
            int index = Math.Max(0, Math.Min(BedCount - 1, k / BedRows));
            // Host geological interval.
            V edge = s.Coast.Edge(s.X); // Chart-edge anchor, m.
            V ray = Flat(s.Rear - edge); // Guide ray, m.
            float total = Max(.1f, ray.Length()); // Guide length, m.
            V inland = ray / total; // Local erosion direction.
            float d = V.Dot(Flat(p - edge), inland); // Present setback, m.
            float y = p.Y; // Physical elevation, m.
            float face = 1 - S(0, .71f, Max(0, s.Start + .71f - y));
            // Emergence above the welded lower contact.
            float weight = s.Cape > 0 ? s.Cape : s.Close ? .59f : 0;
            // Detailed joint exposure.
            float lowest = s.Cape * (1 - S(26.1f, 29.3f, y));
            // Lower-riser subdivision influence.
            float relief = BlockRelief(s, index, y);
            // Individual bed recession, m.
            if (lowest > 0)
            {
                int layer = RiserIndex(s, y); // Independent lower-riser bed.
                float datum = .033f * CapeAcross(edge) +
                              .27f * Field(edge, 8.7f, 6022);
                // Oblique vertical shift, m.
                float h = y + datum; // Lower-riser geological height, m.
                float seam = Min(Abs(h - 16.37f),
                             Min(Abs(h - 20.63f), Abs(h - 24.81f)));
                // Distance to a subsidiary contact, m.
                float groove = .91f * (1 - S(.047f, .37f, Abs(h - 20.63f)));
                // Principal narrow groove, m.
                float lip = .37f * (1 - S(.043f, .24f, seam));
                // Smaller bed-edge excavation, m.
                relief = L(relief, BlockRelief(s, 141 + layer, y) +
                           groove + lip, lowest);
            }
            float hollow = .37f * Volume(p, 1.73f, 6023 + index) +
                           .19f * Volume(p, .87f, 6024 + index);
            // Sub-panel washout, m.
            float change = (weight * relief + hollow) * face;
            // Local displacement from the shaped rock, m.
            if (OnBench(cut, y)) change *= .23f;
            float limit = Min(total - .79f - d, Max(.21f - d, change));
            // Confined inland change, m.
            return p + inland * limit;
        }

        // s is a west-coast or terminal profile. k is a global contact index.
        // a,b delimit an interior sediment panel, m.
        // Return the depth of a broken thin projecting seam, m.
        static float ThinSeam(Section s, int k, V a, V b)
        {
            int index = Math.Max(0, Math.Min(BedCount - 1, k / BedRows));
            // Host sediment identity.
            V p = s.Coast.Edge(s.X); // Fixed geological anchor, m.
            V t = Unit(s.Coast.B - s.Coast.A, X); // Along-strike direction.
            int seed = 7401 + index * 113; // Independent resistant lens identity.
            float period = 23.7f + 8.3f * H(index, 7402);
            // Mineral occurrence interval, m.
            float u = V.Dot(p, t) + .23f * V.Dot(p, V.Cross(t, Y)) +
                      period * H(index, 7403);
            // Projected world geological traverse, m.
            int id = (int)Floor(u / period); // Local mineral deposit identity.
            float length = 4.1f + 13.83f * H(id, seed);
            // Length of surviving projection, m.
            float centre = (id + .5f) * period +
                           .41f * (period - length) * R(id, seed + 1);
            // Deposit centre, m.
            float edge = .5f * length - Abs(u - centre);
            // Distance inside the taper, m.
            float taper = S(0, Min(2.71f, .27f * length), edge);
            // Fading projection at both ends.
            float fault = s.Coast.Change == 0 ? 1 :
                          S(s.Coast.Slot + .19f, s.Coast.Slot + 3.31f,
                            Abs(s.X - s.Coast.FaultX));
            // Surviving lens fraction close to fault damage.
            float room = S(1.31f, 2.71f, b.Y - a.Y);
            // Vertical accommodation fraction.
            return (.25f + .45f * H(id, seed + 2)) * taper * room * fault;
        }

        // s is a western profile. bed is the host sediment and index its identity.
        // y is elevation, m. Return a slowly weathered rock position, m.
        static V WestPoint(Section s, Bed bed, int index, float y)
        {
            if (y <= s.Start + .001f) return s.Lower;
            if (y >= s.RedTop - .001f) return s.Upper;
            V edge = s.Coast.Edge(s.X); // World geological anchor, m.
            float d = RegionalDepth(s, s.X, y); // Broad erosion plane, m.
            V q = s.At(d, y); // Physical mineral sample, m.
            float deposit = .83f * Field(q, bed.Width, bed.Seed) +
                            .31f * Field(q, 9.71f, bed.Seed + 1);
            // Independent sediment recession, m.
            float hollows = .53f * Volume(q, 4.71f, bed.Seed + 7410) +
                            .31f * Volume(q, 2.37f, bed.Seed + 7411);
            // Soft rounded wall displacement, m.
            float joint = JointDepth(s, index, 1); // Joint recession, m.
            float channel = s.Channel * (.83f + .47f * Field(edge, 6.3f, 156));
            // Drainage incision, m.
            float weight = S(0, 1.71f, y - s.Start) *
                           S(0, 1.13f, s.RedTop - y);
            // Weld to the fan and summit.
            d += weight * (deposit + hollows + joint + channel + BiteDepth(s, y));
            return RockPoint(s, s.X, d, y);
        }

        // s is a western profile. bed is the host interval and k the upper contact.
        // a,b are two welded contacts, m. Add interior weathering samples.
        void WestSpan(Section s, Bed bed, int k, V a, V b)
        {
            float height = b.Y - a.Y; // Exposed vertical span, m.
            if (height < 2.07f) return;
            int count = Math.Max(2, (int)Ceiling(height / 1.71f));
            // Number of continuous wall intervals.
            V[] path = new V[count + 1]; // Shared vertical edge, m.
            path[0] = a;
            path[count] = b;
            V edge = s.Coast.Edge(s.X); // Chart anchor, m.
            V inland = Unit(Flat(s.Rear - edge), Z); // Erosion direction.
            float room = Flat(s.Rear - edge).Length(); // Inland allowance, m.
            for (int i = 1; i < count; i++) // i is an interior support.
            {
                float t = (float)i / count; // Relative elevation.
                V q = V.Lerp(a, b, t); // Chord point, m.
                float erosion = .49f * Volume(q, 4.23f, bed.Seed + 7420) +
                                .31f * Volume(q, 2.31f, bed.Seed + 7421);
                // Hollow or swelling, m.
                float d = V.Dot(Flat(q - edge), inland); // Current setback, m.
                float change = erosion * Sin(PI * t);
                // Welded weathering displacement, m.
                path[i] = q + inland * Max(.21f - d, Min(room - d - .71f, change));
            }
            cuts[(s, k)] = path;
        }

        // s is a western rock profile. Preserve the global primary contacts.
        // Interior rows describe one discontinuous ledge per sufficiently thick bed.
        void WestBeds(Section s)
        {
            V edge = s.Coast.Edge(s.X); // Fixed mineral anchor, m.
            V inland = Unit(Flat(s.Rear - edge), Z); // Local inland unit.
            float plane = Dip(edge) + s.Throw; // Geological elevation offset, m.
            V prior = s.Lower; // Previous primary contact, m.
            for (int i = s.First; i <= s.Last; i++) // i is a geological couplet.
            {
                Bed bed = beds[i]; // Global sediment interval.
                int k = BedRows * (i - s.First); // Local contact offset.
                int global = BedRows * i; // Global contact offset.
                float sag = .31f * Field(edge, 41.7f, bed.Seed + 9) +
                            .11f * Field(edge, 17.3f, bed.Seed + 10);
                // Smooth large-scale bedding variation, m.
                float y = Max(prior.Y, bed.Floor + bed.Soft + plane + sag);
                // Underside of the principal hard bed, m.
                y = Min(y, s.RedTop);
                V under = WestPoint(s, bed, i, y); // Main lower contact, m.
                float lens = Field(under, 28.4f, bed.Seed + 12) +
                             .21f * Field(under, 9.7f, bed.Seed + 11);
                // Resistant sediment continuity.
                float strength = bed.Lens ? S(-.11f, .47f, lens) :
                                 .23f + .77f * S(-.64f, .43f, lens);
                // Intact hard-rock fraction.
                if (bed.Strong) strength = LongLedge(s, bed, under);
                float loss = EdgeLoss(s, bed, under); // Broken edge fraction.
                strength *= 1 - .73f * loss;
                float hard = Min(Max(0, s.RedTop - y), bed.Hard * strength);
                // Exposed resistant thickness, m.
                float projection = Min(1.67f, bed.Projection * strength *
                                   (.53f + .37f *
                                   S(-.37f, .51f, Field(under, 11.3f, bed.Seed + 7422))));
                // Main ledge projection, m.
                float available = V.Dot(Flat(under - edge), inland);
                // Main ledge setback, m.
                projection = Min(projection, Max(0, available - .31f));
                V lip = under, top = under; // Principal ledge contacts, m.
                if (hard > .093f && under != s.Upper)
                {
                    float opening = Min(.61f, .37f * hard);
                    // Undercut vertical aperture, m.
                    lip = under - inland * projection + Y * opening;
                    top = WestPoint(s, bed, i, y + hard);
                    if (top != s.Upper)
                    {
                        float room = V.Dot(Flat(top - edge), inland);
                        // Safe forward allowance, m.
                        top -= inland * Min(.67f * projection, Max(0, room - .23f));
                    }
                }

                float soft = under.Y - prior.Y; // Exposed sandstone thickness, m.
                float fraction = .39f + .21f * H(i, 7423);
                // Mineral horizon position through the uncut bed.
                float datum = bed.Floor + bed.Soft * fraction + plane + sag;
                // Continuous subsidiary ledge elevation, m.
                float thickness = .3f + .3f * H(i, 7424);
                // Resistant subsidiary thickness, m.
                float reach = soft > 2.13f ?
                              ThinSeam(s, global, prior, under) : 0;
                // Subsidiary projection, m.
                if (datum <= prior.Y + .43f ||
                    datum + thickness >= under.Y - .37f)
                    reach = 0;
                float at = Max(prior.Y, Min(under.Y, datum));
                // Clipped horizon elevation, m.
                V root = at <= prior.Y + .001f ? prior :
                         at >= under.Y - .001f ? under :
                         WestPoint(s, bed, i, at);
                // Upper wall of the small undercut, m.
                V nose = root, crest = root; // Subsidiary ledge contacts, m.
                if (reach > .009f)
                {
                    float room = V.Dot(Flat(root - edge), inland);
                    // Safe movement towards the water, m.
                    reach = Min(reach, Max(0, room - .23f));
                    float fade = S(0, .23f, reach); // End-taper fraction.
                    float h = thickness * fade; // Surviving vertical section, m.
                    nose = root - inland * reach + Y * (.19f * h);
                    crest = root - inland * (.79f * reach) + Y * h;
                }
                s.Dry[k] = root;
                s.Dry[k + 1] = nose;
                s.Dry[k + 2] = crest;
                s.Dry[k + 3] = under;
                s.Dry[k + 4] = lip;
                s.Dry[k + 5] = top;
                WestSpan(s, bed, global, prior, root);
                WestSpan(s, bed, global + 3, crest, under);
                prior = top;
            }
            if (prior != s.Upper)
                WestSpan(s, beds[s.Last], BedRows * (s.Last + 1), prior, s.Upper);
        }

        // s is a connected geological profile.
        // Refine each vertical edge once so its two incident faces share every point.
        void RefineBeds(Section s)
        {
            if (WestBed(s))
            {
                WestBeds(s);
                return;
            }
            RidgeCut cut = Ridge(s); // Local erosion model.
            bool fine = s.Close && !s.Coast.Old; // Detailed natural rock flag.
            if (!fine && cut.Weight <= 0) return;
            int first = s.First * BedRows; // First global contact.
            V previous = s.Lower; // Previous raw contact, m.
            V start = s.Lower; // Previous transformed contact, m.
            V edge = s.Coast.Edge(s.X); // Shoreline anchor, m.
            V inland = Unit(Flat(s.Rear - edge), Z); // Local erosion direction.
            float datum = .033f * CapeAcross(edge) +
                          .27f * Field(edge, 8.7f, 6022);
            // Lower-riser geological shift, m.
            float[] breaks = cut.Weight > 0 ? new[]
            {
                16.11f - datum, 16.37f - datum, 16.53f - datum,
                20.31f - datum, 20.63f - datum, 20.84f - datum,
                24.57f - datum, 24.81f - datum, 24.97f - datum,
                cut.First, cut.First + cut.U * .39f, cut.First + cut.U,
                cut.Second, cut.Second + cut.V * .61f, cut.Second + cut.V,
                cut.Third, cut.Third + cut.W * .47f, cut.Third + cut.W
            } : Array.Empty<float>(); // Required elevations, m.
            var times = new List<float>(24); // Reused edge-refinement fractions.
            var path = new List<V>(24); // Reused welded contact path, m.
            for (int j = 0; j <= s.Dry.Length; j++) // j is a geological edge.
            {
                int k = first + j; // Global upper contact.
                V raw = j == s.Dry.Length ? s.Upper : s.Dry[j];
                // Original upper contact, m.
                V end = raw == previous ? start :
                        ErodePanel(s, k, cut, CutRidge(s, cut, raw));
                // Shaped upper endpoint, m.
                if (j < s.Dry.Length) s.Dry[j] = end;
                if (raw != previous)
                {
                    float rise = raw.Y - previous.Y; // Original edge height, m.
                    int phase = k % BedRows; // Upper contact phase.
                    bool soft = phase < 4; // Soft sediment interval.
                    float step = fine ? 1.69f : 2.67f; // Relief interval, m.
                    int count = Math.Max(1, (int)Ceiling(Max(0, rise) / step));
                    // Number of vertical panels.
                    times.Clear();
                    for (int i = 1; i < count; i++) // i is a relief knot.
                        times.Add((i + .107f * R(s.Seed + k, i + 4730)) / count);
                    if (rise > .001f)
                        foreach (float y in breaks) // y is a required contact, m.
                            if (y > previous.Y + .019f && y < raw.Y - .019f)
                                times.Add((y - previous.Y) / rise);

                    float seam = fine && soft && rise > 1.13f && s.Cape < .31f ?
                                 ThinSeam(s, k, previous, raw) : 0;
                    // Short resistant seam projection, m.
                    float at = .43f + .13f * Field(previous, 4.13f, 6270 + k);
                    // Local seam elevation fraction.
                    float lip = at + Min(.13f, .117f / Max(.1f, rise));
                    // Upper seam fraction.
                    if (seam > .063f)
                    {
                        times.Add(at);
                        times.Add(lip);
                    }

                    if (times.Count != 0)
                    {
                        times.Sort();
                        path.Clear();
                        path.Add(start);
                        float last = -.1f; // Last accepted edge fraction.
                        foreach (float t in times) // t is an interior edge fraction.
                        {
                            if (t <= .0001f || t >= .9999f || t - last < .0031f)
                                continue;
                            last = t;
                            V p = V.Lerp(previous, raw, t); // Unmodified point, m.
                            V q = ErodePanel(s, k, cut, CutRidge(s, cut, p));
                            // Broken soft-rock contact, m.
                            if (seam > .063f && Abs(t - lip) < .0031f)
                            {
                                float reach = V.Dot(Flat(q - edge), inland);
                                // Available forward movement, m.
                                q -= inland * Min(seam, Max(0, reach - .21f));
                            }
                            else if (seam > .063f && Abs(t - at) < .0031f)
                                q += inland * (.47f * seam);
                            if (OnBench(cut, p.Y))
                                q.Y += .117f * Volume(q, 1.27f, 4733) * Sin(PI * t);
                            if (q != path[path.Count - 1]) path.Add(q);
                        }
                        if (end != path[path.Count - 1]) path.Add(end);
                        if (path.Count > 2) cuts[(s, k)] = path.ToArray();
                    }
                }
                previous = raw;
                start = end;
            }
            s.Upper = start;
        }

        // s is a coast station. Clip the global geological sequence at the
        // local cone perimeter and at the fixed volcanic contact.
        void Sediment(Section s)
        {
            Reach r = s.Coast; // Supporting reach.
            V p = r.Edge(s.X); // World anchor, m.
            float room = r.Depth(s.X) - s.FanDepth - 2.1f;
            // Retreat allowance, m.
            float retreat = Min(Max(.3f, room), Max(0, s.RedTop - s.Start) * .245f);
            // Upper wall retreat, m.
            float end = s.FanDepth + retreat + .48f * Field(p, 12.1f, 157);
            // Upper red contact setback, m.
            if (!r.Island && r.Id >= 17 && r.Id <= 19)
                end = RegionalDepth(s, s.X, s.RedTop) + .48f * Field(p, 12.1f, 157);
            if (r.Old) end = 34.1f + .39f * (s.RedTop - s.Start);
            if (r.Border) end = .45f;
            if (s.Cap > .01f || s.Cape > .01f)
            {
                float datum = ContactHeight + Dip(r.At(s.X, end, 0)) + s.Throw;
                // Geological volcanic contact, m.
                s.RedTop = CapContact(s, datum);
                s.Cap = Max(0, s.Height - .67f - s.RedTop);
            }
            s.Upper = RockPoint(s, s.X, end, s.RedTop);
            float plane = Dip(r.At(s.X, s.FanDepth + retreat * .43f, 0)) + s.Throw;
            // Regional geological offset, m.
            int first = 0; // First exposed couplet.
            while (first + 1 < BedCount &&
                   beds[first + 1].Floor + plane < s.Start - 2.3f) first++;
            int last = first; // Last exposed couplet.
            while (last + 1 < BedCount &&
                   beds[last + 1].Floor + plane < s.RedTop + 2.3f) last++;
            s.First = first;
            s.Last = last;
            s.Dry = new V[BedRows * (last - first + 1)];
            float previous = s.Start; // Previous accepted contact height, m.
            V prior = s.Lower; // Previous resistant contact, m.
            bool fine = s.Close && !r.Old; // Near-shore detail flag.
            for (int i = first; i <= last; i++) // i is a global couplet.
            {
                Bed bed = beds[i]; // Geological interval.
                int k = BedRows * (i - first); // Profile contact offset.
                float shift = s.Drift * R(s.Seed, bed.Seed + 8);
                // Alongshore contact drift, m.
                float x = s.X + shift; // Alongshore coordinate, m.
                float fraction = Sat((bed.Floor + plane - s.Start) /
                                 Max(1, s.RedTop - s.Start));
                // Relative height through the wall.
                V q = r.At(x, s.FanDepth + retreat * fraction, 0);
                // Mineral field coordinate, m.
                float sag = .46f * Field(q, 34.7f, bed.Seed + 9) +
                            .17f * Field(q, 13.1f, bed.Seed + 10);
                // Local sediment sag, m.
                float y = bed.Floor + bed.Soft + Dip(q) + s.Throw + sag;
                // Lower hard contact, m.
                float lens = Field(q, 28.4f, bed.Seed + 12) +
                             .27f * Field(q, 9.7f, bed.Seed + 11);
                // Mineral continuity.
                float strength = bed.Lens ? S(-.11f, .47f, lens) :
                                 .21f + .79f * S(-.64f, .43f, lens);
                // Surviving resistant fraction.
                float loss = fine ? EdgeLoss(s, bed, q) :
                             S(.18f, .61f, Field(q, 2.43f, bed.Seed + 17));
                // Missing bed-end fraction.
                strength *= 1 - .87f * loss;
                if (bed.Strong)
                    strength = LongLedge(s, bed, q) * (1 - .67f * loss);
                float openingField = .67f * Field(q, 6.73f, bed.Seed + 4734) +
                                     .33f * Field(q, 2.13f, bed.Seed + 4735);
                // Connected excavation field.
                float cavity = S(-.29f, .43f, openingField);
                // Fraction of wave and frost excavation.
                if (fine)
                {
                    float intact = S(.031f, .43f,
                                   Field(q, 14.1f, bed.Seed + 4736));
                    // Unbroken edge fraction.
                    strength *= 1 - .83f * loss * (1 - intact);
                    cavity = L(cavity, .47f, intact * .61f);
                }
                float hard = bed.Hard * strength; // Resistant thickness, m.
                float opening = Min(1.2f, hard * .84f) * cavity;
                // Variable vertical undercut aperture, m.
                if (!fine) opening = Min(.41f, opening);
                y = Max(previous, y);
                V under = BedPoint(s, bed, i, y, x, 0, strength);
                // Back of undercut, m.
                V lip = BedPoint(s, bed, i, y + opening, x, 1, strength);
                // Leading lip, m.
                V top = BedPoint(s, bed, i, y + hard,
                                 s.X + shift * .71f, 2, strength);
                // Upper contact, m.
                if (hard < .055f)
                    lip = top = under;
                else if (under != s.Lower && lip != s.Upper && !r.Border)
                {
                    V inland = Unit(Flat(r.Guide(x) - r.Edge(x)), Z);
                    // Inland unit direction.
                    float depth = V.Dot(Flat(under - r.Edge(x)), inland);
                    // Back-wall recession, m.
                    float intact = bed.Strong ? 1 : .73f + .27f * strength;
                    // Surviving block projection fraction.
                    float reach = Min(Max(0, depth - .19f),
                                  bed.Projection * strength * intact *
                                  (r.Old ? .49f : 1) * cavity);
                    // Undercut projection, m.
                    if (cavity <= .025f) lip = under;
                    else lip = under - inland * reach + Y * opening;
                }
                float thickness = under.Y - prior.Y; // Exposed soft thickness, m.
                int inner = r.Border || thickness <= 4 ? 0 :
                            thickness > 8.7f ? 3 : 2;
                // Number of interior soft-rock rows.
                if (s.Coarse)
                    inner = thickness > 9.7f ? 1 : 0;
                else if (!fine && r.Remote && inner > 1) inner--;
                if (r.Old) inner = 0;
                for (int j = 0; j < 3; j++) // j is an interior soft-rock row.
                    s.Dry[k + j] = j < inner ?
                        SoftPoint(s, prior, under, bed, j, inner) : under;
                s.Dry[k + 3] = under;
                s.Dry[k + 4] = lip;
                s.Dry[k + 5] = top;
                prior = top;
                previous = Min(s.RedTop, y + hard);
            }
            RefineBeds(s);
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
        static bool Terminal(Section s) => s.Cape > .19f;

        // s is a completed intertidal profile.
        // Reshape the ledges before Prepare calculates shared contour normals.
        static void ShoreRelief(Section s)
        {
            Reach r = s.Coast; // Supporting shoreline.
            if (r.Border || s.CaveId != 0) return;
            V edge = r.Edge(s.X); // Chart anchor, m.
            float x = s.X; // Alongshore position, m.
            float limit = r.Depth(x); // Guide-coordinate extent, m.
            float length = Max(.1f, Flat(s.Rear - edge).Length());
            // Physical guide length, m.
            float ratio = limit / length; // Guide units per physical metre.
            float front = Flat(s.Stone[WetRows - 1] - edge).Length();
            // Salt-rim recession, m.
            V inland = Unit(Flat(s.Rear - edge), Z); // Local inland unit.
            float shelf = S(-.63f, .53f, Field(edge, 4.71f, 6301));
            // Resistant shelf survival.
            float broad = Field(edge, 7.03f, 7101); // Large shelf uplift.
            float rough = Field(edge, 1.41f, 7130); // Short waterline variation.
            float toe = Max(.021f, Min(1.18f,
                        .42f + .71f * broad + .43f * rough +
                        .29f * Field(edge, 3.03f, 7131)));
            // Intermittently exposed black toe height, m.
            float height = 5.17f + .47f * Field(edge, 9.3f, 6302) +
                           .29f * Field(edge, 2.71f, 6303);
            // Nominal upper shelf elevation, m.
            height = Max(4.61f, Min(5.71f, height));
            s.Blanket = height;

            if (s.Close && s.Slip < .31f)
            {
                float back = Max(.83f, Min(2.17f,
                             1.37f + .39f * broad +
                             .41f * Field(edge, 2.47f, 6305)));
                // Recess behind the lowest ledge, m.
                float lip = Max(.49f, back - .37f - .39f * shelf +
                            .21f * rough);
                // Lowest rock projection setback, m.
                float upper = Max(lip + 1.83f,
                              Min(6.37f, .61f * front + .93f));
                // Upper shelf setback, m.
                float[] depth =
                {
                    0, back, lip,
                    L(lip, upper, .29f), L(lip, upper, .63f), upper
                }; // Initial shelf setbacks, m.
                float[] level =
                {
                    Bottom, toe, 1.53f, 2.53f, 3.77f, height
                }; // Initial shelf elevations, m.
                for (int j = 2; j <= 4; j++) // j is a broken shelf contact.
                {
                    V q = edge + inland * depth[j] + Y * level[j];
                    // Physical field sample, m.
                    float lift = ShelfField(q); // Broken-rock uplift, m.
                    float cut = .49f * Volume(q, 3.03f, 7132) +
                                .37f * Volume(q, 1.41f, 7133);
                    // Erosion perpendicular to the shore, m.
                    level[j] += lift;
                    depth[j] = Max(.43f, depth[j] + cut - .27f * lift);
                }
                level[2] = Max(toe + .29f, Min(height - 1.53f, level[2]));
                level[3] = Max(level[2] + .31f, Min(height - .83f, level[3]));
                level[4] = Max(level[3] + .31f, Min(height - .31f, level[4]));
                depth[3] = Max(depth[2] + .23f, depth[3]);
                depth[4] = Max(depth[3] + .23f, depth[4]);
                depth[5] = Max(depth[4] + .19f, depth[5]);
                if (r.Old)
                {
                    float ceiling = s.Stone[6].Y - .13f;
                    // Available shelf height below the village bank, m.
                    level[5] = Min(level[5], ceiling);
                    for (int j = 4; j >= 2; j--) // j is a compressed shelf row.
                        level[j] = Min(level[j], level[j + 1] - .17f);
                }
                for (int j = 1; j <= 5; j++) // j is an actual shelf contact.
                    s.Stone[j] = RockPoint(s, x, depth[j] * ratio, level[j]);
                s.Blanket = level[5];
            }
            else if (s.Slip < .31f)
            {
                float previous = Min(toe, s.Stone[2].Y - .12f);
                // Lower surviving contact, m.
                s.Stone[1].Y = Max(.021f, previous);
                previous = s.Stone[1].Y;
                for (int j = 2; j <= 4; j++) // j is a distant shelf row.
                {
                    V p = s.Stone[j]; // Original contact, m.
                    float lift = .71f * ShelfField(p); // Shelf relief, m.
                    float high = s.Stone[5].Y - (5 - j) * .17f;
                    // Upper allowed contact, m.
                    p.Y = Max(previous + .13f, Min(high, p.Y + lift));
                    float d = Flat(p - edge).Length() +
                              .29f * Volume(p, 2.31f, 7134) - .19f * lift;
                    // Actual setback, m.
                    s.Stone[j] = RockPoint(s, x, Max(.27f, d) * ratio, p.Y);
                    previous = p.Y;
                }
            }

            if (!r.Old && (s.Close || s.Cape > .09f))
            {
                float baseY = s.Stone[5].Y; // Last shelf contact, m.
                float h0 = Max(baseY + .17f, 5.87f +
                           .69f * Field(edge, 8.13f, 6310) +
                           .29f * Field(edge, 2.37f, 6311));
                float h1 = Max(h0 + .41f, 7.69f +
                           .87f * Field(edge, 11.3f, 6312) +
                           .37f * Field(edge, 3.17f, 6313));
                float h2 = Max(h1 + .41f, 9.39f +
                           .61f * Field(edge, 7.47f, 6314));
                // Three wet-rock contact elevations, m.
                h2 = Min(h2, s.Stone[12].Y - .41f);
                h1 = Min(h1, h2 - .41f);
                h0 = Min(h0, h1 - .41f);
                for (int j = 0; j < 3; j++) // j is a wet-rock horizon.
                {
                    int k = 6 + 2 * j; // First horizon contact.
                    float y = j == 0 ? h0 : j == 1 ? h1 : h2;
                    // Horizon elevation, m.
                    float keep = S(.11f, .57f,
                                 Field(edge, 8.61f + j * 1.71f, 6320 + j));
                    // Surviving ledge fraction.
                    float d0 = Flat(s.Stone[k] - edge).Length();
                    float d1 = Flat(s.Stone[k + 1] - edge).Length();
                    // Existing recessions, m.
                    float d = .5f * (d0 + d1) +
                              .41f * Volume(edge + Y * y, 2.37f, 6330 + j);
                    // Pocket setback, m.
                    float run = (.21f + .74f * keep) *
                                S(-.21f, .41f, Field(edge, 3.13f, 6340 + j));
                    // Overhang, m.
                    float rise = .07f + .23f * keep;
                    // Resistant thickness, m.
                    s.Stone[k] = RockPoint(s, x, (d + run * .51f) * ratio, y);
                    s.Stone[k + 1] = keep < .13f ? s.Stone[k] :
                        RockPoint(s, x, (d - run * .49f) * ratio, y + rise);
                }
            }
            else if (s.Coarse)
            {
                s.Stone[2] = s.Stone[1];
                s.Stone[4] = s.Stone[3];
                s.Stone[7] = s.Stone[6];
                s.Stone[9] = s.Stone[8];
                s.Stone[11] = s.Stone[10];
            }
        }

        // s is a completed coast section with its cap already attached.
        static void RidgeCrest(Section s)
        {
            if (!Terminal(s)) return;
            V lip = s.Top[CapRows - 1]; // Last exposed basalt block, m.
            float width = Flat(s.Rear - lip).Length(); // Remaining ridge width, m.
            float a = Min(.39f, 2.73f / Max(.1f, width)); // First crest fraction.
            float b = Max(a, Min(.81f, a + 3.61f / Max(.1f, width)));
            // Second crest fraction.
            s.Seat = V.Lerp(lip, s.Rear, a);
            s.Back = V.Lerp(lip, s.Rear, b);
            s.Seat.Y += .71f * Field(s.Seat, 3.41f, 4737);
            s.Back.Y += .93f * Field(s.Back, 4.13f, 4738);
        }

        // r is a chart reach. x is alongshore distance, m.
        // seed is the sample identity. corner locks a principal plan break.
        // fault identifies a notch back. drift is row movement allowance, m.
        Section Wall(Reach r, float x, int seed, bool corner, bool fault, float drift)
        {
            V p = r.Edge(x); // World shoreline anchor, m.
            float limit = r.Depth(x); // Available inland coordinate, m.
            float gully = Drainage(r, x); // Drainage influence.
            bool close = CloseShore(r, x); // Near-shore detail eligibility.
            float route = r.Border ? float.MaxValue : SailingDistance(p);
            // Nearest charted route distance, m.
            float cape = CapeWeight(r, x); // Terminal erosion influence.
            float height = LandHeight(p, r.Island) -
                           gully * (9.1f + 3.73f * H(r.Seed, 174));
            // Regional crest elevation, m.
            if (r.Old) height = 26.1f + 1.53f * Field(p, 83, 175);
            if (r.Border) height = r.Guide(x).Y;
            if (cape > 0)
            {
                float summit = 82.17f + 1.13f * Field(p, 13.71f, 6350) +
                               .43f * Field(p, 3.23f, 6351) - CrownLoss(p);
                // Fractured basalt silhouette, m.
                height = L(height, summit, cape);
            }
            height = Max(25, Min(90, height));
            float front = Max(1.94f, Min(limit - 5.3f, Plan(r, x)));
            // Principal shore recession, m.
            if (cape > 0)
            {
                float face = 5.17f + 1.41f * Field(p, 17.3f, 6352) +
                             .67f * Field(p, 4.71f, 6353);
                // Independent lower wave-cut plane, m.
                front = L(front, face, cape);
                front = Max(2.3f, Min(limit - 7.3f, front));
            }
            if (r.Old) front = 34.1f;
            if (r.Border) front = .45f;
            float centre = r.Length * .54f; // Cave centre, m.
            float half = 5.31f + 1.73f * H(r.Seed, 180); // Cave half-width, m.
            float u = (x - centre) / half; // Normalized vault coordinate.
            bool mouth = r.Cave && Abs(u) <= 1.0001f; // Open vault flag.
            if (r.Cave)
            {
                float w = 1 - S(half, half + 5.3f, Abs(x - centre));
                // Cave shoulder fraction.
                front = L(front, Min(6.1f, limit - 9.3f), w);
            }
            float displacement = r.Throw + (x > r.FaultX ? r.Change : 0);
            // Cumulative geological displacement, m.
            float cut = r.Change == 0 ? 0 :
                        r.Cut * (1 - S(r.Slot * .26f, r.Slot, Abs(x - r.FaultX)));
            // Fault slot depth, m.
            bool volcanic = !r.Island && !r.Border && !r.Old &&
                            r.Id >= 16 && r.Id <= 22 && Split(p) > .025f;
            // Volcanic province.
            float contact = ContactHeight + Dip(r.At(x, front + 4, 0)) + displacement;
            // Geological volcanic contact, m.
            float red = volcanic ? Min(height - .67f, contact) : height - .67f;
            // Initial red sediment ceiling, m.
            if (volcanic && height > 63 && (r.Id == 17 || r.Id == 18 || r.Id == 20))
                red = Min(red, height * .75f - .67f);
            red = Max(Rim + .2f, red);
            float east = SoundingWater.EN(p).X; // Chart easting, m.
            V tangent = Unit(r.B - r.A, X); // Geological traverse direction.
            var s = new Section
            {
                Coast = r, X = x, Seed = seed, Front = front, Height = height,
                RedTop = red, Start = r.Old ? OldGround(east, 34.1f).Y : Rim,
                Cap = Max(0, height - .67f - red),
                Channel = gully, Throw = displacement, FaultCut = cut,
                Corner = corner, Fault = fault, Close = close, Route = route,
                Cape = cape, Traverse = JointTraverse(p, tangent),
                Coarse = !close && cape < .01f &&
                         (r.Remote || route > 430 || r.Border),
                Drift = corner || fault || mouth || r.Border ? 0 :
                        drift * (close ? .37f : 1),
                Rear = r.Guide(x), CaveU = Max(-1, Min(1, u)),
                CaveId = mouth ? (r.Island ? 100 : 1) + r.Id : 0,
                Slip = r.Old ? 1 - S(4.4f, 7.6f, Abs(east - 520)) : 0
            }; // Connected shoreline profile.
            ChooseCone(s);
            if (s.Fall != null && cape > 0)
            {
                s.FanRise *= 1 - S(.13f, .81f, cape);
                if (s.FanRise < .13f)
                {
                    s.FanRise = 0;
                    s.Fall = null;
                }
            }
            WetWall(s);
            ShoreRelief(s);
            FanSurface(s);
            if (r.Old)
            {
                s.FanDepth = 34.1f;
                s.Start = s.Lower.Y;
            }
            Sediment(s);
            Summit(s);
            RidgeCrest(s);
            return s;
        }

        // line receives clockwise samples. r is a chart reach.
        // spacing scales remote intervals. serial is a stable identity counter.
        void SampleReach(List<Section> line, Reach r, float spacing, ref int serial)
        {
            var points = new List<float> { 0 }; // Required reach coordinates, m.
            if (!r.Border)
            {
                foreach (Plane face in r.Faces) // face is a principal plan facet.
                {
                    if (face.A > .01f) points.Add(face.A);
                    if (face.B < r.Length - .01f) points.Add(face.B);
                }
                foreach (Cone c in r.Cones) // c is a rubble cone.
                {
                    points.Add(c.Centre - c.Half);
                    points.Add(c.Centre + c.Half);
                    points.Add(c.Centre + c.Shift - c.Throat);
                    points.Add(c.Centre + c.Shift + c.Throat);
                    if (!r.Remote) points.Add(c.Centre);
                }
                foreach (Fracture joint in r.Joints) // joint is a geological break.
                {
                    if (r.Remote && joint.Kind == 0) continue;
                    points.Add(joint.X);
                    if (!r.Remote || joint.Kind == 1)
                        points.Add(joint.X - joint.Width * .57f);
                    if (joint.Kind == 1) points.Add(joint.X + joint.Width * .57f);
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
                    float half = 5.31f + 1.73f * H(r.Seed, 180);
                    // Vault half-width, m.
                    for (int i = 0; i <= 10; i++) // i is an arch station.
                        points.Add(r.Length * .54f + half * (i / 5f - 1));
                }
                if (!r.Island && (r.Id == 18 || r.Id == 20))
                {
                    float a = TipDistance(r.A), b = TipDistance(r.B);
                    // Distances from the end face, m.
                    float[] limits = { 12, 28, 48, 60, 79 }; // Ridge stations, m.
                    foreach (float d in limits) // d is a required ridge station, m.
                    {
                        float t = (d - a) / (b - a); // Reach fraction.
                        if (t > 0 && t < 1) points.Add(t * r.Length);
                    }
                }
                if (!r.Island && r.Id == 19)
                {
                    float[] ends =
                    {
                        1.7f, 2.5f, 7.3f, 8.7f, 10.3f, 18.9f,
                        20.8f, 22.2f, 23.6f, 25.3f, 27.3f, 29.4f, 31.5f, 33.2f
                    }; // Block, corner and cleft coordinates, m.
                    float a = CapeAcross(r.A), b = CapeAcross(r.B);
                    // Terminal traverse bounds, m.
                    foreach (float u in ends) // u is an erosion anchor, m.
                    {
                        float t = (u - a) / (b - a); // Reach fraction.
                        if (t > 0 && t < 1) points.Add(t * r.Length);
                    }
                }
                if (r.Old && r.Id == 14)
                {
                    float[] edges = { 512.4f, 515.6f, 520, 524.4f, 527.6f };
                    // Launch-way cutting coordinates, chart m east.
                    foreach (float e in edges) // e is a cutting easting, m.
                        points.Add((560 - e) * r.Length / 140);
                }
                float eastA = SoundingWater.EN(r.A).X;
                float eastB = SoundingWater.EN(r.B).X; // Reach-end eastings, m.
                if (Abs(eastB - eastA) > .01f)
                {
                    float[] boundaries = { 600, 680, 770, 820 };
                    // Measured close frontage limits, m east.
                    foreach (float e in boundaries) // e is a detail boundary, m.
                    {
                        float t = (e - eastA) / (eastB - eastA);
                        // Reach fraction.
                        if (t > 0 && t < 1 &&
                            (r.Old || r.Island && (r.Id == 1 || r.Id == 2) ||
                             !r.Island && r.Id == 18))
                            points.Add(t * r.Length);
                    }
                }
            }
            points.Add(r.Length);
            points.Sort();
            var anchors = new List<float>(); // Unique geometric coordinates, m.
            foreach (float x in points) // x is a proposed station, m.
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
                float mid = (a + b) * .5f; // Interval midpoint, m.
                bool fan = false; // Rubble frontage.
                foreach (Cone c in r.Cones) // c is a local failure.
                    if (Abs(mid - c.Centre) < c.Half) fan = true;
                bool fine = CloseShore(r, mid); // Detailed frontage.
                bool tip = CapeWeight(r, mid) > .24f; // Terminal ridge frontage.
                float step = r.Border ? 61 :
                             tip ? 1.32f :
                             fine ? (r.Old ? 1.79f : 1.57f) :
                             r.Remote ? (fan ? 5.13f : 8.71f) * spacing :
                             fan ? 3.71f * spacing :
                             5.67f * spacing;
                // Alongshore resolution, m.
                int n = Math.Max(1, (int)Ceiling((b - a) / step));
                // Section count in this interval.
                float width = (b - a) / n; // Mean sampling distance, m.
                for (int j = 0; j < n; j++) // j is a local section.
                {
                    float x = a + (j + (j == 0 ? 0 :
                              (fine ? .117f : .13f) * R(r.Seed + i, j + 182))) * width;
                    // Alongshore coordinate, m.
                    bool fault = r.Change != 0 &&
                                 Abs(Abs(x - r.FaultX) - r.Slot * .26f) < .045f;
                    // Inner fault margin membership.
                    line.Add(Wall(r, x, serial++, j == 0, fault, width * .29f));
                }
            }
        }

        // a,b are adjacent sections. Fill the old village terrace where needed.
        void Terrace(Section a, Section b)
        {
            float[] rows = { 13.9f, 16.8f, 18.3f, 20.7f, 23.6f,
                             25.2f, 27.1f, 29.7f, 32.3f, 34.1f };
            // Shared village terrace coordinates, m.
            V p = a.Stone[WetRows - 1], q = b.Stone[WetRows - 1];
            // Actual salt-rim contacts, m.
            float ea = SoundingWater.EN(a.Coast.Edge(a.X)).X;
            float eb = SoundingWater.EN(b.Coast.Edge(b.X)).X;
            // Terrace frontage eastings, m.
            for (int j = 0; j < rows.Length; j++) // j is a bank interval.
            {
                float d = rows[j]; // Upper terrace coordinate, m.
                V u = a.Coast.Old ? OldGround(ea, d) : a.Lower;
                V v = b.Coast.Old ? OldGround(eb, d) : b.Lower;
                // Following terrain contacts, m.
                if (j == rows.Length - 1) { u = a.Lower; v = b.Lower; }
                BankTriangle(p, q, v);
                BankTriangle(p, v, u);
                p = u;
                q = v;
            }
        }

        // p is a bank contact in world metres.
        // Positive values carry the olive root mat.
        static float BankCover(V p)
        {
            float broad = Field(p, 7.31f, 6401); // Coherent turf patch.
            float edge = Field(p, 2.17f, 6402); // Torn turf edge.
            float scar = Volume(p, 1.67f, 6403); // Small exposed soil break.
            float cover = .63f * broad + .27f * edge + .21f * scar + .113f;
            // Signed vegetation occupancy.
            float path = Min(Abs(p.Y - 13.84f), Abs(p.Y - 17.61f));
            // Nearest abandoned path elevation difference, m.
            cover -= .21f * (1 - S(.047f, .23f, path));
            if (p.Y > 24) cover += .31f * S(24, 26, p.Y);
            return cover;
        }

        // a,b,c are bank triangle corners, m.
        // The same cut intersections serve both the turf and exposed rock.
        void BankTriangle(V a, V b, V c)
        {
            if (a == b || b == c || a == c) return;
            float x = BankCover(a), y = BankCover(b), z = BankCover(c);
            // Signed turf boundary values.
            V centre = (a + b + c) / 3; // Material sample, m.
            string stone = Field(centre, 5.17f, 6404) > .13f ? Scree : Rock;
            // Weathered substrate.
            V normal = V.Cross(b - a, c - a); // Area vector, square m.
            V expected = V.Zero; // Real overhangs keep their winding.
            // Open side on the upward village bank.
            bool l = x >= 0, m = y >= 0, r = z >= 0;
            // Root-mat membership flags.
            if (l == m && m == r)
            {
                Tri(l ? Soil : stone, a, b, c, expected);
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
            V p = MineralCrossing(a, b, x, y); // First shared intersection, m.
            V q = MineralCrossing(a, c, x, z); // Second shared intersection, m.
            string one = x >= 0 ? Soil : stone; // Isolated vertex finish.
            string two = x >= 0 ? stone : Soil; // Remaining finish.
            Tri(one, a, p, q, expected);
            Tri(two, p, b, c, expected);
            Tri(two, p, c, q, expected);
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

        // mat is the exposed sediment. a,b,c are ordered corners, m.
        // region identifies a continuous bed bounded by joints.
        void FineTriangle(string mat, V a, V b, V c, int region)
        {
            V cross = V.Cross(b - a, c - a); // Doubled face area, square m.
            float area = cross.Length(); // Doubled area magnitude, square m.
            if (area < .000001f) return;
            if (region < 0)
            {
                Tri(mat, a, b, c, V.Zero);
                return;
            }
            V weighted = cross / Sqrt(area); // Square-root-area weighted normal.

            // p is a shared contact position, m.
            void Accumulate(V p)
            {
                var key = (region, p); // Independent smooth surface vertex.
                bedNormals.TryGetValue(key, out V prior); // Existing normal sum.
                bedNormals[key] = prior + weighted;
            }

            Accumulate(a);
            Accumulate(b);
            Accumulate(c);
            softFaces.Add((mat, a, b, c, region));
        }

        // Finish the shared normals without blending across an exposed contact.
        void FinishBeds()
        {
            foreach (var face in softFaces) // face is a completed smooth-bed triangle.
            {
                V a = face.A, b = face.B, c = face.C; // Ordered vertices, m.
                V normal = Unit(V.Cross(b - a, c - a), Y); // Geometric normal.
                string mat = face.Mat; // Exposed mineral finish.
                int region = face.Region; // Joint-bounded smoothing identity.
                V na = Unit(bedNormals[(region, a)], normal);
                V nb = Unit(bedNormals[(region, b)], normal);
                V nc = Unit(bedNormals[(region, c)], normal);
                // Shared corner shading normals.
                T(mat, a, b, c, V.Zero, Map(mat, a, normal),
                  Map(mat, b, normal), Map(mat, c, normal), na, nb, nc);
            }
            bedNormals.Clear();
            softFaces.Clear();
            cuts.Clear();
        }

        // a,b are adjacent profiles. k is the upper global contact.
        // p,q,r,t are ordered panel corners, m. mat is its mineral finish.
        // region identifies the bed and contact side.
        void BedPanel(Section a, Section b, int k, V p, V q, V r, V t,
                      string mat, int region)
        {
            cuts.TryGetValue((a, k), out V[] left); // Left profile path, m.
            cuts.TryGetValue((b, k), out V[] right); // Right profile path, m.
            int n = left == null ? (p == t ? 0 : 1) : left.Length - 1;
            int m = right == null ? (q == r ? 0 : 1) : right.Length - 1;
            // Profile interval counts.
            int phase = ((k % BedRows) + BedRows) % BedRows;
            // Upper contact identity within the bed.
            int smooth = region; // Local smoothing region.
            if (region >= 0)
            {
                if (phase == 1 || phase == 4) smooth = -1;
                else if (phase == 2 || phase == 5) smooth = region + 1;
            }
            int i = 0, j = 0; // Current profile sample indices.
            V l = p, h = q; // Current transverse edge, m.
            while (i < n || j < m)
            {
                V u = i < n ? left == null ? t : left[i + 1] : l;
                V v = j < m ? right == null ? r : right[j + 1] : h;
                // Next proposed profile vertices, m.
                float la = (float)(i + 1) / Math.Max(1, n);
                float lb = (float)(j + 1) / Math.Max(1, m);
                // Relative progress up both profiles.
                if (region >= 0 || a.Cape > .01f || b.Cape > .01f)
                {
                    if (t.Y - p.Y > .19f) la = (u.Y - p.Y) / (t.Y - p.Y);
                    if (r.Y - q.Y > .19f) lb = (v.Y - q.Y) / (r.Y - q.Y);
                }
                bool advance = j >= m || i < n &&
                               (la < lb - .0001f || Abs(la - lb) <= .0001f &&
                                V.DistanceSquared(h, u) < V.DistanceSquared(l, v));
                // Shorter compatible transverse edge.
                V next = advance ? u : v; // Third vertex, m.
                V centre = (l + h + next) / 3; // Physical mineral sample, m.
                V normal = Unit(V.Cross(h - l, next - l), Y);
                // Geometric exterior normal.
                string finish = mat; // Local mineral finish.
                if (normal.Y > .67f && (Terminal(a) || Terminal(b)))
                    finish = Field(centre, 3.17f, 4742) > -.29f ? Scree : Rock;
                else if (a.Cape > .67f && b.Cape > .67f && centre.Y < 45.7f)
                {
                    float datum = centre.Y + .033f * CapeAcross(centre);
                    // Geological height through the lower massive beds, m.
                    bool sandy = datum > 20.63f && datum < 24.81f ||
                                 datum > 37.37f && datum < 41.13f;
                    // Surviving finer sediment intervals.
                    finish = sandy ? Sand : Rock;
                }
                float fa = Max(BreakField(a, l.Y), CornerField(a, l.Y));
                float fb = Max(BreakField(b, h.Y), CornerField(b, h.Y));
                Section support = advance ? a : b; // Support of the third vertex.
                float fc = Max(BreakField(support, next.Y),
                               CornerField(support, next.Y));
                // Three signed break distances, m.
                if (Max(fa, Max(fb, fc)) >= 0)
                    MineralTriangle(finish, l, h, next, fa, fb, fc, smooth);
                else
                    FineTriangle(finish, l, h, next, smooth);
                if (advance) { l = u; i++; }
                else { h = v; j++; }
            }
        }

        // a,b are neighbouring sections. index is the global bed number.
        static int SmoothingRegion(Section a, Section b, int index)
        {
            if (!WestBed(a) || !WestBed(b) || a.Coast != b.Coast) return -1;
            Reach r = a.Coast; // Continuous supporting reach.
            float middle = .5f * (a.X + b.X); // Panel centre, m.
            int part = r.Change != 0 && middle > r.FaultX ? 1 : 0;
            // Displaced side of the regional fault.
            foreach (Fracture joint in r.Joints) // joint is a local break.
            {
                if (index < joint.First ||
                    index >= joint.First + Math.Min(2, joint.Count)) continue;
                if (middle > joint.X - joint.Width * .57f) part += 2;
                if (middle > joint.X + joint.Width * .57f) part += 2;
            }
            foreach (Plane face in r.Faces) // face is an exposed plan facet.
            {
                if (!face.Corner) continue;
                if (middle > face.A) part += 2;
                if (middle > face.B) part += 2;
            }
            return 1000000 * r.Id + 1000 * index + part * 4;
        }

        // mat is the surrounding sediment. a,b,c are actual triangle vertices, m.
        // x,y,z are the signed fresh-break field at those vertices, m.
        // The cut edge follows the interpolated contour through the triangles.
        void MineralTriangle(string mat, V a, V b, V c,
                             float x, float y, float z, int region = -1)
        {
            bool l = x >= 0, m = y >= 0, r = z >= 0;
            // Fresh-break membership at the three corners.
            if (l == m && m == r)
            {
                FineTriangle(l ? Scar : mat, a, b, c, l ? -1 : region);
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
            V p = MineralCrossing(a, b, x, y);
            V q = MineralCrossing(a, c, x, z);
            // Shared break intersections, m.
            string one = x >= 0 ? Scar : mat; // Isolated vertex finish.
            string two = x >= 0 ? mat : Scar; // Remaining polygon finish.
            FineTriangle(one, a, p, q, one == Scar ? -1 : region);
            FineTriangle(two, p, b, c, two == Scar ? -1 : region);
            FineTriangle(two, p, c, q, two == Scar ? -1 : region);
        }


        // a,b are adjacent profiles. k is the lower global contact index.
        // p,q,r,t are the four corresponding physical corners, m.
        void Course(Section a, Section b, int k, V p, V q, V r, V t)
        {
            if (p == t && q == r) return;
            int index = Math.Max(0, Math.Min(BedCount - 1, (k + 1) / BedRows));
            // Geological couplet number.
            int phase = ((k % BedRows) + BedRows) % BedRows;
            // Local contact interval.
            Bed bed = beds[index]; // Geological interval.
            bool soft = phase < 3 || phase == 5; // Soft-rock exposure.
            string mat = soft && bed.Sandy ? Sand : Rock; // Exposed sediment.
            if (a.Coast.Border && b.Coast.Border) mat = Soil;
            if (a.Coast.Old && b.Coast.Old)
            {
                BankTriangle(p, q, r);
                BankTriangle(p, r, t);
                return;
            }
            bool fine = a.Close || b.Close || a.Cape > 0 || b.Cape > 0;
            // Detailed or transitional panel.
            if (fine)
            {
                int region = SmoothingRegion(a, b, index);
                // Geological contact identity.
                BedPanel(a, b, k + 1, p, q, r, t, mat, region);
                return;
            }
            if (a.Coast.Cones.Count != 0 || b.Coast.Cones.Count != 0)
            {
                float x = BreakField(a, p.Y), y = BreakField(b, q.Y);
                float z = BreakField(b, r.Y), w = BreakField(a, t.Y);
                // Four signed fresh-break distances, m.
                if (Max(Max(x, y), Max(z, w)) >= 0)
                {
                    MineralTriangle(mat, p, q, r, x, y, z);
                    MineralTriangle(mat, p, r, t, x, z, w);
                    return;
                }
            }
            if (((a.Seed + k) & 1) == 0) Q(mat, p, q, r, t, V.Zero);
            else
            {
                Tri(mat, p, q, t, V.Zero);
                Tri(mat, q, r, t, V.Zero);
            }
        }

        // s is one complete exposed fault margin.
        List<V> FaultMargin(Section s)
        {
            var result = new List<V> { s.Lower }; // Ordered fault profile, m.
            for (int i = 0; i <= s.Dry.Length; i++) // i is a profile contact.
            {
                int k = BedRows * s.First + i; // Global upper contact.
                if (cuts.TryGetValue((s, k), out V[] path))
                    // path is the shared edge refinement, m.
                    for (int j = 1; j + 1 < path.Length; j++) // j is a refinement.
                        if (path[j] != result[result.Count - 1]) result.Add(path[j]);
                V p = i == s.Dry.Length ? s.Upper : s.Dry[i];
                // Actual fault-margin point, m.
                if (p != result[result.Count - 1]) result.Add(p);
            }
            for (int i = 0; i < CapRows; i++) // i is a summit contact.
            {
                V p = s.Top[i]; // Summit vertex, m.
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
            // Shared open vault flag.
            bool natural = a.CaveId == 0 && b.CaveId == 0 &&
                           !a.Coast.Border && !b.Coast.Border;
            // Ordinary tidal rock membership.
            for (int j = 0; j + 1 < WetRows; j++) // j is a tidal interval.
            {
                if (mouth && (j == 4 || j == 5)) continue;
                if (a.Stone[j] == a.Stone[j + 1] &&
                    b.Stone[j] == b.Stone[j + 1]) continue;
                if (natural && j < 8 &&
                    (j < 5 || Min(a.Stone[j].Y, b.Stone[j].Y) < ShelfTop))
                {
                    LowerShore(a, b, j);
                    continue;
                }
                if (natural && j < 11)
                {
                    Skin(Wet, a.Tide[j], b.Tide[j], b.Tide[j + 1], V.Zero);
                    Skin(Wet, a.Tide[j], b.Tide[j + 1], a.Tide[j + 1], V.Zero);
                    continue;
                }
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
            // Opposite margins of a geological fault.
            if (fault) FaultWall(a, b);
            else
            {
                int first = BedRows * Math.Min(a.First, b.First) - 1;
                int last = BedRows * (Math.Max(a.Last, b.Last) + 1);
                // Global lower and upper contact bounds.
                V p = a.Lower, q = b.Lower; // Initial shared geological edge, m.
                for (int k = first; k < last; k++) // k is a contact interval.
                {
                    V t = a.Contact(k + 1), r = b.Contact(k + 1);
                    // Upper contacts, m.
                    Course(a, b, k, p, q, r, t);
                    p = t;
                    q = r;
                }

                for (int j = 0; j < CapRows - 1; j++) // j is a summit interval.
                {
                    V l = a.Top[j], r = b.Top[j]; // Lower edge, m.
                    V u = a.Top[j + 1], v = b.Top[j + 1]; // Upper edge, m.
                    if (l == u && r == v) continue;
                    string mat = j == CapRows - 2 ? Soil : j == 0 ? Salt : Basalt;
                    // Summit contact mineral.
                    if (j == 0 && Field((l + r) * .5f, 7.19f, 403) < -.29f)
                        mat = Basalt;
                    if (j == CapRows - 2 && (Terminal(a) || Terminal(b)))
                        mat = Max(a.Cap, b.Cap) > .3f ? Basalt : Rock;
                    Q(mat, l, r, v, u, V.Zero);
                }
            }

            V left = a.Top[CapRows - 1], right = b.Top[CapRows - 1];
            // Forest-front soil contacts, m.
            if (Terminal(a) || Terminal(b))
            {
                float datum = ContactHeight + Dip((left + right) * .5f) +
                              (a.Throw + b.Throw) * .5f;
                // Local volcanic contact, m.
                string low = (left.Y + right.Y) * .5f >= datum ? Basalt : Rock;
                string high = (a.Back.Y + b.Back.Y) * .5f >= datum ? Basalt : Rock;
                // Exposed leading and rear bench minerals.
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
            float ca = V.DistanceSquared(c, a); // Squared edge lengths, square m.
            V centre = (a + b + c) / 3; // World triangle centre, m.
            V en = SoundingWater.EN(centre); // Chart centre, m.
            bool ridge = en.X > 774 && en.X < 877 && en.Z < 854 &&
                         centre.Y > 63; // Exposed basalt ridge.
            float size = ridge ? 12 : 164; // Maximum interior edge, m.
            if (Max(ab, Max(bc, ca)) > size * size && depth < 16)
            {
                if (bc >= ab && bc >= ca) (a, b, c) = (b, c, a);
                else if (ca >= ab && ca >= bc) (a, b, c) = (c, a, b);
                V m = (a + b) * .5f; // Shared coplanar edge midpoint, m.
                Interior(a, m, c, depth + 1);
                Interior(m, b, c, depth + 1);
                return;
            }
            if (ridge)
            {
                centre.Y += .49f * Field(centre, 4.17f, 4743);
                string mat = Field(centre, 8.31f, 4744) > -.31f ? Basalt : Scree;
                // Exposed ridge mineral.
                Tri(mat, a, b, centre, Y);
                Tri(mat, b, c, centre, Y);
                Tri(mat, c, a, centre, Y);
            }
            else Tri(Soil, a, b, c, Y);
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


        // line is a clockwise coast. start is a colony's first supporting interval.
        // bank is the corresponding collision polygon, m.
        void WeedColony(List<Section> line, int start, V[] bank)
        {
            Section first = line[start]; // First usable shelf profile.
            if (!GrowthSeat(first)) return;
            if (start > 0 && line[start - 1].Coast == first.Coast &&
                GrowthSeat(line[start - 1])) return;
            int end = start; // Last profile of this connected growing surface.
            while (end + 1 < line.Count && line[end + 1].Coast == first.Coast &&
                   GrowthSeat(line[end + 1])) end++;
            if (end <= start || line[end].X - first.X < .73f) return;
            int seed = first.Coast.Seed * 137 + first.Seed * 17;
            // Independent shelf sampling identity.
            GrowFleece(line, start, end, bank, seed);
        }

        // s is a connected shoreline sample.
        static bool GrowthSeat(Section s) =>
            s.Close && !s.Coast.Border && s.CaveId == 0 &&
            s.Slip <= .27f && s.Blanket > 3.7f;

        // line contains the bank. left,right bracket the colony.
        // x is the desired reach coordinate, m. row is the fractional wet row.
        static V GrowthContact(List<Section> line, int left, int right,
                               float x, float row)
        {
            int lo = left, hi = right; // Bracketing profile indices.
            while (hi - lo > 1)
            {
                int mid = (lo + hi) / 2; // Candidate supporting profile.
                if (line[mid].X <= x) lo = mid;
                else hi = mid;
            }
            Section a = line[lo], b = line[hi]; // Actual supporting profiles.
            float u = Sat((x - a.X) / Max(.0001f, b.X - a.X));
            // Alongshore interpolation fraction.
            int j = Math.Max(1, Math.Min(4, (int)Floor(row)));
            // Lower shelf contact.
            return Seat(a, b, j, u, Sat(row - j));
        }

        // line is the bank. left,right delimit its usable profiles.
        // x is distance along the reach, m. path receives true triangle contacts, m.
        // distances receives cumulative surface distances from the outer lip, m.
        static void ShelfPath(List<Section> line, int left, int right,
                              float x, V[] path, float[] distances)
        {
            int lo = left, hi = right; // Bracketing profile indices.
            while (hi - lo > 1)
            {
                int mid = (lo + hi) / 2; // Candidate profile.
                if (line[mid].X <= x) lo = mid;
                else hi = mid;
            }
            Section a = line[lo], b = line[hi]; // Supporting profiles.
            float u = Sat((x - a.X) / Max(.0001f, b.X - a.X));
            // Alongshore fraction and diagonal crossing fraction.
            path[0] = V.Lerp(a.Stone[2], b.Stone[2], u);
            distances[0] = 0;
            for (int j = 2; j < 5; j++) // j is a shelf interval.
            {
                int k = 1 + 2 * (j - 2); // Diagonal sample index.
                path[k] = V.Lerp(a.Stone[j], b.Stone[j + 1], u);
                path[k + 1] = V.Lerp(a.Stone[j + 1], b.Stone[j + 1], u);
                distances[k] = distances[k - 1] + V.Distance(path[k - 1], path[k]);
                distances[k + 1] = distances[k] + V.Distance(path[k], path[k + 1]);
            }
        }

        // path is a sampled shelf section, m. distances are cumulative arc lengths, m.
        // d is the requested distance uphill from the outer ledge, m.
        // outward is the unit seaward direction of the supporting reach.
        static V ShelfSeat(V[] path, float[] distances, float d, V outward)
        {
            if (d < 0)
            {
                float fall = Min(-d, Max(0, path[0].Y - .17f));
                // Free drop beyond the projecting lower lip, m.
                return path[0] + outward * (.13f * S(0, .37f, fall)) - Y * fall;
            }
            for (int i = 1; i < path.Length; i++) // i is a surface segment end.
            {
                if (d > distances[i]) continue;
                float t = Sat((d - distances[i - 1]) /
                          Max(.00001f, distances[i] - distances[i - 1]));
                // Fraction along the actual supporting triangle, dimensionless.
                return V.Lerp(path[i - 1], path[i], t);
            }
            return path[path.Length - 1];
        }

        // line contains shoreline samples. left,right are colony endpoint indices.
        // bank is the containing collision polygon, m. seed identifies the colony.
        void GrowFleece(List<Section> line, int left, int right, V[] bank, int seed)
        {
            Section a = line[left], b = line[right]; // Shelf endpoints.
            float start = a.X, end = b.X; // Usable reach coordinates, m.
            V along = Unit(a.Coast.B - a.Coast.A, X);
            // Clockwise shoreline direction.
            V outward = V.Cross(along, Y); // Seaward direction.
            V[] path = new V[7]; // Exact shelf intersections, m.
            float[] distances = new float[7]; // Cumulative surface lengths, m.
            var patch = new Fleece { Seed = seed }; // Drape scheduling collection.
            fleece.Add(patch);

            float maximum = 0; // Longest surveyed local shelf slope, m.
            for (int i = left; i <= right; i++) // i is a support station.
            {
                float length = 0; // Actual exposed slope length, m.
                for (int j = 2; j < 5; j++) // j is a shelf interval.
                    length += V.Distance(line[i].Stone[j], line[i].Stone[j + 1]);
                maximum = Max(maximum, length);
            }

            float level = .31f + .43f * H(seed, 7200);
            // First attachment distance uphill from the ledge, m.
            int row = 0; // Staggered traversal identity.
            while (level < maximum + .29f && row < 13)
            {
                int rowSeed = seed + row * 10007; // Independent traversal seed.
                float firstWidth = 1.27f + 1.27f * H(rowSeed, 7201);
                // Leading clump width, m.
                float cursor = start + (.11f + .83f * H(rowSeed, 7202)) *
                               firstWidth * .67f;
                // Independently shifted first sample, m.
                float previous = firstWidth; // Previous nominal width, m.
                int column = 0; // Current attachment identity.
                while (cursor < end)
                {
                    int key = rowSeed + 79 * column; // Stable clump seed.
                    float width = .91f + 1.69f * Sqrt(H(key, 7203));
                    // Nominal full width, m.
                    if (column != 0)
                    {
                        float overlap = .29f + .087f * H(key, 7204);
                        // Shared fraction of neighbouring widths.
                        cursor += .5f * (previous + width) * (1 - overlap);
                    }
                    previous = width;
                    column++;
                    if (cursor >= end) break;
                    ShelfPath(line, left, right, cursor, path, distances);
                    float shift = .19f * R(key, 7205) +
                                  .17f * Field(path[2], 3.81f, 7206);
                    // Local uphill displacement, m.
                    float rootAt = level + shift; // Attachment arc distance, m.
                    if (rootAt < .08f || rootAt > distances[6]) continue;
                    V root = ShelfSeat(path, distances, rootAt, outward);
                    // Root on the actual triangulated shelf, m.
                    float field = WrackField(root); // Signed growth occupancy.
                    if (field <= .08f || root.Y < .63f || root.Y >= ShelfTop) continue;
                    float body = S(.08f, .67f, field); // Distance into dense growth.
                    float w = Max(.9f, width * (.73f + .27f * body));
                    // Full width after edge taper, m.
                    float length = 1.2f + 1.6f *
                                   (.27f + .73f * body) * H(key, 7207);
                    // Root-to-fringe length, m.
                    float thickness = .3f + .5f * (.23f + .77f * body) *
                                      (.21f + .79f * H(key, 7208));
                    // Thickness above the substrate, m.
                    float shoulderAt = rootAt - length *
                                       (.37f + .13f * H(key, 7209));
                    // Shoulder arc coordinate, m.
                    float endAt = rootAt - length; // Lower contact coordinate, m.
                    V mid = ShelfSeat(path, distances, shoulderAt, outward);
                    V low = ShelfSeat(path, distances, endAt, outward);
                    // Supported shoulder and lower edge, m.
                    float sweep = Min(.39f, .21f * w) * R(key, 7210);
                    // Cross-slope strand sweep, m.
                    mid += along * (.49f * sweep);
                    low += along * sweep;
                    if (endAt < 0)
                    {
                        float drop = Min(.97f + .19f * H(key, 7211),
                                     Max(.13f, path[0].Y - .19f));
                        // Maximum unsupported lower fall, m.
                        low.Y = Max(.17f, path[0].Y - Min(-endAt, drop));
                    }
                    else
                    {
                        low += outward * (.063f + .113f * H(key, 7212));
                        low.Y -= .043f + .13f * H(key, 7213);
                    }
                    if (root.Y - low.Y < .31f)
                        low.Y = Max(.13f, root.Y - .37f);
                    if (V.DistanceSquared(root, low) < .31f) continue;
                    var job = new Drape
                    {
                        Root = root, Middle = mid, End = low,
                        Along = along, Out = outward,
                        W = w, H = thickness, Seed = key, Bank = bank
                    }; // Complete substrate-rooted clump.
                    if (endAt < .17f) patch.Fringe.Add(job);
                    else patch.Body.Add(job);
                }
                level += .81f + .48f * H(rowSeed, 7214);
                row++;
            }

            float at = start + 1.13f + 2.43f * H(seed, 7220);
            // Initial broken-block coordinate, m.
            int stone = 0; // Local stone identity.
            while (at < end - .37f)
            {
                int key = seed + 47003 + stone++ * 113;
                // Independent projecting stone seed.
                ShelfPath(line, left, right, at, path, distances);
                float seatAt = distances[6] *
                               (.073f + .71f * H(key, 7221));
                // Seat distance uphill, m.
                V p = ShelfSeat(path, distances, seatAt, outward);
                // Actual half-buried stone contact, m.
                float room = -BellWater.Gap(Flat(p), bank);
                // Distance inside the collision outline, m.
                float w = 1.21f + 2.27f * H(key, 7222);
                // Large broken slab width, m.
                float run = Min(room - .13f,
                            .47f + 1.13f * H(key, 7223));
                // Seaward rock projection, m.
                float rise = .73f + 1.13f * H(key, 7224);
                // Total block thickness, m.
                if (run > .23f && p.Y < 5.14f)
                {
                    V root = ShoreBlock(p, along, outward, w, run, rise, key, bank);
                    // Exact centre of the exposed upper rock edge, m.
                    float field = WrackField(root, 1);
                    // Attachment strength including the block's shelter.
                    if (field > .08f && H(key, 7225) < .71f && root.Y > .87f)
                    {
                        float drop = Min(.51f + .49f * H(key, 7226),
                                     root.Y - .19f);
                        // Unsupported fringe drop, m.
                        V mid = root + outward * (.11f + .13f * H(key, 7227)) -
                                Y * (.29f * drop);
                        V low = root + outward * (.17f + .17f * H(key, 7228)) -
                                Y * drop;
                        // Rounded shoulder and detached hem, m.
                        patch.Ledges.Add(new Drape
                        {
                            Root = root, Middle = mid, End = low,
                            Along = along, Out = outward,
                            W = Max(.91f, Min(2.6f, w * .91f)),
                            H = .43f + .34f * H(key, 7229),
                            Seed = key, Bank = bank
                        });
                    }
                }
                at += 4.03f + 1.93f * H(key, 7230);
            }
        }

        // p is a proposed coastal point, m. anchor is a known interior point, m.
        // bank is the charted containing polygon, m.
        static V SafeBank(V p, V anchor, V[] bank)
        {
            if (bank == null || BellWater.Gap(Flat(p), bank) <= -.033f) return p;
            float lo = 0, hi = 1; // Permitted displacement fraction bounds.
            for (int i = 0; i < 8; i++) // i is a confinement refinement.
            {
                float mid = .5f * (lo + hi); // Trial displacement fraction.
                if (BellWater.Gap(Flat(V.Lerp(anchor, p, mid)), bank) < -.041f)
                    lo = mid;
                else hi = mid;
            }
            V q = V.Lerp(anchor, p, lo); // Confined plan position, m.
            q.Y = p.Y;
            return q;
        }

        // p is the embedded stone seat, m. t,f are alongshore and outward units.
        // w,run,h are width, projection and height, m.
        // seed selects angular variation. bank is the enclosing polygon, m.
        V ShoreBlock(V p, V t, V f, float w, float run, float h,
                     int seed, V[] bank)
        {
            const int n = 5; // Number of corners around the broken slab.
            V[] low = new V[n], high = new V[n]; // Buried and exposed outlines, m.
            float yaw = .23f * R(seed, 7240); // Slab bearing offset, radians.
            V u = t * Cos(yaw) + f * Sin(yaw);
            V v = f * Cos(yaw) - t * Sin(yaw);
            // Rotated major and seaward axes.
            float[] x = { -.87f, .61f, 1, .57f, -.93f };
            float[] z = { .93f, 1, .17f, -.87f, -.53f };
            // Angular plan perimeter in half-width and projection units.
            float tilt = .19f * R(seed, 7241); // Upper crossfall, m/m.
            for (int j = 0; j < n; j++) // j is a slab corner.
            {
                float dx = x[j] * .5f * w * (.89f + .19f * H(seed, 7242 + j));
                float dz = z[j] * run * (.81f + .19f * H(seed, 7252 + j));
                // Horizontal offsets, m.
                V arm = u * dx + v * dz; // Local horizontal arm, m.
                float crown = h * (.39f + .19f * H(seed, 7262 + j)) +
                              tilt * dx;
                // Uneven exposed height, m.
                high[j] = SafeBank(p + arm + Y * crown, p, bank);
                low[j] = SafeBank(p + arm * (.63f + .19f * H(seed, 7272 + j)) -
                         Y * (h * (.43f + .17f * H(seed, 7282 + j))), p, bank);
            }
            V upper = p + Y * (.53f * h); // Crown fan centre, m.
            V lower = p - Y * (.53f * h); // Buried fan centre, m.
            for (int j = 0; j < n; j++) // j is a slab perimeter interval.
            {
                int k = (j + 1) % n; // Following corner.
                V face = Unit(Flat(high[j] + high[k] - 2 * p), f);
                // Exterior side direction.
                string mat = high[j].Y < .67f ? Mud : Wet;
                // Wet rock, or silt at the waterline.
                Q(mat, low[j], low[k], high[k], high[j], face);
                Tri(Wet, high[j], high[k], upper, Y);
                Tri(Mud, low[j], low[k], lower, -Y);
            }
            return V.Lerp(high[0], high[1], .53f);
        }

        // job is a rooted mainland or island clump.
        // Return the number of blunt lobes across its lower edge.
        static int Tongues(Drape job) =>
            job.W > 1.91f && H(job.Seed, 7290) < .53f ? 2 : 1;

        // job is a rooted clump. Return the closed mesh cost, triangles.
        static int FleeceCost(Drape job) => 2 * (6 + 2 * Tongues(job));

        // job is one member of an overlapping blanket.
        void Hanging(Drape job)
        {
            V t = Unit(Flat(job.Along), X); // Along-ledge unit direction.
            V f = Unit(V.Cross(t, Y), job.Out); // Consistent exterior direction.
            if (V.Dot(f, job.Out) < 0)
            {
                t = -t;
                f = -f;
            }
            V root = job.Root; // Upper support contact, m.
            V mid = SafeBank(job.Middle, root, job.Bank);
            V low = SafeBank(job.End, root, job.Bank);
            // Confined shoulder and lower contact, m.
            low.Y = Max(.137f, Min(root.Y - .19f, low.Y));
            if (root.Y <= low.Y + .13f) return;
            int seed = job.Seed; // Individual spray identity.
            float w = .5f * job.W; // Half-width, m.
            float h = Max(.3f, Min(.8f, job.H)); // Outer thickness, m.
            V down = Unit(low - root, -Y); // Overall hanging direction.
            V normal = Unit(V.Cross(down, t), f); // Exterior fleece normal.
            if (V.Dot(normal, f) < 0) normal = -normal;
            float angle = .23f * R(seed, 7291); // Local shoulder rotation, radians.
            V side = Unit(t * Cos(angle) + f * Sin(angle), t);
            // Turned cross-spray direction.
            float pride = .25f + .25f * S(.29f, .79f, h);
            // Upper roll standing proud of the rock, m.
            V upper = root + normal * pride + down * .093f;
            // Raised upper roll, m.
            V shoulder = mid + normal * (.39f * h) + f * (.073f * h);
            // Rounded outside shoulder, m.
            V centre = V.Lerp(V.Lerp(root, low, .47f), mid, .61f);
            // Substrate projection of the two hubs, m.
            V ridge = centre + normal * h + f * (.071f * h);
            V back = centre - normal * (.17f * h);
            // Raised outer hub and buried underside hub, m.
            V hem = low + normal * (.21f * h) + f * (.11f * h);
            // Lower free edge, m.
            int lobes = Tongues(job); // Number of blunt lower lobes.
            int count = 6 + 2 * lobes; // Perimeter vertex count.
            V[] edge = new V[count]; // Ordered spray outline, m.
            edge[0] = root - side * (.47f * w) - normal * .061f;
            edge[1] = upper + side * (.19f * w);
            edge[2] = root + side * (.71f * w) + normal * (.21f * h);
            edge[3] = shoulder + side * (w * (.93f + .11f * H(seed, 7292)));
            float left = -.77f + .083f * R(seed, 7293);
            float right = .79f + .073f * R(seed, 7294);
            // Lower lateral limits in half-width units.
            float fall = Min(.23f, Max(.017f, hem.Y - .081f));
            // Available lower fringe drop, m.
            if (lobes == 1)
            {
                edge[4] = hem + side * (right * w) +
                          Y * (.069f + .083f * H(seed, 7295));
                edge[5] = hem + side * (.079f * w) -
                          Y * (fall * (.51f + .49f * H(seed, 7296))) +
                          f * .057f;
                edge[6] = hem + side * (left * w) +
                          Y * (.027f + .13f * H(seed, 7297));
            }
            else
            {
                edge[4] = hem + side * (right * w) + Y * .093f;
                edge[5] = hem + side * (.37f * w) -
                          Y * (fall * (.59f + .41f * H(seed, 7298))) +
                          f * .079f;
                edge[6] = hem + side * (.043f * w) +
                          Y * (.039f + .089f * H(seed, 7299)) - f * .031f;
                edge[7] = hem - side * (.37f * w) -
                          Y * (fall * (.37f + .63f * H(seed, 7300))) +
                          f * .053f;
                edge[8] = hem + side * (left * w) + Y * .063f;
            }
            edge[count - 1] = shoulder - side *
                              (w * (.87f + .17f * H(seed, 7301))) -
                              normal * (.071f * h);

            ridge = SafeBank(ridge, root, job.Bank);
            back = SafeBank(back, root, job.Bank);
            for (int i = 0; i < count; i++) // i is an actual perimeter vertex.
            {
                edge[i] = SafeBank(edge[i], root, job.Bank);
                if (edge[i].Y < .041f)
                {
                    float lift = .041f - edge[i].Y; // Required hem clearance, m.
                    edge[i] += Y * lift;
                }
            }
            V axis = ridge - back; // Direction between closed fan hubs, m.
            if (V.Dot(axis, normal) < .047f) return;
            V shade = Unit(axis, normal); // Rounded outer normal.
            float phase = H(seed, 7302), offset = H(seed, 7303);
            // Strand texture phases, repeats.

            // p is an actual clump point, m. Return gravity-aligned UV in repeats.
            UV Tex(V p) => new UV(phase + V.Dot(p - root, t) / Scale(Weed),
                                  offset - V.Dot(p - root, down) / Scale(Weed));

            UV frontUv = Tex(ridge), rearUv = Tex(back);
            // Hub texture positions, repeats.
            for (int i = 0; i < count; i++) // i is a closed spray sector.
            {
                int j = (i + 1) % count; // Following perimeter vertex.
                V a = edge[i], b = edge[j]; // Sector edge positions, m.
                V front = V.Cross(a - b, ridge - b);
                V rear = V.Cross(b - a, back - a);
                // Doubled sector areas facing the exterior and underside, square m.
                if (V.Dot(front, axis) <= .000003f ||
                    V.Dot(rear, axis) >= -.000003f ||
                    front.LengthSquared() < .00000001f ||
                    rear.LengthSquared() < .00000001f)
                    continue;
                V na = Unit(shade + Unit(a - ridge, t) * .89f, shade);
                V nb = Unit(shade + Unit(b - ridge, t) * .89f, shade);
                // Softly rounded perimeter normals.
                V underside = Unit(rear, -shade); // Actual shadowed reverse normal.
                UV ua = Tex(a), ub = Tex(b); // Perimeter texture positions, repeats.
                T(Weed, b, a, ridge, V.Zero, ub, ua, frontUv, nb, na, shade);
                T(Weed, a, b, back, V.Zero, ua, ub, rearUv,
                  underside, underside, underside);
            }
        }

        // a,b are adjacent tidal profiles. j is the lower wet-row index.
        // Return a coarse connected material on the dense lower coast.
        void LowerShore(Section a, Section b, int j)
        {
            Sample p = a.Tide[j], q = b.Tide[j];
            Sample r = b.Tide[j + 1], t = a.Tide[j + 1];
            // Four shared substrate contacts.
            if (p.P == t.P && q.P == r.P) return;
            if (j == 0)
            {
                Q(Mud, p.P, q.P, r.P, t.P, V.Zero);
                return;
            }
            GrowthTriangle(p.P, q.P, r.P, p.WeedEdge, q.WeedEdge, r.WeedEdge);
            GrowthTriangle(p.P, r.P, t.P, p.WeedEdge, r.WeedEdge, t.WeedEdge);
        }

        // a,b,c are lower-shore corners, m. x,y,z are signed growth weights.
        void GrowthTriangle(V a, V b, V c, float x, float y, float z)
        {
            if (a == b || b == c || c == a) return;
            bool l = x >= 0, m = y >= 0, r = z >= 0;
            // Growth membership at the three physical corners.
            if (l == m && m == r)
            {
                Tri(l ? Weed : Wet, a, b, c, V.Zero);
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
            V p = MineralCrossing(a, b, x, y);
            V q = MineralCrossing(a, c, x, z);
            // Shared zero-line intersections, m.
            string one = x >= 0 ? Weed : Wet; // Isolated side finish.
            string two = x >= 0 ? Wet : Weed; // Opposite side finish.
            if (V.DistanceSquared(p, q) <= GrowthStep * GrowthStep)
            {
                Tri(one, a, p, q, V.Zero);
                Tri(two, p, b, c, V.Zero);
                Tri(two, p, c, q, V.Zero);
                return;
            }
            float left = V.Cross(q - p, b - p).LengthSquared();
            float right = V.Cross(q - p, c - p).LengthSquared();
            // Squared doubled areas available to the two possible reverse fans.
            if (left > right)
            {
                Tri(two, b, c, q, V.Zero);
                GrowthStrip(a, b, p, q, one, two, 0);
            }
            else
            {
                Tri(two, p, b, c, V.Zero);
                GrowthStrip(a, c, p, q, one, two, 0);
            }
        }

        // a,b are opposing fan centres, m. p,q delimit their common contour, m.
        // one,two are the two physical finishes. depth is the subdivision level.
        void GrowthStrip(V a, V b, V p, V q, string one, string two, int depth)
        {
            float length = V.Distance(p, q); // Existing contour segment length, m.
            if (length <= GrowthStep || depth >= 8)
            {
                Tri(one, a, p, q, V.Zero);
                Tri(two, p, b, q, V.Zero);
                return;
            }
            V tangent = (q - p) / length; // Contour direction.
            V mid = (p + q) * .5f; // Undisplaced control point, m.
            V towards = a - mid; // Offset to the isolated fan centre, m.
            V across = Unit(towards - tangent * V.Dot(towards, tangent), Y);
            // In-plane unit perpendicular towards the isolated vertex.
            float ha = Max(0, V.Dot(a - mid, across));
            float hb = Max(0, -V.Dot(b - mid, across));
            // Available perpendicular fan heights, m.
            float ta = Abs(V.Dot(a - mid, tangent));
            float tb = Abs(V.Dot(b - mid, tangent));
            // Tangential distances to fan centres, m.
            float roomA = ha * length / (length + 2 * ta + .001f);
            float roomB = hb * length / (length + 2 * tb + .001f);
            // Conservative distances preserving both radial fan orders, m.
            float field = WrackField(mid); // Actual signed attachment at the chord.
            float displacement = (one == Weed ? -1 : 1) * field *
                                 Min(.81f, .39f * length);
            // Proposed perpendicular contour displacement, m.
            displacement = Max(-.77f * roomB, Min(.77f * roomA, displacement));
            displacement = Max(-.23f * length, Min(.23f * length, displacement));
            V joint = mid + across * displacement; // Shared lobed contour knot, m.
            GrowthStrip(a, b, p, joint, one, two, depth + 1);
            GrowthStrip(a, b, joint, q, one, two, depth + 1);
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

        // s is a terminal profile. y is an exposed bench elevation, m.
        V BenchSeat(Section s, float y)
        {
            V previous = s.Lower; // Previous contact, m.
            for (int j = 0; j <= s.Dry.Length; j++) // j is a geological edge.
            {
                int k = s.First * BedRows + j; // Global upper contact.
                V next = j < s.Dry.Length ? s.Dry[j] : s.Upper; // Edge end, m.
                if (cuts.TryGetValue((s, k), out V[] path))
                {
                    for (int i = 1; i < path.Length; i++) // i is a refined contact.
                    {
                        V p = path[i]; // Intermediate seat, m.
                        if (previous.Y <= y && p.Y >= y && p.Y > previous.Y)
                            return AtHeight(previous, p, y);
                        previous = p;
                    }
                }
                else if (previous.Y <= y && next.Y >= y && next.Y > previous.Y)
                    return AtHeight(previous, next, y);
                previous = next;
            }
            return s.Upper;
        }

        // a,b are adjacent southwest-facing profiles. bank is the chart polygon, m.
        // Deposit the broken corner directly on the existing lower platform.
        void CornerRubble(Section a, Section b, V[] bank)
        {
            if (a.Coast.Island || a.Coast.Id != 18 || b.Coast != a.Coast ||
                a.X < 10.3f || a.X > 28.1f) return;
            RidgeCut cut = Ridge(a); // Lower platform geometry.
            if (cut.Weight < .61f || cut.A < 3.1f) return;
            V tangent = Unit(a.Coast.B - a.Coast.A, X);
            // Alongshore slab direction.
            float distance = Abs(a.X - 19.7f); // Distance from failure axis, m.
            float mass = 1 - S(3.7f, 9.1f, distance);
            // Debris population envelope.
            int count = 1 + (int)(3.31f * mass);
            // Large and secondary fragments at this station.
            for (int i = 0; i < count; i++) // i is a broken corner fragment.
            {
                int seed = a.Seed * 151 + i * 43 + 7450; // Stable fragment seed.
                float level = i == 0 ? .57f + .31f * H(seed, 7451) :
                              .13f + .67f * H(seed, 7452);
                // Position across the exposed bench.
                V p = BenchSeat(a, cut.First + cut.U * level);
                // Exact welded platform support, m.
                float room = -BellWater.Gap(Flat(p), bank);
                // Horizontal collision clearance, m.
                float size = i == 0 ? .83f + 1.37f * mass * H(seed, 7453) :
                             .31f + .83f * H(seed, 7454);
                // Fragment plan radius, m.
                size = Min(size, Min(.53f * room, .31f * cut.A));
                if (size < .23f) continue;
                Boulder(new Fall
                {
                    Root = p, Tangent = tangent, Size = size,
                    Rise = size * (.83f + .71f * H(seed, 7455)),
                    Seed = seed, Rubble = true
                }, false);
            }
        }

        // a,b are neighbouring ridge sections. bank is the chart polygon, m.
        void RidgeFalls(Section a, Section b, V[] bank)
        {
            if (!Terminal(a) || !Terminal(b)) return;
            RidgeCut cut = Ridge(a); // Local platform geometry.
            if (cut.Weight < .49f) return;
            V tangent = Unit(Flat(b.Stone[1] - a.Stone[1]), X);
            // Local block direction.
            V edge = a.Coast.Edge(a.X); // World geological anchor, m.
            float width = Flat(b.Stone[1] - a.Stone[1]).Length();
            // Frontage represented by the sample, m.
            for (int j = 0; j < 3; j++) // j is a broken riser.
            {
                int seed = a.Seed * 109 + j * 47; // Local block identity.
                float run = j == 0 ? cut.A : j == 1 ? cut.B : cut.C;
                // Exposed platform width, m.
                if (run < 3.7f) continue;
                float foot = j == 0 ? cut.First : j == 1 ? cut.Second : cut.Third;
                float rise = j == 0 ? cut.U : j == 1 ? cut.V : cut.W;
                // Bench elevation and rise, m.
                if (foot <= a.Start || foot + rise > a.RedTop + .07f) continue;
                float fan = S(-.027f, .47f, Field(edge, 5.73f, 6701 + 113 * j));
                // Local grouping of apron failures.
                float chance = Min(.93f, width * (.13f + .47f * fan));
                // Block occurrence probability.
                if (H(seed, 4780) > chance) continue;
                float y = foot + rise * (.43f + .43f * H(seed, 4781));
                // Upper stone seat, m.
                V p = BenchSeat(a, y); // Actual profile contact, m.
                float room = -BellWater.Gap(Flat(p), bank); // Plan clearance, m.
                float size = Min(.51f * room, Min(.34f * run,
                             .87f + 1.83f * H(seed, 4782)));
                // Safely embedded block radius, m.
                if (size < .47f) continue;
                fans.Add(new Fall
                {
                    Root = p, Tangent = tangent, Size = size,
                    Rise = size * (.91f + .83f * H(seed, 4783)),
                    Seed = seed, Rubble = true, Dark = j == 2
                });
                int pieces = 2 + (int)(4 * fan);
                // Secondary stones in the downslope cone.
                for (int k = 0; k < pieces; k++) // k is a fragment.
                {
                    int key = seed + 137 * (k + 1); // Fragment identity.
                    float level = .093f + .47f * H(key, 6702);
                    // Position up the bench.
                    V q = BenchSeat(a, foot + level * rise);
                    // Downslope profile contact, m.
                    float radius = Min(.31f * run,
                                   .31f + .81f * H(key, 6703));
                    // Secondary fragment radius, m.
                    chips.Add(new Fall
                    {
                        Root = q, Tangent = tangent, Size = radius,
                        Rise = radius * (.79f + .63f * H(key, 6704)),
                        Seed = key, Rubble = true, Dark = j == 2
                    });
                }
                if (fan > .63f && width > .53f)
                    BenchApron(a, b, cut, j, seed);
            }
        }

        // a,b are adjacent terminal sections. cut is the first platform profile.
        // row is the platform number. seed identifies the apron.
        void BenchApron(Section a, Section b, RidgeCut cut, int row, int seed)
        {
            RidgeCut other = Ridge(b); // Following platform profile.
            float left = row == 0 ? cut.First : row == 1 ? cut.Second : cut.Third;
            float right = row == 0 ? other.First :
                          row == 1 ? other.Second : other.Third;
            // Local toe elevations, m.
            float h0 = row == 0 ? cut.U : row == 1 ? cut.V : cut.W;
            float h1 = row == 0 ? other.U : row == 1 ? other.V : other.W;
            // Local platform rises, m.
            if (right <= b.Start || right + h1 > b.RedTop + .07f) return;
            V p = BenchSeat(a, left + .071f * h0);
            V q = BenchSeat(b, right + .071f * h1);
            V r = BenchSeat(b, right + .89f * h1);
            V t = BenchSeat(a, left + .89f * h0);
            // Four welded apron supports, m.
            float height = .71f + 1.39f * H(seed, 6705);
            // Local talus crest above its platform, m.
            V peak = V.Lerp((p + q) * .5f, (r + t) * .5f, .71f) + Y * height;
            // Offset cone crest, m.
            Tri(Scree, p, q, peak, Y);
            Tri(Scree, q, r, peak, Y);
            Tri(Scree, r, t, peak, Y);
            Tri(Scree, t, p, peak, Y);
            Q(Scree, p, t, r, q, -Y);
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
            float carry = row == 0 ? .41f : 1.17f;
            // Distance since the previous seat, m.
            float gap = row == 0 ? 1.53f : 1.81f; // Next separation, m.
            int serial = row * 70000; // Independent row identity.
            int remaining = 9 + (int)(11 * H(row, 239));
            // Trees remaining in the current stand.
            for (int i = 0; i < line.Count; i++) // i is a terrain interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count];
                // Supporting stations.
                if (a.Coast.Border || b.Coast.Border) continue;
                V p = row == 0 ? a.Seat : a.Back;
                V q = row == 0 ? b.Seat : b.Back;
                // Actual forest contacts, m.
                V lower = row == 0 ? a.Top[CapRows - 1] : a.Seat;
                V upper = row == 0 ? b.Back : b.Rear;
                // Neighbouring terrain triangle vertices, m.
                bool frontGrade = Gentle(lower, q, p);
                bool rearGrade = Gentle(p, q, upper);
                // Available terrain support grades.
                bool tip = Terminal(a) || Terminal(b);
                // Exposed terminal platform.
                float length = Flat(q - p).Length(); // Root line length, m.
                if (length < .01f) continue;
                float cursor = 0; // Traversed distance, m.
                while (cursor + gap - carry <= length)
                {
                    cursor += gap - carry;
                    int key = serial++ + a.Seed * 7; // Tree variation identity.
                    float t = Sat(cursor / length); // Root fraction.
                    V root = V.Lerp(p, q, t); // Actual terrain contact, m.
                    float stand = Field(root, 27.7f, 240); // Forest grouping.
                    float exposure = Field(root, 9.3f, 241); // Local exposure.
                    float size = 7.31f + 7.83f * H(key, 242);
                    // Proposed height, m.
                    size = Max(6.1f, Min(16, size + 2.1f * stand));
                    if (row == 1) size = Max(7, Min(16, size + 1.71f));
                    if (a.Channel > .37f || b.Channel > .37f) size *= .79f;
                    if (tip) size = Min(8.73f, .67f * size);
                    bool dead = row == 0 && H(key, 243) <
                                .031f + .053f * Max(0, exposure);
                    // Exposed snag flag.
                    bool clear = (frontGrade || rearGrade) &&
                                 (!tip || row == 1 && H(key, 244) < .19f);
                    // Root support eligibility.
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
                            Radius = size * (.177f + .021f * H(key, 245)),
                            Seed = key, Dead = dead
                        }; // Rooted tree description.
                        if (row == 0) forest.Add(tree);
                        else canopy.Add(tree);
                    }
                    carry = 0;
                    remaining--;
                    if (remaining == 0)
                    {
                        gap = 2.71f + 4.73f * H(key, 246);
                        remaining = 9 + (int)(11 * H(key, 247));
                    }
                    else
                    {
                        gap = (row == 0 ? 1.31f : 1.53f) + .71f * H(key, 248);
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
            V[] guides = new V[outline.Length]; // Inland terrain boundary, m.
            List<Reach> reaches = Reaches(outline, island, guides);
            // Clockwise terrain reaches.
            if (!island) CapeGuides(reaches, guides);
            var line = new List<Section>(island ? 480 : 1300);
            // Connected perimeter profiles.
            int serial = island ? 90000 : 1000; // First profile identity.
            foreach (Reach r in reaches) // r is a chart reach.
            {
                int start = line.Count; // First profile on this reach.
                SampleReach(line, r, spacing, ref serial);
                if (r.Cones.Count > 0 || (!r.Island && r.Id == 19))
                {
                    List<Section> localLine = line.GetRange(start, line.Count - start);
                    // Actual rockfall supports.
                    RockfallGroups(localLine, outline);
                }
            }
            Prepare(line);
            for (int i = 0; i < line.Count; i++) // i is a shelf traversal candidate.
                WeedColony(line, i, outline);
            var caves = new Dictionary<int, List<Section>>();
            // Connected open vault boundaries.
            for (int i = 0; i < line.Count; i++) // i is a shore interval.
            {
                Section a = line[i], b = line[(i + 1) % line.Count];
                // Adjacent clockwise stations.
                GridCell(a, b);
                int before = falls.Count; // Low blocks already proposed.
                FootDetail(a, b, outline);
                if (GrowthSeat(a) && GrowthSeat(b) && falls.Count > before)
                    falls.RemoveRange(before, falls.Count - before);
                if (!island)
                {
                    RidgeFalls(a, b, outline);
                    CornerRubble(a, b, outline);
                }
                if (a.CaveId != 0)
                {
                    if (!caves.TryGetValue(a.CaveId, out List<Section> mouth))
                    {
                        mouth = new List<Section>();
                        caves.Add(a.CaveId, mouth);
                    }
                    mouth.Add(a);
                }
            }
            foreach (KeyValuePair<int, List<Section>> item in caves)
                // item is a connected vault.
                Cave(item.Value);
            FinishBeds();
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
            V axis = Rad(Tau * H(seed, 493)); // Horizontal rotation axis.
            float tilt = (job.Rubble ? 10 + 30 * H(seed, 533) :
                         7 + 18 * H(seed, 533)) * PI / 180;
            // Rotation around the horizontal axis, radians.
            float co = Cos(tilt), si = Sin(tilt); // Rotation coefficients.

            // v is an unrotated block offset, m.
            V Turn(V v) => v * co + V.Cross(axis, v) * si +
                           axis * (V.Dot(axis, v) * (1 - co));

            V[] low = new V[n], top = new V[n]; // Buried and upper outlines, m.
            float lowest = float.MaxValue, highest = float.MinValue;
            // Actual block elevation limits, m.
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
                float burial = job.Rubble ? .41f : .52f; // Embedded height fraction.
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
            if (lowest < 5.7f)
            {
                V[] bank = onPot ? null : NearBank(p); // Eligible containing polygon, m.
                if (onPot || bank != null) BoulderWeed(job, low, top, bank);
            }
        }

        // job is one flattened member of a rooted weed colony.
        // An irregular skirt and a displaced ridge prevent a spherical silhouette.
        void Cushion(Drape job)
        {
            V root = job.Root, end = job.End, mid = job.Middle;
            // Attachment, lower fringe and intermediate rock contacts, m.
            V t = Unit(Flat(job.Along), X); // Along-ledge direction.
            V f = Unit(Flat(job.Out), Z); // Open-water direction.
            V down = Unit(end - root, -Y); // Direction of drape.
            V normal = Unit(f * Max(.17f, -down.Y) +
                            Y * Max(0, V.Dot(down, f)), f);
            // Inclined substrate normal.
            float w = .5f * job.W; // Half-width, m.
            float h = Max(.25f, Min(.8f, job.H)); // Maximum thickness, m.
            int seed = job.Seed; // Spray identity.
            V drift = t * (.21f * w * R(seed, 4760)); // Sideways sweep, m.
            V fringe = end + normal * (.39f * h) + f * (.19f * h) -
                       Y * (.12f + .17f * H(seed, 4761)) + drift;
            // Detached hanging lower edge, m.
            V ridge = mid + normal * h + f * (.11f * h) +
                      t * (.13f * w * R(seed, 4762)); // Rounded outer ridge, m.
            V back = mid - normal * .087f; // Buried reverse-side contact, m.
            V[] edge =
            {
                root - t * (.63f * w) - normal * .053f,
                root + t * (.71f * w) - normal * .047f,
                mid + t * w + normal * (.21f * h),
                fringe + t * (.79f * w) + Y * (.07f + .16f * H(seed, 4763)),
                fringe + t * (.21f * w) - Y * (.09f + .21f * H(seed, 4764)),
                fringe - t * (.18f * w) + Y * (.031f + .13f * H(seed, 4765)),
                fringe - t * (.73f * w) - Y * (.07f + .15f * H(seed, 4766)),
                mid - t * (.91f * w) + normal * (.18f * h)
            }; // Broken hanging perimeter, m.

            // p is a proposed weed point, m. anchor is a known substrate point, m.
            V Safe(V p, V anchor)
            {
                if (onPot) return PotPoint(p);
                if (job.Bank == null || BellWater.Gap(Flat(p), job.Bank) <= -.025f)
                    return p;
                float lo = 0, hi = 1; // Permitted displacement interval.
                for (int i = 0; i < 7; i++) // i is a confinement refinement.
                {
                    float m = (lo + hi) * .5f; // Trial displacement fraction.
                    if (BellWater.Gap(Flat(V.Lerp(anchor, p, m)), job.Bank) < -.028f)
                        lo = m;
                    else hi = m;
                }
                return V.Lerp(anchor, p, lo);
            }

            ridge = Safe(ridge, mid);
            back = Safe(back, mid);
            for (int i = 0; i < edge.Length; i++) // i is a perimeter corner.
                edge[i] = Safe(edge[i], i < 2 ? root : i == 2 || i == 7 ? mid : end);
            float phase = H(seed, 4767); // Strand tile origin, repeats.
            float v0 = H(seed, 4768); // Vertical tile origin, repeats.

            // p is an actual spray vertex, m. Return gravity-aligned strand UV.
            UV Tex(V p) => new UV(phase + V.Dot(p - root, t) / Scale(Weed),
                                  v0 - V.Dot(p - root, down) / Scale(Weed));

            for (int i = 0; i < edge.Length; i++) // i is a fleece sector.
            {
                int j = (i + 1) % edge.Length; // Next sector.
                V a = edge[i], b = edge[j]; // Perimeter edge, m.
                V na = Unit(normal + Unit(a - ridge, t) * .83f, normal);
                V nb = Unit(normal + Unit(b - ridge, t) * .83f, normal);
                // Rounded spray edge normals.
                T(Weed, a, b, ridge, normal, Tex(a), Tex(b), Tex(ridge),
                  na, nb, normal);
                V underside = -normal + (i >= 3 && i <= 5 ? -Y * .91f : V.Zero);
                // Shadowed reverse-side direction.
                T(Weed, b, a, back, underside, Tex(b), Tex(a), Tex(back),
                  -nb, -na, -normal);
            }
        }

        // job is a fallen stone. low and top are the actual rotated outlines, m.
        // bank is its containing shore polygon, m, or null for a flowerpot.
        void BoulderWeed(Fall job, V[] low, V[] top, V[] bank)
        {
            if (!onPot || job.Root.Y > 5.83f || job.Size < .47f) return;
            int n = low.Length; // Stone corner count.
            for (int i = 0; i < n; i++) // i is an exposed stone face.
            {
                int j = (i + 1) % n; // Following corner.
                int seed = job.Seed * 19 + i; // Spray identity.
                V root = V.Lerp(top[i], top[j], .49f); // Upper rock edge, m.
                V end = V.Lerp(low[i], low[j], .49f); // Lower rock edge, m.
                V f = Unit(Flat(root + end - 2 * job.Root), Z);
                // Local exterior direction.
                if (root.Y <= end.Y + .17f || root.Y > 6.07f ||
                    H(seed, 4770) > .67f) continue;
                V t = Unit(Flat(top[j] - top[i]), X); // Stone edge direction.
                float width = Min(2.41f, Max(.81f, V.Distance(top[i], top[j]) * 1.13f));
                // Attached spray width, m.
                end = V.Lerp(root, end,
                      Min(1, 2.43f / Max(.1f, V.Distance(root, end))));
                end += f * .13f;
                if (root.Y - end.Y < .83f) end.Y = root.Y - .83f;
                var spray = new Drape
                {
                    Root = root, Middle = V.Lerp(root, end, .49f) + f * .07f,
                    End = end, Along = t, Out = f, W = width,
                    H = .29f + .31f * H(seed, 4771), Seed = seed, Bank = bank
                }; // Complete stone-mounted weed spray.
                Cushion(spray);
            }
        }

        // p is a world-space block seat, m. Return its measured near-shore polygon.
        static V[] NearBank(V p)
        {
            V en = SoundingWater.EN(p); // Chart coordinates, m.
            if (en.X >= 675 && en.X <= 825 && en.Z >= 265 && en.Z <= 348)
                return SoundingWater.Land[1];
            if (en.X >= 137 && en.X <= 263 && en.Z >= 646 && en.Z <= 946 ||
                en.X >= 415 && en.X <= 604 && en.Z >= 1082 ||
                en.X >= 766 && en.X <= 876 && en.Z >= 754 && en.Z <= 831)
                return SoundingWater.Land[0];
            return null;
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

        // mesh is the common skirt, m. n is the number of rays.
        // seed is the pot identity. o is its chart centre, m.
        void PotWeed(V[,] mesh, int n, int seed, V o)
        {
            for (int i = 0; i < n; i++) // i is a skirt interval.
            {
                int k = (i + 1) % n; // Next skirt ray.
                V t = Unit(Flat(mesh[2, k] - mesh[2, i]), X);
                // Along-skirt direction.
                float width = Flat(mesh[2, k] - mesh[2, i]).Length();
                // Skirt frontage, m.
                int columns = Math.Max(1, (int)Round(width / 1.47f));
                // Sprays across this interval.
                for (int col = 0; col < columns; col++) // col is a spray column.
                {
                    int key = seed * 29 + i * 71 + col; // Column identity.
                    float u = (col + .49f + .13f * R(key, 4790)) / columns;
                    // Along-skirt fraction.
                    V f = Unit(Flat(V.Lerp(mesh[2, i], mesh[2, k], u) - o), Z);
                    // Outward radial direction.
                    for (int j = 0; j < 2; j++) // j is a hanging tier.
                    {
                        int id = key + j * 307; // Spray identity.
                        if (H(id, 4791) > (j == 0 ? .91f : .69f)) continue;
                        V lower = Seat(mesh[1, i], mesh[1, k], mesh[2, k],
                                       mesh[2, i], u, .39f);
                        // Lower fringe contact, m.
                        V shoulder = Seat(mesh[2, i], mesh[2, k], mesh[3, k],
                                         mesh[3, i], u, .49f);
                        // Middle skirt contact, m.
                        V upper = Seat(mesh[3, i], mesh[3, k], mesh[4, k],
                                      mesh[4, i], u, .79f);
                        // Upper neck contact, m.
                        V root = j == 0 ? V.Lerp(shoulder, upper, .13f) : upper;
                        V end = j == 0 ? lower : V.Lerp(lower, shoulder, .81f);
                        // Tier contacts, m.
                        V mid = j == 0 ? V.Lerp(mesh[2, i], mesh[2, k], u) :
                                V.Lerp(mesh[3, i], mesh[3, k], u);
                        // Projecting skirt support, m.
                        if (V.Distance(root, end) > 2.97f)
                            end = V.Lerp(root, end, 2.97f / V.Distance(root, end));
                        Cushion(new Drape
                        {
                            Root = root, Middle = mid, End = end,
                            Along = t, Out = f,
                            W = Max(.87f, Min(2.47f, width / columns *
                                (1.09f + .43f * H(id, 4792)))),
                            H = .37f + .39f * H(id, 4793), Seed = id
                        });
                    }
                }
            }
        }

        // mark is a charted flowerpot. id identifies its independent silhouette.
        void Pot(SoundingWater.Mark mark, int id)
        {
            int n = id == 4 ? 36 : 28; // Angular sample count.
            int seed = 21000 + 173 * id; // Morphology identity.
            V o = mark.Point; // Chart centre, m.
            float r = mark.Radius, h = mark.Tall; // Chart dimensions, m.
            bool twin = id == 1 || id == 4; // Two heads sharing one foot.
            float[] bearings = { .34f, 1.33f, 2.83f, 4.16f, 5.51f,
                                 .89f, 3.34f, 2.19f, 4.78f };
            // Original principal lean bearings, radians.
            float[] inclines = { 7.3f, 10.7f, 8.1f, 6.3f, 11.7f,
                                 9.1f, 7.7f, 10.3f, 8.7f };
            // True bedding dips, degrees.
            V axis = Rad(bearings[id]), side = V.Cross(Y, axis);
            // Main and cross-stack unit axes.
            V gradient = Rad(bearings[id] + .71f + .83f * H(seed, 550)) *
                         Tan(inclines[id] * PI / 180);
            // Geological-plane gradient in world X and Z, m/m.
            float neck = 4.47f + .63f * H(seed, 551); // Upper waist, m.
            float neckBase = 3.04f + .53f * H(seed, 552); // Lower waist, m.
            float roll = 2.13f + 2.62f * H(seed, 553); // Summit tilt, m.
            int treeCount = id == 4 ? 9 : 6 + (int)(4 * H(seed, 554));
            // Original summit tree population.
            PotKey[] primary = PotKeys(id, h, neck, false);
            // Original keyed silhouette controls.
            V[,] baseMesh = new V[5, n]; // Common submerged skirt and waist, m.
            Sample[,] baseWet = new Sample[5, n]; // Shared tidal contours.
            onPot = true;
            potOrigin = o;
            potRadius = r;
            potHeight = h + 9;
            for (int i = 0; i < n; i++) // i is a common skirt ray.
            {
                float angle = -PI * .5f + Tau * i / n; // Ray angle, radians.
                V ray = axis * Cos(angle) + side * Sin(angle); // Radial direction.
                V q = o + ray * (.81f * r); // World sample, m.
                float irregular = .071f * Field(q, 3.17f, 560) +
                                  .049f * Field(q, 1.43f, 561);
                // Plan relief fraction.
                float root = r * (.77f + irregular); // Foot radius, m.
                V waist = Outline(primary[0], axis, side, angle, r);
                // Original keyed waist offset, m.
                V ground = ray * root - axis * (.041f * r); // Skirt offset, m.
                float crest = 1.13f + .52f * Field(q, 2.19f, 562) +
                              .37f * Field(q, 5, 563); // Skirt crest, m.
                baseMesh[0, i] = PotPoint(o + ground * .96f + Y * Bottom);
                baseMesh[1, i] = PotPoint(o + ground);
                baseMesh[2, i] = PotPoint(o + ground * .94f + Y * crest);
                baseMesh[3, i] = PotPoint(o + waist * (1.07f + .041f * irregular) +
                                         Y * neckBase);
                baseMesh[4, i] = PotPoint(o + waist + Y * neck);
                for (int j = 0; j < 5; j++) // j is a common skirt row.
                {
                    Sample wet = TideSample(baseMesh[j, i], j < 3 ? .97f : .34f, ray);
                    // Sparse backing between hanging clumps.
                    wet.WeedEdge = Min(wet.WeedEdge,
                        2.31f + 1.23f * Field(q, 2.47f, 4794) - wet.P.Y);
                    baseWet[j, i] = wet;
                }
            }
            for (int i = 0; i < n; i++) // i is a skirt interval.
            {
                int k = (i + 1) % n; // Following ray.
                for (int j = 0; j < 4; j++) // j is a skirt face.
                    TideQuad(Rock, baseWet[j, i], baseWet[j, k],
                             baseWet[j + 1, k], baseWet[j + 1, i], V.Zero);
                Tri(Mud, o + Y * Bottom, baseMesh[0, i], baseMesh[0, k], -Y);
                if (i % 4 == 0)
                {
                    V p = baseMesh[2, i] * .61f + baseMesh[2, k] * .23f +
                          baseMesh[3, i] * .16f; // Original apron block seat, m.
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
            PotWeed(baseMesh, n, seed, o);
            int parts = twin ? 2 : 1; // Separate head count.
            int planted = 0; // Assigned summit trees.
            int courses = h >= 30 ? 5 : h >= 23 ? 4 : 3;
            // Number of geological planes through the entire stack.
            float commonBrow = twin ? 9 : primary[1].Height;
            // Common lower geological contact, m.
            float[] bedHeight = new float[courses]; // Axial plane intercepts, m.
            float[] bedThickness = new float[courses]; // Resistant thicknesses, m.
            float[] bedProjection = new float[courses]; // Maximum projections, m.
            int[] begin = new int[courses], span = new int[courses];
            // Joint-bounded ledge extents in angular mesh intervals.
            int minimum = (int)Ceiling(.25f * n); // Ninety-degree sector count.
            int maximum = (int)Floor(200f * n / 360);
            // Two-hundred-degree sector count.
            int jointOrigin = (int)(n * H(seed, 7500));
            // First exposed joint ray.
            for (int j = 0; j < courses; j++) // j is a whole-rock plane.
            {
                float t = (j + .57f + .13f * R(seed, 7501 + j)) /
                          (courses + .13f);
                // Relative height through the common head.
                bedHeight[j] = L(commonBrow + .23f,
                                 primary[3].Height - .13f, t);
                bedThickness[j] = .23f + .57f * H(seed, 7511 + j);
                bedProjection[j] = .31f + .53f * H(seed, 7521 + j);
                begin[j] = (jointOrigin + j * (n / 3) +
                            (int)(3 * H(seed, 7531 + j))) % n;
                span[j] = minimum +
                          (int)((maximum - minimum + 1) * H(seed, 7541 + j));
            }

            for (int part = 0; part < parts; part++) // part is a head identity.
            {
                bool smaller = part == 1; // Secondary lobe flag.
                float height = smaller ? h - (4.21f + 3.53f * H(seed, 567)) : h;
                // Actual summit ceiling, m.
                float sign = smaller ? -1 : 1; // Fissure side.
                int sectors = twin ? n / 2 : n; // Exterior intervals.
                int count = twin ? sectors + 1 : sectors; // Unique arc vertices.
                int rows = 7 + 3 * courses; // Head profile sample count.
                PotKey[] keys = smaller ? PotKeys(id, height, neck, true) : primary;
                // Original outline controls.
                V[,] mesh = new V[rows, count]; // Shared rock profile, m.
                Sample[,] wet = new Sample[rows, count]; // Tidal contours.
                V[] cap = new V[count]; // Summit perimeter, m.
                float gap = id == 4 ? .53f : .37f; // Fissure half-width, m.
                for (int i = 0; i < count; i++) // i is a head ray.
                {
                    int baseIndex = (i + part * sectors) % n; // Common waist ray.
                    float angle = -PI * .5f + Tau * baseIndex / n;
                    // Bearing, radians.
                    V ray = axis * Cos(angle) + side * Sin(angle);
                    // Radial direction.
                    V sample = o + ray * (.76f * r); // World mineral sample, m.
                    float localTilt = .5f + .5f * Cos(angle - .61f);
                    // Relative summit height.
                    float top = height - .31f - roll * (1 - localTilt) -
                                .23f * Field(sample, 2.63f, 570);
                    // Slanting summit elevation, m.
                    top = Max(keys[1].Height + 2.1f, Min(height - .17f, top));
                    float shoulder = Min(top - .57f, keys[3].Height);
                    // Upper outline shoulder elevation, m.
                    float brow = commonBrow; // Shared lower head height, m.
                    float angleBite = .96f * Bite(angle, .47f + id * 1.71f, .37f) +
                                      .83f * Bite(angle, 3.23f + id * .93f, .43f);
                    // Existing missing sectors, m.

                    // y is elevation, m. groove is local radial recession, m.
                    V Shape(float y, float groove)
                    {
                        V plan = PotOutline(keys, y, axis, side, angle, r);
                        // Original keyed plan offset, m.
                        float t = S(neck, brow + .63f, y); // Head development.
                        float relief = .37f * Volume(o + plan + Y * y, 3.21f, 571) +
                                       .19f * Volume(o + plan + Y * y, 1.63f, 572);
                        // Angular weathering, m.
                        float crack = .87f * Bite(angle, 1.47f + id * .81f +
                                      .19f * Sin(y * .43f), .17f) *
                                      S(.24f, .66f, y / height);
                        // Original vertical fracture, m.
                        float loss = t * (angleBite * (.47f + .53f *
                                     S(.27f, .71f, y / height)) + crack + groove - relief);
                        // Local fractured retreat, m.
                        plan -= ray * loss;
                        if (twin)
                        {
                            V waist = Flat(baseMesh[4, baseIndex] - o);
                            // Shared waist offset, m.
                            V common = PotOutline(primary, Min(y, 9), axis, side, angle, r);
                            // Shared lower head plan, m.
                            float develop = S(neck, 9, y); // Common neck expansion.
                            float opening = S(9, 11.71f, y); // Fissure growth.
                            float seam = sign * (gap + .16f * Sin(y * .67f + id)) * opening;
                            // Crack-normal displacement, m.
                            float along = V.Dot(plan, axis); // Main-axis coordinate, m.
                            float across = V.Dot(plan, side); // Cross-axis coordinate, m.
                            float initial = V.Dot(waist, side); // Waist coordinate, m.
                            float rimWeight = Pow(Abs(Cos(angle)), .83f);
                            // Relative distance from the fissure endpoints.
                            float branch = seam + sign * Abs(along) *
                                           (smaller ? .82f : .97f) * rimWeight;
                            // Independent lobe axial coordinate, m.
                            float baseAlong = V.Dot(waist, axis); // Neck coordinate, m.
                            float commonAlong = L(baseAlong, V.Dot(common, axis), develop);
                            float commonAcross = L(initial, V.Dot(common, side), develop);
                            // Continuous common neck coordinates, m.
                            along = L(commonAlong, branch, opening);
                            across = L(commonAcross,
                                       across * (smaller ? .78f : .94f), opening);
                            if (i == 0 || i == count - 1)
                            {
                                int near = i == 0 ? (baseIndex + 1) % n :
                                           (baseIndex + n - 1) % n;
                                // Adjacent exterior ray.
                                float neighbour = -PI * .5f + Tau * near / n;
                                // Adjacent ray angle, radians.
                                float initialSide = V.Dot(Flat(baseMesh[4, near] - o), side);
                                // Neighbouring waist coordinate, m.
                                V next = PotOutline(keys, y, axis, side, neighbour, r);
                                // Neighbouring outline offset, m.
                                float ratio = V.Dot(next, side) /
                                              (Abs(initialSide) < .001f ? 1 : initialSide);
                                // Transverse expansion ratio.
                                float factor = Max(.46f, Min(2.37f, ratio)) *
                                               (smaller ? .78f : .94f);
                                // Confined head expansion.
                                float shared = V.Dot(PotOutline(primary, Min(y, 9),
                                               axis, side, angle, r), side);
                                // Common fissure endpoint, m.
                                across = L(L(initial, shared, develop), initial * factor, opening);
                                along = L(commonAlong, seam, opening);
                            }
                            plan = axis * along + side * across;
                        }
                        return PotPoint(o + plan + Y * y);
                    }

                    // intercept is the bed's height at the chart axis, m.
                    // groove is the radial cut, m. Solve using the displaced outline.
                    V PlaneContact(float intercept, float groove)
                    {
                        float lo = brow, hi = shoulder; // Search bounds, m.
                        for (int pass = 0; pass < 13; pass++) // pass is a root refinement.
                        {
                            float y = .5f * (lo + hi); // Trial physical height, m.
                            V q = Shape(y, groove); // Displaced exterior point, m.
                            float plane = intercept + V.Dot(Flat(q - o), gradient);
                            // Actual geological-plane height, m.
                            if (y < plane) lo = y;
                            else hi = y;
                        }
                        V point = Shape(.5f * (lo + hi), groove);
                        // Solved exterior plan contact, m.
                        point.Y = Max(brow, Min(shoulder,
                                  intercept + V.Dot(Flat(point - o), gradient)));
                        return point;
                    }

                    mesh[0, i] = baseMesh[4, baseIndex];
                    mesh[1, i] = Shape(L(neck, brow, .41f), .11f);
                    mesh[2, i] = Shape(brow, 0);
                    float last = brow; // Last accepted elevation, m.
                    for (int j = 0; j < courses; j++) // j is a geological plane.
                    {
                        int k = 3 + j * 3; // First contact row.
                        int position = (baseIndex - begin[j] + n) % n;
                        // Angular distance from the starting joint, in samples.
                        int margin = Math.Min(position, span[j] - position);
                        // Distance inside the pair of limiting joints, in samples.
                        float fade = margin <= 0 ? 0 : margin == 1 ? .73f : 1;
                        // Abrupt fracture termination.
                        V plain = PlaneContact(bedHeight[j], 0);
                        // Full-rock reference plane intersection, m.
                        float exposure = Min(plain.Y - brow, shoulder - plain.Y);
                        // Available head exposure, m.
                        float intact = .73f + .27f *
                                       S(-.57f, .43f, Field(plain, 4.73f, 7550 + j));
                        // Locally surviving ledge fraction.
                        float amount = fade * intact * S(.03f, .47f, exposure);
                        // Joint-bounded projection fraction.
                        float cut = bedProjection[j] * amount;
                        float thick = bedThickness[j] * amount;
                        // Actual projection and vertical thickness, m.
                        if (j + 1 < courses)
                            thick = Min(thick, .61f * (bedHeight[j + 1] - bedHeight[j]));
                        V under = PlaneContact(bedHeight[j], cut * .49f);
                        V lip = PlaneContact(bedHeight[j] + thick * .31f, -cut * .51f);
                        V crest = PlaneContact(bedHeight[j] + thick, -.17f * cut);
                        // Independent intersections of three parallel geological planes, m.
                        if (cut < .037f || thick < .053f ||
                            under.Y < last || lip.Y <= under.Y + .009f ||
                            crest.Y <= lip.Y + .009f || crest.Y >= shoulder - .011f)
                        {
                            float y = Max(last, Min(shoulder, plain.Y));
                            // Ordered collapsed exposure height, m.
                            mesh[k, i] = Shape(y, 0);
                            mesh[k + 1, i] = mesh[k + 2, i] = mesh[k, i];
                            last = y;
                        }
                        else
                        {
                            mesh[k, i] = under;
                            mesh[k + 1, i] = lip;
                            mesh[k + 2, i] = crest;
                            last = crest.Y;
                        }
                    }
                    int lastRow = rows - 1; // Summit profile index.
                    float upper = Max(last, shoulder); // Shoulder elevation, m.
                    float end = Max(upper + .24f, top); // Summit elevation, m.
                    mesh[lastRow - 3, i] = Shape(upper, 0);
                    mesh[lastRow - 2, i] = Shape(L(upper, end, .51f), .13f);
                    mesh[lastRow - 1, i] = Shape(L(upper, end, .86f), .24f);
                    mesh[lastRow, i] = Shape(end, .37f);
                    cap[i] = mesh[lastRow, i];
                    for (int j = 0; j < rows; j++) // j is a head contour.
                    {
                        V p = mesh[j, i]; // Actual rock point, m.
                        wet[j, i] = TideSample(p, j < 2 ? .21f : .14f,
                                             Unit(Flat(p - o), ray));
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
                        TideQuad(mat, wet[j, i], wet[j, k],
                                 wet[j + 1, k], wet[j + 1, i], V.Zero);
                }
                if (twin)
                {
                    for (int j = 2; j + 1 < rows; j++) // j is a fissure interval.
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
                for (int i = 0; i < count; i++) // i is a soil-rim vertex.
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
                             treeCount; // Tree population for this head.
                for (int i = 0; i < number; i++) // i is a summit tree.
                {
                    int key = seed + planted++ * 31; // Tree identity.
                    int j = Math.Min(sectors - 1, (int)((i + .17f +
                            .63f * H(key, 605)) * sectors / number));
                    // Supporting soil sector.
                    int k = (j + 1) % count; // Opposite support index.
                    float t = .34f + .61f * H(key, 606); // Radial seat fraction.
                    V root = centre * (1 - t) + (cap[j] + cap[k]) * (.5f * t);
                    // Summit root position, m.
                    float treeHeight = Min(8.6f, 4.31f + 3.93f * H(key, 607));
                    // Wind-pruned height, m.
                    Spruce(new Plant
                    {
                        Root = root - Y * .13f, Size = treeHeight,
                        Radius = Min(1.79f, .67f + .31f * treeHeight), Seed = key
                    }, true);
                }
                int shrubs = twin ? 6 : 11; // Understorey population.
                for (int i = 0; i < shrubs; i++) // i is an understorey clump.
                {
                    int j = i * sectors / shrubs; // Supporting sector.
                    V root = V.Lerp(centre, cap[j], .72f); // Soil contact, m.
                    float size = .81f + .96f * H(seed + i, 608); // Shrub height, m.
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
        static float OldGrade(float d)
        {
            if (d < 10) return 12.7f * Sat((d - .36f) / 9.64f);
            if (d < 16.8f) return 12.7f + .161f * (d - 10);
            if (d < 18.3f) return 13.7948f + .081f * (d - 16.8f);
            if (d < 20.7f) return 13.9163f + 1.13f * (d - 18.3f);
            if (d < 25.2f) return 16.6283f + .203f * (d - 20.7f);
            if (d < 27.1f) return 17.5418f + .093f * (d - 25.2f);
            if (d < 29.7f) return 17.7185f + 1.17f * (d - 27.1f);
            return 20.7605f + .279f * (d - 29.7f);
        }

        // e is the frontage easting, m. d is the inland terrace coordinate, m.
        static V OldGround(float e, float d)
        {
            V p = OldPoint(e, d, 0); // Terrace plan point, m.
            float wear = .38f * Field(p, 12.71f, 4800) +
                         .19f * Field(p, 3.13f, 4801);
            // Natural bank variation, m.
            float cut = (1 - S(4.4f, 7.6f, Abs(e - 520))) *
                        (1 - S(13.9f, 18.3f, d));
            // Upper launch cutting fraction.
            p.Y = OldGrade(d) + wear * (1 - .79f * cut);
            return p;
        }

        // e,d are bank coordinates, m. seed identifies an abandoned lot.
        // frame selects a surviving timber skeleton.
        void OldFoundation(float e, float d, int seed, bool frame)
        {
            float width = frame ? 7 : 6.03f + 1.93f * H(seed, 6801);
            // Full house frontage, m.
            float depth = frame ? 8 : 8.03f + 2.91f * H(seed, 6802);
            // Full house depth, m.
            float yaw = (frame ? 7.3f : 14.87f) * PI / 180 * R(seed, 6803);
            // Rotation from the local frontage, radians.
            V bank = Unit(Flat(OldPoint(e + .53f, d, 0) -
                          OldPoint(e - .53f, d, 0)), X);
            // Local frontage direction.
            V inland = V.Cross(bank, Y); // Inland unit direction.
            V along = bank * Cos(yaw) + inland * Sin(yaw);
            V across = inland * Cos(yaw) - bank * Sin(yaw);
            // Rotated plan axes.
            V originPoint = OldPoint(e, d, 0); // Lot plan centre, m.
            float half = .5f * width, run = .5f * depth;
            // Half-footprint spans, m.
            int count = frame ? 4 : 3 + (int)(2 * H(seed, 6804));
            // Uprights per stone sill.
            V[,] grounds = new V[2, count]; // Actual post footings, m.
            V[,] heads = new V[2, count]; // Post head contacts, m.
            float low = float.MaxValue, high = float.MinValue;
            // Footing elevation range, m.
            for (int row = 0; row < 2; row++) // row is a sill line.
            for (int j = 0; j < count; j++) // j is a post.
            {
                float x = L(-half, half, (float)j / (count - 1));
                // Across-house offset, m.
                float z = row == 0 ? -run : run; // Fore-and-aft offset, m.
                V plan = originPoint + along * x + across * z;
                // Exact rotated footprint point, m.
                float dx = V.Dot(Flat(plan - originPoint), bank);
                float dz = V.Dot(Flat(plan - originPoint), inland);
                // Local bank offsets, m.
                float g = OldGround(e + dx, d + dz).Y;
                // Terrain footing elevation, m.
                grounds[row, j] = plan + Y * g;
                low = Min(low, g);
                high = Max(high, g);
            }
            float floor = high + 1.97f; // Level surviving frame floor, m.
            float baseHeight = Max(1.77f, Min(2.91f, floor - low - .81f));
            // Front post exposure, m.
            for (int row = 0; row < 2; row++) // row is a sill line.
            {
                V lastStone = V.Zero; // Previous sill-top contact, m.
                for (int j = 0; j < count; j++) // j is a post.
                {
                    int key = seed * 103 + row * 17 + j; // Post identity.
                    V ground = grounds[row, j]; // Earth contact, m.
                    float sill = .63f + .53f * H(key, 6805);
                    // Exposed stone sill height, m.
                    float stoneY = frame ? Max(ground.Y + .61f,
                                   Min(ground.Y + 1.19f, floor - baseHeight)) :
                                   ground.Y + sill;
                    // Dark sill upper surface, m.
                    V stone = Flat(ground) + Y * stoneY;
                    // Sill bearing point, m.
                    float post = 1.23f + 1.73f * H(key, 6806);
                    // Remaining timber height, m.
                    float headY = frame ? floor : stoneY + post;
                    // Timber head elevation, m.
                    V head = Flat(ground) + Y * headY;
                    // Surviving head, m.
                    if (!frame)
                        head += along * (.13f * R(key, 6807)) +
                                across * (.091f * R(key, 6808));
                    heads[row, j] = head;
                    float section = .357f + .139f * H(key, 6809);
                    // Timber section width, m.
                    if (frame || j == 0 || j == count - 1 ||
                        H(key, 6810) > .17f)
                        Beam(Wood, stone - Y * .071f, head,
                             section, section * .97f);

                    if (j > 0)
                    {
                        V prior = heads[row, j - 1]; // Adjacent timber head, m.
                        V a = lastStone - Y * (.5f * sill);
                        V b = stone - Y * (.5f * sill);
                        // Dark stone course centres, m.
                        Beam(Basalt, a - along * .071f, b + along * .071f,
                             .77f + .13f * H(key, 6811), sill + .23f);
                        if (frame || H(key, 6812) < .41f)
                            Beam(Wood, prior, head, .33f, .39f);
                    }
                    lastStone = stone;
                }
            }
            for (int j = 0; j < count; j++) // j is a transverse bearer.
            {
                if (!frame && H(seed, 6813 + j) > .37f) continue;
                Beam(Wood, heads[0, j] + Y * .11f,
                     heads[1, j] + Y * .11f, .31f, .34f);
            }
            for (int j = 0; j < 2; j++) // j is a foundation return.
            {
                int k = j == 0 ? 0 : count - 1; // End post index.
                V g = grounds[0, k], h = grounds[1, k]; // End footing points, m.
                if (frame || H(seed, 6818 + j) > .39f)
                    Beam(Basalt, g + Y * .29f, h + Y * .29f, .69f, .91f);
            }
            if (!frame) return;
            V centre = originPoint + Y * (floor + .19f);
            // Two-storey frame floor centre, m.
            OldFrame(centre, along, across, seed, e > 510);
        }

        // p is the floor centre, m. u,v are along-front and inland unit axes.
        // seed identifies the house. fallen selects the collapsed right roof half.
        void OldFrame(V p, V u, V v, int seed, bool fallen)
        {
            const float w = 3.5f; // Half gable width, m.
            const float d = 4; // Half ridge length, m.
            const float eave = 6; // Height to wall plate, m.
            const float peak = 8.17f; // Ridge elevation above floor, m.
            const int frames = 5; // Rafter pairs along the ridge.

            // x,z,y are local building coordinates, m.
            V At(float x, float z, float y) => p + u * x + v * z + Y * y;

            for (int sign = -1; sign <= 1; sign += 2) // sign selects a wall.
            {
                float x = sign * w, z = sign * d; // Local wall coordinates, m.
                for (int j = 0; j < 3; j++) // j is a plate level.
                {
                    float y = j * 3; // Storey elevation, m.
                    Beam(Wood, At(x, -d, y), At(x, d, y), .29f, .31f);
                    Beam(Wood, At(-w, z, y), At(w, z, y), .31f, .33f);
                }
                for (int j = 0; j < frames; j++) // j is a wall post.
                {
                    float at = L(-d, d, (float)j / (frames - 1));
                    // Longitudinal post position, m.
                    float thickness = j == 0 || j == frames - 1 ? .33f : .21f;
                    // Surviving post thickness, m.
                    if (j != 2 || sign < 0 || !fallen)
                        Beam(Wood, At(x, at, 0), At(x, at, eave),
                             thickness, thickness);
                    else Beam(Wood, At(x, at, 0), At(x, at, 3.81f), .21f, .23f);
                }
                for (int j = 1; j <= 2; j++) // j is a front or rear jamb.
                {
                    float at = j == 1 ? -1.29f : 1.29f;
                    // Jamb coordinate, m.
                    Beam(Wood, At(at, z, 0), At(at, z, eave), .21f, .23f);
                }
                Beam(Wood, At(0, z, eave), At(0, z, peak), .27f, .29f);
                Beam(Wood, At(-w, z, eave), At(0, z, peak), .23f, .27f);
                Beam(Wood, At(w, z, eave), At(0, z, peak), .23f, .27f);
                Beam(Wood, At(x, -d, .21f), At(x, -d + 2, 2.91f), .17f, .19f);
                Beam(Wood, At(x, d, 3.17f), At(x, d - 2, 5.83f), .17f, .19f);
                Beam(Wood, At(x, z, 2.83f), At(x * .39f, z, 1.41f), .19f, .21f);
                Beam(Wood, At(x, z, 5.87f), At(x * .39f, z, 4.31f), .19f, .21f);
            }
            Beam(Wood, At(0, -d - .17f, peak), At(0, d + .17f, peak),
                 .31f, .33f);
            for (int j = 0; j < frames; j++) // j is a rafter pair.
            {
                float z = L(-d, d, (float)j / (frames - 1));
                // Rafter station, m.
                V ridge = At(0, z, peak); // Upper rafter meeting, m.
                V left = At(-w - .21f, z, eave - .13f);
                V right = At(w + .21f, z, eave - .13f);
                // Eave endpoints, m.
                Beam(Wood, left, ridge, .21f, .25f);
                if (!fallen || j == 0 || j == frames - 1)
                    Beam(Wood, ridge, right, .21f, .25f);
                else if (j == 1)
                    Beam(Wood, ridge, V.Lerp(ridge, right, .37f), .21f, .25f);
                if (j > 0 && j < frames - 1)
                    Beam(Wood, At(-w, z, 3), At(w, z, 3), .21f, .29f);
                if (j == 1 || j == 3)
                    Beam(Wood, At(-1.87f, z, 7.01f),
                         At(1.87f, z, 7.01f), .16f, .19f);
            }
            for (int j = 0; j < 11; j++) // j is a surviving front wall board.
            {
                float y = .23f + .241f * j; // Board centre height, m.
                if (j == 5 || j == 8 && fallen) continue;
                float x = -2.41f + .19f * R(seed, 6820 + j);
                // Left wall return centre, m.
                float span = 1.01f + .17f * H(seed, 6840 + j);
                // Remaining board half-width, m.
                Solid(Wood, At(x, -d - .143f, y),
                      u * span, Y * .107f, v * .047f);
            }
            for (int j = 0; j < 7; j++) // j is a surviving upper board.
            {
                float y = 3.31f + .237f * j; // Second-storey board height, m.
                float z = -2.31f + .21f * R(seed, 6860 + j);
                // Side board centre, m.
                Solid(Wood, At(-w - .139f, z, y), v * 1.73f,
                      Y * .103f, u * .049f);
            }
            if (fallen)
            {
                V a = At(.19f, -3.71f, 3.27f);
                V b = At(3.29f, -3.71f, .61f);
                // Fallen roof half endpoints at the front, m.
                V slope = Unit(b - a, u); // Fallen board axis.
                V normal = Unit(V.Cross(v, slope), Y); // Exterior roof normal.
                if (normal.Y < 0) normal = -normal;
                for (int j = 0; j < 4; j++) // j is a fallen rafter.
                {
                    V off = v * (j * 1.91f); // Longitudinal displacement, m.
                    Beam(Wood, a + off, b + off, .21f, .25f);
                }
                for (int j = 0; j < 13; j++) // j is a remaining roof board.
                {
                    if (j == 4 || j == 10) continue;
                    float t = (j + .5f) / 13; // Across-slope fraction.
                    V centre = V.Lerp(a, b, t) + v * 2.91f + normal * .153f;
                    // Board centre, m.
                    Solid(Wood, centre, v * (2.93f + .13f * R(seed, 6880 + j)),
                          slope * .141f, normal * .049f);
                }
            }
            else
            {
                V slope = Unit(u * w + Y * (peak - eave), u);
                // Intact roof slope direction.
                V normal = Unit(V.Cross(v, slope), Y); // Roof surface normal.
                if (normal.Y < 0) normal = -normal;
                for (int j = 0; j < 6; j++) // j is a broken roof batten.
                {
                    V centre = V.Lerp(At(-w, 0, eave), At(0, 0, peak),
                               .11f + .083f * j) + normal * .143f;
                    // Surviving strip centre, m.
                    Solid(Wood, centre, v * (3.71f + .19f * R(seed, 6900 + j)),
                          slope * .137f, normal * .051f);
                }
            }
        }

        // p is the hearth ground contact, m. u,v are front and inland unit axes.
        void OldChimney(V p, V u, V v)
        {
            // x,z,y are masonry offsets, m. w,d,h are full dimensions, m.
            // mat is the masonry finish.
            void Stone(float x, float z, float y, float w, float d, float h,
                       string mat)
            {
                Solid(mat, p + u * x + v * z + Y * y,
                      u * (.5f * w), v * (.5f * d), Y * (.5f * h));
            }

            Stone(0, 0, .19f, 2.67f, 2.13f, .97f, Basalt);
            Stone(0, -.61f, .63f, 2.31f, 1.67f, .27f, Basalt);
            Stone(-.91f, 0, 1.41f, .49f, 1.57f, 1.67f, Brick);
            Stone(.91f, 0, 1.41f, .49f, 1.57f, 1.67f, Brick);
            Stone(0, .51f, 1.43f, 1.41f, .43f, 1.73f, Mud);
            Stone(0, .273f, 1.39f, 1.33f, .049f, 1.37f, Mud);
            Stone(0, 0, 2.37f, 2.43f, 1.67f, .39f, Basalt);
            Stone(0, .13f, 2.83f, 2.11f, 1.47f, .61f, Brick);
            Stone(0, .21f, 3.31f, 1.67f, 1.31f, .43f, Brick);
            Stone(0, .27f, 4.83f, 1.13f, 1.07f, 2.79f, Brick);
            Stone(-.31f, .27f, 6.31f, .57f, 1.07f, .47f, Brick);
            Stone(.27f, .43f, 6.23f, .59f, .73f, .29f, Brick);
            Stone(-.37f, .51f, 6.63f, .43f, .51f, .23f, Brick);
            Stone(.11f, .19f, 6.279f, .43f, .41f, .057f, Mud);
        }

        // a,b are settled crib log endpoints, m. ra,rb are endpoint radii, m.
        // seed is the individual timber identity.
        void CribLog(V a, V b, float ra, float rb, int seed)
        {
            const int sides = 5; // Angular timber facets.
            V axis = Unit(b - a, X); // Timber direction.
            V u = Unit(V.Cross(axis, Y), Z); // Horizontal transverse unit.
            V v = V.Cross(axis, u); // Second section unit.
            float length = V.Distance(a, b); // Timber length, m.
            int count = Math.Max(1, (int)Ceiling(length / 1.71f));
            // Longitudinal stain sampling intervals.
            V[] lower = new V[sides], upper = new V[sides];
            // Adjacent log-section outlines, m.
            for (int i = 0; i <= count; i++) // i is a longitudinal section.
            {
                float t = (float)i / count; // Axial fraction.
                V centre = V.Lerp(a, b, t); // Physical log centre, m.
                float radius = L(ra, rb, t); // Local radius, m.
                for (int j = 0; j < sides; j++) // j is a section corner.
                {
                    float angle = Tau * j / sides; // Angular position, radians.
                    upper[j] = centre + (u * Cos(angle) + v * Sin(angle)) * radius;
                }
                for (int j = 0; j < sides; j++) // j is a timber face.
                {
                    int k = (j + 1) % sides; // Following section corner.
                    V outward = Unit(upper[j] + upper[k] - 2 * centre, u);
                    // Radial face direction.
                    V sample = (upper[j] + upper[k]) * .5f;
                    // Physical stain sample, m.
                    float weed = 5.49f + .47f * Field(sample, 2.13f, 7601);
                    // Local surviving growth limit, m.
                    float cover = WrackField(sample, .73f) +
                                  .29f * Field(sample, 1.13f, seed);
                    // Broken log-fouling coverage.
                    string mat = sample.Y < .61f ? Mud :
                                 sample.Y < weed && cover > -.13f ? Weed : Wet;
                    // Wet stained timber finish.
                    if (i > 0)
                        Q(mat, lower[j], lower[k], upper[k], upper[j], outward);
                    if (i == 0) Tri(mat, centre, upper[k], upper[j], -axis);
                    if (i == count) Tri(mat, centre, upper[j], upper[k], axis);
                }
                V[] swap = lower; // Reusable previous section storage.
                lower = upper;
                upper = swap;
            }
        }

        // e is the frontage easting, m. seed selects the surviving crib shape.
        void WharfCrib(float e, int seed)
        {
            bool leaning = seed == 5202; // Subsided middle crib.
            bool broken = seed == 5203; // Half-collapsed eastern crib.
            float half = broken ? 4.13f : 3.53f + .61f * H(seed, 6910);
            // Half frontage, m.
            float high = broken ? 4.71f : 5.93f + .71f * H(seed, 6911);
            // Surviving crest elevation, m.
            V centre = OldPoint(e, 3.07f, 0); // Crib centre, m.
            V t = Unit(OldPoint(e + 1, 0, 0) - OldPoint(e - 1, 0, 0), X);
            // Alongshore direction.
            V inland = V.Cross(t, Y); // Inland unit.
            V f = -inland; // Seaward unit.
            V[] bank = SoundingWater.Land[0]; // Containing chart polygon, m.
            float tilt = leaning ? .113f : broken ? -.061f : .017f;
            // Horizontal displacement per metre of height.
            float slope = leaning ? -.093f : broken ? -.23f : .017f;
            // Longitudinal subsidence, m/m.

            // x,z,y are crib-local offsets and elevation, m.
            V At(float x, float z, float y)
            {
                float level = Max(Bottom, y + slope * x * S(.17f, 3.7f, y));
                // Settled elevation, m.
                V p = centre + t * (x + tilt * Max(0, y)) +
                      inland * z + Y * level; // Settled timber point, m.
                return SafeBank(p, centre, bank);
            }

            const float run = 1.37f; // Half-depth to the cross-log joints, m.
            V[] foot = new V[4], crest = new V[4]; // Core corners, m.
            for (int i = 0; i < 4; i++) // i is a crib corner.
            {
                float x = i == 0 || i == 3 ? -half : half;
                float z = i < 2 ? -run : run;
                // Local crib corner offsets, m.
                float loss = broken && x > 0 ? 2.23f : 0;
                // Missing corner height, m.
                foot[i] = At(x * .93f, z * .83f, Bottom);
                crest[i] = At(x * .93f, z * .83f, high - .67f - loss);
                V axis = At(x, z, 0); // Upright axis, m.
                float top = high + .37f + .57f * H(seed, 6920 + i) - loss;
                // Broken post height, m.
                V lean = t * (tilt * top) + inland *
                         (.113f * R(seed, 6930 + i));
                // Head displacement, m.
                Pile(Flat(axis), top, .213f, lean, Wet, 5);
            }
            for (int i = 0; i < 4; i++) // i is a closed core face.
            {
                int j = (i + 1) % 4; // Following corner.
                V outwards = i == 0 ? f : i == 1 ? t : i == 2 ? inland : -t;
                // Exterior direction.
                Q(Mud, foot[i], foot[j], crest[j], crest[i], outwards);
            }
            Q(Wet, crest[0], crest[1], crest[2], crest[3], Y);
            Q(Mud, foot[0], foot[1], foot[2], foot[3], -Y);

            int courses = (int)Floor(high / .61f); // Longitudinal log courses.
            for (int i = 0; i < courses; i++) // i is a crossed course.
            {
                float y = .19f + .61f * i; // Long-log centre elevation, m.
                float loss = broken ? S(1.17f, high, y) : 0;
                // Collapse progression.
                float left = -half - .39f; // Projecting left end, m.
                float right = half + .39f - loss *
                              (4.13f + .43f * H(seed, 6940 + i));
                // Broken right end, m.
                for (int side = -1; side <= 1; side += 2)
                    // side selects the landward or seaward course.
                {
                    float z = run * side; // Transverse location, m.
                    V a = At(left, z, y), b = At(right, z, y - loss * .91f);
                    // Remaining longitudinal ends, m.
                    CribLog(a, b, .207f, .193f, seed * 31 + i * 7 + side);
                }
                if (i + 1 == courses) continue;
                for (int side = -1; side <= 1; side += 2)
                    // side selects the transverse log.
                {
                    if (broken && side > 0 && i > 2) continue;
                    float x = side * half; // Cross-log position, m.
                    V a = At(x, -run - .39f, y + .31f);
                    V b = At(x, run + .39f, y + .31f);
                    // Crossing log ends, m.
                    CribLog(a, b, .203f, .197f, seed * 71 + i * 11 + side);
                }
            }
            if (broken)
            {
                for (int j = 0; j < 3; j++) // j is a dislodged outer timber.
                {
                    V a = At(-.29f + .41f * j, -.97f, 3.87f - .47f * j);
                    V b = At(half + .81f, -1.71f, .71f + .19f * j);
                    // Fallen log endpoints, m.
                    CribLog(a, b, .207f, .191f, seed * 13 + j);
                }
            }
            for (int row = 0; row < 3; row++) // row is an infill tier.
            for (int j = 0; j < 7; j++) // j is an angular infill stone.
            {
                int key = seed * 71 + row * 17 + j; // Stone identity.
                float x = half * L(-.81f, .81f, (j + .23f * R(key, 6950)) / 6);
                float z = .79f * (row - 1) + .17f * R(key, 6951);
                // Infill plan offsets, m.
                float loss = broken ? 2.13f * S(-.41f, half, x) : 0;
                // Local collapse depth, m.
                V p = At(x, z, high - .47f - loss + .27f * R(key, 6952));
                // Infill seat, m.
                CribStone(p, t, inland, .39f + .37f * H(key, 6953),
                          .43f + .57f * H(key, 6954), key, bank);
            }
            int spill = broken ? 17 : leaning ? 11 : 7;
            // Loose stones at the seaward foot.
            for (int j = 0; j < spill; j++) // j is a spilled stone.
            {
                int key = seed * 59 + j; // Stone identity.
                float x = (broken ? half * .53f : 0) +
                          half * (broken ? .69f : 1.07f) * R(key, 6960);
                float z = -1.63f - .71f * H(key, 6961);
                // Fallen stone offsets, m.
                float radius = .31f + .53f * H(key, 6962); // Stone radius, m.
                V p = At(x, z, .47f + .93f * H(key, 6963));
                // Spilled stone seat, m.
                CribStone(p, t, inland, radius, radius * 1.37f, key, bank);
            }
            var growth = new Fleece { Seed = seed }; // Crib-mounted growth.
            fleece.Add(growth);
            for (int row = 0; row < 3; row++) // row is a rooted log tier.
            {
                int count = broken ? 3 : 5; // Members across this tier.
                for (int j = 0; j < count; j++) // j is a hanging clump.
                {
                    int key = seed * 193 + row * 31 + j; // Clump identity.
                    float x = L(-half + .71f, broken ? .17f : half - .71f,
                                (j + .19f * R(key, 6970)) / (count - 1));
                    // Longitudinal attachment, m.
                    float y = row == 0 ? 2.53f : row == 1 ? 4.13f :
                              Min(5.87f, high - .31f);
                    // Log attachment height, m.
                    if (row == 2 && (broken || H(key, 7610) < .23f)) continue;
                    V root = At(x, -run, y) + f * .11f;
                    V mid = At(x, -run, y - .71f) + f * .27f;
                    V end = At(x, -run, y - 1.87f) + f * .31f;
                    // Root, shoulder and free fringe, m.
                    growth.Fringe.Add(new Drape
                    {
                        Root = root, Middle = mid, End = end,
                        Along = -t, Out = f, W = 1.73f + .83f * H(key, 6971),
                        H = .37f + .23f * H(key, 6972), Seed = key, Bank = bank
                    });
                }
            }
        }

        // p is the angular stone centre, m. t,v are local horizontal axes.
        // r is half-width, m. h is total height, m.
        // seed selects the break shape. bank is the containing polygon, m.
        void CribStone(V p, V t, V v, float r, float h, int seed, V[] bank)
        {
            float angle = .71f * R(seed, 6980); // Stone yaw, radians.
            V a = t * Cos(angle) + v * Sin(angle);
            V b = v * Cos(angle) - t * Sin(angle);
            // Rotated stone axes.
            V[] low = new V[4], top = new V[4]; // Unequal block corners, m.
            for (int j = 0; j < 4; j++) // j is a plan corner.
            {
                float x = j == 0 || j == 3 ? -1 : 1;
                float z = j < 2 ? -1 : 1; // Corner signs.
                V arm = a * (r * x * (.71f + .29f * H(seed, 6990 + j))) +
                        b * (r * z * (.53f + .29f * H(seed, 7000 + j)));
                // Irregular block arm, m.
                low[j] = SafeBank(p + arm - Y * (.59f * h), p, bank);
                top[j] = SafeBank(p + arm * (.71f + .23f * H(seed, 7010 + j)) +
                         Y * (h * (.29f + .31f * H(seed, 7020 + j))) +
                         a * (.13f * r), p, bank);
            }
            string mat = H(seed, 7030) < .47f ? Basalt : Wet;
            // Dark stone mineral.
            for (int j = 0; j < 4; j++) // j is a block side.
            {
                int k = (j + 1) % 4; // Following corner.
                V f = j == 0 ? -b : j == 1 ? a : j == 2 ? b : -a;
                // Side exterior direction.
                Q(mat, low[j], low[k], top[k], top[j], f);
            }
            Q(mat, top[0], top[1], top[2], top[3], Y);
            Q(mat, low[0], low[1], low[2], low[3], -Y);
        }

        // e is a bank easting, m. d is an inland coordinate, m.
        // seed identifies a patch of returning grass.
        void BankGrass(float e, float d, int seed)
        {
            V p = OldGround(e, d); // Root contact, m.
            V t = Rad(Tau * H(seed, 7040)); // Tuft direction.
            V f = V.Cross(t, Y); // Cross-tuft direction.
            float w = .29f + .43f * H(seed, 7041); // Tuft half-width, m.
            float depth = .21f + .27f * H(seed, 7042); // Tuft half-depth, m.
            float h = .23f + .53f * H(seed, 7043); // Tuft height, m.
            V a = p - t * w - f * depth - Y * .17f;
            V b = p + t * w - f * depth - Y * .17f;
            V c = p + t * w + f * depth - Y * .17f;
            V g = p - t * w + f * depth - Y * .17f;
            // Buried turf perimeter, m.
            V left = p - t * (.61f * w) + X * .17f + Y * h;
            V right = p + t * (.43f * w) + X * .23f + Y * (.69f * h);
            // Uneven wind-blown upper ridge, m.
            Q(Soil, a, b, right, left, -f + Y);
            Q(Soil, g, left, right, c, f + Y);
            Tri(Soil, a, left, g, -t);
            Tri(Soil, b, c, right, t);
            Q(Soil, a, g, c, b, -Y);
        }

        // e is the easting of an empty foundation, m.
        // A diagonal flight provides usable treads despite the steep bank.
        void OldStairs(float e)
        {
            float[] starts = { 17.1f, 25.6f }; // Lower path coordinates, m.
            float[] ends = { 21.3f, 30.3f }; // Upper landing coordinates, m.
            for (int flight = 0; flight < 2; flight++) // flight is a bank ascent.
            {
                float a = starts[flight], b = ends[flight]; // Bank limits, m.
                float turn = flight == 0 ? 3.37f : -4.13f; // Diagonal travel, m.
                V low = OldGround(e, a) + Y * .13f; // Lower landing, m.
                V high = OldGround(e + turn, b) + Y * .17f; // Upper landing, m.
                V direction = Unit(Flat(high - low), Z); // Uphill direction.
                V across = V.Cross(Y, direction); // Tread width direction.
                int count = Math.Max(9, (int)Ceiling((high.Y - low.Y) / .213f));
                // Number of timber treads.
                float run = Flat(high - low).Length() / count; // Tread run, m.
                for (int i = 0; i < count; i++) // i is a tread.
                {
                    V p = V.Lerp(low, high, (i + .5f) / count); // Tread centre, m.
                    Solid(Wood, p, across * .87f, Y * .103f, direction * (.57f * run));
                }
                for (int side = -1; side <= 1; side += 2) // side is a stringer sign.
                {
                    V offset = across * (.77f * side); // Stringer offset, m.
                    Beam(Wood, low + offset - Y * .19f,
                         high + offset - Y * .19f, .23f, .27f);
                }
                if (flight == 0)
                {
                    V offset = across * .79f; // Surviving rail offset, m.
                    for (int i = 0; i < 3; i++) // i is a railing post.
                    {
                        V p = V.Lerp(low, high, i * .5f) + offset; // Post foot, m.
                        Beam(Wood, p, p + Y * .91f, .13f, .13f);
                    }
                    Beam(Wood, low + offset + Y * .91f,
                         high + offset + Y * .91f, .13f, .13f);
                }
                e += turn;
            }
        }

        // Five-metre timber slipway between the two eastern foundations.
        void Slipway()
        {
            V bank = Unit(OldPoint(521, 0, 0) - OldPoint(519, 0, 0), X);
            // Alongshore direction.
            V a = OldPoint(520, 13.11f, 13.13f); // Terrace landing, m.
            V b = OldPoint(518.7f, 1.11f, .61f); // Lower launch foot, m.
            V direction = Unit(b - a, -Z); // Inclined descent.
            V across = Unit(V.Cross(Y, direction), bank); // Transverse direction.
            V normal = Unit(V.Cross(direction, across), Y); // Upper deck normal.
            if (normal.Y < 0) normal = -normal;
            float length = V.Distance(a, b); // Inclined launch length, m.
            const int n = 49; // Plank positions.
            for (int i = 0; i < n; i++) // i is a transverse plank.
            {
                if (i == 8 || i == 19 || i == 20 || i == 34 || i == 42) continue;
                float t = (i + .5f) / n; // Inclined progression.
                V p = V.Lerp(a, b, t); // Plank centre, m.
                float lean = .041f * t + .021f * R(i, 4950);
                // Rotten crossfall, m/m.
                V cross = Unit(across + Y * lean, across); // Tilted plank axis.
                Solid(Band(p.Y, Wood), p, cross * 3.5f, normal * .113f,
                      direction * (length * .467f / n));
            }
            for (int side = -1; side <= 1; side++) // side is a launch bearer.
            {
                V offset = across * (side * 2.91f) - normal * .26f;
                // Bearer offset, m.
                TidalBrace(a + offset, b + offset, .43f);
                if (side == 0) continue;
                V rail = across * (side * 2.31f) + normal * .24f;
                // Iron rail offset, m.
                V upper = a + rail, lower = b + rail; // Launch rail ends, m.
                V stain = AtHeight(lower, upper, 5.87f); // Upper weed limit, m.
                V salt = AtHeight(lower, upper, High); // Level tide contact, m.
                Beam(Iron, upper, salt, .21f, .27f);
                Beam(Wet, salt, stain, .21f, .27f);
                Beam(Weed, stain, lower, .21f, .27f);
                for (int j = 0; j <= 5; j++) // j is a supporting bent.
                {
                    V p = V.Lerp(a, b, j / 5f) + offset; // Bearer contact, m.
                    Pile(Flat(p), p.Y + .16f, .29f, V.Zero, Wood, 5);
                }
            }
            V winch = OldGround(520, 15.61f) + Y * .31f; // Winch mounting, m.
            V inland = Unit(Flat(a - b), Z); // Direction up the ways.
            Solid(Wood, winch, bank * 1.93f, Y * .23f, inland * .91f);
            V axle = winch + Y * 1.09f; // Rotten drum axle, m.
            for (int side = -1; side <= 1; side += 2) // side is a drum end.
            {
                V foot = winch + bank * (side * 1.11f); // Bearing foot, m.
                V head = axle + bank * (side * 1.11f); // Bearing head, m.
                Beam(Wood, foot, head, .37f, .41f);
                Beam(Wood, foot + inland * .69f, head, .19f, .24f);
                Rod(Iron, head - bank * .073f, head + bank * .073f, .69f, .69f, 10);
            }
            Rod(Wood, axle - bank * 1.07f, axle + bank * 1.07f, .47f, .43f, 9);
            Rod(Rope, axle - bank * .63f, axle + bank * .49f, .51f, .54f, 9);
            V crank = axle + bank * 1.47f; // Remaining crank axle end, m.
            Beam(Iron, axle + bank * 1.07f, crank, .18f, .18f);
            Beam(Iron, crank, crank + Y * .67f - inland * .29f, .11f, .13f);
            Cable(axle - inland * .49f, V.Lerp(a, b, .69f) + normal * .37f,
                  .23f, .047f, 7, Rope);
        }

        // Surviving foundations, two incomplete timber frames and the launch slip.
        void OldHarbor()
        {
            group = "Shore";
            float[][] sites =
            {
                new[] { 434f, 456f, 479f, 495f, 544f, 574f, 594f },
                new[] { 442f, 466f, 490f, 511f, 540f, 582f },
                new[] { 438f, 473f, 501f, 550f, 572f }
            }; // Surviving village lots, chart frontage metres east.
            float[] depth = { 15.17f, 23.71f, 30.11f };
            // Terrace row setbacks, m.
            int serial = 0; // Lot identity.
            for (int row = 0; row < sites.Length; row++) // row is a terrace.
            {
                for (int j = 0; j < sites[row].Length; j++) // j is a lot.
                {
                    int seed = 5101 + serial++ * 37; // Stable lot identity.
                    float e = sites[row][j]; // Frontage easting, m.
                    float d = depth[row] + .23f * R(seed, 4951);
                    // Individual lot setback, m.
                    bool frame = row == 0 && j == 2 || row == 1 && j == 4;
                    // Two surviving house skeletons.
                    OldFoundation(e, d, seed, frame);
                    for (int i = 0; i < 5; i++) // i is a turf clump.
                    {
                        float x = e + (i % 2 == 0 ? -1 : 1) *
                                  (4.37f + 1.71f * H(seed, 4952 + i));
                        // Lot margin easting, m.
                        BankGrass(x, d + 2.31f * R(seed, 4957 + i), seed * 7 + i);
                    }
                }
            }
            V foot = OldGround(528, 23.17f); // Central hearth contact, m.
            V along = Unit(Flat(OldPoint(529, 23.17f, 0) -
                           OldPoint(527, 23.17f, 0)), X);
            // Local foundation direction.
            OldChimney(foot, along, V.Cross(along, Y));
            OldStairs(450);
            OldStairs(503);
            OldStairs(553);
            Slipway();
            WharfCrib(446, 5201);
            WharfCrib(488, 5202);
            WharfCrib(548, 5203);
            float[] trees = { 427, 444, 463, 484, 506, 551, 564, 587, 598 };
            // Returning spruce stand centres, m east.
            for (int i = 0; i < trees.Length; i++) // i is a returning stand.
            {
                for (int j = 0; j < 3; j++) // j is a young spruce.
                {
                    int key = 5301 + i * 19 + j; // Sapling identity.
                    float e = trees[i] + 2.13f * R(key, 4961);
                    // Sapling easting, m.
                    float d = j == 0 ? 16.31f : j == 1 ? 24.67f : 33.17f;
                    // Terrace edge, m.
                    float h = 1.61f + 3.13f * H(key, 4962);
                    // Young tree height, m.
                    V root = OldGround(e, d) - Y * .31f; // Buried root, m.
                    Crown(root, h, h * .27f, key, X * (.13f * h));
                }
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
            int remaining = Math.Min(allowance, WeedLimit - SurfaceCount(Weed));
            // Remaining combined weed allocation, triangles.
            remaining = Math.Min(remaining, Target - triangles);
            if (remaining <= 0) return;

            var priority = new List<Drape>(); // Exposed stones and crib growth.
            var fringe = new List<Drape>(); // Free lower rolls.
            var body = new List<Drape>(); // Supported upper growth.
            foreach (Fleece patch in fleece) // patch is a traversed shelf or crib.
            {
                priority.AddRange(patch.Ledges);
                if (patch.Seed >= 5201 && patch.Seed <= 5203)
                    priority.AddRange(patch.Fringe);
                else fringe.AddRange(patch.Fringe);
                body.AddRange(patch.Body);
            }

            // jobs is an individual population. Return its maximum cost, triangles.
            int Cost(List<Drape> jobs)
            {
                int total = 0; // Proposed triangle count.
                foreach (Drape job in jobs) total += FleeceCost(job);
                return total;
            }

            // jobs is the rooted population. budget is its triangle allowance.
            // salt selects deterministic sampling phase.
            void Emit(List<Drape> jobs, int budget, int salt)
            {
                int wanted = Cost(jobs); // Unthinned population cost, triangles.
                int available = Math.Min(remaining, budget);
                // Spendable population allocation, triangles.
                if (available <= 0 || wanted == 0) return;
                float carry = H(salt, 7310); // Initial placement phase.
                float rate = Min(1, (float)available / wanted);
                // Fraction of individual clumps retained.
                int spent = 0; // Actual triangles placed.
                foreach (Drape job in jobs) // job is an independent attachment.
                {
                    carry += rate;
                    if (carry < 1) continue;
                    carry -= 1;
                    int cost = FleeceCost(job); // Maximum complete clump cost.
                    if (cost > remaining || spent + cost > available) continue;
                    int before = triangles; // Triangle count before placement.
                    Hanging(job);
                    int used = triangles - before; // Actual closed-sector cost.
                    remaining -= used;
                    spent += used;
                }
            }

            Emit(priority, remaining, 7311);
            int lowerCost = Cost(fringe), upperCost = Cost(body);
            // Requested free and supported clump costs, triangles.
            float ratio = 1.21f * lowerCost /
                          Max(1, 1.21f * lowerCost + upperCost);
            // Slight bias towards hanging edges visible against the water.
            int lower = Math.Min(lowerCost, (int)(remaining * ratio) + 20);
            // Lower-edge allocation, triangles.
            if (remaining >= lowerCost + upperCost) lower = lowerCost;
            Emit(fringe, lower, 7312);
            Emit(body, remaining, 7313);
        }

        // mat is a registered material. Return the current triangle count.
        int SurfaceCount(string mat)
        {
            int count = 0; // Triangles carrying this surface.
            foreach (Piece piece in Pieces) // piece is a material stream.
                if (piece.Surface == mat) count += piece.Points.Count / 3;
            return count;
        }

        // Return the proposed cost of all mainland growth, triangles.
        int FleeceTotal()
        {
            int count = 0; // Total proposed triangles.
            foreach (Fleece patch in fleece) // patch is one complete colony.
            {
                foreach (Drape job in patch.Fringe) count += FleeceCost(job);
                foreach (Drape job in patch.Body) count += FleeceCost(job);
                foreach (Drape job in patch.Ledges) count += FleeceCost(job);
            }
            return count;
        }

        // Preserve both forest rows before assigning spare triangles to small rock.
        void Detail()
        {
            int available = Math.Max(0, Target - triangles);
            // Remaining geometry allowance, triangles.
            int planted = SurfaceCount(Fir); // Existing fixed-model foliage.
            int trees = Math.Min(available, Math.Max(45000, ForestTarget - planted));
            // Combined tree geometry reserve, triangles.
            int weed = Math.Min(FleeceTotal(),
                       Math.Max(0, WeedLimit - SurfaceCount(Weed)));
            // Available complete mainland growth, triangles.
            weed = Math.Min(weed, Math.Max(0, available - trees));
            WeedMounds(weed);

            available = Math.Max(0, Target - triangles);
            trees = Math.Min(available, trees);
            int rear = Math.Min(canopy.Count * 16, (int)(trees * .43f));
            // Rear forest geometry allowance, triangles.
            int start = triangles; // Forest population starting count.
            Trees(forest, true, Math.Max(0, trees - rear));
            int used = triangles - start; // Foreground tree cost, triangles.
            Trees(canopy, false, Math.Max(0, trees - used));

            available = Math.Max(0, Target - triangles);
            int blocks = Math.Min(5300, available / 3);
            // Intertidal partial burial allowance, triangles.
            Blocks(falls, blocks, false);
            available = Math.Max(0, Target - triangles);
            Blocks(chips, available, false);
        }

        // Reset only coast-dependent candidates between remote-density attempts.
        void ClearCandidates()
        {
            forest.Clear();
            canopy.Clear();
            falls.Clear();
            fans.Clear();
            chips.Clear();
            fleece.Clear();
            cuts.Clear();
            softFaces.Clear();
            bedNormals.Clear();
        }

        // fixedCount is the already emitted fixed geometry, triangles.
        // Return a first-pass remote coast sampling multiplier.
        static float CoastSpacing(int fixedCount)
        {
            float ordinary = 0, remote = 0, near = 0, cape = 0;
            // Measured shoreline lengths in each resolution class, m.
            for (int land = 0; land < 2; land++) // land is a terrain polygon.
            {
                V[] outline = SoundingWater.Land[land]; // Chart outline, m.
                for (int i = 0; i < outline.Length; i++) // i is a chart edge.
                {
                    V a = outline[i], b = outline[(i + 1) % outline.Length];
                    // Edge endpoints, m.
                    V q = SoundingWater.EN((a + b) * .5f);
                    // Chart midpoint, m.
                    if (land == 0 && (q.X < .1f || q.Z < .1f ||
                        q.Z > SoundingWater.Height - .1f)) continue;
                    float length = V.Distance(a, b); // Shoreline length, m.
                    if (land == 0 && (i == 18 || i == 19 || i == 20))
                        cape += length;
                    else if (land == 0 && (i >= 9 && i <= 11 ||
                                              i == 14 || i == 15) ||
                             land == 1 && (i == 1 || i == 2))
                        near += length;
                    else if (land == 1 && i >= 4 || land == 0 && q.X > 1000)
                        remote += length;
                    else ordinary += length;
                }
            }
            float detail = 47200 + 28700 + 15700 + 3900;
            // Forest, fleece, grouped falls and foot reserve, triangles.
            float local = near * 61.7f + cape * 139.3f + 22400;
            // Near geometry and forced contact estimate, triangles.
            float free = Max(12700, Target - fixedCount - detail - local);
            // Remaining variable-density triangle allowance.
            float variable = ordinary * 15.3f + remote * 7.13f;
            // Proposed distant coast density at unit spacing, triangles.
            return Max(1.37f, Min(2.71f, variable / free));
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

            int permanent = Pieces.Count; // Fixed-model stream count.
            int fixedTriangles = triangles; // Fixed geometry count.
            var fixedGrowth = new List<Fleece>(fleece);
            // Crib-mounted growth retained between density attempts.
            float spacing = Max(1.53f, CoastSpacing(fixedTriangles));
            // Initial distant sampling multiplier.
            for (int pass = 0; pass < 2; pass++) // pass is a density attempt.
            {
                buckets.Clear();
                if (Pieces.Count > permanent)
                    Pieces.RemoveRange(permanent, Pieces.Count - permanent);
                triangles = fixedTriangles;
                ClearCandidates();
                fleece.AddRange(fixedGrowth);
                Cliff(SoundingWater.Land[0], false, spacing);
                Cliff(SoundingWater.Land[1], true, spacing);

                int free = Target - triangles; // Remaining geometry allowance.
                int growth = Math.Min(FleeceTotal(),
                             Math.Max(0, WeedLimit - SurfaceCount(Weed)));
                // Affordable complete hanging growth, triangles.
                int reserve = 45700 + Math.Min(34700, growth);
                // Forest and hanging growth allocation, triangles.
                int rock = Math.Min(18100, fans.Count * 19);
                // Required grouped-fall allowance, triangles.
                if (pass == 0 && free < reserve + rock)
                {
                    float excess = reserve + rock - free;
                    // Additional triangles needed for supporting detail.
                    spacing *= Max(1.31f, Min(2.71f,
                               1.23f + excess / 27100));
                    continue;
                }

                int budget = Math.Max(0, free - reserve);
                // Grouped rockfall allocation, triangles.
                Blocks(fans, budget, false);
                break;
            }
            if (triangles > Limit)
                throw new InvalidOperationException("Sounding mandatory geometry exceeds budget.");
            Detail();
            if (triangles > Limit)
                throw new InvalidOperationException("Sounding detail exceeds budget.");
            if (SurfaceCount(Weed) > WeedLimit)
                throw new InvalidOperationException("Sounding Rockweed exceeds budget.");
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

            // u,v are periodic texture coordinates, repeats.
            // layer selects a staggered blade population.
            // blade,bulb,tint receive coverage and mineral-colour fractions.
            static void Wrack(float u, float v, int layer,
                              out float blade, out float bulb, out float tint)
            {
                int lanes = layer == 0 ? 79 : 113; // Hanging blade lanes per tile.
                int rows = layer == 0 ? 7 : 11; // Staggered vertical populations.
                float warp = .0037f * (Tile(u, v, 13, 9, 5501 + layer) - .5f) +
                             .0019f * (Tile(u, v, 37, 17, 5503 + layer) - .5f);
                // Periodic strand movement, repeats.
                float x = F(u + warp + .137f * layer) * lanes;
                // Wrapped transverse coordinate, lanes.
                int lane = (int)Floor(x); // Blade identity.
                float offset = H(lane, 5510 + layer); // Vertical phase, repeats.
                float y = F(v + offset) * rows; // Wrapped vertical coordinate, rows.
                int row = (int)Floor(y); // Individual blade row.
                int seed = lane + rows * 113 * layer + row * 197;
                // Stable blade variation identity.
                float t = F(y); // Uphill distance within a blade.
                float bottom = .047f + .21f * H(seed, 5511);
                // Lowest bladder position, row fraction.
                float top = .73f + .26f * H(seed, 5512);
                // Upper attachment, row fraction.
                float span = Max(.1f, top - bottom); // Blade length fraction.
                float v0 = Sat((t - bottom) / span); // Local blade coordinate.
                float curve = .13f * R(seed, 5513) * Sin(PI * v0) +
                              .091f * R(seed, 5514) * Sin(Tau * v0);
                // Individual strand sweep, lane fraction.
                float dx = F(x) - .5f - curve; // Transverse offset, lane fraction.
                float width = (.089f + .16f * H(seed, 5515)) *
                              (.53f + .47f * Sin(PI * v0));
                // Varying blade half-width, lane fraction.
                float length = S(bottom - .017f, bottom + .019f, t) *
                               (1 - S(top - .037f, top, t));
                // Individual hanging strand exposure.
                blade = (1 - S(width, width + .083f, Abs(dx))) * length;
                float bx = dx / (.19f + .14f * H(seed, 5516));
                float by = (t - bottom) / (.031f + .021f * H(seed, 5517));
                // Normalized bladder ellipse coordinates.
                bulb = (1 - S(.63f, 1.13f, bx * bx + by * by)) *
                       (H(seed, 5518) > .27f ? 1 : .21f);
                glowless:
                tint = H(seed, 5519);
            }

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
                    float t = H(id, 17); // Aggregate mineral family.
                    V c = t < .057f ? RGB(139, 135, 126) :
                          t < .097f ? RGB(177, 167, 148) :
                          t < .247f ? RGB(71, 69, 65) :
                          t < .421f ? RGB(79, 45, 39) :
                          t < .603f ? RGB(111, 77, 59) :
                          t < .793f ? RGB(86, 59, 47) :
                          t < .927f ? RGB(96, 87, 77) : RGB(124, 87, 68);
                    // Sparse quartz, grey shale, dark ironstone and brown minerals.
                    return c * (.91f + .17f * H(id, 18));
                }

                // count is particle population. small,large are radii, pixels.
                // seed selects a population. shell selects barnacle cups.
                static void Particles(int count, float small, float large, int seed, bool shell)
                {
                    for (int i = 0; i < count; i++) // i is a particle.
                    {
                        int id = seed + i * 11; // Particle identity.
                        float x = Size * H(id, 1), y = Size * H(id, 2);
                        // Particle centre, pixels.
                        float q = H(id, 3); // Size sample.
                        float r = L(small, large, q * q); // Major radius, pixels.
                        float t = r * (.57f + .41f * H(id, 4));
                        // Minor radius, pixels.
                        float angle = Tau * H(id, 5); // Particle angle, radians.
                        float ca = Cos(angle), sa = Sin(angle);
                        // Rotation coefficients.
                        float tone = R(id, 6) * .47f + .062f; // Mineral tint.
                        float lift = .0014f + .00117f * r;
                        // Maximum relief, m.
                        float bevel = .81f + .17f * H(id, 7);
                        // Corner truncation.
                        bool missing = !shell && H(id, 8) < .113f;
                        // Lost stone flag.
                        V colour = Pebble(id); // Aggregate albedo.
                        float diameter = 2 * r * 7.35f / Size;
                        // Physical major diameter on conglomerate, m.
                        float contrast = .039f + .961f *
                                         S(.05f, .087f, diameter);
                        // Small-clast contrast relative to the enclosing matrix.
                        int extent = (int)Ceiling(r + 1);
                        // Bounding radius, pixels.
                        for (int j = (int)y - extent; j <= (int)y + extent; j++)
                            // j is a texture row.
                        for (int k = (int)x - extent; k <= (int)x + extent; k++)
                            // k is a texture column.
                        {
                            float dx = k + .5f - x, dy = j + .5f - y;
                            // Offsets, pixels.
                            float u = (dx * ca + dy * sa) / r;
                            float v = (dy * ca - dx * sa) / t;
                            // Rotated ellipse coordinates.
                            float round = Sqrt(u * u + v * v);
                            // Rounded radial coordinate.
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
                                float cup = 1 - S(.19f, .48f, d);
                                // Aperture coverage.
                                Shell[at] = Max(Shell[at], cover * (1 - .62f * cup));
                                Hollow[at] = Max(Hollow[at], cup);
                            }
                            else
                            {
                                float rim = S(.69f, .91f, d) * cover;
                                // Recessed boundary.
                                float depth = missing ? -lift * (1 - .41f * d) :
                                              lift * (1 - .56f * d * d);
                                // Stone or socket displacement, m.
                                Clast[at] = L(Clast[at], tone, cover) - .17f * rim;
                                Mineral[at] = V.Lerp(Mineral[at], colour, cover);
                                Cover[at] = L(Cover[at], missing ? 0 : contrast, cover);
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
                float[] height = new float[n * n]; // Physical displacement, m.
                float scale = Scale(surface); // Physical tile width, m.
                V baseColour; // Base normalized sRGB albedo.
                switch (surface)
                {
                    case Mud: baseColour = RGB(25, 27, 26); break;
                    case Weed: baseColour = RGB(24, 25, 18); break;
                    case Wet: baseColour = RGB(59, 41, 38); break;
                    case Salt: baseColour = RGB(126, 113, 95); break;
                    case Lime: baseColour = RGB(164, 151, 130); break;
                    case Rock: baseColour = RGB(94, 61, 51); break;
                    case Sand: baseColour = RGB(104, 70, 59); break;
                    case Scar: baseColour = RGB(107, 71, 59); break;
                    case Basalt: baseColour = RGB(48, 44, 42); break;
                    case Scree: baseColour = RGB(94, 65, 55); break;
                    case Soil: baseColour = RGB(56, 51, 32); break;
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

                float[] lamina = new float[n]; // Mineral contrast by texel row.
                if (kind == 5 || kind == 6)
                    for (int j = 0; j < n; j++) // j is a sediment tile row.
                        lamina[j] = Lamination((j + .5f) / n, kind == 6);

                for (int j = 0; j < n; j++) // j is a texture row, pixels.
                for (int i = 0; i < n; i++) // i is a texture column, pixels.
                {
                    int q = j * n + i, k = 4 * q; // Texel and channel indices.
                    float u = (i + .5f) / n, v = (j + .5f) / n;
                    // Texel centre, repeats.
                    float chip = Grain.Chip[q], grit = Grain.Sanding[q];
                    float body = Grain.Matrix[q], rain = Grain.Streak[q];
                    float layer = Grain.Layer[q], fibre = Grain.Fibre[q];
                    // Aggregate, matrix, runoff, sediment and fibre fractions.
                    float stone = Grain.Clast[q]; // Embedded pebble tint.
                    float shell = Grain.Shell[q], hole = Grain.Hollow[q];
                    // Barnacle cup and aperture samples.
                    float grain = .43f * chip + .34f * grit + .23f * body;
                    // Composite microstructure.
                    float light = 1 + .25f * (chip - .5f) + .26f * (grit - .5f) +
                                  .17f * (body - .5f); // Microcontrast multiplier.
                    float metal = 0, ao = 1, smooth = .24f; // Mask fractions.
                    float relief = 0; // Surface displacement, m.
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
                            smooth = Min(.445f, .34f + .13f * rain - .09f * chip);
                            ao = .81f + .14f * grain;
                            break;
                        }
                        case 1:
                        {
                            Wrack(u, v, 0, out float first, out float firstBulb,
                                  out float firstTint);
                            Wrack(u, v, 1, out float second, out float secondBulb,
                                  out float secondTint);
                            // Two overlapping strand populations and their bladders.
                            float cover = Max(first, second * .87f);
                            // Dominant blade coverage.
                            float bulb = Max(firstBulb, secondBulb);
                            // Inflated end coverage.
                            float tint = first + firstBulb >= second + secondBulb ?
                                         firstTint : secondTint;
                            // Dominant frond pigment.
                            V blade = tint < .31f ? RGB(59, 53, 28) :
                                      tint < .68f ? RGB(49, 54, 28) :
                                      tint < .93f ? RGB(68, 57, 33) : RGB(89, 75, 35);
                            // Olive, brown and occasional yellow-brown fronds.
                            float thread = .57f * fibre + .29f * rain + .14f * grit;
                            // Fine longitudinal fibres.
                            V gap = RGB(20, 22, 17) * (.79f + .33f * thread);
                            // Shadowed spaces between sprays.
                            colour = V.Lerp(gap, blade * (.73f + .43f * thread), cover);
                            colour = V.Lerp(colour,
                                            RGB(86, 76, 39) * (.77f + .31f * tint), bulb);
                            colour *= .91f + .17f * grit;
                            relief = .0083f * cover + .0061f * bulb +
                                     .0037f * (thread - .5f) + .0017f * (chip - .5f);
                            ao = .49f + .36f * cover + .11f * bulb;
                            smooth = .101f + .113f * rain + .047f * bulb;
                            break;
                        }
                        case 2:
                        case 3:
                        case 4:
                        {
                            bool wet = kind == 2; // Washed rock flag.
                            float growth = S(.43f, .73f, .51f * rain + .49f * body);
                            // Runoff coverage.
                            float deposit = shell * (wet ? .39f : .89f);
                            // Shell wall coverage.
                            float stain = S(.52f, .76f, .68f * rain + .32f * fibre);
                            // Fine green runoff.
                            float seam = S(.59f, .82f, .71f * rain + .29f * fibre);
                            // Wet vertical seams.
                            colour = baseColour * (light + .13f * stone -
                                     .09f * growth + .08f * (layer - .5f));
                            colour = V.Lerp(colour, wet ? RGB(43, 51, 34) :
                                            RGB(77, 58, 48),
                                            stain * (wet ? .53f : kind == 3 ? .65f : .27f));
                            colour = V.Lerp(colour, RGB(186, 173, 145) *
                                            (.78f + .34f * grit), deposit);
                            colour *= (1 - .41f * hole) * (wet ? 1 - .19f * seam : 1);
                            relief = .0031f * (chip - .5f) + .0016f * (grit - .5f) +
                                     Grain.Relief[q] * (wet ? .53f : .56f) +
                                     .0063f * deposit - .0037f * hole -
                                     (wet ? .0021f * seam : 0);
                            ao = .96f - .39f * hole - .14f * (1 - chip);
                            if (wet)
                            {
                                float patch = .63f * Tile(u, v, 4, 5, 5520) +
                                              .37f * Tile(u, v, 9, 8, 5521);
                                // Broken wetness patches, about .6 to 1.4 m.
                                smooth = Min(.445f, .173f + .221f * patch +
                                             .071f * rain + .043f * seam -
                                             .107f * deposit);
                            }
                            else smooth = .19f + .14f * rain - .07f * shell;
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
                            float cover = Grain.Cover[q] * amount *
                                          (1 - (kind == 5 ? .23f : .61f) * lens);
                            // Embedded stone coverage.
                            V matrix = baseColour * (light + .107f * (layer - .5f) -
                                       .083f * damp); // Red cement albedo.
                            matrix = V.Lerp(matrix, RGB(123, 91, 76),
                                            lens * (kind == 6 ? .27f : .21f));
                            V mineral = Grain.Mineral[q] * (.89f + .21f * grit);
                            // Individual clast albedo.
                            float exposure = kind == 5 ? .93f : .61f;
                            // Exposed mineral contrast.
                            colour = V.Lerp(matrix, mineral, exposure * cover);
                            if (kind == 5 && Grain.Cover[q] <= .041f)
                            {
                                float baseLight = .213f * matrix.X +
                                                  .715f * matrix.Y + .072f * matrix.Z;
                                // Matrix luminance approximation, normalized sRGB.
                                float stoneLight = .213f * colour.X +
                                                   .715f * colour.Y + .072f * colour.Z;
                                // Exposed aggregate luminance, normalized sRGB.
                                float limited = Max(.88f * baseLight,
                                                Min(1.12f * baseLight, stoneLight));
                                // Bounded small-clast luminance, normalized sRGB.
                                colour *= limited / Max(.0001f, stoneLight);
                            }
                            colour *= (1 - .53f * pit) *
                                      (1 + lamina[j] * (kind == 5 ? .37f : .79f));
                            relief = .0031f * (chip - .5f) + .0018f * (grit - .5f) +
                                     .0034f * (body - .5f) + .0023f * (layer - .5f) +
                                     amount * Grain.Relief[q] *
                                     (kind == 23 ? 1.39f : kind == 5 ? 1.47f : 1) +
                                     .0047f * lamina[j];
                            ao = .97f - .51f * pit - .13f * Max(0, -stone);
                            smooth = .109f + .089f * grain + .093f * cover + .084f * damp;
                            break;
                        }
                        case 8:
                        {
                            float moss = S(.37f, .73f, .51f * body + .29f * fibre + .2f * chip);
                            // Moss coverage.
                            float grass = S(.43f, .71f, .53f * fibre + .31f * rain +
                                          .16f * layer);
                            // Fine dry grass exposure.
                            V forest = V.Lerp(baseColour, RGB(49, 58, 31), moss);
                            // Original forest-edge and summit soil albedo.
                            forest = V.Lerp(forest, RGB(76, 72, 42), grass * .61f);
                            float village = S(.419f, .487f, v) *
                                            (1 - S(.917f, .983f, v));
                            // Seam-safe village palette occupancy.
                            float brown = 1 - S(.503f, .693f, v);
                            float straw = S(.683f, .893f, v);
                            // Independent exposed-earth and dry-grass weights.
                            V earth = V.Lerp(RGB(63, 46, 34), RGB(79, 61, 43),
                                             .43f * body + .57f * grit);
                            // Muted weathered turf and earth.
                            V dried = V.Lerp(RGB(76, 67, 42), RGB(103, 89, 54),
                                            .49f * fibre + .51f * grass);
                            // Muted straw and dry blades.
                            V turf = V.Lerp(forest, earth, brown);
                            // Living and exposed village turf.
                            turf = V.Lerp(turf, dried, straw);
                            colour = V.Lerp(forest, turf, village);
                            colour *= .73f + .47f * grain + .093f * layer;
                            relief = .011f * (body - .5f) + .008f * (chip - .5f) +
                                     .004f * (grit - .5f) + .004f * moss +
                                     .003f * grass;
                            ao = .69f + .23f * grain;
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
                        V normal = Unit(new V(dx, dy, dz), Z);
                        // Tangent-space unit normal.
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
