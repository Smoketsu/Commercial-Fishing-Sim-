using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Needle Sound. World dimensions are metres. Y points up.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.
        const string Rock="Basalt"; // Fresh basalt material key.
        const string Ash="Dolerite"; // Weathered basalt material key.
        const string Tide="Brine"; // Wet rock material key.
        const string Birds="Rookery"; // Stained nesting rock material key.
        const string Grass="Turf"; // Maritime grass material key.
        const string Lip="Heather"; // Dry turf material key.
        const string Chalk="Chalk"; // Bird deposit material key.
        const string Red="Oxide"; // Red siding material key.
        const string Roof="Zinc"; // Roofing material key.
        const string Wood="Oak"; // Timber material key.
        const string Pile="Creosote"; // Treated timber material key.
        const string White="Limewash"; // Painted masonry material key.
        const string Steel="Iron"; // Weathered metal material key.
        const string Pane="Glass"; // Unlit glass material key.
        const string Rubber="Rubber"; // Fender material key.
        const string Gear="Marine"; // Fishing equipment material key.
        const string Orange="Buoy"; // Float material key.
        const string Rope="Hemp"; // Rope material key.
        const string Brown="Tuff"; // Olive brown volcanic rock material key.
        const string Rust="Scoria"; // Iron-bearing tuff material key.
        const string Salt="Shell"; // Encrusted rock material key.
        const string Green="GreenRoof"; // Green roofing material key.
        const string Tile="RedRoof"; // Red roofing material key.
        const string Joint="Joint"; // Recessed fracture material key.
        const string Old="OldOxide"; // Faded siding material key.
        const string Breccia="Breccia"; // Mixed volcanic rock material key.
        const string Ochre="Ochre"; // Fresh volcanic rock material key.
        const string Moss="LedgeMoss"; // Damp moss material key.
        const string Ravine="Ravine"; // Shaded tuff material key.
        const string CaveRock="Cave"; // Unlit cave interior material key.
        const string Feather="Gannet"; // Pale plumage material key.
        const string Wing="FlightFeather"; // Dark primary feather material key.

        public static readonly string[] Surfaces={
            Rock,Ash,Tide,Birds,Grass,Lip,Red,Roof,Wood,Pile,White,Steel,
            Pane,Rubber,Gear,Orange,Rope,Chalk,Brown,Rust,Salt,Green,Tile,
            Joint,Old,Breccia,Ochre,Moss,Ravine,CaveRock,Feather,Wing
        }; // Non-emissive material keys in texture generation order.

        static readonly V X=V.UnitX; // East unit vector.
        static readonly V Y=V.UnitY; // Up unit vector.
        static readonly V Z=V.UnitZ; // North unit vector.
        const float Turn=2*PI; // Full revolution, radians.
        const float Deck=.6f; // Pier elevation, m.
        const float LightE=99; // Lighthouse easting, chart m.
        const float LightN=299; // Lighthouse northing, chart m.
        const float Plinth=11.35f; // Lighthouse footing elevation, m.
        const float Cell=136; // Horizontal mesh bucket width, m.
        const float Bed=-6.2f; // Submerged termination, m.
        const float Shoulder=38; // Coastal profile guide distance, m.
        const float Reach=308; // Mainland profile coordinate limit, m.
        const int Target=392000; // Desired complete triangle count.
        const int Limit=399600; // Detail allocation ceiling, triangles.
        const int BirdLimit=400; // Maximum individual birds.
        const int StackLimit=6990; // Triangle allowance per needle.
        const int Courses=30; // Number of available geological beds.
        static readonly V Summit=P(1115,580); // Island interior reference, m.

        public sealed class Piece
        {
            public string Surface; // Material key.
            public List<V> Points=new List<V>(); // Triangle positions, world m.
            public List<V> Normals=new List<V>(); // Unit shading normals.
            public List<UV> Uv=new List<UV>(); // Texture coordinates, repeats.
            internal V Low,High; // World bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Spatial mesh streams.
        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>(); // Active material and cell buckets.
        readonly List<Front> fronts=new List<Front>(); // Shaft-bearing wall intervals.
        readonly List<Rubble> rubble=new List<Rubble>(); // Rooted rockfall candidates.
        readonly List<Vault> vaults=new List<Vault>(); // Excavated sea caves.
        readonly List<Bench> benches=new List<Bench>(); // Intertidal causeways.
        int triangles; // Completed triangle count.
        int birdCount; // Completed individual bird count.

        // e,n are chart coordinates, m.
        static V P(float e,float n)=>ChartedWater.P(e,n);

        // x is a scalar. Result is a bounded fraction.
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

        // x is a lattice coordinate. seed identifies a field.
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
                case Rock:case Joint:case Birds:case CaveRock:return 7.6f;
                case Ash:case Breccia:return 9.3f;
                case Brown:case Rust:case Ochre:case Ravine:return 10.8f;
                case Moss:return 5.2f;
                case Tide:case Salt:return 5.8f;
                case Chalk:return 4.9f;
                case Grass:case Lip:return 9.6f;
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
            if(s==Brown || s==Rust || s==Ochre || s==Ravine)
                return new UV(u+.08f*Sin(p.Y*.36f),p.Y-.043f*u)/k;
            float v=p.Y+.13f*p.X-.076f*p.Z; // Inclined bedding coordinate, m.
            return new UV((u+.22f*Sin(v*.53f+u*.17f))/k,
                          (v+.17f*Sin(u*.74f+v*.13f))/k);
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

        sealed class Station
        {
            internal V Edge,Near,Far; // Chart shore and inland guide points, m.
            internal V In; // Inland displacement per profile metre.
            internal V Foot,Head,Top; // Wall foot, contact and crest, m.
            internal V Wet,Toe,Apron; // Waterline and shelf vertices, m.
            internal V[] Cap; // Shared cap vertices, m.
            internal Sample[] Beds; // Shared bed vertices and contour values.
            internal float Along,D,Width; // Continuous and segment chainage and length, m.
            internal float Cold,Bay,Wall; // Geological and harbour influence fractions.
            internal float Crown,Join,Set; // Crest, contact elevation and backing setback, m.
            internal float Cut,Scar,Cause,Back; // Incision, rockfall, bench and burial fractions.
            internal float Opening; // Signed opening-width fraction.
            internal float Corner; // Re-entrant cleft weight.
            internal float Fringe; // Turf descent below crest, m.
            internal int Segment,Seed,Cave; // Segment, variation and excavation identifiers.
            internal bool Island,Return,Basalt,Low; // Profile type flags.

            // d is the inland profile coordinate, m.
            internal V At(float d)
            {
                if(d<=Shoulder)return Edge+In*d;
                return V.Lerp(Near,Far,Sat((d-Shoulder)/(Reach-Shoulder)));
            }
        }

        struct Sample
        {
            internal V Point; // World position, m.
            internal V Normal; // Shared shading normal.
            internal float Sod; // Signed vegetation coverage.
            internal float Wet; // Moisture fraction.
        }

        struct Front
        {
            internal V A,B,C,D; // Left and right foot and contact positions, m.
            internal V T,F; // Along-wall and seaward unit axes.
            internal V L,R; // Safe shoreline anchors, m.
            internal float W,Gate; // Wall length, m, and harbour fraction.
            internal float Corner; // Cleft fraction.
            internal int Run,Seed; // Mesh and variation identifiers.
            internal bool Interior,Jamb,Dark; // Cave lining and lighting flags.
        }

        struct Rubble
        {
            internal V P,T,F; // Root position, m, and horizontal unit axes.
            internal float Size; // Nominal block radius, m.
            internal int Seed; // Variation index.
            internal string Mat; // Mineral key.
        }

        sealed class Vault
        {
            internal readonly List<Station> Line=new List<Station>(); // Ordered mouth profiles.
            internal int Id; // Excavation identifier.
        }

        struct Bench
        {
            internal V A,B,C,D; // Water and wall corners, m.
            internal int Id; // Causeway variation index.
        }

        struct Shaft
        {
            internal V A,B,T,F,Edge; // Endpoints, m, horizontal axes and shore anchor, m.
            internal float Width,Height,Gate; // Spacing, m, survival and harbour fractions.
            internal int Id,Bundle,Index,Joints; // Variation indices and fracture count.
            internal bool Inside,Jamb,Dark; // Cave and jamb flags.
            internal string Tone; // Principal basalt material.
        }

        // The mainland polygons meet at the western headland.
        static V[] CoastPath()
        {
            V[] west=NeedleSound.Map.Land[0],north=NeedleSound.Map.Land[1]; // Polygons, m.
            var result=new List<V>(); // Ordered exposed shore, m.
            for(int i=3;i<north.Length-1;i++)result.Add(north[i]); // Northern vertex.
            for(int i=4;i<west.Length-1;i++)result.Add(west[i]); // Southern vertex.
            return result.ToArray();
        }

        // path is the ordered shoreline, m. i is a vertex index.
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

        // Each pair is chainage and backing setback, m.
        static readonly float[][] Plans={
            new float[]{0,5,23,5,29,15.6f,57,15.6f,63,5,
                        101,5,107,16.5f,135,16.5f},
            new float[]{0,16.5f,18,16.5f,24,5.1f,46,5.1f,
                        53,16.9f,73,16.9f},
            new float[]{0,16.9f,15,16.9f,24,12,88,12,98,15.8f,112,15.8f},
            new float[]{0,15.8f,10,15.8f,16,5,22,5,28,15.1f,
                        58,15.1f,64,4.9f,96,4.9f,102,16.7f,129,16.7f,
                        135,5.2f,157,5.2f,163,15.1f,188,15.1f},
            new float[]{0,15.1f,23,15.1f,29,5.1f,62,5.1f,
                        68,15.3f,99,15.3f,105,5.2f,137,5.2f,
                        143,16.8f,165,16.8f,172,5,194,5}
        }; // Harbour plan controls, m.

        // a is the chart segment's first point, world m.
        static int PlanIndex(V a)
        {
            V p=ChartedWater.EN(a); // Chart coordinates, m.
            if(Abs(p.X-100)<.1f && Abs(p.Z-560)<.1f)return 0;
            if(Abs(p.X-130)<.1f && Abs(p.Z-430)<.1f)return 1;
            if(Abs(p.X-150)<.1f && Abs(p.Z-362)<.1f)return 2;
            if(Abs(p.X-138)<.1f && Abs(p.Z-252)<.1f)return 3;
            if(Abs(p.X-310)<.1f && Abs(p.Z-180)<.1f)return 4;
            return -1;
        }

        // plan contains chainage and setback pairs, m. d is chainage, m.
        static float PlanDepth(float[] plan,float d)
        {
            for(int i=2;i<plan.Length;i+=2) // i is a control coordinate.
                if(d<=plan[i])
                    return Mix(plan[i-1],plan[i+1],
                               Sat((d-plan[i-2])/(plan[i]-plan[i-2])));
            return plan[plan.Length-1];
        }

        // plan is a harbour segment index. Result is opening centre, m.
        static float CaveCentre(int plan)=>plan==0?82:plan==3?80:plan==4?45:-100;

        // plan is a harbour segment index. Result is opening half-width, m.
        static float CaveHalf(int plan)=>plan==0?7.45f:plan==3?7.2f:7.05f;

        // p is a world point, m. Result is fresh rockfall coverage.
        static float Scars(V p)
        {
            float a=V.Distance(p,P(1850,1112))/20; // North coast scar radius fraction.
            float b=V.Distance(p,P(625,68))/17; // South coast scar radius fraction.
            float c=V.Distance(p,P(1036,452))/16; // Island south scar radius fraction.
            float d=V.Distance(p,P(1258,521))/21; // Island east scar radius fraction.
            float e=V.Distance(p,P(1110,683))/15; // Island north scar radius fraction.
            return 1-Ease(.18f,1,Min(Min(a,b),Min(c,Min(d,e))));
        }

        // s is a station. u is height above the foot as a fraction.
        static float Drain(Station s,float u)
        {
            float q=s.Along; // Coastal chainage, m.
            int seed=s.Island?1441:1481; // Drainage province index.
            int cell=(int)Floor(q/83); // Broad drainage cell.
            float result=0; // Maximum local incision weight.
            for(int i=cell-1;i<=cell+1;i++) // i is a neighbouring watershed.
            {
                float centre=(i+.5f)*83+24*R(i,seed); // Main channel coordinate, m.
                float bend=(2.2f+4.7f*H(i,seed+1))*Sin(u*4.4f+4*H(i,seed+2)); // Bend, m.
                float width=5.4f+8.4f*H(i,seed+3); // Gully half-width, m.
                float strength=.36f+.64f*H(i,seed+4); // Drainage strength.
                float reach=H(i,seed+5)>.55f?1:Ease(.16f,.72f,u); // Channel persistence.
                float dist=Abs(q-centre-bend)/width; // Normalised channel distance.
                float cut=(1-Ease(.04f,1.17f,dist))*strength*reach; // Main incision.
                result=Max(result,cut);
                float tributary=centre+19+21*H(i,seed+6); // Secondary axis, m.
                float gap=Abs(q-tributary+3.3f*u)/(3.5f+4*H(i,seed+7)); // Chute distance.
                float chute=(1-Ease(.07f,1,gap))*Ease(.26f,.74f,u); // Short chute weight.
                result=Max(result,chute*(.31f+.48f*H(i,seed+8)));
            }
            float a=V.Distance(s.Edge,P(1060,440))/36; // Island bowl radius fraction.
            float b=V.Distance(s.Edge,P(1756,1090))/47; // Mainland bowl radius fraction.
            float c=V.Distance(s.Edge,P(1470,187))/43; // Southern bowl radius fraction.
            float bowl=1-Ease(.12f,1,Min(a,Min(b,c))); // Broad hollow weight.
            return Sat(Max(result,bowl*(.72f+.28f*u)));
        }

        // p is an island sample position, m. Result is drainage incision, m.
        static float Drainage(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Island offsets, m.
            float a=x+.32f*z-12+7*Sin(z*.052f)+3*Region(p,19,520); // West channel, m.
            float b=x-.54f*z-59+9*Sin(z*.037f+.4f); // East channel, m.
            float c=z+.24f*x-32+8*Sin(x*.042f); // Northern hollow, m.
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
            float broad=Region(p,172,530); // Mountain field.
            float hills=Region(p,78,531); // Hill field.
            float folds=Region(p,33,532); // Fold field.
            float run=Region(p,46,533)+.23f*Region(p,19,534); // Drainage field.
            float erosion=11*(1-Ease(.015f,.26f,Abs(run))); // Gully depth, m.
            return 101+34*broad+19*hills+7.5f*folds+
                   2.7f*Region(p,15,535)-erosion;
        }

        // s is a coast station. plan selects the harbour plan or minus one.
        static void Describe(Station s,int plan)
        {
            V en=ChartedWater.EN(s.Edge); // Chart position, m.
            float q=s.Along,d=s.D; // Coastal and segment chainage, m.
            float range=V.Distance(s.Edge,P(170,330)); // Harbour distance, m.
            float broad=Region(s.Edge,102,410); // Broad relief field.
            float rib=Region(s.Edge,43,411); // Regional buttress field.
            float chip=.31f*Field(q/7,412)+.16f*R(s.Seed,413); // Crest chips, m.
            float wear=Field(q/17,414); // Near-water erosion field.
            s.Cold=s.Island?0:Geology(en);
            s.Bay=s.Island?0:1-Ease(285,470,range);
            s.Wall=1;
            s.Basalt=!s.Island && s.Cold>.38f;
            s.Cut=Drain(s,.19f);
            s.Scar=Scars(s.Edge);
            s.Fringe=1.15f+3.44f*Ease(-.6f,.71f,Field(q/9,450))
                    +.64f*H(s.Seed,451);

            float upperCut=Drain(s,1); // Crest drainage influence.
            if(!s.Basalt)
            {
                float high=s.Island?IslandHigh(s.Near):MainlandHigh(s.Near); // Upland reference, m.
                float cap=s.Island?36+6*broad+5*rib:57+15*broad+9*rib; // Rock crown, m.
                s.Crown=Max(16,Min(high-3,cap-11*upperCut+chip));
                s.Set=Max(1.12f,4.1f+2.1f*wear+6.4f*s.Cut+
                           1.9f*s.Scar+1.21f*Field(q/31,452));
                s.Fringe=Min(6,s.Fringe+1.2f*upperCut);
                return;
            }

            float outer=Max(27,63+21*broad+12*rib-9*upperCut+chip); // Outer crest, m.
            float plateau=79-9*Ease(395,405,en.Z)-11*Ease(501,512,en.Z)
                          -8*Ease(218,230,en.X)-12*Ease(362,377,en.X); // Harbour terraces, m.
            float harbour=plateau+1.86f*Field(q/79,415)+chip; // Harbour crown, m.
            s.Crown=Mix(outer,harbour,s.Bay);
            s.Set=Max(3.85f,5.8f+1.86f*wear+3.4f*Ease(.1f,.8f,rib));
            float contactShift=0; // Local contact adjustment, m.

            if(plan>=0)
            {
                float[] controls=Plans[plan]; // Plan control pairs, m.
                s.Set=PlanDepth(controls,d)+.12f*Field(q/5.4f,416);
                float bay=Ease(5.2f,15.2f,s.Set); // Recess fraction.
                float shoulder=1-bay; // Projecting buttress fraction.
                float block=Field(q/31,417); // Local headland variation.
                s.Crown+=shoulder*(4.6f+1.9f*block)-bay*(1.2f+.8f*block);
                contactShift=shoulder*(2.55f+.61f*block)-.58f*bay;
                for(int k=2;k+2<controls.Length;k+=2) // k is a plan corner.
                {
                    float delta=controls[k+1]-Min(controls[k-1],controls[k+3]); // Relief, m.
                    if(delta>4)
                        s.Corner=Max(s.Corner,1-Ease(.1f,2.85f,Abs(d-controls[k])));
                }
                float first=plan==0?30:plan==3?29:plan==4?69:-100; // Bench start, m.
                float last=plan==0?56:plan==3?57:plan==4?98:-100; // Bench end, m.
                if(first>0)s.Cause=Ease(first-3,first,d)*(1-Ease(last,last+3,d));
                float centre=CaveCentre(plan),half=CaveHalf(plan); // Mouth centre and half-width, m.
                if(centre>0 && Abs(d-centre)<=half+.003f)
                {
                    s.Cave=plan==0?1:plan==3?2:3;
                    s.Opening=Max(-1,Min(1,(d-centre)/half));
                    s.Set=plan==0?5:plan==3?4.9f:5.1f;
                }
                if(plan==2 && d>10.2f && d<100.1f)
                {
                    s.Low=true;
                    s.Wall=0;
                    s.Set=Max(12,s.Set);
                    s.Crown=HarbourGrade(s.At(24));
                    s.Join=s.Crown;
                    return;
                }
                if(plan==2)
                {
                    s.Set=16.7f;
                    s.Crown=Min(s.Crown,55.5f);
                }
            }
            float fraction=.493f+.043f*Field(q/76,418)+
                           .031f*Field(q/113,419); // Contact fraction.
            s.Join=Max(.4f*s.Crown,Min(.64f*s.Crown,
                   s.Crown*fraction+contactShift+.21f*R(s.Seed,420)));
            if(s.Cave!=0)
            {
                float u=Abs(s.Opening); // Normalised distance from arch axis.
                float spring=Max(18.4f,s.Join-7.4f); // Roof spring elevation, m.
                float pointed=Pow(Max(0,1-u),.59f); // Pointed arch shape.
                s.Join=Mix(spring,s.Join+3.1f,pointed)+
                       .38f*Sin(PI*u)*R(s.Seed,421);
            }
        }

        // list receives distances, m. a,b are endpoints, m. step is spacing, m.
        static void Divide(List<float> list,float a,float b,float step)
        {
            int n=MaxI(1,(int)Ceiling((b-a)/step)); // Interval count.
            for(int i=0;i<n;i++)list.Add(Mix(a,b,(float)i/n)); // i is an interval start.
        }

        // path is an ordered shore, m. ring selects the island.
        // start is the first station variation index.
        static List<Station> Stations(V[] path,bool ring,int start)
        {
            var result=new List<Station>(); // Shared coast stations.
            int last=path.Length-1,seed=start; // Last vertex and next seed.
            float along=0; // Accumulated chainage, m.
            V[] near=new V[path.Length],far=new V[path.Length]; // Profile guides, m.
            for(int i=0;i<=last;i++) // i is a chart vertex.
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
                int plan=ring?-1:PlanIndex(a); // Local plan identifier.
                var cuts=new List<float>{0,length}; // Required feature coordinates, m.
                if(plan>=0)
                {
                    float[] controls=Plans[plan]; // Plan control coordinates, m.
                    for(int k=2;k<controls.Length;k+=2) // k is a control coordinate.
                        if(controls[k]<length-.01f)cuts.Add(controls[k]);
                    if(plan==0){cuts.Add(30);cuts.Add(56);}
                    if(plan==3){cuts.Add(29);cuts.Add(57);}
                    if(plan==4){cuts.Add(69);cuts.Add(98);}
                    if(plan==2)
                    {
                        cuts.Add(10);cuts.Add(11);
                        cuts.Add(99);cuts.Add(100.3f);
                    }
                    float centre=CaveCentre(plan),half=CaveHalf(plan); // Opening dimensions, m.
                    if(centre>0)
                    {
                        cuts.Add(centre-half);
                        cuts.Add(centre);
                        cuts.Add(centre+half);
                    }
                }
                cuts.Sort();
                var distances=new List<float>(); // Actual station distances, m.
                for(int k=0;k<cuts.Count-1;k++) // k is a feature interval.
                {
                    float l=cuts[k],r=cuts[k+1]; // Interval coordinates, m.
                    if(r-l<.001f)continue;
                    V mid=V.Lerp(a,b,(l+r)*.5f/length); // Midpoint, m.
                    float cold=Geology(ChartedWater.EN(mid)); // Columnar weight.
                    float spacing=ring?3.29f:cold>.32f?3.82f:4.86f; // Sampling distance, m.
                    if(plan>=0)
                    {
                        float delta=PlanDepth(Plans[plan],r)-PlanDepth(Plans[plan],l); // Step, m.
                        float ratio=Sqrt(1+delta*delta/((r-l)*(r-l))); // Plan length ratio.
                        spacing=2.18f/ratio;
                        if(Abs((l+r)*.5f-CaveCentre(plan))<CaveHalf(plan))
                            spacing=.98f;
                        if(plan==2 && l>=11 && r<=99)spacing=3.1f;
                    }
                    Divide(distances,l,r,spacing);
                }
                for(int k=0;k<distances.Count;k++) // k is a coast station.
                {
                    float d=distances[k],t=d/length; // Chainage, m, and segment fraction.
                    V edge=V.Lerp(a,b,t),guide=V.Lerp(near[i],near[i+1],t); // Guides, m.
                    var s=new Station{
                        Edge=edge,Near=guide,Far=V.Lerp(far[i],far[i+1],t),
                        In=(guide-edge)/Shoulder,Along=along+d,D=d,Width=length,
                        Segment=i,Seed=seed++,Island=ring
                    }; // Shared station.
                    Describe(s,plan);
                    result.Add(s);
                }
                along+=length;
            }
            if(ring)result.Add(result[0]);
            else
            {
                var end=new Station{
                    Edge=path[last],Near=near[last],Far=far[last],
                    In=(near[last]-path[last])/Shoulder,Along=along,
                    D=V.Distance(path[last-1],path[last]),Seed=seed,Segment=last-1
                }; // Terminal profile.
                Describe(end,-1);
                result.Add(end);
            }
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
                int count=MaxI(1,(int)Ceiling(length/Mix(1.84f,5.5f,buried))); // Intervals.
                for(int k=0;k<count;k++) // k is a segment subdivision.
                {
                    float t=(float)k/count; // Segment fraction.
                    V p=V.Lerp(a,b,t); // Perimeter point, m.
                    V en=ChartedWater.EN(p); // Chart coordinates, m.
                    float q=along+length*t; // Perimeter chainage, m.
                    float off=Abs(en.Z-LightN); // Gap offset, m.
                    float back=Max(Ease(80,108,off)*(1-Ease(117,140,en.X)),
                                   Ease(64,40,en.X)*Ease(27,60,off)); // Buried fraction.
                    float step=Ease(72,78,en.X)*(1-Ease(98,104,en.X)); // Inner bay fraction.
                    float second=Ease(47,54,off)*(1-Ease(70,77,off)); // Outer bay fraction.
                    float bay=Max(step,second); // Combined bay fraction.
                    float h=75.2f-8.6f*Ease(85,76,en.X)
                           -7.3f*Ease(74,84,off)+1.9f*Field(q/72,side+405)
                           +.31f*Field(q/8,side+402)+.16f*R(seed,404)-4.6f*bay; // Crest, m.
                    h=Mix(h,15+1.4f*Field(q/22,406),back);
                    float set=5.9f+8.5f*bay+.19f*Field(q/8,407); // Backing setback, m.
                    V guide=V.Lerp(p,centre,.71f); // Inland guide, m.
                    result.Add(new Station{
                        Edge=p,Near=guide,Far=centre,In=(guide-p)/Shoulder,
                        Along=q,D=length*t,Width=length,Segment=i,
                        Cold=1,Bay=1,Wall=1,Crown=h,Set=set,Basalt=true,
                        Join=h*(.508f+.04f*Field(q/64,408))+.17f*R(seed,409)-1.3f*bay,
                        Seed=seed++,Return=true,Back=back,
                        Fringe=1.3f+3.6f*Ease(-.6f,.6f,Field(q/8,410)),
                        Corner=Ease(.71f,.98f,bay)
                    });
                }
                along+=length;
            }
            result.Add(result[0]);
            return result;
        }

        // a,b are terrain samples. t is an interpolation fraction.
        static Sample Blend(Sample a,Sample b,float t)
        {
            return new Sample{
                Point=V.Lerp(a.Point,b.Point,t),
                Normal=Unit(V.Lerp(a.Normal,b.Normal,t),Y),
                Sod=Mix(a.Sod,b.Sod,t),Wet=Mix(a.Wet,b.Wet,t)
            };
        }

        // a,b are opposing sides of a vegetation contour.
        static Sample Crossing(Sample a,Sample b)
        {
            if(a.Sod<0)(a,b)=(b,a);
            Sample p=Blend(a,b,Sat(a.Sod/(a.Sod-b.Sod))); // Shared intersection.
            p.Sod=0;
            return p;
        }

        // s is a material. a,b,c are ordered samples. hill selects soft shading.
        void Skin(string s,Sample a,Sample b,Sample c,bool hill)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
            bool turf=s==Grass || s==Lip; // Grass material flag.
            float weight=hill?.94f:turf?.57f:.17f; // Shared normal contribution.
            V na=Unit(V.Lerp(n,a.Normal,weight),n); // First shading normal.
            V nb=Unit(V.Lerp(n,b.Normal,weight),n); // Second shading normal.
            V nc=Unit(V.Lerp(n,c.Normal,weight),n); // Third shading normal.

            // p is a world point, m. Result is texture repeats.
            UV Map(V p)=>turf?Project(p,n,s)*(hill?2.18f:2.52f):StoneUV(p,n,s);

            T(s,a.Point,b.Point,c.Point,V.Zero,Map(a.Point),Map(b.Point),
              Map(c.Point),na,nb,nc);
        }

        // stone and cover are material keys. a,b,c are terrain samples.
        // hill selects smooth terrain shading.
        void Ground(string stone,string cover,Sample a,Sample b,Sample c,bool hill)
        {
            bool ga=a.Sod>0,gb=b.Sod>0,gc=c.Sod>0; // Contour membership flags.
            if(ga==gb && gb==gc)
            {
                Skin(ga?cover:stone,a,b,c,hill);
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
            Sample ab=Crossing(a,b),ac=Crossing(a,c); // Contour intersections.
            string one=a.Sod>0?cover:stone; // Isolated corner material.
            string two=a.Sod>0?stone:cover; // Paired corner material.
            Skin(one,a,ab,ac,hill);
            Skin(two,ab,b,c,hill);
            Skin(two,ab,c,ac,hill);
        }

        // j is a geological bed index. Result is its undisturbed intercept, m.
        static float BedLevel(int j)
        {
            float y=-5; // Lowest formation intercept, m.
            for(int i=0;i<j;i++)y+=1.65f+4.14f*H(i,570); // i is a preceding bed.
            return y;
        }

        // q is coastal chainage, m. j is the geological bed index.
        static string BedRock(float q,int j)
        {
            float span=16+19*H(j,571); // Mineral province length, m.
            int i=(int)Floor((q+13*R(j,572))/span); // Province index.
            float value=H(j*149+i,573); // Mineral composition fraction.
            return value<.21f?Rust:value<.76f?Brown:value<.92f?Ochre:Ravine;
        }

        // s is a station. p is a bed vertex, m. ledge is a soil-bearing fraction.
        // j is the geological bed index. g is the local drainage fraction.
        static Sample BedSample(Station s,V p,float ledge,int j,float g)
        {
            float q=s.Along,y=p.Y; // Coastal chainage and elevation, m.
            float pocket=LandNoise((q+.23f*y)/5.1f,y/3.1f,561); // Soil pocket field.
            float wet=Sat(.25f+.62f*g+.24f*Region(p,20,562)); // Moisture fraction.
            float edge=y-s.Crown+s.Fringe+.61f*pocket; // Turf boundary distance, m.
            float patch=-1.13f+.81f*ledge+.76f*g+.67f*pocket
                        +.17f*R(s.Seed,j+581); // Sheltered ledge soil coverage.
            float sod=Max(edge/2,patch); // Signed grass coverage.
            if(y<2.2f || (s.Scar>.65f && edge<-.1f))sod=-1;
            return new Sample{
                Point=p,Normal=Unit(-s.In+Y*(.17f+.53f*ledge),Y),
                Sod=sod,Wet=wet
            };
        }

        // s is a tuff station. t is the alongshore unit direction.
        // room is the maximum lateral fracture displacement, m.
        static void WarmProfile(Station s,V t,float room)
        {
            float q=s.Along; // Coastal chainage, m.
            float drift=.078f*(Abs(Frac(q/151)*151-75.5f)-37.75f); // Bed dip, m.
            float fault=1.34f*Field(q/67,574)+.74f*Ease(42,46,q%173); // Fault throw, m.
            float bottom=s.Foot.Y,top=s.Crown; // Exposure limits, m.
            float rise=Max(1,top-bottom); // Exposed height, m.
            float retreat=Min(31-s.Set,8.2f+4.6f*Drain(s,1)+
                          2.6f*Region(s.Edge,62,575)); // Upper retreat, m.
            float last=bottom; // Previous bed boundary, m.
            var rows=new Sample[2*Courses+2]; // Paired lip and recess samples.
            rows[0]=BedSample(s,s.Foot,0,0,s.Cut);
            int at=1; // Next profile row index.
            s.Top=s.At(Min(34,s.Set+retreat))+Y*top;

            for(int j=1;j<=Courses;j++) // j is an absolute geological bed.
            {
                float height=BedLevel(j); // Undeformed bed level, m.
                float notch=.57f*Field(q/4.1f,576+j)+.31f*R(s.Seed,610+j); // Edge chips, m.
                float raw=height+drift+fault+.53f*Field(q/22,650+j)+notch; // Boundary, m.
                float level=Max(last,Min(top,raw)); // Exposed boundary, m.
                float u=Sat((level-bottom)/rise); // Normalised height.
                float interior=Sin(PI*u); // Interior displacement fraction.
                float g=Drain(s,u); // Winding drainage depth fraction.
                float survival=Sat((level-last)/.64f)*Sat((top-level)/.73f); // Lip survival.
                float length=7.3f+15.7f*H(j,690); // Ledge persistence, m.
                float ledge=Ease(-.24f,.49f,Field((q+4.1f*j)/length,691+j)); // Ledge coverage.
                float hard=.28f+1.32f*H(j,730); // Maximum bed projection, m.
                float merge=Ease(-.73f,-.16f,Field(q/17,731+j/2)); // Local bed separation.
                float projection=hard*survival*ledge*merge; // Exposed lip depth, m.
                float shear=q+.18f*level+1.23f*Field(level/7,770); // Joint coordinate, m.
                float cut=1-Ease(.03f,.27f,Abs(Field(shear/7.2f,771))); // Upright fissure.
                float spall=LandNoise(shear/5.1f,level/4.3f,772); // Spalled blocks.
                float hollow=Ease(.26f,.72f,
                    LandNoise((q-.22f*level)/6.7f,level/4.8f,773)); // Alcove weight.
                float mass=LandNoise((q+.31f*level)/11.5f,level/8.6f,774); // Large mass relief.
                float middle=s.Set+retreat*(.56f*u+.44f*u*u)+
                             interior*(1.74f*mass+1.17f*spall+1.62f*cut+
                             2.65f*hollow+6.2f*(g-s.Cut)+1.8f*s.Scar); // Wall setback, m.
                middle=Max(.81f,Min(35,middle));
                float side=H(j,775)>.29f?1:-.51f; // Ledge direction sign.
                float offset=projection*side; // Signed ledge depth, m.
                float slip=room*interior*(.53f*R(s.Seed,j+780)+
                           .35f*Field((q+.31f*level)/4.3f,815)); // Lateral fracture, m.
                V move=t*slip; // Displacement along cliff, m.
                V nose=s.At(Max(.42f,middle-.57f*offset))+move+Y*level; // Lower lip, m.
                V back=s.At(Min(36,middle+.43f*offset))+move+
                       Y*Min(top,level+.087f*projection); // Recessed lip, m.
                if(projection<.085f)back=nose;
                if(level<=bottom+.001f)nose=back=s.Foot;
                if(level>=top-.001f)nose=back=s.Top;
                float soil=offset>.21f?Sat(offset/1.13f):0; // Soil-bearing ledge fraction.
                rows[at++]=BedSample(s,nose,soil*.69f,j,g);
                rows[at++]=BedSample(s,back,soil,j,g);
                last=level;
            }
            rows[at]=BedSample(s,s.Top,1,Courses+1,Drain(s,1));
            s.Beds=rows;
        }

        // s is a basalt profile. t is its tangent. room is lateral freedom, m.
        static void ColdProfile(Station s,V t,float room)
        {
            float q=s.Along; // Coastal chainage, m.
            if(s.Low)
            {
                s.Head=s.Foot;
                s.Top=s.At(24)+Y*HarbourGrade(s.At(24));
                s.Cap=new[]{s.Foot,s.Top,s.Near+Y*HarbourGrade(s.Near)};
                return;
            }
            float headD=s.Set+.53f+.28f*Field(q/39,614); // Contact backing setback, m.
            float high=Max(s.Foot.Y+.55f,s.Join); // Contact elevation, m.
            float scale=Max(.35f,s.In.Length()); // Guide displacement per metre.
            float depth=(3.43f+.33f*Field(q/9,615))/scale; // Nose projection, m.
            float lipD=Max(.23f,headD-depth); // Overhang setback, m.
            float topD=Min(34.8f,headD+8.1f+2.6f*Field(q/35,616)); // Crest setback, m.
            float height=Max(.6f,s.Crown-high); // Cap thickness, m.
            int count=s.Bay>.43f && s.Back<.63f?15:10; // Irregular cap intervals.
            if(s.Back>.76f)count=5;
            s.Head=s.At(headD)+Y*high;
            s.Top=s.At(topD)+Y*s.Crown;
            var row=new V[count+3]; // Shared irregular cap profile, m.
            row[0]=s.Head;
            row[1]=s.At(lipD)+Y*(high+Min(.34f,height*.12f));
            float previous=.34f; // Previous vertical displacement, m.
            for(int j=1;j<count;j++) // j is a fractured cap horizon.
            {
                float u=(float)j/count; // Nominal height fraction.
                float envelope=Sin(PI*u); // Interior deformation fraction.
                float baseY=high+height*u; // Undeformed elevation, m.
                float wave=2.15f*Sin(q*.31f+u*3.6f)+
                           1.42f*Field(q/7.3f+u*1.8f,617); // Sweeping fracture rise, m.
                float distort=.53f*R(s.Seed,620+j)+
                              .72f*Field(q/5.4f+j*.31f,642); // Broken fracture height, m.
                float y=baseY+envelope*(wave+distort); // Initial elevation, m.
                float gap=Min(.37f,height/(count*3)); // Minimum row separation, m.
                y=Max(high+previous+gap,Min(s.Crown-(count-j)*gap,y));
                previous=y-high;
                float v=Sat((y-high)/height); // Actual vertical fraction.
                float shear=q+.49f*y+2.3f*Sin(y*.23f+q*.051f); // Sweeping fissure, m.
                float billow=LandNoise((q+.32f*y)/11.4f,
                                      (y-.27f*q)/10.1f,643); // Large mass field.
                float lump=LandNoise(shear/4.6f,(y-.35f*q)/4.1f,644); // Broken mass field.
                float recess=Ease(.13f,.71f,
                    LandNoise((q-.51f*y)/8.2f,(y+.27f*q)/5.8f,645)); // Hollow fraction.
                float cleft=1-Ease(.025f,.21f,
                    Abs(Field((shear+1.2f*lump)/6.6f,646))); // Curved fracture fraction.
                float small=.52f*R(s.Seed,650+j); // Short chip relief, m.
                float rough=2.63f*billow+1.16f*lump+2.17f*recess+
                            .94f*cleft+small; // Combined relief, m.
                float ledge=Ease(.29f,.79f,LandNoise(q/4.1f,y/3.4f,673)); // Local lip weight.
                float d=Mix(lipD,topD,Ease(.08f,1,v))+
                        (.47f+.53f*envelope)*rough-1.27f*ledge; // Recess, m.
                d+=s.Corner*(.7f+1.22f*envelope);
                float slip=room*(.53f*R(s.Seed,680+j)+
                           .41f*Field((q+.63f*y)/3.3f,702)); // Lateral displacement, m.
                row[j+1]=s.At(Max(.23f,Min(35.7f,d)))+t*slip+Y*y;
            }
            row[count+1]=s.Top;
            row[count+2]=s.Near+Y*(s.Crown+.73f+.47f*Field(q/15,748));
            s.Cap=row;
        }

        // line is a profile list. ring selects a closed coast.
        static void Profiles(List<Station> line,bool ring)
        {
            int last=line.Count-1; // Last station index.
            int count=ring?last:last+1; // Unique station count.
            for(int i=0;i<count;i++) // i is a shared profile.
            {
                Station s=line[i]; // Current station.
                Station l=line[i==0?(ring?last-1:0):i-1]; // Previous station.
                Station r=line[i==last?last:i+1]; // Next station.
                V t=Unit(r.Edge-l.Edge,X); // Alongshore axis.
                float clearance=Min(V.Distance(s.Edge,l.Edge),V.Distance(s.Edge,r.Edge)); // Span, m.
                float room=Min(.73f,.22f*clearance); // Lateral freedom, m.
                float q=s.Along; // Coastal chainage, m.
                float wave=Field(q/11,750); // Near-shore wear.
                float shelf=Ease(-.62f,.55f,Field(q/26,751)); // Ledge survival.
                float wet=Max(0,.32f+.38f*wave+.21f*R(s.Seed,752)); // Waterline recess, m.
                wet=Min(wet,s.Set*.19f);
                float toe=Mix(wet,s.Set,.16f+.12f*shelf); // First shelf break, m.
                float apron=Mix(wet,s.Set,.53f+.08f*wave); // Second shelf break, m.
                float ty=.09f+shelf*(.43f+.15f*R(s.Seed,753)); // First break elevation, m.
                float baseY=Max(.17f,.28f+2.1f*shelf+.27f*wave); // Foot elevation, m.
                float ay=Mix(ty,baseY,.48f); // Apron elevation, m.
                if(!s.Basalt)
                {
                    float group=.5f+.5f*Field(q/32,754); // Broad scree distribution.
                    float accumulation=Sat(.46f*s.Cut+.39f*group+.23f*s.Scar); // Debris fraction.
                    float width=Flat(s.At(s.Set)-s.At(wet)).Length(); // Apron run, m.
                    float slope=Tan((30+6*H(s.Seed/13,755))*PI/180); // Debris gradient.
                    baseY=Min(5.4f,.37f+width*slope*(.34f+.48f*accumulation));
                    baseY+=.22f*Field(q/6.7f,756);
                    ty=Mix(.09f,baseY*.25f,shelf);
                    ay=baseY*(.46f+.08f*Field(q/8,757));
                }
                if(s.Cause>.01f)
                {
                    wet*=1-s.Cause;
                    ty=Mix(ty,.12f,s.Cause);
                    ay=Mix(ay,1.1f,s.Cause);
                    baseY=Mix(baseY,2.67f,s.Cause);
                }
                if(s.Cave!=0)
                {
                    wet=0;toe=.65f;apron=s.Set*.54f;
                    ty=.12f;ay=.15f;
                    baseY=.18f+.06f*H(s.Seed,758);
                }
                if(s.Return)
                {
                    wet=0;
                    toe=s.Set*.23f;apron=s.Set*.61f;
                    ty=.38f;ay=1.06f;
                    baseY=1.86f+.25f*shelf;
                }
                if(s.Low)
                {
                    wet=0;toe=1.7f;apron=5.4f;
                    ty=.21f;
                    ay=HarbourGrade(s.At(apron))*.72f;
                    baseY=HarbourGrade(s.At(s.Set));
                }
                s.Wet=s.At(wet);
                s.Toe=s.At(toe)+Y*Max(.04f,ty);
                s.Apron=s.At(apron)+Y*Max(.08f,ay);
                s.Foot=s.At(s.Set)+Y*Max(.12f,baseY);
                if(s.Basalt)ColdProfile(s,t,room);
                else WarmProfile(s,t,room);
            }
        }

        // a,b are adjacent shoreline stations.
        void Shelf(Station a,Station b)
        {
            V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Chart shore axes.
            V l=a.Edge+Y*Bed,r=b.Edge+Y*Bed; // Submerged edge, m.
            float q=(a.Along+b.Along)*.5f; // Local chainage, m.
            float damp=Field(q/8,840)+.23f*R(a.Seed,841); // Wetness field.
            bool warm=!a.Basalt && !b.Basalt; // Tuff shore flag.
            string stone=warm?BedRock(q,0):damp>.57f?Ash:damp<-.12f?Tide:Rock; // Mineral.
            if(a.Cave!=0 || b.Cave!=0)stone=Tide;
            Q(Tide,l,r,b.Wet,a.Wet,f);
            Q(damp>.72f && !warm?Salt:Tide,a.Wet,b.Wet,b.Toe,a.Toe,V.Zero);
            Q(warm?stone:damp>.17f?Rock:Tide,a.Toe,b.Toe,b.Apron,a.Apron,V.Zero);
            Q(stone,a.Apron,b.Apron,b.Foot,a.Foot,V.Zero);
            if(a.Return || a.Cave!=0 || b.Cave!=0 ||
               a.Cause>.05f || b.Cause>.05f || a.Low || b.Low)return;
            float cluster=Ease(-.56f,.71f,Field(q/19,842)); // Boulder grouping.
            int count=(int)(.35f+2.4f*cluster+2.7f*a.Cut+4.1f*a.Scar); // Candidate count.
            for(int i=0;i<count;i++) // i is a rooted rockfall candidate.
            {
                int seed=82000+a.Seed*11+i; // Rockfall seed.
                float u=.11f+.78f*H(seed,843); // Along-interval fraction.
                float v=.08f+.85f*H(seed,844); // Shelf fraction.
                V foot=V.Lerp(a.Foot,b.Foot,u); // Wall root, m.
                V edge=V.Lerp(a.Wet,b.Wet,u); // Water root, m.
                V p=V.Lerp(edge,foot,v); // Candidate slope position, m.
                float size=.38f+.78f*H(seed,845)+a.Scar*.68f; // Nominal radius, m.
                p.Y-=.31f*size;
                if(H(seed,846)>.76f && a.Cut<.3f && a.Scar<.2f)
                    p=edge+f*(.09f+.19f*H(seed,847))-Y*.22f;
                string mat=a.Scar>.45f?Ochre:warm?BedRock(q,i+1):
                           p.Y<.67f?Tide:Rock; // Fragment material.
                rubble.Add(new Rubble{P=p,T=t,F=f,Size=size,Seed=seed,Mat=mat});
            }
        }

        // a,b are neighbouring tuff profiles.
        void WarmWall(Station a,Station b)
        {
            Sample[] left=a.Beds,right=b.Beds; // Shared bed samples.
            float q=(a.Along+b.Along)*.5f; // Local chainage, m.
            for(int j=0;j<left.Length-1;j++) // j is a paired bed interval.
            {
                Sample l=left[j],r=right[j],u=left[j+1],v=right[j+1]; // Surface corners.
                if(l.Point==u.Point && r.Point==v.Point)continue;
                int course=(j+1)/2; // Geological course index.
                V p=(l.Point+r.Point+u.Point+v.Point)*.25f; // Patch centre, m.
                float height=Sat(p.Y/Max(1,(a.Crown+b.Crown)*.5f)); // Relative height.
                float g=(Drain(a,height)+Drain(b,height))*.5f; // Drainage weight.
                float breakage=LandNoise((q+.27f*p.Y)/7.4f,p.Y/5.8f,950); // Fracture field.
                float scar=(a.Scar+b.Scar)*.5f+.24f*breakage; // Fresh exposure fraction.
                string stone=BedRock(q,course); // Local bed mineral.
                if(g>.68f || breakage<-.59f)stone=Ravine;
                if(scar>.55f && height>.13f && height<.93f)stone=Ochre;
                if((j&1)==1 && H(course,951)>.57f)stone=BedRock(q,course+1);
                if(((a.Seed+j)&1)==0)
                {
                    Ground(stone,Grass,l,r,v,false);
                    Ground(stone,Grass,l,v,u,false);
                }
                else
                {
                    Ground(stone,Grass,l,r,u,false);
                    Ground(stone,Grass,r,v,u,false);
                }
            }
        }

        // s is a station. p is a rough cap vertex, m.
        static Sample CapSample(Station s,V p)
        {
            float y=p.Y; // Elevation, m.
            float q=s.Along; // Chainage, m.
            float wet=LandNoise((q+.25f*y)/4.6f,y/3.3f,960); // Moisture field.
            float fringe=y-s.Crown+s.Fringe+.54f*wet; // Turf descent, m.
            float pocket=LandNoise((q-.31f*y)/3.5f,y/2.8f,961); // Ledge cover field.
            float sod=Max(fringe*.51f,pocket-.72f-.31f*(1-Ease(s.Join,s.Crown,y)));
            return new Sample{
                Point=p,Normal=Unit(-s.In+Y*.38f,Y),
                Sod=sod,Wet=.5f+.5f*wet
            };
        }

        // a,b,c are ordered rock samples. seed selects mineral variation.
        // top is the nearby crown elevation, m.
        void CapTriangle(Sample a,Sample b,Sample c,int seed,float top)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Face normal.
            V p=(a.Point+b.Point+c.Point)/3; // Surface centre, m.
            float field=LandNoise((p.X+.42f*p.Y+.3f*p.Z)/6.1f,
                                   (p.Z-.33f*p.Y)/5.2f,962); // Large mineral field.
            float damp=(a.Wet+b.Wet+c.Wet)/3; // Moisture fraction.
            float upper=Ease(top-21,top-3,p.Y); // Upper rock fraction.
            string mat=field<-.43f?Rock:field>.26f?Breccia:Ash; // Local mineral.
            if(n.Y<-.47f && field<.25f)mat=Joint;
            else if(n.Y>.41f && damp>.56f)mat=Moss;
            else if(upper>.39f && damp>.76f && field>.04f)mat=Moss;
            if(n.Y<-.24f)
            {
                a.Sod=-1;b.Sod=-1;c.Sod=-1;
            }
            Ground(mat,Grass,a,b,c,false);
        }

        // a,b are adjacent basalt stations.
        void UpperBasalt(Station a,Station b)
        {
            V[] left=a.Cap,right=b.Cap; // Shared upper profile edges, m.
            int lastA=left.Length-2,lastB=right.Length-2; // Exposed crest indices.
            float crown=(a.Crown+b.Crown)*.5f; // Mean crest elevation, m.
            string contact=a.Cave!=0 && a.Cave==b.Cave?Joint:
                           a.Corner+b.Corner>1.2f?Joint:Rock; // Undercut material.
            Q(contact,left[0],right[0],right[1],left[1],V.Zero);
            int i=1,j=1; // Current left and right vertices.
            while(i<lastA || j<lastB)
            {
                float x=i<lastA?(float)i/(lastA-1):2; // Next left course fraction.
                float y=j<lastB?(float)j/(lastB-1):2; // Next right course fraction.
                int seed=a.Seed*37+i*3+j; // Fracture variation index.
                Sample l=CapSample(a,left[i]),r=CapSample(b,right[j]); // Lower samples.
                if(Abs(x-y)<.0001f && i<lastA && j<lastB)
                {
                    Sample u=CapSample(a,left[i+1]),v=CapSample(b,right[j+1]); // Upper samples.
                    V normal=Unit(V.Cross(r.Point-l.Point,u.Point-l.Point),Y); // Patch normal.
                    bool trail=i+1<lastA && normal.Y>-.24f && normal.Y<.35f &&
                               H(seed,963)>.982f && crown-u.Point.Y<19 &&
                               Min(u.Sod,v.Sod)<0; // Sparse nesting stain flag.
                    if(trail)
                    {
                        float reach=Max(.7f,((u.Point.Y-l.Point.Y)+(v.Point.Y-r.Point.Y))*.5f);
                        Streak(l.Point,r.Point,v.Point,u.Point,V.Zero,H(seed,964),reach);
                    }
                    else if(H(seed,831)>.5f)
                    {
                        CapTriangle(l,r,v,seed,crown);
                        CapTriangle(l,v,u,seed+1,crown);
                    }
                    else
                    {
                        CapTriangle(l,r,u,seed,crown);
                        CapTriangle(r,v,u,seed+1,crown);
                    }
                    i++;j++;
                }
                else if(x<y)
                {
                    CapTriangle(l,r,CapSample(a,left[i+1]),seed,crown);
                    i++;
                }
                else
                {
                    CapTriangle(l,r,CapSample(b,right[j+1]),seed,crown);
                    j++;
                }
            }
        }

        // a,b are basalt endpoints. run identifies the connected coastline.
        void LowerBasalt(Station a,Station b,int run)
        {
            if(a.Cave!=0 && a.Cave==b.Cave)
            {
                Vault vault=null; // Matching excavation.
                for(int i=0;i<vaults.Count;i++) // i is a registered excavation.
                    if(vaults[i].Id==a.Cave)vault=vaults[i];
                if(vault==null)
                {
                    vault=new Vault{Id=a.Cave};
                    vaults.Add(vault);
                    vault.Line.Add(a);
                }
                vault.Line.Add(b);
                return;
            }
            V t=Unit(Flat(b.Foot-a.Foot),X); // Actual stepped-wall tangent.
            V f=V.Cross(t,Y); // Seaward normal.
            float w=Flat(b.Foot-a.Foot).Length(); // Actual wall width, m.
            if(w<.13f || Max(a.Back,b.Back)>.76f ||
               Min(a.Head.Y,b.Head.Y)<5)
            {
                Q(Rock,a.Foot,b.Foot,b.Head,a.Head,V.Zero);
                return;
            }
            fronts.Add(new Front{
                A=a.Foot,B=b.Foot,C=a.Head,D=b.Head,
                T=t,F=f,L=a.Edge,R=b.Edge,W=w,Gate=(a.Bay+b.Bay)*.5f,
                Corner=(a.Corner+b.Corner)*.5f,Seed=a.Seed,Run=run,
                Jamb=a.Cave!=0 || b.Cave!=0
            });
        }

        // vault is an ordered opening in a straight chart segment.
        void Excavate(Vault vault)
        {
            List<Station> line=vault.Line; // Ordered opening profiles.
            int n=line.Count,last=n-1; // Profile count and last profile index.
            if(n<3)return;
            V t=Unit(Flat(line[last].Head-line[0].Head),X); // Across-mouth axis.
            V f=V.Cross(t,Y); // Seaward axis.
            float length=vault.Id==1?23.8f:vault.Id==2?21.7f:19.8f; // Excavation depth, m.
            const int steps=11; // Tunnel depth intervals.
            var roof=new V[steps+1,n]; // Shared arch vertices, m.
            var floor=new V[steps+1,n]; // Wet channel vertices, m.
            for(int j=0;j<=steps;j++) // j is a longitudinal section.
            {
                float u=(float)j/steps; // Excavation depth fraction.
                float depth=length*u; // Inland displacement, m.
                for(int i=0;i<n;i++) // i is an arch sample.
                {
                    Station s=line[i]; // Mouth station.
                    float edge=s.Opening; // Signed mouth coordinate.
                    float move=.73f*Sin(u*PI)*Sin(4.3f*u); // Tunnel meander, m.
                    float narrow=1.32f*u*edge; // Convergence, m.
                    V shift=-f*depth+t*(move-narrow); // Plan displacement, m.
                    float drop=u*(3.8f+1.4f*Abs(edge))+
                               .88f*Sin(PI*u)*R(i+vault.Id*41,j+800); // Roof relief, m.
                    roof[j,i]=s.Head+shift-Y*drop;
                    V p=s.Foot+shift; // Floor position, m.
                    if(j>0)p.Y=.16f+.13f*H(i+vault.Id*31,j+810)+.04f*Sin(u*PI);
                    floor[j,i]=p;
                }
            }
            for(int j=0;j<steps;j++) // j is a tunnel interval.
            {
                bool deep=length*j/steps>=5.6f; // Near-black interior flag.
                string shadow=deep?CaveRock:Joint; // Roof and side shade.
                for(int i=0;i<last;i++) // i is an arch interval.
                {
                    Q(shadow,roof[j,i],roof[j,i+1],roof[j+1,i+1],roof[j+1,i],-Y);
                    Q(deep?CaveRock:Tide,floor[j,i],floor[j,i+1],floor[j+1,i+1],floor[j+1,i],Y);
                }
                for(int side=0;side<2;side++) // side selects a jamb.
                {
                    int k=side==0?0:last; // Arch endpoint index.
                    V a=floor[j,k],b=floor[j+1,k]; // Lower edge, m.
                    V c=roof[j+1,k],d=roof[j,k]; // Upper edge, m.
                    V tangent=Unit(Flat(b-a),-f); // Into-cave direction.
                    if(side==1)
                    {
                        (a,b)=(b,a);
                        (c,d)=(d,c);
                        tangent=-tangent;
                    }
                    V inward=V.Cross(tangent,Y); // Visible direction into tunnel.
                    fronts.Add(new Front{
                        A=a,B=b,C=d,D=c,L=line[k].Edge,R=line[k].Edge,
                        T=tangent,F=inward,W=Flat(b-a).Length(),Gate=1,
                        Seed=75000+vault.Id*100+side*20+j,
                        Run=10+vault.Id*2+side,Jamb=true,Interior=true,Dark=deep
                    });
                }
            }
            for(int i=0;i<last;i++) // i is a rear arch interval.
                Q(CaveRock,floor[steps,i],floor[steps,i+1],
                  roof[steps,i+1],roof[steps,i],f);
        }

        // s is a coast station. Result is its visible wall boundary, m.
        static List<V> Exposed(Station s)
        {
            var result=new List<V>{s.Foot}; // Ordered wall vertices, m.
            if(s.Low)
            {
                result.Add(s.Top);
            }
            else if(s.Basalt)
            {
                for(int i=0;i<s.Cap.Length-1;i++)result.Add(s.Cap[i]); // i is a cap index.
            }
            else
            {
                for(int i=1;i<s.Beds.Length;i++) // i is a bed index.
                {
                    V p=s.Beds[i].Point; // Exposed corner, m.
                    if(V.DistanceSquared(p,result[result.Count-1])>1e-8f)result.Add(p);
                }
            }
            return result;
        }

        // a,b are profiles on opposite sides of a geological transition.
        void Transition(Station a,Station b)
        {
            List<V> left=Exposed(a),right=Exposed(b); // Shared boundary points, m.
            int i=0,j=0; // Current left and right vertices.
            while(i+1<left.Count || j+1<right.Count)
            {
                float u=i+1<left.Count?(left[i+1].Y-a.Foot.Y)/
                        Max(.1f,a.Top.Y-a.Foot.Y):100; // Left height fraction.
                float v=j+1<right.Count?(right[j+1].Y-b.Foot.Y)/
                        Max(.1f,b.Top.Y-b.Foot.Y):100; // Right height fraction.
                if(u<=v)
                {
                    Tri(Breccia,left[i],right[j],left[i+1],V.Zero);
                    i++;
                }
                else
                {
                    Tri(Breccia,left[i],right[j],right[j+1],V.Zero);
                    j++;
                }
            }
        }

        // s is a station. Result is the first continuous inland point, m.
        static V ShoulderPoint(Station s)
        {
            if(s.Low)return s.Near+Y*HarbourGrade(s.Near);
            if(s.Basalt)return s.Cap[s.Cap.Length-1];
            float high=s.Island?IslandHigh(s.Near):MainlandHigh(s.Near); // Slope target, m.
            float distance=Flat(s.Near-s.Top).Length(); // Crest-to-guide run, m.
            float rise=Min(distance*.54f,Max(.6f,(high-s.Crown)*.41f)); // First slope rise, m.
            return s.Near+Y*(s.Crown+rise);
        }

        // s is a station. t is an inland fraction. start is shoulder elevation, m.
        static V InlandPoint(Station s,float t,float start)
        {
            float u=.59f*t+.41f*t*t; // Inland sampling fraction.
            float d=Mix(Shoulder,Reach,u); // Profile distance, m.
            V p=s.At(d); // Horizontal sample, m.
            float height; // Terrain elevation, m.
            if(s.Island)
            {
                float high=IslandHigh(p); // Analytic dome elevation, m.
                height=Mix(start,Max(start,high),Ease(0,.43f,u));
                if(u>.43f)height=Mix(height,high,Ease(.43f,.76f,u));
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
                V en=ChartedWater.EN(p); // Chart coordinates, m.
                float low=HarbourGrade(p); // Harbour ground, m.
                float bay=1-Ease(198,466,V.Distance(p,P(170,330))); // Local bay weight.
                float ridge=Mix(MainlandHigh(p),65+7*Region(p,65,536),bay); // Upland target, m.
                float openGap=1-Ease(25,76,Abs(en.Z-LightN)); // Gap influence.
                openGap*=1-Ease(112,158,en.X);
                float high=Mix(ridge,low,openGap); // Local ground target, m.
                if(s.Low)high=Mix(low,high,Ease(.21f,.86f,u));
                height=Mix(start,high,Ease(0,.36f,u));
                if(!s.Basalt && u<.33f)height=Max(start,height);
            }
            return p+Y*height;
        }

        // p is a terrain sample, m. island selects island gradients.
        static V HillNormal(V p,bool island)
        {
            const float delta=2.2f; // Derivative half-distance, m.
            float dx=island?IslandHigh(p+X*delta)-IslandHigh(p-X*delta):
                            MainlandHigh(p+X*delta)-MainlandHigh(p-X*delta); // East rise, m.
            float dz=island?IslandHigh(p+Z*delta)-IslandHigh(p-Z*delta):
                            MainlandHigh(p+Z*delta)-MainlandHigh(p-Z*delta); // North rise, m.
            return Unit(new V(-dx,2*delta,-dz),Y);
        }

        // p is a terrain point, m. n is the shared shading normal.
        // crest selects the grass-bearing rock edge.
        static Sample HillSample(V p,V n,bool crest)
        {
            float wet=Sat(.41f+.32f*Region(p,38,851)+.21f*Region(p,15,852)); // Moisture.
            float sod=n.Y-.48f+.18f*Region(p,25,853)+.12f*Region(p,8,854); // Grass mask.
            if(crest)sod=Max(.12f,sod);
            if(p.Y<.86f)sod=-1;
            return new Sample{Point=p,Normal=n,Sod=sod,Wet=wet};
        }

        // a,b,c are ordered inland terrain samples.
        void HillTriangle(Sample a,Sample b,Sample c)
        {
            V n=V.Cross(b.Point-a.Point,c.Point-a.Point); // Double area vector, square m.
            if(n.Y<0)(b,c)=(c,b);
            Ground(Brown,Grass,a,b,c,true);
        }

        // line is a complete shoreline. ring selects a closed perimeter.
        // Every crest interval survives. The deep terrain uses sparse stations.
        void Hills(List<Station> line,bool ring)
        {
            int last=line.Count-1; // Terminal coast index.
            bool island=line[0].Island,inner=line[0].Return; // Landmass type flags.
            int rows=island?14:inner?3:7; // Inland profile intervals.
            var anchor=new List<int>{0}; // Retained inland station indices.
            for(int i=0;i<last;) // i is the current retained profile.
            {
                Station s=line[i]; // Group's first profile.
                int stride=inner?3:island?3:4; // Maximum coarsening factor.
                int k=MinI(last,i+stride); // Proposed next profile.
                for(int j=i+1;j<k;j++) // j is a possible geological boundary.
                {
                    if(line[j].Segment!=s.Segment || line[j].Low!=s.Low ||
                       line[j].Basalt!=s.Basalt)
                    {
                        k=j;break;
                    }
                }
                if(k<=i)k=i+1;
                anchor.Add(k);
                i=k;
            }
            int count=anchor.Count; // Sparse inland station count.
            var grid=new Sample[count,rows+1]; // Sparse inland mesh.
            var rim=new Sample[last+1]; // Full-resolution crest edge.
            for(int i=0;i<=last;i++) // i is a crest vertex.
            {
                Station s=line[i]; // Coastal profile.
                V n=Unit(-s.In*.32f+Y,Y); // Crest shading normal.
                rim[i]=HillSample(s.Top,n,!s.Low);
            }
            for(int i=0;i<count;i++) // i is an inland anchor.
            {
                Station s=line[anchor[i]]; // Retained profile.
                V start=ShoulderPoint(s); // Shoulder position, m.
                grid[i,0]=HillSample(start,Y,!s.Low);
                for(int j=1;j<=rows;j++) // j is an inland interval.
                {
                    V p=InlandPoint(s,(float)j/rows,start.Y); // Actual terrain point, m.
                    grid[i,j]=HillSample(p,Y,false);
                }
            }
            for(int i=0;i<count;i++) // i is a shading station.
            for(int j=0;j<=rows;j++) // j is a shading row.
            {
                int l=i==0?(ring?count-2:0):i-1; // Previous retained station.
                int r=i==count-1?(ring?1:count-1):i+1; // Next retained station.
                V p=grid[i,j].Point; // Ground position, m.
                V along=grid[r,j].Point-grid[l,j].Point; // Alongshore difference, m.
                V front=j==0?rim[anchor[i]].Point:grid[i,j-1].Point; // Seaward point, m.
                V across=grid[i,MinI(rows,j+1)].Point-front; // Inland difference, m.
                V n=Unit(V.Cross(along,across),Y); // Geometric surface normal.
                if(n.Y<0)n=-n;
                if(!inner && j>0)
                    n=Unit(V.Lerp(n,HillNormal(p,island),island?.71f:.48f),Y);
                if(ring && j==rows)n=Y;
                grid[i,j]=HillSample(p,n,j==0 && !line[anchor[i]].Low);
            }
            for(int i=0;i<count-1;i++) // i is a sparse terrain interval.
            {
                int first=anchor[i],finish=anchor[i+1]; // Full-resolution rim indices.
                int middle=(first+finish)/2; // Fan division index.
                Sample a=grid[i,0],b=grid[i+1,0]; // Inland bridge endpoints.
                for(int k=first;k<middle;k++) // k is a left fan interval.
                    HillTriangle(rim[k],rim[k+1],a);
                HillTriangle(rim[middle],b,a);
                for(int k=middle;k<finish;k++) // k is a right fan interval.
                    HillTriangle(rim[k],rim[k+1],b);

                for(int j=0;j<rows;j++) // j is an inland patch.
                {
                    Sample l=grid[i,j],r=grid[i+1,j]; // Outer samples.
                    Sample u=grid[i,j+1],v=grid[i+1,j+1]; // Inner samples.
                    if(ring && j==rows-1)HillTriangle(l,r,u);
                    else if(((i+j)&1)==0)
                    {
                        HillTriangle(l,r,v);HillTriangle(l,v,u);
                    }
                    else
                    {
                        HillTriangle(l,r,u);HillTriangle(r,v,u);
                    }
                }
                if(!ring)
                {
                    V l=grid[i,rows].Point,r=grid[i+1,rows].Point; // Inland edge, m.
                    V outwards=Unit(V.Cross(Y,r-l),X); // Rear wall normal.
                    Q(Ash,l,r,Flat(r)+Y*Bed,Flat(l)+Y*Bed,outwards);
                }
            }
            if(ring)return;
            for(int end=0;end<2;end++) // end selects a terminal coast cut.
            {
                int i=end==0?0:count-1; // Sparse terminal index.
                Station s=line[anchor[i]]; // Terminal profile.
                V f=V.Cross(s.In,Y)*(end==0?-1:1); // Visible cut direction.
                var points=new List<V>{s.Wet,s.Toe,s.Apron}; // Boundary vertices, m.
                points.AddRange(Exposed(s));
                for(int j=0;j<=rows;j++)points.Add(grid[i,j].Point); // j is a terrain row.
                for(int j=0;j+1<points.Count;j++) // j is a cut interval.
                {
                    V a=points[j],b=points[j+1]; // Upper cut edge, m.
                    Q(Ash,a,b,Flat(b)+Y*Bed,Flat(a)+Y*Bed,f);
                }
            }
        }

        // line is the ordered coast. run identifies the connected mesh.
        void Coast(List<Station> line,int run)
        {
            bool ring=line[0].Island || line[0].Return; // Closed perimeter flag.
            int last=line.Count-1; // Final profile index.
            Profiles(line,ring);
            for(int i=0;i<last;i++) // i is a coast interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                Shelf(a,b);
                if(a.Low && b.Low)
                    Q(Ash,a.Foot,b.Foot,b.Top,a.Top,Y);
                else if(a.Low || b.Low)Transition(a,b);
                else if(a.Basalt && b.Basalt)
                {
                    LowerBasalt(a,b,run);
                    UpperBasalt(a,b);
                }
                else if(!a.Basalt && !b.Basalt)WarmWall(a,b);
                else Transition(a,b);
                if(ring)Tri(Tide,a.Far+Y*Bed,b.Edge+Y*Bed,a.Edge+Y*Bed,-Y);
            }
            Hills(line,ring);
            if(ring)return;
            for(int i=0;i<last;) // i is a possible causeway start.
            {
                if(line[i].Cause<.999f){i++;continue;}
                int first=i; // First full bench profile.
                while(i<last && line[i].Cause>.999f)i++;
                int finish=i-1; // Last full bench profile.
                if(finish>first)
                {
                    Station a=line[first],b=line[finish]; // Bench endpoints.
                    benches.Add(new Bench{
                        A=a.Edge,B=b.Edge,C=Flat(b.Foot),D=Flat(a.Foot),
                        Id=benches.Count+1
                    });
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

        sealed class StepCell
        {
            internal int[] Corners; // Ordered shared lattice vertex indices.
            internal float Level; // Top elevation, m.
            internal float Tilt; // Alongshore slope, m/m.
            internal float Centre; // Alongshore centre, m.
            internal string Mat; // Top material key.
        }

        struct StepEdge
        {
            internal int A,B; // Ordered perimeter vertex indices.
            internal int Owner; // First adjacent cell index.
        }

        // bench is a chart-bounded causeway plan.
        void Causeway(Bench bench)
        {
            float length=V.Distance(bench.A,bench.B); // Alongshore extent, m.
            float width=(V.Distance(bench.A,bench.D)+V.Distance(bench.B,bench.C))*.5f; // Run, m.
            int nx=MaxI(3,(int)Ceiling(length/1.09f)); // Columns across the bench.
            int nz=MaxI(3,(int)Ceiling(width/1.02f)); // Staggered polygon rows.
            int stride=2*nx+1; // Lattice vertices per row.
            int seed=91000+bench.Id*1000; // Causeway variation index.
            var points=new V[(nz+1)*stride]; // Shared plan vertices, m.
            var cells=new List<StepCell>(); // Polygonal stump tops.
            var edges=new Dictionary<(int,int),StepEdge>(); // Unpaired cell edges.
            for(int j=0;j<=nz;j++) // j is a lattice row.
            for(int i=0;i<stride;i++) // i is a lattice column.
            {
                int k=j*stride+i; // Shared vertex index.
                float x=(float)i/(2*nx); // Alongshore fraction.
                float z=(float)j/nz; // Cross-shore fraction.
                if(i>0 && i<2*nx)x+=.071f*R(seed+k,851)/nx;
                if(j>0 && j<nz)
                    z+=(((i+j)&1)==0?.145f:-.145f)/nz+.054f*R(seed+k,852)/nz;
                V a=V.Lerp(bench.A,bench.B,x),b=V.Lerp(bench.D,bench.C,x); // Guide ends, m.
                points[k]=V.Lerp(a,b,z);
            }
            for(int j=0;j<nz;j++) // j is a staggered polygon row.
            {
                int left=0; // First half-spacing coordinate.
                while(left<2*nx)
                {
                    int right=MinI(2*nx,left+((j&1)==1 && left==0?1:2)); // Opposite coordinate.
                    int centre=(left+right)/2; // Midpoint lattice column.
                    int a=j*stride+left,b=j*stride+right; // Seaward corners.
                    int c=b+stride,d=a+stride; // Inland corners.
                    int[] corners=right-left==2?
                        new[]{a,j*stride+centre,b,c,(j+1)*stride+centre,d}:
                        new[]{a,b,c,d}; // Shared polygon outline.
                    float x=(left+right)/(4f*nx); // Alongshore centre.
                    float z=(j+.5f)/nz; // Inland centre.
                    int id=seed+j*113+left; // Cell variation index.
                    float group=LandNoise(x*length/3.7f,z*width/3.1f,seed); // Terrace field.
                    float h=.21f+4.52f*z+.48f*group+.19f*R(id,853); // Raw step height, m.
                    h=Max(.14f,Round(h/.53f)*.53f+.057f*R(id,854));
                    h=Max(h,2.7f*z+.19f);
                    bool stump=z>.38f && H(id,855)>.972f; // Tall remnant flag.
                    if(stump)h+=1.1f+2.3f*H(id,856);
                    string mat=z<.21f+.1f*group?Tide:
                               z>.49f+.1f*group?H(id,857)>.17f?Salt:Ash:
                               H(id,858)>.34f?Ash:Rock; // Exposed cap material.
                    cells.Add(new StepCell{
                        Corners=corners,Level=h,Tilt=.074f*R(id,859),
                        Centre=x*length,Mat=mat
                    });
                    left=right;
                }
            }

            // cell is a stump. k is a shared vertex index.
            V Top(StepCell cell,int k)
            {
                V p=points[k]; // Plan corner, m.
                float x=(k%stride)*length/(2*nx); // Local coordinate, m.
                return p+Y*(cell.Level+cell.Tilt*(x-cell.Centre));
            }

            for(int i=0;i<cells.Count;i++) // i is a causeway cell.
            {
                StepCell cell=cells[i]; // Current polygon.
                int[] outline=cell.Corners; // Perimeter lattice indices.
                V centre=V.Zero; // Interior fan centre, m.
                for(int j=0;j<outline.Length;j++) // j is a perimeter corner.
                    centre+=Top(cell,outline[j]);
                centre/=outline.Length;
                for(int j=0;j<outline.Length;j++) // j is a perimeter edge.
                {
                    int a=outline[j],b=outline[(j+1)%outline.Length]; // Edge indices.
                    V l=Top(cell,a),r=Top(cell,b); // First top edge, m.
                    Tri(cell.Mat,centre,l,r,Y);
                    var key=(MinI(a,b),MaxI(a,b)); // Undirected edge identifier.
                    StepEdge prior; // Earlier neighbour edge.
                    if(!edges.TryGetValue(key,out prior))
                    {
                        edges.Add(key,new StepEdge{A=a,B=b,Owner=i});
                        continue;
                    }
                    edges.Remove(key);
                    StepCell other=cells[prior.Owner]; // Neighbour polygon.
                    V u=Top(other,a),v=Top(other,b); // Other top edge, m.
                    V direction=V.Cross(Flat(r-l),Y); // Outward from current polygon.
                    string side=Min(l.Y,u.Y)<1.25f?Tide:Rock; // Step side mineral.
                    float dl=l.Y-u.Y,dr=r.Y-v.Y; // Signed edge steps, m.
                    if(dl*dr<0)
                    {
                        V crossing=V.Lerp(l,r,dl/(dl-dr)); // Intersecting tilted edges, m.
                        Tri(side,l,u,crossing,direction*(dl>0?1:-1));
                        Tri(side,r,v,crossing,direction*(dr>0?1:-1));
                    }
                    else Q(side,l,r,v,u,direction*(dl+dr>0?1:-1));
                }
            }
            foreach(KeyValuePair<(int,int),StepEdge> item in edges) // item is an outside edge.
            {
                StepEdge edge=item.Value; // Boundary edge.
                StepCell cell=cells[edge.Owner]; // Boundary polygon.
                V a=Top(cell,edge.A),b=Top(cell,edge.B); // Exposed top edge, m.
                V f=V.Cross(Flat(b-a),Y); // Outward horizontal direction.
                Q(Tide,a,b,Flat(b)-Y*.22f,Flat(a)-Y*.22f,f);
            }
        }

        // a,b,c,d are ordered corners, m. f is the visible direction.
        // phase is the horizontal deposit phase, repeats. reach is runoff length, m.
        void Streak(V a,V b,V c,V d,V f,float phase,float reach)
        {
            float width=Max(.04f,(V.Distance(a,b)+V.Distance(c,d))*.5f); // Width, m.
            float h=Max(.05f,((d.Y-a.Y)+(c.Y-b.Y))*.5f); // Height, m.
            float bottom=.944f-.914f*Sat(h/Max(.25f,reach)); // Lower phase, repeats.
            float u=phase+width/7.6f; // Right phase, repeats.
            UV ua=new UV(phase,bottom),ub=new UV(u,bottom); // Lower UVs.
            UV uc=new UV(u,.944f),ud=new UV(phase,.944f); // Upper UVs.
            T(Birds,a,b,c,f,ua,ub,uc);
            T(Birds,a,c,d,f,ua,uc,ud);
        }

        // id is a geological tone group index.
        static string BasaltTone(int id)
        {
            float h=H(id,870); // Mineral composition fraction.
            return h<.17f?Joint:h<.43f?Ash:h<.94f?Rock:Breccia;
        }

        // front is a wall interval. count is the nominal shaft count.
        // The outside boundary retains the exact shared foot and contact edges.
        void Backing(Front front,int count)
        {
            int n=MaxI(2,2*count); // Number of narrow backing facets.
            var row=new V[3,n+1]; // Intermediate zigzag corners, m.
            for(int i=0;i<=n;i++) // i is a fluted backing corner.
            {
                int id=front.Seed*31+i; // Backing variation index.
                float u=(float)i/n; // Width fraction.
                if(i>0 && i<n)u+=.13f*R(id,871)/n;
                float relief=(i&1)==0?.038f+.075f*H(id,872):
                             .44f+.25f*H(id,873); // Backing flute depth, m.
                if(front.Interior)relief*=.57f;
                for(int j=0;j<3;j++) // j is a backing elevation.
                {
                    float v=j==0?.067f:j==1?.56f:.952f; // Height fraction.
                    V l=V.Lerp(front.A,front.C,v),r=V.Lerp(front.B,front.D,v); // Edge points, m.
                    V p=V.Lerp(l,r,u); // Unfluted point, m.
                    if(i>0 && i<n)
                    {
                        p+=front.F*(relief*(.88f+.12f*H(id,874+j)));
                        p+=front.T*(.061f*R(id,878+j));
                        if(j==1)p.Y+=.36f*R(id,882);
                    }
                    row[j,i]=p;
                }
            }
            string baseMat=front.Dark?CaveRock:front.Interior || front.Corner>.67f?Joint:Rock;
            Tri(baseMat,front.A,front.B,row[0,n],V.Zero);
            Tri(baseMat,row[2,0],front.D,front.C,V.Zero);
            for(int i=0;i<n;i++) // i is a backing facet.
            {
                int id=front.Seed*23+i; // Facet variation index.
                string mat=front.Dark?CaveRock:front.Interior?Joint:
                           (i&1)==0?BasaltTone(id/3):Joint; // Backing material.
                if(front.Corner>.58f && !front.Interior)mat=Joint;
                Tri(baseMat,front.A,row[0,i+1],row[0,i],V.Zero);
                Tri(mat,row[2,i],row[2,i+1],front.D,V.Zero);
                for(int j=0;j<2;j++) // j is an intermediate wall interval.
                {
                    V a=row[j,i],b=row[j,i+1]; // Lower edge, m.
                    V c=row[j+1,i+1],d=row[j+1,i]; // Upper edge, m.
                    if(j==1 && !front.Interior && front.Gate>.5f && H(id,885)>.982f)
                    {
                        float h=Min(5.5f,(d.Y-a.Y)*.69f); // Runoff length, m.
                        float u=Sat(1-h/Max(.1f,d.Y-a.Y)); // Stain base fraction.
                        V l=V.Lerp(a,d,u),r=V.Lerp(b,c,u); // Stain base, m.
                        Q(mat,a,b,r,l,V.Zero);
                        Streak(l,r,c,d,V.Zero,H(id,886),h);
                    }
                    else Q(mat,a,b,c,d,V.Zero);
                }
            }
            Tri(baseMat,front.A,row[0,0],row[1,0],V.Zero);
            Tri(baseMat,front.A,row[1,0],row[2,0],V.Zero);
            Tri(baseMat,front.A,row[2,0],front.C,V.Zero);
            Tri(baseMat,front.B,front.D,row[2,n],V.Zero);
            Tri(baseMat,front.B,row[2,n],row[1,n],V.Zero);
            Tri(baseMat,front.B,row[1,n],row[0,n],V.Zero);
        }

        // p is a turf root centre, m. t,f are horizontal unit axes.
        // size is the tuft scale, m. seed identifies the clump.
        void Tuft(V p,V t,V f,float size,int seed)
        {
            V a=p-t*(size*.64f)-Y*.023f; // First root, m.
            V b=p+t*(size*.62f)-Y*.023f; // Second root, m.
            V c=p-f*(size*.52f)-Y*.034f; // Rear root, m.
            V d=p+Y*(size*(.68f+.44f*H(seed,820)))+
                t*(size*.34f*R(seed,821))+f*(size*.26f); // Tip, m.
            Tetra(H(seed,822)>.68f?Lip:Grass,a,b,c,d);
        }

        // shaft contains one scheduled column and its allocated fracture count.
        void Column(Shaft shaft)
        {
            const int sides=5; // Polygon side count.
            V a=shaft.A,b=shaft.B,t=shaft.T,f=shaft.F; // Endpoints, m, and unit axes.
            int id=shaft.Id,bundle=shaft.Bundle,index=shaft.Index; // Variation indices.
            int joints=shaft.Joints; // Cross fracture count.
            float height=shaft.Height,gate=shaft.Gate; // Survival and harbour fractions.
            float moisture=Region(a,16,652)+.29f*R(id,653)+.23f*gate; // Ledge moisture.
            float nest=Region(b,9,823)+.31f*R(id,824)+.34f*gate; // Colony field.
            bool green=!shaft.Inside && moisture>.13f && height<.96f; // Vegetated top flag.
            bool white=!shaft.Inside && height>.47f && nest>.62f &&
                       H(id,887)>.67f; // Sparse nesting deposit flag.
            bool lip=green || white; // Terminal ledge flag.
            int rows=2*joints+2+(lip?1:0); // Section ring count.
            V[,] ring=new V[rows,sides]; // Closed section corners, m.
            float[] level=new float[rows]; // Relative section elevations.
            float full=Max(.8f,b.Y-a.Y); // Unbroken wall height, m.
            float crown=a.Y+full*height; // Cap elevation, m.
            float origin=shaft.Inside?a.Y-.42f:Min(-.42f,a.Y-3.45f); // Buried foot, m.
            float tall=Max(.5f,crown-origin); // Solid height, m.
            float freedom=shaft.Jamb?.13f:1; // Lateral movement weight.
            float lean=R(bundle,601)*Min(3.75f,full*.095f)*freedom; // Bundle lean, m.
            float bow=R(bundle,602)*Min(2.15f,full*.062f)*freedom; // Bundle bow, m.
            float bend=(.18f+.69f*H(bundle,603))*(shaft.Inside?.37f:1); // Seaward bow, m.
            float taper=.93f+.12f*H(id,604); // End width multiplier.
            float half=shaft.Width*(.56f+.105f*H(id,605)); // Shaft half-width, m.
            float relief=1.03f+.26f*H(bundle,606)
                        +((index&1)==0?.23f:-.23f)+.12f*R(id,607); // Front relief, m.
            float depth=.54f+.36f*H(id,608); // Exposed facet depth, m.
            if(shaft.Inside){relief*=.63f;depth*=.72f;}
            float left=.40f+.27f*H(id,609),right=.36f+.31f*H(id,610); // Bevel fractions.
            float skew=.12f*R(id,611); // Front skew, m.
            float tilt=.038f*R(id,612); // Section twist fraction.
            float angle=R(id,888)*20*PI/180; // Individual face turn, radians.
            V axis=t*Cos(angle)+f*Sin(angle); // Rotated section tangent.
            V face=V.Cross(axis,Y); // Rotated section front.
            float runoff=2.1f+5.7f*H(id,826); // Nest runoff length, m.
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
                float drop=white?runoff:.17f+.24f*H(id,825); // Cap band height, m.
                level[rows-2]=Min(.995f,Max(level[rows-3]+.006f,1-Min(.88f,drop/tall)));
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
                float change=tilt*curve; // Section skew fraction.
                V back=centre-face*(relief+(shaft.Inside?.64f:1.41f)+bend*curve); // Rear corner, m.
                ring[j,0]=centre-axis*w-face*(depth*.47f);
                ring[j,1]=centre-axis*(w*(left+change))+face*(depth*.53f+skew);
                ring[j,2]=centre+axis*(w*(right-change))+face*(depth*.49f-skew);
                ring[j,3]=centre+axis*w-face*(depth*.48f);
                ring[j,4]=back+axis*(w*.08f*R(id,651));
                if(!shaft.Inside && Flat(centre-shaft.Edge).LengthSquared()<23)
                {
                    for(int k=0;k<sides;k++) // k is a section corner.
                        ring[j,k]=Confine(ring[j,k],shaft.Edge);
                }
            }

            string cap=shaft.Dark?CaveRock:shaft.Inside?Joint:green?Grass:
                       white?Chalk:moisture>-.15f?Moss:H(id,654)>.54f?Ash:Rock;
            string principal=shaft.Dark?CaveRock:shaft.Inside?Joint:shaft.Tone;
            for(int j=0;j<rows-1;j++) // j is a shaft interval.
            {
                bool joint=j<2*joints && (j&1)==1; // Cross fracture flag.
                bool fringe=lip && j==rows-2; // Terminal ledge flag.
                for(int k=0;k<sides;k++) // k is a shaft facet.
                {
                    int next=(k+1)%sides; // Wrapped corner.
                    V l=ring[j,k],r=ring[j,next]; // Lower edge, m.
                    V u=ring[j+1,k],v=ring[j+1,next]; // Upper edge, m.
                    V outward=V.Cross(Flat(r-l),Y); // Outward direction.
                    string mat=joint?Joint:k>=3?Rock:principal; // Facet material.
                    if(shaft.Inside)mat=shaft.Dark?CaveRock:Joint;
                    else if(!joint && k==0 && H(id,656)>.78f)mat=Joint;
                    if(joint && moisture>.37f && j>rows/2 && !shaft.Inside)mat=Moss;
                    if(fringe && green && !white && k<3)mat=k==1?Grass:Moss;
                    if(white && fringe && k==1)
                        Streak(l,r,v,u,outward,H(id,827),Max(.1f,v.Y-r.Y));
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
                    ring[rows-1,2]*.38f; // Root on top triangle, m.
                if(Outside(p)<1.22f)Tuft(p,t,f,.11f+.125f*H(id,829),id);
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

        // front is a basalt face. seed selects a short entablature fan.
        void Fan(Front front,int seed)
        {
            V centre=V.Lerp(front.C,front.D,.5f); // Lower fan cradle, m.
            V t=front.T,f=front.F; // Wall tangent and seaward axis.
            int count=4+(int)(3*H(seed,901)); // Radial columns in the fan.
            float sign=R(seed,902)>0?1:-1; // Fan opening direction.
            for(int i=0;i<count;i++) // i is a short fan column.
            {
                float u=(i+.5f)/count-.5f; // Position across fan.
                float h=2.5f+2.2f*H(seed,i+904); // Bent column length, m.
                float width=.21f+.083f*H(seed,i+915); // Half-width, m.
                V root=centre+t*(u*1.18f)+Y*.21f+f*.63f; // Embedded root, m.
                V tip=root+Y*h+t*(sign*.88f+u*2.6f)+f*2.28f; // Upper tip, m.
                V elbow=V.Lerp(root,tip,.51f)+f*1.12f+t*(.35f*sign); // Kink, m.
                V[] axis={root,elbow,tip}; // Curved column spine, m.
                var section=new V[3,5]; // Pentagonal rings, m.
                for(int j=0;j<3;j++) // j is a fan section.
                {
                    V direction=Unit(axis[MinI(2,j+1)]-axis[MaxI(0,j-1)],Y); // Spine tangent.
                    V across=Unit(V.Cross(direction,f),t); // Cross section axis.
                    V normal=V.Cross(direction,across); // Second section axis.
                    for(int k=0;k<5;k++) // k is a polygon corner.
                    {
                        float angle=Turn*k/5+.19f*j; // Section angle, radians.
                        section[j,k]=axis[j]+width*(across*Cos(angle)+normal*Sin(angle));
                    }
                }
                for(int j=0;j<2;j++) // j is a curved segment.
                for(int k=0;k<5;k++) // k is a pentagon edge.
                {
                    int next=(k+1)%5; // Next corner index.
                    V outward=section[j,k]+section[j,next]-2*axis[j]; // Outward direction.
                    Q(i%3==0?Ash:Rock,section[j,k],section[j,next],
                      section[j+1,next],section[j+1,k],outward);
                }
                for(int k=1;k<4;k++) // k is a cap triangle.
                {
                    Tri(Rock,section[0,0],section[0,k],section[0,k+1],root-elbow);
                    Tri(Ash,section[2,0],section[2,k],section[2,k+1],tip-elbow);
                }
            }
        }

        // Schedule full-height backing first, then whole foreground shafts.
        void Columns()
        {
            if(fronts.Count==0)return;
            int free=MaxI(0,Target-triangles); // Available triangles.
            int reserve=MinI(16100,free/9); // Talus and fan reserve, triangles.
            float demand=0; // Desired column count before allocation.
            for(int i=0;i<fronts.Count;i++) // i is a wall interval.
            {
                Front f=fronts[i]; // Current wall interval.
                demand+=f.W/(f.Interior?.83f:Mix(1.79f,1.07f,f.Gate));
            }
            float density=Min(1,Max(.36f,(free-reserve-8*fronts.Count)/
                             Max(1,demand*54))); // Available sampling fraction.
            int[] counts=new int[fronts.Count]; // Scheduled foreground counts.
            float carry=.5f; // Fractional spacing accumulator.
            for(int i=0;i<fronts.Count;i++) // i is a backing interval.
            {
                Front f=fronts[i]; // Current backing.
                float spacing=f.Interior?.83f:Mix(1.79f,1.07f,f.Gate); // Desired spacing, m.
                float factor=f.Gate>.68f?Max(.85f,density):density; // Detail retention.
                carry+=f.W*factor/spacing;
                int n=(int)Floor(carry); // Local count.
                carry-=n;
                if(f.Gate>.64f && f.W>.84f)
                    n=MaxI(n,(int)Floor(f.W/1.27f+.32f));
                if(f.Interior)n=MaxI(2,n);
                counts[i]=n;
                Backing(f,MaxI(1,n));
            }

            var jobs=new List<Shaft>(); // Complete foreground shaft specifications.
            int serial=0,remaining=0,bundle=0,index=0; // Shaft and bundle counters.
            int previous=-1,toneLeft=0,toneGroup=0; // Run and mineral group counters.
            float survival=1; // Shared surviving height fraction.
            V end=V.Zero; // Previous backing endpoint, m.
            int broken=0; // Broken foreground shaft count.

            for(int i=0;i<fronts.Count;i++) // i is a foreground interval.
            {
                Front front=fronts[i]; // Actual stepped wall.
                if(front.Run!=previous || V.DistanceSquared(front.A,end)>.09f)
                {
                    remaining=0;
                    toneLeft=0;
                }
                previous=front.Run;end=front.B;
                int n=counts[i]; // Assigned foreground column count.
                if(n<=0)continue;
                var widths=new float[n]; // Individual relative spacings.
                float total=0; // Total spacing weight.
                for(int m=0;m<n;m++) // m is a width sample.
                {
                    widths[m]=front.Gate>.6f?.84f+.32f*H(front.Seed*13+m,711):
                                             .67f+.66f*H(front.Seed*13+m,711);
                    total+=widths[m];
                }
                float start=0; // Left interval fraction.
                for(int m=0;m<n;m++) // m is a natural shaft.
                {
                    int id=210000+serial; // Stable variation index.
                    if(remaining==0)
                    {
                        bundle=id*7+31;
                        remaining=3+(int)(7*H(bundle,712));
                        index=0;
                        float loss=H(bundle,713); // Bundle loss sample.
                        survival=loss<.13f?.39f+.33f*H(bundle,714):
                                 loss<.25f?.74f+.19f*H(bundle,715):1;
                    }
                    if(toneLeft==0)
                    {
                        toneGroup=id*11+17;
                        toneLeft=1+(int)(4*H(id,716));
                    }
                    float stop=m==n-1?1:start+widths[m]/total; // Right fraction.
                    float u=(start+stop)*.5f; // Column centre fraction.
                    float w=front.W*(stop-start); // Natural spacing, m.
                    if(front.Gate>.64f && !front.Interior)w=Max(.87f,Min(1.35f,w));
                    V a=V.Lerp(front.A,front.B,u),b=V.Lerp(front.C,front.D,u); // Backing points, m.
                    V edge=V.Lerp(front.L,front.R,u); // Chart anchor, m.
                    bool lossAllowed=survival<1 && !front.Jamb &&
                                     broken+1<=(serial+1)*.29f; // Broken-height eligibility.
                    float h=lossAllowed?Max(.34f,Min(.94f,survival+
                            .043f*R(id,717)+.023f*R(id,718))):1; // Height fraction.
                    if(lossAllowed)broken++;
                    jobs.Add(new Shaft{
                        A=a,B=b,T=front.T,F=front.F,Edge=edge,
                        Width=w,Height=h,Gate=front.Gate,Id=id,Bundle=bundle,
                        Index=index,Inside=front.Interior,Jamb=front.Jamb,
                        Dark=front.Dark,Tone=BasaltTone(toneGroup)
                    });
                    if(front.Interior && !front.Dark && (m&1)==0)
                    {
                        V offset=front.F*.49f+front.T*(w*.26f); // Second jamb rank offset, m.
                        jobs.Add(new Shaft{
                            A=a+offset,B=b+offset,T=front.T,F=front.F,Edge=edge,
                            Width=w*.83f,Height=.68f+.3f*H(id,719),Gate=1,
                            Id=id+700000,Bundle=bundle,Index=index,Inside=true,
                            Jamb=true,Dark=false,Tone=Joint
                        });
                    }
                    serial++;remaining--;index++;toneLeft--;start=stop;
                }
            }

            int baseCost=0; // Unjointed column allowance, triangles.
            float weightSum=0; // Total fracture weighting.
            for(int i=0;i<jobs.Count;i++) // i is a scheduled shaft.
            {
                Shaft job=jobs[i]; // Column specification.
                float moisture=Region(job.A,16,652)+.29f*R(job.Id,653)+.23f*job.Gate; // Moisture.
                float nest=Region(job.B,9,823)+.31f*R(job.Id,824)+.34f*job.Gate; // Colony field.
                bool green=!job.Inside && moisture>.13f && job.Height<.96f; // Vegetated lip.
                bool white=!job.Inside && job.Height>.47f && nest>.62f &&
                           H(job.Id,887)>.67f; // Runoff lip.
                baseCost+=16+(green || white?10:0)+(green?4:0);
                weightSum+=(.64f+.56f*job.Height+.62f*job.Gate)*
                           (.73f+.54f*H(job.Id,720));
            }
            int allowance=MaxI(0,(Target-triangles-baseCost-reserve)/20); // Cross joint count.
            float accumulator=.5f; // Fracture rounding accumulator.
            for(int i=0;i<jobs.Count;i++) // i is an allocated shaft.
            {
                Shaft job=jobs[i]; // Current shaft.
                float weight=(.64f+.56f*job.Height+.62f*job.Gate)*
                             (.73f+.54f*H(job.Id,720)); // Fracture weight.
                accumulator+=allowance*weight/Max(.01f,weightSum);
                int joints=(int)Floor(accumulator); // Assigned fracture count.
                accumulator-=joints;
                job.Joints=MinI(5,joints);
                if(triangles+30+20*job.Joints<=Limit)Column(job);
            }

            int fans=0; // Completed twisted fans.
            for(int i=0;i<fronts.Count && fans<17;i++) // i is an entablature site.
            {
                Front f=fronts[i]; // Supporting wall.
                if(f.Interior || f.Jamb || f.W<1.2f || f.C.Y<13 ||
                   H(f.Seed,920)>.036f || triangles+156>Target)continue;
                Fan(f,88000+f.Seed);
                fans++;
            }

            int available=MaxI(0,(Target-triangles)/20); // Complete rockfall allowance.
            int sites=rubble.Count; // Candidate site count.
            if(sites==0)return;
            float fraction=.37f; // Site allocation accumulator.
            for(int i=0;i<sites;i++) // i is a rockfall site.
            {
                Rubble site=rubble[i]; // Current rooted candidate.
                fraction+=(float)available/sites;
                int n=(int)Floor(fraction); // Assigned fragments.
                fraction-=n;
                for(int j=0;j<n && triangles+20<=Target;j++) // j is a fragment.
                {
                    int id=site.Seed+j*257; // Fragment variation index.
                    float size=site.Size*(j==0?1:.47f+.34f*H(id,921)); // Radius, m.
                    V p=site.P; // Buried fragment centre, m.
                    if(j>0)p+=site.T*(R(id,922)*1.42f)-site.F*(.27f+.86f*H(id,923));
                    if(Outside(p)>.54f)continue;
                    float angle=.65f*R(id,924); // Plan rotation, radians.
                    V t=site.T*Cos(angle)+site.F*Sin(angle); // First unit axis.
                    V f=site.F*Cos(angle)-site.T*Sin(angle); // Second unit axis.
                    Boulder(p,t,f,size,size*(.56f+.42f*H(id,925)),
                            size*(.87f+1.04f*H(id,926)),id,site.Mat);
                }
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
                        Beam(Pile,p-Y*1.55f,q+Y*.19f,.22f,.2f);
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
                Solid(sliding?Wood:White,o+u*(sign*w*.5f)+f*.09f,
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
                V centre=o+f*z; // Wall foot, m.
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
                V edge=Z*((i==0?-1:1)*half); // Wall offset, m.
                Q(Red,front+edge,back+edge,high+edge,top+edge,edge);
                Beam(Wood,front+edge,top+edge,.13f,.13f);
            }
            Q(Old,back-Z*half,back+Z*half,high+Z*half,high-Z*half,-X);
            Q(Pile,front-Z*half,front+Z*half,back+Z*half,back-Z*half,-Y);
            V slope=Unit(high-top,-X); // Roof slope direction.
            V normal=Unit(Y+X*(1.07f/9.6f),Y); // Upward roof normal.
            Solid(Roof,(top+high)*.5f-normal*.055f,Z*3.28f,
                  slope*(V.Distance(top,high)*.5f+.29f),normal*.065f);
            Beam(Steel,top-Z*3.28f+X*.29f,top+Z*3.28f+X*.29f,.17f,.17f);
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

        // Build continuous terrain and fixed structures before allocating detail.
        void Build()
        {
            List<Station> line=Stations(CoastPath(),false,71); // Mainland profiles.
            Coast(line,0);
            Coast(Returns(0),1);
            Coast(Returns(1),2);

            V[] shore=NeedleSound.Map.Land[2]; // Island shore, m.
            V[] loop=new V[shore.Length+1]; // Island loop with land on the right, m.
            for(int i=0;i<loop.Length;i++) // i is an island vertex.
                loop[i]=shore[(shore.Length-i)%shore.Length];
            Coast(Stations(loop,true,8071),3);
            for(int i=0;i<vaults.Count;i++)Excavate(vaults[i]); // i is a sea cave.
            for(int i=0;i<benches.Count;i++)Causeway(benches[i]); // i is a causeway.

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
            rubble.Clear();
            vaults.Clear();
            benches.Clear();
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
                internal static readonly float[] Clast=new float[Size*Size]; // Signed ash clast tint.
                internal static readonly float[] Relief=new float[Size*Size]; // Clast relief, m.
                internal static readonly float[] Pit=new float[Size*Size]; // Vesicle coverage.

                // count is inclusion count. min,max are radii, pixels.
                // seed selects a population. pits selects eroded cavities.
                static void Scatter(int count,float min,float max,int seed,bool pits)
                {
                    for(int k=0;k<count;k++) // k is an inclusion.
                    {
                        int id=seed+k*17; // Inclusion variation index.
                        float x=Size*H(id,1),y=Size*H(id,2); // Centre, pixels.
                        float r=Mix(min,max,H(id,3)*H(id,3)); // Major radius, pixels.
                        float b=r*(.51f+.44f*H(id,4)); // Minor radius, pixels.
                        float angle=Turn*H(id,5); // Inclusion bearing, radians.
                        float ca=Cos(angle),sa=Sin(angle); // Rotation coefficients.
                        float colour=R(id,6)>.06f?.24f+.32f*H(id,7):
                                     -.23f-.28f*H(id,8); // Signed mineral tint.
                        float lift=(.001f+.00061f*r)*(.6f+.4f*H(id,9)); // Relief, m.
                        float clip=.67f+.23f*H(id,10); // Angular corner cut fraction.
                        int extent=(int)Ceiling(r+1); // Bounding half-width, pixels.
                        for(int j=(int)y-extent;j<=(int)y+extent;j++) // j is a candidate row.
                        for(int i=(int)x-extent;i<=(int)x+extent;i++) // i is a candidate column.
                        {
                            float dx=i+.5f-x,dy=j+.5f-y; // Centre offsets, pixels.
                            float u=(dx*ca+dy*sa)/r; // Relative major coordinate.
                            float v=(dy*ca-dx*sa)/b; // Relative minor coordinate.
                            float shape=Max(Max(Abs(u),Abs(v)),
                                        Max(Abs(.79f*u+.65f*v)/clip,
                                            Abs(.58f*u-.81f*v)/.94f)); // Polygon distance.
                            if(shape>1.15f)continue;
                            int at=((j+Size)%Size)*Size+(i+Size)%Size; // Wrapped texel.
                            float cover=1-Ease(.8f,1.11f,shape); // Antialiased coverage.
                            if(pits)
                            {
                                Pit[at]=Max(Pit[at],cover);
                                Relief[at]-=.0039f*cover;
                            }
                            else
                            {
                                Clast[at]=Mix(Clast[at],colour,cover);
                                Relief[at]=Mix(Relief[at],lift*(1-.24f*shape),cover);
                            }
                        }
                    }
                }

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
                    Scatter(840,4.2f,11.8f,170001,false);
                    Scatter(6700,1.05f,4.3f,310003,false);
                    Scatter(15800,.66f,1.85f,510007,true);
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
                bool shaft=surface==Rock || surface==Joint || surface==Birds; // Basalt flag.

                switch(surface)
                {
                    case Rock:baseColour=RGB(49,53,57);break;
                    case Joint:baseColour=RGB(35,39,43);baseAO=.79f;break;
                    case Ash:baseColour=RGB(66,66,61);roughness=1.34f;break;
                    case Brown:baseColour=RGB(85,75,56);kind=16;break;
                    case Rust:baseColour=RGB(84,71,53);kind=16;break;
                    case Breccia:baseColour=RGB(61,61,55);roughness=1.38f;break;
                    case Ochre:baseColour=RGB(92,80,60);kind=16;break;
                    case Ravine:baseColour=RGB(78,70,53);kind=16;baseAO=.91f;break;
                    case Tide:baseColour=RGB(29,35,35);kind=1;break;
                    case Salt:baseColour=RGB(102,102,84);kind=2;break;
                    case Moss:baseColour=RGB(61,73,39);kind=3;break;
                    case Grass:baseColour=RGB(60,83,34);kind=4;break;
                    case Lip:baseColour=RGB(87,93,46);kind=4;break;
                    case CaveRock:baseColour=RGB(12,13,14);kind=17;baseAO=.1f;break;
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
                            colour=V.Lerp(colour,RGB(91,75,52),oxide*.24f);
                            colour=V.Lerp(colour,RGB(119,117,57)*(.75f+.46f*grain),
                                          lichen*(shaft?.34f:.59f));
                            height=roughness*(.023f*(stone-.5f)+.023f*(wear-.5f)
                                  +.022f*(chip-.5f)+.012f*(fine-.5f)
                                  +.008f*(fleck-.5f)+.015f*(bed-.5f)
                                  +.007f*(rain-.5f)+.003f*(grit-.5f)
                                  -.016f*pits-.025f*fissure-.019f*fracture
                                  +.005f*lichen);
                            ao*=1-.31f*pits-.51f*fissure-.38f*fracture-.12f*(1-chip);
                            smooth=.115f+.108f*rain+.064f*bed+.13f*wash;
                            if(kind==5)
                            {
                                float flow=Fields.Run[q]; // Longitudinal runoff field.
                                float source=Ease(.71f,.94f,v); // Nesting edge proximity.
                                float length=.15f+.74f*Ease(.28f,.81f,flow); // Trail length fraction.
                                float reach=Ease(.925f-length,.995f-length,v); // Trail reach.
                                float streak=Ease(.57f,.76f,flow+.17f*(rain-.5f)); // Narrow trail coverage.
                                float spatter=Ease(.68f,.85f,.54f*fleck+.28f*chip+
                                                    .18f*grit); // Deposit speckle.
                                float deposit=Ease(.53f,.78f,.47f*wear+.29f*flow+
                                                    .24f*fleck); // Irregular ledge deposits.
                                float fade=Ease(.04f,.31f,v); // Ragged lower fade.
                                float stain=Sat(fade*(reach*(.76f*streak+.12f*spatter)
                                           +source*(.67f*deposit+.13f*spatter))); // Total cover.
                                colour=V.Lerp(colour,RGB(202,201,184)*(.82f+.31f*grain),stain);
                                height+=.0047f*stain;
                                smooth=Mix(smooth,.16f,stain);
                                ao=Mix(ao,.91f,stain*.54f);
                            }
                            break;
                        }
                        case 1:
                        case 2:
                        {
                            float kelp=Ease(.45f,.72f,.43f*wear+.32f*rain+.25f*chip); // Algal film.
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
                            float yellow=Ease(.48f,.73f,.48f*patch+.32f*lichen+.2f*grain); // Yellow colonies.
                            colour=V.Lerp(colour,RGB(146,125,52),Max(lichen*.58f,yellow*.73f));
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
                            float check=(1-Ease(.011f,.049f,Seam(37*u+.29f*wear)))*
                                         Ease(.55f,.8f,rain); // Timber checks.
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
                        case 16:
                        {
                            float clast=Fields.Clast[q]; // Signed embedded stone tint.
                            float pit=Fields.Pit[q]; // Vesicle coverage.
                            float speckle=.61f*grit+.39f*fleck; // Isotropic ash grain.
                            float layer=Noise(u,v+.0026f*stone,5,49); // Faint bedding.
                            float stain=Ease(.48f,.79f,.38f*patch+.34f*wear+.28f*stone); // Weathering.
                            float value=1+.27f*(speckle-.5f)+.17f*(fine-.5f)
                                       +.19f*(stone-.5f)+.14f*(wear-.5f)
                                       +.055f*(layer-.5f)+clast-.37f*pit-.09f*stain;
                            colour=baseColour*value+RGB(11,10,8)*Max(0,clast);
                            colour=V.Lerp(colour,RGB(73,65,47),.12f*stain);
                            height=.0016f*(grit-.5f)+.0031f*(fleck-.5f)
                                  +.0041f*(fine-.5f)+.0057f*(wear-.5f)
                                  +.0023f*(layer-.5f)+Fields.Relief[q];
                            ao*=.98f-.42f*pit-.052f*(1-fine);
                            smooth=.105f+.065f*stone+.04f*Max(0,clast);
                            break;
                        }
                        case 17:
                        {
                            float mineral=.82f+.18f*stone+.14f*grain-.22f*crack; // Dark rock tint.
                            colour=baseColour*mineral;
                            height=.009f*(chip-.5f)+.006f*(fine-.5f)
                                  +.0018f*(grit-.5f)-.012f*crack;
                            ao=.1f-.035f*crack;
                            smooth=.12f+.07f*rain;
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
