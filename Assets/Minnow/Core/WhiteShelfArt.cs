using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // The White Shelf's scenery: snowy hills, cliffs, sea stacks and the working harbor. The scanned rock is in WhiteShelfScans.cs.
    // World Y is elevation. All geometric distances are metres.
    public sealed partial class WhiteShelfArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.

        public const string Rock="Andesite"; // Volcanic rock material key.
        const string Dark="BlackBluff";     // Recessed fracture material key.
        const string Wet="WetCobbles";      // Intertidal stone material key.
        const string Gravel="StormGravel";  // Gravel material key.
        public const string Snow="PackedSnow"; // Sheltered snow material key.
        const string Crust="WindCrust";     // Hard snow material key.
        const string Grass="BentGrass";     // Winter grass material key.
        const string Birds="BirdWash";      // Stained rock material key.
        const string Wood="DockTimber";     // Weathered wood material key.
        const string Pile="Pitch";          // Treated timber material key.
        const string Steel="Galvanized";    // Structural steel material key.
        const string Siding="ColdSheet";    // Corrugated siding material key.
        const string Blue="MarineRoof";     // Roofing material key.
        const string Glass="ColdGlass";     // Window glass material key.
        const string Rubber="Fender";       // Rubber material key.
        const string Rust="PotIron";        // Oxidized steel material key.
        const string Rope="Sisal";          // Weathered rope material key.
        const string Orange="Signal";       // Orange float material key.
        const string Ivory="OldWhite";      // Pale trim material key.
        const string Red="Freight";         // Faded red sheet material key.
        const string Black="TarPot";        // Empty net material key.
        const string Thin="ThinSnow";       // Grass in scoured snow material key.
        const string Dust="SnowTips";       // Sparse grass and mineral tips material key.
        const string Scree="SnowScree";     // Buried stone material key.
        const string Shingle="DampShingle"; // Mixed damp gravel material key.
        const string Cord="GreyCord";       // Gray synthetic twine material key.
        const string Ochre="OldTwine";      // Weathered orange twine material key.
        const string Road="Ploughed";       // Compacted yard material key.
        const string Zinc="OldZinc";        // Pale blue-gray sheet material key.
        const string Green="OldGreen";      // Muted green-gray sheet material key.

        public static readonly string[] Surfaces={
            Rock,Dark,Wet,Gravel,Snow,Crust,Grass,Birds,
            Wood,Pile,Steel,Siding,Blue,Glass,Rubber,Rust,
            Rope,Orange,Ivory,Red,Black,Thin,Dust,
            Scree,Shingle,Cord,Ochre,Road,Zinc,Green
        }; // Non-emissive material keys in generation order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.

        const float Turn=2*PI; // Full revolution, radians.
        const float Bed=-6.05f; // Submerged termination, m.
        const float Deck=.65f; // Walking surface elevation, m.
        const float Yard=.84f; // Finished yard elevation, m.
        const float Cell=124; // Horizontal mesh bucket width, m.
        const int Target=392000; // Preferred triangle count.
        const int Limit=398000; // Absolute triangle count.

        const int Reserve=56000; // Reserved loose geometry allocation, triangles.
        const int BluffRows=6; // Ordinary snow bank intervals.
        const int WallRows=7; // Intervals of the plain tower wall under the scans.
        const int CollarRows=3; // Snow transition intervals.
        const int BinWidth=128; // Height index width, cells.
        const int BinHeight=96; // Height index height, cells.
        const float BinSize=16; // Height index cell width, m.

        public sealed class Piece
        {
            public string Surface; // Material key.
            public List<V> Points=new List<V>(); // Positions, world m.
            public List<V> Normals=new List<V>(); // Unit shading normals.
            public List<UV> Uv=new List<UV>(); // Texture coordinates, repeats.
            public List<float> Cover=new List<float>(); // Snow lying on each corner, 0 to 1. Only scanned rock has it; the shader blends PackedSnow in.
            internal V Low,High; // World bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Spatial mesh streams.
        public readonly V[] LampPoints=new V[16]; // Floodlight centres, world m.

        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>(); // Active material and cell buckets.
        readonly List<HeightFace> groundFaces=new List<HeightFace>(205000); // Ground triangles.
        readonly List<int>[] bins=new List<int>[BinWidth*BinHeight]; // Height lookup cells.
        readonly List<StoneSite> mountainSites=new List<StoneSite>(); // Lower mountain stone sites.
        readonly List<StoneSite> fanSites=new List<StoneSite>(); // Exposed talus band sites.
        readonly List<V> shore=new List<V>(); // Mainland waterline, m.
        readonly List<V> spitEdge=new List<V>(); // Spit waterline, m.
        readonly List<V> back=new List<V>(); // Rear terrain edge, m.
        readonly List<V> first=new List<V>(); // Southern termination, m.
        readonly List<V> last=new List<V>(); // Northern termination, m.
        readonly Mark[] clipA=new Mark[12]; // First contour polygon buffer.
        readonly Mark[] clipB=new Mark[12]; // Second contour polygon buffer.
        readonly Mark[] clipC=new Mark[12]; // Lower contour polygon buffer.
        readonly Mark[] windA=new Mark[12]; // Wind contour source buffer.
        readonly Mark[] windB=new Mark[12]; // Wind crust buffer.
        readonly Mark[] windC=new Mark[12]; // Sheltered snow buffer.

        readonly float[] scans; // Shapes of the scanned rock as numbers, or null.
        int triangles; // Completed triangle count.
        bool recording; // Ground indexing flag.

        // e,n are chart coordinates, m.
        static V P(float e,float n)=>WhiteShelf.P(e,n);

        // p is a world position, m. Return horizontal projection, m.
        static V Flat(V p)=>new V(p.X,0,p.Z);

        // x is a fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b share units. t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x share units. Return a smooth fraction.
        static float Ease(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Normalized interval coordinate.
            return t*t*(3-2*t);
        }

        // x is a periodic coordinate, cycles.
        static float Frac(float x)=>x-Floor(x);

        // a,b are integer counts or indices.
        static int Bigger(int a,int b)=>a>b?a:b;

        // a,b are integer counts or indices.
        static int Smaller(int a,int b)=>a<b?a:b;

        // a,b are integer sample indices. Return a deterministic fraction.
        static float H(int a,int b)
        {
            unchecked
            {
                uint h=(uint)a*0x9e3779b1u+(uint)b*0x85ebca77u+
                       0x57ab8d13u; // Mixed seed bits.
                h^=h>>16;
                h*=0x7feb352du;
                h^=h>>15;
                h*=0x846ca68bu;
                h^=h>>16;
                return (h&0xffffffu)/16777216f;
            }
        }

        // a,b are sample indices. Return a signed fraction.
        static float R(int a,int b)=>2*H(a,b)-1;

        // v is a direction. fallback is a unit direction for zero input.
        static V Unit(V v,V fallback)
        {
            float q=v.LengthSquared(); // Squared vector magnitude.
            return q>1e-15f?v/Sqrt(q):fallback;
        }

        // a is a compass bearing, radians.
        static V Rad(float a)=>new V(Sin(a),0,Cos(a));

        // x,z are lattice coordinates, cells. seed identifies the field.
        static float Noise(float x,float z,int seed)
        {
            int i=(int)Floor(x),j=(int)Floor(z); // Lower lattice indices.
            float a=Frac(x),b=Frac(z); // Interpolation fractions.
            a=a*a*(3-2*a);
            b=b*b*(3-2*b);
            int k=seed+j*7919; // Lower row seed.
            return Mix(Mix(R(i,k),R(i+1,k),a),
                       Mix(R(i,k+7919),R(i+1,k+7919),a),b);
        }

        // p is a world point, m. w is field correlation distance, m.
        // seed identifies an independent field.
        static float F(V p,float w,int seed)=>
            Noise((p.X+.291f*p.Z)/w,(p.Z-.243f*p.X)/w,seed);

        // p is a world point, m. w,h are correlation distances, m.
        // seed identifies a three-dimensional field.
        static float StoneField(V p,float w,float h,int seed)
        {
            float y=p.Y/h; // Vertical coordinate, cells.
            int j=(int)Floor(y); // Lower vertical cell.
            float t=Frac(y); // Vertical interpolation fraction.
            t=t*t*(3-2*t);
            float a=(p.X+.31f*p.Z+.21f*p.Y)/w; // First rock coordinate, cells.
            float b=(p.Z-.17f*p.X-.13f*p.Y)/w; // Second rock coordinate, cells.
            return Mix(Noise(a,b,seed+j*967),Noise(a,b,seed+(j+1)*967),t);
        }

        // x is an offset, m. width is characteristic radius, m.
        static float Bell(float x,float width)
        {
            float q=x/width; // Normalized offset.
            return Exp(-q*q);
        }

        // p is a world rock position, m. size is geological scale.
        // seed selects a fracture family. code receives its cell identifier.
        static float JointDepth(V p,float size,int seed,out int code)
        {
            float x=(p.X+.274f*p.Z)/size; // First rotated coordinate, m.
            float z=(p.Z-.274f*p.X)/size; // Second rotated coordinate, m.
            float y=p.Y/size; // Scaled elevation, m.
            float warp=1.17f*Noise(x/17,z/17,seed+1)+
                       .39f*Noise(x/6,z/6,seed+2); // Bedding offset, m.
            float bed=y-.134f*x+.042f*z+warp; // Inclined bedding elevation, m.
            float folded=bed+.91f*Sin(.349f*bed)+.51f*Sin(.73f*bed); // Fracture ordinate, m.
            int layer=(int)Floor(folded/5.17f); // Bedding interval index.
            float w=3.13f+3.73f*H(layer,seed+3); // Primary spacing, m.
            float d=3.51f+4.28f*H(layer,seed+4); // Secondary spacing, m.
            float u=x+.16f*y*R(layer,seed+5)+13*R(layer,seed+6); // Staggered coordinate, m.
            float v=z+.19f*y*R(layer,seed+7)+11*R(layer,seed+8); // Second coordinate, m.
            int i=(int)Floor((u+.36f*Sin(.49f*u))/w); // Primary block index.
            int j=(int)Floor((v+.41f*Sin(.42f*v))/d); // Secondary block index.
            code=unchecked(i*73856093^j*19349663^layer*83492791^seed);
            return 2.6f*H(code,seed+9);
        }

        // s is a material key. Return physical repeat distance, m.
        static float Scale(string s)
        {
            switch(s)
            {
                case Snow:case Crust:return 14.4f;
                case Thin:case Dust:return 12.1f;
                case Scree:return 10.7f;
                case Rock:case Dark:case Birds:return 6.8f;
                case Wet:return 2.7f;
                case Gravel:case Shingle:return 2.3f;
                case Grass:return 3.8f;
                case Siding:case Blue:case Red:case Zinc:case Green:return 3.6f;
                case Wood:return 3.2f;
                case Pile:return 1.6f;
                case Rubber:return .92f;
                case Rope:case Cord:case Ochre:return .39f;
                case Rust:return .77f;
                case Black:return 2.1f;
                case Road:return 4.7f;
                default:return 1.7f;
            }
        }

        // p is a position, m. normal is a projection direction.
        // s is a material key. Return texture coordinates, repeats.
        static UV Project(V p,V normal,string s)
        {
            float x=Abs(normal.X),y=Abs(normal.Y),z=Abs(normal.Z); // Projection weights.
            float k=Scale(s); // Repeat distance, m.
            if(y>=Max(x,z))return new UV(p.X+.173f*p.Z,p.Z-.173f*p.X)/k;
            float u=x>z?p.Z:p.X; // Horizontal coordinate, m.
            float v=p.Y; // Vertical coordinate, m.
            if(s==Rock || s==Dark || s==Wet)v+=.119f*p.X-.083f*p.Z;
            return new UV(u,v)/k;
        }

        struct HeightFace
        {
            internal V A,B,C; // Ground triangle corners, world m.
            internal float West,East,South,North; // Plan bounds, world m. They rule out most triangles without a division.
        }

        // p is a world position, m. Return linear lookup cell index.
        static int Bin(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            int x=Smaller(BinWidth-1,Bigger(0,(int)Floor(en.X/BinSize))); // East cell.
            int z=Smaller(BinHeight-1,Bigger(0,(int)Floor(en.Z/BinSize))); // North cell.
            return z*BinWidth+x;
        }

        // a,b,c are upward ground corners, m.
        void Index(V a,V b,V c)
        {
            int id=groundFaces.Count; // New ground triangle index.
            groundFaces.Add(new HeightFace{A=a,B=b,C=c,
                West=Min(a.X,Min(b.X,c.X))-.001f,East=Max(a.X,Max(b.X,c.X))+.001f,
                South=Min(a.Z,Min(b.Z,c.Z))-.001f,North=Max(a.Z,Max(b.Z,c.Z))+.001f});
            int lo=Bin(V.Min(a,V.Min(b,c))); // Lower cell index.
            int hi=Bin(V.Max(a,V.Max(b,c))); // Upper cell index.
            for(int j=lo/BinWidth;j<=hi/BinWidth;j++) // j is a north cell.
            for(int i=lo%BinWidth;i<=hi%BinWidth;i++) // i is an east cell.
            {
                int k=j*BinWidth+i; // Linear lookup cell index.
                if(bins[k]==null)bins[k]=new List<int>();
                bins[k].Add(id);
            }
        }

        // p is a horizontal world position, m. Return highest ground elevation, m.
        float HeightAt(V p)
        {
            List<int> group=bins[Bin(p)]; // Candidate triangle indices.
            float height=Bed; // Highest intersection, m.
            if(group!=null)
            {
                foreach(int id in group) // id is a candidate triangle index.
                {
                    HeightFace face=groundFaces[id]; // Candidate ground triangle.
                    if(p.X<face.West || p.X>face.East || p.Z<face.South || p.Z>face.North)continue;
                    V a=face.A,b=face.B,c=face.C; // Corners, m.
                    float x=b.X-a.X,z=b.Z-a.Z; // First plan edge, m.
                    float u=c.X-a.X,v=c.Z-a.Z; // Second plan edge, m.
                    float dx=p.X-a.X,dz=p.Z-a.Z; // Query offset, m.
                    float det=x*v-z*u; // Signed double plan area, square m.
                    if(Abs(det)<1e-9f)continue;
                    float t=(dx*v-dz*u)/det,q=(x*dz-z*dx)/det; // Barycentric fractions.
                    if(t>=-.00002f && q>=-.00002f && t+q<=1.00002f)
                        height=Max(height,a.Y+t*(b.Y-a.Y)+q*(c.Y-a.Y));
                }
            }
            V chart=WhiteShelf.EN(p); // Chart coordinates, m.
            if(chart.X>89 && chart.X<215 && chart.Z>282 && chart.Z<471) // Bounds of pier, shed and yard, with 1 m to spare.
            for(int i=3;i<=5;i++) // i is a developed polygon index.
                if(BellWater.Gap(p,WhiteShelf.Map.Land[i])<=.0001f)
                    height=Max(height,i==3?Deck:Yard);
            return height;
        }

        // s is a material key. a,b,c are triangle corners, m.
        Piece Bucket(string s,V a,V b,V c)
        {
            V mid=(a+b+c)/3; // Triangle centre, m.
            var key=(s,(int)Floor(mid.X/Cell),(int)Floor(mid.Z/Cell)); // Spatial key.
            V low=V.Min(a,V.Min(b,c)),high=V.Max(a,V.Max(b,c)); // Triangle bounds, m.
            Piece piece; // Destination mesh.
            if(open.TryGetValue(key,out piece))
            {
                V lo=V.Min(low,piece.Low),hi=V.Max(high,piece.High); // Combined bounds, m.
                if((hi-lo).LengthSquared()<=299f*299f)
                {
                    piece.Low=lo;
                    piece.High=hi;
                    return piece;
                }
            }
            piece=new Piece{Surface=s,Low=low,High=high};
            piece.Points.Capacity=192;
            piece.Normals.Capacity=192;
            piece.Uv.Capacity=192;
            open[key]=piece;
            Pieces.Add(piece);
            return piece;
        }

        // piece is a mesh stream. p is a position, m. n is a unit normal.
        // uv is a texture coordinate, repeats.
        static void Vertex(Piece piece,V p,V n,UV uv)
        {
            piece.Points.Add(p);
            piece.Normals.Add(n);
            piece.Uv.Add(uv);
        }

        // n is a proposed normal. face is the geometric unit normal.
        static V Shade(V n,V face)
        {
            V v=Unit(n,face); // Normalized shading direction.
            return V.Dot(v,face)>.39f?v:face;
        }

        // s is a surface key. a,b,c are corners, m. f points outward.
        // ua,ub,uc are texture coordinates, repeats. na,nb,nc are shading normals.
        void T(string s,V a,V b,V c,V f,UV ua,UV ub,UV uc,
               V na=default,V nb=default,V nc=default)
        {
            V cross=V.Cross(b-a,c-a); // Double area vector, square m.
            if(cross.LengthSquared()<1e-12f)return;
            if(V.Dot(cross,f)<0)
            {
                (b,c)=(c,b);
                (ub,uc)=(uc,ub);
                (nb,nc)=(nc,nb);
                cross=-cross;
            }
            V face=V.Normalize(cross); // Geometric unit normal.
            Piece piece=Bucket(s,a,b,c); // Destination stream.
            Vertex(piece,a,Shade(na,face),ua);
            Vertex(piece,b,Shade(nb,face),ub);
            Vertex(piece,c,Shade(nc,face),uc);
            if(recording && cross.Y>1e-8f)Index(a,b,c);
            triangles++;
        }

        // s is a material key. a,b,c are corners, m. f points outward.
        void Tri(string s,V a,V b,V c,V f)
        {
            V n=Unit(V.Cross(b-a,c-a),Y); // Projection normal.
            T(s,a,b,c,f,Project(a,n,s),Project(b,n,s),Project(c,n,s));
        }

        // s is a material key. a,b,c,d are perimeter corners, m. f points outward.
        void Q(string s,V a,V b,V c,V d,V f)
        {
            V n=Unit(V.Cross(b-a,d-a),Y); // Common projection normal.
            UV u=Project(a,n,s),v=Project(b,n,s); // First texture edge, repeats.
            UV w=Project(c,n,s),z=Project(d,n,s); // Opposite texture edge, repeats.
            T(s,a,b,c,f,u,v,w);
            T(s,a,c,d,f,u,w,z);
        }

        // s is a material key. a,b,c,d are perimeter corners, m. f points outward.
        // u0,u1,v0,v1 are texture limits, repeats. l,r are optional normals.
        void Sheet(string s,V a,V b,V c,V d,V f,float u0,float u1,
                   float v0,float v1,V l=default,V r=default)
        {
            UV u=new UV(u0,v0),v=new UV(u1,v0); // Lower edge, repeats.
            UV w=new UV(u1,v1),z=new UV(u0,v1); // Upper edge, repeats.
            T(s,a,b,c,f,u,v,w,l,r,r);
            T(s,a,c,d,f,u,w,z,l,r,l);
        }

        // s is a material key. o is centre, m. a,b are half-axes, m.
        // f is the outward direction.
        void Panel(string s,V o,V a,V b,V f)
        {
            float k=Scale(s); // Repeat width, m.
            float u=Frac(.163f*o.X+.097f*o.Z); // Horizontal phase, repeats.
            float v=Frac(.143f*o.Y+.061f*o.Z); // Vertical phase, repeats.
            Sheet(s,o-a-b,o+a-b,o+a+b,o-a+b,f,
                  u,u+2*a.Length()/k,v,v+2*b.Length()/k);
        }

        // s is a material key. o is centre, m. a,b,c are half-axes, m.
        void Solid(string s,V o,V a,V b,V c)
        {
            Panel(s,o+a,c,b,a);
            Panel(s,o-a,c,b,-a);
            Panel(s,o+c,a,b,c);
            Panel(s,o-c,a,b,-c);
            Panel(s,o+b,a,c,b);
            Panel(s,o-b,a,c,-b);
        }

        // s is a material key. o is centre, m. w,h,d are full dimensions, m.
        void Box(string s,V o,float w,float h,float d)=>
            Solid(s,o,X*(w*.5f),Y*(h*.5f),Z*(d*.5f));

        // s is a material key. a,b are endpoints, m. w,d are section dimensions, m.
        void Beam(string s,V a,V b,float w,float d)
        {
            V t=Unit(b-a,Y); // Longitudinal unit direction.
            V u=Unit(V.Cross(t,Abs(t.Y)>.94f?Z:Y),X); // First section axis.
            V v=V.Cross(t,u); // Second section axis.
            Solid(s,(a+b)*.5f,u*(w*.5f),(b-a)*.5f,v*(d*.5f));
        }

        // s is a material key. a,b are endpoints, m. r,t are end radii, m.
        // count is the circumference interval count. smooth selects round shading.
        void Tube(string s,V a,V b,float r,float t,int count,bool smooth=true)
        {
            V axis=Unit(b-a,Y); // Cylinder unit axis.
            V u=Unit(V.Cross(axis,Abs(axis.Y)>.94f?Z:Y),X); // First radial axis.
            V v=V.Cross(axis,u); // Second radial axis.
            float h=V.Distance(a,b); // Axial length, m.
            if(h<.0001f)return;
            float slope=(r-t)/h; // Taper gradient, m/m.
            float k=Scale(s); // Texture repeat width, m.
            float width=PI*(r+t)/k; // Circumference, repeats.
            for(int i=0;i<count;i++) // i is a circumference interval.
            {
                float g=Turn*i/count,j=Turn*((i+1)%count)/count; // Angles, radians.
                V l=u*Cos(g)+v*Sin(g),q=u*Cos(j)+v*Sin(j); // Unit radii.
                V p=a+l*r,w=a+q*r,e=b+q*t,f=b+l*t; // Side corners, m.
                V nl=smooth?Unit(l+axis*slope,l):V.Zero; // Left normal.
                V nr=smooth?Unit(q+axis*slope,q):V.Zero; // Right normal.
                Sheet(s,p,w,e,f,l+q,width*i/count,width*(i+1)/count,0,h/k,nl,nr);
                Tri(s,a,w,p,-axis);
                Tri(s,b,f,e,axis);
            }
        }

        // s is a material key. p is the base, m. r,t are radii, m.
        // h is height, m. count is the circumference interval count.
        void Drum(string s,V p,float r,float t,float h,int count)=>
            Tube(s,p,p+Y*h,r,t,count);

        // s is a surface key. p is centre, m. a,b are unit plane axes.
        // radius,tube are radii, m. n,m are ring and section interval counts.
        void Ring(string s,V p,V a,V b,float radius,float tube,int n,int m)
        {
            V axis=Unit(V.Cross(a,b),Y); // Ring unit axis.
            float k=Scale(s); // Repeat width, m.
            for(int i=0;i<n;i++) // i is a ring interval.
            {
                float u=Turn*i/n,v=Turn*((i+1)%n)/n; // Ring angles, radians.
                V l=a*Cos(u)+b*Sin(u),r=a*Cos(v)+b*Sin(v); // Unit radii.
                for(int j=0;j<m;j++) // j is a section interval.
                {
                    float g=Turn*j/m,h=Turn*((j+1)%m)/m; // Section angles, radians.
                    V na=l*Cos(g)+axis*Sin(g),nb=r*Cos(g)+axis*Sin(g); // Lower normals.
                    V nc=r*Cos(h)+axis*Sin(h),nd=l*Cos(h)+axis*Sin(h); // Upper normals.
                    V q=p+l*radius+na*tube,w=p+r*radius+nb*tube; // Lower edge, m.
                    V e=p+r*radius+nc*tube,f=p+l*radius+nd*tube; // Upper edge, m.
                    float u0=Turn*i*radius/(n*k),u1=Turn*(i+1)*radius/(n*k); // U repeats.
                    float v0=Turn*j*tube/(m*k),v1=Turn*(j+1)*tube/(m*k); // V repeats.
                    V outward=na+nb+nc+nd; // Mean outward direction.
                    T(s,q,w,e,outward,new UV(u0,v0),new UV(u1,v0),new UV(u1,v1),na,nb,nc);
                    T(s,q,e,f,outward,new UV(u0,v0),new UV(u1,v1),new UV(u0,v1),na,nc,nd);
                }
            }
        }

        // s is a material key. a,b,c,d are tetrahedron corners, m.
        void Tetra(string s,V a,V b,V c,V d)
        {
            V o=(a+b+c+d)*.25f; // Interior point, m.
            Tri(s,a,b,c,(a+b+c)/3-o);
            Tri(s,a,d,b,(a+d+b)/3-o);
            Tri(s,a,c,d,(a+c+d)/3-o);
            Tri(s,b,d,c,(b+d+c)/3-o);
        }

        sealed class Node
        {
            internal V Point; // World position, m.
            internal V Normal; // Accumulated or normalized surface normal.
            internal float Cover; // Material contour coordinate.
            internal float Wind; // Signed wind-crust coordinate.
            internal float Cliff; // Bluff influence fraction.
            internal float Cut; // Talus influence fraction.
            internal float Gap; // Beach opening fraction.
            internal float Across; // Transverse spit fraction.
            internal float Relief; // Fracture relief, m.
            internal float Level; // Relative profile elevation.
            internal float Inland; // Distance behind lip, m.
            internal float Ledge; // Signed shelf snow coordinate.
            internal float Drain; // Cached drainage relief, m.
            internal float Drift; // Cached wind relief, m.
            internal float Exposure; // Cached mineral or grass exposure.
            internal float Cape; // Headland fraction.
            internal float Drop; // Distance below lip, m.
            internal float Toe; // Lower apron fraction.
            internal int Code; // Geological block identifier.
            internal int Kind; // Terrain region index.
            internal int Id; // Shared vertex index.
            internal int Shelf; // Matched ledge identifier.
            internal int Support; // Fully exposed adjacent triangle count.
            internal bool Guard; // Protected shelf boundary flag.
        }

        struct Facet
        {
            internal Node A,B,C; // Shared triangle samples.
            internal string Dry; // Exposed substrate key.
        }

        struct Mark
        {
            internal V Point; // Surface position, m.
            internal V Normal; // Unit shading direction.
            internal float Cover; // Material contour coordinate.
        }

        struct StoneSite
        {
            internal V A,B,C; // Candidate surface corners, m.
            internal V Normal; // Upward unit normal.
            internal float Weight; // Relative stone density.
            internal int Seed; // Local placement seed.
        }

        sealed class Survey
        {
            internal readonly List<Node> Nodes=new List<Node>(85000); // Shared samples.
            internal readonly List<Facet> Faces=new List<Facet>(170000); // Ordered triangles.

            // p is a world position, m. kind identifies the terrain region.
            // cliff,cut,gap,across are dimensionless terrain weights.
            internal Node Add(V p,int kind,float cliff=0,float cut=0,
                              float gap=0,float across=0)
            {
                Node node=new Node{
                    Point=p,Kind=kind,Cliff=cliff,Cut=cut,Gap=gap,
                    Across=across,Inland=1000,Id=Nodes.Count
                }; // Shared terrain sample.
                Nodes.Add(node);
                return node;
            }

            // a,b,c are shared samples. dry is the substrate key.
            // turn selects the strip orientation, including overhangs.
            internal void Face(Node a,Node b,Node c,string dry,bool turn)
            {
                V cross=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
                if(cross.LengthSquared()<1e-10f)return;
                if(turn){(b,c)=(c,b);cross=-cross;}
                V normal=Unit(cross,Y); // Outward geometric normal.
                a.Normal+=normal;
                b.Normal+=normal;
                c.Normal+=normal;
                if(dry==Rock)
                {
                    float difference=Max(a.Relief,Max(b.Relief,c.Relief))-
                                     Min(a.Relief,Min(b.Relief,c.Relief)); // Joint depth difference, m.
                    bool joint=a.Code!=b.Code || a.Code!=c.Code; // Geological boundary flag.
                    if(joint && difference>.82f && normal.Y<.43f)dry=Dark;
                }
                Faces.Add(new Facet{A=a,B=b,C=c,Dry=dry});
            }

            // a,b are adjacent sample rows. kind identifies the region.
            internal void Stitch(Node[] a,Node[] b,int kind)
            {
                int i=0,j=0; // Current row indices.
                int n=a.Length-1,m=b.Length-1; // Row interval counts.
                bool turn=V.Cross(b[0].Point+b[m].Point-a[0].Point-a[n].Point,a[n].Point-a[0].Point).Y<0; // Strip orientation.
                while(i<n || j<m)
                {
                    bool left=j==m || (i<n && (i+1)*m<=(j+1)*n); // Next row selection.
                    Node p=a[i],q=b[j],r=left?a[i+1]:b[j+1]; // Triangle samples.
                    float bluff=(p.Cliff+q.Cliff+r.Cliff)/3; // Local bluff fraction.
                    string dry=kind==2?Gravel:kind==1 || bluff>.34f?Rock:Grass; // Substrate.
                    Face(p,q,r,dry,turn);
                    if(left)i++;
                    else j++;
                }
            }

            // a,b are neighboring wall columns. i,j are current profile indices.
            // n,m are terminal profile indices for this strip section.
            void CliffSection(Node[] a,Node[] b,ref int i,ref int j,int n,int m)
            {
                while(i<n || j<m)
                {
                    bool left=j==m || i<n && a[i+1].Level<=b[j+1].Level; // Next profile choice.
                    if(left)
                    {
                        Face(a[i],a[i+1],b[j],Rock,false);
                        i++;
                    }
                    else
                    {
                        Face(a[i],b[j+1],b[j],Rock,false);
                        j++;
                    }
                }
            }

            // a,b are consecutive wall columns in shore order.
            // Match protected bedding rows explicitly before stitching ordinary rock.
            internal void CliffStrip(Node[] a,Node[] b)
            {
                int i=0,j=0; // Current profile indices.
                int n=a.Length-1,m=b.Length-1; // Terminal profile indices.
                for(int k=1;k<n;k++) // k is a possible shared bedding sample.
                {
                    int id=a[k].Shelf; // Ledge row identifier.
                    if(id==0)continue;
                    for(int l=j+1;l<m;l++) // l is the corresponding opposite station.
                    {
                        if(b[l].Shelf!=id)continue;
                        CliffSection(a,b,ref i,ref j,k,l);
                        break;
                    }
                }
                CliffSection(a,b,ref i,ref j,n,m);
            }

            // Evaluate exposure once and reject isolated bare-grass samples.
            internal void Finish()
            {
                foreach(Node node in Nodes) // node is a shared terrain sample.
                {
                    node.Normal=Unit(node.Normal,Y);
                    DescribeSnow(node);
                }
                foreach(Facet face in Faces) // face is a potentially exposed hill triangle.
                {
                    Node a=face.A,b=face.B,c=face.C; // Shared triangle vertices.
                    if(a.Kind!=0 || b.Kind!=0 || c.Kind!=0 ||
                       a.Inland<0 || b.Inland<0 || c.Inland<0)continue;
                    if(a.Cover>=0 || b.Cover>=0 || c.Cover>=0)continue;
                    if(Min(a.Point.Y,Min(b.Point.Y,c.Point.Y))<2)continue;
                    float extent=Max(Abs(a.Point.Y-b.Point.Y),
                                 Max(Abs(b.Point.Y-c.Point.Y),Abs(c.Point.Y-a.Point.Y))); // Vertical span, m.
                    if(extent>9.5f)continue;
                    a.Support++;
                    b.Support++;
                    c.Support++;
                }
                foreach(Node node in Nodes) // node is a possible isolated sample.
                {
                    if(node.Kind!=0 || node.Inland<0 || node.Point.Y<2)continue;
                    if(node.Cover<0 && node.Support<2)
                        node.Cover=.51f+.21f*Sat(-node.Cover);
                }
                CalibrateMountain(this);
            }
        }

        // x is chart easting, m. Return ridge northing, m.
        static float CrestN(float x)=>
            1439+18*Sin((x-225)*.0051f)+13*Ease(680,1090,x);

        // x is chart easting, m. Return the retained mountain skyline, m.
        static float CrestY(float x)
        {
            float west=344-.52f*Max(0,262-x); // Western summit flank, m.
            float saddle=304+40*Exp(-Max(0,x-262)/52); // Summit shoulder, m.
            float upper=Min(west,saddle); // Upper skyline height, m.
            float shelf=5.6f*Bell(x-508,91)-3.2f*Bell(x-405,57); // Shoulder relief, m.
            float fall=.372f*Max(0,x-542); // Eastward drop, m.
            return Max(54,upper+shelf-fall);
        }

        // x is chart easting, m. Return smoothed snowfield foot northing, m.
        static float SnowFoot(float x)
        {
            float a=959+66*Ease(65,285,x); // Western foot, m.
            float b=143*Ease(395,667,x); // Central setback, m.
            float c=112*Ease(670,870,x); // Eastern setback, m.
            float d=123*Ease(955,1210,x); // Cape setback, m.
            return a+b+c+d;
        }

        // p is a world point, m. mountain selects the northern aspect.
        // across,up receive curved terrain coordinates, m.
        static void SnowAxes(V p,bool mountain,out float across,out float up)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float west=mountain?0:Ease(162,324,en.Z); // Western aspect fraction.
            float a=mountain?p.X:Mix(p.X,p.Z,west); // Initial cross-slope coordinate, m.
            float b=mountain?p.Z:Mix(-p.Z,-p.X,west); // Initial uphill coordinate, m.
            float curve=16.7f*F(p,129,901)+5.7f*F(p,47,902); // Drainage curvature, m.
            across=a+curve+.067f*b;
            up=b+6.9f*F(p,86,903);
        }

        // p is a world point, m. a,b are cross-slope and uphill coordinates, m.
        // Return joined drainage relief, m.
        static float Channels(V p,float a,float b)
        {
            float broad=Noise(a/53,b/131,904); // Main drainage field.
            float bend=13.4f*Noise(a/89,b/77,905); // Tributary displacement, m.
            float branch=Noise((a+bend)/23,(b-.13f*a)/71,906); // Secondary drainage field.
            float small=Noise((a-.41f*bend)/16.7f,(b+.17f*a)/47,907); // Upper tributary field.
            float head=Ease(-.68f,.32f,F(p,97,908)); // Headwater fraction.
            float trunk=Bell(broad-.08f,.31f); // Broad hollow fraction.
            float fork=Bell(branch+.087f,.28f)*Ease(-.71f,.19f,broad); // Joined tributary fraction.
            float branchlet=Bell(small-.06f,.27f)*Ease(-.43f,.36f,branch); // Fine fork fraction.
            float joined=Max(trunk,.79f*fork)+.21f*Min(trunk,fork); // Main hollow fraction.
            return (2.23f*broad+1.33f*branch+.67f*small-4.94f*joined-
                    1.63f*branchlet+1.33f)*(.72f+.28f*head);
        }

        // p is a world point, m. a,b are terrain coordinates, m.
        // Return broad wind deposition relief, m.
        static float Drift(V p,float a,float b)
        {
            float u=.812f*a-.584f*b; // Cross-drift distance, m.
            float v=.584f*a+.812f*b; // Longitudinal distance, m.
            float group=Ease(-.34f,.49f,F(p,43,909)); // Deposition fraction.
            float shape=Noise((u+2.41f*F(p,24,910))/13.1f,v/29.7f,911); // Drift lobes.
            return group*(1.23f*shape+.42f*Noise(u/17.4f,v/23.1f,912));
        }

        // p is horizontal position, m. drain and drift are cached relief, m.
        static float Mountain(V p,float drain,float drift)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float e=en.X,n=en.Z; // East and north coordinates, m.
            float ridge=CrestN(e),high=CrestY(e); // Crest position and elevation, m.
            float foot=SnowFoot(e); // Snowfield foot northing, m.
            float baseY=19+34*Ease(765,1095,e); // Lower snowfield elevation, m.
            float run=Max(34,ridge-foot); // Available ascent, m.
            float t=Sat((n-foot)/run); // Uphill fraction.
            float profile=t+.053f*Sin(PI*t)-.026f*Sin(Turn*t); // Shoulder fraction.
            float face=Mix(baseY,high,profile); // Main elevation, m.
            float rear=high-.29f*Max(0,n-ridge); // Rear elevation, m.
            float large=5.8f*F(p,154,21)+2.05f*F(p,63,22); // Broad relief, m.
            float swell=5.4f*Bell(e-364,116)*Bell(n-1240,83)
                       -5.8f*Bell(e-526,81)*Bell(n-1276,106)
                       +4.9f*Bell(e-675,115)*Bell(n-1362,72)
                       -4.2f*Bell(e-179,83)*Bell(n-1175,119); // Large hollows, m.
            float guard=Ease(1.6f,24,Abs(n-ridge)); // Skyline protection fraction.
            float middle=Ease(32,60,face)*(1-Ease(230,285,face)); // Middle elevation influence.
            float strength=.43f+.57f*Sin(PI*t); // Broad relief fraction.
            float relief=large*strength+swell*Sin(PI*t)+
                         drain*(1+.6f*middle)+drift; // Combined elevation change, m.
            return Min(high,Min(face,rear)+guard*relief);
        }

        // p is a world point, m. Return waterfront influence.
        static float Harbour(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float south=Ease(157,196,en.Z); // Southern transition fraction.
            float north=1-Ease(485,544,en.Z); // Northern transition fraction.
            float x=Ease(3,21,en.X)*(1-Ease(177,250,en.X)); // Cross-shore fraction.
            return x*south*north;
        }

        // p is a world position, m. Return the developed grade, m.
        static float Grade(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float baseY=.56f+.024f*F(p,28,24); // Compacted elevation, m.
            float rear=Max(0,20-en.X); // Distance behind the yard, m.
            float slope=.071f*rear+.027f*rear*rear; // Original cut elevation, m.
            if(rear>6)slope=1.398f+.395f*(rear-6);
            float pier=Ease(119,130,en.X)*(1-Ease(17,24,Abs(en.Z-300))); // Pier overlap fraction.
            return Mix(baseY+slope,.32f,pier);
        }

        // p is a horizontal position, m. drain and drift are relief, m.
        static float PlantRidge(V p,float drain,float drift)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float x=en.X,z=en.Z; // Easting and northing, m.
            float yard=Grade(p); // Developed ground elevation, m.
            if(x>=25)return yard;

            float bend=5.1f*F(p,87,1201)+2.1f*F(p,39,1202); // Ridge displacement, m.
            float frontX=-47+7*Sin((z-218)*.023f)+bend; // Near crest easting, m.
            float rearX=-137+12*Sin((z-276)*.017f)-bend; // Far crest easting, m.
            float nearSouth=44.8f-Abs(z-245)*.224f; // Southern near crown, m.
            float nearNorth=51.1f-Abs(z-431)*.239f; // Northern near crown, m.
            float nearY=Max(nearSouth,nearNorth); // Local near summit, m.
            float farSouth=88.4f-Abs(z-307)*.194f; // Main distant crown, m.
            float farNorth=76.9f-Abs(z-493)*.217f; // Secondary distant crown, m.
            float farY=Max(farSouth,farNorth); // Local distant summit, m.
            float dx=x-frontX,dz=x-rearX; // Cross-ridge offsets, m.
            float front=nearY-.677f*(Sqrt(dx*dx+30)-5.4772f); // Rounded front hill, m.
            float rear=farY-.593f*(Sqrt(dz*dz+67)-8.1854f); // Rounded rear hill, m.
            float valley=9.7f*Bell(z-344+.13f*(x+42),39)*
                         Bell(x+49,64); // Open saddle excavation, m.
            front-=valley;
            float delta=front-rear; // Relative hill elevation, m.
            float envelope=.5f*(front+rear+Sqrt(delta*delta+16)); // Joined hill elevation, m.
            float run=Max(0,25-x); // Distance inland of developed grade, m.
            float rise=.638f*run+.013f*Min(run,18); // Approach slope elevation, m.
            float shoulder=Min(envelope,.56f+rise); // Graded near approach, m.
            float detail=.61f*drain+.77f*drift+
                         2.16f*F(p,48,1203)+1.03f*F(p,27,1204); // Snow and ground relief, m.
            float ground=Max(.53f,shoulder+detail*Ease(4,32,run)); // Finished hillside, m.
            return Mix(yard,ground,Ease(0,12,run));
        }

        // p is a horizontal position, m. drain and drift are relief, m.
        static float Hills(V p,float drain,float drift)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float x=en.X,z=en.Z; // Easting and northing, m.
            float south=69+70*Bell(x-274,181)+44*Bell(x-807,147)
                        -14*Bell(x-549,91); // Southern crowns, m.
            float west=65+48*Bell(z-524,85)+78*Bell(z-769,107)
                       +31*Bell(z-922,68)-16*Bell(z-631,61); // Western knolls, m.
            float a=south*(.36f+.64f*Bell(z+8,161)); // Southern slope, m.
            float b=west*(.39f+.61f*Bell(x+12,124)); // Western slope, m.
            float broad=Mix(a,b,Ease(164,318,z)); // Main hillside elevation, m.
            float relief=6.8f*F(p,131,31)+3.7f*F(p,54,32)+drain+drift; // Local relief, m.
            float low=Max(5,Min(181,broad+relief)); // Natural elevation, m.
            float bay=Ease(130,200,z)*(1-Ease(481,560,z)); // Harbor valley fraction.
            if(bay<=0)return low;
            return Mix(low,PlantRidge(p,drain,drift),bay);
        }

        // p is a shore anchor, m. Return the beach transition fraction.
        static float Opening(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float x=en.X,z=en.Z; // Easting and northing, m.
            if(z<560)
            {
                float harbor=1-Ease(0,55,V.Distance(p,P(138,252))); // Southern harbor transition.
                float west=1-Ease(0,48,V.Distance(p,P(125,520))); // Northern harbor transition.
                float end=Ease(1052,1120,x); // Southern terminal transition.
                return Max(end,Max(harbor,west));
            }
            if(z<930)
            {
                float lower=1-Ease(520,575,z); // Western lower end fraction.
                float upper=Ease(882,930,z); // Western upper end fraction.
                return Max(lower,upper);
            }
            float field=F(p,52,40)+.21f*F(p,27,41); // Mountain breach field.
            float natural=Ease(.22f,.67f,field); // Natural opening fraction.
            float beach=1-Ease(14,37,V.Distance(p,P(414,1023))); // Mountain beach fraction.
            float joint=1-Ease(0,42,V.Distance(p,P(70,930))); // Western junction fraction.
            return Max(joint,Max(natural,beach))*(1-Ease(706,776,x));
        }

        // p is a shore point, m. Return apron fraction.
        static float Apron(V p)=>Ease(-.15f,.51f,F(p,47,43)+.36f*F(p,19,44));

        static readonly float[] TowerX={
            786,853,935,1018,1091,1169
        }; // Retained buttress centre eastings, m.
        static readonly float[] TowerWidth={
            24,30,19,32,23,18
        }; // Exposed half-widths, m.
        static readonly float[] TowerTop={
            61,66,48,57,41,30
        }; // Nominal buttress elevations, m.
        static readonly float[] TowerBack={
            9,23,12,30,17,27
        }; // Nominal toe setbacks, m.

        struct CapeSample
        {
            internal int Tower; // Nearest buttress index.
            internal int Block; // Upright fracture identifier.
            internal float Height; // Stepped crest elevation, m.
            internal float Depth; // Unfractured toe setback, m.
            internal float Fan; // Talus influence fraction.
            internal float Offset; // Signed transverse offset, m.
            internal float Cleft; // Upright crack depth, m.
            internal float Gully; // Intertower drainage fraction.
            internal float Rock; // Exposed buttress fraction.
            internal float Shift; // Individual block displacement, m.
            internal float Local; // Distance from block centre, m.
            internal float Span; // Block width, m.
            internal V Apex; // Talus source position, world m.
        }

        // p is a shore anchor, m. Determine the local tower and its rockfall cone.
        static CapeSample CapeForm(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float x=en.X; // Shore easting, m.
            float best=100; // Least normalized transverse distance.
            int tower=0; // Selected tower index.
            float offset=0; // Signed tower offset, m.
            for(int i=0;i<TowerX.Length;i++) // i is a tower index.
            {
                float delta=x-TowerX[i]; // Offset from tower axis, m.
                float distance=Abs(delta)/TowerWidth[i]; // Relative tower radius.
                if(distance<best)
                {
                    best=distance;
                    tower=i;
                    offset=delta;
                }
            }

            float pitch=6.64f+.69f*R(tower,1210); // Mean joint separation, m.
            int cell=(int)Floor(offset/pitch+.46f); // Initial block index.
            while(offset<CapeJoint(tower,cell))cell--;
            while(offset>=CapeJoint(tower,cell+1))cell++;
            float left=CapeJoint(tower,cell); // Western block boundary, m.
            float right=CapeJoint(tower,cell+1); // Eastern block boundary, m.
            float span=right-left; // Individual block span, m.
            float centre=(left+right)*.5f; // Block centre offset, m.
            float local=offset-centre; // Position within block, m.
            int code=3200+tower*101+cell; // Stable block identifier.
            float width=TowerWidth[tower]; // Nominal half-width, m.
            float saddle=42.1f-25.6f*Ease(820,1210,x); // Intertower elevation, m.
            float plateau=Min(14.5f,Max(5.8f,width*.446f)); // Crown half-width, m.
            float emergence=1-Ease(.76f,1.16f,best); // Exposed tower fraction.
            float shape=1-Ease(plateau,width*1.075f,Abs(centre)); // Stepped flank fraction.
            float hand=(tower&1)==0?1:-1; // High-shoulder sign.
            float side=hand*centre; // Oriented block offset, m.
            float step=side<-.35f*plateau?4.1f+1.8f*H(code,1212):
                       side>.45f*plateau?2.2f+1.5f*H(code,1213):0; // Summit step, m.
            float shoulder=2.55f*H(code,1214)*Ease(plateau,width,Abs(centre)); // Flank break, m.
            float summit=TowerTop[tower]-step-shoulder; // Individual block elevation, m.
            float cap=Mix(saddle,summit,shape); // Local crest elevation, m.
            cap+=.094f*local*R(code,1215)+.37f*F(p,11,1216);
            float distanceToJoint=Min(offset-left,right-offset); // Nearest joint, m.
            float crack=1-Ease(.08f,.86f,distanceToJoint); // Fissure influence.
            float cleft=crack*(1.67f+2.13f*H(code,1217))*emergence; // Fissure setback, m.
            float sideFall=Ease(.54f,1.17f,best); // Tower side fraction.
            float back=Mix(TowerBack[tower],34.6f+3.7f*F(p,51,1218),sideFall); // Toe setback, m.
            float shift=((cell&1)==0?1:-1)*(.69f+1.24f*H(code,1219)); // Block displacement, m.
            float gap=1-emergence; // Intertower apron fraction.
            int valley=offset<0?tower:tower+1; // Adjacent gully index.
            float apexX=valley==0?746:valley==6?1210:
                        .5f*(TowerX[valley-1]+TowerX[valley]); // Cone source easting, m.
            float apexZ=CapeFoot(apexX)+39+5*R(valley,1220); // Cone source northing, m.
            float apexY=31.4f-10.8f*Ease(850,1200,apexX); // Cone source elevation, m.
            V apex=P(apexX,apexZ)+Y*apexY; // Rockfall source, world m.
            return new CapeSample{
                Tower=tower,Block=code,Height=Max(13,Min(TowerTop[tower]+.6f,
                    cap-cleft*.73f)),Depth=Max(5.3f,back),
                Fan=Max(gap,.17f+.12f*H(code,1221)),Offset=offset,
                Cleft=cleft,Gully=gap,Rock=emergence,Shift=shift,
                Local=local,Span=span,Apex=apex
            };
        }

        // p is a shore point, m. north selects the mountain shore.
        // form is the local cape profile. opening and harbor are influence fractions.
        static float BluffHeight(V p,bool north,CapeSample form,float opening,float harbor)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float h; // Unburied lip elevation, m.
            if(north)
            {
                h=17+9.6f*F(p,82,45)+6.3f*F(p,34,46)+1.1f*F(p,14,47);
                h=Max(4,Min(30,h));
                h=Mix(h,form.Height,Ease(720,773,en.X));
            }
            else
            {
                float raw=10+5.7f*F(p,137,45)+4.9f*F(p,34,46)+
                          1.5f*F(p,6.1f,47); // Round-one bluff envelope, m.
                h=Max(2,Min(18,10+1.36f*(raw-10)));
            }
            float beach=1.53f+.29f*F(p,23,48); // Low snow-covered shore, m.
            return Mix(Mix(h,beach,opening),Grade(p),harbor);
        }

        // survey receives the shoreline profile. edge and guide are positions, m.
        // north identifies mountain terrain. form identifies the buttress.
        // face is the inward face normal. pitch is alongshore spacing, m.
        // breach and harbor are shoreline influence fractions.
        static Node[] WallProfile(Survey survey,V edge,V guide,bool north,
                                  CapeSample form,V face,float pitch,float breach,float harbor)
        {
            V en=WhiteShelf.EN(edge); // Shore chart coordinates, m.
            float cape=north?Ease(720,773,en.X):0; // Headland fraction.
            if(cape<.5f)return SnowBank(survey,edge,guide,north,form,breach,harbor);
            if(form.Rock<.09f)return OpenCone(survey,edge,guide,form,cape);
            return TowerProfile(survey,edge,guide,form,face,pitch,cape);
        }

        // e is chart easting, m. Return smooth cape coast northing, m.
        static float CapeFoot(float e)
        {
            float a=1180+110*Ease(690,820,e); // Western approach, m.
            float b=-30*Ease(820,960,e); // Recessed bay, m.
            float c=70*Ease(960,1080,e); // Outer approach, m.
            float d=70*Ease(1080,1190,e); // Eastern shoulder, m.
            float f=100*Ease(1190,1250,e); // Terminal shoulder, m.
            return a+b+c+d+f;
        }

        // p is a world position, m. high,drain and drift are elevations or relief, m.
        static float CapeSnow(V p,float high,float drain,float drift)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float x=en.X,z=en.Z; // Easting and northing, m.
            float foot=CapeFoot(x); // Common coast northing, m.
            float distance=Max(0,z-foot); // Inland rise distance, m.
            float run=Max(32,CrestN(x)-foot); // Available mountain ascent, m.
            float plain=18.9f-12.1f*Ease(838,1210,x)+.643f*distance; // Common snow apron, m.
            float shoulder=0; // Broad buried buttress relief, m.
            for(int i=0;i<TowerX.Length;i++) // i is a buried buttress.
            {
                float centre=TowerX[i]; // Buttress easting, m.
                float width=TowerWidth[i]; // Buttress half-width, m.
                float station=TowerBack[i]+6; // Approximate lip setback, m.
                float datum=18.9f-12.1f*Ease(838,1210,centre)+.643f*station; // Local snow datum, m.
                float lift=Max(0,TowerTop[i]-datum-2.6f); // Buried rock rise, m.
                float weight=Bell(x-centre,width*.94f)*Bell(distance-station,39); // Influence fraction.
                shoulder=Max(shoulder,lift*weight);
            }
            float surface=plain+shoulder+.51f*drain+.46f*drift; // Continuous surface, m.
            float blend=Ease(.47f,.97f,distance/run); // Upper mountain blend fraction.
            return Min(CrestY(x),Mix(surface,high,blend));
        }

        // survey receives ground samples. p,lip and edge are world positions, m.
        // run is inland distance, m. north selects mountain ground.
        Node InlandPoint(Survey survey,V p,V lip,V edge,float run,bool north)
        {
            float distance=V.Distance(p,Flat(lip)); // Distance from actual lip, m.
            V chart=WhiteShelf.EN(p); // Inland chart position, m.
            V coast=WhiteShelf.EN(edge); // Shore chart position, m.
            float cape=north?Ease(720,773,coast.X):0; // Cape influence.
            float harbor=Harbour(p); // Developed ground influence.

            if(!north && harbor>.95f && chart.X>=21)
            {
                Node flat=survey.Add(p+Y*Grade(p),0); // Compacted yard vertex.
                flat.Inland=distance;
                flat.Level=1+distance/Max(1,run);
                return flat;
            }

            float a,b; // Snow coordinates, m.
            SnowAxes(p,north,out a,out b);
            float drain=Channels(p,a,b); // Drainage relief, m.
            float drift=Drift(p,a,b); // Wind relief, m.
            float high=north?Mountain(p,drain,drift):Hills(p,drain,drift); // Common terrain, m.
            float common=high; // Spatially continuous elevation, m.
            if(north && cape>0)
                common=Mix(high,CapeSnow(p,high,drain,drift),cape);
            else if(!north)
            {
                float dome=Sin(.5f*PI*Sat(distance/Max(1,run))); // Rounded ascent fraction.
                float plant=Ease(130,196,chart.Z)*(1-Ease(485,560,chart.Z)); // Harbor influence.
                common=Mix(Mix(lip.Y,high,dome),high,plant*Ease(0,24,distance));
            }

            if(chart.X<185 && chart.Z>815)
            {
                V origin=P(70,930); // Western mountain junction, m.
                V delta=p-origin; // Horizontal junction offset, m.
                V direction=Unit(P(0,982)-origin,-X); // Common junction direction.
                float along=Max(0,V.Dot(delta,direction)); // Inland junction distance, m.
                float across=Abs(V.Dot(delta,V.Cross(Y,direction))); // Distance across seam, m.
                float radial=delta.Length(); // Distance from junction, m.
                float seam=(1-Ease(13,105,across))*(1-Ease(91,144,radial)); // Seam influence.
                float joined=1.53f+.52f*along+
                             2.8f*F(p,45,53)*Sat(along/115)+
                             .17f*across; // Shared junction elevation, m.
                common=Mix(common,joined,seam);
            }

            float h=LimitSnow(p,common); // Repaired slope-limited surface, m.
            if(north && chart.X<1090)
            {
                float guard=1-Ease(.1f,8,Abs(chart.Z-CrestN(chart.X))); // Skyline protection.
                h=Mix(h,high,guard);
            }
            if(harbor>0)h=Mix(h,Grade(p),harbor);

            Node node=survey.Add(p+Y*Max(0,h),north?1:0); // Inland terrain vertex.
            node.Inland=distance;
            node.Level=1+distance/Max(1,run);
            node.Drain=drain;
            node.Drift=drift;
            node.Cape=cape;
            return node;
        }

        // a is a matched wall lip. b is its interval count. u is transverse fraction.
        static V LipAt(Node[] a,int b,float u)
        {
            float x=Sat(u)*b; // Continuous station index.
            int i=Smaller(b-1,(int)x); // Lower station index.
            return V.Lerp(a[i].Point,a[i+1].Point,x-i);
        }

        // row is one row of snow nodes along the cape. Evens out its heights over about 6 m. Both ends stay, because the next reach shares them.
        static void EvenOut(Node[] row)
        {
            for(int pass=0;pass<3;pass++) // pass is one round of averaging.
            {
                float before=row[0].Point.Y; // Height of the node before, from before this round, m.
                for(int i=1;i<row.Length-1;i++) // i is an inner node.
                {
                    float own=row[i].Point.Y; // Height from before this round, m.
                    row[i].Point.Y=(before+2*own+row[i+1].Point.Y)*.25f;
                    before=own;
                }
            }
        }

        // survey receives mainland ground. spacing scales the upland sampling pitch.
        void Mainland(Survey survey,float spacing)
        {
            V[] south=WhiteShelf.Map.Land[0],north=WhiteShelf.Map.Land[1]; // Chart polygons, m.
            var path=new List<V>(); // Ordered mainland shoreline, m.
            for(int i=south.Length-1;i>=2;i--)path.Add(south[i]); // i is a southern shore vertex.
            for(int i=north.Length-2;i>=2;i--)path.Add(north[i]); // i is a mountain shore vertex.

            V[] guide={
                P(1080,0),P(1033,24),P(894,70),P(800,109),P(622,40),
                P(423,74),P(279,163),P(119,240),P(130,351),P(63,393),
                P(102,521),P(73,660),P(98,798),P(54,942),
                P(151,981),P(262,1067),P(398,1036),P(539,1163),
                P(690,1225),P(820,1363),P(960,1336),P(1080,1408),
                P(1170,1453),P(1223,1500)
            }; // Matched inland guides, chart m.

            V[] rear={
                P(1040,0),P(996,0),P(881,0),P(770,0),P(600,0),
                P(385,0),P(215,0),P(0,130),P(0,340),P(0,403),
                P(0,560),P(0,660),P(0,800),P(0,982),
                P(0,1500),P(262,1500),P(398,1500),P(539,1500),
                P(690,1500),P(820,1500),P(960,1500),P(1080,1500),
                P(1163,1500),P(1212,1500)
            }; // Rear terrain guides, chart m.

            V[] ridge=new V[rear.Length]; // Intermediate inland guides, m.
            for(int i=0;i<ridge.Length;i++) // i is a guide vertex.
            {
                if(i<14)ridge[i]=V.Lerp(guide[i],rear[i],.81f);
                else
                {
                    V en=WhiteShelf.EN(guide[i]); // Guide coordinates, m.
                    float e=i==14?36:en.X; // Crest easting, m.
                    ridge[i]=P(e,CrestN(e));
                }
            }
            ridge[22]=P(1167,1475);
            ridge[23]=P(1217,1500);

            CoastReach[] reaches=CoastProfiles(survey,path,guide); // Completed shore profiles.
            PrepareLips(reaches);
            Node[] sharedCollar=null,sharedHill=null; // Shared inland boundaries.
            Node[] sharedSlope=null; // Last nodes of the extra snow rows, which the next cape reach starts from.
            var rearSeam=new List<Node>(); // Harbor extension seam.
            int mainRows=Bigger(20,(int)Ceiling(35/spacing)); // Main mountain intervals.
            const int rearRows=4; // Mountain back slope intervals.
            int hills=mainRows+rearRows; // Shared upland boundary slots.

            for(int k=0;k<reaches.Length;k++) // k is an inland terrain segment.
            {
                CoastReach reach=reaches[k]; // Supporting shoreline reach.
                bool mountain=reach.Mountain,cape=reach.Cape,yard=reach.Yard; // Terrain flags.
                int count=reach.Count; // Shoreline interval count.
                Node[] lip=reach.Lip; // Shared upper shoreline edge.
                Node[] previous=lip; // Previous cross-shore row.
                Node[] nextCollar=new Node[CollarRows+1]; // Shared collar endpoints.
                nextCollar[0]=lip[count];

                for(int j=1;j<=CollarRows;j++) // j is a collar interval.
                {
                    float pitch=yard?9.7f:cape?3.67f:k<=6?6.9f:3.81f; // Rear collar pitch, m.
                    int transverse=j==1?count:
                        Bigger(3,(int)Ceiling(reach.Length/(j==2?pitch*.77f:pitch))); // Row intervals.
                    Node[] row=new Node[transverse+1]; // Collar samples.
                    for(int i=0;i<=transverse;i++) // i is a collar vertex.
                    {
                        float q=(float)i/transverse; // Alongshore fraction.
                        V anchor=V.Lerp(path[k],path[k+1],q); // Shore position, m.
                        V inner=V.Lerp(guide[k],guide[k+1],q); // Inland guide, m.
                        V far=V.Lerp(rear[k],rear[k+1],q); // Rear guide, m.
                        V start=LipAt(lip,count,q); // Actual lip, m.
                        if(cape && i>0 && i<transverse)
                        {
                            V sum=default; // Lip points on both sides, m. Their mean keeps each rock column's step from running up the snow as a pleat.
                            for(int m=-4;m<=4;m++)sum+=LipAt(lip,count,q+(float)m/count); // m is a neighboring station.
                            start=sum/9;
                        }
                        V direction=Unit(inner-anchor,-X); // Inland unit direction.
                        float extent=V.Distance(anchor,inner); // Collar length, m.
                        float depth=V.Dot(Flat(start)-anchor,direction); // Actual lip setback, m.
                        float room=Max(.01f,extent-depth); // Available rear run, m.
                        float firstRun=Min(2.17f,room*.31f); // First bank interval, m.
                        float second=Max(extent*.924f,depth+room*.63f); // Ordinary second setback, m.
                        V p=j==1?Flat(start)+direction*firstRun:
                            j==2?anchor+direction*second:inner; // Ordinary collar position, m.
                        if(cape && j==2)
                        {
                            V en=WhiteShelf.EN(anchor); // Anchor coordinates, m.
                            float influence=Ease(731,765,en.X); // Even cape grid influence.
                            const float fraction=.951f; // Matched inland guide fraction.
                            V even=V.Lerp(anchor,inner,fraction); // Even headland collar position, m.
                            p=V.Lerp(p,even,influence);
                        }
                        float run=V.Distance(Flat(start),far); // Complete inland profile, m.
                        row[i]=i==0 && sharedCollar!=null?sharedCollar[j]:
                            InlandPoint(survey,p,start,anchor,run,mountain);
                    }
                    if(cape && j==1)EvenOut(row);
                    if(cape && j==2)
                    {
                        // One strip of 20 m from a dense row to a sparse one drew every bump of the dense row out into a long pleat.
                        const int extra=4; // Snow rows added between the two.
                        var ends=new Node[extra+1]; // Last node of each added row.
                        Node[] near=previous; // Row nearest to the cliff.
                        for(int m=1;m<=extra;m++) // m is an added row.
                        {
                            float t=(float)m/(extra+1); // Place between the two rows.
                            int n=Bigger(transverse,(int)Round(Mix(near.Length-1,transverse,t))); // Intervals: fewer with each row.
                            var fill=new Node[n+1]; // Nodes of the added row.
                            for(int i=0;i<=n;i++) // i is a node of the added row.
                            {
                                float q=(float)i/n; // Alongshore fraction.
                                V a=LipAt(near,near.Length-1,q),b=LipAt(row,transverse,q); // Points on the two rows, m.
                                if(i==0 && sharedSlope!=null){fill[i]=sharedSlope[m];continue;}
                                fill[i]=InlandPoint(survey,Flat(V.Lerp(a,b,t)),LipAt(lip,count,q),V.Lerp(path[k],path[k+1],q),
                                    V.Distance(Flat(LipAt(lip,count,q)),V.Lerp(rear[k],rear[k+1],q)),mountain);
                                if(i==0)fill[i].Point.Y=Mix(a.Y,b.Y,t); // The reach before has no such row: stay on its straight edge.
                            }
                            EvenOut(fill);
                            survey.Stitch(previous,fill,1);
                            ends[m]=fill[n];
                            if(k==reaches.Length-1)last.Add(fill[n].Point);
                            previous=fill;
                        }
                        sharedSlope=ends;
                    }
                    survey.Stitch(previous,row,mountain?1:0);
                    nextCollar[j]=row[transverse];
                    if(k==0)first.Add(row[0].Point);
                    if(k==reaches.Length-1)last.Add(row[transverse].Point);
                    previous=row;
                }
                sharedCollar=nextCollar;

                Node[] nextHill=new Node[hills+1]; // Shared upland profile.
                nextHill[0]=previous[previous.Length-1];
                bool coarse=k<=9; // Shaded south or developed ground flag.
                int localMain=k<=5?Bigger(8,(int)Ceiling(10/spacing)):
                              coarse?Bigger(10,(int)Ceiling(14/spacing)):mainRows; // Main intervals.
                int localRear=k<=5?2:coarse?3:rearRows; // Rear intervals.
                int localRows=localMain+localRear; // Local row count.

                for(int j=1;j<=localRows;j++) // j is an upland row.
                {
                    bool behind=j>localMain; // Rear slope flag.
                    float t=behind?(float)(j-localMain)/localRear:(float)j/localMain; // Local fraction.
                    float u=behind || coarse?t:.48f*t+.52f*t*t; // Graded traversal fraction.
                    V left=behind?V.Lerp(ridge[k],rear[k],u):
                                  V.Lerp(guide[k],ridge[k],u); // Left guide, m.
                    V right=behind?V.Lerp(ridge[k+1],rear[k+1],u):
                                   V.Lerp(guide[k+1],ridge[k+1],u); // Right guide, m.
                    float width=V.Distance(left,right); // Row width, m.
                    float sample=behind?(mountain?24.7f:17.3f):
                        mountain?Mix(4.03f,8.7f,Ease(.31f,.82f,u)):
                        Mix(4.42f,8.3f,Ease(.49f,.94f,u)); // Nominal pitch, m.
                    if(k<=5)sample=Mix(8.9f,16.3f,Ease(.13f,.46f,u));
                    else if(k==6)sample=Mix(6.1f,10.7f,Ease(.18f,.63f,u));
                    else if(yard)sample=9.4f;
                    else if(k==10)sample=7.9f;
                    else if(cape && !behind)sample=Mix(5.4f,10.1f,Ease(.33f,.83f,u));

                    int n=Bigger(2,(int)Ceiling(width/(sample*spacing))); // Transverse interval count.
                    Node[] row=new Node[n+1]; // Upland vertices.
                    int match=behind?mainRows+(int)Round(t*rearRows):
                                     (int)Round(t*mainRows); // Shared boundary slot.
                    for(int i=0;i<=n;i++) // i is an upland station.
                    {
                        float q=(float)i/n; // Alongshore fraction.
                        V start=LipAt(lip,count,q); // Interpolated lip, m.
                        V anchor=V.Lerp(path[k],path[k+1],q); // Waterline position, m.
                        V far=V.Lerp(rear[k],rear[k+1],q); // Rear guide, m.
                        V p=V.Lerp(left,right,q); // Sample position, m.
                        if(mountain && k>=14 && k<21 && j==localMain)
                        {
                            V chart=WhiteShelf.EN(p); // Ridge coordinates, m.
                            p=P(chart.X,CrestN(chart.X));
                        }
                        float run=V.Distance(Flat(start),far); // Complete profile length, m.
                        row[i]=i==0 && sharedHill!=null?sharedHill[match]:
                            InlandPoint(survey,p,start,anchor,run,mountain);
                        if(j==localRows)
                        {
                            if(k>=7 && k<=9)
                            {
                                if(i>0 || k==7)rearSeam.Add(row[i]);
                            }
                            else if(i>0 || k==0)back.Add(row[i].Point);
                        }
                    }
                    survey.Stitch(previous,row,mountain?1:0);
                    nextHill[match]=row[n];
                    if(k==0)first.Add(row[0].Point);
                    if(k==reaches.Length-1)last.Add(row[n].Point);
                    previous=row;
                }

                for(int j=1;j<=hills;j++) // j is a shared profile slot.
                    if(nextHill[j]==null)nextHill[j]=nextHill[j-1];
                sharedHill=nextHill;
                if(k==9)RearHills(survey,rearSeam,back);
            }
        }

        // p is a beach point, m. across is transverse fraction.
        // width and terminal are beach width and end distance, m.
        static float SpitHeight(V p,float across,float width,float terminal)
        {
            float d=Max(0,Min(Min(across,1-across)*width,terminal)); // Shore distance, m.
            float ridge=2.59f+.32f*F(p,69,71)+.17f*F(p,21,72); // Back elevation, m.
            float storm=.57f*Bell(across-.719f,.126f); // Storm ridge, m.
            float berm=.27f*Bell(d-5.6f-1.57f*F(p,23,950),2.2f); // Shingle berm, m.
            float swale=-.13f*Bell(d-9.4f,2.58f); // Rear swale, m.
            float ripple=.083f*F(p,5.1f,73)+.098f*F(p,13,74); // Gravel relief, m.
            float slope=.145f+.022f*F(p,18,75); // Beach gradient, m/m.
            float plateau=Max(2.18f,Min(3.79f,ridge+storm+ripple)); // Back elevation, m.
            float rise=d*slope+Ease(0,2,d)*(berm+swale+ripple); // Beach rise, m.
            float blend=Ease(.73f,1.09f,rise/plateau); // Shoulder interpolation.
            return Max(0,Min(3.86f,Mix(rise,plateau,blend)));
        }

        // coast is the spit polygon, m. index,next are successive corner indices.
        // t is the longitudinal sampling fraction.
        static V BeachEdge(V[] coast,int index,int next,float t)
        {
            V a=coast[index],b=coast[next]; // Segment endpoints, m.
            float length=V.Distance(a,b); // Segment length, m.
            float left=length*t,right=length*(1-t); // Distances to corners, m.
            int step=(next-index+10)%10==1?1:-1; // Traversal sign.
            int before=(index-step+10)%10,after=(next+step+10)%10; // Neighbor indices.
            V p=V.Lerp(a,b,t); // Unrounded shore position, m.
            bool startTip=index==4 || index==5; // Rounded starting corner flag.
            bool endTip=next==4 || next==5; // Rounded ending corner flag.
            if(startTip && left<25)
                p=RoundedBeachCorner(coast,index,next,left);
            else if(endTip && right<25)
                p=RoundedBeachCorner(coast,next,index,right);
            else
            {
                float start=1-Ease(0,13.4f,left); // Ordinary start corner fraction.
                float finish=1-Ease(0,13.4f,right); // Ordinary end corner fraction.
                V l=Unit(coast[before]-a,X)+Unit(b-a,X); // Starting bisector.
                V r=Unit(a-b,X)+Unit(coast[after]-b,X); // Ending bisector.
                if(!startTip)p+=l*(.84f*start);
                if(!endTip)p+=r*(.84f*finish);
            }

            V tangent=Unit(b-a,-Z); // Segment unit tangent.
            V normal=V.Cross(Y,tangent)*step; // Seaward unit normal.
            float protect=1; // Corner displacement weight.
            if(startTip && left<19)
            {
                V bisector=Unit(Unit(coast[(index+9)%10]-a,X)+
                                Unit(coast[(index+1)%10]-a,Z),X); // Starting interior bisector.
                normal=Unit(V.Lerp(-bisector,normal,Ease(0,15,left)),normal);
                protect=Mix(.21f,1,Ease(0,16,left));
            }
            else if(endTip && right<19)
            {
                V bisector=Unit(Unit(coast[(next+9)%10]-b,X)+
                                Unit(coast[(next+1)%10]-b,Z),X); // Ending interior bisector.
                normal=Unit(V.Lerp(-bisector,normal,Ease(0,15,right)),normal);
                protect=Mix(.21f,1,Ease(0,16,right));
            }
            else if(!startTip && !endTip)
                protect=Ease(0,9,Min(left,right));
            else if(!startTip)protect=Ease(0,9,left);
            else if(!endTip)protect=Ease(0,9,right);

            float cusp=1.19f*F(p,12.7f,1700)+.43f*F(p,6.9f,1701)+
                       .17f*F(p,3.8f,1702); // Beach excursions, m.
            if(startTip || endTip)
                cusp+=.43f*Sin(.351f*p.X+.173f*p.Z);
            return p+normal*(Max(-1.47f,Min(1.47f,cusp))*protect);
        }

        // survey receives the curved shingle spit and submerged continuation.
        void Spit(Survey survey)
        {
            V[] coast=WhiteShelf.Map.Land[2]; // Fixed spit outline, m.
            const int width=27; // Transverse intervals.
            Node[] previous=null; // Previous transverse row.
            var west=new List<Node>(); // Western shore samples.
            var east=new List<Node>(); // Eastern shore samples.
            var perimeter=new List<Node>(); // Ordered sea-level boundary.

            for(int k=0;k<4;k++) // k is a paired beach segment.
            {
                float length=Max(V.Distance(coast[k],coast[k+1]),
                                 V.Distance(coast[9-k],coast[8-k])); // Longer segment, m.
                int count=Bigger(2,(int)Ceiling(length/(k==3?1.91f:2.73f))); // Longitudinal intervals.
                for(int i=0;i<=count;i++) // i is a longitudinal station.
                {
                    if(k>0 && i==0)continue;
                    float t=(float)i/count; // Segment fraction.
                    V l=BeachEdge(coast,k,k+1,t); // Western shoreline, m.
                    V r=BeachEdge(coast,9-k,8-k,t); // Eastern shoreline, m.
                    float span=V.Distance(l,r); // Beach width, m.
                    Node[] row=new Node[width+1]; // Transverse samples.
                    for(int j=0;j<=width;j++) // j is a transverse station.
                    {
                        float u=(float)j/width; // Across-beach fraction.
                        V p=V.Lerp(l,r,u); // Initial sample position, m.
                        float southDistance=k==3?(1-t)*length:1000; // Southern approach, m.
                        float northDistance=k==0?t*length:1000; // Northern approach, m.
                        if(k==3)
                        {
                            V bent=BeachEdge(coast,4,5,u); // Rounded tip row, m.
                            V chord=V.Lerp(BeachEdge(coast,4,5,0),
                                           BeachEdge(coast,4,5,1),u); // Tip chord, m.
                            p+=(bent-chord)*(1-Ease(0,24,southDistance));
                            southDistance=V.Distance(p,bent);
                        }
                        if(k==0)
                        {
                            V bent=BeachEdge(coast,0,9,u); // Northern edge, m.
                            V chord=V.Lerp(BeachEdge(coast,0,9,0),
                                           BeachEdge(coast,0,9,1),u); // Northern chord, m.
                            p+=(bent-chord)*(1-Ease(0,13,northDistance));
                            northDistance=V.Distance(p,bent);
                        }
                        float terminal=Min(southDistance,northDistance); // Terminal shore distance, m.
                        float h=SpitHeight(p,u,span,terminal); // Beach elevation, m.
                        if(j==0 || j==width || k==0 && i==0 || k==3 && i==count)h=0;
                        row[j]=survey.Add(p+Y*h,2,0,0,0,u);
                    }
                    west.Add(row[0]);
                    east.Add(row[width]);
                    if(previous!=null)survey.Stitch(previous,row,2);
                    if(k==0 && i==0)
                        for(int j=width;j>=0;j--)perimeter.Add(row[j]); // j is a northern sample.
                    if(k==3 && i==count)
                    {
                        for(int j=1;j<west.Count;j++)perimeter.Add(west[j]); // j is a western sample.
                        for(int j=1;j<=width;j++)perimeter.Add(row[j]); // j is a tip sample.
                        for(int j=east.Count-2;j>0;j--)perimeter.Add(east[j]); // j is an eastern sample.
                    }
                    previous=row;
                }
            }

            int total=perimeter.Count; // Unique shoreline vertex count.
            Node[] submerged=new Node[total]; // Lower beach edge samples.
            for(int i=0;i<total;i++) // i is a perimeter sample.
            {
                Node node=perimeter[i]; // Sea-level vertex.
                V p=node.Point; // Waterline position, m.
                V a=perimeter[(i+total-1)%total].Point; // Previous position, m.
                V b=perimeter[(i+1)%total].Point; // Following position, m.
                V l=Unit(V.Cross(Y,p-a),-X); // Previous outward direction.
                V r=Unit(V.Cross(Y,b-p),-X); // Following outward direction.
                V normal=Unit(l+r,l); // Outward unit normal.
                float run=2.09f+.27f*F(p,17,1301)+.09f*F(p,5,1302); // Underwater run, m.
                float corner=Max(.57f,V.Dot(normal,l)); // Corner attenuation fraction.
                V q=p+normal*(Min(2.47f,run)*corner)-Y*.8f; // Submerged terminal position, m.
                submerged[i]=survey.Add(q,2,0,0,0,node.Across);
                tideLine.Add(p);
                spitEdge.Add(q);
            }
            for(int i=0;i<total;i++) // i is an underwater beach interval.
            {
                int next=(i+1)%total; // Wrapped vertex index.
                survey.Face(perimeter[i],perimeter[next],submerged[next],Wet,false);
                survey.Face(perimeter[i],submerged[next],submerged[i],Wet,false);
            }
            tideLine.Add(tideLine[0]);
            spitEdge.Add(spitEdge[0]);
        }

        // p is a hillside position, m. n is its unit normal.
        // drain is cached drainage relief, m. Return signed grass exposure.
        static float GrassExposure(V p,V n,float drain)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            float west=Ease(154,311,en.Z); // Western aspect fraction.
            float x=Mix(p.X,p.Z,west); // Cross-slope coordinate, m.
            float z=Mix(-p.Z,-p.X,west)+.88f*p.Y; // Uphill surface coordinate, m.
            V q=new V(x,0,z); // Unwrapped slope position, m.
            float broad=F(q,14.3f,961); // Local hummock fraction.
            float little=F(q,7.1f,962); // Smaller grass clumps.
            float edge=.19f*F(q,3.9f,963)+.11f*F(q,2.7f,964); // Ragged margin.
            float east=Sat(.43f+.76f*n.X+.17f*n.Z); // Windward fraction.
            float hummock=Ease(-3.1f,.59f,drain); // Hollow exclusion fraction.
            float patch=.63f*broad+.41f*little+edge; // Combined clump field.
            float breakUp=.19f*F(q,9.7f,965); // Interior snow flecks.
            return patch+breakUp+.35f*east+.29f*hummock-.94f;
        }

        // p is a snowfield position, m. Return signed wind-crust coordinate.
        static float CrustField(V p)
        {
            float bend=6.13f*F(p,53,966)+2.18f*F(p,17,967); // Wind curvature, m.
            float u=(.634f*p.X-.773f*p.Z+.113f*p.Y+bend)/16.9f; // Cross-wind cells.
            float v=(.773f*p.X+.634f*p.Z+.14f*p.Y)/49.7f; // Along-wind cells.
            float broad=Noise(u,v,968); // Main broken crust bands.
            float branch=Noise(u*1.77f+.13f*v,v*2.39f,969); // Shorter broken bands.
            float end=.21f*F(p,24,1130); // Local termination field.
            return broad+.29f*branch+end-.19f;
        }

        // p is a point on a fallen-rock apron, m.
        // Return the signed exposure of a descending talus band.
        static float FanField(V p)
        {
            float bend=2.13f*F(p,17,1131)+.61f*F(p,5.3f,1132); // Band curvature, m.
            float x=p.X+.091f*p.Z+.073f*p.Y+bend; // Cross-fan coordinate, m.
            float z=p.Z+.57f*p.Y-.17f*p.X; // Descending coordinate, m.
            float large=Noise(x/5.31f,z/24.1f,1133); // Long stone bands.
            float fine=Noise((x+.12f*z)/2.93f,z/10.7f,1134); // Subsidiary strands.
            float edge=.19f*F(p,3.37f,1135); // Broken margins.
            return .81f*large+.41f*fine+edge;
        }

        // node is an ordinary bank or talus sample.
        // Return a patch coordinate for exposed snow and gravel.
        static float BluffCover(Node node)
        {
            V p=node.Point; // Surface position, m.
            if(node.Cape>.49f && node.Cut>.49f)
            {
                float patch=.69f*F(p,5.21f,1570)+.33f*F(p,2.83f,1571); // Gravel patch field.
                float height=.24f*Ease(1,28,p.Y); // Upper snow influence.
                return patch+height-.09f;
            }
            return p.Y<.39f?-1.36f:-.47f;
        }

        // node is a shared terrain sample. Cover increases toward continuous snow.
        static void DescribeSnow(Node node)
        {
            V p=node.Point,n=node.Normal; // Position, m, and unit normal.
            node.Wind=-1;
            if(node.Inland<0)
            {
                node.Cover=BluffCover(node);
                return;
            }

            float east=Sat(.47f+.74f*n.X+.21f*n.Z); // Easterly exposure.
            float lee=Sat(.45f-.72f*n.X-.38f*n.Z); // Wind shelter.
            float fine=F(p,5.1f,113),medium=F(p,24,114); // Drift fields.
            float cold=F(p,12.1f,115); // Hollow field.

            if(node.Kind==2)
            {
                float u=node.Across; // Transverse beach fraction.
                float drift=1-Ease(.085f,.311f,Abs(u-.407f)); // Central snow influence.
                float cover=3.31f*drift+.54f*medium+.29f*cold+.23f*fine-
                            .48f-.49f*east; // Snow coordinate.
                cover=Min(cover,(p.Y-1.21f)*1.84f);
                cover=Min(cover,(.731f-u)*12.1f);
                float wash=.418f+.193f*F(p,8.1f,1572)+
                           .131f*F(p,3.7f,1573)+.069f*F(p,2.1f,1574); // Wet limit, m.
                float width=.49f+.16f*F(p,7.1f,1575); // Wet transition range, m.
                float wet=-1.01f+(p.Y-wash)/Max(.29f,width); // Wet coordinate.
                node.Cover=p.Y<1.12f?Min(-.061f,wet):Max(-.41f,cover);
                return;
            }

            if(node.Kind==0 && p.Y<1.1f && Harbour(p)>.95f)
            {
                node.Cover=-.48f;
                return;
            }

            float land; // Continuous snow coordinate.
            if(node.Kind==1)
            {
                float rubble=.59f*F(p,29,970)+.39f*F(p,13,971)+
                             .27f*F(p,6.1f,972)+.13f*fine; // Mineral concentration.
                float ridge=Ease(-3.06f,-.49f,node.Drain); // Hollow exclusion.
                float islands=.16f*F(p,8.1f,1141)+.11f*F(p,4.3f,1142); // Stone islands.
                node.Exposure=rubble+islands+.17f*east-.94f*(1-ridge);
                land=2.59f;
                node.Wind=CrustField(p);
            }
            else
            {
                V chart=WhiteShelf.EN(p); // Chart position, m.
                float raised=Ease(-2.73f,.91f,node.Drain); // Hummock fraction.
                float exposure=GrassExposure(p,n,node.Drain); // Wind scour fraction.
                if(chart.X<25 && chart.Z>130 && chart.Z<560)
                {
                    float patches=.61f*F(p,27,1305)+.32f*F(p,13,1306)+
                                  .14f*F(p,7,1307); // Harbor grass field.
                    float local=patches+.31f*raised+.19f*east-.77f; // Harbor exposure.
                    float mix=Ease(130,194,chart.Z)*(1-Ease(486,560,chart.Z)); // Harbor fraction.
                    exposure=Mix(exposure,local,mix);
                }
                land=Max(.06f,Min(2.7f,.53f-3.29f*exposure+.11f*lee-.19f*raised));
                node.Exposure=exposure;
                node.Wind=CrustField(p);
            }

            if(node.Inland>=0 && node.Inland<15)
            {
                float boundary=.61f+node.Inland/(4.3f+1.13f*medium)+
                               .19f*fine+.29f*cold; // Scoured lip coordinate.
                land=Min(land,boundary+.21f*lee);
            }
            if(node.Kind==0 && p.Y>1.49f)land=Max(.06f,land);
            float tide=.48f+.17f*F(p,9.3f,125); // Wet rock limit, m.
            land=Max(-.95f,land);
            if(p.Y<1.49f)land=Min(land,-1+(p.Y-tide)/.73f);
            if(Harbour(p)>.87f && p.Y<.92f)land=-.48f;
            node.Cover=Max(-2.12f,land);
        }

        // value is a signed field coordinate. Return its histogram index.
        static int FieldBin(float value)=>Smaller(255,Bigger(0,(int)((value+2)*64)));

        // histogram contains surface area, m squared. fraction is the target upper share.
        static float Threshold(float[] histogram,float fraction)
        {
            float total=0; // Total area, m squared.
            for(int i=0;i<histogram.Length;i++)total+=histogram[i]; // i is a field bin.
            float required=total*fraction; // Requested exposed area, m squared.
            float sum=0; // Accumulated exposure, m squared.
            for(int i=histogram.Length-1;i>=0;i--) // i is a descending field bin.
            {
                sum+=histogram[i];
                if(sum>=required)return (i+.5f)/64-2;
            }
            return 0;
        }

        // survey is the finished geometric survey.
        // Fit field thresholds to slope area rather than vertex density.
        static void CalibrateMountain(Survey survey)
        {
            float[] lower=new float[256],upper=new float[256]; // Mineral exposure area, m squared.
            float[] wind=new float[256]; // Crust exposure area, m squared.
            foreach(Facet face in survey.Faces) // face is a candidate upland triangle.
            {
                Node a=face.A,b=face.B,c=face.C; // Shared corners.
                if(a.Kind!=1 || b.Kind!=1 || c.Kind!=1 ||
                   a.Inland<0 || b.Inland<0 || c.Inland<0)continue;
                V p=(a.Point+b.Point+c.Point)/3; // Triangle centre, m.
                V chart=WhiteShelf.EN(p); // Chart position, m.
                if(chart.Z>CrestN(chart.X)+2)continue;
                float area=V.Cross(b.Point-a.Point,c.Point-a.Point).Length()*.5f; // Surface area, m squared.
                float field=(a.Exposure+b.Exposure+c.Exposure)/3; // Mean mineral exposure.
                if(p.Y<130)lower[FieldBin(field)]+=area;
                else if(p.Y<220)upper[FieldBin(field)]+=area;
                float crust=(a.Wind+b.Wind+c.Wind)/3; // Mean wind exposure.
                wind[FieldBin(crust)]+=area;
            }
            float low=Threshold(lower,.358f); // Lower mountain threshold.
            float high=Threshold(upper,.157f); // Middle mountain threshold.
            float crustLimit=Threshold(wind,.301f); // Wind-crust threshold.
            foreach(Node node in survey.Nodes) // node is a shared mountain sample.
            {
                if(node.Kind!=1 || node.Inland<0)continue;
                float y=node.Point.Y; // Surface elevation, m.
                float boundary=Mix(low,high,Ease(111,149,y)); // Altitude-dependent mineral threshold.
                float field=node.Exposure-boundary; // Signed mineral exposure.
                float cover=2.01f-1.71f*field; // Mineral-to-snow contour coordinate.
                cover=Mix(cover,2.71f,Ease(196,220,y));
                if(node.Drain<-2.93f || y>=220)cover=2.71f;
                if(node.Inland>3 && y>1.6f)
                    node.Cover=Max(.47f,Min(2.71f,cover));
                node.Wind-=crustLimit;
            }
        }

        // node is a terrain sample. maximum is its maximum snow contour.
        static Mark Sample(Node node,float maximum)=>
            new Mark{Point=node.Point,Normal=node.Normal,Cover=Min(node.Cover,maximum)};

        // a,b are samples straddling a contour. level is the contour coordinate.
        static Mark Crossing(Mark a,Mark b,float level)
        {
            if(a.Cover<b.Cover)(a,b)=(b,a);
            float t=Sat((a.Cover-level)/(a.Cover-b.Cover)); // Crossing fraction.
            return new Mark{
                Point=V.Lerp(a.Point,b.Point,t),
                Normal=Unit(V.Lerp(a.Normal,b.Normal,t),Y),
                Cover=level
            };
        }

        // s is a material key. a,b,c are ordered terrain samples.
        void Skin(string s,Mark a,Mark b,Mark c)
        {
            V face=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Outward geometric normal.
            float softness=s==Snow || s==Crust?.987f:s==Thin || s==Dust?.952f:
                           s==Grass?.87f:s==Gravel?.75f:s==Wet?.39f:0; // Normal blend.
            V na=Unit(V.Lerp(face,a.Normal,softness),face); // First shading normal.
            V nb=Unit(V.Lerp(face,b.Normal,softness),face); // Second shading normal.
            V nc=Unit(V.Lerp(face,c.Normal,softness),face); // Third shading normal.
            V projection=(s==Snow || s==Crust || s==Grass || s==Thin || s==Dust) &&
                         face.Y>.43f?Y:face; // Texture projection normal.
            T(s,a.Point,b.Point,c.Point,face,Project(a.Point,projection,s),
              Project(b.Point,projection,s),Project(c.Point,projection,s),na,nb,nc);
        }

        // source is an ordered polygon. count is its vertex count.
        // upper,lower receive split polygons. level is a contour coordinate.
        // lowCount receives the lower polygon vertex count.
        static int Split(Mark[] source,int count,Mark[] upper,Mark[] lower,
                         float level,out int lowCount)
        {
            int highCount=0; // Upper vertex count.
            lowCount=0;
            Mark a=source[count-1]; // Previous sample.
            bool inside=a.Cover>level; // Previous membership flag.
            for(int i=0;i<count;i++) // i is a polygon vertex.
            {
                Mark b=source[i]; // Current sample.
                bool next=b.Cover>level; // Current membership flag.
                if(next!=inside)
                {
                    Mark c=Crossing(a,b,level); // Contour intersection.
                    upper[highCount++]=c;
                    lower[lowCount++]=c;
                }
                if(next)upper[highCount++]=b;
                else lower[lowCount++]=b;
                a=b;
                inside=next;
            }
            return highCount;
        }

        // face is an ordered terrain triangle. Return its material region.
        static int Region(Facet face)
        {
            if(face.A.Kind==2)return 2;
            if(face.A.Inland<0 || face.B.Inland<0 || face.C.Inland<0)return 3;
            return face.A.Kind;
        }

        // region is a material region index. stage is a material boundary index.
        static float BoundaryLevel(int region,int stage)
        {
            if(region==2)return stage==0?-1.43f:stage==1?-.64f:stage==2?0:1.14f;
            if(region==3)return stage==0?-1:0;
            if(region==1)return stage==0?-1:stage==1?0:stage==2?1.73f:2;
            return stage-1;
        }

        // region is a terrain region index. Return its contour count.
        static int Stages(int region)=>region==3?2:4;

        // s is a material key. polygon is ordered. count is its vertex count.
        void FanSkin(string s,Mark[] polygon,int count)
        {
            for(int i=1;i<count-1;i++) // i is a polygon fan interval.
                Skin(s,polygon[0],polygon[i],polygon[i+1]);
        }

        // a,b,c are source terrain nodes. polygon is an ordered snow polygon.
        // count is the remaining polygon vertex count.
        void WindSkin(Node a,Node b,Node c,Mark[] polygon,int count)
        {
            if(count<3)return;
            float low=Min(a.Wind,Min(b.Wind,c.Wind)); // Lowest wind coordinate.
            float high=Max(a.Wind,Max(b.Wind,c.Wind)); // Highest wind coordinate.
            if(low>=0 || high<=0)
            {
                FanSkin(low>=0?Crust:Snow,polygon,count);
                return;
            }
            V ab=b.Point-a.Point,ac=c.Point-a.Point; // Source triangle edges, m.
            float aa=V.Dot(ab,ab),bb=V.Dot(ab,ac),cc=V.Dot(ac,ac); // Metric coefficients, m squared.
            float det=aa*cc-bb*bb; // Metric determinant, m to fourth power.
            if(det<1e-10f){FanSkin(Snow,polygon,count);return;}
            for(int i=0;i<count;i++) // i is a remaining snow vertex.
            {
                Mark mark=polygon[i]; // Existing shared contour point.
                V d=mark.Point-a.Point; // Local displacement, m.
                float x=V.Dot(d,ab),z=V.Dot(d,ac); // Projected coordinates, m squared.
                float t=(x*cc-z*bb)/det,u=(z*aa-x*bb)/det; // Barycentric fractions.
                mark.Cover=a.Wind+t*(b.Wind-a.Wind)+u*(c.Wind-a.Wind);
                windA[i]=mark;
            }
            int lower; // Snow polygon size.
            int upper=Split(windA,count,windB,windC,0,out lower); // Crust polygon size.
            FanSkin(Snow,windC,lower);
            FanSkin(Crust,windB,upper);
        }

        // facet is a terrain triangle. id is its stable variation index.
        void Surface(Facet facet,int id)
        {
            Node a=facet.A,b=facet.B,c=facet.C; // Shared terrain samples.
            int region=Region(facet); // Material region index.
            if(region==3)
            {
                WallSkin(facet,id);
                return;
            }
            float minimum=Min(a.Cover,Min(b.Cover,c.Cover)); // Lowest contour value.
            float highest=Max(a.Cover,Max(b.Cover,c.Cover)); // Highest contour value.
            V p=(a.Point+b.Point+c.Point)/3; // Triangle centre, m.
            string dry=facet.Dry; // Exposed substrate.
            if(region==0 && p.Y<1.1f && Harbour(p)>.84f)dry=Road;
            if(region==1 && p.Y>6 && p.Y<120 && minimum<1.91f &&
               a.Drain+b.Drain+c.Drain>-6.7f)
            {
                V cross=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
                V normal=Unit(cross,Y); // Actual receiving normal.
                if(normal.Y>.52f)
                    mountainSites.Add(new StoneSite{
                        A=a.Point,B=b.Point,C=c.Point,Normal=normal,
                        Weight=Sat(2.13f-minimum),Seed=id
                    });
            }

            Mark[] source=clipA,dest=clipB; // Alternating contour buffers.
            source[0]=Sample(a,10);
            source[1]=Sample(b,10);
            source[2]=Sample(c,10);
            int count=3; // Current polygon vertex count.
            int stages=Stages(region); // Material boundary count.
            for(int stage=0;stage<stages && count>=3;stage++) // stage is a contour index.
            {
                float level=BoundaryLevel(region,stage); // Current threshold.
                if(minimum>level)continue;
                string below; // Lower material key.
                if(region==2)
                    below=stage==0?Wet:stage==1?Shingle:stage==2?Gravel:Thin;
                else if(region==1)
                    below=stage==0?Wet:stage==1?dry:stage==2?Scree:Dust;
                else
                    below=stage==0?Wet:stage==1?dry:stage==2?Thin:Dust;

                if(highest<=level)
                {
                    FanSkin(below,source,count);
                    return;
                }
                int lower; // Lower polygon size.
                int upper=Split(source,count,dest,clipC,level,out lower); // Upper polygon size.
                FanSkin(below,clipC,lower);
                (source,dest)=(dest,source);
                count=upper;
                minimum=level;
            }
            if(region<2)WindSkin(a,b,c,source,count);
            else FanSkin(Snow,source,count);
        }

        // survey is the uncommitted terrain. Return the skin triangle upper bound.
        static int SkinCost(Survey survey)
        {
            int total=survey.Faces.Count; // Original triangle count.
            foreach(Facet face in survey.Faces) // face is an ordered terrain triangle.
            {
                int region=Region(face); // Material region.
                if(region==3)
                {
                    Node a=face.A,b=face.B,c=face.C; // Shared shoreline samples.
                    if(!BankFace(a,b,c))continue;
                    float minimum=Min(a.Ledge,Min(b.Ledge,c.Ledge)); // Lower bank coordinate.
                    float maximum=Max(a.Ledge,Max(b.Ledge,c.Ledge)); // Upper bank coordinate.
                    for(int j=0;j<3;j++) // j is a bank material boundary.
                    {
                        float boundary=j-2; // Bank threshold.
                        if(minimum<=boundary && maximum>boundary)total+=2;
                    }
                    continue;
                }

                float low=Min(face.A.Cover,Min(face.B.Cover,face.C.Cover)); // Lowest contour.
                float high=Max(face.A.Cover,Max(face.B.Cover,face.C.Cover)); // Highest contour.
                if(region<2 && high>2)
                {
                    float w0=Min(face.A.Wind,Min(face.B.Wind,face.C.Wind)); // Lower wind coordinate.
                    float w1=Max(face.A.Wind,Max(face.B.Wind,face.C.Wind)); // Upper wind coordinate.
                    if(w0<0 && w1>0)total+=2;
                }
                int stages=Stages(region); // Material threshold count.
                for(int j=0;j<stages;j++) // j is a material boundary.
                {
                    float level=BoundaryLevel(region,j); // Threshold coordinate.
                    if(low<=level && high>level)total+=2;
                }
            }
            return total;
        }

        // a,b are upper edge endpoints, m. f is outward.
        // material is the termination surface key.
        void Skirt(V a,V b,V f,string material)
        {
            V l=Flat(a)+Y*Bed,r=Flat(b)+Y*Bed; // Submerged edge, m.
            int count=Bigger(1,(int)Ceiling(Max(a.Y-Bed,b.Y-Bed)/105)); // Vertical intervals.
            for(int j=0;j<count;j++) // j is a wall interval.
            {
                float u=(float)j/count,v=(float)(j+1)/count; // Elevation fractions.
                Q(material,V.Lerp(l,a,u),V.Lerp(r,b,u),
                  V.Lerp(r,b,v),V.Lerp(l,a,v),f);
            }
        }

        // line is an ordered boundary, m. sign selects the outward side.
        // material is the termination surface key.
        void Boundary(List<V> line,float sign,string material)
        {
            for(int i=0;i<line.Count-1;i++) // i is a boundary interval.
            {
                V a=line[i],b=line[i+1]; // Edge endpoints, m.
                V f=V.Cross(Y,Flat(b-a))*sign; // Outward direction.
                Skirt(a,b,f,material);
            }
        }

        // line is an ordered boundary, m. Return skirt triangle count.
        static int BoundaryCost(List<V> line)
        {
            int total=0; // Skirt triangle count.
            for(int i=1;i<line.Count;i++) // i is a boundary vertex.
                total+=2*Bigger(1,(int)Ceiling((Max(line[i-1].Y,line[i].Y)-Bed)/105));
            return total;
        }

        // survey contains ordered ground triangles.
        void IndexSurvey(Survey survey)
        {
            foreach(Facet face in survey.Faces) // face is an original triangle.
            {
                V a=face.A.Point,b=face.B.Point,c=face.C.Point; // Corners, m.
                if(V.Cross(b-a,c-a).Y>1e-8f)Index(a,b,c);
            }
        }

        // p is a world point, m. Return signed distance outside charted land, m.
        static float Outside(V p)
        {
            V q=Flat(p); // Horizontal position, m.
            float best=float.MaxValue; // Minimum outside distance, m.
            foreach(V[] polygon in WhiteShelf.Map.Land) // polygon is a land outline, m.
                best=Min(best,BellWater.Gap(q,polygon));
            return best;
        }

        // p is a buried stone centre, m. a,b are horizontal unit axes.
        // w,d,h are half-width, half-depth and exposed height, m.
        // seed identifies the stone. s is the material key.
        void Stone(V p,V a,V b,float w,float d,float h,int seed,string s)
        {
            const int count=5; // Plan vertex count.
            V[] low=new V[count],high=new V[count]; // Rock corners, m.
            float phase=Turn*H(seed,130); // Angular phase, radians.
            V bottom=p-Y*(h+.33f),top=p+Y*h; // Lower and upper centres, m.
            for(int i=0;i<count;i++) // i is a rock corner.
            {
                float angle=phase+Turn*i/count+.11f*R(seed,i+131); // Bearing, radians.
                V v=(a*(Cos(angle)*w)+b*(Sin(angle)*d))*
                    (.83f+.17f*H(seed,i+141)); // Plan offset, m.
                low[i]=bottom+v;
                high[i]=p+v*(.59f+.31f*H(seed,i+151))+
                        Y*h*(.38f+.51f*H(seed,i+161));
            }
            for(int i=0;i<count;i++) // i is a rock flank.
            {
                int k=(i+1)%count; // Wrapped corner index.
                V f=Flat((low[i]+low[k])*.5f-p); // Outward direction.
                Q(s,low[i],low[k],high[k],high[i],f);
                Tri(s,top,high[i],high[k],Y);
                Tri(s,bottom,low[k],low[i],-Y);
            }
        }

        // root is plan centre, m. t,f are horizontal unit axes.
        // w,d are half-spans, m. floor,top are elevations, m.
        // seed identifies a slab. side,cap are material keys.
        void Slab(V root,V t,V f,float w,float d,float floor,float top,
                  int seed,string side,string cap)
        {
            const int sides=6; // Bevelled footprint corner count.
            V[] low=new V[sides],high=new V[sides]; // Section corners, m.
            float bevel=.39f+.29f*H(seed,180); // First bevel fraction.
            float shoulder=.56f+.24f*H(seed,181); // Opposite bevel fraction.
            float taper=.79f+.17f*H(seed,182); // Upper section multiplier.
            float rise=Max(.16f,top-floor); // Solid height, m.
            V shift=t*(w*.16f*R(seed,183))+f*(d*.19f*R(seed,184)); // Joint offset, m.
            V[] plan={
                -t*w-f*(d*.73f),-t*(w*bevel)+f*d,
                t*(w*shoulder)+f*d,t*w+f*(d*.39f),
                t*(w*.88f)-f*d,-t*(w*.63f)-f*d
            }; // Ordered plan offsets, m.
            V o=Flat(root); // Plan centre, m.
            float tilt=.12f*R(seed,185); // Cap gradient, m/m.
            for(int i=0;i<sides;i++) // i is a footprint corner.
            {
                float variation=Min(.13f,rise*.073f)*R(seed,i+187); // Cap fracture relief, m.
                low[i]=o+plan[i]+Y*floor;
                high[i]=o+plan[i]*taper+shift+Y*(top+tilt*V.Dot(plan[i],t)+variation);
            }
            V lower=o+Y*floor,upper=o+shift+Y*top; // Section centres, m.
            for(int i=0;i<sides;i++) // i is a slab flank.
            {
                int j=(i+1)%sides; // Wrapped corner index.
                V outward=Flat((low[i]+low[j])*.5f-lower); // Outward direction.
                Q(side,low[i],low[j],high[j],high[i],outward);
                Tri(cap,upper,high[i],high[j],Y);
                Tri(side,lower,low[j],low[i],-Y);
            }
        }

        // site is a terrain triangle. seed selects a position within its interior.
        static V StoneContact(StoneSite site,int seed)
        {
            float a=.09f+.79f*H(seed,1144); // First edge fraction.
            float b=.08f+.77f*H(seed,1145); // Second edge fraction.
            return V.Lerp(V.Lerp(site.A,site.B,a),site.C,b);
        }

        // count is the additional mountain stone count.
        void MountainStones(int count)
        {
            int total=mountainSites.Count; // Eligible rockfield triangle count.
            if(total==0)return;
            int placed=0; // Completed loose stone count.
            for(int i=0;i<count*3 && placed<count;i++) // i is a cluster candidate.
            {
                int seed=150000+i; // Cluster seed.
                int index=Smaller(total-1,(int)(H(seed,1146)*total)); // Contact index.
                StoneSite site=mountainSites[index]; // Chosen snowfield contact.
                if(H(seed,1147)>.31f+.69f*site.Weight)continue;
                V root=StoneContact(site,seed); // Field centre, m.
                V across=Unit(V.Cross(Y,site.Normal),X); // Approximate contour direction.
                V down=V.Cross(Y,across); // Cross-contour direction.
                int group=2+(int)(6*H(seed,1148)); // Loose group size.
                for(int j=0;j<group && placed<count;j++) // j is a mountain stone.
                {
                    int id=seed*11+j; // Individual stone seed.
                    V p=Flat(root)+across*(3.49f*R(id,1149))+down*(1.93f*R(id,1150)); // Plan position, m.
                    float h=HeightAt(p); // Actual surface elevation, m.
                    if(h<4 || h>120 || Abs(h-root.Y)>4.1f)continue;
                    float size=.201f+.59f*H(id,1151); // Half-width, m.
                    float rise=size*(.51f+.47f*H(id,1152)); // Stone rise, m.
                    p.Y=h-rise*(.36f+.23f*H(id,1153));
                    Stone(p,across,down,size,size*(.57f+.33f*H(id,1154)),
                          rise,id,Rock);
                    placed++;
                }
            }
        }

        // budget is the boat-side shingle allocation, triangles.
        void NearShingle(int budget)
        {
            int total=tideLine.Count-1; // Waterline interval count.
            if(total<60)return;
            int wanted=Smaller(350,budget/8); // Requested cobble count.
            int placed=0; // Completed cobble count.
            for(int i=0;i<3500 && placed<wanted;i++) // i is a shingle group candidate.
            {
                int seed=237000+i; // Group seed.
                int index=25+(int)(H(seed,1380)*(total*.55f-25)); // Near-side interval index.
                index=Smaller(total-1,index);
                V a=tideLine[index],b=tideLine[index+1]; // Waterline endpoints, m.
                V axis=Unit(b-a,-Z); // Along-beach direction.
                V inward=V.Cross(axis,Y); // Inland unit direction.
                V root=V.Lerp(a,b,H(seed,1381)); // Group anchor, m.
                if(F(root,16,1382)<-.46f)continue;
                float band=H(seed,1383)<.62f?.79f:2.94f; // Shingle band depth, m.
                int group=3+(int)(6*H(seed,1384)); // Group cobble count.
                for(int j=0;j<group && placed<wanted;j++) // j is a band cobble.
                {
                    int id=seed*13+j; // Cobble seed.
                    float d=Max(.16f,band+.69f*R(id,1385)); // Inland displacement, m.
                    V p=root+axis*(1.23f*R(id,1386))+inward*d; // Plan centre, m.
                    float h=HeightAt(p); // Beach elevation, m.
                    if(h<0 || h>1.04f)continue;
                    p.Y=h;
                    float size=.15f+.45f*H(id,1387); // Full stone width, m.
                    AngularCobble(p,Y,size,id,h<.38f?Wet:Shingle);
                    placed++;
                }
            }
        }

        // row is a closed seam section, m. normal is its outward direction.
        void RockCap(V[] row,V normal)
        {
            for(int j=1;j<4;j++) // j is a section cap interval.
                Tri(Rock,row[0],row[j],row[j+1],normal);
        }

        // start is a plan root, m. length is run, m. angle is dip, radians.
        // thickness is band thickness, m. seed identifies a seam.
        void RockBand(V start,float length,float angle,float thickness,int seed)
        {
            V axis=X*Cos(angle)+Z*Sin(angle); // Band direction.
            V outward=V.Cross(Y,axis); // Downslope direction.
            int count=Bigger(5,(int)Ceiling(length/1.91f)); // Longitudinal intervals.
            V[] previous=null; // Prior closed section, m.
            V lastPoint=V.Zero; // Previous ground sample, m.
            float lastFront=0,lastRear=0; // Previous edge elevations, m.
            bool active=false; // Open seam run flag.
            const float grade=.46630766f; // Tangent of 25 degrees, m/m.
            for(int i=0;i<=count;i++) // i is a band sample.
            {
                float u=(float)i/count; // Longitudinal fraction.
                V p=start+axis*(length*u); // Nominal root, m.
                p+=outward*(.63f*F(p,11,984)+.21f*F(p,4,985));
                float width=.47f*thickness*(.77f+.31f*H(seed,i+243)); // Half-depth, m.
                float taper=.23f+.77f*Ease(0,.14f,Min(u,1-u)); // Terminal taper.
                float rise=thickness*(.37f+.48f*H(seed,i+244))*taper; // Exposed rise, m.
                V front=p+outward*width,rear=p-outward*width; // Section roots, m.
                float hf=HeightAt(front),hr=HeightAt(rear); // Snow elevations, m.
                float centre=HeightAt(p); // Ground centre elevation, m.
                float low=Min(hf,hr)-1.58f; // Buried elevation, m.
                float top=Max(hf+.18f,Min(hr+rise*.39f,hf+rise)); // Crest elevation, m.
                V[] row={
                    front+Y*low,
                    front+Y*(hf+.61f*rise),
                    p+outward*(width*.19f)+Y*top,
                    rear+Y*(hr-.13f),
                    rear+Y*low
                }; // Closed rock section, m.
                if(previous!=null)
                {
                    float distance=V.Distance(p,Flat(lastPoint)); // Horizontal sample separation, m.
                    float climb=Abs(centre-lastPoint.Y); // Ground elevation difference, m.
                    float sideClimb=Abs((hf+hr-lastFront-lastRear)*.5f); // Mean edge rise, m.
                    bool allowed=Max(climb,sideClimb)<=grade*distance; // Acceptable seam inclination.
                    if(allowed)
                    {
                        if(!active)RockCap(previous,-axis);
                        Q(Rock,previous[0],row[0],row[1],previous[1],outward);
                        Q(Rock,previous[1],row[1],row[2],previous[2],outward+Y);
                        Q(Thin,previous[2],row[2],row[3],previous[3],Y);
                        Q(Dark,previous[3],row[3],row[4],previous[4],-outward);
                        Q(Dark,previous[4],row[4],row[0],previous[0],-Y);
                        active=true;
                    }
                    else
                    {
                        if(active)RockCap(previous,axis);
                        active=false;
                    }
                }
                previous=row;
                lastPoint=p+Y*centre;
                lastFront=hf;
                lastRear=hr;
            }
            if(active)RockCap(previous,axis);
        }

        // x,z are chart coordinates, m. length and thickness are dimensions, m.
        // dip is inclination, degrees. seed controls irregular breaks.
        void BrokenBand(float x,float z,float length,float dip,float thickness,int seed)
        {
            float angle=dip*PI/180; // Band angle, radians.
            V axis=X*Cos(angle)+Z*Sin(angle); // Longitudinal direction.
            float at=0; // Distance from start, m.
            int piece=0; // Segment index.
            while(at<length-3)
            {
                float run=Min(length-at,8.1f+19.8f*H(seed,piece+986)); // Segment length, m.
                V root=P(x,z)+axis*at; // Segment root, m.
                RockBand(root,run,angle,thickness*(.78f+.34f*H(seed,piece+987)),
                         seed*17+piece);
                at+=run+2.7f+8.1f*H(seed,piece+988);
                piece++;
            }
        }

        // Retain the fine seams from the preceding pass.
        void Outcrops()
        {
            BrokenBand(119,1356,79,15,2.45f,421);
            BrokenBand(205,1383,68,10,2.18f,422);
            BrokenBand(279,1389,84,-14,2.61f,423);
            BrokenBand(356,1357,37,-18,1.69f,424);
            BrokenBand(145,1191,83,13,2.53f,425);
            BrokenBand(237,1221,32,9,1.28f,426);
            BrokenBand(342,1287,71,-17,2.13f,427);
            BrokenBand(420,1259,24,-11,1.35f,428);
            BrokenBand(498,1319,39,12,1.72f,429);
            BrokenBand(563,1334,89,-12,2.76f,430);
            BrokenBand(678,1363,33,-16,1.93f,431);
            BrokenBand(713,1361,48,-18,2.29f,432);
            BrokenBand(810,1401,47,-10,1.56f,433);
            BrokenBand(86,1280,29,18,1.37f,434);
            BrokenBand(461,1217,33,11,1.45f,435);
            BrokenBand(280,1147,45,-13,1.69f,436);
            BrokenBand(192,1321,31,17,1.12f,437);
            BrokenBand(621,1248,26,9,1.29f,438);
        }

        // Six driftwood tangles and sixty grass tufts in eight windblown patches.
        void Wrack()
        {
            V[] coast=WhiteShelf.Map.Land[2]; // Spit outline, m.
            float[] positions={.38f,.74f,.31f,.78f,.29f,.68f}; // Tangle fractions.
            int[] segments={1,2,3,3,4,4}; // Shore segment indices.
            for(int i=0;i<6;i++) // i is a driftwood group.
            {
                int k=segments[i]; // Shore segment index.
                V a=coast[k],b=coast[k+1]; // Segment endpoints, m.
                V axis=Unit(b-a,-Z); // Alongshore unit direction.
                V inward=V.Cross(axis,Y); // Inland unit direction.
                V root=BeachEdge(coast,k,k+1,positions[i])+
                       inward*(5.13f+1.79f*H(i,1390)); // Group origin, m.
                int count=6+(int)(4*H(i,1391)); // Log count.
                for(int j=0;j<count;j++) // j is a driftwood log.
                {
                    int seed=248000+i*31+j; // Log seed.
                    V p=root+axis*(1.83f*R(seed,1392))+
                        inward*(.94f*R(seed,1393)); // Log centre, m.
                    V direction=Unit(axis+inward*(1.51f*R(seed,1394)),axis); // Log direction.
                    float half=1.13f+1.61f*H(seed,1395); // Half-length, m.
                    float radius=.109f+.127f*H(seed,1396); // Radius, m.
                    V l=p-direction*half,r=p+direction*half; // Endpoints, m.
                    l.Y=HeightAt(l)+radius*.51f;
                    r.Y=HeightAt(r)+radius*.51f;
                    if(Min(l.Y,r.Y)<.09f)continue;
                    Tube(j%3==0?Pile:Wood,l,r,radius,radius*.64f,5,false);
                    if(j%3==1)
                    {
                        V limb=V.Lerp(l,r,.36f); // Branch root, m.
                        Tube(Wood,limb,limb+inward*.63f+Y*.29f,
                             radius*.49f,.034f,4,false);
                    }
                }
            }

            int[] counts={7,8,6,9,7,8,7,8}; // Tufts per patch.
            int[] edges={1,2,2,3,3,3,4,4}; // Patch shore segment indices.
            float[] stations={.61f,.27f,.73f,.21f,.53f,.81f,.34f,.71f}; // Patch fractions.
            for(int i=0;i<counts.Length;i++) // i is a dead grass patch.
            {
                int k=edges[i]; // Shore segment index.
                V a=coast[k],b=coast[k+1]; // Segment endpoints, m.
                V axis=Unit(b-a,-Z); // Alongshore unit direction.
                V inward=V.Cross(axis,Y); // Inland unit direction.
                V root=BeachEdge(coast,k,k+1,stations[i])+
                       inward*(6.13f+4.3f*H(i,1703)); // Patch centre, m.
                float length=1.37f+1.46f*H(i,1704); // Patch half-length, m.
                for(int j=0;j<counts[i];j++) // j is an individual tuft.
                {
                    int seed=337000+i*23+j; // Tuft seed.
                    float position=(j+.27f*R(seed,1705))/Max(1,counts[i]-1); // Patch fraction.
                    V p=root+axis*(length*(2*position-1))+
                        inward*(.71f*R(seed,1706)); // Root plan point, m.
                    p.Y=HeightAt(p)-.071f;
                    float height=.4f+.4f*H(seed,1707); // Tuft height, m.
                    float spread=.63f+.43f*H(seed,1708); // Tuft half-width, m.
                    StrawTuft(p,axis,inward,height,spread,seed);
                }
            }

            V post=P(651,639); // Southern post axis, m.
            post.Y=HeightAt(post);
            Drum(Steel,post-Y*.16f,.37f,.32f,.58f,10);
            Drum(Steel,post+Y*.38f,.132f,.076f,8.18f,10);
            Drum(Steel,post+Y*8.46f,.31f,.31f,.12f,10);
            Drum(Lamp,post+Y*8.58f,.16f,.16f,.31f,10);
            Drum(Steel,post+Y*8.89f,.23f,.11f,.11f,10);
        }

        // angle,centre,width are bearings and angular half-width, radians.
        static float Cleft(float angle,float centre,float width)
        {
            float d=Abs(Atan2(Sin(angle-centre),Cos(angle-centre))); // Angular separation, radians.
            return 1-Ease(.09f*width,width,d);
        }

        // t is relative wall elevation. index selects the stack.
        static float StackRadius(float t,int index)
        {
            float r=.778f-.695f*t; // Principal radius fraction.
            float lower=.019f*Ease(.09f,.13f,t)-.022f*Ease(.24f,.29f,t); // Lower step fraction.
            float upper=.017f*Ease(.59f,.63f,t)-.018f*Ease(.78f,.81f,t); // Upper step fraction.
            return Max(.069f,r+lower+upper)*(index==0?1:index==1?1.055f:1.12f);
        }

        // x,z are normalized summit coordinates. index identifies the stack.
        static float Crown(float x,float z,int index)
        {
            float notch=Abs(x+.17f*z-.018f); // Notch offset, radius fraction.
            float cleft=(index==0?.073f:.052f)*(1-Ease(.009f,.039f,notch)); // Notch fraction.
            float broken=.008f*Noise(x*21,z*21,360+index); // Broken cap fraction.
            float block=1-Ease(.039f,.079f,Max(Abs(x+.034f),Abs(z-.016f))); // Upper block weight.
            return .918f+.057f*block-.127f*x+.061f*z-cleft+broken;
        }

        // a,b,c are ordered rock corners, m. f is the outward direction.
        // ca,cb,cc are signed snow values. substrate is the exposed rock material.
        void LedgeSkin(V a,V b,V c,V f,float ca,float cb,float cc,string substrate)
        {
            bool x=ca>0,y=cb>0,z=cc>0; // Snow membership flags.
            if(x==y && y==z)
            {
                Tri(x?Snow:substrate,a,b,c,f);
                return;
            }
            if(x==y)
            {
                (a,b,c)=(c,a,b);
                (ca,cb,cc)=(cc,ca,cb);
            }
            else if(x==z)
            {
                (a,b,c)=(b,c,a);
                (ca,cb,cc)=(cb,cc,ca);
            }
            float u=Sat(ca/(ca-cb)),v=Sat(ca/(ca-cc)); // Crossing fractions.
            V ab=V.Lerp(a,b,u),ac=V.Lerp(a,c,v); // Snow boundary, m.
            string one=ca>0?Snow:substrate,two=ca>0?substrate:Snow; // Material keys.
            Tri(one,a,ab,ac,f);
            Tri(two,ab,b,c,f);
            Tri(two,ab,c,ac,f);
        }

        // p is a ledge point, m. centre is the local stack centre, m.
        // depth is shelf depth, m. seed selects the geological field.
        static float LedgeCover(V p,V centre,float depth,int seed)
        {
            V f=Unit(Flat(p-centre),X); // Radial unit direction.
            float lee=-.79f*f.X-.61f*f.Z; // Southwestern aspect.
            float field=.26f*F(p,3.63f,seed)+.15f*F(p,1.47f,seed+1); // Scouring field.
            return Min(lee-.24f,lee*.72f+field+.27f*Sat(depth/1.3f)-.53f);
        }

        // a,b,c,d are wall corners, m. f is the outward direction.
        // phase is texture phase, repeats. source,reach are elevation and length, m.
        void Wash(V a,V b,V c,V d,V f,float phase,float source,float reach)
        {
            float width=Max(.04f,(V.Distance(a,b)+V.Distance(c,d))*.5f); // Wall width, m.
            float right=phase+width/6.8f; // Right phase, repeats.
            float va=Max(.012f,Min(.947f,.94f+(a.Y-source)/reach)); // Lower left V, repeats.
            float vb=Max(.012f,Min(.947f,.94f+(b.Y-source)/reach)); // Lower right V, repeats.
            float vc=Max(.012f,Min(.947f,.94f+(c.Y-source)/reach)); // Upper right V, repeats.
            float vd=Max(.012f,Min(.947f,.94f+(d.Y-source)/reach)); // Upper left V, repeats.
            T(Birds,a,b,c,f,new UV(phase,va),new UV(right,vb),new UV(right,vc));
            T(Birds,a,c,d,f,new UV(phase,va),new UV(right,vc),new UV(phase,vd));
        }

        // s is a charted stack. index selects the Priest or either neighbour.
        void MakeStack(WhiteShelf.Stack s,int index)
        {
            int count=index==0?88:index==1?50:38; // Circumference intervals.
            int courses=index==0?25:index==1?14:9; // Vertical intervals.
            const int caps=4; // Inward crown rings.
            int seed=5100+index*300; // Geological seed.
            float radius=s.Radius,tall=s.Tall; // Charted dimensions, m.
            V lean=Unit(X-.41f*Z,X)*(tall*Tan((index==0?7.65f:6.4f)*PI/180)); // Crown shift, m.
            V axis=Rad(.94f+.24f*index),side=V.Cross(Y,axis); // Principal axes.
            V[] rim=new V[count],shelf=new V[count]; // Waterline and wet shelf, m.
            V[,] ring=new V[2*courses+1,count]; // Wall rings, m.
            V[,] cap=new V[caps+1,count]; // Summit rings, m.
            float[,] crown=new float[caps+1,count]; // Raw summit fractions.
            float[,] steps=new float[courses+1,count]; // Shelf depths, m.
            float[] top=new float[count]; // Crown radii, m.
            float[] course=new float[courses+1]; // Relative fracture elevations.
            float highest=Crown(0,0,index); // Highest raw summit fraction.
            float sum=0; // Sum of course weights.
            for(int j=1;j<=courses;j++) // j is a geological interval.
            {
                sum+=.54f+1.01f*H(seed,j+370);
                course[j]=sum;
            }
            for(int j=1;j<=courses;j++)course[j]/=sum; // j is a normalized course.

            for(int i=0;i<count;i++) // i is a geological ray.
            {
                float angle=Turn*i/count; // Bearing, radians.
                V f=Rad(angle); // Radial direction.
                float x=V.Dot(f,axis),z=V.Dot(f,side); // Principal components.
                float broken=.013f*Noise(x*4.7f,z*4.7f,seed)+.006f*R(seed,i+371); // Rim irregularity.
                top[i]=radius*Max(.059f,.088f+broken);
                float group=Max(Cleft(angle,.51f,.49f),Max(Cleft(angle,2.32f,.61f),
                                Cleft(angle,4.78f,.72f))); // Shelf group influence.
                float reach=radius-Min(2.36f,radius*.14f)*(1-group); // Waterline radius, m.
                rim[i]=s.Point+f*reach;
                float shelfRadius=reach-Min(.67f,radius*.042f); // Shelf radius, m.
                shelf[i]=s.Point+f*shelfRadius+Y*(.18f+.23f*group+.081f*H(seed,i+373));
                for(int j=0;j<=caps;j++) // j is a crown ring.
                {
                    float r=top[i]*(1-(float)j/(caps+1))/radius; // Cap radius fraction.
                    crown[j,i]=Crown(x*r,z*r,index);
                    highest=Max(highest,crown[j,i]);
                }
            }

            for(int i=0;i<count;i++) // i is a fracture profile.
            {
                float angle=Turn*i/count; // Bearing, radians.
                V f=Rad(angle); // Radial direction.
                float peak=tall*crown[0,i]/highest; // Crown elevation, m.
                float baseY=.63f+.21f*H(seed,i+435); // Root elevation, m.
                float root=radius*(.765f+.039f*F(s.Point+f*radius,5,seed+436)); // Root radius, m.
                ring[0,i]=s.Point+f*root+Y*baseY+lean*(baseY/tall);
                float prior=baseY; // Prior course elevation, m.
                for(int j=1;j<courses;j++) // j is a fracture course.
                {
                    float t=course[j]; // Relative elevation.
                    float main=StackRadius(t,index); // Radius fraction.
                    float nominal=Mix(baseY,peak,t); // Nominal elevation, m.
                    V sample=s.Point+f*(radius*main)+Y*nominal+lean*(nominal/tall); // World sample, m.
                    float warp=.71f*StoneField(sample,8.3f,5.7f,seed+437)+
                               .21f*V.Dot(f,axis); // Bedding shift, m.
                    float y=Max(prior+.15f,Min(peak-.13f*(courses-j)-.13f,
                                nominal+warp*Sin(PI*t))); // Ordered elevation, m.
                    int code; // Geological block identifier.
                    float block=JointDepth(sample,.83f,seed+440,out code)-1.3f; // Block displacement, m.
                    float mass=StoneField(sample,11.8f,8.7f,seed+441); // Main mass field.
                    float chip=StoneField(sample,1.78f,1.43f,seed+442); // Small fracture field.
                    float broken=Min(radius*.071f,1.31f)*mass+
                                 Min(radius*.043f,.73f)*block+.14f*chip; // Radius change, m.
                    float faceting=.47f+.53f*(1-Ease(.83f,1,t)); // Crown attenuation.
                    float r=radius*main+broken*faceting; // Local trunk radius, m.
                    float patch=StoneField(sample,5.7f,3.8f,seed+443); // Ledge continuity.
                    float shelfDepth=Ease(.02f,.61f,patch)*
                        (.29f+1.08f*H(code,444))*(1-.32f*t); // Shelf depth, m.
                    float outer=Min(radius*.875f,Max(radius*.063f,r+.37f*shelfDepth)); // Lip radius, m.
                    float inner=Max(radius*.052f,outer-shelfDepth); // Rear radius, m.
                    float lip=.031f+.083f*Sat(shelfDepth); // Shelf rise, m.
                    steps[j,i]=outer-inner;
                    ring[2*j-1,i]=s.Point+f*outer+Y*y+lean*(y/tall);
                    ring[2*j,i]=s.Point+f*inner+Y*(y+lip)+lean*((y+lip)/tall);
                    prior=y+lip;
                }
                ring[2*courses-1,i]=s.Point+f*top[i]+Y*(peak-.09f)+lean*((peak-.09f)/tall);
                ring[2*courses,i]=s.Point+f*top[i]+Y*peak+lean*(peak/tall);
                for(int j=0;j<=caps;j++) // j is a summit ring.
                {
                    float u=1-(float)j/(caps+1); // Remaining radius fraction.
                    float y=tall*crown[j,i]/highest; // Summit elevation, m.
                    cap[j,i]=s.Point+f*(top[i]*u)+Y*y+lean*(y/tall);
                }
                cap[0,i]=ring[2*courses,i];
            }

            V bottom=s.Point+Y*Bed; // Submerged centre, m.
            float centreY=tall*Crown(0,0,index)/highest; // Crown centre elevation, m.
            V centre=s.Point+lean*(centreY/tall)+Y*centreY; // Crown centre, m.
            for(int i=0;i<count;i++) // i is a circumference interval.
            {
                int k=(i+1)%count; // Wrapped ray.
                V f=Rad(Turn*(i+.5f)/count); // Radial direction.
                V a=rim[i]+Y*Bed,b=rim[k]+Y*Bed; // Submerged edge, m.
                Q(Wet,a,b,rim[k],rim[i],f);
                Tri(Wet,bottom,b,a,-Y);
                Q(Wet,rim[i],rim[k],shelf[k],shelf[i],Y);
                Q(Wet,shelf[i],shelf[k],ring[0,k],ring[0,i],Y);
                float source=-100; // Active colony elevation, m.
                float reach=0; // Runoff length, m.
                float phase=0; // Stain phase, repeats.
                for(int j=2*courses-1;j>=0;j--) // j is a wall or ledge interval.
                {
                    V l=ring[j,i],r=ring[j,k]; // Lower edge, m.
                    V q=ring[j+1,k],w=ring[j+1,i]; // Upper edge, m.
                    V mid=(l+r+q+w)*.25f; // Patch centre, m.
                    bool ledge=(j&1)==1 && j<2*courses-1; // Shelf flag.
                    int layer=(j+1)/2; // Fracture layer.
                    float shade=StoneField(mid,4.7f,4.1f,seed+450); // Fracture shading.
                    string material=mid.Y<1.24f?Wet:shade<-.49f?Dark:Rock; // Rock finish.
                    if(ledge)
                    {
                        float depth=(steps[layer,i]+steps[layer,k])*.5f; // Shelf depth, m.
                        if(depth>.49f && mid.Y>tall*.39f && F(mid,3.9f,seed+454)>.017f)
                        {
                            V origin=s.Point+lean*(mid.Y/tall); // Local stack centre, m.
                            float c0=LedgeCover(l,origin,depth,seed+451); // First snow value.
                            float c1=LedgeCover(r,origin,depth,seed+451); // Second snow value.
                            float c2=LedgeCover(q,origin,depth,seed+451); // Third snow value.
                            float c3=LedgeCover(w,origin,depth,seed+451); // Fourth snow value.
                            LedgeSkin(l,r,q,V.Zero,c0,c1,c2,material);
                            LedgeSkin(l,q,w,V.Zero,c0,c2,c3,material);
                        }
                        else Q(material,l,r,q,w,V.Zero);
                        if(depth>.59f && mid.Y>tall*.32f && F(mid,5.7f,seed+452)>.03f)
                        {
                            source=mid.Y;
                            reach=2.1f+6.83f*H(seed+i/3,layer+453);
                            phase=Turn*i*radius/6.8f+.173f*layer;
                        }
                    }
                    else if(source>mid.Y && source-mid.Y<reach)
                        Wash(l,r,q,w,V.Zero,phase,source,reach);
                    else Q(material,l,r,q,w,V.Zero);
                }
                for(int j=0;j<caps;j++) // j is a crown interval.
                {
                    V l=cap[j,i],r=cap[j,k],q=cap[j+1,k],w=cap[j+1,i]; // Crown corners, m.
                    Q(Rock,l,r,q,w,V.Zero);
                }
                Tri(Rock,centre,cap[caps,i],cap[caps,k],V.Zero);
            }

            int groups=index==0?4:3; // Isolated slab group count.
            for(int g=0;g<groups;g++) // g is a broken shelf group.
            {
                float middle=g==0?.48f:g==1?2.29f:g==2?4.73f:5.82f; // Bearing, radians.
                int fragments=index==0?5+(int)(5*H(seed,g+470)):3+(int)(3*H(seed,g+470)); // Slab count.
                for(int i=0;i<fragments;i++) // i is a shelf slab.
                {
                    int id=seed*13+g*31+i; // Slab seed.
                    float angle=middle+.34f*R(id,471); // Bearing, radians.
                    V f=Rad(angle),t=V.Cross(Y,f); // Radial and tangential axes.
                    float w=.49f+1.52f*H(id,472); // Slab half-width, m.
                    float d=.51f+1.29f*H(id,473); // Slab half-depth, m.
                    float y=.27f+1.27f*H(id,474); // Slab elevation, m.
                    float range=Min(radius-.38f-.87f*H(id,475),
                        Sqrt(Max(.01f,(radius+1.31f)*(radius+1.31f)-w*w))-d-.25f); // Safe radius, m.
                    Slab(s.Point+f*range,t,f,w,d,-.61f,y,id,Wet,y>.93f?Dark:Wet);
                }
            }
        }

        // Construct all three charted sea stacks.
        void Stacks()
        {
            recording=true;
            for(int i=0;i<WhiteShelf.Map.Stacks.Length;i++) // i is a stack index.
                MakeStack(WhiteShelf.Map.Stacks[i],i);
            recording=false;
        }

        // p is a pile axis, m. steel selects steel construction.
        // top is the supporting head elevation, m.
        void Support(V p,bool steel,float top)
        {
            float radius=steel?.217f:.263f; // Pile radius, m.
            Drum(steel?Steel:Pile,p+Y*Bed,radius*1.05f,radius,top-Bed,8);
            Drum(steel?Rust:Wood,p+Y*(top-.25f),radius*1.13f,radius*1.13f,.23f,8);
        }

        // p is a bollard foot, m.
        void Bollard(V p)
        {
            Box(Steel,p+Y*.052f,.61f,.104f,.53f);
            Drum(Steel,p+Y*.10f,.157f,.128f,.36f,10);
            Drum(Steel,p+Y*.46f,.209f,.209f,.086f,10);
            for(int i=0;i<4;i++) // i is a mounting bolt.
                Drum(Rust,p+X*((i&1)==0?-.22f:.22f)+Z*((i&2)==0?-.18f:.18f)+
                     Y*.101f,.028f,.028f,.036f,5);
        }

        // p is a tire centre, m. tangent and inward are horizontal unit axes.
        void Tire(V p,V tangent,V inward)
        {
            Ring(Rubber,p,Y,tangent,.444f,.139f,15,6);
            for(int j=0;j<2;j++) // j is a suspension rope.
            {
                float side=j==0?-1:1; // Lateral sign.
                V a=p+Y*.39f+tangent*(side*.17f); // Tire attachment, m.
                V b=p+Y*.61f+tangent*(side*.22f)+inward*.27f; // Quay attachment, m.
                Beam(Rope,a,b,.043f,.043f);
            }
        }

        // a,b are wall endpoints, m. f is the outward unit direction.
        // seed identifies the edge. east selects the protected tying face.
        void EdgeIce(V a,V b,V f,int seed,bool east)
        {
            float length=V.Distance(a,b); // Edge length, m.
            V axis=Unit(b-a,Z); // Edge unit tangent.
            float at=.53f+.94f*H(seed,481); // Current cluster start, m.
            int group=0; // Cluster index.
            while(at<length-.63f)
            {
                int id=seed*41+group; // Cluster variation seed.
                int count=3+(int)(7*H(id,482)); // Drip count.
                float span=.37f+.79f*H(id,483); // Cluster width, m.
                span=Min(span,length-at-.13f);
                V root=a+axis*(at+span*.5f)+Y*.483f+f*(east?-.114f:.027f); // Rim centre, m.
                float thickness=.053f+.048f*H(id,484); // Ice rim half-height, m.
                Solid(Crust,root,axis*(span*.51f),Y*thickness,f*.083f);
                for(int j=0;j<count;j++) // j is a clustered drip.
                {
                    float u=(j+.18f+.56f*H(id,j+485))/count; // Cluster fraction.
                    float h=.112f+.569f*H(id,j+496); // Drip length, m.
                    float radius=.022f+.036f*H(id,j+507); // Drip root radius, m.
                    V upper=root+axis*((u-.5f)*span)+Y*(.034f*R(id,j+518)); // Root, m.
                    V lower=upper-Y*h+axis*(.033f*R(id,j+529))-f*.014f; // Tip, m.
                    Tube(Crust,upper,lower,radius,.007f,4,false);
                }
                at+=span+1.03f+4.87f*H(id,540);
                group++;
            }
        }

        // p is bank centre, m. t,f are horizontal unit axes.
        // half,width,height are bank half-length, half-width and height, m.
        // seed identifies a bank. baseY is ground elevation, m.
        void Bank(V p,V t,V f,float half,float width,float height,int seed,float baseY)
        {
            int count=Bigger(3,(int)Ceiling(half*.94f)); // Longitudinal intervals.
            V[] previous=null; // Previous bank profile, m.
            for(int i=0;i<=count;i++) // i is a bank station.
            {
                float u=(float)i/count; // Along-bank fraction.
                float taper=.23f+.77f*Ease(0,.13f,Min(u,1-u)); // Terminal taper.
                float h=height*taper*(.77f+.29f*H(seed,i+551)); // Bank height, m.
                float w=width*(.82f+.21f*H(seed,i+561)); // Half-width, m.
                V q=Flat(p)+t*((2*u-1)*half)+Y*(baseY-.052f); // Bank foot, m.
                V[] row={
                    q-f*w,q-f*(w*.59f)+Y*(h*.67f),
                    q-f*(w*.156f)+Y*h,q+f*(w*.41f)+Y*(h*.71f),q+f*w
                }; // Cross-section, m.
                if(previous!=null)
                {
                    for(int j=0;j<4;j++) // j is a bank face.
                    {
                        V normal=Y+f*((j-1.5f)*.69f); // Outward direction.
                        Q(j==3?Crust:Snow,previous[j],previous[j+1],row[j+1],row[j],normal);
                    }
                    Q(Crust,previous[0],row[0],row[4],previous[4],-Y);
                }
                if(i==0 || i==count)
                {
                    V outward=i==0?-t:t; // End cap direction.
                    for(int j=1;j<4;j++) // j is an end cap fan interval.
                        Tri(Snow,row[0],row[j],row[j+1],outward);
                }
                previous=row;
            }
        }

        // Retain the charted east face and the clear walking surface.
        void Pier()
        {
            V[] land=WhiteShelf.Map.Land[3]; // Pier polygon, m.
            V a=land[0]+Y*Deck,b=land[1]+Y*Deck; // Southern deck edge, m.
            V c=land[2]+Y*Deck,d=land[3]+Y*Deck; // Northern deck edge, m.
            Sheet(Wood,a,b,c,d,Y,0,83.68f/3.2f,0,34/3.2f);
            Q(Pile,a-Y*.19f,d-Y*.19f,c-Y*.19f,b-Y*.19f,-Y);
            V centre=P(171.84f,300); // Pier centre, m.
            for(int i=0;i<4;i++) // i is a perimeter edge.
            {
                V l=land[i],r=land[(i+1)%4]; // Sea-level endpoints, m.
                V f=Unit(Flat((l+r)*.5f-centre),X); // Outward direction.
                Q(Wood,l+Y*.46f,r+Y*.46f,r+Y*Deck,l+Y*Deck,f);
                if(i<3)EdgeIce(l,r,f,6100+i,i==1);
            }
            Box(Pile,P(171.58f,300)+Y*.317f,82.25f,.301f,32.3f);
            Box(Wet,P(171.58f,300)+Y*((Bed+.18f)*.5f),81.57f,.18f-Bed,31.75f);

            for(int side=0;side<2;side++) // side is a long pier edge.
            {
                float n=side==0?283.38f:316.62f; // Pile northing, m.
                float sign=side==0?-1:1; // Outward northing sign.
                Box(Pile,P(171.71f,n)+Y*.305f,82.91f,.277f,.36f);
                for(int i=0;i<19;i++) // i is a supporting pile.
                {
                    float e=130.54f+82.19f*i/18; // Pile easting, m.
                    V p=P(e,n); // Pile axis, m.
                    Support(p,i%4==0,.465f);
                    if(i<18 && i%2==0)
                        Beam(Pile,p-Y*1.75f,P(e+82.19f/18,n)+Y*.27f,.21f,.21f);
                    if(i%3==1)
                    {
                        Box(Wood,p+Z*(sign*.25f)-Y*.31f,.38f,1.55f,.18f);
                        Box(Steel,p+Z*(sign*.335f)+Y*.29f,.23f,.087f,.034f);
                    }
                    if(i%4==2 && e>148)
                        Tire(p+Z*(sign*.456f)-Y*.125f,X,-Z*sign);
                }
                for(int i=0;i<7;i++) // i is an edge drift.
                {
                    float e=137.1f+i*10.88f; // Drift easting, m.
                    float half=3.1f+1.97f*H(i,side+571); // Drift half-length, m.
                    Bank(P(e,side==0?283.19f:316.81f),X,Z*sign,
                         half,.164f,.103f+.049f*H(i,side+574),6200+i+side*19,Deck);
                }
            }
            for(int i=0;i<12;i++) // i is an east-face pile.
            {
                float n=283.57f+i*32.86f/11; // Pile northing, m.
                V p=P(212.99f,n); // Pile axis, m.
                Support(p,i%3==0,.46f);
                Box(Wood,p+X*.285f-Y*.27f,.222f,1.44f,.37f);
                Box(Steel,p+X*.398f+Y*.285f,.024f,.091f,.26f);
                if(i<11 && (i&1)==0)
                    Beam(Pile,p-Y*1.41f,P(212.99f,n+32.86f/11)+Y*.19f,.19f,.19f);
            }
            Box(Pile,P(213.03f,300)+Y*.32f,.49f,.269f,33.51f);
            for(int i=0;i<6;i++) // i is an east-face fender.
                Tire(P(213.487f,285.55f+i*5.78f)-Y*.147f,Z,-X);
            for(int i=0;i<5;i++) // i is an east-edge bollard.
                Bollard(P(212.69f,284.88f+i*7.56f)+Y*Deck);
        }

        // polygon is a foundation perimeter, m. skip is a shared edge index.
        // index identifies the developed polygon.
        void Foundation(V[] polygon,int skip,int index)
        {
            V centre=V.Zero; // Foundation centroid, m.
            foreach(V p in polygon)centre+=p; // p is a foundation corner, m.
            centre/=polygon.Length;
            for(int i=0;i<polygon.Length;i++) // i is a perimeter interval.
            {
                V a=polygon[i],b=polygon[(i+1)%polygon.Length]; // Edge endpoints, m.
                V f=Unit(Flat((a+b)*.5f-centre),X); // Outward direction.
                Tri(index==5?Crust:Gravel,centre+Y*Yard,a+Y*Yard,b+Y*Yard,Y);
                Tri(Wet,centre+Y*Bed,b+Y*Bed,a+Y*Bed,-Y);
                if(i==skip)continue;
                if(index==5 && i==0)b=P(128,350);
                Q(Pile,a+Y*Bed,b+Y*Bed,b+Y*.63f,a+Y*.63f,f);
                Q(Wood,a+Y*.63f,b+Y*.63f,b+Y*Yard,a+Y*Yard,f);
                float length=V.Distance(a,b); // Edge length, m.
                int count=Bigger(1,(int)Ceiling(length/3.4f)); // Supporting pile count.
                V tangent=Unit(b-a,X); // Wall tangent.
                V normal=Unit(V.Cross(Y,tangent),X); // Wall normal.
                if(V.Dot(normal,f)<0)normal=-normal;
                for(int j=0;j<count;j++) // j is a supporting pile.
                {
                    V p=V.Lerp(a,b,(j+.5f)/count)+normal*.087f; // Pile position, m.
                    if(BellWater.Gap(p,WhiteShelf.Map.Land[0])<-.65f)continue;
                    Support(p,j%5==0,.753f);
                    if(j%4==1)Box(Pile,p+normal*.14f+Y*.211f,.34f,.79f,.34f);
                }
                if(index==4 || i==1)EdgeIce(a,b,normal,index*100+i,false);
            }
        }

        // o is window centre, m. t,f are tangent and outward unit directions.
        // w,h are glazing dimensions, m. lit selects occupied glazing.
        void Window(V o,V t,V f,float w,float h,bool lit)
        {
            V p=o+f*.047f; // Outer frame centre, m.
            Solid(Ivory,p,t*(w*.5f+.072f),Y*(h*.5f+.062f),f*.068f);
            Solid(lit?Lamp:Glass,p+f*.073f,t*(w*.5f),Y*(h*.5f),f*.023f);
            Solid(Ivory,p+f*.106f,t*.025f,Y*(h*.5f),f*.021f);
            Solid(Steel,p-Y*(h*.5f+.081f)+f*.044f,
                  t*(w*.5f+.114f),Y*.037f,f*.103f);
        }

        // p is pallet foot, m. t,f are horizontal unit axes.
        // count is the number of nested pallets.
        void Pallet(V p,V t,V f,int count)
        {
            for(int j=0;j<count;j++) // j is a pallet level.
            {
                V q=p+Y*(j*.163f); // Pallet base, m.
                for(int i=0;i<3;i++) // i is a bearer.
                    Solid(Wood,q+t*((i-1)*.51f)+Y*.063f,t*.061f,Y*.061f,f*.51f);
                for(int i=0;i<5;i++) // i is a slat.
                    Solid(Wood,q+f*((i-2)*.211f)+Y*.142f,t*.61f,Y*.021f,f*.089f);
            }
        }

        // foot is the open doorway centre at floor height, m.
        // axis,f are the wall tangent and outward unit directions.
        void ReceivingBay(V foot,V axis,V f)
        {
            const float depth=12.7f; // Interior depth, m.
            const float height=5.47f; // Clear height, m.
            const float half=3.2f; // Door half-width, m.
            V rear=foot-f*depth; // Back wall foot, m.
            Solid(Blue,rear+Y*2.16f,axis*3.51f,Y*2.16f,f*.11f);
            Solid(Pile,rear+Y*4.91f,axis*3.51f,Y*.61f,f*.11f);
            Solid(Wood,foot-f*(depth*.5f)+Y*.049f,
                  axis*3.26f,Y*.057f,f*(depth*.5f+.045f));
            Solid(Pile,foot-f*(depth*.5f)+Y*(height+.078f),
                  axis*3.37f,Y*.093f,f*(depth*.5f+.12f));
            for(int j=0;j<2;j++) // j is a receiving door side.
            {
                float sign=j==0?-1:1; // Jamb sign.
                V q=foot+axis*(sign*half); // Jamb foot, m.
                Solid(Siding,q+Y*2.26f-f*1.47f,axis*.107f,Y*2.26f,f*1.55f);
                Solid(Steel,q+Y*2.26f-f*5.13f,axis*.107f,Y*2.26f,f*2.13f);
                Solid(Blue,q+Y*2.26f-f*9.97f,axis*.107f,Y*2.26f,f*2.75f);
                Solid(Pile,q+Y*5.01f-f*(depth*.5f),
                      axis*.107f,Y*.51f,f*(depth*.5f+.08f));
                Beam(Rust,q+f*.09f,q+f*.09f+Y*height,.11f,.13f);
                for(int i=0;i<4;i++) // i is a ceiling light.
                {
                    V p=foot+axis*(sign*1.43f)-f*(1.06f+i*3.25f)+Y*5.22f; // Lamp centre, m.
                    Solid(Steel,p+Y*.093f,axis*1.06f,Y*.074f,f*.192f);
                    Solid(Lamp,p,axis*.987f,Y*.058f,f*.154f);
                }
            }
            for(int i=0;i<2;i++) // i is a work light.
            {
                V p=foot-axis*(i==0?1.81f:2.68f)-f*(i==0?.81f:2.49f)+
                    Y*(i==0?3.77f:3.21f); // Work lamp centre, m.
                Solid(Steel,p-f*.071f,axis*.48f,Y*.163f,f*.097f);
                Solid(Lamp,p+f*.039f,axis*.41f,Y*.113f,f*.035f);
                Solid(Steel,p+Y*.19f,axis*.51f,Y*.027f,f*.171f);
            }
            for(int i=0;i<3;i++) // i is a stored pallet group.
            {
                float offset=i==0?-1.91f:i==1?1.49f:-2.04f; // Lateral position, m.
                float inset=i==0?1.02f:i==1?3.42f:7.31f; // Doorway depth, m.
                V p=foot+axis*offset-f*inset+Y*.108f; // Pallet foot, m.
                Pallet(p,axis,f,3+i);
                Solid(i==1?Ivory:Wood,p+Y*(1.13f+i*.16f),
                      axis*.56f,Y*.626f,f*.49f);
            }
            Solid(Steel,foot+Y*5.68f+f*.123f,axis*3.55f,Y*.147f,f*.193f);
            Solid(Lamp,rear+f*.137f+Y*3.87f,axis*1.34f,Y*.103f,f*.033f);
        }

        // foot is a closed door centre, m. axis,f are horizontal wall axes.
        void ClosedDoor(V foot,V axis,V f)
        {
            Solid(Zinc,foot+f*.086f+Y*2.77f,axis*3.17f,Y*2.74f,f*.089f);
            for(int i=0;i<2;i++) // i is a jamb.
            {
                V q=foot+axis*(i==0?-3.23f:3.23f)+f*.19f; // Jamb foot, m.
                Beam(Steel,q,q+Y*5.66f,.147f,.159f);
            }
            for(int i=0;i<9;i++) // i is a panel seam.
            {
                V q=foot+Y*(.41f+i*.579f)+f*.187f; // Seam centre, m.
                Solid(Steel,q,axis*3.12f,Y*.023f,f*.019f);
            }
            Solid(Steel,foot+Y*5.67f+f*.19f,axis*3.41f,Y*.16f,f*.21f);
            Solid(Rubber,foot+Y*.091f+f*.17f,axis*3.18f,Y*.071f,f*.04f);
            Solid(Rust,foot-axis*2.77f+Y*1.31f+f*.242f,axis*.051f,Y*.31f,f*.037f);
        }

        // foot is a wall centre, m. axis,f are horizontal unit axes.
        // half and height are dimensions, m. seed selects weathering.
        void WeatherWall(V foot,V axis,V f,float half,float height,int seed)
        {
            int count=Bigger(4,(int)(half*1.13f)); // Gutter fastener count.
            for(int i=0;i<count;i++) // i is a fastener.
            {
                float at=Mix(-half+.39f,half-.39f,(i+.5f)/count); // Position, m.
                float fall=.23f+1.38f*H(seed,i+991); // Stain length, m.
                float width=.021f+.068f*H(seed,i+992); // Stain half-width, m.
                V q=foot+axis*at+Y*(height-.21f)+f*.011f; // Runoff source, m.
                if(H(seed,i+993)<.46f)continue;
                V end=q-Y*fall+axis*(.071f*R(seed,i+994)); // Stain tip, m.
                Tetra(Rust,q-axis*width,q+axis*width,q-f*.018f,end);
                Solid(Rust,q+f*.023f,axis*.039f,Y*.038f,f*.027f);
            }
        }

        // peak,eave are roof midpoints, m. axis,normal are unit directions.
        // half is roof half-length, m. seed selects the snow pattern.
        void RoofSnow(V peak,V eave,V axis,V normal,float half,int seed)
        {
            int count=Bigger(7,(int)Ceiling(half*.87f)); // Longitudinal intervals.
            V[] prior=null; // Previous snow section, m.
            for(int i=0;i<=count;i++) // i is a roof station.
            {
                float u=(float)i/count; // Along-roof fraction.
                float at=Mix(-half,half,u); // Along-roof position, m.
                V root=peak+axis*at; // Ridge root, m.
                float bare=Bell(u-(.21f+.53f*H(seed,996)),.127f); // Scoured patch.
                float reach=Sat(.89f+.093f*F(root,5,997)-.61f*bare); // Snow fraction.
                float depth=.089f+.081f*H(seed,i+998); // Snow depth, m.
                V edge=V.Lerp(peak,eave,reach)+axis*at; // Lower snowline, m.
                V[] row={
                    root-normal*.015f,root+normal*depth,
                    edge+normal*(depth*.63f),edge-normal*.016f
                }; // Snow section, m.
                if(prior!=null)
                {
                    Q(Snow,prior[1],row[1],row[2],prior[2],normal);
                    Q(Crust,prior[2],row[2],row[3],prior[3],eave-peak);
                    Q(Snow,prior[0],row[0],row[1],prior[1],peak-eave);
                    Q(Snow,prior[3],row[3],row[0],prior[0],-normal);
                }
                if(i==0 || i==count)Q(Snow,row[0],row[1],row[2],row[3],i==0?-axis:axis);
                prior=row;
            }
        }

        // o is floor centre, m. axis is the unit roof ridge direction.
        // length,width,wall,rise are building dimensions, m. shed selects the buyer.
        void Hall(V o,V axis,float length,float width,float wall,float rise,bool shed)
        {
            V side=V.Cross(Y,axis); // Cross-ridge direction.
            float l=length*.5f,w=width*.5f; // Half-length and half-width, m.
            float pitch=rise/w; // Roof gradient, m/m.
            float ridge=wall+rise; // Ridge elevation above floor, m.
            float over=shed?.28f:.42f; // Roof overhang, m.
            Solid(Pile,o-Y*.094f,axis*l,Y*.106f,side*w);
            for(int j=0;j<2;j++) // j is a longitudinal wall.
            {
                float sign=j==0?-1:1; // Side sign.
                V f=side*sign; // Outward horizontal direction.
                V foot=o+f*w; // Wall foot, m.
                bool door=shed && f.Z<-.5f; // Pier-facing doorway flag.
                if(door)
                {
                    const float opening=6.4f; // Door width, m.
                    const float doorH=5.47f; // Clear door height, m.
                    const float offset=11.45f; // Door offset, m.
                    float left=offset-opening*.5f,right=offset+opening*.5f; // Jamb positions, m.
                    Solid(Siding,foot+axis*((left-l)*.5f)+Y*(wall*.5f)-f*.092f,
                          axis*((left+l)*.5f),Y*(wall*.5f),f*.092f);
                    Solid(Siding,foot+axis*((right+l)*.5f)+Y*(wall*.5f)-f*.092f,
                          axis*((l-right)*.5f),Y*(wall*.5f),f*.092f);
                    Solid(Siding,foot+axis*offset+Y*((wall+doorH)*.5f)-f*.092f,
                          axis*(opening*.5f),Y*((wall-doorH)*.5f),f*.092f);
                    ReceivingBay(foot+axis*offset,axis,f);
                    ClosedDoor(foot-axis*3.81f,axis,f);
                }
                else Solid(Siding,foot+Y*(wall*.5f)-f*.091f,axis*l,Y*(wall*.5f),f*.091f);
                Solid(Steel,foot+Y*(wall-.096f)+f*.043f,axis*l,Y*.088f,f*.082f);
                if(!door)Solid(Pile,foot+Y*.165f+f*.032f,axis*l,Y*.166f,f*.057f);
                if(!shed)
                {
                    for(int floor=0;floor<3;floor++) // floor is a storey.
                    for(int i=0;i<15;i++) // i is a window bay.
                    {
                        float at=length*((i+.5f)/15-.5f); // Bay position, m.
                        float h=2.12f+floor*3.57f; // Window elevation, m.
                        bool occupied=f.X>.5f && H(floor*21+i,j+511)>.956f; // Occupied room.
                        Window(foot+axis*at+Y*h,axis,f,1.44f,1.42f,occupied);
                    }
                }
                V eave=o+f*(w+over)+Y*(wall-over*pitch); // Eave midpoint, m.
                V peak=o+Y*ridge; // Ridge midpoint, m.
                V slope=(peak-eave)*.5f; // Roof half-slope, m.
                V normal=Unit(Y+f*pitch,Y); // Roof normal.
                V centre=(eave+peak)*.5f; // Roof centre, m.
                Solid(shed?Steel:Blue,centre-normal*.078f,axis*(l+over),slope,normal*.084f);
                Beam(Steel,eave-axis*(l+over),eave+axis*(l+over),.146f,.189f);
                if(shed)
                {
                    RoofSnow(peak,eave,axis,normal,l+over,j);
                    WeatherWall(foot,axis,f,l,wall,1010+j);
                }
                else if(f.X<-.5f)
                {
                    V lower=V.Lerp(peak,eave,.24f); // Lee snowline, m.
                    Solid(Crust,(peak+lower)*.5f+normal*.047f,
                          axis*(l*.945f),(peak-lower)*.5f,normal*.043f);
                }
                V pipe=foot+axis*(l-.37f)+f*.21f; // Downpipe root, m.
                Drum(Steel,pipe,.078f,.078f,wall-.09f,7);
            }
            for(int j=0;j<2;j++) // j is a gable end.
            {
                float sign=j==0?-1:1; // End sign.
                V f=axis*sign; // Outward direction.
                V basePoint=o+f*l; // Gable foot, m.
                V a=basePoint-side*w+Y*wall,b=basePoint+side*w+Y*wall; // Eave corners, m.
                V c=basePoint+Y*ridge; // Gable apex, m.
                Solid(Siding,basePoint+Y*(wall*.5f)-f*.093f,side*w,Y*(wall*.5f),f*.093f);
                Tri(Siding,a,b,c,f);
                Tri(Siding,a-f*.17f,c-f*.17f,b-f*.17f,-f);
                Q(Steel,a,b,b-f*.17f,a-f*.17f,-Y);
                Q(Steel,a,c,c-f*.17f,a-f*.17f,-side+Y*pitch);
                Q(Steel,c,b,b-f*.17f,c-f*.17f,side+Y*pitch);
                for(int k=0;k<2;k++) // k is a gable corner.
                {
                    float d=k==0?-1:1; // Corner sign.
                    V corner=basePoint+side*(w*d); // Trim foot, m.
                    Beam(Steel,corner,corner+Y*wall,.148f,.148f);
                    Beam(Steel,o+f*(l+over)+side*((w+over)*d)+Y*(wall-over*pitch),
                               o+f*(l+over)+Y*ridge,.128f,.141f);
                }
                if(!shed)
                    for(int k=0;k<4;k++) // k is an end window.
                        Window(basePoint+side*((k-1.5f)*5.8f)+Y*6.04f,
                               side,f,1.37f,1.43f,false);
                else
                    for(int k=0;k<3;k++) // k is a service window.
                        Window(basePoint+side*((k-1)*4.45f)+Y*6.9f,
                               side,f,1.38f,.82f,false);
            }
            Beam(Steel,o-axis*(l+over)+Y*ridge,o+axis*(l+over)+Y*ridge,.193f,.214f);
        }

        // a,b are conveyor end centres, m. bays is the truss interval count.
        void ConveyorRun(V a,V b,int bays)
        {
            V axis=Unit(b-a,X); // Inclined conveyor direction.
            V across=Unit(V.Cross(axis,Y),Z); // Horizontal transverse direction.
            V normal=Unit(V.Cross(across,axis),Y); // Upward roof direction.
            V centre=(a+b)*.5f; // Run centre, m.
            Solid(Siding,centre,(b-a)*.5f,normal*.739f,across*1.14f);
            Solid(Blue,centre+normal*.803f,(b-a)*.503f,normal*.083f,across*1.29f);
            Solid(Snow,centre+normal*.937f,(b-a)*.496f,normal*.059f,across*1.08f);
            for(int side=0;side<2;side++) // side is a longitudinal truss.
            {
                V f=across*(side==0?-1:1); // Outward direction.
                Beam(Steel,a+f*1.19f-normal*.83f,b+f*1.19f-normal*.83f,.152f,.139f);
                Beam(Steel,a+f*1.19f-normal*1.72f,b+f*1.19f-normal*1.72f,.143f,.132f);
                for(int j=0;j<bays;j++) // j is a truss bay.
                {
                    V l=V.Lerp(a,b,(float)j/bays)+f*1.19f; // Left station, m.
                    V r=V.Lerp(a,b,(float)(j+1)/bays)+f*1.19f; // Right station, m.
                    Beam(Steel,l-normal*((j&1)==0?.83f:1.72f),
                               r-normal*((j&1)==0?1.72f:.83f),.094f,.079f);
                }
            }
        }

        // The transfer tower remains north of the receiving hall.
        void Conveyor()
        {
            V tower=P(118,358); // Tower plan centre, m.
            const float top=13.27f; // Platform elevation, m.
            ConveyorRun(P(81.7f,362)+Y*10.06f,tower+Y*14.03f,11);
            ConveyorRun(tower+Y*13.39f,P(132.6f,349.54f)+Y*8.36f,5);
            for(int i=0;i<4;i++) // i is a tower leg.
            {
                V f=X*((i&1)==0?-1:1); // East-west corner direction.
                V g=Z*((i&2)==0?-1:1); // North-south corner direction.
                V p=tower+f*1.82f+g*1.94f; // Leg foot, m.
                Beam(Steel,p-Y*.36f,p+Y*top,.211f,.211f);
                for(int j=0;j<4;j++) // j is a bracing level.
                {
                    float h=.69f+j*3.13f; // Lower brace elevation, m.
                    if((i&1)==0)Beam(Steel,p+Y*h,p+X*3.64f+Y*(h+3.13f),.098f,.089f);
                    if((i&2)==0)Beam(Steel,p+Y*(h+3.13f),p+Z*3.88f+Y*h,.098f,.089f);
                }
            }
            Box(Steel,tower+Y*top,4.43f,.226f,4.71f);
            Box(Siding,tower+Y*(top+1.45f),3.91f,2.89f,4.03f);
            Box(Blue,tower+Y*(top+2.975f),4.29f,.171f,4.39f);
            Box(Snow,tower-X*.23f+Y*(top+3.103f),3.79f,.117f,4.21f);
            Window(tower+X*1.956f+Y*(top+1.57f),Z,X,1.47f,.96f,false);
            for(int i=0;i<2;i++) // i is a ladder rail.
            {
                V p=tower+X*2.16f+Z*(i==0?-.34f:.34f); // Rail foot, m.
                Beam(Steel,p+Y*.54f,p+Y*(top+.87f),.051f,.051f);
            }
            for(int i=0;i<41;i++) // i is a ladder rung.
                Box(Steel,tower+X*2.16f+Y*(.79f+i*.317f),.049f,.043f,.71f);
        }

        // p is a mast axis, m. baseY is footing elevation, m.
        // height is mast height, m. index identifies the mast.
        // bearing is the horizontal aim bearing, radians.
        void Flood(V p,float baseY,float height,int index,float bearing)
        {
            V foot=p+Y*baseY; // Mast foot, m.
            V f=Rad(bearing),t=V.Cross(Y,f); // Aim and arm directions.
            V head=foot+Y*(height-.59f); // Cross-arm centre, m.
            Drum(Steel,foot-Y*.16f,.379f,.342f,.66f,10);
            Drum(Steel,foot+Y*.48f,.182f,.093f,height-.97f,12);
            Drum(Rust,foot+Y*.48f,.194f,.193f,.087f,10);
            Solid(Steel,head,t*2.48f,Y*.109f,f*.117f);
            for(int j=0;j<2;j++) // j is a cross-arm knee.
            {
                float sign=j==0?-1:1; // Brace sign.
                Beam(Steel,head-Y*1.57f,head+t*(sign*1.72f),.087f,.087f);
            }
            for(int j=0;j<4;j++) // j is a floodlight head.
            {
                float angle=(j-1.5f)*.112f; // Horizontal fan angle, radians.
                V horizontal=Unit(f*Cos(angle)+t*Sin(angle),f); // Horizontal aim.
                V across=V.Cross(Y,horizontal); // Lamp width direction.
                V aim=Unit(horizontal-Y*.286f,horizontal); // Downward aim.
                V up=Unit(V.Cross(aim,across),Y); // Lens vertical direction.
                V pivot=head+t*((j-1.5f)*1.22f); // Pivot, m.
                V housing=pivot+horizontal*.139f+Y*.239f; // Housing centre, m.
                Beam(Steel,pivot-Y*.14f,housing,.106f,.103f);
                Solid(Steel,housing,across*.508f,up*.389f,aim*.221f);
                V lens=housing+aim*.239f; // Lens centre, m.
                Solid(Lamp,lens,across*.447f,up*.328f,aim*.027f);
                Solid(Steel,housing+up*.407f+aim*.079f,
                      across*.527f,up*.036f,aim*.316f);
                LampPoints[index*4+j]=lens;
            }
        }

        // p is the container floor centre, m. material is paint finish.
        // length is container length, m.
        void Container(V p,string material,float length)
        {
            Box(material,p+Y*1.294f,length,2.588f,2.44f);
            for(int i=0;i<4;i++) // i is a corner post.
            {
                V q=p+X*((i&1)==0?-.496f*length:.496f*length)+
                    Z*((i&2)==0?-1.19f:1.19f); // Post foot, m.
                Beam(Rust,q,q+Y*2.65f,.111f,.111f);
            }
            for(int i=0;i<4;i++) // i is a locking bar.
                Box(Steel,p+X*(length*.5f+.031f)+Z*((i-1.5f)*.53f)+Y*1.295f,
                    .064f,2.31f,.064f);
            Box(Snow,p-X*.32f+Y*2.651f,length-.81f,.139f,2.32f);
        }

        // p is a forklift centre at floor height, m.
        void Forklift(V p)
        {
            Box(Steel,p+Y*.48f,2.83f,.68f,1.51f);
            Box(Rust,p-X*.79f+Y*.98f,1.21f,.72f,1.46f);
            Box(Glass,p+X*.15f+Y*1.67f,1.19f,1.44f,1.21f);
            Box(Steel,p+X*.13f+Y*2.46f,1.54f,.13f,1.49f);
            Box(Crust,p+X*.08f+Y*2.55f,1.42f,.07f,1.37f);
            for(int i=0;i<4;i++) // i is a wheel.
            {
                V q=p+X*((i&1)==0?-.92f:.89f)+Z*((i&2)==0?-.735f:.735f)+Y*.361f; // Axle, m.
                Tube(Rubber,q-Z*.127f,q+Z*.127f,.357f,.357f,9);
                Tube(Steel,q-Z*.143f,q+Z*.143f,.167f,.167f,8);
            }
            for(int i=0;i<2;i++) // i is a lifting rail.
            {
                float sign=i==0?-1:1; // Rail side sign.
                V q=p+X*1.44f+Z*(sign*.37f); // Rail foot, m.
                Beam(Steel,q+Y*.17f,q+Y*2.79f,.117f,.127f);
                Box(Steel,q+X*.69f+Y*.17f,1.41f,.079f,.138f);
            }
        }

        // a,b are track endpoints, m. width is track width, m.
        // seed identifies the worn lane.
        void Track(V a,V b,float width,int seed)
        {
            V t=Unit(b-a,Z),f=V.Cross(Y,t); // Track axes.
            int count=Bigger(3,(int)Ceiling(V.Distance(a,b)/2.4f)); // Lane intervals.
            V l=V.Zero,r=V.Zero; // Previous edges, m.
            for(int i=0;i<=count;i++) // i is a track station.
            {
                float u=(float)i/count; // Track fraction.
                V p=V.Lerp(a,b,u)+f*(.19f*Sin(5.3f*u+seed)+.069f*R(seed,i)); // Centre, m.
                float half=width*(.39f+.19f*H(seed,i+580)); // Half-width, m.
                V q=p-f*half+Y*(Yard+.012f),w=p+f*half+Y*(Yard+.012f); // Edges, m.
                if(i>0)
                {
                    string mat=H(seed,i+591)>.27f?Wet:Gravel; // Worn finish.
                    Q(mat,l,r,w,q,Y);
                    Q(mat,l-Y*.021f,q-Y*.021f,w-Y*.021f,r-Y*.021f,-Y);
                    Q(mat,l,q,q-Y*.021f,l-Y*.021f,-f);
                    Q(mat,r,w,w-Y*.021f,r-Y*.021f,f);
                }
                if(i==0 || i==count)Q(Gravel,q,w,w-Y*.021f,q-Y*.021f,i==0?-t:t);
                l=q;
                r=w;
            }
        }

        // Ploughed yard, equipment, worn tracks and east shed service details.
        void YardDetails()
        {
            for(int i=0;i<2;i++) // i is a tire track in a pair.
            {
                float off=i==0?-.82f:.82f; // Tire offset, m.
                Track(P(176.2f+off,353),P(176.2f+off,430),.39f,701+i);
                Track(P(160.5f+off,354),P(159.2f+off,424),.49f,703+i);
                Track(P(115,388.4f+off),P(185,388.4f+off),.44f,705+i);
                Track(P(133,408+off),P(175,412+off),.36f,707+i);
            }
            for(int i=0;i<13;i++) // i is an exposed gravel pocket.
            {
                float e=132+22*H(i,710); // Pocket easting, m.
                float n=365+62*H(i,711); // Pocket northing, m.
                float w=.87f+2.7f*H(i,712); // Half-width, m.
                float d=.39f+1.24f*H(i,713); // Half-depth, m.
                V p=P(e,n)+Y*(Yard+.004f); // Centre, m.
                Solid(Gravel,p,X*w,Y*.007f,Z*d);
            }
            recording=true;
            Bank(P(179.91f,370.5f),Z,X,16.35f,.91f,.92f,720,Yard);
            Bank(P(180.04f,408.1f),Z,X,16.87f,.92f,.88f,721,Yard);
            Bank(P(169.11f,368.3f),Z,X,11.28f,1.17f,1.04f,722,Yard);
            Bank(P(149.3f,352.03f),X,-Z,13.17f,1.31f,.87f,723,Yard);
            Bank(P(184.99f,405),Z,X,13.52f,.83f,.66f,724,Yard);
            Bank(P(143.7f,439.8f),X,Z,22.67f,1.09f,1.13f,725,Yard);
            Bank(P(116.4f,402.1f),Z,-X,14.3f,1.49f,.93f,726,Yard);
            Bank(P(174.1f,362.4f),Z,X,3.83f,.89f,.71f,1168,Yard);
            Bank(P(173.9f,380.1f),Z,X,4.47f,.81f,.93f,1169,Yard);
            Bank(P(174.1f,403.7f),Z,X,5.13f,.97f,.81f,1170,Yard);
            Bank(P(178.6f,421.1f),Z,X,3.17f,.76f,.67f,1171,Yard);
            Bank(P(166.3f,399.3f),Z,X,4.33f,1.17f,1.13f,1172,Yard);
            recording=false;
            Container(P(128,414)+Y*Yard,Red,12.19f);
            Container(P(128,414)+Y*(Yard+2.63f),Zinc,12.19f);
            Container(P(143.5f,420)+Y*Yard,Blue,12.19f);
            Container(P(143.5f,420)+Y*(Yard+2.63f),Siding,12.19f);
            Container(P(127.7f,417.1f)+Y*Yard,Zinc,12.19f);
            Container(P(143.3f,416.9f)+Y*Yard,Siding,12.19f);
            Forklift(P(153,381)+Y*Yard);
            Forklift(P(134,401)+Y*Yard);
            Pallet(P(149,374)+Y*Yard,X,Z,4);
            Pallet(P(150.53f,374.12f)+Y*Yard,X,Z,2);
            Pallet(P(181.2f,433.1f)+Y*Yard,X,Z,3);
            Pallet(P(126,397)+Y*Yard,Z,X,4);
            Pallet(P(124,397.3f)+Y*Yard,Z,X,3);
            for(int i=0;i<3;i++) // i is a hawser turn.
                Ring(Rope,P(183.92f,430.4f)+Y*(Yard+.064f+i*.087f),
                     X,Z,.59f+i*.078f,.056f,15,4);
            for(int i=0;i<4;i++) // i is a stored line turn.
                Ring(Cord,P(145.4f,375.2f)+Y*(Yard+.071f+i*.104f),
                     X,Z,.68f+i*.047f,.059f,14,4);
            Beam(Rope,P(184.51f,430.4f)+Y*(Yard+.063f),
                      P(185.61f,432.63f)+Y*(Yard+.045f),.083f,.083f);
            ShedDetails();
        }

        // p is the wall light centre, m. t,f are wall tangent and outward directions.
        void DoorLight(V p,V t,V f)
        {
            Solid(Steel,p+f*.139f,t*.29f,Y*.169f,f*.159f);
            Solid(Lamp,p+f*.302f,t*.217f,Y*.104f,f*.026f);
            Solid(Steel,p+f*.213f+Y*.19f,t*.347f,Y*.037f,f*.241f);
        }

        // p is a roof mounting centre, m. axis is the ridge unit direction.
        // seed identifies a vent group.
        void Vent(V p,V axis,int seed)
        {
            V side=V.Cross(Y,axis); // Transverse unit direction.
            float h=.59f+.37f*H(seed,1091); // Vent rise, m.
            Solid(Steel,p+Y*.16f,axis*.77f,Y*.34f,side*.61f);
            Solid(Zinc,p+Y*(h*.5f+.16f),axis*.63f,Y*(h*.5f),side*.53f);
            Solid(Steel,p+Y*(h+.23f),axis*.79f,Y*.091f,side*.69f);
            Solid(Crust,p+Y*(h+.34f)-axis*.11f,axis*.63f,Y*.049f,side*.59f);
            for(int j=0;j<3;j++) // j is a ventilation louver.
                Solid(Dark,p+side*.541f+Y*(.34f+j*.157f),axis*.47f,Y*.027f,side*.021f);
        }

        // o is a plan centre, m. axis is the ridge unit direction.
        // length,width,wall,rise are dimensions, m. windows is the bay count.
        // finish and roof are material keys. mono selects a single-pitch roof.
        void Annex(V o,V axis,float length,float width,float wall,float rise,
                   int windows,string finish,string roof,bool mono)
        {
            V side=V.Cross(Y,axis); // Cross-ridge direction.
            float l=length*.5f,w=width*.5f; // Half-spans, m.
            const float floor=.91f; // Finished floor elevation, m.
            V root=o+Y*floor; // Floor centre, m.
            Solid(Rock,o+Y*((floor-1.2f)*.5f),axis*(l+.09f),Y*((floor+1.2f)*.5f),side*(w+.09f));
            Solid(finish,root+Y*(wall*.5f),axis*l,Y*(wall*.5f),side*w);
            for(int j=0;j<2;j++) // j is a longitudinal wall.
            {
                float sign=j==0?-1:1; // Side sign.
                V f=side*sign; // Outward normal.
                V foot=root+f*w; // Wall foot, m.
                float extra=mono && j==0?rise:0; // High-wall extension, m.
                if(extra>0)Solid(finish,foot+Y*(wall+.5f*extra),axis*l,Y*(extra*.5f),f*.069f);
                Solid(Steel,foot+Y*(wall+extra-.067f)+f*.043f,axis*l,Y*.071f,f*.083f);
                Solid(Pile,foot+Y*.17f+f*.039f,axis*l,Y*.17f,f*.054f);
                for(int i=0;i<windows;i++) // i is a window bay.
                {
                    float at=length*((i+.5f)/windows-.5f); // Bay position, m.
                    Window(foot+axis*at+Y*(wall*.69f),axis,f,1.23f,.83f,false);
                }
                if(!mono || j==1)
                {
                    V a=mono?root-side*(w+.29f)+Y*(wall+rise):root+Y*(wall+rise); // High edge, m.
                    V b=root+f*(w+.29f)+Y*(wall-.044f); // Low edge, m.
                    V normal=Unit(Y+f*((rise+.044f)/(mono?width+.58f:w+.29f)),Y); // Roof normal.
                    Solid(roof,(a+b)*.5f-normal*.081f,axis*(l+.32f),(a-b)*.5f,normal*.093f);
                    Beam(Steel,b-axis*(l+.32f),b+axis*(l+.32f),.137f,.142f);
                    RoofSnow(a,b,axis,normal,l+.26f,windows*17+j+1092);
                }
                for(int i=0;i<2;i++) // i is a downpipe.
                {
                    V pipe=foot+axis*((i==0?-1:1)*(l-.32f))+f*.147f; // Downpipe root, m.
                    Drum(Steel,pipe,.069f,.069f,wall+extra,6);
                }
            }
            for(int j=0;j<2;j++) // j is a gable end.
            {
                V f=axis*(j==0?-1:1); // Gable normal.
                V basePoint=root+f*l; // Gable foot, m.
                V a=basePoint-side*w+Y*wall,b=basePoint+side*w+Y*wall; // Eave corners, m.
                V c=basePoint+Y*(wall+rise)-(mono?side*w:V.Zero); // Apex, m.
                Tri(finish,a,b,c,f);
                Tri(finish,a-f*.11f,c-f*.11f,b-f*.11f,-f);
                Q(finish,a,b,b-f*.11f,a-f*.11f,-Y);
                Q(finish,a,c,c-f*.11f,a-f*.11f,-side+Y*.17f);
                Q(finish,c,b,b-f*.11f,c-f*.11f,side+Y*.17f);
                if(j==0 || windows>0)
                {
                    float door=Min(4.13f,wall*.79f); // Door height, m.
                    Solid(Zinc,basePoint+f*.083f+Y*(door*.5f),side*1.93f,Y*(door*.5f),f*.081f);
                    Solid(Steel,basePoint+f*.16f+Y*(door+.073f),side*2.13f,Y*.09f,f*.119f);
                    for(int i=0;i<2;i++) // i is a door trim rail.
                    {
                        V q=basePoint+f*.169f+side*(i==0?-1.99f:1.99f); // Rail root, m.
                        Beam(Steel,q,q+Y*door,.099f,.113f);
                    }
                    DoorLight(basePoint+side*2.54f+Y*(door-.47f),side,f);
                }
            }
            if(length>23 && wall+rise<15.1f)
            {
                V baseVent=root+axis*(l*.39f)+Y*(wall+rise-.14f); // Vent mounting centre, m.
                if(mono)baseVent-=side*(w*.79f);
                Vent(baseVent,axis,windows+1093);
                Vent(baseVent-axis*4.3f,axis,windows+1094);
                Solid(Steel,baseVent-axis*2.17f+Y*.37f,axis*2.19f,Y*.21f,side*.27f);
            }
        }

        // p is tank axis at sea level, m. radius,h are tank dimensions, m.
        // seed selects a weathered finish.
        void Tank(V p,float radius,float h,int seed)
        {
            V root=p+Y*.82f; // Tank bottom, m.
            Drum(Rock,p-Y*.81f,radius+.29f,radius+.29f,1.68f,18);
            Drum(Zinc,root,radius,radius,h,20);
            Drum(Steel,root+Y*h,radius+.08f,.51f,.71f,20);
            Drum(Crust,root+Y*(h+.21f),radius*.72f,.51f,.59f,18);
            Drum(Steel,root+Y*(h+.69f),.33f,.33f,.71f,8);
            for(int j=0;j<4;j++) // j is a reinforcing hoop.
            {
                float y=.39f+j*(h-.71f)/3; // Hoop elevation above base, m.
                Ring(j==0?Rust:Steel,root+Y*y,X,Z,radius+.028f,.043f,18,3);
            }
            for(int j=0;j<2;j++) // j is a ladder rail.
            {
                V q=root+X*(radius+.136f)+Z*(j==0?-.31f:.31f); // Rail root, m.
                Beam(Steel,q,q+Y*(h+.61f),.049f,.049f);
            }
            int count=(int)(h/.38f); // Rung count.
            for(int j=0;j<count;j++) // j is a ladder rung.
                Box(H(seed,j)>.89f?Rust:Steel,root+X*(radius+.136f)+Y*(.29f+j*.38f),
                    .047f,.047f,.67f);
            V pipe=root+Z*(radius+.15f); // Feed pipe root, m.
            Tube(Steel,pipe,pipe+Y*(h-.43f),.117f,.117f,7);
            Tube(Steel,pipe+Y*.34f,pipe+Y*.34f+X*2.11f,.117f,.117f,7);
        }

        // p is the crane chassis centre at floor height, m.
        void Crane(V p)
        {
            Box(Steel,p+Y*.91f,3.17f,.77f,9.23f);
            Box(Rust,p-Z*2.93f+Y*1.47f,3.03f,.63f,2.89f);
            Box(Zinc,p+Z*3.24f+Y*1.89f,2.89f,1.77f,2.21f);
            Box(Glass,p+Z*3.39f+Y*2.24f,2.94f,.79f,2.09f);
            Box(Steel,p+Z*3.28f+Y*2.79f,3.08f,.13f,2.37f);
            for(int i=0;i<4;i++) // i is an axle station.
            for(int j=0;j<2;j++) // j is a wheel side.
            {
                V q=p+Z*(-3.49f+i*2.23f)+X*(j==0?-1.47f:1.47f)+Y*.57f; // Wheel axle, m.
                Tube(Rubber,q-X*.23f,q+X*.23f,.57f,.57f,10);
                Tube(Steel,q-X*.24f,q+X*.24f,.263f,.263f,8);
            }
            Drum(Steel,p+Y*1.29f,1.39f,1.39f,.41f,14);
            Box(Blue,p-Z*.68f+Y*2.16f,2.68f,1.01f,3.13f);
            Box(Glass,p+X*.98f+Y*2.77f,1.06f,1.37f,1.55f);
            Box(Zinc,p+X*.98f+Y*3.49f,1.18f,.16f,1.72f);
            V heel=p-Z*1.83f+Y*2.47f; // Boom foot, m.
            V joint=p+Z*4.29f+Y*5.21f; // Boom splice, m.
            V tip=p+Z*10.19f+Y*7.84f; // Boom end, m.
            Beam(Steel,heel,joint,.84f,.79f);
            Beam(Zinc,joint,tip,.59f,.51f);
            Beam(Rust,heel+Y*.42f,joint+Y*.42f,.13f,.13f);
            Tube(Steel,p+Z*.91f+Y*1.81f,joint-Z*1.23f,.19f,.19f,7);
            Tube(Rubber,tip,tip-Y*3.73f,.022f,.022f,4);
            Box(Rust,tip-Y*3.87f,.26f,.39f,.22f);
            Ring(Steel,tip-Y*4.21f,Y,Z,.19f,.049f,9,4);
            for(int i=0;i<4;i++) // i is a folded stabilizer.
            {
                V q=p+X*((i&1)==0?-1.42f:1.42f)+Z*((i&2)==0?-2.36f:2.36f); // Jack axis, m.
                Drum(Steel,q+Y*.32f,.13f,.13f,1.17f,7);
                Drum(Rust,q+Y*.22f,.31f,.31f,.13f,8);
            }
        }

        // a,b are cable endpoints, m. sag is the central drop, m.
        void Wire(V a,V b,float sag)
        {
            const int count=8; // Cable intervals.
            V previous=a; // Previous cable point, m.
            for(int i=1;i<=count;i++) // i is a cable station.
            {
                float u=(float)i/count; // Span fraction.
                V p=V.Lerp(a,b,u)-Y*(4*sag*u*(1-u)); // Cable point, m.
                Thread(Rubber,previous,p,.019f);
                previous=p;
            }
        }

        // Construct the retained plant extensions and utility equipment.
        void Plant()
        {
            Annex(P(73,243),Z,72,19,5.36f,1.23f,13,Ivory,Blue,false);
            Annex(P(37,268),Z,33,25,17.31f,.93f,0,Green,Steel,false);
            Annex(P(39,319),Z,39,18,7.13f,1.52f,5,Zinc,Blue,true);
            Annex(P(45,407),Z,49,29,8.91f,1.36f,4,Siding,Steel,false);
            Annex(P(70,451),Z,40,15,4.67f,1.09f,7,Red,Blue,true);
            Annex(P(111,334),X,32,15,5.23f,1.18f,3,Green,Steel,true);
            Annex(P(142,354),X,19,7.9f,3.91f,1.27f,0,Zinc,Steel,true);

            V monitor=P(45,409)+Y*10.61f; // Raised roof monitor centre, m.
            Box(Zinc,monitor+Y*.94f,10.4f,2.71f,32.3f);
            Box(Blue,monitor+Y*2.39f,11.1f,.23f,33.1f);
            Box(Crust,monitor-X*1.17f+Y*2.58f,8.1f,.17f,29.3f);
            for(int i=0;i<7;i++) // i is a clerestory window.
                Window(monitor+X*5.2f+Z*((i-3)*4.1f)+Y*1.41f,Z,X,2.37f,.81f,false);
            Vent(monitor+Y*2.52f+Z*8.3f,Z,1110);
            Vent(monitor+Y*2.52f-Z*8.3f,Z,1111);

            Tank(P(36,219),5.38f,10.53f,1021);
            Tank(P(49,222),4.29f,8.39f,1022);
            V stack=P(30,369); // Boiler stack axis, m.
            Drum(Rock,stack-Y*.64f,2.16f,2.04f,2.61f,16);
            Drum(Steel,stack+Y*1.91f,1.13f,.69f,28.79f,16);
            Drum(Dark,stack+Y*30.61f,.79f,.79f,.39f,16);
            for(int j=0;j<6;j++) // j is a flue joint.
            {
                float y=3.47f+j*4.23f; // Joint elevation, m.
                float r=Mix(1.13f,.69f,(y-1.91f)/28.79f); // Joint radius, m.
                Ring(j==4?Rust:Steel,stack+Y*y,X,Z,r+.031f,.061f,14,3);
            }
            V[] poles={
                P(95,212),P(99,251),P(94,293),P(93,327),
                P(88,370),P(74,409),P(82,451),P(83,476)
            }; // Utility pole axes, m.
            V prior=V.Zero; // Previous cross-arm centre, m.
            for(int i=0;i<poles.Length;i++) // i is a utility pole.
            {
                V p=poles[i]; // Pole foot, m.
                float h=11.73f+.61f*R(i,1023); // Pole height, m.
                Drum(Wood,p-Y*.47f,.194f,.112f,h+.47f,7);
                V head=p+Y*(h-.43f); // Cross-arm centre, m.
                Box(Wood,head,3.81f,.154f,.167f);
                for(int j=0;j<3;j++) // j is a conductor.
                {
                    V offset=X*((j-1)*1.47f)+Y*.239f; // Insulator offset, m.
                    Drum(Ivory,head+offset-Y*.19f,.083f,.083f,.22f,5);
                    if(i>0)Wire(prior+offset,head+offset,1.09f+.26f*H(i,j+1024));
                }
                prior=head;
            }
            Crane(P(143,392)+Y*Yard);
            Bank(P(90,268),Z,X,18.7f,1.48f,1.28f,1031,.56f);
            Bank(P(88,221),Z,X,11.4f,1.13f,.84f,1032,.56f);
            Bank(P(67,480),X,Z,19.1f,1.33f,1.09f,1033,.56f);
            Bank(P(56,389),X,Z,12.9f,1.29f,1.31f,1034,.56f);
            Bank(P(104,278),X,Z,8.3f,1.09f,.77f,1035,.56f);
            Bank(P(105,320),X,-Z,9.8f,1.17f,.88f,1036,.56f);
            Pallet(P(101,312)+Y*.59f,X,Z,3);
            Pallet(P(102.5f,312.2f)+Y*.59f,X,Z,4);
        }

        // s is twine material. a,b are endpoints, m. r is section radius, m.
        void Thread(string s,V a,V b,float r)
        {
            V t=Unit(b-a,Y); // Thread unit direction.
            V u=Unit(V.Cross(t,Abs(t.Y)>.93f?Z:Y),X)*r; // First radial offset, m.
            V v=V.Cross(t,u)*.8660254f; // Second radial offset, m.
            V p=u,q=-u*.5f+v,w=-u*.5f-v; // Section corners, m.
            Q(s,a+p,a+q,b+q,b+p,p+q);
            Q(s,a+q,a+w,b+w,b+q,q+w);
            Q(s,a+w,a+p,b+p,b+w,w+p);
            Tri(s,a+p,a+q,a+w,-t);
            Tri(s,b+p,b+w,b+q,t);
        }

        // s is net material. a,b are endpoints inside frame bars, m.
        // r is the twine section radius, m.
        void Strand(string s,V a,V b,float r)
        {
            V t=Unit(b-a,Y); // Twine unit direction.
            V u=Unit(V.Cross(t,Abs(t.Y)>.93f?Z:Y),X)*r; // Radial offset, m.
            V v=V.Cross(t,u)*.8660254f; // Second radial offset, m.
            V p=u,q=-u*.5f+v,w=-u*.5f-v; // Section corners, m.
            Q(s,a+p,a+q,b+q,b+p,p+q);
            Q(s,a+q,a+w,b+w,b+q,q+w);
            Q(s,a+w,a+p,b+p,b+w,w+p);
        }

        // o is panel centre, m. horizontal,vertical are unit panel axes.
        // w,h are half-spans, m. strands is the count per diagonal family.
        // twine is net finish. seed selects the variation.
        void Diamond(V o,V horizontal,V vertical,float w,float h,int strands,
                     string twine,int seed)
        {
            float slope=.81f+.13f*H(seed,730); // Diagonal gradient, m/m.
            float range=h+w*slope; // Intercept half-range, m.
            float radius=.0141f+.0031f*H(seed,731); // Twine radius, m.
            for(int j=0;j<2;j++) // j is a diagonal family.
            {
                float m=j==0?slope:-slope; // Signed gradient, m/m.
                for(int i=0;i<strands;i++) // i is an individual strand.
                {
                    if(strands>15 && H(seed+j*71,i+732)<.038f)continue;
                    float u=(i+.5f+.093f*R(seed+j,i+741))/strands; // Intercept fraction.
                    float intercept=Mix(-range,range,u); // Intercept, m.
                    float l=(-h-intercept)/m,r=(h-intercept)/m; // Edge intersections, m.
                    float x0=Max(-w,Min(l,r)),x1=Min(w,Max(l,r)); // Clipped limits, m.
                    if(x1-x0<.027f)continue;
                    V a=o+horizontal*x0+vertical*(intercept+m*x0); // First endpoint, m.
                    V b=o+horizontal*x1+vertical*(intercept+m*x1); // Last endpoint, m.
                    Strand(twine,a,b,radius);
                }
            }
        }

        // p is float centre, m. axis is its long unit direction.
        // seed selects float colour.
        void PotFloat(V p,V axis,int seed)
        {
            string material=H(seed,751)>.73f?Ivory:Orange; // Float paint.
            V u=Unit(V.Cross(axis,Abs(axis.Y)>.91f?X:Y),Z); // First radial direction.
            V v=V.Cross(axis,u); // Second radial direction.
            const int count=6; // Circumference intervals.
            for(int i=0;i<count;i++) // i is a float flank.
            {
                float a=Turn*i/count,b=Turn*(i+1)/count; // Section angles, radians.
                V l=u*Cos(a)+v*Sin(a),r=u*Cos(b)+v*Sin(b); // Radial directions.
                V q=p+l*.203f-axis*.096f,w=p+r*.203f-axis*.096f; // Lower belt, m.
                V e=p+r*.191f+axis*.109f,f=p+l*.191f+axis*.109f; // Upper belt, m.
                Q(material,q,w,e,f,l+r);
                Tri(material,p-axis*.253f,w,q,l+r-axis);
                Tri(material,p+axis*.259f,f,e,l+r+axis);
            }
            Thread(Rope,p+axis*.213f,p+axis*.307f,.031f);
        }

        // p is pot centre, m. a,b,c are width, height and depth unit axes.
        // seed identifies the pot. top selects snow. frame selects foreground geometry.
        // buoy and line select stored gear.
        void Pot(V p,V a,V b,V c,int seed,bool top,bool frame,bool buoy,bool line)
        {
            float choice=H(seed,760); // Twine colour fraction.
            string twine=choice<.32f?Cord:choice<.41f?Ochre:choice<.62f?Wood:Rope; // Twine finish.
            const float half=1.025f; // Rail centre half-span, m.
            const float high=.405f; // Rail centre half-height, m.
            bool bare=!frame && (seed&1)==0; // Alternating rear frame flag.
            if(frame || bare)
            {
                for(int i=0;i<4;i++) // i is a frame corner.
                {
                    float x=(i&1)==0?-1:1,z=(i&2)==0?-1:1; // Corner signs.
                    V corner=p+a*(x*half)+c*(z*half); // Upright centre, m.
                    Thread(Rust,corner-b*high,corner+b*high,.036f);
                    V horizontal=p+b*(x*high)+c*(z*half); // Width rail centre, m.
                    V transverse=p+b*(x*high)+a*(z*half); // Depth rail centre, m.
                    Thread(Rust,horizontal-a*half,horizontal+a*half,.036f);
                    Thread(Rust,transverse-c*half,transverse+c*half,.036f);
                }
                if(frame)
                {
                    Diamond(p+c*half,a,b,half,high,22,twine,seed);
                    if(top)Diamond(p-c*half,a,b,half,high,3,twine,seed+111);
                    Diamond(p+b*high,a,c,half,half,top?7:4,twine,seed+222);
                    if(buoy)
                    {
                        float offset=.47f*R(seed,761); // Float offset, m.
                        V centre=p+a*offset+c*(.26f+.29f*H(seed,762))-
                                 b*(.069f+.071f*H(seed,763)); // Float centre, m.
                        PotFloat(centre,Unit(b+a*(.81f*R(seed,764))+c*.19f,b),seed);
                    }
                    if(!buoy && H(seed,1173)>.73f)
                    {
                        V centre=p+a*(.31f+.29f*R(seed,1174))+c*.71f-b*.079f; // Front float centre, m.
                        PotFloat(centre,Unit(b+a*.61f-c*.17f,b),seed+1175);
                    }
                    if(line)
                    {
                        float offset=buoy?-.51f:.46f*R(seed,765); // Coil offset, m.
                        V coil=p+a*offset-b*.093f+c*(.29f+.24f*H(seed,766)); // Coil centre, m.
                        float radius=.207f+.071f*H(seed,767); // Coil radius, m.
                        Ring(twine,coil,a,b,radius,.037f,7,3);
                        Thread(twine,coil+a*.19f+b*.08f,p+a*.84f+c*.74f-b*.26f,.018f);
                    }
                    if(seed%7==0)
                        Thread(Rust,p+c*half-b*.034f-a*half,p+c*half+b*.017f+a*half,.024f);
                }
            }
            else
            {
                V u=a*1.023f,v=b*.409f,w=c*1.023f; // Box half-axes, m.
                for(int i=0;i<2;i++) // i is an opposing face pair.
                {
                    float sign=i==0?-1:1; // Outward sign.
                    V front=p+w*sign,side=p+u*sign; // Face centres, m.
                    Sheet(Black,front-u-v,front+u-v,front+u+v,front-u+v,c*sign,0,1,0,1);
                    Sheet(Black,side-w-v,side+w-v,side+w+v,side-w+v,a*sign,0,1,0,1);
                }
                Panel(Black,p+v,u,w,b);
                Panel(Dark,p-v,u,w,-b);
                for(int j=0;j<2;j++) // j is a front rail pair.
                {
                    float sign=j==0?-1:1; // Rail side sign.
                    V centre=p+c*half+b*(sign*high); // Horizontal rail centre, m.
                    V corner=p+c*half+a*(sign*half); // Upright centre, m.
                    Thread(Rust,centre-a*half,centre+a*half,.035f);
                    Thread(Rust,corner-b*high,corner+b*high,.035f);
                }
            }
            if(top)
            {
                for(int i=0;i<3;i++) // i is a snow deposit.
                {
                    float at=-.64f+i*.63f+.083f*R(seed,i+769); // Rail position, m.
                    float extent=.13f+.16f*H(seed,i+779); // Deposit half-length, m.
                    V root=p+b*.439f+a*at+c*(i==1?-.59f:.991f); // Snow centre, m.
                    if(!bare || i!=1)
                        Solid(i==2?Crust:Snow,root,a*extent,b*.031f,c*(i==1?.17f:.048f));
                }
                if(H(seed,789)>.33f)
                    Solid(Crust,p+b*.449f-c*.92f+a*.21f,a*.49f,b*.046f,c*.103f);
            }
        }

        // foot is stack base, m. front is its outward direction.
        // count is stack height in pots. index identifies the stack.
        // framed selects open frames. serial is the running pot count.
        void PotStack(V foot,V front,int count,int index,bool framed,ref int serial)
        {
            float yaw=.036f*R(index,771); // Stack yaw, radians.
            float tilt=(1+3*H(index,772))*PI/180*(H(index,773)<.5f?-1:1); // Lean, radians.
            V transverse=V.Cross(front,Y); // Initial width direction.
            V c=Unit(front*Cos(yaw)+transverse*Sin(yaw),front); // Front direction.
            V a=Unit(V.Cross(c,Y),Z); // Width direction.
            V b=Unit(Y*Cos(tilt)+a*Sin(tilt),Y); // Leaning upright direction.
            a=Unit(V.Cross(c,b),Z);
            for(int j=0;j<count;j++) // j is a pot level.
            {
                int seed=8000+index*13+j; // Individual cargo seed.
                float shift=.05f+.13f*H(seed,774); // Lateral displacement, m.
                float turn=seed%13==0?.16f*R(seed,775):.031f*R(seed,775); // Pot yaw, radians.
                V left=a*Cos(turn)+c*Sin(turn); // Rotated width direction.
                V face=c*Cos(turn)-a*Sin(turn); // Rotated front direction.
                V p=foot+b*(.43f+.86f*j)+a*(shift*(H(seed,776)<.5f?-1:1))+
                    c*(.13f*R(seed,777)); // Pot centre, m.
                int batch=serial/5,position=serial%5; // Batch and position indices.
                int phase=(int)(5*H(batch,778)); // Cargo phase.
                bool buoy=(position+phase)%5<2; // Float flag.
                bool line=H(seed,779)>.31f; // Stored rope flag.
                Pot(p,left,b,face,seed,j==count-1,framed,buoy,line);
                serial++;
            }
        }

        // The foreground is divided into six groups around working gaps.
        void PotYard()
        {
            int[] levels={
                4,3,5,4,3,
                3,6,4,3,
                4,3,5,3,
                4,7,3,3,4,
                3,5,4,3,
                4,3,5,4
            }; // Foreground stack heights, pots.
            int[] rear={5,4,6,5,4,7,4,5,6,4,5}; // Rear stack heights, pots.
            int[] end={4,5,3,6}; // Return stack heights, pots.
            int serial=0; // Running pot count.
            float station=354.39f; // First stack northing, m.
            for(int i=0;i<levels.Length;i++) // i is a foreground stack.
            {
                if(i==5)station+=2.18f;
                if(i==9)station+=3.11f;
                if(i==13)station+=5.87f;
                if(i==18)station+=2.41f;
                if(i==22)station+=3.36f;
                float e=182.39f+.23f*R(i,780); // Stack easting, m.
                float n=station+.048f*R(i,781); // Stack northing, m.
                PotStack(P(e,n)+Y*(Yard+.051f),X,levels[i],i,true,ref serial);
                station+=2.19f;
            }
            for(int i=0;i<rear.Length;i++) // i is a rear stack.
            {
                float e=171.46f+.31f*R(i,782); // Stack easting, m.
                float n=356.7f+i*2.79f+(i>=4?10.43f:0)+(i>=8?13.71f:0); // Northing, m.
                PotStack(P(e,n)+Y*(Yard+.071f),X,rear[i],40+i,false,ref serial);
            }
            for(int i=0;i<end.Length;i++) // i is a return stack.
            {
                float e=162.93f+i*2.81f; // Stack easting, m.
                float n=424.61f+.137f*R(i,784); // Stack northing, m.
                PotStack(P(e,n)+Y*(Yard+.069f),-Z,end[i],60+i,false,ref serial);
            }
        }

        // Assemble the retained working harbor.
        void Works()
        {
            Pier();
            Foundation(WhiteShelf.Map.Land[4],2,4);
            Foundation(WhiteShelf.Map.Land[5],-1,5);
            Hall(P(157.5f,338)+Y*Yard,X,59,24,9,1.73f,true);
            V store=P(67,339); // Cold store footprint centre, m.
            float floor=1.12f; // Finished floor elevation, m.
            for(int i=0;i<4;i++) // i is a foundation corner.
            {
                float e=67+((i&1)==0?-15:15); // Corner easting, m.
                float n=339+((i&2)==0?-40:40); // Corner northing, m.
                floor=Max(floor,HeightAt(P(e,n))+.14f);
            }
            Box(Rock,store+Y*((floor-1)*.5f),30.12f,floor+1,80.14f);
            Hall(store+Y*floor,Z,80,30,12,1.81f,false);
            Conveyor();
            Plant();
            YardDetails();
            Flood(P(120,300),HeightAt(P(120,300)),21.94f,0,1.401f);
            Flood(P(120,430),HeightAt(P(120,430)),21.91f,1,1.492f);
            Flood(P(179,373),Yard,18.62f,2,1.94f);
            Flood(P(147,441),Yard,19.08f,3,1.19f);
            PotYard();
        }

        // Allocate complete geological and vegetation groups from the measured space.
        void Details()
        {
            int remaining=Bigger(0,Smaller(Target,Limit)-triangles); // Available triangles.
            recording=false;
            PlaceScans(remaining-9500); // Scanned rock replaces every built block. The rest is grass and small stones.

            recording=true;
            remaining=Bigger(0,Target-triangles);
            NearShingle(Smaller(2800,remaining));
            remaining=Bigger(0,Target-triangles);
            BankGrass(Smaller(15360,(int)(remaining*.7f))); // Before the stones, which would use up everything.

            remaining=Bigger(0,Target-triangles);
            MountainStones(Smaller(410,remaining/20));

            remaining=Bigger(0,Target-triangles);
            FineApron(remaining);
            recording=false;
        }

        // Clear temporary shoreline plans, placement contacts and terrain indices.
        void ClearTerrain()
        {
            shore.Clear();
            spitEdge.Clear();
            tideLine.Clear();
            back.Clear();
            first.Clear();
            last.Clear();
            mountainSites.Clear();
            fanSites.Clear();
            grassSites.Clear();
            Array.Clear(lipGrid,0,lipGrid.Length);
        }

        // survey is the candidate terrain. Return its complete triangle upper bound.
        int TerrainCost(Survey survey)
        {
            return SkinCost(survey)+BoundaryCost(shore)+BoundaryCost(back)+
                   BoundaryCost(first)+BoundaryCost(last)+BoundaryCost(spitEdge);
        }

        // spacing is the relative upland sampling pitch.
        // Evaluate shoreline contours once after all shared normals are complete.
        Survey PrepareSurvey(float spacing)
        {
            ClearTerrain();
            Survey survey=new Survey(); // Candidate terrain survey.
            Mainland(survey,spacing);
            Spit(survey);
            survey.Finish();
            foreach(Node node in survey.Nodes) // node is a potential shoreline vertex.
            {
                if(node.Kind==2 || node.Inland>0)continue;
                node.Ledge=BankField(node);
            }
            return survey;
        }

        // Generate fixed geometry once a conservative terrain allocation fits.
        void Landscape()
        {
            float spacing=1.12f; // Relative inland sample pitch: the first that fits. A pitch of 1 never did and cost a whole survey.
            Survey survey=null; // Accepted terrain survey.
            const int other=10800; // Outcrop and spit accessory allowance, triangles.
            const int worksAllowance=125800; // Waterfront allowance, triangles.
            int available=Target-Reserve-other-worksAllowance-triangles; // Terrain allocation.
            int cost=0; // Terrain triangle upper bound.
            for(int pass=0;pass<6;pass++) // pass is a sampling allocation attempt.
            {
                survey=PrepareSurvey(spacing);
                cost=TerrainCost(survey);
                if(cost*1.05f<=available)break;
                spacing*=Max(1.12f,Sqrt(cost*1.05f/Max(1,available)));
            }
            IndexSurvey(survey);
            recording=true;
            Outcrops();
            recording=false;
            Wrack();
            Works();

            if(triangles+cost>Limit-Reserve)
            {
                for(int pass=0;pass<4 && triangles+cost>Limit-Reserve;pass++) // pass is a complete safety rebake.
                {
                    int room=Bigger(1,Limit-Reserve-triangles); // Remaining terrain allocation.
                    spacing*=Max(1.16f,Sqrt(cost*1.05f/room));
                    Pieces.Clear();
                    open.Clear();
                    groundFaces.Clear();
                    Array.Clear(bins,0,bins.Length);
                    Array.Clear(LampPoints,0,LampPoints.Length);
                    triangles=0;
                    recording=false;
                    Stacks();
                    survey=PrepareSurvey(spacing);
                    cost=TerrainCost(survey);
                    IndexSurvey(survey);
                    recording=true;
                    Outcrops();
                    recording=false;
                    Wrack();
                    Works();
                }
            }
            if(triangles+cost>Limit)
                throw new InvalidOperationException("White Shelf terrain exceeds its triangle allocation.");
            for(int i=0;i<survey.Faces.Count;i++) // i is an ordered terrain face.
                Surface(survey.Faces[i],i);
            Boundary(shore,1,Wet);
            Boundary(back,-1,Rock);
            Boundary(first,-1,Rock);
            Boundary(last,1,Rock);
            Boundary(spitEdge,1,Wet);
        }

        // scans: the shapes in Art/WhiteShelf/Scans.bytes as numbers, see scans.txt there. Null builds the coast without its scanned rock.
        public WhiteShelfArt(float[] scans)
        {
            this.scans=scans;
            Stacks();
            Landscape();
            Details();
        }

        // Colour uses sRGB. Normal and Mask use linear byte channels.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, smoothness.

            // x is a normalized scalar channel.
            static byte Byte(float x)=>(byte)(Sat(x)*255+.5f);

            // r,g,b are sRGB byte values.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // x is a periodic coordinate, cycles.
            static float Seam(float x)=>Abs(Frac(x+.5f)-.5f);

            // u,v are texture coordinates, repeats. nx,ny are lattice periods.
            // seed identifies the periodic field.
            public static float Tile(float u,float v,int nx,int ny,int seed)
            {
                float x=Frac(u)*nx,y=Frac(v)*ny; // Lattice coordinates, cells.
                int i=(int)x,j=(int)y; // Lower lattice indices.
                int l=(i+1)%nx,k=(j+1)%ny; // Wrapped neighbour indices.
                i%=nx;
                j%=ny;
                float a=Frac(x),b=Frac(y); // Interpolation fractions.
                a=a*a*a*(a*(a*6-15)+10);
                b=b*b*b*(b*(b*6-15)+10);
                return Mix(Mix(H(i+seed,j),H(l+seed,j),a),
                           Mix(H(i+seed,k),H(l+seed,k),a),b);
            }

            // u,v are texture coordinates, repeats. count is cells per tile.
            // seed identifies the stone field. tint receives individual stone colour.
            static float Pebble(float u,float v,int count,int seed,out float tint)
            {
                float x=Frac(u)*count,y=Frac(v)*count; // Cellular coordinates.
                int i=(int)x,j=(int)y; // Central stone indices.
                float best=10,second=10; // Nearest squared distances, cells squared.
                tint=.5f;
                for(int dz=-1;dz<=1;dz++) // dz is a neighbouring row offset.
                for(int dx=-1;dx<=1;dx++) // dx is a neighbouring column offset.
                {
                    int a=(i+dx+count)%count,b=(j+dz+count)%count; // Wrapped indices.
                    float sx=i+dx+.18f+.64f*H(a+seed,b); // Stone seed X, cells.
                    float sy=j+dz+.18f+.64f*H(a,b+seed+143); // Stone seed Y, cells.
                    float px=x-sx,py=y-sy; // Seed offsets, cells.
                    float distance=px*px+py*py; // Squared seed distance, cells squared.
                    if(distance<best)
                    {
                        second=best;
                        best=distance;
                        tint=H(a+seed+318,b+73);
                    }
                    else if(distance<second)second=distance;
                }
                float gap=Sqrt(second)-Sqrt(best); // Approximate joint distance, cells.
                return Ease(.017f,.31f,gap);
            }

            static class Fields
            {
                internal static readonly float[] Grain=new float[Size*Size]; // Grain fraction.
                internal static readonly float[] Fine=new float[Size*Size]; // Fine mineral fraction.
                internal static readonly float[] Chip=new float[Size*Size]; // Chip fraction.
                internal static readonly float[] Wear=new float[Size*Size]; // Weathering fraction.
                internal static readonly float[] Run=new float[Size*Size]; // Runoff fraction.
                internal static readonly float[] Fibre=new float[Size*Size]; // Fibre fraction.
                internal static readonly float[] Pebbles=new float[Size*Size]; // Stone coverage.
                internal static readonly float[] Tint=new float[Size*Size]; // Individual stone tint.
                internal static readonly float[] Tuft=new float[Size*Size]; // Grass clump fraction.
                internal static readonly float[] Tips=new float[Size*Size]; // Fine grass coverage.
                internal static readonly float[] Bunch=new float[Size*Size]; // Clump placement.
                internal static readonly float[] Wind=new float[Size*Size]; // Snow wind relief, m.

                static Fields()
                {
                    for(int j=0;j<Size;j++) // j is a texture row, pixels.
                    for(int i=0;i<Size;i++) // i is a texture column, pixels.
                    {
                        int q=j*Size+i; // Linear texel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float x=Tile(u,v,33,31,601); // First distortion.
                        float y=Tile(u,v,37,39,602); // Second distortion.
                        float a=u+.0061f*(x-.5f),b=v+.0061f*(y-.5f); // Warped repeats.
                        Grain[q]=H(i+4701,j+1103);
                        Fine[q]=Tile(a,b,219,233,603);
                        Chip[q]=Tile(a,b,91,83,604);
                        Wear[q]=.53f*x+.47f*y;
                        Run[q]=.64f*Tile(u+.0014f*x,v,139,15,605)+
                               .36f*Tile(u+.0037f*y,v,71,7,606);
                        Fibre[q]=Tile(a,b,309,67,607);
                        float tint; // Individual stone tint.
                        Pebbles[q]=Pebble(a,b,31,608,out tint);
                        Tint[q]=tint;
                        Tuft[q]=.63f*Tile(a+.016f*y,b+.013f*x,17,21,609)+
                                .37f*Tile(a,b,43,39,610);
                        Tips[q]=.67f*Tile(u+.0053f*y,v+.0031f*x,103,39,611)+
                                .33f*Tile(a,b,147,66,612);
                        Bunch[q]=.57f*Tile(a+.007f*x,b,24,21,613)+
                                 .43f*Tile(a,b+.005f*y,43,36,614);
                        float bend=Tile(u,v,5,7,615)-.5f; // Broad wind curvature.
                        float group=Ease(.21f,.72f,Tile(u,v,6,5,616)); // Wind group coverage.
                        float longWave=Tile(u+v+.031f*bend,v,9,3,617); // Broad diagonal wind field.
                        float smallWave=Tile(u+v+.017f*bend,v,21,6,618); // Fine diagonal wind field.
                        float ridge=Ease(.29f,.87f,longWave)-.5f; // Rounded drift profile.
                        Wind[q]=2.5f*group*(.038f*ridge+.013f*(smallWave-.5f));
                    }
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                int kind=-1; // Material index.
                for(int i=0;i<Surfaces.Length;i++) // i is a registered surface index.
                    if(Surfaces[i]==surface)kind=i+(i>=20?1:0)+(i>=25?1:0); // Recipes keep their old numbers: 20 and 26 went with two dropped surfaces.
                if(kind<0)throw new ArgumentException("Unknown White Shelf surface.",nameof(surface));

                const int n=Size; // Texture resolution, pixels.
                float[] relief=new float[n*n]; // Surface displacement, m.
                float scale=Scale(surface); // Physical repeat width, m.
                V[] palette={
                    RGB(63,60,56),RGB(47,46,44),RGB(43,44,43),RGB(129,125,116),
                    RGB(224,226,225),RGB(212,217,221),RGB(136,123,99),RGB(66,63,59),
                    RGB(112,99,83),RGB(52,45,39),RGB(90,97,101),RGB(148,151,151),
                    RGB(47,70,86),RGB(36,48,54),RGB(34,34,34),RGB(112,65,43),
                    RGB(153,138,106),RGB(212,81,36),RGB(211,209,193),RGB(134,84,67),
                    RGB(143,125,95),RGB(104,91,74),RGB(224,226,225),RGB(224,226,225),
                    RGB(223,225,225),RGB(87,86,81),RGB(79,76,70),RGB(127,131,128),
                    RGB(171,103,62),RGB(166,168,164),RGB(127,144,151),RGB(108,123,114)
                }; // Material albedos, normalized sRGB.
                V baseColour=palette[kind]; // Selected base albedo, normalized sRGB.
                for(int j=0;j<n;j++) // j is a texture row, pixels.
                for(int i=0;i<n;i++) // i is a texture column, pixels.
                {
                    int q=j*n+i,k=q*4; // Pixel and byte indices.
                    float u=(i+.5f)/n,v=(j+.5f)/n; // Texel centre, repeats.
                    float grain=Fields.Grain[q],fine=Fields.Fine[q]; // Grain fractions.
                    float chip=Fields.Chip[q],wear=Fields.Wear[q]; // Chip and weathering fields.
                    float run=Fields.Run[q],fibre=Fields.Fibre[q]; // Runoff and fibre fields.
                    float pebble=Fields.Pebbles[q],tint=Fields.Tint[q]; // Stone coverage and tint.
                    float tuft=Fields.Tuft[q]; // Grass clump intensity.
                    float mixture=.34f*grain+.35f*fine+.31f*chip; // Composite grain.
                    float height=0; // Displacement, m.
                    float metal=0,ao=1,smooth=.21f; // Material mask fractions.
                    V colour=baseColour; // Albedo, normalized sRGB.

                    switch(kind)
                    {
                        case 0:
                        case 1:
                        case 7:
                        case 26:
                        {
                            float inclusion=Ease(.65f,.84f,.62f*tint+.38f*chip)*pebble; // Mineral inclusion.
                            float pit=Ease(.73f,.91f,.52f*fine+.48f*grain); // Rock pores.
                            float vein=(1-pebble)*Ease(.43f,.76f,chip); // Mineral boundaries.
                            float value=.757f+.19f*mixture+.17f*chip+.079f*wear+
                                        .082f*tint-.18f*pit-.091f*vein; // Rock brightness.
                            colour=baseColour*value+RGB(14,12,10)*inclusion;
                            height=.011f*(chip-.5f)+.0063f*(fine-.5f)+.0021f*(grain-.5f)
                                  +.012f*inclusion-.0063f*pit-.0071f*vein;
                            ao=.96f-.28f*pit-.113f*vein;
                            smooth=.15f+.12f*run+.07f*mixture;
                            if(kind==7)
                            {
                                float source=Ease(.73f,.927f,v)*(1-Ease(.957f,1,v)); // Ledge source.
                                float streak=Ease(.41f,.74f,run+.13f*(fine-.5f)); // Runoff coverage.
                                float length=.17f+.57f*(1-run)+.15f*(1-wear); // Lower fade coordinate.
                                float fade=Ease(length-.091f,length+.21f,v); // Uneven fade fraction.
                                float strength=.31f+.27f*tuft; // Stain opacity.
                                float wash=strength*Sat((.81f*streak*fade+.39f*source)*
                                                       (.71f+.43f*chip)); // Bird coverage.
                                wash*=Ease(0,.067f,v)*(1-Ease(.96f,1,v));
                                colour=V.Lerp(colour,RGB(197,194,172)*(.87f+.22f*fine),wash);
                                height+=.0018f*wash;
                                smooth=Mix(smooth,.16f,wash);
                            }
                            break;
                        }
                        case 2:
                        case 3:
                        case 25:
                        {
                            float gap=1-pebble; // Interstone gap fraction.
                            float stone=.71f+.41f*tint+.19f*mixture-.31f*gap; // Stone brightness.
                            float shell=Ease(.79f,.956f,.67f*tint+.33f*fine)*pebble; // Shell coverage.
                            float damp=kind==2?1:kind==3?0:
                                Ease(.28f,.73f,.43f*wear+.34f*tint+.23f*chip); // Damp fraction.
                            V rockColour=V.Lerp(RGB(129,125,116),RGB(43,44,43),damp); // Gravel albedo.
                            colour=rockColour*stone+RGB(29,27,23)*shell;
                            height=Mix(.013f,.024f,damp)*pebble+
                                   .0052f*(fine-.5f)+.0022f*(grain-.5f);
                            ao=.68f+.31f*pebble;
                            smooth=Mix(.17f+.12f*grain,.48f+.29f*run,damp);
                            break;
                        }
                        case 4:
                        case 5:
                        case 29:
                        {
                            float grainLight=.013f*(grain-.5f)+.019f*(fine-.5f)+
                                             .012f*(chip-.5f); // Snow colour variation.
                            float crust=kind==5?.00134f:kind==29?.0031f:.00061f; // Relief amplitude, m.
                            colour=V.Min(RGB(230,230,230),
                                         baseColour+new V(grainLight,grainLight,grainLight));
                            height=crust*(.57f*chip+.27f*fine+.16f*grain-.5f);
                            ao=.985f+.015f*fine;
                            smooth=(kind==5?.374f:.21f)+.098f*fine;
                            if(kind==29)
                            {
                                float dirt=Ease(.41f,.76f,.51f*chip+.49f*wear); // Compacted mineral fraction.
                                colour=V.Lerp(colour,RGB(104,102,96),dirt*.53f);
                                height+=.0027f*pebble;
                            }
                            else
                            {
                                float wind=Fields.Wind[q]; // Grouped wind displacement, m.
                                float brightness=1+.037f*Max(-1,Min(1,wind/.052f)); // Wind brightness factor.
                                colour=V.Min(RGB(235,237,237),colour*brightness);
                                height+=wind*(kind==5?1.18f:.77f);
                            }
                            break;
                        }
                        case 6:
                        {
                            float stem=Ease(.34f,.78f,.57f*fibre+.27f*chip+.16f*grain); // Stem density.
                            float dull=Ease(.32f,.71f,.56f*wear+.44f*chip); // Damp grass fraction.
                            float frost=Ease(.49f,.76f,.47f*tuft+.31f*chip+.22f*fine); // Snow flecks.
                            colour=V.Lerp(RGB(152,138,108),RGB(111,103,84),dull)*
                                   (.77f+.29f*stem+.15f*mixture);
                            colour=V.Lerp(colour,RGB(221,224,223),frost*.79f);
                            height=.011f*(stem-.5f)+.0043f*(chip-.5f)+.0014f*(grain-.5f);
                            ao=.79f+.19f*stem;
                            smooth=.13f+.09f*run;
                            break;
                        }
                        case 8:
                        case 9:
                        {
                            float board=u*(kind==8?16:7); // Plank coordinate, cycles.
                            float seam=1-Ease(.012f,.043f,Seam(board)); // Board gap.
                            float line=.5f+.5f*Sin(Turn*(103*u+.31f*wear+.093f*chip)); // Growth rings.
                            float dx=Seam(board-.19f),dy=Seam(v*4); // Nail offsets, cycles.
                            float nail=1-Ease(.00078f,.0046f,dx*dx+dy*dy); // Nail coverage.
                            float tone=.69f+.19f*fibre+.18f*run+.14f*line+.108f*grain-
                                       .38f*seam; // Timber brightness.
                            colour=V.Lerp(baseColour*tone,RGB(52,49,46),nail);
                            height=.0021f*(fibre-.5f)+.0014f*(line-.5f)+
                                   .00067f*(grain-.5f)-.0061f*seam+.0011f*nail;
                            ao=1-.47f*seam;
                            smooth=(kind==9?.36f:.21f)+.13f*run;
                            metal=.47f*nail;
                            break;
                        }
                        case 10:
                        case 15:
                        {
                            float rust=Ease(.43f,.73f,.49f*run+.32f*chip+.19f*fine); // Rust coverage.
                            if(kind==15)rust=.47f+.53f*rust;
                            colour=V.Lerp(baseColour*(.71f+.52f*mixture),
                                          RGB(144,78,41)*(.63f+.63f*chip),rust);
                            height=.0016f*(fine-.5f)+.00078f*(grain-.5f)+.0018f*rust;
                            metal=.79f*(1-rust);
                            smooth=.37f+.27f*run-.29f*rust;
                            break;
                        }
                        case 11:
                        case 12:
                        case 19:
                        case 30:
                        case 31:
                        {
                            float wave=.5f+.5f*Cos(Turn*36*u); // Corrugation profile.
                            float lap=1-Ease(.008f,.031f,Seam(4*u)); // Sheet overlap.
                            float joint=1-Ease(.003f,.014f,Seam(2*v)); // Horizontal seam.
                            float dx=Seam(8*u),dy=Seam(4*v); // Bolt offsets, cycles.
                            float bolt=1-Ease(.00079f,.0037f,dx*dx+dy*dy); // Bolt coverage.
                            float fall=Frac(-4*v); // Distance below bolt, cycles.
                            float runWidth=.027f+.044f*fall+.016f*fine; // Rust half-width, cycles.
                            float streak=(1-Ease(.003f,runWidth,dx))*
                                         (1-Ease(.04f,.77f,fall)); // Rust trail.
                            float corrosion=Sat(streak*(.37f+.92f*run)+.12f*lap+
                                                .19f*joint+.11f*Ease(.61f,.8f,wear)); // Rust coverage.
                            if(kind==12)corrosion*=.39f;
                            if(kind==30 || kind==31)corrosion*=.71f;
                            float brightness=.83f+.119f*wave+.054f*grain+.084f*run-
                                             .063f*joint; // Sheet brightness.
                            colour=V.Lerp(baseColour*brightness,RGB(122,73,47)*
                                          (.74f+.37f*mixture),corrosion);
                            colour=V.Lerp(colour,RGB(74,71,64),bolt);
                            height=.014f*wave+.0024f*lap+.0015f*joint+.0034f*bolt+
                                   .00039f*(grain-.5f)+.00072f*corrosion;
                            metal=Mix(.13f,.64f,bolt)*(1-.75f*corrosion);
                            ao=.97f-.14f*lap-.13f*joint-.084f*(1-wave);
                            smooth=.29f+.16f*wave+.076f*run-.18f*corrosion;
                            break;
                        }
                        case 13:
                        {
                            float salt=Ease(.43f,.78f,.68f*run+.32f*wear); // Salt film.
                            colour=V.Lerp(baseColour,RGB(83,96,99),salt*.53f);
                            height=.000087f*(fine-.5f);
                            smooth=.89f-.31f*salt;
                            break;
                        }
                        case 14:
                        {
                            float tread=1-Ease(.012f,.102f,
                                        Seam(7*u+.18f*Sin(Turn*6*v))); // Tire tread.
                            colour=baseColour*(.77f+.39f*mixture-.19f*tread);
                            height=.00063f*(grain-.5f)-.0039f*tread;
                            smooth=.21f+.17f*run;
                            break;
                        }
                        case 16:
                        case 27:
                        case 28:
                        {
                            float twist=.5f+.5f*Cos(Turn*(11*u+4*v)); // Rope strand profile.
                            float yarn=.5f+.5f*Cos(Turn*(47*u+17*v+.081f*wear)); // Yarn profile.
                            colour=baseColour*(.59f+.26f*twist+.16f*yarn+.19f*mixture);
                            height=.0023f*twist+.00051f*yarn+.00026f*grain;
                            ao=.78f+.21f*twist;
                            smooth=.2f+.087f*run;
                            break;
                        }
                        case 17:
                        case 18:
                        {
                            float scuff=Ease(.68f,.87f,.41f*chip+.32f*fine+.27f*grain); // Paint wear.
                            colour=V.Lerp(baseColour*(.86f+.24f*mixture),
                                          RGB(147,143,123),scuff*.72f);
                            height=.00081f*(fine-.5f)+.00063f*scuff;
                            smooth=.41f+.14f*run-.19f*scuff;
                            break;
                        }
                        case 20:
                        case 21:
                        {
                            float dx=Seam(u-.68f)*2.1f,dy=Seam(v-.46f)*.86f; // Float offsets, m.
                            float radius=Sqrt(dx*dx+dy*dy); // Float radial distance, m.
                            float buoy=kind==21?0:1-Ease(.193f,.219f,radius); // Float coverage.
                            float cx=Seam(u-.298f)*2.1f,cy=Seam(v-.392f)*.86f; // Coil offsets, m.
                            float rho=Sqrt(cx*cx+cy*cy); // Coil radius, m.
                            float turns=(1-Ease(.07f,.24f,Seam(rho*22)))*
                                        Ease(.09f,.16f,rho)*(1-Ease(.279f,.315f,rho)); // Line mask.
                            float diamond=Min(Seam(16*u+7*v),Seam(16*u-7*v)); // Net distance, cycles.
                            float cord=1-Ease(.046f,.112f,diamond); // Twine coverage.
                            float frame=Max(1-Ease(.009f,.022f,Seam(u)),
                                            1-Ease(.021f,.054f,Seam(v))); // Frame coverage.
                            float open=Ease(.26f,.71f,.48f*wear+.32f*tuft+.20f*chip); // Background variation.
                            V behind=V.Lerp(RGB(38,34,29),RGB(85,73,56),open); // Interior albedo.
                            behind=V.Lerp(behind,RGB(143,132,104)*(.77f+.38f*mixture),turns);
                            behind=V.Lerp(behind,RGB(197,74,31)*(1-.29f*Sat(radius/.22f)),buoy);
                            colour=V.Lerp(behind,baseColour*(.71f+.49f*mixture),cord);
                            colour=V.Lerp(colour,RGB(104,62,41)*(.79f+.39f*run),frame);
                            height=.004f*cord+.008f*frame+.0013f*turns+.001f*buoy;
                            ao=.73f+.18f*cord+.073f*frame;
                            smooth=.19f+.13f*run;
                            metal=.29f*frame;
                            break;
                        }
                        case 22:
                        case 23:
                        case 24:
                        {
                            float grainLight=.013f*(grain-.5f)+.019f*(fine-.5f)+
                                             .012f*(chip-.5f); // Shared snow albedo change.
                            V white=V.Min(RGB(230,230,230),
                                          baseColour+new V(grainLight,grainLight,grainLight)); // Snow colour.
                            float tips=Fields.Tips[q],bunch=Fields.Bunch[q]; // Grass coverage fields.
                            float threshold=kind==23?.631f:.531f; // Exposure threshold.
                            float density=.59f*tips+.31f*bunch+.10f*tuft; // Bunched stem field.
                            float opening=Ease(threshold,threshold+.107f,density); // Stem exposure.
                            float stem=Ease(.31f,.79f,.67f*fibre+.33f*fine); // Fibre visibility.
                            float stone=Ease(.703f,.879f,.54f*tint+.46f*chip)*
                                        pebble*Ease(.37f,.71f,bunch); // Rock tips.
                            float exposed=Sat(opening*(.56f+.29f*stem)+
                                              stone*(kind==23?.31f:.17f)); // Exposed fraction.
                            V straw=V.Lerp(RGB(126,116,96),RGB(161,145,116),stem); // Straw albedo.
                            V ground=V.Lerp(straw,RGB(78,73,67),stone); // Ground albedo.
                            if(kind==24)
                            {
                                float mass=Ease(.581f,.828f,.71f*tint+.29f*chip); // Buried stone fraction.
                                float group=Ease(.29f,.71f,.59f*bunch+.41f*wear); // Cluster fraction.
                                exposed=Sat(mass*pebble*(.21f+.68f*group));
                                ground=V.Lerp(RGB(63,61,57),RGB(116,109,99),mixture);
                                opening=0;
                                stone=exposed;
                            }
                            colour=V.Lerp(white,ground,exposed);
                            height=.00061f*(.57f*chip+.27f*fine+.16f*grain-.5f)+
                                   .0057f*opening*stem+.0091f*stone-.0019f*opening;
                            ao=.985f+.015f*fine-.129f*exposed;
                            smooth=.21f+.098f*fine-.087f*exposed;
                            break;
                        }
                    }

                    relief[q]=height;
                    Colour[k]=Byte(colour.X);
                    Colour[k+1]=Byte(colour.Y);
                    Colour[k+2]=Byte(colour.Z);
                    Colour[k+3]=255;
                    Mask[k]=Byte(metal);
                    Mask[k+1]=Byte(ao);
                    Mask[k+2]=255;
                    Mask[k+3]=Byte(smooth);
                }

                float dz=2*scale/n; // Central difference separation, m.
                for(int j=0;j<n;j++) // j is a texture row, pixels.
                {
                    int up=((j+1)%n)*n,down=((j+n-1)%n)*n; // Wrapped row offsets.
                    for(int i=0;i<n;i++) // i is a texture column, pixels.
                    {
                        int q=j*n+i,k=4*q; // Pixel and byte indices.
                        float dx=relief[j*n+(i+n-1)%n]-relief[j*n+(i+1)%n]; // U difference, m.
                        float dy=relief[down+i]-relief[up+i]; // V difference, m.
                        V normal=Unit(new V(dx,dy,dz),Z); // Tangent-space unit normal.
                        Normal[k]=Byte(.5f+.5f*normal.X);
                        Normal[k+1]=Byte(.5f+.5f*normal.Y);
                        Normal[k+2]=Byte(.5f+.5f*normal.Z);
                        Normal[k+3]=255;
                    }
                }
            }
        }




        readonly List<V> tideLine=new List<V>(); // Spit shoreline at sea level, world m.

        // tower is a buttress index. cell is an ordered joint index.
        // Five consecutive blocks form two tectonic masses of unequal breadth.
        static float CapeJoint(int tower,int cell)
        {
            int cycle=(int)Floor(cell/5f); // Repeating geological group index.
            int slot=cell-cycle*5; // Position within the five-block group.
            int seed=tower*193+cycle; // Geological variation seed.
            float origin=33.5f*cycle-8.7f+2.1f*R(tower,1800); // Group origin, m.
            float start=.37f*R(seed,1801); // Group boundary displacement, m.
            float first=3.91f+.53f*R(seed,1802); // First narrow joint position, m.
            float second=8.17f+.61f*R(seed,1803); // Paired narrow joint position, m.
            float third=19.86f+.93f*R(seed,1804); // Main mass boundary, m.
            float fourth=29.21f+.61f*R(seed,1805); // Final narrow joint position, m.
            return origin+(slot==0?start:slot==1?first:slot==2?second:slot==3?third:fourth);
        }


        // p is a plan position, m. form contains the rockfall source, world m.
        // Return the rough conical gravel surface elevation, m.
        static float ConeHeight(V p,CapeSample form)
        {
            float radius=V.Distance(Flat(p),Flat(form.Apex)); // Distance from source, m.
            float gradient=.684f+.038f*F(p,39,1222); // Repose gradient, m/m.
            float rough=.39f*F(p,5.4f,1223)+.17f*F(p,2.7f,1224); // Gravel relief, m.
            return form.Apex.Y-radius*gradient+rough;
        }


        // survey receives terrain nodes. p is a wall position, world m.
        // north selects the mountain. level,hard,cut,gap,cape,toe are fractions.
        // drop and relief are distances, m. code and shelf are fracture indices.
        // ledge selects a receiving face. lip identifies the common upper boundary.
        static Node WallNode(Survey survey,V p,bool north,float level,float hard,
                             float cut,float gap,float cape,float toe,float drop,
                             float relief,int code,int shelf,bool ledge,bool lip)
        {
            Node node=survey.Add(p,north?1:0,hard,cut,gap); // Shared profile vertex.
            node.Level=level;
            node.Drop=Max(0,drop);
            node.Relief=relief;
            node.Code=code;
            node.Shelf=shelf;
            node.Guard=ledge;
            node.Ledge=ledge?1:-1;
            node.Inland=lip?0:-1;
            node.Cape=cape;
            node.Toe=toe;
            return node;
        }


        // survey receives the extended hills. seam contains the chart-edge samples.
        // boundary receives the exposed outer perimeter, world m.
        static void RearHills(Survey survey,List<Node> seam,List<V> boundary)
        {
            if(seam.Count<2)return;
            const int depth=24; // Westward intervals of approximately eight metres.
            const int width=54; // Northward intervals of approximately eight metres.
            Node[] previous=seam.ToArray(); // Existing chart-edge samples.
            V[] lower=new V[depth+1],upper=new V[depth+1]; // South and north boundaries, m.
            lower[0]=previous[0].Point;
            upper[0]=previous[previous.Length-1].Point;
            for(int j=1;j<=depth;j++) // j is a westward terrain row.
            {
                float u=(float)j/depth; // Extension fraction.
                float e=-190*u; // Row easting, m.
                Node[] row=new Node[width+1]; // Current northward terrain row.
                for(int i=0;i<=width;i++) // i is a northward station.
                {
                    float v=(float)i/width; // Northward fraction.
                    float n=Mix(130,560,v); // Northing, m.
                    V p=P(e,n); // Ground plan position, m.
                    float a,b; // Local snow coordinates, m.
                    SnowAxes(p,false,out a,out b);
                    float drain=Channels(p,a,b); // Drainage relief, m.
                    float drift=Drift(p,a,b); // Drift relief, m.
                    float height=Hills(p,drain,drift); // Natural hillside elevation, m.
                    Node node=survey.Add(p+Y*height,0); // Shared ground vertex.
                    node.Inland=180-e;
                    node.Drain=drain;
                    node.Drift=drift;
                    node.Level=2+u;
                    row[i]=node;
                }
                survey.Stitch(previous,row,0);
                lower[j]=row[0].Point;
                upper[j]=row[width].Point;
                previous=row;
            }
            for(int j=1;j<=depth;j++)boundary.Add(lower[j]); // j is a southern perimeter station.
            for(int i=1;i<=width;i++)boundary.Add(previous[i].Point); // i is a rear perimeter station.
            for(int j=depth-1;j>=0;j--)boundary.Add(upper[j]); // j is a northern perimeter station.
        }

        // facet is an ordered shoreline triangle. id is a stable variation index.
        void WallSkin(Facet facet,int id)
        {
            Node a=facet.A,b=facet.B,c=facet.C; // Shared profile samples.
            V p=(a.Point+b.Point+c.Point)/3; // Face centre, m.
            V cross=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
            V normal=Unit(cross,Y); // Outward geometric normal.
            float cape=(a.Cape+b.Cape+c.Cape)/3; // Cape influence fraction.
            float toe=(a.Toe+b.Toe+c.Toe)/3; // Foot influence.
            float gap=(a.Gap+b.Gap+c.Gap)/3; // Open shore fraction.
            float drop=(a.Drop+b.Drop+c.Drop)/3; // Distance beneath lip, m.

            if(p.Y<1.1f && Harbour(p)>.84f)
            {
                Tri(Road,a.Point,b.Point,c.Point,normal);
                return;
            }

            if(BankFace(a,b,c))
            {
                BankSkin(a,b,c);
                if(cape<.5f)
                {
                    float grass=F(p,5.8f,1579)+.37f*F(p,2.73f,1580); // Straw grouping.
                    if(normal.Y>.51f && grass>-.11f && toe<.56f &&
                       gap<.61f && p.Y>1.01f)
                    {
                        grassSites.Add(new StoneSite{
                            A=a.Point,B=b.Point,C=c.Point,Normal=normal,
                            Weight=Sat(.58f+.39f*grass),Seed=id
                        });
                    }
                }
                else if(normal.Y>.41f && p.Y<43)
                {
                    float field=(a.Ledge+b.Ledge+c.Ledge)/3; // Mean gravel coordinate.
                    fanSites.Add(new StoneSite{
                        A=a.Point,B=b.Point,C=c.Point,Normal=normal,
                        Weight=Sat(.43f-.37f*field+.27f*(1-Ease(2,34,p.Y))),Seed=id
                    });
                }
                return;
            }

            bool sameMass=a.Code==b.Code && a.Code==c.Code; // Shared tectonic mass flag.
            bool shelf=a.Guard && b.Guard && c.Guard &&
                       a.Shelf/2==b.Shelf/2 && a.Shelf/2==c.Shelf/2; // Matched receiving bed.
            float scar=(a.Exposure+b.Exposure+c.Exposure)/3; // Cavity influence.
            string material=sameMass?Rock:Dark; // Main geological finish.

            if(shelf)
            {
                int bed=a.Shelf/2; // Common receiving bed identifier.
                material=H(bed,1861)<.27f?Scree:Snow;
            }
            else if(normal.Y>.69f && drop<.61f)material=Scree;
            else if(scar>.43f && normal.Y<.69f && normal.Y>-.49f &&
                    cross.LengthSquared()>.17f && p.Y>2.7f)material=scar>.73f?Dark:Rock;
            if(scans!=null && (material==Rock || material==Dark))Crag(a.Point,b.Point,c.Point,normal);
            else Tri(material,a.Point,b.Point,c.Point,normal);
        }



        // contact is the ground intersection, m. normal is the receiving unit normal.
        // size is stone width, m. seed selects its shape. material is the finish.
        void AngularCobble(V contact,V normal,float size,int seed,string material)
        {
            V t=Unit(V.Cross(normal,Abs(normal.Y)>.93f?Z:Y),X); // First tangent.
            V f=Unit(V.Cross(normal,t),Z); // Second tangent.
            float angle=Turn*H(seed,1330); // Plan rotation, radians.
            V a=(t*Cos(angle)+f*Sin(angle))*(size*.5f); // Long half-axis, m.
            V b=(f*Cos(angle)-t*Sin(angle))*
                (size*(.29f+.15f*H(seed,1331))); // Short half-axis, m.
            float rise=size*(.19f+.21f*H(seed,1332)); // Exposed height, m.
            V top=contact+normal*rise+a*(.23f*R(seed,1333)); // Broken top, m.
            V bottom=contact-normal*Max(.22f,size*.38f); // Buried point, m.
            V l=contact-a,r=contact+a; // Long-axis ends, m.
            V q=contact-b+a*.12f,w=contact+b-a*.17f; // Short-axis ends, m.
            V centre=(top+bottom+l+r+q+w)/6; // Interior reference point, m.
            Tri(material,top,l,q,(top+l+q)/3-centre);
            Tri(material,top,q,r,(top+q+r)/3-centre);
            Tri(material,top,r,w,(top+r+w)/3-centre);
            Tri(material,top,w,l,(top+w+l)/3-centre);
            Tri(material,bottom,q,l,(bottom+q+l)/3-centre);
            Tri(material,bottom,r,q,(bottom+r+q)/3-centre);
            Tri(material,bottom,w,r,(bottom+w+r)/3-centre);
            Tri(material,bottom,l,w,(bottom+l+w)/3-centre);
        }


        // Add a water-facing shutter and a sheltered service canopy to the north roof.
        void ShedDetails()
        {
            V foot=P(187,337.1f)+Y*Yard; // East gable door foot, m.
            Solid(Zinc,foot+X*.073f+Y*2.5f,Z*3,Y*2.5f,X*.079f);
            for(int i=0;i<2;i++) // i is a shutter jamb.
            {
                float sign=i==0?-1:1; // Jamb side sign.
                V p=foot+Z*(sign*3.067f)+X*.149f; // Jamb root, m.
                Beam(Rust,p,p+Y*5.17f,.132f,.149f);
            }
            for(int i=0;i<9;i++) // i is a shutter seam.
            {
                V p=foot+Y*(.42f+i*.523f)+X*.163f; // Seam centre, m.
                Solid(Steel,p,Z*2.97f,Y*.021f,X*.019f);
            }
            Solid(Steel,foot+Y*5.16f+X*.149f,Z*3.24f,Y*.139f,X*.183f);
            Solid(Rubber,foot+Y*.071f+X*.149f,Z*3,Y*.071f,X*.046f);
            DoorLight(foot+Z*3.71f+Y*4.46f,Z,X);
            WeatherWall(P(187,338)+Y*Yard,Z,X,11.6f,9,1430);

            for(int i=0;i<17;i++) // i is a lower corrosion streak.
            {
                float n=327.1f+21.8f*H(i,1431); // Streak northing, m.
                if(Abs(n-337.1f)<3.38f)continue;
                float h=.23f+1.17f*H(i,1432); // Streak height, m.
                float w=.033f+.119f*H(i,1433); // Streak half-width, m.
                V q=P(187.014f,n)+Y*(Yard+.19f); // Corroded panel foot, m.
                Tetra(Rust,q-Z*w,q+Z*w,q-X*.021f,q+Y*h+Z*(.13f*R(i,1434)));
            }

            V rear=P(182.45f,344.6f)+Y*(Yard+10.12f); // High canopy edge, m.
            V front=P(182.45f,349.68f)+Y*(Yard+9.44f); // Low canopy edge, m.
            V normal=Unit(Y+Z*.134f,Y); // Single-pitch roof unit normal.
            Solid(Blue,(rear+front)*.5f,X*3.91f,(front-rear)*.5f,normal*.091f);
            Solid(Crust,(rear+front)*.5f+normal*.121f-X*.24f,
                  X*3.36f,(front-rear)*.437f,normal*.039f);
            for(int i=0;i<3;i++) // i is a canopy support.
            {
                float e=179.03f+i*3.39f; // Support easting, m.
                V root=P(e,349.47f)+Y*(Yard+8.89f); // Embedded support root, m.
                Beam(Rust,root,root+Y*.59f,.113f,.121f);
            }
            Beam(Steel,front-X*3.91f,front+X*3.91f,.127f,.156f);
        }

        const float LipCell=45; // Lip search cell width, m.

        const int LipWidth=34; // Lip search grid width, cells.

        const int LipHeight=37; // Lip search grid height, cells.


        readonly List<V>[] lipGrid=new List<V>[LipWidth*LipHeight]; // Spatially indexed lips, world m.


        readonly List<StoneSite> grassSites=new List<StoneSite>(); // Sheltered bank grass contacts.


        sealed class CoastReach
        {
            internal int Segment; // Shoreline segment index.
            internal int Count; // Alongshore interval count.
            internal float Length; // Shoreline length, m.
            internal bool Mountain; // Mountain coast flag.
            internal bool Cape; // Headland sampling flag.
            internal bool Yard; // Developed shore flag.
            internal V[] Edge; // Waterline positions, m.
            internal V[] Inner; // Collar guide positions, m.
            internal Node[][] Columns; // Ordered bank profiles.
            internal Node[] Lip; // Shared bank lip samples.
            internal CapeSample[] Forms; // Local buttress measurements.
            internal float[] Gaps; // Open beach fractions.
            internal float[] Harbor; // Developed ground fractions.
        }



        // p is a world position, m. Return the spatial lip cell index.
        static int LipBin(V p)
        {
            V en=WhiteShelf.EN(p); // Chart coordinates, m.
            int x=Smaller(LipWidth-1,Bigger(0,(int)Floor(en.X/LipCell)+1)); // East cell index.
            int z=Smaller(LipHeight-1,Bigger(0,(int)Floor(en.Z/LipCell)+1)); // North cell index.
            return z*LipWidth+x;
        }


        // p is a completed shoreline lip position, world m.
        void RegisterLip(V p)
        {
            int cell=LipBin(p); // Spatial cell index.
            if(lipGrid[cell]==null)lipGrid[cell]=new List<V>();
            lipGrid[cell].Add(p);
        }


        // p is a horizontal world position, m. common is the common land surface, m.
        // The upper envelope takes precedence wherever the two bounds conflict.
        float LimitSnow(V p,float common)
        {
            int cell=LipBin(p); // Central search cell index.
            int x=cell%LipWidth,z=cell/LipWidth; // Central grid coordinates, cells.
            float upper=float.MaxValue; // Lowest admissible upper bound, m.
            float lower=-float.MaxValue; // Highest admissible lower bound, m.
            float nearest=float.MaxValue; // Nearest outer sample distance squared, square m.

            for(int j=Bigger(0,z-1);j<=Smaller(LipHeight-1,z+1);j++) // j is a search row.
            for(int i=Bigger(0,x-1);i<=Smaller(LipWidth-1,x+1);i++) // i is a search column.
            {
                List<V> samples=lipGrid[j*LipWidth+i]; // Nearby lip positions, m.
                if(samples==null)continue;
                for(int k=0;k<samples.Count;k++) // k is a lip sample index.
                {
                    V lip=samples[k]; // Candidate lip, m.
                    float dx=p.X-lip.X,dz=p.Z-lip.Z; // Horizontal offsets, m.
                    float squared=dx*dx+dz*dz; // Horizontal separation squared, square m.
                    nearest=Min(nearest,squared);
                    if(squared>2025)continue;
                    float distance=Sqrt(squared); // Horizontal separation, m.
                    upper=Min(upper,lip.Y+.80f*distance);
                    lower=Max(lower,lip.Y-.55f*distance);
                }
            }
            if(upper==float.MaxValue)return common;
            float bounded=lower>upper?upper:Max(lower,Min(upper,common)); // Fold-free elevation near the lip, m.
            return Mix(bounded,common,Ease(p.X>525 && p.Z>704?23:9,45,Sqrt(nearest)));
        }


        // p is a shore anchor, m. Return the common bank angle, radians.
        static float BankAngle(V p)
        {
            float broad=F(p,33,1500); // Broad bank inclination field.
            float local=F(p,17,1501); // Secondary slope variation.
            float degrees=56+7.3f*broad+3.9f*local; // Local bank angle, degrees.
            return Max(50,Min(62,degrees))*PI/180;
        }


        // p is a shore position, m. Return the shallow drainage fraction.
        static float BankGully(V p)
        {
            float channel=F(p,12.7f,1502)+.23f*F(p,6.8f,1503); // Local drainage field.
            float mask=Ease(-.63f,.27f,F(p,29,1504)); // Drainage activity fraction.
            return (1-Ease(.047f,.31f,Abs(channel)))*(.49f+.51f*mask);
        }

        // survey receives a snow bank. edge and guide are plan positions, m.
        // north identifies the mountain. form is the cape sample.
        // breach and harbor are shoreline influence fractions.
        static Node[] SnowBank(Survey survey,V edge,V guide,bool north,
                               CapeSample form,float breach,float harbor)
        {
            V inward=Unit(guide-edge,-X); // Inland unit direction.
            float run=V.Distance(edge,guide); // Available profile depth, m.
            float crest=BluffHeight(edge,north,form,breach,harbor); // Retained lip elevation, m.
            float open=Max(breach,harbor); // Open beach fraction.
            float gully=.3f*BankGully(edge); // Drainage influence.
            float angle=BankAngle(edge); // Main inclination, radians.
            float apron=Apron(edge); // Foot rubble influence.
            float toe=1.09f+2.61f*apron+.29f*F(edge,11,1505); // Foot width, m.
            float footY=Min(crest*.21f,.34f+.34f*apron); // Foot elevation, m.
            float depth=toe+(crest-footY)/Tan(angle)+1.37f*gully; // Desired bank run, m.
            float room=run*.857f; // Available bank setback, m.
            float maximum=Min(room,Max(14,2.31f+crest*1.13f)); // Extended bank setback, m.
            float end=Max(1.18f,Min(maximum,depth)); // Natural lip setback, m.
            end=Mix(end,Min(run*.63f,9.4f),open);
            toe=Min(toe,end*.39f);

            V chart=WhiteShelf.EN(edge); // Shore coordinates, m.
            bool southern=!north && chart.Z<210; // Shaded coast flag.
            int count=harbor>.95f?2:southern?4:BluffRows; // Profile interval count.
            Node[] row=new Node[count+1]; // Cross-shore bank samples.

            for(int j=0;j<=count;j++) // j is a bank sample index.
            {
                float t=(float)j/count; // Full profile fraction.
                float u=Sat((float)(j-1)/Max(1,count-1)); // Main bank fraction.
                float d=j==0?0:j==1?toe:Mix(toe,end,u); // Natural setback, m.
                d=Mix(d,end*t,open);
                V plan=edge+inward*d; // Ground plan position, m.
                float slope=Mix(footY,crest,u); // Unbroken bank elevation, m.
                float shoulder=Sin(PI*u); // Endpoint protection fraction.
                float fold=.14f*F(plan,8.1f,1506); // Shallow weathering, m.
                float hollow=gully*Min(1.31f,crest*.14f); // Drainage excavation, m.
                float height=j==0?0:j==1?footY:
                             slope+shoulder*(fold-hollow-.18f*Sin(2*PI*u)); // Natural bank elevation, m.
                height=Mix(height,crest*t,open);
                if(harbor>0)height=Mix(height,Grade(plan)*Ease(0,.39f,t),harbor);
                if(j==0)height=0;
                if(j==count && harbor<=0)height=crest;
                height=Max(0,Min(crest+.08f,height));

                float foot=1-Ease(.69f,Max(2.3f,toe+1.36f),d); // Continuous foot fraction.
                float exposure=F(plan,8.9f,1508)+.37f*F(plan,4.3f,1509); // Broken mineral field.
                Node node=WallNode(survey,plan+Y*height,north,t,1-open,
                    apron*foot,breach,0,foot,crest-height,d,0,0,false,j==count); // Bank vertex.
                node.Exposure=exposure;
                node.Drain=-gully*3.1f;
                row[j]=node;
            }
            return row;
        }


        // edge is a shore anchor, m. Return the tower's crest there, m: the mean over 12 m, so that no single block stands up from it.
        static float TowerCrest(V edge)
        {
            float sum=0; // Heights added up, m.
            for(int i=-3;i<=3;i++)sum+=CapeForm(edge+X*(2*i)).Height; // i is a sample, 2 m apart.
            return sum/7;
        }


        // p is an apron plan position, m. form holds the source cone.
        // depth and extent are inland distances, m. endY is terminal elevation, m.
        static float ApronHeight(V p,CapeSample form,float depth,float extent,float endY)
        {
            float t=Sat(depth/Max(.1f,extent)); // Apron traversal fraction.
            float cone=Max(0,ConeHeight(p,form)); // Conical gravel elevation, m.
            float carrier=endY*t; // Continuous connecting slope, m.
            float support=Sin(PI*t); // Protected endpoint weight.
            float rough=.19f*F(p,4.7f,1513)+.093f*F(p,2.3f,1514); // Gravel irregularity, m.
            float target=Mix(carrier,cone,.37f*support); // Rockfall slope, m.
            return Max(0,Min(endY,target+rough*support));
        }


        // survey receives an intertower slope. edge and guide are plan positions, m.
        // form identifies the local cone. cape is the headland fraction.
        static Node[] OpenCone(Survey survey,V edge,V guide,CapeSample form,float cape)
        {
            V inward=Unit(guide-edge,Z); // Inland unit direction.
            float run=V.Distance(edge,guide); // Available terrain depth, m.
            float end=Min(run*.81f,Max(19,form.Height/.68f)); // Apron length, m.
            V lip=edge+inward*end; // Apron terminal plan position, m.
            float a,b; // Common mountain coordinates, m.
            SnowAxes(lip,true,out a,out b);
            float drain=Channels(lip,a,b); // Drainage relief, m.
            float drift=Drift(lip,a,b); // Snow relief, m.
            float high=Mountain(lip,drain,drift); // Mountain elevation, m.
            float common=CapeSnow(lip,high,drain,drift); // Common snow apron, m.
            float top=Max(.56f,Min(common,end*.749f)); // Attainable apron height, m.
            int count=Bigger(4,(int)Ceiling(end/1.61f)); // Nearly isotropic apron intervals.
            Node[] row=new Node[count+1]; // Apron section vertices.
            for(int j=0;j<=count;j++) // j is an apron station.
            {
                float t=(float)j/count; // Apron fraction.
                float d=end*t; // Inland distance, m.
                V p=edge+inward*d; // Ground plan position, m.
                float h=j==0?0:j==count?top:ApronHeight(p,form,d,end,top); // Surface elevation, m.
                Node node=WallNode(survey,p+Y*h,true,t,0,1,0,cape,
                    1-Ease(.31f,.86f,t),top-h,0,form.Block,0,false,j==count); // Talus vertex.
                node.Exposure=FanField(node.Point);
                row[j]=node;
            }
            return row;
        }

        // survey receives a fractured buttress. edge and guide are plan positions, m.
        // form is the local block. face is the actual inward horizontal normal.
        // pitch is station separation, m. cape is the headland fraction.
        static Node[] TowerProfile(Survey survey,V edge,V guide,CapeSample form,
                                   V face,float pitch,float cape)
        {
            V inward=Unit(guide-edge,Z); // Inward unit direction.
            float run=V.Distance(edge,guide); // Available profile depth, m.
            int mass=TowerMass(form); // Shared tectonic mass index.
            float rock=Ease(.065f,.87f,form.Rock); // Exposed rock fraction.
            float fill=1-rock; // Buried flank fraction.
            float crest=TowerCrest(edge); // Summit elevation, m.
            float gapEnd=Min(run*.81f,Max(19,form.Height/.68f)); // Adjacent cone depth, m.
            float baseDepth=Max(3.3f,Min(run*.693f,form.Depth)); // Unfractured toe depth, m.
            float toe=Mix(gapEnd*.67f,baseDepth,rock); // Principal foot setback, m.
            float end=Mix(gapEnd,Min(run*.836f,baseDepth+5.1f+.073f*crest),rock); // Crown setback, m.
            end=Max(toe+.39f,end);

            float tongueField=F(edge,13.7f,1822)+.43f*F(edge,6.7f,1823); // Rockfall tongue field.
            float tongue=Ease(-.41f,.73f,tongueField); // Tongue influence.
            float tongueRise=(1.37f+5.43f*tongue)*rock; // Apron rise against cliff, m.
            toe=Max(2.1f,toe-(.43f+1.41f*tongue)*rock);
            V toePoint=edge+inward*toe; // Nominal toe plan position, m.
            float cone=Max(.91f,ConeHeight(toePoint,form)); // Local conical surface, m.
            float baseY=Min(crest*.61f,Max(1.13f+.51f*F(edge,13,1520),cone)+tongueRise); // Rock foot, m.
            float gapY=Min(.733f*gapEnd,form.Height); // Connecting snow elevation, m.
            baseY=Mix(gapY*.67f,baseY,rock);
            crest=Mix(gapY,crest,rock);
            float room=Max(.51f,crest-baseY); // Exposed cliff height, m.

            float actualToe=Max(1.41f,Min(run*.789f,toe)); // Toe depth, m.
            int apronRows=Bigger(3,(int)Ceiling(actualToe/1.61f)); // Cone intervals.
            var column=new List<Node>(apronRows+WallRows+2); // Completed geological profile.

            for(int j=0;j<=apronRows;j++) // j is a cone station.
            {
                float t=(float)j/apronRows; // Apron fraction.
                float d=actualToe*t; // Inland setback, m.
                V p=edge+inward*d; // Apron plan point, m.
                float y=j==0?0:j==apronRows?baseY:
                        ApronHeight(p,form,d,actualToe,baseY); // Ground elevation, m.
                Node node=WallNode(survey,p+Y*y,true,y/Max(1,crest),rock,1,
                    0,cape,1,crest-y,d,mass,j==apronRows?1:0,false,false); // Apron sample.
                node.Exposure=FanField(node.Point);
                column.Add(node);
            }

            // A plain wall: the scans in front of it bring the ledges, joints and broken edges.
            for(int j=1;j<=WallRows;j++) // j is a wall row.
            {
                float level=(float)j/WallRows; // Fraction of the wall's height.
                float y=Mix(baseY,crest,level); // Height, m.
                float rough=.9f*F(edge+Y*y+Z*(y*.7f),9,1840)*rock*Sin(PI*level); // Gentle relief, m.
                float setback=Max(1.11f,Min(run*.873f,Mix(toe,end,level)+rough)); // Distance inland, m.
                column.Add(WallNode(survey,edge+inward*setback+Y*y,true,y/Max(1,crest),rock,
                    fill,0,cape,0,crest-y,rough,mass,0,false,j==WallRows));
            }

            Node crown=column[column.Count-1]; // Actual crown boundary.
            crown.Inland=0;
            crown.Level=1;
            crown.Drop=0;
            return column.ToArray();
        }




        // survey receives all shoreline profiles before any inland height is evaluated.
        // path and guide contain matched chart positions, m.
        CoastReach[] CoastProfiles(Survey survey,List<V> path,V[] guide)
        {
            CoastReach[] reaches=new CoastReach[path.Count-1]; // Ordered mainland reaches.
            Node[] shared=null; // Shared corner section.
            for(int k=0;k<reaches.Length;k++) // k is a mainland shoreline segment.
            {
                bool mountain=k>=13; // Mountain shore flag.
                bool cape=k>=18; // Headland sampling flag.
                bool yard=k>=7 && k<=9; // Developed frontage flag.
                float length=V.Distance(path[k],path[k+1]); // Reach length, m.
                float pitch=yard?8.7f:cape?1.9f:k<=6?3.87f:2.11f; // Alongshore pitch, m.
                int count=Bigger(3,(int)Ceiling(length/pitch)); // Profile interval count.
                CoastReach reach=new CoastReach{
                    Segment=k,Count=count,Length=length,Mountain=mountain,Cape=cape,Yard=yard,
                    Edge=new V[count+1],Inner=new V[count+1],Columns=new Node[count+1][],
                    Lip=new Node[count+1],Forms=new CapeSample[count+1],
                    Gaps=new float[count+1],Harbor=new float[count+1]
                }; // Segment sampling data.
                V[] nominal=new V[count+1]; // Nominal toe positions, m.

                for(int i=0;i<=count;i++) // i is an alongshore station.
                {
                    float q=(float)i/count; // Alongshore fraction.
                    V edge=V.Lerp(path[k],path[k+1],q); // Waterline position, m.
                    V inner=V.Lerp(guide[k],guide[k+1],q); // Collar boundary, m.
                    reach.Edge[i]=edge;
                    reach.Inner[i]=inner;
                    if(cape || k==17)reach.Forms[i]=CapeForm(edge);
                    reach.Gaps[i]=Opening(edge);
                    reach.Harbor[i]=Harbour(edge);
                    nominal[i]=edge+Unit(inner-edge,-X)*reach.Forms[i].Depth;
                }

                for(int i=0;i<=count;i++) // i is an ordered geological profile.
                {
                    V edge=reach.Edge[i],inner=reach.Inner[i]; // Profile endpoints, m.
                    int lo=Bigger(0,i-1),hi=Smaller(count,i+1); // Neighboring profile indices.
                    V tangent=Unit(nominal[hi]-nominal[lo],X); // Main cliff tangent.
                    V face=Unit(V.Cross(tangent,Y),Unit(inner-edge,-X)); // Inward face normal.
                    if(V.Dot(face,inner-edge)<0)face=-face;
                    Node[] column=i==0 && shared!=null?shared:
                        WallProfile(survey,edge,inner,mountain,reach.Forms[i],
                                    face,length/count,reach.Gaps[i],reach.Harbor[i]); // Profile samples.
                    reach.Columns[i]=column;
                    reach.Lip[i]=column[column.Length-1];
                    if((i&1)==0 || i==count)RegisterLip(reach.Lip[i].Point);
                    if(i>0 || k==0)shore.Add(column[0].Point);
                    if(i>0)survey.CliffStrip(reach.Columns[i-1],column);
                }

                if(k==0)
                    foreach(Node point in reach.Columns[0])first.Add(point.Point); // point is a terminal vertex.
                if(k==reaches.Length-1)
                    foreach(Node point in reach.Columns[count])last.Add(point.Point); // point is a terminal vertex.
                shared=reach.Columns[count];
                reaches[k]=reach;

            }
            return reaches;
        }




        // p is a ground contact, m. axis and cross are horizontal unit directions.
        // h is requested height, m. spread is the tuft half-width, m.
        // seed identifies the individual straw-colored grass fan.
        void StrawTuft(V p,V axis,V cross,float h,float spread,int seed)
        {
            V chart=WhiteShelf.EN(p); // Chart coordinates, m.
            bool spit=chart.X>507 && chart.X<716 && chart.Z>599 && chart.Z<1165; // Spit flag.
            if(spit)
            {
                p+=axis*(.81f*R(seed,1885))+cross*(.73f*R(seed,1886));
                p.Y=HeightAt(Flat(p))-.043f;
            }
            float height=spit?.31f+.29f*H(seed,1887):Max(.3f,Min(.7f,h)); // Finished height, m.
            float width=Min(.83f,Max(.31f,spread)); // Fan half-width, m.
            int count=5+(int)(5*H(seed,1888)); // Blade count.
            float angle=.53f*R(seed,1889); // Fan rotation, radians.
            V along=axis*Cos(angle)+cross*Sin(angle); // Rotated fan direction.
            V side=cross*Cos(angle)-axis*Sin(angle); // Rotated cross direction.
            for(int j=0;j<count;j++) // j is a narrow blade bundle.
            {
                float u=2*(j+.19f*R(seed,j+1890))/Max(1,count-1)-1; // Relative fan coordinate.
                V root=p+along*(u*width*.31f)+side*(.091f*R(seed,j+1900)); // Blade root, m.
                float rise=height*(.67f+.33f*H(seed,j+1910)); // Blade rise, m.
                float reach=width*(.63f+.39f*H(seed,j+1920)); // Lateral blade reach, m.
                V tip=root+along*(u*reach)-X*(.13f+.19f*H(seed,j+1930))+
                      side*(.19f*R(seed,j+1940))+Y*rise; // Bent straw tip, m.
                float blade=.017f+.023f*H(seed,j+1950); // Blade half-width, m.
                V broad=Unit(along+side*(.71f*R(seed,j+1960)),along); // Blade width direction.
                V narrow=Unit(V.Cross(Y,broad),side); // Blade section depth direction.
                Tetra(Grass,root-broad*blade,root+broad*blade,
                      root+narrow*(blade*.63f)-Y*.031f,tip);
            }
        }

        // budget is the bank grass allocation, triangles.
        void BankGrass(int budget)
        {
            int total=grassSites.Count; // Eligible bank triangle count.
            if(total==0)return;
            int stop=triangles+budget; // Allocation endpoint, triangles.
            int placed=0; // Completed grass tuft count.
            for(int i=0;i<2300 && placed<500 && triangles+36<=stop;i++) // i is a grass group candidate.
            {
                int seed=391000+i; // Grass group seed.
                int index=Smaller(total-1,(int)(H(seed,1970)*total)); // Selected bank contact.
                StoneSite site=grassSites[index]; // Supporting triangle.
                V root=StoneContact(site,seed); // Group centre, m.
                V chart=WhiteShelf.EN(root); // Chart coordinates, m.
                if(chart.Z<215 || H(seed,1971)>site.Weight)continue;
                V axis=Unit(V.Cross(Y,site.Normal),Z); // Approximate contour direction.
                V cross=V.Cross(Y,axis); // Cross-contour unit direction.
                int count=4+(int)(6*H(seed,1972)); // Tufts in the patch.
                float length=.71f+2.19f*H(seed,1973); // Patch half-length, m.
                for(int j=0;j<count && placed<500 && triangles+36<=stop;j++) // j is a tuft.
                {
                    int id=seed*13+j; // Individual tuft seed.
                    V p=Flat(root)+axis*(length*R(id,1974))+
                        cross*(.81f*R(id,1975)); // Plan contact, m.
                    float height=HeightAt(p); // Actual terrain elevation, m.
                    if(height<1.01f || Abs(height-root.Y)>2.17f)continue;
                    p.Y=height-.049f;
                    StrawTuft(p,axis,cross,.31f+.39f*H(id,1976),
                              .37f+.41f*H(id,1977),id);
                    placed++;
                }
            }
        }


        // coast is the spit polygon, m. corner and other are adjacent vertex indices.
        // distance is measured from the corner along the selected edge, m.
        static V RoundedBeachCorner(V[] coast,int corner,int other,float distance)
        {
            V root=coast[corner]; // Charted tip corner, m.
            V a=Unit(coast[(corner+9)%10]-root,X); // Incoming edge direction from corner.
            V b=Unit(coast[(corner+1)%10]-root,Z); // Outgoing edge direction from corner.
            V direction=Unit(coast[other]-root,X); // Current ray direction.
            V bisector=Unit(a+b,X); // Interior corner bisector.
            float cosine=Max(-.999f,Min(.999f,V.Dot(a,b))); // Interior angle cosine.
            float half=.5f*Acos(cosine); // Half corner angle, radians.
            float radius=corner==4?8.3f:9.1f; // Fillet radius, m.
            float centre=radius/Max(.1f,Sin(half)); // Arc centre distance, m.
            float tangent=radius/Max(.1f,Tan(half)); // Tangency distance, m.
            float correction=Max(0,centre-radius-2.19f); // Seaward arc adjustment, m.
            float fade=1-Ease(tangent,tangent+15,distance); // Smoothing influence fraction.
            if(distance>=tangent)
                return root+direction*distance-bisector*(correction*fade);

            V focus=root+bisector*centre; // Nominal arc centre, m.
            V start=-bisector; // Mid-arc radial direction.
            V end=Unit(root+direction*tangent-focus,start); // Tangency radial direction.
            float angle=Acos(Max(-1,Min(1,V.Dot(start,end)))); // Half arc sweep, radians.
            float fraction=Sat(distance/Max(.1f,tangent)); // Arc traversal fraction.
            V perpendicular=Unit(end-start*V.Dot(start,end),direction); // Arc tangent basis.
            V radial=start*Cos(angle*fraction)+perpendicular*Sin(angle*fraction); // Unit radius.
            return focus+radial*radius-bisector*correction;
        }


        // budget is the remaining fine gravel allocation, triangles.
        void FineApron(int budget)
        {
            int total=fanSites.Count; // Available gravel contacts.
            if(total==0)return;
            int stop=triangles+budget; // Allocation endpoint, triangles.
            for(int i=0;i<budget/2 && triangles+8<=stop;i++) // i is a small stone candidate.
            {
                int seed=348000+i; // Individual seed.
                int index=Smaller(total-1,(int)(H(seed,1710)*total)); // Receiving triangle index.
                StoneSite site=fanSites[index]; // Talus contact.
                if(H(seed,1711)>.21f+.73f*site.Weight)continue;
                V p=StoneContact(site,seed); // Ground intersection, m.
                float size=.19f+.57f*H(seed,1712); // Stone width, m.
                string finish=p.Y<.51f?Wet:Rock; // Surface finish.
                AngularCobble(p,site.Normal,size,seed,finish);
            }
        }





        // form is a geological block sample. Return the shared tectonic mass identifier.
        static int TowerMass(CapeSample form)
        {
            int cell=form.Block-3200-form.Tower*101; // Local upright block index.
            int cycle=(int)Floor(cell/5f); // Parent fracture cycle.
            int slot=cell-cycle*5; // Block index within cycle.
            return 11000+form.Tower*137+cycle*2+(slot>=3?1:0);
        }





        // reaches are completed shore profiles. Rebuild cape lip bounds from local means.
        void PrepareLips(CoastReach[] reaches)
        {
            Array.Clear(lipGrid,0,lipGrid.Length);
            for(int k=0;k<reaches.Length;k++) // k is a shoreline reach.
            {
                CoastReach reach=reaches[k]; // Completed profile segment.
                float pitch=reach.Length/reach.Count; // Shore interval length, m.
                int radius=Bigger(1,(int)Ceiling(14/pitch)); // Half averaging window, stations.

                for(int i=0;i<=reach.Count;i++) // i is a lip sample.
                {
                    if((i&1)!=0 && i!=reach.Count)continue;
                    V p=reach.Lip[i].Point; // Actual lip position, m.
                    if(reach.Lip[i].Kind==1)
                    {
                        float sum=0,weight=0; // Weighted elevation sum, m, and accumulated weight.
                        for(int j=i-radius;j<=i+radius;j++) // j is a neighboring sample index.
                        {
                            CoastReach other=reach; // Supporting neighboring reach.
                            int index=j; // Matched local sample index.
                            if(j<0 && k>0)
                            {
                                other=reaches[k-1];
                                index=other.Count+j;
                            }
                            else if(j>reach.Count && k+1<reaches.Length)
                            {
                                other=reaches[k+1];
                                index=j-reach.Count;
                            }
                            if(index<0 || index>other.Count)continue;
                            float d=V.Distance(reach.Edge[i],other.Edge[index]); // Shore separation, m.
                            if(d>14.5f)continue;
                            float w=1-.8f*Ease(0,14.5f,d); // Averaging weight.
                            sum+=other.Lip[index].Point.Y*w;
                            weight+=w;
                        }
                        if(weight>.01f)p.Y=sum/weight;
                    }
                    RegisterLip(p);
                }
            }
        }


        // node is a shared bank vertex with its completed smooth normal.
        // Negative coordinates progress through wet shingle, gravel and buried rock.
        static float BankField(Node node)
        {
            V p=node.Point; // Surface position, m.
            float wash=.43f+.14f*F(p,8.1f,1852)+.081f*F(p,3.7f,1853); // Wet limit, m.
            float tide=-2+(p.Y-wash)/.49f; // Wet contour coordinate.
            float mineral=.64f*F(p,8.7f,1854)+.37f*F(p,4.13f,1855); // Mineral grouping.
            float slope=Ease(.81f,.49f,node.Normal.Y); // Steep bank exposure fraction.
            float snow=.71f-1.03f*slope-.71f*mineral; // Broken snow coordinate.
            float field; // Composite material coordinate.

            if(node.Cape>.49f)
            {
                float patch=.71f*F(p,5.21f,1570)+.37f*F(p,2.83f,1571); // Cone gravel field.
                float height=.31f*Ease(1,28,p.Y)+1.3f*Ease(2.5f,6,p.Y); // Upper snow deposition: bare gravel only near the beach.
                field=Max(-1.81f,-.93f+patch+height);
                if(node.Inland>=0)field=Max(field,.31f);
            }
            else
            {
                float width=2.27f+1.17f*F(p,15,1856)+.61f*F(p,6.3f,1857); // Wandering gravel width, m.
                float d=Max(0,node.Relief); // Distance from shoreline, m.
                float gravel=-1+(d-width)/1.17f; // Gravel boundary coordinate.
                field=Max(-1.83f,Min(gravel,snow));
                if(node.Inland>=0)field=Max(.21f,snow);
            }
            return Max(-3.29f,Min(tide,field));
        }


        // a,b,c are shared bank or cone samples.
        // Every crossing is interpolated from a common scalar on the original vertices.
        void BankSkin(Node a,Node b,Node c)
        {
            Mark[] source=clipA,dest=clipB; // Alternating clipping buffers.
            source[0]=new Mark{Point=a.Point,Normal=a.Normal,Cover=a.Ledge};
            source[1]=new Mark{Point=b.Point,Normal=b.Normal,Cover=b.Ledge};
            source[2]=new Mark{Point=c.Point,Normal=c.Normal,Cover=c.Ledge};
            float low=Min(a.Ledge,Min(b.Ledge,c.Ledge)); // Lowest bank coordinate.
            float high=Max(a.Ledge,Max(b.Ledge,c.Ledge)); // Highest bank coordinate.
            int count=3; // Current polygon vertex count.

            for(int j=0;j<3 && count>=3;j++) // j is a shoreline contour index.
            {
                float level=j-2; // Current material boundary.
                if(low>level)continue;
                string finish=j==0?Wet:j==1?Gravel:Scree; // Lower surface finish.
                if(high<=level)
                {
                    FanSkin(finish,source,count);
                    return;
                }
                int lower; // Lower polygon vertex count.
                int upper=Split(source,count,dest,clipC,level,out lower); // Remaining polygon vertex count.
                FanSkin(finish,clipC,lower);
                (source,dest)=(dest,source);
                count=upper;
                low=level;
            }
            FanSkin(Snow,source,count);
        }


        // a,b,c are shared shoreline samples. Return the continuous bank skin flag.
        static bool BankFace(Node a,Node b,Node c)
        {
            float cape=(a.Cape+b.Cape+c.Cape)/3; // Headland influence.
            float cone=(a.Cut+b.Cut+c.Cut)/3; // Rockfall influence.
            return cape<.5f || cone>.87f;
        }



    }
}
