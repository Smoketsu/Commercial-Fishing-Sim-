using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Bell Bank, third coastal pass. Chart metres, east/up/north.
    public sealed class BellArt
    {
        public const string Lamp="FFD588"; // Emissive window colour, hexadecimal sRGB.

        const string Rock="Basalt";       // Fresh basalt material key.
        const string Ash="GreyLava";      // Weathered basalt material key.
        const string Wet="Wrack";         // Intertidal rock material key.
        const string Talus="Scree";       // Volcanic gravel material key.
        const string Turf="BentGrass";    // Maritime turf material key.
        const string Dry="WindGrass";     // Exposed turf material key.
        const string Fen="RushGrass";     // Damp turf material key.
        const string Snow="OldSnow";      // Residual snow material key.
        const string Birds="BirdLedge";   // Stained volcanic rock material key.
        const string Red="RedBoards";     // Vertical painted timber material key.
        const string Old="Clapboards";    // Horizontal timber material key.
        const string Blue="BlueSheet";    // Blue iron material key.
        const string Roof="RoofSheet";    // Roofing iron material key.
        const string Lime="Render";       // Render and joinery material key.
        const string Green="GreenSheet";  // Green iron material key.
        const string White="WhiteSheet";  // Pale iron material key.
        const string Gold="SignalYellow"; // Yellow enamel material key.
        const string Wood="PitchPine";    // Marine timber material key.
        const string Stone="Concrete";    // Concrete material key.
        const string Iron="Galvanised";   // Dark steel material key.
        const string Glass="Window";      // Unlit glazing material key.
        const string Brick="KilnBrick";   // Fired brick material key.
        const string Rust="OxideSheet";   // Oxide paint material key.
        const string Tar="Tar";           // Tar and rubber material key.

        public static readonly string[] Surfaces={
            Rock,Ash,Wet,Talus,Turf,Dry,Fen,Snow,Birds,Red,Old,Blue,
            Roof,Lime,Green,White,Gold,Wood,Stone,Iron,Glass,Brick,Rust,Tar
        }; // Non-emissive material keys in texture construction order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.
        const float Tau=2*PI;       // Full revolution, radians.
        const float Bottom=-6;      // Submerged termination, m.
        const float Cell=112;       // Horizontal spatial bucket width, m.
        const int Limit=349900;     // Complete geometry budget, triangles.

        static readonly float[] Beds={
            1.58f,4.41f,6.14f,10.22f,12.49f,16.43f,19.64f
        }; // Coastal geological contacts above the local datum, m.

        static readonly float[] Horizons={
            0,36,51,64,79,93,97,104,118,125,129,
            146,148,153,159,161,166,172,174,
            184,186,191,197,199,204,211,213,
            232,234,244,250,252,263,270,272,
            282,295,297,305,311,313,321,328,330,
            346,348,355,361,363,370,377,379,
            389,391,399,405,407,414,424
        }; // Mountain geological contacts, m.

        public sealed class Piece
        {
            public string Surface;                         // Material key.
            public List<V> Points=new List<V>();           // Triangle positions, m.
            public List<V> Normals=new List<V>();          // Unit shading normals.
            public List<UV> Uv=new List<UV>();             // Texture coordinates, repeats.
            internal V Low,High;                           // Axis-aligned bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Static scenery streams.
        public readonly List<Piece> Lighthouse=new List<Piece>(); // Lighthouse streams.
        public readonly List<Piece>[] Buoys={
            new List<Piece>(),new List<Piece>()
        }; // Local floating mark streams, Low and Pair respectively.

        readonly Dictionary<(string,int,int),Piece> buckets=
            new Dictionary<(string,int,int),Piece>(); // Current material and cell buckets.

        List<Piece> output; // Active output collection.
        int count;          // Completed triangle count.
        bool mountain;      // Distant mountain mesh flag.
        bool turned;        // Local house rotation flag.
        V pivot;            // Current house rotation centre, m.

        struct Node
        {
            internal V P; // Position, m.
            internal V N; // Unit shading normal.
            internal V F; // Signed material fields, dimensionless or elevation differences.
        }

        struct Site
        {
            internal V P; // Stone seat, m.
            internal V U; // Shoreline unit tangent.
            internal float R; // Nominal half-width, m.
            internal int Seed; // Variation index.
            internal int Priority; // Placement priority index.
            internal bool Tidal; // Marine exposure flag.
        }

        struct Shore
        {
            internal V P; // Original chart shore point, m.
            internal float S; // Alongshore distance, m.
            internal int Bay; // Joint-bounded coastal reach index.
            internal float Wall; // Whole-face recession, m.
            internal float Low; // Low-shore influence fraction.
            internal float Top; // Exposed lip elevation, m.
            internal float Mean; // Locally smoothed lip elevation, m.
            internal float Toe; // Toe distance along inward ray, m.
            internal float Crest; // Lip distance along inward ray, m.
            internal float Water; // Waterline displacement, m.
            internal float Beach; // Boulder beach fraction.
            internal float Port; // Urban strand fraction.
            internal float Hang; // Turf overhang, m.
        }

        struct Frame
        {
            internal V A,B,C,D; // Front corners in chart metres.
            internal V Back; // Recess vector, m.
            internal int Priority; // Joinery detail priority.
        }

        readonly List<Site> stones=new List<Site>(); // Embedded rock candidates.
        readonly List<Node> mainlandFoot=new List<Node>(); // Shared mountain seam samples.
        readonly List<Frame> frames=new List<Frame>(); // Joinery edge closures.

        // e,h,n are east, up and north positions, m.
        static V A(float e,float h,float n)=>new V(e,h,n);

        // x is an unrestricted fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b share units and t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x share units. Returns a smooth fraction.
        static float S(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Bounded interval fraction.
            return t*t*(3-2*t);
        }

        // x is a phase in cycles.
        static float Fr(float x)=>x-Floor(x);

        // x is a dimensionless distance in characteristic widths.
        static float Bell(float x)=>Exp(-x*x);

        // p is a vector in arbitrary units and fallback is a unit vector.
        static V Unit(V p,V fallback)
        {
            float d=p.LengthSquared(); // Squared vector magnitude.
            return d>1e-15f?p/Sqrt(d):fallback;
        }

        // a is a horizontal angle, radians.
        static V D(float a)=>new V(Cos(a),0,Sin(a));

        // i,j are integer lattice indices.
        static float H(int i,int j)
        {
            unchecked
            {
                uint h=(uint)i*0x9e3779b9u+(uint)j*0x85ebca6bu+
                       0xc2b2ae35u; // Mixed deterministic sample bits.
                h^=h>>16;
                h*=0x7feb352du;
                h^=h>>15;
                h*=0x846ca68bu;
                h^=h>>16;
                return (h>>8)*(1f/16777216);
            }
        }

        // x,z are continuous lattice coordinates, cells.
        static float Noise(float x,float z)
        {
            int i=(int)Floor(x),j=(int)Floor(z); // Lower lattice indices.
            float u=Fr(x),v=Fr(z); // Local coordinates, fractions.
            u=u*u*(3-2*u);
            v=v*v*(3-2*v);
            return Mix(Mix(H(i,j),H(i+1,j),u),
                       Mix(H(i,j+1),H(i+1,j+1),u),v);
        }

        // x,z are lattice coordinates, cells. Returns signed noise.
        static float N(float x,float z)=>2*Noise(x,z)-1;

        // m is a material key. Returns texture repeat width, m.
        static float Scale(string m)
        {
            switch(m)
            {
                case Red:case Old:return 3.2f;
                case Blue:case Roof:case Green:case White:case Rust:return 3.6f;
                case Brick:return 2.4f;
                case Glass:return 2;
                case Iron:case Gold:case Tar:return 2.4f;
                case Lime:case Stone:return 4;
                case Wood:return 3;
                case Turf:case Dry:case Fen:return 5.3f;
                case Snow:return 12;
                default:return 6.4f;
            }
        }

        // dest is the new mesh destination.
        void Select(List<Piece> dest)
        {
            buckets.Clear();
            output=dest;
        }

        // p is a local house position in chart metres.
        V Place(V p)
        {
            if(!turned)return p;
            V d=p-pivot; // Relative local position, m.
            return pivot+new V(-d.Z,d.Y,d.X);
        }

        // n is a local house normal, unit vector.
        V Rotate(V n)=>turned?new V(-n.Z,n.Y,n.X):n;

        // m is a material key and q is the face centroid, m.
        Piece Stream(string m,V q)
        {
            int i=mountain?0:(int)Floor(q.X/Cell); // East spatial bucket index.
            int j=mountain?0:(int)Floor(q.Z/Cell); // North spatial bucket index.
            var key=(m,i,j); // Spatial material key.
            if(!buckets.TryGetValue(key,out Piece p)) // p is the selected mesh stream.
            {
                p=new Piece{Surface=m,Low=q,High=q};
                buckets.Add(key,p);
                output.Add(p);
            }
            return p;
        }

        // p is a mesh stream, a is a position in m, n is a normal and t is UV repeats.
        static void Vertex(Piece p,V a,V n,UV t)
        {
            p.Points.Add(a);
            p.Normals.Add(n);
            p.Uv.Add(t);
            p.Low=V.Min(p.Low,a);
            p.High=V.Max(p.High,a);
        }

        // n is the proposed normal and f is the unit geometric normal.
        static V Facing(V n,V f)
        {
            float d=V.Dot(n,f); // Normal agreement fraction.
            return d<.12f?f:Unit(n+.065f*f,f);
        }

        // m is a material key, a,b,c are positions in m, na,nb,nc are normals.
        // ta,tb,tc are texture repeats and custom selects supplied coordinates.
        void Tri(string m,V a,V b,V c,V na=default,V nb=default,V nc=default,
                 UV ta=default,UV tb=default,UV tc=default,bool custom=false)
        {
            V cross=V.Cross(b-a,c-a); // Oriented doubled face area, m².
            float area=cross.LengthSquared(); // Squared doubled area, m⁴.
            if(area<1e-8f)return;
            V f=cross/Sqrt(area); // Unit geometric normal.
            if(!custom)
            {
                float s=1/Scale(m); // Texture frequency, repeats/m.
                V u,v; // World projection axes, unit vectors.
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
                ta=new UV(V.Dot(a,u)*s,V.Dot(a,v)*s);
                tb=new UV(V.Dot(b,u)*s,V.Dot(b,v)*s);
                tc=new UV(V.Dot(c,u)*s,V.Dot(c,v)*s);
            }
            if(turned)
            {
                a=Place(a);
                b=Place(b);
                c=Place(c);
                na=Rotate(na);
                nb=Rotate(nb);
                nc=Rotate(nc);
                f=Rotate(f);
                cross=V.Cross(b-a,c-a);
                if(cross.LengthSquared()<1e-8f)return;
                f=Unit(cross,f);
            }
            Piece p=Stream(m,(a+b+c)/3); // Destination mesh.
            Vertex(p,a,Facing(na,f),ta);
            Vertex(p,b,Facing(nb,f),tb);
            Vertex(p,c,Facing(nc,f),tc);
            count++;
        }

        // m is a material key and a,b,c,d are oriented corners, m.
        void Quad(string m,V a,V b,V c,V d)
        {
            Tri(m,a,b,c);
            Tri(m,a,c,d);
            if(m!=Lime||mountain)return;
            float w=V.Distance(a,b),h=V.Distance(a,d); // Panel dimensions, m.
            if(Min(w,h)>.11f||Max(w,h)<.44f)return;
            V normal=Unit(V.Cross(b-a,d-a),Y); // Panel outward unit normal.
            if(Abs(normal.Y)>.01f)return;
            V q=Place((a+c)*.5f); // Chart panel centre, m.
            Frame frame=new Frame{
                A=Place(a),B=Place(b),C=Place(c),D=Place(d),
                Back=-Rotate(normal)*.066f,
                Priority=q.X>115?0:1
            }; // Joinery return geometry.
            if(output==Lighthouse)CloseFrame(frame,true);
            else frames.Add(frame);
        }

        // f is a joinery panel in chart metres and ends selects short edge closures.
        void CloseFrame(Frame f,bool ends)
        {
            V a=f.A,b=f.B,c=f.C,d=f.D,e=f.Back; // Front corners and recess vector, m.
            if(V.DistanceSquared(a,b)<V.DistanceSquared(b,c))
                (a,b,c,d)=(b,c,d,a);
            Tri(Lime,a,a+e,b+e);
            Tri(Lime,a,b+e,b);
            Tri(Lime,c,c+e,d+e);
            Tri(Lime,c,d+e,d);
            if(ends)
            {
                Tri(Lime,b,b+e,c+e);
                Tri(Lime,b,c+e,c);
                Tri(Lime,d,d+e,a+e);
                Tri(Lime,d,a+e,a);
            }
        }

        // m is a material key, p is centre, u,v,w are orthogonal half axes, m.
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

        // m is a surface key, p is centre, l,h,w are full dimensions, m.
        void Box(string m,V p,float l,float h,float w)=>
            Slab(m,p,X*(l*.5f),Y*(h*.5f),Z*(w*.5f));

        // m is a surface key, a,b are endpoints, w,h are section dimensions, m.
        void Bar(string m,V a,V b,float w,float h=0)
        {
            V d=Unit(b-a,X); // Beam unit direction.
            V u=Unit(V.Cross(Abs(d.Y)>.96f?Z:Y,d),X); // Cross-section unit axis.
            Slab(m,(a+b)*.5f,(b-a)*.5f,u*w*.5f,
                 V.Cross(d,u)*(h>0?h:w)*.5f);
        }

        // m is a key, p is foot centre, r,t are radii and h is height, m.
        // k is radial segment count and caps selects solid discs or turned-in rims.
        void Spin(string m,V p,float r,float t,float h,int k=16,bool caps=true)
        {
            V top=p+Y*h; // Upper ring centre, m.
            float slope=(r-t)/h; // Taper ratio, m/m.
            float u=Tau*(r+t)*.5f/Scale(m); // Circumference, texture repeats.
            float v=p.Y/Scale(m),w=top.Y/Scale(m); // Vertical UV coordinates, repeats.
            for(int i=0;i<k;i++) // i is a radial segment index.
            {
                float a=Tau*i/k,b=Tau*(i+1)/k; // Segment angles, radians.
                V d=D(a),e=D(b); // Radial unit vectors.
                V x=p+r*d,y=top+t*d,z=top+t*e,q=p+r*e; // Side corners, m.
                V f=Unit(d+slope*Y,d),g=Unit(e+slope*Y,e); // Taper normals.
                float l=u*i/k,j=u*(i+1)/k; // Side UV coordinates, repeats.
                Tri(m,x,y,z,f,f,g,new UV(l,v),new UV(l,w),new UV(j,w),true);
                Tri(m,x,z,q,f,g,g,new UV(l,v),new UV(j,w),new UV(j,v),true);
                if(caps)
                {
                    Tri(m,p,x,q);
                    Tri(m,top,z,y);
                }
                else
                {
                    float inset=Min(.13f,Min(r,t)*.23f); // Ring return depth, m.
                    V a0=p+d*(r-inset),b0=p+e*(r-inset); // Lower inner corners, m.
                    V a1=top+d*(t-inset),b1=top+e*(t-inset); // Upper inner corners, m.
                    Tri(m,x,q,b0);
                    Tri(m,x,b0,a0);
                    Tri(m,y,a1,b1);
                    Tri(m,y,b1,z);
                    if(r<.45f)
                    {
                        Tri(Tar,a0,b0,b1);
                        Tri(Tar,a0,b1,a1);
                    }
                }
            }
        }

        // m is a surface key, c is centre in m, u,v are unit axes.
        // r,s are centreline and tube radii in m, k is segment count.
        void Hoop(string m,V c,V u,V v,float r,float s,int k=16)
        {
            for(int i=0;i<k;i++) // i is a ring segment index.
            {
                float a=Tau*i/k,b=Tau*(i+1)/k; // Arc endpoints, radians.
                V p=c+r*(Cos(a)*u+Sin(a)*v); // Segment start, m.
                V q=c+r*(Cos(b)*u+Sin(b)*v); // Segment end, m.
                Bar(m,p,q,2*s);
            }
        }

        // a,b are surface samples and t is an edge fraction.
        static Node Blend(Node a,Node b,float t)=>new Node{
            P=V.Lerp(a.P,b.P,t),
            N=a.N==default&&b.N==default?default:Unit(V.Lerp(a.N,b.N,t),Y),
            F=V.Lerp(a.F,b.F,t)
        };

        // a is a sample and axis is a signed field component index.
        static float Field(Node a,int axis)=>axis==0?a.F.X:axis==1?a.F.Y:a.F.Z;

        // a,b are edge samples and axis is a signed field component index.
        static Node Crossing(Node a,Node b,int axis)
        {
            float x=Field(a,axis),y=Field(b,axis); // Signed endpoint values.
            return x<y?Blend(a,b,x/(x-y)):Blend(b,a,y/(y-x));
        }

        // m is a key and a,b,c are outward-oriented surface samples.
        void Emit(string m,Node a,Node b,Node c)=>
            Tri(m,a.P,b.P,c.P,a.N,b.N,c.N);

        // a,b,c are samples, axis selects the contour, yes,no are material keys.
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
            bool first=Field(a,axis)>=0; // Isolated vertex side.
            Node p=Crossing(a,b,axis),q=Crossing(a,c,axis); // Contour intersections.
            Emit(first?yes:no,a,p,q);
            Emit(first?no:yes,p,b,c);
            Emit(first?no:yes,p,c,q);
        }

        // a,b,c are terrain samples and rock is the exposed ground key.
        // alpine selects mountain grass and snow fields.
        void Cover(Node a,Node b,Node c,string rock,bool alpine)
        {
            float lo=Min(a.F.X,Min(b.F.X,c.F.X)); // Lowest primary field.
            float hi=Max(a.F.X,Max(b.F.X,c.F.X)); // Highest primary field.
            if(lo>=0)
            {
                Emit(alpine?Snow:Wet,a,b,c);
                return;
            }
            if(hi>0)
            {
                bool x=a.F.X>=0,y=b.F.X>=0,z=c.F.X>=0; // Primary side flags.
                if(x==y)(a,b,c)=(c,a,b);
                else if(x==z)(a,b,c)=(b,c,a);
                Node p=Crossing(a,b,0),q=Crossing(a,c,0); // Primary contour samples.
                if(a.F.X>=0)
                {
                    Emit(alpine?Snow:Wet,a,p,q);
                    Ground(p,b,c,rock,alpine);
                    Ground(p,c,q,rock,alpine);
                }
                else
                {
                    Ground(a,p,q,rock,alpine);
                    Emit(alpine?Snow:Wet,p,b,c);
                    Emit(alpine?Snow:Wet,p,c,q);
                }
                return;
            }
            Ground(a,b,c,rock,alpine);
        }

        // a,b,c are terrain samples, rock is a key and alpine selects mountain cover.
        void Ground(Node a,Node b,Node c,string rock,bool alpine)
        {
            float lo=Min(a.F.Y,Min(b.F.Y,c.F.Y)); // Lowest turf suitability.
            float hi=Max(a.F.Y,Max(b.F.Y,c.F.Y)); // Highest turf suitability.
            if(lo>=0)
            {
                if(alpine)
                {
                    if(Max(a.F.Z,Max(b.F.Z,c.F.Z))<-.52f)Emit(Fen,a,b,c);
                    else Emit(Turf,a,b,c);
                    return;
                }
                float damp=Max(a.F.Z,Max(b.F.Z,c.F.Z)); // Maximum grass dryness.
                if(damp<-.31f)Emit(Fen,a,b,c);
                else if(Min(a.F.Z,Min(b.F.Z,c.F.Z))>.12f)Emit(Dry,a,b,c);
                else Cut(a,b,c,2,Dry,Turf);
            }
            else if(hi>0)Cut(a,b,c,1,Turf,rock);
            else if(alpine)Cut(a,b,c,2,Talus,rock);
            else Emit(rock,a,b,c);
        }

        // id is a land polygon index. Returns its chart vertices in m.
        static V[] Chart(int id)
        {
            V[] p=new V[BellWater.Land[id].Length]; // Converted chart polygon, m.
            for(int i=0;i<p.Length;i++) // i is a polygon corner index.
                p[i]=BellWater.EN(BellWater.Land[id][i]);
            return p;
        }

        // p is a chart position in m. Returns town ground elevation in m.
        static float TownHeight(V p)
        {
            float x=p.X,z=p.Z; // Chart coordinates, m.
            float inland=Sat((108-x)/108); // Uphill fraction.
            float rise=17*inland*inland+3.1f*inland; // Town rise, m.
            float swale=1.3f*Sin(.028f*z)+.72f*Sin(.047f*z+.021f*x); // Ground relief, m.
            return 2.6f+rise+inland*swale;
        }

        // p is a chart position in m. Returns the local geological datum, m.
        static float Fault(V p)
        {
            float f=p.X+.32f*p.Z; // Oblique fault coordinate, m.
            float tilt=.008f*(p.X-870)-.006f*(p.Z-320); // Regional bedding tilt, m.
            float local=.26f*Sin(.017f*p.Z)+.16f*Sin(.027f*p.X); // Broad bed warp, m.
            float step=1.18f*S(825,827,f)-1.47f*S(1048,1050,f)+
                       .83f*S(1655,1657,f); // Discrete fault throw, m.
            return .9f*Sin(tilt*.72f)+local+step;
        }

        // p is a chart position and a,b are the gully mouth and head, m.
        // w is mouth half-width, m. Returns the local erosion fraction.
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

        // p is a chart position in m, id is the land polygon index.
        static float Gullies(V p,int id)
        {
            if(id==1)
            {
                float a=Channel(p,A(681,0,368),A(726,0,362),4.8f); // Western inlet erosion.
                float b=Channel(p,A(738,0,450),A(758,0,416),5.6f); // Northwestern stream.
                float c=Channel(p,A(833,0,525),A(856,0,484),5.1f); // Northern ravine.
                float d=Channel(p,A(1014,0,528),A(1001,0,489),4.3f); // Northeast drainage.
                float e=Channel(p,A(1099,0,274),A(1064,0,291),4.7f); // Eastern incision.
                return Max(Max(a,b),Max(c,Max(d,e)));
            }
            if(id==2)
            {
                float a=Channel(p,A(1375,0,102),A(1409,0,71),4.3f); // Western creek.
                float b=Channel(p,A(1496,0,204),A(1489,0,165),5.8f); // Northern stream.
                float c=Channel(p,A(1631,0,237),A(1653,0,201),4.7f); // Headland cut.
                float d=Channel(p,A(1736,0,178),A(1698,0,166),5.3f); // Eastern drainage.
                return Max(Max(a,b),Max(c,d));
            }
            float stream=Abs(Sin(.025f*p.Z+.19f*Sin(.013f*p.X))); // Mainland drainage phase.
            return (1-S(.018f,.11f,stream))*(1-S(65,121,p.X));
        }

        // x,z are chart coordinates in m. id is the land polygon index.
        static float Upland(float x,float z,int id)
        {
            float a=N(x/92,z/83),b=N(x/31+7,z/35); // Broad and middle ground fields.
            float c=N(x/13,z/14+5); // Fine ground relief.
            if(id==1)
            {
                float u=x-804,v=z-300; // Summit-relative coordinates, m.
                float along=.83f*u+.56f*v; // Main ridge coordinate, m.
                float across=-.56f*u+.83f*v; // Cross-ridge coordinate, m.
                float h=10+31*Bell(along/(along<0?94:244))*Bell(across/151); // Main ridge, m.
                float spur=8*Bell((x-963)/113)*Bell((z-406)/98); // Secondary shoulder, m.
                float hollow=5*Bell((x-886)/42)*Bell((z-251)/65); // Shelter depression, m.
                return Min(48.5f,h+spur-hollow+3.3f*a+1.8f*b+.65f*c);
            }
            if(id==2)
            {
                float spine=Bell((x-1572-.13f*z)/211); // Southern ridge influence.
                float south=1-S(-105,223,z); // Southward rise fraction.
                return Min(58,13+spine*(20+20*south)+5*a+2.5f*b+.7f*c);
            }
            float port=S(115,179,z)*(1-S(405,467,z)); // Harbour valley influence.
            float rolling=16+11*a+4*b+1.1f*c+7*Sin(z*.011f)+
                          7*Bell((x-104)/87); // Mainland elevation, m.
            return Mix(Max(6,rolling),TownHeight(A(x,0,z)),port);
        }

        // p is a position in m. Returns a bounded outcrop field.
        static float Exposure(V p)
        {
            float a=N(p.X/11.6f+.9f,p.Z/9.3f); // Outcrop patch field.
            float b=N(p.X/5.5f+17,p.Z/7.4f); // Broken patch margin.
            return S(.24f,.69f,.72f*a+.28f*b);
        }

        // p is a chart sample, polygon is the chart shore, id is the land index.
        // top,mean are local and filtered lip heights, behind is inland distance, m.
        static Node Inland(V p,V[] polygon,int id,float top,float mean,float behind)
        {
            float distance=Max(0,-BellWater.Gap(p,polygon)); // Interior shore distance, m.
            if(id==0&&(p.Z<0||p.Z>1500))distance=Max(45,p.X*.21f);
            if(id==2&&p.Z<0)distance=Max(distance,Min(90,-p.Z+.7f));
            float baseH=Upland(p.X,p.Z,id); // Regional ground elevation, m.
            float creek=Gullies(p,id); // Local stream incision fraction.
            float shore=9.8f+3.8f*N(p.X/84+7,p.Z/91+21)+
                        1.32f*N(p.X/22,p.Z/19); // Near-coast ground elevation, m.
            float blend=S(5,74,distance); // Regional land influence.
            float h=Mix(Min(baseH,shore+.13f*distance),baseH,blend); // Regional ground, m.
            float open=Exposure(p); // Bedrock exposure fraction.
            float datum=Fault(p); // Bed displacement, m.
            float phase=Fr((h-datum)/3.48f); // Bed phase, cycles.
            float lip=(S(.28f,.56f,phase)-phase)*1.33f*open; // Exposed ledge relief, m.
            float relief=.39f*N(p.X/7.3f,p.Z/7.8f)+
                         .19f*N(p.X/3.9f,p.Z/4.1f); // Short ground undulations, m.
            h+=lip+relief-3.35f*creek;
            if(id==0)
            {
                float port=S(165,212,p.Z)*(1-S(404,449,p.Z)); // Port grading influence.
                h=Mix(h,TownHeight(p),port);
                h=Mix(h,baseH,1-S(0,9,p.X));
            }

            float length=22.5f+8.2f*Noise(p.X/58,p.Z/55); // Lip recovery length, m.
            float start=top+.21f; // Turf starting elevation, m.
            float support=Mix(start,mean+.23f,S(0,11,behind)*.77f); // Smoothed lip support, m.
            float target=Mix(support,h,S(0,length,behind)); // Blended backslope elevation, m.
            float allowance=.528f*behind; // Maximum rise or fall from lip, m.
            h=Mix(start+Math.Clamp(target-start,-allowance,allowance),
                  h,S(length,length+19,behind));

            float bed=Abs(phase-.43f); // Distance from exposed contact, cycles.
            float outcrop=open*(1-S(.06f,.21f,bed)); // Bedrock emergence fraction.
            float grass=.56f-.83f*outcrop-.72f*creek+
                        .16f*N(p.X/9,p.Z/12); // Vegetation field.
            grass=Mix(.48f,grass,S(0,8,behind));
            float tone=.45f*N(p.X/39+7,p.Z/43)+
                       .24f*N(p.X/15,p.Z/13+4)+.13f*N(p.X/6,p.Z/6)-
                       .25f*creek; // Grass dryness field.
            return new Node{P=p+Y*Max(.71f,h),N=Y,F=new V(-4,grass,tone)};
        }

        // id is a land index. points receives shoreline joint profiles in chart metres.
        static void CoastLine(int id,List<Shore> points)
        {
            V[] raw=Chart(id); // Chart polygon, m.
            var path=new List<V>(); // Directed shoreline path, m.
            if(id==0)
            {
                path.Add(A(109,0,2020));
                path.Add(A(218,0,1740));
                for(int i=1;i<=15;i++) // i is a mainland corner index.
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
                path.Add(raw[0]);
            }

            float distance=0; // Cumulative shoreline distance, m.
            int bay=id*1009; // Unique major joint reach index.
            for(int i=0;i<path.Count-1;i++) // i is a shoreline edge index.
            {
                V a=path[i],b=path[i+1]; // Chart edge endpoints, m.
                V mid=(a+b)*.5f; // Edge midpoint, m.
                float len=V.Distance(a,b); // Edge length, m.
                bool close=id==1&&(mid.X<810||mid.Z>450); // Priority exposed island coast.
                bool port=id==0&&mid.Z>180&&mid.Z<610; // Harbour strand flag.
                bool far=mid.Z<0||mid.Z>1500; // Off-chart extension flag.
                float step=close?2.04f:port?2.67f:id==1?3.35f:id==2?4.2f:6.2f; // Interior spacing, m.
                if(far)step=18;
                float start=0; // Current reach start along edge, m.
                while(start<len-.001f)
                {
                    float width=far?34+30*H(bay,311):6.1f+11.2f*H(bay,311); // Reach width, m.
                    if(len-start-width<5.4f)width=len-start;
                    width=Min(width,len-start);
                    float gap=far?0:.34f+.42f*H(bay,313); // Narrow joint return width, m.
                    float run=Max(.15f,width-gap); // Useful face width, m.
                    int parts=Math.Max(1,(int)Ceiling(run/step)); // Face subdivision count.
                    if(!close&&!port&&!far)parts=Math.Max(1,(int)Floor(run/step+.45f));
                    float wall=(bay%2==0?.18f:2.18f)+
                               (bay%2==0?1.11f:2.16f)*H(bay,317); // Whole-face recession, m.
                    int samples=far?parts:parts+1; // Reach sample count.
                    for(int j=0;j<samples;j++) // j is a reach subdivision index.
                    {
                        float local=far?width*j/parts:run*j/parts; // Reach sample distance, m.
                        float along=distance+start+local; // Continuous shore coordinate, m.
                        V p=V.Lerp(a,b,(start+local)/len); // Exact chart edge sample, m.
                        float phase=Fr((along+11.4f*Sin(along*.013f)+id*17)/82); // Cove cycle.
                        float low=1-S(.165f,.251f,Abs(phase-.5f)); // Low bank influence.
                        if(id==0)low*=.8f;
                        if(far)low=.42f;
                        points.Add(new Shore{P=p,S=along,Bay=bay,Wall=wall,Low=low});
                    }
                    start+=width;
                    bay++;
                }
                distance+=len;
            }
            if(id==0)
                points.Add(new Shore{P=path[path.Count-1],S=distance,Bay=bay,Wall=1.5f,Low=.4f});
        }

        // s is an ungraded reach sample and id selects the land polygon.
        static Shore GradeShore(Shore s,int id)
        {
            V p=s.P; // Shore reference position, m.
            float x=p.X,z=p.Z; // Chart shore coordinates, m.
            float joint=N(x/5.1f,z/4.4f); // Short fracture field.
            float broken=N(x/14+13,z/18); // Intermediate damage field.
            float rough=N(x/2.72f+9,z/3.21f); // Small lip relief field.
            float creek=Gullies(p,id); // Gully mouth fraction.
            float port=id==0?S(171,211,z)*(1-S(412,456,z)):0; // Urban strand influence.
            float slip=id==0?Max(Bell((z-269)/5.7f),Bell((z-374)/6.7f)):0; // Slipway fraction.
            float pattern=N(x/45+23,z/39+2); // Coastal landform field.
            float low=Max(s.Low,.74f*S(-.12f,-.62f,pattern)); // Low shore fraction.
            float beach=low*S(-.02f,-.53f,pattern); // Shingle bank fraction.
            float regional=.52f+.34f*N(x/77+7,z/81+21)+.14f*broken; // Broad cliff development.
            float cliff=5.36f+11.41f*Sat(regional+.11f*joint); // Main cliff elevation, m.
            float top=Mix(cliff,2.92f+.78f*joint,low); // Local ground intersection, m.
            top+=.69f*joint+.42f*broken+.44f*rough+
                 .83f*(H(s.Bay,319)-.5f)*(1-low);
            top*=1-.71f*creek;
            top=Mix(top,2.36f+.49f*joint+.33f*broken-1.14f*slip,port);
            s.Top=Max(.91f,Min(18,top));
            s.Port=port;
            s.Beach=beach;
            s.Low=low;

            float water=-.83f+.49f*s.Wall+.57f*joint+.27f*rough+.47f*creek; // Waterline offset, m.
            float plane=3.08f+2.24f*Noise(x/29,z/31)+s.Wall; // Platform back edge, m.
            float toe=Max(water+1.7f,plane+.33f*broken); // Whole cliff toe, m.
            float run=Mix(1.48f+.84f*Noise(x/31,z/27),
                            4.23f+2.67f*Noise(x/14,z/16),low); // Dry shore run, m.
            toe=Mix(toe,water+.71f+.71f*H(s.Bay,321),port);
            run=Mix(run,4.32f+2.25f*Noise(x/6,z/7),port);
            s.Water=Math.Clamp(water,-1.7f,2.16f);
            s.Toe=toe;
            s.Crest=toe+run;
            s.Hang=(.21f+.53f*H(s.Bay,329))*(1-.77f*low)*(1-port);
            return s;
        }

        // line is the directed shore and closed selects cyclic neighbour sampling.
        static void SmoothShore(List<Shore> line,bool closed)
        {
            int n=line.Count; // Number of coastal profiles.
            float[] mean=new float[n]; // Smoothed top elevations, m.
            for(int i=0;i<n;i++) // i is an alongshore profile index.
            {
                Shore a=line[i]; // Current profile.
                float sum=a.Top,weight=1; // Weighted height sum in m and total weight.
                for(int side=-1;side<=1;side+=2) // side is an alongshore direction sign.
                {
                    float distance=0; // Accumulated ground distance, m.
                    int old=i; // Previous profile index.
                    for(int j=1;j<=12;j++) // j is a neighbourhood sample index.
                    {
                        int k=i+side*j; // Neighbour profile index.
                        if(!closed&&(k<0||k>=n))break;
                        k=(k+n)%n;
                        distance+=V.Distance(line[old].P,line[k].P);
                        if(distance>9.2f)break;
                        float w=1-S(0,9.2f,distance); // Distance weight.
                        sum+=line[k].Top*w;
                        weight+=w;
                        old=k;
                    }
                }
                mean[i]=sum/weight;
            }
            for(int i=0;i<n;i++) // i is a filtered profile index.
            {
                Shore a=line[i]; // Current profile.
                a.Mean=mean[i];
                float residual=Math.Clamp(a.Top-a.Mean,-1.32f,1.32f); // Retained broken lip relief, m.
                a.Top=a.Mean+.78f*residual;
                line[i]=a;
            }
        }

        // s is the current shore profile, k is a geological bed index.
        static float BlockOffset(Shore s,int k)
        {
            float shift=1.41f*H(k,331); // Adjacent bed joint offset, m.
            float width=1.44f+1.35f*H(k,333); // Joint block width, m.
            int index=(int)Floor((s.S+shift)/width); // Independent within-bed block index.
            return (.31f+.57f*H(index,k+341))*(H(index,k+343)>.5f?1:-1)*.67f;
        }

        // s is the current shore, inward is the landward unit direction, span is ray length, m.
        // id selects land, j,last are profile row indices, polygon is the chart land boundary.
        static Node CoastPoint(Shore s,V inward,float span,int id,int j,int last,V[] polygon)
        {
            V p=s.P; // Chart waterline reference, m.
            float joint=N(p.X/5.1f,p.Z/4.4f); // Small-scale shore damage fraction.
            float edge=Min(s.Crest,span*.29f); // Dry lip distance, m.
            float toe=Min(s.Toe,edge-.35f); // Cliff toe distance, m.
            float top=s.Top; // Local lip elevation, m.
            float foot=Min(top*.42f,.47f+.33f*Noise(p.X/9,p.Z/8)+.19f*s.Beach); // Platform elevation, m.
            float wet=.26f+.41f*Noise(p.X/8,p.Z/7)+.16f*joint; // Tidal exposure height, m.
            float d=s.Water,h=0; // Inward distance and elevation, m.
            float turf=-1; // Turf suitability field.

            if(j==0)
            {
                d=s.Water-1.16f;
                h=Bottom;
            }
            else if(j==1)
            {
                h=0;
            }
            else if(j==2)
            {
                float r=.34f+.29f*Noise(p.X/6,p.Z/5); // Wave-cut shelf fraction.
                d=Mix(s.Water,toe,r);
                h=Max(.065f,foot*(.37f+.23f*joint));
            }
            else if(j==3)
            {
                d=toe;
                h=foot;
            }
            else if(j<=17)
            {
                int k=(j-4)/2; // Geological contact index.
                bool upper=(j&1)!=0; // Upper side of exposed contact.
                bool hard=(k&1)==0; // Entry into a resistant flow.
                float datum=Fault(p+inward*toe); // Approximate bed elevation offset, m.
                float target=Beds[k]+datum+(upper?.22f:0); // Contact elevation, m.
                float cap=top-.18f; // Rock and turf interface elevation, m.
                float y=Math.Clamp(target,foot,Max(foot,cap)); // Clipped contact, m.
                float t=Sat((y-foot)/Max(.01f,cap-foot)); // Relative face height.
                float recess=BlockOffset(s,upper?k+1:k); // Broken joint setback, m.
                float strength=(1-.87f*s.Low)*(1-s.Port); // Exposed cliff strength.
                float extent=.5f+1.42f*Noise(p.X/18+k*3.4f,p.Z/19-k); // Ledge depth, m.
                float projection=.43f+.73f*Noise(p.X/22-k,p.Z/17+k); // Resistant bed projection, m.
                float contact=hard?(upper?-projection:.24f):
                              (upper?extent*.73f:-.34f); // Contact face offset, m.
                float fade=S(0,.14f,t)*(1-S(.87f,1,t)); // Terminal erosion fraction.
                d=Mix(toe,edge,t)+strength*(recess+contact)*fade;
                d=Max(s.Water+.39f,d);
                h=Beds[k]+Fault(p+inward*d)+(upper?.22f:0);
                if(target<=foot||h<=foot)
                {
                    h=foot;
                    d=toe;
                }
                else if(target>=cap||h>=cap)
                {
                    h=cap;
                    d=edge;
                }
                else if(!hard&&upper&&extent>1.18f&&k>=1)
                {
                    turf=.6f*N(p.X/12+k,p.Z/11-k)+.13f;
                }
            }
            else if(j==18)
            {
                d=edge-s.Hang;
                h=top;
                turf=.13f;
            }
            else if(j==19)
            {
                d=edge+.71f;
                h=top+.21f;
                turf=.61f;
            }
            else
            {
                float t=(j-19f)/(last-19); // Interior sample fraction.
                float reach=t*(.24f+.76f*t); // Interior sampling distribution.
                d=Mix(edge+.71f,span,reach);
                V pos=p+inward*d; // Horizontal chart sample, m.
                return Inland(pos,polygon,id,top,s.Mean,Max(0,d-edge-.71f));
            }

            V point=p+inward*d+Y*h; // Final shore vertex, m.
            float dry=.42f*N(point.X/33,point.Z/29)+.17f*N(point.X/8,point.Z/9); // Turf dryness.
            return new Node{P=point,N=default,F=new V(wet-h,turf,dry)};
        }

        // grid is a continuous coastal mesh, i,j are sample indices, closed selects wrapping.
        static V ShoreNormal(Node[,] grid,int i,int j,bool closed)
        {
            int n=grid.GetLength(0),m=grid.GetLength(1); // Grid dimensions, samples.
            int a=i>0?i-1:closed?n-1:0; // Previous alongshore index.
            int b=i+1<n?i+1:closed?0:n-1; // Next alongshore index.
            int l=Math.Max(0,j-1),r=Math.Min(m-1,j+1); // Adjacent inland indices.
            V tangent=grid[b,j].P-grid[a,j].P; // Alongshore tangent, m.
            V inland=grid[i,r].P-grid[i,l].P; // Inland tangent, m.
            V f=Unit(V.Cross(tangent,inland),Y); // Smoothed surface normal.
            return f.Y<0?-f:f;
        }

        // p is a sample and level is a geological elevation, m.
        static Node Contact(Node p,float level)
        {
            p.F.Z=p.P.Y-Fault(p.P)-level;
            if(Abs(p.F.Z)<.002f)p.F.Z=0;
            return p;
        }

        // a,b,c are coastal rock samples and k is the next geological contact index.
        void BedFace(Node a,Node b,Node c,int k)
        {
            if(V.Cross(b.P-a.P,c.P-a.P).LengthSquared()<1e-8f)return;
            int n=Beds.Length; // Geological contact count.
            float x=a.P.Y-Fault(a.P),y=b.P.Y-Fault(b.P),
                  z=c.P.Y-Fault(c.P); // Bed-relative elevations, m.
            float low=Min(x,Min(y,z)),high=Max(x,Max(y,z)); // Elevation extrema, m.
            while(k<n&&low>=Beds[k]-.002f)k++;
            string material=(k&1)==1?Rock:Ash; // Material of the exposed flow.
            if(k==n||high<=Beds[k]+.002f)
            {
                Emit(material,a,b,c);
                return;
            }
            float level=Beds[k]; // Geological break elevation, m.
            a=Contact(a,level);
            b=Contact(b,level);
            c=Contact(c,level);
            bool fa=a.F.Z>=0,fb=b.F.Z>=0,fc=c.F.Z>=0; // Contact classifications.
            if(fa==fb&&fb==fc)
            {
                if(fa)BedFace(a,b,c,k+1);
                else Emit(material,a,b,c);
                return;
            }
            if(fa==fb)(a,b,c)=(c,a,b);
            else if(fa==fc)(a,b,c)=(b,c,a);
            Node p=Crossing(a,b,2),q=Crossing(a,c,2); // Contact intersections.
            if(a.F.Z>=0)
            {
                BedFace(a,p,q,k+1);
                Emit(material,p,b,c);
                Emit(material,p,c,q);
            }
            else
            {
                Emit(material,a,p,q);
                BedFace(p,b,c,k+1);
                BedFace(p,c,q,k+1);
            }
        }

        // a,b,c are shoreline vertices and row is the profile interval index.
        void CoastFace(Node a,Node b,Node c,int row)
        {
            if(V.Cross(b.P-a.P,c.P-a.P).LengthSquared()<1e-8f)return;
            if(row>=19)
            {
                Cover(a,b,c,Ash,false);
                return;
            }
            if(row>=17)
            {
                Cut(a,b,c,1,Turf,Ash);
                return;
            }
            if(row<3)
            {
                Cut(a,b,c,0,Wet,Rock);
                return;
            }
            float lo=Min(a.F.X,Min(b.F.X,c.F.X)); // Lowest marine field.
            float hi=Max(a.F.X,Max(b.F.X,c.F.X)); // Highest marine field.
            if(lo>=0)Emit(Wet,a,b,c);
            else if(hi>0)Cut(a,b,c,0,Wet,Rock);
            else if(row>=6&&row%4==2&&Max(a.F.Y,Max(b.F.Y,c.F.Y))>0)
                Cut(a,b,c,1,Turf,Ash);
            else BedFace(a,b,c,0);
        }

        // grid is the shore surface and i,k are adjacent profiles.
        // id selects the land polygon, tangent is the alongshore unit direction.
        void Scatter(Node[,] grid,int i,int k,int id,V tangent)
        {
            V shore=grid[i,1].P; // Waterline seat, m.
            if(shore.Z<0||shore.Z>1500)return;
            bool town=id==0&&shore.Z>202&&shore.Z<411; // Harbour strand flag.
            if(town&&((shore.Z>281&&shore.Z<319)||(shore.Z>324&&shore.Z<352)))return;
            int seed=i+id*4001; // Placement seed.
            float beach=S(.04f,-.57f,N(shore.X/45+23,shore.Z/39+2)); // Boulder beach fraction.
            float group=N(shore.X/16+17,shore.Z/13-9); // Clast cluster field.
            float creek=Gullies(new V(shore.X,0,shore.Z),id); // Local stream influence.
            bool low=grid[i,18].P.Y<4.25f; // Low shore flag.
            int amount=town?6:creek>.24f?5:low&&group>-.2f?3:
                       group>.17f&&beach>.27f?4:group>.42f?2:0; // Candidate count.
            if(town&&(Abs(shore.Z-269)<4||Abs(shore.Z-374)<4))amount=1;
            for(int j=0;j<amount;j++) // j is a clustered stone index.
            {
                int row=town?2+(int)(H(seed,j+41)*8):
                        1+(int)(H(seed,j+41)*4); // Profile sample row.
                V a=grid[i,row].P,b=grid[k,row].P; // Adjacent stone seats, m.
                V p=V.Lerp(a,b,H(seed,j+13)); // Interpolated stone centre, m.
                float r=town?.22f+.56f*H(seed,j+61):
                         .17f+1.06f*H(seed,j+61); // Stone half-width, m.
                if(p.Y>3.1f&&!town)continue;
                stones.Add(new Site{P=p,U=tangent,R=r,Seed=seed*17+j,
                    Priority=town?0:id==1?1:2,Tidal=p.Y<.85f});
            }
            if(!town&&group>.66f&&H(seed,71)>.62f)
            {
                int row=20+(int)(H(seed,73)*(grid.GetLength(1)-22)); // Upland seat index.
                V p=grid[i,row].P; // Upland stone seat, m.
                stones.Add(new Site{P=p,U=tangent,R=.3f+.76f*H(seed,81),
                    Seed=seed+38311,Priority=3,Tidal=false});
            }
        }

        // id is the chart land polygon index.
        void Coast(int id)
        {
            var line=new List<Shore>(); // Joint-bounded shore profiles.
            CoastLine(id,line);
            V[] polygon=Chart(id); // Inland distance polygon, chart m.
            bool closed=id!=0; // Closed radial surface flag.
            int n=line.Count; // Number of alongshore profiles.
            int last=id==0?30:id==1?35:31; // Innermost profile row index.
            Node[,] grid=new Node[n,last+1]; // Continuous land samples.
            V centre=id==1?A(869,0,325):A(1555,0,-104); // Interior focus, m.
            for(int i=0;i<n;i++) // i is a raw shoreline profile index.
                line[i]=GradeShore(line[i],id);
            SmoothShore(line,closed);

            for(int i=0;i<n;i++) // i is an alongshore profile index.
            {
                Shore s=line[i]; // Current graded coastal profile.
                V p=s.P; // Reference shore point, m.
                V target=closed?centre:A(0,0,p.Z); // Profile termination, m.
                V delta=target-p; // Landward ray, m.
                float span=delta.Length(); // Available ray length, m.
                V inward=Unit(delta,-X); // Inward unit vector.
                for(int j=0;j<=last;j++) // j is a profile sample row.
                {
                    Node a=CoastPoint(s,inward,span,id,j,last,polygon); // Current ground sample.
                    if(j>=20&&j<last)
                    {
                        V previous=grid[i,j-1].P; // Adjacent seaward position, m.
                        float run=V.Distance(new V(a.P.X,0,a.P.Z),
                            new V(previous.X,0,previous.Z)); // Horizontal sample spacing, m.
                        float limit=.554f*run; // Maximum local rise, m.
                        a.P.Y=Math.Clamp(a.P.Y,previous.Y-limit,previous.Y+limit);
                    }
                    grid[i,j]=a;
                }
            }

            if(closed)
            {
                Node apex=Inland(centre,polygon,id,0,0,300); // Shared interior cap vertex.
                apex.N=Y;
                for(int i=0;i<n;i++) // i is a convergent profile index.
                    grid[i,last]=apex;
            }

            for(int i=0;i<n;i++) // i is an alongshore sample index.
            for(int j=19;j<=last;j++) // j is a ground surface row index.
            {
                if(closed&&j==last)continue;
                Node a=grid[i,j]; // Current grass sample.
                a.N=ShoreNormal(grid,i,j,closed);
                grid[i,j]=a;
            }

            if(!closed)
                for(int i=n-1;i>=0;i--) // i is a south-to-north seam index.
                    mainlandFoot.Add(grid[i,last]);

            int edges=closed?n:n-1; // Shoreline interval count.
            for(int i=0;i<edges;i++) // i is an alongshore interval index.
            {
                int k=(i+1)%n; // Next profile index.
                for(int j=0;j<last;j++) // j is a profile interval index.
                {
                    Node a=grid[i,j],b=grid[k,j],c=grid[k,j+1],
                         d=grid[i,j+1]; // Oriented shoreline quad samples.
                    if(closed&&j==last-1)CoastFace(a,b,c,j);
                    else if((i+j)%2==0)
                    {
                        CoastFace(a,b,c,j);
                        CoastFace(a,c,d,j);
                    }
                    else
                    {
                        CoastFace(a,b,d,j);
                        CoastFace(b,c,d,j);
                    }
                }
                V tangent=Unit(line[k].P-line[i].P,Z); // Alongshore unit direction.
                Scatter(grid,i,k,id,tangent);
            }
        }

        // s is an embedded loose basalt block placement.
        void Boulder(Site s)
        {
            V u=Unit(s.U,X),v=Unit(V.Cross(u,Y),Z); // Horizontal rock unit axes.
            float r=s.R; // Nominal radius, m.
            int seed=s.Seed; // Rock variation index.
            V c=s.P-Y*r*.28f; // Buried rock centre, m.
            float az=Tau*H(seed,9); // Fracture orientation, radians.
            float length=.69f+.61f*H(seed,11); // Long-axis scale fraction.
            float height=.42f+.49f*H(seed,13); // Rock height fraction.
            float tilt=.37f*(H(seed,15)-.5f); // Broken cap slope, m/m.
            V[] lo=new V[5],hi=new V[5]; // Lower and upper polygon corners, m.
            string m=s.Tidal?Wet:H(seed,107)>.48f?Ash:Rock; // Rock material.
            for(int i=0;i<5;i++) // i is a fracture corner index.
            {
                float a=az+Tau*i/5+.23f*H(seed,i+21); // Corner angle, radians.
                V d=Cos(a)*u*length+Sin(a)*v*.78f; // Elliptical radius vector.
                lo[i]=c+d*r*(.82f+.28f*H(seed,i+31))-Y*r*.32f;
                hi[i]=c+d*r*(.56f+.34f*H(seed,i+41))+
                      Y*r*(height+tilt*Cos(a)+.12f*(H(seed,i+51)-.5f));
            }
            for(int i=0;i<5;i++) // i is a rock side index.
            {
                int k=(i+1)%5; // Following fracture corner.
                Quad(m,lo[i],hi[i],hi[k],lo[k]);
            }
            for(int i=1;i<4;i++) // i is a cap fan corner index.
            {
                Tri(m,hi[0],hi[i+1],hi[i]);
                Tri(m,lo[0],lo[i],lo[i+1]);
            }
        }

        // z is chart northing, m. Returns mountain crest height, m.
        static float Summit(float z)
        {
            float wave=Sin(.0068f*z+.7f),b=Cos(.0134f*z-.6f); // Ridge harmonics.
            float plateau=326+47*wave+24*b+19*N(z/151,17); // Broad plateau height, m.
            float pass=Bell((z-362)/126); // Main valley influence.
            float saddle=Bell((z-1090)/118); // Northern saddle influence.
            return Mix(Max(241,Min(413,plateau-39*saddle)),69,pass);
        }

        // k is the upper horizon index of a mountain interval.
        static bool Strong(int k)
        {
            if(k<=0||k>=Horizons.Length)return false;
            float y=Horizons[k]; // Horizon elevation, m.
            return y==146||y==184||y==232||y==295||y==346||y==389;
        }

        // k is the upper horizon index of a thinner cliff interval.
        static bool Thin(int k)
        {
            if(k<=0||k>=Horizons.Length)return false;
            float y=Horizons[k]; // Horizon elevation, m.
            return y==159||y==172||y==197||y==211||y==250||
                   y==270||y==311||y==328||y==361||y==377||y==405;
        }

        // k is a geological interval index. Returns horizontal run per metre of rise.
        static float RunRatio(int k)
        {
            if(Strong(k))return .12f+.087f*H(k,351);
            if(Thin(k))return .29f+.24f*H(k,353);
            if(Strong(k-1))return 4.2f+4.8f*H(k,357);
            if(Thin(k-1))return 2.2f+1.37f*H(k,359);
            if(k<9)return 1.57f+.11f*Sin(1.72f*k);
            return 1.49f+.29f*Sin(k*2.63f);
        }

        // y is a geological elevation, m. Returns integrated profile run in m.
        static float MountainRun(float y)
        {
            float run=0; // Integrated horizontal distance, m.
            for(int i=1;i<Horizons.Length;i++) // i is a geological interval index.
            {
                float h=Max(0,Min(y,Horizons[i])-Horizons[i-1]); // Occupied rise, m.
                run+=h*RunRatio(i);
                if(y<=Horizons[i])break;
            }
            return run;
        }

        // k is a drainage catchment index. Returns its nominal centre northing, m.
        static float StreamCentre(int k)=>(k+.32f+.32f*H(k,31))*108;

        // k is a stream index. Returns the flat ravine-floor half-width, m.
        static float FloorWidth(int k)=>1.55f+2.37f*H(k,361);

        // z is the nominal contour northing in m. Returns the nearest drainage index.
        static int Catchment(float z)
        {
            int home=(int)Floor(z/108); // Nominal drainage cell index.
            int best=home; // Closest stream index.
            float d=Abs(z-StreamCentre(home)); // Nearest stream distance, m.
            for(int k=home-1;k<=home+1;k++) // k is a nearby catchment index.
            {
                float q=Abs(z-StreamCentre(k)); // Candidate transverse distance, m.
                if(q<d)
                {
                    d=q;
                    best=k;
                }
            }
            return best;
        }

        // Returns a northing lattice concentrated on ravine floors and edges, m.
        static List<float> MountainColumns()
        {
            var raw=new List<float>(); // Unsorted drainage and rib stations, m.
            raw.Add(-530);
            raw.Add(2020);
            for(int k=-6;k<=19;k++) // k is a regional stream index.
            {
                float z=StreamCentre(k); // Stream centre northing, m.
                float w=FloorWidth(k); // Ravine floor half-width, m.
                if(z<=-530||z>=2020)continue;
                raw.Add(z);
                for(int side=-1;side<=1;side+=2) // side is a gully wall sign.
                {
                    raw.Add(z+side*w);
                    raw.Add(z+side*(w+5.3f));
                    raw.Add(z+side*(w+14.7f));
                    raw.Add(z+side*(w+24.3f));
                }
            }
            raw.Sort();
            var result=new List<float>(); // Conforming mountain profile northings, m.
            result.Add(-530);
            for(int i=0;i<raw.Count;i++) // i is a drainage station index.
            {
                float z=raw[i]; // Target northing, m.
                float a=result[result.Count-1]; // Previous northing, m.
                if(z<=a+.16f||z>2020)continue;
                float spacing=z<0||z>1200?16.5f:10.7f; // Maximum quiet-slope spacing, m.
                int count=Math.Max(1,(int)Ceiling((z-a)/spacing)); // Gap subdivision count.
                for(int j=1;j<=count;j++) // j is an intervening profile index.
                    result.Add(Mix(a,z,j/(float)count));
            }
            if(result[result.Count-1]<2019.99f)result.Add(2020);
            return result;
        }

        // z,h,peak are chart northing and elevations in m.
        // stream is the catchment index, k is the geological horizon index.
        static float SnowField(float z,float h,float peak,int stream,int k)
        {
            if(h<161||peak<216)return -20;
            float centre=StreamCentre(stream); // Stream centre, m.
            float side=Abs(z-centre); // Distance from gully centre, m.
            float end=peak-4-19*H(stream,371); // Upper streak termination, m.
            float start=Max(169,end-38-103*H(stream,373)); // Lower streak termination, m.
            float width=1.42f+2.45f*H(stream,377)+
                        .73f*N(h/19,stream+23); // Streak half-width, m.
            float rag=.47f*N(z/7,h/13)+.28f*N(z/3,h/5); // Snow edge relief, m.
            float floor=Min(width-side+rag,Min(h-start,end-h)); // Longitudinal snow margin, m.
            if(H(stream,379)<.23f)floor=-8;
            float ledge=-20; // Bench snow margin, m.
            if(k>0&&k<Horizons.Length)
            {
                int band=Strong(k)?k:Strong(k-1)?k-1:
                         Thin(k)?k:Thin(k-1)?k-1:-1; // Candidate sheltered band.
                if(band>0)
                {
                    float level=Horizons[band]; // Foot of bench snow, m.
                    float gap=peak-level; // Vertical shelter below crest, m.
                    float along=z-centre; // Offset along bench, m.
                    float place=(H(stream,band+401)-.5f)*48; // Snow accumulation centre, m.
                    float extent=12+31*H(stream,band+403); // Snow line half-length, m.
                    float length=extent-Abs(along-place); // End margin, m.
                    float thick=1.25f+2.42f*H(stream,band+405); // Snow thickness, m.
                    float height=thick*.5f-Abs(Horizons[k]-level-thick*.5f); // Vertical snow margin, m.
                    if(gap>3&&gap<83&&H(stream,band+407)>.46f)
                        ledge=Min(.33f*length,height+.47f+rag);
                }
            }
            return Max(floor,ledge);
        }

        // z is nominal northing, y is the horizon elevation, foot and peak are elevations, m.
        // k is a geological horizon index and stream is a drainage catchment index.
        static Node MountainPoint(float z,float y,float foot,float peak,int k,int stream)
        {
            float h=Max(foot,Min(peak,y)); // Clipped geological elevation, m.
            float t=Sat((h-foot)/Max(1,peak-foot)); // Relative mountainside height.
            float middle=StreamCentre(stream); // Nominal stream centre, m.
            float lateral=z-middle; // Signed ravine coordinate, m.
            float side=Abs(lateral); // Cross-ravine distance, m.
            float floor=FloorWidth(stream); // Gully floor half-width, m.
            float depth=18+23.8f*H(stream,411); // Maximum incision depth, m.
            float ratio=1.04f+.57f*H(stream,413); // Ravine side slope, m/m.
            float cut=Max(0,depth-Max(0,side-floor)*ratio); // V-profile erosion, m.
            float reach=S(.09f,.41f,t)*(1-S(.83f,1,t)); // Gully development fraction.
            float ravine=cut/Max(1,depth)*reach; // Gully influence.
            float width=Mix(26+31*H(stream,417),floor+3,S(.05f,.56f,t)); // Fan half-width, m.
            float debris=Sat(1-side/width)*S(.03f,.14f,t)*(1-S(.35f,.58f,t)); // Scree fan fraction.
            float water=Sat(1-side/(floor+3.6f))*(1-S(.32f,.62f,t)); // Lower stream field.
            float bend=Sin(PI*t)*(4.36f*Sin(.014f*z+.018f*h)+
                       2.74f*Sin(.025f*z-.009f*h)); // Gully meander, m.
            float north=z+bend; // Deformed chart northing, m.
            float valley=Bell((z-362)/157); // Main glacial valley influence.
            float rib=Sin(.018f*z+.11f*Sin(h*.013f))+
                      .38f*Sin(.043f*z+.004f*h); // Broad spur field.
            float stretch=1.13f+.21f*valley+.068f*Sin(.007f*z); // Regional profile multiplier.
            float run=(MountainRun(h)-MountainRun(foot))*stretch; // Horizontal retreat, m.
            float breakHeight=(H(stream,421)-.5f)*7.8f; // Local bench throw, m.
            float displacement=breakHeight*S(-floor-4,floor+4,lateral); // Across-stream throw, m.
            float drift=.77f*Sin(.009f*z)+.48f*Sin(.017f*z+.065f*k); // Regional bed warp, m.
            float band=S(87,132,h)*(1-S(.91f,1,t)); // Exposed cliff fraction.
            float notch=4.2f*N(z/24+3,Floor(h/49))+
                        3.5f*N(z/13-7,Floor(h/68)); // Buttress and notch setback, m.
            float x=-23-run+25*Sin(PI*t)*rib; // General mountainside easting, m.
            x-=cut*reach;
            x+=12.1f*debris-4.7f*water;
            x+=band*notch;
            x+=1.12f*N(z/19,h/27)*Sin(PI*t);
            x-=valley*136*t;
            h+=(drift+displacement)*S(.04f,.28f,t)*(1-S(.89f,1,t));
            if(t<=0)
            {
                x=-23;
                h=foot;
                north=z;
            }
            if(t>=1)
            {
                x=-23-(MountainRun(peak)-MountainRun(foot))*stretch-valley*136;
                h=peak;
                north=z;
            }
            float grassline=124+23*Sin(.011f*z)+18*N(z/92,13); // Regional grass limit, m.
            float streak=N((z+.04f*h)/13,h/89); // Downslope vegetation streak field.
            float meadow=(grassline-h)/23-.86f*water-1.84f*debris-
                         1.29f*ravine+.23f*streak; // Vegetation suitability.
            float exposure=S(.31f,.73f,N(z/32+8,h/13+21)); // Low rock emergence.
            float lowBed=1-S(.035f,.18f,Abs(Fr((h+.009f*z)/8.6f)-.5f)); // Low sill fraction.
            meadow-=1.1f*exposure*lowBed*S(30,75,h);
            float sediment=.34f-t+.89f*debris+.22f*ravine+
                           .11f*N(z/19,h/14); // Sediment field.
            float dry=.3f*streak-.58f*water-.19f*debris; // Alpine moisture field.
            float snow=SnowField(z,h,peak,stream,k); // Snow contour margin, m.
            if(t>=1||t<=0)snow=-20;
            return new Node{P=A(x,h,north),N=Y,
                F=new V(snow,meadow,meadow>=0?dry:sediment)};
        }

        // a,b,c are outward-wound mountain samples. k is the interval index.
        void MountainFace(Node a,Node b,Node c,int k)
        {
            V normal=V.Cross(b.P-a.P,c.P-a.P); // Oriented doubled area, m².
            if(normal.LengthSquared()<1e-8f)return;
            bool cliff=Strong(k)||Thin(k); // Exposed wall flag.
            bool shelf=Strong(k-1)||Thin(k-1); // Abrupt upper bench flag.
            if(cliff||shelf)
            {
                V outward=Unit(normal,Y); // Split geological facet normal.
                float blend=cliff?.91f:.79f; // Sharp contact weight.
                a.N=Unit(V.Lerp(a.N,outward,blend),outward);
                b.N=Unit(V.Lerp(b.N,outward,blend),outward);
                c.N=Unit(V.Lerp(c.N,outward,blend),outward);
                if(cliff)
                {
                    a.F.Y=Min(a.F.Y,-.08f);
                    b.F.Y=Min(b.F.Y,-.08f);
                    c.F.Y=Min(c.F.Y,-.08f);
                    a.F.Z=Min(a.F.Z,-.12f);
                    b.F.Z=Min(b.F.Z,-.12f);
                    c.F.Z=Min(c.F.Z,-.12f);
                }
            }
            string bed=Strong(k)?Birds:Thin(k)?Rock:Ash; // Aligned geological material.
            Cover(a,b,c,bed,true);
        }

        void Mountains()
        {
            Select(Pieces);
            mountain=true;
            List<float> columns=MountainColumns(); // Conforming drainage northings, m.
            int intervals=columns.Count-1; // Along-range interval count.
            int rows=Horizons.Length; // Shared contour count.
            Node[,] grid=new Node[intervals+1,rows+3]; // Mountain surface samples.
            for(int i=0;i<=intervals;i++) // i is the northing profile index.
            {
                float z=columns[i]; // Chart northing, m.
                int stream=Catchment(z); // Nearest stream index.
                float foot=Upland(0,z,0)+5.6f; // First mountain elevation, m.
                float peak=Summit(z); // Crest elevation, m.
                for(int j=0;j<rows;j++) // j is a shared geological contact index.
                    grid[i,j]=MountainPoint(z,Horizons[j],foot,peak,j,stream);
                Node top=grid[i,rows-1]; // Front summit sample.
                top.F=new V(-1,-1,-1);
                top.P+=A(-63,-3.3f,0);
                grid[i,rows]=top;
                top.P+=A(-118,-43,0);
                grid[i,rows+1]=top;
                top.P+=A(-117,-peak-12,0);
                grid[i,rows+2]=top;
            }
            for(int i=0;i<=intervals;i++) // i is a mountain profile index.
            for(int j=0;j<rows;j++) // j is a geological contact index.
            {
                int a=Math.Max(0,i-1),b=Math.Min(intervals,i+1); // Northing neighbours.
                int l=Math.Max(0,j-1),r=Math.Min(rows,j+1); // Height neighbours.
                Node q=grid[i,j]; // Current mountain sample.
                while(l>0&&V.DistanceSquared(grid[i,l].P,q.P)<.001f)l--;
                while(r<rows&&V.DistanceSquared(grid[i,r].P,q.P)<.001f)r++;
                V u=grid[b,j].P-grid[a,j].P; // Along-contour tangent, m.
                V v=grid[i,r].P-grid[i,l].P; // Uphill tangent, m.
                V normal=Unit(V.Cross(v,u),Y); // Background smooth normal.
                if(normal.Y<0)normal=-normal;
                q.N=normal;
                q.F.Y-=.71f*Sat((.57f-normal.Y)/.39f);
                grid[i,j]=q;
            }
            for(int i=0;i<intervals;i++) // i is a connected mountain strip index.
            {
                for(int j=0;j<rows-1;j++) // j is an aligned geological interval.
                {
                    Node a=grid[i,j],b=grid[i,j+1],c=grid[i+1,j+1],
                         d=grid[i+1,j]; // Regional bed corners.
                    MountainFace(a,b,c,j+1);
                    MountainFace(a,c,d,j+1);
                }
                for(int j=rows-1;j<rows+2;j++) // j is a summit and reverse-slope interval.
                    Quad(Ash,grid[i,j].P,grid[i,j+1].P,
                         grid[i+1,j+1].P,grid[i+1,j].P);
            }

            int m=0,n=0; // Mainland and mountain seam indices.
            while(m+1<mainlandFoot.Count||n<intervals)
            {
                bool advance=m+1<mainlandFoot.Count&&(n==intervals||
                    mainlandFoot[m+1].P.Z<=grid[n+1,0].P.Z); // Next seam point selection.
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

        // a,b are horizontal angles and width is an angular width, radians.
        static float Sector(float a,float b,float width)=>
            Bell(Atan2(Sin(a-b),Cos(a-b))/width);

        // a,b,c are outward-wound basalt samples.
        void StackFace(Node a,Node b,Node c)
        {
            if(Max(a.F.X,Max(b.F.X,c.F.X))>=0)
            {
                Cut(a,b,c,0,Wet,Rock);
                return;
            }
            V f=Unit(V.Cross(b.P-a.P,c.P-a.P),Y); // Flat fracture normal.
            if(f.Y>.29f&&Max(a.F.Y,Max(b.F.Y,c.F.Y))>0)
                Cut(a,b,c,1,Turf,Rock);
            else if(Max(a.F.Z,Max(b.F.Z,c.F.Z))>0)
                Cut(a,b,c,2,Ash,Rock);
            else Emit(Rock,a,b,c);
        }

        // c is slab base, u,v are horizontal unit axes and rx,rz are radii, m.
        // peak is summit height, lean is total displacement, m. id selects fractures.
        // crown selects a principal summit, green enables turf, slender selects a column.
        void Buttress(V c,V u,V v,float rx,float rz,float peak,V lean,
                      int id,bool crown,bool green=false,bool slender=false)
        {
            int slices=slender?8:Math.Max(13,(int)Ceiling(PI*(rx+rz)/1.48f)); // Meridian count.
            int rows=slender?8:Math.Max(10,(int)Ceiling(peak/1.31f)+3); // Height interval count.
            Node[,] p=new Node[slices,rows+1]; // Closed fractured slab skin.
            float orientation=Tau*H(id,10); // Joint orientation, radians.
            float bend=(H(id,11)-.5f)*.125f*peak; // Mid-height bend, m.
            float ledgeH=peak*(.31f+.34f*H(id,12)); // Lower ledge elevation, m.
            float ledgeA=Tau*H(id,13); // Lower ledge azimuth, radians.
            float otherH=peak*(.65f+.17f*H(id,14)); // Upper break elevation, m.
            float otherA=ledgeA+2.13f; // Upper break azimuth, radians.
            float wetH=2.3f+.64f*H(id,15); // Tidal band height, m.
            float crownDrop=slender?.57f:Min(5.7f,peak*.21f); // Crown fracture depth, m.
            int teeth=2+(int)(H(id,16)*3); // Unequal crown peak count.

            for(int i=0;i<slices;i++) // i is a fracture meridian index.
            {
                float angle=Tau*(i+.19f*H(id,i+49))/slices; // Meridian azimuth, radians.
                float a=angle+orientation; // Geological angular coordinate, radians.
                float rift=1-.13f*Sector(a,1.31f,.11f)-
                           .17f*Sector(a,4.89f,.13f); // Long joint depth fraction.
                float side=.89f+.13f*H(id,i+71)+.065f*Sin(3*a)+
                           .042f*Cos(5*a); // Persistent fracture width fraction.
                float notch=.5f+.5f*Cos(teeth*a+.61f*Sin(3*a)); // Crown cleft influence.
                float end=peak-crownDrop*(.12f+.56f*notch+
                          .22f*H(id,i+101)+.10f*Sector(a,.8f,.6f)); // Broken summit height, m.
                float strip=Sector(a,ledgeA,.53f); // Lower ledge influence.
                float strip2=Sector(a,otherA,.37f); // Upper ledge influence.
                for(int j=0;j<=rows;j++) // j is a vertical fracture row index.
                {
                    float t=j<=1?0:(j-1f)/(rows-1); // Above-water fraction.
                    float h=j==0?Bottom:j==1?0:peak*t-(peak-end)*S(.68f,1,t); // Fracture elevation, m.
                    if(j>1&&j<rows)
                        h+=.42f*(H(id*113+i,j+117)-.5f)*Sin(PI*t);
                    float wear=.54f+.46f*(1-t); // Radius persistence fraction.
                    float taper=slender?.93f-.23f*t:
                        .34f+.36f*(1-t)+.30f*(1-S(.02f,.34f,t)); // Concave exterior profile.
                    if(!crown&&!slender)taper*=1-.16f*S(.43f,1,t);
                    if(!slender)
                    {
                        float flare=.21f*Bell((t-.35f)/.24f); // Joining lower shoulder fraction.
                        float finish=Mix(.29f,.55f,H(id,173)); // Final crown radius multiplier.
                        taper*=(1+flare)*Mix(1,finish,S(.77f,1,t));
                        taper*=1-.18f*notch*S(.81f,1,t);
                    }
                    float fracture=slender?.034f:.071f; // Facet displacement strength.
                    float noise=fracture*(2*H(id*131+i,j+127)-1); // Local joint displacement.
                    float ledge=strip*(slender?.05f:1.68f/Max(rx,rz))*
                                (1-S(ledgeH-.56f,ledgeH+.24f,h))+
                                strip2*(slender?.04f:1.27f/Max(rx,rz))*
                                (1-S(otherH-.39f,otherH+.29f,h)); // Local ledge projection.
                    ledge*=1-S(.78f,.96f,t);
                    float r=taper*side*rift*(1+noise*wear)+ledge; // Section radius fraction.
                    if(j==0)r=1.22f*side*rift+ledge;
                    if(j==1)r=1.04f*side*rift+ledge;
                    float fan=.042f*Sin(3*a+id)*t; // Joint fan angle, radians.
                    V radial=u*(rx*Cos(angle+fan))+v*(rz*Sin(angle+fan)); // Section radius, m.
                    V shift=lean*(.72f*t+.28f*t*t)+u*bend*Sin(PI*t); // Lean and bend, m.
                    V point=c+shift+radial*r+Y*h; // Final fracture sample, m.
                    float wet=wetH+.32f*Sin(3*a+.24f*id)-h; // Wetting margin, m.
                    float moss=green?strip-.75f-Abs(h-ledgeH)*.53f:-1; // Turf suitability.
                    float stain=-1; // Deposit field.
                    if(!slender&&peak>23&&id%3!=1)
                    {
                        float drip=Sector(a,otherA+.12f,.21f); // Deposit width influence.
                        float length=1.14f+2.4f*H(id,i+241); // Runoff length, m.
                        stain=Min(drip-.56f,Min(otherH+.27f-h,h-otherH+length));
                    }
                    p[i,j]=new Node{P=point,N=default,F=new V(wet,moss,stain)};
                }
            }

            V summit=c+lean+Y*peak; // Preserved slab summit, m.
            V basePoint=c+Y*Bottom; // Buried slab base centre, m.
            V[] rim=new V[slices]; // Broken inner crown ring, m.
            for(int i=0;i<slices;i++) // i is a crown facet index.
            {
                V outer=p[i,rows].P; // Outer crown point, m.
                float f=.28f+.18f*H(id,i+277); // Inner crown radial fraction.
                rim[i]=V.Lerp(summit,outer,f);
                rim[i].Y=Min(peak-.04f,rim[i].Y-.34f*H(id,i+279));
            }
            for(int i=0;i<slices;i++) // i is a slab side index.
            {
                int k=(i+1)%slices; // Adjacent radial sample.
                for(int j=0;j<rows;j++) // j is a fracture interval index.
                {
                    Node a=p[i,j],b=p[i,j+1],d=p[k,j],e=p[k,j+1]; // Exterior facet samples.
                    if((i+j+id)%2==0)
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
                Quad(Rock,p[i,rows].P,rim[i],rim[k],p[k,rows].P);
                Tri(Rock,summit,rim[k],rim[i]);
                Tri(Wet,basePoint,p[i,0].P,p[k,0].P);
            }
        }

        // c is a ledge seat, u,v are horizontal unit axes, rx,rz are half-widths, m.
        // high is the crest height, m, and id selects the fracture pattern.
        void ReefBlock(V c,V u,V v,float rx,float rz,float high,int id)
        {
            const int sides=8; // Irregular ledge corner count.
            V[,] p=new V[sides,4]; // Toe, waterline, shoulder and cap positions, m.
            for(int i=0;i<sides;i++) // i is a fractured corner index.
            {
                float a=Tau*(i+.21f*H(id,i+431))/sides; // Local corner angle, radians.
                float r=.78f+.25f*H(id,i+433); // Radius irregularity fraction.
                V d=(u*rx*Cos(a)+v*rz*Sin(a))*r; // Elliptical radius vector, m.
                float h=Max(.24f,high*(.73f+.25f*H(id,i+437)+.14f*Cos(a))); // Cap elevation, m.
                p[i,0]=c+d*1.17f+Y*Bottom;
                p[i,1]=c+d;
                p[i,2]=c+d*(.85f+.09f*H(id,i+439))+Y*h*.53f;
                p[i,3]=c+d*(.49f+.25f*H(id,i+443))+Y*h;
            }
            for(int i=0;i<sides;i++) // i is a ledge side index.
            {
                int k=(i+1)%sides; // Next cap corner.
                Quad(Wet,p[i,0],p[i,1],p[k,1],p[k,0]);
                Quad(Wet,p[i,1],p[i,2],p[k,2],p[k,1]);
                Quad(high>1.16f?Rock:Wet,p[i,2],p[i,3],p[k,3],p[k,2]);
            }
            for(int i=1;i<sides-1;i++) // i is a cap triangulation index.
            {
                Tri(high>1.16f?Rock:Wet,p[0,3],p[i+1,3],p[i,3]);
                Tri(Wet,p[0,0],p[i,0],p[i+1,0]);
            }
        }

        // c is the chart stack foot, u,v are its horizontal axes and side selects the tooth.
        void BrokenFoot(V c,V u,V v,int side)
        {
            float radius=side==0?25:21; // Chart spray radius, m.
            int total=side==0?24:20; // Major breaker ledge count.
            for(int i=0;i<total;i++) // i is a major apron block index.
            {
                int seed=side*137+i+701; // Ledge variation index.
                float a=Tau*(i+.24f*H(seed,451))/total; // Radial angle, radians.
                V d=u*Cos(a)+v*Sin(a); // Radial unit direction.
                V t=V.Cross(d,Y); // Along-apron unit direction.
                float reach=.65f+.35f*H(seed,453); // Outer edge radius fraction.
                float width=2.12f+2.23f*H(seed,457); // Radial half-width, m.
                float length=1.47f+2.86f*H(seed,461); // Tangential half-length, m.
                float h=.61f+2.49f*H(seed,463); // Broken crest elevation, m.
                V p=c+d*(radius*reach-width*.83f); // Ledge centre, m.
                ReefBlock(p,d,t,width,length,h,seed);
                if(i%3!=0)
                {
                    V q=p-d*(2.64f+2.13f*H(seed,467))+t*.93f; // Inner fractured ledge seat, m.
                    ReefBlock(q,d,t,width*.84f,length*.89f,
                        .49f+2.13f*H(seed,469),seed+59);
                }
            }
            for(int i=0;i<4;i++) // i is the original local spray site index.
            {
                V p=BellWater.EN(BellWater.Reef)+BellPassage.Break(side*4+i); // Spray origin, m.
                V d=Unit(p-c,u),t=V.Cross(d,Y); // Shoreward and alongshore axes.
                ReefBlock(p-d*1.03f,d,t,1.46f,2.6f+.71f*H(i,side+471),
                    1.13f+1.07f*H(i,side+473),side*11+i+817);
            }
        }

        // c is the outer breaker centre, u,v are horizontal axes, id is the breaker index.
        void Skerry(V c,V u,V v,int id)
        {
            ReefBlock(c,u,v,3.47f,4.16f,1.62f,id+901);
            for(int i=0;i<6;i++) // i is a wave-worn ledge index.
            {
                float e=(H(id,i+481)-.5f)*5.43f; // Across-reef offset, m.
                float n=(i-2.5f)*2.96f; // Along-reef offset, m.
                V p=c+u*e+v*n; // Ledge centre, m.
                ReefBlock(p,u,v,1.21f+2.14f*H(id,i+487),
                    1.46f+1.38f*H(id,i+491),.41f+1.61f*H(id,i+493),
                    id*19+i+907);
            }
        }

        // c is the bundle seat, u,v are local unit axes, id is the bundle index.
        void Bundle(V c,V u,V v,int id)
        {
            for(int i=0;i<6;i++) // i is an individual column index.
            {
                float offset=(i-2.5f)*1.09f; // Along-bundle displacement, m.
                float h=7.3f+4.8f*H(id,i+9)+1.3f*Sin(i*.81f); // Column height, m.
                float width=.83f+.38f*H(id,i+23); // Column radius, m.
                V p=c+u*offset+v*(.55f*Sin(i*.99f)); // Embedded column foot, m.
                V lean=u*(.11f*h+.14f*offset)+v*(.52f+.11f*offset); // Fanning displacement, m.
                Buttress(p,u,v,width,width*.91f,h,lean,id*13+i,false,false,true);
            }
        }

        // side selects High or Low and reef is the chart hazard centre, m.
        void Stack(int side,V reef)
        {
            V c=reef+BellPassage.Foot(side); // Existing stack reference, m.
            V u=Soundings.Unit(164.58f); // Cross-track unit axis.
            V v=V.Cross(u,Y); // Along-track unit axis.
            BrokenFoot(c,u,v,side);
            if(side==0)
            {
                Buttress(c,u,v,10.8f,12.3f,42,7*u,30,true,true);
                Buttress(c-8.6f*u+1.8f*v,u,v,6.5f,8.2f,35.6f,
                    4.3f*u+1.05f*v,31,false,true);
                Buttress(c+3.2f*u+5.1f*v,u,v,8.5f,7.1f,30.8f,
                    4.9f*u-1.4f*v,32,false);
                Buttress(c-14.1f*u-2.8f*v,u,v,7.1f,8.3f,19.4f,
                    2.5f*u-.83f*v,33,false);
                Buttress(c-4.9f*u-8.2f*v,u,v,4.6f,5.7f,23.7f,
                    3.3f*u+.4f*v,34,false);
                Buttress(c+7.1f*u-6.2f*v,u,v,4.7f,5.6f,25.5f,
                    2.9f*u+.84f*v,35,false);
                Buttress(c-3.4f*u+11.4f*v,u,v,5.9f,4.8f,15.2f,
                    1.76f*u-1.13f*v,36,false);
                Buttress(c+12.4f*u+2.1f*v,u,v,3.9f,5.8f,13.7f,
                    -1.12f*u+.7f*v,37,false);
                Bundle(c-13.1f*u-8.8f*v,u,v,81);
            }
            else
            {
                Buttress(c,u,v,7.5f,9.5f,28,-3*u,42,true);
                Buttress(c+3.4f*u+3.9f*v,u,v,5.1f,5.6f,22.3f,
                    -2.42f*u-.67f*v,43,false);
                Buttress(c-4.8f*u+1.6f*v,u,v,4.1f,5.3f,21.1f,
                    -1.76f*u+.75f*v,44,false);
                Buttress(c+8.2f*u-1.5f*v,u,v,6.1f,6.3f,11.8f,
                    -1.51f*u+.79f*v,45,false);
                Buttress(c-2.1f*u-6.3f*v,u,v,3.9f,4.9f,15.2f,
                    -1.78f*u+.72f*v,46,false);
                Buttress(c+2.1f*u+9.1f*v,u,v,4.7f,4.2f,10.3f,
                    -.86f*u-1.21f*v,47,false);
                Buttress(c-8.6f*u-2.5f*v,u,v,3.8f,4.9f,8.6f,
                    .78f*u+.54f*v,48,false);
                Bundle(c+6.5f*u-6.4f*v,u,v,87);
            }
        }

        void Teeth()
        {
            V reef=BellWater.EN(BellWater.Reef); // Reef reference, chart m.
            Stack(0,reef);
            Stack(1,reef);
            for(int i=8;i<12;i++) // i is an existing outer spray index.
            {
                V p=reef+BellPassage.Break(i); // Existing breaker location, m.
                V u=Unit(p-reef,X),v=V.Cross(u,Y); // Radial and tangential unit axes.
                Skerry(p,u,v,i);
            }
        }

        // m is a material key, c is panel centre in m and n is outward unit normal.
        // w,h are full panel dimensions and relief is the outward offset, m.
        void Panel(string m,V c,V n,float w,float h,float relief=0)
        {
            V u=V.Cross(Y,n)*w*.5f,v=Y*h*.5f; // Panel half axes, m.
            c+=n*relief;
            Quad(m,c-u-v,c+u-v,c+u+v,c-u+v);
        }

        // c is window centre, n is outward unit normal, w,h are opening dimensions, m.
        // lit,broken,detailed select illumination, repairs and full joinery.
        void Window(V c,V n,float w,float h,bool lit,bool broken,bool detailed)
        {
            V u=V.Cross(Y,n); // Horizontal frame axis.
            float depth=detailed?.145f:.086f; // Reveal depth, m.
            float trim=detailed?.095f:.083f; // Frame width, m.
            V baseP=c+n*.042f,front=c+n*depth; // Glazing and trim planes, m.
            Panel(broken?Tar:lit?Lamp:Glass,baseP,n,w,h);
            for(int s=-1;s<=1;s+=2) // s is a frame side sign.
            {
                V side=u*s*w*.5f; // Vertical reveal offset, m.
                V end=Y*s*h*.5f; // Horizontal reveal offset, m.
                V a=baseP+side-Y*h*.5f,b=baseP+side+Y*h*.5f; // Back corners, m.
                V d=front+side-Y*h*.5f,e=front+side+Y*h*.5f; // Front corners, m.
                if(s>0)Quad(Stone,a,d,e,b);
                else Quad(Stone,a,b,e,d);
                V l=baseP+end-u*w*.5f,r=baseP+end+u*w*.5f; // Horizontal back corners, m.
                V f=front+end-u*w*.5f,g=front+end+u*w*.5f; // Horizontal front corners, m.
                if(s>0)Quad(Stone,l,r,g,f);
                else Quad(Stone,l,f,g,r);
                Panel(Lime,front+u*s*(w+trim)*.5f,n,trim,h+2*trim);
                Panel(Lime,front+Y*s*(h+trim)*.5f,n,w,trim);
            }
            Panel(Lime,front,n,.058f,h,.004f);
            if(detailed||h>1.5f)Panel(Lime,front+Y*h*.14f,n,w,.056f,.006f);
            if(detailed)
            {
                Slab(Lime,front-Y*(h*.5f+.09f),u*(w*.5f+.19f),Y*.055f,n*.119f);
                Slab(Lime,front+Y*(h*.5f+.12f),u*(w*.5f+.17f),Y*.051f,n*.09f);
            }
            if(broken)
            {
                for(int k=0;k<2;k++) // k is a repair board index.
                {
                    V p=front+n*(.042f+k*.027f)+Y*(k-.5f)*.34f; // Board centre, m.
                    Bar(Wood,p-u*w*.59f-Y*.12f,p+u*w*.59f+Y*.12f,.14f,.047f);
                }
            }
        }

        // c is the lower door centre, n is outward unit normal, w,h are dimensions, m.
        // rail selects an industrial sliding door.
        void Door(V c,V n,float w,float h,bool rail)
        {
            V u=V.Cross(Y,n); // Horizontal door axis.
            V p=c+Y*h*.5f; // Door panel centre, m.
            Panel(Tar,p,n,w+.19f,h+.13f,.041f);
            Panel(rail?Wood:Green,p,n,w,h,.067f);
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
            Panel(Iron,c+u*w*.33f+Y*1.02f,n,.21f,.06f,.13f);
        }

        // front,back are end eastings, n is centre northing, floor,eave,rise,span are m.
        // wall,roof are material keys, key is a variation index and works selects industrial detail.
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
                Box(Red,A(mid,(floor+4.31f)*.5f,n),length,4.31f-floor,span);
                Box(Old,A(mid,(4.31f+eave)*.5f,n),length,eave-4.31f,span);
            }
            else Box(wall,centre,length,height,span);
            Tri(salt?Old:wall,A(front,eave,n-half),A(front,ridge,n),A(front,eave,n+half));
            Tri(salt?Old:wall,A(back,eave,n+half),A(back,ridge,n),A(back,eave,n-half));
            if(works)
            {
                Box(Stone,A(mid,floor-.33f,n),length+.04f,.66f,span+.04f);
                if(!salt&&!plant)Box(Stone,A(mid,(floor-1)*.5f,n),length,floor+1,span);
            }
            for(int s=-1;s<=1;s+=2) // s is a roof side sign.
            {
                V edge=A(front,eave,n+s*half); // Front eave point, m.
                V top=A(front,ridge,n); // Front ridge point, m.
                V slope=Unit(edge-top,Z); // Roof fall direction.
                V normal=Unit(V.Cross(slope,X)*s,Y); // Upper roof normal.
                float run=V.Distance(top,edge); // Sloping roof length, m.
                float over=works?.24f:.17f; // Overhang, m.
                V centreRoof=(top+edge)*.5f-X*length*.5f+
                             slope*over*.5f+normal*.065f; // Roof sheet centre, m.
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
                    int sheets=(int)Ceiling(length/1.16f); // Sheet count.
                    for(int i=0;i<=sheets;i++) // i is a roof seam index.
                    {
                        float x=Mix(back,front,i/(float)sheets); // Seam easting, m.
                        float loss=.034f*H(key*37+i,s+17); // Damaged edge retreat, m.
                        V a=A(x,ridge,n)+normal*.144f; // Ridge seam end, m.
                        V b=A(x,eave,n+s*half)+slope*(over-loss)+normal*.144f; // Eave seam end, m.
                        Bar(i%11==0?Rust:Iron,a,b,.032f,.024f);
                    }
                    for(int j=0;j<2;j++) // j is a downpipe position index.
                    {
                        float x=j==0?back+.43f:front-.47f; // Downpipe easting, m.
                        V a=A(x,eave-.08f,n+s*(half+.19f)); // Pipe head, m.
                        V b=A(x,floor+.23f,n+s*(half+.115f)); // Pipe foot, m.
                        Bar(Iron,a,b,.125f);
                        Bar(Rust,b,b+Z*s*.29f-Y*.14f,.135f);
                        for(int k=0;k<3;k++) // k is a pipe collar index.
                            Box(Tar,V.Lerp(a,b,.17f+.32f*k),.19f,.065f,.17f);
                    }
                    int bays=Math.Max(2,(int)(length/3.6f)); // Long-wall window count.
                    for(int i=0;i<bays;i++) // i is a window bay index.
                    {
                        float x=Mix(back+1.85f,front-1.85f,i/(float)(bays-1)); // Bay easting, m.
                        bool damaged=(key*17+i*7+s+61)%23==0; // Glazing repair flag.
                        Window(A(x,eave-1.88f,n+s*half),Z*s,1.48f,1.46f,
                            (i+key+s+8)%13==0,damaged,false);
                    }
                    for(int i=0;i<5;i++) // i is a replacement panel index.
                    {
                        float x=Mix(back+1.4f,front-1.4f,H(key*31+i,s+201)); // Patch easting, m.
                        float w=.37f+.86f*H(key+i,82); // Patch width, m.
                        float h=.6f+1.46f*H(key+i,97); // Patch height, m.
                        float y=floor+.42f+h*.5f+H(key+i,62)*.74f; // Patch elevation, m.
                        Panel(salt?Red:i%2==0?Blue:Rust,
                            A(x,y,n+s*half),Z*s,w,h,.021f);
                    }
                }
                else
                {
                    int bays=length>17?5:2; // Residential window count.
                    for(int i=0;i<bays;i++) // i is a side window bay index.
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
                for(int s=-1;s<=1;s+=2) // s is a front corner sign.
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
                    for(int i=0;i<11;i++) // i is a faded lower board index.
                    {
                        float z=n-half+.34f+i*1.17f; // Strip northing, m.
                        float h=.24f+H(i,87)*.49f; // Paint loss height, m.
                        Panel(i%4==0?Wood:Old,A(front,1.12f+h*.5f,z),X,.084f,h,.034f);
                    }
                    Door(A(181.8f,floor,n-half),-Z,3.84f,3.19f,true);
                    Bar(Wood,A(back,4.36f,n-half-.082f),
                        A(front-.02f,4.36f,n-half-.082f),.14f,.16f);
                }
                else if(plant)
                {
                    Window(A(front,7.96f,302.73f),X,1.48f,1.55f,false,false,true);
                    Window(A(front,7.96f,311.17f),X,1.48f,1.55f,true,false,true);
                    Window(A(front,10.78f,308.25f),X,1.06f,1.17f,false,false,true);
                    Panel(Tar,A(front,2.53f,306),X,4.74f,3.74f,.012f);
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
                    float z=n+half+.84f; // Lean-to centre northing, m.
                    Box(wall,A(back+2.53f,floor+1.19f,z),4.63f,2.38f,1.78f);
                    Slab(roof,A(back+2.53f,floor+2.53f,z),X*2.44f,
                        A(0,.084f,.021f),A(0,-.27f,1.03f));
                    Panel(Wood,A(back+4.85f,floor+1.02f,z),X,.93f,2.04f,.02f);
                }
            }
        }

        void Chimney()
        {
            V c=A(154,0,315); // Kiln stack foot axis, m.
            const int sides=32; // Brick shaft radial segments.
            for(int j=0;j<9;j++) // j is a shaft construction course index.
            {
                float a=Mix(.65f,35.42f,j/9f),b=Mix(.65f,35.42f,(j+1)/9f); // Course limits, m.
                float r=Mix(2.35f,1.35f,j/9f),t=Mix(2.35f,1.35f,(j+1)/9f); // Course radii, m.
                Spin(Brick,c+Y*a,r,t,b-a,sides,false);
            }
            Spin(Tar,c+Y*35.4f,1.55f,1.57f,.6f,sides);
            Spin(Brick,c+Y*.65f,2.35f,2.34f,.42f,sides);
            for(int i=0;i<10;i++) // i is an iron binding hoop index.
            {
                float h=2.3f+i*3.43f; // Hoop elevation, m.
                float r=2.35f-(h-.65f)/34.77f+.046f; // Hoop radius, m.
                Spin(Iron,c+Y*h,r,r,.117f,sides,false);
            }
            for(int i=0;i<2;i++) // i is a navigation band index.
            {
                float h=29.2f+i*4; // Band centre elevation, m.
                float r=2.35f-(h-.55f-.65f)/34.77f+.061f; // Band lower radius, m.
                Spin(Lime,c+Y*(h-.55f),r,r-1.1f/34.77f,1.1f,sides,false);
            }
            for(int s=-1;s<=1;s+=2) // s is the ladder stile side.
                Bar(Iron,A(156.48f,1.21f,315+s*.31f),
                    A(155.56f,35.92f,315+s*.31f),.055f);
            for(int j=0;j<88;j++) // j is the ladder rung index.
            {
                float h=1.38f+.392f*j; // Rung elevation, m.
                float x=156.48f-(h-1.21f)*.92f/34.71f; // Taper-adjusted easting, m.
                Box(Iron,A(x,h,315),.055f,.048f,.68f);
            }
            for(int i=0;i<6;i++) // i is a ladder tie index.
            {
                float h=3+5.7f*i; // Tie elevation, m.
                float x=156.48f-(h-1.21f)*.92f/34.71f; // Ladder easting, m.
                Box(Iron,A(x-.084f,h,315),.25f,.09f,.88f);
            }
        }

        void Conveyor()
        {
            V feed=A(185,7.2f,306),outlet=A(198,3.35f,306); // Fixed axis endpoints, m.
            V d=Unit(outlet-feed,X); // Conveyor direction.
            V normal=Unit(V.Cross(Z,d),Y); // Conveyor upper normal.
            V mid=(feed+outlet)*.5f; // Conveyor centre, m.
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
                V c=A(152,2.6f,z); // Tank base centre, m.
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

        // row is a street index and z is chart northing, m.
        static float Road(int row,float z)=>
            20+19.2f*row+4.2f*Sin(z*.029f+.83f*row)+
            2.6f*Sin(z*.013f+row*.21f);

        // a,b are street centreline points and width is carriageway width, m.
        void Street(V a,V b,float width)
        {
            float length=V.Distance(a,b); // Plan length, m.
            int steps=Math.Max(1,(int)Ceiling(length/3.8f)); // Ground-following interval count.
            V side=Unit(V.Cross(Y,b-a),X)*width*.5f; // Half street width vector, m.
            for(int i=0;i<steps;i++) // i is a street interval index.
            {
                V p=V.Lerp(a,b,i/(float)steps),q=V.Lerp(a,b,(i+1f)/steps); // End centres, m.
                V l=p-side,r=p+side,u=q+side,v=q-side; // Carriageway corners, m.
                l.Y=TownHeight(l)+.13f;
                r.Y=TownHeight(r)+.13f;
                u.Y=TownHeight(u)+.13f;
                v.Y=TownHeight(v)+.13f;
                if(V.Cross(r-l,u-l).Y>0)Quad(Talus,l,r,u,v);
                else Quad(Talus,l,v,u,r);
            }
        }

        // front,back are house end eastings, z is northing, w is span, floor is elevation, m.
        void Foundation(float front,float back,float z,float w,float floor)
        {
            V[] p={A(front,0,z-w*.5f),A(back,0,z-w*.5f),
                   A(back,0,z+w*.5f),A(front,0,z+w*.5f)}; // Local plan corners, m.
            for(int i=0;i<4;i++) // i is a foundation corner index.
                p[i].Y=TownHeight(Place(p[i]))-1.51f;
            for(int i=0;i<4;i++) // i is a retaining-face index.
            {
                int k=(i+1)%4; // Following plan corner.
                V a=p[i],b=p[k]; // Embedded corners, m.
                V c=A(b.X,floor,b.Z),d=A(a.X,floor,a.Z); // Level top corners, m.
                Quad(Stone,a,b,c,d);
            }
            Quad(Stone,A(front,floor,z-w*.5f),A(back,floor,z-w*.5f),
                A(back,floor,z+w*.5f),A(front,floor,z+w*.5f));
        }

        // centre is the house plan centre in m, length,w,h,rise are building dimensions, m.
        // paint,roof are keys, seed is a variation index and turn selects shore-parallel ridge.
        void House(V centre,float length,float w,float h,float rise,
                   string paint,string roof,int seed,bool turn)
        {
            pivot=centre;
            turned=turn;
            float front=centre.X+length*.5f,back=centre.X-length*.5f; // Local end eastings, m.
            float floor=0; // Highest ground-supported floor, m.
            for(int s=-1;s<=1;s+=2) // s is an end sign.
            for(int t=-1;t<=1;t+=2) // t is a wall side sign.
            {
                V a=Place(centre+X*s*length*.5f+Z*t*w*.5f); // Chart corner, m.
                floor=Max(floor,TownHeight(a)+.29f);
            }
            Foundation(front,back,centre.Z,w,floor);
            Building(front,back,centre.Z,floor,floor+h,rise,w,paint,roof,seed+100,false);
            turned=false;
        }

        void Town()
        {
            V[] land=Chart(0); // Mainland polygon, chart m.
            string[] colours={White,Lime,Blue,White,Green,Lime,White,Blue,White,Green};
            // colours contains residential siding keys.
            int strong=0; // Number of saturated house colours already placed.
            for(int j=0;j<5;j++) // j is a hillside street index.
            {
                V previous=default; // Previous cable attachment, m.
                for(int k=0;k<12;k++) // k is a road section index.
                {
                    float z=186+17.6f*k; // Street section northing, m.
                    V a=A(Road(j,z),0,z),b=A(Road(j,z+17.6f),0,z+17.6f); // Road endpoints, m.
                    if(BellWater.Gap(a,land)<-3&&BellWater.Gap(b,land)<-3)
                        Street(a,b,3.68f);
                    if(k%2!=0)continue;
                    V p=a+X*2.13f; // Utility pole seat, m.
                    if(BellWater.Gap(p,land)>-5)continue;
                    p.Y=TownHeight(p);
                    V q=p+Y*(5.97f+.67f*H(j,k)); // Crossarm elevation, m.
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
                for(int k=0;k<13;k++) // k is a residential property index.
                {
                    int seed=43*j+k+1; // Property variation index.
                    bool hall=(j==1&&k==3)||(j==3&&k==9); // Civic hall location flag.
                    if((j==1&&k==4)||(j==3&&k==10))continue;
                    if(!hall&&H(seed,13)<.17f)continue;
                    float z=190+16.07f*k+3.6f*Sin(.91f*j)+
                            3.4f*(H(seed,19)-.5f)+(hall?6:0); // House northing, m.
                    bool turn=hall||H(seed,22)<.34f; // Ridge orientation flag.
                    float length=hall?22:9.05f+2.62f*H(seed,31); // House length, m.
                    float w=hall?12:6.92f+2.14f*H(seed,37); // House width, m.
                    float e=Road(j,z)-8.14f+2.7f*(H(seed,39)-.5f); // House centre easting, m.
                    V centre=A(e,0,z); // Property centre, m.
                    float halfX=(turn?w:length)*.5f; // Chart east half-span, m.
                    float halfZ=(turn?length:w)*.5f; // Chart north half-span, m.
                    if(e-halfX<.31f)continue;
                    if(BellWater.Gap(centre+X*(halfX+1.6f)+Z*halfZ,land)>-3||
                       BellWater.Gap(centre+X*(halfX+1.6f)-Z*halfZ,land)>-3)continue;
                    float h=hall?6.8f:3.31f+3.79f*H(seed,43); // Wall height, m.
                    float pitch=hall?3.2f:1.99f+2.07f*H(seed,53); // Ridge rise, m.
                    string paint=colours[(int)(H(seed,61)*colours.Length)]; // Wall material.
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
                        V a=centre+X*(halfX+1.2f)-Z*(halfZ+.86f); // Wall start, m.
                        V b=centre-X*halfX-Z*(halfZ+.86f); // Wall end, m.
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

        // x is the outer face easting and z0,z1 are the apron northings, m.
        void QuayFront(float x,float z0,float z1)
        {
            const int bays=9; // Main sea-facing pile bays.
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
                float drop=.035f+.104f*H(i,861); // Chipped edge depth, m.
                float bottom=.39f+drop; // Surviving concrete lower edge, m.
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
            float mid=(x0+end)*.5f,span=z1-z0; // Plan centre and width, m.
            float length=end-x0; // Structural deck length, m.
            Box(Stone,A(mid,.4325f,(z0+z1)*.5f),length,.435f,span);
            Box(Tar,A(mid,.096f,(z0+z1)*.5f),length-.04f,.28f,span-.08f);
            if(main)
            {
                Box(Stone,A(x1-.48f,.5925f,(z0+z1)*.5f),.72f,.115f,span);
                QuayFront(x1,z0,z1);
            }
            int bays=(int)Ceiling(length/3.85f); // Pile bay count.
            for(int s=-1;s<=1;s+=2) // s is the quay side sign.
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
                    float next=Mix(x0+.27f,end-.32f,(i+1f)/bays); // Next pile easting, m.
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
                for(int j=0;j<9;j++) // j is a ladder rung index.
                    Bar(Iron,A(x-.27f,-2.16f+j*.33f,z),A(x+.27f,-2.16f+j*.33f,z),.052f);
            }
            if(!main)
            {
                Box(Stone,A(x1-.12f,-2.68f,(z0+z1)*.5f),.24f,6.5f,span);
                for(int i=0;i<7;i++) // i is a slip end pile index.
                {
                    float z=Mix(z0+.24f,z1-.24f,i/6f); // End pile northing, m.
                    Spin(Wood,A(x1-.03f,Bottom,z),.21f,.19f,6.57f,8,false);
                    Spin(Wet,A(x1-.03f,-.71f,z),.23f,.22f,.92f,8,false);
                }
            }
        }

        void Stubs()
        {
            V[] land=Chart(0); // Mainland shoreline, chart m.
            for(int g=0;g<3;g++) // g is a remnant jetty group index.
            {
                int edge=g==0?10:g==1?11:12; // Original shoreline edge index.
                V a=land[edge],b=land[edge+1]; // Shore endpoints, m.
                V d=Unit(b-a,Z); // Alongshore direction.
                V n=Unit(V.Cross(d,Y),X); // Seaward unit direction.
                for(int i=0;i<7;i++) // i is the old timber stump index.
                {
                    float t=(g==0?.32f:g==1?.053f:.22f)+i*.027f; // Alongshore fraction.
                    V c=V.Lerp(a,b,t)+n*(.29f+.37f*H(g,i)); // Embedded stump centre, m.
                    float h=.38f+.63f*H(i,g+917); // Broken stump elevation, m.
                    if(c.Z>282&&c.Z<351)continue;
                    Spin(Wood,c+Y*Bottom,.148f,.137f,h-Bottom,7);
                    Spin(Wet,c-Y*.53f,.16f,.15f,.76f,7,false);
                }
            }
        }

        // pair selects the double diamond rather than the drum.
        void Buoy(bool pair)
        {
            Spin(Tar,A(0,-1.27f,0),.44f,1.12f,.84f,24);
            Spin(Wet,A(0,-.43f,0),1.12f,1.265f,.58f,28);
            Spin(Gold,A(0,.15f,0),1.265f,1.23f,.47f,28);
            Spin(Gold,A(0,.62f,0),1.23f,.94f,.22f,28);
            Spin(Rust,A(0,.121f,0),1.274f,1.274f,.061f,28,false);
            Spin(Iron,A(0,.81f,0),.94f,.94f,.078f,24);
            Spin(Gold,A(0,.87f,0),.78f,.76f,.066f,20);

            for(int i=0;i<12;i++) // i is a hull plate joint index.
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
                        V a=c+Y*.49f,b=c+u*.44f,d=c-Y*.49f,e=c-u*.44f; // Diamond corners, m.
                        Bar(Gold,a,b,.073f);
                        Bar(Gold,b,d,.073f);
                        Bar(Gold,d,e,.073f);
                        Bar(Gold,e,a,.073f);
                    }
                }
            }
            else
            {
                Bar(Gold,A(0,2.89f,0),A(0,3.41f,0),.078f);
                Spin(Gold,A(0,3.22f,0),.41f,.41f,.73f,16);
                Spin(Iron,A(0,3.21f,0),.426f,.426f,.046f,16,false);
                Spin(Gold,A(0,3.91f,0),.437f,.437f,.06f,16,false);
            }
        }

        void Tower()
        {
            V c=A(154,0,365); // Lighthouse chart axis, m.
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
                V d=D(i%2==0?.09f:-.22f); // Window outward unit direction.
                Window(c+d*r+Y*h,d,.72f,1.28f,i==2,false,true);
            }
            V doorDir=D(-1.03f); // Entrance outward unit direction.
            Door(c+doorDir*3.59f+Y*3.5f,doorDir,1.21f,2.31f,false);
            for(int i=0;i<4;i++) // i is an entrance step index.
            {
                V p=c+doorDir*(3.86f+i*.31f)+Y*(3.38f-.22f*i); // Step centre, m.
                Slab(Stone,p,V.Cross(Y,doorDir)*.89f,Y*.125f,doorDir*.23f);
            }
            for(int i=0;i<9;i++) // i is a gallery rust run index.
            {
                float a=Tau*(i+.17f)/9; // Run angle, radians.
                V n=D(a); // Outward normal.
                float h=.32f+.81f*H(i,601); // Rust run length, m.
                V p=c+n*2.17f+Y*24.69f; // Run origin, m.
                Bar(Rust,p,p-Y*h+n*(h*.073f),.032f,.017f);
            }
            for(int i=0;i<5;i++) // i is a render fracture index.
            {
                float a=Tau*(i+.33f)/5; // Fracture azimuth, radians.
                float h=7.1f+5.5f*H(i,903); // Fracture elevation, m.
                V n=D(a),u=V.Cross(Y,n); // Radial and tangent unit axes.
                V p=c+n*(3.6f-(h-3.5f)*.69f/10.5f+.007f)+Y*h; // Fracture origin, m.
                for(int j=0;j<4;j++) // j is a fracture segment index.
                {
                    V q=p-Y*.235f+n*.0154f+u*(H(i,j+601)-.5f)*.18f; // Segment end, m.
                    Bar(Stone,p,q,.014f);
                    p=q;
                }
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
            Quay(130,208.4f,283,317,true);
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
            for(int i=0;i<frames.Count;i++) // i is a close joinery return index.
            {
                Frame f=frames[i]; // Current panel return.
                if(f.Priority==0&&count+8<=Limit)CloseFrame(f,true);
            }
            for(int pass=0;pass<4;pass++) // pass is the stone placement priority.
            for(int i=0;i<stones.Count;i++) // i is a candidate stone index.
            {
                Site s=stones[i]; // Current loose stone placement.
                if(s.Priority!=pass)continue;
                if(count+16>Limit-6800)break;
                Boulder(s);
            }
            for(int i=0;i<frames.Count;i++) // i is a distant joinery return index.
            {
                Frame f=frames[i]; // Current panel return.
                if(f.Priority==1&&count+4<=Limit)CloseFrame(f,false);
            }

            frames.Clear();
            stones.Clear();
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

            // r,g,b are sRGB byte values.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // t is a periodic phase, cycles.
            static float Line(float t)=>Abs(Fr(t+.5f)-.5f);

            // u,v are texture repeats and sx,sy are integer lattice periods.
            static float Period(float u,float v,int sx,int sy)
            {
                float x=Fr(u)*sx,y=Fr(v)*sy; // Wrapped lattice coordinates, cells.
                int i=(int)x,j=(int)y; // Lower lattice indices.
                int k=(i+1)%sx,l=(j+1)%sy; // Wrapped neighbour indices.
                i%=sx;
                j%=sy;
                x=Fr(x);
                y=Fr(y);
                x=x*x*(3-2*x);
                y=y*y*(3-2*y);
                return Mix(Mix(H(i,j),H(k,j),x),Mix(H(i,l),H(k,l),x),y);
            }

            static class Detail
            {
                internal static readonly float[] Grain=new float[Size*Size]; // Grain fraction.
                internal static readonly float[] Fine=new float[Size*Size]; // Fine texture fraction.
                internal static readonly float[] Chip=new float[Size*Size]; // Flake fraction.
                internal static readonly float[] Wear=new float[Size*Size]; // Wear fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Runoff fraction.
                internal static readonly float[] Layer=new float[Size*Size]; // Bedding fraction.
                internal static readonly float[] Tuft=new float[Size*Size]; // Cushion fraction.
                internal static readonly float[] Blade=new float[Size*Size]; // Fibre fraction.
                internal static readonly float[] Crack=new float[Size*Size]; // Fracture coverage.
                internal static readonly float[] Joint=new float[Size*Size]; // Joint coverage.
                internal static readonly float[] Stain=new float[Size*Size]; // Streak coverage.

                static Detail()
                {
                    for(int j=0;j<Size;j++) // j is a texture row, pixels.
                    for(int i=0;i<Size;i++) // i is a texture column, pixels.
                    {
                        int q=j*Size+i; // Texel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Sample coordinates, repeats.
                        float w=Period(u+.13f,v+.37f,17,19); // Primary warp fraction.
                        float z=Period(u+.61f,v+.04f,39,43); // Secondary warp fraction.
                        float a=u+.015f*(w-.5f)+.006f*(z-.5f); // Perturbed U, repeats.
                        float b=v+.018f*(z-.5f)+.009f*(w-.5f); // Perturbed V, repeats.
                        float fine=Period(a,b,157,149); // Fine roughness field.
                        float chip=Period(a+.17f,b+.07f,67,71); // Flaking field.
                        float wear=Period(a+.34f,b+.81f,29,31); // Weathering field.
                        float rain=Period(u+.003f*z,v,173,13); // Narrow runoff field.
                        float split=Line(17*u+3*v+.35f*w+.16f*z+.052f*fine); // Oblique seam distance.
                        float bed=Line(13*v+.23f*w+.13f*wear+.04f*fine); // Horizontal seam distance.
                        Grain[q]=H(i+703,j+312);
                        Fine[q]=fine;
                        Chip[q]=chip;
                        Wear[q]=wear;
                        Rain[q]=rain;
                        Layer[q]=Period(a,b,43,193);
                        Tuft[q]=Period(a+.18f,b+.41f,37,39);
                        Blade[q]=Period(a+.002f*wear,b,337,111);
                        Crack[q]=(1-S(.012f,.062f,split))*S(.27f,.74f,wear);
                        Joint[q]=(1-S(.01f,.056f,bed))*S(.29f,.68f,chip);
                        Stain[q]=.57f*Period(u+.003f*w,v,119,7)+
                                 .43f*Period(u+.006f*z,v,47,11);
                    }
                }
            }

            // surface is one of the registered material keys.
            public Maps(string surface)
            {
                int id=Array.IndexOf(Surfaces,surface); // Material table index.
                if(id<0)throw new ArgumentException("Unknown Bell Bank surface.",nameof(surface));
                V[] palette={
                    RGB(52,53,52),RGB(59,60,58),RGB(32,36,34),RGB(91,82,70),
                    RGB(69,76,51),RGB(82,83,58),RGB(65,73,52),RGB(187,194,195),
                    RGB(47,48,46),RGB(128,52,41),RGB(143,67,57),RGB(91,117,127),
                    RGB(57,67,72),RGB(211,208,192),RGB(100,121,108),RGB(173,180,174),
                    RGB(203,154,43),RGB(85,67,53),RGB(88,91,85),RGB(75,82,82),
                    RGB(37,55,65),RGB(66,49,43),RGB(135,62,43),RGB(29,33,34)
                }; // Base material albedos, normalised sRGB.
                V baseColour=palette[id]; // Selected material albedo.
                float[] depth=new float[Size*Size]; // Surface displacement, m.
                float scale=Scale(surface); // Physical texture repeat, m.

                for(int j=0;j<Size;j++) // j is a texture row, pixels.
                for(int i=0;i<Size;i++) // i is a texture column, pixels.
                {
                    int q=j*Size+i,k=q*4; // Texel and byte indices.
                    float u=(i+.5f)/Size,v=(j+.5f)/Size; // Sample coordinates, repeats.
                    float g=Detail.Grain[q],f=Detail.Fine[q]; // Grain and small texture fields.
                    float chip=Detail.Chip[q],wear=Detail.Wear[q]; // Flaking and wear fields.
                    float rain=Detail.Rain[q],layer=Detail.Layer[q]; // Runoff and bedding fields.
                    float blade=Detail.Blade[q],tuft=Detail.Tuft[q]; // Fibre and vegetation fields.
                    float crack=Detail.Crack[q],joint=Detail.Joint[q]; // Fracture cover fractions.
                    float stain=Detail.Stain[q]; // Long vertical streak field.
                    float grain=.28f*g+.32f*f+.23f*chip+.17f*wear; // Composite grain fraction.
                    float rust=S(.56f,.79f,.39f*rain+.26f*wear+.21f*stain+.14f*g); // Oxidation cover.
                    float h=0,metal=0,ao=1,gloss=.22f; // Relief in m and mask fractions.
                    V colour=baseColour; // Current normalised sRGB colour.

                    switch(id)
                    {
                        case 0:
                        case 1:
                        case 2:
                        case 3:
                        case 8:
                        {
                            float pits=S(.68f,.88f,.42f*chip+.37f*f+.21f*g); // Basalt vesicles.
                            float lichen=S(.65f,.81f,.4f*tuft+.29f*wear+.18f*chip+.13f*f); // Lichen fraction.
                            float seam=.59f*crack+.41f*joint; // Combined joint coverage.
                            float value=.99f+.28f*(chip-.5f)+.29f*(wear-.5f)+
                                .24f*(layer-.5f)+.19f*(f-.5f)+.15f*(g-.5f)-
                                .38f*seam-.15f*pits; // Mineral brightness multiplier.
                            colour=baseColour*value;
                            colour=V.Lerp(colour,RGB(104,79,57),rust*(id==3?.39f:.17f));
                            colour=V.Lerp(colour,RGB(105,102,72),lichen*(id==2?.09f:.28f));
                            h=.023f*(chip-.5f)+.016f*(wear-.5f)+.013f*(layer-.5f)+
                              .008f*(f-.5f)+.004f*(g-.5f)-.023f*seam-.014f*pits;
                            ao=.96f-.42f*seam-.26f*pits;
                            gloss=.13f+.13f*rain+.055f*f;
                            if(id==2)
                            {
                                float kelp=S(.37f,.72f,.39f*rain+.32f*chip+.29f*wear); // Algal coverage.
                                colour=V.Lerp(colour,RGB(41,47,32),kelp*.49f);
                                gloss=.49f+.27f*rain-.076f*chip;
                                h*=.75f;
                            }
                            if(id==3)
                            {
                                float gravel=S(.35f,.77f,.45f*chip+.31f*f+.24f*wear); // Loose clast fraction.
                                h+=.022f*(gravel-.5f);
                                colour*=.83f+.32f*gravel;
                                gloss=.13f+.1f*rain;
                            }
                            if(id==8)
                            {
                                float run=S(.68f,.89f,.61f*stain+.23f*rain+.16f*wear); // Mineral runoff fraction.
                                float speck=S(.76f,.93f,.46f*chip+.37f*f+.17f*g); // Deposit flecks.
                                float cover=Sat(.31f*run+.19f*speck); // Deposit coverage.
                                colour=V.Lerp(colour,RGB(127,126,113)*(.8f+.33f*grain),cover);
                                h+=.004f*cover;
                                gloss=Mix(gloss,.15f,cover);
                            }
                            break;
                        }
                        case 4:
                        case 5:
                        case 6:
                        {
                            float straw=S(.55f,.79f,.37f*blade+.29f*tuft+.21f*chip+.13f*g); // Dead stems.
                            float soil=S(.65f,.83f,.4f*wear+.34f*chip+.26f*f); // Peat exposure.
                            float clump=.47f*tuft+.27f*chip+.26f*blade; // Tussock coverage.
                            colour*=.74f+.33f*clump+.16f*blade+.13f*(g-.5f);
                            colour=V.Lerp(colour,RGB(119,106,72)*(.83f+.28f*grain),
                                straw*(id==5?.48f:.34f));
                            colour=V.Lerp(colour,RGB(67,58,45),soil*.65f);
                            h=.038f*(tuft-.5f)+.021f*(chip-.5f)+.014f*(blade-.5f)+
                              .006f*(g-.5f)-.013f*soil;
                            ao=.66f+.31f*clump;
                            gloss=id==6?.21f+.15f*rain:.105f+.087f*rain;
                            break;
                        }
                        case 7:
                        {
                            float grit=S(.64f,.89f,.48f*f+.27f*chip+.25f*g); // Embedded ash coverage.
                            colour*=.93f+.11f*wear+.07f*f-.08f*grit;
                            colour=V.Lerp(colour,RGB(137,139,132),grit*.43f);
                            h=.018f*(chip-.5f)+.009f*(f-.5f)+.004f*(g-.5f);
                            ao=.89f+.1f*grain;
                            gloss=.29f+.21f*rain;
                            break;
                        }
                        case 9:
                        case 10:
                        case 17:
                        {
                            bool horizontal=id==10; // Clapboard orientation flag.
                            float a=horizontal?v:u,b=horizontal?u:v; // Across and along-board coordinates.
                            int boards=id==17?12:16; // Boards per texture repeat.
                            float p=a*boards; // Board phase, cycles.
                            int board=(int)Floor(p); // Board index.
                            float seam=1-S(.012f,.057f,Line(p)); // Joint coverage.
                            float lip=horizontal?Fr(p):0; // Clapboard bevel fraction.
                            float dx=Line(p-.19f),dy=Line(b*4); // Nail offsets, cycles.
                            float nail=1-S(.00073f,.0037f,dx*dx+dy*dy); // Nail coverage.
                            float tint=H(board,817); // Paint variation.
                            float vein=.5f+.5f*Sin(Tau*(119*a+.24f*wear+.08f*chip)); // Growth rings.
                            float peel=S(.61f,.84f,.33f*wear+.32f*chip+.21f*f+.14f*g); // Paint loss.
                            float leak=S(.48f,.76f,.53f*stain+.34f*rain+.13f*wear); // Rust runoff.
                            colour*=.72f+.22f*tint+.09f*vein+.14f*grain+.09f*rain-.33f*seam;
                            if(id!=17)
                            {
                                colour=V.Lerp(colour,RGB(128,104,83),peel*.71f);
                                colour=V.Lerp(colour,RGB(94,47,31),leak*.29f);
                            }
                            else colour=V.Lerp(colour,RGB(51,43,37),rain*.36f);
                            colour=V.Lerp(colour,RGB(67,54,43),nail);
                            h=.0024f*(vein-.5f)+.002f*(grain-.5f)-
                              .008f*seam+.004f*lip+.0017f*nail-.002f*peel;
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
                            float end=1-S(.004f,.022f,Line(2*v)); // Sheet end fraction.
                            float dx=Line(6*u),dy=Line(4*v); // Fastener offsets, cycles.
                            float bolt=1-S(.00044f,.0028f,dx*dx+dy*dy); // Bolt coverage.
                            float edge=Max(lap,end); // Exposed edge fraction.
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
                            float craze=crack*.82f*S(.29f,.71f,wear); // Render fracture fraction.
                            colour*=.91f+.13f*grain+.06f*wear-.11f*leak-.17f*craze;
                            colour=V.Lerp(colour,id==13?RGB(113,111,99):RGB(71,70,64),
                                          spall*(id==13?.63f:.61f));
                            colour=V.Lerp(colour,RGB(122,78,53),rust*(id==13?.18f:.32f));
                            h=.0054f*(chip-.5f)+.0029f*(f-.5f)+.0017f*(g-.5f)-
                              .0046f*spall-.0034f*craze;
                            ao=1-.22f*spall-.28f*craze;
                            gloss=.16f+.13f*rain;
                            break;
                        }
                        case 16:
                        case 19:
                        {
                            float scrape=S(.62f,.81f,.43f*wear+.26f*f+.18f*chip+.13f*g); // Abrasion.
                            float oxid=Sat(.77f*rust+.31f*scrape); // Surface oxidation.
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
                            float film=S(.39f,.78f,.49f*rain+.28f*stain+.23f*wear); // Salt film fraction.
                            colour=V.Lerp(baseColour,RGB(78,91,92),film*.64f);
                            h=.00014f*(f-.5f);
                            gloss=.87f-.29f*film;
                            ao=.94f;
                            break;
                        }
                        case 21:
                        {
                            float course=v*30; // Brick course coordinate, cycles.
                            int row=(int)Floor(course); // Course index.
                            float brick=u*10+(row%2)*.5f; // Brick coordinate, cycles.
                            int column=(int)Floor(brick)%10; // Wrapped brick index.
                            float mortar=1-Min(S(.028f,.095f,Line(course)),
                                              S(.014f,.052f,Line(brick))); // Mortar coverage.
                            float firing=H(column,row); // Firing variation.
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

                float dz=2*scale/Size; // Physical derivative separation, m.
                for(int j=0;j<Size;j++) // j is the texture row, pixels.
                {
                    int up=((j+1)%Size)*Size,down=((j+Size-1)%Size)*Size; // Wrapped row offsets.
                    for(int i=0;i<Size;i++) // i is the texture column, pixels.
                    {
                        int q=j*Size+i,k=q*4; // Texel and byte indices.
                        float dx=depth[j*Size+(i+Size-1)%Size]-
                                 depth[j*Size+(i+1)%Size]; // Across-map relief difference, m.
                        float dy=depth[down+i]-depth[up+i]; // Along-map relief difference, m.
                        V normal=Unit(new V(dx,dy,dz),Z); // Tangent-space unit normal.
                        Normal[k]=Byte(.5f+.5f*normal.X);
                        Normal[k+1]=Byte(.5f+.5f*normal.Y);
                        Normal[k+2]=Byte(.5f+.5f*normal.Z);
                        Normal[k+3]=255;
                    }
                }
            }
        }
    }
}
