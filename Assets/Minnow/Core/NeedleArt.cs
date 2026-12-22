using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Needle Sound. World dimensions are metres, with Y pointing up.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.

        const string Rock="Basalt";        // Fresh basalt material key.
        const string Ash="Dolerite";       // Weathered basalt material key.
        const string Tide="Brine";         // Wet rock material key.
        const string Birds="Rookery";      // Stained nesting rock material key.
        const string Grass="Turf";         // Maritime grass material key.
        const string Lip="Heather";        // Dry turf material key.
        const string Chalk="Chalk";        // Bird deposit material key.
        const string Red="Oxide";          // Red siding material key.
        const string Roof="Zinc";          // Roofing material key.
        const string Wood="Oak";           // Timber material key.
        const string Pile="Creosote";      // Treated timber material key.
        const string White="Limewash";     // Painted masonry material key.
        const string Steel="Iron";         // Weathered metal material key.
        const string Pane="Glass";         // Unlit glass material key.
        const string Rubber="Rubber";      // Fender material key.
        const string Gear="Marine";        // Fishing equipment material key.
        const string Orange="Buoy";        // Float material key.
        const string Rope="Hemp";          // Rope material key.
        const string Brown="Tuff";         // Olive brown volcanic rock material key.
        const string Rust="Scoria";        // Iron-bearing tuff material key.
        const string Salt="Shell";         // Encrusted rock material key.
        const string Green="GreenRoof";    // Green roofing material key.
        const string Tile="RedRoof";       // Red roofing material key.
        const string Joint="Joint";        // Recessed fracture material key.
        const string Old="OldOxide";       // Faded siding material key.
        const string Breccia="Breccia";    // Mixed volcanic rock material key.
        const string Ochre="Ochre";        // Transitional rock material key.
        const string Moss="LedgeMoss";     // Damp moss material key.
        const string Ravine="Ravine";      // Shaded tuff material key.
        const string Fern="WetTurf";       // Damp grass material key.
        const string Feather="Gannet";     // Pale plumage material key.
        const string Wing="FlightFeather"; // Dark primary feather material key.

        public static readonly string[] Surfaces={
            Rock,Ash,Tide,Birds,Grass,Lip,Red,Roof,Wood,Pile,White,Steel,
            Pane,Rubber,Gear,Orange,Rope,Chalk,Brown,Rust,Salt,Green,Tile,
            Joint,Old,Breccia,Ochre,Moss,Ravine,Fern,Feather,Wing
        }; // Non-emissive material keys in texture generation order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.

        const float Turn=2*PI;     // Full revolution, radians.
        const float Deck=.6f;      // Pier deck elevation, m.
        const float LightE=99;     // Lighthouse easting, chart m.
        const float LightN=299;    // Lighthouse northing, chart m.
        const float Plinth=11.35f; // Lighthouse footing elevation, m.
        const float Cell=136;      // Horizontal mesh bucket width, m.
        const float Bed=-6.2f;     // Submerged termination, m.
        const float Shoulder=38;   // Near-shore profile length, m.
        const float Reach=308;     // Mainland profile coordinate limit, m.
        const int FaceRows=15;     // Number of cliff profile intervals.
        const int Target=382000;   // Planned complete triangle count.
        const int Limit=399600;    // Maximum allocated triangle count.
        const int BirdLimit=400;   // Maximum individual birds.
        const int StackLimit=6990; // Triangle allowance per needle.

        static readonly V Summit=P(1115,580); // Island interior reference, m.

        public sealed class Piece
        {
            public string Surface;                 // Material key.
            public List<V> Points=new List<V>();   // Triangle positions, world m.
            public List<V> Normals=new List<V>();  // Unit shading normals.
            public List<UV> Uv=new List<UV>();     // Texture coordinates, repeats.
            internal V Low,High;                   // World bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Spatial mesh streams.

        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>(); // Active material and cell buckets.

        readonly List<Front> fronts=new List<Front>(); // Column backing intervals.
        readonly List<Foot> feet=new List<Foot>(); // Heap placement sites.

        int triangles; // Completed triangle count.
        int birdCount; // Completed individual bird count.
        int chips; // Subdivided ordinary rock triangle count.
        int fractures; // Subdivided exposed cliff triangle count.
        bool dome; // Island upland texture flag.

        // e,n are chart coordinates, m.
        static V P(float e,float n)=>ChartedWater.P(e,n);

        // x is a scalar, returned as a bounded fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b share units. t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x share units. Result is a smooth fraction.
        static float Ease(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Interval fraction.
            return t*t*(3-2*t);
        }

        // x is a phase, cycles.
        static float Frac(float x)=>x-Floor(x);

        // a,b are integer sample indices.
        static float H(int a,int b)
        {
            unchecked
            {
                uint value=(uint)a*0x9e3779b1u+(uint)b*0x85ebca77u+
                           0x68bc21ebu; // Deterministic seed bits.
                value^=value>>16;
                value*=0x7feb352du;
                value^=value>>15;
                value*=0x846ca68bu;
                value^=value>>16;
                return (value&0xffffffu)/16777216f;
            }
        }

        // a,b are sample indices. Result is a signed fraction.
        static float R(int a,int b)=>2*H(a,b)-1;

        // a,b are integer counts or indices.
        static int MinI(int a,int b)=>a<b?a:b;
        static int MaxI(int a,int b)=>a>b?a:b;

        // x is a continuous lattice coordinate. seed identifies a field.
        static float Field(float x,int seed)
        {
            int i=(int)Floor(x); // Lower sample index.
            float t=Frac(x); // Interval fraction.
            return Mix(R(i,seed),R(i+1,seed),t*t*(3-2*t));
        }

        // x,z are lattice coordinates. seed identifies a two-dimensional field.
        static float LandNoise(float x,float z,int seed)
        {
            int i=(int)Floor(x),j=(int)Floor(z); // Lower lattice indices.
            float a=Frac(x),b=Frac(z); // Local interpolation fractions.
            a=a*a*(3-2*a);
            b=b*b*(3-2*b);
            int k=seed+j*7919; // Lower row seed.
            return Mix(Mix(R(i,k),R(i+1,k),a),
                       Mix(R(i,k+7919),R(i+1,k+7919),a),b);
        }

        // p is a world point, m. width is a correlation distance, m.
        // seed selects an independent field.
        static float Region(V p,float width,int seed)=>
            LandNoise((p.X+.317f*p.Z)/width,(p.Z-.217f*p.X)/width,seed);

        // v is a direction. fallback is a unit direction for a zero input.
        static V Unit(V v,V fallback)
        {
            float q=v.LengthSquared(); // Squared input magnitude.
            return q>1e-14f?v/Sqrt(q):fallback;
        }

        // p is a world point, m. Result is its sea-level projection, m.
        static V Flat(V p)=>new V(p.X,0,p.Z);

        // angle is a compass bearing, radians.
        static V Rad(float angle)=>new V(Sin(angle),0,Cos(angle));

        // s is a material key. Result is the physical repeat width, m.
        static float Scale(string s)
        {
            switch(s)
            {
                case Rock:case Joint:case Birds:return 7.6f;
                case Ash:case Breccia:return 9.3f;
                case Brown:case Rust:case Ochre:case Ravine:return 10.8f;
                case Moss:return 5.2f;
                case Tide:case Salt:return 5.8f;
                case Chalk:return 4.9f;
                case Grass:case Lip:case Fern:return 9.6f;
                case Red:case Old:case Roof:case Green:case Tile:return 3.36f;
                case Wood:return 2.88f;
                case Pile:return 1.74f;
                case White:return 3.9f;
                case Rope:return .48f;
                case Rubber:return .92f;
                case Feather:case Wing:return .65f;
                default:return 1.8f;
            }
        }

        // p is a world position, m. n is a projection normal. s is a material.
        static UV Project(V p,V n,string s)
        {
            float x=Abs(n.X),y=Abs(n.Y),z=Abs(n.Z); // Projection weights.
            float k=Scale(s); // Repeat width, m.
            if(y>=Max(x,z))
                return new UV(p.X+.193f*p.Z,p.Z-.193f*p.X)/k;
            return new UV(x>z?p.Z:p.X,p.Y)/k;
        }

        // p is a world point, m. n is a projection normal. s is a mineral key.
        static UV StoneUV(V p,V n,string s)
        {
            float k=Scale(s); // Repeat width, m.
            if(Abs(n.Y)>.73f)return Project(p,Y,s);
            float u=Abs(n.X)>Abs(n.Z)?p.Z:p.X; // Horizontal coordinate, m.
            float v=p.Y+.13f*p.X-.076f*p.Z; // Inclined bedding coordinate, m.
            return new UV((u+.22f*Sin(v*.53f+u*.17f))/k,
                          (v+.17f*Sin(u*.74f+v*.13f))/k);
        }

        // p is a world point, m. n is a slope normal.
        static UV DomeUV(V p,V n)
        {
            const float width=3.65f; // Island turf repeat width, m.
            if(Abs(n.Y)<.59f)
            {
                float side=Abs(n.X)>Abs(n.Z)?p.Z:p.X; // Horizontal slope coordinate, m.
                return new UV(side+.083f*p.Y,p.Y-.083f*side)/width;
            }
            return new UV(p.X+.193f*p.Z,p.Z-.193f*p.X)/width;
        }

        // s is a material key. a,b,c are triangle positions, m.
        Piece Bucket(string s,V a,V b,V c)
        {
            V mid=(a+b+c)/3; // Triangle centroid, m.
            var key=(s,(int)Floor(mid.X/Cell),(int)Floor(mid.Z/Cell)); // Bucket key.
            V lo=V.Min(a,V.Min(b,c)),hi=V.Max(a,V.Max(b,c)); // Triangle bounds, m.
            Piece piece; // Destination stream.
            if(open.TryGetValue(key,out piece))
            {
                V low=V.Min(lo,piece.Low),high=V.Max(hi,piece.High); // Merged bounds, m.
                if((high-low).LengthSquared()<=299f*299f)
                {
                    piece.Low=low;
                    piece.High=high;
                    return piece;
                }
            }
            piece=new Piece{Surface=s,Low=lo,High=hi};
            open[key]=piece;
            Pieces.Add(piece);
            return piece;
        }

        // stream is a mesh. p is a position, m. n is a unit normal.
        // uv is a texture coordinate, repeats.
        static void Vertex(Piece stream,V p,V n,UV uv)
        {
            stream.Points.Add(p);
            stream.Normals.Add(n);
            stream.Uv.Add(uv);
        }

        // n is a proposed shading normal. face is a geometric unit normal.
        static V Shading(V n,V face)
        {
            n=Unit(n,face);
            return V.Dot(n,face)>.36f?n:face;
        }

        // s is a material key. a,b,c are corners, m. f is the visible direction.
        // ua,ub,uc are texture repeats. na,nb,nc are optional shading normals.
        void T(string s,V a,V b,V c,V f,UV ua,UV ub,UV uc,
               V na=default,V nb=default,V nc=default)
        {
            V cross=V.Cross(b-a,c-a); // Double triangle area vector, square m.
            if(cross.LengthSquared()<1e-12f)return;
            if(V.Dot(cross,f)<0)
            {
                (b,c)=(c,b);
                (ub,uc)=(uc,ub);
                (nb,nc)=(nc,nb);
                cross=-cross;
            }
            V face=V.Normalize(cross); // Unit geometric normal.
            Piece stream=Bucket(s,a,b,c); // Destination mesh.
            Vertex(stream,a,Shading(na,face),ua);
            Vertex(stream,b,Shading(nb,face),ub);
            Vertex(stream,c,Shading(nc,face),uc);
            triangles++;
        }

        // s is a material key. a,b,c are corners, m. f faces out.
        void Tri(string s,V a,V b,V c,V f)
        {
            V n=Unit(V.Cross(b-a,c-a),Y); // Projection normal.
            T(s,a,b,c,f,Project(a,n,s),Project(b,n,s),Project(c,n,s));
        }

        // s is a material key. a,b,c,d are perimeter corners, m. f faces out.
        void Q(string s,V a,V b,V c,V d,V f)
        {
            V n=Unit(V.Cross(b-a,d-a),Y); // Common projection normal.
            UV u=Project(a,n,s),v=Project(b,n,s); // First edge, repeats.
            UV w=Project(c,n,s),z=Project(d,n,s); // Opposite edge, repeats.
            T(s,a,b,c,f,u,v,w);
            T(s,a,c,d,f,u,w,z);
        }

        // s is a material key. a,b,c,d are corners, m. f faces out.
        // u0,u1,v0,v1 are texture bounds, repeats. l,r are shading directions.
        void Sheet(string s,V a,V b,V c,V d,V f,float u0,float u1,
                   float v0,float v1,V l=default,V r=default)
        {
            UV u=new UV(u0,v0),v=new UV(u1,v0); // Lower edge, repeats.
            UV w=new UV(u1,v1),z=new UV(u0,v1); // Upper edge, repeats.
            T(s,a,b,c,f,u,v,w,l,r,r);
            T(s,a,c,d,f,u,w,z,l,r,l);
        }

        // s is a material key. o is a centre, m. a,b are half-axes, m.
        // f is the visible direction.
        void Panel(string s,V o,V a,V b,V f)
        {
            float k=Scale(s); // Repeat width, m.
            float u=Frac(o.X*.173f+o.Z*.091f); // Horizontal phase, repeats.
            float v=Frac(o.Y*.277f+o.Z*.063f); // Vertical phase, repeats.
            Sheet(s,o-a-b,o+a-b,o+a+b,o-a+b,f,
                  u,u+2*a.Length()/k,v,v+2*b.Length()/k);
        }

        // s is a material key. o is a centre, m. a,b,c are half-axes, m.
        void Solid(string s,V o,V a,V b,V c)
        {
            Panel(s,o+a,c,b,a);
            Panel(s,o-a,c,b,-a);
            Panel(s,o+c,a,b,c);
            Panel(s,o-c,a,b,-c);
            Panel(s,o+b,a,c,b);
            Panel(s,o-b,a,c,-b);
        }

        // s is a material key. o is a centre, m. w,h,d are full dimensions, m.
        void Box(string s,V o,float w,float h,float d)=>
            Solid(s,o,X*(w*.5f),Y*(h*.5f),Z*(d*.5f));

        // s is a material key. a,b are end centres, m. w,d are dimensions, m.
        void Beam(string s,V a,V b,float w,float d)
        {
            V t=Unit(b-a,Y); // Longitudinal unit direction.
            V u=Unit(V.Cross(t,Abs(t.Y)>.94f?Z:Y),X); // Section unit axis.
            V v=V.Cross(t,u); // Second section unit axis.
            Solid(s,(a+b)*.5f,u*(w*.5f),(b-a)*.5f,v*(d*.5f));
        }

        // s is a material key. p is a base centre, m. r,t are radii, m.
        // h is height, m. count is the side count. smooth enables curved shading.
        void Drum(string s,V p,float r,float t,float h,int count,bool smooth=true)
        {
            float k=Scale(s); // Repeat width, m.
            float width=Turn*(r+t)*.5f/k; // Circumference, repeats.
            float slope=(r-t)/h; // Radial gradient, m/m.
            for(int i=0;i<count;i++) // i is a circumferential segment.
            {
                int next=(i+1)%count; // Wrapped endpoint index.
                V a=Rad(Turn*i/count),b=Rad(Turn*next/count); // Radial units.
                V q=p+a*r,w=p+b*r; // Lower edge, m.
                V e=p+b*t+Y*h,f=p+a*t+Y*h; // Upper edge, m.
                V na=smooth?Unit(a+Y*slope,a):V.Zero; // First shading normal.
                V nb=smooth?Unit(b+Y*slope,b):V.Zero; // Second shading normal.
                Sheet(s,q,w,e,f,a+b,width*i/count,width*(i+1)/count,
                      p.Y/k,(p.Y+h)/k,na,nb);
                Tri(s,p+Y*h,f,e,Y);
                Tri(s,p,w,q,-Y);
            }
        }

        // s is a material key. p is a centre, m. a,b are unit plane axes.
        // radius,tube are radii, m. n,m are ring and section segment counts.
        void Ring(string s,V p,V a,V b,float radius,float tube,int n,int m)
        {
            V axis=Unit(V.Cross(a,b),Y); // Ring axis.
            float k=Scale(s); // Repeat width, m.
            for(int i=0;i<n;i++) // i is a ring segment.
            {
                float u=Turn*i/n,v=Turn*((i+1)%n)/n; // Ring angles, radians.
                V left=a*Cos(u)+b*Sin(u),right=a*Cos(v)+b*Sin(v); // Unit radii.
                for(int j=0;j<m;j++) // j is a section segment.
                {
                    float g=Turn*j/m,h=Turn*((j+1)%m)/m; // Section angles, radians.
                    V n0=left*Cos(g)+axis*Sin(g),n1=right*Cos(g)+axis*Sin(g); // Normals.
                    V n2=right*Cos(h)+axis*Sin(h),n3=left*Cos(h)+axis*Sin(h); // Normals.
                    V q=p+left*radius+n0*tube,w=p+right*radius+n1*tube; // Edge, m.
                    V e=p+right*radius+n2*tube,f=p+left*radius+n3*tube; // Edge, m.
                    float u0=Turn*i*radius/(n*k),u1=Turn*(i+1)*radius/(n*k); // Repeats.
                    float v0=Turn*j*tube/(m*k),v1=Turn*(j+1)*tube/(m*k); // Repeats.
                    V outward=n0+n1+n2+n3; // Mean outward direction.
                    T(s,q,w,e,outward,new UV(u0,v0),new UV(u1,v0),
                      new UV(u1,v1),n0,n1,n2);
                    T(s,q,e,f,outward,new UV(u0,v0),new UV(u1,v1),
                      new UV(u0,v1),n0,n2,n3);
                }
            }
        }

        struct Station
        {
            internal V Edge;       // Charted shore or buried return edge, m.
            internal V Near;       // Near-shore endpoint, m.
            internal V Far;        // Inland endpoint, m.
            internal float Along;  // Coastal chainage, m.
            internal float Cold;   // Columnar geology weight, fraction.
            internal float Bay;    // Harbour proximity, fraction.
            internal float Gate;   // Harbour wall weight, fraction.
            internal float Wall;   // Developed cliff weight, fraction.
            internal float Crown;  // Crest elevation, m.
            internal float Back;   // Buried return weight, fraction.
            internal float Cut;    // Gully incision weight, fraction.
            internal float Cave;   // Wave-cut opening weight, fraction.
            internal float Rib;    // Buttress strength, signed fraction.
            internal int Seed;     // Station variation index.
            internal bool Island;  // Island flag.
            internal bool Return;  // Harbour return flag.

            // d is the cross-shore profile coordinate, m.
            internal V At(float d)
            {
                if(d<=Shoulder)return V.Lerp(Edge,Near,d/Shoulder);
                return V.Lerp(Near,Far,Sat((d-Shoulder)/(Reach-Shoulder)));
            }
        }

        struct Sample
        {
            internal V Point;    // World position, m.
            internal V Normal;   // Terrain shading normal.
            internal float Sod;  // Signed turf coverage, fraction.
            internal float Wet;  // Moisture weight, fraction.
            internal float Path; // Signed distance from a sheep track, m.
        }

        struct Front
        {
            internal V A,B;      // Backing foot corners, m.
            internal V C,D;      // Backing upper corners, m.
            internal V L,R;      // Shore anchors, m.
            internal V T,F;      // Alongshore and seaward unit axes.
            internal V[] Left;   // Shared left profile rows four through nine, m.
            internal V[] Right;  // Shared right profile rows four through nine, m.
            internal float W;    // Shore interval width, m.
            internal float Mass; // Effective sampling length, m.
            internal float Gate; // Harbour detail weight, fraction.
            internal int Seed;   // Interval variation index.
            internal int Run;    // Connected mesh identifier.
        }

        struct Foot
        {
            internal V Edge;     // Shore anchor, m.
            internal V Base;     // Shaft backing foot, m.
            internal V T,F;      // Alongshore and seaward unit axes.
            internal float W;    // Natural shaft spacing, m.
            internal int Id;     // Placement seed.
            internal float Loss; // Broken bundle weight, fraction.
        }

        // The two mainland polygons meet at the western headland.
        static V[] CoastPath()
        {
            V[] west=NeedleSound.Map.Land[0],north=NeedleSound.Map.Land[1]; // Polygons, m.
            var result=new List<V>(); // Ordered exposed shore, m.
            for(int i=3;i<north.Length-1;i++)result.Add(north[i]); // Northern vertex.
            for(int i=4;i<west.Length-1;i++)result.Add(west[i]); // Southern vertex.
            return result.ToArray();
        }

        // path is an ordered shoreline, m. i is a vertex index.
        static V Miter(V[] path,int i)
        {
            V before=Unit(path[i]-path[MaxI(0,i-1)],V.Zero); // Incoming tangent.
            V after=Unit(path[MinI(path.Length-1,i+1)]-path[i],V.Zero); // Outgoing tangent.
            if(i==0)before=after;
            if(i==path.Length-1)after=before;
            V a=V.Cross(Y,before),b=V.Cross(Y,after); // Inward normals.
            return (a+b)/Max(.82f,1+V.Dot(a,b));
        }

        // p is a shoreline vertex, world m.
        static V InlandDirection(V p)
        {
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            if(en.Z>821)return Z;
            if(Abs(en.Z-820)<.1f)return new V(-.88f,0,.64f);
            if(en.Z>253 && en.X<400)return -X;
            if(Abs(en.Z-252)<.1f)return new V(-.89f,0,-.65f);
            return -Z;
        }

        // en is a chart point, m. Result is the columnar geology fraction.
        static float Geology(V en)
        {
            float west=1-Ease(475,560,en.X); // Western headland weight.
            float reach=1-Ease(505,600,en.Z); // Western flow termination.
            float south=Ease(730,805,en.X)*(1-Ease(1220,1310,en.X)); // Southern flow.
            float north=Ease(1020,1100,en.X)*(1-Ease(1540,1630,en.X)); // Northern flow.
            return en.Z>850?north:Max(west*reach,south);
        }

        // p is a horizontal world point, m. Result is ground elevation, m.
        static float HarbourGrade(V p)
        {
            V c=ChartedWater.EN(p); // Chart coordinates, m.
            float x=(c.X-LightE)/27,z=(c.Z-LightN)/19; // Knoll coordinates, fractions.
            float r=Sqrt(x*x+z*z); // Elliptical radius, fraction.
            float shoulder=1-Ease(.21f,1.16f,r); // Knoll weight.
            float rough=.55f*Sin(c.X*.38f+c.Z*.31f)+.33f*Sin(c.Z*.66f-c.X*.21f)
                       +.19f*Sin(c.X*1.27f); // Surface relief, m.
            float ground=1.32f+3.1f*Ease(130,62,c.X)
                        +.24f*Sin(c.X*.12f)*Cos(c.Z*.17f); // Low ground elevation, m.
            float h=Mix(ground,10.86f+.12f*rough,shoulder)
                   +rough*Ease(.16f,.43f,r)*(1-Ease(.74f,1.25f,r)); // Knoll elevation, m.
            float pier=Ease(122,130,c.X)*(1-Ease(17,22,Abs(c.Z-300))); // Pier overlap.
            return Mix(h,.27f,pier);
        }

        // p is a world point, m. e,n are a chart centre, m.
        // radius is the extent of a wave-cut opening, m.
        static float Mouth(V p,float e,float n,float radius)=>
            1-Ease(radius*.34f,radius,V.Distance(p,P(e,n)));

        // en is a chart position, m. Result is the mainland wall weight.
        static float HarbourWall(V en)
        {
            float offset=Abs(en.Z-LightN)+Max(0,en.X-330); // Gap distance, m.
            float north=Ease(306,321,en.Z)*(1-Ease(158,190,en.X)); // North return weight.
            return Ease(32+23*north,56+19*north,offset);
        }

        // s is a coast station. Result protects the approved harbour profiles.
        static float Exposure(Station s)
        {
            if(s.Return || s.Island)return 0;
            return Ease(255,382,V.Distance(s.Edge,P(170,330)));
        }

        // s is a station with its horizontal guide assigned.
        static Station Describe(Station s)
        {
            V en=ChartedWater.EN(s.Edge); // Chart coordinates, m.
            float q=s.Along; // Coastal chainage, m.
            float east=en.X-170,north=en.Z-330; // Harbour offsets, m.
            float distance=Sqrt(east*east+north*north); // Harbour distance, m.
            s.Bay=s.Island?0:1-Ease(300,520,distance);
            s.Gate=s.Island?0:1-Ease(115,236,distance);
            s.Cold=s.Island?0:Geology(en);
            s.Wall=s.Island?1:HarbourWall(en);

            float valley=Region(s.Edge,37,410)+.43f*Region(s.Edge,16,411); // Erosion field.
            float ridge=Region(s.Edge,72,412)+.39f*Region(s.Edge,24,413); // Rib field.
            s.Cut=Ease(.14f,.81f,valley);
            s.Rib=Max(-1,Min(1,ridge));
            float fault=4.8f*Field(q/9.4f,414)+2.2f*Field(q/3.9f,415)
                       +1.03f*R(s.Seed,416); // Crest fracture relief, m.

            if(s.Island)
            {
                float drainage=Max(Mouth(s.Edge,1037,452,31),
                                  Max(Mouth(s.Edge,1264,529,26),
                                      Mouth(s.Edge,1094,682,28))); // Ravine weight.
                s.Cut=Max(s.Cut,drainage);
                s.Crown=Max(13,37+10*Region(s.Edge,68,417)+6*Region(s.Edge,33,418)
                             +7*s.Rib-17*s.Cut+fault*.52f);
            }
            else
            {
                float outer=62+23*Region(s.Edge,190,420)+15*Region(s.Edge,84,421)
                           +10*s.Rib-16*s.Cut+fault; // Outer crest elevation, m.
                float harbour=76+7*Field(q/33,422)+fault-6*s.Cut; // Harbour crest, m.
                s.Crown=Max(23,Mix(outer,harbour,s.Bay));
                s.Cave=Max(Mouth(s.Edge,124,456,19),
                           Max(Mouth(s.Edge,377,145,22),
                               Max(Mouth(s.Edge,1007,124,26),
                                   Mouth(s.Edge,1228,1056,23))));
                s.Cave*=s.Cold*s.Wall;
            }
            return s;
        }

        // path is the ordered shore, m. ring selects the island.
        // start is the first variation index.
        static List<Station> Stations(V[] path,bool ring,int start)
        {
            var result=new List<Station>(); // Shared coast stations.
            int last=path.Length-1,seed=start; // Final vertex and next variation index.
            float along=0; // Accumulated chainage, m.
            var near=new V[path.Length]; // Near guide positions, m.
            var far=new V[path.Length]; // Inland guide positions, m.

            for(int i=0;i<=last;i++) // i is a path vertex.
            {
                if(ring)
                {
                    near[i]=V.Lerp(path[i],Summit,.26f);
                    far[i]=Summit;
                }
                else
                {
                    near[i]=path[i]+Miter(path,i)*Shoulder;
                    far[i]=near[i]+InlandDirection(path[i])*(Reach-Shoulder);
                }
            }

            for(int i=0;i<last;i++) // i is a chart segment.
            {
                V a=path[i],b=path[i+1]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                float d=0; // Distance along segment, m.
                while(d<length-.001f)
                {
                    float t=d/length; // Segment fraction.
                    Station s=Describe(new Station{
                        Edge=V.Lerp(a,b,t),Near=V.Lerp(near[i],near[i+1],t),
                        Far=V.Lerp(far[i],far[i+1],t),Along=along+d,
                        Seed=seed++,Island=ring
                    }); // Shared station.
                    result.Add(s);
                    float step=ring?2.85f:Mix(5.65f,3.55f,Ease(.05f,.7f,s.Cold)); // Spacing, m.
                    if(!ring)step=Mix(step,2.34f,s.Gate);
                    if(s.Cave>.02f)step=1.48f;
                    step*=1+.19f*R(s.Seed,17);
                    if(length-d<1.48f*step)step=length-d;
                    d+=step;
                }
                along+=length;
            }

            Station end=new Station{
                Edge=path[last],Near=near[last],Far=far[last],
                Along=along,Seed=seed,Island=ring
            }; // Terminal station.
            result.Add(ring?result[0]:Describe(end));
            return result;
        }

        // side selects the north or south harbour return.
        static List<Station> Returns(int side)
        {
            float sign=side==0?1:-1; // Northing direction sign.
            V centre=P(93,LightN+sign*60); // Interior mass centre, m.

            // e is chart easting, m. offset is distance from the gap axis, m.
            V At(float e,float offset)=>P(e,LightN+sign*offset);

            V[] plan=side==0?
                new V[]{
                    At(49,24),At(66,20.8f),At(83,20.1f),At(99,22.4f),
                    At(114,26.2f),At(126,31.4f),At(136,37.7f),
                    At(142.2f,44.6f),At(145.5f,52.5f),At(146,61.3f),
                    At(143.5f,71),At(139,85),At(131,101),
                    At(112,111),At(84,112),At(57,103),
                    At(42,83),At(39,53)
                }:
                new V[]{
                    At(49,24),At(66,20.3f),At(83,20.8f),At(99,22.1f),
                    At(114,26.8f),At(125,31.7f),At(132,37.4f),
                    At(135.4f,43.6f),At(136.2f,49.7f),At(137.8f,58),
                    At(136,70),At(130,86),At(118,101),
                    At(100,110),At(79,110),At(56,101),
                    At(41,81),At(39,52)
                }; // Return perimeter, m.

            if(side==0)Array.Reverse(plan);
            var result=new List<Station>(); // Closed return stations.
            float along=0; // Perimeter chainage, m.
            int seed=17000+side*2000; // Variation index.

            for(int i=0;i<plan.Length;i++) // i is a perimeter segment.
            {
                V a=plan[i],b=plan[(i+1)%plan.Length]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                V mid=ChartedWater.EN((a+b)*.5f); // Chart midpoint, m.
                float buried=Ease(76,102,Abs(mid.Z-LightN))*
                             (1-Ease(116,139,mid.X)); // Buried fraction.
                int count=MaxI(1,(int)Ceiling(length/Mix(2.25f,5.2f,buried))); // Subdivisions.

                for(int k=0;k<count;k++) // k is a segment subdivision.
                {
                    float t=(float)k/count; // Segment fraction.
                    V p=V.Lerp(a,b,t); // Perimeter point, m.
                    V en=ChartedWater.EN(p); // Chart coordinates, m.
                    float q=along+length*t; // Perimeter chainage, m.
                    float off=Abs(en.Z-LightN); // Gap offset, m.
                    float back=Max(Ease(80,108,off)*(1-Ease(117,140,en.X)),
                                   Ease(64,40,en.X)*Ease(27,60,off)); // Buried fraction.
                    float swell=6.3f*Field(q/13.7f,side+402)
                               +3.4f*Field(q/5.3f,side+403)
                               +1.5f*R(seed,404); // Broken crest relief, m.
                    float h=68.1f+4.8f*Field(q/34,side+405)+swell; // Crest elevation, m.
                    h-=8.1f*Ease(88,48,en.X);
                    h=Mix(h,13+2.3f*Field(q/14,406),back);
                    result.Add(new Station{
                        Edge=p,Near=V.Lerp(p,centre,.71f),Far=centre,
                        Along=q,Cold=1,Bay=1,Gate=1,Wall=1,Crown=h,
                        Seed=seed++,Return=true,Back=back,
                        Cut=Ease(.3f,.85f,Field(q/15,409+side)),
                        Rib=Field(q/24,407+side)
                    });
                }
                along+=length;
            }
            result.Add(result[0]);
            return result;
        }

        // s is a station. p is a horizontal world position, m.
        static float Development(Station s,V p)
        {
            if(s.Return || s.Island)return 1;
            return Min(s.Wall,HarbourWall(ChartedWater.EN(p)));
        }

        // s is a station. y is elevation, m. Result is incision in metres.
        static float CliffRelief(Station s,float y)
        {
            float q=s.Along; // Coastal chainage, m.
            float shear=q+.23f*y+1.3f*Field(y/10,910); // Inclined fracture coordinate, m.
            float ribs=Field(shear/7.4f,911); // Narrow buttress field.
            float blocks=LandNoise(shear/5.5f,(y-.14f*q)/5.9f,912); // Block field.
            float joint=Abs(Field((q-.18f*y)/10.2f,913)); // Cleft distance fraction.
            float cut=1-Ease(.035f,.25f,joint); // Cleft weight.
            return 1.48f*ribs+1.1f*blocks+1.76f*cut;
        }

        // s is a station. j is a cross-shore profile row.
        static V FacePoint(Station s,int j)
        {
            float q=s.Along; // Shore chainage, m.
            int id=s.Seed; // Variation index.
            float cold=s.Cold,cut=s.Cut,cave=s.Cave,rib=s.Rib; // Geology and erosion fractions.
            float sea=Field(q/12.1f,450); // Shelf wear, signed fraction.
            float drift=Field(q/27,451); // Rock retreat, signed fraction.
            float foot=Mix(5.2f,8.3f,cold)+1.14f*sea+.54f*R(id,452)
                      +cut*Mix(8.3f,2.7f,cold)-1.1f*rib; // Foot setback, m.
            float baseY=Mix(2.45f,3.35f,cold)+.61f*sea+.29f*R(id,453); // Foot elevation, m.
            float crest=Max(baseY+8,s.Crown); // Crest elevation, m.
            float ratio=Mix(.40f+.065f*drift,.845f+.045f*drift,s.Gate); // Column fraction.
            float end=Mix(.56f,ratio,cold); // Lower wall height fraction.
            float lip=Mix(26,23,cold)+5.4f*cut+2.4f*drift-2.7f*rib; // Crest setback, m.

            if(s.Island)
            {
                foot=4.1f+1.2f*sea+11.6f*cut-1.15f*rib;
                baseY=2.1f+.45f*sea+.28f*R(id,454);
                end=.57f+.11f*drift;
                lip=24.1f+8.3f*cut-3.8f*rib+1.9f*sea;
            }
            if(s.Return)
            {
                foot=6.4f+.72f*sea+.28f*R(id,455);
                baseY=3.3f+.53f*sea;
                end=.84f+.051f*drift;
                lip=20.2f+2.4f*rib;
            }

            float join=Mix(baseY,crest,end); // Lower wall termination, m.
            float chip=(1.6f+2.4f*s.Gate)*R(id,457); // Contact fractures, m.
            join=Max(baseY+4,Min(crest-2.1f,join+chip*cold));
            float wallD=foot+Mix(4.2f,1.7f,cold)+.51f*drift; // Main wall setback, m.
            float upperD=wallD+Mix(3.1f,1.23f,cold); // Upper contact setback, m.
            lip=Min(35.2f,Max(upperD+2.5f,lip));
            float d=0,y=0; // Setback and elevation, m.

            switch(j)
            {
                case 0:d=0;y=Bed;break;
                case 1:d=0;y=0;break;
                case 2:d=.64f+.17f*sea;y=(.47f+.13f*R(id,458))*(1-.84f*cave);break;
                case 3:d=1.49f+.27f*sea;y=(1.06f+.27f*sea+.17f*R(id,459))*(1-.91f*cave);break;
                case 4:d=Max(1.98f,foot*.61f);y=(baseY*.61f+.31f*R(id,460))*(1-.94f*cave);break;
                case 5:d=foot+12.8f*cave;y=Mix(baseY,.23f+.08f*sea,cave);break;
                case 6:
                    d=Mix(foot,wallD,.34f)+15.1f*cave+
                      (1-cold)*(1.3f*drift+1.15f*R(id,461));
                    y=Mix(baseY,join,.24f+.045f*R(id,462));
                    break;
                case 7:
                    d=Mix(foot,wallD,.71f)+7.4f*cave+
                      (1-cold)*(1.1f*sea+1.31f*R(id,463));
                    y=Mix(baseY,join,.63f+.072f*R(id,464));
                    break;
                case 8:d=wallD;y=join;break;
                case 9:d=upperD;y=join+.45f+.31f*R(id,465);break;
                case 15:
                    d=Shoulder;
                    y=crest+1.4f*drift+.78f*R(id,466);
                    if(s.Return)y=Mix(y,57.8f,.32f*(1-s.Back));
                    break;
                default:
                {
                    float t=(j-9)/5f; // Upper face fraction.
                    float ledge=Field((q+3.2f*j)/11.3f,467+j); // Fracture field.
                    float rough=Sin(PI*t); // Interior displacement weight.
                    float recess=Mix(1.8f,1.1f,cold)*ledge+.66f*R(id,480+j); // Relief, m.
                    d=Mix(upperD,lip,t)+rough*recess;
                    y=Mix(join+.45f,crest,t)+
                      rough*(2.35f*ledge+1.28f*R(id,500+j)-2.1f*cut);
                    break;
                }
            }

            float exposed=Exposure(s); // Weight outside the preserved harbour.
            float brown=exposed*(1-Ease(.13f,.42f,cold)); // Warm cliff weight.
            if(j>=5 && j<=14 && brown>0)
            {
                float t=(j-5)/9f; // Continuous wall fraction.
                float interior=Sin(PI*t); // Interior warp weight.
                float warp=.095f*Field(q/24,914)+.036f*Field(q/9,915); // Vertical warp.
                float v=Sat(t+interior*(warp+.023f*R(id,j+916))); // Local wall fraction.
                float shelfA=Ease(.09f,.69f,Field(q/39,935)); // First ledge extent.
                float shelfB=Ease(.18f,.75f,Field(q/31,936)); // Second ledge extent.
                float dip=.067f*Field(q/29,937); // Inclined ledge offset fraction.
                float bedA=.29f+dip+.038f*Field(q/17,938); // First ledge elevation fraction.
                float bedB=.69f-.68f*dip+.042f*Field(q/33,939); // Second ledge elevation fraction.
                float shelf=2.04f*shelfA*Ease(bedA-.04f,bedA+.04f,v)+
                            1.81f*shelfB*Ease(bedB-.047f,bedB+.047f,v); // Local retreat, m.
                float brownY=Mix(baseY,crest,v); // Continuous tuff elevation, m.
                float relief=CliffRelief(s,brownY); // Broken wall displacement, m.
                float reach=Max(5.4f,lip-foot-2.4f); // Available cliff run, m.
                float brownD=foot+reach*(.51f*v+.49f*v*v)+shelf+
                             (.61f+.39f*interior)*relief; // Eroded setback, m.
                brownD=Max(2.65f,Min(35.7f,brownD));
                d=Mix(d,brownD,brown);
                y=Mix(y,brownY,brown);
            }
            if(j>=10 && j<=14 && exposed>0 && cold>.25f)
            {
                float strength=exposed*Ease(.25f,.76f,cold); // Broken basalt weight.
                float twist=LandNoise((q+.36f*y)/4.7f,(y-.19f*q)/5.4f,940); // Twisted block field.
                float chipD=1.4f*twist+.74f*R(id,j+941); // Additional setback, m.
                d=Max(3,Min(35.8f,d+strength*chipD));
                y+=strength*(.83f*twist+.47f*R(id,j+961));
            }
            if(j>1 && !s.Return && !s.Island)
            {
                V p=s.At(d); // Horizontal sample position, m.
                float developed=Development(s,p); // Surviving cliff fraction.
                float low=HarbourGrade(p)*Ease(0,3.5f,d); // Harbour elevation, m.
                y=Mix(low,y,developed);
            }
            return s.At(d)+Y*y;
        }

        // p is a world position, m. Result is winding drainage incision, m.
        static float Drainage(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Island offsets, m.
            float a=x+.32f*z-12+7*Sin(z*.052f)+3*Region(p,19,520); // West channel offset, m.
            float b=x-.54f*z-59+9*Sin(z*.037f+.4f); // East channel offset, m.
            float c=z+.24f*x-32+8*Sin(x*.042f); // Northern hollow offset, m.
            return 10.5f*Exp(-a*a/119)*Ease(5,84,-z)
                  +7.7f*Exp(-b*b/91)*Ease(4,87,-z)
                  +5.4f*Exp(-c*c/156)*Ease(15,94,-x);
        }

        // p is an island sample position, m. Result is summit elevation, m.
        static float IslandHigh(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Summit offsets, m.
            float a=(x+21)/92,b=(z-7)/72; // Main dome coordinates, fractions.
            float c=(x-47)/64,d=(z+17)/59; // East dome coordinates, fractions.
            float ridge=57*Exp(-1.13f*(a*a+b*b))+26*Exp(-1.29f*(c*c+d*d)); // Dome relief, m.
            float folds=5.4f*Region(p,54,521)+2.8f*Region(p,26,522)
                       +1.17f*Region(p,12,523); // World-space folds, m.
            return 46+ridge+folds-Drainage(p);
        }

        // p is a mainland sample position, m. Result is upland elevation, m.
        static float MainlandHigh(V p)
        {
            float broad=Region(p,172,530); // Mountain field, signed fraction.
            float hills=Region(p,78,531); // Hill field, signed fraction.
            float folds=Region(p,33,532); // Fold field, signed fraction.
            float run=Region(p,46,533)+.23f*Region(p,19,534); // Drainage field.
            float erosion=11*(1-Ease(.015f,.26f,Abs(run))); // Gully depth, m.
            return 101+34*broad+19*hills+7.5f*folds+
                   2.7f*Region(p,15,535)-erosion;
        }

        // s is a station. t is the upland fraction. start is crest elevation, m.
        static V InlandPoint(Station s,float t,float start)
        {
            float u=.59f*t+.41f*t*t; // Inland sampling fraction.
            float d=Mix(Shoulder,Reach,u); // Profile coordinate, m.
            V p=s.At(d); // Horizontal point, m.
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            float height; // Terrain elevation, m.

            if(s.Island)
            {
                float transition=Ease(0,.34f,u); // Loss of shore influence.
                height=Mix(start,IslandHigh(p),transition);
                if(t>=1)return Summit+Y*IslandHigh(Summit);
            }
            else if(s.Return)
            {
                float high=58.6f+2.45f*Region(p,18,526); // Rear elevation, m.
                height=Mix(start,high,Ease(0,1,u));
                if(t>=1)return s.Far+Y*(58.6f+2.45f*Region(s.Far,18,526));
            }
            else
            {
                float low=HarbourGrade(p); // Harbour ground elevation, m.
                float bay=1-Ease(198,466,V.Distance(p,P(170,330))); // Local bay weight.
                float high=MainlandHigh(p); // World-space mountain elevation, m.
                float ridge=Mix(high,64+9*Region(p,65,536),bay); // Sheltered hill elevation, m.
                float developed=HarbourWall(en); // Local cliff development fraction.
                float target=Mix(low,ridge,developed); // Terrain target, m.
                height=Mix(start,target,Ease(0,.29f,u));
                height=Mix(height,low,Ease(.50f,.96f,u)*bay);
            }
            return p+Y*height;
        }

        // grid is a terrain sample array. i,j are shoreline and depth indices.
        // ring selects a closed perimeter.
        static V TerrainNormal(Sample[,] grid,int i,int j,bool ring)
        {
            int last=grid.GetLength(0)-1,depth=grid.GetLength(1)-1; // Last indices.
            int a=i==0?(ring?last-1:0):i-1; // Previous shoreline index.
            int b=i==last?(ring?1:last):i+1; // Next shoreline index.
            int c=MaxI(0,j-1),d=MinI(depth,j+1); // Adjacent depth indices.
            V along=grid[b,j].Point-grid[a,j].Point; // Alongshore difference, m.
            V across=grid[i,d].Point-grid[i,c].Point; // Inland difference, m.
            return Unit(V.Cross(along,across),Y);
        }

        // p is a world position, m. island selects the island elevation function.
        static V HillNormal(V p,bool island)
        {
            const float delta=2.2f; // Derivative half-distance, m.
            float dx=island?IslandHigh(p+X*delta)-IslandHigh(p-X*delta):
                            MainlandHigh(p+X*delta)-MainlandHigh(p-X*delta); // East rise, m.
            float dz=island?IslandHigh(p+Z*delta)-IslandHigh(p-Z*delta):
                            MainlandHigh(p+Z*delta)-MainlandHigh(p-Z*delta); // North rise, m.
            return Unit(new V(-dx,2*delta,-dz),Y);
        }

        // s is a station. p is a world point, m. n is its shading normal.
        // j is the profile row. wet is the moisture fraction.
        static float Vegetation(Station s,V p,V n,int j,float wet)
        {
            if(j<8 || p.Y<1.28f)return -1;
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            if(!s.Return && !s.Island && en.X<163 && en.Z>324 && en.Z<372)
                return -1;
            float shelter=.18f*(wet-.42f); // Moisture influence.
            float exposure=.102f*Region(p,57,541)+.09f*Region(p,15,542); // Wind exposure.
            float threshold=Mix(.526f,.71f,s.Cold); // Minimum upward component.
            float edge=Mix(.14f,.27f,s.Cold)*(1-Ease(9,15,j)); // Bare wall penalty.
            float fringe=Ease(11,15,j)*(.112f+.145f*Region(p,8,543)); // Turf fringe.
            if(s.Return || s.Gate>.47f)threshold-=.118f;
            if(s.Island)threshold-=.045f;
            if(j>FaceRows+2 && !s.Return)
            {
                float rock=Region(p,23,544)+.44f*Region(p,10,545); // Outcrop field.
                threshold=.49f+.36f*Ease(.33f,.83f,rock);
                fringe=.047f;
            }
            return n.Y-threshold+exposure+shelter-edge+fringe;
        }

        // a,b are neighbouring terrain samples. t is an interpolation fraction.
        static Sample BlendSample(Sample a,Sample b,float t)
        {
            return new Sample{
                Point=V.Lerp(a.Point,b.Point,t),
                Normal=Unit(V.Lerp(a.Normal,b.Normal,t),Y),
                Sod=Mix(a.Sod,b.Sod,t),Wet=Mix(a.Wet,b.Wet,t),
                Path=Mix(a.Path,b.Path,t)
            };
        }

        // a,b are samples on opposite sides of a turf boundary.
        static Sample Crossing(Sample a,Sample b)
        {
            if(a.Sod<0)(a,b)=(b,a);
            float t=Sat(a.Sod/(a.Sod-b.Sod)); // Crossing fraction.
            Sample c=BlendSample(a,b,t); // Boundary sample.
            c.Sod=0;
            return c;
        }

        // s is a material key. a,b,c are terrain samples.
        // soft selects turf shading. hard selects fractured rock shading.
        void Skin(string s,Sample a,Sample b,Sample c,bool soft,bool hard=false)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Geometric normal.
            float weight=soft?.92f:hard?.47f:.61f; // Shared normal contribution.
            V na=Unit(V.Lerp(n,a.Normal,weight),n); // First shading normal.
            V nb=Unit(V.Lerp(n,b.Normal,weight),n); // Second shading normal.
            V nc=Unit(V.Lerp(n,c.Normal,weight),n); // Third shading normal.

            // p is a world position, m. Result is in repeats.
            UV Map(V p)=>soft?(dome?DomeUV(p,n):Project(p,Y,s)):StoneUV(p,n,s);

            T(s,a.Point,b.Point,c.Point,V.Zero,Map(a.Point),Map(b.Point),
              Map(c.Point),na,nb,nc);
        }

        // s is a mineral or turf key. a,b,c are terrain samples.
        // seed identifies the facet. split permits an interior fracture.
        // hard selects exposed block relief.
        void GroundTriangle(string s,Sample a,Sample b,Sample c,int seed,
                            bool split,bool hard=false)
        {
            bool soft=s==Grass || s==Lip || s==Fern; // Turf flag.
            V area=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area, square m.
            float length=area.Length(); // Double triangle area, square m.

            if(hard && !soft && split && fractures<11200 &&
               length>4.1f && H(seed,971)<.83f)
            {
                float u=.19f+.22f*H(seed,972),v=.2f+.19f*H(seed,973); // Interior weights.
                float w=1-u-v; // Third interior weight.
                V normal=Unit(area,Y); // Original normal.
                float shortest=Min(V.Distance(a.Point,b.Point),
                               Min(V.Distance(a.Point,c.Point),
                                   V.Distance(b.Point,c.Point))); // Shortest edge, m.
                float relief=Min(1.46f,Min(shortest*.29f,.23f*Sqrt(length))); // Relief limit, m.
                float move=relief*(.22f+.33f*H(seed,974))*
                           (H(seed,975)>.49f?1:-1); // Signed displacement, m.
                V centre=a.Point*u+b.Point*v+c.Point*w+normal*move; // Block fracture, m.
                Sample m=new Sample{
                    Point=centre,Normal=normal,Sod=-1,Wet=a.Wet*u+b.Wet*v+c.Wet*w
                }; // Interior fracture sample.
                bool brown=s==Brown || s==Rust || s==Ochre || s==Ravine; // Tuff flag.
                string shadow=move<-.62f?(brown?Ravine:Joint):s; // Hollow material.
                string light=H(seed,976)>.94f?(brown?Ochre:Ash):s; // Broken face material.
                Skin(shadow,a,b,m,false,true);
                Skin(s,b,c,m,false,true);
                Skin(light,c,a,m,false,true);
                fractures++;
                return;
            }

            if(!soft && split && !hard && chips<6600 && length>8.5f && H(seed,550)<.54f)
            {
                float u=.23f+.17f*H(seed,551),v=.24f+.15f*H(seed,552); // Interior weights.
                float w=1-u-v; // Third interior weight.
                V normal=Unit(area,Y); // Original normal.
                float amplitude=Min(.64f,.081f*Sqrt(length)); // Fracture relief, m.
                V p=a.Point*u+b.Point*v+c.Point*w+
                    normal*(amplitude*R(seed,553)); // Interior sample, m.
                Sample centre=new Sample{
                    Point=p,Normal=Unit(a.Normal*u+b.Normal*v+c.Normal*w,normal),
                    Sod=-1,Wet=a.Wet*u+b.Wet*v+c.Wet*w
                }; // Interior sample.
                Skin(s,a,b,centre,false);
                Skin(s,b,c,centre,false);
                Skin(s,c,a,centre,false);
                chips++;
                return;
            }
            Skin(s,a,b,c,soft,hard);
        }

        // source is the polygon. count is its vertex count.
        // output receives the clipped polygon. value is a track boundary, m.
        // greater selects the retained side.
        static int ClipTrack(Sample[] source,int count,Sample[] output,float value,bool greater)
        {
            if(count==0)return 0;
            int n=0; // Result vertex count.
            Sample a=source[count-1]; // Previous sample.
            bool inside=greater?a.Path>=value:a.Path<=value; // Previous membership.
            for(int i=0;i<count;i++) // i is a polygon endpoint.
            {
                Sample b=source[i]; // Current sample.
                bool next=greater?b.Path>=value:b.Path<=value; // Current membership.
                if(inside!=next)
                {
                    float t=(value-a.Path)/(b.Path-a.Path); // Intersection fraction.
                    output[n++]=BlendSample(a,b,t);
                }
                if(next)output[n++]=b;
                a=b;
                inside=next;
            }
            return n;
        }

        // s is a turf material. a,b,c are samples crossing a contour track.
        void Track(string s,Sample a,Sample b,Sample c)
        {
            const float half=.24f; // Track half-width in the distance field, m.
            Sample[] input={a,b,c}; // Original triangle.
            Sample[] first=new Sample[8],second=new Sample[8]; // Polygon buffers.
            int count=ClipTrack(input,3,first,-half,false); // Lower polygon size.
            for(int i=1;i<count-1;i++)Skin(s,first[0],first[i],first[i+1],true); // Fan index.
            count=ClipTrack(input,3,first,half,true);
            for(int i=1;i<count-1;i++)Skin(s,first[0],first[i],first[i+1],true); // Fan index.
            count=ClipTrack(input,3,first,-half,true);
            count=ClipTrack(first,count,second,half,false);
            for(int i=1;i<count-1;i++) // i is a track fan interval.
                Skin(Ochre,second[0],second[i],second[i+1],true);
        }

        // stone is a mineral key. a,b,c are ground samples.
        // seed identifies the facet. split permits fractures. track permits a path.
        // hard selects exposed cliff rock.
        void Ground(string stone,Sample a,Sample b,Sample c,int seed,bool split,
                    bool track,bool hard=false)
        {
            V p=(a.Point+b.Point+c.Point)/3; // Triangle centre, m.
            float wet=(a.Wet+b.Wet+c.Wet)/3; // Moisture fraction.
            float dry=Region(p,76,548)+.51f*Region(p,24,549); // Exposure field.
            string sod=wet>.68f?Fern:dry>.38f?Lip:Grass; // Turf material.
            bool ga=a.Sod>0,gb=b.Sod>0,gc=c.Sod>0; // Turf membership flags.
            if(ga==gb && gb==gc)
            {
                if(ga && track && Min(a.Path,Min(b.Path,c.Path))<.24f &&
                   Max(a.Path,Max(b.Path,c.Path))>-.24f)
                    Track(sod,a,b,c);
                else GroundTriangle(ga?sod:stone,a,b,c,seed,split,hard);
                return;
            }
            if(ga==gb)
            {
                Sample temp=a; // Cyclic rotation temporary.
                a=c;c=b;b=temp;
            }
            else if(ga==gc)
            {
                Sample temp=a; // Cyclic rotation temporary.
                a=b;b=c;c=temp;
            }
            Sample ab=Crossing(a,b),ac=Crossing(a,c); // Boundary samples.
            string one=a.Sod>0?sod:stone; // Isolated corner material.
            string two=a.Sod>0?stone:sod; // Paired corner material.
            GroundTriangle(one,a,ab,ac,seed,false,hard);
            GroundTriangle(two,ab,b,c,seed+1,false,hard);
            GroundTriangle(two,ab,c,ac,seed+2,false,hard);
        }

        // a,b are stations. p is a position, m.
        // lower selects lower rock. inland selects world-space moisture.
        static string Mineral(Station a,Station b,V p,bool lower,bool inland=false)
        {
            float cold=(a.Cold+b.Cold)*.5f; // Geology fraction.
            float cut=inland?Ease(.17f,.79f,Region(p,32,556)):(a.Cut+b.Cut)*.5f; // Gully fraction.
            float gate=(a.Gate+b.Gate)*.5f; // Harbour weight.
            V bed=p+new V(.23f*p.Y,0,-.34f*p.Y); // Inclined bedding position, m.
            float blend=.66f*Region(bed,83,551)+.34f*Region(bed,27,552); // Mineral field.
            float contact=cold+.13f*blend; // Geology contact fraction.
            if(a.Return || gate>.76f)return lower?Rock:blend>.12f?Rock:Ash;

            if(!inland && Exposure(a)>.45f)
            {
                float band=.56f*Region(bed,61,981)+.44f*Region(bed,23,982); // Mineral province.
                if(contact>.62f)
                {
                    if(lower)return Rock;
                    return band>.17f?Breccia:band<-.41f?Rock:Ash;
                }
                if(contact<.35f)
                {
                    if(cut>.58f || band<-.57f)return Ravine;
                    if(band>.35f)return Ochre;
                    if(band<-.18f)return Rust;
                    return Brown;
                }
            }

            if(contact>.62f)return lower?Rock:blend>.42f?Breccia:Ash;
            if(contact>.44f)return Breccia;
            if(contact>.28f)return Ochre;
            if(cut>.64f || (cut>.39f && blend<-.22f))return Ravine;
            if(blend>.36f)return Rust;
            if(blend<-.47f)return Ochre;
            return Brown;
        }

        // a,b are stations. l,r,u,v are ordered terrain samples.
        // j is the wall interval. stone is the local exposed material.
        static string CliffMaterial(Station a,Station b,Sample l,Sample r,
                                    Sample u,Sample v,int j,string stone)
        {
            if(Exposure(a)<.45f || j<5 || j>=FaceRows)return stone;
            V n=Unit(V.Cross(r.Point-l.Point,u.Point-l.Point),Y); // Local facet normal.
            V p=(l.Point+r.Point+u.Point+v.Point)*.25f; // Face centre, m.
            float sheltered=Region(p,29,983)+.58f*a.Cut; // Moisture field.
            float q=(a.Along+b.Along)*.5f; // Local chainage, m.
            float extent=Field(q/39,935)+.65f*Field(q/31,936); // Ledge grouping.
            if(n.Y>.57f && sheltered>-.13f && extent>-.28f)return Grass;
            if(n.Y>.32f && sheltered>.25f)return Moss;
            return stone;
        }

        // line is an ordered shoreline. run identifies the connected mesh.
        void Coast(List<Station> line,int run)
        {
            int count=line.Count; // Station count including terminal sample.
            bool island=line[0].Island,inner=line[0].Return; // Profile type flags.
            bool ring=island || inner; // Closed perimeter flag.
            int rows=island?23:inner?4:9; // Inland interval count.
            int last=FaceRows+rows; // Last terrain row.
            var grid=new Sample[count,last+1]; // Shared terrain samples.

            for(int i=0;i<count;i++) // i is a shore station.
            {
                Station s=line[i]; // Current station.
                float crest=FacePoint(s,FaceRows).Y; // Shared crest elevation, m.
                for(int j=0;j<=last;j++) // j is a profile row.
                {
                    V p=j<=FaceRows?FacePoint(s,j):
                        InlandPoint(s,(float)(j-FaceRows)/rows,crest); // Ground point, m.
                    grid[i,j]=new Sample{Point=p,Normal=Y,Sod=-1,Wet=s.Cut};
                }
            }

            for(int i=0;i<count;i++) // i is a shading station.
            for(int j=3;j<=last;j++) // j is a shading row.
            {
                Sample sample=grid[i,j]; // Terrain sample.
                V p=sample.Point; // World position, m.
                V n=ring && j==last?Y:TerrainNormal(grid,i,j,ring); // Shared normal.
                float inland=Ease(FaceRows,FaceRows+(island?8:4),j); // Upland weight.
                if(!inner && inland>0)
                {
                    V analytic=HillNormal(p,island); // World-space gradient normal.
                    float strength=island?.88f:.64f; // Gradient contribution.
                    n=Unit(V.Lerp(n,analytic,inland*strength),Y);
                }
                sample.Normal=n;
                float damp=Sat(.43f+.37f*Region(p,38,557)+
                               .23f*Region(p,15,558)); // Moisture fraction.
                sample.Wet=Mix(Sat(.29f+.59f*line[i].Cut+.27f*Region(p,33,553)),damp,inland);
                sample.Sod=Vegetation(line[i],p,n,j,sample.Wet);
                sample.Path=p.Y-67.8f+3.2f*Region(p,34,559)+1.4f*Region(p,15,560);
                if(ring && j==last)
                {
                    sample.Sod=.5f;
                    sample.Wet=.44f;
                }
                grid[i,j]=sample;
            }

            for(int i=0;i<count-1;i++) // i is a shoreline interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore axes.
                float cold=(a.Cold+b.Cold)*.5f; // Geology fraction.
                float cave=(a.Cave+b.Cave)*.5f; // Opening fraction.
                float gate=(a.Gate+b.Gate)*.5f; // Harbour weight.
                float width=V.Distance(a.Edge,b.Edge); // Interval width, m.
                bool exposed=Min(Exposure(a),Exposure(b))>.42f; // Outer cliff flag.
                bool shafts=!island && cold>.22f && Min(a.Wall,b.Wall)>.72f
                           && Max(a.Back,b.Back)<.75f && Max(a.Cave,b.Cave)<.13f; // Shaft flag.
                int bottom=shafts?4:9; // Last coarse lower interval.

                for(int j=0;j<bottom;j++) // j is a lower wall interval.
                {
                    Sample l=grid[i,j],r=grid[i+1,j]; // Lower edge samples.
                    Sample u=grid[i,j+1],v=grid[i+1,j+1]; // Upper edge samples.
                    V p=(l.Point+r.Point+u.Point+v.Point)*.25f; // Face centre, m.
                    string mat=Mineral(a,b,p,j>=5 && j<8); // Mineral key.
                    float shell=Region(p,17,554)+.34f*Region(p,5,555); // Shell field.
                    if(j<2)mat=Tide;
                    else if(j==2)mat=shell>.14f?Salt:Tide;
                    else if(j==3)mat=shell>.61f?Salt:cold>.5f?Rock:mat;
                    else if(j==4 && cold>.5f)mat=Rock;
                    if(j>=4 && cave>.23f)mat=j==4?Tide:Joint;
                    if(j>=5 && cold<.4f && a.Cut+b.Cut>1.12f)mat=Ravine;
                    if(j>=4 && !inner && !island && Max(a.Wall,b.Wall)<.2f)
                        mat=p.Y<.8f?Tide:Ash;
                    if(j==0)Q(Tide,l.Point,r.Point,v.Point,u.Point,f);
                    else if(j<4)
                    {
                        Tri(mat,l.Point,r.Point,v.Point,V.Zero);
                        Tri(mat,l.Point,v.Point,u.Point,V.Zero);
                    }
                    else
                    {
                        int seed=a.Seed*43+j*2; // Facet variation index.
                        bool split=cold<.55f && cave<.05f; // Fracture flag.
                        if(exposed && j>=5)mat=CliffMaterial(a,b,l,r,u,v,j,mat);
                        GroundTriangle(mat,l,r,v,seed,split,exposed && j>=5);
                        GroundTriangle(mat,l,v,u,seed+1,split,exposed && j>=5);
                    }
                }

                if(shafts)
                {
                    V[] left=new V[6],right=new V[6]; // Shared profile corners, m.
                    for(int j=0;j<6;j++) // j is a stored profile row.
                    {
                        left[j]=grid[i,j+4].Point;
                        right[j]=grid[i+1,j+4].Point;
                    }
                    float density=Mix(.72f,1.06f,Ease(.22f,.69f,cold))
                                 *Mix(1,1.23f,gate); // Relative shaft density.
                    fronts.Add(new Front{
                        A=left[1],B=right[1],C=left[4],D=right[4],
                        L=a.Edge,R=b.Edge,T=t,F=f,W=width,Left=left,Right=right,
                        Gate=gate,Mass=width*density,Seed=a.Seed,Run=run
                    });
                }

                for(int j=9;j<last;j++) // j is a rough wall or upland interval.
                {
                    dome=island;
                    Sample l=grid[i,j],r=grid[i+1,j]; // Seaward samples.
                    Sample u=grid[i,j+1],v=grid[i+1,j+1]; // Inland samples.
                    V p=(l.Point+r.Point+u.Point+v.Point)*.25f; // Patch centre, m.
                    string stone=Mineral(a,b,p,false,j>FaceRows+1); // Mineral key.
                    float moisture=(l.Wet+r.Wet+u.Wet+v.Wet)*.25f; // Moisture fraction.
                    if(moisture>.64f && j>=10 && j<17 &&
                       (l.Normal.Y+r.Normal.Y+u.Normal.Y+v.Normal.Y)>.74f)
                        stone=Moss;
                    if(exposed)stone=CliffMaterial(a,b,l,r,u,v,j,stone);
                    int seed=a.Seed*83+j*2; // Facet variation index.
                    bool split=j<=FaceRows+1 && !inner; // Fracture detail flag.
                    bool track=island && j>FaceRows+2 &&
                               Region(p,48,561)>-.48f; // Track flag.
                    bool hard=exposed && j<FaceRows; // Sharp rock flag.

                    if(ring && j==last-1)
                        Ground(stone,l,r,u,seed,false,false);
                    else if(((i+j)&1)==0)
                    {
                        Ground(stone,l,r,v,seed,split,track,hard);
                        Ground(stone,l,v,u,seed+1,split,track,hard);
                    }
                    else
                    {
                        Ground(stone,l,r,u,seed,split,track,hard);
                        Ground(stone,r,v,u,seed+1,split,track,hard);
                    }
                }
                dome=false;

                if(!ring)
                {
                    V l=grid[i,last].Point,r=grid[i+1,last].Point; // Inland edge, m.
                    V outer=Unit(V.Cross(Y,r-l),a.Near-a.Edge); // Inland normal.
                    Q(Ash,l,r,Flat(r)+Y*Bed,Flat(l)+Y*Bed,outer);
                }
                else
                {
                    V l=grid[i,0].Point,r=grid[i+1,0].Point; // Submerged edge, m.
                    Tri(Tide,a.Far+Y*Bed,r,l,-Y);
                }
            }

            if(!ring)
            {
                for(int end=0;end<2;end++) // end selects a terminal cut.
                {
                    int i=end==0?0:count-1; // Terminal station.
                    V across=Unit(line[i].Near-line[i].Edge,X); // Inland axis.
                    V f=V.Cross(across,Y)*(end==0?-1:1); // Cut direction.
                    for(int j=1;j<last;j++) // j is a terminal profile interval.
                    {
                        V a=grid[i,j].Point,b=grid[i,j+1].Point; // Upper edge, m.
                        V c=Flat(b)+Y*Bed,d=Flat(a)+Y*Bed; // Submerged edge, m.
                        Q(j<4?Tide:Ash,a,b,c,d,f);
                    }
                }
            }
            if(island)Outcrops(grid,last);
        }

        // grid is the island terrain. last is the summit row index.
        // Each outcrop starts on an actual dome triangle and penetrates the turf.
        void Outcrops(Sample[,] grid,int last)
        {
            V[] sites={
                P(1030,550),P(1058,515),P(1092,501),P(1134,511),
                P(1179,528),P(1210,562),P(1190,603),P(1158,634),
                P(1107,639),P(1060,615),P(1080,564),P(1146,574)
            }; // Desired outcrop centres, world m.

            for(int k=0;k<sites.Length;k++) // k is an outcrop group.
            {
                int seed=408000+k*79; // Outcrop variation index.
                float best=float.MaxValue; // Best squared plan distance, square m.
                V centre=Summit; // Actual rooted centre, m.
                for(int i=0;i<grid.GetLength(0)-1;i++) // i is a perimeter station.
                for(int j=FaceRows+3;j<last-1;j++) // j is an island upland row.
                {
                    V a=grid[i,j].Point,b=grid[i+1,j].Point; // Outer edge, m.
                    V c=grid[i,j+1].Point,d=grid[i+1,j+1].Point; // Inner edge, m.
                    V p=((i+j)&1)==0?(a+b+d)/3:(a+b+c)/3; // Surface triangle centre, m.
                    float distance=V.DistanceSquared(Flat(p),sites[k]); // Plan error, square m.
                    if(distance<best)
                    {
                        best=distance;
                        centre=p;
                    }
                }

                float width=3.3f+8.2f*H(seed,1); // Overall outcrop width, m.
                float bearing=Turn*H(seed,2); // Long axis bearing, radians.
                V t=Rad(bearing),f=V.Cross(Y,t); // Horizontal outcrop axes.
                int blocks=3+(int)(4*H(seed,3)); // Interlocking block count.
                for(int j=0;j<blocks;j++) // j is a rock block.
                {
                    float at=(j+.5f)/blocks-.5f; // Along-ridge fraction.
                    float half=width*(.15f+.13f*H(seed,j+4)); // Block half-width, m.
                    float depth=half*(.53f+.43f*H(seed,j+14)); // Block half-depth, m.
                    float rise=.66f+.245f*width*(.55f+.45f*H(seed,j+24)); // Exposed rise, m.
                    V p=centre+t*(at*width*.79f)+f*(depth*.46f*R(seed,j+34)); // Block centre, m.
                    float ground=IslandHigh(Flat(p))-IslandHigh(Flat(centre)); // Slope correction, m.
                    p.Y=centre.Y+ground-.24f;
                    Boulder(p,t,f,half,depth,rise,seed+j,
                            H(seed,j+44)>.66f?Breccia:Ravine);
                }
            }
        }

        // p is a world point, m. Result is signed distance outside land, m.
        static float Outside(V p)
        {
            V q=Flat(p); // Horizontal test point, m.
            float best=float.MaxValue; // Minimum signed distance, m.
            foreach(V[] polygon in NeedleSound.Map.Land) // polygon is a land boundary, m.
            {
                best=Min(best,BellWater.Gap(q,polygon));
                if(best<0)break;
            }
            return best;
        }

        // p is a proposed position, m. safe is a shore anchor, m.
        static V Confine(V p,V safe)
        {
            if(Outside(p)<=1.94f)return p;
            float lo=0,hi=1; // Admissible interpolation interval.
            for(int i=0;i<10;i++) // i is a bisection iteration.
            {
                float m=(lo+hi)*.5f; // Trial fraction.
                if(Outside(V.Lerp(safe,p,m))<1.86f)lo=m;
                else hi=m;
            }
            V q=V.Lerp(safe,p,lo); // Confined point, m.
            q.Y=p.Y;
            return q;
        }

        // a,b,c,d are ordered face corners, m. f is the outward direction.
        // phase is horizontal stain phase, repeats. reach is runoff length, m.
        // na,nb,nc,nd are optional shading normals.
        void Streak(V a,V b,V c,V d,V f,float phase,float reach,
                    V na=default,V nb=default,V nc=default,V nd=default)
        {
            float width=Max(.04f,(V.Distance(a,b)+V.Distance(c,d))*.5f); // Face width, m.
            float h=Max(.05f,((d.Y-a.Y)+(c.Y-b.Y))*.5f); // Wall height, m.
            float scale=Min(.925f,h/Max(1.4f,reach)); // Vertical texture fraction.
            UV ua=new UV(phase,.96f-scale); // Lower left, repeats.
            UV ub=new UV(phase+width/7.6f,.96f-scale); // Lower right, repeats.
            UV uc=new UV(phase+width/7.6f,.96f); // Upper right, repeats.
            UV ud=new UV(phase,.96f); // Upper left, repeats.
            T(Birds,a,b,c,f,ua,ub,uc,na,nb,nc);
            T(Birds,a,c,d,f,ua,uc,ud,na,nc,nd);
        }

        // front is a wall interval. count is its number of foreground shafts.
        void Backing(Front front,int count)
        {
            int facets=MaxI(2,2*count); // Rear facet count.
            V[,] grid=new V[4,facets+1]; // Backing section rows, m.
            V[] left=front.Left,right=front.Right; // Shared profile corners, m.

            for(int k=0;k<=facets;k++) // k is a rear facet corner.
            {
                int id=front.Seed*29+k; // Rear shaft variation index.
                float t=(float)k/facets; // Interval fraction.
                if(k>0 && k<facets)t+=.19f*R(id,801)/facets;
                float bulge=(k&1)==0?.055f+.09f*H(id,802):
                            .43f+.26f*H(id,803); // Rear projection, m.
                float skew=.13f*R(id,804); // Rear lean, m.
                for(int j=0;j<4;j++) // j is a vertical backing row.
                {
                    V p=V.Lerp(left[j+1],right[j+1],t); // Backing point, m.
                    if(k==0)p=left[j+1];
                    else if(k==facets)p=right[j+1];
                    else
                    {
                        float u=j/3f; // Vertical fraction.
                        float outward=bulge*(.84f+.16f*H(id,805+j)); // Relief, m.
                        p+=front.F*outward+front.T*(skew*u);
                        if(j==1 || j==2)p.Y+=.34f*R(id,811+j);
                        if(j==3)p.Y-=.22f+.83f*H(id,815);
                    }
                    grid[j,k]=p;
                }
            }

            Tri(Rock,left[0],right[0],grid[0,facets],V.Zero);
            Tri(Ash,grid[3,0],right[5],left[5],V.Zero);

            for(int k=0;k<facets;k++) // k is a rear facet interval.
            {
                int id=front.Seed*29+k; // Facet variation index.
                Tri(Rock,left[0],grid[0,k+1],grid[0,k],V.Zero);
                string cap=H(id,817)>.72f?Moss:Ash; // Contact material.
                Tri(cap,grid[3,k],grid[3,k+1],right[5],V.Zero);
                for(int j=0;j<3;j++) // j is a rear wall interval.
                {
                    V a=grid[j,k],b=grid[j,k+1]; // Lower edge, m.
                    V c=grid[j+1,k+1],d=grid[j+1,k]; // Upper edge, m.
                    string mat=(k&1)==0?Rock:H(id,818)>.74f?Joint:Ash; // Rear mineral.
                    if(j==2 && front.Gate>.42f && H(id/3,819)>.72f)
                        Streak(a,b,c,d,V.Zero,front.Seed*.27f+k*.12f,6.6f);
                    else Q(mat,a,b,c,d,V.Zero);
                }
            }
        }

        // p is a turf root centre, m. t,f are horizontal unit axes.
        // size is the tuft scale, m. seed identifies the clump.
        void Tuft(V p,V t,V f,float size,int seed)
        {
            V a=p-t*(size*.64f)-Y*.046f; // First root, m.
            V b=p+t*(size*.62f)-Y*.046f; // Second root, m.
            V c=p-f*(size*.52f)-Y*.068f; // Rear root, m.
            V d=p+Y*(size*(.68f+.44f*H(seed,820)))+
                t*(size*.34f*R(seed,821))+f*(size*.26f); // Tip, m.
            Tetra(H(seed,822)>.68f?Lip:Grass,a,b,c,d);
        }

        // a,b are backing foot and upper contact, m. t,f are shore axes.
        // edge is the chart anchor, m. width is natural spacing, m.
        // id,bundle are variation indices. height is surviving height fraction.
        // joints is fracture count. index is within-bundle position.
        // gate is harbour influence, fraction.
        void Column(V a,V b,V t,V f,V edge,float width,int id,int bundle,
                    float height,int joints,int index,float gate)
        {
            const int sides=5; // Polygon side count.
            float moisture=Region(a,16,652)+.29f*R(id,653)+.23f*gate; // Ledge moisture.
            float nest=Region(b,9,823)+.31f*R(id,824)+.34f*gate; // Colony field.
            bool green=moisture>.12f && height<.975f; // Vegetated top flag.
            bool white=height>.48f && nest>.53f; // Stained upper face flag.
            bool lip=green || white; // Extra cap section flag.
            int rows=2*joints+2+(lip?1:0); // Section ring count.
            V[,] ring=new V[rows,sides]; // Closed section corners, m.
            float[] level=new float[rows]; // Relative section elevations.
            float full=Max(3.8f,b.Y-a.Y); // Unbroken wall height, m.
            float crown=a.Y+full*height; // Cap elevation, m.
            float origin=Min(-.42f,a.Y-3.45f); // Buried foot elevation, m.
            float tall=crown-origin; // Solid height, m.
            float lean=R(bundle,601)*Min(3.75f,full*.095f); // Bundle lean, m.
            float bow=R(bundle,602)*Min(2.15f,full*.062f); // Bundle bow, m.
            float bend=.18f+.69f*H(bundle,603); // Seaward bow, m.
            float taper=.93f+.12f*H(id,604); // End width multiplier.
            float half=width*(.56f+.105f*H(id,605)); // Shaft half-width, m.
            float relief=1.03f+.26f*H(bundle,606)
                        +((index&1)==0?.23f:-.23f)+.12f*R(id,607); // Front relief, m.
            float depth=.54f+.36f*H(id,608); // Exposed facet depth, m.
            float left=.40f+.27f*H(id,609),right=.36f+.31f*H(id,610); // Bevel fractions.
            float skew=.12f*R(id,611); // Front skew, m.
            float tilt=.038f*R(id,612); // Section twist fraction.

            level[0]=0;
            level[rows-1]=1;
            for(int j=0;j<joints;j++) // j is a cross fracture.
            {
                float h=(j+1+.32f*R(id,620+j))/(joints+1); // Joint elevation fraction.
                float gap=Min(.025f,(.044f+.079f*H(id,631+j))/tall); // Thickness fraction.
                level[1+2*j]=h-gap*.5f;
                level[2+2*j]=h+gap*.5f;
            }
            if(lip)
            {
                float drop=green?.24f+.37f*H(id,825):1.7f+2.4f*H(id,826); // Cap band depth, m.
                level[rows-2]=Max((1+level[rows-3])*.5f,1-drop/tall);
            }

            for(int j=0;j<rows;j++) // j is a section ring.
            {
                float h=level[j]; // Relative shaft elevation.
                float y=origin+tall*h; // Section elevation, m.
                float u=Sat((y-a.Y)/full); // Unbroken wall fraction.
                float curve=4*u*(1-u); // Bow weight.
                bool cut=j>0 && j<=2*joints && (j&1)==1; // Recessed lip flag.
                float seam=cut?.043f+.032f*H(id,640+j):0; // Fracture retreat, m.
                float scale=Mix(1,taper,h)*(cut?.959f:1); // Section scale.
                float w=half*scale; // Section half-width, m.
                float drift=lean*u+bow*curve+.09f*R(id,650)*u; // Lateral drift, m.
                V centre=Flat(V.Lerp(a,b,u))+t*drift+
                         f*(relief+bend*curve-seam)+Y*y; // Section centre, m.
                float change=tilt*curve; // Section skew, fraction.
                V back=centre-f*(relief+2.32f+bend*curve); // Buried corner, m.
                ring[j,0]=centre-t*w-f*(depth*.47f);
                ring[j,1]=centre-t*(w*(left+change))+f*(depth*.53f+skew);
                ring[j,2]=centre+t*(w*(right-change))+f*(depth*.49f-skew);
                ring[j,3]=centre+t*w-f*(depth*.48f);
                ring[j,4]=back+t*(w*.08f*R(id,651));

                if(j==0 || j==rows-1 || V.Distance(Flat(centre),edge)<3.2f)
                {
                    for(int k=0;k<sides;k++) // k is a section corner.
                        ring[j,k]=Confine(ring[j,k],edge);
                }
            }

            string cap=green?Grass:white?Chalk:moisture>-.19f?Moss:
                       H(id,654)>.54f?Ash:Rock; // Cap material.
            string principal=id%23==0?Breccia:Rock; // Principal basalt material.

            for(int j=0;j<rows-1;j++) // j is a shaft interval.
            {
                bool joint=j<2*joints && (j&1)==1; // Fracture flag.
                bool fringe=lip && j==rows-2; // Terminal ledge flag.
                for(int k=0;k<sides;k++) // k is a shaft facet.
                {
                    int n=(k+1)%sides; // Wrapped section corner.
                    V l=ring[j,k],r=ring[j,n]; // Lower edge, m.
                    V u=ring[j+1,k],v=ring[j+1,n]; // Upper edge, m.
                    V outward=V.Cross(Flat(r-l),Y); // Outward direction.
                    string mat=joint?Joint:k>=3?Rock:principal; // Facet material.
                    if(!joint && k==0 && H(id,656)>.77f)mat=Joint;
                    if(joint && moisture>.37f && j>rows/2)mat=Moss;
                    if(fringe && green && k<3)mat=k==1?Grass:Moss;
                    bool wash=white && k<3 &&
                              (fringe && !green || green && j==rows-3); // Runoff flag.
                    if(wash)Streak(l,r,v,u,outward,H(id,827)+k*.119f,4.6f);
                    else Q(mat,l,r,v,u,outward);
                }
            }

            for(int k=1;k<sides-1;k++) // k is a cap fan interval.
            {
                Tri(cap,ring[rows-1,0],ring[rows-1,k],ring[rows-1,k+1],Y);
                Tri(Tide,ring[0,0],ring[0,k+1],ring[0,k],-Y);
            }

            if(green && H(id,828)<.57f+.33f*gate)
            {
                V p=ring[rows-1,0]*.23f+ring[rows-1,1]*.39f+
                    ring[rows-1,2]*.38f; // Root on cap triangle, m.
                if(Outside(p)<1.22f)
                    Tuft(p,t,f,Min(.48f,.22f+.25f*H(id,829)),id);
            }
        }

        // p is a buried centre, m. t,f are horizontal axes.
        // w,d are half-spans, m. top is cap elevation, m.
        // seed is a variation index. fallen selects a toppled fragment.
        void Fragment(V p,V t,V f,float w,float d,float top,int seed,bool fallen)
        {
            const int n=5; // Polygon side count.
            V[] low=new V[n],high=new V[n]; // End section corners, m.
            float phase=Turn*H(seed,670); // Bearing, radians.
            float tilt=fallen?.25f*R(seed,671):.072f*R(seed,671); // Cap gradient.
            float baseY=Min(p.Y,top-.58f); // Buried base elevation, m.
            float taper=.84f+.15f*H(seed,672); // Cap scale.
            V shift=fallen?t*(w*.14f)+f*(d*.13f):t*(w*.044f); // End shift, m.
            V anchor=Flat(p); // Plan centre, m.
            string side=top<1.58f?Tide:H(seed,673)>.82f?Ash:Rock; // Side material.
            string cap=top<1.74f?Salt:H(seed,674)>.56f?Moss:
                       H(seed,675)>.48f?Ash:Rock; // Cap material.

            for(int i=0;i<n;i++) // i is a polygon corner.
            {
                float a=phase+Turn*i/n+.095f*R(seed,680+i); // Bearing, radians.
                V arm=t*(w*Cos(a))+f*(d*Sin(a)); // Section offset, m.
                low[i]=anchor+arm+Y*baseY;
                high[i]=anchor+arm*taper+shift+Y*(top+tilt*V.Dot(arm,t));
            }
            for(int i=0;i<n;i++) // i is a solid side.
            {
                int k=(i+1)%n; // Next corner index.
                V normal=Flat((low[i]+low[k])*.5f-anchor); // Outward direction.
                Q(side,low[i],low[k],high[k],high[i],normal);
            }
            for(int i=1;i<n-1;i++) // i is a cap fan interval.
            {
                Tri(cap,high[0],high[i],high[i+1],Y);
                Tri(Tide,low[0],low[i+1],low[i],-Y);
            }
        }

        // site is a shaft foot. level is the stair index from the sea.
        // seed is a variation index. fallen selects a detached block.
        void HeapStone(Foot site,int level,int seed,bool fallen)
        {
            float fraction=fallen?.18f+.26f*H(seed,700):
                           .37f+.175f*level+.038f*R(seed,701); // Shelf fraction.
            V p=V.Lerp(Flat(site.Edge),Flat(site.Base),fraction); // Shelf anchor, m.
            p+=site.T*(site.W*.37f*R(seed,702));
            float w=Min(1.03f,site.W*(.43f+.25f*H(seed,703))); // Half-width, m.
            float d=.54f+.34f*H(seed,704); // Half-depth, m.
            float top=1.47f+level*(1.13f+.51f*site.Loss)
                     +.61f*H(seed,705)+.83f*site.Loss; // Cap elevation, m.
            float angle=.28f*R(seed,706); // Section rotation, radians.
            if(fallen)
            {
                w=.68f+.54f*H(seed,707);
                d=.35f+.26f*H(seed,708);
                top=.89f+.78f*H(seed,709);
                angle=Turn*H(seed,710);
            }
            V t=site.T*Cos(angle)+site.F*Sin(angle); // Rotated tangent.
            V f=site.F*Cos(angle)-site.T*Sin(angle); // Rotated outward axis.
            if(Outside(p)>.43f)return;
            Fragment(p-Y*.52f,t,f,w,d,top,seed,fallen);
        }

        // Allocate complete backing intervals before adding independent solids.
        void Columns()
        {
            float mass=0; // Total effective wall length, m.
            foreach(Front front in fronts)mass+=front.Mass; // front is a wall interval.
            if(mass<=0)return;

            int allowance=MaxI(0,Target-triangles-2*fronts.Count); // Detail triangle budget.
            int desired=MaxI(1,(int)(allowance*.831f/108f)); // Planned shaft count.
            int[] counts=new int[fronts.Count]; // Foreground shafts per interval.
            float carry=.5f; // Fractional allocation accumulator.
            for(int i=0;i<fronts.Count;i++) // i is a backing interval.
            {
                Front front=fronts[i]; // Current backing interval.
                carry+=front.Mass*desired/mass;
                counts[i]=(int)Floor(carry);
                carry-=counts[i];
                Backing(front,counts[i]);
            }

            int serial=0; // Completed shaft count.
            int remaining=0; // Columns remaining in the bundle.
            int bundle=0,index=0; // Bundle seed and local column index.
            int previous=-1; // Previous mesh identifier.
            V end=V.Zero; // Previous shore endpoint, m.
            float survival=1; // Shared remaining height fraction.

            for(int i=0;i<fronts.Count;i++) // i is a foreground interval.
            {
                Front front=fronts[i]; // Current backing interval.
                if(front.Run!=previous || V.DistanceSquared(front.L,end)>.01f)
                    remaining=0;
                previous=front.Run;
                end=front.R;
                int count=counts[i]; // Foreground shaft count.
                if(count<=0)continue;
                float[] widths=new float[count]; // Relative shaft widths.
                float total=0; // Total width weight.
                for(int m=0;m<count;m++) // m is a spacing index.
                {
                    widths[m]=.59f+.82f*H(front.Seed*13+m,711);
                    total+=widths[m];
                }
                float start=0; // Left interval fraction.
                for(int m=0;m<count;m++) // m is a natural shaft.
                {
                    int id=210000+serial; // Stable variation index.
                    if(remaining==0)
                    {
                        bundle=id*7+31;
                        remaining=3+(int)(10*H(bundle,712));
                        index=0;
                        float loss=H(bundle,713); // Bundle break sample.
                        survival=loss<.30f?.355f+.36f*H(bundle,714):
                                 loss<.51f?.77f+.13f*H(bundle,715):
                                 .947f+.052f*H(bundle,716);
                    }

                    float stop=m==count-1?1:start+widths[m]/total; // Right fraction.
                    float t=(start+stop)*.5f; // Centre fraction.
                    float w=front.W*(stop-start); // Natural spacing, m.
                    V a=V.Lerp(front.A,front.B,t),b=V.Lerp(front.C,front.D,t); // Backing, m.
                    V edge=V.Lerp(front.L,front.R,t); // Shore anchor, m.
                    float h=Max(.327f,Min(1.025f,survival+
                            .044f*R(id,717)+.025f*R(id,718))); // Remaining height fraction.
                    int cycle=serial/4; // Fracture distribution group.
                    int joints=2+((serial+(int)(4*H(cycle,719)))&3); // Fracture count.
                    int cost=30+20*joints; // Maximum closed shaft and tuft cost.
                    if(triangles+cost<=Limit)
                    {
                        Column(a,b,front.T,front.F,edge,w,id,bundle,h,joints,index,front.Gate);
                        feet.Add(new Foot{
                            Edge=edge,Base=a,T=front.T,F=front.F,W=w,Id=id,
                            Loss=Sat((1-survival)*1.8f)
                        });
                    }
                    serial++;
                    remaining--;
                    index++;
                    start=stop;
                }
            }

            int available=MaxI(0,(Target-triangles)/16); // Complete fragment allowance.
            int sites=feet.Count; // Heap site count.
            if(sites==0)return;
            float expected=0; // Total relative heap density.
            for(int i=0;i<sites;i++) // i is a heap site.
            {
                Foot site=feet[i]; // Shaft foot.
                expected+=.48f+.8f*site.Loss+.55f*Ease(-.2f,.7f,Field(i/6.3f,725));
            }
            float accumulator=.37f; // Fractional heap accumulator.
            for(int i=0;i<sites;i++) // i is a heap site.
            {
                Foot site=feet[i]; // Shaft foot.
                float weight=.48f+.8f*site.Loss+
                             .55f*Ease(-.2f,.7f,Field(i/6.3f,725)); // Local heap weight.
                accumulator+=available*weight/Max(1,expected);
                int n=(int)Floor(accumulator); // Planned fragments here.
                accumulator-=n;
                for(int k=0;k<n && triangles+16<=Target;k++) // k is a fragment.
                {
                    int seed=site.Id*11+k; // Fragment seed.
                    int step=(k+(int)(3*H(site.Id/3,726)))%3; // Stair level.
                    bool fallen=H(seed,727)<.25f || k>=3; // Detached fragment flag.
                    HeapStone(site,step,seed,fallen);
                }
            }
        }

        // p is a rock centre, m. a,b are horizontal unit axes.
        // w,d,h are half-width, half-depth and height, m.
        // seed is a variation index. material is a surface key.
        void Boulder(V p,V a,V b,float w,float d,float h,int seed,string material)
        {
            const int count=5; // Rock side count.
            V[] lower=new V[count],upper=new V[count]; // Rock corners, m.
            float phase=Turn*H(seed,103); // Rotation, radians.
            V cap=p+Y*(h*.91f); // Upper centre, m.
            V bottom=p-Y*(h*.65f); // Lower centre, m.
            for(int i=0;i<count;i++) // i is a plan corner.
            {
                float angle=phase+Turn*i/count+.13f*R(seed,i); // Bearing, radians.
                V arm=(a*(Cos(angle)*w)+b*(Sin(angle)*d))*
                      (.82f+.18f*H(seed,i+17)); // Offset, m.
                lower[i]=bottom+arm;
                upper[i]=p+arm*(.59f+.29f*H(seed,i+25))+
                         Y*h*(.52f+.35f*H(seed,i+31));
            }
            for(int i=0;i<count;i++) // i is a solid side.
            {
                int k=(i+1)%count; // Wrapped corner index.
                V f=Flat((lower[i]+lower[k])*.5f-p); // Outward direction.
                Q(material,lower[i],lower[k],upper[k],upper[i],f);
                Tri(material,cap,upper[i],upper[k],Y);
                Tri(material,bottom,lower[k],lower[i],-Y);
            }
        }

        // line is an ordered coast profile list.
        void Talus(List<Station> line)
        {
            for(int i=0;i<line.Count-1;i++) // i is a shoreline interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding stations.
                int seed=82000+a.Seed; // Rockfall seed.
                float group=Ease(-.54f,.74f,Field(a.Along/18,730)); // Rockfall grouping.
                float chance=.19f+.48f*group+.19f*a.Cut; // Fragment probability.
                if(H(seed,1)>chance || a.Cave>.26f)continue;
                V edge=V.Lerp(a.Edge,b.Edge,.18f+.64f*H(seed,2)); // Shore anchor, m.
                V en=ChartedWater.EN(edge); // Chart coordinates, m.
                if(en.X<220 && Abs(en.Z-300)<27)continue;
                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore axes.
                float size=.46f+.87f*H(seed,3); // Footprint radius, m.
                float offset=.08f+.39f*H(seed,4); // Seaward offset, m.
                float height=.67f+1.61f*H(seed,5); // Fragment height, m.
                V p=edge+f*offset-Y*.23f; // Rock centre, m.
                string stone=H(seed,6)>.81f?Salt:Tide; // Intertidal material.
                Boulder(p,t,f,size,size*.76f,height,seed,stone);
            }
        }

        // s is a charted needle. Result is the original collision sampling count.
        static int OuterCount(ChartedWater.Stack s)=>
            MaxI(18,(int)Ceiling(Turn*s.Radius/2.72f));

        // s is a charted needle. Result is its waterline outline, world m.
        public static V[] Rim(ChartedWater.Stack s)
        {
            int count=OuterCount(s)*4; // Waterline sample count.
            V[] ring=new V[count]; // Exact-radius waterline samples, m.
            for(int i=0;i<count;i++) // i is a perimeter sample.
                ring[i]=s.Point+Rad(Turn*i/count)*s.Radius;
            return ring;
        }

        // a,b are compass bearings, radians.
        static float AngleGap(float a,float b)=>Abs(Atan2(Sin(a-b),Cos(a-b)));

        // angle,axis are bearings, radians. width is angular half-width, radians.
        static float Notch(float angle,float axis,float width)=>
            1-Ease(.12f,1,AngleGap(angle,axis)/width);

        struct StackStyle
        {
            internal float A,B;      // Principal half-spans, radius fractions.
            internal float Lean;     // Crown displacement, radius fraction.
            internal float Split;    // Summit cleft depth, height fraction.
            internal float Skew;     // Cross-summit gradient, height fraction.
            internal float Bearing;  // Principal bearing, radians.
            internal float Shoulder; // Main shoulder height fraction.
            internal bool GreenTop;  // Summit grass flag.

            // a,b are plan fractions. lean is a displacement fraction.
            // split,skew are height fractions. bearing is in radians.
            // shoulder is a height fraction. grass selects summit vegetation.
            internal StackStyle(float a,float b,float lean,float split,float skew,
                                float bearing,float shoulder,bool grass)
            {
                A=a;B=b;Lean=lean;Split=split;Skew=skew;
                Bearing=bearing;Shoulder=shoulder;GreenTop=grass;
            }
        }

        static readonly StackStyle[] Styles={
            new StackStyle(.84f,.48f,.19f,.045f,.135f,.38f,.58f,false),
            new StackStyle(.81f,.72f,-.08f,.305f,.045f,1.19f,.73f,false),
            new StackStyle(.88f,.79f,.045f,.018f,.058f,2.71f,.47f,true),
            new StackStyle(.73f,.56f,-.18f,.085f,.177f,1.83f,.65f,true),
            new StackStyle(.79f,.64f,.11f,.245f,-.083f,.87f,.53f,false),
            new StackStyle(.84f,.44f,-.19f,.034f,-.151f,2.29f,.77f,false),
            new StackStyle(.88f,.73f,.035f,.055f,.092f,.13f,.42f,true),
            new StackStyle(.76f,.69f,.14f,.193f,.114f,2.97f,.67f,false)
        }; // Per-needle geological proportions and orientation.

        // x,z are local coordinates in radius fractions.
        // style identifies the crown. seed is a variation index.
        static float SummitShape(float x,float z,StackStyle style,int seed)
        {
            float valley=Abs(x+.15f*z-.065f); // Split distance, radius fraction.
            float cleft=style.Split*(1-Ease(.032f,.25f,valley)); // Cleft depth fraction.
            float blocks=.051f*LandNoise(x*4.7f,z*4.7f,seed+110)
                        +.024f*LandNoise(x*11.1f,z*11.1f,seed+111); // Crown relief.
            float scarp=.095f*Ease(.25f,.52f,z+.32f*x); // Secondary shoulder drop.
            float rim=.075f*Ease(.38f,.9f,Sqrt(x*x+z*z)); // Edge erosion fraction.
            return .935f+style.Skew*x+blocks-cleft-scarp-rim;
        }

        // a,b,c,d are tetrahedron vertices, m. s is a material key.
        void Tetra(string s,V a,V b,V c,V d)
        {
            V centre=(a+b+c+d)*.25f; // Interior point, m.
            Tri(s,a,b,c,(a+b+c)/3-centre);
            Tri(s,a,d,b,(a+d+b)/3-centre);
            Tri(s,b,d,c,(b+d+c)/3-centre);
            Tri(s,c,d,a,(c+d+a)/3-centre);
        }

        // p is a ledge contact or flight centre, m. f is a unit heading.
        // seed is a pose index. flying selects the open-wing pose.
        void Gannet(V p,V f,int seed,bool flying)
        {
            if(birdCount>=BirdLimit)return;
            V t=V.Cross(Y,f); // Wing direction.
            V o=p+Y*(flying?0:.153f); // Body centre, m.
            float bank=flying?.38f*R(seed,756):0; // Wing bank, radians.
            V span=t*Cos(bank)+Y*Sin(bank); // Banked unit span.
            V back=o-f*.38f,front=o+f*.32f+Y*(flying?.03f:.14f); // Body ends, m.
            V left=o-t*.123f+Y*.044f,right=o+t*.123f+Y*.044f; // Shoulders, m.
            V belly=o-Y*.13f; // Breast point, m.
            Tetra(Feather,back,front,left,belly);
            Tetra(Feather,back,right,front,belly);
            Tetra(Feather,left,right,front,back);
            V beak=o+f*.52f+Y*(flying?.032f:.16f); // Bill tip, m.
            Tetra(Feather,front+Y*.062f,front-t*.056f-Y*.039f,
                  front+t*.056f-Y*.039f,beak);
            for(int side=0;side<2;side++) // side selects a wing.
            {
                float sign=side==0?-1:1; // Wing direction sign.
                V arm=span*sign; // Outward wing axis.
                if(flying)
                {
                    V root=o+arm*.06f; // Wing root, m.
                    V elbow=o+arm*.61f+f*.028f+Y*.062f; // Elbow, m.
                    V tip=o+arm*.9f-f*.122f-Y*.047f; // Primary tip, m.
                    V trailing=o+arm*.48f-f*.178f+Y*.022f; // Trailing edge, m.
                    Tetra(Feather,root+f*.15f,root-f*.205f,elbow,trailing-Y*.024f);
                    Tetra(Wing,elbow,trailing-Y*.024f,tip,elbow-f*.053f-Y*.024f);
                }
                else
                {
                    V root=o+arm*.105f+f*.14f; // Folded root, m.
                    V tail=o-f*.38f+arm*.041f; // Folded primary tip, m.
                    Tetra(Wing,root,tail,o+arm*.139f-f*.11f,
                          o+arm*.081f-f*.13f+Y*.116f);
                }
            }
            birdCount++;
        }

        struct Break
        {
            internal float Angle; // Buttress centre bearing, radians.
            internal float Width; // Angular half-width, radians.
            internal float Depth; // Radial step, m.
            internal float Tilt; // Additional local rise, m per radian.
            internal int Course; // Geological course index.
            internal bool Shoulder; // Broad grass-bearing shelf flag.
            internal bool Overhang; // Undercut lip flag.
        }

        // angle is a radial bearing, radians. seed is a stack variation index.
        static float StackCrack(float angle,int seed)
        {
            float crack=0; // Maximum cleft depth, radius fraction.
            for(int k=0;k<7;k++) // k is a persistent vertical fracture.
            {
                float bearing=Turn*(k+.13f+.71f*H(seed,k+31))/7; // Bearing, radians.
                float width=.076f+.156f*H(seed,k+51); // Angular half-width, radians.
                float depth=.084f+.142f*H(seed,k+71); // Depth, radius fraction.
                crack=Max(crack,depth*Notch(angle,bearing,width));
            }
            return crack;
        }

        // s is a charted stack. seed determines the rockfall locations.
        void StackApron(ChartedWater.Stack s,int seed)
        {
            int count=OuterCount(s)*2; // Candidate apron fragments.
            for(int i=0;i<count;i++) // i is a rockfall site.
            {
                float a=Turn*(i+.26f*R(seed,i+810))/count; // Bearing, radians.
                V f=Rad(a),t=V.Cross(Y,f); // Radial and tangential axes.
                float group=LandNoise(f.X*3.8f,f.Z*3.8f,seed+811); // Rockfall grouping.
                if(H(seed,i+820)>.66f+.27f*group)continue;
                float w=.62f+.81f*H(seed,i+910); // Tangential half-width, m.
                float d=.51f+.76f*H(seed,i+1010); // Radial half-width, m.
                float h=1.03f+1.63f*H(seed,i+1110)+.39f*group; // Rock height, m.
                float range=s.Radius-.45f+.72f*H(seed,i+1210); // Anchor radius, m.
                V p=s.Point+f*range-Y*.21f; // Buried rock centre, m.
                Boulder(p,t,f,w,d,h,seed*3+i,H(seed,i+1310)>.74f?Rock:Tide);
            }
        }

        // angle is a bearing, radians. style is the geological plan.
        // seed is the variation index. ray is a perimeter index.
        static float CrownRadius(float angle,StackStyle style,int seed,int ray)
        {
            V f=Rad(angle),axis=Rad(style.Bearing); // Ray and principal unit axes.
            float x=V.Dot(f,axis),z=V.Dot(f,V.Cross(Y,axis)); // Local direction components.
            float ax=Abs(x),az=Abs(z); // Absolute local components.
            float slab=Min(style.A/Max(.01f,ax),style.B/Max(.01f,az)); // Box radius fraction.
            float diagonal=.91f/(.76f*ax+.83f*az+.001f); // Clipped corner radius fraction.
            float shape=Min(.948f,Min(slab,diagonal)); // Block footprint fraction.
            float rib=.091f*LandNoise(x*4.3f,z*4.3f,seed+10)
                     +.041f*LandNoise(x*9.2f,z*9.2f,seed+11)
                     +.013f*R(seed,ray+200); // Persistent rib relief.
            float shoulder=Ease(-.37f,.53f,LandNoise(x*2.7f,z*2.7f,seed+93)); // Retreat weight.
            float cut=.11f*shoulder+.032f*H(seed,ray+300); // Crown retreat fraction.
            return Max(.235f,Min(.965f,shape+rib+style.Lean*x-
                       StackCrack(angle,seed)-cut));
        }

        // seed identifies the stack. courses is its bedding interval count.
        // style supplies the main shoulder elevation. index selects its side.
        static List<Break> StackBreaks(int seed,int courses,StackStyle style,int index)
        {
            var result=new List<Break>(); // Local fracture events.
            int buttresses=6+(index%3); // Major rock buttress count.
            for(int b=0;b<buttresses;b++) // b is a buttress.
            {
                int id=seed+211*b; // Buttress seed.
                float angle=Turn*(b+.19f+.54f*H(id,101))/buttresses; // Bearing, radians.
                int count=3+(int)(5*H(id,102)); // Short ledges on this buttress.
                float offset=H(id,103); // Independent course phase.
                for(int k=0;k<count;k++) // k is a local ledge.
                {
                    float u=(k+.19f+.62f*H(id,k+110))/count; // Nominal height fraction.
                    float phase=Frac(u+.23f*offset); // Independent fracture phase.
                    int course=1+(int)(phase*(courses-2)); // Selected bedding course.
                    result.Add(new Break{
                        Angle=angle+.14f*R(id,k+120),
                        Width=.19f+.28f*H(id,k+130),
                        Depth=1.03f+2.01f*H(id,k+140),
                        Tilt=.82f*R(id,k+150),
                        Course=MaxI(1,MinI(courses-2,course)),
                        Shoulder=false,
                        Overhang=H(id,k+160)>.56f
                    });
                }
            }

            int broad=1+(index%2); // Major shoulder count.
            for(int k=0;k<broad;k++) // k is a major shoulder.
            {
                float elevation=k==0?Min(.74f,Max(.32f,style.Shoulder)):
                                .34f+.27f*H(seed,170); // Shoulder height fraction.
                result.Add(new Break{
                    Angle=style.Bearing+.71f+index*1.927f+k*2.67f,
                    Width=.61f+.26f*H(seed,k+171),
                    Depth=3.1f+.84f*H(seed,k+174),
                    Tilt=.54f*R(seed,k+176),
                    Course=MaxI(2,MinI(courses-2,(int)(elevation*courses+.5f))),
                    Shoulder=true,Overhang=k==0
                });
            }
            return result;
        }

        // a,b are ordered circular boundaries, m. s is the surface key.
        // The two circles may have different sample counts.
        void JoinRings(V[] a,V[] b,string s)
        {
            int i=0,j=0; // Current lower and upper perimeter indices.
            int n=a.Length,m=b.Length; // Perimeter sample counts.
            while(i<n || j<m)
            {
                int ia=i%n,ib=j%m; // Wrapped current indices.
                float nextA=i<n?(float)(i+1)/n:2; // Next lower angular fraction.
                float nextB=j<m?(float)(j+1)/m:2; // Next upper angular fraction.
                if(nextA<=nextB)
                {
                    Tri(s,a[ia],a[(i+1)%n],b[ib],V.Zero);
                    i++;
                }
                else
                {
                    Tri(s,a[ia],b[(j+1)%m],b[ib],V.Zero);
                    j++;
                }
            }
        }

        // s is a mineral key. a,b,c are ordered rock corners, m.
        // origin is the stack centre, m. gradient is the common bedding slope.
        void StackTriangle(string s,V a,V b,V c,V origin,V gradient)
        {
            V n=Unit(V.Cross(b-a,c-a),Y); // Sharp geometric face normal.
            V tangent=Unit(V.Cross(Y,n),X); // Local horizontal texture axis.
            float scale=Scale(s); // Texture repeat width, m.

            // p is a rock position, m. Result follows the inclined beds.
            UV Map(V p)
            {
                if(Abs(n.Y)>.77f)return Project(p,Y,s);
                V local=p-origin; // Stack-local position, m.
                float u=V.Dot(local,tangent); // Along-face distance, m.
                float v=local.Y-V.Dot(Flat(local),gradient); // Bedding elevation, m.
                return new UV((u+.067f*Sin(v*.69f))/scale,v/scale);
            }
            T(s,a,b,c,V.Zero,Map(a),Map(b),Map(c));
        }

        // a,b are the lower corners, m. c,d are the nesting lip corners, m.
        // origin is the stack centre, m. gradient is its bedding slope.
        // phase is circumferential texture phase, repeats. seed selects trail length.
        void StackStain(V a,V b,V c,V d,V origin,V gradient,float phase,int seed)
        {
            float width=Max(.08f,(V.Distance(a,b)+V.Distance(c,d))*.5f); // Patch width, m.
            float depth=.66f+.25f*H(seed,1010); // Runoff texture depth, repeats.
            float left=.935f+.02f*R(seed,1011); // Left source coordinate, repeats.
            float right=.935f+.02f*R(seed+1,1011); // Right source coordinate, repeats.
            float u=phase+width/7.6f; // Right texture coordinate, repeats.
            UV ua=new UV(phase,Max(.015f,left-depth)); // Lower left, repeats.
            UV ub=new UV(u,Max(.015f,right-depth)); // Lower right, repeats.
            UV uc=new UV(u,right),ud=new UV(phase,left); // Nesting edge, repeats.
            T(Birds,a,b,c,V.Zero,ua,ub,uc);
            T(Birds,a,c,d,V.Zero,ua,uc,ud);
        }

        // s is the charted stack. index selects its morphology.
        void Needle(ChartedWater.Stack s,int index)
        {
            int start=triangles; // Triangle count before the stack.
            int seed=310000+index*1000; // Stack variation seed.
            StackStyle style=Styles[index%Styles.Length]; // Stack morphology.
            V[] rim=Rim(s); // Original chart waterline, m.
            int water=rim.Length; // Waterline sample count.
            float radius=s.Radius,tall=s.Tall; // Chart dimensions, m.
            V axis=Rad(style.Bearing),cross=V.Cross(Y,axis); // Local horizontal axes.
            int courses=MaxI(11,(int)Ceiling(tall/2.7f)); // Bedding course count.
            int flyers=6+(int)(5*H(seed,500)); // Flight group size.
            const int caps=4; // Inward summit intervals.
            const int seats=18; // Reserved perched bird count.

            StackApron(s,seed);
            int apron=triangles-start; // Apron triangle cost.
            int fixedCost=apron+4*water+32*flyers+24*seats; // Reserved triangle count.
            int n=MaxI(32,MinI(76,(StackLimit-fixedCost)/(4*courses+8))); // Wall ray count.
            int last=2*courses; // Crown section index.
            V[,] ring=new V[last+caps+1,n]; // Continuous rock surface, m.
            V[] low=new V[n]; // Dark apron upper boundary, m.
            float[,] crowns=new float[caps+1,n]; // Raw summit fractions.
            float[] topRadius=new float[n]; // Crown radii, m.
            float[,] steps=new float[courses+1,n]; // Local step depths, m.
            float[,] offsets=new float[courses+1,n]; // Local bedding offsets, m.
            bool[,] shoulders=new bool[courses+1,n]; // Major shoulder flags.
            bool[,] overhangs=new bool[courses+1,n]; // Undercut lip flags.
            bool[,] occupied=new bool[courses+1,n]; // Nesting shelf flags.
            List<Break> breaks=StackBreaks(seed,courses,style,index); // Local fracture events.
            float dip=(6.5f+11.8f*H(seed,990))*PI/180; // Common bedding dip, radians.
            V gradient=Rad(style.Bearing+1.16f+1.84f*H(seed,991))*Tan(dip); // Rise per m.
            float highest=SummitShape(0,0,style,seed); // Highest raw summit fraction.

            for(int i=0;i<n;i++) // i is a geological ray.
            {
                float angle=Turn*i/n; // Ray bearing, radians.
                V f=Rad(angle); // Radial unit vector.
                float x=V.Dot(f,axis),z=V.Dot(f,cross); // Local direction components.
                float r=CrownRadius(angle,style,seed,i); // Crown radius fraction.
                topRadius[i]=radius*r;
                for(int k=0;k<=caps;k++) // k is a summit ring.
                {
                    float u=1-(float)k/(caps+1); // Remaining radial fraction.
                    float h=SummitShape(x*r*u,z*r*u,style,seed); // Raw crown height.
                    if(k==0)h-=.041f*Ease(-.37f,.53f,
                               LandNoise(x*2.7f,z*2.7f,seed+93))+.018f*H(seed,i+320);
                    crowns[k,i]=h;
                    highest=Max(highest,h);
                }

                foreach(Break step in breaks) // step is a fracture shelf.
                {
                    float delta=Atan2(Sin(angle-step.Angle),Cos(angle-step.Angle)); // Offset, radians.
                    float influence=1-Ease(.36f,1,Abs(delta)/step.Width); // Local shelf weight.
                    float depth=step.Depth*influence; // Radial change, m.
                    int j=step.Course; // Bedding course index.
                    if(depth<=steps[j,i])continue;
                    steps[j,i]=depth;
                    offsets[j,i]=step.Tilt*delta*influence;
                    shoulders[j,i]=step.Shoulder && influence>.28f;
                    overhangs[j,i]=step.Overhang && influence>.31f;
                }
            }

            for(int i=0;i<n;i++) // i is a vertical geological profile.
            {
                float angle=Turn*i/n; // Ray bearing, radians.
                V f=Rad(angle); // Outward radial unit vector.
                float x=V.Dot(f,axis),z=V.Dot(f,cross); // Local direction components.
                float summit=tall*crowns[0,i]/highest; // Crown elevation, m.
                float top=topRadius[i]; // Crown radius, m.
                float cleft=StackCrack(angle,seed); // Persistent fracture fraction.
                float rib=LandNoise(x*2.28f,z*2.28f,seed+121); // Major buttress field.
                float root=radius*Max(.76f,Min(.997f,.922f+.081f*rib-.54f*cleft)); // Foot radius, m.
                float trunk=Min(radius*.985f,Max(.41f*radius,
                            top+radius*(.137f+.091f*rib))); // Principal buttress radius, m.
                float baseY=.72f+.29f*H(seed,i+390); // Wet foot elevation, m.
                float projection=V.Dot(f,gradient); // Bedding gradient along this ray.
                float bottomBed=baseY-projection*root; // Foot bedding intercept, m.
                float topBed=summit-projection*top; // Summit bedding intercept, m.
                float highestBed=.84f*tall; // Interior course reference height, m.
                float previous=root; // Previous carrying radius, m.
                float previousBed=bottomBed; // Previous bedding elevation, m.
                low[i]=s.Point+f*root+Y*baseY;
                ring[0,i]=low[i];

                for(int j=1;j<courses;j++) // j is an inclined geological course.
                {
                    float t=(float)j/courses; // Nominal course fraction.
                    float startFade=1-Ease(0,.33f,t); // Foot adjustment weight.
                    float endFade=Ease(.55f,1,t); // Crown adjustment weight.
                    float common=highestBed*t; // Common bed intercept, m.
                    float q=common+startFade*bottomBed+
                            endFade*(topBed-highestBed)+offsets[j,i]; // Local bed intercept, m.
                    float room=Max(.31f,(topBed-bottomBed)/courses); // Mean local spacing, m.
                    float maximum=topBed-(courses-j)*Min(.36f,room*.43f); // Remaining height limit, m.
                    q=Max(previousBed+.24f,Min(maximum,q));

                    float transition=Ease(.04f,.28f,t); // Foot transition weight.
                    float retreat=Ease(.31f+.12f*rib,.97f,t); // Crown retreat weight.
                    float main=Mix(Mix(root,trunk,transition),top,retreat); // Continuous mass radius, m.
                    float planes=LandNoise(x*4.2f+t*.75f,z*4.2f-t*1.22f,seed+995); // Block field.
                    float chips=.19f*R(seed+i*29,j+997); // Broken edge displacement, m.
                    float persistent=.49f*planes+.18f*LandNoise(x*9+t,z*9-t,seed+996); // Erosion, m.
                    float support=0; // Broad buttress reinforcement, m.
                    float loss=0; // Local upper retreat, m.

                    for(int k=1;k<courses;k++) // k is a nearby ledge.
                    {
                        float depth=steps[k,i]; // Local shelf depth, m.
                        if(depth<.15f)continue;
                        float below=Max(0,1-(k-j)/3.1f); // Lower support fraction.
                        float above=Max(0,1-(j-k)/2.7f); // Upper retreat fraction.
                        if(j<k)support=Max(support,.47f*depth*below);
                        if(j>k)loss=Max(loss,.48f*depth*above);
                    }

                    float bedding=.11f+.31f*H(seed,j+1000); // Shallow bedding relief, m.
                    float depthHere=steps[j,i]; // Short ledge depth, m.
                    float ledge=Max(bedding,depthHere); // Actual shelf retreat, m.
                    float middle=main+persistent+chips+support-loss; // Mid-bed radius, m.
                    float nose=middle+.52f*ledge; // Outer ledge radius, m.
                    float back=middle-.48f*ledge; // Inner ledge radius, m.
                    float over=overhangs[j,i]?.68f:.29f; // Permitted outward growth, m.
                    float rise=Max(.25f,q-previousBed); // Available carrying height, m.
                    nose=Min(nose,previous+Min(1.03f,over+.18f*rise));
                    nose=Max(.235f*radius,Min(radius+1.18f,nose));
                    back=Max(.22f*radius,Min(nose-.055f,back));
                    if(depthHere>1.1f)
                        back=Max(.22f*radius,Min(back,nose-Min(3.94f,ledge)));

                    float lip=.043f+.09f*H(seed+i*31,j+1020); // Bed thickness, m.
                    float outerY=q+projection*nose; // Inclined outer lip elevation, m.
                    float innerY=q+projection*back+lip; // Inclined inner lip elevation, m.
                    float belowY=ring[2*j-2,i].Y; // Previous inner elevation, m.
                    float ceiling=summit-.12f*(courses-j); // Remaining crown clearance, m.
                    outerY=Min(ceiling,Max(belowY+.12f,outerY));
                    innerY=Min(ceiling+.05f,Max(outerY-.38f,innerY));
                    ring[2*j-1,i]=s.Point+f*nose+Y*outerY;
                    ring[2*j,i]=s.Point+f*back+Y*innerY;
                    previous=back;
                    previousBed=q+lip;
                }

                ring[last-1,i]=s.Point+f*top+
                    Y*(summit-Min(.29f,.009f*tall));
                ring[last,i]=s.Point+f*top+Y*summit;

                for(int j=last-2;j>=1;j--) // j is a supporting section.
                {
                    if((j&1)==1)continue;
                    float above=Flat(ring[j+1,i]-s.Point).Length(); // Supported radius, m.
                    float here=Flat(ring[j,i]-s.Point).Length(); // Current radius, m.
                    float minimum=above-1.04f; // Minimum carrying radius, m.
                    if(here<minimum)
                    {
                        float y=ring[j,i].Y; // Current elevation, m.
                        ring[j,i]=s.Point+f*minimum+Y*y;
                        if(j>0)
                        {
                            float outer=Flat(ring[j-1,i]-s.Point).Length(); // Lower lip radius, m.
                            if(outer<minimum+.07f)
                                ring[j-1,i]=s.Point+f*(minimum+.07f)+Y*ring[j-1,i].Y;
                        }
                    }
                }

                for(int j=1;j<=caps;j++) // j is an inward summit ring.
                {
                    float u=1-(float)j/(caps+1); // Remaining radial fraction.
                    ring[last+j,i]=s.Point+f*(top*u)+Y*(tall*crowns[j,i]/highest);
                }
            }

            V foot=s.Point+Y*Bed; // Submerged centre, m.
            for(int i=0;i<water;i++) // i is a waterline segment.
            {
                int k=(i+1)%water; // Next waterline index.
                V a=rim[i]+Y*Bed,b=rim[k]+Y*Bed; // Submerged edge, m.
                Q(Tide,a,b,rim[k],rim[i],V.Zero);
                Tri(Tide,foot,b,a,-Y);
            }
            JoinRings(rim,low,Tide);

            for(int j=1;j<courses;j++) // j is a nesting course.
            for(int i=0;i<n;i++) // i is a local ledge segment.
            {
                int k=(i+1)%n; // Next perimeter ray.
                V a=ring[2*j-1,i],b=ring[2*j-1,k]; // Outer edge, m.
                V c=ring[2*j,k],d=ring[2*j,i]; // Inner edge, m.
                float left=Flat(a-s.Point).Length()-Flat(d-s.Point).Length(); // Left depth, m.
                float right=Flat(b-s.Point).Length()-Flat(c-s.Point).Length(); // Right depth, m.
                float h=(a.Y+b.Y)*.5f/tall; // Relative nesting elevation.
                bool wide=Min(left,right)>.31f && (left+right)>.96f; // Supported shelf flag.
                float chance=h>.66f?.94f:h>.32f?.82f:.19f; // Colony probability.
                bool grass=shoulders[j,i] && shoulders[j,k]; // Broad shoulder flag.
                occupied[j,i]=wide && H(seed+i/2,j+1040)<chance &&
                               (!grass || H(seed+i,j+1060)>.56f);
            }

            int perched=0; // Birds placed on this stack.
            for(int j=last-1;j>=0;j--) // j is a wall or ledge interval.
            for(int i=0;i<n;i++) // i is a circumferential segment.
            {
                int k=(i+1)%n; // Wrapped next ray.
                V a=ring[j,i],b=ring[j,k]; // Lower edge, m.
                V c=ring[j+1,k],d=ring[j+1,i]; // Upper edge, m.
                V mid=(a+b+c+d)*.25f; // Face centre, m.
                V f=Rad(Turn*(i+.5f)/n); // Radial direction.
                int course=(j+1)/2; // Geological course index.
                bool shelf=(j&1)==1 && j<last-1; // Bedding ledge flag.
                bool grass=shelf && shoulders[course,i] && shoulders[course,k]; // Major shoulder.
                bool nests=shelf && occupied[course,i]; // Nesting surface.
                bool wash=!shelf && j<last-2 && occupied[j/2+1,i]; // Runoff beneath a shelf.
                float layer=V.Dot(Flat(mid-s.Point),gradient); // Bedding correction, m.
                float field=Region(mid+X*((mid.Y-layer)*.27f),7.6f,seed+452); // Mineral field.
                float cleft=StackCrack(Turn*(i+.5f)/n,seed); // Cleft fraction.
                string mat=mid.Y<1.62f?Tide:cleft>.151f?Joint:
                           field>.38f?Ash:field<-.62f?Breccia:Rock; // Wall material.

                if(shelf)
                {
                    float width=Flat(a-s.Point).Length()-Flat(d-s.Point).Length(); // Shelf depth, m.
                    if(grass)mat=field>.33f?Lip:Grass;
                    else if(nests)mat=Chalk;
                    else if(width>.66f && field>.03f)mat=Moss;
                    else if(width>.38f && field<-.12f)mat=Ash;
                }

                if(wash)
                {
                    float phase=Turn*i*radius/7.6f+.113f*course; // Stain phase, repeats.
                    StackStain(a,b,c,d,s.Point,gradient,phase,seed+i+course*71);
                }
                else
                {
                    StackTriangle(mat,a,b,c,s.Point,gradient);
                    StackTriangle(mat,a,c,d,s.Point,gradient);
                }

                if(nests && perched<seats && H(seed+i*17,j+472)>.46f)
                {
                    V normal=Unit(V.Cross(b-a,c-a),Y); // Actual nesting normal.
                    float depth=V.Distance(Flat(a),Flat(d)); // Shelf width, m.
                    if(normal.Y>.55f && depth>.48f && V.Distance(a,b)>.44f)
                    {
                        V seat=a*.34f+b*.32f+c*.34f; // Contact on shelf, m.
                        V heading=Unit(f+V.Cross(Y,f)*(.7f*R(seed+i,j+473)),f); // Heading.
                        if(seat.Y<tall-.55f)
                        {
                            Gannet(seat+Y*.025f,heading,seed+i*41+j,false);
                            perched++;
                        }
                    }
                }
            }

            V centre=s.Point+Y*(tall*SummitShape(0,0,style,seed)/highest); // Summit centre, m.
            for(int i=0;i<n;i++) // i is a summit sector.
            {
                int k=(i+1)%n; // Next ray.
                for(int j=0;j<caps;j++) // j is a cap interval.
                {
                    V a=ring[last+j,i],b=ring[last+j,k]; // Outer edge, m.
                    V c=ring[last+j+1,k],d=ring[last+j+1,i]; // Inner edge, m.
                    V mid=(a+b+c+d)*.25f; // Cap centre, m.
                    float green=Region(mid,4.8f,seed+491); // Grass field.
                    float slope=Unit(V.Cross(b-a,d-a),Y).Y; // Upward component.
                    string mat=style.GreenTop && slope>.52f && green>-.36f?
                               green>.32f?Lip:Grass:
                               green>.46f?Moss:green<-.53f?Rock:Ash; // Summit material.
                    Tri(mat,a,b,c,Y);
                    Tri(mat,a,c,d,Y);
                }
                Tri(style.GreenTop?Grass:Ash,centre,ring[last+caps,i],
                    ring[last+caps,k],Y);
            }

            for(int i=0;i<flyers;i++) // i is an airborne bird.
            {
                float a=Turn*(i+.32f+.39f*H(seed,i+501))/flyers; // Bearing, radians.
                V f=Rad(a),t=V.Cross(Y,f); // Radial and tangential axes.
                float range=radius+1.19f+.62f*H(seed,i+521); // Flight radius, m.
                float h=tall*(.38f+.57f*H(seed,i+541)); // Flight elevation, m.
                V p=s.Point+f*range+Y*h; // Bird centre, m.
                V heading=Unit(t*(H(seed,i+561)>.5f?1:-1)+
                               f*(.29f*R(seed,i+581)),t); // Flight direction.
                Gannet(p,heading,seed+i*53,true);
            }
        }

        // p is a pile axis, m. r is radius, m. tall is extra height, m.
        void TimberPile(V p,float r,float tall=0)
        {
            Drum(Pile,p+Y*Bed,r*1.07f,r,-Bed+.11f,9,false);
            Drum(Wood,p+Y*.09f,r,r*.98f,.36f+tall,9,false);
        }

        // p is a bollard foot, m.
        void Bollard(V p)
        {
            Box(Steel,p+Y*.055f,.68f,.11f,.57f);
            Drum(Steel,p+Y*.1f,.19f,.16f,.43f,10);
            Drum(Steel,p+Y*.53f,.245f,.245f,.085f,10);
        }

        // The chart controls the quay outline and finished deck elevation.
        void Quay()
        {
            V[] outline=NeedleSound.Pier; // Charted quay corners, m.
            V a=outline[0]+Y*Deck,b=outline[1]+Y*Deck; // South deck corners, m.
            V c=outline[2]+Y*Deck,d=outline[3]+Y*Deck; // North deck corners, m.
            Q(Wood,a,b,c,d,Y);
            Q(Pile,a-Y*.16f,d-Y*.16f,c-Y*.16f,b-Y*.16f,-Y);

            for(int i=0;i<4;i++) // i is a deck edge.
            {
                V l=outline[i]+Y*Deck,r=outline[(i+1)%4]+Y*Deck; // Edge endpoints, m.
                V f=Flat((l+r)*.5f-P(171.84f,300)); // Outward direction.
                float length=V.Distance(l,r); // Edge length, m.
                Sheet(Wood,l-Y*.16f,r-Y*.16f,r,l,f,0,length/2.88f,0,.16f/2.88f);
            }

            Box(Tide,P(171.84f,300)+Y*((Bed+.18f)*.5f),80.7f,.18f-Bed,30.9f);
            Box(Pile,P(171.84f,300)+Y*.30f,80.86f,.27f,31.1f);

            for(int side=0;side<2;side++) // side selects a long pier edge.
            {
                float n=side==0?283.48f:316.52f; // Pile northing, m.
                float sign=side==0?-1:1; // Outward northing sign.
                Box(Pile,P(171.84f,n)+Y*.29f,83.1f,.29f,.34f);
                for(int i=0;i<18;i++) // i is a longitudinal pile.
                {
                    float e=130.65f+i*(82.4f/17); // Pile easting, m.
                    V p=P(e,n); // Pile axis, m.
                    TimberPile(p,.25f+.038f*H(i,side+55),
                               i%2==0?1.1f+.5f*H(i,side+57):0);
                    if(i<17 && (i&1)==0)
                    {
                        V q=P(e+82.4f/17,n); // Next pile axis, m.
                        Beam(Pile,p-Y*1.55f,q+Y*.19f,.22f,.22f);
                    }
                    if(i%3==1)
                    {
                        Box(Wood,p+Z*(sign*.28f)-Y*.09f,.35f,2.07f,.19f);
                        Box(Steel,p+Z*(sign*.379f)+Y*.31f,.18f,.085f,.023f);
                        Box(Steel,p+Z*(sign*.28f)+Y*.934f,.37f,.064f,.21f);
                    }
                }
            }

            for(int i=0;i<8;i++) // i is an east-face pile.
            {
                float n=283.65f+i*32.7f/7; // Pile northing, m.
                V p=P(213.02f,n); // Pile axis, m.
                TimberPile(p,.31f);
                Box(Wood,p+X*.36f-Y*.075f,.22f,2.15f,.47f);
                Box(Steel,p+X*.478f+Y*.32f,.028f,.105f,.31f);
                Box(Steel,p+X*.36f+Y*1.013f,.26f,.067f,.51f);
                if(i<7)
                {
                    V q=P(213.02f,n+32.7f/7); // Next pile axis, m.
                    Beam(Pile,p-Y*1.2f,q+Y*.14f,.19f,.2f);
                }
            }
            Box(Pile,P(213.11f,300)+Y*.255f,.47f,.32f,33.6f);

            for(int i=0;i<8;i++) // i is an interior pile.
                TimberPile(P(149+(i%4)*16.5f,291+(i/4)*18),.25f);

            for(int i=0;i<5;i++) // i is an east-face fender.
            {
                float n=286.2f+i*6.88f; // Fender northing, m.
                V p=P(213.49f,n)-Y*.17f; // Fender centre, m.
                Ring(Rubber,p,Y,Z,.46f,.124f,16,6);
                Beam(Rope,p+Y*.41f-Z*.17f,P(213.23f,n-.23f)+Y*.47f,.047f,.047f);
                Beam(Rope,p+Y*.41f+Z*.17f,P(213.23f,n+.23f)+Y*.47f,.047f,.047f);
            }

            for(int i=0;i<5;i++) // i is an east-face bollard.
                Bollard(P(212.55f,284.6f+i*7.7f)+Y*Deck);
            for(int i=0;i<3;i++) // i is a south-face bollard.
                Bollard(P(160+i*21,283.95f)+Y*Deck);
            for(int i=0;i<4;i++) // i is a short edge timber.
            {
                float n=284.96f+9.64f*i; // Timber northing, m.
                Box(Wood,P(212.97f,n)+Y*.735f,.33f,.27f,2.32f);
            }
        }

        // o is an opening centre, m. u,f are tangent and outward unit axes.
        // w,h are opening dimensions, m. lit selects emissive glazing.
        void Window(V o,V u,V f,float w,float h,bool lit)
        {
            V p=o+f*.038f; // Glazing centre, m.
            Solid(lit?Lamp:Pane,p,u*(w*.5f),Y*(h*.5f),f*.042f);
            for(int j=0;j<2;j++) // j is a frame edge.
            {
                float sign=j==0?-1:1; // Edge sign.
                Solid(White,p+u*(sign*w*.5f)+f*.043f,u*.043f,Y*(h*.5f+.055f),f*.052f);
                Solid(White,p+Y*(sign*h*.5f)+f*.043f,u*(w*.5f+.05f),Y*.043f,f*.052f);
            }
            Solid(White,p+f*.069f,u*.023f,Y*(h*.5f),f*.028f);
            Solid(White,p+f*.069f,u*(w*.5f),Y*.023f,f*.028f);
            Solid(Steel,p-Y*(h*.5f+.092f)+f*.09f,u*(w*.5f+.14f),Y*.038f,f*.12f);
        }

        // p is a door foot, m. u,f are tangent and outward unit axes.
        // w,h are opening dimensions, m. sliding selects a warehouse door.
        void Door(V p,V u,V f,float w,float h,bool sliding)
        {
            V o=p+Y*(h*.5f)+f*.052f; // Door centre, m.
            Solid(sliding?Pile:Wood,o,u*(w*.5f),Y*(h*.5f),f*.065f);
            for(int j=0;j<2;j++) // j is a jamb.
            {
                float sign=j==0?-1:1; // Jamb direction sign.
                Solid(sliding?Wood:White,o+u*(sign*(w*.5f+.067f))+f*.06f,
                      u*.064f,Y*(h*.5f+.09f),f*.075f);
            }
            Solid(Steel,o+Y*(h*.5f+.14f)+f*.11f,u*(w*.5f+.36f),Y*.08f,f*.11f);
            if(sliding)
            {
                Solid(Wood,o+f*.09f,u*.054f,Y*(h*.5f),f*.047f);
                for(int j=0;j<2;j++) // j is a diagonal brace.
                {
                    float sign=j==0?-1:1; // Brace direction sign.
                    Beam(Wood,o+f*.13f-Y*(h*.42f)+u*(sign*w*.04f),
                              o+f*.13f+Y*(h*.42f)+u*(sign*w*.45f),.115f,.072f);
                }
            }
            Solid(Steel,o+u*(w*.19f)-Y*(h*.17f)+f*.15f,u*.035f,Y*.19f,f*.046f);
        }

        // p is a mounting point, m. f is the outward unit direction.
        void WallLamp(V p,V f)
        {
            V o=p+f*.56f; // Shade centre, m.
            Beam(Steel,p+Y*.15f,o+Y*.15f,.068f,.068f);
            Drum(Steel,o,.34f,.09f,.21f,10);
            Drum(Lamp,o-Y*.28f,.178f,.21f,.28f,10);
            Drum(Steel,o-Y*.318f,.185f,.185f,.038f,8);
        }

        // o is the floor centre, m. axis is the unit ridge direction.
        // length,width,wall,rise are dimensions, m. seed selects sheet variation.
        // house selects residential details. roofing is the roof material key.
        void Building(V o,V axis,float length,float width,float wall,float rise,
                      int seed,bool house,string roofing)
        {
            V u=V.Cross(Y,axis); // Cross-ridge unit axis.
            float x=width*.5f,z=length*.5f; // Half spans, m.
            float over=house?.27f:.39f; // Eave projection, m.
            float roofWidth=x+over,roofLength=z+over; // Roof half spans, m.
            float pitch=rise/x; // Roof gradient, m/m.
            float edgeHeight=wall-over*pitch; // Eave elevation, m.
            float ridge=wall+rise; // Ridge elevation, m.
            string siding=house?White:seed==600?Old:Red; // Siding key.
            string trim=house?White:Wood; // Exterior trim key.

            Solid(house?Ash:Pile,o+Y*.055f,u*x,Y*.065f,axis*z);
            for(int j=0;j<2;j++) // j selects a long wall.
            {
                float sign=j==0?-1:1; // Side sign.
                V f=u*sign; // Outward unit normal.
                V centre=o+f*x; // Wall foot, m.
                float phase=H(seed,j+91); // Siding phase, repeats.
                int panels=house?1:MaxI(3,(int)Ceiling(length/2.45f)); // Siding groups.

                for(int i=0;i<panels;i++) // i is a siding group.
                {
                    float a=-z+length*i/panels,b=-z+length*(i+1)/panels; // Panel ends, m.
                    string mat=house?White:H(seed+j*70,i+171)>.64f?Old:siding; // Paint key.
                    float k=Scale(mat); // Siding tile width, m.
                    Sheet(mat,centre+axis*a,centre+axis*b,centre+axis*b+Y*wall,
                          centre+axis*a+Y*wall,f,phase+a/k,phase+b/k,0,wall/k);
                }
                Solid(house?Ash:Pile,centre+Y*.18f+f*.035f,axis*z,Y*.18f,f*.055f);
                Solid(trim,centre+Y*(wall-.09f)+f*.055f,axis*z,Y*.088f,f*.068f);

                int bays=house?3:length>18?4:3; // Window bay count.
                int floors=house && wall>4.6f?2:1; // Occupied storey count.
                for(int floor=0;floor<floors;floor++) // floor is a storey index.
                for(int i=0;i<bays;i++) // i is a window bay.
                {
                    float at=length*((i+.5f)/bays-.5f); // Ridge coordinate, m.
                    float h=house?1.55f+floor*2.47f:wall*.54f; // Window height, m.
                    bool entrance=f.X>.5f && i==1 && floor==0; // Main door flag.
                    if(entrance)
                    {
                        Door(centre+axis*at,axis,f,house?1.04f:2.75f,house?2.15f:3.1f,!house);
                        if(!house)WallLamp(centre+axis*(at+1.75f)+Y*3.48f,f);
                    }
                    else
                    {
                        bool lit=H(seed+floor*47,i+j*20)>(house?.82f:.71f); // Lit glazing flag.
                        Window(centre+axis*at+Y*h,axis,f,house?1.02f:1.38f,
                               house?1.27f:1.5f,lit);
                    }
                }

                V low=o+f*roofWidth+Y*edgeHeight; // Eave centre, m.
                V high=o+Y*ridge; // Ridge centre, m.
                V normal=Unit(Y+f*pitch,Y); // Roof normal.
                V slope=(high-low)*.5f; // Half-slope vector, m.
                V middle=(low+high)*.5f; // Roof panel centre, m.
                int sheets=house?1:MaxI(4,(int)Ceiling(length/2.3f)); // Sheet groups.
                for(int i=0;i<sheets;i++) // i is a roofing group.
                {
                    float at=-roofLength+(i+.5f)*2*roofLength/sheets; // Ridge coordinate, m.
                    float half=roofLength/sheets; // Sheet half-width, m.
                    string mat=!house && H(seed+j*51,i+201)>.73f?Old:roofing; // Sheet finish.
                    Solid(mat,middle+axis*at-normal*.052f,axis*half,slope,normal*.057f);
                    if(!house && i>0)
                    {
                        V shift=axis*(at-half)+normal*.024f; // Lap offset, m.
                        Beam(Steel,low+shift,high+shift,.042f,.036f);
                    }
                }
                Beam(Steel,low-axis*roofLength,low+axis*roofLength,.15f,.16f);
                V pipe=centre+axis*(z-.28f)+f*.21f; // Downpipe foot, m.
                Drum(Steel,pipe+Y*.1f,.07f,.07f,wall-.16f,7);

                if(!house)
                {
                    for(int i=0;i<3;i++) // i is a repaired siding panel.
                    {
                        float at=length*(H(seed+j*101,i+251)-.5f)*.87f; // Repair position, m.
                        float h=.31f+.44f*H(seed+j*43,i+254); // Repair height, m.
                        Solid(i==1?Old:Roof,centre+axis*at+Y*(.39f+h*.5f)+f*.022f,
                              axis*(.34f+.41f*H(seed,i+257)),Y*(h*.5f),f*.027f);
                    }
                }
            }

            for(int j=0;j<2;j++) // j selects a gable.
            {
                float sign=j==0?-1:1; // Gable direction sign.
                V f=axis*sign; // Gable outward normal.
                V centre=o+f*z; // Gable foot, m.
                V left=centre-u*x+Y*wall,right=centre+u*x+Y*wall; // Top corners, m.
                V apex=centre+Y*ridge; // Gable apex, m.
                float k=Scale(siding); // Siding tile width, m.
                Sheet(siding,centre-u*x,centre+u*x,right,left,f,0,width/k,0,wall/k);
                T(siding,left,right,apex,f,new UV(0,wall/k),new UV(width/k,wall/k),
                  new UV(x/k,ridge/k));

                for(int side=0;side<2;side++) // side selects a corner post.
                {
                    float direction=side==0?-1:1; // Corner sign.
                    V corner=centre+u*(x*direction); // Corner foot, m.
                    Solid(trim,corner+Y*(wall*.5f),u*.082f,Y*(wall*.5f),f*.09f);
                    Beam(trim,o+f*roofLength+u*(roofWidth*direction)+Y*edgeHeight,
                         o+f*roofLength+Y*ridge,.15f,.17f);
                }

                if(house)
                {
                    for(int i=0;i<2;i++) // i is a gable window column.
                    {
                        float at=(i==0?-.47f:.47f)*x; // Gable coordinate, m.
                        Window(centre+u*at+Y*1.55f,u,f,1.01f,1.25f,false);
                        if(wall>4.6f)Window(centre+u*at+Y*4.02f,u,f,.97f,1.17f,false);
                    }
                    if(rise>1.7f)Window(centre+Y*(wall+.61f),u,f,.72f,.73f,false);
                }
                else
                {
                    Door(centre-u*(x*.19f),u,f,3.1f,3.45f,true);
                    Window(centre+u*(x*.59f)+Y*2.56f,u,f,1.23f,1.47f,H(seed,j+40)>.64f);
                    Window(centre+Y*(wall+rise*.34f),u,f,1.02f,1.17f,false);
                    if(f.X>-.1f)WallLamp(centre-u*(x*.19f+1.95f)+Y*3.84f,f);
                }
            }

            Beam(Steel,o-axis*roofLength+Y*ridge,o+axis*roofLength+Y*ridge,.225f,.19f);
            V stack=o-axis*(length*.22f)+u*(width*.17f)+Y*(ridge-rise*.34f-.18f); // Flue foot, m.
            if(house)
            {
                Box(White,stack+Y*.84f,.52f,1.9f,.55f);
                Box(Steel,stack+Y*1.82f,.65f,.13f,.68f);
            }
            else
            {
                Drum(Steel,stack,.207f,.207f,2.46f,10);
                Drum(Steel,stack+Y*2.46f,.27f,.27f,.11f,10);
                Drum(Roof,stack,.36f,.23f,.46f,10);
            }
        }

        // Low service building preserving the lighthouse sightline.
        void Store()
        {
            V p=P(161.1f,297.55f)+Y*Deck; // Service building floor, m.
            float half=3.05f,depth=4.8f; // Half-width and half-depth, m.
            V front=p+X*depth,back=p-X*depth; // Wall feet, m.
            V top=front+Y*3.38f,high=back+Y*4.45f; // Roof edges, m.
            Sheet(Old,front-Z*half,front+Z*half,top+Z*half,top-Z*half,X,
                  0,2*half/Scale(Old),0,3.38f/Scale(Old));
            for(int i=0;i<2;i++) // i is a side wall.
            {
                float sign=i==0?-1:1; // Wall sign.
                V edge=Z*(sign*half); // Wall offset, m.
                Q(Red,front+edge,back+edge,high+edge,top+edge,edge);
                Beam(Wood,front+edge,top+edge,.13f,.13f);
            }
            Q(Old,back-Z*half,back+Z*half,high+Z*half,high-Z*half,-X);
            Q(Pile,front-Z*half,front+Z*half,back+Z*half,back-Z*half,-Y);
            V slope=Unit(high-top,-X); // Roof slope direction.
            V normal=Unit(Y+X*(1.07f/9.6f),Y); // Upward roof normal.
            Solid(Roof,(top+high)*.5f-normal*.055f,Z*3.28f,
                  slope*(V.Distance(top,high)*.5f+.29f),normal*.065f);
            Beam(Steel,top+X*.29f-Z*3.28f,top+X*.29f+Z*3.28f,.17f,.17f);
            Door(front-Z*.8f,Z,X,1.78f,2.59f,false);
            Window(front+Z*1.56f+Y*1.96f,Z,X,1.13f,1.05f,true);
            WallLamp(front-Z*2.16f+Y*2.95f,X);
        }

        // e,n are chart coordinates, m. length,width,wall,rise are dimensions, m.
        // roof is a material key. seed is a house variation index.
        void House(float e,float n,float length,float width,float wall,float rise,
                   string roof,int seed)
        {
            V p=P(e,n); // House centre, m.
            float grade=HarbourGrade(p); // Ground elevation, m.
            float level=grade+.39f; // Finished floor elevation, m.
            for(int i=0;i<4;i++) // i is a foundation corner.
            {
                V corner=p+X*((i&1)==0?-width*.5f:width*.5f)
                          +Z*((i&2)==0?-length*.5f:length*.5f); // Corner, m.
                level=Max(level,HarbourGrade(corner)+.14f);
            }
            Box(Ash,p+Y*((level-1)*.5f),width+.16f,level+1,length+.16f);
            Building(p+Y*level,Z,length,width,wall,rise,seed,true,roof);
            for(int i=0;i<3;i++) // i is a front step.
            {
                float h=level-.16f*(i+1); // Step elevation, m.
                Box(Ash,p+X*(width*.5f+.19f+i*.32f)+Y*(h*.5f),.35f,h,1.62f);
            }
        }

        // p is a crate foot, m. w,d,h are dimensions, m. seed selects the finish.
        void Crate(V p,float w,float d,float h,int seed)
        {
            string mat=H(seed,1)>.55f?Gear:Wood; // Crate material.
            Box(mat,p+Y*(h*.5f),w,h,d);
            for(int i=0;i<2;i++) // i selects upper or lower cleats.
            {
                float y=i==0?.09f:h-.09f; // Cleat elevation, m.
                Box(Wood,p+Y*y+X*(w*.5f+.024f),.055f,.117f,d+.06f);
                Box(Wood,p+Y*y-Z*(d*.5f+.024f),w+.06f,.117f,.055f);
                Box(Wood,p+Y*y+Z*(d*.5f+.024f),w+.06f,.117f,.055f);
            }
            for(int i=0;i<2;i++) // i selects a front corner.
                Box(Wood,p+X*(w*.5f+.052f)+Z*((i==0?-1:1)*(d*.5f-.067f))+Y*h*.5f,
                    .063f,h,.11f);
            Box(Steel,p+X*(w*.5f+.036f)+Y*(h*.71f),.045f,.087f,.31f);
        }

        // p is a mast foot, m. f is the arm direction.
        void YardLight(V p,V f)
        {
            Drum(Steel,p,.135f,.083f,5.85f,10);
            Drum(Pile,p,.23f,.19f,.32f,10);
            V arm=p+Y*5.67f+f*1.08f; // Lantern suspension point, m.
            Beam(Steel,p+Y*5.67f,arm,.105f,.105f);
            Beam(Steel,p+Y*4.98f,arm-f*.21f,.062f,.062f);
            Drum(Steel,arm-Y*.23f,.41f,.13f,.23f,12);
            Drum(Lamp,arm-Y*.49f,.29f,.33f,.26f,12);
        }

        // p is a buoy foot, m. seed selects its scale.
        void Float(V p,int seed)
        {
            float radius=.23f+.075f*H(seed,7); // Maximum radius, m.
            Drum(Orange,p,.42f*radius,radius,.24f,10);
            Drum(Orange,p+Y*.24f,radius,radius*.94f,.19f,10);
            Drum(White,p+Y*.43f,radius*.94f,radius*.81f,.1f,10);
            Drum(Orange,p+Y*.53f,radius*.81f,radius*.27f,.18f,10);
            Drum(Steel,p+Y*.71f,.041f,.041f,.093f,7);
        }

        // Working quay, original sheds, shore houses and fishing equipment.
        void Works()
        {
            Quay();
            Building(P(179,290.2f)+Y*Deck,X,22.4f,11.3f,6.15f,3.62f,400,false,Roof);
            Building(P(183.2f,308.35f)+Y*Deck,Z,14.2f,12.6f,5.72f,3.08f,500,false,Roof);
            Building(P(156.4f,307.3f)+Y*Deck,X,15.8f,12.9f,4.8f,2.64f,600,false,Roof);
            Store();

            House(120.3f,280.6f,8.3f,6.8f,4.95f,2.12f,Tile,1101);
            House(121.6f,317.5f,8.1f,6.7f,4.82f,2.03f,Green,1102);
            House(132.3f,323.5f,7.2f,6.2f,3.12f,1.87f,Tile,1103);

            for(int i=0;i<12;i++) // i is a southern cargo position.
            {
                int row=i/4,col=i%4; // Cargo grid indices.
                V p=P(194.8f+col*1.68f,285.3f+row*1.54f)+Y*Deck; // Crate foot, m.
                float h=.84f+.32f*H(i,73); // Crate height, m.
                Crate(p,1.43f,1.28f,h,700+i);
                if(i==1 || i==5 || i==8 || i==9)
                    Crate(p+Y*h,1.34f,1.19f,.88f,800+i);
            }
            for(int i=0;i<5;i++) // i is a northern cargo position.
                Crate(P(193.8f+i*1.48f,314.4f)+Y*Deck,1.29f,1.24f,.87f,902+i);

            YardLight(P(205.1f,285.1f)+Y*Deck,-Z);
            YardLight(P(205.7f,314.4f)+Y*Deck,Z);
            YardLight(P(171.4f,298.1f)+Y*Deck,X);

            for(int i=0;i<4;i++) // i is a rope coil.
            {
                V p=P(208.6f,289.8f+i*6.5f)+Y*(Deck+.047f); // Coil centre, m.
                for(int j=0;j<2;j++) // j is a rope turn.
                    Ring(Rope,p,X,Z,.27f+j*.091f,.044f,12,4);
            }
            for(int i=0;i<6;i++) // i is a stored float.
                Float(P(195.3f+(i%3)*.69f,310.5f+(i/3)*.73f)+Y*Deck,970+i);
        }

        // Original lighthouse position, elevation and gallery.
        void Lighthouse()
        {
            V p=P(LightE,LightN); // Tower axis, m.
            V basePoint=p+Y*Plinth; // Tower footing, m.
            const int sides=32; // Tower revolution segment count.

            Drum(Rock,p+Y*2,6.26f,5.08f,Plinth-2.39f,sides);
            Drum(Steel,basePoint-Y*.39f,5.1f,5.1f,.39f,sides);
            Drum(White,basePoint,3.73f,3.56f,1.13f,sides);
            Drum(White,basePoint+Y*1.13f,3.56f,2.17f,16.28f,sides);
            Drum(Steel,basePoint+Y*17.41f,2.19f,2.24f,.29f,sides);
            Drum(White,basePoint+Y*17.7f,2.24f,2.81f,.67f,sides);
            Drum(Steel,basePoint+Y*18.37f,3.13f,3.13f,.32f,sides);
            Drum(White,basePoint+Y*18.69f,1.91f,1.91f,.68f,24);
            Drum(Steel,basePoint+Y*19.37f,2.02f,2.02f,.16f,24);

            for(int i=0;i<16;i++) // i is a gallery post.
            {
                V f=Rad(Turn*i/16); // Radial unit vector.
                V q=basePoint+f*2.96f+Y*18.68f; // Post foot, m.
                Drum(Steel,q,.043f,.041f,1.14f,6);
            }
            Ring(Steel,basePoint+Y*19.79f,X,Z,2.96f,.054f,32,5);
            Ring(Steel,basePoint+Y*19.25f,X,Z,2.96f,.033f,32,5);

            Drum(Lamp,basePoint+Y*19.53f,1.47f,1.47f,2.24f,24);
            for(int i=0;i<12;i++) // i is a lantern mullion.
            {
                V f=Rad(Turn*i/12); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=basePoint+f*1.67f+Y*20.65f; // Mullion centre, m.
                Solid(Steel,q,t*.055f,Y*1.18f,f*.075f);
            }

            Drum(Steel,basePoint+Y*21.77f,1.96f,1.96f,.17f,24);
            Drum(Steel,basePoint+Y*21.94f,2.12f,1.49f,.49f,24);
            Drum(Steel,basePoint+Y*22.43f,1.49f,.64f,.53f,24);
            Drum(Steel,basePoint+Y*22.96f,.64f,.24f,.18f,20);
            Drum(Steel,basePoint+Y*23.14f,.15f,.076f,1.19f,10);

            for(int i=0;i<3;i++) // i is a tower window.
            {
                float h=4.75f+i*4.23f; // Window elevation above footing, m.
                V f=Rad(PI*.5f+(i%2==0?.18f:-.32f)); // Window direction.
                V t=V.Cross(Y,f); // Window horizontal axis.
                float radius=3.56f-(h-1.13f)*1.39f/16.28f; // Tower radius, m.
                V q=basePoint+f*(radius+.064f)+Y*h; // Window centre, m.
                Solid(Steel,q,t*.32f,Y*.68f,f*.091f);
                Solid(Pane,q+f*.1f,t*.235f,Y*.575f,f*.025f);
                Solid(White,q-Y*.72f+f*.09f,t*.4f,Y*.065f,f*.155f);
            }
            Door(basePoint+X*3.62f,Z,X,1.31f,2.42f,false);

            for(int i=0;i<17;i++) // i is a foundation boulder.
            {
                V f=Rad(Turn*i/17); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=p+f*(5.4f+2.8f*H(i,101))+Y*(Plinth-2.19f+.48f*R(i,102)); // Centre, m.
                Boulder(q,t,f,1.47f+.64f*H(i,103),1.57f,1.87f,49000+i,Ash);
            }
        }

        // Build the complete terrain and harbour before allocating column detail.
        void Build()
        {
            List<Station> line=Stations(CoastPath(),false,71); // Mainland profiles.
            Coast(line,0);
            Talus(line);
            Coast(Returns(0),1);
            Coast(Returns(1),2);

            V[] shore=NeedleSound.Map.Land[2]; // Island shore, m.
            V[] loop=new V[shore.Length+1]; // Island loop, land on the right, m.
            for(int i=0;i<loop.Length;i++) // i is an island vertex.
                loop[i]=shore[(shore.Length-i)%shore.Length];
            List<Station> island=Stations(loop,true,8071); // Island profiles.
            Coast(island,3);
            Talus(island);

            ChartedWater.Stack[] stacks=NeedleSound.Map.Stacks; // Charted needles.
            for(int i=0;i<stacks.Length;i++) // i is a charted needle.
                Needle(stacks[i],i);

            Lighthouse();
            Works();
            Columns();
        }

        public NeedleArt()
        {
            Build();
            fronts.Clear();
            feet.Clear();
            open.Clear();
        }

        // Colour is sRGB. Normal and Mask contain linear channels.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, smoothness, bytes.

            // x is a normalised channel.
            static byte Byte(float x)=>(byte)(Sat(x)*255+.5f);

            // u,v are texture repeats. nx,ny are lattice periods per tile.
            static float Noise(float u,float v,int nx,int ny)
            {
                float x=Frac(u)*nx,y=Frac(v)*ny; // Lattice coordinates, cells.
                int i=(int)x,j=(int)y; // Lower lattice indices.
                int k=(i+1)%nx,l=(j+1)%ny; // Wrapped neighbour indices.
                i%=nx;j%=ny;
                x=Frac(x);y=Frac(y);
                x=x*x*x*(x*(x*6-15)+10);
                y=y*y*y*(y*(y*6-15)+10);
                return Mix(Mix(H(i,j),H(k,j),x),Mix(H(i,l),H(k,l),x),y);
            }

            // x is a periodic phase, cycles.
            static float Seam(float x)=>Abs(Frac(x+.5f)-.5f);

            // r,g,b are sRGB byte values.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // Shared periodic microstructure for the material set.
            static class Fields
            {
                internal static readonly float[] Fine=new float[Size*Size]; // Fine chips, fraction.
                internal static readonly float[] Grit=new float[Size*Size]; // Grain, fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Runoff, fraction.
                internal static readonly float[] Bed=new float[Size*Size]; // Bedding detail, fraction.
                internal static readonly float[] Blade=new float[Size*Size]; // Grass fibres, fraction.
                internal static readonly float[] Wear=new float[Size*Size]; // Weathering, fraction.
                internal static readonly float[] Patch=new float[Size*Size]; // Equipment patches, fraction.
                internal static readonly float[] Run=new float[Size*Size]; // Guano trails, fraction.
                internal static readonly float[] Fleck=new float[Size*Size]; // Fine inclusions, fraction.
                internal static readonly float[] Stone=new float[Size*Size]; // Metre-scale stone, fraction.
                internal static readonly float[] Chip=new float[Size*Size]; // Broken chips, fraction.
                internal static readonly float[] Crack=new float[Size*Size]; // Transverse cracks, fraction.
                internal static readonly float[] Split=new float[Size*Size]; // Oblique seams, fraction.
                internal static readonly float[] Lichen=new float[Size*Size]; // Lichen patches, fraction.
                internal static readonly float[] Tufts=new float[Size*Size]; // Turf cushions, fraction.
                internal static readonly float[] Oxide=new float[Size*Size]; // Mineral stains, fraction.

                static Fields()
                {
                    for(int j=0;j<Size;j++) // j is a texture row, pixels.
                    for(int i=0;i<Size;i++) // i is a texture column, pixels.
                    {
                        int q=j*Size+i; // Pixel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float w=Noise(u+.19f,v+.37f,11,13); // Local warp, fraction.
                        float z=Noise(u+.37f,v+.18f,27,23); // Independent warp, fraction.
                        float a=u+.029f*(w-.5f)+.009f*(z-.5f); // Warped U, repeats.
                        float b=v+.027f*(z-.5f)+.013f*(w-.5f); // Warped V, repeats.
                        float fine=Noise(a,b,127,119); // Fine stone structure.
                        float grit=H(i+910,j+477); // Independent grain.
                        float wear=Noise(a+.03f,b+.12f,23,31); // Medium weathering.
                        float body=Noise(a+.27f,b+.11f,9,11); // Largest stone feature.
                        float flake=Noise(a+.009f*z,b+.013f*w,53,67); // Decimetre chips.
                        float bed=Noise(u+.006f*z,b,31,137); // Narrow bedding.
                        float rain=Noise(u+.004f*w+.002f*fine,v,139,17); // Mineral runs.
                        float fleck=Noise(a,b,231,197); // Small inclusions.
                        float band=Seam(13*v+.41f*w+.19f*z+.047f*fine+
                                         .026f*flake); // Joint distance, cycles.
                        float oblique=Seam(9*u+3*v+.51f*z+.31f*wear+
                                           .055f*fine); // Split distance, cycles.
                        float broken=Ease(.29f,.65f,.57f*wear+.43f*flake); // Joint persistence.
                        float seam=(1-Ease(.008f,.045f,band))*broken; // Open joint coverage.
                        float fracture=(1-Ease(.004f,.033f,oblique))*
                                       Ease(.38f,.68f,.61f*body+.39f*wear); // Mineral split.
                        float cushion=Noise(a+.014f*wear,b+.021f*body,17,21); // Turf cushions.
                        float colony=Noise(a+.015f*flake,b+.014f*wear,37,39); // Lichen centres.
                        float lichen=Ease(.594f,.765f,.48f*colony+.24f*cushion+
                                          .17f*fine+.11f*grit); // Lichen coverage.
                        float oxide=Ease(.57f,.76f,.43f*rain+.31f*wear+
                                         .26f*flake); // Mineral stain coverage.

                        Fine[q]=fine;
                        Grit[q]=grit;
                        Rain[q]=rain;
                        Bed[q]=bed;
                        Blade[q]=Noise(a+.003f*z,b,337,109);
                        Wear[q]=wear;
                        Patch[q]=Noise(u+.03f*z,v+.03f*w,7,9);
                        Run[q]=.58f*Noise(u+.0028f*w,v,157,5)
                              +.42f*Noise(u+.007f*z,v,51,9);
                        Fleck[q]=fleck;
                        Stone[q]=body;
                        Chip[q]=flake;
                        Crack[q]=seam;
                        Split[q]=fracture;
                        Lichen[q]=lichen;
                        Tufts[q]=cushion;
                        Oxide[q]=oxide;
                    }
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                bool known=false; // Registered material flag.
                foreach(string name in Surfaces) // name is a registered material key.
                    if(name==surface)known=true;
                if(!known)throw new ArgumentException("Unknown Needle Sound material.",nameof(surface));

                const int n=Size; // Texture resolution, pixels.
                float[] relief=new float[n*n]; // Surface displacement, m.
                float scale=Scale(surface); // Physical repeat width, m.
                V baseColour=RGB(49,53,57); // Default basalt albedo.
                int kind=0; // Surface family index.
                float roughness=1; // Relative displacement strength.
                float baseAO=1; // Undisturbed ambient occlusion fraction.
                bool warm=surface==Brown || surface==Rust ||
                          surface==Ochre || surface==Ravine; // Warm mineral flag.
                bool shaft=surface==Rock || surface==Joint ||
                           surface==Birds; // Basalt flag.

                switch(surface)
                {
                    case Rock:baseColour=RGB(49,53,57);break;
                    case Joint:baseColour=RGB(35,39,43);baseAO=.79f;break;
                    case Ash:baseColour=RGB(66,66,61);roughness=1.34f;break;
                    case Brown:baseColour=RGB(94,82,61);roughness=1.49f;break;
                    case Rust:baseColour=RGB(93,72,51);roughness=1.47f;break;
                    case Breccia:baseColour=RGB(61,61,55);roughness=1.38f;break;
                    case Ochre:baseColour=RGB(103,91,68);roughness=1.42f;break;
                    case Ravine:baseColour=RGB(58,56,44);roughness=1.52f;baseAO=.81f;break;
                    case Tide:baseColour=RGB(29,35,35);kind=1;break;
                    case Salt:baseColour=RGB(102,102,84);kind=2;break;
                    case Moss:baseColour=RGB(61,73,39);kind=3;break;
                    case Grass:baseColour=RGB(60,83,34);kind=4;break;
                    case Lip:baseColour=RGB(87,93,46);kind=4;break;
                    case Fern:baseColour=RGB(44,69,31);kind=4;break;
                    case Birds:baseColour=RGB(49,53,57);kind=5;break;
                    case Chalk:kind=6;break;
                    case Red:case Old:case Roof:case Green:case Tile:kind=7;break;
                    case Wood:case Pile:kind=8;break;
                    case White:kind=9;break;
                    case Steel:kind=10;break;
                    case Pane:kind=11;break;
                    case Rubber:kind=12;break;
                    case Gear:case Orange:kind=13;break;
                    case Rope:kind=14;break;
                    case Feather:baseColour=RGB(224,223,210);kind=15;break;
                    case Wing:baseColour=RGB(31,35,39);kind=15;break;
                }

                for(int j=0;j<n;j++) // j is a texture row, pixels.
                for(int i=0;i<n;i++) // i is a texture column, pixels.
                {
                    int q=j*n+i,k=q*4; // Pixel and byte indices.
                    float u=(i+.5f)/n,v=(j+.5f)/n; // Texel centre, repeats.
                    float fine=Fields.Fine[q],grit=Fields.Grit[q]; // Fine chips and grain.
                    float rain=Fields.Rain[q],bed=Fields.Bed[q]; // Runoff and bedding.
                    float blade=Fields.Blade[q],fleck=Fields.Fleck[q]; // Fibres and inclusions.
                    float wear=Fields.Wear[q],patch=Fields.Patch[q]; // Weathering fields.
                    float stone=Fields.Stone[q],chip=Fields.Chip[q]; // Rock detail.
                    float crack=Fields.Crack[q],split=Fields.Split[q]; // Fracture coverage.
                    float lichen=Fields.Lichen[q],tuft=Fields.Tufts[q]; // Organic cover.
                    float grain=.34f*fine+.26f*fleck+.24f*grit+.16f*bed; // Composite grain.
                    float metallic=0,ao=baseAO,smooth=.24f; // Physical mask fractions.
                    float height=0; // Surface displacement, m.
                    V colour=baseColour; // Albedo, normalised sRGB.

                    switch(kind)
                    {
                        case 0:
                        case 5:
                        {
                            float pits=Ease(.64f,.86f,.43f*chip+.32f*fine+.25f*fleck); // Vesicles.
                            float fissure=shaft?crack:Max(.64f*crack,split); // Principal fracture.
                            float fracture=shaft?split*.69f:split; // Secondary fracture.
                            float oxide=Fields.Oxide[q]; // Mineral runoff coverage.
                            float wash=Ease(.52f,.78f,.64f*rain+.36f*wear); // Wet stains.
                            float quartz=Ease(.76f,.93f,.47f*fleck+.32f*chip+.21f*grit); // Light grains.
                            float value=1.04f+.28f*(stone-.5f)+.31f*(wear-.5f)
                                       +.34f*(chip-.5f)+.22f*(fine-.5f)
                                       +.21f*(bed-.5f)+.17f*(grit-.5f)
                                       -.19f*pits-.41f*fissure-.32f*fracture
                                       -.17f*wash; // Brightness multiplier.
                            colour=baseColour*value+RGB(29,27,23)*quartz;
                            colour=V.Lerp(colour,warm?RGB(113,81,51):RGB(91,75,52),
                                          oxide*(warm?.39f:.24f));
                            colour=V.Lerp(colour,RGB(119,117,57)*(.75f+.46f*grain),
                                          lichen*(warm?.54f:shaft?.34f:.59f));
                            height=roughness*(.023f*(stone-.5f)+.023f*(wear-.5f)
                                  +.022f*(chip-.5f)+.012f*(fine-.5f)
                                  +.008f*(fleck-.5f)+.015f*(bed-.5f)
                                  +.007f*(rain-.5f)+.003f*(grit-.5f)
                                  -.016f*pits-.025f*fissure-.019f*fracture
                                  +.005f*lichen);
                            ao*=1-.31f*pits-.51f*fissure-.38f*fracture
                                 -.12f*(1-chip);
                            smooth=.115f+.108f*rain+.064f*bed+.13f*wash;
                            if(kind==5)
                            {
                                float flow=Fields.Run[q]; // Longitudinal runoff field.
                                float source=Ease(.63f,.94f,v); // Nesting edge proximity.
                                float length=.11f+.79f*Ease(.27f,.78f,flow); // Trail length fraction.
                                float reach=Ease(.91f-length,.975f-length,v); // Trail reach.
                                float streak=Ease(.47f,.69f,flow+.17f*(rain-.5f)); // Trail coverage.
                                float spatter=Ease(.61f,.8f,.54f*fleck+.28f*chip+
                                                    .18f*grit); // Deposit speckle.
                                float deposit=Ease(.39f,.71f,.47f*wear+.29f*flow+
                                                    .24f*fleck); // Irregular ledge deposits.
                                float stain=Sat(reach*(.79f*streak+.19f*spatter)
                                           +source*(.91f*deposit+.21f*spatter)); // Total cover.
                                colour=V.Lerp(colour,RGB(212,210,195)*(.82f+.31f*grain),stain);
                                height+=.0047f*stain;
                                smooth=Mix(smooth,.16f,stain);
                                ao=Mix(ao,.91f,stain*.54f);
                            }
                            break;
                        }
                        case 1:
                        case 2:
                        {
                            float kelp=Ease(.45f,.72f,.43f*wear+.32f*rain+
                                            .25f*chip); // Algal film.
                            float shell=Ease(.36f,.71f,.36f*fleck+.29f*chip+
                                             .21f*fine+.14f*grit); // Shell cover.
                            colour=V.Lerp(baseColour*(.62f+.36f*chip+.29f*grain+
                                          .21f*wear-.34f*crack),RGB(43,49,29),kelp*.64f);
                            height=.013f*(chip-.5f)+.011f*(fine-.5f)+
                                   .003f*(grit-.5f)-.018f*crack-.013f*split;
                            smooth=.51f+.25f*rain-.09f*chip;
                            ao=.91f-.37f*crack-.28f*split+.08f*chip;
                            if(kind==2)
                            {
                                colour=V.Lerp(colour,RGB(165,156,129)*(.82f+.34f*grain),shell*.79f);
                                height+=.009f*shell;
                                smooth=Mix(smooth,.22f,shell);
                            }
                            break;
                        }
                        case 3:
                        {
                            float cushion=.39f*tuft+.28f*wear+.21f*blade+.12f*grit; // Moss density.
                            float bare=Ease(.54f,.79f,.44f*stone+.34f*chip+.22f*bed); // Exposed stone.
                            colour=V.Lerp(baseColour*(.52f+.89f*cushion+.12f*grain),
                                          RGB(51,54,46)*(.75f+.46f*chip),bare);
                            colour=V.Lerp(colour,RGB(113,113,54),lichen*.58f);
                            height=.027f*(tuft-.5f)+.015f*(cushion-.5f)
                                  +.008f*(fine-.5f)+.004f*(grit-.5f)-.009f*bare;
                            ao=.67f+.31f*cushion-.18f*crack;
                            smooth=.15f+.12f*rain;
                            break;
                        }
                        case 4:
                        {
                            float straw=Ease(.52f,.77f,.35f*tuft+.28f*blade+
                                             .23f*chip+.14f*grit); // Dry stems.
                            float peat=Ease(.61f,.82f,.43f*wear+.31f*fleck+
                                            .26f*grit); // Exposed soil.
                            float cushion=Ease(.22f,.78f,.56f*tuft+.26f*chip+
                                               .18f*fine); // Tuft density.
                            colour=baseColour*(.98f+.43f*(cushion-.5f)
                                   +.34f*(blade-.5f)+.25f*(fine-.5f)
                                   +.22f*(grit-.5f)+.19f*(stone-.5f));
                            colour=V.Lerp(colour,RGB(131,119,59)*(.82f+.31f*grain),straw*.68f);
                            colour=V.Lerp(colour,RGB(62,52,35),peat*.79f);
                            colour=V.Lerp(colour,RGB(83,94,40),lichen*.34f);
                            height=.031f*(tuft-.5f)+.019f*(cushion-.5f)
                                  +.012f*(blade-.5f)+.008f*(fine-.5f)
                                  +.0047f*(grit-.5f)-.012f*peat;
                            ao=.66f+.22f*cushion+.12f*blade-.17f*peat;
                            smooth=.10f+.078f*rain+.04f*cushion;
                            break;
                        }
                        case 6:
                        {
                            float cover=Ease(.16f,.69f,.44f*wear+.26f*fleck+.3f*grit); // Deposits.
                            colour=V.Lerp(RGB(65,68,63),RGB(209,206,190),cover);
                            colour*=.83f+.32f*grain-.17f*crack;
                            height=.006f*(fine-.5f)+.002f*(grit-.5f)+.005f*cover-.009f*crack;
                            ao=.84f+.15f*cover-.21f*crack;
                            smooth=.14f+.066f*rain;
                            break;
                        }
                        case 7:
                        {
                            bool shed=surface==Red || surface==Old; // Siding flag.
                            bool fadedSheet=surface==Old; // Advanced paint wear flag.
                            bool residential=surface==Green || surface==Tile; // House roof flag.
                            float wave=.5f+.5f*Cos(Turn*32*u); // Corrugation.
                            float lap=1-Ease(.006f,.03f,Seam(3*u)); // Sheet overlap.
                            float joint=1-Ease(.003f,.016f,Seam(v)); // End joint.
                            float dx=Seam(6*u),dy=Seam(4*v); // Fastener distances, cycles.
                            float bolt=1-Ease(.00042f,.0023f,dx*dx+dy*dy); // Fastener coverage.
                            float edge=Max(lap,joint); // Edge exposure.
                            float corrosion=.26f*rain+.22f*wear+.18f*patch+.12f*grit+
                                            .14f*Fields.Run[q]+.18f*edge+.09f*(1-wave); // Rust field.
                            float rust=Ease(fadedSheet?.39f:.49f,
                                            fadedSheet?.68f:.77f,corrosion); // Rust coverage.
                            if(residential)rust*=.32f;
                            float faded=Ease(.26f,.76f,.35f*patch+.38f*rain+
                                              .27f*Fields.Run[q]); // Paint fading.
                            float peel=Ease(.59f,.8f,.42f*wear+.36f*fine+.22f*grit); // Paint loss.
                            V paint=shed?V.Lerp(RGB(91,35,29),RGB(149,76,60),faded):
                                         V.Lerp(RGB(69,76,79),RGB(137,133,119),faded); // Sheet colour.
                            if(fadedSheet)paint=V.Lerp(paint,RGB(116,86,72),.39f+.27f*rain);
                            if(surface==Green)paint=V.Lerp(RGB(39,82,59),RGB(74,125,81),faded);
                            if(surface==Tile)paint=V.Lerp(RGB(131,43,30),RGB(183,72,47),faded);
                            colour=paint*(.79f+.13f*wave+.07f*wear+.06f*grit-.14f*joint);
                            colour=V.Lerp(colour,RGB(116,62,37)*(.68f+.57f*grain),rust*.89f);
                            colour=V.Lerp(colour,RGB(105,105,93)*(.68f+.5f*rain),
                                          peel*(residential?.15f:fadedSheet?.83f:.52f));
                            colour=V.Lerp(colour,RGB(79,74,64),bolt);
                            height=.018f*wave+.003f*lap+.0017f*joint+.0028f*bolt
                                  +.00085f*(grit-.5f)+.0014f*rust-.0011f*peel;
                            metallic=(surface==Roof?.53f:.047f)*(1-rust);
                            metallic=Mix(metallic,.73f,bolt);
                            ao=1-.15f*edge-.083f*(1-wave);
                            smooth=.27f+.15f*wave+.08f*rain-.21f*rust-.05f*peel;
                            break;
                        }
                        case 8:
                        {
                            int boards=surface==Wood?16:7; // Boards per tile.
                            float plank=u*boards; // Board coordinate, cycles.
                            int id=(int)Floor(plank); // Board index.
                            float seam=1-Ease(.008f,.041f,Seam(plank)); // Board gap.
                            float dx=Seam(plank-.18f),dy=Seam(3*v); // Nail offsets, cycles.
                            float nail=1-Ease(.0009f,.005f,dx*dx+dy*dy); // Nail coverage.
                            float fibre=Fields.Run[q]; // Wood fibres.
                            float line=.5f+.5f*Sin(Turn*(119*u+.43f*patch+.14f*wear)); // Growth rings.
                            float board=H(id,817); // Individual board tint.
                            float bleach=Ease(.43f,.78f,.5f*rain+.26f*wear+.24f*fibre); // Bleaching.
                            float check=(1-Ease(.011f,.049f,Seam(37*u+.29f*wear)))
                                         *Ease(.55f,.8f,rain); // Timber checks.
                            V timber=surface==Wood?V.Lerp(RGB(88,71,54),RGB(145,134,113),bleach):
                                                   V.Lerp(RGB(41,36,31),RGB(77,68,56),bleach); // Albedo.
                            colour=timber*(.68f+.21f*board+.18f*fibre+.11f*line+.09f*grit-
                                           .42f*seam-.27f*check);
                            colour=V.Lerp(colour,RGB(56,53,47),nail);
                            height=.0028f*(fibre-.5f)+.0017f*(line-.5f)+.001f*(grit-.5f)
                                  -.007f*seam-.0039f*check+.0016f*nail;
                            ao=1-.46f*seam-.23f*check;
                            metallic=.53f*nail;
                            smooth=(surface==Pile?.41f:.24f)+.14f*rain-.09f*seam;
                            break;
                        }
                        case 9:
                        {
                            float leak=Ease(.53f,.79f,.56f*rain+.22f*wear+.22f*patch); // Rain streaks.
                            float spall=Ease(.7f,.89f,.46f*wear+.32f*fine+.22f*grit); // Spalling.
                            float course=1-Ease(.006f,.026f,Seam(10*v+.028f*wear)); // Mortar.
                            colour=RGB(220,217,204)*(.88f+.10f*patch+.05f*grit-.17f*leak-.04f*course);
                            colour=V.Lerp(colour,RGB(133,126,109),spall);
                            height=.004f*(wear-.5f)+.002f*(fine-.5f)+.0015f*(grit-.5f)
                                  -.003f*spall-.001f*course;
                            ao=1-.14f*spall;
                            smooth=.19f+.12f*rain;
                            break;
                        }
                        case 10:
                        {
                            float rust=Ease(.51f,.77f,.37f*rain+.29f*patch+
                                            .22f*wear+.12f*grit); // Rust coverage.
                            colour=V.Lerp(RGB(48,54,57)*(.69f+.62f*grain),RGB(112,63,35),rust);
                            height=.0013f*(fine-.5f)+.0008f*(grit-.5f)+.0019f*rust;
                            metallic=.79f*(1-rust);
                            smooth=.41f+.21f*rain-.33f*rust;
                            break;
                        }
                        case 11:
                        {
                            float film=Ease(.45f,.8f,.61f*rain+.39f*wear); // Salt film.
                            colour=V.Lerp(RGB(25,40,48),RGB(64,81,85),film*.65f);
                            height=.00016f*(fine-.5f);
                            smooth=.9f-.29f*film;
                            break;
                        }
                        case 12:
                        {
                            float groove=1-Ease(.009f,.09f,
                                         Seam(9*u+.18f*Sin(Turn*7*v))); // Tread coverage.
                            colour=RGB(31,33,34)*(.76f+.37f*grain-.23f*groove);
                            height=.0007f*(grit-.5f)-.0034f*groove;
                            ao=1-.21f*groove;
                            smooth=.24f+.22f*rain;
                            break;
                        }
                        case 13:
                        {
                            float scuff=Ease(.61f,.84f,.46f*wear+.26f*fine+.28f*grit); // Paint wear.
                            V paint=surface==Gear?RGB(48,104,105):RGB(206,78,32); // Equipment albedo.
                            colour=V.Lerp(paint*(.74f+.48f*grain),RGB(131,136,120),scuff);
                            height=.0012f*(fine-.5f)+.0009f*scuff;
                            smooth=.38f+.17f*rain-.14f*scuff;
                            metallic=.04f;
                            break;
                        }
                        case 14:
                        {
                            float twist=.5f+.5f*Cos(Turn*(11*u+4*v)); // Strand profile.
                            float fibre=.5f+.5f*Cos(Turn*(43*u+16*v+.1f*wear)); // Yarn profile.
                            colour=RGB(145,125,90)*(.57f+.24f*twist+.15f*fibre+.22f*grain);
                            height=.0027f*twist+.0006f*fibre+.00035f*grit;
                            ao=.79f+.21f*twist;
                            smooth=.2f+.14f*rain;
                            break;
                        }
                        case 15:
                        {
                            float fibre=.61f*blade+.39f*fine; // Feather detail.
                            colour=baseColour*(.95f+.1f*fibre);
                            height=.00036f*(fibre-.5f);
                            smooth=.13f+.08f*grain;
                            break;
                        }
                    }

                    relief[q]=height;
                    Colour[k]=Byte(colour.X);
                    Colour[k+1]=Byte(colour.Y);
                    Colour[k+2]=Byte(colour.Z);
                    Colour[k+3]=255;
                    Mask[k]=Byte(metallic);
                    Mask[k+1]=Byte(ao);
                    Mask[k+2]=255;
                    Mask[k+3]=Byte(smooth);
                }

                float dz=2*scale/n; // Physical derivative separation, m.
                for(int j=0;j<n;j++) // j is a texture row, pixels.
                {
                    int up=((j+1)%n)*n,down=((j+n-1)%n)*n; // Wrapped row offsets.
                    for(int i=0;i<n;i++) // i is a texture column, pixels.
                    {
                        int q=j*n+i,k=4*q; // Pixel and channel indices.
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
    }
}
