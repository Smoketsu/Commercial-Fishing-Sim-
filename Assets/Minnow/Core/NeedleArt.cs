using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Needle Sound. Chart coordinates and world dimensions are in metres.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.

        const string Rock="Basalt";       // Fresh columnar basalt, material key.
        const string Ash="Dolerite";      // Fractured upper basalt, material key.
        const string Tide="Brine";        // Wet intertidal rock, material key.
        const string Birds="Rookery";     // Bird-stained basalt, material key.
        const string Grass="Turf";        // Maritime grass, material key.
        const string Lip="Heather";       // Dry maritime grass, material key.
        const string Chalk="Chalk";       // Concentrated bird deposits, material key.
        const string Red="Oxide";         // Old red corrugated siding, material key.
        const string Roof="Zinc";         // Weathered roofing, material key.
        const string Wood="Oak";          // Sawn timber, material key.
        const string Pile="Creosote";     // Treated timber, material key.
        const string White="Limewash";    // Painted masonry, material key.
        const string Steel="Iron";        // Weathered iron, material key.
        const string Pane="Glass";        // Unlit glazing, material key.
        const string Rubber="Rubber";     // Tyre fenders, material key.
        const string Gear="Marine";       // Painted fishing gear, material key.
        const string Orange="Buoy";       // Orange floats, material key.
        const string Rope="Hemp";         // Mooring rope, material key.
        const string Brown="Tuff";        // Warm weathered volcanic rock, material key.
        const string Rust="Scoria";       // Iron-rich volcanic rock, material key.
        const string Salt="Shell";        // Pale intertidal encrustation, material key.
        const string Green="GreenRoof";   // Green painted roofing, material key.
        const string Tile="RedRoof";      // Red painted roofing, material key.
        const string Joint="Joint";       // Recessed basalt joint, material key.
        const string Old="OldOxide";      // Heavily faded siding, material key.
        const string Breccia="Breccia";   // Dark mixed volcanic rock, material key.
        const string Ochre="Ochre";       // Brown-grey transition rock, material key.
        const string Moss="LedgeMoss";    // Moss and damp ledge stone, material key.

        public static readonly string[] Surfaces={
            Rock,Ash,Tide,Birds,Grass,Lip,Red,Roof,Wood,Pile,White,Steel,
            Pane,Rubber,Gear,Orange,Rope,Chalk,Brown,Rust,Salt,Green,Tile,Joint,Old,
            Breccia,Ochre,Moss
        }; // Non-emissive material keys in texture generation order.

        static readonly V X=V.UnitX; // East, unit vector.
        static readonly V Y=V.UnitY; // Up, unit vector.
        static readonly V Z=V.UnitZ; // North, unit vector.

        const float Turn=2*PI;       // Full turn, radians.
        const float Deck=.6f;        // Finished pier elevation, m.
        const float LightE=99;       // Lighthouse easting, chart m.
        const float LightN=299;      // Lighthouse northing, chart m.
        const float Plinth=11.35f;   // Lighthouse footing elevation, m.
        const float Cell=155;        // Horizontal mesh cell width, m.
        const float Bed=-6.2f;       // Submerged mesh termination, m.
        const float Shoulder=38;     // End of the near-shore profile, m.
        const float Reach=308;       // Mainland profile length parameter, m.
        const int FaceRows=15;       // Shore and cliff intervals.
        const int MainRows=9;        // Mainland upland intervals.
        const int IslandRows=26;     // Island upland intervals.
        const int Limit=300000;      // Maximum region triangle count.

        static readonly V Summit=P(1115,580); // Island interior reference, world m.

        public sealed class Piece
        {
            public string Surface;                 // Material key.
            public List<V> Points=new List<V>();   // Triangle positions, world m.
            public List<V> Normals=new List<V>();  // Unit shading normals.
            public List<UV> Uv=new List<UV>();     // Texture coordinates, repeats.
            internal V Low,High;                   // World bounds, m.
        }

        public readonly List<Piece> Pieces=new List<Piece>(); // Spatial triangle streams.

        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>(); // Active material and cell buckets.

        int triangles;           // Emitted triangle count.
        float spacing=1;         // Distant mainland sampling multiplier.
        int detail;              // Budget adjustment pass index.

        // e,n are chart coordinates, m. Result is a world point, m.
        static V P(float e,float n)=>ChartedWater.P(e,n);

        // x is a scalar. Result is a clamped fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b have matching units. t is an interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x have matching units. Result is a smooth fraction.
        static float Ease(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Normalised interval position.
            return t*t*(3-2*t);
        }

        // x is a phase in cycles.
        static float Frac(float x)=>x-Floor(x);

        // a,b are integer sample indices. Result is a deterministic fraction.
        static float H(int a,int b)
        {
            unchecked
            {
                uint value=(uint)a*0x9e3779b1u+(uint)b*0x85ebca77u+0x68bc21ebu; // Seed bits.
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

        // x is a continuous lattice coordinate. seed selects a noise field.
        static float Field(float x,int seed)
        {
            int i=(int)Floor(x); // Lower lattice index.
            float t=Frac(x); // Position inside the lattice interval.
            return Mix(R(i,seed),R(i+1,seed),t*t*(3-2*t));
        }

        // v is a vector. fallback is the unit direction for a zero input.
        static V Unit(V v,V fallback)
        {
            float q=v.LengthSquared(); // Squared input magnitude.
            return q>1e-14f?v/Sqrt(q):fallback;
        }

        // p is a world point, m. Result is its sea-level projection, m.
        static V Flat(V p)=>new V(p.X,0,p.Z);

        // angle is a compass bearing, radians. Result is a horizontal unit vector.
        static V Rad(float angle)=>new V(Sin(angle),0,Cos(angle));

        // s is a material key. Result is the physical tile width, m.
        static float Scale(string s)
        {
            switch(s)
            {
                case Rock:case Joint:return 7.8f;
                case Ash:return 9.4f;
                case Brown:case Rust:return 13.7f;
                case Breccia:return 10.6f;
                case Ochre:return 12.1f;
                case Moss:return 4.7f;
                case Tide:case Salt:return 5.2f;
                case Birds:return 5.5f;
                case Grass:case Lip:return 19.3f;
                case Red:case Old:case Roof:case Green:case Tile:return 3.36f;
                case Wood:return 2.88f;
                case Pile:return 1.74f;
                case White:return 3.9f;
                case Rope:return .48f;
                case Rubber:return .92f;
                default:return 1.8f;
            }
        }

        // p is a world point, m. n is a projection direction. s is a material key.
        static UV Project(V p,V n,string s)
        {
            float x=Abs(n.X),y=Abs(n.Y),z=Abs(n.Z); // Projection weights.
            float k=Scale(s); // Physical tile width, m.
            if(s==Grass || s==Lip)
                return new UV(p.X+.193f*p.Z,p.Z-.193f*p.X)/k;
            if(y>=Max(x,z))return new UV(p.X,p.Z)/k;
            return new UV(x>z?p.Z:p.X,p.Y)/k;
        }

        // p is a mainland point, m. n is its projection normal. s is the material.
        // Slow coordinate changes disrupt the repeated mineral pattern.
        static UV CoastUV(V p,V n,string s)
        {
            if(s==Grass || s==Lip)return Project(p,n,s);
            float k=Scale(s); // Physical tile width, m.
            float x=Abs(n.X)>Abs(n.Z)?p.Z:p.X; // Dominant horizontal coordinate, m.
            float y=p.Y; // Vertical coordinate, m.
            if(Abs(n.Y)>.72f)
            {
                x=p.X;
                y=p.Z;
            }
            float a=.17f*Sin(p.X*.023f+p.Z*.017f)+.06f*Cos(p.Z*.063f); // Local shear, fraction.
            float u=x+.83f*Sin(y*.13f+x*.039f)+1.73f*Sin(x*.061f); // Warped abscissa, m.
            float v=y+.61f*Sin(x*.093f+y*.031f)+.38f*Cos(y*.123f); // Warped ordinate, m.
            float phase=.39f*Sin(p.X*.031f+p.Z*.047f); // Stretch offset, repeats.
            return new UV(u/k+phase+a*Sin(y*.16f),v/k+.37f*phase);
        }

        // s is the surface key. a,b,c are world positions, m.
        Piece Bucket(string s,V a,V b,V c)
        {
            V mid=(a+b+c)/3; // Triangle centroid, m.
            var key=(s,(int)Floor(mid.X/Cell),(int)Floor(mid.Z/Cell)); // Material and cell indices.
            V lo=V.Min(a,V.Min(b,c)),hi=V.Max(a,V.Max(b,c)); // Triangle bounds, m.
            Piece piece; // Destination mesh stream.
            if(open.TryGetValue(key,out piece))
            {
                V low=V.Min(lo,piece.Low),high=V.Max(hi,piece.High); // Proposed bounds, m.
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

        // stream is a mesh. p is a position, m. n is a unit normal. uv is in repeats.
        static void Vertex(Piece stream,V p,V n,UV uv)
        {
            stream.Points.Add(p);
            stream.Normals.Add(n);
            stream.Uv.Add(uv);
        }

        // n is a proposed shading normal. face is the geometric unit normal.
        static V Shading(V n,V face)
        {
            n=Unit(n,face);
            return V.Dot(n,face)>.35f?n:face;
        }

        // s is a material key. a,b,c are corners, m. f is the visible direction.
        // ua,ub,uc are texture repeats. na,nb,nc are optional shading directions.
        void T(string s,V a,V b,V c,V f,UV ua,UV ub,UV uc,
               V na=default,V nb=default,V nc=default)
        {
            V cross=V.Cross(b-a,c-a); // Oriented double area, square m.
            if(cross.LengthSquared()<1e-12f)return;
            if(V.Dot(cross,f)<0)
            {
                (b,c)=(c,b);
                (ub,uc)=(uc,ub);
                (nb,nc)=(nc,nb);
                cross=-cross;
            }
            V face=V.Normalize(cross); // Geometric unit normal.
            Piece stream=Bucket(s,a,b,c); // Destination mesh stream.
            Vertex(stream,a,Shading(na,face),ua);
            Vertex(stream,b,Shading(nb,face),ub);
            Vertex(stream,c,Shading(nc,face),uc);
            triangles++;
        }

        // s is a material key. a,b,c are positions, m. f faces out.
        void Tri(string s,V a,V b,V c,V f)
        {
            V n=Unit(V.Cross(b-a,c-a),f); // Projection unit normal.
            T(s,a,b,c,f,Project(a,n,s),Project(b,n,s),Project(c,n,s));
        }

        // s is a material key. a,b,c,d are perimeter positions, m. f faces out.
        void Q(string s,V a,V b,V c,V d,V f)
        {
            V n=Unit(V.Cross(b-a,d-a),f); // Common projection normal.
            UV u=Project(a,n,s),v=Project(b,n,s); // First texture edge, repeats.
            UV w=Project(c,n,s),z=Project(d,n,s); // Opposite texture edge, repeats.
            T(s,a,b,c,f,u,v,w);
            T(s,a,c,d,f,u,w,z);
        }

        // s is a material key. a,b,c,d are positions, m. f faces out.
        // u0,u1,v0,v1 are texture bounds, repeats. l,r are optional shading normals.
        void Sheet(string s,V a,V b,V c,V d,V f,float u0,float u1,float v0,float v1,
                   V l=default,V r=default)
        {
            UV u=new UV(u0,v0),v=new UV(u1,v0); // Lower texture edge, repeats.
            UV w=new UV(u1,v1),z=new UV(u0,v1); // Upper texture edge, repeats.
            T(s,a,b,c,f,u,v,w,l,r,r);
            T(s,a,c,d,f,u,w,z,l,r,l);
        }

        // s is a material key. o is the centre, m. a,b are half-axes, m. f faces out.
        void Panel(string s,V o,V a,V b,V f)
        {
            float k=Scale(s); // Tile width, m.
            float u=Frac(o.X*.173f+o.Z*.091f); // Horizontal phase, repeats.
            float v=Frac(o.Y*.277f+o.Z*.063f); // Vertical phase, repeats.
            Sheet(s,o-a-b,o+a-b,o+a+b,o-a+b,f,u,u+2*a.Length()/k,v,v+2*b.Length()/k);
        }

        // s is a material key. o is the centre, m. a,b,c are perpendicular half-axes, m.
        void Solid(string s,V o,V a,V b,V c)
        {
            Panel(s,o+a,c,b,a);
            Panel(s,o-a,c,b,-a);
            Panel(s,o+c,a,b,c);
            Panel(s,o-c,a,b,-c);
            Panel(s,o+b,a,c,b);
            Panel(s,o-b,a,c,-b);
        }

        // s is a material key. o is the centre, m. w,h,d are full dimensions, m.
        void Box(string s,V o,float w,float h,float d)=>
            Solid(s,o,X*(w*.5f),Y*(h*.5f),Z*(d*.5f));

        // s is a material key. a,b are end centres, m. w,d are section dimensions, m.
        void Beam(string s,V a,V b,float w,float d)
        {
            V t=Unit(b-a,Y); // Longitudinal unit vector.
            V u=Unit(V.Cross(t,Abs(t.Y)>.94f?Z:Y),X); // First section axis.
            V v=V.Cross(t,u); // Second section axis.
            Solid(s,(a+b)*.5f,u*(w*.5f),(b-a)*.5f,v*(d*.5f));
        }

        // s is a material key. p is the lower centre, m. r,t are radii, m.
        // h is height, m. count is the side count. smooth selects curved shading.
        void Drum(string s,V p,float r,float t,float h,int count,bool smooth=true)
        {
            float k=Scale(s); // Physical tile width, m.
            float width=Turn*(r+t)*.5f/k; // Circumference, repeats.
            float slope=(r-t)/h; // Radial gradient, m/m.
            for(int i=0;i<count;i++) // i is a circumferential segment.
            {
                int next=(i+1)%count; // Wrapped endpoint index.
                V a=Rad(Turn*i/count),b=Rad(Turn*next/count); // Radial unit vectors.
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

        // s is a material key. p is the centre, m. a,b are perpendicular unit axes.
        // radius,tube are radii, m. n,m are ring and section segment counts.
        void Ring(string s,V p,V a,V b,float radius,float tube,int n,int m)
        {
            V axis=Unit(V.Cross(a,b),Y); // Ring axis.
            float k=Scale(s); // Physical tile size, m.
            for(int i=0;i<n;i++) // i is a ring segment.
            {
                float u=Turn*i/n,v=Turn*((i+1)%n)/n; // Ring angles, radians.
                V left=a*Cos(u)+b*Sin(u),right=a*Cos(v)+b*Sin(v); // Radial unit vectors.
                for(int j=0;j<m;j++) // j is a section segment.
                {
                    float g=Turn*j/m,h=Turn*((j+1)%m)/m; // Section angles, radians.
                    V n0=left*Cos(g)+axis*Sin(g),n1=right*Cos(g)+axis*Sin(g); // First normals.
                    V n2=right*Cos(h)+axis*Sin(h),n3=left*Cos(h)+axis*Sin(h); // Opposite normals.
                    V q=p+left*radius+n0*tube,w=p+right*radius+n1*tube; // First edge, m.
                    V e=p+right*radius+n2*tube,f=p+left*radius+n3*tube; // Opposite edge, m.
                    float u0=Turn*i*radius/(n*k),u1=Turn*(i+1)*radius/(n*k); // Ring coordinates, repeats.
                    float v0=Turn*j*tube/(m*k),v1=Turn*(j+1)*tube/(m*k); // Section coordinates, repeats.
                    V outward=n0+n1+n2+n3; // Mean outward direction.
                    T(s,q,w,e,outward,new UV(u0,v0),new UV(u1,v0),new UV(u1,v1),n0,n1,n2);
                    T(s,q,e,f,outward,new UV(u0,v0),new UV(u1,v1),new UV(u0,v1),n0,n2,n3);
                }
            }
        }

        // Each boundary station is shared by two consecutive coast intervals.
        struct Station
        {
            internal V Edge;       // Charted shore or buried return foot, world m.
            internal V Near;       // End of the cliff profile, world m.
            internal V Far;        // Inland boundary or enclosed centre, world m.
            internal float Along;  // Coastal chainage, m.
            internal float Cold;   // Columnar geology weight, fraction.
            internal float Bay;    // Harbour vicinity weight, fraction.
            internal float Gate;   // Painted harbour wall weight, fraction.
            internal float Wall;   // Cliff development, fraction.
            internal float Crown;  // Cliff crest elevation, m.
            internal float Back;   // Buried return side weight, fraction.
            internal int Seed;     // Stable station index.
            internal bool Island;  // Island profile flag.
            internal bool Return;  // Inner harbour wall flag.

            // d is the profile coordinate, m. Result is a horizontal position, m.
            internal V At(float d)
            {
                if(d<=Shoulder)return V.Lerp(Edge,Near,d/Shoulder);
                return V.Lerp(Near,Far,Sat((d-Shoulder)/(Reach-Shoulder)));
            }
        }

        struct Sample
        {
            internal V Point;      // World position, m.
            internal V Normal;     // Shading unit normal.
            internal float Sod;    // Signed vegetation field, fraction.
            internal bool Island;  // Original island projection flag.
        }

        // The mainland polygons have one connected exposed shoreline.
        static V[] CoastPath()
        {
            V[] west=NeedleSound.Map.Land[0],north=NeedleSound.Map.Land[1]; // Mainland polygons, m.
            var result=new List<V>(); // Ordered shoreline vertices, m.
            for(int i=3;i<north.Length-1;i++)result.Add(north[i]); // Northern vertex index.
            for(int i=4;i<west.Length-1;i++)result.Add(west[i]); // Western and southern vertex index.
            return result.ToArray();
        }

        // path is an ordered coast, m. i is a vertex index.
        static V Miter(V[] path,int i)
        {
            V before=Unit(path[i]-path[MaxI(0,i-1)],V.Zero); // Incoming unit tangent.
            V after=Unit(path[MinI(path.Length-1,i+1)]-path[i],V.Zero); // Outgoing unit tangent.
            if(i==0)before=after;
            if(i==path.Length-1)after=before;
            V a=V.Cross(Y,before),b=V.Cross(Y,after); // Inward unit normals.
            return (a+b)/Max(.82f,1+V.Dot(a,b));
        }

        // p is a mainland shoreline vertex, m. Result is an inland guide direction.
        static V InlandDirection(V p)
        {
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            if(en.Z>821)return Z;
            if(Abs(en.Z-820)<.1f)return new V(-.88f,0,.64f);
            if(en.Z>253 && en.X<400)return -X; // The southeast coast has land to the south.
            if(Abs(en.Z-252)<.1f)return new V(-.89f,0,-.65f);
            return -Z;
        }

        // en is a chart point, m. Result is the columnar geology fraction.
        static float Geology(V en)
        {
            float west=1-Ease(475,560,en.X); // Western headland weight.
            float reach=1-Ease(505,600,en.Z); // Northern end of the western formation.
            float south=Ease(730,805,en.X)*(1-Ease(1220,1310,en.X)); // Southern lava flow weight.
            float north=Ease(1020,1100,en.X)*(1-Ease(1540,1630,en.X)); // Northern lava flow weight.
            return en.Z>850?north:Max(west*reach,south);
        }

        // p is a horizontal world position, m. Result is harbour ground elevation, m.
        static float HarbourGrade(V p)
        {
            V c=ChartedWater.EN(p); // Chart coordinates, m.
            float x=(c.X-LightE)/27,z=(c.Z-LightN)/19; // Normalised knoll coordinates.
            float r=Sqrt(x*x+z*z); // Elliptical radius, fraction.
            float shoulder=1-Ease(.21f,1.16f,r); // Knoll height fraction.
            float rough=.55f*Sin(c.X*.38f+c.Z*.31f)+.33f*Sin(c.Z*.66f-c.X*.21f)
                       +.19f*Sin(c.X*1.27f); // Surface relief, m.
            float ground=1.32f+3.1f*Ease(130,62,c.X)
                        +.24f*Sin(c.X*.12f)*Cos(c.Z*.17f); // Low ground elevation, m.
            float h=Mix(ground,10.86f+.12f*rough,shoulder)
                   +rough*Ease(.16f,.43f,r)*(1-Ease(.74f,1.25f,r)); // Knoll elevation, m.
            float pier=Ease(122,130,c.X)*(1-Ease(17,22,Abs(c.Z-300))); // Pier overlap fraction.
            return Mix(h,.27f,pier);
        }

        // s has its horizontal guide and chainage assigned.
        static Station Describe(Station s)
        {
            V en=ChartedWater.EN(s.Edge); // Chart coordinates, m.
            float q=s.Along; // Coastal chainage, m.
            float east=en.X-170,north=en.Z-330; // Harbour offsets, m.
            float distance=Sqrt(east*east+north*north); // Distance to harbour, m.
            float fold=5.9f*Sin(q*.028f+.72f)+3.7f*Sin(q*.065f-1.23f)
                      +1.9f*Cos(q*.139f)+.62f*Sin(q*.38f); // Crest relief, m.

            s.Bay=s.Island?0:1-Ease(300,520,distance);
            s.Gate=s.Island?0:1-Ease(115,236,distance);
            s.Cold=s.Island?0:Geology(en);
            s.Wall=s.Island?1:Ease(32,56,Abs(en.Z-LightN)+Max(0,en.X-330));

            float outer=62+23*Sin(q*.0063f+1.9f)+12*Sin(q*.0171f)+.77f*fold; // Outer cliff height, m.
            s.Crown=Mix(outer,Min(88,76.5f+fold),s.Bay);

            if(s.Island)
            {
                float a=Atan2(s.Edge.X-Summit.X,s.Edge.Z-Summit.Z); // Island bearing, radians.
                s.Crown=32+9*Sin(3*a+.7f)+6*Cos(5*a-.3f)+3*Sin(9*a+1.1f);
            }
            else
            {
                float broken=3.7f*Field(q/7.4f,81)+1.34f*Field(q/2.8f,93); // Harbour crest fractures, m.
                s.Crown+=s.Gate*s.Wall*broken;
            }
            return s;
        }

        // path is an ordered shoreline, m. ring selects the island.
        // start is the first deterministic sample index.
        List<Station> Stations(V[] path,bool ring,int start)
        {
            var result=new List<Station>(); // Ordered shore stations.
            int last=path.Length-1,seed=start; // Final path vertex and next sample index.
            float along=0; // Accumulated chainage, m.
            var near=new V[path.Length]; // Near-shore guide vertices, m.
            var far=new V[path.Length]; // Inland guide vertices, m.

            for(int i=0;i<=last;i++) // i is a path vertex index.
            {
                if(ring)
                {
                    near[i]=V.Lerp(path[i],Summit,.225f);
                    far[i]=Summit;
                }
                else
                {
                    near[i]=path[i]+Miter(path,i)*Shoulder;
                    far[i]=near[i]+InlandDirection(path[i])*(Reach-Shoulder);
                }
            }

            for(int i=0;i<last;i++) // i is a chart segment index.
            {
                V a=path[i],b=path[i+1]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                float d=0; // Distance along the segment, m.
                while(d<length-.001f)
                {
                    float t=d/length; // Segment fraction.
                    Station s=new Station{
                        Edge=V.Lerp(a,b,t),Near=V.Lerp(near[i],near[i+1],t),
                        Far=V.Lerp(far[i],far[i+1],t),Along=along+d,
                        Seed=seed++,Island=ring
                    }; // New cross-shore station.
                    s=Describe(s);
                    result.Add(s);

                    float step; // Proposed interval, m.
                    if(ring)
                    {
                        step=3.08f*(1+.145f*R(s.Seed,17));
                        if(length-d<1.5f*step)step=length-d;
                    }
                    else if(s.Cold>.08f)
                    {
                        float group=Field((along+d)/13.7f,37); // Joint-spacing group.
                        step=1.86f+.18f*group+.20f*R(s.Seed,17);
                        float rest=length-d; // Remaining segment length, m.
                        if(rest<=2.36f)step=rest;
                        else if(rest-step<1.22f)step=rest*.5f;
                    }
                    else
                    {
                        step=4.55f*spacing*(1+.145f*R(s.Seed,17));
                        if(length-d<1.5f*step)step=length-d;
                    }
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

        // side selects the north or south return.
        // The perimeter wraps around the exposed nose and closes inside the mainland.
        // Its two seaward bends follow the different charted shore directions.
        static List<Station> Returns(int side)
        {
            float sign=side==0?1:-1; // Inward northing sign.
            V centre=P(93,LightN+sign*60); // Interior of the enclosed rock mass, m.
            V At(float e,float offset)=>P(e,LightN+sign*offset); // Local plan point, m.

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
                }; // Ordered local perimeter, world m.

            if(side==0)Array.Reverse(plan);
            var result=new List<Station>(); // Closed harbour wall transects.
            float along=0; // Perimeter chainage, m.
            int seed=17000+side*2000; // First variation index.

            for(int i=0;i<plan.Length;i++) // i is a perimeter segment.
            {
                V a=plan[i],b=plan[(i+1)%plan.Length]; // Segment endpoints, m.
                float length=V.Distance(a,b); // Segment length, m.
                V mid=ChartedWater.EN((a+b)*.5f); // Segment midpoint, chart m.
                float buried=Ease(76,102,Abs(mid.Z-LightN))*(1-Ease(116,139,mid.X)); // Rear weight.
                int count=MaxI(1,(int)Ceiling(length/Mix(2.06f,4.6f,buried))); // Segment subdivisions.

                for(int k=0;k<count;k++) // k is a segment subdivision.
                {
                    float t=(float)k/count; // Segment fraction.
                    V p=V.Lerp(a,b,t); // Return perimeter point, m.
                    V en=ChartedWater.EN(p); // Chart coordinates, m.
                    float q=along+length*t; // Perimeter chainage, m.
                    float off=Abs(en.Z-LightN); // Offset from lighthouse line, m.
                    float back=Max(Ease(80,108,off)*(1-Ease(117,140,en.X)),
                                   Ease(64,40,en.X)*Ease(27,60,off)); // Buried rear fraction.
                    float swell=5.3f*Field(q/11.2f,side+402)+2.8f*Field(q/4.5f,side+403)
                               +1.22f*R(seed,404); // Broken crest relief, m.
                    float h=67.4f+4.8f*Sin(q*.075f+side)+swell; // Exposed summit elevation, m.
                    h-=8.1f*Ease(88,48,en.X);
                    h=Mix(h,12.8f+2.1f*Sin(q*.097f),back);

                    Station s=new Station{
                        Edge=p,Near=V.Lerp(p,centre,.67f),Far=centre,
                        Along=q,Cold=1,Bay=1,Gate=1,Wall=1,Crown=h,
                        Seed=seed++,Return=true,Back=back
                    }; // Shared return transect.
                    result.Add(s);
                }
                along+=length;
            }
            result.Add(result[0]);
            return result;
        }

        // s is a coast station. p is a horizontal point, m.
        // Result is the surviving cliff fraction beside the lighthouse opening.
        static float Development(Station s,V p)
        {
            if(s.Return || s.Island)return 1;
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            float throat=Ease(32,57,Abs(en.Z-LightN)+Max(0,en.X-330)); // Gap profile.
            return Min(s.Wall,throat);
        }

        // s is an island profile. j is a vertical row index.
        // This preserves the island's previous shoreline and upper slopes.
        static V IslandFace(Station s,int j)
        {
            float q=s.Along; // Coastal chainage, m.
            int seed=s.Seed; // Variation index.
            float field=.5f+.31f*Sin(q*.093f+.7f)+.19f*Cos(q*.217f); // Erosion grouping.
            float foot=4.1f; // Wave-cut shelf width, m.
            float toe=1.1f+.36f*Sin(q*.28f); // First shelf break, m.
            float lip=29.7f+2.45f*Sin(q*.064f)+1.35f*Cos(q*.157f); // Cliff setback, m.
            float baseHeight=1.85f+.57f*field+.27f*R(seed,18); // Shelf elevation, m.
            float top=Max(baseHeight+5,s.Crown); // Crest elevation, m.
            float join=baseHeight+(top-baseHeight)*.42f; // Lower contact, m.
            float d=0,y=0; // Profile coordinate and elevation, m.

            switch(j)
            {
                case 0:d=0;y=Bed;break;
                case 1:d=0;y=0;break;
                case 2:d=toe*.53f;y=.53f+.17f*Sin(q*.28f)+.09f*R(seed,19);break;
                case 3:d=toe;y=1.02f+.26f*field+.23f*R(seed,20);break;
                case 4:d=Mix(toe,foot,.49f);y=1.54f+.63f*field+.44f*R(seed,21);break;
                case 5:d=foot;y=baseHeight;break;
                case 6:
                    d=foot+2.5f+.09f*R(seed,24);
                    y=Mix(baseHeight,join,.43f+.057f*Sin(q*.17f)+.027f*R(seed,25));
                    break;
                case 7:d=foot+4.7f+.14f*R(seed,26);y=join-.45f+.23f*R(seed,27);break;
                case 8:d=foot+5.8f+.18f*R(seed,28);y=join+.25f+.19f*R(seed,29);break;
                case 15:d=Shoulder;y=top+1.12f*Sin(q*.053f)+.61f*Cos(q*.12f);break;
                default:
                {
                    float t=(j-8)/6f; // Upper face height fraction.
                    float drift=.065f*Sin(q*.21f+j*.84f)+.047f*R(seed,100+j); // Fracture stagger.
                    float u=Sat(t+drift*Sin(t*PI)); // Upper face interpolation.
                    float low=foot+5.8f+.18f*R(seed,28); // Contact setback, m.
                    float ripple=1.08f*Sin(q*.17f+j*.93f)+.54f*R(seed,130+j); // Break relief, m.
                    d=Mix(low,lip,u);
                    y=Mix(join+.25f,top,t)+ripple*Sin(t*PI);
                    break;
                }
            }
            return s.At(d)+Y*y;
        }

        // s is a mainland or harbour profile. j is its vertical row index.
        // Setbacks increase through the entire profile, including the joint shelf.
        static V FacePoint(Station s,int j)
        {
            if(s.Island)return IslandFace(s,j);

            float q=s.Along; // Coastal chainage, m.
            int seed=s.Seed; // Station variation index.
            float cold=s.Cold,gate=s.Gate; // Geology and harbour weights.
            float group=Field(q/9.3f,107); // Grouped retreat, signed fraction.
            float loss=Ease(.12f,.82f,Field(q/5.7f,108)); // Missing shaft group fraction.
            float erosion=.5f+.31f*Sin(q*.093f+.7f)+.19f*Cos(q*.217f); // Shelf grouping.
            float transition=4*cold*(1-cold); // Mixed geology weight.
            float gully=transition*(1.6f+2.3f*Ease(-.21f,.67f,Field(q/13,109))); // Local incision, m.
            float foot=Mix(4.1f,7.5f+1.7f*erosion,cold)+.72f*group+.24f*R(seed,12)+gully; // Foot setback, m.
            float toe=Mix(1.1f,2.25f,cold)+.27f*Sin(q*.28f); // First shelf break, m.
            float baseHeight=Mix(1.85f,3.13f,cold)+.62f*erosion+.27f*R(seed,18); // Shaft base, m.
            float crest=Max(baseHeight+6,s.Crown); // Cliff crest elevation, m.
            float fraction=Mix(.347f+.04f*Sin(q*.037f)+.023f*Cos(q*.091f),
                               .842f+.043f*group-.16f*loss,gate); // Column share.
            float col=Mix(.42f,fraction,cold); // Lower cliff fraction.
            float jointGroup=.5f+.5f*Field(q/7.1f,113); // Cross-joint grouping.
            float tilt=.5f+.5f*Field(q/12.7f,114); // Group inclination fraction.
            float lip=Mix(29.7f,23.8f,cold)+1.75f*Sin(q*.064f)+1.05f*Cos(q*.157f); // Crest setback, m.

            if(s.Return)
            {
                foot=2.6f+.58f*erosion+.26f*group+.15f*R(seed,12);
                toe=.82f;
                baseHeight=3.55f+.57f*erosion+.2f*R(seed,18);
                lip=15.4f+1.35f*Sin(q*.11f);
                col=.866f+.034f*group-.18f*loss;
            }

            float join=baseHeight+(crest-baseHeight)*col; // Top of the column band, m.
            float breakHeight=Mix(baseHeight,join,.24f+.37f*jointGroup); // Shared cross joint, m.
            float lowerLean=Mix(2.27f,.48f+.67f*tilt,cold); // Lower shaft setback, m.
            float shelf=Mix(1.14f,.14f+.64f*loss+.22f*gate,cold); // Joint ledge depth, m.
            float upperLean=Mix(2.05f,.53f+.77f*tilt,cold); // Upper shaft setback, m.
            float shaftEnd=foot+lowerLean+shelf+upperLean; // Column contact setback, m.
            float contact=shaftEnd+Mix(1.45f,.68f+1.02f*loss,cold); // First rough-rock ledge, m.
            float d=0,y=0; // Profile coordinate and elevation, m.

            lip=Max(lip,contact+3.45f);
            lip=Min(lip,35.4f);

            switch(j)
            {
                case 0:d=0;y=Bed;break;
                case 1:d=0;y=0;break;
                case 2:
                    d=toe*.53f;
                    y=.53f+.17f*Sin(q*.28f)+.09f*R(seed,19);
                    break;
                case 3:
                    d=toe;
                    y=1.02f+.26f*erosion+.23f*R(seed,20);
                    break;
                case 4:
                    d=Mix(toe,foot,.48f);
                    y=1.51f+.53f*erosion+.27f*R(seed,21);
                    break;
                case 5:
                    d=foot;
                    y=baseHeight;
                    break;
                case 6:
                    d=foot+lowerLean;
                    y=breakHeight;
                    break;
                case 7:
                    d=foot+lowerLean+shelf;
                    y=breakHeight+Mix(.58f,.13f+.13f*jointGroup,cold);
                    break;
                case 8:
                    d=shaftEnd;
                    y=join;
                    break;
                case 9:
                    d=contact;
                    y=join+.29f+.18f*R(seed,29);
                    break;
                case 15:
                    d=Shoulder;
                    y=crest+1.12f*Sin(q*.053f)+.61f*Cos(q*.12f);
                    if(s.Return)y=Mix(y,57.8f,.34f*(1-s.Back));
                    break;
                default:
                {
                    float t=(j-9)/5f; // Fraction through rough upper rock.
                    float drift=.051f*Sin(q*.21f+j*.84f)+.031f*R(seed,100+j); // Joint stagger.
                    float u=Sat(t+drift*Sin(t*PI)); // Setback interpolation fraction.
                    float ripple=1.06f*Sin(q*.17f+j*.93f)+.67f*R(seed,130+j); // Fracture relief, m.
                    float fracture=gate*(1.38f*Field(q/3.7f,j+141)+.53f*R(seed,j+160)); // Broken crest relief, m.
                    d=Mix(contact,lip,u);
                    y=Mix(join+.29f,crest,t)+(ripple+fracture)*Sin(t*PI);
                    break;
                }
            }

            if(j>1 && !s.Return)
            {
                V p=s.At(d); // Horizontal sample position, m.
                float developed=Development(s,p); // Surviving cliff fraction.
                float low=HarbourGrade(p)*Ease(0,3.5f,d); // Harbour ground elevation, m.
                y=Mix(low,y,developed);
            }
            return s.At(d)+Y*y;
        }

        // p is an island surface point, m. Result is volcanic summit elevation, m.
        static float IslandHigh(V p)
        {
            float x=p.X-Summit.X,z=p.Z-Summit.Z; // Island offsets, m.
            float a=(x+24)/85,b=(z-9)/67; // Main summit coordinates, fractions.
            float c=(x-48)/60,d=(z+19)/55; // Second summit coordinates, fractions.
            float ridge=57*Exp(-1.18f*(a*a+b*b))+29*Exp(-1.34f*(c*c+d*d)); // Summit relief, m.
            float ridgelet=4.2f*Sin(x*.055f+z*.021f)+2.6f*Cos(z*.081f-x*.027f)
                          +1.1f*Sin(x*.17f+z*.113f); // Rounded terrain folds, m.
            float gully=7.2f*Exp(-Pow((x+.29f*z-16)/13,2))*Ease(-10,85,-z); // Gully incision, m.
            return 48+ridge+ridgelet-gully;
        }

        // s is a shore station. t is the upland interval fraction.
        static V InlandPoint(Station s,float t)
        {
            float u=.59f*t+.41f*t*t; // Inland sampling fraction.
            float d=Mix(Shoulder,Reach,u); // Profile coordinate, m.
            V p=s.At(d); // Horizontal position, m.
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            float q=s.Along; // Coastal chainage, m.
            float start=FacePoint(s,15).Y; // Near-plateau elevation, m.
            float height; // Ground elevation, m.

            if(s.Island)
            {
                float a=Atan2(s.Edge.X-Summit.X,s.Edge.Z-Summit.Z); // Shore bearing, radians.
                float ribs=6.5f*Sin(5*a+u*2.5f)+3.8f*Cos(9*a-u*3.1f)
                         +1.9f*Sin(17*a+u*2.7f); // Radial buttress relief, m.
                height=Mix(start,IslandHigh(p),Ease(0,.72f,u))
                      +ribs*Sin(PI*u)*(.9f-.35f*u);
                if(t>=1)return Summit+Y*IslandHigh(Summit);
            }
            else if(s.Return)
            {
                float high=58.6f+1.24f*Sin(p.X*.16f+p.Z*.09f); // Rounded rear crown, m.
                height=Mix(start,high,Ease(0,1,u));
                if(t>=1)return s.Far+Y*(58.6f+1.24f*Sin(s.Far.X*.16f+s.Far.Z*.09f));
            }
            else
            {
                float relief=2.6f*Sin(en.X*.047f+en.Z*.034f)
                            +1.8f*Cos(en.Z*.071f-en.X*.026f)
                            +.78f*Sin(en.X*.111f+en.Z*.093f); // Terrain relief, m.
                float rise=(50+26*Sin(q*.0049f+.4f)+14*Sin(q*.0137f+d*.011f))
                          *Ease(.015f,.79f,u); // Inland mountain rise, m.
                float ridge=s.Crown+rise*(1-.87f*s.Bay)+relief; // Far upland elevation, m.
                float low=HarbourGrade(p); // Harbour ground, m.
                float throat=Ease(34,65,Abs(en.Z-LightN)+Max(0,en.X-330)); // Lighthouse gap.
                float developed=Min(s.Wall,throat); // Retained upland fraction.
                float target=Mix(low,ridge,developed); // Terrain target elevation, m.
                height=Mix(start,target,Ease(0,.2f,u));
                height=Mix(height,low,Ease(.50f,.96f,u)*s.Bay);
            }
            return p+Y*height;
        }

        // grid contains terrain samples. i,j are the station and depth indices.
        // ring joins a closed perimeter. Result is a unit terrain normal.
        static V TerrainNormal(Sample[,] grid,int i,int j,bool ring)
        {
            int last=grid.GetLength(0)-1,depth=grid.GetLength(1)-1; // Last grid indices.
            int a=i==0?(ring?last-1:0):i-1; // Previous station index.
            int b=i==last?(ring?1:last):i+1; // Next station index.
            int c=MaxI(0,j-1),d=MinI(depth,j+1); // Adjacent inland indices.
            V along=grid[b,j].Point-grid[a,j].Point; // Alongshore difference, m.
            V across=grid[i,d].Point-grid[i,c].Point; // Inland difference, m.
            V n=Unit(V.Cross(along,across),Y); // Terrain unit normal.
            return n.Y<0?-n:n;
        }

        // s is a station. p is a ground vertex, m. n is its smooth normal.
        // j is a profile row. Result is a signed grass coverage field.
        static float Vegetation(Station s,V p,V n,int j)
        {
            if(j<9 || p.Y<1.02f)return -1;
            float phase=.074f*Sin(p.X*.061f+p.Z*.033f)
                       +.053f*Cos(p.Z*.099f-p.X*.028f)
                       +.028f*Sin(p.X*.19f+p.Z*.134f); // Coherent exposure variation.
            float threshold=Mix(.565f,.78f,s.Cold); // Required upward normal component.
            float edge=Mix(.12f,.49f,s.Cold)*(1-Ease(10,15,j)); // Bare upper-face penalty.
            float exposure=.028f*Sin(s.Along*.031f); // Regional wind exposure.

            if(!s.Island)
            {
                threshold-=.155f*s.Gate;
                edge*=1-.72f*s.Gate;
                float gully=4*s.Cold*(1-s.Cold)*Ease(-.1f,.78f,Field(s.Along/13,109)); // Sheltered weight.
                threshold-=.095f*gully;
                exposure+=.061f*s.Gate*Field(s.Along/5.1f,157);
            }
            return n.Y-threshold+phase+exposure-edge;
        }

        // a,b are neighbouring terrain samples. Result is their vegetation crossing.
        static Sample Crossing(Sample a,Sample b)
        {
            if(a.Sod<0)(a,b)=(b,a);
            float t=Sat(a.Sod/(a.Sod-b.Sod)); // Edge crossing fraction.
            return new Sample{
                Point=V.Lerp(a.Point,b.Point,t),
                Normal=Unit(V.Lerp(a.Normal,b.Normal,t),Y),Sod=0,Island=a.Island
            };
        }

        // s is a terrain material. a,b,c are surface samples.
        void GroundTriangle(string s,Sample a,Sample b,Sample c)
        {
            V n=Unit(V.Cross(b.Point-a.Point,c.Point-a.Point),Y); // Facet projection normal.
            bool soft=s==Grass || s==Lip; // Continuous turf shading flag.
            V na=soft?a.Normal:Unit(n*(n.Y<0?-1:1)*.73f+a.Normal*.27f,Y); // First shading normal.
            V nb=soft?b.Normal:Unit(n*(n.Y<0?-1:1)*.73f+b.Normal*.27f,Y); // Second shading normal.
            V nc=soft?c.Normal:Unit(n*(n.Y<0?-1:1)*.73f+c.Normal*.27f,Y); // Third shading normal.
            UV Map(V p)=>a.Island?Project(p,n,s):CoastUV(p,n,s); // p in m, result in repeats.
            T(s,a.Point,b.Point,c.Point,Y,Map(a.Point),Map(b.Point),Map(c.Point),na,nb,nc);
        }

        // stone is the exposed rock key. a,b,c are terrain samples.
        void Ground(string stone,Sample a,Sample b,Sample c)
        {
            V p=(a.Point+b.Point+c.Point)/3; // Ground triangle centre, m.
            string sod=Sin(p.X*.025f+p.Z*.017f)+Cos(p.Z*.031f)>.99f?Lip:Grass; // Grass key.
            bool ga=a.Sod>0,gb=b.Sod>0,gc=c.Sod>0; // Vegetation membership.
            if(ga==gb && gb==gc)
            {
                GroundTriangle(ga?sod:stone,a,b,c);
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
            Sample ab=Crossing(a,b),ac=Crossing(a,c); // Exact boundary samples.
            string one=a.Sod>0?sod:stone; // Material at the isolated corner.
            string two=a.Sod>0?stone:sod; // Material at the paired corners.
            GroundTriangle(one,a,ab,ac);
            GroundTriangle(two,ab,b,c);
            GroundTriangle(two,ab,c,ac);
        }

        // a,b are stations. j is a profile row.
        // This is the island's original material distribution.
        static string IslandMaterial(Station a,Station b,int j)
        {
            float q=(a.Along+b.Along)*.5f; // Coastal chainage, m.
            float field=.5f+.25f*Sin(q*.051f)+.18f*Cos(q*.127f)+.07f*Sin(q*.31f); // Rock grouping.
            if(j<2)return Tide;
            if(j==2)return field>.35f?Salt:Tide;
            if(j==3 && field>.59f)return Salt;
            if(j<5)return field>.74f?Rust:Brown;
            return field>.71f?Rust:Brown;
        }

        // a,b are bounding stations. p is the rock face centre, m.
        // shaft selects the lower column band. Result is a material key.
        static string Mineral(Station a,Station b,V p,bool shaft)
        {
            float q=(a.Along+b.Along)*.5f; // Local chainage, m.
            float cold=(a.Cold+b.Cold)*.5f; // Local geology fraction.
            float gate=(a.Gate+b.Gate)*.5f; // Harbour wall fraction.
            float y=p.Y; // Elevation, m.
            float strata=.47f*Sin(q*.086f+y*.117f)+.32f*Cos(q*.151f-y*.079f)
                         +.21f*Sin(p.X*.19f+p.Z*.133f+y*.32f); // Inclined mineral grouping.
            float broken=Field((q+.37f*y)/6.3f,171); // Fracture distribution.
            float mix=cold+.14f*strata+.073f*broken; // Disturbed contact fraction.

            if(a.Return || gate>.76f)
            {
                if(shaft)return Rock;
                return strata>.17f?Rock:Ash;
            }

            if(shaft)
            {
                if(mix>.64f)return Rock;
                if(mix>.47f)return Breccia;
                if(mix>.29f)return Ochre;
            }
            else
            {
                if(mix>.76f)return strata>.59f?Breccia:Ash;
                if(mix>.57f)return Breccia;
                if(mix>.32f)return Ochre;
            }

            if(strata+.29f*broken>.69f)return Rust;
            return Brown;
        }

        // s is a material key. a,b,c are surface positions, m.
        // f is the seaward normal. u is the alongshore reference, m.
        void CliffTriangle(string s,V a,V b,V c,V f,float u)
        {
            V raw=V.Cross(b-a,c-a); // Oriented double area, square m.
            V n=Unit(raw,f); // Facet projection direction.
            V visible=Abs(n.Y)>.78f?Y:f; // Visible direction for shelf or wall.
            float k=Scale(s); // Tile width, m.
            V tangent=Unit(V.Cross(Y,f),X); // Along-face texture axis.
            UV Map(V p) // p is a world position, m. Result is in repeats.
            {
                if(Abs(n.Y)>.78f)return Project(p,Y,s);
                float x=(u+V.Dot(p-a,tangent))/k; // Horizontal texture coordinate, repeats.
                float y=p.Y/k; // Vertical texture coordinate, repeats.
                if(s==Birds)y=.84f+(p.Y-Max(a.Y,Max(b.Y,c.Y)))/k;
                return new UV(x,y);
            }
            T(s,a,b,c,visible,Map(a),Map(b),Map(c));
        }

        // a,b,c follow increasing shoreline and inland coordinates.
        // Their horizontal projection is checked before any detail is emitted.
        void ShoreTriangle(string s,V a,V b,V c,float q,bool shaft)
        {
            V face=Unit(V.Cross(b-a,c-a),Y); // Geometric outward normal.
            float scale=Scale(s); // Tile width, m.
            float angle=.045f*Field(q/19,211); // Local bedding rotation, radians.
            float off=.53f*Field(q/14,212); // Texture offset, repeats.
            float high=Max(a.Y,Max(b.Y,c.Y)); // Upper triangle elevation, m.
            UV Map(V p) // p is a world point, m. Result is in repeats.
            {
                if(!shaft || Abs(face.Y)>.69f)return CoastUV(p,face,s);
                float x=Abs(face.X)>Abs(face.Z)?p.Z:p.X; // Horizontal face coordinate, m.
                float v=p.Y/scale; // Vertical texture coordinate, repeats.
                if(s==Birds)v=.84f+(p.Y-high)/scale;
                return new UV(x/scale+off+angle*v,v+.28f*off+.08f*Sin(x*.17f));
            }
            T(s,a,b,c,face,Map(a),Map(b),Map(c));
        }

        // a,b,c are ordered surface points, m. Result is twice the plan area, square m.
        static float PlanArea(V a,V b,V c)=>
            (b.Z-a.Z)*(c.X-a.X)-(b.X-a.X)*(c.Z-a.Z);

        // fine is a four-row shaft mesh. count is its horizontal interval count.
        // l,r are the unsplit shelf endpoints, m. u,v are the cap endpoints, m.
        // Every fine triangle must retain the same projected winding as its parent.
        static bool ValidFace(V[,] fine,int count,V l,V r,V u,V v)
        {
            int middle=count/2; // Central fan vertex index.
            if(PlanArea(l,r,fine[0,middle])<=.00001f)return false;
            if(PlanArea(fine[3,middle],v,u)<=.00001f)return false;

            for(int k=0;k<count;k++) // k is a facet index.
            {
                V low=k<middle?l:r; // Lower fan anchor, m.
                V high=k<middle?u:v; // Upper fan anchor, m.
                if(PlanArea(low,fine[0,k+1],fine[0,k])<=.00001f)return false;
                if(PlanArea(fine[3,k],fine[3,k+1],high)<=.00001f)return false;

                for(int j=0;j<3;j++) // j is a vertical shaft interval.
                {
                    V a=fine[j,k],b=fine[j,k+1]; // Lower edge, m.
                    V c=fine[j+1,k+1],d=fine[j+1,k]; // Upper edge, m.
                    if(PlanArea(a,b,c)<=.00001f || PlanArea(a,c,d)<=.00001f)return false;
                }
            }
            return true;
        }

        // a,b are shared shaft profiles. grid is the coarse surface.
        // i is the interval index. count is the number of natural columns.
        // parts holds the cumulative facet indices for those columns.
        static V[,] Flutes(Station a,Station b,Sample[,] grid,int i,int count,int[] parts)
        {
            int total=parts[count]; // Number of horizontal facet intervals.
            V[,] face=new V[4,total+1]; // Detailed shaft rows, world m.
            V[,] plain=new V[4,total+1]; // Undeformed shaft rows, world m.
            float[] widths=new float[count]; // Relative joint spacings.
            float sum=0; // Total relative width.
            float width=V.Distance(a.Edge,b.Edge); // Shore interval length, m.
            float cold=Min(a.Cold,b.Cold); // Common columnar development.
            float wall=Min(a.Wall,b.Wall); // Common cliff development.
            float strength=Ease(.09f,.68f,cold)*wall; // Geometric relief fraction.

            for(int m=0;m<count;m++) // m is a natural column index.
            {
                widths[m]=.79f+.42f*H(a.Seed*7+m,201);
                sum+=widths[m];
            }

            float start=0; // Left joint position, fraction.
            for(int m=0;m<count;m++) // m is a natural column index.
            {
                int id=a.Seed*7+m; // Local fracture seed.
                int first=parts[m],last=parts[m+1]; // First and last facet boundaries.
                float end=m==count-1?1:start+widths[m]/sum; // Right joint fraction.
                if(count==2 && m==0)
                {
                    float minimum=Max(.6f/width,1-1.2f/width); // Minimum joint fraction.
                    float maximum=Min(1.2f/width,1-.6f/width); // Maximum joint fraction.
                    if(minimum<=maximum)end=Max(minimum,Min(maximum,end));
                }

                float q=a.Along+width*(start+end)*.5f; // Column centre chainage, m.
                float group=Field(q/5.8f,204); // Joint development group.
                float lost=Ease(.34f,.83f,Field(q/3.7f,205)+.24f*R(id,206)); // Missing crown fraction.
                float depth=(.075f+.20f*H(id,207))*(1+.34f*group); // Nose projection, m.
                float cut=.06f+.29f*H(id,208); // Shoulder fraction.
                float skew=.064f*R(id,209); // Oblique facet relief, m.
                float taper=.64f+.34f*H(id,210); // Upper nose retention.
                float slip=.16f*Field(q/8.3f,213)+.035f*R(id,214); // Group lean, m.
                float leftTilt=.025f*R(id,215); // Centre facet left offset, fraction.

                for(int k=first;k<=last;k++) // k is a facet boundary.
                {
                    if(m>0 && k==first)continue;
                    bool edge=k==first || k==last; // Shared polygon edge flag.
                    float local=(float)(k-first)/(last-first); // Width fraction inside shaft.
                    if(!edge && last-first==3)
                        local=k==first+1?cut:.69f+.16f*H(id,216);
                    if(!edge && last-first==2)local=.41f+.18f*H(id,217);
                    float t=Mix(start,end,local); // Width fraction across coarse cell.
                    V inland=Unit(V.Lerp(a.Near-a.Edge,b.Near-b.Edge,t),X); // Local inland axis.

                    for(int j=0;j<4;j++) // j is the base, joint pair or contact.
                    {
                        V l=grid[i,j+5].Point,r=grid[i+1,j+5].Point; // Shared profile ends, m.
                        V p=k==0?l:k==total?r:V.Lerp(l,r,t); // Undeformed facet vertex, m.
                        plain[j,k]=p;
                        if(k==0 || k==total)
                        {
                            face[j,k]=p;
                            continue;
                        }

                        float level=j==0?0:j==3?1:.47f; // Relative shaft height.
                        float ridge=edge?-.035f:depth+skew*(local<.5f?1:-1); // Projection, m.
                        float projection=ridge*Mix(1,taper,level)-slip*level; // Grouped shaft relief, m.
                        if(j==3)projection-=lost*.37f;
                        if(j==2)projection-=.036f*H(id,219);
                        float offset=edge?0:leftTilt*Sin(level*PI); // Width variation, fraction.
                        float shift=offset*(end-start); // Coarse interval shift, fraction.
                        V displaced=p-inland*(projection*strength)+Flat(r-l)*(shift*strength); // Horizontal relief, m.

                        if(j==3 && !edge)
                        {
                            float drop=Min(4.3f,.19f*Max(0,p.Y-plain[2,k].Y)); // Maximum broken tip, m.
                            displaced.Y-=strength*lost*drop;
                        }
                        if((j==1 || j==2) && !edge)
                            displaced.Y+=strength*(.17f*R(id,221)+.12f*(local-.5f));

                        face[j,k]=displaced;
                    }
                }
                start=end;
            }

            V lowLeft=grid[i,4].Point,lowRight=grid[i+1,4].Point; // Shelf edge, m.
            V highLeft=grid[i,9].Point,highRight=grid[i+1,9].Point; // Rough-rock edge, m.

            for(int pass=0;pass<9;pass++) // pass is a plan-winding correction iteration.
            {
                if(ValidFace(face,total,lowLeft,lowRight,highLeft,highRight))return face;
                for(int j=0;j<4;j++) // j is a shaft row.
                for(int k=1;k<total;k++) // k is an internal facet boundary.
                {
                    V p=face[j,k],basePoint=plain[j,k]; // Detailed and straight positions, m.
                    p.X=Mix(basePoint.X,p.X,.5f);
                    p.Z=Mix(basePoint.Z,p.Z,.5f);
                    face[j,k]=p;
                }
            }

            if(!ValidFace(face,total,lowLeft,lowRight,highLeft,highRight))
                return plain;
            return face;
        }

        // a,b are adjacent profiles. grid contains their shared coarse vertices.
        // i is the interval index. The shelf uses only shared, monotone profile rows.
        void LowerFace(Station a,Station b,Sample[,] grid,int i)
        {
            V f=Unit(V.Cross(b.Edge-a.Edge,Y),Z); // Outward unit normal.
            float q=(a.Along+b.Along)*.5f; // Coastal chainage, m.
            float cold=(a.Cold+b.Cold)*.5f; // Geology weight.
            float gate=(a.Gate+b.Gate)*.5f; // Harbour wall weight.
            bool island=a.Island; // Original island surface flag.
            bool fine=!island && cold>.12f && Min(a.Wall,b.Wall)>.08f
                      && Max(a.Back,b.Back)<.76f; // Modelled shaft flag.
            int bottom=fine?4:9; // End of the coarse lower wall.

            for(int j=0;j<bottom;j++) // j is a coarse shelf or wall interval.
            {
                V l=grid[i,j].Point,r=grid[i+1,j].Point; // Lower edge, m.
                V u=grid[i,j+1].Point,v=grid[i+1,j+1].Point; // Upper edge, m.
                V p=(l+r+u+v)*.25f; // Surface centre, m.
                string mat=island?IslandMaterial(a,b,j):Mineral(a,b,p,j>=5 && j<8); // Surface key.

                if(!island)
                {
                    float shell=.5f+.3f*Sin(q*.17f)+.2f*Field(q/3.1f,229); // Shell concentration.
                    if(j<2)mat=Tide;
                    else if(j==2)mat=shell>.42f?Salt:Tide;
                    else if(j==3)mat=shell>.73f?Salt:cold>.46f?Rock:mat;
                    if(j>=4 && Max(a.Wall,b.Wall)<.2f)mat=p.Y<.8f?Tide:Ash;
                }

                if(j==0)
                {
                    Q(Tide,l,r,v,u,f);
                }
                else if(island)
                {
                    if(j==1)Q(Tide,l,r,v,u,Y);
                    else
                    {
                        CliffTriangle(mat,l,r,v,f,a.Along);
                        CliffTriangle(mat,l,v,u,f,a.Along);
                    }
                }
                else
                {
                    ShoreTriangle(mat,l,r,v,q,false);
                    ShoreTriangle(mat,l,v,u,q,false);
                }
            }

            if(!fine)return;

            float width=V.Distance(a.Edge,b.Edge); // Coarse shoreline interval, m.
            int columns=MaxI(1,(int)Ceiling(width/1.2f)); // Number of natural shafts.
            if(width>=1.24f && width<=2.4f)columns=2;
            int[] parts=new int[columns+1]; // Cumulative facet boundary indices.

            for(int m=0;m<columns;m++) // m is a shaft index.
            {
                int id=a.Seed*7+m; // Fracture seed.
                bool three=H(id,231)<.38f+.37f*gate; // Three-facet shaft flag.
                parts[m+1]=parts[m]+(three?3:2);
            }

            int total=parts[columns],middle=total/2; // Total facets and central fan index.
            V[,] face=Flutes(a,b,grid,i,columns,parts); // Checked shaft surface, m.
            V lowLeft=grid[i,4].Point,lowRight=grid[i+1,4].Point; // Unsplit shelf edge, m.
            V highLeft=grid[i,9].Point,highRight=grid[i+1,9].Point; // Unsplit upper-rock edge, m.
            string foot=Mineral(a,b,(lowLeft+lowRight)*.5f,true); // Shelf material.
            string top=Mineral(a,b,(highLeft+highRight)*.5f,false); // Contact material.

            ShoreTriangle(foot,lowLeft,lowRight,face[0,middle],q,false);
            ShoreTriangle(top,face[3,middle],highRight,highLeft,q,false);

            for(int m=0;m<columns;m++) // m is a column index.
            {
                int id=a.Seed*7+m; // Column variation index.
                float chain=q+width*((m+.5f)/columns-.5f); // Local chainage, m.
                float colony=.50f*Field(chain/6.7f,233)+.34f*Sin(chain*.21f)+.16f*R(id,234); // Colony grouping.
                float damp=.53f*Field(chain/4.8f,235)+.30f*Sin(chain*.153f)+.17f*R(id,236); // Ledge moisture.
                bool missing=Field(chain/3.7f,205)+.24f*R(id,206)>.52f; // Broken upper section flag.

                for(int k=parts[m];k<parts[m+1];k++) // k is a shaft facet.
                {
                    V low=k<middle?lowLeft:lowRight; // Shelf fan anchor, m.
                    V high=k<middle?highLeft:highRight; // Contact fan anchor, m.
                    V upperCentre=(face[3,k]+face[3,k+1]+high)/3; // Contact triangle centre, m.
                    string cap=Mineral(a,b,upperCentre,false); // Exposed cap material.
                    if(gate>.38f && damp>.19f)cap=Moss;
                    if(gate>.56f && missing && damp>.32f)cap=Grass;
                    if(colony>.55f && damp<.19f)cap=Birds;

                    ShoreTriangle(foot,low,face[0,k+1],face[0,k],chain,false);
                    ShoreTriangle(cap,face[3,k],face[3,k+1],high,chain,false);

                    for(int j=0;j<3;j++) // j selects the lower shaft, cross joint or upper shaft.
                    {
                        V l=face[j,k],r=face[j,k+1]; // Lower facet edge, m.
                        V u=face[j+1,k],v=face[j+1,k+1]; // Upper facet edge, m.
                        V p=(l+r+u+v)*.25f; // Facet centre, m.
                        string mat=Mineral(a,b,p,true); // Shaft mineral key.
                        bool groove=k==parts[m] && H(id,238)>.51f; // Recessed joint facet.

                        if(j==1)
                        {
                            mat=cold>.53f?Ash:Mineral(a,b,p,false);
                            if(gate>.3f && damp>.15f)mat=Moss;
                            if(gate>.58f && damp>.47f)mat=Grass;
                            if(colony>.62f)mat=Birds;
                        }
                        else
                        {
                            if(groove && mat==Rock)mat=Joint;
                            if(j==2 && missing && H(id,239)>.47f)mat=Ash;
                            if(j==2 && colony>.50f)mat=Birds;
                            if(j==0 && colony>.67f && gate>.36f)mat=Birds;
                        }

                        ShoreTriangle(mat,l,r,v,chain,j!=1);
                        ShoreTriangle(mat,l,v,u,chain,j!=1);
                    }
                }
            }
        }

        // line is an ordered shore profile list.
        void Coast(List<Station> line)
        {
            int count=line.Count; // Station count including terminal profile.
            bool island=line[0].Island; // Island flag.
            bool inner=line[0].Return; // Harbour return flag.
            bool ring=island || inner; // Closed perimeter flag.
            int rows=island?IslandRows:inner?4:MaxI(5,MainRows-detail); // Inland interval count.
            int last=FaceRows+rows; // Last surface row index.
            var grid=new Sample[count,last+1]; // Shared terrain samples.

            for(int i=0;i<count;i++) // i is a station index.
            {
                Station s=line[i]; // Current cross-shore profile.
                for(int j=0;j<=last;j++) // j is the profile sample index.
                {
                    V p=j<=FaceRows?FacePoint(s,j):
                        InlandPoint(s,(float)(j-FaceRows)/rows); // Surface position, m.
                    grid[i,j]=new Sample{Point=p,Normal=Y,Sod=-1,Island=island};
                }
            }

            for(int i=0;i<count;i++) // i is a shading station.
            for(int j=8;j<=last;j++) // j is a shading row.
            {
                Sample sample=grid[i,j]; // Surface sample.
                sample.Normal=ring && j==last?Y:TerrainNormal(grid,i,j,ring);
                sample.Sod=Vegetation(line[i],sample.Point,sample.Normal,j);
                if(ring && j==last)sample.Sod=.45f;
                grid[i,j]=sample;
            }

            for(int i=0;i<count-1;i++) // i is a shoreline interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                LowerFace(a,b,grid,i);

                for(int j=9;j<last;j++) // j is a rough-rock or upland interval.
                {
                    Sample l=grid[i,j],r=grid[i+1,j]; // Seaward samples.
                    Sample u=grid[i,j+1],v=grid[i+1,j+1]; // Inland samples.
                    V p=(l.Point+r.Point+u.Point+v.Point)*.25f; // Patch centre, m.
                    string stone=Mineral(a,b,p,false); // Exposed rock material.

                    if(island)
                    {
                        stone=IslandMaterial(a,b,j);
                        if(j>=FaceRows)
                        {
                            float mineral=Sin(p.X*.041f+p.Z*.032f)+.57f*Cos(p.Z*.073f); // Mineral grouping.
                            stone=mineral>.91f?Rust:Brown;
                        }
                    }

                    string Pick(Sample x,Sample y,Sample z) // Triangle samples with positions in m.
                    {
                        if(island)return stone;
                        V centre=(x.Point+y.Point+z.Point)/3; // Triangle centre, m.
                        return Mineral(a,b,centre,false);
                    }

                    if(ring && j==last-1)
                    {
                        Ground(Pick(l,r,u),l,r,u);
                        continue;
                    }
                    if(((i+j)&1)==0)
                    {
                        Ground(Pick(l,r,v),l,r,v);
                        Ground(Pick(l,v,u),l,v,u);
                    }
                    else
                    {
                        Ground(Pick(l,r,u),l,r,u);
                        Ground(Pick(r,v,u),r,v,u);
                    }
                }

                if(!ring)
                {
                    V l=grid[i,last].Point,r=grid[i+1,last].Point; // Inland lip, m.
                    V f=Unit(V.Cross(Y,r-l),a.Near-a.Edge); // Inland-facing normal.
                    Q(Ash,l,r,Flat(r)+Y*Bed,Flat(l)+Y*Bed,f);
                }
                else if(inner)
                {
                    V l=grid[i,0].Point,r=grid[i+1,0].Point; // Buried perimeter edge, m.
                    Tri(Rock,a.Far+Y*Bed,r,l,-Y);
                }
            }

            if(!ring)
            {
                for(int end=0;end<2;end++) // end selects an off-chart terminal cut.
                {
                    int i=end==0?0:count-1; // Terminal profile index.
                    V across=Unit(line[i].Near-line[i].Edge,X); // Inland direction.
                    V f=V.Cross(across,Y)*(end==0?-1:1); // Outward cut normal.
                    for(int j=1;j<last;j++) // j is a terminal surface interval.
                    {
                        V a=grid[i,j].Point,b=grid[i,j+1].Point; // Upper cut edge, m.
                        V c=Flat(b)+Y*Bed,d=Flat(a)+Y*Bed; // Submerged cut edge, m.
                        Q(j<4?Tide:Ash,a,b,c,d,f);
                    }
                }
            }
        }

        // p is a rock centre, m. a,b are horizontal unit axes.
        // w,d,h are half-width, half-depth and height, m. seed is a variation index.
        void Boulder(V p,V a,V b,float w,float d,float h,int seed,string material)
        {
            const int count=5; // Number of rock sides.
            V[] lower=new V[count],upper=new V[count]; // Rock corners, m.
            float phase=Turn*H(seed,103); // Rock rotation, radians.
            V cap=p+Y*(h*.91f); // Upper centre, m.
            V bottom=p-Y*(h*.65f); // Lower centre, m.

            for(int i=0;i<count;i++) // i is a plan corner.
            {
                float angle=phase+Turn*i/count+.13f*R(seed,i); // Corner bearing, radians.
                V arm=(a*(Cos(angle)*w)+b*(Sin(angle)*d))*(.82f+.18f*H(seed,i+17)); // Offset, m.
                lower[i]=bottom+arm;
                upper[i]=p+arm*(.59f+.29f*H(seed,i+25))+Y*h*(.52f+.35f*H(seed,i+31));
            }
            for(int i=0;i<count;i++) // i is a rock side.
            {
                int k=(i+1)%count; // Next corner index.
                V f=Flat((lower[i]+lower[k])*.5f-p); // Outward horizontal direction.
                Q(material,lower[i],lower[k],upper[k],upper[i],f);
                Tri(material,cap,upper[i],upper[k],Y);
                Tri(material,bottom,lower[k],lower[i],-Y);
            }
        }

        // p is the buried base centre, m. t,f are horizontal shore axes.
        // radius and height are dimensions, m. seed selects the broken section.
        // Each stub is a closed convex-sided solid, independent of the shelf mesh.
        void Stub(V p,V t,V f,float radius,float height,int seed)
        {
            int count=H(seed,250)>.31f?6:5; // Polygon side count.
            float phase=Turn*H(seed,251); // Section rotation, radians.
            float tilt=.09f+.11f*H(seed,252); // Cap slope, m/m.
            V[] low=new V[count],high=new V[count]; // Stub boundary rings, m.
            V top=p+Y*height; // Cap centre, m.
            string side=height>1.7f?Rock:Tide; // Exposed shaft material.
            string cap=H(seed,255)>.74f?Salt:Ash; // Broken cap material.

            for(int i=0;i<count;i++) // i is a section corner.
            {
                float a=phase+Turn*i/count+.075f*R(seed,i+257); // Corner bearing, radians.
                V arm=(t*Cos(a)+f*(.9f*Sin(a)))*radius; // Base offset, m.
                low[i]=p+arm;
                high[i]=top+arm*.94f+Y*(tilt*V.Dot(arm,t));
            }
            for(int i=0;i<count;i++) // i is a stub side.
            {
                int k=(i+1)%count; // Wrapped corner index.
                V outward=Flat((low[i]+low[k])*.5f-p); // Outward face direction.
                Q(side,low[i],low[k],high[k],high[i],outward);
                Tri(cap,top,high[i],high[k],Y);
                Tri(Tide,p,low[k],low[i],-Y);
            }
        }

        // line is a mainland profile list. Broken stubs rise through the continuous shelf.
        void Stubs(List<Station> line)
        {
            for(int i=0;i<line.Count-1;i++) // i is a shore interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                if(a.Cold<.52f || a.Wall<.78f)continue;
                int seed=142000+a.Seed; // Stub variation index.
                float field=Field(a.Along/7.4f,270); // Grouping of broken columns.
                float chance=(.22f+.19f*a.Gate+.14f*field)/(1+.27f*detail); // Cluster probability.
                if(H(seed,271)>chance)continue;

                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore axes.
                int count=field>.29f?2:1; // Number of stubs in the interval.
                for(int k=0;k<count;k++) // k is a broken stub.
                {
                    int id=seed*3+k; // Stub seed.
                    float q=(k+.24f+.52f*H(id,272))/count; // Alongshore fraction.
                    float d=2.95f+2.8f*H(id,273); // Shore setback, m.
                    V p=V.Lerp(a.At(d),b.At(d),q); // Buried base position, m.
                    float radius=.33f+.25f*H(id,274); // Polygon circumradius, m.
                    float height=1.93f+.77f*H(id,275)+.89f*Max(0,field); // Exposed top elevation, m.
                    Stub(p-Y*.24f,t,f,radius,height+.24f,id);
                }
            }
        }

        // line is a shore profile list. Stones remain within the chart margin.
        void Talus(List<Station> line)
        {
            for(int i=0;i<line.Count-1;i++) // i is a shore interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                int seed=82000+a.Seed; // Boulder variation index.
                float group=.5f+.5f*Sin(a.Along*.109f+.73f); // Rockfall grouping.
                float contact=a.Island?0:4*a.Cold*(1-a.Cold); // Mixed-rock weight.
                float chance=.12f+.32f*group+.17f*contact; // Rockfall probability.
                if(!a.Island)chance/=1+.18f*detail;
                if(H(seed,1)>chance)continue;
                V edge=V.Lerp(a.Edge,b.Edge,.18f+.64f*H(seed,2)); // Shore anchor, m.
                V en=ChartedWater.EN(edge); // Chart position, m.
                if(en.X<220 && Abs(en.Z-300)<27)continue;
                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore axes.
                float size=.46f+1.03f*H(seed,3); // Maximum footprint radius, m.
                float offset=.27f+.76f*H(seed,4); // Seaward offset, m.
                float height=.67f+1.43f*H(seed,5); // Boulder height, m.
                V p=edge+f*offset-Y*.23f; // Boulder centre, m.
                string stone=H(seed,6)>.76f?Salt:Tide; // Intertidal material.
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

        // a,b are angles in radians. Result is a periodic angular distance, radians.
        static float AngleGap(float a,float b)=>Abs(Atan2(Sin(a-b),Cos(a-b)));

        // s is a charted needle. seed is its deterministic variation index.
        // Nested radial sections keep the crown continuously supported.
        void Needle(ChartedWater.Stack s,int seed)
        {
            V[] rim=Rim(s); // Charted waterline, m.
            int n=rim.Length; // Perimeter sample count.
            const int last=15; // Highest irregular perimeter ring.
            var rings=new V[last+1,n]; // Continuous stack surface, m.
            int peak=(int)(H(seed,1)*n); // Highest summit sample index.
            int companion=(peak+(int)(n*(.29f+.12f*H(seed,2))))%n; // Second summit sample index.
            float bearing=Turn*peak/n; // Main ridge bearing, radians.
            float other=Turn*companion/n; // Companion ridge bearing, radians.
            float phase=Turn*H(seed,3); // Erosion phase, radians.
            float radius=s.Radius; // Charted radius, m.
            float tall=s.Tall; // Charted summit elevation, m.

            float[] levels={
                0,0,.027f,.071f,.143f,.229f,.264f,.364f,
                .457f,.492f,.598f,.683f,.726f,.827f,.905f,1
            }; // Vertical section fractions.

            float[] widths={
                1,1,.967f,.903f,.86f,.829f,.765f,.72f,
                .673f,.61f,.558f,.511f,.449f,.383f,.31f,.225f
            }; // Mean radial section fractions.

            for(int i=0;i<n;i++) // i is a fixed radial bearing index.
            {
                float angle=Turn*i/n; // Section bearing, radians.
                V f=Rad(angle); // Radial unit vector.
                float great=Exp(-Pow(AngleGap(angle,bearing)/.68f,2)); // Main summit weight.
                float second=Exp(-Pow(AngleGap(angle,other)/.48f,2)); // Secondary summit weight.
                float crown=.69f+.29f*great+.195f*second
                           +.028f*Sin(angle*7+phase)+.012f*R(seed,i+44); // Local summit fraction.
                crown=Min(.985f,crown);
                if(i==peak)crown=1;
                if(i==companion)crown=.915f;

                float rib=.057f*Sin(5*angle+phase)+.042f*Cos(9*angle+phase*.7f)
                         +.026f*Sin(17*angle-phase)+.012f*R(seed,i+110); // Persistent radial ribs.
                float lean=.092f*Cos(angle-bearing); // Asymmetric crown support, fraction.
                float previous=radius; // Previous section radius, m.

                rings[0,i]=rim[i]+Y*Bed;
                rings[1,i]=rim[i];

                for(int j=2;j<=last;j++) // j is a vertical ring.
                {
                    float t=levels[j]; // Nominal height fraction.
                    float breakage=.013f*Sin(angle*11+j*.74f+phase)
                                  +.009f*R(seed+i*31,j+127); // Local erosion fraction.
                    float exposed=Ease(.015f,.24f,t); // Developed buttress fraction.
                    float r=radius*(widths[j]+exposed*(rib*(1-.56f*t)+lean*t+breakage)); // Proposed radius, m.
                    r=Max(.075f*radius,Min(previous-.009f*radius,r));
                    previous=r;

                    float vary=.012f*Sin(4*angle+j*.73f)+.007f*R(seed+i*13,j+207); // Ring height perturbation.
                    float h=tall*(t+vary*Sin(PI*t))*Mix(1,crown,Ease(.14f,.95f,t)); // Local height, m.
                    if(j==2)h=Min(h,1.45f);
                    if(j==last)h=tall*crown;
                    rings[j,i]=s.Point+f*r+Y*h;
                }
            }

            for(int i=0;i<n;i++) // i is a perimeter interval.
            {
                int k=(i+1)%n; // Wrapped neighbour index.
                float angle=Turn*(i+.5f)/n; // Sector bearing, radians.
                V f=Rad(angle); // Radial outward direction.
                float group=.48f+.28f*Sin(angle*5+phase)+.16f*Cos(angle*13-phase)
                           +.08f*R(seed,i+290); // Mineral and colony grouping.

                for(int j=0;j<last;j++) // j is a vertical face interval.
                {
                    V a=rings[j,i],b=rings[j,k]; // Lower edge, m.
                    V c=rings[j+1,k],d=rings[j+1,i]; // Upper edge, m.
                    bool ledge=j==5 || j==8 || j==11 || j==14; // Eroded ledge flag.
                    bool stain=(j==4 || j==7 || j==10 || j>=13) &&
                               group+.12f*Sin(j*1.7f+angle*3)>.61f; // Occupied rock flag.
                    string mat=j<2?Tide:j==2 && group>.61f?Salt:
                        stain?Birds:ledge && group>.72f?Chalk:
                        group>.54f?Ash:Rock; // Exposed stack material.
                    float u=angle*radius; // Circumferential texture reference, m.
                    if(((i+j)&1)==0)
                    {
                        CliffTriangle(mat,a,b,c,f,u);
                        CliffTriangle(mat,a,c,d,f,u);
                    }
                    else
                    {
                        CliffTriangle(mat,a,b,d,f,u);
                        CliffTriangle(mat,b,c,d,f,u+V.Distance(a,b));
                    }
                }
            }

            V saddle=s.Point+Y*(tall*.763f); // Central summit saddle, m.
            V foot=s.Point+Y*Bed; // Submerged base centre, m.
            for(int i=0;i<n;i++) // i is a summit and bottom sector.
            {
                int k=(i+1)%n; // Wrapped neighbour index.
                float a=Turn*i/n; // Sector bearing, radians.
                string mat=Sin(5*a+phase)+.42f*Cos(11*a)>.39f?Birds:Ash; // Crown material.
                Tri(mat,saddle,rings[last,i],rings[last,k],Y);
                Tri(Tide,foot,rings[0,k],rings[0,i],-Y);
            }
        }

        // p is a pile axis at sea level, m. r is its radius, m.
        // tall is its projection above the supporting timbers, m.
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

        // The original outline and finished deck are the controlling quay dimensions.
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
                for(int i=0;i<18;i++) // i is a longitudinal pile index.
                {
                    float e=130.65f+i*(82.4f/17); // Pile easting, m.
                    V p=P(e,n); // Pile axis, m.
                    TimberPile(p,.25f+.038f*H(i,side+55),i%2==0?1.1f+.5f*H(i,side+57):0);
                    if(i<17 && (i&1)==0)
                    {
                        V q=P(e+82.4f/17,n); // Adjacent pile axis, m.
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

            for(int i=0;i<8;i++) // i is an east-face pile index.
            {
                float n=283.65f+i*32.7f/7; // Pile northing, m.
                V p=P(213.02f,n); // Pile axis, m.
                TimberPile(p,.31f);
                Box(Wood,p+X*.36f-Y*.075f,.22f,2.15f,.47f);
                Box(Steel,p+X*.478f+Y*.32f,.028f,.105f,.31f);
                Box(Steel,p+X*.36f+Y*1.013f,.26f,.067f,.51f);
                if(i<7)
                {
                    V q=P(213.02f,n+32.7f/7); // Adjacent pile axis, m.
                    Beam(Pile,p-Y*1.2f,q+Y*.14f,.19f,.2f);
                }
            }
            Box(Pile,P(213.11f,300)+Y*.255f,.47f,.32f,33.6f);

            for(int row=0;row<2;row++) // row is an interior bearing line.
            for(int i=0;i<4;i++) // i is an interior pile index.
                TimberPile(P(149+i*16.5f,291+row*18),.25f);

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

        // o is the opening centre, m. u,f are tangent and outward unit axes.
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

        // p is the door foot, m. u,f are tangent and outward unit axes.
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

        // p is the mounting point, m. f is the outward unit vector.
        void WallLamp(V p,V f)
        {
            V o=p+f*.56f; // Shade centre, m.
            Beam(Steel,p+Y*.15f,o+Y*.15f,.068f,.068f);
            Drum(Steel,o,.34f,.09f,.21f,10);
            Drum(Lamp,o-Y*.28f,.178f,.21f,.28f,10);
            Drum(Steel,o-Y*.318f,.185f,.185f,.038f,8);
        }

        // o is the building floor centre, m. axis is the unit ridge direction.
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
            float edgeHeight=wall-over*pitch; // Eave elevation above floor, m.
            float ridge=wall+rise; // Ridge elevation above floor, m.
            string siding=house?White:seed==600?Old:Red; // Principal siding key.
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
                    string mat=house?White:H(seed+j*70,i+171)>.64f?Old:siding; // Paint condition.
                    float k=Scale(mat); // Siding tile width, m.
                    Sheet(mat,centre+axis*a,centre+axis*b,centre+axis*b+Y*wall,
                          centre+axis*a+Y*wall,f,phase+a/k,phase+b/k,0,wall/k);
                }

                Solid(house?Ash:Pile,centre+Y*.18f+f*.035f,axis*z,Y*.18f,f*.055f);
                Solid(trim,centre+Y*(wall-.09f)+f*.055f,axis*z,Y*.088f,f*.068f);

                int bays=house?3:length>18?4:3; // Number of window bays.
                int floors=house && wall>4.6f?2:1; // Occupied storey count.
                for(int floor=0;floor<floors;floor++) // floor is a storey index.
                for(int i=0;i<bays;i++) // i is a window bay.
                {
                    float at=length*((i+.5f)/bays-.5f); // Ridge coordinate, m.
                    float h=house?1.55f+floor*2.47f:wall*.54f; // Window centre height, m.
                    bool entrance=f.X>.5f && i==1 && floor==0; // Main entrance flag.
                    if(entrance)
                    {
                        Door(centre+axis*at,axis,f,house?1.04f:2.75f,house?2.15f:3.1f,!house);
                        if(!house)WallLamp(centre+axis*(at+1.75f)+Y*3.48f,f);
                    }
                    else
                    {
                        bool lit=H(seed+floor*47,i+j*20)>(house?.82f:.71f); // Lit window flag.
                        Window(centre+axis*at+Y*h,axis,f,house?1.02f:1.38f,
                               house?1.27f:1.5f,lit);
                    }
                }

                V low=o+f*roofWidth+Y*edgeHeight; // Eave centre, m.
                V high=o+Y*ridge; // Ridge centre, m.
                V normal=Unit(Y+f*pitch,Y); // Outward roof normal.
                V slope=(high-low)*.5f; // Roof half-slope vector, m.
                V middle=(low+high)*.5f; // Roof panel centre, m.
                int sheets=house?1:MaxI(4,(int)Ceiling(length/2.3f)); // Roofing sheet groups.

                for(int i=0;i<sheets;i++) // i is a roofing group.
                {
                    float at=-roofLength+(i+.5f)*2*roofLength/sheets; // Ridge coordinate, m.
                    float half=roofLength/sheets; // Sheet half-width, m.
                    string mat=!house && H(seed+j*51,i+201)>.73f?Old:roofing; // Sheet condition.
                    Solid(mat,middle+axis*at-normal*.052f,axis*half,slope,normal*.057f);
                    if(!house && i>0)
                    {
                        V shift=axis*(at-half)+normal*.024f; // Sheet lap offset, m.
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
                        float at=length*(H(seed+j*101,i+251)-.5f)*.87f; // Repair coordinate, m.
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
                V left=centre-u*x+Y*wall,right=centre+u*x+Y*wall; // Wall top corners, m.
                V apex=centre+Y*ridge; // Gable apex, m.
                float k=Scale(siding); // Siding tile size, m.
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

        // A low service building leaves the lighthouse visible between the sheds.
        void Store()
        {
            V p=P(161.1f,297.55f)+Y*Deck; // Service building floor centre, m.
            float half=3.05f,depth=4.8f; // Half-width and half-depth, m.
            V front=p+X*depth,back=p-X*depth; // East and west wall feet, m.
            V top=front+Y*3.38f,high=back+Y*4.45f; // Roof edge centres, m.
            Sheet(Old,front-Z*half,front+Z*half,top+Z*half,top-Z*half,X,
                  0,2*half/Scale(Old),0,3.38f/Scale(Old));
            for(int i=0;i<2;i++) // i is a side wall.
            {
                float sign=i==0?-1:1; // Side sign.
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
        // roof is the painted roof key. seed is a house variation index.
        void House(float e,float n,float length,float width,float wall,float rise,
                   string roof,int seed)
        {
            V p=P(e,n); // House plan centre, m.
            float grade=HarbourGrade(p); // Undisturbed centre elevation, m.
            float level=grade+.39f; // Finished floor elevation, m.
            for(int i=0;i<4;i++) // i is a foundation corner.
            {
                V corner=p+X*((i&1)==0?-width*.5f:width*.5f)
                          +Z*((i&2)==0?-length*.5f:length*.5f); // Footprint corner, m.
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
            string mat=H(seed,1)>.55f?Gear:Wood; // Crate body material.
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

        // p is a mast foot, m. f is its arm direction.
        void YardLight(V p,V f)
        {
            Drum(Steel,p,.135f,.083f,5.85f,10);
            Drum(Pile,p,.23f,.19f,.32f,10);
            V arm=p+Y*5.67f+f*1.08f; // Lantern suspension, m.
            Beam(Steel,p+Y*5.67f,arm,.105f,.105f);
            Beam(Steel,p+Y*4.98f,arm-f*.21f,.062f,.062f);
            Drum(Steel,arm-Y*.23f,.41f,.13f,.23f,12);
            Drum(Lamp,arm-Y*.49f,.29f,.33f,.26f,12);
        }

        // p is a buoy foot, m. seed selects its scale.
        void Float(V p,int seed)
        {
            float radius=.23f+.075f*H(seed,7); // Maximum float radius, m.
            Drum(Orange,p,.42f*radius,radius,.24f,10);
            Drum(Orange,p+Y*.24f,radius,radius*.94f,.19f,10);
            Drum(White,p+Y*.43f,radius*.94f,radius*.81f,.1f,10);
            Drum(Orange,p+Y*.53f,radius*.81f,radius*.27f,.18f,10);
            Drum(Steel,p+Y*.71f,.041f,.041f,.093f,7);
        }

        // Working quay, original shed footprints, equipment and three shore houses.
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
                for(int j=0;j<2;j++) // j is a turn of rope.
                    Ring(Rope,p,X,Z,.27f+j*.091f,.044f,12,4);
            }
            for(int i=0;i<6;i++) // i is a stored float.
                Float(P(195.3f+(i%3)*.69f,310.5f+(i/3)*.73f)+Y*Deck,970+i);
        }

        // Lighthouse with its original position, elevation and gallery dimensions.
        void Lighthouse()
        {
            V p=P(LightE,LightN); // Tower axis at sea level, m.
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
                V f=Rad(PI*.5f+(i%2==0?.18f:-.32f)); // Window outward direction.
                V t=V.Cross(Y,f); // Window horizontal axis.
                float radius=3.56f-(h-1.13f)*1.39f/16.28f; // Tower radius, m.
                V q=basePoint+Y*h+f*(radius+.064f); // Opening centre, m.
                Solid(Steel,q,t*.32f,Y*.68f,f*.091f);
                Solid(Pane,q+f*.1f,t*.235f,Y*.575f,f*.025f);
                Solid(White,q-Y*.72f+f*.09f,t*.4f,Y*.065f,f*.155f);
            }
            Door(basePoint+X*3.62f,Z,X,1.31f,2.42f,false);

            for(int i=0;i<17;i++) // i is a foundation boulder.
            {
                V f=Rad(Turn*i/17); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=p+f*(5.4f+2.8f*H(i,101))+Y*(Plinth-2.19f+.48f*R(i,102)); // Boulder centre, m.
                Boulder(q,t,f,1.47f+.64f*H(i,103),1.57f,1.87f,49000+i,Ash);
            }
        }

        // Build whole connected surfaces before adjusting distant sampling.
        void Build()
        {
            List<Station> line=Stations(CoastPath(),false,71); // Mainland stations.
            Coast(line);
            Talus(line);
            Stubs(line);
            Coast(Returns(0));
            Coast(Returns(1));

            V[] shore=NeedleSound.Map.Land[2]; // Charted island shoreline, m.
            V[] loop=new V[shore.Length+1]; // Island shoreline ordered with land on the right, m.
            for(int i=0;i<loop.Length;i++) // i is an island vertex.
                loop[i]=shore[(shore.Length-i)%shore.Length];
            List<Station> island=Stations(loop,true,8071); // Island stations.
            Coast(island);
            Talus(island);

            ChartedWater.Stack[] stacks=NeedleSound.Map.Stacks; // All charted needles.
            for(int i=0;i<stacks.Length;i++) // i is a charted needle index.
                Needle(stacks[i],310000+i*1000);

            Lighthouse();
            Works();
        }

        public NeedleArt()
        {
            Build();
            while(triangles>Limit)
            {
                detail++;
                spacing*=1.16f;
                Pieces.Clear();
                open.Clear();
                triangles=0;
                Build();
            }
            open.Clear();
        }

        // Periodic physically based textures. Colour is sRGB. Normal and Mask are linear.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent-space normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, smoothness, bytes.

            // x is a normalised channel. Result is an eight-bit channel.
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

            // x is a periodic phase. Result is distance to a boundary, cycles.
            static float Seam(float x)=>Abs(Frac(x+.5f)-.5f);

            // r,g,b are sRGB byte values. Result is normalised sRGB.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // Shared periodic fields reduce the cost of generating the material set.
            static class Fields
            {
                internal static readonly float[] Broad=new float[Size*Size]; // Broad noise, fraction.
                internal static readonly float[] Mid=new float[Size*Size]; // Medium noise, fraction.
                internal static readonly float[] Fine=new float[Size*Size]; // Fine noise, fraction.
                internal static readonly float[] Grit=new float[Size*Size]; // Grain, fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Runoff, fraction.
                internal static readonly float[] Vein=new float[Size*Size]; // Mineral field, fraction.
                internal static readonly float[] Warp=new float[Size*Size]; // Distortion, fraction.

                static Fields()
                {
                    for(int j=0;j<Size;j++) // j is the texture row, pixels.
                    for(int i=0;i<Size;i++) // i is the texture column, pixels.
                    {
                        int q=j*Size+i; // Pixel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float w=Noise(u,v,7,9),z=Noise(u+.31f,v+.12f,11,8); // Distortion fractions.
                        float a=u+.087f*(w-.5f),b=v+.092f*(z-.5f); // Warped coordinates, repeats.
                        Broad[q]=Noise(a,b,5,4);
                        Mid[q]=Noise(a+.014f*z,b+.019f*w,19,23);
                        Fine[q]=Noise(u+.012f*w,v+.011f*z,113,127);
                        Grit[q]=H(i+910,j+477);
                        Rain[q]=.54f*Noise(u+.009f*w,v,71,5)+.46f*Noise(u+.002f*z,v,197,13);
                        Vein[q]=Noise(a+.054f*Broad[q],b+.044f*Mid[q],13,17);
                        Warp[q]=.62f*w+.38f*z;
                    }
                }
            }

            // surface is a registered non-emissive material key.
            public Maps(string surface)
            {
                bool known=false; // Registered material flag.
                foreach(string name in Surfaces) // name is a material key.
                    if(name==surface)known=true;
                if(!known)throw new ArgumentException("Unknown Needle Sound material.",nameof(surface));

                const int n=Size; // Physical texture resolution, pixels.
                float[] relief=new float[n*n]; // Surface displacement, m.
                float scale=Scale(surface); // Tile width, m.

                for(int j=0;j<n;j++) // j is the texture row, pixels.
                for(int i=0;i<n;i++) // i is the texture column, pixels.
                {
                    int q=j*n+i,k=q*4; // Pixel and byte indices.
                    float u=(i+.5f)/n,v=(j+.5f)/n; // Texel centre, repeats.
                    float broad=Fields.Broad[q],mid=Fields.Mid[q]; // Large and medium variation.
                    float fine=Fields.Fine[q],grit=Fields.Grit[q]; // Fine variation and grain.
                    float rain=Fields.Rain[q],vein=Fields.Vein[q]; // Runoff and mineral fields.
                    float bend=Fields.Warp[q]; // Large distortion field.
                    float grain=.33f*broad+.27f*mid+.24f*fine+.16f*grit; // Composite grain.
                    float metallic=0,ao=1,smooth=.28f; // Physical mask channels, fractions.
                    float height=0; // Surface displacement, m.
                    V colour=V.Zero; // Albedo, normalised sRGB.

                    switch(surface)
                    {
                        case Rock:
                        case Joint:
                        case Ash:
                        case Brown:
                        case Rust:
                        case Breccia:
                        case Ochre:
                        case Tide:
                        case Salt:
                        case Birds:
                        case Moss:
                        {
                            bool warm=surface==Brown || surface==Rust || surface==Ochre; // Warm geology flag.
                            bool rough=warm || surface==Ash || surface==Breccia; // Broken upper-rock flag.
                            float warp=.033f*(bend-.5f)+.017f*(mid-.5f)+.006f*(fine-.5f); // Distortion, repeats.
                            float flute=Noise(u+warp,v,91,13); // Vertical grooves, fraction.
                            float chip=Noise(u+.028f*vein,v+warp,47,61); // Fracture chips, fraction.
                            float bed=Noise(u+.014f*bend,v+warp,11,97); // Transverse bedding, fraction.
                            float flake=Noise(u+.013f*mid,v+.011f*vein,172,163); // Fine chips, fraction.
                            float angle=rough?3*u:0; // Inclined fracture phase, cycles.
                            float fault=Seam(7*v+angle+.51f*vein+.16f*mid+.051f*fine); // Bed joint distance, cycles.
                            float fissure=Seam(11*u+(rough?4*v:0)+.59f*bend+.25f*vein+.058f*fine); // Split distance, cycles.
                            float crack=(1-Ease(.005f,.036f,fault))*Ease(.34f,.66f,mid); // Broken bed coverage.
                            float split=(1-Ease(.004f,.034f,fissure))*Ease(.43f,.71f,vein); // Fine split coverage.
                            float pits=Ease(.64f,.9f,chip*.53f+flake*.27f+fine*.2f); // Vesicle coverage.
                            float wash=Ease(.43f,.77f,rain+.18f*(bend-.5f)); // Damp runoff.
                            float quartz=(1-Ease(.007f,.028f,Seam(4*u+3*v+.92f*vein+.16f*mid)))
                                         *Ease(.59f,.82f,mid); // Mineral threads.
                            float oxide=Ease(.57f,.82f,.42f*vein+.35f*rain+.23f*chip); // Iron leaching.
                            float lichen=Ease(.65f,.84f,.46f*broad+.29f*mid+.16f*fine+.09f*grit); // Lichen coverage.
                            float value=.58f+.18f*broad+.14f*mid+.115f*flute+.12f*bed+
                                        .12f*flake+.09f*grit-.15f*wash-.34f*crack-.29f*split-.14f*pits; // Brightness multiplier.
                            V dark=RGB(40,44,49),light=RGB(65,68,71); // Basalt albedo endpoints.
                            if(surface==Ash)
                            {
                                dark=RGB(54,51,47);
                                light=RGB(93,86,73);
                            }
                            if(surface==Brown)
                            {
                                dark=RGB(79,59,44);
                                light=RGB(145,111,76);
                            }
                            if(surface==Rust)
                            {
                                dark=RGB(68,44,35);
                                light=RGB(132,78,50);
                            }
                            if(surface==Breccia)
                            {
                                dark=RGB(52,49,46);
                                light=RGB(90,80,68);
                            }
                            if(surface==Ochre)
                            {
                                dark=RGB(66,55,44);
                                light=RGB(119,94,70);
                            }

                            float mineral=rough?.56f*vein+.44f*broad:.36f*vein+.32f; // Mineral blend.
                            colour=V.Lerp(dark,light,mineral)*value;
                            colour+=RGB(35,33,28)*quartz;
                            colour=V.Lerp(colour,warm?RGB(150,85,46):RGB(100,75,49),
                                          oxide*(warm?.49f:.17f));
                            if(rough)
                            {
                                colour=V.Lerp(colour,RGB(139,119,54)*(.8f+.35f*grain),lichen*.47f);
                                colour*=.85f+.29f*chip;
                            }
                            if(surface==Joint)
                            {
                                colour*=.68f;
                                ao*=.71f;
                            }

                            height=.034f*(broad-.5f)+.026f*(vein-.5f)+.019f*(flute-.5f)
                                  +.021f*(chip-.5f)+.017f*(bed-.5f)+.012f*(flake-.5f)
                                  +.0052f*(fine-.5f)+.0028f*(grit-.5f)
                                  -.026f*crack-.023f*split-.014f*pits;
                            if(rough)height=height*1.44f+.033f*(mid-.5f);
                            ao*=1-.45f*crack-.37f*split-.22f*pits;
                            smooth=.14f+.12f*bed+.19f*wash;

                            if(surface==Moss)
                            {
                                float cushion=Noise(u+.033f*mid,v+.026f*bend,33,41); // Moss cushions.
                                float cover=Ease(.29f,.68f,.36f*broad+.29f*mid+.21f*cushion+.14f*fine); // Moss cover.
                                V green=V.Lerp(RGB(54,65,34),RGB(108,106,55),grain); // Moss albedo.
                                colour=V.Lerp(colour,green*(.81f+.31f*cushion),cover);
                                height+=cover*(.014f+.019f*cushion);
                                smooth=Mix(smooth,.19f,cover);
                            }

                            if(surface==Tide || surface==Salt)
                            {
                                float kelp=Ease(.49f,.75f,.49f*vein+.29f*rain+.22f*fine); // Algal film.
                                colour=V.Lerp(colour*.66f,RGB(45,49,30)*(.67f+.49f*grain),kelp*.8f);
                                smooth=.48f+.32f*rain-.1f*pits;
                                height*=.78f;
                                if(surface==Salt)
                                {
                                    float shell=Ease(.29f,.68f,.31f*mid+.28f*vein+.24f*fine+.17f*grit); // Shell coverage.
                                    colour=V.Lerp(colour,RGB(172,159,127)*(.74f+.4f*grain),shell*.91f);
                                    height+=.009f*shell+.003f*(grit-.5f);
                                    smooth=Mix(smooth,.23f,shell);
                                }
                            }

                            if(surface==Birds)
                            {
                                float flow=Noise(u+.008f*vein,v,157,7); // Narrow chalk trails.
                                float colony=Noise(u+.028f*bend,v+.019f*mid,17,13); // Colony distribution.
                                float flecks=Noise(u+.013f*vein,v+.01f*mid,93,108); // Local flecks.
                                float chalk=Ease(.53f,.73f,.46f*colony+.21f*rain+.18f*flow+.15f*grit); // Deposit density.
                                float centre=.77f+.11f*(vein-.5f); // Occupied ledge, repeats.
                                float concentrated=1-Ease(.03f,.22f,Abs(v-centre)); // Ledge concentration.
                                float drip=Ease(.59f,.79f,.68f*flow+.32f*rain); // Runoff streaks.
                                float speck=Ease(.64f,.84f,.53f*flecks+.28f*colony+.19f*grit); // Chalk flecks.
                                float stain=Sat(1.48f*chalk*(.27f+.88f*concentrated)+
                                                1.44f*speck*(.31f+concentrated)+
                                                .79f*drip*Ease(.16f,.69f,v)*(1-Ease(.83f,.96f,v))); // Total coverage.
                                colour=V.Lerp(colour,RGB(218,216,201)*(.86f+.2f*grain),stain);
                                height+=stain*.0046f;
                                smooth=Mix(smooth,.17f,stain);
                            }
                            break;
                        }

                        case Grass:
                        case Lip:
                        {
                            float moss=Noise(u+.05f*mid,v+.044f*broad,29,31); // Moss cushions.
                            float blades=Noise(u+.014f*vein,v,259,97); // Grass fibres.
                            float soil=Ease(.61f,.85f,.47f*vein+.31f*mid+.22f*grit); // Exposed peat.
                            float straw=Ease(.4f,.75f,.45f*broad+.31f*blades+.24f*fine); // Wind-burnt grass.
                            V green=surface==Lip?RGB(83,88,46):RGB(56,74,35); // Green turf albedo.
                            V dry=surface==Lip?RGB(138,121,69):RGB(112,116,56); // Dry turf albedo.
                            colour=V.Lerp(green,dry,straw*.88f);
                            colour=V.Lerp(colour,RGB(65,55,39),soil*.7f);
                            colour*=.73f+.26f*moss+.19f*blades+.15f*grit;
                            height=.045f*(moss-.5f)+.023f*(mid-.5f)+.013f*(blades-.5f)
                                  +.007f*(grit-.5f)-.015f*soil;
                            ao=.75f+.25f*moss;
                            smooth=.13f+.11f*rain;
                            break;
                        }

                        case Red:
                        case Old:
                        case Roof:
                        case Green:
                        case Tile:
                        {
                            bool shed=surface==Red || surface==Old; // Warehouse paint flag.
                            bool fadedSheet=surface==Old; // Advanced weathering flag.
                            bool residential=surface==Green || surface==Tile; // House roof flag.
                            float phase=32*u; // Corrugation phase, cycles.
                            float wave=.5f+.5f*Cos(Turn*phase); // Corrugation profile.
                            float lap=1-Ease(.006f,.03f,Seam(3*u)); // Sheet overlap.
                            float joint=1-Ease(.003f,.016f,Seam(v)); // Horizontal sheet joint.
                            float dx=Seam(6*u),dy=Seam(4*v); // Fastener offsets, cycles.
                            float bolt=1-Ease(.00042f,.0023f,dx*dx+dy*dy); // Fastener coverage.
                            float edge=Max(lap,joint); // Edge exposure.
                            float streak=Noise(u+.004f*mid,v,137,6); // Rust runoff.
                            float wear=.27f*rain+.22f*vein+.17f*mid+.1f*grit+
                                       .15f*streak+.19f*edge+.09f*(1-wave); // Corrosion field.
                            float rust=Ease(fadedSheet?.39f:.49f,fadedSheet?.68f:.77f,wear); // Rust coverage.
                            if(residential)rust*=.32f;
                            float faded=Ease(.26f,.76f,.35f*broad+.38f*rain+.27f*streak); // Paint fading.
                            float peel=Ease(.58f,.79f,.38f*vein+.29f*mid+.18f*fine+.15f*grit); // Flaking paint.
                            V paint=shed?V.Lerp(RGB(91,35,29),RGB(149,76,60),faded):
                                         V.Lerp(RGB(69,76,79),RGB(137,133,119),faded); // Sheet albedo.
                            if(fadedSheet)paint=V.Lerp(paint,RGB(116,86,72),.39f+.27f*rain);
                            if(surface==Green)paint=V.Lerp(RGB(39,82,59),RGB(74,125,81),faded);
                            if(surface==Tile)paint=V.Lerp(RGB(131,43,30),RGB(183,72,47),faded);
                            colour=paint*(.79f+.13f*wave+.07f*mid+.06f*grit-.14f*joint);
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

                        case Wood:
                        case Pile:
                        {
                            int boards=surface==Wood?16:7; // Boards per tile.
                            float plank=u*boards; // Board coordinate, cycles.
                            int id=(int)Floor(plank); // Board index.
                            float seam=1-Ease(.008f,.041f,Seam(plank)); // Board gap.
                            float dx=Seam(plank-.18f),dy=Seam(3*v); // Nail offsets, cycles.
                            float nail=1-Ease(.0009f,.005f,dx*dx+dy*dy); // Nail coverage.
                            float wobble=.011f*(vein-.5f)+.005f*(mid-.5f); // Fibre warp, repeats.
                            float fibre=Noise(u+wobble,v,257,13); // Long wood fibres.
                            float line=.5f+.5f*Sin(Turn*(119*u+.43f*vein+.14f*mid)); // Growth rings.
                            float board=H(id,817); // Individual board tint.
                            float bleach=Ease(.43f,.78f,.5f*rain+.26f*mid+.24f*fibre); // Bleaching.
                            float check=(1-Ease(.011f,.049f,Seam(37*u+.29f*vein)))
                                         *Ease(.55f,.8f,rain); // Timber checking.
                            V timber=surface==Wood?V.Lerp(RGB(88,71,54),RGB(145,134,113),bleach):
                                                   V.Lerp(RGB(41,36,31),RGB(77,68,56),bleach); // Timber albedo.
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

                        case White:
                        {
                            float leak=Ease(.53f,.79f,.56f*rain+.22f*mid+.22f*broad); // Rain streaks.
                            float spall=Ease(.7f,.89f,.46f*vein+.32f*fine+.22f*grit); // Exposed masonry.
                            float course=1-Ease(.006f,.026f,Seam(10*v+.028f*mid)); // Mortar trace.
                            colour=RGB(220,217,204)*(.88f+.10f*broad+.05f*grit-.17f*leak-.04f*course);
                            colour=V.Lerp(colour,RGB(133,126,109),spall);
                            height=.004f*(mid-.5f)+.002f*(fine-.5f)+.0015f*(grit-.5f)
                                  -.003f*spall-.001f*course;
                            ao=1-.14f*spall;
                            smooth=.19f+.12f*rain;
                            break;
                        }

                        case Chalk:
                        {
                            float stain=Ease(.26f,.71f,.46f*broad+.29f*mid+.25f*grit); // Deposit coverage.
                            colour=V.Lerp(RGB(63,65,62),RGB(214,212,198),stain)*(.85f+.23f*grain);
                            height=.0023f*(fine-.5f)+.001f*(grit-.5f)+.004f*stain;
                            smooth=.14f+.08f*rain;
                            break;
                        }

                        case Steel:
                        {
                            float rust=Ease(.51f,.77f,.37f*rain+.29f*vein+.22f*mid+.12f*grit); // Rust coverage.
                            colour=V.Lerp(RGB(48,54,57)*(.69f+.62f*grain),RGB(112,63,35),rust);
                            height=.0013f*(fine-.5f)+.0008f*(grit-.5f)+.0019f*rust;
                            metallic=.79f*(1-rust);
                            smooth=.41f+.21f*rain-.33f*rust;
                            break;
                        }

                        case Pane:
                        {
                            float film=Ease(.45f,.8f,.61f*rain+.39f*mid); // Salt film coverage.
                            colour=V.Lerp(RGB(25,40,48),RGB(64,81,85),film*.65f);
                            height=.00016f*(fine-.5f);
                            smooth=.9f-.29f*film;
                            break;
                        }

                        case Rubber:
                        {
                            float groove=1-Ease(.009f,.09f,Seam(9*u+.18f*Sin(Turn*7*v))); // Tread groove.
                            colour=RGB(31,33,34)*(.76f+.37f*grain-.23f*groove);
                            height=.0007f*(grit-.5f)-.0034f*groove;
                            ao=1-.21f*groove;
                            smooth=.24f+.22f*rain;
                            break;
                        }

                        case Gear:
                        case Orange:
                        {
                            float scuff=Ease(.61f,.84f,.46f*vein+.26f*fine+.28f*grit); // Paint wear.
                            V paint=surface==Gear?RGB(48,104,105):RGB(206,78,32); // Equipment albedo.
                            colour=V.Lerp(paint*(.74f+.48f*grain),RGB(131,136,120),scuff);
                            height=.0012f*(fine-.5f)+.0009f*scuff;
                            smooth=.38f+.17f*rain-.14f*scuff;
                            metallic=.04f;
                            break;
                        }

                        case Rope:
                        {
                            float twist=.5f+.5f*Cos(Turn*(11*u+4*v)); // Strand profile.
                            float fibre=.5f+.5f*Cos(Turn*(43*u+16*v+.1f*mid)); // Yarn detail.
                            colour=RGB(145,125,90)*(.57f+.24f*twist+.15f*fibre+.22f*grain);
                            height=.0027f*twist+.0006f*fibre+.00035f*grit;
                            ao=.79f+.21f*twist;
                            smooth=.2f+.14f*rain;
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

                float dz=2*scale/n; // Physical separation of derivative samples, m.
                for(int j=0;j<n;j++) // j is a texture row, pixels.
                {
                    int up=((j+1)%n)*n,down=((j+n-1)%n)*n; // Wrapped row offsets.
                    for(int i=0;i<n;i++) // i is a texture column, pixels.
                    {
                        int q=j*n+i,k=4*q; // Pixel and RGBA byte indices.
                        float dx=relief[j*n+(i+n-1)%n]-relief[j*n+(i+1)%n]; // Negative U difference, m.
                        float dy=relief[down+i]-relief[up+i]; // Negative V difference, m.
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
