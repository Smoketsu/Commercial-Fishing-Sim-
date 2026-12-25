using System;
using System.Collections.Generic;
using static System.MathF;
using V = System.Numerics.Vector3;
using UV = System.Numerics.Vector2;

namespace Minnow
{
    // Seward small boat harbor. All geometry is in world metres, Y up.
    // Chart coordinates enter through SoundingWater.P. No scene state is used.
    public sealed class SoundingArt
    {
        public const string Lamp = "FFD588"; // Emission, hexadecimal sRGB.

        const string Timber = "SilverFir";       // Weathered walking boards.
        const string Tar = "Creosote";           // Wet structural timber.
        const string Cement = "FloatConcrete";  // Tan aggregate concrete.
        const string Metal = "Aluminium";       // Galvanized and bare metal.
        const string White = "MarineWhite";     // Warm white marine enamel.
        const string Grey = "FogGrey";          // Light grey marine enamel.
        const string Glass = "Wheelhouse";      // Dark reflective glazing.
        const string Black = "Fender";          // Rubber and black equipment.
        const string Red = "Oxblood";           // Dark red marine paint.
        const string Blue = "CanvasBlue";       // Canvas and blue equipment.
        const string Orange = "SalmonBuoy";     // Fluorescent fishing floats.
        const string Yellow = "SafetyYellow";   // Ladder and bollard enamel.
        const string Sheet = "PlantCladding";   // Faded ribbed sheet steel.
        const string Lap = "GreyLap";           // Weathered timber siding.
        const string Slate = "BlueLap";         // Slate blue timber siding.
        const string Roof = "SeamRoof";         // Grey folded steel roofing.
        const string Brown = "BrownRoof";       // Brown painted roofing.
        const string Teal = "HarborTeal";       // Painted shop siding.
        const string Ochre = "HarborOchre";     // Muted orange shop siding.
        const string Stone = "ArmourStone";     // Broken dark grey rock.

        public static readonly string[] Surfaces =
        {
            Timber, Tar, Cement, Metal, White, Grey, Glass, Black,
            Red, Blue, Orange, Yellow, Sheet, Lap, Slate, Roof,
            Brown, Teal, Ochre, Stone
        }; // Registered non-emissive materials, in texture order.

        const string Fixed = "Fixed";           // Shore and seabed mesh group.
        const string Floating = "Floating";     // Water-following mesh group.
        public const float Deck = .65f;                 // Fixed deck elevation, m.
        const float FloatDeck = .5f;             // Floating deck elevation, m.
        const float Bed = -9f;                   // Pier pile termination, m.
        const float Turn = 2f * PI;              // Full rotation, radians.
        const float Cell = 124f;                 // Mesh bucket side, m.
        const int Limit = 230000;                // Complete triangle allowance.
        const int RockReserve = 35500;           // Desired minimum rock triangles.

        static readonly V X = V.UnitX;           // Chart east unit direction.
        static readonly V Y = V.UnitY;           // Vertical unit direction.
        static readonly V Z = V.UnitZ;           // Chart north unit direction.

        public sealed class Piece
        {
            public string Surface;               // Material key.
            public string Group;                 // Fixed or Floating.
            public List<V> Points = new List<V>(); // World triangle corners, m.
            public List<V> Normals = new List<V>(); // Unit shading normals.
            public List<UV> Uv = new List<UV>(); // Texture coordinates, repeats.
            internal V Low, High;                // World bounds, m.
        }

        public readonly List<Piece> Pieces = new List<Piece>(); // Mesh streams.

        readonly Dictionary<(string, string, int, int), Piece> buckets =
            new Dictionary<(string, string, int, int), Piece>(); // Active streams.

        string group = Fixed;                     // Current mesh ownership.
        int triangles;                            // Emitted triangle count.
        bool hidden;                              // Triangles are counted but not kept, where a detailed model stands.

        // e,n are chart coordinates, m.
        static V P(float e, float n) => SoundingWater.P(e, n);

        // p is a world point, m. Result is its horizontal projection, m.
        static V Flat(V p) => new V(p.X, 0, p.Z);

        // a is a direction. fallback is the unit direction for zero length.
        static V Unit(V a, V fallback)
        {
            float q = a.LengthSquared(); // Squared magnitude.
            return q > 1e-12f ? a / Sqrt(q) : fallback;
        }

        // d is a horizontal direction. Result points to its chart left.
        static V Left(V d) => V.Cross(d, Y);

        // x is an unrestricted scalar. Result is a fraction.
        static float Sat(float x) => Max(0, Min(1, x));

        // a,b are values in matching units. t is the interpolation fraction.
        static float Mix(float a, float b, float t) => a + (b - a) * t;

        // a,b,x share units. Result is a smooth transition fraction.
        static float Smooth(float a, float b, float x)
        {
            float t = Sat((x - a) / (b - a)); // Normalized interval coordinate.
            return t * t * (3 - 2 * t);
        }

        // x is a phase in cycles.
        static float Frac(float x) => x - Floor(x);

        // a,b are deterministic integer sample addresses.
        static float H(int a, int b)
        {
            unchecked
            {
                uint h = (uint)a * 0x9E3779B9u +
                         (uint)b * 0x85EBCA77u + 0xD1B54A35u; // Seed bits.
                h ^= h >> 16;
                h *= 0x7FEB352Du;
                h ^= h >> 15;
                h *= 0x846CA68Bu;
                h ^= h >> 16;
                return (h & 0x00FFFFFFu) / 16777216f;
            }
        }

        // a,b are integer sample addresses. Result ranges from -1 to 1.
        static float R(int a, int b) => H(a, b) * 2 - 1;

        // a is a horizontal angle, radians.
        static V Rad(float a) => X * Cos(a) + Z * Sin(a);

        // a,b are horizontal vectors, m. Result is signed area, square m.
        static float Cross2(V a, V b) => a.X * b.Z - a.Z * b.X;

        // a,b,c are horizontal positions, m. Result is double area, square m.
        static float Orient(V a, V b, V c) => Cross2(b - a, c - a);

        // s is a material identifier. Result is texture width, m.
        static float Scale(string s)
        {
            switch (s)
            {
                case Timber: return 3.84f;
                case Tar: return 2.7f;
                case Cement: return 4.8f;
                case Stone: return 5.7f;
                case Sheet: return 4.32f;
                case Lap:
                case Slate:
                case Teal:
                case Ochre: return 3.2f;
                case Roof:
                case Brown: return 4.2f;
                case Black: return 1.32f;
                case Glass: return 2.8f;
                default: return 2.4f;
            }
        }

        // s is a material. a,b,c are world triangle vertices, m.
        Piece Stream(string s, V a, V b, V c)
        {
            V centre = (a + b + c) / 3; // World centroid, m.
            int i = (int)Floor(centre.X / Cell); // East bucket index.
            int j = (int)Floor(centre.Z / Cell); // North bucket index.
            var key = (group, s, i, j); // Spatial material key.
            V lo = V.Min(a, V.Min(b, c)); // Triangle minimum, m.
            V hi = V.Max(a, V.Max(b, c)); // Triangle maximum, m.
            Piece piece; // Selected mesh stream.

            if (buckets.TryGetValue(key, out piece))
            {
                V nextLow = V.Min(lo, piece.Low); // Proposed lower bound, m.
                V nextHigh = V.Max(hi, piece.High); // Proposed upper bound, m.
                if ((nextHigh - nextLow).LengthSquared() < 299f * 299f)
                {
                    piece.Low = nextLow;
                    piece.High = nextHigh;
                    return piece;
                }
            }

            piece = new Piece
            {
                Surface = s,
                Group = group,
                Low = lo,
                High = hi
            };
            buckets[key] = piece;
            Pieces.Add(piece);
            return piece;
        }

        // p is a position, m. n is a projection direction. s is a material.
        static UV Project(V p, V n, string s)
        {
            float a = Abs(n.X), b = Abs(n.Y), c = Abs(n.Z); // Axis weights.
            float k = Scale(s); // Repeat width, m.
            if (b >= Max(a, c))
                return new UV(p.X, p.Z) / k;
            return new UV(a > c ? p.Z : p.X, p.Y) / k;
        }

        // mesh is a destination. p is a position, m. normal and face are
        // shading and geometric directions. uv is a texture position, repeats.
        static void Vertex(Piece mesh, V p, V normal, V face, UV uv)
        {
            V n = Unit(normal, face); // Proposed unit shading normal.
            mesh.Points.Add(p);
            mesh.Normals.Add(V.Dot(n, face) > .22f ? n : face);
            mesh.Uv.Add(uv);
        }

        // s is a material. a,b,c are world corners, m. outward selects winding.
        // ua,ub,uc are repeats. na,nb,nc are optional shading directions.
        void T(string s, V a, V b, V c, V outward,
               UV ua, UV ub, UV uc,
               V na = default, V nb = default, V nc = default)
        {
            float ab = V.DistanceSquared(a, b), bc = V.DistanceSquared(b, c), ca = V.DistanceSquared(c, a);
            // ab,bc,ca are squared edge lengths, square m.
            if (Max(ab, Max(bc, ca)) > 22500)
            {
                if (bc > ab && bc >= ca) { T(s, b, c, a, outward, ub, uc, ua, nb, nc, na); return; }
                if (ca > ab) { T(s, c, a, b, outward, uc, ua, ub, nc, na, nb); return; }
                V m = (a + b) * .5f, nm = na + nb; // Middle of the longest edge, m, and its shading normal.
                UV um = (ua + ub) * .5f; // Texture position there, repeats.
                T(s, a, m, c, outward, ua, um, uc, na, nm, nc);
                T(s, m, b, c, outward, um, ub, uc, nm, nb, nc);
                return;
            }
            V cross = V.Cross(b - a, c - a); // Double area vector, square m.
            float length = cross.LengthSquared(); // Squared double area, m^4.
            if (length < 1e-13f) return;
            if (hidden) { triangles++; return; }

            if (V.Dot(cross, outward) < 0)
            {
                (b, c) = (c, b);
                (ub, uc) = (uc, ub);
                (nb, nc) = (nc, nb);
                cross = -cross;
            }

            V face = cross / Sqrt(length); // Visible geometric unit normal.
            Piece mesh = Stream(s, a, b, c); // Destination mesh.
            Vertex(mesh, a, na, face, ua);
            Vertex(mesh, b, nb, face, ub);
            Vertex(mesh, c, nc, face, uc);
            triangles++;
        }

        // s is a material. a,b,c are positions, m. f faces open space.
        void Tri(string s, V a, V b, V c, V f)
        {
            V n = Unit(V.Cross(b - a, c - a), Y); // Projection direction.
            T(s, a, b, c, f, Project(a, n, s), Project(b, n, s),
              Project(c, n, s));
        }

        // s is a material. a,b,c,d are perimeter corners, m. f faces out.
        void Q(string s, V a, V b, V c, V d, V f)
        {
            V n = Unit(V.Cross(b - a, d - a), f); // Projection direction.
            UV u = Project(a, n, s), v = Project(b, n, s); // Near UVs, repeats.
            UV w = Project(c, n, s), z = Project(d, n, s); // Far UVs, repeats.
            T(s, a, b, c, f, u, v, w);
            T(s, a, c, d, f, u, w, z);
        }

        // s is a material. a,b,c,d are perimeter corners, m. f faces out.
        // u0,u1,v0,v1 are repeat limits. l,r are optional edge normals.
        void Face(string s, V a, V b, V c, V d, V f,
                  float u0, float u1, float v0, float v1,
                  V l = default, V r = default)
        {
            UV p = new UV(u0, v0), q = new UV(u1, v0); // Lower UVs, repeats.
            UV t = new UV(u1, v1), w = new UV(u0, v1); // Upper UVs, repeats.
            T(s, a, b, c, f, p, q, t, l, r, r);
            T(s, a, c, d, f, p, t, w, l, r, l);
        }

        // s is a material. o is a centre, m. a,b are half-axes, m. f faces out.
        void Panel(string s, V o, V a, V b, V f)
        {
            float k = Scale(s); // Repeat width, m.
            float u = .073f * o.X + .039f * o.Z; // U origin, repeats.
            float v = .061f * o.Z + .119f * o.Y; // V origin, repeats.
            Face(s, o - a - b, o + a - b, o + a + b, o - a + b, f,
                 u, u + 2 * a.Length() / k, v, v + 2 * b.Length() / k);
        }

        // s is a material. o is a centre, m. a,b,c are half-axes, m.
        void Solid(string s, V o, V a, V b, V c)
        {
            Panel(s, o + a, c, b, a);
            Panel(s, o - a, c, b, -a);
            Panel(s, o + b, a, c, b);
            Panel(s, o - b, a, c, -b);
            Panel(s, o + c, a, b, c);
            Panel(s, o - c, a, b, -c);
        }

        // s is a material. o is a centre, m. w,h,d are full dimensions, m.
        void Box(string s, V o, float w, float h, float d) =>
            Solid(s, o, X * (.5f * w), Y * (.5f * h), Z * (.5f * d));

        // s is a material. a,b are end centres, m. w,h are section sizes, m.
        void Beam(string s, V a, V b, float w, float h)
        {
            V d = Unit(b - a, Y); // Beam direction.
            V u = Unit(V.Cross(d, Abs(d.Y) > .95f ? Z : Y), X); // Section axis.
            V v = V.Cross(d, u); // Other section axis.
            Solid(s, (a + b) * .5f, (b - a) * .5f, u * (w * .5f),
                  v * (h * .5f));
        }

        // s is a material. a,b are end centres, m. r is outside radius, m.
        // sides is the radial segment count. caps closes the end faces.
        void Rod(string s, V a, V b, float r, int sides = 3, bool caps = false)
        {
            V axis = Unit(b - a, Y); // Rod direction.
            V u = Unit(V.Cross(axis, Abs(axis.Y) > .93f ? Z : Y), X); // Radial axis.
            V v = V.Cross(axis, u); // Second radial axis.
            float k = Scale(s); // Repeat width, m.
            float h = V.Distance(a, b) / k; // Length, repeats.

            for (int i = 0; i < sides; i++) // i is a radial sector.
            {
                float l = Turn * i / sides; // First angle, radians.
                float t = Turn * ((i + 1) % sides) / sides; // Next angle, radians.
                V p = u * Cos(l) + v * Sin(l); // First radial normal.
                V q = u * Cos(t) + v * Sin(t); // Next radial normal.
                Face(s, a + p * r, a + q * r, b + q * r, b + p * r,
                     p + q, Turn * r * i / (sides * k),
                     Turn * r * (i + 1) / (sides * k), 0, h, p, q);
                if (caps && i > 0 && i < sides - 1)
                {
                    Tri(s, a + u * r, a + p * r, a + q * r, -axis);
                    Tri(s, b + u * r, b + p * r, b + q * r, axis);
                }
            }
        }

        // s is a material. p is the base, m. r,t are foot and head radii, m.
        // h is height, m. n is the number of radial sectors.
        void Drum(string s, V p, float r, float t, float h, int n)
        {
            float k = Scale(s); // Material repeat, m.
            float slope = (r - t) / Max(.0001f, h); // Side gradient, m/m.

            for (int i = 0; i < n; i++) // i is a radial sector.
            {
                V a = Rad(Turn * i / n); // First radial unit vector.
                V b = Rad(Turn * ((i + 1) % n) / n); // Second radial unit vector.
                V c = p + a * r, d = p + b * r; // Bottom edge, m.
                V e = p + Y * h + b * t, f = p + Y * h + a * t; // Top edge, m.
                Face(s, c, d, e, f, a + b,
                     Turn * r * i / (n * k), Turn * r * (i + 1) / (n * k),
                     p.Y / k, (p.Y + h) / k, a + Y * slope, b + Y * slope);
                if (i > 0 && i < n - 1)
                {
                    Tri(s, p + X * r, c, d, -Y);
                    if (t > .0001f)
                        Tri(s, p + Y * h + X * t, f, e, Y);
                }
            }
        }

        // s is a material. p is a centre, m. u,v are orthogonal unit axes.
        // radius and wire are radii, m. count is the number of segments.
        void Ring(string s, V p, V u, V v, float radius, float wire, int count)
        {
            V axis = Unit(V.Cross(u, v), Y); // Ring normal.
            for (int i = 0; i < count; i++) // i is a ring sector.
            {
                float a = Turn * i / count; // Starting angle, radians.
                float b = Turn * ((i + 1) % count) / count; // End angle, radians.
                V l = u * Cos(a) + v * Sin(a); // Starting radial direction.
                V r = u * Cos(b) + v * Sin(b); // Ending radial direction.

                for (int j = 0; j < 4; j++) // j is a tube quadrant.
                {
                    float c = Turn * j / 4, d = Turn * ((j + 1) % 4) / 4; // Radians.
                    V n0 = l * Cos(c) + axis * Sin(c); // First tube normal.
                    V n1 = r * Cos(c) + axis * Sin(c); // Second tube normal.
                    V n2 = r * Cos(d) + axis * Sin(d); // Third tube normal.
                    V n3 = l * Cos(d) + axis * Sin(d); // Fourth tube normal.
                    Q(s, p + l * radius + n0 * wire, p + r * radius + n1 * wire,
                      p + r * radius + n2 * wire, p + l * radius + n3 * wire,
                      n0 + n1 + n2 + n3);
                }
            }
        }

        // p is a centre, m. r is horizontal radius, m. n is the sector count.
        // s is the buoy paint. neck selects a dark attachment fitting.
        void Buoy(V p, float r, int n, string s, bool neck)
        {
            for (int i = 0; i < n; i++) // i is a radial sector.
            {
                V a = Rad(Turn * i / n), b = Rad(Turn * ((i + 1) % n) / n); // Radii.
                V l = p + a * r, q = p + b * r; // Equator corners, m.
                V u = p + Y * (r * 1.13f), d = p - Y * (r * .96f); // Poles, m.
                T(s, l, q, u, a + b + Y, new UV(0, .5f), new UV(.18f, .5f),
                  new UV(.09f, 1), a, b, Y);
                T(s, l, d, q, a + b - Y, new UV(0, .5f), new UV(.09f, 0),
                  new UV(.18f, .5f), a, -Y, b);
            }
            if (neck)
                Drum(Black, p + Y * (.84f * r), r * .23f, r * .16f, r * .41f, 5);
        }

        // Polygon support. Winding is determined independently for every map ring.

        // poly is a horizontal polygon, m. Result is signed double area, square m.
        static float Area(V[] poly)
        {
            float area = 0; // Accumulated double area, square m.
            for (int i = 0; i < poly.Length; i++) // i is an edge start.
                area += Cross2(poly[i], poly[(i + 1) % poly.Length]);
            return area;
        }

        // poly is a simple horizontal ring, m. height is its elevation, m.
        // s is a material. f is the desired face normal.
        void Polygon(V[] poly, float height, string s, V f)
        {
            int n = poly.Length; // Vertex count.
            if (n < 3) return;
            float sign = Area(poly) >= 0 ? 1 : -1; // Orientation sign.
            List<int> ids = new List<int>(n); // Remaining perimeter indices.
            for (int i = 0; i < n; i++) ids.Add(i); // i is a source index.
            int guard = n * n; // Maximum ear search passes.

            while (ids.Count > 2 && guard-- > 0)
            {
                bool cut = false; // Ear found on this pass.
                for (int i = 0; i < ids.Count; i++) // i is a possible ear tip.
                {
                    int l = ids[(i + ids.Count - 1) % ids.Count]; // Previous index.
                    int m = ids[i]; // Tip index.
                    int r = ids[(i + 1) % ids.Count]; // Following index.
                    V a = poly[l], b = poly[m], c = poly[r]; // Ear triangle, m.
                    float turn = sign * Orient(a, b, c); // Double area, square m.
                    if (turn < -.00001f) continue;
                    if (Abs(turn) <= .00001f)
                    {
                        ids.RemoveAt(i);
                        cut = true;
                        break;
                    }

                    bool blocked = false; // Another perimeter point lies in the ear.
                    for (int j = 0; j < ids.Count; j++) // j is a test vertex.
                    {
                        int index = ids[j]; // Original polygon index.
                        if (index == l || index == m || index == r) continue;
                        V p = poly[index]; // Test location, m.
                        if (sign * Orient(a, b, p) >= -.00001f &&
                            sign * Orient(b, c, p) >= -.00001f &&
                            sign * Orient(c, a, p) >= -.00001f)
                        {
                            blocked = true;
                            break;
                        }
                    }

                    if (blocked) continue;
                    Tri(s, a + Y * height, b + Y * height, c + Y * height, f);
                    ids.RemoveAt(i);
                    cut = true;
                    break;
                }
                if (!cut) break;
            }
        }

        // p is a point, m. a,b are segment ends, m. Result is distance, m.
        static float EdgeDistance(V p, V a, V b)
        {
            V d = b - a; // Segment displacement, m.
            float t = Sat(V.Dot(p - a, d) / Max(.000001f, d.LengthSquared()));
            // t is the nearest segment fraction.
            return V.Distance(p, a + d * t);
        }

        // a,b and c,d are horizontal segment endpoints, m.
        static bool Intersect(V a, V b, V c, V d)
        {
            float p = Orient(a, b, c), q = Orient(a, b, d); // Signed areas, square m.
            float r = Orient(c, d, a), t = Orient(c, d, b); // Signed areas, square m.
            return ((p > 0 && q < 0) || (p < 0 && q > 0)) &&
                   ((r > 0 && t < 0) || (r < 0 && t > 0));
        }

        // A horizontal oriented rectangle used for conservative clearance tests.
        readonly struct Lot
        {
            internal readonly V O; // Horizontal centre, m.
            internal readonly V D; // Longitudinal unit axis.
            internal readonly V S; // Transverse unit axis.
            internal readonly float A; // Longitudinal half-length, m.
            internal readonly float B; // Transverse half-width, m.
            internal readonly float Reach; // Circumscribed radius, m.

            // o is the centre, m. d is the longitudinal axis.
            // length and width are full dimensions, m.
            internal Lot(V o, V d, float length, float width)
            {
                O = Flat(o);
                D = Unit(Flat(d), X);
                S = Left(D);
                A = length * .5f;
                B = width * .5f;
                Reach = Sqrt(A * A + B * B);
            }

            // i is a perimeter corner index.
            internal V Corner(int i)
            {
                float a = i == 0 || i == 3 ? -A : A; // Longitudinal offset, m.
                float b = i < 2 ? -B : B; // Transverse offset, m.
                return O + D * a + S * b;
            }

            // p is a horizontal point, m. margin is an additional allowance, m.
            internal bool Contains(V p, float margin)
            {
                V e = Flat(p) - O; // Centre displacement, m.
                return Abs(V.Dot(e, D)) <= A + margin &&
                       Abs(V.Dot(e, S)) <= B + margin;
            }

            // p is a point, m. Result is external distance, m.
            internal float Gap(V p)
            {
                V e = Flat(p) - O; // Centre displacement, m.
                float x = Max(0, Abs(V.Dot(e, D)) - A); // Longitudinal gap, m.
                float z = Max(0, Abs(V.Dot(e, S)) - B); // Transverse gap, m.
                return Sqrt(x * x + z * z);
            }

            // axis is a separating unit direction.
            float Radius(V axis) => A * Abs(V.Dot(D, axis)) +
                                    B * Abs(V.Dot(S, axis));

            // other is another footprint. margin is separation, m.
            internal bool Hits(Lot other, float margin)
            {
                V e = other.O - O; // Centre displacement, m.
                float r = Reach + other.Reach + margin; // Broad-phase radius, m.
                if (e.LengthSquared() > r * r) return false;
                if (Abs(V.Dot(e, D)) >= A + other.Radius(D) + margin) return false;
                if (Abs(V.Dot(e, S)) >= B + other.Radius(S) + margin) return false;
                if (Abs(V.Dot(e, other.D)) >= other.A + Radius(other.D) + margin)
                    return false;
                if (Abs(V.Dot(e, other.S)) >= other.B + Radius(other.S) + margin)
                    return false;
                return true;
            }
        }

        sealed class Run
        {
            internal string Name; // Chart float name.
            internal V A, B; // Centreline endpoints, m.
            internal V D, S; // Along and across unit axes.
            internal float Length; // Run length, m.
            internal SoundingPlan.Tied Tied; // Mooring arrangement.
            internal int Id; // Stable source index.
            internal bool Concrete; // Modern concrete deck flag.
            internal Lot Bounds; // Occupied centreline rectangle.
        }

        readonly List<Run> runs = new List<Run>(); // Consolidated float runs.
        readonly List<Lot> bridges = new List<Lot>(); // Ramp footprints.
        readonly List<Lot> buildings = new List<Lot>(); // Building footprints.
        readonly List<Lot> fingers = new List<Lot>(); // Accepted finger floats.
        readonly List<Lot> vessels = new List<Lot>(); // Accepted vessel envelopes.
        readonly List<Lot> posts = new List<Lot>(); // Piles and collar envelopes.

        readonly Lot berth = new Lot(P(227, 300), X, 26, 60);
        // Protected player berth footprint, m.

        // a,b are endpoints, m. w is a charted walk or ramp.
        static bool SameSegment(V a, V b, SoundingPlan.Walk w)
        {
            return (V.DistanceSquared(a, w.A) < .01f &&
                    V.DistanceSquared(b, w.B) < .01f) ||
                   (V.DistanceSquared(a, w.B) < .01f &&
                    V.DistanceSquared(b, w.A) < .01f);
        }

        // w is a charted walk. Result indicates a repeated ramp surface.
        static bool RepeatedRamp(SoundingPlan.Walk w)
        {
            foreach (SoundingPlan.Walk ramp in SoundingPlan.Ramps)
                // ramp is an original bridge segment.
                if (SameSegment(w.A, w.B, ramp)) return true;
            return false;
        }

        // lot is an occupied rectangle. poly is a chart outline, m.
        // gap is desired clearance, m.
        static bool Touches(Lot lot, V[] poly, float gap)
        {
            if (BellWater.Gap(lot.O, poly) < gap) return true;
            for (int i = 0; i < 4; i++) // i is a rectangle corner.
                if (BellWater.Gap(lot.Corner(i), poly) < gap) return true;

            for (int i = 0; i < poly.Length; i++) // i is a chart edge.
            {
                V a = poly[i], b = poly[(i + 1) % poly.Length]; // Edge, m.
                if (lot.Contains(a, gap)) return true;
                if (EdgeDistance(lot.O, a, b) > lot.Reach + gap) continue;

                for (int j = 0; j < 4; j++) // j is a footprint edge.
                {
                    V c = lot.Corner(j), d = lot.Corner((j + 1) % 4); // Edge, m.
                    if (Intersect(a, b, c, d) ||
                        EdgeDistance(a, c, d) < gap ||
                        EdgeDistance(c, a, b) < gap)
                        return true;
                }
            }
            return false;
        }

        // p is a horizontal point, m. allowance is permitted overhang, m.
        static bool InFloatWater(V p, float allowance)
        {
            foreach (V[] poly in SoundingWater.Floats)
                // poly is a charted float and mooring envelope, m.
                if (BellWater.Gap(p, poly) <= allowance) return true;
            return false;
        }

        // lot is a vessel or finger envelope. parent is its own float.
        // fish allows the specified fishing dock berths outside Floats.
        bool Available(Lot lot, Run parent, bool fish)
        {
            if (lot.Hits(berth, .025f)) return false;

            if (!fish)
            {
                if (!InFloatWater(lot.O, 1.42f)) return false;
                for (int i = 0; i < 4; i++) // i is a footprint side.
                {
                    V a = lot.Corner(i), b = lot.Corner((i + 1) % 4); // Edge, m.
                    if (!InFloatWater(a, 1.42f) ||
                        !InFloatWater((a + b) * .5f, 1.42f))
                        return false;
                }
            }

            foreach (V[] land in SoundingWater.Land)
                // land is a high-water shoreline, m.
                if (Touches(lot, land, .07f)) return false;

            foreach (V[] dock in SoundingWater.Docks)
                // dock is a pier footprint, m.
                if (Touches(lot, dock, .11f)) return false;

            foreach (SoundingWater.Mark mark in SoundingWater.Piles)
                // mark is a charted pile cluster.
                if (lot.Gap(mark.Point) < mark.Radius + .12f) return false;

            foreach (Run run in runs)
                // run is a different floating walkway.
                if (run != parent && lot.Hits(run.Bounds, .09f)) return false;

            foreach (Lot ramp in bridges)
                // ramp is a fixed gangway.
                if (lot.Hits(ramp, .12f)) return false;

            foreach (Lot house in buildings)
                // house is an occupied building envelope.
                if (lot.Hits(house, .13f)) return false;

            foreach (Lot finger in fingers)
                // finger is an accepted finger float.
                if (lot.Hits(finger, .09f)) return false;

            foreach (Lot post in posts)
                // post is a pile and its collar.
                if (lot.Hits(post, .08f)) return false;

            foreach (Lot boat in vessels)
                // boat is a previously accepted hull envelope.
                if (lot.Hits(boat, .19f)) return false;

            return true;
        }

        // Assemble the map once. Consecutive nearly collinear mooring segments
        // share their slip spacing. Corners and changes of use remain separate.
        void Prepare()
        {
            for (int i = 0; i < SoundingPlan.Walks.Length; i++)
                // i is a walk source index.
            {
                SoundingPlan.Walk w = SoundingPlan.Walks[i]; // Original centreline.
                if (RepeatedRamp(w)) continue;

                V a = w.A, b = w.B; // Proposed run endpoints, m.
                int first = i; // Stable first source index.
                V d = Unit(b - a, X); // Initial run direction.

                if (w.Boats == SoundingPlan.Tied.Across)
                {
                    while (i + 1 < SoundingPlan.Walks.Length)
                    {
                        SoundingPlan.Walk next = SoundingPlan.Walks[i + 1];
                        // next is the candidate continuation.
                        if (next.Name != w.Name || next.Boats != w.Boats ||
                            V.DistanceSquared(b, next.A) > .01f ||
                            V.Dot(d, Unit(next.B - next.A, X)) < .9997f)
                            break;
                        b = next.B;
                        i++;
                    }
                }

                if (V.Distance(a, P(261.6f, 484.7f)) < .1f) a += d * .5f; // Clear of the small dock at its start.
                float length = V.Distance(a, b); // Total run length, m.
                if (length < .05f) continue;
                d = (b - a) / length;
                Run run = new Run
                {
                    Name = w.Name,
                    A = a,
                    B = b,
                    D = d,
                    S = Left(d),
                    Length = length,
                    Id = first,
                    Concrete = w.Name == "G Float" || w.Name == "Z Float",
                    Tied = w.Boats,
                    Bounds = new Lot((a + b) * .5f, d, length, 2.8f)
                }; // Completed working centreline.
                runs.Add(run);
            }

            foreach (SoundingPlan.Walk ramp in SoundingPlan.Ramps)
            {
                // ramp is a charted bridge segment.
                bridges.Add(new Lot((ramp.A + ramp.B) * .5f, ramp.B - ramp.A,
                                    V.Distance(ramp.A, ramp.B), 1.65f));
            }

            foreach (SoundingPlan.House house in SoundingPlan.Houses)
            {
                // house is a source building rectangle.
                if (!NearWater(house)) continue;
                V o = (house.A + house.B + house.C + house.D) * .25f;
                // o is the footprint centre, m.
                buildings.Add(new Lot(o, house.B - house.A,
                                      V.Distance(house.A, house.B),
                                      V.Distance(house.B, house.C)));
            }
        }

        // Fixed industrial wharves.

        // p is a piling axis at sea level, m. r is radius, m.
        // top is the pile head elevation, m. n is radial segment count.
        void PierPile(V p, float r, float top, int n)
        {
            Rod(Tar, p + Y * Bed, p + Y * top, r, n, false);
        }

        // p is the bollard foot, m. s is the finish. small selects a cleat.
        void Bollard(V p, string s, bool small)
        {
            if (small)
            {
                Box(s, p + Y * .036f, .46f, .072f, .2f);
                Box(s, p + Y * .126f, .18f, .16f, .105f);
                Box(s, p + Y * .228f, .55f, .085f, .11f);
                return;
            }

            Box(s, p + Y * .045f, .57f, .09f, .51f);
            Drum(s, p + Y * .09f, .155f, .14f, .33f, 7);
            Drum(s, p + Y * .42f, .207f, .207f, .068f, 7);
        }

        // p is an edge point, m. d is the edge tangent and f points into water.
        // level is deck elevation, m. yellow selects a floating ladder.
        void Ladder(V p, V d, V f, float level, bool yellow)
        {
            string s = yellow ? Yellow : Metal; // Ladder material.
            float offset = yellow ? .17f : .145f; // Distance from face, m.
            float high = yellow ? .64f : .015f; // Handhold above deck, m.

            for (int i = -1; i <= 1; i += 2) // i is the rail side sign.
            {
                V a = p + d * (.26f * i) + f * offset; // Rail axis, m.
                Rod(s, a - Y * 1.85f, a + Y * (level + high), .032f, 4);
                if (yellow)
                {
                    V b = a + Y * (level + high); // Outboard handhold, m.
                    V c = b - f * .15f + Y * .115f; // Crown, m.
                    V e = b - f * .31f; // Inner handhold, m.
                    Rod(s, b, c, .036f);
                    Rod(s, c, e, .036f);
                    Rod(s, e, e - Y * high, .036f);
                }
                else
                {
                    Rod(s, a + Y * .38f, a + Y * .38f - f * offset, .035f);
                    Rod(s, a - Y * .82f, a - Y * .82f - f * offset, .035f);
                }
            }

            for (int j = 0; j < 7; j++) // j is the rung index.
            {
                V c = p + f * offset + Y * (level - .19f - .31f * j);
                // c is the rung centre, m.
                Rod(s, c - d * .26f, c + d * .26f, .027f, 3);
            }
        }

        // p is a deck point, m. d is the lamp bar direction.
        void YardLamp(V p, V d)
        {
            V s = Left(d); // Fixture transverse direction.
            MarineRod(Black, p, p + Y * 7.23f, .082f, 6);
            Drum(Black, p, .175f, .145f, .32f, 6);
            Beam(Black, p + Y * 7.16f - d * .94f,
                 p + Y * 7.16f + d * .94f, .11f, .12f);

            for (int i = -1; i <= 1; i += 2) // i is a lamp side.
            {
                V q = p + Y * 7.08f + d * (.71f * i); // Fixture centre, m.
                Solid(Black, q, d * .26f, Y * .11f, s * .18f);
                Panel(Lamp, q - Y * .114f, d * .207f, s * .137f, -Y);
            }
        }

        const int FishGearLimit = 9000; // Fish dock equipment triangle allowance.
        int gearEnd; // Exclusive equipment triangle counter.

        // cost is the maximum triangle cost of a complete optional assembly.
        bool GearRoom(int cost) => triangles + cost <= gearEnd;

        // angle is a small horizontal rotation, radians.
        static V YardAxis(float angle) => X * Cos(angle) + Z * Sin(angle);

        // p is a tote base, m. d is its longitudinal unit axis.
        // s is the plastic finish. mode selects stacked, lidded, ice or empty.
        // rich enables molded ribs and carrying recesses.
        void FishTote(V p, V d, string s, int mode, bool rich)
        {
            V f = Left(d); // Across-tote direction.
            V u = d * .541f, v = f * .441f; // Lower half-spans, m.
            V a = d * .582f, c = f * .477f; // Upper half-spans, m.
            V bottom = p + Y * .054f, top = p + Y * .664f;
            // bottom,top are the body ring levels, m.

            for (int side = -1; side <= 1; side += 2) // side is a tote side.
            {
                Q(s, bottom - u + v * side, bottom + u + v * side,
                  top + a + c * side, top - a + c * side, f * side);
                Q(s, bottom + u * side - v, bottom + u * side + v,
                  top + a * side + c, top + a * side - c, d * side);
            }

            V rim = top + Y * .061f; // Upper lip plane, m.
            V outerD = d * .602f, outerF = f * .498f;
            // outerD,outerF are the rim outer half-spans, m.
            for (int side = -1; side <= 1; side += 2)
                // side is an exposed rim face.
            {
                Q(s, top - outerD + outerF * side,
                  top + outerD + outerF * side,
                  rim + outerD + outerF * side,
                  rim - outerD + outerF * side, f * side);
                Q(s, top + outerD * side - outerF,
                  top + outerD * side + outerF,
                  rim + outerD * side + outerF,
                  rim + outerD * side - outerF, d * side);
            }

            if (mode == 0 || mode == 1)
            {
                Panel(s, rim, outerD, outerF, Y);
                if (mode == 1)
                    Panel(Grey, rim + Y * .008f, d * .517f, f * .419f, Y);
            }
            else
            {
                V innerD = d * .522f, innerF = f * .412f;
                // innerD,innerF are the clear opening half-spans, m.
                float depth = mode == 2 ? .073f : .414f;
                // depth is fill surface distance below the rim, m.
                V fill = rim - Y * depth; // Ice or empty interior base, m.

                for (int side = -1; side <= 1; side += 2)
                    // side is an upper lip and inner face.
                {
                    Q(s, rim - outerD + outerF * side,
                      rim + outerD + outerF * side,
                      rim + innerD + innerF * side,
                      rim - innerD + innerF * side, Y);
                    Q(s, rim + outerD * side - outerF,
                      rim + outerD * side + outerF,
                      rim + innerD * side + innerF,
                      rim + innerD * side - innerF, Y);
                    Q(s, rim - innerD + innerF * side,
                      rim + innerD + innerF * side,
                      fill + innerD + innerF * side,
                      fill - innerD + innerF * side, -f * side);
                    Q(s, rim + innerD * side - innerF,
                      rim + innerD * side + innerF,
                      fill + innerD * side + innerF,
                      fill + innerD * side - innerF, -d * side);
                }

                if (mode == 2)
                {
                    V peak = fill + Y * .117f + d * .092f - f * .039f;
                    // peak is the irregular crown of the ice, m.
                    Tri(White, fill - innerD - innerF, fill + innerD - innerF,
                        peak, Y);
                    Tri(White, fill + innerD - innerF, fill + innerD + innerF,
                        peak, Y);
                    Tri(White, fill + innerD + innerF, fill - innerD + innerF,
                        peak, Y);
                    Tri(White, fill - innerD + innerF, fill - innerD - innerF,
                        peak, Y);
                }
                else
                    Panel(Black, fill, innerD, innerF, Y);
            }

            if (rich)
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a molded carrying face.
                {
                    V q = p + f * (side * .474f) + Y * .559f;
                    // q is the handle recess centre, m.
                    Panel(Black, q, d * .132f, Y * .036f, f * side);
                    for (int j = -1; j <= 1; j += 2)
                        // j is a vertical molded corner rib.
                    {
                        V l = bottom + d * (j * .468f) + f * (side * .447f);
                        V r = top + d * (j * .511f) + f * (side * .484f);
                        // l,r are the rib endpoints, m.
                        MarineStrip(s, l, r, d * .024f, f * side);
                    }
                }
            }
        }

        // p is a tote foot, m. s is the body finish. lid selects a covered tote.
        void Tote(V p, string s, bool lid)
        {
            FishTote(p, X, s, lid ? 1 : 2, true);
        }

        // e,n are the first tote base chart coordinates, m.
        // columns,rows are the group dimensions in tote positions.
        // seed is the arrangement address. angle is the main rotation, radians.
        void ToteGroup(float e, float n, int columns, int rows, int seed, float angle)
        {
            V d = YardAxis(angle), f = Left(d); // Group unit axes.
            V origin = P(e, n) + Y * Deck; // First tote base, m.

            for (int row = 0; row < rows; row++) // row is a transverse row.
            for (int col = 0; col < columns; col++) // col is a longitudinal column.
            {
                int id = seed + row * 37 + col * 13; // Stack variation address.
                int stack = 1 + (int)(H(id, 811) * 3); // Stack height in totes.
                if ((col + row) % 4 == 0) stack = 2;
                if (col == columns - 1 && rows > 1) stack = 3;

                V p = origin + d * (col * 1.327f + .026f * R(id, 812)) +
                      f * (row * 1.144f + .029f * R(id, 813));
                // p is the subtly irregular stack base, m.
                V axis = YardAxis(angle + .028f * R(id, 814));
                // axis is local pallet alignment.

                for (int level = 0; level < stack; level++)
                    // level is an individual tote height index.
                {
                    bool top = level == stack - 1; // Visible upper tote flag.
                    int mode = top ? 1 + (int)(H(id, 815) * 3) : 0;
                    // mode selects closed lid, ice, empty or supporting tote.
                    string s = H(id + level, 816) < .57f ? Blue : Grey;
                    // s is the plastic body finish.
                    if (!GearRoom(50)) return;
                    hidden = stack == 3; // SoundingBuilder puts detailed ones here.
                    FishTote(p + Y * (.727f * level), axis, s, mode,
                             top && (col + row) % 2 == 0);
                    hidden = false;
                }
            }
        }

        // p is the base of a stack, m. count is its height in pallets.
        // d is the direction of the upper boards.
        void PalletStack(V p, int count, V d)
        {
            hidden = true; // SoundingBuilder puts detailed ones here.
            V f = Left(d); // Across-board direction.
            for (int i = 0; i < count; i++) // i is a pallet level.
            {
                V o = p + Y * (.147f * i) + d * (.016f * R(i, 821));
                // o is the bearing plane, m.
                bool top = i == count - 1; // Exposed top deck flag.

                for (int j = -1; j <= 1; j++) // j is a pallet stringer.
                {
                    V q = o + d * (j * .484f) + Y * .054f;
                    // q is the stringer centre, m.
                    V a = d * .047f, c = f * .491f;
                    // a,c are stringer half-spans, m.
                    V up = Y * .051f; // Vertical half-height, m.
                    Q(Timber, q - a - c - up, q + a - c - up,
                      q + a - c + up, q - a - c + up, -f);
                    Q(Timber, q - a + c - up, q + a + c - up,
                      q + a + c + up, q - a + c + up, f);
                    if (j != 0)
                        Panel(Timber, q + a * j, c, up, d * j);
                }

                if (top)
                {
                    for (int j = 0; j < 5; j++) // j is an exposed slat.
                    {
                        V q = o + f * (-.411f + .206f * j) + Y * .126f;
                        // q is the slat centre, m.
                        Solid(Timber, q, d * .609f, Y * .021f, f * .081f);
                    }
                }
                else
                {
                    V q = o + Y * .126f; // Lower pallet board centre, m.
                    for (int j = -1; j <= 1; j += 2) // j is a board end.
                    {
                        Panel(Timber, q + f * (.49f * j),
                              d * .609f, Y * .021f, f * j);
                        Panel(Timber, q + d * (.609f * j),
                              f * .49f, Y * .021f, d * j);
                    }
                }
            }
            hidden = false;
        }

        // p is a stacked pallet foot, m. count is the number of pallets.
        void Pallets(V p, int count)
        {
            PalletStack(p, count, YardAxis(.035f));
        }

        // p is a crane pedestal foot, m. d is the folding direction.
        // reach scales the two arm lengths.
        void FoldingCrane(V p, V d, float reach)
        {
            V f = Left(d); // Hinge direction.
            Drum(Metal, p, .583f, .559f, .266f, 8);
            Drum(Blue, p + Y * .266f, .398f, .334f, 1.247f, 8);
            Drum(Black, p + Y * 1.513f, .443f, .443f, .146f, 8);

            V heel = p + Y * 1.688f; // Boom heel, m.
            V elbow = p + d * (1.322f * reach) + Y * (4.96f * reach);
            // elbow is the folded upper knuckle, m.
            V head = p - d * (1.527f * reach) + Y * (3.372f * reach);
            // head is the suspended hook station, m.

            Beam(Blue, heel, elbow, .386f, .417f);
            Beam(Blue, elbow, head, .284f, .316f);

            V cylinder = heel + Y * .236f - d * .145f;
            V eye = V.Lerp(heel, elbow, .768f) - d * .284f;
            // cylinder,eye are hydraulic ram anchors, m.
            MarineRod(Black, cylinder, V.Lerp(cylinder, eye, .618f), .115f, 5);
            MarineRod(Metal, V.Lerp(cylinder, eye, .573f), eye, .069f, 5);

            V outer = V.Lerp(elbow, head, .698f) + Y * .19f;
            // outer is the outer cylinder eye, m.
            MarineRod(Black, elbow + Y * .184f, V.Lerp(elbow, outer, .622f),
                      .076f, 4);
            MarineRod(Metal, V.Lerp(elbow, outer, .57f), outer, .047f, 4);

            for (int side = -1; side <= 1; side += 2) // side is a crane cheek.
            {
                V offset = f * (.204f * side); // Hinge cheek position, m.
                Solid(Blue, heel + offset + Y * .103f, d * .219f,
                      Y * .326f, f * .059f);
                MarineRod(Metal, elbow + offset,
                          elbow + offset + f * (.079f * side), .159f, 6);
                MarineRod(Black, heel + offset, elbow + offset + Y * .182f, .019f);
                MarineRod(Black, elbow + offset + Y * .182f,
                          head + offset, .018f);
            }

            MarineRod(Black, head, head - Y * 1.241f, .019f);
            MarineRod(Metal, head - Y * 1.241f, head - Y * 1.444f, .047f, 4);
            Ring(Black, head - Y * 1.517f, d, Y, .104f, .024f, 6);
            Solid(Blue, p - d * .483f + Y * .79f, d * .228f,
                  Y * .381f, f * .34f);
            Panel(Metal, p - d * .716f + Y * .941f,
                  f * .198f, Y * .118f, -d);
        }

        // p is a crane pedestal foot, m.
        void Crane(V p)
        {
            FoldingCrane(p, YardAxis(.031f), 1);
        }

        // p is the centre between hoist feet, m. d is the header unit axis.
        void TimberHoist(V p, V d)
        {
            V f = Left(d); // Hoist transverse axis.
            float span = 2.228f; // Half distance between uprights, m.
            float height = 3.902f; // Header underside height, m.

            for (int side = -1; side <= 1; side += 2)
                // side is a timber frame upright.
            {
                V q = p + d * (side * span); // Post base, m.
                Solid(Timber, q + Y * (height * .5f), d * .139f,
                      Y * (height * .5f), f * .141f);
                Solid(Metal, q + Y * .102f, d * .204f, Y * .102f, f * .204f);
                Beam(Timber, q + Y * (height - .94f),
                     q - d * (.811f * side) + Y * height, .148f, .162f);

                V fixture = q - d * (.448f * side) + Y * (height - .205f);
                // fixture is the suspended chain block centre, m.
                MarineRod(Orange, fixture - f * .109f, fixture + f * .109f,
                          .159f, 6);
                MarineRod(Black, fixture + Y * .13f,
                          fixture + Y * .284f, .028f, 4);

                for (int line = -1; line <= 1; line += 2)
                    // line is a chain fall.
                {
                    V a = fixture + d * (line * .061f);
                    // a is the upper chain attachment, m.
                    V b = a - Y * (2.039f + .163f * side);
                    // b is the lower loop position, m.
                    MarineRod(Black, a, b, .016f);
                    if (line > 0)
                        MarineRod(Metal, b, b - d * .122f, .019f);
                }
            }

            Solid(Timber, p + Y * (height + .154f), d * (span + .566f),
                  Y * .154f, f * .151f);

            for (int i = 0; i < 6; i++) // i is a visible header bolt.
            {
                V q = p + d * (-2.371f + i * .948f) +
                      Y * (height + .156f) - f * .165f;
                // q is the bolt head centre, m.
                MarineRod(Metal, q, q - f * .035f, .048f, 5);
            }

            V cross = p + Y * 1.191f; // Lower hanging bar centre, m.
            Beam(Timber, cross - d * span, cross + d * span, .121f, .142f);
        }

        // p is the ice equipment shed floor centre, m.
        void IceShed(V p)
        {
            V d = YardAxis(-.035f), f = Left(d); // Shed horizontal axes.
            float a = 1.5f, b = 1.2f; // Shed half-spans, m.
            float low = 2.376f, high = 2.594f; // Roof edge elevations, m.

            for (int side = -1; side <= 1; side += 2)
                // side is a side wall.
            {
                V c = p + d * (a * side); // Gable foot centre, m.
                Q(White, c - f * b, c + f * b, c + f * b + Y * high,
                  c - f * b + Y * low, d * side);
            }
            Panel(White, p - f * b + Y * (.5f * low),
                  d * a, Y * (.5f * low), -f);
            Panel(White, p + f * b + Y * (.5f * high),
                  d * a, Y * (.5f * high), f);

            V front = p - f * b - f * .029f; // Door plane, m.
            V door = front - d * .411f + Y * 1.023f; // Door centre, m.
            Panel(Grey, door, d * .598f, Y * 1.023f, -f);
            Panel(White, door - f * .016f, d * .534f, Y * .975f, -f);
            Panel(Metal, door + d * .413f - f * .031f,
                  d * .038f, Y * .126f, -f);
            Panel(Black, front + d * .812f + Y * 1.783f,
                  d * .326f, Y * .277f, -f);

            for (int i = 0; i < 5; i++) // i is a ventilation louver.
                Panel(Grey, front + d * .812f + Y * (1.568f + .106f * i) -
                      f * .018f, d * .329f, Y * .027f, -f);

            V a0 = p - f * (b + .133f) + Y * (low - .012f);
            V a1 = p + f * (b + .133f) + Y * (high + .012f);
            // a0,a1 are roof edge centres, m.
            V normal = Unit(Y - f * ((high - low) / (2 * b)), Y);
            // normal is the sloping roof normal.
            Solid(Roof, (a0 + a1) * .5f, d * (a + .121f),
                  (a1 - a0) * .5f, normal * .061f);

            V fan = p + d * .789f + f * .314f + Y * 2.579f;
            // fan is the small condenser assembly centre, m.
            Solid(Grey, fan + Y * .172f, d * .356f, Y * .172f, f * .293f);
            Drum(Metal, fan + Y * .341f, .183f, .183f, .083f, 6);
        }

        // p is the reel base, m. d is its axle direction.
        void HoseReel(V p, V d)
        {
            V f = Left(d); // Hose payout direction.
            V axis = p + Y * .778f; // Horizontal winding axle centre, m.
            for (int side = -1; side <= 1; side += 2) // side is a steel support.
            {
                V q = p + d * (.461f * side); // Support foot centre, m.
                Beam(Metal, q - f * .419f, q + f * .419f, .121f, .109f);
                Beam(Metal, q - f * .349f, q + Y * .793f, .083f, .089f);
                Beam(Metal, q + f * .349f, q + Y * .793f, .083f, .089f);
                V flange = axis + d * (.36f * side); // Reel side plate centre, m.
                MarineRod(Blue, flange - d * .035f,
                          flange + d * .035f, .541f, 9);
            }

            MarineRod(Black, axis - d * .342f, axis + d * .342f, .421f, 10);
            MarineRod(Metal, axis - d * .556f, axis + d * .556f, .072f, 5);

            V first = axis + f * .396f; // Upper free hose point, m.
            V low = p + f * .807f + Y * .048f; // First ground contact, m.
            V end = p + f * 1.236f + d * .469f + Y * .048f; // Hose end, m.
            MarineRod(Black, first, low, .044f, 4);
            MarineRod(Black, low, end, .044f, 4);
            MarineRod(Metal, end, end + d * .184f, .058f, 5);
        }

        // p is the forklift ground centre, m. d is the direction of the forks.
        void Forklift(V p, V d)
        {
            V f = Left(d); // Vehicle transverse direction.
            V body = p - d * .237f + Y * .578f; // Counterweight centre, m.
            Solid(Yellow, body, d * .986f, Y * .329f, f * .556f);
            Solid(Black, p - d * .872f + Y * .974f,
                  d * .329f, Y * .172f, f * .521f);
            Solid(Yellow, p - d * 1.127f + Y * .721f,
                  d * .158f, Y * .395f, f * .543f);

            for (int side = -1; side <= 1; side += 2) // side is a vehicle side.
            {
                for (int axle = 0; axle < 2; axle++) // axle is a wheel station.
                {
                    float x = axle == 0 ? -.842f : .553f; // Wheel station, m.
                    float r = axle == 0 ? .292f : .362f; // Tire radius, m.
                    V wheel = p + d * x + f * (.534f * side) + Y * r;
                    // wheel is the tire centre, m.
                    MarineRod(Black, wheel - f * .112f,
                              wheel + f * .112f, r, 8);
                    V hub = wheel + f * (.113f * side); // Hub face centre, m.
                    MarineRod(Metal, hub, hub + f * (.031f * side), r * .486f, 6);
                }

                for (int end = -1; end <= 1; end += 2)
                    // end is an overhead guard support.
                {
                    V a = p + d * (-.149f + .517f * end) +
                          f * (.484f * side) + Y * .882f;
                    // a is the upright foot, m.
                    Beam(Black, a, a + Y * 1.291f, .061f, .067f);
                }

                V mast = p + d * .852f + f * (.311f * side);
                // mast is a lifting mast foot, m.
                Beam(Black, mast + Y * .139f, mast + Y * 2.279f,
                     .107f, .117f);
                Beam(Metal, mast + d * .075f + Y * .161f,
                     mast + d * .075f + Y * 1.979f, .049f, .048f);

                V fork = p + d * .943f + f * (.309f * side) + Y * .097f;
                // fork is the fork heel, m.
                Beam(Black, fork, fork + d * 1.083f, .107f, .059f);
                Beam(Black, fork, fork + Y * .617f, .107f, .083f);
            }

            Solid(Black, p - d * .149f + Y * 2.203f,
                  d * .619f, Y * .054f, f * .557f);
            Solid(Black, p - d * .246f + Y * 1.066f,
                  d * .253f, Y * .081f, f * .287f);
            Solid(Black, p - d * .479f + Y * 1.299f,
                  d * .073f, Y * .272f, f * .284f);

            V steering = p + d * .197f + Y * 1.458f;
            // steering is the steering wheel centre, m.
            MarineRod(Black, p + d * .331f + Y * .818f, steering, .041f, 4);
            Ring(Black, steering, f, Unit(d + Y * .37f, d), .158f, .022f, 7);
            Beam(Black, p + d * .851f - f * .38f + Y * 2.238f,
                 p + d * .851f + f * .38f + Y * 2.238f, .116f, .108f);
            Drum(Orange, p - d * .524f + Y * 2.257f,
                 .067f, .061f, .129f, 5);
        }

        // p is the heap base centre, m. d is the longitudinal axis.
        // seed determines individual buoy sizes. count is the base buoy count.
        void BuoyHeap(V p, V d, int seed, int count)
        {
            V f = Left(d); // Across-heap direction.
            for (int i = 0; i < count; i++) // i is a base-layer buoy.
            {
                int col = i % 4, row = i / 4; // Loose packing coordinates.
                float r = .191f + .033f * H(seed, i + 850);
                // r is the buoy equatorial radius, m.
                V q = p + d * ((col - 1.5f) * .422f + .031f * R(seed, i + 861)) +
                      f * ((row - .5f) * .417f + .023f * R(seed, i + 874)) +
                      Y * (r * 1.073f);
                // q is the buoy centre, m.
                MarineBall(q, r, r * 1.073f, Orange, 6, 4);
            }

            int upper = count >= 8 ? 3 : 1; // Number of upper-layer buoys.
            for (int i = 0; i < upper; i++) // i is an upper-layer buoy.
            {
                V q = p + d * ((i - 1) * .419f) +
                      f * (.038f * R(seed, i + 884)) + Y * .539f;
                // q is the supported upper buoy centre, m.
                MarineBall(q, .205f, .222f, Orange, 6, 4);
            }
        }

        // p is the nominal dock-edge station, m. f is outward.
        // The tire's outermost point is .32 m beyond the charted face.
        void TireFender(V p, V f)
        {
            V d = Left(f); // Edge tangent.
            V centre = p + f * .207f + Y * .066f; // Suspended tire centre, m.
            Ring(Black, centre, d, Y, .361f, .105f, 10);
            for (int side = -1; side <= 1; side += 2)
                // side is a suspension strap.
            {
                V a = p - f * .114f + d * (.151f * side) + Y * .581f;
                V b = centre + d * (.172f * side) + Y * .304f;
                // a,b are the fixed and suspended attachment points, m.
                MarineRod(Black, a, b, .019f);
            }
        }

        // p is a coil base centre, m. d is the longitudinal unit direction.
        // s is the line finish. turns is the number of laid turns.
        void YardCoil(V p, V d, string s, int turns)
        {
            V f = Left(d); // Across-coil direction.
            for (int i = 0; i < turns; i++) // i is a laid rope turn.
            {
                float r = .286f + .081f * i; // Coil centre radius, m.
                V q = p + Y * (.048f + .011f * i) +
                      d * (.013f * R(i, 891));
                // q is the slightly displaced centre of this turn, m.
                Ring(s, q, d, f, r, .041f, 10);
            }

            V a = p + d * .472f + Y * .047f;
            V b = p + d * .946f - f * .194f + Y * .047f;
            // a,b are the loose line end positions, m.
            MarineRod(s, a, b, .036f, 4);
        }

        // p is the net heap base centre, m. d is the inclined plan direction.
        void DockNet(V p, V d)
        {
            V f = Left(d); // Across-heap axis.
            NetHeap(p, d, f, 5, 3, 1.2f, 9187, 23);
            V previous = V.Zero; // Previous float attachment, m.

            for (int i = 0; i < 10; i++) // i is a cork along the slack headline.
            {
                float t = i / 9f; // Position along the headline.
                float x = -2.021f + t * 4.204f; // Longitudinal offset, m.
                float z = -.837f - .202f * Sin(t * PI) + .14f * R(i, 913);
                // z is the outboard net fold offset, m.
                float y = .211f + .382f * Sin(t * PI) + .059f * R(i, 914);
                // y is cork elevation above the deck, m.
                V q = p + d * x + f * z + Y * y; // Cork centre, m.
                MarineBall(q, .132f, .148f, Orange, 6, 4);
                if (i > 0)
                    MarineRod(Black, previous, q, .019f);
                previous = q;
            }

            for (int i = 0; i < 3; i++) // i is a spilled float.
            {
                V q = p + d * (1.948f + i * .271f) -
                      f * (.798f + .309f * i) + Y * .147f;
                // q is a loose lower cork, m.
                MarineBall(q, .131f, .147f, Orange, 6, 4);
            }
        }

        // The working strips leave nine metres of clear through traffic.
        // Clusters are aligned with local handling operations and separated
        // by cross-aisles. All equipment is fixed to the shore-side group.
        void FishGear()
        {
            group = Fixed;
            gearEnd = triangles + FishGearLimit;

            // Mooring hardware remains accessible along the exposed edges.
            for (int j = 0; j < 2; j++) // j is a long dock edge.
            {
                float n = j == 0 ? 283.84f : 316.16f;
                // n is the mooring hardware northing, chart m.
                for (int i = 0; i < 5; i++) // i is an original mooring station.
                {
                    float e = 134.3f + i * 15.46f; // Bollard easting, chart m.
                    Bollard(P(e, n) + Y * Deck, Metal, (i + j) % 2 == 1);
                }
            }

            YardLamp(P(137.3f, 284.46f) + Y * Deck, X);
            YardLamp(P(178.65f, 315.55f) + Y * Deck, X);
            YardLamp(P(200.1f, 284.44f) + Y * Deck, X);
            YardLamp(P(123.9f, 348.5f) + Y * Deck, X);
            YardLamp(P(179.2f, 348.5f) + Y * Deck, X);

            // South-side lifting and sorting equipment.
            hidden = true; // SoundingBuilder puts detailed ones here.
            Crane(P(163.4f, 285.32f) + Y * Deck);
            TimberHoist(P(148, 286.48f) + Y * Deck, YardAxis(.021f));
            HoseReel(P(181.46f, 286.09f) + Y * Deck, YardAxis(-.074f));

            // North-side loading, ice supply and vehicle access.
            FoldingCrane(P(189.9f, 314.63f) + Y * Deck,
                         YardAxis(PI - .054f), .946f);
            hidden = false;
            hidden = true; // SoundingBuilder puts detailed ones here.
            IceShed(P(136.11f, 312.76f) + Y * Deck);
            Forklift(P(170.12f, 306.91f) + Y * Deck, YardAxis(.169f));
            hidden = false;

            // One large line of net gear is kept near its hauling crane.
            DockNet(P(174.31f, 290.51f) + Y * Deck, YardAxis(-.093f));

            // Rubber tires are suspended only along the two long faces.
            // These stations fall between the occupied berth centres.
            float[] tires = { 139.283f, 159.761f, 180.183f, 200.279f };
            // tires contains the tire easting stations, chart m.
            for (int i = 0; i < tires.Length; i++) // i is a fender station.
            {
                TireFender(P(tires[i], 283), -Z);
                TireFender(P(tires[i] + .241f, 317), Z);
            }

            // The three quay groups occupy its northern handling margin.
            // Their carrying lanes open toward the middle of the quay.
            for (int i = 0; i < 3; i++) // i is a north quay bollard.
                Bollard(P(110.8f + i * 31.2f, 349.18f) + Y * Deck,
                        Metal, true);

            ToteGroup(114.6f, 347.41f, 3, 1, 9401, -.048f);
            PalletStack(P(144.38f, 348.06f) + Y * Deck, 3, YardAxis(.068f));
            ToteGroup(165.71f, 347.6f, 3, 1, 9607, .031f);

            // Three pallet stack heights beside the fish handling lanes.
            PalletStack(P(140.83f, 314.49f) + Y * Deck, 4, YardAxis(.057f));
            PalletStack(P(142.39f, 314.42f) + Y * Deck, 2, YardAxis(-.023f));
            PalletStack(P(187.21f, 285.33f) + Y * Deck, 3, YardAxis(-.069f));

            // The detailed drums of SoundingBuilder stand here. Their old triangles still count, or everything drawn later would change.
            triangles += 300;

            // Open sorting totes, ice and covered stacks by the two cranes.
            ToteGroup(152.04f, 313.78f, 4, 2, 9709, -.041f);
            ToteGroup(165.66f, 287.87f, 3, 2, 9901, .061f);
            ToteGroup(193.08f, 311.11f, 4, 2, 10103, -.058f);

            // Buoys and laid line occupy shallow islands between equipment.
            if (GearRoom(396))
                BuoyHeap(P(157.67f, 285.09f) + Y * Deck, YardAxis(.11f), 10201, 8);
            if (GearRoom(252))
                BuoyHeap(P(181.73f, 312.69f) + Y * Deck, YardAxis(-.16f), 10301, 6);
            if (GearRoom(252))
                YardCoil(P(191.47f, 307.64f) + Y * Deck, YardAxis(.183f), Black, 3);
            if (GearRoom(172))
                YardCoil(P(154.96f, 289.76f) + Y * Deck, YardAxis(-.166f), Timber, 2);

            // Additional stacks are complete individual assemblies.
            if (GearRoom(420))
                ToteGroup(132.38f, 290.07f, 3, 2, 10427, .089f);
            if (GearRoom(420))
                ToteGroup(144.32f, 307.87f, 3, 2, 10531, -.083f);
            if (GearRoom(420))
                ToteGroup(198.07f, 287.61f, 3, 2, 10607, .056f);
            if (GearRoom(260))
                ToteGroup(175.19f, 310.16f, 3, 1, 10709, -.091f);
            if (GearRoom(160))
                PalletStack(P(159.59f, 307.85f) + Y * Deck, 3, YardAxis(.103f));
            if (GearRoom(172))
                YardCoil(P(196.61f, 292.19f) + Y * Deck, YardAxis(.045f), Timber, 2);
            if (GearRoom(120))
                ToteGroup(202.93f, 310.39f, 2, 1, 10817, .047f);
        }

        // poly is a dock perimeter, m. level is its top height, m.
        // deep is the fascia depth, m. ship selects large ship fittings.
        // close selects the detailed working pier.
        void Wharf(V[] poly, float level, float deep, bool ship, bool close)
        {
            Polygon(poly, level, Timber, Y);
            Polygon(poly, level - deep, Tar, -Y);

            float winding = Area(poly) > 0 ? 1 : -1; // Polygon orientation.
            for (int i = 0; i < poly.Length; i++) // i is a dock edge.
            {
                V a = poly[i], b = poly[(i + 1) % poly.Length]; // Edge, m.
                float length = V.Distance(a, b); // Edge length, m.
                if (length < .03f) continue;
                V d = (b - a) / length; // Edge direction.
                V f = -Left(d) * winding; // Outward water direction.
                V top = Y * level, low = Y * (level - deep); // Edge offsets, m.

                Face(Tar, a + low, b + low, b + top, a + top, f,
                     0, length / Scale(Tar), 0, deep / Scale(Tar));

                if (length < 1.2f) continue;
                float pitch = ship ? 3.72f : close ? 4.13f : 5.7f;
                // pitch is nominal pile spacing, m.
                int count = Math.Max(1, (int)Ceiling(length / pitch));
                // count is the number of edge piles.
                float spacing = length / count; // Adjusted pile spacing, m.
                float radius = ship ? .255f : close ? .177f : .151f;
                // radius is the round pile radius, m.

                if (close || ship)
                {
                    V p = a - f * .225f + Y * (level - deep - .175f);
                    // p is the cap beam start, m.
                    V q = b - f * .225f + Y * (level - deep - .175f);
                    // q is the cap beam end, m.
                    Beam(Tar, p, q, .35f, .35f);

                    V inset = -f * .72f; // Recessed shadow offset, m.
                    V end = d * Min(.72f, length * .5f); // Kept inside the corners, m.
                    Q(Black, a + end + inset - Y * 2.12f, b - end + inset - Y * 2.12f,
                      b - end + inset + low, a + end + inset + low, f);
                }

                for (int j = 0; j < count; j++) // j is a pile station.
                {
                    V edge = a + d * ((j + .5f) * spacing); // Edge station, m.
                    V p = edge - f * (radius + .081f); // Pile centre, m.
                    PierPile(p, radius, level - deep + .035f, close ? 7 : 5);

                    if (close && length > 7 && (j & 1) == 0)
                    {
                        V c = edge - f * .054f + Y * (level - 1.12f);
                        // c is the vertical rubbing timber centre, m.
                        Solid(Tar, c, d * .156f, Y * 1.08f, f * .132f);
                        Panel(Metal, edge + f * .081f + Y * (level - .23f),
                              d * .115f, Y * .046f, f);
                        if (j + 1 < count)
                            Beam(Tar, p - Y * 1.4f,
                                 p + d * spacing + Y * (level - deep - .24f),
                                 .147f, .154f);
                    }

                    if (ship && j % 3 == 1)
                    {
                        Solid(Black, edge - f * .04f + Y * .1f,
                              d * .43f, Y * 1.65f, f * .32f);
                        if (j % 6 == 1)
                            Bollard(edge - f * .87f + Y * level, Yellow, true);
                    }
                }

                if (close && length > 19)
                {
                    int ladders = length > 64 ? 2 : 1; // Ladder count.
                    for (int j = 0; j < ladders; j++) // j is a ladder station.
                    {
                        float t = (j + 1f) / (ladders + 1); // Edge fraction.
                        V p = a + d * (length * t); // Ladder position, m.
                        Ladder(p, d, f, level, false);
                    }
                }
            }
        }

        // k is a pallet-width board strip index. n is board northing, m.
        // e0,e1 are chart east limits, m. width is plank width, m.
        void DeckStrip(int k, float n, float e0, float e1, float width)
        {
            float x = e0; // Current longitudinal coordinate, m.
            int j = 0; // Board section index.
            while (x < e1 - .02f)
            {
                float end = Min(e1, x + 4.8f + H(k * 83 + j, 61) * 2.5f);
                // end is the next staggered joint, m.
                if (e1 - end < 1.02f) end = e1;
                V a = P(x + .004f, n - width * .5f + .004f);
                V b = P(end - .004f, n - width * .5f + .004f);
                V c = P(end - .004f, n + width * .5f - .004f);
                V d = P(x + .004f, n + width * .5f - .004f);
                // a,b,c,d are top board corner positions, m.
                float phase = H(k * 71 + j, 62); // Longitudinal grain phase, repeats.
                float u = (k % 16) / 16f; // Board phase, repeats.
                Face(Timber, a + Y * Deck, d + Y * Deck,
                     c + Y * Deck, b + Y * Deck, Y,
                     u + .001f, u + .0615f, phase,
                     phase + (end - x) / Scale(Timber));
                x = end;
                j++;
            }
        }

        // The main fish dock and quay have explicit narrow gaps at the
        // approach. A continuous recessed substrate closes the walking deck.
        void WorkingDocks()
        {
            Wharf(SoundingWater.Docks[0], Deck, .207f, false, true);
            Wharf(SoundingWater.Docks[1], Deck, .207f, false, true);

            for (int i = 0; i < 8; i++) // i is an interior bent.
            {
                float e = 135.2f + i * 10.33f; // Bent easting, m.
                for (int j = 0; j < 3; j++) // j is an interior pile row.
                    PierPile(P(e, 291.1f + j * 8.8f), .18f, .45f, 5);
                Beam(Tar, P(e, 283.4f) + Y * .22f,
                     P(e, 316.6f) + Y * .22f, .33f, .38f);
            }

            FishGear();
            for (int i = 2; i <= 5; i++) // i is a small chart dock.
                Wharf(SoundingWater.Docks[i], .64f, .24f, false, false);
            Wharf(SoundingWater.Docks[7], 2.48f, .47f, true, false);
        }

        // The conveyor follows both charted long sides. Height is interpolated
        // along the centreline so every bent meets the inclined steelwork.
        void Conveyor()
        {
            V[] poly = SoundingWater.Docks[6]; // Conveyor outline, m.
            V a = (poly[0] + poly[1]) * .5f; // Shoreward end, m.
            V b = (poly[2] + poly[3]) * .5f; // Loader end, m.
            V d = Unit(b - a, X); // Conveyor direction.
            V s = Left(d); // Transverse direction.
            float length = V.Distance(a, b); // Conveyor length, m.
            int count = (int)Ceiling(length / 17.8f); // Structural bays.

            // t is the occupied length fraction. Result is the belt axis, m.
            V Belt(float t) => V.Lerp(a, b, t) + Y * (3.35f + 10.1f * t * t);

            for (int i = 0; i < count; i++) // i is a conveyor bay.
            {
                float l = i / (float)count, r = (i + 1f) / count; // End fractions.
                V p = Belt(l), q = Belt(r); // Inclined belt endpoints, m.
                Beam(Grey, p, q, 2.42f, .91f);
                Beam(Slate, p - Y * .56f, q - Y * .56f, 2.54f, .26f);

                for (int j = -1; j <= 1; j += 2) // j is a support side.
                {
                    V foot = Flat(p) + s * (j * 1.07f); // Pile axis, m.
                    V head = p + s * (j * 1.07f) - Y * .63f; // Pile head, m.
                    Rod(Tar, foot + Y * Bed, head, .212f, 4);
                    if (i % 2 == 0)
                        Rod(Metal, foot + Y * .31f, p - s * (j * 1.07f) - Y * .67f,
                            .103f);
                }
            }

            V end = Belt(1) - d * 3.25f; // Loader upper works, m.
            for (int j = -1; j <= 1; j += 2) // j is a loader support side.
            {
                V basePoint = Flat(end) + s * (j * 2.57f); // Support foot, m.
                Rod(Tar, basePoint + Y * Bed, end + s * (j * 2.57f), .36f, 5);
                Beam(Blue, basePoint + Y * 3, end + s * (j * .95f), .45f, .48f);
            }

            Solid(Blue, end, d * 3.6f, Y * 1.27f, s * 2.37f);
            V pivot = end + Y * 5.1f; // Loader mast head, m.
            V outboard = end + s * 24.5f + Y * 2.1f; // Delivery arm end, m.
            Beam(Blue, end, pivot, .65f, .65f);
            Beam(Blue, end + Y * .35f, outboard, 1.15f, .92f);
            Rod(Metal, pivot, outboard, .095f);
            Rod(Metal, pivot, end - s * 3.4f, .11f);
            Beam(Blue, outboard, outboard - Y * 3.35f, .91f, .94f);

            foreach (SoundingWater.Mark mark in SoundingWater.Piles)
            {
                // mark is one charted mooring dolphin.
                float r = mark.Radius; // Collision radius, m.
                for (int i = 0; i < 6; i++) // i is a dolphin pile.
                {
                    V p = mark.Point + Rad(Turn * i / 6) * (r * .64f);
                    // p is the pile axis, m.
                    PierPile(p, .31f, 3.14f, 5);
                }
                Drum(Tar, mark.Point + Y * 2.66f, r * .78f, r * .78f, .63f, 6);
                Drum(Black, mark.Point + Y * 3.29f, .46f, .39f, .48f, 6);
            }
        }

        // Floating walkways, finger floats, fixed piles and bridges.

        // o is centre at the waterline, m. d is the length axis.
        // length,width are full dimensions, m. concrete selects deck type.
        // seed controls plank phase. endCap selects a white finger bumper.
        void FloatBody(V o, V d, float length, float width,
                       bool concrete, int seed, bool endCap)
        {
            V s = Left(d); // Transverse axis.
            V l = d * (length * .5f), w = s * (width * .5f); // Half-axes, m.
            V a = o - l - w, b = o + l - w; // First long edge, m.
            V c = o + l + w, e = o - l + w; // Opposite long edge, m.
            V top = Y * FloatDeck, bottom = -Y * .235f; // Deck bottom offsets, m.
            string material = concrete ? Cement : Timber; // Deck finish.
            float k = Scale(material); // Repeat length, m.
            float phase = H(seed, 294); // Deck texture phase, repeats.

            Face(material, a + top, b + top, c + top, e + top, Y,
                 phase, phase + length / k, 0, width / k);
            Q(Tar, a + bottom, e + bottom, c + bottom, b + bottom, -Y);
            Q(Tar, a + bottom, b + bottom, b + top, a + top, -s);
            Q(Tar, e + bottom, c + bottom, c + top, e + top, s);
            Q(Tar, a + bottom, e + bottom, e + top, a + top, -d);
            Q(endCap ? White : Tar, b + bottom, c + bottom, c + top, b + top, d);

            if (endCap)
                Panel(White, o + l + Y * (FloatDeck + .012f) - d * .081f,
                      d * .081f, s * (width * .493f), Y);
        }

        // a,b are rail endpoints, m. s is the cross-deck direction.
        // Floating curb sections have an exposed underside between their blocks.
        void Curb(V a, V b, V s)
        {
            float length = V.Distance(a, b); // Rail length, m.
            if (length < .16f) return;
            V d = (b - a) / length; // Rail direction.
            V mid = (a + b) * .5f; // Rail centre at sea level, m.
            Solid(Timber, mid + Y * .681f, d * (length * .5f),
                  Y * .064f, s * .065f);

            int count = Math.Max(1, (int)Ceiling(length / 5.4f));
            // count is the number of curb bearing blocks.
            for (int i = 0; i < count; i++) // i is a block station.
            {
                V p = V.Lerp(a, b, (i + .5f) / count); // Block axis, m.
                V u = d * .111f, v = s * .061f; // Block half-spans, m.
                V bot = p + Y * .5f, top = p + Y * .619f; // Block centres, m.
                Q(Tar, bot - u - v, bot + u - v, top + u - v, top - u - v, -s);
                Q(Tar, bot - u + v, bot + u + v, top + u + v, top - u + v, s);
                Q(Tar, bot + u - v, bot + u + v, top + u + v, top + u - v, d);
                Q(Tar, bot - u - v, bot - u + v, top - u + v, top - u - v, -d);
            }
        }

        // p is a hatch centre at deck level, m. d,s are in-plane unit axes.
        void Hatch(V p, V d, V s)
        {
            V o = p + Y * .004f; // Visible hatch centre, m.
            const int count = 10; // Oval perimeter segments.
            for (int i = 0; i < count; i++) // i is a perimeter interval.
            {
                float a = Turn * i / count, b = Turn * ((i + 1) % count) / count;
                // a,b are ellipse angles, radians.
                V u = d * (.39f * Cos(a)) + s * (.22f * Sin(a)); // First radius, m.
                V v = d * (.39f * Cos(b)) + s * (.22f * Sin(b)); // Next radius, m.
                Tri(Metal, o, o + u, o + v, Y);
                Q(Black, o + u, o + v, o + v * 1.045f, o + u * 1.045f, Y);
            }
        }

        // p is a pile axis, m. steel selects a modern pile.
        // seed is its deterministic head-height address.
        void FloatPile(V p, bool steel, int seed)
        {
            float r = steel ? .148f : .167f; // Pile radius, m.
            float top = 4.08f + H(seed, 331) * .83f; // Pile height, m.
            int n = steel ? 7 : 6; // Radial segments.
            string saved = group; // Calling mesh group.
            group = Fixed;
            Rod(steel ? Metal : Tar, p + Y * Bed, p + Y * top, r, n, true);
            if (steel)
                Drum(White, p + Y * top, r * 1.08f, 0, .255f, n);

            group = Floating;
            float inner = r + .05f, outer = inner + .074f; // Collar radii, m.
            V low = p + Y * .322f, high = p + Y * .574f; // Collar levels, m.

            for (int i = 0; i < n; i++) // i is a collar sector.
            {
                V a = Rad(Turn * i / n), b = Rad(Turn * ((i + 1) % n) / n);
                // a,b are radial unit directions.
                Q(Metal, low + a * outer, low + b * outer, high + b * outer,
                  high + a * outer, a + b);
                Q(Metal, low + a * inner, low + b * inner, high + b * inner,
                  high + a * inner, -a - b);
                Q(Metal, high + a * inner, high + b * inner,
                  high + b * outer, high + a * outer, Y);
                Q(Metal, low + a * inner, low + b * inner,
                  low + b * outer, low + a * outer, -Y);
            }
            group = saved;
        }

        // p is a pedestal foot, m. f is its outward horizontal direction.
        void Power(V p, V f)
        {
            V d = Left(f); // Post face tangent.
            Solid(White, p + Y * .445f, d * .113f, Y * .445f, f * .106f);
            V c = p + Y * .89f; // Cap shoulder, m.
            V peak = p + Y * 1.015f; // Cap apex, m.
            V a = d * .133f, b = f * .126f; // Cap half-spans, m.
            Tri(White, c - a - b, c + a - b, peak, Y - f);
            Tri(White, c + a - b, c + a + b, peak, Y + d);
            Tri(White, c + a + b, c - a + b, peak, Y + f);
            Tri(White, c - a + b, c - a - b, peak, Y - d);
            Panel(Black, p + Y * .691f + f * .108f, d * .063f, Y * .038f, f);
            Panel(Metal, p + Y * .48f + f * .108f, d * .059f, Y * .09f, f);
        }

        // p is a cabinet foot, m. f is the access side. life selects lifesaving gear.
        void Cabinet(V p, V f, bool life)
        {
            V d = Left(f); // Cabinet front axis.
            Rod(Metal, p, p + Y * .72f, .051f, 4);
            V o = p + Y * .96f; // Cabinet centre, m.
            Solid(life ? Orange : Red, o, d * .29f, Y * .32f, f * .122f);
            if (life)
            {
                Panel(Black, o + f * .125f, d * .237f, Y * .25f, f);
                Ring(Orange, o + f * .153f, d, Y, .178f, .039f, 9);
            }
            else
                Panel(White, o + f * .125f, d * .037f, Y * .092f, f);
        }

        // run is a charted float centreline.
        void MainFloat(Run run)
        {
            V o = (run.A + run.B) * .5f; // Deck centre, m.
            FloatBody(o, run.D, run.Length, 2.8f, run.Concrete, run.Id, false);

            for (int side = -1; side <= 1; side += 2) // side is an edge sign.
            {
                V f = run.S * side; // Outboard direction.
                V a = run.A + f * 1.292f; // Rail beginning, m.
                V b = run.B + f * 1.292f; // Rail end, m.
                Curb(a, b, run.S);
            }

            if (run.Concrete)
            {
                int hatches = (int)Floor(run.Length / 8.8f); // Cover count.
                for (int i = 0; i < hatches; i++) // i is a cover station.
                {
                    V p = V.Lerp(run.A, run.B, (i + .5f) / hatches);
                    // p is the centreline station, m.
                    Hatch(p + run.S * ((i & 1) == 0 ? .31f : -.31f) +
                          Y * FloatDeck, run.D, run.S);
                }
            }

            int powerCount = (int)Floor(run.Length / 17.5f); // Pedestal count.
            for (int i = 0; i < powerCount; i++) // i is a pedestal station.
            {
                int side = (i + run.Id) % 2 == 0 ? 1 : -1; // Mounting edge.
                V p = V.Lerp(run.A, run.B, (i + .36f) / powerCount);
                // p is the centreline station, m.
                V f = run.S * side; // Service direction.
                Power(p + f * 1.039f + Y * FloatDeck, -f);
            }

            if (run.Length > 42)
            {
                V f = run.S * (run.Id % 2 == 0 ? 1 : -1); // Cabinet edge.
                V p = run.A + run.D * Min(12.3f, run.Length * .23f); // Station, m.
                Cabinet(p + f * 1.02f + Y * FloatDeck, -f, run.Id % 3 == 0);
            }

            if (run.Length > 72 && run.Id % 2 == 0)
            {
                V p = run.A + run.D * (run.Length - 2.5f); // Ladder station, m.
                Ladder(p - run.S * 1.4f, run.D, -run.S, FloatDeck, true);
            }
        }

        // run is a float. at is distance along it, m. side is an edge sign.
        // fingerEnd selects a pile just off the end of a finger.
        void TryPost(Run run, float at, int side, bool fingerEnd)
        {
            V f = run.S * side; // Outboard unit direction.
            float offset = fingerEnd ? 9.725f : 1.716f; // Pile axis offset, m.
            V p = run.A + run.D * at + f * offset; // Proposed pile axis, m.
            Lot bounds = new Lot(p, run.D, .62f, .62f); // Collar clearance, m.

            if (bounds.Hits(berth, .01f)) return;
            if (!InFloatWater(p, .25f)) return;
            foreach (V[] poly in SoundingWater.Land)
                // poly is the bank outline, m.
                if (BellWater.Gap(p, poly) < .33f) return;
            foreach (V[] poly in SoundingWater.Docks)
                // poly is a fixed pier outline, m.
                if (BellWater.Gap(p, poly) < .33f) return;
            foreach (Lot other in posts)
                // other is an accepted pile.
                if (bounds.Hits(other, .15f)) return;
            foreach (Lot other in bridges)
                // other is a bridge footprint.
                if (bounds.Hits(other, .1f)) return;
            foreach (Lot other in buildings)
                // other is a building footprint.
                if (bounds.Hits(other, .08f)) return;
            foreach (Run other in runs)
                // other is a neighboring float.
                if (other != run && bounds.Hits(other.Bounds, .04f)) return;

            posts.Add(bounds);
            FloatPile(p, run.Concrete, run.Id * 1003 + (int)(at * 10) + side);
            V link = p - f * .31f; // Outer edge of the collar bracket, m.
            V root = p - f * .39f; // Bracket attachment point, m.
            Solid(Metal, (link + root) * .5f + Y * .445f,
                  run.D * .15f, Y * .064f, f * .09f);
        }

        sealed class Slip
        {
            internal Run Run; // Parent float.
            internal float A, B; // Along-float limits, m.
            internal int Side; // Transverse sign.
            internal int Seed; // Deterministic variation address.
        }

        readonly List<Slip> slips = new List<Slip>(); // Unoccupied slip candidates.

        // run is an across-mooring float.
        void FingerRow(Run run)
        {
            float usable = run.Length - 7.8f; // Length between end setbacks, m.
            int count = Math.Max(1, (int)Floor(usable / 9f)); // Slip count per side.
            float pitch = Min(9.34f, usable / count); // Actual pitch, m.
            float start = (run.Length - count * pitch) * .5f; // First finger, m.

            for (int side = -1; side <= 1; side += 2) // side is the row sign.
            {
                V f = run.S * side; // Outboard direction.
                bool previous = false; // Previous dividing finger exists.

                for (int i = 0; i <= count; i++) // i is a division station.
                {
                    float at = start + i * pitch; // Along-float distance, m.
                    V p = run.A + run.D * at + f * 5.4f; // Finger midpoint, m.
                    Lot bounds = new Lot(p, f, 8, 1); // Exact finger rectangle.
                    bool accepted = Available(bounds, run, false); // Clearance result.

                    if (accepted)
                    {
                        fingers.Add(bounds);
                        FloatBody(p, f, 8, 1, false,
                                  run.Id * 991 + i * 3 + side, true);
                        if ((i + run.Id + (side > 0 ? 0 : 1)) % 3 == 0)
                            TryPost(run, at, side, true);
                    }

                    if (previous && accepted)
                    {
                        Slip slip = new Slip
                        {
                            Run = run,
                            A = at - pitch,
                            B = at,
                            Side = side,
                            Seed = 401 + run.Id * 1201 + i * 19 + side * 7
                        }; // Clear span between consecutive fingers.
                        slips.Add(slip);
                    }
                    previous = accepted;
                }
            }
        }

        // run is a float whose transient moorings lie along the deck.
        void AlongPosts(Run run)
        {
            int n = Math.Max(1, (int)Floor(run.Length / 22.5f)); // Mooring bays.
            for (int i = 0; i <= n; i++) // i is a bay boundary.
            {
                float at = 1.02f + (run.Length - 2.04f) * i / n;
                // at is the chainage, m.
                if (run.Length < 3) continue;
                TryPost(run, at, (i & 1) == 0 ? 1 : -1, false);
            }
        }

        // a,b are centreline endpoints, m. h0,h1 are deck elevations, m.
        // blue selects the painted top rail.
        void Ramp(V a, V b, float h0, float h1, bool blue)
        {
            V d = Unit(b - a, X); // Horizontal tangent.
            V s = Left(d); // Bridge transverse direction.
            V p = a + Y * h0, q = b + Y * h1; // Deck endpoints, m.
            V slope = Unit(q - p, d); // Inclined direction.
            V normal = Unit(V.Cross(s, slope), Y); // Deck plane normal.
            if (normal.Y < 0) normal = -normal;
            float length = V.Distance(p, q); // Inclined length, m.
            Solid(Metal, (p + q) * .5f - normal * .076f,
                  (q - p) * .5f, s * .75f, normal * .076f);

            int count = Math.Max(2, (int)Ceiling(length / 1.42f));
            // count is the number of alternating truss diagonals.
            for (int j = -1; j <= 1; j += 2) // j is a truss side sign.
            {
                V offset = s * (.704f * j); // Side offset, m.
                V l = p + offset, r = q + offset; // Lower chord endpoints, m.
                Beam(Metal, l + Y * .069f, r + Y * .069f, .089f, .12f);
                Beam(blue ? Blue : Metal, l + Y * 1.09f, r + Y * 1.09f,
                     .105f, .113f);
                Rod(Metal, l + Y * .518f, r + Y * .518f, .029f, 3);
                Rod(Metal, l, l + Y * 1.09f, .048f, 4);
                Rod(Metal, r, r + Y * 1.09f, .048f, 4);

                for (int i = 0; i < count; i++) // i is a truss diagonal.
                {
                    float low = (i & 1) == 0 ? .11f : 1.04f; // First height, m.
                    float high = (i & 1) == 0 ? 1.04f : .11f; // Second height, m.
                    V v = V.Lerp(l, r, i / (float)count) + Y * low;
                    V w = V.Lerp(l, r, (i + 1f) / count) + Y * high;
                    // v,w are brace nodes, m.
                    Rod(Metal, v, w, .048f, 3);
                }
            }
        }

        // first,last are inclusive chart ramp indices. reverse changes which
        // mapped endpoint is the bank. Heights interpolate through the chain.
        void RampChain(int first, int last, bool reverse)
        {
            float total = 0; // Full horizontal chain length, m.
            for (int i = first; i <= last; i++) // i is an original segment.
                total += V.Distance(SoundingPlan.Ramps[i].A, SoundingPlan.Ramps[i].B);

            float along = 0; // Completed horizontal distance, m.
            for (int i = first; i <= last; i++) // i is an original segment.
            {
                SoundingPlan.Walk w = SoundingPlan.Ramps[i]; // Current span.
                float length = V.Distance(w.A, w.B); // Span length, m.
                float u = along / total, v = (along + length) / total;
                // u,v are the chain fractions.
                float a = reverse ? .5f : 2.5f, b = reverse ? 2.5f : .5f;
                // a,b are the full-chain elevations, m.
                Ramp(w.A, w.B, Mix(a, b, u), Mix(a, b, v), first % 3 != 1);
                along += length;
            }
        }

        void Walkways()
        {
            group = Fixed;
            RampChain(0, 0, false);
            RampChain(1, 1, true);
            RampChain(2, 2, false);
            RampChain(3, 4, false);
            RampChain(5, 7, false);
            RampChain(8, 9, false);
            RampChain(10, 10, true);
            RampChain(11, 11, true);
            RampChain(12, 12, true);

            group = Floating;
            foreach (Run run in runs) // run is a distinct charted deck.
                MainFloat(run);

            foreach (Run run in runs) // run is a mooring or service float.
            {
                if (run.Tied == SoundingPlan.Tied.Across)
                    FingerRow(run);
                else if (run.Length > 6)
                    AlongPosts(run);
            }
        }

        // Harbor architecture.

        // house is a charted building. The boundary-only sections of the
        // map rectangle are excluded from the shoreline proximity measure.
        static bool NearWater(SoundingPlan.House house)
        {
            V[] shore = SoundingWater.Land[0]; // Main high-water ring, m.
            V[] corners = { house.A, house.B, house.C, house.D };
            // corners are the supplied rectangle vertices, m.
            float closest = float.MaxValue; // Closest real shoreline distance, m.

            for (int i = 0; i < shore.Length - 3; i++) // i is a shoreline edge.
            {
                V a = shore[i], b = shore[i + 1]; // Shoreline segment, m.
                V en = SoundingWater.EN(a); // Chart coordinates, m.
                if (en.X >= 1999.9f || en.Z <= .01f) continue;

                for (int j = 0; j < 4; j++) // j is a building edge.
                {
                    V c = corners[j], d = corners[(j + 1) % 4]; // Footprint edge, m.
                    closest = Min(closest, EdgeDistance(c, a, b));
                    closest = Min(closest, EdgeDistance(a, c, d));
                    if (closest <= 90 || Intersect(a, b, c, d)) return true;
                }
            }

            foreach (V[] dock in SoundingWater.Docks)
                // dock is a fixed wharf under a potential building.
                if (BellWater.Gap((house.A + house.C) * .5f, dock) <= 0)
                    return true;
            return false;
        }

        // o is the centre of a window, m. u is horizontal and f faces outdoors.
        // w,h are overall sizes, m. rich selects projecting trim.
        void BuildingWindow(V o, V u, V f, float w, float h, bool rich)
        {
            V p = o + f * .037f; // Frame plane, m.
            Panel(White, p, u * (w * .5f), Y * (h * .5f), f);
            // About a third of the windows have a light on, so the town shows in the dark.
            bool lit = ((int)Floor(o.X * 1.7f) * 31 + (int)Floor(o.Y * 1.3f) * 7 + (int)Floor(o.Z * 1.7f) * 17 & 1023) % 3 == 0;
            Panel(lit ? Lamp : Glass, p + f * .013f, u * (w * .5f - .063f),
                  Y * (h * .5f - .069f), f);

            if (rich)
            {
                Panel(White, p + f * .023f, u * .026f, Y * (h * .46f), f);
                Solid(White, p + f * .065f - Y * (.5f * h + .037f),
                      u * (.5f * w + .063f), Y * .042f, f * .081f);
                Panel(Metal, p + f * .03f + Y * (h * .5f + .05f),
                      u * (.5f * w + .043f), Y * .031f, f);
            }
        }

        // o is the threshold centre, m. d is the facade direction. f faces out.
        // shop selects a glazed shop door.
        void BuildingDoor(V o, V d, V f, bool shop)
        {
            V p = o + Y * 1.073f + f * .04f; // Door centre, m.
            Panel(White, p, d * .57f, Y * 1.073f, f);
            Panel(shop ? Teal : Grey, p + f * .012f, d * .505f, Y * 1.018f, f);
            Panel(Glass, p + Y * .35f + f * .023f,
                  d * .365f, Y * (shop ? .58f : .31f), f);
            Panel(Metal, p - d * .388f + f * .03f, d * .031f, Y * .091f, f);
        }

        // o is a floor-level facade centre, m. d,f are along and outward axes.
        // length and height are dimensions, m. seed is the style address.
        // material is the exterior finish. shop and rich select detail levels.
        // stories is the count of occupied storeys.
        void Facade(V o, V d, V f, float length, float height,
                    int seed, string material, bool shop, bool rich, int stories)
        {
            float k = Scale(material); // Wall repeat width, m.
            float phase = H(seed, 205); // Cladding phase, repeats.
            V a = o - d * (length * .5f), b = o + d * (length * .5f);
            // a,b are the wall ends, m.
            Face(material, a, b, b + Y * height, a + Y * height, f,
                 phase, phase + length / k, 0, height / k);
            Panel(Grey, o + f * .024f + Y * .152f,
                  d * (length * .5f), Y * .152f, f);

            int bays = Math.Max(1, (int)Floor(length / (shop ? 3.25f : 4.35f)));
            // bays is the number of facade divisions.
            if (!rich) bays = Math.Min(8, bays);
            int door = bays <= 2 ? 0 : 1 + seed % (bays - 1); // Entrance division.
            float spacing = length / bays; // Width of one bay, m.

            for (int i = 0; i < bays; i++) // i is a facade division.
            {
                float x = (i + .5f) * spacing - length * .5f; // Wall coordinate, m.
                V p = o + d * x; // Floor position, m.
                if (i == door && spacing > 1.24f)
                    BuildingDoor(p, d, f, shop);
                else if (spacing > 1.19f)
                    BuildingWindow(p + Y * 1.53f, d, f,
                                   Min(spacing * .67f, shop ? 2.1f : 1.43f),
                                   shop ? 1.61f : 1.24f, rich && i % 3 == 0);

                if (stories > 1 && spacing > 1.21f)
                {
                    float y = Min(height - .96f, height * .728f);
                    // y is upstairs window elevation above floor, m.
                    BuildingWindow(p + Y * y, d, f, Min(1.34f, spacing * .64f),
                                   1.16f, rich && i % 2 == 0);
                }
            }

            Panel(White, o + Y * (height - .089f) + f * .041f,
                  d * (length * .5f), Y * .088f, f);
        }

        // o is the floor centre, m. d is the ridge unit axis. s is across it.
        // length,width,height,rise are dimensions, m. mat is the roof finish.
        // siding is the gable finish. trim enables projecting fascia boards.
        void GableRoof(V o, V d, V s, float length, float width, float height,
                       float rise, string mat, string siding, bool trim)
        {
            float a = length * .5f, b = width * .5f; // Building half-spans, m.
            float over = .31f; // Eave projection, m.
            float pitch = rise / b; // Roof gradient.
            V ridge = o + Y * (height + rise); // Ridge centre, m.

            for (int side = -1; side <= 1; side += 2) // side is a roof slope.
            {
                V f = s * side; // Eave direction.
                V low = o + f * (b + over) + Y * (height - over * pitch);
                // low is the eave line centre, m.
                V normal = Unit(Y + f * pitch, Y); // Upward roof normal.
                V u = d * (a + over); // Half roof length, m.
                V slope = ridge - low; // Eave-to-ridge displacement, m.
                V down = -Y * .137f; // Fascia vertical thickness, m.
                float k = Scale(mat); // Roofing repeat width, m.

                Face(mat, low - u, low + u, ridge + u, ridge - u, normal,
                     0, (length + over * 2) / k, 0, slope.Length() / k);
                Q(Grey, low - u + down, low + u + down,
                  ridge + u + down, ridge - u + down, -normal);
                Q(mat, low - u, low + u, low + u + down, low - u + down, f);
                Q(mat, low - u, ridge - u, ridge - u + down, low - u + down, -d);
                Q(mat, low + u, ridge + u, ridge + u + down, low + u + down, d);

                if (trim)
                    Beam(White, low - u - Y * .113f, low + u - Y * .113f,
                         .125f, .157f);
            }

            for (int end = -1; end <= 1; end += 2) // end is a gable end.
            {
                V f = d * end; // Gable outward normal.
                V basePoint = o + f * a + Y * height; // Gable spring line, m.
                Tri(siding, basePoint - s * b, basePoint + s * b,
                    basePoint + Y * rise, f);
                if (trim && rise > 1.05f)
                {
                    V p = basePoint + Y * (rise * .34f) + f * .06f;
                    // p is the gable vent centre, m.
                    Panel(Black, p, s * .33f, Y * .212f, f);
                    for (int i = -1; i <= 1; i++) // i is a vent slat.
                        Panel(White, p + Y * (.117f * i) + f * .012f,
                              s * .349f, Y * .027f, f);
                }
            }

            Beam(mat, ridge - d * (a + over), ridge + d * (a + over),
                 .145f, .138f);
        }

        // o is the outer balcony line centre at floor level, m.
        // d,f are facade and outward axes. length is balcony span, m.
        // elevation is the balcony floor height above ground floor, m.
        void Balcony(V o, V d, V f, float length, float elevation)
        {
            V p = o + Y * elevation; // Balcony outer edge, m.
            Solid(Timber, p - f * .666f, d * (.5f * length), Y * .108f, f * .666f);
            int count = Math.Max(2, (int)Ceiling(length / 2.02f));
            // count is the number of railing bays.

            for (int i = 0; i <= count; i++) // i is a railing post.
            {
                V q = p + d * (length * (i / (float)count - .5f));
                // q is the post foot, m.
                Rod(Timber, q, q + Y * 1.045f, .052f, 4);
                if (i % 2 == 0)
                    Rod(Timber, q - Y * elevation, q, .087f, 4);
            }

            for (int i = 0; i < 2; i++) // i is a horizontal railing course.
            {
                V q = p + Y * (i == 0 ? .31f : 1.015f); // Rail centre, m.
                Beam(Timber, q - d * (.5f * length), q + d * (.5f * length),
                     .086f, .087f);
            }
            for (int i = -1; i <= 1; i += 2) // i is a return railing.
            {
                V q = p + d * (length * .5f * i) + Y * 1.015f;
                // q is the outside corner, m.
                Rod(Timber, q, q - f * 1.34f, .048f, 4);
            }
        }

        // h is a source footprint. seed is its source index.
        void HarborHouse(SoundingPlan.House h, int seed)
        {
            V o = (h.A + h.B + h.C + h.D) * .25f; // Ground centre, m.
            V chart = SoundingWater.EN(o); // Chart centre, m.
            float length = V.Distance(h.A, h.B); // First span, m.
            float width = V.Distance(h.B, h.C); // Second span, m.
            V d = Unit(h.B - h.A, X); // Initial ridge direction.
            if (width > length)
            {
                (length, width) = (width, length);
                d = Unit(h.C - h.B, Z);
            }
            V s = Left(d); // Across-ridge direction.

            bool onPier = false; // Fixed deck support flag.
            float level = 2.52f; // Default shore floor elevation, m.
            for (int i = 0; i < SoundingWater.Docks.Length; i++)
                // i is a possible supporting pier.
                if (BellWater.Gap(o, SoundingWater.Docks[i]) <= 0)
                {
                    onPier = true;
                    level = i == 7 ? 2.5f : .675f;
                    break;
                }

            float water = BellWater.Gap(o, SoundingWater.Land[0]);
            // water is signed shoreline distance, m.
            bool stilt = !onPier && water > -width * .54f;
            // stilt marks waterfront pile construction.
            bool shop = chart.X > 522 && chart.X < 593 &&
                        chart.Z > 32 && chart.Z < 61 && width < 10;
            // shop marks the mapped row of small steep-roofed shops.
            bool industrial = width > 32 || length > 62;
            // industrial selects broad, low roof structures.
            bool shed = chart.X > 93 && chart.X < 122 &&
                        chart.Z > 208 && chart.Z < 300;
            // shed identifies the small structures beside the processing plant.
            bool rich = water > -38 && length > 7 && !industrial;
            // rich enables projecting waterfront trim.
            bool balcony = rich && !shop && !shed && width > 9 && length > 16 &&
                           (stilt || seed % 3 == 0);
            // balcony occupies an inset portion of the charted footprint.

            if (stilt) level = 2.43f;
            V floor = o + Y * level; // Finished floor centre, m.
            float height = shop ? 4.42f : shed ? 4.2f :
                           industrial ? h.Tall : Max(5.63f, h.Tall);
            // height is the eave height above the finished floor, m.
            float rise = shop ? width * .49f :
                         industrial ? Min(3.15f, width * .079f) :
                         Min(4.1f, width * (.195f + .049f * H(seed, 260)));
            // rise is the roof ridge rise, m.

            string siding = industrial ? Sheet :
                            shed ? (seed % 2 == 0 ? White : Lap) :
                            shop ? (seed % 3 == 0 ? Ochre :
                                    seed % 3 == 1 ? Teal : Slate) :
                            seed % 2 == 0 ? Lap : Slate;
            // siding is the principal facade material.
            string roofing = seed % 3 == 1 ? Brown : Roof;
            // roofing is the standing-seam finish.

            if (stilt)
            {
                int bays = Math.Max(2, (int)Ceiling(length / 4.5f));
                // bays is the number of support intervals.
                for (int i = 0; i <= bays; i++) // i is a bent.
                for (int j = -1; j <= 1; j += 2) // j is a support row.
                {
                    V p = o + d * ((length - .7f) * (i / (float)bays - .5f)) +
                          s * (j * (width * .5f - .39f));
                    // p is the individual pile axis, m.
                    PierPile(p, .176f, level, 5);
                }
                Solid(Tar, floor - Y * .155f, d * (length * .5f),
                      Y * .155f, s * (width * .5f));
            }
            else if (!onPier)
            {
                Solid(Cement, floor - Y * 1.37f, d * (length * .5f - .045f),
                      Y * 1.4f, s * (width * .5f - .045f));
            }

            float frontGap = BellWater.Gap(o + s * (.5f * width),
                                           SoundingWater.Land[0]);
            float backGap = BellWater.Gap(o - s * (.5f * width),
                                          SoundingWater.Land[0]);
            // frontGap,backGap are signed face-to-water distances, m.
            if (backGap > frontGap) s = -s;
            float inset = balcony ? 1.35f : 0; // Balcony depth inside envelope, m.
            V body = floor - s * (.5f * inset); // Enclosed floor centre, m.
            float enclosed = width - inset; // Enclosed width, m.
            int stories = shop || shed || width < 5 ? 1 : 2; // Storey count.

            for (int i = -1; i <= 1; i += 2) // i is a facade sign.
            {
                V f = s * i; // Long facade normal.
                Facade(body + f * (.5f * enclosed), d, f, length, height,
                       seed * 5 + i + 2, siding, shop, rich, stories);

                V g = d * i; // Gable facade normal.
                Facade(body + g * (.5f * length), s, g, enclosed, height,
                       seed * 7 + i + 3, siding, shop, false, stories);
            }

            Panel(Tar, body, d * (length * .5f), s * (enclosed * .5f), -Y);
            GableRoof(body, d, s, length, enclosed, height, rise,
                      roofing, siding, rich || shop);

            if (balcony)
                Balcony(floor + s * (.5f * width - .07f), d, s,
                        length - .46f, height * .48f);

            if (industrial || rich)
            {
                V p = body - d * (length * .248f) + s * (enclosed * .18f) +
                      Y * (height + rise * .64f - .15f);
                // p is the vent base, m.
                Drum(Metal, p, .158f, .158f, 1.17f, 6);
                Drum(Grey, p + Y * 1.17f, .23f, .23f, .087f, 6);
            }
        }

        // p is a bay threshold centre, m. d,f are wall and outward directions.
        // width,height are opening dimensions, m. id selects interior variation.
        void LoadingBay(V p, V d, V f, float width, float height, int id)
        {
            float half = width * .5f; // Opening half-width, m.
            float depth = 3.72f; // Recess depth, m.
            V a = p - d * half, b = p + d * half; // Jamb feet, m.
            V shift = -f * depth; // Recess displacement, m.
            V up = Y * height; // Opening height vector, m.

            Q(Black, a + shift, b + shift, b + up + shift, a + up + shift, f);
            Q(Cement, a, b, b + shift, a + shift, Y);
            Q(Grey, a + up, b + up, b + up + shift, a + up + shift, -Y);
            Q(Grey, a, a + shift, a + up + shift, a + up, d);
            Q(Grey, b, b + shift, b + up + shift, b + up, -d);

            for (int i = -1; i <= 1; i += 2) // i is a door jamb.
            {
                V q = p + d * (half * i) + f * .061f;
                // q is a protective steel jamb base, m.
                Solid(Metal, q + up * .5f, d * .084f, up * .5f, f * .097f);
                Solid(Yellow, q - d * (.184f * i) + Y * .44f,
                      d * .075f, Y * .44f, f * .076f);
            }

            Solid(Grey, p + up + Y * .174f + f * .122f,
                  d * (half + .135f), Y * .18f, f * .19f);
            for (int j = 0; j < 2; j++) // j is a fluorescent fixture.
            {
                V q = p - f * (1.01f + j * 1.6f) + up - Y * .093f;
                // q is the fixture centre, m.
                Solid(Lamp, q, d * .801f, Y * .038f, f * .093f);
            }

            if (id % 2 == 0)
            {
                V q = p + shift * .72f + d * (half * .49f); // Interior gear, m.
                Solid(Blue, q + Y * .365f, d * .53f, Y * .365f, f * .45f);
                Solid(Grey, q + Y * .766f, d * .57f, Y * .055f, f * .49f);
            }
        }

        // h is the mapped processing building.
        void Plant(SoundingPlan.House h)
        {
            V o = (h.A + h.B + h.C + h.D) * .25f + Y * .69f;
            // o is the loading floor centre, m.
            V d = Unit(h.B - h.A, -Z); // Long facade direction.
            V f = Left(d); // Cross-building direction.
            if (f.X < 0) f = -f;
            float length = V.Distance(h.A, h.B); // Building length, m.
            float width = V.Distance(h.B, h.C); // Building width, m.
            float height = h.Tall; // Eave height above floor, m.
            float rise = 2.52f; // Low ridge rise, m.
            V front = o + f * (width * .5f); // Water-facing wall foot, m.
            V back = o - f * (width * .5f); // Opposite wall foot, m.
            float half = length * .5f; // Half length, m.
            float bayTop = 4.24f; // Opening head elevation above floor, m.
            float k = Scale(Sheet); // Cladding repeat, m.

            Solid(Cement, o - Y * .48f, d * half, Y * .48f, f * (width * .5f));
            Face(Sheet, front - d * half + Y * bayTop,
                 front + d * half + Y * bayTop, front + d * half + Y * height,
                 front - d * half + Y * height, f,
                 0, length / k, bayTop / k, height / k);
            Face(Sheet, back - d * half, back + d * half,
                 back + d * half + Y * height, back - d * half + Y * height, -f,
                 0, length / k, 0, height / k);

            const int count = 6; // Loading divisions along the water facade.
            float pitch = length / count; // Repeated structural bay, m.
            for (int i = 0; i < count; i++) // i is a loading division.
            {
                float x = (i + .5f) * pitch - half; // Centreline station, m.
                V p = front + d * x; // Threshold centre, m.
                float opening = i == 0 || i == 5 ? 0 : 4.82f;
                // opening is clear loading width, m.

                if (opening > 0)
                {
                    for (int j = -1; j <= 1; j += 2) // j is a wall return.
                    {
                        V a = p + d * (opening * .5f * j);
                        V b = p + d * (pitch * .5f * j);
                        // a,b are cladding strip ends, m.
                        Face(Sheet, a, b, b + Y * bayTop, a + Y * bayTop, f,
                             (x + opening * .5f * j) / k,
                             (x + pitch * .5f * j) / k, 0, bayTop / k);
                    }
                    LoadingBay(p, d, f, opening, bayTop, i);
                }
                else
                {
                    Panel(Sheet, p + Y * (bayTop * .5f), d * (pitch * .5f),
                          Y * (bayTop * .5f), f);
                    if (i == 0) BuildingDoor(p, d, f, false);
                }
            }

            for (int i = 0; i < 14; i++) // i is an upstairs window.
            {
                float x = (i + .5f) * length / 14 - half; // Facade station, m.
                V p = front + d * x + Y * 6.42f; // Window centre, m.
                BuildingWindow(p, d, f, 1.39f, 1.08f, true);
            }

            for (int end = -1; end <= 1; end += 2) // end is a gable sign.
            {
                V g = d * end; // Gable normal.
                V p = o + g * half; // Gable wall foot, m.
                Panel(Sheet, p + Y * (height * .5f), f * (width * .5f),
                      Y * (height * .5f), g);
                for (int i = 0; i < 9; i++) // i is a side window.
                {
                    float x = width * ((i + .5f) / 9 - .5f);
                    // x is across-building coordinate, m.
                    BuildingWindow(p + f * x + Y * 6.39f, f, g, 1.27f, 1.03f, false);
                }
            }

            GableRoof(o, d, f, length, width, height, rise, Roof, Sheet, true);

            for (int i = 0; i < 5; i++) // i is a roof ventilation assembly.
            {
                float x = length * ((i + .6f) / 5.4f - .5f); // Ridge station, m.
                float offset = (i % 2 == 0 ? 1 : -1) * (4.3f + H(i, 271) * 5.6f);
                // offset is lateral roof position, m.
                float elevation = height + rise * (1 - Abs(offset) / (.5f * width));
                // elevation is local roof height, m.
                V p = o + d * x + f * offset + Y * (elevation - .16f);
                // p is the flashing base, m.
                Solid(Metal, p + Y * .275f, d * .74f, Y * .275f, f * .618f);
                Drum(Metal, p + Y * .52f, .297f, .297f, .91f, 8);
                Drum(Grey, p + Y * 1.43f, .464f, .403f, .174f, 8);
            }

            for (int i = 0; i < 3; i++) // i is a pipe riser.
            {
                V p = front + d * (-half + 1.04f + .43f * i) + f * .19f;
                // p is the pipe base, m.
                float top = height + .84f + .42f * H(i, 275); // Riser height, m.
                Rod(Metal, p, p + Y * top, .078f, 6);
                Rod(Metal, p + Y * top, p + Y * top - f * 1.29f, .078f, 6);
            }
        }

        void Architecture()
        {
            group = Fixed;
            for (int i = 0; i < SoundingPlan.Houses.Length; i++)
                // i is a building source index.
            {
                SoundingPlan.House house = SoundingPlan.Houses[i]; // Chart building.
                if (!NearWater(house)) continue;
                if (V.Distance(house.B, P(239.7f, 64.5f)) < .1f) // The map lays this one's edge on a float.
                    house = new SoundingPlan.House(house.Name, house.Tall, house.A, house.B + Z * 1.75f, house.C + Z * 1.75f, house.D);
                if (house.Name == "Icicle Seafoods, Inc.") Plant(house);
                else HarborHouse(house, i);
            }
        }

        // Boats. Longitudinal coordinates run from the transom toward the stem.
        // All hulls use the original berth envelopes. The stem is the foremost
        // station and every submerged station is set back from that station.

        enum Kind
        {
            Seiner,       // Purse seiner with net gear and stern skiff.
            Tender,       // Longliner or tender with a covered working deck.
            Aluminium,    // Welded aluminum utility boat.
            Troller,      // Wooden trolling vessel.
            Cruiser,      // Low cabin cruiser.
            Sport,        // Raised fishing cabin.
            Sail          // Sailing boat with a covered boom.
        }

        sealed class Boat
        {
            internal Kind Type; // Vessel family.
            internal int Seed; // Deterministic variation address.
            internal V O; // Midship waterline centre, m.
            internal V D; // Forward unit direction.
            internal V S; // Transverse unit direction.
            internal float Length; // Overall hull length, m.
            internal float Beam; // Maximum hull breadth, m.
            internal float Draft; // Maximum submerged depth, m.
            internal float Free; // Amidships rail elevation, m.
            internal string Paint; // Hull finish.
            internal string Band; // Principal stripe finish.
            internal string House; // Wheelhouse finish.
            internal bool Close; // Fish dock detail flag.
            internal bool Commercial; // Commercial construction flag.
            internal int DockSide; // Transverse sign toward the fish dock.
            internal int Style; // Small craft equipment arrangement.
            internal int BerthIndex; // Sequential accepted vessel index.

            // x is the station from midships, y is elevation and z is the
            // transverse offset. All three coordinates are in metres.
            internal V At(float x, float y, float z) =>
                O + D * x + Y * y + S * z;
        }

        readonly List<Boat> boatPlans = new List<Boat>();
        // boatPlans contains accepted hulls before detail allocation.

        const int BoatLimit = 110000; // Fleet triangle allowance.
        int boatEnd; // Exclusive triangle counter for the current vessel.

        // n is the cost of a complete optional assembly, triangles.
        bool BoatRoom(int n) => triangles + n <= boatEnd;

        // s is finish. a,b are endpoints, m. r is radius, m.
        // n is the number of radial facets. Exposed thick rods have closed ends.
        void MarineRod(string s, V a, V b, float r, int n = 3)
        {
            if (V.DistanceSquared(a, b) < .000001f) return;
            Rod(s, a, b, r, n, r > .02f);
        }

        // s is finish. a,b,c,d are a sheet perimeter, m. f is its first normal.
        void MarineSheet(string s, V a, V b, V c, V d, V f)
        {
            Q(s, a, b, c, d, f);
            Q(s, a, b, c, d, -f);
        }

        // s is finish. a,b are endpoints, m. half is a transverse half-width, m.
        // f selects the outward face of a narrow applied strip.
        void MarineStrip(string s, V a, V b, V half, V f)
        {
            Q(s, a - half, b - half, b + half, a + half, f);
        }

        // p is the centre, m. r is the equatorial radius, m. h is half-height, m.
        // s is the finish. n is the radial count. layers is the latitude count.
        // This revolved form has smooth shared normals at all latitude circles.
        void MarineBall(V p, float r, float h, string s, int n, int layers)
        {
            for (int j = 0; j < layers; j++) // j is a latitude interval.
            {
                float a = PI * (j / (float)layers - .5f);
                float b = PI * ((j + 1f) / layers - .5f);
                // a,b are the latitude limits, radians.
                float wa = j == 0 ? 0 : Cos(a);
                float wb = j + 1 == layers ? 0 : Cos(b);
                // wa,wb are normalized circle radii.
                float ya = Sin(a), yb = Sin(b); // Relative elevations.

                for (int i = 0; i < n; i++) // i is a longitude interval.
                {
                    V l = Rad(Turn * i / n);
                    V t = Rad(Turn * ((i + 1) % n) / n);
                    // l,t are the two horizontal radial unit directions.
                    V c = p + l * (r * wa) + Y * (h * ya);
                    V d = p + t * (r * wa) + Y * (h * ya);
                    V e = p + t * (r * wb) + Y * (h * yb);
                    V g = p + l * (r * wb) + Y * (h * yb);
                    // c,d,e,g are the four latitude cell corners, m.
                    V n0 = l * (wa / r) + Y * (ya / h);
                    V n1 = t * (wa / r) + Y * (ya / h);
                    V n2 = t * (wb / r) + Y * (yb / h);
                    V n3 = l * (wb / r) + Y * (yb / h);
                    // n0,n1,n2,n3 are ellipsoid surface normal directions.
                    V f = n0 + n1 + n2 + n3; // Overall external direction.
                    float u0 = i / (float)n, u1 = (i + 1f) / n;
                    float v0 = j / (float)layers, v1 = (j + 1f) / layers;
                    // u0,u1,v0,v1 are normalized surface coordinates.
                    T(s, c, d, e, f, new UV(u0, v0), new UV(u1, v0),
                      new UV(u1, v1), n0, n1, n2);
                    T(s, c, e, g, f, new UV(u0, v0), new UV(u1, v1),
                      new UV(u0, v1), n0, n2, n3);
                }
            }
        }

        // p is a pile base centre, m. d,s are horizontal unit axes.
        // length,width,height are the net heap envelope dimensions, m.
        // seed is a variation address. count is the perimeter sample count.
        void NetHeap(V p, V d, V s, float length, float width, float height,
                     int seed, int count)
        {
            V[] foot = new V[count]; // Lower net perimeter, m.
            V[] shoulder = new V[count]; // Broken middle perimeter, m.
            V[] crest = new V[count]; // Folded upper perimeter, m.
            V peak = p + d * (.052f * length) - s * (.081f * width) +
                     Y * (.91f * height); // Central folded crown, m.

            for (int i = 0; i < count; i++) // i is a net fold.
            {
                float a = Turn * (i + .15f * R(seed, 30 + i)) / count;
                // a is the irregular fold bearing, radians.
                V radius = d * (Cos(a) * length * .5f) +
                           s * (Sin(a) * width * .5f);
                // radius is an elliptical perimeter vector, m.
                foot[i] = p + radius * (.84f + .16f * H(seed, 50 + i));
                shoulder[i] = p + radius * (.69f + .23f * H(seed, 80 + i)) +
                              Y * height * (.26f + .37f * H(seed, 100 + i));
                crest[i] = p + radius * (.27f + .37f * H(seed, 130 + i)) +
                           Y * height * (.56f + .44f * H(seed, 160 + i));
            }

            for (int i = 0; i < count; i++) // i is an exposed net panel.
            {
                int j = (i + 1) % count; // Following fold index.
                V f = Unit(Flat(foot[i] + foot[j] - p * 2), d);
                // f is the outboard normal.
                Q(Black, foot[i], foot[j], shoulder[j], shoulder[i], f + Y * .3f);
                Q(Black, shoulder[i], shoulder[j], crest[j], crest[i], f + Y);
                Tri(Black, crest[i], crest[j], peak, Y);
            }
        }

        static readonly float[] Stations =
            { 0, .105f, .245f, .415f, .59f, .735f, .855f, .946f, 1 };
        // Stations are fractions of length measured from the transom.

        static readonly float[] SeineWidths =
            { .793f, .932f, .991f, 1, .997f, .932f, .731f, .387f, 0 };
        // SeineWidths are rail half-breadth fractions.
        static readonly float[] TenderWidths =
            { .891f, .972f, 1, 1, .972f, .879f, .666f, .352f, 0 };
        // TenderWidths are rail half-breadth fractions.
        static readonly float[] AlloyWidths =
            { .91f, .982f, 1, 1, .966f, .85f, .59f, .273f, 0 };
        // AlloyWidths are rail half-breadth fractions.
        static readonly float[] TrollWidths =
            { .61f, .81f, .952f, 1, .99f, .884f, .646f, .321f, 0 };
        // TrollWidths are rail half-breadth fractions.
        static readonly float[] CruiserWidths =
            { .822f, .946f, 1, 1, .941f, .792f, .554f, .27f, 0 };
        // CruiserWidths are rail half-breadth fractions.
        static readonly float[] SportWidths =
            { .91f, .986f, 1, .994f, .94f, .803f, .557f, .278f, 0 };
        // SportWidths are rail half-breadth fractions.
        static readonly float[] SailWidths =
            { .52f, .751f, .926f, 1, .945f, .768f, .491f, .231f, 0 };
        // SailWidths are rail half-breadth fractions.

        // type is a vessel family. Result is a dimensionless station table.
        static float[] Widths(Kind type)
        {
            switch (type)
            {
                case Kind.Seiner: return SeineWidths;
                case Kind.Tender: return TenderWidths;
                case Kind.Aluminium: return AlloyWidths;
                case Kind.Troller: return TrollWidths;
                case Kind.Sport: return SportWidths;
                case Kind.Sail: return SailWidths;
                default: return CruiserWidths;
            }
        }

        // b is a vessel. t is the normalized longitudinal station.
        // Result is the fair half-breadth at the rail, m.
        static float Breadth(Boat b, float t)
        {
            float[] w = Widths(b.Type); // Normalized offset table.
            int i = 0; // Lower station index.
            while (i < 7 && t > Stations[i + 1]) i++;
            float x = Sat((t - Stations[i]) / (Stations[i + 1] - Stations[i]));
            // x is the local station fraction.
            float a = w[Math.Max(0, i - 1)], c = w[i];
            float d = w[i + 1], e = w[Math.Min(8, i + 2)];
            // a,c,d,e are consecutive tabulated half-breadth fractions.
            float m = .5f * (d - a), n = .5f * (e - c);
            // m,n are local cubic tangents.
            if (i == 7) n = d - c;
            float result = c + x * (m + x * (3 * (d - c) - 2 * m - n +
                           x * (2 * (c - d) + m + n)));
            // result is the interpolated half-breadth fraction.
            return b.Beam * .5f * Max(Min(c, d), Min(Max(c, d), result));
        }

        // type is the hull family. seed is its variation address.
        // o is the waterline centre, m. d is forward. length is overall length, m.
        // close enables the six detailed working dock vessels.
        static Boat MakeBoat(Kind type, int seed, V o, V d, float length, bool close)
        {
            Boat b = new Boat
            {
                Type = type,
                Seed = seed,
                O = o,
                D = Unit(d, X),
                Length = length,
                Close = close,
                Paint = White,
                House = White,
                Band = Blue,
                Style = (int)(H(seed, 640) * 7)
            }; // Proposed hull and finish.
            b.S = Left(b.D);

            switch (type)
            {
                case Kind.Seiner:
                    b.Beam = length * (.298f + .017f * H(seed, 402));
                    b.Draft = 2;
                    b.Free = 1.43f + .105f * H(seed, 403);
                    b.Band = Red;
                    b.Commercial = true;
                    break;
                case Kind.Tender:
                    b.Beam = length * (.277f + .019f * H(seed, 402));
                    b.Draft = 1.68f;
                    b.Free = 1.34f + .14f * H(seed, 403);
                    b.Paint = Grey;
                    b.House = H(seed, 409) < .38f ? Grey : White;
                    b.Band = H(seed, 405) < .62f ? Red : Blue;
                    b.Commercial = true;
                    break;
                case Kind.Aluminium:
                    b.Beam = length * .319f;
                    b.Draft = .83f;
                    b.Free = .96f;
                    b.Paint = Metal;
                    b.House = Metal;
                    b.Band = Black;
                    b.Commercial = true;
                    break;
                case Kind.Troller:
                    b.Beam = length * .294f;
                    b.Draft = 1.34f;
                    b.Free = 1.13f;
                    b.Band = Black;
                    b.Commercial = true;
                    break;
                case Kind.Sail:
                    b.Beam = length * .301f;
                    b.Draft = 1.18f;
                    b.Free = .77f;
                    b.Band = H(seed, 405) < .6f ? Blue : Teal;
                    break;
                case Kind.Sport:
                    b.Beam = length * .337f;
                    b.Draft = .5f;
                    b.Free = .76f;
                    b.Band = H(seed, 405) < .66f ? Blue : Red;
                    break;
                default:
                    b.Beam = length * .328f;
                    b.Draft = .5f;
                    b.Free = .674f;
                    b.Band = H(seed, 405) < .54f ? Blue :
                             H(seed, 407) < .5f ? Black : Red;
                    break;
            }

            if (!b.Commercial)
            {
                float paint = H(seed, 641); // Small boat finish sample.
                if (paint < .125f)
                {
                    b.Paint = Metal;
                    b.House = Grey;
                }
                else if (paint < .225f) b.Paint = Grey;
                else if (paint < .325f) b.Paint = Teal;
            }
            return b;
        }

        // b is a vessel. t is normalized position. Result is cap elevation, m.
        static float Sheer(Boat b, float t)
        {
            float aft = Max(0, (.39f - t) / .39f); // Stern rise fraction.
            float fore = Max(0, (t - .445f) / .555f); // Forward sheer fraction.
            float lift = b.Type == Kind.Seiner ? 1.53f :
                         b.Type == Kind.Tender ? 1.21f :
                         b.Type == Kind.Troller ? .97f :
                         b.Type == Kind.Aluminium ? .71f :
                         b.Type == Kind.Sail ? .273f : .397f;
            // lift is the bow rise above amidships, m.
            return b.Free + aft * aft * (b.Commercial ? .155f : .083f) +
                   lift * fore * fore * (1.16f - .16f * fore);
        }

        // b is a vessel. t is normalized station. Result is working deck height, m.
        static float WorkFloor(Boat b, float t)
        {
            float drop = b.Type == Kind.Seiner ? .815f :
                         b.Type == Kind.Tender ? .782f :
                         b.Type == Kind.Aluminium ? .592f : .699f;
            // drop is working bulwark depth, m.
            float fore = Smooth(.77f, .932f, t); // Raised foredeck transition.
            float aft = Max(0, (.22f - t) / .22f); // Aft deck spring fraction.
            float level = b.Free - drop + .073f * aft * aft;
            // level is the after working deck elevation, m.
            return Mix(level, Sheer(b, t) - .16f, fore);
        }

        // b is a hull. t is normalized station. side is the transverse sign.
        // level selects keel, bilge, boot top, hollow flare, band foot, rail,
        // inboard cap or deck edge respectively.
        static V HullPoint(Boat b, float t, int side, int level)
        {
            float x = (t - .5f) * b.Length; // Upper station, m.
            float width = Breadth(b, t); // Local half-breadth, m.
            float rail = Sheer(b, t); // Rail elevation, m.
            float fore = Sat((t - .53f) / .47f); // Forebody fraction.
            float stern = Sat((.26f - t) / .26f); // Afterbody fraction.
            float rake = b.Type == Kind.Seiner ? 1.44f :
                         b.Type == Kind.Tender ? 1.31f :
                         b.Type == Kind.Troller ? 1.02f :
                         b.Commercial ? .88f : .705f;
            // rake is horizontal separation of stem at water and rail, m.
            float set = rake * fore * fore * (.66f + .34f * fore);
            // set is local underwater setback, m.
            float boot = b.Commercial ? .194f : .096f; // Boot-top elevation, m.

            if (level == 0)
                return b.At(x - 1.115f * set,
                            -b.Draft * (1 - .745f * fore * fore -
                                        .341f * stern * stern), 0);

            if (level == 1)
                return b.At(x - 1.053f * set,
                            -b.Draft * (.48f - .287f * fore * fore),
                            side * width * (.665f - .178f * fore));

            if (level == 2)
                return b.At(x - set, boot,
                            side * width * (.87f - .264f * fore * fore));

            if (level == 3)
                return b.At(x - set * .644f,
                            Mix(boot, rail, .424f),
                            side * width * (.917f - .214f * fore * fore));

            if (level == 4)
                return b.At(x - set * .053f, rail - .116f,
                            side * width * (.989f - .017f * fore));

            if (level == 5)
                return b.At(x, rail, side * width);

            float inner = Max(0, width - Min(.114f, width * .22f));
            // inner is inboard rail half-breadth, m.
            float returnX = .114f * Sat(1 - t / .105f) -
                            .074f * fore * fore;
            // returnX keeps the inner face behind the stem and transom, m.
            if (level == 6)
                return b.At(x + returnX, rail + .021f, side * inner);

            V shell = Skin(b, side, t, WorkFloor(b, t), 0) - b.O; // Shell at deck height, m from midships.
            return b.At(V.Dot(shell, b.D) + returnX, WorkFloor(b, t),
                        side * Max(0, Abs(V.Dot(shell, b.S)) - .075f - .045f * fore));
        }

        // b is a vessel. index is a longitudinal sample index.
        // count is the number of rail intervals.
        static float HullStation(Boat b, int index, int count)
        {
            if (index >= count) return 1;
            if (!b.Close) return Stations[index];
            int i = index / 2; // Original source interval.
            return (index & 1) == 0 ? Stations[i] :
                   (Stations[i] + Stations[i + 1]) * .5f;
        }

        // b is a vessel. side selects a flank. t is the station fraction.
        // lower,upper select the two section levels.
        static V FlankNormal(Boat b, int side, float t, int lower, int upper)
        {
            float a = Max(0, t - .012f), c = Min(1, t + .012f);
            // a,c are neighboring tangent sample fractions.
            V along = HullPoint(b, c, side, upper) - HullPoint(b, a, side, upper);
            V rise = HullPoint(b, t, side, upper) - HullPoint(b, t, side, lower);
            // along,rise are the local hull section tangents, m.
            return Unit(V.Cross(along, rise) * side, b.S * side);
        }

        // b is a vessel. side is a flank. t is longitudinal fraction.
        // y is the target elevation, m. proud is the outward trim offset, m.
        static V Skin(Boat b, int side, float t, float y, float proud)
        {
            int low = 2; // Lower strake index.
            if (y < HullPoint(b, t, side, 2).Y) low = 1;
            else if (y > HullPoint(b, t, side, 4).Y) low = 4;
            else if (y > HullPoint(b, t, side, 3).Y) low = 3;
            V a = HullPoint(b, t, side, low);
            V c = HullPoint(b, t, side, low + 1);
            // a,c are the selected strake endpoints, m.
            float fraction = Sat((y - a.Y) / Max(.001f, c.Y - a.Y));
            // fraction is the vertical interpolation weight.
            return V.Lerp(a, c, fraction) + b.S * (side * proud);
        }

        // b is a vessel. side is a flank. a,c are station fractions.
        // drop is the distance below the rail, m. height is the strip height, m.
        // proud is its outward displacement, m. mat is the applied finish.
        void HullStripe(Boat b, int side, float a, float c, float drop,
                        float height, float proud, string mat)
        {
            float l = Sheer(b, a) - drop, r = Sheer(b, c) - drop;
            // l,r are the upper stripe elevations, m.
            V p = Skin(b, side, a, l - height, proud);
            V q = Skin(b, side, c, r - height, proud);
            V u = Skin(b, side, c, r, proud);
            V v = Skin(b, side, a, l, proud);
            // p,q,u,v are the stripe corners, m.
            Q(mat, p, q, u, v, b.S * side + b.D * Max(0, c - .65f));
        }

        // b is a vessel. side selects a flank. t is the aperture station.
        // width,height are the visible opening dimensions, m.
        // y is its absolute elevation, m. mat is the recess finish.
        void HullOpening(Boat b, int side, float t, float width, float height,
                         float y, string mat)
        {
            float l = t - width * .5f / b.Length;
            float r = t + width * .5f / b.Length;
            // l,r are the opening's longitudinal station limits.
            Q(mat, Skin(b, side, l, y - height * .5f, .019f),
              Skin(b, side, r, y - height * .5f, .019f),
              Skin(b, side, r, y + height * .5f, .019f),
              Skin(b, side, l, y + height * .5f, .019f), b.S * side);
        }

        // b is a commercial hull. The deck closes against the inner bulwark.
        // At the bow the cap, inner return and stem converge on the centre plane.
        void Hull(Boat b)
        {
            int count = b.Close ? 16 : 8; // Longitudinal intervals.
            int[] levels = b.Close ? new[] { 0, 1, 2, 3, 4, 5, 6, 7 } :
                                     new[] { 0, 2, 3, 4, 5, 6, 7 };
            // levels are the active hull section rings.
            string bottom = b.Type == Kind.Troller || b.Type == Kind.Tender ?
                            Red : Black; // Antifouling finish.

            for (int side = -1; side <= 1; side += 2) // side is a hull flank.
            {
                for (int i = 0; i < count; i++) // i is a station interval.
                {
                    float t0 = HullStation(b, i, count);
                    float t1 = HullStation(b, i + 1, count);
                    // t0,t1 are station fractions.
                    for (int j = 1; j < levels.Length; j++)
                        // j is a section strake index.
                    {
                        int lo = levels[j - 1], hi = levels[j];
                        // lo,hi are section levels.
                        V a = HullPoint(b, t0, side, lo);
                        V c = HullPoint(b, t1, side, lo);
                        V e = HullPoint(b, t1, side, hi);
                        V g = HullPoint(b, t0, side, hi);
                        // a,c,e,g are ordered strake corners, m.
                        string mat = hi <= 2 ? bottom :
                                     hi == 5 ? b.Band :
                                     hi == 6 ? White :
                                     hi == 7 ? Grey : b.Paint;
                        // mat is the strake finish.
                        V l = FlankNormal(b, side, t0, lo, hi);
                        V r = FlankNormal(b, side, t1, lo, hi);
                        // l,r are the fair longitudinal shading normals.
                        V f = hi == 6 ? Y : hi == 7 ?
                              -b.S * side - b.D * Max(0, t1 - .6f) :
                              l + r;
                        // f points away from the hull or toward the enclosed deck.
                        if (hi >= 6)
                        {
                            Q(mat, a, c, e, g, f);
                        }
                        else
                        {
                            float k = Scale(mat); // Material repeat width, m.
                            float u = t0 * b.Length / k, v = t1 * b.Length / k;
                            // u,v are longitudinal texture coordinates, repeats.
                            T(mat, a, c, e, f, new UV(u, a.Y / k),
                              new UV(v, c.Y / k), new UV(v, e.Y / k), l, r, r);
                            T(mat, a, e, g, f, new UV(u, a.Y / k),
                              new UV(v, e.Y / k), new UV(u, g.Y / k), l, r, l);
                        }
                    }

                    HullStripe(b, side, t0, t1, .171f, .045f, .014f,
                               b.Type == Kind.Troller ? White : b.Band);

                    if (b.Close)
                    {
                        float y0 = Sheer(b, t0) - .316f;
                        float y1 = Sheer(b, t1) - .316f;
                        // y0,y1 are the rubber rubbing rail levels, m.
                        V a = Skin(b, side, t0, y0, .016f);
                        V c = Skin(b, side, t1, y1, .016f);
                        V d = Skin(b, side, t1, y1 - .089f, .016f);
                        V e = Skin(b, side, t0, y0 - .089f, .016f);
                        // a,c,d,e are guard outer corners, m.
                        V back = -b.S * (side * .036f); // Guard return, m.
                        Q(Black, a, c, d, e, b.S * side);
                        Q(Black, a, c, c + back, a + back, Y);
                        Q(Black, e, d, d + back, e + back, -Y);
                    }
                }

                int ports = b.Close ? 7 : 3; // Number of freeing ports.
                for (int j = 0; j < ports; j++) // j is an opening.
                {
                    float t = .071f + j * (.407f / Max(1, ports - 1));
                    // t is the opening station fraction.
                    float y = WorkFloor(b, t) + .113f; // Opening centre, m.
                    HullOpening(b, side, t, b.Close ? .344f : .397f, .095f,
                                y, Black);
                }

                float hawse = .841f; // Bow hawse station fraction.
                float hole = Sheer(b, hawse) - .516f; // Hawse centre height, m.
                HullOpening(b, side, hawse, .27f, .191f, hole, Metal);
                HullOpening(b, side, hawse, .165f, .123f, hole, Black);

                V a0 = Skin(b, side, hawse - .0037f, hole - .077f, .018f);
                V a1 = Skin(b, side, hawse + .0031f, hole - .077f, .018f);
                V a2 = Skin(b, side, hawse - .0048f, hole - .333f, .018f);
                // a0,a1,a2 are the tapered oxide run corners, m.
                Tri(Brown, a0, a1, a2, b.S * side);
            }

            for (int i = 0; i < count; i++) // i is a working deck interval.
            {
                float a = HullStation(b, i, count);
                float c = HullStation(b, i + 1, count);
                // a,c are normalized station limits.
                Q(c > .83f ? White : Grey,
                  HullPoint(b, a, -1, 7), HullPoint(b, c, -1, 7),
                  HullPoint(b, c, 1, 7), HullPoint(b, a, 1, 7), Y);
            }

            V centre = b.At(-b.Length * .5f, .194f, 0);
            // centre is the transom boot-top midpoint, m.
            for (int side = -1; side <= 1; side += 2) // side is a transom half.
            {
                for (int i = 1; i < levels.Length; i++) // i is a transom strake.
                {
                    int lo = levels[i - 1], hi = levels[i]; // Ring indices.
                    if (hi > 5) break;
                    Tri(hi <= 2 ? bottom : b.Paint, centre,
                        HullPoint(b, 0, side, lo), HullPoint(b, 0, side, hi), -b.D);
                }
            }
            Tri(b.Paint, centre, HullPoint(b, 0, -1, 5),
                HullPoint(b, 0, 1, 5), -b.D);
            Q(White, HullPoint(b, 0, -1, 5), HullPoint(b, 0, 1, 5),
              HullPoint(b, 0, 1, 6), HullPoint(b, 0, -1, 6), Y);
            Q(Grey, HullPoint(b, 0, -1, 6), HullPoint(b, 0, 1, 6),
              HullPoint(b, 0, 1, 7), HullPoint(b, 0, -1, 7), b.D);

            if (b.Close)
            {
                V a = b.At(-b.Length * .5f - .012f, b.Free - .093f, 0);
                // a is the transom rubbing strip centre, m.
                Panel(Black, a, b.S * (Breadth(b, 0) * .965f), Y * .042f, -b.D);
            }
        }

        // b is a small boat. i is a station index. side is the transverse sign.
        // level selects keel, chine or gunwale.
        static V SmallPoint(Boat b, int i, int side, int level)
        {
            float t = Stations[i]; // Normalized length.
            float x = (t - .5f) * b.Length; // Station coordinate, m.
            float half = Widths(b.Type)[i] * b.Beam * .5f; // Half-breadth, m.
            float fore = Max(0, (t - .58f) / .42f); // Bow fraction.
            float aft = Max(0, (.25f - t) / .25f); // Stern fraction.
            if (level == 0)
                return b.At(x - .71f * fore * fore,
                            -b.Draft * (1 - .61f * fore * fore - .28f * aft),
                            0);
            if (level == 1)
                return b.At(x - .47f * fore * fore, .052f + .196f * fore * fore,
                            half * (.834f - .16f * fore) * side);
            return b.At(x, Sheer(b, t), half * side);
        }

        // b is a small vessel. i is an aft station. side is its transverse sign.
        static V CockpitPoint(Boat b, int i, int side)
        {
            V edge = SmallPoint(b, i, side, 2); // Gunwale point, m.
            V chine = SmallPoint(b, i, side, 1); // Lower side corner, m.
            V shell = V.Lerp(edge, chine, Sat(.5f / Max(.5f, edge.Y - chine.Y)));
            // shell is the side at cockpit floor height, m.
            return shell - b.S * (side * .06f) + b.D * (i == 0 ? .081f : 0);
        }

        // b is a small vessel. Its aft well is open to the rail and closed below.
        void SmallHull(Boat b)
        {
            for (int side = -1; side <= 1; side += 2) // side is a hull flank.
            {
                for (int i = 0; i < 8; i++) // i is a longitudinal interval.
                {
                    V a = SmallPoint(b, i, side, 0);
                    V c = SmallPoint(b, i + 1, side, 0);
                    V e = SmallPoint(b, i + 1, side, 1);
                    V g = SmallPoint(b, i, side, 1);
                    V l = SmallPoint(b, i, side, 2);
                    V r = SmallPoint(b, i + 1, side, 2);
                    // a,c,e,g,l,r are keel, chine and rail points, m.
                    V f = b.S * side + b.D * Max(0, Stations[i + 1] - .61f);
                    // f is the exterior side normal.
                    Q(b.Band, a, c, e, g, f - Y);
                    Q(b.Paint, g, e, r, l, f);

                    if (i < 2)
                        Q(Grey, l, r, CockpitPoint(b, i + 1, side),
                          CockpitPoint(b, i, side), -b.S * side);
                }
            }

            for (int i = 0; i < 8; i++) // i is a deck or cockpit interval.
            {
                if (i < 2)
                    Q(Grey, CockpitPoint(b, i, -1), CockpitPoint(b, i + 1, -1),
                      CockpitPoint(b, i + 1, 1), CockpitPoint(b, i, 1), Y);
                else
                    Q(White, SmallPoint(b, i, -1, 2), SmallPoint(b, i + 1, -1, 2),
                      SmallPoint(b, i + 1, 1, 2), SmallPoint(b, i, 1, 2), Y);
            }

            V keel = SmallPoint(b, 0, 1, 0); // Aft keel point, m.
            V a0 = SmallPoint(b, 0, -1, 1), a1 = SmallPoint(b, 0, 1, 1);
            V c0 = SmallPoint(b, 0, -1, 2), c1 = SmallPoint(b, 0, 1, 2);
            // a0,a1,c0,c1 are the transom corners, m.
            Tri(b.Band, keel, a0, a1, -b.D);
            Q(b.Paint, a0, a1, c1, c0, -b.D);
            Q(Grey, c0, c1, CockpitPoint(b, 0, 1),
              CockpitPoint(b, 0, -1), b.D);
            Q(White, CockpitPoint(b, 2, -1), CockpitPoint(b, 2, 1),
              SmallPoint(b, 2, 1, 2), SmallPoint(b, 2, -1, 2), -b.D);
        }

        // a,c,e,g are a quadrilateral wall cell, m. f faces outdoors.
        // trim is the frame finish. detailed selects chamfered recessed glazing.
        void MarineWindow(V a, V c, V e, V g, V f, string trim, bool detailed)
        {
            float width = Max(.1f, V.Distance(a, c)); // Lower cell width, m.
            float height = Max(.1f, V.Distance(a, g)); // Cell height, m.
            float sx = Min(.24f, .063f / width); // Vertical post width fraction.
            float sy = Min(.22f, .065f / height); // Sill width fraction.

            // u,v are normalized wall-cell coordinates. Result is a world point, m.
            V Point(float u, float v) =>
                V.Lerp(V.Lerp(a, c, u), V.Lerp(g, e, u), v);

            V p0 = Point(sx, sy), p1 = Point(1 - sx, sy);
            V p2 = Point(1 - sx, 1 - sy), p3 = Point(sx, 1 - sy);
            // p0,p1,p2,p3 are nominal frame inside corners, m.
            if (!detailed)
            {
                Q(trim, a, c, p1, p0, f);
                Q(trim, c, e, p2, p1, f);
                Q(trim, e, g, p3, p2, f);
                Q(trim, g, a, p0, p3, f);
                Q(Glass, p0, p1, p2, p3, f);
                return;
            }

            float rx = Min(.105f, .057f / width);
            float ry = Min(.105f, .057f / height);
            // rx,ry are the chamfer fractions.
            V[] edge =
            {
                Point(sx + rx, sy), Point(1 - sx - rx, sy),
                Point(1 - sx, sy + ry), Point(1 - sx, 1 - sy - ry),
                Point(1 - sx - rx, 1 - sy), Point(sx + rx, 1 - sy),
                Point(sx, 1 - sy - ry), Point(sx, sy + ry)
            }; // Eight-sided opening with rounded-looking corners, m.
            V[] outer = { a, c, c, e, e, g, g, a };
            // outer contains the corresponding surrounding wall corners, m.
            V recess = -Unit(f, X) * .042f; // Glazing setback, m.
            V centre = Point(.5f, .5f) + recess; // Glass centre, m.

            for (int i = 0; i < 8; i++) // i is a frame segment.
            {
                int j = (i + 1) % 8; // Next opening corner.
                Q(trim, outer[i], outer[j], edge[j], edge[i], f);
                Q(Metal, edge[i], edge[j], edge[j] + recess, edge[i] + recess,
                  centre - edge[i]);
                Tri(Glass, centre, edge[i] + recess, edge[j] + recess, f);
            }
        }

        // b is a vessel. x0,x1 are longitudinal limits, m. half is half-width, m.
        // floor and top are absolute elevations, m. bow is the front crown, m.
        // rake is upper-window displacement toward the stern, m.
        void Wheelhouse(Boat b, float x0, float x1, float half,
                        float floor, float top, float bow, float rake)
        {
            int fronts = b.Type == Kind.Aluminium ? 3 : 5;
            // fronts is the number of turning windshield facets.
            int count = fronts + 3; // Perimeter corner count.
            V[] ring = new V[count]; // Lower house outline, m.
            ring[0] = b.At(x0, 0, -half);
            for (int i = 0; i <= fronts; i++) // i is a windshield junction.
            {
                float t = i / (float)fronts; // Across-front fraction.
                float angle = (t - .5f) * 1.72f; // Front sweep, radians.
                float z = half * Sin(angle) / Sin(.86f); // Transverse position, m.
                float x = x1 - bow * (1 - Cos(angle)) / (1 - Cos(.86f));
                // x is the curved front longitudinal station, m.
                ring[i + 1] = b.At(x, 0, z);
            }
            ring[count - 1] = b.At(x0, 0, half);

            float sill = top - .982f; // Window belt lower edge, m.
            float lintel = top - .195f; // Window belt upper edge, m.
            V centre = b.At((x0 + x1) * .5f, 0, 0); // Horizontal house centre, m.

            // index selects a perimeter corner. y is absolute height, m.
            V Corner(int index, float y)
            {
                float front = index == 0 || index == count - 1 ? 0 : 1;
                // front is the local rake influence.
                return ring[index] + Y * y -
                       b.D * (front * rake * Sat((y - sill) / (lintel - sill)));
            }

            V[] roof = new V[count]; // Deep visor upper edge, m.
            V[] soffit = new V[count]; // Visor underside edge, m.
            V roofCentre = centre + Y * (top + .133f) - b.D * (.5f * rake);
            // roofCentre is the crown point, m.

            for (int i = 0; i < count; i++) // i is a wall facet.
            {
                int j = (i + 1) % count; // Following facet corner.
                V a = Corner(i, floor), c = Corner(j, floor);
                V l = Corner(i, sill), r = Corner(j, sill);
                V p = Corner(i, lintel), q = Corner(j, lintel);
                V e = Corner(i, top), g = Corner(j, top);
                // a,c,l,r,p,q,e,g are the wall course ends, m.
                V f = Unit(V.Cross(c - a, Y), b.D);
                // f is the proposed external facade normal.
                if (V.Dot(f, Flat((a + c) * .5f - centre)) < 0) f = -f;

                Q(b.House, a, c, r, l, f);
                Q(b.House, p, q, g, e, f);

                bool side = i == 0 || i == count - 2;
                // side marks a long wheelhouse side.
                bool back = i == count - 1; // After wheelhouse wall flag.
                int lights = side ? (b.Close ? 4 : 2) : back ? 2 : 1;
                // lights is the number of separate openings on this facet.

                for (int k = 0; k < lights; k++) // k is an individual light.
                {
                    float u = k / (float)lights, v = (k + 1f) / lights;
                    // u,v are the opening cell limits.
                    MarineWindow(V.Lerp(l, r, u), V.Lerp(l, r, v),
                                 V.Lerp(p, q, v), V.Lerp(p, q, u), f,
                                 b.House, b.Close && !back);
                }

                V displacement = Flat(e - centre); // Visor radial offset, m.
                V outboard = Unit(displacement, b.S); // Visor extension direction.
                float over = i == 0 || i == count - 1 ? .176f : .309f;
                // over is the local roof projection, m.
                soffit[i] = e + outboard * over;
                roof[i] = soffit[i] + Y * .134f;
            }

            for (int i = 0; i < count; i++) // i is a visor facet.
            {
                int j = (i + 1) % count; // Next roof corner.
                V f = Flat(roof[i] + roof[j] - centre * 2);
                // f points out from the roof edge.
                Tri(White, roofCentre, roof[i], roof[j], Y);
                Q(Grey, soffit[i], soffit[j], roof[j], roof[i], f);
                Q(White, Corner(i, top), Corner(j, top),
                  soffit[j], soffit[i], -Y);
            }

            if (b.Close)
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a wheelhouse flank.
                {
                    V f = b.S * side; // Outboard direction.
                    float z = side * (half + .036f); // Handrail offset, m.
                    V a = b.At(x0 + .16f, sill - .232f, z);
                    V c = b.At(x1 - bow - .23f, sill - .232f, z);
                    // a,c are the handrail ends, m.
                    MarineRod(Metal, a, c, .023f, 4);
                    MarineRod(Metal, a, a - f * .094f, .023f);
                    MarineRod(Metal, c, c - f * .094f, .023f);
                    MarineStrip(b.Band,
                                b.At(x0, floor + .123f, side * (half + .014f)),
                                b.At(x1 - bow, floor + .123f,
                                     side * (half + .014f)),
                                Y * .043f, f);
                }
            }
        }

        // b is a vessel. x0,x1 are the lower cabin extents, m.
        // half is its half-breadth, m. low,high are its respective elevations, m.
        void MainCabin(Boat b, float x0, float x1, float half,
                       float low, float high)
        {
            V o = b.At((x0 + x1) * .5f, (low + high) * .5f, 0);
            // o is the enclosed cabin centre, m.
            Solid(b.House, o, b.D * ((x1 - x0) * .5f),
                  Y * ((high - low) * .5f), b.S * half);
            Solid(Grey, b.At((x0 + x1) * .5f, high + .055f, 0),
                  b.D * ((x1 - x0) * .5f + .08f), Y * .055f,
                  b.S * (half + .084f));

            for (int side = -1; side <= 1; side += 2) // side is a cabin side.
            {
                V f = b.S * side; // Outward normal.
                float z = side * (half + .018f); // Frame plane, m.
                float doorX = x0 + .64f; // Main door station, m.
                V p = b.At(doorX, low + .866f, z); // Main door centre, m.
                Panel(Grey, p, b.D * .371f, Y * .83f, f);
                Panel(White, p + f * .012f, b.D * .314f, Y * .783f, f);
                Panel(Glass, p + f * .021f + Y * .355f, b.D * .195f,
                      Y * .197f, f);

                int count = b.Close ? 3 : 2; // Number of lower cabin ports.
                for (int i = 0; i < count; i++) // i is a side port.
                {
                    float x = Mix(x0 + 1.37f, x1 - .49f, (i + .5f) / count);
                    // x is the port station, m.
                    V q = b.At(x, high - .471f, z); // Port centre, m.
                    Panel(Metal, q, b.D * .221f, Y * .208f, f);
                    Panel(Glass, q + f * .014f, b.D * .167f, Y * .154f, f);
                }

                if (b.Close)
                {
                    V handle = p + b.D * .237f + f * .048f;
                    // handle is the door latch centre, m.
                    MarineRod(Metal, handle - Y * .091f,
                              handle + Y * .091f, .021f, 4);
                    V vent = b.At(x1 - .55f, low + .68f, z);
                    // vent is the engine-room vent centre, m.
                    Panel(Black, vent, b.D * .278f, Y * .201f, f);
                    for (int i = 0; i < 4; i++) // i is a louver.
                        Panel(Grey, vent + f * .017f + Y * (-.13f + .087f * i),
                              b.D * .278f, Y * .022f, f);
                }
            }

            V door = b.At(x0 - .018f, low + .867f, 0);
            // door is the entrance from the after working deck, m.
            Panel(Grey, door, b.S * .406f, Y * .849f, -b.D);
            Panel(White, door - b.D * .013f, b.S * .354f, Y * .796f, -b.D);
            Panel(Glass, door - b.D * .025f + Y * .341f,
                  b.S * .234f, Y * .214f, -b.D);
        }

        // b is a vessel. floor and roof are the after cabin elevations, m.
        // back is the aft cabin wall location, m.
        void CabinFittings(Boat b, float floor, float roof, float back)
        {
            float z = b.Beam * .258f; // Ladder offset from centreline, m.
            float x = back - .129f; // Ladder station, m.
            float height = roof - floor; // Ladder climbing height, m.

            for (int side = -1; side <= 1; side += 2) // side is a ladder rail.
            {
                V a = b.At(x, floor + .104f, z + side * .19f);
                // a is the ladder rail foot, m.
                MarineRod(Metal, a, a + Y * (height + .184f), .025f, 4);
            }
            int rungs = Math.Max(3, (int)Floor(height / .31f)); // Ladder rung count.
            for (int i = 0; i < rungs; i++) // i is a climbing rung.
            {
                V p = b.At(x, floor + .231f + i * .302f, z);
                // p is the rung centre, m.
                MarineRod(Metal, p - b.S * .189f, p + b.S * .189f, .019f);
            }

            V exhaust = b.At(back + .328f, roof + .036f, -b.Beam * .243f);
            // exhaust is the stack foot, m.
            MarineRod(Metal, exhaust, exhaust + Y * 1.353f, .123f, 7);
            MarineRod(Black, exhaust + Y * 1.251f,
                      exhaust + Y * 1.493f - b.D * .136f, .132f, 7);

            V raft = b.At(back + .742f, roof + .302f, b.Beam * .183f);
            // raft is the white life-raft canister centre, m.
            MarineRod(White, raft - b.S * .51f, raft + b.S * .51f, .229f, 8);
            for (int side = -1; side <= 1; side += 2) // side is a retaining band.
            {
                V q = raft + b.S * (side * .339f); // Strap centre, m.
                MarineRod(Black, q - b.S * .025f, q + b.S * .025f, .237f, 7);
            }
        }

        // b is a vessel. side selects the bow rail. detailed enables stanchions.
        void BowRail(Boat b, int side, bool detailed)
        {
            int first = b.Commercial ? 5 : 6; // First stanchion index.
            float height = b.Commercial ? .477f : .344f; // Guard height, m.
            V previous = V.Zero; // Previous upper rail point, m.

            for (int i = first; i <= 8; i++) // i is a forward hull station.
            {
                float t = Stations[i]; // Longitudinal fraction.
                V foot = b.Commercial ? HullPoint(b, t, side, 6) :
                                        SmallPoint(b, i, side, 2);
                // foot is the rail attachment point, m.
                V top = foot + Y * height; // Rail top, m.
                if (i > first)
                {
                    if (detailed)
                        MarineRod(Metal, previous, top, .024f, 4);
                    else
                        MarineSheet(Metal, previous - Y * .019f,
                                    top - Y * .019f, top + Y * .019f,
                                    previous + Y * .019f, b.S * side);
                }

                if (detailed && (i < 8 || side > 0))
                    MarineRod(Metal, foot, top, .019f);
                previous = top;
            }
        }

        // b is a vessel. p is the radar mounting point, m.
        // detailed selects a pedestal and turning antenna.
        void Radar(Boat b, V p, bool detailed)
        {
            if (detailed)
            {
                Drum(White, p, .177f, .164f, .162f, 7);
                Solid(White, p + Y * .211f, b.D * .084f, Y * .046f, b.S * .541f);
                Panel(Blue, p + b.D * .086f + Y * .21f,
                      b.S * .473f, Y * .022f, b.D);
            }
            else
                MarineRod(White, p - b.S * .417f,
                          p + b.S * .417f, .061f, 3);
        }

        // b is a vessel. y is the wheelhouse roof height, m.
        // x is the main mast longitudinal position, m.
        void Mast(Boat b, float y, float x)
        {
            float height = b.Type == Kind.Seiner ? 9.26f :
                           b.Type == Kind.Tender ? 8.22f :
                           b.Type == Kind.Troller ? 6.87f : 5.89f;
            // height is the masthead elevation, m.
            V top = b.At(x - .237f, height, 0); // Masthead, m.
            V foot = b.At(x, y, 0); // Mast attachment, m.
            int sides = b.Close ? 6 : 3; // Mast radial facets.
            MarineRod(Metal, foot, top, .061f, sides);

            if (b.Type == Kind.Seiner)
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a leg of the A-frame.
                {
                    V leg = b.At(x + .126f, y, b.Beam * .246f * side);
                    // leg is the A-frame foot, m.
                    MarineRod(Metal, leg, top - Y * .523f +
                              b.S * (.237f * side), .087f, sides);
                    MarineRod(Black, top - Y * .47f,
                              b.At(b.Length * .403f, Sheer(b, .903f), .216f * side),
                              .014f);
                }
                V bar = V.Lerp(foot, top, .43f); // Lower mast crossbar, m.
                MarineRod(Metal, bar - b.S * .752f,
                          bar + b.S * .752f, .044f, 3);
            }

            V cross = top - Y * .538f; // Instrument platform axis, m.
            MarineRod(Metal, cross - b.S * .953f, cross + b.S * .953f,
                      .049f, b.Close ? 5 : 3);
            Radar(b, V.Lerp(foot, top, .312f), b.Close);

            for (int side = -1; side <= 1; side += 2) // side is an antenna side.
            {
                V p = cross + b.S * (.739f * side); // Instrument mounting, m.
                float h = 1.18f + H(b.Seed, side + 425) * 1.53f;
                // h is radio aerial length, m.
                MarineRod(Metal, p, p + Y * h, .014f);
                if (b.Close)
                {
                    Solid(Metal, p + Y * .164f, b.D * .125f,
                          Y * .127f, b.S * .161f);
                    Panel(White, p + b.D * .127f + Y * .164f,
                          b.S * .125f, Y * .096f, b.D);
                    V wire = p + b.S * (.207f * side); // Secondary whip base, m.
                    MarineRod(Black, wire, wire + Y * (.72f * h), .011f);
                }
            }

            if (b.Close)
            {
                MarineRod(Metal, top, top + Y * .652f, .045f, 4);
                Drum(White, top + Y * .623f, .098f, .082f, .174f, 6);
                MarineRod(Black, top - Y * .265f,
                          b.At(-b.Length * .246f, b.Free + .133f,
                               -b.Beam * .326f), .013f);
            }
        }

        // b is a commercial boat. x0,x1 are rail stations, m.
        // half is transverse offset, m. y is roof elevation, m.
        void BridgeRail(Boat b, float x0, float x1, float half, float y)
        {
            float top = y + .513f; // Upper flying bridge rail elevation, m.
            for (int side = -1; side <= 1; side += 2)
                // side is a roof rail flank.
            {
                V a = b.At(x0, top, half * side);
                V c = b.At(x1, top, half * side);
                // a,c are upper rail endpoints, m.
                MarineRod(Metal, a, c, .022f);
                MarineRod(Metal, a - Y * .512f, a, .018f);
                MarineRod(Metal, c - Y * .512f, c, .018f);
                if (b.Close)
                {
                    V p = (a + c) * .5f; // Intermediate support, m.
                    MarineRod(Metal, p - Y * .512f, p, .018f);
                    MarineRod(Metal, a - Y * .226f, c - Y * .226f, .014f);
                }
            }
            MarineRod(Metal, b.At(x1, top, -half),
                      b.At(x1, top, half), .022f);
        }

        // b is a vessel. The roller stays behind the stem extremity.
        void AnchorGear(Boat b)
        {
            float x = b.Length * .482f; // Roller station, m.
            float y = Sheer(b, .98f) - .039f; // Roller elevation, m.
            V p = b.At(x, y, 0); // Roller axle midpoint, m.
            MarineRod(Black, p - b.S * .175f, p + b.S * .175f, .102f, 6);
            V q = b.At(b.Length * .497f, y - .584f, 0);
            // q is the anchor crown, m.
            MarineRod(Black, p, q, .044f, 4);
            for (int side = -1; side <= 1; side += 2) // side is an anchor arm.
            {
                V end = q + b.S * (.249f * side) + Y * .133f;
                // end is the upward fluke tip, m.
                MarineRod(Black, q, end, .041f);
                Tri(Black, end, end - b.S * (.123f * side) + Y * .117f,
                    end - Y * .073f, b.D);
                Tri(Black, end, end - b.S * (.123f * side) + Y * .117f,
                    end - Y * .073f, -b.D);
            }
            if (b.Close)
            {
                V chain = b.At(b.Length * .387f, Sheer(b, .887f) - .05f, 0);
                // chain is the foredeck chain attachment, m.
                MarineRod(Black, chain, p, .023f, 4);
            }
        }

        // b is a workboat. x,z are hatch centre coordinates, m.
        // width,length are hatch dimensions, m. detailed enables raised hinges.
        void DeckHatch(Boat b, float x, float z, float width,
                       float length, bool detailed)
        {
            float y = WorkFloor(b, x / b.Length + .5f); // Local deck level, m.
            V p = b.At(x, y, z); // Hatch base centre, m.
            Solid(Metal, p + Y * .101f, b.D * (length * .5f), Y * .101f,
                  b.S * (width * .5f));
            Panel(Grey, p + Y * .208f, b.D * (length * .443f),
                  b.S * (width * .434f), Y);
            if (detailed)
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a hatch dog.
                {
                    V q = p + b.S * (width * .38f * side) + Y * .225f;
                    // q is the latch centre, m.
                    MarineRod(Black, q - b.D * .091f, q + b.D * .091f, .022f);
                }
            }
        }

        // b is a vessel. x,z are winch centre coordinates, m.
        void DeckWinch(Boat b, float x, float z)
        {
            V p = b.At(x, WorkFloor(b, x / b.Length + .5f), z);
            // p is the winch base, m.
            Solid(Metal, p + Y * .156f, b.D * .37f, Y * .156f, b.S * .43f);
            V axis = p + Y * .47f; // Horizontal drum axis, m.
            MarineRod(Black, axis - b.S * .304f, axis + b.S * .304f, .219f, 6);
            for (int side = -1; side <= 1; side += 2)
                // side is a winch flange.
            {
                V q = axis + b.S * (.322f * side); // Flange centre, m.
                MarineRod(Metal, q - b.S * .031f, q + b.S * .031f, .297f, 6);
            }
        }

        // b is a purse seiner. detailed enables the inner skiff and motor.
        void SternSkiff(Boat b, bool detailed)
        {
            float length = Min(4.52f, b.Length * .264f); // Skiff length, m.
            float centre = -b.Length * .342f; // Skiff centre station, m.
            float half = Min(1.041f, b.Beam * .211f); // Skiff half-beam, m.
            float y = b.Free + .083f; // Skiff bottom elevation at centre, m.
            float slope = .147f; // Ramp rise per forward metre.

            // x,z,h are skiff-local coordinates, m.
            V Point(float x, float z, float h) =>
                b.At(centre + x, y + x * slope + h, z);

            float[] xs = { -.5f, .14f, .381f, .5f, .381f, .14f, -.5f };
            // xs are normalized skiff stations.
            float[] zs = { -.824f, -1, -.612f, 0, .612f, 1, .824f };
            // zs are normalized skiff half-breadths.
            V[] rim = new V[7], chine = new V[7];
            // rim,chine are gunwale and lower hull rings, m.
            V bottom = Point(0, 0, 0); // Keel centre, m.
            V inside = Point(0, 0, .239f); // Inside bottom centre, m.

            for (int i = 0; i < 7; i++) // i is a skiff station.
            {
                float x = xs[i] * length; // Longitudinal position, m.
                float z = zs[i] * half; // Transverse position, m.
                rim[i] = Point(x, z, .594f + .148f * Max(0, xs[i] * 2));
                chine[i] = Point(x * .896f, z * .729f, .07f);
            }

            for (int i = 0; i < 7; i++) // i is a pressed alloy side.
            {
                int j = (i + 1) % 7; // Following skiff station.
                V f = Flat(rim[i] + rim[j] - bottom * 2); // Exterior normal.
                Q(Metal, chine[i], chine[j], rim[j], rim[i], f);
                Tri(Metal, bottom, chine[i], chine[j], -Y);
                Tri(Grey, inside, rim[i], rim[j], Y);
                if (detailed) MarineRod(Black, rim[i], rim[j], .041f, 4);
            }

            V motor = Point(-length * .43f, 0, .62f); // Outboard motor centre, m.
            Solid(Black, motor, b.D * .246f, Y * .262f, b.S * .305f);

            if (detailed)
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a launching ramp beam.
                {
                    V a = Point(-length * .45f, half * .51f * side, -.074f);
                    V c = Point(length * .343f, half * .51f * side, -.074f);
                    // a,c are the inclined support endpoints, m.
                    Beam(Metal, a, c, .121f, .133f);
                    MarineRod(Metal, c, c - Y * .655f, .051f, 4);
                }

                Solid(Metal, Point(.12f, 0, .535f), b.D * .154f,
                      Y * .049f, b.S * (half * .902f));
                Solid(Black, motor - Y * .379f - b.D * .139f,
                      b.D * .092f, Y * .207f, b.S * .12f);
            }
        }

        // b is a seiner. mastX is its main mast station, m.
        void SeineGear(Boat b, float mastX)
        {
            float floor = WorkFloor(b, .42f); // Aft working deck elevation, m.
            V pivot = b.At(-b.Length * .102f, floor + .968f, .12f);
            V tip = b.At(-b.Length * .419f, 6.831f, b.Beam * .124f);
            V high = b.At(mastX - .201f, 8.692f, 0);
            // pivot,tip,high are the main boom heel, head and mast stay, m.
            MarineRod(Metal, pivot, tip, .113f, b.Close ? 7 : 4);
            MarineRod(Black, high, tip, .018f);
            MarineRod(Black, pivot + b.S * .24f, tip - Y * .156f, .018f);
            MarineRod(Metal, pivot, pivot - Y * .971f, .137f, 4);

            V block = tip - Y * .872f; // Black net power block centre, m.
            MarineRod(Black, tip, block + Y * .265f, .029f);
            MarineRod(Black, block - b.S * .178f,
                      block + b.S * .178f, .332f, b.Close ? 9 : 5);
            MarineRod(Metal, block - b.S * .212f,
                      block + b.S * .212f, .096f, 4);

            SternSkiff(b, b.Close);

            V net = b.At(-b.Length * .155f, floor, -b.Beam * .147f);
            // net is the heap foot, m.
            NetHeap(net, b.D, b.S, b.Length * .183f, b.Beam * .414f,
                    .756f, b.Seed, b.Close ? 13 : 5);

            if (b.Close)
            {
                for (int i = 0; i < 7; i++) // i is a corkline float.
                {
                    float x = (i - 3) * .329f; // Longitudinal cork offset, m.
                    V p = net + b.D * x + b.S * (.348f + .071f * R(b.Seed, 710 + i)) +
                          Y * (.575f + .106f * R(b.Seed, 720 + i));
                    // p is a cork centre on the folded net, m.
                    MarineBall(p, .115f, .123f, Orange, 6, 4);
                }
                DeckHatch(b, -b.Length * .165f, b.Beam * .213f, .899f, 1.251f, true);
                DeckWinch(b, -b.Length * .079f, b.Beam * .218f);

                V foot = b.At(-b.Length * .113f, floor + .227f, -.729f);
                V end = b.At(-b.Length * .318f, 5.932f, -.711f);
                // foot,end are the smaller hauling boom ends, m.
                MarineRod(Metal, foot, end, .073f, 5);
                MarineRod(Black, end, high, .015f);
                MarineRod(Black, end, end - Y * 1.291f, .016f);
                MarineRod(Black, end - Y * 1.291f,
                          end - Y * 1.438f, .112f, 5);

                V support = b.At(-b.Length * .071f, 3.468f, 0);
                // support is the boom bridle junction, m.
                MarineRod(Black, support, tip, .023f);
                MarineRod(Black, support, high, .023f);
            }
            else if (BoatRoom(110))
            {
                DeckHatch(b, -b.Length * .157f, b.Beam * .19f, .853f, 1.192f, false);
                for (int i = 0; i < 3; i++) // i is a distant net cork.
                    MarineBall(net + b.D * ((i - 1) * .47f) +
                               b.S * .31f + Y * .54f, .114f, .12f, Orange, 4, 3);
            }
        }

        // b is a tender or longliner.
        void TenderGear(Boat b)
        {
            float start = -b.Length * .419f, end = -b.Length * .093f;
            // start,end are shelter stations, m.
            float half = b.Beam * .384f; // Roof half-width, m.
            float floor = WorkFloor(b, .32f); // Working deck elevation, m.
            float y = floor + 2.08f; // Roof centre elevation, m.
            float middle = (start + end) * .5f; // Shelter centre station, m.

            Solid(Metal, b.At(middle, y, 0), b.D * ((end - start) * .5f),
                  Y * .069f, b.S * half);

            for (int side = -1; side <= 1; side += 2) // side is a shelter side.
            {
                float z = side * (half - .059f); // Shelter upright offset, m.
                V f = b.S * side; // Outside direction.
                int count = b.Close ? 4 : 3; // Upright count per side.
                for (int i = 0; i < count; i++) // i is an upright.
                {
                    float x = Mix(start, end, i / (float)(count - 1));
                    // x is the support station, m.
                    MarineRod(Metal, b.At(x, floor, z), b.At(x, y, z),
                              .044f, b.Close ? 4 : 3);
                }

                float low = floor + .501f, high = floor + .984f;
                // low,high are the windbreak limits, m.
                MarineSheet(Grey, b.At(start, low, z), b.At(end, low, z),
                            b.At(end, high, z), b.At(start, high, z), f);
                MarineRod(Metal, b.At(start, high, z),
                          b.At(end, high, z), .034f);
                MarineRod(Metal, b.At(start, y + .206f, z),
                          b.At(end, y + .206f, z), .024f);

                if (b.Close)
                {
                    MarineRod(Metal, b.At(start, y - .418f, z),
                              b.At(start + .413f, y, z), .033f);
                    MarineRod(Metal, b.At(end, y - .418f, z),
                              b.At(end - .413f, y, z), .033f);
                }

                int floats = b.Close ? 7 : 3; // Tied fishing buoy count.
                for (int i = 0; i < floats; i++) // i is a hanging buoy.
                {
                    float t = b.Close ?
                        (i < 4 ? .064f + i * .085f : .654f + (i - 4) * .097f) :
                        .12f + i * .266f;
                    // t is a clustered rail fraction.
                    float x = Mix(start, end, t); // Suspension station, m.
                    float r = .162f + .052f * H(b.Seed + i, 734 + side);
                    // r is the float radius, m.
                    float drop = .238f + .217f * H(b.Seed + i, 741 + side);
                    // drop is the hanging line length, m.
                    V a = b.At(x, y + .206f, z);
                    V c = a + f * (r + .061f) - Y * drop;
                    // a,c are suspension and float centre positions, m.
                    MarineRod(Black, a, c + Y * (r * .76f), .014f);
                    MarineBall(c, r, r * 1.112f, Orange,
                               b.Close ? 6 : 4, b.Close ? 4 : 3);
                }
            }

            V pivot = b.At(-b.Length * .083f, floor + .791f, .369f);
            V head = b.At(-b.Length * .283f, 5.894f, .372f);
            // pivot,head are the working derrick endpoints, m.
            MarineRod(Metal, pivot, head, .073f, b.Close ? 5 : 3);
            MarineRod(Black, head, head - Y * 1.183f, .017f);

            if (b.Close)
            {
                DeckHatch(b, middle, 0, 1.07f, 1.698f, true);
                DeckWinch(b, end - .355f, -.741f);

                for (int i = 0; i < 3; i++) // i is a sorting tub.
                {
                    V p = b.At(start + .528f + .766f * i, floor, half * .599f);
                    // p is a tub base, m.
                    Drum(i == 1 ? Grey : Blue, p, .263f, .331f, .431f, 7);
                    Drum(Black, p + Y * .435f, .268f, .268f, .011f, 7);
                }

                V coil = b.At(start + .779f, floor + .056f, -half * .561f);
                // coil is the coil centre, m.
                Ring(Timber, coil, b.D, b.S, .277f, .041f, 9);
                Ring(Timber, coil + Y * .039f, b.D, b.S, .354f, .04f, 9);
                NetHeap(b.At(start + 1.782f, floor, -half * .553f),
                        b.D, b.S, 1.163f, .722f, .649f, b.Seed + 211, 7);
            }
        }

        // b is a wooden troller.
        void TrollGear(Boat b)
        {
            float floor = WorkFloor(b, .28f); // Working deck height, m.
            for (int side = -1; side <= 1; side += 2) // side is a trolling pole.
            {
                V foot = b.At(-b.Length * .127f, floor, side * b.Beam * .355f);
                V tip = b.At(-b.Length * .289f, 8.281f, side * b.Beam * .438f);
                // foot,tip are paired fishing pole endpoints, m.
                MarineRod(Timber, foot, tip, .057f, b.Close ? 5 : 3);
                MarineRod(Black, tip, b.At(b.Length * .143f, 5.48f, 0), .014f);
                MarineRod(Black, tip, b.At(-b.Length * .413f, b.Free + .153f,
                                          side * b.Beam * .331f), .012f);
                if (b.Close)
                {
                    V p = V.Lerp(foot, tip, .74f); // Pole spreader station, m.
                    MarineRod(Metal, p - b.D * .289f, p + b.D * .289f, .031f);
                    MarineRod(Black, p + b.D * .278f,
                              foot + b.D * .46f + Y * .391f, .012f);
                }
            }
            DeckHatch(b, -b.Length * .288f, 0, 1.241f, 1.398f, b.Close);
            if (b.Close)
            {
                DeckWinch(b, -b.Length * .157f, -.578f);
                V p = b.At(-b.Length * .393f, floor + .061f, .533f);
                // p is the handline coil centre, m.
                Ring(Timber, p, b.D, b.S, .302f, .043f, 10);
                Ring(Timber, p + Y * .062f, b.D, b.S, .278f, .042f, 10);
                for (int i = 0; i < 4; i++) // i is a stored fishing float.
                    MarineBall(b.At(-b.Length * .38f + i * .35f, floor + .188f,
                                    -.641f), .166f, .19f, Orange, 6, 4);
            }
        }

        // b is a fish dock vessel. Fenders follow the local hull surface.
        // The nearest buoy point lies at least .04 m beyond the local shell.
        void FishMoorings(Boat b)
        {
            int side = b.DockSide; // Hull side toward the fixed pier.
            for (int i = 0; i < 3; i++) // i is a hanging fender.
            {
                float t = .251f + i * .201f; // Hull fraction.
                float r = .126f + .012f * H(b.Seed, 759 + i);
                // r is the fender equatorial radius, m.
                float h = .207f + .035f * H(b.Seed, 763 + i);
                // h is the fender half-height, m.
                float y = .493f + .084f * R(b.Seed, 767 + i);
                // y is centre elevation, m.
                float shell = 0; // Maximum nearby shell offset, m.
                for (int j = -1; j <= 1; j++) // j is a longitudinal contact sample.
                {
                    float u = t + j * (r / b.Length); // Local station fraction.
                    V p = Skin(b, side, u, y + h, 0); // Upper shell sample, m.
                    shell = Max(shell, Abs(V.Dot(p - b.O, b.S)));
                }
                float z = side * (shell + r + .048f); // Fender axis, m.
                V centre = b.At((t - .5f) * b.Length, y, z);
                // centre is the hanging fender centre, m.
                MarineBall(centre, r, h, i == 1 ? White : Orange, 7, 4);
                V top = centre + Y * h; // Fender eye, m.
                MarineRod(Black, top, HullPoint(b, t, side, 6) + Y * .046f,
                          .017f);
            }

            bool modelled = hidden; // The boat is a detailed model, which comes without lines.
            hidden = false;
            for (int i = -1; i <= 1; i += 2) // i is a mooring line end.
            {
                float t = i < 0 ? .143f : .812f; // Fairlead fraction.
                V a = HullPoint(b, t, side, 6) + Y * .052f;
                // a is the vessel fairlead, m.
                V c = b.At((t - .5f) * b.Length + i * .511f,
                           Deck - .1f, side * (b.Beam * .5f + .4f));
                // c is the line end by the dock's face, m.
                V low = (a + c) * .5f - Y * .137f; // Natural line sag, m.
                MarineRod(Timber, a, low, .023f, 3);
                MarineRod(Timber, low, c, .023f, 3);
            }
            hidden = modelled;
        }

        // b is a commercial vessel.
        void CommercialGear(Boat b)
        {
            bool seine = b.Type == Kind.Seiner; // Purse-seiner flag.
            bool tender = b.Type == Kind.Tender; // Longliner flag.
            bool two = seine || tender; // Full lower-cabin flag.
            float floor = WorkFloor(b, .51f); // Working floor elevation, m.
            float back = b.Length * (two ? -.061f : -.124f);
            // back is the cabin after bulkhead station, m.
            float front = b.Length * (seine ? .301f : tender ? .294f : .281f);
            // front is the lower cabin forward edge, m.
            float half = b.Beam * (seine ? .363f : .344f);
            // half is the lower cabin half-breadth, m.
            float baseY = two ? floor + 1.94f : floor;
            // baseY is the wheelhouse sole elevation, m.
            float top = baseY + (two ? 1.72f : 2.417f);
            // top is the visor underside elevation, m.
            float upperBack = two ? back + b.Length * .089f : back;
            float upperFront = two ? front - b.Length * .029f : front;
            // upperBack,upperFront are the set-back wheelhouse limits, m.
            float upperHalf = half * (two ? .871f : .988f);
            // upperHalf is the wheelhouse half-width, m.

            if (two)
                MainCabin(b, back, front, half, floor - .036f, baseY - .104f);

            Wheelhouse(b, upperBack, upperFront, upperHalf,
                       baseY - .02f, top,
                       seine ? .499f : b.Type == Kind.Troller ? .456f : .309f,
                       seine ? -.087f : tender ? -.035f : .176f);

            float mastX = b.Length * (seine ? .112f : .087f);
            // mastX is the main mast station, m.
            Mast(b, top + .135f, mastX);

            if (seine) SeineGear(b, mastX);
            else if (tender) TenderGear(b);
            else if (b.Type == Kind.Troller) TrollGear(b);
            else
            {
                DeckHatch(b, -b.Length * .298f, 0, b.Beam * .516f,
                          b.Length * .181f, false);
                MarineRod(Metal, b.At(-b.Length * .358f, floor, .53f),
                          b.At(-b.Length * .319f, 3.97f, .53f), .052f, 3);
            }

            if (b.Close)
            {
                FishMoorings(b);
                AnchorGear(b);
                BowRail(b, -1, true);
                BowRail(b, 1, true);

                if (BoatRoom(195))
                    CabinFittings(b, floor, two ? baseY : top, back);

                if (BoatRoom(110))
                    BridgeRail(b, upperBack + .121f, upperFront - .518f,
                               upperHalf * .884f, top + .134f);

                if (BoatRoom(128))
                {
                    for (int side = -1; side <= 1; side += 2)
                        // side is a working deck railing.
                    {
                        V a = HullPoint(b, .075f, side, 6) + Y * .326f;
                        V c = HullPoint(b, .388f, side, 6) + Y * .326f;
                        // a,c are the upper stern rail ends, m.
                        MarineRod(Metal, a, c, .024f, 4);
                        for (int i = 0; i < 4; i++) // i is a rail stanchion.
                        {
                            V q = V.Lerp(a, c, i / 3f); // Stanchion head, m.
                            MarineRod(Metal, q - Y * .394f, q, .019f);
                        }
                    }
                }

                if (BoatRoom(176))
                {
                    V post = b.At(upperBack + .353f, top + .147f, -.397f);
                    // post is the auxiliary rooftop antenna foot, m.
                    MarineRod(Metal, post, post + Y * 1.828f, .022f, 4);
                    MarineRod(Metal, post + Y * 1.291f - b.S * .311f,
                              post + Y * 1.291f + b.S * .311f, .015f);

                    for (int side = -1; side <= 1; side += 2)
                        // side is a side-deck mooring cleat.
                    {
                        V p = HullPoint(b, .394f, side, 6) + Y * .071f;
                        // p is the cleat centre, m.
                        Solid(Metal, p, b.D * .153f, Y * .042f, b.S * .061f);
                        MarineRod(Metal, p - b.D * .217f + Y * .076f,
                                  p + b.D * .217f + Y * .076f, .034f);
                    }
                }
            }
            else
            {
                if (BoatRoom(48))
                {
                    BowRail(b, -1, false);
                    BowRail(b, 1, false);
                }
                if (BoatRoom(65)) AnchorGear(b);
                if (BoatRoom(64))
                    BridgeRail(b, upperBack + .1f, upperFront - .49f,
                               upperHalf * .88f, top + .133f);
                if (BoatRoom(126))
                {
                    V stack = b.At(upperBack + .199f, top + .139f,
                                   -upperHalf * .631f);
                    // stack is the exhaust mounting foot, m.
                    MarineRod(Metal, stack, stack + Y * .94f, .103f, 4);
                    MarineRod(Black, stack + Y * .938f,
                              stack + Y * 1.136f, .111f, 4);
                    DeckWinch(b, -b.Length * .208f, .489f);
                }
            }
        }

        // b is a small boat. x0,x1 are cockpit and windshield stations, m.
        // y is visor elevation, m. half is the enclosed cabin half-width, m.
        void SmallCabin(Boat b, float x0, float x1, float y, float half)
        {
            float baseY = b.Free - .023f; // Cabin attachment elevation, m.
            float head = y - .092f; // Glazing upper elevation, m.
            float sill = head - (b.Type == Kind.Sport ? .482f : .428f);
            // sill is the lower glazing elevation, m.
            float rake = b.Type == Kind.Sport ? .296f : .481f;
            // rake is upper windshield displacement, m.
            float upper = x1 - rake; // Roof front wall station, m.
            float back = x0 + .077f; // Rear upper wall station, m.

            for (int side = -1; side <= 1; side += 2) // side is a cabin flank.
            {
                V f = b.S * side; // Exterior normal.
                float z = half * side; // Side wall offset, m.
                V a = b.At(x0, baseY, z), c = b.At(x1, baseY, z);
                V l = b.At(x0, sill, z), r = b.At(x1, sill, z);
                V p = b.At(back, head, z), q = b.At(upper, head, z);
                // a,c,l,r,p,q are wall course corners, m.
                Q(b.House, a, c, r, l, f);
                Q(Glass, l, r, q, p, f);

                for (int j = 0; j < 3; j++) // j is a side window frame.
                {
                    float t = j == 0 ? .018f : j == 1 ? .534f : .978f;
                    // t is the frame fraction.
                    V low = V.Lerp(l, r, t) + f * .012f;
                    V high = V.Lerp(p, q, t) + f * .012f;
                    // low,high are mullion endpoints, m.
                    MarineStrip(White, low, high, b.D * .039f, f);
                }
                Q(White, p, q, q + Y * .092f, p + Y * .092f, f);
            }

            for (int end = -1; end <= 1; end += 2) // end is a cabin end.
            {
                float x = end == 1 ? x1 : x0; // Sill station, m.
                float u = end == 1 ? upper : back; // Window head station, m.
                V f = b.D * end; // Exterior normal.
                V l = b.At(x, sill, -half), r = b.At(x, sill, half);
                V p = b.At(u, head, -half), q = b.At(u, head, half);
                // l,r,p,q are the front or rear glazing limits, m.
                Q(b.House, b.At(x, baseY, -half), b.At(x, baseY, half), r, l, f);
                Q(Glass, l, r, q, p, f);
                Q(White, p, q, q + Y * .092f, p + Y * .092f, f);
                MarineStrip(White, (l + r) * .5f + f * .014f,
                            (p + q) * .5f + f * .014f, b.S * .04f, f);
            }

            V roof = b.At((back + upper) * .5f + .042f, y, 0);
            // roof is the shallow visor centre, m.
            V span = b.D * ((upper - back) * .5f + .146f);
            V across = b.S * (half + .079f);
            // span,across are visor half-axes, m.
            Solid(White, roof + Y * .0195f, span, Y * .0315f, across);

            float nose = b.Length * .348f; // Low trunk cabin front station, m.
            float h = b.Free + .437f; // Trunk roof elevation, m.
            float z0 = half * .941f, z1 = half * .632f;
            // z0,z1 are trunk cabin half-breadths, m.
            V a0 = b.At(x1, h, -z0), a1 = b.At(x1, h, z0);
            V c0 = b.At(nose, h - .106f, -z1), c1 = b.At(nose, h - .106f, z1);
            // a0,a1,c0,c1 are the tapered trunk roof corners, m.
            Q(White, a0, c0, c1, a1, Y);
            Q(White, c0, c1, b.At(nose, baseY, z1),
              b.At(nose, baseY, -z1), b.D);
            Q(White, a0, c0, b.At(nose, baseY, -z1),
              b.At(x1, baseY, -z0), -b.S);
            Q(White, a1, c1, b.At(nose, baseY, z1),
              b.At(x1, baseY, z0), b.S);
        }

        // b is a small craft. x is the motor mounting station, m.
        // z is the transverse offset, m. width is motor half-width, m.
        void Outboard(Boat b, float x, float z, float width)
        {
            float y = b.Free + .118f; // Cowling centre, m.
            V p = b.At(x, y, z); // Outboard centre, m.
            V d = b.D * .213f, s = b.S * width;
            // d,s are the cowling horizontal half-axes, m.
            V a = p - Y * .239f, c = p + Y * .246f;
            // a,c are the lower and upper cowling centres, m.
            Q(Black, a - d - s, a + d - s, c + d - s, c - d - s, -b.S);
            Q(Black, a - d + s, a + d + s, c + d + s, c - d + s, b.S);
            Q(Black, a - d - s, a - d + s, c - d + s, c - d - s, -b.D);
            Q(Black, a + d - s, a + d + s, c + d + s, c + d - s, b.D);
            Panel(Black, c, d, s, Y);
            Panel(Black, a, d, s, -Y);
        }

        // b is a moored small craft. The fabric follows its rail stations.
        void StorageCover(Boat b)
        {
            for (int i = 0; i < 8; i++) // i is a canvas station interval.
            {
                float t0 = Stations[i], t1 = Stations[i + 1];
                // t0,t1 are longitudinal fractions.
                float h0 = .159f + .584f * Sin(PI * t0);
                float h1 = .159f + .584f * Sin(PI * t1);
                // h0,h1 are the relative canvas crown heights, m.
                V p = b.At((t0 - .5f) * b.Length, Sheer(b, t0) + h0, 0);
                V q = b.At((t1 - .5f) * b.Length, Sheer(b, t1) + h1, 0);
                // p,q are the canvas ridge endpoints, m.
                for (int side = -1; side <= 1; side += 2)
                    // side is a cover flank.
                {
                    V a = SmallPoint(b, i, side, 2);
                    V c = SmallPoint(b, i + 1, side, 2);
                    // a,c are the cover tie-down points, m.
                    MarineSheet(Black, a, c, q, p, Y + b.S * side);
                }
            }

            V peak = b.At(-b.Length * .5f, Sheer(b, 0) + .159f, 0);
            // peak is the end of the aft canvas spine, m.
            Tri(Black, SmallPoint(b, 0, -1, 2),
                SmallPoint(b, 0, 1, 2), peak, -b.D);
            Tri(Black, SmallPoint(b, 0, -1, 2),
                SmallPoint(b, 0, 1, 2), peak, b.D);
        }

        // b is a small craft. x0 is the cabin back, m. y is roof elevation, m.
        // half is the cabin half-width, m. full selects a full cockpit canopy.
        void CockpitCanvas(Boat b, float x0, float y, float half, bool full)
        {
            float start = -b.Length * (full ? .462f : .367f);
            // start is the canvas aft station, m.
            float height = y - (full ? .083f : .163f); // Canvas top, m.
            V a = b.At(start, height - .082f, -half);
            V c = b.At(x0, height, -half);
            V e = b.At(x0, height, half);
            V g = b.At(start, height - .082f, half);
            // a,c,e,g are canopy corners, m.
            MarineSheet(Blue, a, c, e, g, Y);
            for (int side = -1; side <= 1; side += 2) // side is a canopy side.
            {
                V f = b.S * side; // Exterior normal.
                V p = b.At(start, height - .082f, side * half);
                V q = b.At(x0, height, side * half);
                // p,q are the upper canopy side edge, m.
                float drop = full ? .538f : .166f; // Canvas valance depth, m.
                MarineSheet(Blue, p, q, q - Y * drop, p - Y * drop, f);
            }
            if (full && BoatRoom(4))
                MarineSheet(Blue, a, g, g - Y * .518f, a - Y * .518f, -b.D);
        }

        // b is a small cabin vessel.
        void CabinGear(Boat b)
        {
            bool tall = b.Type == Kind.Sport; // Raised sport cabin flag.
            float length = b.Length; // Vessel length, m.
            float x0 = length * (tall ? -.196f : -.226f);
            float x1 = length * (tall ? .148f : .119f);
            // x0,x1 are the wheelhouse longitudinal limits, m.
            float y = b.Free + (tall ? 1.664f : 1.413f) +
                      .078f * R(b.Seed, 781);
            // y is the wheelhouse roof height, m.
            float half = b.Beam * (.337f + .013f * H(b.Seed, 782));
            // half is the wheelhouse half-width, m.

            if (b.Style == 4)
            {
                StorageCover(b);
                if (BoatRoom(12))
                    Outboard(b, -length * .457f, 0, .225f);
                return;
            }

            SmallCabin(b, x0, x1, y, half);

            if ((b.Style == 0 || b.Style == 1) && BoatRoom(12))
                CockpitCanvas(b, x0, y, half, b.Style == 0);
            else if (b.Style == 2 && BoatRoom(24))
            {
                Outboard(b, -length * .458f, -.257f, .188f);
                Outboard(b, -length * .458f, .257f, .188f);
            }
            else if (b.Style == 3 && BoatRoom(12))
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a hardtop rod holder.
                {
                    V p = b.At(x0 + .117f, y + .049f, side * half * .819f);
                    // p is the holder base, m.
                    MarineRod(Metal, p, p + Y * .349f - b.D * .193f, .019f);
                }
            }
            else if (b.Style == 5 && BoatRoom(16))
            {
                V p = b.At(-.061f * length, y + .158f, 0);
                // p is the inverted roof dinghy centre, m.
                V a = p - b.D * .812f, c = p + b.D * .834f;
                // a,c are the dinghy stem and stern, m.
                V w = b.S * .416f; // Dinghy half-width, m.
                V bottom = p + Y * .178f; // Inverted keel, m.
                V[] rim = { a - w * .74f, p - w, c, p + w, a + w * .74f };
                // rim is the small tender gunwale, m.
                for (int i = 0; i < rim.Length; i++)
                    // i is a roof tender facet.
                {
                    int j = (i + 1) % rim.Length; // Following gunwale point.
                    Tri(Grey, rim[i], rim[j], bottom, Y);
                    Tri(White, rim[i], rim[j], p - Y * .053f, -Y);
                }
            }
            else if (BoatRoom(12))
                Outboard(b, -length * .456f, 0, .225f);

            if (BoatRoom(16) && H(b.Seed, 783) < .48f)
            {
                float side = H(b.Seed, 784) < .5f ? -1 : 1;
                // side is the hanging fender sign.
                V p = b.At(-.101f * length, b.Free - .104f,
                           side * (b.Beam * .5f + .105f));
                // p is the small fender centre, m.
                MarineBall(p, .105f, .119f, Orange, 4, 3);
            }

            if (BoatRoom(6))
            {
                V p = b.At(x0 + .138f, y + .047f, half * .683f);
                // p is the aerial mounting position, m.
                MarineRod(Metal, p, p + Y * (1.064f + H(b.Seed, 786) * .64f),
                          .013f);
            }

            if (BoatRoom(8))
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a low bow pulpit section.
                {
                    V a = SmallPoint(b, 6, side, 2) + Y * .264f;
                    V c = SmallPoint(b, 8, side, 2) + Y * .28f;
                    // a,c are the rail endpoints, m.
                    MarineSheet(Metal, a - Y * .017f, c - Y * .017f,
                                c + Y * .017f, a + Y * .017f, b.S * side);
                }
            }
        }

        // b is a sailing hull with a low coachroof and covered boom.
        void SailGear(Boat b)
        {
            float length = b.Length; // Boat length, m.
            float half = b.Beam * .287f; // Coachroof half-width, m.
            float y = b.Free + .468f; // Coachroof elevation, m.
            V foot = b.At(.078f * length, y, 0); // Mast step, m.
            V head = b.At(.057f * length, length * 1.287f + .43f, 0);
            // head is the masthead, m.
            Solid(White, b.At(-.013f * length, b.Free + .209f, 0),
                  b.D * (.211f * length), Y * .256f, b.S * half);

            for (int side = -1; side <= 1; side += 2)
                // side is a coachroof flank.
            {
                V f = b.S * side; // Outward direction.
                for (int i = 0; i < 2; i++) // i is a cabin port.
                {
                    V p = b.At(length * (-.093f + i * .142f), y - .173f,
                               side * (half + .012f));
                    // p is the port centre, m.
                    Panel(Glass, p, b.D * .249f, Y * .078f, f);
                }
                MarineRod(Metal, head, b.At(-.131f * length, b.Free,
                                            side * b.Beam * .419f), .011f);
            }

            MarineRod(Metal, foot, head, .046f, 4);
            MarineRod(Metal, head, b.At(.456f * length, Sheer(b, .956f), 0), .012f);
            MarineRod(Metal, head, b.At(-.451f * length, b.Free + .11f, 0), .012f);
            V spreader = V.Lerp(foot, head, .489f); // Spreader midpoint, m.
            MarineRod(Metal, spreader - b.S * .947f,
                      spreader + b.S * .947f, .019f);

            V boom = foot + Y * .779f; // Furled mainsail foot, m.
            V end = b.At(-.361f * length, boom.Y + .061f, 0); // Boom aft end, m.
            MarineRod(H(b.Seed, 790) < .786f ? Blue : Black,
                      boom, end, .139f, 4);

            if (BoatRoom(6))
                MarineRod(Black, end, b.At(-.302f * length, b.Free, 0), .013f);
            if (BoatRoom(8))
            {
                for (int side = -1; side <= 1; side += 2)
                    // side is a short pulpit rail.
                {
                    V a = SmallPoint(b, 6, side, 2) + Y * .299f;
                    V c = SmallPoint(b, 8, side, 2) + Y * .299f;
                    // a,c are the rail ends, m.
                    MarineSheet(Metal, a - Y * .017f, c - Y * .017f,
                                c + Y * .017f, a + Y * .017f, b.S * side);
                }
            }
        }

        // b is an accepted vessel. allowance is its triangle allocation.
        void DrawBoat(Boat b, int allowance)
        {
            boatEnd = triangles + allowance;
            hidden = b.Close; // Detailed models of SoundingBuilder lie at the fish dock. Only their mooring lines are drawn.
            if (b.Commercial)
            {
                Hull(b);
                CommercialGear(b);
            }
            else
            {
                SmallHull(b);
                if (b.Type == Kind.Sail) SailGear(b);
                else CabinGear(b);
            }
            hidden = false;
        }

        // type is a vessel family. seed is a deterministic variation address.
        static float BoatLength(Kind type, int seed)
        {
            float t = H(seed, 455); // Length interpolation fraction.
            switch (type)
            {
                case Kind.Seiner: return 16 + 2 * t;
                case Kind.Tender: return 15.1f + 4.6f * t;
                case Kind.Aluminium: return 9.2f + 2.65f * t;
                case Kind.Troller: return 11.05f + 1.89f * t;
                case Kind.Sail: return 7.6f + 1.66f * t;
                case Kind.Sport: return 7.2f + 1.67f * t;
                default: return 7.05f + 1.71f * t;
            }
        }

        // b is a proposed boat. parent is its own float or null at the fish dock.
        // fish enables the original external working berths.
        bool AcceptBoat(Boat b, Run parent, bool fish)
        {
            Lot lot = new Lot(b.O, b.D, b.Length + .055f, b.Beam + .065f);
            // lot is the unchanged collision envelope, m.
            if (!Available(lot, parent, fish)) return false;
            if (fish && lot.Gap(P(225, 300)) < 25.04f) return false;
            if (!fish && b.Commercial && Touches(lot, SoundingWater.Land[0], 4.3f)) return false;

            if (!b.Commercial && b.Type != Kind.Sail)
            {
                for (int attempt = 0; attempt < 7; attempt++)
                    // attempt is a finish variation pass.
                {
                    bool repeated = false; // Nearby matching equipment flag.
                    for (int i = boatPlans.Count - 1; i >= 0; i--)
                        // i is a previously accepted vessel.
                    {
                        Boat other = boatPlans[i]; // Neighboring vessel.
                        if (other.Commercial || other.Type == Kind.Sail) continue;
                        if (other.Style != b.Style) continue;
                        if (V.DistanceSquared(other.O, b.O) < 13.5f * 13.5f)
                        {
                            repeated = true;
                            break;
                        }
                    }
                    if (!repeated) break;
                    b.Style = (b.Style + 3) % 7;
                }
            }

            b.BerthIndex = boatPlans.Count;
            vessels.Add(lot);
            boatPlans.Add(b);
            return true;
        }

        // Three unchanged berths on each side of the working dock.
        void FishBoats()
        {
            Kind[] types =
            {
                Kind.Tender, Kind.Seiner, Kind.Seiner,
                Kind.Seiner, Kind.Tender, Kind.Troller
            }; // Original vessel families in berth order.
            for (int i = 0; i < types.Length; i++) // i is a fishing berth.
            {
                int side = i < 3 ? -1 : 1; // Dock side sign.
                int seed = 71001 + i * 191; // Vessel address.
                float length = Min(19.18f, BoatLength(types[i], seed));
                // length is the original berth length, m.
                float e = 150f + i % 3 * 20f; // Berth easting, m.
                float n = side < 0 ? 283 : 317; // Dock northing, m.
                V d = X * ((i == 1 || i == 4 || i == 5) ? 1 : -1); // Vessel heading, as the models lie.
                Boat b = MakeBoat(types[i], seed, P(e, n), d, length, true);
                // b is the proposed near-field vessel.
                float clearance = .525f + .064f * H(seed, 462);
                // clearance is the original maximum-beam hull gap, m.
                b.O += Z * (side * (b.Beam * .5f + clearance));
                b.DockSide = V.Dot(b.S, Z * (-side)) > 0 ? 1 : -1;
                AcceptBoat(b, null, true);
            }
        }

        // run is an alongside-mooring float.
        void AlongBoats(Run run)
        {
            if (run.Length < 12) return;
            int count = Math.Max(1, (int)Floor(run.Length / 21.1f));
            // count is the original number of stations per side.
            float pitch = run.Length / count; // Station spacing, m.

            for (int side = -1; side <= 1; side += 2) // side is a mooring side.
            for (int i = 0; i < count; i++) // i is a vessel station.
            {
                int seed = 81001 + run.Id * 2017 + i * 67 + side * 16;
                // seed is the placement and equipment address.
                if (H(seed, 463) < .104f) continue;

                float choice = H(seed, 464); // Fleet mix sample.
                Kind type = choice < .32f ? Kind.Seiner :
                            choice < .65f ? Kind.Tender :
                            choice < .82f ? Kind.Troller : Kind.Aluminium;
                // type is the selected commercial family.
                float length = BoatLength(type, seed); // Hull length, m.
                if (length > pitch - 1.5f)
                {
                    type = Kind.Aluminium;
                    length = BoatLength(type, seed);
                }
                if (length > pitch - .97f) continue;

                float at = (i + .5f) * pitch + R(seed, 465) *
                           Min(.79f, (pitch - length - .8f) * .28f);
                // at is the unchanged centreline chainage, m.
                V forward = run.D * (H(seed, 466) > .47f ? 1 : -1);
                // forward is the vessel heading.
                Boat b = MakeBoat(type, seed, run.A + run.D * at,
                                  forward, length, false);
                // b is the proposed alongside vessel.
                float offset = 1.4f + .64f + b.Beam * .5f;
                // offset is centreline-to-hull-centre distance, m.
                b.O += run.S * (side * offset);
                AcceptBoat(b, run, false);
            }
        }

        // slip is a verified span between two consecutive finger floats.
        void SlipBoat(Slip slip)
        {
            Run run = slip.Run; // Parent centreline.
            int seed = slip.Seed; // Slip variation address.
            if (H(seed, 471) >= .759f) return;

            float pick = H(seed, 472); // Small boat family sample.
            Kind type = pick < .264f ? Kind.Sail :
                        pick < .612f ? Kind.Cruiser : Kind.Sport;
            // type is the selected small boat.
            float length = BoatLength(type, seed); // Hull length, m.
            V outboard = run.S * slip.Side; // Slip direction.
            V forward = outboard * (H(seed, 473) > .49f ? 1 : -1);
            // forward is the original bow-in or bow-out direction.
            Boat b = MakeBoat(type, seed, V.Zero, forward, length, false);
            // b is the proposed small boat.
            float tieGap = .319f + .263f * H(seed, 474);
            // tieGap is clearance to the selected finger, m.
            float inset = .5f + tieGap + b.Beam * .5f;
            // inset is centre offset from the selected finger axis, m.
            bool left = H(seed, 475) < .5f; // Selected finger side.
            float at = left ? slip.A + inset : slip.B - inset;
            // at is the longitudinal centre coordinate, m.
            float gap = .31f + .34f * H(seed, 476);
            // gap is hull clearance from the main deck, m.
            b.O = run.A + run.D * at + outboard * (1.4f + gap + length * .5f);
            if (AcceptBoat(b, run, false)) return;

            at = left ? slip.B - inset : slip.A + inset;
            b.O = run.A + run.D * at + outboard * (1.4f + gap + length * .5f);
            AcceptBoat(b, run, false);
        }

        void Fleet()
        {
            group = Floating;
            boatPlans.Clear();
            FishBoats();

            foreach (Run run in runs) // run is an original float centreline.
                if (run.Tied == SoundingPlan.Tied.Along) AlongBoats(run);

            int count = slips.Count; // Original candidate slip count.
            int step = 1; // Coprime placement permutation stride.
            for (int candidate = 97; candidate >= 2; candidate--)
                // candidate is a proposed permutation stride.
            {
                int a = count, b = candidate; // Euclidean algorithm operands.
                while (b > 0)
                {
                    int remainder = a % b; // Integer remainder.
                    a = b;
                    b = remainder;
                }
                if (a == 1)
                {
                    step = candidate;
                    break;
                }
            }

            for (int i = 0; i < count; i++) // i is a permuted candidate index.
                SlipBoat(slips[(i * step) % count]);

            int start = triangles; // Triangle counter before the first boat.
            int near = 0, along = 0, small = 0;
            // near,along,small are accepted counts by detail class.
            foreach (Boat b in boatPlans) // b is an accepted hull.
            {
                if (b.Close) near++;
                else if (b.Commercial) along++;
                else small++;
            }

            int available = Math.Min(BoatLimit, Limit - start - RockReserve);
            // available is the fleet allowance after reserving the banks.
            int smallAllowance = Math.Min(180, Math.Max(164,
                (available - near * 3650 - along * 785) / Math.Max(1, small)));
            // smallAllowance is the working small-craft triangle limit.

            foreach (Boat b in boatPlans) // b is a small floating vessel.
                if (!b.Commercial) DrawBoat(b, smallAllowance);

            int remaining = available - (triangles - start);
            // remaining is the commercial fleet allowance, triangles.
            int closeAllowance = Math.Min(4200, Math.Max(3450,
                (remaining - along * 776) / Math.Max(1, near)));
            // closeAllowance is the working dock vessel allocation.

            foreach (Boat b in boatPlans) // b is a close working vessel.
                if (b.Close) DrawBoat(b, closeAllowance);

            int left = along; // Remaining distant commercial vessel count.
            foreach (Boat b in boatPlans) // b is an alongside vessel.
            {
                if (b.Close || !b.Commercial) continue;
                int allowance = Math.Min(1000,
                    (available - (triangles - start)) / Math.Max(1, left));
                // allowance is the current equal share of remaining triangles.
                DrawBoat(b, allowance);
                left--;
            }

            boatPlans.Clear();
        }

        // Breakwaters. The chart vertices are the high-water edge. A continuous
        // bank carries the rock faces. Their partitions use irregular Voronoi
        // cells in unfolded slope coordinates, with fractured, tilted crowns.

        sealed class Bank
        {
            internal V[] Edge; // High-water polyline, m.
            internal V[] In; // Inland miter displacement per horizontal metre.
            internal V[] Top; // Upper slope boundary, m.
            internal float Length; // Total shoreline length, m.
            internal int Seed; // Rock variation address.
        }

        // p is a reference position, m. Result is the nearest Land vertex.
        static int LandIndex(V p)
        {
            V[] shore = SoundingWater.Land[0]; // Chart high-water perimeter, m.
            int best = 0; // Current nearest vertex index.
            float gap = float.MaxValue; // Squared distance, square m.
            for (int i = 0; i < shore.Length; i++) // i is a chart vertex.
            {
                float q = V.DistanceSquared(p, shore[i]); // Squared distance, square m.
                if (q < gap)
                {
                    gap = q;
                    best = i;
                }
            }
            return best;
        }

        // first,last are map positions identifying arm endpoints, m.
        // seed is the independent variation address.
        static Bank MakeBank(V first, V last, int seed)
        {
            V[] shore = SoundingWater.Land[0]; // High-water ring, m.
            int a = LandIndex(first), b = LandIndex(last); // Endpoint indices.
            int count = b - a + 1; // Ordered polyline vertex count.
            if (count < 2) throw new InvalidOperationException("Breakwater outline.");

            Bank bank = new Bank
            {
                Edge = new V[count],
                In = new V[count],
                Top = new V[count],
                Seed = seed
            }; // Mitered bank profile.

            float sign = Area(shore) > 0 ? 1 : -1; // Land winding.
            for (int i = 0; i < count; i++) // i is a polyline vertex.
                bank.Edge[i] = shore[a + i];

            for (int i = 0; i < count; i++) // i is a bank section.
            {
                V p = bank.Edge[i]; // Waterline location, m.
                V before = i == 0 ? bank.Edge[1] - p : p - bank.Edge[i - 1];
                V after = i == count - 1 ? before : bank.Edge[i + 1] - p;
                // before,after are incoming and outgoing segments, m.
                V n0 = Left(Unit(before, X)) * sign;
                V n1 = Left(Unit(after, X)) * sign;
                // n0,n1 are the inward face unit normals.
                V n = Unit(n0 + n1, n0); // Interior angle bisector.
                float scale = Min(1.6f, 1 / Max(.35f, V.Dot(n, n0)));
                // scale is the bounded corner miter ratio.
                bank.In[i] = n * scale;
                bank.Top[i] = p + bank.In[i] * 4.21f;
                if (i > 0) bank.Length += V.Distance(bank.Edge[i - 1], p);
            }
            return bank;
        }

        // bank is a charted rock arm. The visible slope has a mineral backing
        // beneath each individual stone and a submerged toe below the tide.
        void BankCore(Bank bank)
        {
            int n = bank.Edge.Length; // Bank vertex count.
            for (int i = 0; i < n - 1; i++) // i is a shoreline interval.
            {
                V a = bank.Edge[i], b = bank.Edge[i + 1]; // Waterline, m.
                V u = bank.In[i], v = bank.In[i + 1]; // Inland profile vectors.
                V f = -Unit(u + v, Z); // Outward face direction.
                V c = bank.Top[i] + Y * 2.78f;
                V d = bank.Top[i + 1] + Y * 2.78f;
                // c,d are the covered crest edge, m.
                V l = a - u * .45f - Y * 1.04f;
                V r = b - v * .45f - Y * 1.04f;
                // l,r form the submerged shoulder, m.
                V toe0 = a - u * 4.76f - Y * 4.1f;
                V toe1 = b - v * 4.76f - Y * 4.1f;
                // toe0,toe1 are the lower armor-course limits, m.
                Q(Black, a, b, d, c, f + Y); // Dark, so gaps between blocks read as shade.
                Q(Stone, l, r, b, a, f + Y * .31f);
                Q(Stone, toe0, toe1, r, l, f + Y);
            }

            Polygon(bank.Top, 2.78f, Stone, Y);
            V first = bank.Top[0], last = bank.Top[n - 1]; // Ends of the inland side, m.
            Q(Stone, first, last, last + Y * 2.78f, first + Y * 2.78f,
              Flat((first + last) * .5f - bank.Top[n / 2]));
        }

        // input is a convex UV polygon. count is the active vertex count.
        // output is a scratch polygon. normal and constant describe a
        // perpendicular bisector in local slope metres.
        static int Clip(UV[] input, int count, UV[] output, UV normal, float constant)
        {
            if (count < 3) return 0;
            int write = 0; // Output vertex count.
            UV a = input[count - 1]; // Previous clipping vertex, m.
            float da = UV.Dot(a, normal) - constant; // Signed plane value, square m.

            for (int i = 0; i < count; i++) // i is a clipping edge.
            {
                UV b = input[i]; // Next polygon vertex, m.
                float db = UV.Dot(b, normal) - constant; // Signed plane value, square m.
                if ((da <= 0) != (db <= 0))
                {
                    float t = da / (da - db); // Crossing fraction.
                    if (write >= output.Length) return 0;
                    output[write++] = a + (b - a) * t;
                }
                if (db <= 0)
                {
                    if (write >= output.Length) return 0;
                    output[write++] = b;
                }
                a = b;
                da = db;
            }
            return write;
        }

        // a,b are waterline endpoints, m. u,v are mitered inland vectors.
        // length is horizontal strip length, m. p is a slope coordinate, m.
        // lift is outward mineral relief, m.
        static V BankPoint(V a, V b, V u, V v, float length, UV p, float lift)
        {
            float t = Sat(p.X / length); // Along-edge fraction.
            float q = Sat(p.Y / 5.05f); // Cross-slope fraction.
            V inland = V.Lerp(u, v, t); // Mitered local slope axis.
            V outward = Unit(-inland, Z); // Water-facing unit direction.
            V normal = Unit(Y + outward * .66f, Y); // Slope normal.
            float toe = Smooth(0, .52f, p.Y); // Waterline embedment fraction.
            float crest = Smooth(4.2f, 5.05f, p.Y); // Crest flattening fraction.
            V surface = V.Lerp(a, b, t) + inland * (q * 4.21f) + Y * (q * 2.78f);
            // surface is the interface with the mineral backing, m.
            return surface + normal * (lift * toe * (1 - .28f * crest));
        }

        // cell is a convex block perimeter in slope coordinates, m.
        // n is its active corner count. id is the variation address.
        // a,b,u,v,length describe the parent slope strip.
        // allowance is the remaining local triangle budget.
        void ArmourCell(UV[] cell, int n, int id, V a, V b, V u, V v,
                        float length, int allowance)
        {
            if (n < 3 || allowance < n + 2) return;
            UV centre = UV.Zero; // Cell centroid estimate, m.
            for (int i = 0; i < n; i++) centre += cell[i]; // i is a cell corner.
            centre /= n;

            float area = 0; // Double polygon area, square m.
            float radius = 0; // Furthest perimeter distance, m.
            for (int i = 0; i < n; i++) // i is a block perimeter edge.
            {
                UV l = cell[i] - centre, r = cell[(i + 1) % n] - centre;
                // l,r are local edge endpoints, m.
                area += l.X * r.Y - l.Y * r.X;
                radius = Max(radius, l.Length());
            }
            if (Abs(area) < .022f) return;

            float size = Sqrt(Abs(area) * .5f); // Equivalent block width, m.
            float height = Min(.72f, (.26f + .3f * H(id, 502)) * size);
            // height is the exposed relief above the underlying bank, m.
            float shrink = Max(.8f, 1 - .055f / Max(.12f, radius));
            // shrink is the joint opening fraction.
            V[] baseRing = new V[n]; // Embedded fracture perimeter, m.
            for (int i = 0; i < n; i++) // i is a perimeter vertex.
            {
                UV q = centre + (cell[i] - centre) * shrink; // Joint inset, m.
                baseRing[i] = BankPoint(a, b, u, v, length, q,
                                        -.037f + .019f * R(id, i + 503));
            }

            int capCount = n >= 5 && allowance >= n + 4 ? 3 : 2;
            // capCount is the number of elevated fracture vertices.
            int offset = (int)(H(id, 514) * n) % n; // Random crown phase.
            for (int i = 0, full = capCount; i < full; i++) // i is a top corner. Two of them half a turn apart would fold a face over.
            {
                UV q0 = cell[(i * n / full + offset) % n] - centre; // Foot corner under this top corner, m.
                UV q1 = cell[((i + 1) * n / full + offset) % n] - centre; // And under the next one, m.
                if ((q0.X * q1.Y - q0.Y * q1.X) * area < .17f * Abs(area) * q0.Length() * q1.Length())
                    capCount = allowance >= 3 * n ? n : 1; // A full top ring, or one peak where triangles run out.
            }
            V[] crown = new V[capCount]; // Elevated fracture vertices, m.
            int[] corners = new int[capCount + 1]; // Crown-to-perimeter assignments.

            for (int i = 0; i < capCount; i++) // i is a crown vertex.
            {
                int index = i * n / capCount; // Local perimeter index.
                corners[i] = index;
                UV q = cell[(index + offset) % n]; // Associated corner, m.
                float t = .47f + .25f * H(id, 518 + i); // Crown radius fraction.
                UV p = centre + (q - centre) * t; // Fracture crest location, m.
                float h = height * (.69f + .53f * H(id, 527 + i));
                // h is individual corner relief, m.
                crown[i] = BankPoint(a, b, u, v, length, p, h);
            }
            corners[capCount] = n;

            V inward = Unit(V.Lerp(u, v, Sat(centre.X / length)), Z);
            // inward is the local bank direction.
            V normal = Unit(Y - inward * .66f, Y); // General exposed slope normal.

            V ring = V.Zero; // Area vector of the foot, square m.
            for (int i = 0; i < n; i++) // i is a perimeter edge.
                ring += V.Cross(baseRing[i] - baseRing[0], baseRing[(i + 1) % n] - baseRing[0]);
            float hand = V.Dot(ring, normal) < 0 ? -1 : 1; // Corner order sign, seen from outside.
            for (int i = 0; i < capCount; i++) // i is a crown sector.
            {
                V peak = crown[i]; // Upper corner, m.
                int next = (i + 1) % capCount; // Following crown vertex.
                for (int j = corners[i]; j < corners[i + 1]; j++)
                    // j is a perimeter fracture edge.
                {
                    V l = baseRing[(j + offset) % n];
                    V r = baseRing[(j + 1 + offset) % n];
                    // l,r are the embedded joint ends, m.
                    Tri(Stone, l, r, peak, V.Cross(r - l, peak - l) * hand);
                }
                V corner = baseRing[(corners[i + 1] + offset) % n];
                // corner is the shared perimeter junction, m.
                Tri(Stone, peak, corner, crown[next], V.Cross(corner - peak, crown[next] - peak) * hand);
            }

            for (int i = 1; i < capCount - 1; i++) // i is a top facet.
                Tri(Stone, crown[0], crown[i], crown[i + 1], V.Cross(crown[i] - crown[0], crown[i + 1] - crown[0]) * hand);
        }

        // a,b are strip ends, m. u,v are end miter directions.
        // seed selects the rock population. budget is a local triangle limit.
        void RockStrip(V a, V b, V u, V v, int seed, int budget)
        {
            float length = V.Distance(a, b); // Horizontal strip length, m.
            if (length < .12f || budget < 10) return;

            int start = triangles; // Triangle counter at strip entry.
            int count = Math.Max(2, budget / 10); // Desired number of blocks.
            count = Math.Min(155, count);
            UV[] sites = new UV[count]; // Irregular partition sites, m.
            float[] weights = new float[count]; // Squared mineral growth bias, m².

            for (int i = 0; i < count; i++) // i is a candidate rock.
            {
                UV best = UV.Zero; // Selected site, m.
                float bestDistance = -1; // Best separation score, square m.
                int tries = 2 + (int)(H(seed + i, 531) * 4); // Dart attempts.
                for (int k = 0; k < tries; k++) // k is a trial location.
                {
                    UV p = new UV(H(seed + i * 19, k * 2 + 532) * length,
                                  H(seed + i * 19, k * 2 + 533) * 5.05f);
                    // p is a trial slope coordinate, m.
                    float distance = 10000; // Nearest previous site distance, m².
                    for (int j = 0; j < i; j++) // j is an existing site.
                        distance = Min(distance, UV.DistanceSquared(p, sites[j]));
                    if (distance > bestDistance)
                    {
                        bestDistance = distance;
                        best = p;
                    }
                }
                sites[i] = best;
                weights[i] = .21f * R(seed + i, 548);
                if (H(seed + i, 549) < .047f) weights[i] += .5f;
            }

            UV[] first = new UV[40], second = new UV[40]; // Clip buffers, m.
            for (int i = 0; i < count; i++) // i is a partition cell.
            {
                if (triangles - start + 6 > budget) break;
                UV[] input = first, output = second; // Active buffer references.
                input[0] = new UV(0, 0);
                input[1] = new UV(length, 0);
                input[2] = new UV(length, 5.05f);
                input[3] = new UV(0, 5.05f);
                int n = 4; // Active polygon vertex count.

                for (int j = 0; j < count && n >= 3; j++)
                    // j is a neighboring partition site.
                {
                    if (i == j) continue;
                    UV normal = sites[j] - sites[i]; // Bisector direction, m.
                    float constant = (sites[j].LengthSquared() - weights[j] -
                                      sites[i].LengthSquared() + weights[i]) * .5f;
                    // constant is the weighted bisector plane term, square m.
                    n = Clip(input, n, output, normal, constant);
                    (input, output) = (output, input);
                }

                int remaining = budget - (triangles - start); // Remaining triangles.
                ArmourCell(input, n, seed * 211 + i, a, b, u, v, length, remaining);
            }
        }

        // bank is a charted arm. budget is the complete detail allowance.
        void RockFaces(Bank bank, int budget)
        {
            float usedLength = 0; // Completed waterline distance, m.
            int start = triangles; // Triangle count before detailing this arm.
            int serial = 0; // Independent strip variation index.

            for (int i = 0; i < bank.Edge.Length - 1; i++) // i is a bank interval.
            {
                V a = bank.Edge[i], b = bank.Edge[i + 1]; // Interval endpoints, m.
                float length = V.Distance(a, b); // Interval length, m.
                int divisions = Math.Max(1, (int)Ceiling(length / 13.8f));
                // divisions is the number of short irregular partition regions.

                for (int j = 0; j < divisions; j++) // j is a partition strip.
                {
                    float t0 = j / (float)divisions, t1 = (j + 1f) / divisions;
                    // t0,t1 are along-edge fractions.
                    V p = V.Lerp(a, b, t0), q = V.Lerp(a, b, t1);
                    // p,q are strip ends, m.
                    V u = V.Lerp(bank.In[i], bank.In[i + 1], t0);
                    V v = V.Lerp(bank.In[i], bank.In[i + 1], t1);
                    // u,v are local inland displacement ratios.
                    usedLength += length / divisions;
                    int target = (int)(budget * Min(1, usedLength / bank.Length));
                    // target is the cumulative triangle allocation.
                    int allowance = Math.Min(Limit - triangles,
                                             target - (triangles - start));
                    // allowance is the available local budget.
                    if (allowance > 8)
                        RockStrip(p, q, u, v, bank.Seed + serial * 389, allowance);
                    serial++;
                }
            }
        }

        void Breakwaters()
        {
            group = Fixed;
            Bank north = MakeBank(P(219.2f, 511.6f), P(230.7f, 496.2f), 14001);
            // north is the long outer charted arm.
            Bank south = MakeBank(P(681, 320.4f), P(785, 221.5f), 29003);
            // south is the shorter hooked charted arm.

            BankCore(north);
            BankCore(south);
            int budget = Math.Max(0, Limit - triangles - 8);
            // budget is the remaining mineral geometry allowance.
            int first = (int)(budget * north.Length / (north.Length + south.Length));
            // first is the north arm allocation, triangles.
            RockFaces(north, first);
            RockFaces(south, Math.Max(0, Limit - triangles - 8));
        }

        public SoundingArt()
        {
            Prepare();
            WorkingDocks();
            Conveyor();
            Walkways();
            Architecture();
            Fleet();
            Breakwaters();

            buckets.Clear();
            buildings.Clear();
            bridges.Clear();
            fingers.Clear();
            posts.Clear();
            vessels.Clear();
            slips.Clear();
            runs.Clear();
        }

        // Periodic material synthesis.
        // Albedo is sRGB. Normals and HDRP mask channels are linear.
        public sealed class Maps
        {
            public const int Size = 1024; // Texture edge length, pixels.
            public readonly byte[] Colour = new byte[Size * Size * 4];
            // Colour is RGBA albedo, bytes.
            public readonly byte[] Normal = new byte[Size * Size * 4];
            // Normal is an encoded tangent-space unit normal, RGBA bytes.
            public readonly byte[] Mask = new byte[Size * Size * 4];
            // Mask is metal, ambient occlusion, unused, smoothness, bytes.

            // x is a normalized channel.
            static byte Byte(float x) => (byte)(Sat(x) * 255 + .5f);

            // r,g,b are sRGB channel values in byte units.
            static V RGB(float r, float g, float b) => new V(r, g, b) / 255;

            // x is a phase in cycles. Result is distance to a repeat boundary.
            static float Seam(float x) => Abs(Frac(x + .5f) - .5f);

            // u,v are texture coordinates, repeats. nx,ny are lattice periods.
            // seed is a deterministic field address.
            static float Noise(float u, float v, int nx, int ny, int seed)
            {
                float x = Frac(u) * nx, y = Frac(v) * ny; // Lattice coordinates.
                int i = (int)x, j = (int)y; // Lower lattice indices.
                int r = i + 1 == nx ? 0 : i + 1; // Wrapped horizontal neighbor.
                int t = j + 1 == ny ? 0 : j + 1; // Wrapped vertical neighbor.
                float a = x - i, b = y - j; // Local fractions.
                a = a * a * (3 - 2 * a);
                b = b * b * (3 - 2 * b);
                return Mix(Mix(H(i + seed, j), H(r + seed, j), a),
                           Mix(H(i + seed, t), H(r + seed, t), a), b);
            }

            // Shared periodic fields are calculated once for the entire palette.
            // Directional fiber, grain, runoff and broad exposure have distinct
            // correlation lengths and are deliberately weak on painted boats.
            static class Fields
            {
                internal static readonly float[] Body = new float[Size * Size];
                // Body is broad weathering, fraction.
                internal static readonly float[] Wear = new float[Size * Size];
                // Wear is intermediate surface exposure, fraction.
                internal static readonly float[] Fine = new float[Size * Size];
                // Fine is granular texture, fraction.
                internal static readonly float[] Rain = new float[Size * Size];
                // Rain is the vertical runoff field, fraction.
                internal static readonly float[] Grain = new float[Size * Size];
                // Grain is longitudinal timber grain, fraction.
                internal static readonly float[] Warp = new float[Size * Size];
                // Warp is the curved fiber displacement field, fraction.
                internal static readonly float[] Chips = new float[Size * Size];
                // Chips is fine aggregate, fraction.
                internal static readonly float[] Speck = new float[Size * Size];
                // Speck is sub-texel roughness, fraction.
                internal static readonly float[] Clast = new float[Size * Size];
                // Clast is a signed aggregate brightness change, fraction.
                internal static readonly float[] Depth = new float[Size * Size];
                // Depth is the aggregate surface-height change, m.
                internal static readonly float[] Rust = new float[Size * Size];
                // Rust is continuous corrosion below sheet fixings, fraction.

                // count is the number of inclusions. lo,hi are radius limits, px.
                // seed is the population address. pits selects depressions.
                static void Scatter(int count, float lo, float hi, int seed, bool pits)
                {
                    for (int i = 0; i < count; i++) // i is a mineral inclusion.
                    {
                        int id = seed + i * 29; // Individual variation address.
                        float x = H(id, 1) * Size, y = H(id, 2) * Size;
                        // x,y are the wrapped centre, pixels.
                        float radius = Mix(lo, hi, H(id, 3) * H(id, 3));
                        // radius is the long inclusion radius, pixels.
                        float minor = radius * (.39f + .54f * H(id, 4));
                        // minor is the short inclusion radius, pixels.
                        float angle = H(id, 5) * Turn; // Inclusion rotation, radians.
                        float c = Cos(angle), s = Sin(angle); // Rotation coefficients.
                        float tint = pits ? -.32f : R(id, 6) * .394f;
                        // tint is the relative albedo change.
                        float height = pits ? -.0028f : .00065f + radius * .00041f;
                        // height is exposed aggregate relief, m.
                        int extent = (int)Ceiling(radius + 1); // Raster half-width, px.

                        for (int j = (int)y - extent; j <= (int)y + extent; j++)
                            // j is an unwrapped candidate row, pixels.
                        for (int k = (int)x - extent; k <= (int)x + extent; k++)
                            // k is an unwrapped candidate column, pixels.
                        {
                            float dx = k + .5f - x, dy = j + .5f - y;
                            // dx,dy are centre offsets, pixels.
                            float u = (dx * c + dy * s) / radius;
                            float v = (dy * c - dx * s) / minor;
                            // u,v are normalized inclusion coordinates.
                            float distance = Max(Max(Abs(u), Abs(v)),
                                                 Max(Abs(.72f * u + .76f * v),
                                                     Abs(.63f * u - .89f * v)));
                            // distance is the angular inclusion distance.
                            if (distance > 1.14f) continue;
                            int q = ((j + Size) & (Size - 1)) * Size +
                                    ((k + Size) & (Size - 1));
                            // q is the wrapped texel index.
                            float coverage = 1 - Smooth(.68f, 1.13f, distance);
                            // coverage is the antialiased mineral fraction.
                            Clast[q] = Mix(Clast[q], tint, coverage);
                            Depth[q] = Mix(Depth[q], height * (1 - .31f * distance),
                                           coverage);
                        }
                    }
                }

                // x,y are a sheet fixing in pixels. seed controls rust-run length.
                static void Corrosion(int x, int y, int seed)
                {
                    int length = 17 + (int)(H(seed, 71) * 157); // Run length, pixels.
                    float width = 1.7f + H(seed, 72) * 4.6f; // Run half-width, pixels.
                    float strength = .23f + .71f * H(seed, 73); // Oxide opacity.

                    for (int j = -5; j < length; j++) // j is distance down, pixels.
                    {
                        float t = Sat(j / (float)length); // Downward run fraction.
                        float spread = width * (1 - .69f * t) + .51f;
                        // spread is local stain half-width, pixels.
                        float drift = .73f * Sin(j * .057f + seed) +
                                      1.51f * Sin(j * .021f + seed * .31f);
                        // drift is lateral water movement, pixels.
                        int extent = (int)Ceiling(spread * 2.1f + 3);
                        // extent is raster search half-width, pixels.

                        for (int i = -extent; i <= extent; i++)
                            // i is a transverse pixel offset.
                        {
                            float d = Abs(i - drift) / spread; // Normalized lateral gap.
                            float edge = 1 - Smooth(.13f, 1.98f, d);
                            // edge is the stain coverage.
                            float head = Smooth(-5, 1, j); // Fixing transition.
                            int q = ((y - j + Size * 2) & (Size - 1)) * Size +
                                    ((x + i + Size) & (Size - 1));
                            // q is the wrapped texel index.
                            float ragged = .64f + .25f * Rain[q] + .19f * Fine[q];
                            // ragged is pigment variability.
                            float cover = strength * edge * head *
                                          (1 - Smooth(.39f, 1, t)) * ragged;
                            // cover is the local rust fraction.
                            Rust[q] = Max(Rust[q], cover);
                        }
                    }
                }

                static Fields()
                {
                    for (int j = 0; j < Size; j++) // j is a texture row.
                    for (int i = 0; i < Size; i++) // i is a texture column.
                    {
                        int q = j * Size + i; // Linear pixel index.
                        float u = (i + .5f) / Size, v = (j + .5f) / Size;
                        // u,v are texel-centre coordinates, repeats.
                        float a = Noise(u, v, 7, 9, 19); // Broad warp, fraction.
                        float b = Noise(u, v, 19, 23, 139); // Local warp, fraction.
                        float x = u + .029f * (a - .5f) + .008f * (b - .5f);
                        float y = v + .025f * (b - .5f) + .012f * (a - .5f);
                        // x,y are distorted periodic coordinates, repeats.

                        Body[q] = Noise(x, y, 5, 7, 227);
                        Wear[q] = Noise(x, y, 31, 29, 377);
                        Fine[q] = Noise(x, y, 117, 133, 433);
                        Chips[q] = Noise(x, y, 213, 197, 521);
                        Rain[q] = Noise(u + .0041f * b, v, 151, 11, 643);
                        Grain[q] = Noise(u + .008f * a + .0021f * b,
                                         v, 303, 13, 787);
                        Warp[q] = Noise(u + .006f * b, v, 47, 6, 907);
                        Speck[q] = H(i + 5171, j + 8191);
                    }

                    Scatter(3100, 1.8f, 7.7f, 170001, false);
                    Scatter(12800, .62f, 2.45f, 290003, false);
                    Scatter(9400, .6f, 1.84f, 510007, true);

                    for (int j = 0; j < 4; j++) // j is a fixing course.
                    for (int i = 0; i < 12; i++) // i is a fixing column.
                    {
                        int seed = 7301 + i * 17 + j * 167; // Corrosion address.
                        if (H(seed, 70) < .59f) continue;
                        int x = (int)Round(i * Size / 12f); // Fixing coordinate, px.
                        int y = j * Size / 4; // Fixing height, px.
                        Corrosion(x, y, seed);
                    }
                }
            }

            // index is a material-array index.
            static V Base(int index)
            {
                switch (index)
                {
                    case 0: return RGB(119, 113, 101);
                    case 1: return RGB(48, 42, 36);
                    case 2: return RGB(161, 153, 136);
                    case 3: return RGB(150, 157, 158);
                    case 4: return RGB(218, 219, 211);
                    case 5: return RGB(159, 169, 170);
                    case 6: return RGB(31, 43, 49);
                    case 7: return RGB(27, 29, 30);
                    case 8: return RGB(116, 39, 37);
                    case 9: return RGB(39, 80, 134);
                    case 10: return RGB(220, 79, 63);
                    case 11: return RGB(213, 166, 50);
                    case 12: return RGB(142, 159, 167);
                    case 13: return RGB(137, 139, 134);
                    case 14: return RGB(103, 126, 143);
                    case 15: return RGB(111, 119, 122);
                    case 16: return RGB(108, 83, 69);
                    case 17: return RGB(57, 120, 117);
                    case 18: return RGB(177, 102, 58);
                    default: return RGB(67, 70, 71);
                }
            }

            // surface is a registered material key.
            public Maps(string surface)
            {
                int index = Array.IndexOf(Surfaces, surface); // Material index.
                if (index < 0)
                    throw new ArgumentException("Unknown Seward material.", nameof(surface));

                const int n = Size; // Texture dimension, pixels.
                V paint = Base(index); // Base sRGB albedo.
                float scale = Scale(surface); // Texture repeat width, m.
                float[] height = new float[n * n]; // Surface displacement, m.
                bool timber = index == 0 || index == 1; // Timber family flag.
                bool siding = index == 13 || index == 14 || index == 17 || index == 18;
                // siding marks horizontal painted lap siding.
                bool roofing = index == 15 || index == 16; // Seam roof flag.

                for (int j = 0; j < n; j++) // j is a texture row, pixels.
                for (int i = 0; i < n; i++) // i is a texture column, pixels.
                {
                    int q = j * n + i, k = q * 4; // Pixel and channel offsets.
                    float u = (i + .5f) / n, v = (j + .5f) / n;
                    // u,v are texture coordinates, repeats.
                    float body = Fields.Body[q], wear = Fields.Wear[q];
                    // body,wear are broad and intermediate weathering fractions.
                    float fine = Fields.Fine[q], chip = Fields.Chips[q];
                    // fine,chip are grain-size noise fields.
                    float rain = Fields.Rain[q], speck = Fields.Speck[q];
                    // rain,speck are runoff and micrograin fractions.
                    float grain = Fields.Grain[q], warp = Fields.Warp[q];
                    // grain,warp are timber fiber and curvature fractions.
                    float metal = 0, ao = 1, smooth = .39f;
                    // metal,ao,smooth are HDRP mask fractions.
                    float relief = 0; // Local surface height, m.
                    V colour = paint; // Current albedo, normalized sRGB.

                    if (timber)
                    {
                        int count = index == 0 ? 16 : 7; // Boards per tile.
                        float x = u * count; // Board coordinate, cycles.
                        int id = (int)x; // Plank index within the tile.
                        float board = H(id, 611); // Board-specific bleaching.
                        float fibre = .5f + .5f * Sin(Turn *
                                      (151 * u + .74f * warp + .21f * body +
                                       .086f * wear));
                        // fibre is a curved growth-ring profile.
                        float joint = index == 0 ?
                            1 - Smooth(.007f, .034f, Seam(x)) : 0;
                        // joint is the dark board gap fraction.
                        float check = (1 - Smooth(.013f, .058f,
                                       Seam(53 * u + .28f * warp + .093f * body))) *
                                      Smooth(.48f, .8f, .61f * rain + .39f * wear);
                        // check is a broken lengthwise split.
                        float dx = Seam(x - .21f), dy = Seam(v * 3);
                        // dx,dy are fastener phase distances.
                        float nail = index == 0 ?
                            1 - Smooth(.0005f, .0032f, dx * dx + dy * dy) : 0;
                        // nail is a recessed fastening head.
                        float salt = Smooth(.33f, .8f,
                                           .52f * body + .27f * warp + .21f * grain);
                        // salt is broad wind and water bleaching.
                        float value = .64f + .33f * board + .116f * grain +
                                      .063f * fibre + .101f * salt +
                                      .069f * wear + .037f * speck -
                                      .53f * joint - .27f * check;
                        // value is weathered brightness.
                        colour = paint * value;
                        if (index == 0)
                            colour = V.Lerp(colour, RGB(158, 156, 145),
                                            .16f * salt * (1 - joint));
                        else
                            colour = V.Lerp(colour, RGB(34, 36, 32), .29f * rain);
                        colour = V.Lerp(colour, RGB(66, 62, 55), nail);
                        relief = .00131f * (fibre - .5f) + .00218f * (grain - .5f) +
                                 .0007f * (speck - .5f) + .0009f * (board - .5f) -
                                 .0075f * joint - .0037f * check - .0013f * nail;
                        ao = 1 - .48f * joint - .23f * check - .12f * nail;
                        metal = .42f * nail;
                        smooth = (index == 0 ? .19f : .38f) + .14f * rain -
                                 .11f * check - .13f * joint;
                    }
                    else if (index == 2 || index == 19)
                    {
                        bool rock = index == 19; // Loose mineral material flag.
                        float inclusion = Fields.Clast[q]; // Signed mineral tint.
                        float mottling = .29f * body + .28f * wear + .18f * fine +
                                         .14f * chip + .11f * speck;
                        // mottling is stone matrix brightness.
                        float vein = Seam(5 * u + 3 * v + .31f * body +
                                          .121f * wear + .035f * fine);
                        // vein is warped fracture distance, cycles.
                        float fissure = (1 - Smooth(.002f, .016f, vein)) *
                                        Smooth(.44f, .77f, wear);
                        // fissure is the discontinuous fracture coverage.
                        float wash = Smooth(.52f, .79f, .53f * rain +
                                            .3f * body + .17f * fine);
                        // wash is damp mineral staining.
                        float tint = 1 + (rock ? .58f : .28f) * (mottling - .5f) +
                                     inclusion * (rock ? .59f : .38f) -
                                     fissure * (rock ? .273f : .076f);
                        // tint is aggregate brightness.
                        colour = paint * tint;
                        if (rock)
                            colour = V.Lerp(colour, RGB(78, 69, 58),
                                            .28f * wash);
                        else
                            colour = V.Lerp(colour, RGB(119, 116, 106),
                                            .123f * wash);
                        relief = (rock ? .012f : .002f) * (wear - .5f) +
                                 (rock ? .006f : .0017f) * (fine - .5f) +
                                 .00108f * (speck - .5f) +
                                 Fields.Depth[q] * (rock ? 1.72f : .69f) -
                                 fissure * (rock ? .0071f : .00135f);
                        ao = .979f - .291f * fissure + Min(0, inclusion) * .41f;
                        smooth = (rock ? .183f : .249f) + wash * .159f +
                                 .059f * fine;
                    }
                    else if (index == 12)
                    {
                        float x = u * 36; // Corrugation phase, cycles.
                        float wave = .5f + .5f * Cos(Turn * x);
                        // wave is the shallow rib profile.
                        float lap = 1 - Smooth(.005f, .022f, Seam(u * 4));
                        // lap is the overlap between metal sheets.
                        float dx = Seam(u * 12), dy = Seam(v * 4);
                        // dx,dy are fixing phase distances.
                        float bolt = 1 - Smooth(.00027f, .00187f,
                                               dx * dx + dy * dy);
                        // bolt is fastening-head coverage.
                        float rust = Fields.Rust[q]; // Streak opacity.
                        float fade = .52f * body + .29f * rain + .19f * wear;
                        // fade is diffuse sheet exposure.
                        V dull = RGB(170, 178, 177); // Sun-bleached sheet paint.
                        colour = V.Lerp(paint, dull, fade * .48f);
                        colour *= .937f + wave * .047f + wear * .046f +
                                  .022f * speck - .078f * lap;
                        colour = V.Lerp(colour, RGB(128, 73, 46) *
                                        (.8f + .36f * fine), rust);
                        colour = V.Lerp(colour, RGB(80, 78, 69), bolt);
                        relief = .0041f * wave + .00161f * lap +
                                 .00192f * bolt + .00027f * (speck - .5f) +
                                 .00046f * rust;
                        metal = .126f * (1 - rust) + bolt * .48f;
                        ao = .986f - .087f * lap - .047f * (1 - wave);
                        smooth = .317f + .079f * rain - .148f * rust;
                    }
                    else if (siding)
                    {
                        float course = Frac(v * 17); // Siding course phase.
                        float gap = 1 - Smooth(.008f, .044f, Seam(v * 17));
                        // gap is the underside shadow of a lap.
                        float streak = Smooth(.45f, .81f,
                                              .58f * rain + .42f * body);
                        // streak is rain-exposed weathering.
                        float wearMark = Smooth(.69f, .86f,
                                               .44f * wear + .34f * fine +
                                               .22f * speck);
                        // wearMark is fine paint erosion.
                        colour = paint * (.936f + .086f * body + .041f * wear +
                                          .018f * speck - .16f * gap -
                                          .061f * streak);
                        colour = V.Lerp(colour, RGB(143, 136, 117),
                                        wearMark * .265f);
                        relief = .0035f * course - .0028f * gap +
                                 .00033f * (grain - .5f) -
                                 .00051f * wearMark;
                        ao = 1 - .219f * gap;
                        smooth = .264f + .063f * rain - .077f * wearMark;
                    }
                    else if (roofing)
                    {
                        float seam = 1 - Smooth(.011f, .043f, Seam(u * 9));
                        // seam is the raised folded roof joint.
                        float edge = 1 - Smooth(.039f, .078f, Seam(u * 9));
                        // edge is the broader seam shoulder.
                        float streak = Smooth(.42f, .793f,
                                              .61f * rain + .39f * body);
                        // streak is roof runoff coverage.
                        float oxidation = Smooth(.62f, .85f,
                                                 .47f * wear + .36f * rain +
                                                 .17f * fine);
                        // oxidation is localized weathering.
                        colour = paint * (.926f + .084f * body + .042f * speck +
                                          .054f * seam - .086f * streak);
                        colour = V.Lerp(colour, RGB(124, 83, 59), oxidation * .39f);
                        relief = .009f * seam + .0024f * edge +
                                 .00042f * (fine - .5f);
                        ao = .99f - .087f * (edge - seam);
                        smooth = .395f + .112f * rain - .144f * oxidation;
                        metal = .36f * (1 - oxidation);
                    }
                    else if (index == 3)
                    {
                        float bloom = Smooth(.34f, .78f,
                                             .52f * body + .31f * wear + .17f * fine);
                        // bloom is patchy zinc oxidation.
                        float scratch = (1 - Smooth(.008f, .049f,
                                         Seam(v * 119 + .31f * body))) *
                                         Smooth(.51f, .83f, wear);
                        // scratch is occasional horizontal abrasion.
                        colour = paint * (.895f + .086f * fine + .061f * speck +
                                          .079f * bloom - .047f * scratch);
                        metal = .731f - .319f * bloom;
                        smooth = .487f + .118f * grain - .146f * bloom;
                        relief = .00042f * (fine - .5f) +
                                 .00023f * (speck - .5f) - .00048f * scratch;
                    }
                    else if (index == 6)
                    {
                        float film = Smooth(.47f, .773f,
                                            .47f * rain + .31f * body + .22f * fine);
                        // film is the salt film fraction.
                        colour = V.Lerp(paint, RGB(61, 75, 80), film * .49f);
                        smooth = .876f - film * .223f;
                        relief = .000086f * (fine - .5f);
                    }
                    else if (index == 7)
                    {
                        float rub = Smooth(.53f, .81f,
                                           .41f * wear + .37f * fine + .22f * speck);
                        // rub is polished rubber coverage.
                        colour = paint * (.874f + .187f * body + .094f * speck +
                                          .136f * rub);
                        relief = .00073f * (fine - .5f) +
                                 .00049f * (speck - .5f);
                        smooth = .255f + .28f * rub;
                    }
                    else
                    {
                        bool cloth = index == 9; // Blue canvas family flag.
                        bool buoy = index == 10; // Flexible net float finish.
                        float streak = Smooth(.55f, .818f,
                                              .57f * rain + .28f * body +
                                              .15f * fine);
                        // streak is rain and salt discoloration.
                        float scuff = Smooth(.673f, .887f,
                                             .46f * wear + .35f * fine +
                                             .19f * speck);
                        // scuff is abrasion coverage.
                        float exposure = .945f + .041f * body + .033f * fine +
                                         .024f * speck - .046f * streak;
                        // exposure is the intact paint brightness.
                        colour = paint * exposure;
                        colour = V.Lerp(colour, RGB(147, 144, 132),
                                        scuff * (buoy ? .16f : .224f));
                        relief = .00029f * (fine - .5f) +
                                 .00022f * (speck - .5f) - .00031f * scuff;
                        smooth = (cloth ? .234f : buoy ? .438f : .479f) +
                                 .076f * rain - .119f * scuff;

                        if (cloth)
                        {
                            float weave = .5f + .5f * Cos(Turn * (173 * u + 7 * v));
                            // weave is the restrained woven thread height.
                            relief += .00019f * (weave - .5f);
                            colour *= .976f + .048f * weave;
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

                float dz = 2 * scale / n; // Central derivative separation, m.
                for (int j = 0; j < n; j++) // j is the current texel row.
                {
                    int row = j * n; // Current row offset, pixels.
                    int up = ((j + 1) & (n - 1)) * n; // Wrapped upper row.
                    int down = ((j + n - 1) & (n - 1)) * n; // Wrapped lower row.
                    for (int i = 0; i < n; i++) // i is the current texel column.
                    {
                        int q = row + i, k = q * 4; // Pixel and byte offsets.
                        float dx = height[row + ((i + n - 1) & (n - 1))] -
                                   height[row + ((i + 1) & (n - 1))];
                        // dx is the wrapped U height difference, m.
                        float dy = height[down + i] - height[up + i];
                        // dy is the wrapped V height difference, m.
                        float inv = .5f / Sqrt(dx * dx + dy * dy + dz * dz);
                        // inv is half the reciprocal normal length, inverse m.
                        Normal[k] = Byte(.5f + dx * inv);
                        Normal[k + 1] = Byte(.5f + dy * inv);
                        Normal[k + 2] = Byte(.5f + dz * inv);
                        Normal[k + 3] = 255;
                    }
                }
            }
        }
    }
}
