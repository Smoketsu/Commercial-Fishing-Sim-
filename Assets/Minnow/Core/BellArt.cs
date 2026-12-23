using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Bell Bank, round two, pass three. Chart metres, east/up/north.
    public sealed class BellArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.

        const string Rock="Basalt";       // Offshore basalt key.
        const string Ash="GreyLava";      // Mountain mineral atlas key.
        const string Wet="Wrack";         // Offshore wet basalt and timber key.
        const string Talus="Scree";       // Gravel and scree key.
        public const string Turf="BentGrass";    // Maritime bent grass key.
        public const string Dry="WindGrass";     // Exposed grass key.
        const string Brine="ShoreWet";    // Wet coastal lava key.
        const string Snow="OldSnow";      // Residual snow key.
        const string Birds="BirdLedge";   // Nesting ledge and cliff key.
        const string Red="RedBoards";     // Painted boarding key.
        const string Lava="ShoreLava";     // Dry coastal lava key.
        const string Blue="BlueSheet";    // Blue corrugated iron key.
        const string Roof="RoofSheet";    // Roofing iron key.
        const string Lime="Render";       // Render and joinery key.
        const string Green="GreenSheet";  // Green iron key.
        const string White="WhiteSheet";  // Pale iron key.
        const string Gold="SignalYellow"; // Yellow enamel key.
        const string Wood="PitchPine";     // Marine timber key.
        const string Stone="Concrete";    // Concrete key.
        const string Iron="Galvanised";   // Galvanised steel key.
        const string Glass="Window";      // Unlit glazing key.
        const string Brick="KilnBrick";   // Fired brick key.
        const string Rust="OxideSheet";   // Oxide-painted sheet key.
        const string Tar="Tar";           // Tar and rubber key.

        // Internal selections share the GreyLava atlas. They never become additional surfaces.
        const string Rush="RushGrass";    // Moist grass selection. Not drawn now, but its place in the atlas stays.
        const string Grey="NorthLava";    // Northern mountain slope selection.
        const string DarkFan="NorthFan";  // Northern scree selection.
        const string DarkBed="NorthBed";  // Northern cliff selection.

        public static readonly string[] Surfaces={
            Rock,Ash,Wet,Talus,Turf,Dry,Brine,Snow,Birds,Red,Lava,Blue,
            Roof,Lime,Green,White,Gold,Wood,Stone,Iron,Glass,Brick,Rust,Tar
        }; // Registered non-emissive keys in texture generation order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.

        const float Tau=2*PI;       // Full revolution, radians.
        const float Bottom=-6;      // Submerged termination, m.
        const float Cell=112;       // Horizontal mesh bucket width, m.
        const int Limit=349900;     // Complete geometry allowance, triangles.
        const int LipRow=10;        // Exposed rock profile terminal row.
        const int GrassRows=3;      // Fine inland turf intervals.
        const float LipGap=1.06f;   // Minimum inland ring separation, m.
        const float IslandRim=.91f; // Island fine-strip terminal radius fraction.
        const float HeadRim=.92f;   // Eastern fine-strip terminal radius fraction.
        const float LandRim=23.2f;  // Mainland fine-strip terminal setback, m.

        static readonly float[] Horizons={
            0,31,43,55,68,79,89,99,107,110,116,119,
            124,127,150,152,161,167,170,181,184,190,193,
            202,205,234,236,245,250,253,263,266,273,276,
            288,291,312,314,321,326,329,339,342,349,352,
            361,364,391,393,399,405,408,415,425
        }; // Candidate mountain geological horizons, m.

        static readonly float[] ValleyZ={
            -205,-102,-54,6,41,79,111,154,176,209,231,263,
            283,309,329,378,410,429,464,484,533,557,590,
            616,669,694,746,806,927
        }; // Valley shoulder control northings, m.

        static readonly float[] ValleyH={
            301,329,350,371,367,354,321,310,276,266,222,208,
            157,128,57,55,63,102,115,164,177,220,231,
            271,284,310,327,332,342
        }; // Valley shoulder elevations, m.

        public sealed class Piece
        {
            public string Surface;                // Material key.
            public List<V> Points=new List<V>();  // Triangle positions, m.
            public List<V> Normals=new List<V>(); // Unit shading normals.
            public List<UV> Uv=new List<UV>();    // Texture coordinates, repeats.
            internal V Low,High;                  // Axis-aligned bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Static scenery streams.
        public readonly List<Piece> Lighthouse=new List<Piece>(); // Lighthouse streams.
        public readonly List<Piece>[] Buoys={
            new List<Piece>(),new List<Piece>()
        }; // Floating marks in local coordinates, Low then Pair.

        readonly Dictionary<(string,int,int),Piece> buckets=
            new Dictionary<(string,int,int),Piece>(); // Material and spatial lookup.

        List<Piece> output; // Active mesh collection.
        int count;          // Completed triangle count.
        bool mountain;      // Mountain spatial grouping flag.
        bool turned;        // House rotation flag.
        bool residential;   // Residential joinery flag.
        bool clapboard;     // Horizontal red boarding flag.
        V pivot;            // House rotation centre, m.

        struct Node
        {
            internal V P; // Chart position, m.
            internal V N; // Unit shading normal, zero for hard faces.
            internal V F; // Signed material selection fields.
            internal float Bank; // Opposite stream-bank margin, m.
        }

        struct RingPoint
        {
            internal float Key; // Ordered perimeter coordinate, edges.
            internal Node Sample; // Surface sample.
        }

        struct Shore
        {
            internal V P;         // Waterline reference, m.
            internal V Tangent;   // Shoreline unit tangent.
            internal float Key;   // Ordered perimeter coordinate, edges.
            internal float Along; // Cumulative perimeter distance, m.
            internal float Width; // Buttress width, m.
            internal float U;     // Buttress station fraction.
            internal float Join;  // Cleft influence fraction.
            internal float Wall;  // Face recession, m.
            internal float Lean;  // Alongshore joint drift, m.
            internal float Water; // Waterline setback, m.
            internal float Crest; // Rock brow setback, m.
            internal float Top;   // Rock brow elevation, m.
            internal float Low;   // Stream mouth fraction.
            internal float Port;  // Urban grading fraction.
            internal float Fan;   // Rock fan envelope.
            internal float Step;  // Stepped profile fraction.
            internal float Fall;  // Fallen profile fraction.
            internal float Ramp;  // Sloping ledge fraction.
            internal float Run;   // Geological reach station, m.
            internal float Span;  // Geological reach length, m.
            internal float Slip;  // Fault displacement, m.
            internal float Tip;   // Stepped headland influence.
            internal float Corner;// Distance from chart corner, m.
            internal int Reach;   // Geological variation index.
            internal int Bay;     // Buttress variation index.
            internal int Seed;    // Profile variation index.
            internal bool Far;    // Off-chart continuation flag.
        }

        struct Site
        {
            internal V P;       // Rock attachment position, m.
            internal V U;       // Shoreline unit tangent.
            internal V Normal;  // Outward support normal.
            internal float R;   // Reference radius, m.
            internal float Rise;// Vertical aspect ratio.
            internal int Seed;  // Shape variation index.
            internal int Group; // Detail allocation index.
            internal bool Face; // Attached fragment flag.
            internal bool Damp; // Intertidal material flag.
        }

        struct Drain
        {
            internal V A,B; // Stream mouth and head, m.
            internal int Id; // Land polygon index.
            internal int Seed; // Bend variation index.
        }

        static readonly Drain[] drains={
            new Drain{A=new V(681,0,368),B=new V(726,0,362),Id=1,Seed=11},
            new Drain{A=new V(738,0,450),B=new V(758,0,416),Id=1,Seed=13},
            new Drain{A=new V(833,0,525),B=new V(856,0,484),Id=1,Seed=17},
            new Drain{A=new V(1014,0,528),B=new V(1001,0,489),Id=1,Seed=19},
            new Drain{A=new V(1099,0,274),B=new V(1064,0,291),Id=1,Seed=23},
            new Drain{A=new V(1375,0,102),B=new V(1409,0,71),Id=2,Seed=29},
            new Drain{A=new V(1496,0,204),B=new V(1489,0,165),Id=2,Seed=31},
            new Drain{A=new V(1631,0,237),B=new V(1653,0,201),Id=2,Seed=37},
            new Drain{A=new V(1736,0,178),B=new V(1698,0,166),Id=2,Seed=41}
        }; // Chart drainage axes and deterministic bend indices.

        readonly List<Site> stones=new List<Site>(); // Loose and attached rock candidates.
        readonly List<Node> mainlandFoot=new List<Node>(); // Mountain seam vertices.
        readonly List<V> fenceSites=new List<V>(); // Garden fence origins, m.

        int groundId; // Current ground polygon index.

        // e,h,n are east, up and north coordinates, m.
        static V A(float e,float h,float n)=>new V(e,h,n);

        // x is an unrestricted fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b share units and t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x share units. Returns a smooth interval fraction.
        static float S(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Bounded interval fraction.
            return t*t*(3-2*t);
        }

        // x is a phase, cycles.
        static float Fr(float x)=>x-Floor(x);

        // x is distance in characteristic widths.
        static float Bell(float x)=>Exp(-x*x);

        // p is an arbitrary vector and fallback is a unit direction.
        static V Unit(V p,V fallback)
        {
            float d=p.LengthSquared(); // Squared vector magnitude.
            return d>1e-15f?p/Sqrt(d):fallback;
        }

        // a is horizontal angle, radians.
        static V D(float a)=>A(Cos(a),0,Sin(a));

        // i,j are deterministic integer sample indices.
        static float H(int i,int j)
        {
            unchecked
            {
                uint h=(uint)i*0x9e3779b9u+(uint)j*0x85ebca6bu+
                       0xc2b2ae35u; // Mixed sample bits.
                h^=h>>16;
                h*=0x7feb352du;
                h^=h>>15;
                h*=0x846ca68bu;
                h^=h>>16;
                return (h>>8)*(1f/16777216);
            }
        }

        // x,z are lattice coordinates, cells.
        static float Noise(float x,float z)
        {
            int i=(int)Floor(x),j=(int)Floor(z); // Lower lattice indices.
            float u=Fr(x),v=Fr(z); // Interpolation fractions.
            u=u*u*(3-2*u);
            v=v*v*(3-2*v);
            return Mix(Mix(H(i,j),H(i+1,j),u),
                       Mix(H(i,j+1),H(i+1,j+1),u),v);
        }

        // x,z are lattice coordinates, cells. Returns signed noise.
        static float N(float x,float z)=>2*Noise(x,z)-1;

        // m is a material key. Returns physical repeat width, m.
        static float Scale(string m)
        {
            switch(m)
            {
                case Red:return 3.2f;
                case Blue:case Roof:case Green:case White:case Rust:return 3.6f;
                case Brick:return 2.4f;
                case Glass:return 2;
                case Iron:case Gold:case Tar:return 2.4f;
                case Lime:case Stone:return 4;
                case Wood:return 3;
                case Turf:return 7.3f;
                case Dry:return 11.9f;
                case Rush:return 9.2f;
                case Snow:return 12;
                default:return 6.4f;
            }
        }

        // dest is the new output mesh collection.
        void Select(List<Piece> dest)
        {
            buckets.Clear();
            output=dest;
        }

        // p is a local house position, m.
        V Place(V p)
        {
            if(!turned)return p;
            V d=p-pivot; // Relative local position, m.
            return pivot+A(-d.Z,d.Y,d.X);
        }

        // n is a local house unit normal.
        V Rotate(V n)=>turned?A(-n.Z,n.Y,n.X):n;

        // m is a material key and q is a face centroid, m.
        Piece Stream(string m,V q)
        {
            int i=mountain?0:(int)Floor(q.X/Cell); // East bucket index.
            int j=mountain?0:(int)Floor(q.Z/Cell); // North bucket index.
            var key=(m,i,j); // Spatial material lookup key.
            if(!buckets.TryGetValue(key,out Piece p)) // p is the destination mesh.
            {
                p=new Piece{Surface=m,Low=q,High=q};
                buckets.Add(key,p);
                output.Add(p);
            }
            return p;
        }

        // p is mesh, a is position in m, n is normal and t is UV repeats.
        static void Vertex(Piece p,V a,V n,UV t)
        {
            p.Points.Add(a);
            p.Normals.Add(n);
            p.Uv.Add(t);
            p.Low=V.Min(p.Low,a);
            p.High=V.Max(p.High,a);
        }

        // n is the proposed shading normal and f is the geometric normal.
        static V Facing(V n,V f)
        {
            float d=V.Dot(n,f); // Normal agreement fraction.
            return d<.12f?f:Unit(n+.065f*f,f);
        }

        // m is an internal material selection. Returns atlas region index.
        static int Region(string m)
        {
            if(m==Ash)return 0;
            if(m==Rush)return 1;
            if(m==Grey)return 2;
            if(m==DarkFan)return 3;
            if(m==DarkBed)return 4;
            return -1;
        }

        // region selects the atlas swatch. a,b,c are face UV coordinates, repeats.
        static void Atlas(int region,ref UV a,ref UV b,ref UV c)
        {
            UV centre=region==0?new UV(.25f,.25f):
                      region==1?new UV(.25f,.75f):
                      new UV(.75f,(region-2+.5f)/3); // Swatch centre, atlas repeats.
            UV half=region<2?new UV(.232f,.232f):
                    new UV(.232f,.148f); // Safe swatch half-extents, repeats.
            UV lo=UV.Min(a,UV.Min(b,c)),hi=UV.Max(a,UV.Max(b,c)); // Face bounds, repeats.
            UV mid=(lo+hi)*.5f; // Face texture centre, repeats.
            UV extent=(hi-lo)*.5f; // Face half-extents, repeats.
            float scale=Min(.45f,Min(half.X/Max(.0001f,extent.X),
                half.Y/Max(.0001f,extent.Y))); // Safe atlas magnification.
            UV slack=half-extent*scale; // Available translation margin, repeats.
            UV offset=new UV((2*Fr(mid.X*.713f)-1)*slack.X,
                (2*Fr(mid.Y*.817f)-1)*slack.Y); // Deterministic phase, repeats.
            a=centre+offset+(a-mid)*scale;
            b=centre+offset+(b-mid)*scale;
            c=centre+offset+(c-mid)*scale;
        }

        // m is material. a,b,c are positions in m. na,nb,nc are normals.
        // ta,tb,tc are texture repeats. custom selects supplied coordinates.
        void Tri(string m,V a,V b,V c,V na=default,V nb=default,V nc=default,
                 UV ta=default,UV tb=default,UV tc=default,bool custom=false)
        {
            V cross=V.Cross(b-a,c-a); // Oriented doubled face area, m².
            float area=cross.LengthSquared(); // Squared doubled area, m⁴.
            if(area<1e-8f)return;
            V f=cross/Sqrt(area); // Geometric unit normal.
            if(!custom)
            {
                float s=1/Scale(m); // Texture frequency, repeats/m.
                V u,v; // Orthogonal texture projection directions.
                float ax=Abs(f.X),ay=Abs(f.Y),az=Abs(f.Z); // Absolute normal components.
                if(ay>=ax&&ay>=az)
                {
                    u=X;
                    v=f.Y>0?-Z:Z;
                }
                else
                {
                    u=ax>az?(f.X>0?-Z:Z):(f.Z>0?X:-X);
                    v=Y;
                }
                if(m==Red&&clapboard)(u,v)=(v,-u);
                ta=new UV(V.Dot(a,u)*s,V.Dot(a,v)*s);
                tb=new UV(V.Dot(b,u)*s,V.Dot(b,v)*s);
                tc=new UV(V.Dot(c,u)*s,V.Dot(c,v)*s);
            }
            int region=Region(m); // Internal atlas selection index.
            if(region>=0)
            {
                Atlas(region,ref ta,ref tb,ref tc);
                m=Ash;
            }
            if(turned)
            {
                a=Place(a);b=Place(b);c=Place(c);
                na=Rotate(na);nb=Rotate(nb);nc=Rotate(nc);
                cross=V.Cross(b-a,c-a);
                if(cross.LengthSquared()<1e-8f)return;
                f=Unit(cross,Rotate(f));
            }
            Piece p=Stream(m,(a+b+c)/3); // Selected mesh stream.
            Vertex(p,a,Facing(na,f),ta);
            Vertex(p,b,Facing(nb,f),tb);
            Vertex(p,c,Facing(nc,f),tc);
            count++;
        }

        // m is material and a,b,c,d are oriented corners, m.
        void Quad(string m,V a,V b,V c,V d)
        {
            Tri(m,a,b,c);
            Tri(m,a,c,d);
        }

        // m is material, p is centre and u,v,w are orthogonal half axes, m.
        void Slab(string m,V p,V u,V v,V w)
        {
            if(V.Dot(V.Cross(u,v),w)<0)w=-w;
            for(int k=0;k<3;k++) // k is the active box axis index.
            {
                Quad(m,p+u-v-w,p+u+v-w,p+u+v+w,p+u-v+w);
                Quad(m,p-u-v-w,p-u-v+w,p-u+v+w,p-u+v-w);
                (u,v,w)=(v,w,u);
            }
        }

        // m is material, p is centre and l,h,w are full dimensions, m.
        void Box(string m,V p,float l,float h,float w)=>
            Slab(m,p,X*(l*.5f),Y*(h*.5f),Z*(w*.5f));

        // m is material, a,b are endpoints and w,h are section dimensions, m.
        void Bar(string m,V a,V b,float w,float h=0)
        {
            V d=Unit(b-a,X); // Beam unit direction.
            V u=Unit(V.Cross(Abs(d.Y)>.96f?Z:Y,d),X); // Cross-section axis.
            Slab(m,(a+b)*.5f,(b-a)*.5f,u*w*.5f,
                 V.Cross(d,u)*(h>0?h:w)*.5f);
        }

        // m is material, p is centre, r,t are radii and h is height, m.
        // k is segment count. caps selects discs or returned rims.
        void Spin(string m,V p,float r,float t,float h,int k=16,bool caps=true)
        {
            V top=p+Y*h; // Upper ring centre, m.
            float slope=(r-t)/h; // Taper ratio, m/m.
            float u=Tau*(r+t)*.5f/Scale(m); // Circumference, repeats.
            float v=p.Y/Scale(m),w=top.Y/Scale(m); // Vertical repeats.
            for(int i=0;i<k;i++) // i is a radial segment index.
            {
                float a=Tau*i/k,b=Tau*(i+1)/k; // Segment angles, radians.
                V d=D(a),e=D(b); // Radial unit vectors.
                V x=p+r*d,y=top+t*d,z=top+t*e,q=p+r*e; // Side corners, m.
                V f=Unit(d+slope*Y,d),g=Unit(e+slope*Y,e); // Taper normals.
                float l=u*i/k,j=u*(i+1)/k; // Horizontal repeats.
                Tri(m,x,y,z,f,f,g,new UV(l,v),new UV(l,w),new UV(j,w),true);
                Tri(m,x,z,q,f,g,g,new UV(l,v),new UV(j,w),new UV(j,v),true);
                if(caps)
                {
                    Tri(m,p,x,q);
                    Tri(m,top,z,y);
                }
                else
                {
                    float inset=Min(.13f,Min(r,t)*.23f); // Return depth, m.
                    V a0=p+d*(r-inset),b0=p+e*(r-inset); // Lower inner corners, m.
                    V a1=top+d*(t-inset),b1=top+e*(t-inset); // Upper inner corners, m.
                    Tri(m,x,q,b0);Tri(m,x,b0,a0);
                    Tri(m,y,a1,b1);Tri(m,y,b1,z);
                    if(r<.45f)
                    {
                        Tri(Tar,a0,b0,b1);
                        Tri(Tar,a0,b1,a1);
                    }
                }
            }
        }

        // m is material, c is centre in m and u,v are unit axes.
        // r,s are centreline and tube radii, m. k is segment count.
        void Hoop(string m,V c,V u,V v,float r,float s,int k=16)
        {
            for(int i=0;i<k;i++) // i is a ring segment index.
            {
                float a=Tau*i/k,b=Tau*(i+1)/k; // Arc limits, radians.
                V p=c+r*(Cos(a)*u+Sin(a)*v); // Segment start, m.
                V q=c+r*(Cos(b)*u+Sin(b)*v); // Segment end, m.
                Bar(m,p,q,2*s);
            }
        }

        // a,b are surface samples and t is the edge interpolation fraction.
        static Node Blend(Node a,Node b,float t)=>new Node{
            P=V.Lerp(a.P,b.P,t),
            N=a.N==default&&b.N==default?default:Unit(V.Lerp(a.N,b.N,t),Y),
            F=V.Lerp(a.F,b.F,t),
            Bank=Mix(a.Bank,b.Bank,t)
        };

        // a is a sample and axis selects a signed material field.
        static float Field(Node a,int axis)=>
            axis==0?a.F.X:axis==1?a.F.Y:axis==2?a.F.Z:a.Bank;

        // a,b are edge samples and axis selects a contour field.
        static Node Crossing(Node a,Node b,int axis)
        {
            float x=Field(a,axis),y=Field(b,axis); // Signed endpoint values.
            return x<y?Blend(a,b,x/(x-y)):Blend(b,a,y/(y-x));
        }

        // m is material and a,b,c are outward-facing surface samples.
        void Emit(string m,Node a,Node b,Node c)=>
            Tri(m,a.P,b.P,c.P,a.N,b.N,c.N);

        // a,b,c are samples, axis selects a contour and yes,no are material keys.
        void Cut(Node a,Node b,Node c,int axis,string yes,string no)
        {
            bool x=Field(a,axis)>=0,y=Field(b,axis)>=0,
                 z=Field(c,axis)>=0; // Contour side flags.
            if(x==y&&y==z)
            {
                Emit(x?yes:no,a,b,c);
                return;
            }
            if(x==y)(a,b,c)=(c,a,b);
            else if(x==z)(a,b,c)=(b,c,a);
            bool first=Field(a,axis)>=0; // Isolated vertex side flag.
            Node p=Crossing(a,b,axis),q=Crossing(a,c,axis); // Edge crossings.
            Emit(first?yes:no,a,p,q);
            Emit(first?no:yes,p,b,c);
            Emit(first?no:yes,p,c,q);
        }

        // a,b,c are vegetation samples, bed is the exposed mineral key.
        void Cover(Node a,Node b,Node c,string bed)
        {
            float low=Min(a.F.Y,Min(b.F.Y,c.F.Y)); // Minimum turf suitability.
            float high=Max(a.F.Y,Max(b.F.Y,c.F.Y)); // Maximum turf suitability.
            if(high<=0)
            {
                Emit(bed,a,b,c);
                return;
            }
            if(low<0)
            {
                Cut(a,b,c,1,Turf,bed);
                return;
            }
            const float dryEdge=.29f; // Exposed turf contour, signed moisture units.
            float wet=Min(a.F.Z,Min(b.F.Z,c.F.Z)); // Minimum dryness.
            float dry=Max(a.F.Z,Max(b.F.Z,c.F.Z)); // Maximum dryness.
            if(wet>=dryEdge)
            {
                Emit(Dry,a,b,c);
                return;
            }
            if(dry>dryEdge)
            {
                a.F.Z-=dryEdge;b.F.Z-=dryEdge;c.F.Z-=dryEdge;
                Cut(a,b,c,2,Dry,Turf);
            }
            else Emit(Turf,a,b,c); // Damp ground too: rushes were flat pale patches with sharp edges.
        }

        // a,b,c are ground samples. bed is the outcrop material.
        // stage selects the first or second bank of the narrow exposed stream.
        void Banks(Node a,Node b,Node c,string bed,int stage)
        {
            int axis=stage==0?0:3; // Signed bank field index.
            bool x=Field(a,axis)>=0,y=Field(b,axis)>=0,
                 z=Field(c,axis)>=0; // Inside-bank flags.
            if(!x&&!y&&!z)
            {
                Cover(a,b,c,bed);
                return;
            }
            if(x&&y&&z)
            {
                if(stage==0)Banks(a,b,c,bed,1);
                else Emit(Lava,a,b,c);
                return;
            }
            if(x==y)(a,b,c)=(c,a,b);
            else if(x==z)(a,b,c)=(b,c,a);
            Node p=Crossing(a,b,axis),q=Crossing(a,c,axis); // Bank intersections.
            if(Field(a,axis)>=0)
            {
                if(stage==0)Banks(a,p,q,bed,1);
                else Emit(Lava,a,p,q);
                Cover(p,b,c,bed);
                Cover(p,c,q,bed);
            }
            else
            {
                Cover(a,p,q,bed);
                if(stage==0)
                {
                    Banks(p,b,c,bed,1);
                    Banks(p,c,q,bed,1);
                }
                else
                {
                    Emit(Lava,p,b,c);
                    Emit(Lava,p,c,q);
                }
            }
        }

        // p is a ground sample, d is a drainage axis.
        // along and across are horizontal unit directions and length is in m.
        static Node BankSample(Node p,Drain d,V along,V across,float length)
        {
            V delta=p.P-d.A; // Stream-relative position, m.
            float u=V.Dot(delta,along); // Distance uphill, m.
            float t=Sat(u/length); // Longitudinal fraction.
            float bend=1.36f*Sin(5.1f*t+1.7f)*Sin(PI*t)+
                .63f*Sin(.51f*u+d.Seed)*Sin(PI*t)+
                .24f*Sin(.93f*u+.7f*d.Seed)*Sin(PI*t); // Meander, m.
            float side=V.Dot(delta,across)-bend; // Signed bank distance, m.
            float w=.48f+.13f*Sin(.37f*u+d.Seed)+
                .08f*N(u*.48f,d.Seed); // Half-width of exposed earth, m.
            w=Math.Clamp(w,.27f,.72f);
            float reach=Min(u+1.7f,length*.89f-u); // End margin, m.
            float half=Min(w,reach*.36f); // Tapered channel half-width, m.
            p.F.X=half+side;
            p.Bank=half-side;
            p.F.Y=Max(p.F.Y,.22f);
            p.F.Z=Min(p.F.Z,-.21f-.23f*Bell(side/2.8f));
            return p;
        }

        // a,b,c are ground samples and bed is the exposed mineral key.
        void Meadow(Node a,Node b,Node c,string bed)
        {
            if(groundId!=0)
            {
                V centre=(a.P+b.P+c.P)/3; // Face centroid, m.
                float radius=Max(V.Distance(centre,a.P),
                    Max(V.Distance(centre,b.P),V.Distance(centre,c.P))); // Face radius, m.
                for(int i=0;i<drains.Length;i++) // i is a drainage axis index.
                {
                    Drain d=drains[i]; // Selected drainage geometry.
                    if(d.Id!=groundId)continue;
                    V axis=d.B-d.A; // Stream axis, m.
                    float length=axis.Length(); // Channel length, m.
                    V along=axis/length,across=V.Cross(along,Y); // Horizontal unit axes.
                    V delta=centre-d.A; // Stream-relative centroid, m.
                    float u=V.Dot(delta,along); // Projected station, m.
                    if(u< -radius-2||u>length*.9f+radius||
                       Abs(V.Dot(delta,across))>radius+2.9f)continue;
                    Node p=BankSample(a,d,along,across,length); // First bank sample.
                    Node q=BankSample(b,d,along,across,length); // Second bank sample.
                    Node r=BankSample(c,d,along,across,length); // Third bank sample.
                    if(Max(p.F.X,Max(q.F.X,r.F.X))<0||
                       Max(p.Bank,Max(q.Bank,r.Bank))<0)continue;
                    Banks(p,q,r,bed,0);
                    return;
                }
            }
            Cover(a,b,c,bed);
        }

        // id is a land polygon index. Returns chart vertices, m.
        static V[] Chart(int id)
        {
            V[] p=new V[BellWater.Land[id].Length]; // Converted chart polygon, m.
            for(int i=0;i<p.Length;i++) // i is a polygon corner index.
                p[i]=BellWater.EN(BellWater.Land[id][i]);
            return p;
        }

        // p is chart position in m. Returns town ground elevation, m.
        static float TownHeight(V p)
        {
            float x=p.X,z=p.Z; // Chart coordinates, m.
            float inland=Sat((108-x)/108); // Uphill fraction.
            float rise=17*inland*inland+3.1f*inland; // Town rise, m.
            float swale=1.3f*Sin(.028f*z)+.72f*Sin(.047f*z+.021f*x); // Relief, m.
            return 2.6f+rise+inland*swale;
        }

        // p is chart position in m. Returns geological datum elevation, m.
        static float Fault(V p)
        {
            float f=p.X+.32f*p.Z; // Oblique fault coordinate, m.
            float tilt=.008f*(p.X-870)-.006f*(p.Z-320); // Regional tilt, m.
            float local=.26f*Sin(.017f*p.Z)+.16f*Sin(.027f*p.X); // Bed warp, m.
            float step=1.18f*S(825,827,f)-1.47f*S(1048,1050,f)+
                       .83f*S(1655,1657,f); // Fault throw, m.
            return .9f*Sin(tilt*.72f)+local+step;
        }

        // p is chart position, a,b are gully mouth and head, w is half-width, m.
        static float Channel(V p,V a,V b,float w)
        {
            V d=b-a; // Stream centreline, m.
            float t=V.Dot(p-a,d)/d.LengthSquared(); // Longitudinal fraction.
            if(t<-.18f||t>1)return 0;
            V q=a+d*t; // Centreline projection, m.
            float bend=1.36f*Sin(5.1f*t+1.7f)*Sin(PI*Sat(t)); // Stream bend, m.
            V n=Unit(V.Cross(d,Y),Z); // Transverse unit axis.
            float side=Abs(V.Dot(p-q,n)-bend); // Lateral distance, m.
            float width=Mix(w,.74f,Sat(t)); // Local half-width, m.
            return (1-S(.07f,1,side/width))*(1-S(.70f,1,t))*S(-.18f,0,t);
        }

        // p is chart position in m and id is the land index.
        static float Gullies(V p,int id)
        {
            if(id==1)
            {
                float a=Channel(p,A(681,0,368),A(726,0,362),4.8f); // Western inlet.
                float b=Channel(p,A(738,0,450),A(758,0,416),5.6f); // Northwest stream.
                float c=Channel(p,A(833,0,525),A(856,0,484),5.1f); // Northern ravine.
                float d=Channel(p,A(1014,0,528),A(1001,0,489),4.3f); // Northeast stream.
                float e=Channel(p,A(1099,0,274),A(1064,0,291),4.7f); // Eastern incision.
                return Max(Max(a,b),Max(c,Max(d,e)));
            }
            if(id==2)
            {
                float a=Channel(p,A(1375,0,102),A(1409,0,71),4.3f); // Western creek.
                float b=Channel(p,A(1496,0,204),A(1489,0,165),5.8f); // Northern stream.
                float c=Channel(p,A(1631,0,237),A(1653,0,201),4.7f); // Headland cut.
                float d=Channel(p,A(1736,0,178),A(1698,0,166),4.7f); // Eastern drainage.
                return Max(Max(a,b),Max(c,d));
            }
            float stream=Abs(Sin(.025f*p.Z+.19f*Sin(.013f*p.X))); // Drainage phase.
            return (1-S(.018f,.11f,stream))*(1-S(65,121,p.X));
        }

        // x,z are chart coordinates, m. id is the land polygon index.
        static float Upland(float x,float z,int id)
        {
            float a=N(x/92,z/83),b=N(x/31+7,z/35); // Broad and middle relief.
            float c=N(x/13,z/14+5); // Fine relief field.
            if(id==1)
            {
                float u=x-804,v=z-300; // Summit-relative coordinates, m.
                float along=.83f*u+.56f*v; // Main ridge coordinate, m.
                float across=-.56f*u+.83f*v; // Cross-ridge coordinate, m.
                float h=10+31*Bell(along/(along<0?94:244))*Bell(across/151); // Ridge, m.
                float spur=8*Bell((x-963)/113)*Bell((z-406)/98); // Shoulder, m.
                float hollow=5*Bell((x-886)/42)*Bell((z-251)/65); // Hollow, m.
                return Min(48.5f,h+spur-hollow+3.3f*a+1.8f*b+.65f*c);
            }
            if(id==2)
            {
                float spine=Bell((x-1572-.13f*z)/211); // Southern ridge fraction.
                float south=1-S(-105,223,z); // Southward rise fraction.
                return Min(58,13+spine*(20+20*south)+5*a+2.5f*b+.7f*c);
            }
            float port=S(115,179,z)*(1-S(405,467,z)); // Harbour valley fraction.
            float rolling=16+11*a+4*b+1.1f*c+7*Sin(z*.011f)+
                          7*Bell((x-104)/87); // Mainland elevation, m.
            return Mix(Max(6,rolling),TownHeight(A(x,0,z)),port);
        }

        // p is position, c is cove centre and w is cove half-width, m.
        static float Cove(V p,V c,float w)
        {
            float d=V.Distance(p,c); // Distance from cove centre, m.
            return 1-S(w*.46f,w,d);
        }

        // p is horizontal chart position in m and id is land index.
        static float LowShore(V p,int id)
        {
            if(id==1)
            {
                float a=Cove(p,A(681,0,368),23); // Western cove fraction.
                float b=Cove(p,A(738,0,450),20); // Northwest beach fraction.
                float c=Cove(p,A(833,0,525),24); // Northern inlet fraction.
                float d=Cove(p,A(1014,0,528),22); // Northeast beach fraction.
                float e=Cove(p,A(1099,0,274),19); // Eastern creek fraction.
                return Max(Max(a,b),Max(c,Max(d,e)));
            }
            if(id==2)
            {
                float a=Cove(p,A(1375,0,102),22); // Western inlet fraction.
                float b=Cove(p,A(1496,0,204),25); // Northern stream fraction.
                float c=Cove(p,A(1631,0,237),20); // Headland inlet fraction.
                float d=Cove(p,A(1736,0,178),18); // Outer creek fraction.
                return Max(Max(a,b),Max(c,d));
            }
            return Max(Cove(p,A(105,0,582),29),
                Max(Cove(p,A(210,0,687),24),Cove(p,A(170,0,1134),32)));
        }

        // p is horizontal chart position in m and id is the land index.
        static float Brow(V p,int id)
        {
            float x=p.X,z=p.Z; // Chart coordinates, m.
            float low=LowShore(p,id); // Inlet fraction.
            float high=0; // Resistant headland fraction.
            if(id==1)
                high=Max(Cove(p,A(670,0,319),49),
                     Max(Cove(p,A(879,0,560),54),Cove(p,A(1130,0,376),44)));
            if(id==2)
                high=Max(Cove(p,A(1450,0,210),44),Cove(p,A(1642,0,246),48));
            float broad=6.4f+1.47f*N(x/76+3,z/81)+
                        .87f*N(x/38,z/44+17); // Long coastal elevation, m.
            float broken=.49f*N(x/8.7f+11,z/9.5f)+
                         .28f*N(x/4.2f,z/4.6f); // Brow displacement, m.
            float h=Mix(broad+broken,11.75f+.51f*broken,high); // Cliff elevation, m.
            h=Mix(h,2.31f+.48f*broken,low);
            h-=.81f*Gullies(p,id);
            if(id==0)
            {
                float port=S(171,211,z)*(1-S(412,456,z)); // Urban strand fraction.
                float slip=Max(Bell((z-269)/5.7f),Bell((z-374)/6.7f)); // Slipway fraction.
                h=Mix(h,2.36f+.41f*N(x/5,z/6)+.25f*broken-1.14f*slip,port);
            }
            return Math.Clamp(h,.92f,13);
        }

        // p is horizontal position, polygon is the land perimeter, m.
        // id selects land. tone and grass receive dimensionless cover fields.
        static float GroundHeight(V p,V[] polygon,int id,out float tone,out float grass)
        {
            float x=p.X,z=p.Z; // Chart coordinates, m.
            float d=Max(0,-BellWater.Gap(p,polygon)); // Distance from shore, m.
            float regional=Upland(x,z,id); // Regional surface elevation, m.
            float creek=Gullies(p,id); // Drainage fraction.
            float lip=Brow(p,id); // Spatial coastal elevation, m.
            float rise=Mix(.32f,.17f,S(4,65,d)); // Coastal rise rate, m/m.
            float start=lip+.19f+rise*Max(0,d-8); // Near-shore ground, m.
            float target=Mix(start,regional,S(15,74,d)); // Regional target, m.
            float h=Mix(lip+.21f,target,S(6,25,d)); // Brow recovery height, m.
            float hummock=.49f*N(x/4.3f,z/4.9f)+
                          .23f*N(x/2.7f+3,z/3.1f); // Wind-cut turf relief, m.
            float wet=N(x/22+7,z/20+19); // Moist hollow field.
            float hollow=S(.27f,.72f,-wet); // Hollow development fraction.
            float band=Fr((h-Fault(p))/3.63f); // Geological phase, cycles.
            float persist=S(.08f,.57f,N(x/34+3,z/31+7)); // Terrace persistence.
            float terrace=(S(.25f,.58f,band)-band)*1.64f*persist; // Terrace relief, m.
            float open=S(.32f,.67f,.68f*N(x/13+9,z/11)+
                         .32f*N(x/5,z/6+3)); // Outcrop exposure.
            float emergence=open*(1-S(.059f,.21f,Abs(band-.43f))); // Bedrock fraction.
            float inland=S(7,22,d); // Inland relief fraction.
            h+=inland*(hummock*(1-.59f*S(22,58,d))+
                terrace-.68f*hollow-2.38f*creek);
            if(id==0)
            {
                float town=S(165,212,z)*(1-S(404,449,z)); // Town grading fraction.
                h=Mix(h,TownHeight(p),town*S(1.8f,7.1f,d));
                h=Mix(h,regional,1-S(0,12,x));
            }
            if(id==1)h=Min(48.5f,h);
            if(id==2)h=Min(58,h);
            grass=.56f-.88f*emergence-.72f*creek+.12f*N(x/9,z/12);
            tone=.38f*N(x/39+7,z/43)+.18f*N(x/16,z/13+4)-
                 .57f*hollow-.25f*creek;
            return Max(.67f,h);
        }

        // p is horizontal position in m, normal is terrain normal and tone is dryness.
        // id selects the local landmass.
        static float Sward(V p,V normal,float tone,int id)
        {
            float x=p.X,z=p.Z; // Chart coordinates, m.
            V down=Unit(A(normal.X,0,normal.Z),X); // Local fall direction.
            float warp=1.23f*N(x/8.1f+3,z/7.4f); // Ragged edge displacement, m.
            float a=N((x+.73f*warp)/6.8f,(z-warp)/6.3f); // Centre moisture sample.
            float b=N((x+down.X*4.2f+.73f*warp)/6.8f,
                      (z+down.Z*4.2f-warp)/6.3f); // Downslope moisture sample.
            float c=N((x-down.X*4.2f+.73f*warp)/6.8f,
                      (z-down.Z*4.2f-warp)/6.3f); // Upslope moisture sample.
            float edge=N(x/2.71f+13,z/3.13f-7); // Ragged margin field.
            float streak=.5f*a+.25f*(b+c); // Slope-aligned moisture.
            float drainage=Gullies(p,id); // Stream proximity.
            return .59f*tone+.405f*streak+.073f*edge-.16f*drainage;
        }

        // p is horizontal position, polygon is land boundary, m. id selects land.
        static Node Inland(V p,V[] polygon,int id)
        {
            float h=GroundHeight(p,polygon,id,out float tone,out float grass); // Elevation m and cover.
            const float sample=1.18f; // Normal sampling radius, m.
            float east=GroundHeight(p+X*sample,polygon,id,out _,out _); // East elevation, m.
            float west=GroundHeight(p-X*sample,polygon,id,out _,out _); // West elevation, m.
            float north=GroundHeight(p+Z*sample,polygon,id,out _,out _); // North elevation, m.
            float south=GroundHeight(p-Z*sample,polygon,id,out _,out _); // South elevation, m.
            V normal=Unit(A(west-east,2*sample,south-north),Y); // Terrain normal.
            float creek=Gullies(p,id); // Stream influence fraction.
            if(id!=0&&creek>.04f)grass=Max(grass,.17f);
            tone=Sward(p,normal,tone,id);
            return new Node{P=p+Y*h,N=normal,F=A(-4,grass,tone)};
        }

        // id selects land. Returns directed exposed shoreline, m.
        static V[] CoastPath(int id)
        {
            V[] raw=Chart(id); // Collision polygon, m.
            var path=new List<V>(); // Ordered exposed corners, m.
            if(id==0)
            {
                path.Add(A(109,0,2020));
                path.Add(A(218,0,1740));
                for(int i=1;i<=15;i++) // i is a mainland chart corner index.
                    path.Add(raw[i]);
                path.Add(A(651,0,-178));
                path.Add(A(515,0,-530));
            }
            else
            {
                path.AddRange(raw);
                if(id==2)
                {
                    path.Add(A(1932,0,-261));
                    path.Add(A(1560,0,-434));
                    path.Add(A(1138,0,-255));
                }
            }
            return path.ToArray();
        }

        // reach is a geological reach index. Returns profile family index.
        static int Family(int reach)
        {
            int cycle=((reach%11)+11)%11; // Position in profile distribution.
            if(cycle==0||cycle==3||cycle==6||cycle==9)return 0;
            if(cycle==1||cycle==5||cycle==8)return 1;
            if(cycle==2||cycle==7)return 2;
            return 3;
        }

        // family is a profile class and wanted is the selected class index.
        static float IsFamily(int family,int wanted)=>family==wanted?1:0;

        // p is horizontal chart position, m. Returns wetting elevation, m.
        static float WetLevel(V p)
        {
            float a=N(p.X/6.1f+14,p.Z/7.8f-3); // Wave exposure field.
            float b=N(p.X/2.39f-6,p.Z/2.83f+7); // Splash irregularity.
            float c=N(p.X/9.7f,p.Z/8.3f+26); // Sheltering field.
            return Math.Clamp(1.55f+1.03f*a+.57f*b+.23f*c,.6f,2.6f);
        }

        // path is a directed chart boundary, i is a corner index and id selects land.
        static bool Promontory(V[] path,int i,int id)
        {
            int n=path.Length; // Boundary corner count.
            if(id==0&&(i<=0||i>=n-1))return false;
            V p=path[i%n]; // Corner position, m.
            if(p.Z<0||p.Z>1500)return false;
            if(id==0&&p.Z>170&&p.Z<410)return false;
            V a=Unit(p-path[(i+n-1)%n],X); // Incoming direction.
            V b=Unit(path[(i+1)%n]-p,X); // Outgoing direction.
            return V.Cross(a,b).Y>.31f;
        }

        // id is land index, path is perimeter and centre is ring focus, m.
        static List<Shore> CoastLine(int id,V[] path,V centre)
        {
            var line=new List<Shore>(); // Shared shoreline profiles.
            int edges=id==0?path.Length-1:path.Length; // Exposed edge count.
            int reach=127+id*1009; // Reach variation index.
            int bay=317+id*3001; // Buttress variation index.
            float distance=0; // Cumulative perimeter length, m.

            for(int i=0;i<edges;i++) // i is a polygon edge index.
            {
                V a=path[i],b=path[(i+1)%path.Length]; // Edge ends, m.
                V tangent=Unit(b-a,Z); // Alongshore unit direction.
                V mid=(a+b)*.5f; // Edge midpoint, m.
                float length=V.Distance(a,b); // Edge length, m.
                bool near=id==1&&(mid.X<870||mid.Z>420); // Near island flag.
                bool port=id==0&&mid.Z>165&&mid.Z<650; // Harbour approach flag.
                bool priority=near||port||(id==2&&mid.X<1520); // Dense shore flag.
                bool far=mid.Z<0||mid.Z>1500; // Distant continuation flag.
                bool north=id==0&&mid.Z>=410&&mid.Z<1100; // North shore flag.
                bool firstTip=Promontory(path,i,id); // Start headland flag.
                bool lastTip=Promontory(path,(i+1)%path.Length,id); // End headland flag.
                int reaches=Math.Max(1,(int)Floor(length/(far?54:23)+.5f)); // Reach count.
                float begin=0; // Current reach start, m.

                for(int r=0;r<reaches;r++,reach++) // r is a local reach index.
                {
                    float nominal=length/reaches; // Nominal reach length, m.
                    float end=r+1==reaches?length:
                        nominal*(r+1+.24f*(H(reach,301)-.5f)); // Reach end, m.
                    float span=end-begin; // Geological reach length, m.
                    int family=Family(reach); // Current profile family.
                    int previous=Family(reach-1); // Previous profile family.
                    int next=Family(reach+1); // Following profile family.
                    int bays=far?1:Math.Max(2,(int)Ceiling(span/
                        (8.1f+3.3f*H(reach,303)))); // Buttress count.
                    float start=begin; // Current buttress start, m.
                    float fanWidth=Min(19.8f,Max(6.1f,span*
                        (.31f+.17f*H(reach,305)))); // Fallen-rock fan width, m.
                    float fanMid=begin+span*(.31f+.38f*H(reach,307)); // Fan centre, m.
                    float throwH=.51f+1.42f*H(reach,309); // Geological drop, m.
                    int fault=1+(int)(H(reach,311)*Max(1,bays-1)); // Fault cleft index.

                    for(int k=0;k<bays;k++,bay++) // k is a buttress index.
                    {
                        float stop=k+1==bays?end:begin+span*
                            (k+1+.25f*(H(bay,313)-.5f))/bays; // Buttress end, m.
                        float width=stop-start; // Buttress width, m.
                        float left=north?.81f+.49f*H(bay,315):
                            .29f+.63f*H(bay,315); // Left cleft half-width, m.
                        float right=north?.81f+.49f*H(bay+1,315):
                            .29f+.63f*H(bay+1,315); // Right cleft half-width, m.
                        float usable=Max(.2f,width-left-right); // Solid face width, m.
                        float spacing=priority?2.04f:id==1?2.34f:3.14f; // Face sampling, m.
                        int parts=far?Math.Max(1,(int)Ceiling(width/17)):
                            Math.Max(2,(int)Ceiling(usable/spacing)); // Face intervals.
                        int samples=far?parts:parts+2; // Profile count.
                        float back=.55f+2.83f*H(bay,317); // Buttress recession, m.
                        float flank=1.08f+2.73f*H(bay,319); // Cleft depth, m.
                        float lean0=(H(bay,321)<.5f?-1:1)*
                            (.105f+.298f*H(bay,323)); // Left joint drift, m/m.
                        float lean1=(H(bay+1,321)<.5f?-1:1)*
                            (.105f+.298f*H(bay+1,323)); // Right joint drift, m/m.

                        for(int j=0;j<samples;j++) // j is a local profile index.
                        {
                            float f=far?j/(float)parts:
                                j==0?0:(j-1f)/parts; // Solid face fraction.
                            if(!far&&j>1&&j<samples-1)
                                f+=.37f*(H(bay,j+331)-.5f)/parts;
                            float local=far?width*f:j==0?0:left+usable*f; // Buttress station, m.
                            float u=local/width; // Along-buttress fraction.
                            float station=start+local; // Edge station, m.
                            float t=station/length; // Edge fraction.
                            V p=V.Lerp(a,b,t); // Reference waterline point, m.
                            V inward=id==0?-X:Unit(centre-p,-X); // Inland ray.
                            float run=station-begin; // Reach station, m.
                            float blend0=1-S(0,3.6f,run); // Previous family influence.
                            float blend1=1-S(0,3.6f,span-run); // Next family influence.
                            float step=Mix(IsFamily(family,1),IsFamily(previous,1),
                                .5f*blend0); // Stepped fraction.
                            float fall=Mix(IsFamily(family,2),IsFamily(previous,2),
                                .5f*blend0); // Fallen fraction.
                            float ramp=Mix(IsFamily(family,3),IsFamily(previous,3),
                                .5f*blend0); // Sloping fraction.
                            step=Mix(step,IsFamily(next,1),.5f*blend1);
                            fall=Mix(fall,IsFamily(next,2),.5f*blend1);
                            ramp=Mix(ramp,IsFamily(next,3),.5f*blend1);
                            float corner=Min(station,length-station); // Corner distance, m.
                            float safe=S(0,5.7f,corner); // Corner attenuation.
                            float tip=Max(firstTip?1-S(7,14.4f,station):0,
                                lastTip?1-S(7,14.4f,length-station):0); // Headland fraction.
                            float join=!far&&j==0?safe:0; // Cleft fraction.
                            if(north&&H(bay,334)<.46f)join=0;
                            float low=LowShore(p,id); // Stream mouth fraction.
                            float portWeight=id==0?S(171,211,p.Z)*
                                (1-S(412,456,p.Z)):0; // Urban grading fraction.
                            tip*=(1-low)*(1-portWeight);
                            step=Mix(step,1,tip);
                            fall*=1-tip;
                            ramp*=1-tip;
                            float wear=N(p.X/5.3f,p.Z/5.1f); // Broad weathering.
                            float chip=N(p.X/2.47f+5,p.Z/2.21f); // Edge relief.
                            float fan=1-S(.15f,1,Abs(station-fanMid)/
                                (.5f*fanWidth)); // Fan section fraction.
                            float wall=back+.37f*wear+.25f*chip+
                                join*flank; // Front recession, m.
                            wall=Mix(1.61f,wall,safe);
                            float water=Math.Clamp(-.74f+.31f*back+.75f*wear+
                                .45f*chip+.77f*join-.41f*fan,-1.46f,1.94f); // Tide offset, m.
                            water*=.42f+.58f*safe;
                            float raw=Brow(p+inward*6,id); // Regional brow height, m.
                            float top=raw+.76f*wear+.47f*chip+
                                .64f*N(p.X/12+9,p.Z/13); // Top elevation, m.
                            top-=join*(.43f+1.1f*H(bay,335));
                            top=Mix(top,Max(1.25f,raw*.53f+.37f*wear),ramp);
                            top=Mix(top,Max(1.03f,raw*.72f),fall*.44f);
                            top=Mix(top,1.41f+.63f*Noise(p.X/5,p.Z/6),low);
                            top=Mix(top,Brow(p,id),portWeight);
                            float endSteps=.54f+.19f*S(1.4f,2.5f,corner)+
                                .16f*S(5.3f,6.4f,corner)+
                                .11f*S(9.6f,10.7f,corner); // Headland height fraction.
                            top=Mix(top,raw*endSteps+.26f*chip,tip);
                            if(north)
                                top=Mix(top,Max(top,raw*.91f+.33f*wear),
                                    (1-low)*(1-portWeight)*.64f);
                            top=Math.Clamp(top,.82f,14.6f);
                            float steep=1.34f+.92f*H(bay,337); // Steep-face run, m.
                            float stepRun=4.71f+2.87f*H(reach,339); // Stepped run, m.
                            float roughRun=top*(1.02f+.31f*H(reach,341)); // Talus run, m.
                            float rampRun=4.31f+3.17f*H(reach,343); // Sloping run, m.
                            float face=steep+(stepRun-steep)*step+
                                (roughRun-steep)*fall+(rampRun-steep)*ramp; // Profile run, m.
                            float crest=Max(water+1.96f,1.18f+wall+face); // Brow setback, m.
                            crest=Mix(crest,6.17f+.84f*wear,portWeight);
                            crest=Mix(crest,6.4f+.6f*wear,low*.69f);
                            crest=Mix(crest,6.8f+.54f*chip,tip);
                            float terminal=id==0?LandRim:
                                V.Distance(p,centre)*(1-(id==1?IslandRim:HeadRim)); // Rim setback, m.
                            crest=Math.Clamp(crest,2.15f,
                                Max(2.15f,Min(17.6f,terminal-GrassRows*LipGap)));
                            float shear=Mix(lean0,lean1,S(.08f,.92f,u))*top; // Joint drift, m.
                            shear=Math.Clamp(shear,-width*.24f,width*.24f)*safe;
                            shear*=1-.83f*portWeight;
                            line.Add(new Shore{
                                P=p,Tangent=tangent,Key=i+t,Along=distance+station,
                                Width=width,U=u,Join=join,Wall=wall,Lean=shear,
                                Water=water,Crest=crest,Top=top,Low=low,Port=portWeight,
                                Fan=fan,Step=step,Fall=fall,Ramp=ramp,Run=run,Span=span,
                                Slip=k>=fault?throwH:0,Reach=reach,Bay=bay,
                                Seed=line.Count+id*7919,Far=far,Tip=tip,Corner=corner
                            });
                        }
                        start=stop;
                    }
                    begin=end;
                }
                distance+=length;
            }
            if(id==0)
            {
                V p=path[path.Length-1]; // Southern continuation end, m.
                line.Add(new Shore{P=p,Tangent=Unit(p-path[path.Length-2],-Z),
                    Key=edges,Along=distance,Width=20,Wall=1.4f,Crest=6.1f,
                    Top=Brow(p,0),Reach=reach,Bay=bay,Seed=bay,Far=true});
            }

            for(int i=0;i<line.Count;i++) // i is a shoreline station index.
            {
                Shore s=line[i]; // Profile with proposed joint drift.
                int l=i==0?line.Count-1:i-1,r=(i+1)%line.Count; // Adjacent station indices.
                float before=V.Distance(s.P,line[l].P); // Previous spacing, m.
                float after=V.Distance(s.P,line[r].P); // Following spacing, m.
                float limit=.38f*Min(before,after); // Order-preserving drift limit, m.
                s.Lean=Math.Clamp(s.Lean,-limit,limit);
                line[i]=s;
            }
            return line;
        }

        // s is a profile and upper selects the second local geological contact.
        static float Contact(Shore s,bool upper)
        {
            int key=s.Reach+(upper?137:0); // Contact variation index.
            float dip=(.035f+.069f*H(key,347))*
                (H(key,349)<.5f?-1:1); // Bed dip, m/m.
            float centre=upper?.68f:.34f; // Nominal fractional contact height.
            float y=(upper?4.71f:2.35f)+
                .76f*(H(key,351)-.5f)+dip*(s.Run-s.Span*.5f)-
                s.Slip*(upper?.82f:1); // Contact elevation, m.
            float f=Mix(centre,y/Max(1,s.Top),.78f); // Local bed fraction.
            f=Mix(f,centre+.026f*Sin(.41f*s.Along),s.Tip);
            return upper?Math.Clamp(f,.57f,.78f):Math.Clamp(f,.19f,.43f);
        }

        // s is a profile and upper selects the second local contact.
        static float ContactStrength(Shore s,bool upper)
        {
            int key=s.Reach+(upper?137:0); // Contact persistence index.
            float extent=Min(s.Span,8+22*H(key,353)); // Exposed length, m.
            float start=(s.Span-extent)*H(key,355); // Exposure start, m.
            float margin=Min(s.Run-start,start+extent-s.Run); // End proximity, m.
            float survive=S(-.32f,1.64f,margin); // Pinch-out fraction.
            float preserved=H(key,357)>(upper?.48f:.27f)?1:0; // Bed survival flag.
            float exposure=Max(s.Step,preserved*(1-s.Fall)*(1-s.Ramp)); // Exposure fraction.
            return Max(s.Tip*.96f,survive*exposure*
                (1-s.Low)*(1-s.Port)*(1-.69f*s.Join));
        }

        // s is a profile, inward is inland unit direction and j is rock row index.
        static Node ShorePoint(Shore s,V inward,int j)
        {
            V p=s.P; // Reference chart waterline, m.
            float top=s.Top; // Local brow elevation, m.
            float wet=WetLevel(p); // Splash elevation, m.
            float water=s.Water; // Waterline setback, m.
            if(j==0||j==1)
            {
                float shift=water-(j==0?.83f:0); // Submerged or tidal setback, m.
                float level=j==0?Bottom:0; // Submerged or tidal elevation, m.
                return new Node{P=p+inward*shift+Y*level,F=A(wet-level,-1,0)};
            }

            float a=Contact(s,false),b=Contact(s,true); // Contact height fractions.
            float one=ContactStrength(s,false),two=ContactStrength(s,true); // Contact exposure.
            float random=H(s.Seed,j+361)-.5f; // Local signed fracture variation.
            float grain=N(p.X/2.8f+j*.19f,p.Z/3.1f-j*.13f); // Small erosion field.
            float f=0; // Current height fraction.
            switch(j)
            {
                case 2:f=.065f+.085f*H(s.Seed,363);break;
                case 3:f=Mix(.207f+.067f*random,a*.69f,one);break;
                case 4:f=Mix(.331f+.103f*random,a,one);break;
                case 5:f=Mix(.433f+.085f*random,a+.024f,one);break;
                case 6:f=.515f+.061f*random;break;
                case 7:f=Mix(.628f+.085f*random,b,two);break;
                case 8:f=Mix(.743f+.095f*random,b+.027f,two);break;
                case 9:f=.88f+.123f*random;break;
                default:f=1;break;
            }
            if(j==3)f=Min(f,Mix(.331f,a,one)-.036f);
            if(j==5)f=Min(f,.478f);
            if(j==7)f=Max(.552f,f);
            if(j==8)f=Min(.825f,f);
            float h0=top*f; // Rock elevation, m.
            float run=s.Crest-water; // Waterline-to-brow run, m.
            float foot=Max(.35f,Min(run*.66f,
                .41f+s.Wall+.73f*Noise(p.X/6+8,p.Z/5))); // Foot recession, m.
            float reach=S(.025f,.31f,f); // Lower buttress development.
            float ramp=Sat(s.Ramp+s.Low*.55f); // Smooth ledge influence.
            float slope=Sat(s.Fall+s.Port+.42f*s.Low); // Fallen slope influence.
            float weight=Sat(slope+ramp); // Continuous slope fraction.
            float tread1=(1.57f+2.37f*H(s.Reach,367))*one; // Lower tread depth, m.
            float tread2=(1.51f+2.58f*H(s.Reach,369))*two; // Upper tread depth, m.
            tread1*=.31f+.69f*s.Step;
            tread2*=.29f+.71f*s.Step;
            float available=Max(.3f,run-foot-.47f); // Available run, m.
            float fit=Min(1,available/Max(.01f,tread1+tread2)); // Tread fit fraction.
            tread1*=fit;
            tread2*=fit;
            float body=run-foot-tread1-tread2; // Remaining face run, m.
            float d0=water+foot*reach+body*f+
                (j>=5?tread1:0)+(j>=8?tread2:0); // Steep-face setback, m.
            float d1=water+run*(.84f*f+.16f*f*f); // Sloping setback, m.
            float d=Mix(d0,d1,weight); // Combined profile setback, m.
            float fracture=N(s.Along/2.13f+11,h0/1.63f+s.Reach*.17f); // Fracture field.
            float relief=(.29f*grain+.48f*random+.37f*fracture)*
                (1-.55f*ramp)*(1-.68f*s.Port); // Broken relief, m.
            relief=Math.Clamp(relief,-.59f,.59f);
            float pocket=0; // Missing block recession, m.
            if(j>=3&&j<=9&&H(s.Seed,j+373)>.906f)
                pocket=(.51f+.94f*H(s.Seed,j+377))*(1-.7f*weight);
            float heap=s.Fan*(1-s.Port); // Fallen debris cover.
            float mound=heap*(1-S(.31f,.53f,f)); // Fan's vertical extent.
            if(j<LipRow)
            {
                d+=relief+pocket;
                d-=mound*Min(1.68f,.31f*run)*S(0,.13f,f);
                d=Math.Clamp(d,water+.075f,s.Crest+1.47f);
                h0+=mound*.37f*H(s.Seed,j+379);
            }
            else
            {
                d=s.Crest;
                h0=top;
            }
            float shear=s.Lean*f*(1-S(.72f,1,f)); // Joint drift fading at lip, m.
            V point=p+s.Tangent*shear+inward*d+Y*h0; // Rock sample, m.
            float turf=-1; // Turf suitability.
            float cover=N(point.X/4.3f+3,point.Z/3.5f-8); // Turf patch field.
            if(j==LipRow)turf=.13f+.43f*cover;
            if(j==9)turf=Max(turf,.41f*cover+.74f*slope+.62f*ramp-.47f);
            if(j>=4&&j<=8)
            {
                float tread=j==5?one:j==8?two:0; // Exposed tread fraction.
                turf=Max(turf,.68f*cover+.94f*tread*s.Step+
                    .93f*slope+.65f*ramp-.71f-.36f*heap);
            }
            if(h0<1.12f)turf=-1;
            float splash=WetLevel(point)+.25f*grain; // Ragged spray limit, m.
            splash-=.54f*ramp+.23f*heap;
            float tone=.29f*N(point.X/14,point.Z/16); // Local turf dryness.
            return new Node{P=point,F=A(splash-h0,turf,tone)};
        }

        // a,b,c are coastal samples and j is the profile interval index.
        void ShoreFace(Node a,Node b,Node c,int j)
        {
            V cross=V.Cross(b.P-a.P,c.P-a.P); // Doubled oriented area, m².
            if(cross.LengthSquared()<1e-8f)return;
            if(j>=LipRow)
            {
                Meadow(a,b,c,Lava);
                return;
            }
            float wet=Max(a.F.X,Max(b.F.X,c.F.X)); // Highest wetting margin, m.
            float grass=Max(a.F.Y,Max(b.F.Y,c.F.Y)); // Highest turf suitability.
            if(wet>0)
            {
                Cut(a,b,c,0,Brine,Lava);
                return;
            }
            if(grass>0&&Unit(cross,Y).Y>.28f)
                Cut(a,b,c,1,Turf,Lava);
            else Emit(Lava,a,b,c);
        }

        // a,b,c,d are oriented mesh corners. u,v are interpolation fractions.
        // diagonal selects the a-c split. normal receives the support normal.
        static V Seat(V a,V b,V c,V d,float u,float v,bool diagonal,out V normal)
        {
            V p,q,r; // Supporting triangle vertices, m.
            float x,y; // Barycentric coordinates.
            if(diagonal)
            {
                if(u>=v){p=a;q=b;r=c;x=u-v;y=v;}
                else{p=a;q=c;r=d;x=u;y=v-u;}
            }
            else if(u+v<=1){p=a;q=b;r=d;x=u;y=v;}
            else{p=c;q=d;r=b;x=1-u;y=1-v;}
            normal=Unit(V.Cross(q-p,r-p),Y);
            return p+(q-p)*x+(r-p)*y;
        }

        // grid is coastal surface, i,k are neighbouring stations and id is land index.
        // s,t are the two shore profiles.
        void ShoreDetail(Node[,] grid,int i,int k,int id,Shore s,Shore t)
        {
            V p=s.P; // Original shore position, m.
            if(p.Z<0||p.Z>1500||s.Far)return;
            bool town=id==0&&p.Z>202&&p.Z<411; // Harbour strand flag.
            if(town&&((p.Z>280&&p.Z<320)||(p.Z>323&&p.Z<353)))return;
            bool near=id==1&&(p.X<870||p.Z>420); // Priority island flag.
            bool head=id==2&&p.X<1520; // Priority headland flag.
            bool north=id==0&&p.Z>=411&&p.Z<850; // North shore flag.
            int group=town?0:near?1:head||north?2:3; // Detail group index.
            int seed=s.Seed*37+113; // Station variation index.
            V u=Unit(t.P-s.P,Z); // Alongshore unit tangent.
            float width=V.Distance(s.P,t.P); // Station spacing, m.
            float fan=Max(s.Fan,t.Fan); // Heap envelope.
            float fall=Max(s.Fall,t.Fall); // Fallen slope fraction.
            float corner=Max(s.Join,t.Join); // Buttress corner exposure.
            float creek=Gullies(p,id); // Stream mouth fraction.
            int loose=town?5:fan>.1f?2+(int)(3*fan):
                fall>.6f?2:creek>.24f?3:H(seed,383)<.22f?1:0; // Loose clast count.
            if(town&&(Abs(p.Z-269)<4||Abs(p.Z-374)<4))loose=1;
            if(width<.59f)loose=Math.Min(loose,2);
            int attached=town?0:corner>.1f?1+(H(seed,385)>.59f?1:0):
                H(seed,387)<.34f?1:0; // Attached fragment count.
            if(s.Ramp>.73f)attached=0;

            if(s.Tip>.48f&&width>.8f&&H(seed,381)<.49f)
            {
                int row=2+(int)(H(seed,382)*4); // Headland block support row.
                V seat=Seat(grid[i,row].P,grid[k,row].P,grid[k,row+1].P,
                    grid[i,row+1].P,.46f,.55f,((i+row)&1)==0,
                    out V normal); // Block seat in m and support normal.
                float gap=BellWater.Gap(BellWater.P(seat.X,seat.Z),
                    BellWater.Land[id]); // Signed clearance, m.
                float radius=Min(.96f+.83f*H(seed,384),
                    (2.77f-gap)/1.67f); // Safe end-block radius, m.
                if(radius>.74f&&normal.Y>-.34f)
                    stones.Add(new Site{P=seat,U=u,Normal=normal,R=radius,
                        Rise=.79f+.36f*H(seed,386),Seed=seed+12031,
                        Group=4,Face=true,Damp=seat.Y<1.1f});
            }

            for(int j=0;j<loose+attached;j++) // j is a local candidate index.
            {
                bool face=j>=loose; // Attached fragment flag.
                int key=seed*23+j; // Rock variation index.
                int row; // Supporting mesh interval index.
                if(face)
                    row=corner>.1f?3+(int)(H(key,389)*7):
                        H(key,391)<.54f?8:9;
                else if(town)row=1+(int)(H(key,393)*7);
                else row=1+(int)(H(key,395)*(1.8f+3.2f*fan+2*fall));
                row=Math.Min(9,row);
                V a=grid[i,row].P,b=grid[k,row].P; // Lower supporting edge, m.
                V c=grid[k,row+1].P,d=grid[i,row+1].P; // Upper supporting edge, m.
                float across=.08f+.84f*H(key,397); // Alongshore fraction.
                float climb=.06f+.88f*H(key,399); // Uphill fraction.
                V seat=Seat(a,b,c,d,across,climb,((i+row)&1)==0,
                    out V normal); // Contact position in m and support normal.
                if(normal.Y<-.35f)continue;
                float size=H(key,401); // Rock size quantile.
                float radius=.2f+1.55f*size*size*size; // Rock radius, m.
                if(town)radius=.21f+.58f*size*size;
                if(!face&&fan>.4f)radius=Max(radius,.36f+.64f*H(key,403));
                if(face)radius=Min(radius,Max(.32f,.27f*(s.Top+t.Top)));
                if(seat.Y<.54f)radius=Min(radius,1.12f);
                float outside=BellWater.Gap(BellWater.P(seat.X,seat.Z),
                    BellWater.Land[id]); // Signed chart clearance, m.
                radius=Min(radius,(2.82f-outside)/1.62f);
                if(radius<.19f)continue;
                if(!face&&seat.Y>Max(1.8f,.54f*Max(s.Top,t.Top))&&!town&&fall<.5f)
                    continue;
                bool damp=seat.Y<WetLevel(seat)-.23f&&
                    H(key,405)>.23f; // Intertidal wetting flag.
                stones.Add(new Site{P=seat,U=u,Normal=normal,R=radius,
                    Rise=face?.75f+.53f*H(key,407):.49f+.58f*H(key,409),
                    Seed=key,Group=group,Face=face,Damp=damp});
            }
        }

        // outer,inner are rings in increasing perimeter order.
        // end is terminal edge coordinate and closed selects circular stitching.
        void Stitch(List<RingPoint> outer,List<RingPoint> inner,float end,bool closed=true)
        {
            int a=0,b=0; // Current outer and inner ring indices.
            int n=outer.Count,m=inner.Count; // Ring sample counts.
            int lastA=closed?n:n-1,lastB=closed?m:m-1; // Terminal interval indices.
            while(a<lastA||b<lastB)
            {
                float ka=a>=lastA?float.MaxValue:a+1==n?end:outer[a+1].Key; // Next outer key.
                float kb=b>=lastB?float.MaxValue:b+1==m?end:inner[b+1].Key; // Next inner key.
                Node p=outer[a%n].Sample,q=inner[b%m].Sample; // Current strip corners.
                if(ka<=kb)
                {
                    Node r=outer[(a+1)%n].Sample; // Following outer sample.
                    Meadow(p,r,q,Lava);
                    a++;
                }
                else
                {
                    Node r=inner[(b+1)%m].Sample; // Following inner sample.
                    Meadow(p,r,q,Lava);
                    b++;
                }
            }
        }

        // polygon is clockwise perimeter, centre is ring focus, m.
        // scale is relative radius and id selects the island or headland.
        static List<RingPoint> GroundRing(V[] polygon,V centre,float scale,int id)
        {
            var ring=new List<RingPoint>(); // Adaptive ground ring.
            for(int i=0;i<polygon.Length;i++) // i is a perimeter edge index.
            {
                V a=V.Lerp(centre,polygon[i],scale); // Scaled edge start, m.
                V b=V.Lerp(centre,polygon[(i+1)%polygon.Length],scale); // Scaled edge end, m.
                float spacing=id==1?6.11f:7.63f; // Interior spacing, m.
                int n=Math.Max(1,(int)Ceiling(V.Distance(a,b)/spacing)); // Edge intervals.
                for(int j=0;j<n;j++) // j is a ring sample index.
                {
                    float t=j/(float)n; // Edge interpolation fraction.
                    if(j!=0)t+=.24f*(H(i*173+j,(int)(scale*1000))-.5f)/n;
                    V p=V.Lerp(a,b,t); // Horizontal ground sample, m.
                    ring.Add(new RingPoint{Key=i+t,Sample=Inland(p,polygon,id)});
                }
            }
            return ring;
        }

        // outer is dense strip boundary, polygon is perimeter and centre is focus, m.
        // id selects the land polygon.
        void Interior(List<RingPoint> outer,V[] polygon,V centre,int id)
        {
            int rings=id==1?29:39; // Interior radial interval count.
            float start=id==1?.83f:.86f; // Coarse interior radius fraction.
            int transition=id==1?4:6; // Coastal transition ring count.
            for(int j=1;j<=transition;j++) // j is a transition ring index.
            {
                float f=j/(float)transition; // Transition fraction.
                float scale=Mix(id==1?IslandRim:HeadRim,start,f); // Current radius fraction.
                List<RingPoint> next=GroundRing(polygon,centre,scale,id); // Next ring.
                Stitch(outer,next,polygon.Length);
                outer=next;
            }
            for(int j=1;j<rings;j++) // j is an interior ring index.
            {
                float scale=start*(1-j/(float)rings); // Relative radius.
                List<RingPoint> next=GroundRing(polygon,centre,scale,id); // Coarser ring.
                Stitch(outer,next,polygon.Length);
                outer=next;
            }
            Node focus=Inland(centre,polygon,id); // Interior cap centre.
            for(int i=0;i<outer.Count;i++) // i is a cap edge index.
                Meadow(outer[i].Sample,outer[(i+1)%outer.Count].Sample,focus,Lava);
        }

        // path is exposed boundary, polygon is chart perimeter, m.
        // outer is the dense mainland strip boundary.
        void Mainland(List<RingPoint> outer,V[] path,V[] polygon)
        {
            const int rows=12; // Mainland cross-shore intervals.
            int edges=path.Length-1; // Exposed mainland edge count.
            for(int j=1;j<=rows;j++) // j is a ground strip index.
            {
                var inner=new List<RingPoint>(); // New mainland profile ring.
                float t=j/(float)rows; // Fraction of remaining width.
                float f=t*(.46f+.54f*t); // Graded sampling fraction.
                for(int i=0;i<edges;i++) // i is an exposed edge index.
                {
                    V a=path[i],b=path[i+1]; // Mainland edge endpoints, m.
                    float spacing=(a.Z+b.Z)*.5f<0||(a.Z+b.Z)*.5f>1500?
                        18.2f:6.18f; // Inland sampling spacing, m.
                    int n=Math.Max(1,(int)Ceiling(V.Distance(a,b)/spacing)); // Edge intervals.
                    for(int k=0;k<n;k++) // k is a local station index.
                    {
                        float u=k/(float)n; // Edge fraction.
                        V p=V.Lerp(a,b,u); // Shore position, m.
                        p.X=Mix(p.X-LandRim,0,f);
                        if(j==rows)p.X=0;
                        inner.Add(new RingPoint{Key=i+u,Sample=Inland(p,polygon,0)});
                    }
                }
                V end=path[edges]; // Southern continuation station, m.
                end.X=Mix(end.X-LandRim,0,f);
                if(j==rows)end.X=0;
                inner.Add(new RingPoint{Key=edges,Sample=Inland(end,polygon,0)});
                Stitch(outer,inner,edges,false);
                outer=inner;
            }
            for(int i=outer.Count-1;i>=0;i--) // i is a south-to-north seam index.
                mainlandFoot.Add(outer[i].Sample);
        }

        // id is the chart land polygon index.
        void Coast(int id)
        {
            groundId=id;
            V[] path=CoastPath(id); // Directed shore perimeter, m.
            V[] polygon=id==0?Chart(0):path; // Ground distance reference, m.
            V centre=id==1?A(869,0,325):A(1555,0,-104); // Interior focus, m.
            List<Shore> line=CoastLine(id,path,centre); // Shared geological profiles.
            bool closed=id!=0; // Circular perimeter flag.
            int n=line.Count; // Shoreline station count.
            int last=LipRow+GrassRows; // Fine ground terminal row index.
            Node[,] grid=new Node[n,last+1]; // Continuous rock and turf surface.
            var rim=new List<RingPoint>(); // Interior stitching boundary.

            for(int i=0;i<n;i++) // i is a shoreline station index.
            {
                Shore s=line[i]; // Geometric profile parameters.
                V target=closed?centre:A(0,0,s.P.Z); // Interior target, m.
                V inward=Unit(target-s.P,-X); // Inland ray direction.
                for(int j=0;j<=LipRow;j++) // j is a rock profile sample index.
                    grid[i,j]=ShorePoint(s,inward,j);

                float span=V.Distance(target,s.P); // Available profile length, m.
                float end=closed?span*(1-(id==1?IslandRim:HeadRim)):LandRim; // Rim setback, m.
                float room=end-s.Crest; // Available ordered turf run, m.
                float first=Min(2.16f,Max(LipGap,room*.32f)); // First step behind brow, m.
                float second=Min(5.31f,Max(first+LipGap,room*.63f)); // Second setback, m.
                first=Min(first,room-2*LipGap);
                second=Math.Clamp(second,first+LipGap,room-LipGap);

                for(int j=1;j<=GrassRows;j++) // j is a fine turf ring index.
                {
                    float t=j/(float)GrassRows; // Turf recovery fraction.
                    float d=j==1?s.Crest+first:j==2?s.Crest+second:end; // Ray setback, m.
                    V p=s.P+inward*d; // Ordered ground position, m.
                    if(j==GrassRows&&closed)
                        p=V.Lerp(centre,s.P,id==1?IslandRim:HeadRim);
                    Node q=Inland(p,polygon,id); // Regional terrain sample.
                    float recovery=S(0,1,t); // Terrain recovery fraction.
                    float baseline=Mix(s.Top+.16f,q.P.Y,recovery); // Recovered height, m.
                    float hummock=.31f*N(p.X/3.83f+7,p.Z/4.11f)+
                        .14f*N(p.X/2.25f,p.Z/2.48f+3); // Coast-only hummock, m.
                    q.P.Y=baseline+hummock*(1-s.Port)*(1-.44f*t);
                    q.F.Y=Max(q.F.Y,.12f);
                    q.F.Z+=.065f*N(p.X/4.5f,p.Z/4.1f);
                    grid[i,LipRow+j]=q;
                }
                rim.Add(new RingPoint{Key=s.Key,Sample=grid[i,last]});
            }

            int edges=closed?n:n-1; // Number of profile intervals.
            for(int i=0;i<edges;i++) // i is the current shoreline station index.
            {
                int k=(i+1)%n; // Following shoreline station.
                for(int j=0;j<last;j++) // j is a coastal interval index.
                {
                    Node a=grid[i,j],b=grid[k,j],c=grid[k,j+1],
                         d=grid[i,j+1]; // Oriented surface corners.
                    if(((i+j)&1)==0)
                    {
                        ShoreFace(a,b,c,j);
                        ShoreFace(a,c,d,j);
                    }
                    else
                    {
                        ShoreFace(a,b,d,j);
                        ShoreFace(b,c,d,j);
                    }
                }
                ShoreDetail(grid,i,k,id,line[i],line[k]);
            }
            if(closed)Interior(rim,polygon,centre,id);
            else Mainland(rim,path,polygon);
        }

        // s is a loose or attached rock candidate with dimensions in m.
        void Boulder(Site s)
        {
            int seed=s.Seed; // Clast variation index.
            float r=s.R; // Reference radius, m.
            float turn=(5+35*H(seed,411))*PI/180; // Horizontal turn, radians.
            float tilt=(5+35*H(seed,413))*PI/180; // Outward tilt, radians.
            if(H(seed,415)<.5f)turn=-turn;
            if(H(seed,417)<.5f)tilt=-tilt;
            V u=Unit(s.U,X),v=Unit(V.Cross(u,Y),Z); // Shoreline unit axes.
            V along=u*Cos(turn)+v*Sin(turn); // Rotated horizontal axis.
            V across=V.Cross(along,Y); // Rotated transverse axis.
            V up=Unit(Y*Cos(tilt)+across*Sin(tilt),Y); // Tilted fracture axis.
            V side=Unit(V.Cross(along,up),across); // Tilted transverse axis.
            float length=.76f+.33f*H(seed,419); // Long half-axis ratio.
            float breadth=.51f+.37f*H(seed,421); // Short half-axis ratio.
            float rise=s.Rise; // Vertical aspect ratio.
            V c=s.P-s.Normal*r*(s.Face?.18f:.21f); // Embedded centre, m.
            if(s.Face)c+=Y*r*.05f;
            int corners=H(seed,423)<.49f?4:5; // Perimeter corner count.
            V[] lo=new V[corners],hi=new V[corners]; // Buried and exposed corners, m.
            float az=Tau*H(seed,425); // Local rotation, radians.
            string m=s.Damp?Brine:Lava; // Coastal rock material.
            for(int i=0;i<corners;i++) // i is a perimeter corner index.
            {
                float a=az+Tau*(i+.15f*H(seed,i+427))/corners; // Corner angle, radians.
                float radius=.79f+.21f*H(seed,i+433); // Exterior radius fraction.
                V dir=along*length*Cos(a)+side*breadth*Sin(a); // Section radius vector.
                lo[i]=c+dir*r*radius-up*r*(.59f+.19f*H(seed,i+439));
                hi[i]=c+dir*r*radius*(.67f+.29f*H(seed,i+443))+
                    up*r*rise*(.54f+.32f*H(seed,i+449));
            }
            for(int i=0;i<corners;i++) // i is a fracture side index.
            {
                int k=(i+1)%corners; // Following corner.
                Quad(m,lo[i],hi[i],hi[k],lo[k]);
            }
            for(int i=1;i<corners-1;i++) // i is a cap triangle index.
            {
                Tri(m,hi[0],hi[i+1],hi[i]);
                Tri(m,lo[0],lo[i],lo[i+1]);
            }
        }

        // k is a drainage basin index. Returns stream northing, m.
        static float StreamCentre(int k)=>(k+.27f+.43f*H(k,31))*106;

        // k is a stream index. Returns channel floor half-width, m.
        static float FloorWidth(int k)=>1.65f+2.18f*H(k,361);

        // z is nominal northing, m. Returns nearest basin index.
        static int Catchment(float z)
        {
            int home=(int)Floor(z/106); // Nominal catchment index.
            int best=home; // Closest stream index.
            float d=Abs(z-StreamCentre(home)); // Nearest stream distance, m.
            for(int k=home-1;k<=home+1;k++) // k is a neighbouring basin index.
            {
                float q=Abs(z-StreamCentre(k)); // Candidate stream distance, m.
                if(q<d){d=q;best=k;}
            }
            return best;
        }

        // z is chart northing, m. Returns broad skyline elevation, m.
        static float Ridge(float z)
        {
            float baseH=326+43*Sin(.0068f*z+.7f)+22*Cos(.0134f*z-.6f)+
                        18*N(z/151,17); // Outer massif elevation, m.
            float profile=baseH; // Controlled valley elevation, m.
            if(z>=ValleyZ[0]&&z<=ValleyZ[ValleyZ.Length-1])
            {
                for(int i=1;i<ValleyZ.Length;i++) // i is a valley shoulder index.
                {
                    if(z>ValleyZ[i])continue;
                    float f=(z-ValleyZ[i-1])/(ValleyZ[i]-ValleyZ[i-1]); // Shoulder fraction.
                    float t=Mix(f,S(0,1,f),.37f); // Rounded interpolation fraction.
                    profile=Mix(ValleyH[i-1],ValleyH[i],t);
                    break;
                }
            }
            float blend=S(-205,-95,z)*(1-S(746,927,z)); // Valley influence.
            float rough=(3.8f*N(z/29,27)+1.6f*N(z/13,57))*
                        (1-S(300,338,z)*(1-S(380,417,z))); // Skyline variation, m.
            return Math.Clamp(Mix(baseH,profile,blend)+rough,50,414);
        }

        // z is chart northing, m. Returns ravine-cut skyline elevation, m.
        static float Summit(float z)
        {
            int stream=Catchment(z); // Nearest drainage index.
            float d=Abs(z-StreamCentre(stream)); // Stream distance, m.
            float w=FloorWidth(stream); // Channel half-width, m.
            float erode=Sat(1-Max(0,d-w)/(9+11*H(stream,587))); // Incision fraction.
            float peak=Ridge(z); // Uncut skyline elevation, m.
            return peak-erode*(5.2f+14.3f*H(stream,589))*S(104,205,peak);
        }

        // k is upper horizon index of a principal cliff interval.
        static bool Strong(int k)
        {
            if(k<=0||k>=Horizons.Length)return false;
            float y=Horizons[k]; // Upper contact elevation, m.
            return y==150||y==234||y==312||y==391;
        }

        // k is upper horizon index of a subsidiary cliff interval.
        static bool Thin(int k)
        {
            if(k<=0||k>=Horizons.Length)return false;
            float y=Horizons[k]; // Upper contact elevation, m.
            return y==116||y==167||y==190||y==250||
                   y==273||y==326||y==349||y==405;
        }

        // k is a geological interval and z is chart northing, m.
        static float LayerStrength(int k,float z)
        {
            if(!Strong(k)&&!Thin(k))return 0;
            float width=Strong(k)?315+113*H(k,591):183+162*H(k,593); // Flow reach, m.
            float u=(z+623+435*H(k,597))/width; // Along-flow phase, cycles.
            float field=.5f+.5f*Cos(Tau*u+.43f*Sin(z*.016f+k)); // Flow preservation.
            float spur=.18f*N(z/88,k+19); // Local collapse fraction.
            float strength=S(.08f,.53f,field+spur); // Surviving cliff fraction.
            if(Horizons[k]==150)
                strength*=1-S(554,618,z)*(1-S(834,914,z));
            if(Horizons[k]==190)
                strength*=1-.91f*S(626,677,z)*(1-S(770,846,z));
            if(Horizons[k]==234)
                strength*=1-.64f*Bell((z-StreamCentre(6))/22);
            return strength;
        }

        // k is a geological interval and z is chart northing, m.
        static float RunRatio(int k,float z)
        {
            float quiet=k<10?1.59f+.095f*Sin(k*1.72f):
                        1.56f+.27f*Sin(k*2.63f); // Quiet slope run, m/m.
            if(Strong(k))return Mix(quiet,.12f+.082f*H(k,351),LayerStrength(k,z));
            if(Thin(k))return Mix(quiet,.31f+.23f*H(k,353),LayerStrength(k,z));
            if(Strong(k-1))return Mix(quiet,5.1f+4.2f*H(k,357),LayerStrength(k-1,z));
            if(Thin(k-1))return Mix(quiet,2.17f+1.56f*H(k,359),LayerStrength(k-1,z));
            return quiet;
        }

        // Returns sampling stations aligned to gullies, shoulders and snow margins.
        static List<float> MountainColumns()
        {
            var raw=new List<float>(); // Candidate northings, m.
            raw.Add(-530);
            raw.Add(2020);
            for(int i=0;i<ValleyZ.Length;i++) // i is a valley control index.
                raw.Add(ValleyZ[i]);
            for(int k=-6;k<=20;k++) // k is a drainage basin index.
            {
                float z=StreamCentre(k); // Channel centre, m.
                float w=FloorWidth(k); // Channel half-width, m.
                if(z<=-530||z>=2020)continue;
                raw.Add(z);
                for(int s=-1;s<=1;s+=2) // s is the channel side sign.
                {
                    raw.Add(z+s*w*.57f);
                    raw.Add(z+s*w);
                    raw.Add(z+s*(w+2.8f));
                    raw.Add(z+s*(w+7.2f));
                    raw.Add(z+s*(w+15.3f));
                    raw.Add(z+s*(w+26.8f));
                }
            }
            raw.Sort();
            var result=new List<float>(); // Accepted northing stations, m.
            result.Add(-530);
            for(int i=0;i<raw.Count;i++) // i is a candidate station index.
            {
                float z=raw[i]; // Candidate northing, m.
                float a=result[result.Count-1]; // Previous northing, m.
                if(z<=a+.44f||z>2020)continue;
                float spacing=z>=-145&&z<=325?4.18f:
                    z<0||z>1260?14.1f:z<930?6.71f:8.3f; // Quiet-slope spacing, m.
                int n=Math.Max(1,(int)Ceiling((z-a)/spacing)); // Gap interval count.
                for(int j=1;j<=n;j++) // j is an intervening profile index.
                    result.Add(Mix(a,z,j/(float)n));
            }
            if(result[result.Count-1]<2019.99f)result.Add(2020);
            return result;
        }

        // z,h,peak are northing, elevation and summit elevation, m.
        // stream is catchment index and k is horizon index.
        static float SnowField(float z,float h,float peak,int stream,int k)
        {
            if(h<165||peak<219)return -25;
            float centre=StreamCentre(stream); // Channel northing, m.
            float side=Abs(z-centre); // Snow channel distance, m.
            float width=1.25f+2.69f*H(stream,371)+
                        .52f*N(h/17,stream+23); // Snow half-width, m.
            width=Math.Clamp(width,1.03f,5.61f);
            float end=peak-3.8f-14.6f*H(stream,373); // Upper snow limit, m.
            float start=Max(167,end-37-105*H(stream,377)); // Lower snow limit, m.
            float rag=.28f*N(z/3.6f,h/11)+.31f*N(z/8,h/17); // Edge erosion, m.
            float run=Min(width-side+rag,Min(h-start,end-h)); // Channel snow margin, m.
            if(H(stream,379)<.24f)run=-25;
            if(side<10)return run;
            if(side<16)return -12;

            float snow=-25; // Sheltered bench snow margin, m.
            for(int j=1;j<Horizons.Length;j++) // j is a candidate cliff index.
            {
                if(!Strong(j)&&!Thin(j))continue;
                if(Abs(j-1-k)>1)continue;
                float foot=Horizons[j-1]; // Cliff base elevation, m.
                if(peak-foot<4||peak-foot>82||foot<176)continue;
                if(LayerStrength(j,z)<.53f)continue;
                if(H(stream,j+407)<.66f)continue;
                float sign=H(stream,j+409)>.5f?1:-1; // Snow pocket side sign.
                float mid=centre+sign*(24.5f+12*H(stream,j+411)); // Pocket centre, m.
                float half=5.4f+5.7f*H(stream,j+413); // Pocket half-length, m.
                float length=half-Abs(z-mid); // Lateral snow margin, m.
                float dist=Horizons[k]-foot; // Vertical displacement, m.
                float depth=dist<0?-dist*RunRatio(k+1,z):dist*2.47f; // Pocket depth, m.
                float edge=1.9f+1.95f*H(stream,j+417)-depth+rag; // Snow toe margin, m.
                snow=Max(snow,Min(length,edge));
            }
            return snow;
        }

        // z is northing, h is elevation, t is relative height and side is gully distance, m.
        static float RibRelief(float z,float h,float t,float side)
        {
            float left=S(-195,-102,z)*(1-S(278,330,z)); // Southern flank influence.
            float active=S(.07f,.32f,t)*(1-S(.85f,1,t)); // Mid-flank influence.
            float away=S(3.7f,13.6f,side); // Channel preservation.
            float drift=3.8f*Sin(h*.019f+z*.016f)+.026f*h; // Rib centre drift, m.
            float a=N((z+drift)/9.4f,h/77+31); // Narrow rib field.
            float b=N((z+drift*.61f)/17.3f+17,h/117); // Secondary rib field.
            float c=N((z+drift)/5.8f+49,h/52); // Small spur field.
            return (4.73f*a+2.36f*b+1.12f*c)*active*away*(.38f+.62f*left);
        }

        // z is northing, y is horizon and foot,peak are elevations, m.
        // k is horizon index, stream is catchment index and run is retreat, m.
        static Node MountainPoint(float z,float y,float foot,float peak,
                                  int k,int stream,float run)
        {
            float h=Max(foot,Min(peak,y)); // Occupied horizon elevation, m.
            float t=Sat((h-foot)/Max(1,peak-foot)); // Relative elevation.
            float middle=StreamCentre(stream); // Stream centre, m.
            float lateral=z-middle; // Signed channel distance, m.
            float side=Abs(lateral); // Transverse channel distance, m.
            float floor=FloorWidth(stream); // Channel half-width, m.
            float depth=25+34.5f*H(stream,411); // Maximum incision, m.
            float slope=1.14f+.55f*H(stream,413); // Ravine slope, m/m.
            float cut=Max(0,depth-Max(0,side-floor)*slope); // Ravine incision, m.
            float reach=S(.04f,.43f,t)*(.82f+.18f*S(.67f,1,t)); // Channel development.
            float ravine=cut/Max(1,depth)*reach; // Gully influence.
            float fanWidth=Mix(16+28*H(stream,417),floor+3,S(.06f,.55f,t)); // Fan half-width, m.
            float debris=Sat(1-side/fanWidth)*S(.02f,.12f,t)*
                         (1-S(.38f,.61f,t)); // Scree fan fraction.
            float water=Sat(1-side/(floor+3.6f))*(1-S(.32f,.62f,t)); // Stream fraction.
            float bend=Sin(PI*t)*(4.36f*Sin(.014f*z+.018f*h)+
                       2.74f*Sin(.025f*z-.009f*h)); // Channel meander, m.
            float north=z+bend; // Deformed northing, m.
            float valley=S(204,328,z)*(1-S(398,593,z)); // Valley reach.
            float rib=Sin(.018f*z+.11f*Sin(h*.013f))+
                      .38f*Sin(.043f*z+.004f*h); // Broad spur field.
            float stretch=1.08f+.13f*valley+.047f*Sin(.007f*z); // Retreat multiplier.
            float left=H(stream-1,421)*10-5; // Southern fault datum, m.
            float right=H(stream,421)*10-5; // Northern fault datum, m.
            float throwH=Mix(left,right,S(-floor-2,floor+2,lateral)); // Fault throw, m.
            float drift=.77f*Sin(.009f*z)+.48f*Sin(.017f*z+.065f*k); // Bed warp, m.
            float band=S(87,132,h)*(1-S(.94f,1,t)); // Wall influence.
            float notch=4.61f*N(z/25+3,Floor(h/61))+
                        3.74f*N(z/14-7,Floor(h/78)); // Spur displacement, m.
            float x=-23-run*stretch+24*Sin(PI*t)*rib; // Regional easting, m.
            x-=cut*reach;
            x+=12.1f*debris-4.7f*water;
            x+=band*notch;
            x+=1.12f*N(z/19,h/27)*Sin(PI*t);
            x+=RibRelief(z,h,t,side);
            x-=valley*157*t;

            float split=StreamCentre(6); // Right massif fault northing, m.
            float offset=11.7f*S(split-4.6f,split+4.6f,z)*
                (1-S(845,939,z))*S(148,202,h)*(1-S(270,325,h)); // Bed shift, m.
            h+=(drift+throwH)*S(.04f,.28f,t)*(1-S(.92f,1,t));
            h-=offset*(1-S(.9f,1,t));
            if(t<=0){x=-23;h=foot;north=z;}
            if(t>=1){h=peak;north=z;}

            float tongue=Sat(1-side/43); // Stream proximity fraction.
            float grassline=174+26*Sin(.0107f*z)+
                22*N(z/67+3,13)-31*tongue; // Grass limit, m.
            grassline=Math.Clamp(grassline,112,218);
            float streak=N((z+.046f*h+2.7f*Sin(h*.021f))/8.7f,h/93); // Downslope field.
            float finer=N((z+.029f*h)/5.8f+11,h/56); // Narrow vegetation field.
            float bench=Strong(k)||Thin(k)?LayerStrength(k,z):0; // Upper bench shelter.
            if(Strong(k-1)||Thin(k-1))bench=Max(bench,LayerStrength(k-1,z));
            float tatter=.55f+.9f*N(z/4.7f+23,h/41)+.45f*N(z/11+5,h/23); // Grass fingers in the scree, share of its cover.
            float meadow=(grassline-h)/31-1.04f*water-
                         1.75f*debris*Math.Clamp(tatter,0,1.5f)*S(.02f,.2f,t)-
                         1.19f*ravine+1.07f*streak+.47f*finer+
                         1.28f*bench*S(85,144,h); // Vegetation suitability.
            meadow=Min(meadow,(232-h)/14+.18f*streak);
            float exposure=S(.31f,.73f,N(z/32+8,h/13+21)); // Low outcrop influence.
            float lowBed=1-S(.035f,.18f,Abs(Fr((h+.009f*z)/8.6f)-.5f)); // Sill coverage.
            meadow-=.83f*exposure*lowBed*S(30,75,h);
            float sediment=.19f-t+1.17f*debris+.21f*ravine+
                           .16f*N(z/13,h/21)-.12f*streak; // Scree suitability.
            float snow=SnowField(z,h,peak,stream,k); // Snow margin, m.
            if(t>=1||t<=0)snow=-25;
            return new Node{P=A(x,h,north),N=Y,F=A(snow,meadow,sediment),
                Bank=.72f*streak+.28f*finer};
        }

        // a,b,c are alpine vegetation samples.
        void AlpineGrass(Node a,Node b,Node c)
        {
            a.N=Unit(a.N+Z*(a.Bank*.023f),Y);
            b.N=Unit(b.N+Z*(b.Bank*.023f),Y);
            c.N=Unit(c.N+Z*(c.Bank*.023f),Y);
            Emit(Turf,a,b,c);
        }

        // a,b,c are mountain samples, bed is the local lava key.
        void AlpineGround(Node a,Node b,Node c,string bed)
        {
            float high=Max(a.F.Y,Max(b.F.Y,c.F.Y)); // Highest grass suitability.
            float low=Min(a.F.Y,Min(b.F.Y,c.F.Y)); // Lowest grass suitability.
            string fan=bed==Grey||bed==DarkBed?DarkFan:Talus; // Regional scree key.
            if(low>=0)
            {
                AlpineGrass(a,b,c);
                return;
            }
            if(high<=0)
            {
                Cut(a,b,c,2,fan,bed);
                return;
            }
            bool x=a.F.Y>=0,y=b.F.Y>=0,z=c.F.Y>=0; // Grass side flags.
            if(x==y)(a,b,c)=(c,a,b);
            else if(x==z)(a,b,c)=(b,c,a);
            Node p=Crossing(a,b,1),q=Crossing(a,c,1); // Grass edge intersections.
            if(a.F.Y>=0)
            {
                AlpineGrass(a,p,q);
                Cut(p,b,c,2,fan,bed);
                Cut(p,c,q,2,fan,bed);
            }
            else
            {
                Cut(a,p,q,2,fan,bed);
                AlpineGrass(p,b,c);
                AlpineGrass(p,c,q);
            }
        }

        // a,b,c are mountain samples, k is upper horizon and strength is flow survival.
        void MountainFace(Node a,Node b,Node c,int k,float strength)
        {
            V normal=V.Cross(b.P-a.P,c.P-a.P); // Oriented doubled area, m².
            if(normal.LengthSquared()<1e-8f)return;
            bool cliff=Strong(k)||Thin(k); // Resistant flow flag.
            bool shelf=Strong(k-1)||Thin(k-1); // Bench flag.
            if(cliff||shelf)
            {
                V outward=Unit(normal,Y); // Geometric cliff normal.
                float sharp=(cliff?.91f:.68f)*strength; // Hard-normal contribution.
                a.N=Unit(V.Lerp(a.N,outward,sharp),outward);
                b.N=Unit(V.Lerp(b.N,outward,sharp),outward);
                c.N=Unit(V.Lerp(c.N,outward,sharp),outward);
                if(cliff&&strength>.36f)
                {
                    a.F.Y=Min(a.F.Y,-.08f);
                    b.F.Y=Min(b.F.Y,-.08f);
                    c.F.Y=Min(c.F.Y,-.08f);
                    a.F.Z=Min(a.F.Z,-.12f);
                    b.F.Z=Min(b.F.Z,-.12f);
                    c.F.Z=Min(c.F.Z,-.12f);
                }
            }
            bool north=(a.P.Z+b.P.Z+c.P.Z)/3>396; // Northern valley flank flag.
            string bed=cliff&&strength>.38f?(north?DarkBed:Birds):
                (north?Grey:Ash); // Regional lava selection.
            float low=Min(a.F.X,Min(b.F.X,c.F.X)); // Minimum snow margin, m.
            float high=Max(a.F.X,Max(b.F.X,c.F.X)); // Maximum snow margin, m.
            if(low>=0){Emit(Snow,a,b,c);return;}
            if(high<=0){AlpineGround(a,b,c,bed);return;}
            bool x=a.F.X>=0,y=b.F.X>=0,z=c.F.X>=0; // Snow classification flags.
            if(x==y)(a,b,c)=(c,a,b);
            else if(x==z)(a,b,c)=(b,c,a);
            Node p=Crossing(a,b,0),q=Crossing(a,c,0); // Snow boundary points.
            if(a.F.X>=0)
            {
                Emit(Snow,a,p,q);
                AlpineGround(p,b,c,bed);
                AlpineGround(p,c,q,bed);
            }
            else
            {
                AlpineGround(a,p,q,bed);
                Emit(Snow,p,b,c);
                Emit(Snow,p,c,q);
            }
        }

        void Mountains()
        {
            Select(Pieces);
            mountain=true;
            List<float> columns=MountainColumns(); // Sampling northings, m.
            int intervals=columns.Count-1; // Along-range interval count.
            int rows=Horizons.Length; // Geological horizon count.
            Node[,] grid=new Node[intervals+1,rows+3]; // Continuous mountainside.
            for(int i=0;i<=intervals;i++) // i is a mountain profile index.
            {
                float z=columns[i]; // Northing, m.
                int stream=Catchment(z); // Basin index.
                float foot=Upland(0,z,0)+5.6f; // Mountain foot elevation, m.
                float peak=Summit(z); // Incised summit elevation, m.
                float run=0; // Horizontal retreat, m.
                float previous=foot; // Previous horizon elevation, m.
                for(int j=0;j<rows;j++) // j is a horizon index.
                {
                    float h=Math.Clamp(Horizons[j],foot,Max(foot,peak)); // Clipped elevation, m.
                    if(j>0)run+=(h-previous)*RunRatio(j,z);
                    grid[i,j]=MountainPoint(z,Horizons[j],foot,peak,j,stream,run);
                    previous=h;
                }
                Node top=grid[i,rows-1]; // Summit sample.
                top.F=A(-1,-1,-1);
                top.P+=A(-63,-3.3f,0);
                grid[i,rows]=top;
                top.P+=A(-118,-43,0);
                grid[i,rows+1]=top;
                top.P+=A(-117,-peak-12,0);
                grid[i,rows+2]=top;
            }
            for(int i=0;i<=intervals;i++) // i is a mountain profile index.
            for(int j=0;j<rows;j++) // j is a mountain horizon index.
            {
                int a=Math.Max(0,i-1),b=Math.Min(intervals,i+1); // Adjacent profile indices.
                int l=Math.Max(0,j-1),r=Math.Min(rows,j+1); // Adjacent horizon indices.
                Node q=grid[i,j]; // Current terrain sample.
                while(l>0&&V.DistanceSquared(grid[i,l].P,q.P)<.001f)l--;
                while(r<rows&&V.DistanceSquared(grid[i,r].P,q.P)<.001f)r++;
                V u=grid[b,j].P-grid[a,j].P; // Along-contour tangent, m.
                V v=grid[i,r].P-grid[i,l].P; // Uphill tangent, m.
                V normal=Unit(V.Cross(v,u),Y); // Regional terrain normal.
                if(normal.Y<0)normal=-normal;
                q.N=normal;
                q.F.Y-=.67f*Sat((.57f-normal.Y)/.39f);
                grid[i,j]=q;
            }
            for(int i=0;i<intervals;i++) // i is a mountain strip index.
            {
                float z=(columns[i]+columns[i+1])*.5f; // Strip northing, m.
                for(int j=0;j<rows-1;j++) // j is a geological interval index.
                {
                    Node a=grid[i,j],b=grid[i,j+1],c=grid[i+1,j+1],
                         d=grid[i+1,j]; // Geological corners.
                    float strength=Strong(j+1)||Thin(j+1)?
                        LayerStrength(j+1,z):LayerStrength(j,z); // Flow strength.
                    MountainFace(a,b,c,j+1,strength);
                    MountainFace(a,c,d,j+1,strength);
                }
                for(int j=rows-1;j<rows+2;j++) // j is a crest or reverse-slope interval.
                    Quad(z>396?Grey:Ash,grid[i,j].P,grid[i,j+1].P,
                         grid[i+1,j+1].P,grid[i+1,j].P);
            }

            int m=0,n=0; // Mainland and mountain seam indices.
            while(m+1<mainlandFoot.Count||n<intervals)
            {
                bool advance=m+1<mainlandFoot.Count&&(n==intervals||
                    mainlandFoot[m+1].P.Z<=grid[n+1,0].P.Z); // Mainland advance flag.
                if(advance)
                {
                    Emit(Turf,mainlandFoot[m],grid[n,0],mainlandFoot[m+1]);
                    m++;
                }
                else
                {
                    Emit(Turf,mainlandFoot[m],grid[n,0],grid[n+1,0]);
                    n++;
                }
            }
            mountain=false;
            Select(Pieces);
        }

        // a,b are horizontal angles and width is angular width, radians.
        static float Sector(float a,float b,float width)=>
            Bell(Atan2(Sin(a-b),Cos(a-b))/width);

        // a,b,c are hard-shaded basalt surface samples.
        void StackFace(Node a,Node b,Node c)
        {
            if(Max(a.F.X,Max(b.F.X,c.F.X))>=0)
            {
                Cut(a,b,c,0,Wet,Rock);
                return;
            }
            V f=Unit(V.Cross(b.P-a.P,c.P-a.P),Y); // Geometric rock normal.
            if(f.Y>.24f&&Max(a.F.Y,Max(b.F.Y,c.F.Y))>0)
                Cut(a,b,c,1,Turf,Rock);
            else if(Max(a.F.Z,Max(b.F.Z,c.F.Z))>0)
                Cut(a,b,c,2,Birds,Rock);
            else Emit(Rock,a,b,c);
        }

        // kind selects High core, crown fragments or shoulders.
        // t is relative height, a is azimuth in radians and seed is variation index.
        static float MassRadius(int kind,float t,float a,int seed)
        {
            if(kind==0)
            {
                float shoulder=.15f*Sector(a,3.3f,.68f)*(1-S(.39f,.49f,t)); // Shoulder fraction.
                float wall=1-.13f*S(.03f,.24f,t)-.16f*S(.38f,.56f,t)-
                           .14f*S(.61f,.82f,t)-.08f*S(.84f,1,t); // High envelope.
                return wall+shoulder;
            }
            if(kind==2)
                return 1-.16f*S(.04f,.48f,t)-.17f*S(.62f,.92f,t)+
                       .043f*Sin(3*a+seed);
            return 1-.19f*S(.1f,.43f,t)-.29f*S(.51f,.92f,t);
        }

        // c is lower axis point, u,v are horizontal unit directions.
        // rx,rz are radii, bottom,peak are elevations and lean is displacement, m.
        // kind selects mass profile and seed is variation index.
        void Mass(V c,V u,V v,float rx,float rz,float bottom,float peak,V lean,
                  int kind,int seed)
        {
            int slices=kind==0?74:kind==2?23:21; // Circumferential samples.
            int rows=kind==0?35:kind==2?11:13; // Vertical intervals.
            Node[,] mesh=new Node[slices,rows+1]; // Exterior fracture surface.
            V[] crown=new V[slices]; // Inner summit loop, m.
            float orientation=Tau*H(seed,601); // Principal fracture angle, radians.
            float range=peak-Max(0,bottom); // Exposed height, m.
            float broken=kind==0?3.4f:kind==2?1.22f:1.63f; // Summit relief, m.
            float leanBend=kind==0?.72f:.24f; // Mid-height bend, m.

            for(int i=0;i<slices;i++) // i is a meridian index.
            {
                float angle=Tau*(i+.22f*H(seed,i+607))/slices; // Section angle, radians.
                float a=angle+orientation; // Fracture phase, radians.
                float ridge=.043f*Sin(3*a)+.046f*Cos(5*a)+
                            .064f*(H(seed,i+613)-.5f); // Persistent relief fraction.
                float notch=.5f+.5f*Sin(2*a+.41f*Sin(3*a)); // Slanted top influence.
                float loss=broken*(.23f+.52f*notch+.23f*H(seed,i+619)); // Top loss, m.
                float tide=2.23f+.46f*Sin(3*a)+.37f*H(seed,i+621); // Wet elevation, m.
                for(int j=0;j<=rows;j++) // j is a fracture row index.
                {
                    float t=j<=1?0:(j-1f)/(rows-1); // Relative section height.
                    float h=j==0?bottom:Max(0,bottom)+range*t; // Section elevation, m.
                    if(j>1)h-=loss*S(.67f,1,t);
                    if(j>1&&j<rows)
                        h+=.39f*(H(seed*113+i,j+623)-.5f)*Sin(PI*t);
                    float phase=a+.037f*Sin(t*5.7f+seed)+.044f*t; // Joint phase, radians.
                    float radius=MassRadius(kind,t,a,seed); // Relative radius.
                    float crevice=0; // Recess depth, m.
                    if(kind==0)
                    {
                        crevice=Max(3.16f*Sector(phase,1.11f,.119f),
                            Max(2.52f*Sector(phase,3.71f,.143f),
                                3.45f*Sector(phase,5.12f,.107f)));
                        crevice*=1-S(.63f,.92f,t);
                    }
                    float grain=.31f*(H(seed*137+i,j+631)-.5f)+
                                .19f*N(Cos(a)*9+h*.29f,Sin(a)*9+h*.37f); // Relief, m.
                    float ledge=0; // Shelf projection, m.
                    float green=-1; // Turf suitability.
                    float stain=-1; // Nesting stain suitability.
                    if(kind==0)
                    {
                        for(int k=0;k<6;k++) // k is a shelf index.
                        {
                            float centre=Tau*H(seed,k+641); // Ledge direction, radians.
                            float level=range*(.27f+.59f*H(seed,k+643)); // Ledge elevation, m.
                            float sector=Sector(phase,centre,.28f+.28f*H(seed,k+647)); // Influence.
                            float shape=sector*S(level-2.4f,level-.4f,h)*
                                        (1-S(level-.13f,level+.57f,h)); // Projection fraction.
                            ledge+=shape*(.57f+.69f*H(seed,k+649));
                            if(k!=2)green=Max(green,sector-.57f-.41f*Abs(h-level));
                            if(k==1||k==4)
                                stain=Max(stain,Min(sector-.73f,Min(level-h,h-level+2.53f)));
                        }
                    }
                    float rt=radius*(1+ridge); // Rough radius fraction.
                    if(j==0)rt*=1.17f;
                    float dx=Max(.38f,rx*rt+grain+ledge-crevice); // First-axis radius, m.
                    float dz=Max(.38f,rz*rt+grain+ledge-crevice); // Second-axis radius, m.
                    float bend=leanBend*Sin(PI*t)*Sin(.7f+seed); // Section bend, m.
                    V shift=lean*(.75f*t+.25f*t*t)+u*bend; // Lean displacement, m.
                    V point=c+shift+u*dx*Cos(angle)+v*dz*Sin(angle)+Y*h; // Rock vertex, m.
                    mesh[i,j]=new Node{P=point,F=A(tide-h,green,stain)};
                }
            }

            V top=c+lean+Y*peak; // Highest summit point, m.
            V basePoint=c+Y*bottom; // Buried centre, m.
            for(int i=0;i<slices;i++) // i is a summit ring index.
            {
                V outer=mesh[i,rows].P; // Outer crown position, m.
                float f=.39f+.19f*H(seed,i+653); // Inner radius fraction.
                V p=V.Lerp(top,outer,f); // Crown point, m.
                p.Y=Min(peak-.07f,p.Y+.32f*(H(seed,i+659)-.5f));
                crown[i]=p;
            }
            for(int i=0;i<slices;i++) // i is an exterior strip index.
            {
                int k=(i+1)%slices; // Following meridian.
                for(int j=0;j<rows;j++) // j is a face interval index.
                {
                    Node a=mesh[i,j],b=mesh[i,j+1],d=mesh[k,j],
                         e=mesh[k,j+1]; // Fracture corners.
                    if((i+j+seed)%2==0)
                    {
                        StackFace(a,b,e);
                        StackFace(a,e,d);
                    }
                    else
                    {
                        StackFace(a,b,d);
                        StackFace(b,e,d);
                    }
                }
                Quad(Rock,mesh[i,rows].P,crown[i],crown[k],mesh[k,rows].P);
                Tri(Rock,top,crown[k],crown[i]);
                Tri(Wet,basePoint,mesh[i,0].P,mesh[k,0].P);
            }
        }

        // t is relative exposed elevation. Returns Low's cross-track width, m.
        static float LowWidth(float t)
        {
            if(t<.09f)return Mix(11,9.11f,t/.09f);
            if(t<.25f)return Mix(9.11f,7,(t-.09f)/.16f);
            if(t<.39f)return Mix(7,6.34f,(t-.25f)/.14f);
            if(t<.45f)return Mix(6.34f,5.78f,(t-.39f)/.06f);
            if(t<.5f)return Mix(5.78f,5.5f,(t-.45f)/.05f);
            if(t<.75f)return Mix(5.5f,4.8f,(t-.5f)/.25f);
            if(t<.91f)return Mix(4.8f,4.46f,(t-.75f)/.16f);
            return Mix(4.46f,4.04f,(t-.91f)/.09f);
        }

        // a is azimuth in radians and h is nominal elevation, m.
        static float LowShelf(float a,float h)
        {
            float first=.71f*Sector(a,3.72f,.89f)*
                S(4.7f,6.6f,h)*(1-S(7.02f,7.31f,h)); // Lower broken ledge, m.
            float second=.58f*Sector(a,5.67f,.74f)*
                S(10.4f,12.9f,h)*(1-S(13.12f,13.46f,h)); // Middle ledge, m.
            float third=.49f*Sector(a,2.58f,.98f)*
                S(17.5f,19.6f,h)*(1-S(19.86f,20.16f,h)); // Upper ledge, m.
            return first+second+third;
        }

        // c is Low's chart foot, u,v are cross-track and along-track unit directions.
        void LowStack(V c,V u,V v)
        {
            const int slices=40; // Fractured meridian count.
            const float height=28; // Summit elevation, m.
            float[] levels={
                Bottom,0,1.07f,2.25f,3.62f,4.8f,5.93f,7,
                7.34f,8.71f,10.02f,11.29f,12.37f,13.09f,
                13.49f,14,15.47f,16.88f,18.21f,19.81f,
                20.19f,21,22.42f,23.68f,24.87f,25.98f,
                26.91f,28
            }; // Submerged, tidal, ledge and crown elevations, m.
            int rows=levels.Length-1; // Vertical interval count.
            Node[,] mesh=new Node[slices,rows+1]; // Closed fractured body.
            V[] inner=new V[slices]; // Inner broken summit loop, m.
            float[] angles=new float[slices]; // Persistent meridian angles, radians.
            float[] xs=new float[slices],zs=new float[slices]; // Local section coordinates, m.
            V peak=c-3*u+Y*height; // Preserved summit point, m.

            for(int i=0;i<slices;i++) // i is a meridian index.
                angles[i]=Tau*(i+.29f*(H(i,711)-.5f))/slices;

            for(int j=0;j<=rows;j++) // j is a fracture elevation index.
            {
                float level=levels[j]; // Nominal elevation, m.
                float t=Sat(level/height); // Relative exposed elevation.
                float width=LowWidth(t)*(j==0?1.13f:1); // Section width, m.
                float deep=width*(.96f+.055f*Sin(4.8f*t+.61f)); // Along-reef depth, m.
                float minX=float.MaxValue,maxX=float.MinValue; // Cross-track extremes, m.
                float minZ=float.MaxValue,maxZ=float.MinValue; // Along-track extremes, m.

                for(int i=0;i<slices;i++) // i is a rock meridian index.
                {
                    float a=angles[i]; // Section angle, radians.
                    float phase=a+.069f*Sin(4.1f*t+.7f)+.046f*t; // Joint drift, radians.
                    float ca=Cos(a),sa=Sin(a); // Radial direction components.
                    float bundle=.23f*Sin(5*phase+.16f*level)+
                        .14f*Cos(9*phase-.087f*level); // Column bundle relief, m.
                    float grain=.31f*N(6.1f*ca+level*.31f,
                        6.1f*sa+level*.24f)+.26f*(H(i+719,j+721)-.5f); // Fracture relief, m.
                    float nick=.34f*S(.66f,.91f,H(i+733,j+739)); // Missing chip, m.
                    float relief=Math.Clamp(bundle+grain-nick,-.67f,.61f); // Signed face relief, m.
                    float gap=1.43f*Sector(phase,4.66f,.149f)*
                        (.74f+.26f*Sin(PI*t))*(1-.67f*S(.79f,1,t)); // Deep cleft, m.
                    float shelf=LowShelf(phase,Max(0,level)); // Broken ledge extension, m.
                    float radius=Max(.78f,.5f*width+relief+shelf-gap); // Rough section radius, m.
                    xs[i]=ca*radius;
                    zs[i]=sa*radius*(deep/width);
                    minX=Min(minX,xs[i]);maxX=Max(maxX,xs[i]);
                    minZ=Min(minZ,zs[i]);maxZ=Max(maxZ,zs[i]);
                }

                float sx=width/Max(.1f,maxX-minX); // Width correction ratio.
                float sz=deep/Max(.1f,maxZ-minZ); // Depth correction ratio.
                float cx=.5f*(maxX+minX),cz=.5f*(maxZ+minZ); // Section midpoints, m.
                float lean=-3*(.74f*t+.26f*t*t); // Preserved cross-track lean, m.
                float drift=.22f*Sin(PI*t)+.13f*Sin(Tau*t)*Sin(PI*t); // Along-track bend, m.
                float jog=.19f*Sin(level*.88f+.7f)*Sin(PI*t); // Broken axis displacement, m.
                float shoulder=.29f*S(.28f,.38f,t)*
                    (1-S(.394f,.45f,t)); // One-sided shoulder displacement, m.
                for(int i=0;i<slices;i++) // i is a corrected meridian index.
                {
                    float a=angles[i]; // Section azimuth, radians.
                    float x=(xs[i]-cx)*sx; // Corrected cross-track coordinate, m.
                    float z=(zs[i]-cz)*sz; // Corrected along-track coordinate, m.
                    float crownSide=Cos(a)+.28f*Sin(a)+.11f*Sin(5*a); // Crown fracture side.
                    float step=S(-.16f,.12f,crownSide); // Lower summit step fraction.
                    float loss=.13f+.19f*H(i,743)+
                        step*(1.96f+.29f*H(i,747)); // Broken summit loss, m.
                    float h=level; // Actual vertex elevation, m.
                    if(j>1)
                    {
                        float below=level-levels[j-1]; // Lower vertical clearance, m.
                        float above=j==rows?below:levels[j+1]-level; // Upper clearance, m.
                        float jitter=Min(.31f,.24f*Min(below,above)); // Height variation limit, m.
                        h+=jitter*(2*H(i+751,j+757)-1)*Sin(PI*t);
                        h-=loss*S(.76f,1,t);
                    }
                    float tide=2.19f+.44f*Sin(3*a+.3f)+
                        .59f*H(i,761); // Wet band elevation, m.
                    V point=c+u*(lean+jog+shoulder+x)+v*(drift+z)+Y*h; // Exterior point, m.
                    float stain=Min(.65f-Abs(h-19.75f),
                        Sector(a,2.61f,.73f)-.61f); // Small nesting deposit margin.
                    mesh[i,j]=new Node{P=point,F=A(tide-h,-1,stain)};
                }
            }

            for(int i=0;i<slices;i++) // i is a summit perimeter index.
            {
                V outer=mesh[i,rows].P; // Outer broken crown, m.
                float f=.48f+.12f*H(i,769); // Inner crown radius fraction.
                inner[i]=V.Lerp(peak,outer,f);
                float side=Cos(angles[i])+.28f*Sin(angles[i]); // Crown fracture side.
                inner[i].Y=height-.047f-.094f*H(i,773)-
                    (1.87f+.19f*H(i,779))*S(-.11f,.17f,side);
            }

            for(int i=0;i<slices;i++) // i is an exterior face strip index.
            {
                int k=(i+1)%slices; // Following meridian.
                for(int j=0;j<rows;j++) // j is a vertical interval index.
                {
                    Node a=mesh[i,j],b=mesh[i,j+1],d=mesh[k,j],
                         e=mesh[k,j+1]; // Fracture corners.
                    if(((i+j)&1)==0)
                    {
                        StackFace(a,b,e);
                        StackFace(a,e,d);
                    }
                    else
                    {
                        StackFace(a,b,d);
                        StackFace(b,e,d);
                    }
                }
                Quad(Rock,mesh[i,rows].P,inner[i],inner[k],mesh[k,rows].P);
                Tri(Rock,peak,inner[k],inner[i]);
                Tri(Wet,c+Y*Bottom,mesh[i,0].P,mesh[k,0].P);
            }

            V stump=c+u*9.11f-v*1.39f; // Broken neighbour foot, m.
            Mass(stump,u,v,1.79f,1.91f,Bottom,7.82f,
                1.03f*u-.24f*v,3,79);
        }

        // c is ledge centre, u,v are unit axes and rx,rz are radii, m.
        // high is crest elevation, m. id selects the fracture pattern.
        void ReefBlock(V c,V u,V v,float rx,float rz,float high,int id)
        {
            const int sides=8; // Irregular ledge corner count.
            V[,] p=new V[sides,4]; // Toe, tide, shoulder and crown positions, m.
            for(int i=0;i<sides;i++) // i is a fractured corner index.
            {
                float a=Tau*(i+.21f*H(id,i+431))/sides; // Corner angle, radians.
                float r=.78f+.25f*H(id,i+433); // Radius fraction.
                V d=(u*rx*Cos(a)+v*rz*Sin(a))*r; // Elliptical radius, m.
                float h=Max(.24f,high*(.73f+.25f*H(id,i+437)+.14f*Cos(a))); // Cap height, m.
                p[i,0]=c+d*1.17f+Y*Bottom;
                p[i,1]=c+d;
                p[i,2]=c+d*(.85f+.09f*H(id,i+439))+Y*h*.53f;
                p[i,3]=c+d*(.49f+.25f*H(id,i+443))+Y*h;
            }
            for(int i=0;i<sides;i++) // i is a ledge side index.
            {
                int k=(i+1)%sides; // Following corner.
                Quad(Wet,p[i,0],p[i,1],p[k,1],p[k,0]);
                Quad(Wet,p[i,1],p[i,2],p[k,2],p[k,1]);
                Quad(high>1.16f?Rock:Wet,p[i,2],p[i,3],p[k,3],p[k,2]);
            }
            for(int i=1;i<sides-1;i++) // i is a cap triangle index.
            {
                Tri(high>1.16f?Rock:Wet,p[0,3],p[i+1,3],p[i,3]);
                Tri(Wet,p[0,0],p[i,0],p[i+1,0]);
            }
        }

        // c is stack foot, u,v are unit axes and side is stack index.
        void BrokenFoot(V c,V u,V v,int side)
        {
            V reef=BellWater.EN(BellWater.Reef); // Reef centre, m.
            for(int i=0;i<4;i++) // i is an existing breaker index.
            {
                V p=reef+BellPassage.Break(side*4+i); // Spray location, m.
                V d=Unit(p-c,u),t=V.Cross(d,Y); // Radial and transverse directions.
                ReefBlock(p-d*.77f,d,t,1.73f,2.43f+.72f*H(i,side+471),
                    1.03f+1.17f*H(i,side+473),side*11+i+817);
                if(i==1||i==3)
                {
                    V q=V.Lerp(c,p,side==0?.67f:.54f); // Inner breaker ledge, m.
                    ReefBlock(q,d,t,4.63f,3.84f,2.37f,side*17+i+843);
                    ReefBlock(q+t*3.12f-d*1.72f,d,t,2.74f,2.17f,1.34f,side*17+i+861);
                }
            }
            int total=side==0?13:8; // Fallen fragment count.
            for(int i=0;i<total;i++) // i is a fragment index.
            {
                float a=(i%3==0?2.56f:4.75f)+.91f*(H(i,side+673)-.5f); // Direction, radians.
                V radial=u*Cos(a)+v*Sin(a); // Radial direction.
                V tangent=V.Cross(radial,Y); // Transverse direction.
                float distance=(side==0?9.1f:4.9f)+6.7f*H(i,side+677); // Offset, m.
                V p=c+radial*distance+tangent*(H(i,side+679)-.5f)*3; // Fragment centre, m.
                ReefBlock(p,radial,tangent,1.23f+2.49f*H(i,side+681),
                    1.32f+2.67f*H(i,side+683),.61f+2.47f*H(i,side+687),
                    side*37+i+887);
            }
        }

        // c is outer breaker centre, u,v are unit axes and id is breaker index.
        void Skerry(V c,V u,V v,int id)
        {
            ReefBlock(c,u,v,3.47f,4.16f,1.62f,id+901);
            for(int i=0;i<6;i++) // i is a wave-worn ledge index.
            {
                float e=(H(id,i+481)-.5f)*5.43f; // Cross-reef offset, m.
                float n=(i-2.5f)*2.96f; // Along-reef offset, m.
                V p=c+u*e+v*n; // Ledge centre, m.
                ReefBlock(p,u,v,1.21f+2.14f*H(id,i+487),
                    1.46f+1.38f*H(id,i+491),.41f+1.61f*H(id,i+493),
                    id*19+i+907);
            }
        }

        // side selects High or Low and reef is chart hazard centre, m.
        void Stack(int side,V reef)
        {
            V c=reef+BellPassage.Foot(side); // Existing spray reference, m.
            V u=Soundings.Unit(164.58f); // Cross-track unit axis.
            V v=V.Cross(u,Y); // Along-track unit axis.
            BrokenFoot(c,u,v,side);
            if(side==0)
            {
                Mass(c,u,v,12.3f,12.8f,Bottom,35.1f,5.5f*u,0,30);
                Mass(c-6.8f*u+1.2f*v,u,v,6.1f,7.3f,Bottom,24.7f,
                    3.13f*u+.63f*v,3,33);
                Mass(c+3.9f*u-6.7f*v,u,v,5.1f,4.6f,Bottom,27.6f,
                    3.11f*u+.71f*v,3,35);
                Mass(c-4.7f*u-6.5f*v,u,v,3.9f,4.2f,Bottom,20.3f,
                    2.1f*u-.56f*v,3,36);
                Mass(c+5.48f*u-.39f*v,u,v,2.81f,3.22f,30.2f,42,
                    1.52f*u+.39f*v,2,41);
                Mass(c+.64f*u+.44f*v,u,v,2.74f,3.49f,29.4f,39.57f,
                    1.13f*u+.43f*v,2,44);
                Mass(c+3.73f*u+3.8f*v,u,v,2.42f,2.27f,29.7f,37.69f,
                    .82f*u-.37f*v,2,47);
            }
            else LowStack(c,u,v);
        }

        void Teeth()
        {
            V reef=BellWater.EN(BellWater.Reef); // Reef centre, m.
            Stack(0,reef);
            Stack(1,reef);
            for(int i=8;i<12;i++) // i is an outer spray index.
            {
                V p=reef+BellPassage.Break(i); // Existing breaker position, m.
                V u=Unit(p-reef,X),v=V.Cross(u,Y); // Radial and tangent axes.
                Skerry(p,u,v,i);
            }
        }

        // m is material, c is panel centre in m and n is outward unit direction.
        // w,h are dimensions and relief is outward offset, m.
        void Panel(string m,V c,V n,float w,float h,float relief=0)
        {
            V u=V.Cross(Y,n)*w*.5f,v=Y*h*.5f; // Panel half axes, m.
            c+=n*relief;
            Quad(m,c-u-v,c+u-v,c+u+v,c-u+v);
        }

        // m is panel key, c is wall centre and n is outward normal.
        // w,h are dimensions and depth is projection, m.
        void SolidPanel(string m,V c,V n,float w,float h,float depth)
        {
            V u=V.Cross(Y,n); // Panel width direction.
            Slab(m,c+n*(depth*.5f-.004f),u*w*.5f,Y*h*.5f,n*(depth*.5f+.004f));
        }

        // c is window centre, n is outward normal and w,h are opening dimensions, m.
        // lit,broken,detailed select illumination, repair and full joinery.
        void Window(V c,V n,float w,float h,bool lit,bool broken,bool detailed)
        {
            V u=V.Cross(Y,n); // Horizontal frame axis.
            if(residential)
            {
                SolidPanel(Lime,c,n,w+.17f,h+.17f,.031f);
                V front=c+n*.034f; // Glazing front plane, m.
                float bar=.056f; // Glazing bar width, m.
                float half=(w-bar)*.5f; // Individual pane width, m.
                for(int s=-1;s<=1;s+=2) // s is a pane side sign.
                {
                    V p=front+u*s*(half+bar)*.5f; // Pane centre, m.
                    if(pivot.X>73)
                    {
                        float lower=h*.64f-.025f; // Lower pane height, m.
                        float upper=h*.36f-.025f; // Upper pane height, m.
                        Panel(lit?Lamp:Glass,p-Y*(h-lower)*.5f,n,half,lower);
                        Panel(lit?Lamp:Glass,p+Y*(h-upper)*.5f,n,half,upper);
                    }
                    else Panel(lit?Lamp:Glass,p,n,half,h);
                }
                return;
            }

            float depth=detailed?.145f:.086f; // Reveal depth, m.
            float trim=detailed?.095f:.083f; // Frame width, m.
            V baseP=c+n*.042f,frontP=c+n*depth; // Glazing and trim planes, m.
            V rear=c-n*.008f; // Embedded outside frame plane, m.
            V[] inner={
                -u*w*.5f-Y*h*.5f,u*w*.5f-Y*h*.5f,
                u*w*.5f+Y*h*.5f,-u*w*.5f+Y*h*.5f
            }; // Inner corners in outward winding, m.
            V[] outer={
                -u*(w*.5f+trim)-Y*(h*.5f+trim),
                 u*(w*.5f+trim)-Y*(h*.5f+trim),
                 u*(w*.5f+trim)+Y*(h*.5f+trim),
                -u*(w*.5f+trim)+Y*(h*.5f+trim)
            }; // Outer frame corners in outward winding, m.
            Quad(broken?Tar:lit?Lamp:Glass,baseP+inner[0],baseP+inner[1],
                baseP+inner[2],baseP+inner[3]);
            for(int i=0;i<4;i++) // i is a continuous frame edge index.
            {
                int k=(i+1)%4; // Following frame corner.
                V a=inner[i],b=inner[k]; // Inner edge displacements, m.
                V d=outer[i],e=outer[k]; // Outer edge displacements, m.
                Quad(Lime,frontP+d,frontP+e,frontP+b,frontP+a);
                Quad(Stone,baseP+a,frontP+a,frontP+b,baseP+b);
                Quad(Lime,rear+d,rear+e,frontP+e,frontP+d);
            }
            Quad(Lime,rear+outer[3],rear+outer[2],rear+outer[1],rear+outer[0]);
            Slab(Lime,frontP-n*.019f,u*.029f,Y*h*.5f,n*.023f);
            if(detailed||h>1.5f)
                Slab(Lime,frontP+Y*h*.14f-n*.017f,u*w*.5f,Y*.028f,n*.023f);
            if(detailed)
            {
                Slab(Lime,frontP-Y*(h*.5f+.09f),u*(w*.5f+.19f),Y*.055f,n*.119f);
                Slab(Lime,frontP+Y*(h*.5f+.12f),u*(w*.5f+.17f),Y*.051f,n*.09f);
            }
            if(broken)
            {
                for(int k=0;k<2;k++) // k is a repair board index.
                {
                    V p=frontP+n*(.042f+k*.027f)+Y*(k-.5f)*.34f; // Repair centre, m.
                    Bar(Wood,p-u*w*.59f-Y*.12f,p+u*w*.59f+Y*.12f,.14f,.047f);
                }
            }
        }

        // c is door foot, n is outward direction and w,h are dimensions, m.
        // rail selects an industrial sliding door.
        void Door(V c,V n,float w,float h,bool rail)
        {
            V u=V.Cross(Y,n); // Door width direction.
            V p=c+Y*h*.5f; // Door centre, m.
            SolidPanel(Tar,p,n,w+.19f,h+.13f,.041f);
            SolidPanel(rail?Wood:Green,p,n,w,h,.067f);
            if(rail)
            {
                Bar(Iron,c+Y*(h+.22f)-u*w*.75f+n*.14f,
                    c+Y*(h+.22f)+u*w*.92f+n*.14f,.15f,.12f);
                for(int s=-1;s<=1;s+=2) // s is a hanger side sign.
                {
                    V q=c+u*s*w*.34f+n*.117f; // Hanger origin, m.
                    Bar(Iron,q+Y*(h-.24f),q+Y*(h+.23f),.085f);
                }
                Bar(Wood,c-u*w*.46f+Y*.26f+n*.1f,
                    c+u*w*.46f+Y*(h-.26f)+n*.1f,.14f,.075f);
            }
            else
            {
                Panel(Glass,c+Y*h*.73f,n,w*.64f,h*.29f,.082f);
                Panel(Lime,c+Y*h*.73f,n,.047f,h*.29f,.091f);
            }
            SolidPanel(Iron,c+u*w*.33f+Y*1.02f,n,.21f,.06f,.13f);
        }

        // front,back are end eastings, n is northing, floor,eave,rise,span are m.
        // wall,roof are keys, key is variation index and works selects industrial detail.
        void Building(float front,float back,float n,float floor,float eave,float rise,
                      float span,string wall,string roof,int key,bool works)
        {
            float length=front-back,half=span*.5f; // Plan dimensions, m.
            float height=eave-floor; // Wall height, m.
            float ridge=eave+rise; // Ridge elevation, m.
            bool salt=key==0,plant=key==1; // Front building identity flags.
            float mid=(front+back)*.5f; // Centre easting, m.
            V centre=A(mid,floor+height*.5f,n); // Wall volume centre, m.
            if(salt)
            {
                const float division=4.31f; // Boarding direction change elevation, m.
                Box(Red,A(mid,(floor+division)*.5f,n),length,division-floor,span);
                clapboard=true;
                Box(Red,A(mid,(division+eave)*.5f,n),length,eave-division,span);
            }
            else Box(wall,centre,length,height,span);
            Tri(wall,A(front,eave,n-half),A(front,ridge,n),A(front,eave,n+half));
            Tri(wall,A(back,eave,n+half),A(back,ridge,n),A(back,eave,n-half));
            clapboard=false;
            if(works)
            {
                Box(Stone,A(mid,floor-.33f,n),length+.04f,.66f,span+.04f);
                if(!salt&&!plant)Box(Stone,A(mid,(floor-1)*.5f,n),length,floor+1,span);
            }
            for(int s=-1;s<=1;s+=2) // s is a roof side sign.
            {
                V edge=A(front,eave,n+s*half); // Front eave, m.
                V top=A(front,ridge,n); // Front ridge, m.
                V slope=Unit(edge-top,Z); // Roof fall direction.
                V normal=Unit(V.Cross(slope,X)*s,Y); // Upper roof normal.
                float run=V.Distance(top,edge); // Roof slope length, m.
                float over=works?.24f:.17f; // Roof projection, m.
                V centreRoof=(top+edge)*.5f-X*length*.5f+
                             slope*over*.5f+normal*.065f; // Sheet centre, m.
                Slab(roof,centreRoof,X*(length*.5f+over),normal*.075f,
                     slope*(run*.5f+over*.5f));
                Bar(Lime,top+X*(over+.012f)+normal*.08f,
                    edge+X*(over+.012f)+slope*over+normal*.08f,
                    works?.17f:.12f,works?.22f:.15f);
                V gutter=edge+slope*(over+.025f)-Y*.045f; // Gutter centreline, m.
                Bar(Iron,gutter+X*over,gutter-X*(length+over),
                    works?.17f:.11f,works?.16f:.095f);
                if(works)
                {
                    int sheets=(int)Ceiling(length/1.16f); // Roof sheet count.
                    for(int i=0;i<=sheets;i++) // i is a sheet seam index.
                    {
                        float x=Mix(back,front,i/(float)sheets); // Seam easting, m.
                        float loss=.034f*H(key*37+i,s+17); // Edge loss, m.
                        V a=A(x,ridge,n)+normal*.144f; // Ridge seam endpoint, m.
                        V b=A(x,eave,n+s*half)+slope*(over-loss)+normal*.144f; // Eave endpoint, m.
                        Bar(i%11==0?Rust:Iron,a,b,.032f,.024f);
                    }
                    for(int j=0;j<2;j++) // j is a downpipe index.
                    {
                        float x=j==0?back+.43f:front-.47f; // Downpipe easting, m.
                        V a=A(x,eave-.08f,n+s*(half+.19f)); // Pipe head, m.
                        V b=A(x,floor+.23f,n+s*(half+.115f)); // Pipe foot, m.
                        Bar(Iron,a,b,.125f);
                        Bar(Rust,b,b+Z*s*.29f-Y*.14f,.135f);
                        for(int k=0;k<3;k++) // k is a collar index.
                            Box(Tar,V.Lerp(a,b,.17f+.32f*k),.19f,.065f,.17f);
                    }
                    int bays=Math.Max(2,(int)(length/3.6f)); // Long-wall opening count.
                    for(int i=0;i<bays;i++) // i is a side window index.
                    {
                        float x=Mix(back+1.85f,front-1.85f,i/(float)(bays-1)); // Bay easting, m.
                        bool damaged=(key*17+i*7+s+61)%23==0; // Repair flag.
                        Window(A(x,eave-1.88f,n+s*half),Z*s,1.48f,1.46f,
                            (i+key+s+8)%13==0,damaged,false);
                    }
                    for(int i=0;i<5;i++) // i is a replacement panel index.
                    {
                        float x=Mix(back+1.4f,front-1.4f,H(key*31+i,s+201)); // Patch easting, m.
                        float w=.37f+.86f*H(key+i,82); // Patch width, m.
                        float h=.6f+1.46f*H(key+i,97); // Patch height, m.
                        float y=floor+.42f+h*.5f+H(key+i,62)*.74f; // Patch elevation, m.
                        SolidPanel(salt?Red:i%2==0?Blue:Rust,
                            A(x,y,n+s*half),Z*s,w,h,.021f);
                    }
                }
                else
                {
                    int bays=length>17?5:2; // Residential side window count.
                    for(int i=0;i<bays;i++) // i is a residential bay index.
                    {
                        float x=Mix(back+2.2f,front-2.2f,i/(float)(bays-1)); // Bay easting, m.
                        Window(A(x,floor+1.88f,n+s*half),Z*s,1.07f,1.19f,false,false,false);
                        if(height>5.6f)
                            Window(A(x,eave-1.26f,n+s*half),Z*s,1.07f,1.12f,false,false,false);
                    }
                }
            }

            Bar(Iron,A(back-.19f,ridge+.13f,n),A(front+.19f,ridge+.13f,n),
                works?.19f:.13f);
            if(works)
            {
                for(int s=-1;s<=1;s+=2) // s is a front corner side sign.
                    Box(Lime,A(front+.026f,(floor+eave)*.5f,n+s*(half-.055f)),
                        .105f,height,.14f);
                if(salt)
                {
                    for(int i=-1;i<=1;i++) // i is a salting shed window column.
                    {
                        float z=n+i*3.78f; // Window northing, m.
                        Window(A(front,6.42f,z),X,1.42f,1.61f,i==1,false,true);
                        Window(A(front,2.99f,z),X,1.42f,1.55f,false,false,true);
                    }
                    Window(A(front,10.04f,n),X,1.31f,1.46f,false,false,true);
                    for(int i=0;i<11;i++) // i is a lower repair strip index.
                    {
                        float z=n-half+.34f+i*1.17f; // Strip northing, m.
                        float h=.24f+H(i,87)*.49f; // Paint loss length, m.
                        SolidPanel(i%4==0?Wood:Red,A(front,1.12f+h*.5f,z),X,.084f,h,.034f);
                    }
                    for(int i=0;i<37;i++) // i is an upright board joint index.
                    {
                        float z=n-half+.22f+i*.349f; // Joint northing, m.
                        if(Abs(z-n)<.86f||Abs(Abs(z-n)-3.78f)<.88f)continue;
                        Box(Red,A(front+.009f,2.49f,z),.022f,3.59f,.033f);
                    }
                    clapboard=true;
                    Box(Red,A(front+.009f,4.325f,n),.026f,.078f,span-.13f);
                    clapboard=false;
                    Door(A(181.8f,floor,n-half),-Z,3.84f,3.19f,true);
                    Bar(Wood,A(back,4.36f,n-half-.082f),
                        A(front-.02f,4.36f,n-half-.082f),.14f,.16f);
                }
                else if(plant)
                {
                    Window(A(front,7.96f,302.73f),X,1.48f,1.55f,false,false,true);
                    Window(A(front,7.96f,311.17f),X,1.48f,1.55f,true,false,true);
                    Window(A(front,10.78f,308.25f),X,1.06f,1.17f,false,false,true);
                    SolidPanel(Tar,A(front,2.53f,306),X,4.74f,3.74f,.012f);
                }
                else
                {
                    Window(A(front,eave-1.69f,n-half*.55f),X,1.38f,1.54f,
                        key%3==1,false,true);
                    Window(A(front,eave-1.69f,n+half*.55f),X,1.38f,1.54f,
                        false,key==4,true);
                    if(rise>2.7f)
                        Window(A(front,eave+rise*.39f,n),X,1.17f,1.21f,false,false,false);
                    Door(A(front,floor,n),X,Min(3.1f,span*.34f),Min(3.42f,height-.45f),true);
                }
            }
            else
            {
                float dx=half*.55f; // Residential window offset, m.
                Window(A(front,floor+1.86f,n-dx),X,1.19f,1.31f,key%17==0,false,false);
                Window(A(front,floor+1.86f,n+dx),X,1.19f,1.31f,key%19==0,false,false);
                Window(A(front,eave+rise*.33f,n),X,.91f,1.13f,false,false,false);
                if(height>5)
                {
                    Window(A(front,eave-1.21f,n-dx),X,1.12f,1.21f,false,false,false);
                    Window(A(front,eave-1.21f,n+dx),X,1.12f,1.21f,false,false,false);
                }
                Door(A(front,floor,n),X,1.03f,2.21f,false);
                Box(Stone,A(front+.62f,floor-.19f,n),1.31f,.38f,1.87f);
                Box(roof,A(front+.58f,floor+2.45f,n),1.38f,.15f,1.87f);
                for(int s=-1;s<=1;s+=2) // s is a porch post side.
                    Box(Lime,A(front+1.12f,floor+1.15f,n+s*.76f),.095f,2.34f,.095f);
                Box(Brick,A(back+2.13f,ridge-.05f,n-.85f),.69f,2.38f,.71f);
                Box(Iron,A(back+2.13f,ridge+1.14f,n-.85f),.83f,.13f,.85f);
                if(rise>3.15f&&key%3!=0)
                {
                    float x=mid+.51f; // Dormer easting, m.
                    float z=n-half*.65f; // Dormer northing, m.
                    float h=eave+rise*.51f; // Dormer roof spring elevation, m.
                    Box(wall,A(x,h-.54f,z+.46f),2.03f,1.38f,1.28f);
                    Window(A(x,h-.42f,z-.18f),-Z,1.03f,.91f,false,false,false);
                    Bar(roof,A(x-1.14f,h+.15f,z+.44f),
                        A(x+1.14f,h+.15f,z+.44f),1.61f,.15f);
                }
                if(key%5==2)
                {
                    float z=n+half+.84f; // Lean-to northing, m.
                    Box(wall,A(back+2.53f,floor+1.19f,z),4.63f,2.38f,1.78f);
                    Slab(roof,A(back+2.53f,floor+2.53f,z),X*2.44f,
                        A(0,.084f,.021f),A(0,-.27f,1.03f));
                    SolidPanel(Wood,A(back+4.85f,floor+1.02f,z),X,.93f,2.04f,.02f);
                }
            }
        }

        void Chimney()
        {
            V c=A(154,0,315); // Kiln stack axis, m.
            const int sides=32; // Shaft radial segment count.
            for(int j=0;j<9;j++) // j is a construction section index.
            {
                float a=Mix(.65f,35.42f,j/9f),b=Mix(.65f,35.42f,(j+1)/9f); // Limits, m.
                float r=Mix(2.35f,1.35f,j/9f),t=Mix(2.35f,1.35f,(j+1)/9f); // Radii, m.
                Spin(Brick,c+Y*a,r,t,b-a,sides,false);
            }
            Spin(Tar,c+Y*35.4f,1.55f,1.57f,.6f,sides);
            Spin(Brick,c+Y*.65f,2.35f,2.34f,.42f,sides);
            for(int i=0;i<10;i++) // i is a binding hoop index.
            {
                float h=2.3f+i*3.43f; // Hoop elevation, m.
                float r=2.35f-(h-.65f)/34.77f+.046f; // Hoop radius, m.
                Spin(Iron,c+Y*h,r,r,.117f,sides,false);
            }
            for(int i=0;i<2;i++) // i is a navigation band index.
            {
                float h=29.2f+i*4; // Band centre elevation, m.
                float r=2.35f-(h-.55f-.65f)/34.77f+.061f; // Band radius, m.
                Spin(Lime,c+Y*(h-.55f),r,r-1.1f/34.77f,1.1f,sides,false);
            }
            for(int s=-1;s<=1;s+=2) // s is the ladder stile side.
                Bar(Iron,A(156.48f,1.21f,315+s*.31f),
                    A(155.56f,35.92f,315+s*.31f),.055f);
            for(int j=0;j<88;j++) // j is a ladder rung index.
            {
                float h=1.38f+.392f*j; // Rung elevation, m.
                float x=156.48f-(h-1.21f)*.92f/34.71f; // Rung easting, m.
                Box(Iron,A(x,h,315),.055f,.048f,.68f);
            }
            for(int i=0;i<6;i++) // i is a ladder tie index.
            {
                float h=3+5.7f*i; // Tie elevation, m.
                float x=156.48f-(h-1.21f)*.92f/34.71f; // Tie easting, m.
                Box(Iron,A(x-.084f,h,315),.25f,.09f,.88f);
            }
        }

        void Conveyor()
        {
            V feed=A(185,7.2f,306),outlet=A(198,3.35f,306); // Fixed endpoints, m.
            V d=Unit(outlet-feed,X); // Conveyor axis.
            V normal=Unit(V.Cross(Z,d),Y); // Upper normal.
            V mid=(feed+outlet)*.5f; // Centre, m.
            Slab(Blue,mid,(outlet-feed)*.5f,Z*1.025f,normal*.63f);
            for(int i=0;i<8;i++) // i is an enclosure joint index.
            {
                V p=V.Lerp(feed,outlet,i/7f); // Joint centre, m.
                Slab(Iron,p,d*.045f,Z*1.069f,normal*.662f);
            }
            Slab(Stone,mid+normal*.654f,(outlet-feed)*.5f,Z*1.05f,normal*.03f);
            Box(Iron,A(198,3.02f,306),1.47f,1.54f,1.57f);
            Box(Tar,A(198,2.265f,306),1.25f,.07f,1.36f);
        }

        void Works()
        {
            // Each building specifies front, back, northing, floor, eave, rise and span in m.
            Building(190,159,291,.65f,8.15f,4.6f,13,Red,Roof,0,true);
            Building(186,160,307,.65f,9.65f,3,15,Blue,Roof,1,true);
            Building(139,118,275,2.6f,8.6f,3,14,Gold,Roof,2,true);
            Building(139,102,312,2.6f,12.1f,4,17,Blue,Iron,3,true);
            Building(146,111,337,2.6f,9.6f,3,19,Blue,Roof,4,true);
            Building(121,102,232,2.6f,7.8f,3.3f,12,Green,Roof,5,true);
            Building(151,129,223,2.6f,7.1f,2.2f,11,Blue,Roof,6,true);
            Building(128,118,366,2.6f,6.6f,2.2f,8,Red,Roof,7,true);
            Chimney();
            Conveyor();
            for(int i=0;i<3;i++) // i is a plant extractor index.
            {
                float x=162+9.2f*i; // Extractor easting, m.
                Spin(Iron,A(x,11.3f,307),.37f,.37f,2.4f,12);
                Spin(Tar,A(x,13.7f,307),.73f,.27f,.41f,12);
                Spin(Rust,A(x,13.46f,307),.41f,.41f,.08f,12,false);
            }
            for(int i=0;i<3;i++) // i is a storage tank index.
            {
                float z=328+9*i; // Tank northing, m.
                V c=A(152,2.6f,z); // Tank centre, m.
                Spin(Stone,c-Y*2.2f,3.59f,3.59f,2.2f,16);
                Spin(Iron,c,3.42f,3.42f,6,20);
                Spin(Blue,c+Y*6,3.48f,.71f,.73f,20);
                Spin(Tar,c+Y*6.73f,.71f,.71f,.27f,12);
                for(int k=0;k<3;k++) // k is a tank hoop index.
                    Spin(Rust,c+Y*(.4f+2.59f*k),3.456f,3.456f,.081f,20,false);
            }
            Box(Stone,A(148.5f,1.51f,299),13,1.97f,4.29f);
            Bar(Stone,A(153,2.54f,299),A(166.8f,.69f,299),3.61f,.19f);
        }

        // row is street index and z is chart northing, m.
        static float Road(int row,float z)=>
            20+19.2f*row+4.2f*Sin(z*.029f+.83f*row)+
            2.6f*Sin(z*.013f+row*.21f);

        // a,b are road centreline points and width is carriageway width, m.
        void Street(V a,V b,float width)
        {
            float length=V.Distance(a,b); // Plan length, m.
            int steps=Math.Max(1,(int)Ceiling(length/3.8f)); // Terrain interval count.
            V side=Unit(V.Cross(Y,b-a),X)*width*.5f; // Half-width vector, m.
            for(int i=0;i<steps;i++) // i is a roadway interval index.
            {
                V p=V.Lerp(a,b,i/(float)steps),q=V.Lerp(a,b,(i+1f)/steps); // Centres, m.
                V l=p-side,r=p+side,u=q+side,v=q-side; // Roadway corners, m.
                l.Y=TownHeight(l)+.13f;
                r.Y=TownHeight(r)+.13f;
                u.Y=TownHeight(u)+.13f;
                v.Y=TownHeight(v)+.13f;
                if(V.Cross(r-l,u-l).Y>0)Quad(Talus,l,r,u,v);
                else Quad(Talus,l,v,u,r);
                for(int s=-1;s<=1;s+=2) // s is a verge side sign.
                {
                    V f=s<0?l:r,g=s<0?v:u; // Inner verge positions, m.
                    V d=Unit(side,X)*s; // Verge outward direction.
                    V h=f+d*(.17f+.16f*Noise(f.X/3,f.Z/3)); // Verge start, m.
                    V k=g+d*(.17f+.16f*Noise(g.X/3,g.Z/3)); // Verge end, m.
                    h.Y=TownHeight(h)+.045f;
                    k.Y=TownHeight(k)+.045f;
                    if(V.Cross(g-f,k-f).Y>0)Quad(Ash,f,g,k,h);
                    else Quad(Ash,f,h,k,g);
                }
            }
        }

        // front,back are end eastings, z is northing, w is span and floor is elevation, m.
        void Foundation(float front,float back,float z,float w,float floor)
        {
            V[] p={A(front,0,z-w*.5f),A(back,0,z-w*.5f),
                   A(back,0,z+w*.5f),A(front,0,z+w*.5f)}; // Plan corners, m.
            for(int i=0;i<4;i++) // i is a foundation corner index.
                p[i].Y=TownHeight(Place(p[i]))-1.51f;
            for(int i=0;i<4;i++) // i is a retaining-face index.
            {
                int k=(i+1)%4; // Following plan corner.
                V a=p[i],b=p[k]; // Embedded corners, m.
                V c=A(b.X,floor,b.Z),d=A(a.X,floor,a.Z); // Upper corners, m.
                Quad(Stone,a,b,c,d);
            }
            Quad(Stone,A(front,floor,z-w*.5f),A(back,floor,z-w*.5f),
                A(back,floor,z+w*.5f),A(front,floor,z+w*.5f));
        }

        // centre is house centre, length,w,h,rise are building dimensions, m.
        // paint,roof are keys, seed is variation index and turn selects ridge direction.
        void House(V centre,float length,float w,float h,float rise,
                   string paint,string roof,int seed,bool turn)
        {
            pivot=centre;
            turned=turn;
            residential=true;
            float front=centre.X+length*.5f,back=centre.X-length*.5f; // Local end eastings, m.
            float floor=0; // Supported floor elevation, m.
            for(int s=-1;s<=1;s+=2) // s is a building end sign.
            for(int t=-1;t<=1;t+=2) // t is a wall side sign.
            {
                V a=Place(centre+X*s*length*.5f+Z*t*w*.5f); // Plan corner, m.
                floor=Max(floor,TownHeight(a)+.29f);
            }
            Foundation(front,back,centre.Z,w,floor);
            Building(front,back,centre.Z,floor,floor+h,rise,w,paint,roof,seed+100,false);
            turned=false;
            residential=false;
            if(centre.X>72&&H(seed,691)>.57f)
                fenceSites.Add(centre+X*((turn?w:length)*.5f+1.65f)+Z*1.28f);
        }

        void Town()
        {
            V[] land=Chart(0); // Mainland polygon, chart m.
            string[] colours={White,Lime,Blue,White,Green,Lime,White,Blue,White,Green};
            // colours contains residential siding keys.
            int strong=0; // Saturated house colour count.
            for(int j=0;j<5;j++) // j is a hillside street index.
            {
                V previous=default; // Previous cable attachment, m.
                for(int k=0;k<12;k++) // k is a road section index.
                {
                    float z=186+17.6f*k; // Street northing, m.
                    V a=A(Road(j,z),0,z),b=A(Road(j,z+17.6f),0,z+17.6f); // Endpoints, m.
                    if(BellWater.Gap(a,land)<-3&&BellWater.Gap(b,land)<-3)
                        Street(a,b,3.68f);
                    if(k%2!=0)continue;
                    V p=a+X*2.13f; // Pole seat, m.
                    if(BellWater.Gap(p,land)>-5)continue;
                    p.Y=TownHeight(p);
                    V q=p+Y*(5.97f+.67f*H(j,k)); // Crossarm centre, m.
                    Bar(Wood,p-Y*.27f,q,.16f);
                    Bar(Wood,q-X*.8f,q+X*.8f,.105f);
                    if(previous!=default)
                    {
                        V sag=(previous+q)*.5f-Y*.57f; // Cable sag point, m.
                        Bar(Tar,previous,sag,.026f);
                        Bar(Tar,sag,q,.026f);
                    }
                    previous=q;
                }
                for(int k=0;k<13;k++) // k is a property index.
                {
                    int seed=43*j+k+1; // Property variation index.
                    bool hall=(j==1&&k==3)||(j==3&&k==9); // Civic hall flag.
                    if((j==1&&k==4)||(j==3&&k==10))continue;
                    if(!hall&&H(seed,13)<.17f)continue;
                    float z=190+16.07f*k+3.6f*Sin(.91f*j)+
                            3.4f*(H(seed,19)-.5f)+(hall?6:0); // Property northing, m.
                    bool turn=hall||H(seed,22)<.34f; // Ridge orientation flag.
                    float length=hall?22:9.05f+2.62f*H(seed,31); // House length, m.
                    float w=hall?12:6.92f+2.14f*H(seed,37); // House span, m.
                    float e=Road(j,z)-8.14f+2.7f*(H(seed,39)-.5f); // House easting, m.
                    V centre=A(e,0,z); // Property centre, m.
                    float halfX=(turn?w:length)*.5f; // Chart east half-width, m.
                    float halfZ=(turn?length:w)*.5f; // Chart north half-width, m.
                    if(e-halfX<.31f)continue;
                    if(BellWater.Gap(centre+X*(halfX+1.6f)+Z*halfZ,land)>-3||
                       BellWater.Gap(centre+X*(halfX+1.6f)-Z*halfZ,land)>-3)continue;
                    float h=hall?6.8f:3.31f+3.79f*H(seed,43); // Wall height, m.
                    float pitch=hall?3.2f:1.99f+2.07f*H(seed,53); // Roof rise, m.
                    string paint=colours[(int)(H(seed,61)*colours.Length)]; // Wall finish.
                    if(!hall&&strong<6&&H(seed,63)>.81f)
                    {
                        paint=strong%3==0?Gold:Rust;
                        strong++;
                    }
                    if(hall)paint=Lime;
                    string roof=H(seed,67)<.29f?Rust:Roof; // Roof finish.
                    House(centre,length,w,h,pitch,paint,roof,seed,turn);
                    if(H(seed,71)>.48f)
                    {
                        V a=centre+X*(halfX+1.2f)-Z*(halfZ+.86f); // Boundary wall start, m.
                        V b=centre-X*halfX-Z*(halfZ+.86f); // Boundary wall end, m.
                        a.Y=TownHeight(a)+.25f;
                        b.Y=TownHeight(b)+.25f;
                        Bar(Stone,a,b,.32f,.59f);
                    }
                }
            }
            Street(A(3,0,251),A(111,0,255),4.1f);
            Street(A(4,0,354),A(111,0,359),4.1f);
            Street(A(111,0,191),A(111,0,270),4.2f);
            Street(A(107,0,279),A(107,0,353),4.2f);
        }

        // p is fence origin, m. seed is a property variation index.
        void Fence(V p,int seed)
        {
            const int boards=14; // Picket count.
            float length=3.12f; // Fence frontage, m.
            V q=p+Z*length; // Fence end, m.
            p.Y=TownHeight(p);
            q.Y=TownHeight(q);
            Bar(Wood,p+Y*.29f,q+Y*.29f,.063f,.083f);
            Bar(Wood,p+Y*.72f,q+Y*.72f,.063f,.083f);
            for(int i=0;i<boards;i++) // i is a picket index.
            {
                V a=V.Lerp(p,q,i/(boards-1f)); // Picket foot, m.
                float h=.91f+.11f*H(i,seed+697); // Picket height, m.
                Box(i%7==0?Wood:Lime,a+X*.045f+Y*h*.5f,.055f,h,.11f);
            }
        }

        // x is outer face easting and z0,z1 are apron northings, m.
        void QuayFront(float x,float z0,float z1)
        {
            const int bays=9; // Main sea-facing pile bay count.
            float width=(z1-z0)/bays; // Nominal pile spacing, m.
            Box(Tar,A(x-.72f,-2.76f,(z0+z1)*.5f),.17f,6.43f,z1-z0);
            Box(Wet,A(x-.54f,-.15f,(z0+z1)*.5f),.15f,.68f,z1-z0);
            for(int i=0;i<=bays;i++) // i is a front pile index.
            {
                float z=Mix(z0+.23f,z1-.23f,i/(float)bays); // Pile northing, m.
                float r=.178f+.037f*H(i,857); // Pile radius, m.
                float e=x-.249f-.043f*H(i,859); // Pile easting, m.
                Spin(Wood,A(e,Bottom,z),r,r*.93f,6.55f,9,false);
                Spin(Wet,A(e,-.61f,z),r+.014f,r+.012f,.83f,9,false);
                Spin(Tar,A(e,.21f,z),r+.021f,r+.021f,.11f,9,false);
                if(i==bays)continue;
                float next=Mix(z0+.23f,z1-.23f,(i+1f)/bays); // Next pile northing, m.
                float mid=(z+next)*.5f; // Bay centre northing, m.
                float drop=.035f+.104f*H(i,861); // Edge loss, m.
                float bottom=.39f+drop; // Concrete lower edge, m.
                Box(Stone,A(x-.34f,(.65f+bottom)*.5f,mid),
                    .62f,.65f-bottom,next-z-.021f);
                Box(Wood,A(x-.21f,.316f,mid),.25f,.17f,next-z-.045f);
                Bar(Wood,A(x-.35f,-1.84f,z),A(x-.35f,.34f,next),.17f,.19f);
                Bar(Wood,A(x-.29f,.32f,z),A(x-.29f,-1.7f,next),.13f,.16f);
                Panel(Wet,A(x-.071f,.112f,mid),X,width*.81f,.23f);
                float rust=.11f+.21f*H(i,871); // Oxide run length, m.
                Panel(Rust,A(x-.019f,.55f-rust*.5f,z+.37f),X,.063f,rust);
                if(i==2||i==7)
                    Panel(Iron,A(x-.018f,.531f,mid-.32f),X,1.54f,.181f);
            }
        }

        // x0,x1 are quay east limits, z0,z1 are north limits, m.
        // main selects the working apron.
        void Quay(float x0,float x1,float z0,float z1,bool main)
        {
            float end=main?x1-.79f:x1; // Structural deck end, m.
            float mid=(x0+end)*.5f,span=z1-z0; // Plan centre and span, m.
            float length=end-x0; // Deck length, m.
            Box(Stone,A(mid,.4325f,(z0+z1)*.5f),length,.435f,span);
            Box(Tar,A(mid,.096f,(z0+z1)*.5f),length-.04f,.28f,span-.08f);
            if(main)
            {
                Box(Stone,A(x1-.48f,.5925f,(z0+z1)*.5f),.72f,.115f,span);
                QuayFront(x1,z0,z1);
                for(int i=0;i<5;i++) // i is a slab joint row index.
                {
                    Box(Tar,A(188.2f+i*5,.65f,(z0+z1)*.5f),.045f,.02f,span); // Joints across the yard.
                    Box(Tar,A(198.2f,.65f,z0+(i+1)*span/6),20,.02f,.045f); // Joints along it.
                }
            }
            int bays=(int)Ceiling(length/3.85f); // Side pile bay count.
            for(int s=-1;s<=1;s+=2) // s is a quay side sign.
            {
                float z=s<0?z0:z1; // Outer edge northing, m.
                float face=z+s*.026f; // Timber face northing, m.
                Bar(Wood,A(x0,.32f,face),A(end,.32f,face),.27f,.32f);
                Bar(Wet,A(x0,-.28f,face),A(end,-.28f,face),.25f,.24f);
                for(int i=0;i<=bays;i++) // i is a side pile index.
                {
                    float x=Mix(x0+.27f,end-.32f,i/(float)bays); // Pile easting, m.
                    float r=.18f+.056f*H(i,s+93); // Pile radius, m.
                    V p=A(x,Bottom,face); // Embedded pile base, m.
                    Spin(Wood,p,r,r*.92f,6.57f,8,false);
                    Spin(Wet,A(x,-.62f,face),r+.012f,r+.009f,
                        .83f+.08f*H(i,s+51),8,false);
                    Spin(Tar,A(x,.24f,face),r+.014f,r+.014f,.114f,8,false);
                    if(i==bays)continue;
                    float next=Mix(x0+.27f,end-.32f,(i+1f)/bays); // Following easting, m.
                    float zBrace=face+s*.12f; // Brace northing, m.
                    Bar(Wood,A(x,-1.87f,zBrace),A(next,.42f,zBrace),.18f,.21f);
                    if((i+s+1)%3!=0)
                        Bar(Wood,A(x,.44f,zBrace+s*.059f),
                            A(next,-1.75f,zBrace+s*.059f),.15f,.19f);
                    float patch=(next-x)*(.42f+.33f*H(i,s+87)); // Repair length, m.
                    Panel(i%4==0?Iron:Stone,A((x+next)*.5f,.432f,face),
                        Z*s,patch,.27f,.147f);
                    if(!main&&i%3==1)
                    {
                        V c=A((x+next)*.5f,.14f,face+s*.24f); // Fender centre, m.
                        Hoop(Tar,c,X,Y,.42f,.103f,10);
                        Bar(Iron,c+Y*.41f,c+Y*.57f-Z*s*.14f,.04f);
                    }
                }
            }
            for(int i=0;i<3;i++) // i is a quay ladder index.
            {
                float x=Mix(x0+3,Min(end-3,main?186:183),.18f+.31f*i); // Ladder easting, m.
                float z=z1+.31f; // Ladder northing, m.
                for(int s=-1;s<=1;s+=2) // s is a ladder stile side sign.
                    Bar(Iron,A(x+s*.27f,-2.32f,z),A(x+s*.27f,.73f,z),.067f);
                for(int j=0;j<9;j++) // j is a rung index.
                    Bar(Iron,A(x-.27f,-2.16f+j*.33f,z),A(x+.27f,-2.16f+j*.33f,z),.052f);
            }
            if(!main)
            {
                Box(Stone,A(x1-.12f,-2.68f,(z0+z1)*.5f),.24f,6.5f,span);
                for(int i=0;i<7;i++) // i is a slip-end pile index.
                {
                    float z=Mix(z0+.24f,z1-.24f,i/6f); // End pile northing, m.
                    Spin(Wood,A(x1-.03f,Bottom,z),.21f,.19f,6.57f,8,false);
                    Spin(Wet,A(x1-.03f,-.71f,z),.23f,.22f,.92f,8,false);
                }
            }
        }

        void Stubs()
        {
            V[] land=Chart(0); // Mainland shore, chart m.
            for(int g=0;g<3;g++) // g is a remnant jetty group index.
            {
                int edge=g==0?10:g==1?11:12; // Original land edge index.
                V a=land[edge],b=land[edge+1]; // Shore endpoints, m.
                V d=Unit(b-a,Z); // Alongshore direction.
                V n=Unit(V.Cross(d,Y),X); // Seaward unit direction.
                for(int i=0;i<7;i++) // i is a broken timber stump index.
                {
                    float t=(g==0?.32f:g==1?.053f:.22f)+i*.027f; // Alongshore fraction.
                    V c=V.Lerp(a,b,t)+n*(.29f+.37f*H(g,i)); // Stump centre, m.
                    float h=.38f+.63f*H(i,g+917); // Stump elevation, m.
                    if(c.Z>282&&c.Z<351)continue;
                    Spin(Wood,c+Y*Bottom,.148f,.137f,h-Bottom,7);
                    Spin(Wet,c-Y*.53f,.16f,.15f,.76f,7,false);
                }
            }
        }

        // pair selects the double diamond topmark.
        void Buoy(bool pair)
        {
            // Hull rings use local elevation, lower radius, upper radius and height in m.
            Spin(Tar,A(0,-1.27f,0),.44f,1.12f,.84f,24);
            Spin(Wet,A(0,-.43f,0),1.12f,1.265f,.58f,28);
            Spin(Gold,A(0,.15f,0),1.265f,1.23f,.47f,28);
            Spin(Gold,A(0,.62f,0),1.23f,.94f,.22f,28);
            Spin(Rust,A(0,.121f,0),1.274f,1.274f,.061f,28,false);
            Spin(Iron,A(0,.81f,0),.94f,.94f,.078f,24);
            Spin(Gold,A(0,.87f,0),.78f,.76f,.066f,20);

            for(int i=0;i<12;i++) // i is a hull plate seam index.
            {
                V d=D(Tau*i/12); // Joint radial direction.
                Bar(Gold,d*1.268f+Y*.17f,d*1.236f+Y*.605f,.032f);
                for(int j=0;j<3;j++) // j is a rivet row index.
                {
                    float h=.21f+.165f*j; // Rivet elevation, m.
                    Box(Iron,d*(1.267f-.041f*j/2)+Y*h,.045f,.045f,.045f);
                }
            }
            for(int i=0;i<4;i++) // i is a lattice tower leg index.
            {
                V a=D(PI*.25f+Tau*i/4),b=D(PI*.25f+Tau*(i+1)/4); // Radial axes.
                V p=a*.74f+Y*.91f,q=a*.34f+Y*2.92f; // Leg endpoints, m.
                V r=b*.74f+Y*.91f,s=b*.34f+Y*2.92f; // Adjacent leg endpoints, m.
                Bar(Gold,p,q,.088f,.11f);
                Bar(Gold,q,s,.1f,.1f);
                Bar(Gold,V.Lerp(p,q,.41f),V.Lerp(r,s,.41f),.055f);
                Bar(Gold,p,V.Lerp(r,s,.41f),.048f);
                Bar(Gold,V.Lerp(p,q,.41f),s,.045f);
                Bar(Iron,a*.68f+Y*.89f,a*.79f+Y*1.01f,.12f);
            }
            // Bell suspension, body and clapper dimensions, m.
            Bar(Gold,A(-.34f,2.91f,0),A(.34f,2.91f,0),.1f);
            Bar(Iron,A(0,2.87f,0),A(0,2.51f,0),.066f);
            Spin(Iron,A(0,2.11f,0),.352f,.188f,.37f,16,false);
            Spin(Gold,A(0,2.05f,0),.379f,.352f,.065f,16,false);
            Spin(Tar,A(0,2.48f,0),.188f,.105f,.09f,12);
            Bar(Iron,A(0,2.41f,0),A(.058f,1.95f,0),.046f);
            Spin(Iron,A(.058f,1.91f,0),.087f,.087f,.11f,8);
            for(int s=-1;s<=1;s+=2) // s is a lifting eye side sign.
                Hoop(Iron,A(s*.86f,.85f,0),X,Y,.117f,.024f,8);

            if(pair)
            {
                Bar(Gold,A(0,2.89f,0),A(0,5.05f,0),.066f);
                for(int j=0;j<2;j++) // j is a diamond topmark index.
                {
                    float h=3.56f+1.02f*j; // Diamond centre elevation, m.
                    for(int i=0;i<2;i++) // i is an orthogonal mark plane index.
                    {
                        V u=i==0?X:Z; // Horizontal mark axis.
                        V c=Y*h; // Mark centre, m.
                        V a=c+Y*.49f,b=c+u*.44f,d=c-Y*.49f,e=c-u*.44f; // Mark corners, m.
                        Bar(Gold,a,b,.073f);
                        Bar(Gold,b,d,.073f);
                        Bar(Gold,d,e,.073f);
                        Bar(Gold,e,a,.073f);
                    }
                }
            }
            else
            {
                // Drum post and rolled rim elevations and radii, m.
                Bar(Gold,A(0,2.89f,0),A(0,3.41f,0),.078f);
                Spin(Gold,A(0,3.22f,0),.41f,.41f,.73f,16);
                Spin(Iron,A(0,3.21f,0),.426f,.426f,.046f,16,false);
                Spin(Gold,A(0,3.91f,0),.437f,.437f,.06f,16,false);
            }
        }

        void Tower()
        {
            V c=A(154,0,365); // Lighthouse chart axis, m.
            // Foundation, rendered shaft and gallery elevations, radii and heights, m.
            Spin(Ash,c+Y*1.7f,5,4.2f,1.8f,26);
            Spin(Stone,c+Y*3.41f,4.25f,4.14f,.18f,26);
            Spin(Lime,c+Y*3.5f,3.6f,2.91f,10.5f,32);
            Spin(Red,c+Y*14,2.91f,2.56f,5.1f,32);
            Spin(Lime,c+Y*19.1f,2.56f,2.15f,5.6f,32);
            Spin(Tar,c+Y*24.7f,2.16f,3.24f,.85f,32);
            Spin(Rust,c+Y*25.55f,3.28f,3.28f,.3f,32);
            Spin(Tar,c+Y*25.85f,1.95f,1.95f,1.1f,24);
            Spin(Lamp,c+Y*26.95f,1.9f,1.9f,2.1f,24);
            Spin(Rust,c+Y*29.05f,2.43f,.32f,1.37f,24);
            Spin(Tar,c+Y*30.42f,.13f,.13f,2.5f,10);
            for(int i=0;i<16;i++) // i is a gallery bay index.
            {
                V a=D(Tau*i/16),b=D(Tau*(i+1)/16); // Bay radial directions.
                V p=c+3.1f*a,q=c+3.1f*b; // Gallery post axes, m.
                Bar(Tar,p+Y*25.85f,p+Y*27,.074f);
                Bar(Tar,p+Y*26.42f,q+Y*26.42f,.046f);
                Bar(Tar,p+Y*27,q+Y*27,.074f);
                Bar(Iron,p+Y*26.42f,q+Y*26.42f,.046f);
                Bar(Tar,c+a*1.94f+Y*26.05f,c+a*1.94f+Y*29.13f,.117f);
                Bar(Iron,c+a*1.94f+Y*28.02f,c+b*1.94f+Y*28.02f,.066f);
                if((i&1)==0)
                    Bar(Iron,c+a*2.12f+Y*24.44f,c+a*3.14f+Y*25.54f,.137f);
            }
            for(int i=0;i<4;i++) // i is a stair window index.
            {
                float h=6+5*i; // Window elevation, m.
                float r=h<14?3.6f-(h-3.5f)*.69f/10.5f:
                        h<19.1f?2.91f-(h-14)*.35f/5.1f:
                        2.56f-(h-19.1f)*.41f/5.6f; // Local wall radius, m.
                V d=D(i%2==0?.09f:-.22f); // Window outward direction.
                Window(c+d*r+Y*h,d,.72f,1.28f,i==2,false,true);
            }
            V doorDir=D(-1.03f); // Entrance outward direction.
            Door(c+doorDir*3.59f+Y*3.5f,doorDir,1.21f,2.31f,false);
            for(int i=0;i<4;i++) // i is an entrance step index.
            {
                V p=c+doorDir*(3.86f+i*.31f)+Y*(3.38f-.22f*i); // Step centre, m.
                Slab(Stone,p,V.Cross(Y,doorDir)*.89f,Y*.125f,doorDir*.23f);
            }
            for(int i=0;i<9;i++) // i is a gallery rust run index.
            {
                float a=Tau*(i+.17f)/9; // Run azimuth, radians.
                V n=D(a); // Outward normal.
                float h=.32f+.81f*H(i,601); // Rust run length, m.
                V p=c+n*2.17f+Y*24.69f; // Run origin, m.
                Bar(Rust,p,p-Y*h+n*(h*.073f),.032f,.017f);
            }
            for(int i=0;i<5;i++) // i is a render fracture index.
            {
                float a=Tau*(i+.33f)/5; // Fracture azimuth, radians.
                float h=7.1f+5.5f*H(i,903); // Fracture elevation, m.
                V n=D(a),u=V.Cross(Y,n); // Radial and tangent axes.
                V p=c+n*(3.6f-(h-3.5f)*.69f/10.5f+.007f)+Y*h; // Origin, m.
                for(int j=0;j<4;j++) // j is a fracture segment index.
                {
                    V q=p-Y*.235f+n*.0154f+u*(H(i,j+601)-.5f)*.18f; // Segment end, m.
                    Bar(Stone,p,q,.014f);
                    p=q;
                }
            }
        }

        // group is a detail group index and allowance is its triangle allocation.
        void AddStones(int group,int allowance)
        {
            int candidates=0; // Eligible candidate count.
            for(int i=0;i<stones.Count;i++) // i is a candidate index.
                if(stones[i].Group==group)candidates++;
            if(candidates==0)return;
            int available=Math.Max(0,Math.Min(allowance,Limit-count)); // Remaining triangles.
            int wanted=Math.Min(candidates,available/16); // Conservative rock count.
            int balance=candidates/2; // Fractional selection accumulator.
            for(int i=0;i<stones.Count;i++) // i is a candidate index.
            {
                Site s=stones[i]; // Current rock candidate.
                if(s.Group!=group)continue;
                balance+=wanted;
                if(balance<candidates)continue;
                balance-=candidates;
                if(count+16<=Limit)Boulder(s);
            }
        }

        public BellArt()
        {
            Select(Pieces);
            Coast(0);
            Coast(1);
            Coast(2);
            Mountains();
            Teeth();
            Quay(130,213.05f,283,317,true); // Fits inside the detailed front, which shows up close and reaches the solid edge at E213.5.
            Quay(128,187,326,350,false);
            Stubs();
            Works();
            Town();

            Select(Lighthouse);
            Tower();
            for(int i=0;i<2;i++) // i is a floating navigation mark index.
            {
                Select(Buoys[i]);
                Buoy(i==1);
            }

            Select(Pieces);
            int free=Math.Max(0,Limit-count); // Optional detail allowance, triangles.
            int reserve=Math.Min(1152,free/30); // Garden fence reservation, triangles.
            int ends=Math.Min(1664,free/18); // Headland block reservation, triangles.
            AddStones(4,ends);
            int budget=Math.Max(0,Limit-count-reserve); // Remaining coastal triangles.
            AddStones(0,budget*16/100);
            AddStones(1,budget*45/100);
            AddStones(2,budget*22/100);
            AddStones(3,budget*17/100);

            for(int i=0;i<fenceSites.Count&&i<6;i++) // i is a garden fence index.
            {
                if(count+192>Limit)break;
                Fence(fenceSites[i],i+701);
            }

            stones.Clear();
            fenceSites.Clear();
            mainlandFoot.Clear();
            buckets.Clear();
        }

        // Colour is sRGB. Normal and Mask channels are linear.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, gloss, bytes.

            // x is a normalised channel value.
            static byte Byte(float x)=>(byte)(255*Sat(x)+.5f);

            // r,g,b are sRGB channel values, bytes.
            static V RGB(float r,float g,float b)=>A(r,g,b)/255;

            // t is a periodic phase, cycles.
            static float Line(float t)=>Abs(Fr(t+.5f)-.5f);

            // u,v are texture repeats and sx,sy are lattice periods per tile.
            static float Period(float u,float v,int sx,int sy)
            {
                float x=Fr(u)*sx,y=Fr(v)*sy; // Lattice coordinates, cells.
                int i=(int)x,j=(int)y; // Lower lattice indices.
                int k=(i+1)%sx,l=(j+1)%sy; // Wrapped neighbour indices.
                i%=sx;j%=sy;
                x=Fr(x);y=Fr(y);
                x=x*x*(3-2*x);
                y=y*y*(3-2*y);
                return Mix(Mix(H(i,j),H(k,j),x),Mix(H(i,l),H(k,l),x),y);
            }

            static class Detail
            {
                internal static readonly float[] Grain=new float[Size*Size]; // Grain fraction.
                internal static readonly float[] Fine=new float[Size*Size]; // Fine chip fraction.
                internal static readonly float[] Chip=new float[Size*Size]; // Flaking fraction.
                internal static readonly float[] Wear=new float[Size*Size]; // Weathering fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Runoff fraction.
                internal static readonly float[] Layer=new float[Size*Size]; // Bedding fraction.
                internal static readonly float[] Tuft=new float[Size*Size]; // Fine grass fraction.
                internal static readonly float[] Cushion=new float[Size*Size]; // Bent grass density.
                internal static readonly float[] Wind=new float[Size*Size]; // Dry grass density.
                internal static readonly float[] Blade=new float[Size*Size]; // Grass fibre fraction.
                internal static readonly float[] Crack=new float[Size*Size]; // Oblique crack coverage.
                internal static readonly float[] Joint=new float[Size*Size]; // Joint coverage.
                internal static readonly float[] Stain=new float[Size*Size]; // Long runoff fraction.
                internal static readonly float[] Split=new float[Size*Size]; // Broken lava fissures.

                static Detail()
                {
                    for(int j=0;j<Size;j++) // j is a texture row index.
                    for(int i=0;i<Size;i++) // i is a texture column index.
                    {
                        int q=j*Size+i; // Texel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float w=Period(u+.13f,v+.37f,17,19); // Primary warp fraction.
                        float z=Period(u+.61f,v+.04f,39,43); // Secondary warp fraction.
                        float a=u+.015f*(w-.5f)+.006f*(z-.5f); // Warped U, repeats.
                        float b=v+.018f*(z-.5f)+.009f*(w-.5f); // Warped V, repeats.
                        float fine=Period(a,b,157,149); // Fine mineral field.
                        float chip=Period(a+.17f,b+.07f,67,71); // Flaking field.
                        float wear=Period(a+.34f,b+.81f,29,31); // Weathering field.
                        float rain=Period(u+.003f*z,v,173,13); // Runoff field.
                        float split=Line(17*u+3*v+.35f*w+.16f*z+.052f*fine); // Oblique phase.
                        float bed=Line(13*v+.23f*w+.13f*wear+.04f*fine); // Bedding phase.
                        float body=Period(a+.008f*wear,b+.009f*chip,16,19); // Bent grass cells.
                        float small=Period(a+.011f*wear,b+.007f*w,21,23); // Small grass cells.
                        float cushion=S(.19f,.81f,.61f*body+.39f*small); // Bent tussock fraction.
                        float wind=Period(a+.27f+.008f*chip,b+.31f,22,24); // Dry tussock fraction.
                        float fissure=Line(5*u-3*v+.71f*w+.47f*wear+
                            .19f*z+.043f*fine); // Broken fissure phase.
                        float cross=Line(3*u+7*v+.63f*z+.39f*w+
                            .14f*chip); // Secondary fracture phase.
                        float fault=Period(u+.018f*wear,v+.013f*w,9,11); // Fracture displacement.
                        float breakage=Period(a+.54f,b+.17f,23,17); // Crack persistence.
                        float vein=Abs(fault-.49f+.075f*(chip-.5f)+
                            .029f*(fine-.5f)); // Irregular fracture contour distance.
                        float branch=(1-S(.004f,.024f,vein))*
                            S(.31f,.73f,breakage); // Nonlinear crack coverage.
                        Grain[q]=H(i+703,j+312);
                        Fine[q]=fine;
                        Chip[q]=chip;
                        Wear[q]=wear;
                        Rain[q]=rain;
                        Layer[q]=Period(a,b,43,193);
                        Tuft[q]=Period(a+.18f,b+.41f,37,39);
                        Cushion[q]=cushion;
                        Wind[q]=S(.21f,.79f,.72f*wind+.28f*small);
                        Blade[q]=Period(a+.002f*wear,b,337,111);
                        Crack[q]=(1-S(.012f,.062f,split))*S(.27f,.74f,wear);
                        Joint[q]=(1-S(.01f,.056f,bed))*S(.29f,.68f,chip);
                        Stain[q]=.57f*Period(u+.003f*w,v,119,7)+
                                 .43f*Period(u+.006f*z,v,47,11);
                        Split[q]=Max(branch,Max(
                            (1-S(.008f,.039f,fissure))*S(.32f,.68f,small),
                            (1-S(.005f,.026f,cross))*S(.46f,.76f,wear)));
                    }
                }
            }

            // q is texel index and dry selects wind grass.
            // Returns all grass, straw and soil contributions before local balancing.
            static float GrassSignal(int q,bool dry)
            {
                float cushion=dry?Detail.Wind[q]:Detail.Cushion[q]; // Tussock coverage.
                float tuft=Detail.Tuft[q],blade=Detail.Blade[q]; // Fine stems and fibres.
                float chip=Detail.Chip[q],fine=Detail.Fine[q]; // Small soil features.
                float g=Detail.Grain[q]; // Independent grain.
                float straw=S(.56f,.79f,.34f*blade+.25f*tuft+
                    .19f*chip+.12f*g+.1f*cushion); // Dead stem fraction.
                float soil=S(.66f,.86f,.4f*Detail.Wear[q]+
                    .34f*chip+.26f*fine); // Exposed soil fraction.
                return Sat(.5f+.53f*(cushion-.5f)+.43f*(tuft-.5f)+
                    .48f*(blade-.5f)+.32f*(g-.5f)+.25f*(fine-.5f)+
                    .17f*straw-.16f*soil);
            }

            // signal is bounded grass coverage. i,j are texel coordinates.
            // amplitude is maximum byte deviation. span is paired sample separation, pixels.
            // Each difference telescopes along a wrapped row or column.
            static int Balanced(float[] signal,int i,int j,int amplitude,int span)
            {
                int q=j*Size+i; // Current texel index.
                int x=j*Size+(i+span)%Size; // Paired horizontal texel index.
                int y=((j+span)%Size)*Size+i; // Paired vertical texel index.
                int a=(amplitude+1)/2,b=amplitude-a; // Directional byte amplitudes.
                int first=(int)(signal[q]*a+.5f)-(int)(signal[x]*a+.5f); // Horizontal contrast, bytes.
                int second=(int)(signal[q]*b+.5f)-(int)(signal[y]*b+.5f); // Vertical contrast, bytes.
                return first+second;
            }

            // dry selects wind grass. depth receives physical displacement in m.
            void GrassMap(bool dry,float[] depth)
            {
                float[] signal=new float[Size*Size]; // Composite stem and soil field.
                int red=dry?72:69,green=dry?78:76,blue=dry?52:51; // Mean sRGB bytes.
                int span=dry?9:14; // Approximately one tenth metre, pixels.
                for(int q=0;q<signal.Length;q++) // q is a texel index.
                    signal[q]=GrassSignal(q,dry);

                for(int j=0;j<Size;j++) // j is a texture row index.
                for(int i=0;i<Size;i++) // i is a texture column index.
                {
                    int q=j*Size+i,k=q*4; // Texel and byte indices.
                    int d=Balanced(signal,i,j,5,span); // Red and green contrast, bytes.
                    int b=Balanced(signal,i,j,4,span); // Blue contrast, bytes.
                    int shade=Balanced(signal,i,j,15,span); // AO contrast, bytes.
                    float cushion=dry?Detail.Wind[q]:Detail.Cushion[q]; // Tussock density.
                    float tuft=Detail.Tuft[q],blade=Detail.Blade[q]; // Fine vegetation fields.
                    float chip=Detail.Chip[q],g=Detail.Grain[q]; // Soil and grain fields.
                    float soil=S(.66f,.86f,.4f*Detail.Wear[q]+
                        .34f*chip+.26f*Detail.Fine[q]); // Peat coverage.
                    depth[q]=.018f*(cushion-.5f)+.0072f*(tuft-.5f)+
                        .0036f*(chip-.5f)+.0028f*(blade-.5f)+
                        .00083f*(g-.5f)-.0021f*soil;
                    Colour[k]=(byte)(red+d);
                    Colour[k+1]=(byte)(green+d);
                    Colour[k+2]=(byte)(blue+b);
                    Colour[k+3]=255;
                    Mask[k]=0;
                    Mask[k+1]=(byte)(237+shade);
                    Mask[k+2]=255;
                    Mask[k+3]=Byte(.122f+.038f*Detail.Rain[q]);
                }
            }

            // depth is physical surface relief, m. scale is tile width, m.
            // atlas selects the mineral atlas with its locally protected boundaries.
            void Normals(float[] depth,float scale,bool atlas)
            {
                float dz=2*scale/Size; // Central derivative separation, m.
                for(int j=0;j<Size;j++) // j is a texture row index.
                {
                    int up=((j+1)%Size)*Size,down=((j+Size-1)%Size)*Size; // Wrapped row offsets.
                    for(int i=0;i<Size;i++) // i is a texture column index.
                    {
                        int q=j*Size+i,k=q*4; // Texel and channel indices.
                        float dx=depth[j*Size+(i+Size-1)%Size]-
                                 depth[j*Size+(i+1)%Size]; // U difference, m.
                        float dy=depth[down+i]-depth[up+i]; // V difference, m.
                        float physical=dz; // Local derivative spacing, m.
                        if(atlas)
                        {
                            bool rush=i<Size/2&&j>=Size/2; // Rush swatch flag.
                            physical=2*(rush?9.2f:6.4f)/(Size*.45f);
                        }
                        V normal=Unit(A(dx,dy,physical),Z); // Tangent-space unit normal.
                        Normal[k]=Byte(.5f+.5f*normal.X);
                        Normal[k+1]=Byte(.5f+.5f*normal.Y);
                        Normal[k+2]=Byte(.5f+.5f*normal.Z);
                        Normal[k+3]=255;
                    }
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                int id=Array.IndexOf(Surfaces,surface); // Material table index.
                if(id<0)throw new ArgumentException("Unknown Bell Bank surface.",nameof(surface));
                V[] palette={
                    RGB(74,76,75),RGB(104,98,88),RGB(44,49,47),RGB(122,112,97),
                    RGB(69,76,51),RGB(72,78,52),RGB(82,75,66),RGB(158,163,162),
                    RGB(82,77,70),RGB(132,55,44),RGB(88,80,70),RGB(91,117,127),
                    RGB(57,67,72),RGB(211,208,192),RGB(100,121,108),RGB(173,180,174),
                    RGB(203,154,43),RGB(85,67,53),RGB(88,91,85),RGB(75,82,82),
                    RGB(37,55,65),RGB(66,49,43),RGB(135,62,43),RGB(29,33,34)
                }; // Base albedos, normalised sRGB. Dry rock reflects 5 to 12% of the light: darker paint goes black in the game's shade.
                V baseColour=palette[id]; // Selected material albedo.
                float[] depth=new float[Size*Size]; // Surface displacement, m.
                float scale=Scale(surface); // Physical repeat width, m.
                if(id==4||id==5)
                {
                    GrassMap(id==5,depth);
                    Normals(depth,scale,false);
                    return;
                }

                for(int j=0;j<Size;j++) // j is a texture row index.
                for(int i=0;i<Size;i++) // i is a texture column index.
                {
                    int q=j*Size+i,k=q*4; // Texel and byte indices.
                    float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                    float g=Detail.Grain[q],f=Detail.Fine[q]; // Grain and chip fields.
                    float chip=Detail.Chip[q],wear=Detail.Wear[q]; // Flaking and wear fields.
                    float rain=Detail.Rain[q],layer=Detail.Layer[q]; // Runoff and bedding.
                    float blade=Detail.Blade[q],tuft=Detail.Tuft[q]; // Fibre and fine turf.
                    float crack=Detail.Crack[q],joint=Detail.Joint[q]; // Fracture coverage.
                    float stain=Detail.Stain[q]; // Vertical runoff.
                    float grain=.28f*g+.32f*f+.23f*chip+.17f*wear; // Composite grain.
                    float rust=S(.56f,.79f,.39f*rain+.26f*wear+.21f*stain+.14f*g); // Rust cover.
                    float h=0,metal=0,ao=1,gloss=.22f; // Displacement m and mask fractions.
                    V colour=baseColour; // Current normalised sRGB albedo.

                    switch(id)
                    {
                        case 0:
                        case 1:
                        case 2:
                        case 3:
                        case 8:
                        {
                            int variant=id==1?(u<.5f?(v<.5f?0:1):
                                v<1f/3?2:v<2f/3?3:4):-1; // Protected atlas region index.
                            if(variant==1)
                            {
                                float cushion=Detail.Cushion[q]; // Rush tussock fraction.
                                float fibre=.46f*blade+.32f*tuft+.22f*g; // Short wet stems.
                                float variation=.049f*(fibre-.5f)+
                                    .026f*(cushion-.5f); // Fine brightness variation.
                                colour=RGB(68,74,50)*(1+variation);
                                h=.009f*(cushion-.5f)+.004f*(tuft-.5f)+
                                    .002f*(blade-.5f)+.0007f*(g-.5f);
                                ao=.929f+.057f*(fibre-.5f);
                                gloss=.15f+.036f*rain;
                                break;
                            }
                            float pits=S(.68f,.88f,.42f*chip+.37f*f+.21f*g); // Vesicle coverage.
                            float lichen=S(.61f,.81f,.4f*tuft+.29f*wear+.18f*chip+.13f*f); // Lichen.
                            float seam=.59f*crack+.41f*joint; // Mineral joint coverage.
                            bool alpine=id==1||id==3||id==8; // Mountain material flag.
                            bool north=variant>=2; // Northern massif flag.
                            bool gravelSurface=id==3||variant==3; // Scree material flag.
                            bool birdSurface=id==8||variant==4; // Nesting ledge flag.
                            V mineral=variant==2?RGB(89,87,83):
                                variant==3?RGB(104,100,94):
                                variant==4?RGB(70,68,65):baseColour; // Regional albedo.
                            float value=1.006f+.26f*(chip-.5f)+.24f*(wear-.5f)+
                                .19f*(layer-.5f)+.17f*(f-.5f)+.13f*(g-.5f)-
                                .31f*seam-.14f*pits; // Mineral brightness multiplier.
                            colour=mineral*value;
                            colour=V.Lerp(colour,north?RGB(89,84,77):
                                alpine?RGB(108,96,80):RGB(118,83,53),
                                rust*(alpine?.12f:.17f));
                            V colony=north?RGB(91,94,73):
                                alpine?RGB(106,108,73):RGB(105,102,72); // Lichen albedo.
                            float growth=alpine?.21f:id==2?.09f:.28f; // Lichen cover coefficient.
                            colour=V.Lerp(colour,colony,lichen*growth);
                            h=.023f*(chip-.5f)+.016f*(wear-.5f)+.013f*(layer-.5f)+
                              .008f*(f-.5f)+.004f*(g-.5f)-.023f*seam-.014f*pits;
                            ao=.96f-.42f*seam-.26f*pits;
                            gloss=.13f+.13f*rain+.055f*f;
                            if(id==2)
                            {
                                float kelp=S(.37f,.72f,.39f*rain+.32f*chip+.29f*wear); // Algal coverage.
                                colour=V.Lerp(colour,RGB(41,47,32),kelp*.49f);
                                gloss=.32f+.16f*rain-.05f*chip; // Damp, not polished: more turns white against the sun.
                                h*=.75f;
                            }
                            if(gravelSurface)
                            {
                                float gravel=S(.35f,.77f,.45f*chip+.31f*f+.24f*wear); // Loose gravel.
                                h+=.022f*(gravel-.5f);
                                colour*=.88f+.25f*gravel;
                                float sod=S(.44f,.62f,.55f*Detail.Cushion[q]+.45f*wear); // Turf between the stones, share.
                                colour=V.Lerp(colour,RGB(76,82,56)*(.86f+.28f*grain),.8f*sod);
                                gloss=.13f+.1f*rain;
                            }
                            if(birdSurface)
                            {
                                float run=S(.66f,.88f,.61f*stain+.23f*rain+.16f*wear); // Mineral runoff.
                                float speck=S(.74f,.93f,.46f*chip+.37f*f+.17f*g); // Deposit flecks.
                                float cover=Sat(.18f*run+.17f*speck); // Deposit coverage.
                                colour=V.Lerp(colour,RGB(143,140,119)*(.8f+.33f*grain),cover);
                                h+=.004f*cover;
                                gloss=Mix(gloss,.15f,cover);
                            }
                            break;
                        }
                        case 6:
                        case 10:
                        {
                            bool damp=id==6; // Intertidal material flag.
                            float split=Detail.Split[q]; // Irregular fracture coverage.
                            float pit=S(.62f,.84f,.46f*chip+.34f*f+.2f*g); // Pore coverage.
                            float seam=Max(.93f*split,.19f*crack); // Composite fissure coverage.
                            float value=1.009f+.19f*(wear-.5f)+.23f*(chip-.5f)+
                                .19f*(f-.5f)+.14f*(g-.5f)+.08f*(rain-.5f)-
                                .42f*seam-.1f*pit; // Mineral brightness multiplier.
                            colour=baseColour*value;
                            float mineral=S(.67f,.87f,.39f*wear+.37f*chip+.24f*rain); // Pale inclusions.
                            colour=V.Lerp(colour,damp?RGB(82,76,62):RGB(108,101,86),
                                mineral*.26f);
                            float lichen=S(.69f,.88f,.47f*tuft+.31f*wear+.22f*f); // Lichen cover.
                            colour=V.Lerp(colour,damp?RGB(61,63,44):RGB(94,99,63),
                                lichen*(damp?.14f:.27f));
                            h=.027f*(wear-.5f)+.025f*(chip-.5f)+.013f*(f-.5f)+
                              .004f*(g-.5f)-.039f*seam-.015f*pit;
                            ao=.98f-.43f*seam-.19f*pit;
                            gloss=damp?.26f+.14f*rain:.13f+.11f*rain;
                            break;
                        }
                        case 7:
                        {
                            float grit=S(.64f,.89f,.48f*f+.27f*chip+.25f*g); // Embedded ash fraction.
                            colour*=.93f+.11f*wear+.07f*f-.08f*grit;
                            colour=V.Lerp(colour,RGB(137,139,132),grit*.43f);
                            h=.018f*(chip-.5f)+.009f*(f-.5f)+.004f*(g-.5f);
                            ao=.89f+.1f*grain;
                            gloss=.15f+.1f*rain;
                            break;
                        }
                        case 9:
                        case 17:
                        {
                            int boards=id==17?12:16; // Boards per repeat.
                            float p=u*boards; // Board phase, cycles.
                            int board=(int)Floor(p); // Board index.
                            float seam=1-S(.012f,.057f,Line(p)); // Board gap coverage.
                            float dx=Line(p-.19f),dy=Line(v*4); // Nail offsets, cycles.
                            float nail=1-S(.00073f,.0037f,dx*dx+dy*dy); // Nail coverage.
                            float tint=H(board,817); // Individual paint variation.
                            float vein=.5f+.5f*Sin(Tau*(119*u+.24f*wear+.08f*chip)); // Timber grain.
                            float peel=S(.61f,.84f,.33f*wear+.32f*chip+.21f*f+.14f*g); // Paint loss.
                            float leak=S(.48f,.76f,.53f*stain+.34f*rain+.13f*wear); // Rust runoff.
                            float weather=S(.44f,.77f,.46f*rain+.34f*wear+.2f*chip); // Fibre wear.
                            colour*=.72f+.22f*tint+.09f*vein+.14f*grain+.09f*rain-.33f*seam;
                            if(id!=17)
                            {
                                colour=V.Lerp(colour,RGB(128,104,83),peel*.71f);
                                colour=V.Lerp(colour,RGB(94,47,31),leak*.34f);
                                colour=V.Lerp(colour,RGB(121,112,98),weather*.14f);
                            }
                            else colour=V.Lerp(colour,RGB(51,43,37),rain*.36f);
                            colour=V.Lerp(colour,RGB(67,54,43),nail);
                            h=.0024f*(vein-.5f)+.002f*(grain-.5f)-
                              .009f*seam+.0017f*nail-.002f*peel;
                            ao=1-.51f*seam-.074f*peel;
                            metal=.53f*nail;
                            gloss=.22f+.18f*rain-.09f*peel;
                            break;
                        }
                        case 11:
                        case 12:
                        case 14:
                        case 15:
                        case 22:
                        {
                            float wave=.5f+.5f*Cos(Tau*36*u); // Corrugation profile.
                            float lap=1-S(.004f,.029f,Line(3*u)); // Side lap fraction.
                            float end=1-S(.004f,.022f,Line(2*v)); // End lap fraction.
                            float dx=Line(6*u),dy=Line(4*v); // Fastener offsets, cycles.
                            float bolt=1-S(.00044f,.0028f,dx*dx+dy*dy); // Fastener coverage.
                            float edge=Max(lap,end); // Exposed joint fraction.
                            float run=S(.53f,.79f,.37f*rain+.31f*stain+.18f*wear+
                                        .14f*g+.14f*edge); // Oxide runoff.
                            float peel=S(.62f,.82f,.39f*wear+.31f*chip+.18f*f+.12f*g); // Paint loss.
                            float damage=Sat(.65f*run+.42f*peel+.17f*edge); // Corrosion fraction.
                            if(id==14||id==15)damage*=.56f;
                            colour*=.85f+.11f*wave+.12f*grain+.05f*rain-.14f*end;
                            colour=V.Lerp(colour,RGB(130,72,45)*(.71f+.53f*grain),damage);
                            colour=V.Lerp(colour,RGB(112,112,101),peel*.32f);
                            colour=V.Lerp(colour,RGB(66,67,60),bolt);
                            h=.014f*wave+.0029f*lap+.0016f*end+.0026f*bolt+
                              .0011f*(g-.5f)-.0015f*peel+.0019f*damage;
                            ao=1-.16f*edge-.092f*(1-wave);
                            metal=(id==12?.48f:.09f)*(1-damage);
                            metal=Mix(metal,.66f,bolt);
                            gloss=.26f+.15f*wave+.1f*rain-.19f*damage;
                            break;
                        }
                        case 13:
                        case 18:
                        {
                            float spall=S(.64f,.84f,.4f*chip+.33f*f+.27f*wear); // Spall coverage.
                            float leak=S(.49f,.79f,.54f*rain+.27f*stain+.19f*wear); // Rain staining.
                            float craze=crack*.82f*S(.29f,.71f,wear); // Render fracture coverage.
                            colour*=.91f+.13f*grain+.06f*wear-.11f*leak-.17f*craze;
                            colour=V.Lerp(colour,id==13?RGB(113,111,99):RGB(71,70,64),
                                          spall*(id==13?.63f:.61f));
                            colour=V.Lerp(colour,RGB(122,78,53),rust*(id==13?.18f:.32f));
                            h=.0054f*(chip-.5f)+.0029f*(f-.5f)+.0017f*(g-.5f)-
                              .0046f*spall-.0034f*craze;
                            ao=1-.22f*spall-.28f*craze;
                            gloss=.16f+.12f*rain;
                            break;
                        }
                        case 16:
                        case 19:
                        {
                            float scrape=S(.62f,.81f,.43f*wear+.26f*f+.18f*chip+.13f*g); // Abrasion.
                            float oxid=Sat(.77f*rust+.31f*scrape); // Oxidation fraction.
                            colour*=.86f+.18f*grain+.1f*rain;
                            colour=V.Lerp(colour,RGB(116,66,39),oxid*(id==16?.65f:.91f));
                            colour=V.Lerp(colour,RGB(106,114,109),scrape*.34f);
                            h=.0012f*(f-.5f)+.001f*(g-.5f)+.0017f*oxid-.0009f*scrape;
                            metal=(id==19?.72f:.095f)*(1-oxid);
                            gloss=.4f+.16f*rain-.25f*oxid;
                            ao=.96f-.15f*oxid;
                            break;
                        }
                        case 20:
                        {
                            float film=S(.39f,.78f,.49f*rain+.28f*stain+.23f*wear); // Salt film coverage.
                            colour=V.Lerp(baseColour,RGB(78,91,92),film*.64f);
                            h=.00014f*(f-.5f);
                            gloss=.87f-.29f*film;
                            ao=.94f;
                            break;
                        }
                        case 21:
                        {
                            float course=v*30; // Brick course coordinate, cycles.
                            int row=(int)Floor(course); // Brick course index.
                            float brick=u*10+(row%2)*.5f; // Running bond coordinate, cycles.
                            int column=(int)Floor(brick)%10; // Wrapped brick index.
                            float mortar=1-Min(S(.028f,.095f,Line(course)),
                                              S(.014f,.052f,Line(brick))); // Mortar coverage.
                            float firing=H(column,row); // Kiln colour variation.
                            float soot=S(.36f,.78f,.51f*stain+.27f*rain+.22f*wear); // Soot coverage.
                            colour*=.76f+.34f*firing+.19f*grain-.23f*soot;
                            colour=V.Lerp(colour,RGB(89,83,73)*(.79f+.28f*grain),mortar*.76f);
                            h=.002f*(f-.5f)+.0017f*(chip-.5f)-.0052f*mortar;
                            ao=.96f-.24f*mortar;
                            gloss=.12f+.1f*rain;
                            break;
                        }
                        default:
                        {
                            float tread=1-S(.013f,.09f,Line(11*u+.14f*Sin(Tau*7*v))); // Rubber grooves.
                            colour*=.8f+.35f*grain-.13f*tread;
                            h=.0009f*(g-.5f)-.0021f*tread;
                            ao=.97f-.14f*tread;
                            gloss=.21f+.21f*rain;
                            break;
                        }
                    }

                    depth[q]=h;
                    Colour[k]=Byte(colour.X);
                    Colour[k+1]=Byte(colour.Y);
                    Colour[k+2]=Byte(colour.Z);
                    Colour[k+3]=255;
                    Mask[k]=Byte(metal);
                    Mask[k+1]=Byte(ao);
                    Mask[k+2]=255;
                    Mask[k+3]=Byte(gloss);
                }
                Normals(depth,scale,id==1);
            }
        }
    }
}
