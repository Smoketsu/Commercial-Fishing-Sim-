using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Needle Sound. All positions and dimensions are in metres.
    public sealed class NeedleArt
    {
        public const string Lamp="FFD588"; // Emissive colour, hexadecimal sRGB.

        const string Rock="Basalt";       // Fresh basalt, material key.
        const string Ash="Dolerite";      // Weathered basalt, material key.
        const string Tide="Brine";        // Intertidal stone, material key.
        const string Birds="Rookery";     // Bird-stained stone, material key.
        const string Grass="Turf";        // Maritime vegetation, material key.
        const string Lip="Heather";       // Turf edges and exposed roots, material key.
        const string Chalk="Chalk";       // Concentrated guano, material key.
        const string Red="Oxide";         // Painted corrugated steel, material key.
        const string Roof="Zinc";         // Galvanised roof sheets, material key.
        const string Wood="Oak";          // Sawn timber, material key.
        const string Pile="Creosote";     // Treated timber, material key.
        const string White="Limewash";    // Painted masonry and trim, material key.
        const string Steel="Iron";        // Dark metal, material key.
        const string Pane="Glass";        // Unlit windows, material key.
        const string Rubber="Rubber";     // Tyre fenders, material key.
        const string Gear="Marine";       // Painted fishing gear, material key.
        const string Orange="Buoy";       // Orange floats, material key.
        const string Rope="Hemp";         // Mooring rope, material key.

        // Non-emissive materials in texture generation order.
        public static readonly string[] Surfaces=Materials();

        static string[] Materials()
        {
            string[] names=new string[18]; // Material keys.
            names[0]=Rock;names[1]=Ash;names[2]=Tide;names[3]=Birds;
            names[4]=Grass;names[5]=Lip;names[6]=Red;names[7]=Roof;
            names[8]=Wood;names[9]=Pile;names[10]=White;names[11]=Steel;
            names[12]=Pane;names[13]=Rubber;names[14]=Gear;names[15]=Orange;
            names[16]=Rope;names[17]=Chalk;
            return names;
        }

        static readonly V X=V.UnitX; // East, unit vector.
        static readonly V Y=V.UnitY; // Up, unit vector.
        static readonly V Z=V.UnitZ; // North, unit vector.

        const float Turn=2*PI;      // Full rotation, radians.
        const float Deck=.6f;       // Finished quay elevation, m.
        const float LightE=99;     // Lighthouse easting, chart m.
        const float LightN=299;    // Lighthouse northing, chart m.
        const float Plinth=11.35f; // Lighthouse footing elevation, m.
        const float Cell=200;      // Side of the square of coast that shares a mesh, m.
        const int InlandRows=8;    // Inland terrain intervals.

        public sealed class Piece
        {
            public string Surface;                 // Material key.
            public List<V> Points=new List<V>();   // Triangle positions, world m.
            public List<V> Normals=new List<V>();  // Unit shading normals.
            public List<UV> Uv=new List<UV>();     // Texture coordinates, repeats.
            internal V Low,High;                   // World bounds, m.
        }

        // Spatially separated triangle streams.
        public readonly List<Piece> Pieces=new List<Piece>();

        // Current piece for each material and horizontal cell.
        readonly Dictionary<(string,int,int),Piece> open=
            new Dictionary<(string,int,int),Piece>();

        int flakes;    // Number of secondary fracture wedges.
        int deposits;  // Number of guano patches.
        int shelves;   // Number of additional turf fringes.

        // e,n are chart coordinates, m. Result is a world position at sea level, m.
        static V P(float e,float n)=>ChartedWater.P(e,n);

        // x is a scalar. Result is a clamped fraction.
        static float Sat(float x)=>Max(0,Min(1,x));

        // a,b are endpoints in matching units. t is the interpolation fraction.
        static float Mix(float a,float b,float t)=>a+(b-a)*t;

        // a,b,x have matching units. Result is a smooth fraction.
        static float Ease(float a,float b,float x)
        {
            float t=Sat((x-a)/(b-a)); // Normalised distance, fraction.
            return t*t*(3-2*t);
        }

        // x is in cycles. Result is the fractional cycle.
        static float Frac(float x)=>x-Floor(x);

        // a,b are integer sample indices. Result is a deterministic fraction.
        static float H(int a,int b)
        {
            unchecked
            {
                uint value=(uint)a*0x9e3779b1u+(uint)b*0x85ebca77u+0x68bc21ebu; // Mixed seed, bits.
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

        // a,b are integer indices. Results are integer extrema.
        static int Smaller(int a,int b)=>a<b?a:b;
        static int Larger(int a,int b)=>a>b?a:b;

        // v is a direction. fallback is the unit vector for zero-length inputs.
        static V Unit(V v,V fallback)
        {
            float q=v.LengthSquared(); // Squared input length.
            return q>1e-14f?v/Sqrt(q):fallback;
        }

        // angle is a compass bearing, radians. Result is a horizontal unit vector.
        static V Rad(float angle)=>new V(Sin(angle),0,Cos(angle));

        // s is the material key. Result is the physical tile width, m.
        static float Scale(string s)
        {
            switch(s)
            {
                case Rock:return 12.7f;
                case Ash:return 10.3f;
                case Tide:return 6.4f;
                case Birds:return 5.7f;
                case Grass:return 11.3f;
                case Lip:return 2.85f;
                case Red:case Roof:return 3.12f;
                case Wood:return 2.88f;
                case Pile:return 1.74f;
                case White:return 3.9f;
                case Rope:return .48f;
                case Rubber:return .92f;
                default:return 1.8f;
            }
        }

        // p is a world point, m. n is a projection normal. s is a material key.
        static UV Project(V p,V n,string s)
        {
            float x=Abs(n.X),y=Abs(n.Y),z=Abs(n.Z); // Projection axis weights.
            float k=Scale(s); // Texture width, m.
            if(y>=Max(x,z))return new UV(p.X,p.Z)/k;
            return new UV(x>z?p.Z:p.X,p.Y)/k;
        }

        // s is the material. a,b,c are triangle corners, world m.
        Piece Bucket(string s,V a,V b,V c)
        {
            V mid=(a+b+c)/3; // Triangle centroid, m.
            var key=(s,(int)Floor(mid.X/Cell),(int)Floor(mid.Z/Cell)); // Spatial cell key.
            V lo=V.Min(a,V.Min(b,c)),hi=V.Max(a,V.Max(b,c)); // Triangle bounds, m.
            Piece piece; // Destination triangle stream.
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

        // p is a stream. a is a position, m. n is a unit normal. u is in repeats.
        static void Vertex(Piece p,V a,V n,UV u)
        {
            p.Points.Add(a);
            p.Normals.Add(n);
            p.Uv.Add(u);
        }

        // s is the material. a,b,c are positions, m. f is the visible direction.
        // ua,ub,uc are texture repeats. na,nb,nc are optional shading normals.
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
            if(V.Dot(na,face)<.03f)na=face;
            if(V.Dot(nb,face)<.03f)nb=face;
            if(V.Dot(nc,face)<.03f)nc=face;

            Piece piece=Bucket(s,a,b,c); // Destination stream.
            Vertex(piece,a,Unit(na,face),ua);
            Vertex(piece,b,Unit(nb,face),ub);
            Vertex(piece,c,Unit(nc,face),uc);
        }

        // s is the material. a,b,c are positions, m. f is the visible direction.
        void Tri(string s,V a,V b,V c,V f)
        {
            V n=Unit(V.Cross(b-a,c-a),f); // Projection unit normal.
            T(s,a,b,c,f,Project(a,n,s),Project(b,n,s),Project(c,n,s));
        }

        // s is the material. a,b,c,d are perimeter points, m. f faces out.
        void Q(string s,V a,V b,V c,V d,V f)
        {
            V n=Unit(V.Cross(b-a,d-a),f); // Common projection normal.
            UV u=Project(a,n,s),v=Project(b,n,s); // First texture edge, repeats.
            UV w=Project(c,n,s),z=Project(d,n,s); // Opposite texture edge, repeats.
            T(s,a,b,c,f,u,v,w);
            T(s,a,c,d,f,u,w,z);
        }

        // s is the material. a,b,c,d are corners, m. f faces out.
        // u0,u1,v0,v1 are texture bounds, repeats. l,r are optional unit normals.
        void Sheet(string s,V a,V b,V c,V d,V f,float u0,float u1,float v0,float v1,
                   V l=default,V r=default)
        {
            UV u=new UV(u0,v0),v=new UV(u1,v0); // Lower texture edge, repeats.
            UV w=new UV(u1,v1),z=new UV(u0,v1); // Upper texture edge, repeats.
            T(s,a,b,c,f,u,v,w,l,r,r);
            T(s,a,c,d,f,u,w,z,l,r,l);
        }

        // s is the material. o is the centre, m. a,b are half-axes, m. f faces out.
        void Panel(string s,V o,V a,V b,V f)
        {
            float k=Scale(s); // Physical tile size, m.
            float u=Frac(o.X*.173f+o.Z*.091f); // Horizontal phase, repeats.
            float v=Frac(o.Y*.277f+o.Z*.063f); // Vertical phase, repeats.
            Sheet(s,o-a-b,o+a-b,o+a+b,o-a+b,f,u,u+2*a.Length()/k,v,v+2*b.Length()/k);
        }

        // s is the material. o is the centre, m. a,b,c are perpendicular half-axes, m.
        void Solid(string s,V o,V a,V b,V c)
        {
            Panel(s,o+a,c,b,a);
            Panel(s,o-a,c,b,-a);
            Panel(s,o+c,a,b,c);
            Panel(s,o-c,a,b,-c);
            Panel(s,o+b,a,c,b);
            Panel(s,o-b,a,c,-b);
        }

        // s is the material. o is the centre, m. w,h,d are full dimensions, m.
        void Box(string s,V o,float w,float h,float d)=>
            Solid(s,o,X*(w/2),Y*(h/2),Z*(d/2));

        // s is the material. a,b are end centres, m. w,d are section dimensions, m.
        void Beam(string s,V a,V b,float w,float d)
        {
            V t=Unit(b-a,Y); // Longitudinal unit vector.
            V u=Unit(V.Cross(t,Abs(t.Y)>.94f?Z:Y),X); // First section unit axis.
            V v=V.Cross(t,u); // Second section unit axis.
            Solid(s,(a+b)*.5f,u*(w*.5f),(b-a)*.5f,v*(d*.5f));
        }

        // s is the material. p is the bottom centre, m. r,t are radii, m.
        // h is height, m. count is the segment count. Flags select caps and shading.
        void Drum(string s,V p,float r,float t,float h,int count,
                  bool top=true,bool bottom=false,bool smooth=true)
        {
            float k=Scale(s); // Texture width, m.
            float width=Turn*(r+t)*.5f/k; // Circumference, repeats.
            float slope=(r-t)/h; // Radial gradient, m/m.
            for(int i=0;i<count;i++) // i is the segment index.
            {
                V a=Rad(Turn*i/count),b=Rad(Turn*(i+1)/count); // Radial unit vectors.
                V q=p+a*r,w=p+b*r; // Lower edge, m.
                V e=p+b*t+Y*h,f=p+a*t+Y*h; // Upper edge, m.
                V na=smooth?Unit(a+Y*slope,a):V.Zero; // First unit shading normal.
                V nb=smooth?Unit(b+Y*slope,b):V.Zero; // Second unit shading normal.
                Sheet(s,q,w,e,f,a+b,width*i/count,width*(i+1)/count,
                      p.Y/k,(p.Y+h)/k,na,nb);
                if(top)Tri(s,p+Y*h,f,e,Y);
                if(bottom)Tri(s,p,w,q,-Y);
            }
        }

        // s is the material. p is the ring centre, m. a,b are orthogonal unit axes.
        // radius,tube are radii, m. n,m are circumferential and section segment counts.
        void Ring(string s,V p,V a,V b,float radius,float tube,int n,int m)
        {
            V axis=Unit(V.Cross(a,b),Y); // Ring unit axis.
            float k=Scale(s); // Texture width, m.
            for(int i=0;i<n;i++) // i is a circumferential segment.
            {
                float u=Turn*i/n,v=Turn*(i+1)/n; // Ring angles, radians.
                V left=a*Cos(u)+b*Sin(u),right=a*Cos(v)+b*Sin(v); // Radial unit vectors.
                for(int j=0;j<m;j++) // j is a section segment.
                {
                    float g=Turn*j/m,h=Turn*(j+1)/m; // Section angles, radians.
                    V n0=left*Cos(g)+axis*Sin(g),n1=right*Cos(g)+axis*Sin(g); // Unit normals.
                    V n2=right*Cos(h)+axis*Sin(h),n3=left*Cos(h)+axis*Sin(h); // Unit normals.
                    V q=p+left*radius+n0*tube,w=p+right*radius+n1*tube; // First edge, m.
                    V e=p+right*radius+n2*tube,f=p+left*radius+n3*tube; // Second edge, m.
                    UV a0=new UV(u*radius/k,g*tube/k),a1=new UV(v*radius/k,g*tube/k); // Repeats.
                    UV a2=new UV(v*radius/k,h*tube/k),a3=new UV(u*radius/k,h*tube/k); // Repeats.
                    V outward=n0+n1+n2+n3; // Mean outward direction.
                    T(s,q,w,e,outward,a0,a1,a2,n0,n1,n2);
                    T(s,q,e,f,outward,a0,a2,a3,n0,n2,n3);
                }
            }
        }

        // One cross-shore profile through the rock mass.
        struct Station
        {
            internal V Edge;       // Charted waterline, world m.
            internal V Inland;     // Miter displacement per m of setback, near the shore.
            internal V Deep;       // The same farther in, smoothed so that neighbouring profiles never cross.
            internal float Along;  // Coastal chainage, m.
            internal float Pitch;  // Distance to the next profile, m.
            internal float Bay;    // 1 round the harbour, 0 out in the sound.
            internal bool Island;  // On the island, where every profile ends at the summit.
            internal float Wall;   // Cliff development, fraction.
            internal float Crown;  // Local summit envelope, m.
            internal float Depth;  // Inland extent, m.
            internal int Seed;     // Stable variation index.

            // d is the inland displacement, m. Result is a horizontal world position, m.
            internal V At(float d)=>Edge+Inland*Min(d,40)+Deep*Max(0,d-40);
        }

        static readonly V Summit=P(1115,580); // Middle of the island, world m.

        // Mainland waterline from the north-east round the harbour to the south-east, world m.
        static readonly V[] Path=CoastPath();

        // The two mainland polygons share their western edge. Without it their shores make one line.
        static V[] CoastPath()
        {
            V[] west=NeedleSound.Map.Land[0],north=NeedleSound.Map.Land[1]; // Mainland polygons, world m.
            var p=new List<V>(); // Ordered shoreline vertices, m.
            for(int i=3;i<north.Length-1;i++)p.Add(north[i]); // i is a northern vertex, east to west.
            for(int i=4;i<west.Length-1;i++)p.Add(west[i]); // i is a western or southern vertex.
            return p.ToArray();
        }

        // p is a coast vertex, m. Result respects the horizontal shoreline margin.
        static V Confine(V p)
        {
            if(p.Y<=.5f)return p;
            V flat=new V(p.X,0,p.Z); // Horizontal world position, m.
            V nearest=flat; // Closest shoreline position, m.
            float best=float.MaxValue; // Nearest squared edge distance, square m.
            for(int k=0;k<3;k++) // k is a coast: west and south, north, island.
            {
                V[] coast=NeedleSound.Map.Land[k]; // Coast polygon, world m.
                if(BellWater.Gap(flat,coast)<=2.82f)return p;
                for(int i=0;i<coast.Length;i++) // i is the edge index.
                {
                    V a=coast[i],d=coast[(i+1)%coast.Length]-a; // Edge start and displacement, m.
                    V q=a+d*Sat(V.Dot(flat-a,d)/Max(.0001f,d.LengthSquared())); // Closest point, m.
                    float distance=(flat-q).LengthSquared(); // Squared distance, square m.
                    if(distance<best){best=distance;nearest=q;}
                }
            }
            return nearest+Unit(flat-nearest,X)*2.82f+Y*p.Y;
        }

        // path is a coast polyline, m. i is a vertex index.
        static V Miter(V[] path,int i)
        {
            V before=Unit(path[i]-path[Larger(0,i-1)],V.Zero); // Incoming unit tangent.
            V after=Unit(path[Smaller(path.Length-1,i+1)]-path[i],V.Zero); // Outgoing unit tangent.
            if(i==0)before=after;
            if(i==path.Length-1)after=before;
            V a=V.Cross(Y,before),b=V.Cross(Y,after); // Inward unit normals.
            return (a+b)/Max(.75f,1+V.Dot(a,b));
        }

        // en is a chart position, m. Result is its distance from the harbour opening, m.
        static float Away(V en)=>Abs(en.Z-LightN)+Max(0,en.X-330);

        // Fills in the shape of a profile whose Edge, Along and Island are set.
        static Station Profile(Station s)
        {
            V en=ChartedWater.EN(s.Edge); // Chart coordinates, m.
            float q=s.Along; // Chainage, m.
            float fold=6.7f*Sin(q*.028f+.72f)+4.8f*Sin(q*.065f-1.23f)
                      +2.4f*Cos(q*.139f)+1.1f*Sin(q*.38f); // Summit relief, m.
            float east=en.X-170,north=en.Z-330; // Offset from the middle of the harbour, m.
            s.Bay=s.Island?0:1-Ease(300,520,Sqrt(east*east+north*north));
            s.Wall=s.Island?1:Ease(30,57,Away(en));
            float open=62+23*Sin(q*.0063f+1.9f)+12*Sin(q*.0171f)+fold*.9f; // Cliff height out in the sound, m.
            s.Crown=s.Island?34+13*Sin(q*.0132f+.6f)+fold*.7f:Mix(open,Min(88,76.5f+fold),s.Bay);
            s.Depth=s.Island?V.Distance(s.Edge,Summit):Mix(270,113,s.Bay);
            return s;
        }

        // Fracture spacing at a chart point, m. en is in chart m. rear selects the recessed rank.
        // Columns are thin round the harbour and broader where only a passing boat sees them.
        static float Pitch(V en,bool rear)
        {
            float east=en.X-170,north=en.Z-330; // Offset from the middle of the harbour, m.
            float far=Ease(260,620,Sqrt(east*east+north*north)); // 0 at the harbour, 1 away from it.
            return (rear?Mix(3.96f,12.5f,far):Mix(2.76f,8,far))*(1+Ease(1950,2150,en.X));
        }

        // path is a shoreline, m. ring closes it round the island. start is a variation index.
        // rear selects the recessed fracture rank.
        static List<Station> Stations(V[] path,bool ring,int start,bool rear)
        {
            var result=new List<Station>(); // Ordered shoreline transects.
            int seed=start,last=path.Length-1; // Stable fracture index and final vertex.
            float along=0; // Cumulative chainage, m.
            for(int i=0;i<last;i++) // i is a chart segment index.
            {
                V a=path[i],b=path[i+1]; // Segment endpoints, m.
                V u=Miter(path,i),v=Miter(path,i+1); // Inward displacements per m.
                float length=V.Distance(a,b); // Segment length, m.
                for(float d=0;d<length-.4f;) // d is the distance along the segment, m.
                {
                    float pitch=Pitch(ChartedWater.EN(V.Lerp(a,b,d/length)),rear); // Local spacing, m.
                    float rest=length-d; // Remaining length, m.
                    float step=rest<1.5f*pitch?rest:pitch*(1+(rear?.14f:.245f)*R(seed,17)); // This interval, m.
                    float t=d/length; // Segment fraction.
                    var s=new Station{Edge=V.Lerp(a,b,t),Inland=V.Lerp(u,v,t),
                        Along=along+d,Pitch=step,Island=ring,Seed=seed++};
                    if(ring)s.Inland=s.Deep=Unit(Summit-s.Edge,X);
                    result.Add(Profile(s));
                    d+=step;
                }
                along+=length;
            }
            Station end=result[result.Count-1]; // Final transect.
            end.Edge=path[last];end.Along=along;end.Seed=seed;
            if(!ring)end.Inland=Miter(path,last);
            result.Add(Profile(end));
            if(ring){result[result.Count-1]=result[0];return result;}
            for(int i=0,lo=0,hi=0;i<result.Count;i++) // lo,hi bound the profiles within 260 m of profile i.
            {
                Station s=result[i]; // Profile being smoothed.
                while(s.Along-result[lo].Along>260)lo++;
                while(hi<result.Count-1 && result[hi].Along-s.Along<260)hi++;
                V sum=V.Zero; // Inward directions weighted by the shore they stand for.
                for(int k=lo;k<=hi;k++)sum+=result[k].Inland*result[k].Pitch;
                s.Deep=Unit(sum,s.Inland);
                result[i]=s;
            }
            return result;
        }

        // a,b are adjacent profiles. seed is the new profile index.
        static Station Between(Station a,Station b,int seed)
        {
            a.Edge=(a.Edge+b.Edge)*.5f;a.Inland=(a.Inland+b.Inland)*.5f;a.Deep=(a.Deep+b.Deep)*.5f;
            a.Along=(a.Along+b.Along)*.5f;a.Seed=seed;
            return Profile(a);
        }

        // p is a horizontal world position, m. Result is the harbour elevation, m.
        static float HarbourGrade(V p)
        {
            V c=ChartedWater.EN(p); // Chart coordinates, m.
            float x=(c.X-LightE)/28,z=(c.Z-LightN)/21; // Knoll coordinates, fractions.
            float r=Sqrt(x*x+z*z); // Elliptical radius, fraction.
            float shoulder=1-Ease(.19f,1.14f,r); // Knoll height fraction.
            float rough=.65f*Sin(c.X*.38f+c.Z*.31f)+.4f*Sin(c.Z*.66f-c.X*.21f)
                       +.23f*Sin(c.X*1.27f); // Rock perturbation, m.
            float back=Ease(132,59,c.X); // Inland rise, fraction.
            float ground=1.34f+back*(3.1f+.64f*Sin(c.Z*.095f))
                        +.37f*Sin(c.X*.12f)*Cos(c.Z*.17f); // Undisturbed ground, m.
            float hill=10.84f+rough*.14f; // Tower plateau, m.
            float h=Mix(ground,hill,shoulder)+rough*Ease(.16f,.43f,r)
                   *(1-Ease(.74f,1.25f,r)); // Combined elevation, m.
            float pier=Ease(122,130,c.X)*(1-Ease(17,22,Abs(c.Z-300))); // Quay overlap, fraction.
            return Mix(h,.29f,pier);
        }

        // s is a shore profile. d is the inland displacement, m. Result is the ground's elevation, m.
        static float UplandHeight(Station s,float d)
        {
            V p=s.At(d); // Horizontal position, m.
            V en=ChartedWater.EN(p); // Chart coordinates, m.
            float q=s.Along; // Chainage, m.
            float noise=2.15f*Sin(q*.16f+d*.12f)+1.72f*Cos(q*.084f-d*.21f)
                       +.83f*Sin(q*.39f+d*.27f); // Plateau folds, m.
            float front=Ease(8,36,d); // Distance from cliff face, fraction.
            float throat=Ease(42+.09f*d,68+.19f*d,Away(en)+noise*.52f); // Harbour opening, fraction.
            float wall=s.Island?1:Min(s.Wall,throat); // Retained cliff fraction.
            float crest=s.Crown-Mix(12.7f,24,s.Bay)*(1-front)+noise+.82f*R(s.Seed,(int)d+400); // Plateau elevation, m.
            float back=Sat(d/s.Depth); // Inland fraction.
            if(s.Island) // A worn volcano: ribs and gullies up to a broken crater.
            {
                float ribs=17*Sin(q*.0264f+1.1f)+10*Sin(q*.0726f+back*3)+2.6f*noise; // Relief of the slopes, m.
                return Mix(crest,104,Pow(back,1.2f))+ribs*back*(1-back)*2.4f-19*Ease(.86f,1,back);
            }
            float hill=(52+30*Sin(q*.0049f+.4f)+14*Sin(q*.0137f+d*.011f))*Ease(.06f,.75f,back); // Mountain behind the cliffs, m.
            float h=Mix(HarbourGrade(p),crest+hill*(1-s.Bay),wall); // Surface elevation, m.
            float low=1.4f+2.6f*(1-Ease(35,90,Away(en)))
                     +.28f*Sin(q*.19f); // Low ground behind the harbour, m.
            return Mix(h,low,Ease(.73f,1,back)*s.Bay);
        }

        // s is a profile. middle marks an intermediate rock projection.
        // level is the vertical ring index. Result is a world point, m.
        static V BackFace(Station s,bool middle,int level)
        {
            float wall=s.Wall; // Cliff development, fraction.
            float q=s.Along; // Coastal chainage, m.
            float toe=wall*(.28f+.65f*H(s.Seed,5)); // Foot setback, m.
            float lip=Mix(4.2f,13.2f+2.1f*Sin(q*.087f)+1.12f*R(s.Seed,13)
                       +(middle?-1.51f:.56f),wall); // Cliff lip setback, m.
            float crest=UplandHeight(s,lip); // Cliff lip elevation, m.
            float tide=Min(crest*.34f,Mix(.23f,1.6f+.75f*H(s.Seed,14),wall)); // Tidal band, m.
            float d=0,y=0; // Inland displacement and elevation, m.
            switch(level)
            {
                case 0:d=toe-.38f;y=-6.3f;break;
                case 1:d=toe;y=0;break;
                case 2:d=Mix(.9f,3.25f+.53f*R(s.Seed,21),wall);y=tide;break;
                case 3:d=lip*.71f;y=Mix(tide,crest,.53f);break;
                default:d=lip;y=crest;break;
            }
            return s.At(d)+Y*y;
        }

        // s is a shore profile. row is an inland interval index.
        static V InlandPoint(Station s,int row)
        {
            float t=(float)row/InlandRows; // Inland fraction.
            float front=Mix(4.2f,17.8f,s.Wall); // Initial setback, m.
            float d=Mix(front,s.Depth,.61f*t+.39f*t*t); // Actual displacement, m.
            return s.At(d)+Y*UplandHeight(s,d);
        }

        // grid is a terrain grid, m. i,j are profile and depth indices.
        static V TerrainNormal(V[,] grid,int i,int j)
        {
            int a=Larger(0,i-1),b=Smaller(i+1,grid.GetLength(0)-1); // Alongshore neighbours.
            int c=Larger(0,j-1),d=Smaller(j+1,grid.GetLength(1)-1); // Inland neighbours.
            V normal=Unit(V.Cross(grid[b,j]-grid[a,j],grid[i,d]-grid[i,c]),Y); // Unit terrain normal.
            return normal.Y<0?-normal:normal;
        }

        // a,b,c are terrain corners, m. na,nb,nc are unit normals. seed is a patch index.
        void TopTriangle(V a,V b,V c,V na,V nb,V nc,int seed)
        {
            V normal=Unit(V.Cross(b-a,c-a),Y); // Geometric unit normal.
            float slope=Abs(normal.Y); // Upward fraction.
            float h=(a.Y+b.Y+c.Y)/3; // Mean elevation, m.
            float patch=.5f+.28f*Sin(a.X*.21f+a.Z*.13f)+.21f*Cos(c.Z*.33f); // Vegetation field.
            string s=h<.72f?Tide:slope>.69f && patch+.18f*H(seed,81)>.22f?Grass:Ash; // Material key.
            if(s!=Grass){Tri(s,a,b,c,Y);return;}
            float k=Scale(s)*((a-P(170,330)).Length()>480?3.7f:1); // Tile width, m. Broader on far hills, where repeats would show.
            UV U(V p)=>new UV((p.X+.22f*p.Z)/k,(p.Z-.22f*p.X)/k); // p in m, result in repeats.
            T(s,a,b,c,Y,U(a),U(b),U(c),na,nb,nc);
        }

        // line is the ordered list of mainland transects.
        void Mainland(List<Station> line)
        {
            int count=line.Count; // Primary profile count.
            bool ring=line[0].Island; // Closed shoreline flag.
            int fine=count*2-1; // Face profile count.
            var top=new V[count,InlandRows+1]; // Terrain grid, world m.
            var normals=new V[count,InlandRows+1]; // Terrain unit normals.
            var face=new V[fine,5]; // Continuous rock backing, world m.

            for(int i=0;i<fine;i++) // i is a face profile index.
            {
                int k=i/2; // Primary profile index.
                Station s=(i&1)==0?line[k]:Between(line[k],line[k+1],9000+k); // Current profile.
                for(int j=0;j<5;j++) // j is a vertical ring index.
                    face[i,j]=BackFace(s,(i&1)!=0,j);
            }

            for(int i=0;i<count;i++) // i is a terrain profile index.
            {
                top[i,0]=face[2*i,4];
                for(int j=1;j<=InlandRows;j++) // j is an inland row.
                    top[i,j]=InlandPoint(line[i],j);
            }

            for(int i=0;i<count;i++) // i is a terrain profile index.
            for(int j=0;j<=InlandRows;j++) // j is an inland row.
                normals[i,j]=TerrainNormal(top,i,j);
            for(int j=0;ring && j<=InlandRows;j++) // The first and last profiles are the same one.
                normals[0,j]=normals[count-1,j]=Unit(normals[0,j]+normals[count-1,j],Y);

            for(int i=0;i<fine-1;i++) // i is a backing interval.
            {
                V f=-Unit(line[i/2].Inland,-X); // Seaward unit vector.
                float phase=H(i,202)*3; // Texture offset, repeats.
                for(int j=0;j<4;j++) // j is a vertical band.
                {
                    V a=face[i,j],b=face[i+1,j],c=face[i+1,j+1],d=face[i,j+1]; // Corners, m.
                    string s=j<2?Tide:H(i,66)>.54f?Ash:Rock; // Material key.
                    float k=Scale(s); // Physical tile width, m.
                    float u=Max(.15f,V.Distance(a,b))/k; // Horizontal texture span, repeats.
                    float dv=.91f+.22f*H(i,71); // Vertical texture multiplier.
                    UV A=new UV(phase,a.Y*dv/k),B=new UV(phase+u,b.Y*dv/k); // Lower UVs, repeats.
                    UV C=new UV(phase+u,c.Y*dv/k),D=new UV(phase,d.Y*dv/k); // Upper UVs, repeats.
                    T(s,a,b,c,f,A,B,C);
                    T(s,a,c,d,f,A,C,D);
                }
            }

            for(int i=0;i<count-1;i++) // i is a terrain interval.
            {
                V m=face[2*i+1,4]; // Intermediate lip position, m.
                V nm=Unit(normals[i,0]+normals[i+1,0],Y); // Intermediate unit normal.
                TopTriangle(top[i,0],m,top[i,1],normals[i,0],nm,normals[i,1],i);
                TopTriangle(m,top[i+1,0],top[i+1,1],nm,normals[i+1,0],normals[i+1,1],i);
                TopTriangle(m,top[i+1,1],top[i,1],nm,normals[i+1,1],normals[i,1],i);

                for(int j=1;j<InlandRows;j++) // j is an inland interval.
                {
                    V a=top[i,j],b=top[i+1,j],c=top[i+1,j+1],d=top[i,j+1]; // Corners, m.
                    V na=normals[i,j],nb=normals[i+1,j]; // Near normals, unit vectors.
                    V nc=normals[i+1,j+1],nd=normals[i,j+1]; // Far normals, unit vectors.
                    int seed=137*i+j; // Terrain patch index.
                    if((i+j)%2==0)
                    {
                        TopTriangle(a,b,c,na,nb,nc,seed);
                        TopTriangle(a,c,d,na,nc,nd,seed);
                    }
                    else
                    {
                        TopTriangle(a,b,d,na,nb,nd,seed);
                        TopTriangle(b,c,d,nb,nc,nd,seed);
                    }
                }

                V l=top[i,InlandRows],r=top[i+1,InlandRows]; // Inland boundary, m.
                Q(Rock,l,r,r-Y*(r.Y+6),l-Y*(l.Y+6),line[i].Inland);
            }

            for(int end=0;end<2 && !ring;end++) // end selects a terminal cross-section.
            {
                int i=end==0?0:count-1; // Terminal profile index.
                V f=end==0?Z:X; // Outward unit direction.
                for(int j=0;j<InlandRows;j++) // j is a closure interval.
                {
                    V a=top[i,j],b=top[i,j+1]; // Boundary edge, m.
                    Q(Ash,a,b,b-Y*(b.Y+6),a-Y*(a.Y+6),f);
                }
                V foot=face[2*i,0]; // Submerged corner, m.
                for(int j=1;j<4;j++) // j is a face-ring index.
                    Tri(Tide,foot,face[2*i,j],face[2*i,j+1],f);
                Tri(Tide,foot,face[2*i,4],face[2*i,4]-Y*(face[2*i,4].Y+6),f);
            }
        }

        // rings contains prism positions, m. near,far are section corner indices.
        // last is the summit ring index. f faces out. stone is the dry material key.
        void ReturnFace(V[,] rings,int near,int far,int last,V f,string stone)
        {
            int back=0; // Current recessed ring index.
            for(int j=0;j<last;j++) // j is the exposed-edge interval.
            {
                V a=rings[j,near],b=rings[back,far],c=rings[j+1,near]; // Triangle positions, m.
                string mat=j<2?Tide:stone; // Side material key.
                Tri(mat,a,b,c,f);
                bool join=j+1==2 || j+1==last ||
                          (last==11 && (j+1==6 || j+1==9)) ||
                          (last==7 && j+1==5); // Recessed-edge connection flag.
                if(join)
                {
                    V d=rings[j+1,far]; // Next recessed corner, m.
                    Tri(mat,c,b,d,f);
                    back=j+1;
                }
            }
        }

        // a,b,c are the corners of an existing stone triangle, m.
        // f is its outward direction. seed is the fracture index.
        // closed identifies a freestanding stack.
        void Flake(V a,V b,V c,V f,int seed,bool closed)
        {
            if(flakes>=350)return;
            V normal=Unit(V.Cross(b-a,c-a),f); // Supporting face unit normal.
            if(V.Dot(normal,f)<0)normal=-normal;
            V ab=b-a,ac=c-a; // Supporting face edges, m.
            float width=ab.Length(),length=ac.Length(); // Edge lengths, m.
            if(width<.54f || length<1.45f)return;

            float u=.13f+.34f*H(seed,1); // First barycentric coordinate.
            float v=.13f+.17f*H(seed,2); // Second barycentric coordinate.
            float du=Min(.23f,.48f/width); // Fracture span, barycentric fraction.
            float dv=Min(.23f,1.34f/length); // Fracture height, barycentric fraction.
            V o=a+ab*u+ac*v; // Attached fracture centre, m.
            V l=o-ab*du*.48f; // Left root, m.
            V r=o+ab*du*.71f; // Right root, m.
            V top=o+ac*dv; // Upper root, m.
            V low=o-ac*dv*.48f; // Lower root, m.
            float rise=.072f+.18f*H(seed,3); // Outward projection, m.
            V ridge=o+normal*rise+ac*(dv*.27f); // Broken ridge, m.
            V end=o+normal*(rise*.71f)-ac*(dv*.22f); // Lower ridge, m.
            if(!closed){ridge=Confine(ridge);end=Confine(end);}
            string s=H(seed,4)<.63f?Ash:Rock; // Fresh fracture material.
            Tri(s,l,top,ridge,normal);
            Tri(s,top,r,ridge,normal);
            Tri(s,r,end,ridge,normal);
            Tri(s,r,low,end,normal);
            Tri(s,low,l,end,normal);
            Tri(s,l,ridge,end,normal);
            flakes++;
        }

        // a,b are ledge endpoints, m. f is its outward direction.
        // seed is a variation index. closed selects a stack.
        void Deposit(V a,V b,V f,int seed,bool closed)
        {
            if(deposits>=310)return;
            float q=.12f+.76f*H(seed,15); // Position along the ledge, fraction.
            V point=V.Lerp(a,b,q); // Attached patch centre, m.
            V tangent=Unit(b-a,X); // Edge unit vector.
            float span=Min(V.Distance(a,b)*.17f,.052f+.16f*H(seed,16)); // Half-width, m.
            V l=point-tangent*span; // Left patch root, m.
            V r=point+tangent*span; // Right patch root, m.
            V peak=point+Y*(.045f+.11f*H(seed,17))+f*.026f; // Chalk crust, m.
            V drip=point+f*.041f-Y*(.07f+.245f*H(seed,18)); // Stain tip, m.
            V inner=point-f*span+Y*.019f; // Upper deposit edge, m.
            if(!closed){peak=Confine(peak);drip=Confine(drip);}
            Tri(Chalk,l,r,peak,f+Y);
            Tri(Chalk,l,peak,inner,Y);
            Tri(Chalk,peak,r,inner,Y);
            Tri(Chalk,l,drip,r,f);
            deposits++;
        }

        // s is the stone key. a,b,c,d are face corners, m. f faces out.
        // A,B,C,D are existing texture coordinates, repeats.
        // seed and edge select the irregular vegetation fringe.
        void Fringe(string s,V a,V b,V c,V d,V f,UV A,UV B,UV C,UV D,int seed,int edge)
        {
            float height=Max(.01f,(c.Y+d.Y-a.Y-b.Y)*.5f); // Panel height, m.
            float dl=Min(.36f,(.31f+.78f*H(seed,edge+71))/height); // Left hanging fraction.
            float dr=Min(.36f,(.31f+.78f*H(seed,edge+72))/height); // Right hanging fraction.
            V left=V.Lerp(d,a,dl),right=V.Lerp(c,b,dr); // Lower turf edge, m.
            UV ul=D+(A-D)*dl,ur=C+(B-C)*dr; // Stone UVs beneath turf, repeats.
            T(s,a,b,right,f,A,B,ur);
            T(s,a,right,left,f,A,ur,ul);
            float phase=H(seed,33)+edge*.31f; // Turf texture phase, repeats.
            float span=V.Distance(c,d)/Scale(Lip); // Turf texture span, repeats.
            Sheet(Lip,left,right,c,d,f,phase,phase+span,.08f,.9f);
        }

        // p is the waterline axis, m. t,f are along-face and outward unit vectors.
        // width,height,depth and lean are dimensions and summit displacement, m.
        // seed selects a prism. closed selects all six sides. coarse selects the rear rank.
        // turf and stained select the finishes present on the ledges.
        void Column(V p,V t,V f,float width,float height,float depth,V lean,
                    int seed,bool closed,bool coarse,bool turf,bool stained)
        {
            float w=width; // Nominal fracture spacing, m.
            float bulk=Max(1,Min(2,w/3.6f)); // Relief of a broad column against a thin one.
            float nose=(.51f+1.1f*H(seed,4))*bulk; // Nose projection, m.
            float shoulder=(-.09f+.89f*H(seed,5))*bulk; // Shoulder recession, m.
            float left=.16f+.24f*H(seed,7),right=.15f+.25f*H(seed,8); // Nose half-width fractions.
            float back=closed?.49f:.57f; // Rear width fraction.
            float skew=.52f*bulk*R(seed,15); // Oblique fracture offset, m.
            V[] shape=new V[6]; // Horizontal section offsets, m.
            shape[0]=-t*(w*back)-f*depth;
            shape[1]=-t*(w*(.53f+.16f*H(seed,9)))-f*(shoulder+.31f*R(seed,71));
            shape[2]=-t*(w*left)+f*(nose+skew);
            shape[3]=t*(w*right)+f*(nose-skew);
            shape[4]=t*(w*(.52f+.16f*H(seed,11)))-f*(shoulder+.33f*R(seed,12));
            shape[5]=t*(w*back)-f*depth;

            float tide=Min(.89f+1.67f*H(seed,30),height*.23f); // Wet band elevation, m.
            float span=height-tide; // Dry stone height, m.
            float first=.19f+.2f*H(seed,31); // Lower fracture height fraction.
            float second=.52f+.19f*H(seed,32); // Upper fracture height fraction.
            float gap=Min(.44f,span*.023f); // Joint bevel height, m.
            float bevel=Min(.51f+.73f*H(seed,33),span*.09f); // Broken cap thickness, m.
            float brow=Min(2.4f+2.84f*H(seed,34),span*.19f); // Upper face band, m.
            int count=coarse?8:12; // Vertex ring count.
            float[] ys=new float[count]; // Ring elevations, m.
            ys[0]=-6.2f;ys[1]=0;ys[2]=tide;
            if(coarse)
            {
                ys[3]=tide+span*first;
                ys[4]=tide+span*second;
                ys[5]=height-brow;
                ys[6]=height-bevel;
                ys[7]=height;
            }
            else
            {
                ys[3]=tide+span*(first*.53f);
                ys[4]=tide+span*first-gap;
                ys[5]=tide+span*first;
                ys[6]=tide+span*Mix(first,second,.48f);
                ys[7]=tide+span*second-gap;
                ys[8]=tide+span*second;
                ys[9]=height-brow;
                ys[10]=height-bevel;
                ys[11]=height;
            }

            var rings=new V[count,6]; // Prism rings, world m.
            float phase=H(seed,35)*Turn; // Bow phase, radians.
            float taper=.03f+.19f*H(seed,36); // Summit narrowing, fraction.
            float jointA=.12f+1.09f*H(seed,37); // Lower fracture recession, m.
            float jointB=.11f+1.17f*H(seed,38); // Upper fracture recession, m.
            float capTilt=Min(.24f+.91f*H(seed,39),bevel*.79f); // Summit break amplitude, m.
            float twist=.12f*R(seed,40); // Axial twist, radians.
            float rake=R(seed,41); // Oblique fracture direction, signed fraction.

            for(int j=0;j<count;j++) // j is the vertical ring index.
            {
                float y=ys[j]; // Nominal elevation, m.
                float q=Sat(y/height); // Height fraction.
                float recess=0; // Fracture recession, m.
                if(!coarse)
                {
                    if(j>=5)recess+=jointA;
                    if(j>=8)recess+=jointB;
                }
                float bow=.69f*Sin(phase+q*5.72f)*q; // Alongshore curvature, m.
                float forward=.84f*Sin(phase*.76f+q*6.2f)*q; // Seaward curvature, m.
                V drift=lean*q+t*bow+f*(forward-recess); // Axis displacement, m.
                int sample=j; // Shared deformation index across each joint.
                if(!coarse && (j==5 || j==8))sample=j-1;
                float turn=twist*q; // Section rotation, radians.
                float ct=Cos(turn),st=Sin(turn); // Rotation coefficients.

                for(int i=0;i<6;i++) // i is a section vertex index.
                {
                    float wear=(.038f+.087f*q)*R(seed*13+i,sample+80); // Erosion fraction.
                    float cut=j==count-1?.11f+.25f*H(seed,i+83):0; // Cap recession fraction.
                    float factor=1-q*taper+wear-cut; // Section radius multiplier.
                    V source=shape[i]*factor; // Undistorted section offset, m.
                    V arm=new V(source.X*ct+source.Z*st,0,source.Z*ct-source.X*st); // Twisted section offset, m.
                    if(!closed && (i==0 || i==5))arm=shape[i]*(1-.025f*q);
                    float ledge=0; // Vertical fracture irregularity, m.
                    if(j==count-1)ledge=capTilt*R(seed,i+47);
                    else if(j==count-2)ledge=capTilt*.43f*R(seed,i+47);
                    else if(j>2)
                    {
                        float oblique=V.Dot(shape[i],t)*rake*.22f; // Local fracture slope, m.
                        ledge=Min(.42f,span*.017f)*R(seed*11+i,sample+19)
                             +Max(-.43f,Min(.43f,oblique))*Min(1,span/12);
                    }
                    else if(j==2)ledge=Min(.32f,tide*.18f)*R(seed,i+119);
                    if(closed && j==count-1)ledge=-Abs(ledge);
                    V point=p+arm+drift+Y*(y+ledge); // Deformed world vertex, m.
                    rings[j,i]=closed?point:Confine(point);
                }
            }

            int sides=closed?6:5; // Exposed facet count.
            string stone=H(seed,90)>.51f?Ash:Rock; // Mineral colour.
            float stretch=.77f+.46f*H(seed,43); // Vertical texture multiplier.
            float shear=.14f*R(seed,44); // Horizontal drift per vertical repeat.
            float phaseU=H(seed,42)*4; // Horizontal texture origin, repeats.
            float phaseV=H(seed,45)*3; // Vertical texture origin, repeats.
            int last=count-1; // Summit ring index.
            bool lowerShelf=!coarse && turf && height>12 && H(seed,174)>.7f && shelves<185; // Lower fringe flag.
            if(lowerShelf)shelves++;
            bool upperShelf=!coarse && turf && height>16 && H(seed,175)>.7f && shelves<185; // Upper fringe flag.
            if(upperShelf)shelves++;

            for(int i=0;i<sides;i++) // i is a prism facet.
            {
                int k=(i+1)%6; // Next section vertex.
                V outward=Unit(V.Cross(shape[k]-shape[i],Y),f); // Facet unit normal.
                if(!closed && (i==0 || i==4))
                {
                    ReturnFace(rings,i==0?1:4,i==0?0:5,last,outward,stone);
                    continue;
                }

                float widthM=V.Distance(shape[i],shape[k]); // Facet width, m.
                float offset=phaseU+.13f*R(seed,i+121); // Texture offset, repeats.
                for(int j=0;j<last;j++) // j is a vertical panel.
                {
                    V a=rings[j,i],b=rings[j,k],c=rings[j+1,k],d=rings[j+1,i]; // Panel corners, m.
                    bool ledge=!coarse && (j==4 || j==7); // Fracture shelf flag.
                    bool green=ledge && turf && i>=1 && i<=3 && H(seed,160+j)>.68f; // Moss shelf flag.
                    string mat=j<2?Tide:stone; // Panel material key.
                    if(green)mat=Grass;
                    if(stained && j==last-2)mat=Birds;
                    if(turf && j==last-1)mat=Lip;
                    if(stained && !turf && j==last-1)mat=Birds;
                    if(ledge && !green && H(seed,j+176)>.61f)mat=Ash;

                    float size=Scale(mat); // Physical tile width, m.
                    float v0=a.Y*stretch/size+phaseV; // Lower texture ordinate, repeats.
                    float v1=d.Y*stretch/size+phaseV; // Upper texture ordinate, repeats.
                    if(mat==Birds)
                    {
                        v0=.88f-(height-a.Y)/size;
                        v1=.88f-(height-d.Y)/size;
                    }
                    if(mat==Lip){v0=.09f;v1=.91f;}
                    float slip=(!coarse && j>=5?.23f:0)+(!coarse && j>=8?.37f:0); // Fault UV displacement.
                    float u0=offset+v0*shear+slip,u1=offset+v1*shear+slip; // Left texture edge, repeats.
                    float lower=V.Distance(a,b)/size,upper=V.Distance(d,c)/size; // Panel widths, repeats.
                    UV A=new UV(u0,v0),B=new UV(u0+lower,v0); // Lower texture edge, repeats.
                    UV C=new UV(u1+upper,v1),D=new UV(u1,v1); // Upper texture edge, repeats.
                    V face=ledge?outward+Y*(V.Dot(outward,f)<0?-.6f:.6f):outward; // Desired visible direction. A shelf in front is an overhang behind.
                    bool fringe=i>=1 && i<=3 && ((j==3 && lowerShelf)||(j==6 && upperShelf)); // Sod fringe flag.

                    if(green)
                        Q(mat,a,b,c,d,face);
                    else if(fringe)
                        Fringe(mat,a,b,c,d,face,A,B,C,D,seed+j*19,i);
                    else
                    {
                        T(mat,a,b,c,face,A,B,C);
                        T(mat,a,c,d,face,A,C,D);
                    }

                    if(!coarse && i>=1 && i<=3 && (j==3 || j==6 || j==8) &&
                       H(seed*17+i,j+251)<.165f)
                        Flake(a,b,c,outward,seed*101+i*13+j,closed);
                }
                phaseU+=widthM/Scale(stone);
            }

            V centre=V.Zero; // Summit centre, m.
            for(int i=0;i<6;i++)centre+=rings[last,i]/6; // i is a summit corner.
            if(turf)centre+=Y*.19f;
            if(closed)centre.Y=height;
            string cap=turf?Grass:stained?Birds:stone; // Summit material.
            for(int i=0;i<6;i++) // i is a cap triangle.
            {
                V a=rings[last,i],b=rings[last,(i+1)%6]; // Summit edge, m.
                if(turf)
                {
                    V na=Unit(Y+(a-centre)*.12f,Y),nb=Unit(Y+(b-centre)*.12f,Y); // Turf normals.
                    T(cap,centre,a,b,Y,Project(centre,Y,cap),Project(a,Y,cap),Project(b,Y,cap),
                      Y,na,nb);
                }
                else Tri(cap,centre,a,b,Y);
            }

            if(stained && height>6)
            {
                int patches=1+(int)(H(seed,309)*3); // Summit patch count.
                for(int j=0;j<patches;j++) // j is a summit deposit index.
                {
                    int edge=1+(int)(H(seed,311+j)*3); // Exposed lip edge index.
                    Deposit(rings[last,edge],rings[last,edge+1],f,seed*17+j,closed);
                }
                if(!coarse && H(seed,319)>.29f)
                {
                    int ring=H(seed,320)<.5f?4:7; // Lower occupied ledge index.
                    Deposit(rings[ring,2],rings[ring,3],f,seed*31+9,closed);
                }
            }
        }

        // line is the ordered profile list. rear selects the recessed fracture rank.
        void OrganPipes(List<Station> line,bool rear)
        {
            for(int i=0;i<line.Count-1;i++) // i is the fracture interval.
            {
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                int seed=(rear?61000:11000)+(line[0].Island?30000:0)+i; // Variation index.
                Station s=Between(a,b,seed); // Column centre profile.
                if(s.Wall<.065f)continue;
                bool fine=!rear && a.Pitch<4.4f; // Every fracture is modelled near the harbour only.
                float bulk=Max(1,Min(1.7f,a.Pitch/(rear?5f:3.6f))); // Setback of broad columns against thin ones.
                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Alongshore and outward unit vectors.
                float width=V.Distance(a.Edge,b.Edge); // Fracture spacing, m.
                float d=s.Along; // Coastal chainage, m.
                float group=.47f+.26f*Sin(d*.079f+1.34f)+.19f*Sin(d*.153f-.68f)
                           +.13f*Cos(d*.291f); // Grouped erosion field, fraction.
                float broken=Ease(.27f,.76f,group); // Group incision, fraction.
                float joint=H(seed,57); // Local fracture selector, fraction.
                float fraction; // Height relative to the summit envelope.
                float setback; // Waterline axis setback, m.
                float retreat; // Summit recession, m.

                if(rear)
                {
                    float staircase=Ease(.36f,.82f,.5f+.29f*Sin(d*.107f-.71f)
                                   +.17f*Cos(d*.259f)); // Terrace field, fraction.
                    fraction=.93f-.29f*staircase+.084f*R(seed,62);
                    if(joint<.10f)fraction-=.18f;
                    setback=5.75f+1.7f*Sin(d*.11f)+1.18f*R(seed,61);
                    retreat=2.09f+3.68f*H(seed,63);
                    width*=.99f;
                }
                else
                {
                    float terrace=.5f+.5f*Sin(d*.196f+.53f); // Secondary terrace field, fraction.
                    fraction=.8f-.51f*broken+.076f*R(seed,62)+.087f*terrace;
                    if(joint<.145f)fraction*=.43f;
                    if(joint>.91f)fraction+=.14f;
                    setback=.48f+.99f*H(seed,61)+.82f*broken;
                    retreat=.47f+4.13f*H(seed,63)+1.32f*broken;
                }

                float height=Max(3.4f,Min(120,s.Crown*s.Wall*Max(.105f,fraction))); // Column height, m.
                V p=s.Edge-f*(setback*bulk); // Axis at sea level, m.
                float sway=1.64f*Sin(d*.052f)+1.08f*R(seed,64); // Lateral summit shift, m.
                V lean=(-f*retreat+t*sway)*Min(1,height/36); // Summit displacement, m.
                bool turf=height>7 && H(seed,65)<(rear?.73f:.58f+.29f*broken); // Vegetated shelf flag.
                bool birds=height>5 && .61f*Sin(d*.134f+.8f)+.39f*R(seed,66)>.22f; // Colony flag.
                Column(p,t,f,width,height,(rear?9.4f:6.7f)*bulk,lean,seed,false,!fine,turf,birds);
            }
        }

        // side selects the north or south wall. q is distance along its return, fraction.
        // rear selects the second rank. Result is the waterline axis, world m.
        static V ReturnPoint(int side,float q,bool rear)
        {
            float sign=side==0?1:-1; // Northing direction sign.
            float e=141-78*q-(side==1?6:0); // Chart easting, m.
            float bend=1-q; // Remaining distance fraction.
            float n=LightN+sign*(19.2f+25.3f*bend*bend*bend+
                    1.26f*Sin(q*7.1f+side*.74f)); // Chart northing, m.
            if(rear)
            {
                n+=sign*(6.9f+2.2f*Sin(q*4.4f));
                e-=2.5f;
            }
            return P(e,n);
        }

        // Fracture ranks wrap behind the sheds and expose the lighthouse against the sky.
        void HarbourButtresses()
        {
            for(int side=0;side<2;side++) // side selects the north or south return.
            for(int rank=0;rank<2;rank++) // rank selects the exposed or recessed row.
            {
                bool rear=rank==1; // Recessed row flag.
                int count=rear?19:24; // Number of prisms in this return.
                for(int i=0;i<count;i++) // i is a return-column index.
                {
                    int seed=17000+side*170+rank*60+i; // Variation index.
                    float q=(i+.5f)/count; // Distance along the return, fraction.
                    V a=ReturnPoint(side,(float)(i+side)/count,rear); // First joint, m.
                    V b=ReturnPoint(side,(float)(i+1-side)/count,rear); // Second joint, m.
                    V t=Unit(b-a,-X); // Joint tangent, unit vector.
                    V f=V.Cross(t,Y); // Harbour-facing unit normal.
                    V p=V.Lerp(a,b,.5f+.12f*R(seed,4))-f*(.57f+.63f*H(seed,5)); // Axis, m.
                    float group=.5f+.5f*Cos(q*12.7f+side*1.8f); // Terrace field, fraction.
                    float shoulder=Ease(.01f,.41f,q)*(1-.23f*Ease(.72f,1,q)); // Return profile fraction.
                    float height=rear?43+26*shoulder+6.7f*R(seed,6):
                                      19+30*shoulder+8.4f*group+5.2f*R(seed,6); // Prism height, m.
                    if(!rear && H(seed,11)<.19f)height*=.61f;
                    float width=V.Distance(a,b)*(.99f+.09f*H(seed,7)); // Prism width, m.
                    V lean=-f*(2.2f+3.3f*H(seed,8))+t*(1.1f*R(seed,9)); // Summit displacement, m.
                    Column(p,t,f,width,height,rear?10.6f:8.6f,lean,seed,false,true,
                           H(seed,12)>.27f,H(seed,13)>.51f);
                }
            }
        }

        // p is a block centre, m. a,b are horizontal unit axes.
        // w,d,h are half-width, half-depth and height, m. seed is a variation index.
        void Block(V p,V a,V b,float w,float d,float h,int seed)
        {
            const int count=5; // Fracture plane count.
            V[] lower=new V[count],upper=new V[count]; // Block corners, m.
            float phase=Turn*H(seed,103); // Block rotation, radians.
            V cap=Confine(p+Y*(h*.92f)); // Top centre, m.
            for(int i=0;i<count;i++) // i is a block corner.
            {
                float angle=phase+Turn*i/count+.19f*R(seed,i); // Corner angle, radians.
                V arm=(a*(Cos(angle)*w)+b*(Sin(angle)*d))*(.78f+.22f*H(seed,i+17)); // Offset, m.
                lower[i]=Confine(p+arm-Y*(h*.56f));
                upper[i]=Confine(p+arm*(.43f+.47f*H(seed,i+25))+Y*h*(.47f+.46f*H(seed,i+31)));
            }
            for(int i=0;i<count;i++) // i is a fracture facet.
            {
                int k=(i+1)%count; // Next corner index.
                V f=(lower[i]+lower[k])*.5f-p; // Outward direction.
                f.Y=0;
                string stone=H(seed,93)>.46f?Ash:Rock; // Mineral material.
                string side=p.Y+h<2.05f?Tide:stone; // Side material.
                Q(side,lower[i],lower[k],upper[k],upper[i],f);
                string top=p.Y+h>1.5f && H(seed,84)>.76f?Birds:side; // Upper material.
                Tri(top,cap,upper[i],upper[k],Y);
            }
        }

        // line is the shore profile list. pass selects the talus size class.
        void Talus(List<Station> line,int pass)
        {
            for(int i=0;i<line.Count-1;i++) // i is a shore interval.
            {
                int seed=70200+i+pass*20000; // Boulder variation index.
                Station a=line[i],b=line[i+1]; // Bounding profiles.
                V p=V.Lerp(a.Edge,b.Edge,.1f+.8f*H(seed,1)); // Initial centre, m.
                V en=ChartedWater.EN(p); // Chart position, m.
                if(en.X>124 && Abs(en.Z-300)<21)continue;
                float field=.5f+.5f*Sin(a.Along*.154f); // Rockfall grouping, fraction.
                if(pass==1 && H(seed,2)>.38f+.45f*field)continue;
                V t=Unit(b.Edge-a.Edge,X),f=V.Cross(t,Y); // Shore unit axes.
                float size=pass==0?.84f+1.85f*H(seed,3):.28f+.82f*H(seed,4); // Radius, m.
                float outward=pass==0?.71f+.7f*H(seed,5):1.56f+.42f*H(seed,6); // Projection, m.
                float h=size*(.85f+1.1f*H(seed,7))*(.78f+.48f*field); // Height, m.
                p+=f*outward+Y*(-.14f+.37f*R(seed,8));
                Block(p,t,f,size,size*.64f,h,seed);
            }
        }

        // s is a charted stack. Result is its outer prism count.
        static int OuterCount(ChartedWater.Stack s)=>
            Larger(18,(int)Ceiling(Turn*s.Radius/2.72f));

        // s is a charted stack. Result is the waterline collision outline, world m.
        public static V[] Rim(ChartedWater.Stack s)
        {
            int count=OuterCount(s)*4; // Waterline sample count.
            V[] ring=new V[count]; // Waterline positions, m.
            for(int i=0;i<count;i++) // i is a ring sample.
                ring[i]=s.Point+Rad(Turn*i/count)*s.Radius;
            return ring;
        }

        // s is a charted stack. seed is its deterministic variation index.
        // coarse leaves out the smaller fractures.
        void Needle(ChartedWater.Stack s,int seed,bool coarse)
        {
            V[] rim=Rim(s); // Exact-radius waterline, m.
            int n=rim.Length; // Waterline sample count.
            V[] toe=new V[n],inner=new V[n]; // Wave-cut apron rings, m.
            for(int i=0;i<n;i++) // i is a perimeter sample.
            {
                float angle=Turn*i/n; // Bearing, radians.
                V f=Rad(angle); // Radial unit vector.
                float h=.51f+1.53f*H(seed,i+110)+.32f*Sin(angle*5); // Intertidal height, m.
                toe[i]=s.Point+f*(s.Radius-.29f-.94f*H(seed,i+260))+Y*h;
                inner[i]=s.Point+f*(s.Radius*.45f)+Y*(3.1f+1.13f*R(seed,i+390));
            }

            for(int i=0;i<n;i++) // i is an apron interval.
            {
                int k=(i+1)%n; // Next sample index.
                V f=Rad(Turn*(i+.5f)/n); // Seaward unit normal.
                Q(Tide,rim[i]-Y*6.2f,rim[k]-Y*6.2f,rim[k],rim[i],f);
                Q(Tide,rim[i],rim[k],toe[k],toe[i],f+Y*.35f);
                Q(Ash,toe[i],toe[k],inner[k],inner[i],Y);
            }

            int outer=OuterCount(s); // Outer prism count.
            float azimuth=H(seed,19)*Turn; // Summit bearing, radians.
            V summit=Rad(azimuth)*(.18f*s.Radius); // Summit eccentricity, m.
            for(int band=0;band<3;band++) // band is a fracture rank.
            {
                float radius=band==0?s.Radius-2.13f:band==1?s.Radius*.52f:s.Radius*.238f; // Axis radius, m.
                int count=band==0?outer:band==1?Larger(10,(int)(outer*.55f)):
                                                   Larger(6,(int)(outer*.27f)); // Rank prism count.
                float width=Turn*radius/count; // Local joint pitch, m.
                float phase=H(seed,band+47)*Turn; // Rank rotation, radians.
                for(int i=0;i<count;i++) // i is a prism index.
                {
                    int id=seed+band*100+i; // Variation index.
                    float angle=phase+Turn*(i+.145f*R(id,600))/count; // Column bearing, radians.
                    V f=Rad(angle),t=Rad(angle+PI*.5f); // Radial and tangent unit vectors.
                    float ridge=.5f+.31f*Cos(angle-azimuth)+.19f*Sin(angle*3+phase); // Ridge field.
                    float fraction=band==0?.09f+.22f*H(id,601)+.19f*ridge:
                                   band==1?.28f+.26f*H(id,602)+.23f*ridge:
                                           .54f+.23f*H(id,603)+.19f*ridge; // Relative height.
                    float height=s.Tall*fraction; // Prism height, m.
                    V p=s.Point+f*radius; // Axis at sea level, m.
                    V lean=(summit-f*(radius*.29f))*fraction+t*(.39f*R(id,604)); // Summit shift, m.
                    float depth=band==0?4.2f:band==1?3.6f:3.1f; // Section depth, m.
                    Column(p,t,f,width*(1.04f+.13f*H(id,605)),height,depth,lean,id,
                           true,coarse || band==0,false,H(id,606)>.42f);
                }
            }

            V axis=Rad(azimuth+.47f); // Summit face unit normal.
            Column(s.Point,V.Cross(Y,axis),axis,2.54f,s.Tall,2.46f,summit,
                   seed+950,true,coarse,false,true);
            V companion=Rad(azimuth-1.21f); // Adjacent summit unit direction.
            Column(s.Point+companion*1.58f,V.Cross(Y,companion),companion,
                   2.06f,s.Tall*.905f,2.63f,summit*.84f,seed+951,true,coarse,false,true);
        }

        // p is a pile axis at sea level, m. r is its radius, m.
        // tall is how far it stands above the deck, m.
        void TimberPile(V p,float r,float tall=0)
        {
            Drum(Pile,p-Y*6.1f,r*1.08f,r,6.19f,10,false,false,false);
            Drum(Wood,p+Y*.09f,r,r*.98f,.35f+tall,10,tall>0,false,false);
        }

        // p is the bollard foot, m.
        void Bollard(V p)
        {
            Box(Steel,p+Y*.055f,.68f,.11f,.57f);
            Drum(Steel,p+Y*.1f,.19f,.16f,.43f,10);
            Drum(Steel,p+Y*.53f,.245f,.245f,.085f,10,true,true);
        }

        // The deck follows the unmodified chart polygon.
        void Quay()
        {
            V[] outline=NeedleSound.Pier; // Charted quay corners, world m.
            V a=outline[0]+Y*Deck,b=outline[1]+Y*Deck; // South corners, m.
            V c=outline[2]+Y*Deck,d=outline[3]+Y*Deck; // North corners, m.
            Q(Wood,a,b,c,d,Y);
            Q(Pile,a-Y*.16f,d-Y*.16f,c-Y*.16f,b-Y*.16f,-Y);

            for(int i=0;i<4;i++) // i is the deck edge index.
            {
                V l=outline[i]+Y*Deck,r=outline[(i+1)%4]+Y*Deck; // Edge endpoints, m.
                V f=(l+r)*.5f-P(171.84f,300); // Outward direction.
                f.Y=0;
                float length=V.Distance(l,r); // Edge length, m.
                Sheet(Wood,l-Y*.16f,r-Y*.16f,r,l,f,0,length/2.88f,0,.16f/2.88f);
            }

            for(int side=0;side<2;side++) // side selects a long edge.
            {
                float n=side==0?283.48f:316.52f; // Pile northing, m.
                float sign=side==0?-1:1; // Outward direction sign.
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
                    V q=P(213.02f,n+32.7f/7); // Next pile axis, m.
                    Beam(Pile,p-Y*1.2f,q+Y*.14f,.19f,.2f);
                }
            }
            Box(Pile,P(213.11f,300)+Y*.255f,.47f,.32f,33.6f);

            for(int row=0;row<2;row++) // row is an interior bearing line.
            for(int i=0;i<4;i++) // i is an interior pile index.
                TimberPile(P(149+i*16.5f,291+row*18),.25f);

            for(int i=0;i<5;i++) // i is a fender index.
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
                float n=284.96f+9.64f*i; // Timber centre northing, m.
                Box(Wood,P(212.97f,n)+Y*.735f,.33f,.27f,2.32f);
            }
        }

        // o is the opening centre, m. u,f are tangent and outward unit vectors.
        // w,h are dimensions, m. lit selects emissive glazing.
        void Window(V o,V u,V f,float w,float h,bool lit)
        {
            V p=o+f*.056f; // Glazing centre, m.
            Panel(lit?Lamp:Pane,p,u*(w*.5f),Y*(h*.5f),f);
            for(int j=0;j<2;j++) // j selects a frame edge.
            {
                float sign=j==0?-1:1; // Edge sign.
                Solid(White,p+u*(sign*w*.5f)+f*.036f,u*.048f,Y*(h*.5f+.055f),f*.046f);
                Solid(White,p+Y*(sign*h*.5f)+f*.036f,u*(w*.5f+.05f),Y*.047f,f*.046f);
            }
            Solid(White,p+f*.048f,u*.026f,Y*(h*.5f),f*.027f);
            Solid(White,p+f*.048f,u*(w*.5f),Y*.026f,f*.027f);
            Solid(Steel,p-Y*(h*.5f+.092f)+f*.09f,u*(w*.5f+.14f),Y*.038f,f*.12f);
        }

        // p is the door foot, m. u,f are tangent and outward unit vectors.
        // w,h are opening dimensions, m. sliding selects a warehouse door.
        void Door(V p,V u,V f,float w,float h,bool sliding)
        {
            V o=p+Y*(h*.5f)+f*.07f; // Door centre, m.
            Solid(sliding?Pile:Wood,o,u*(w*.5f),Y*(h*.5f),f*.055f);
            for(int j=0;j<2;j++) // j selects a jamb.
            {
                float sign=j==0?-1:1; // Jamb direction sign.
                Solid(White,o+u*(sign*(w*.5f+.067f))+f*.06f,
                      u*.064f,Y*(h*.5f+.09f),f*.075f);
            }
            Solid(Steel,o+Y*(h*.5f+.14f)+f*.11f,u*(w*.5f+.36f),Y*.08f,f*.11f);
            if(sliding)
            {
                Solid(Wood,o+f*.09f,u*.054f,Y*(h*.5f),f*.047f);
                for(int j=0;j<2;j++) // j selects a diagonal brace.
                {
                    float sign=j==0?-1:1; // Brace direction sign.
                    Beam(Wood,o+f*.13f-Y*(h*.42f)+u*(sign*w*.04f),
                              o+f*.13f+Y*(h*.42f)+u*(sign*w*.45f),.115f,.072f);
                }
            }
            Solid(Steel,o+u*(w*.19f)-Y*(h*.17f)+f*.15f,u*.035f,Y*.19f,f*.046f);
        }

        // p is the wall mounting point, m. f is an outward unit vector.
        void WallLamp(V p,V f)
        {
            V o=p+f*.56f; // Shade centre, m.
            Beam(Steel,p+Y*.15f,o+Y*.15f,.068f,.068f);
            Drum(Steel,o,.34f,.09f,.21f,10,true,true);
            Drum(Lamp,o-Y*.28f,.178f,.21f,.28f,10,true,true);
            Drum(Steel,o-Y*.318f,.185f,.185f,.038f,8);
        }

        // e,n are chart coordinates, m. axis is the ridge unit vector.
        // length,width,wall,rise are dimensions, m. seed selects building variation.
        void Shed(float e,float n,V axis,float length,float width,float wall,float rise,int seed)
        {
            V o=P(e,n)+Y*Deck; // Floor centre, m.
            V u=V.Cross(Y,axis); // Cross-ridge unit axis.
            float x=width*.5f,z=length*.5f; // Half spans, m.
            float roofWidth=x+.39f,roofLength=z+.48f; // Roof half spans, m.
            float pitch=rise/x; // Roof gradient, m/m.
            float edgeHeight=wall-.39f*pitch; // Eave elevation above floor, m.
            float ridge=wall+rise; // Ridge height above floor, m.

            for(int j=0;j<2;j++) // j selects a long wall.
            {
                float sign=j==0?-1:1; // Side sign.
                V f=u*sign; // Outward unit normal.
                V centre=o+f*x; // Wall foot, m.
                float phase=H(seed,j+91); // Horizontal siding phase, repeats.
                Sheet(Red,centre-axis*z,centre+axis*z,centre+axis*z+Y*wall,
                      centre-axis*z+Y*wall,f,phase,phase+length/Scale(Red),0,wall/Scale(Red));
                Solid(Pile,centre+Y*.18f+f*.045f,axis*z,Y*.18f,f*.065f);
                Solid(White,centre+Y*(wall-.09f)+f*.055f,axis*z,Y*.088f,f*.068f);
                int windows=length>18?4:3; // Window bay count.
                for(int i=0;i<windows;i++) // i is a window bay index.
                {
                    float at=length*((i+.5f)/windows-.5f); // Ridge coordinate, m.
                    if(f.X>.5f && i==1)
                    {
                        Door(centre+axis*at,axis,f,2.75f,3.1f,true);
                        WallLamp(centre+axis*(at+1.75f)+Y*3.48f,f);
                    }
                    else
                        Window(centre+axis*at+Y*(wall*.54f),axis,f,1.38f,1.5f,
                               H(seed,i+j*20)>.71f);
                }

                V low=o+f*roofWidth+Y*edgeHeight; // Eave centre, m.
                V high=o+Y*ridge; // Ridge centre, m.
                V normal=Unit(Y+f*pitch,Y); // Roof unit normal.
                float slope=V.Distance(low,high); // Roof slope length, m.
                Sheet(Roof,low-axis*roofLength,low+axis*roofLength,
                      high+axis*roofLength,high-axis*roofLength,normal,
                      phase,phase+2*roofLength/Scale(Roof),0,slope/Scale(Roof));
                Sheet(Pile,low-axis*roofLength-Y*.11f,low+axis*roofLength-Y*.11f,
                      high+axis*roofLength-Y*.11f,high-axis*roofLength-Y*.11f,
                      -normal,0,2*roofLength/2.88f,0,slope/2.88f);
                Beam(Steel,low-axis*roofLength,low+axis*roofLength,.16f,.17f);
                int seams=(int)Floor(length/2.75f); // Roof overlap count.
                for(int i=1;i<=seams;i++) // i is a sheet overlap index.
                {
                    float along=-z+i*length/(seams+1); // Ridge coordinate, m.
                    Beam(Roof,low+axis*along+normal*.028f,high+axis*along+normal*.028f,.045f,.04f);
                }
                V pipe=centre+axis*(z-.28f)+f*.21f; // Downpipe foot, m.
                Drum(Steel,pipe+Y*.1f,.072f,.072f,wall-.16f,8,false);
            }

            for(int j=0;j<2;j++) // j selects a gable.
            {
                float sign=j==0?-1:1; // Gable sign.
                V f=axis*sign; // Gable unit normal.
                V centre=o+f*z; // Gable foot, m.
                V left=centre-u*x+Y*wall,right=centre+u*x+Y*wall; // Wall top corners, m.
                V apex=centre+Y*ridge; // Gable apex, m.
                float k=Scale(Red); // Sheet repeat width, m.
                Sheet(Red,centre-u*x,centre+u*x,right,left,f,0,width/k,0,wall/k);
                T(Red,left,right,apex,f,new UV(0,wall/k),new UV(width/k,wall/k),
                  new UV(x/k,ridge/k));
                for(int side=0;side<2;side++) // side selects a corner post.
                {
                    float direction=side==0?-1:1; // Corner sign.
                    V corner=centre+u*(x*direction); // Corner foot, m.
                    Solid(White,corner+Y*(wall*.5f),u*.095f,Y*(wall*.5f),f*.095f);
                    Beam(White,o+f*roofLength+u*(roofWidth*direction)+Y*edgeHeight,
                         o+f*roofLength+Y*ridge,.15f,.17f);
                }
                Door(centre-u*(x*.19f),u,f,3.1f,3.45f,true);
                Window(centre+u*(x*.59f)+Y*2.56f,u,f,1.23f,1.47f,H(seed,j+40)>.64f);
                Window(centre+Y*(wall+rise*.34f),u,f,1.02f,1.17f,false);
                if(f.X>-.1f)WallLamp(centre-u*(x*.19f+1.95f)+Y*3.84f,f);
            }

            Beam(Steel,o-axis*roofLength+Y*ridge,o+axis*roofLength+Y*ridge,.235f,.21f);
            V stack=o-axis*(length*.22f)+u*(width*.17f)+Y*(ridge-rise*.34f-.18f); // Flue foot, m.
            Drum(Steel,stack,.207f,.207f,2.46f,12);
            Drum(Steel,stack+Y*2.46f,.27f,.27f,.11f,12,true,true);
            Drum(Roof,stack,.36f,.23f,.46f,10);
        }

        // Lower service building in the gap between the two main sheds.
        void Store()
        {
            V p=P(161.1f,297.55f)+Y*Deck; // Service building floor centre, m.
            float half=3.05f; // Half-width, m.
            float depth=4.8f; // Half-depth, m.
            V front=p+X*depth; // East wall foot, m.
            V back=p-X*depth; // West wall foot, m.
            V top=front+Y*3.38f; // Front roof edge, m.
            V high=back+Y*4.45f; // Rear roof edge, m.
            Sheet(Red,front-Z*half,front+Z*half,top+Z*half,top-Z*half,X,
                  0,2*half/Scale(Red),0,3.38f/Scale(Red));
            for(int i=0;i<2;i++) // i is a side wall index.
            {
                float sign=i==0?-1:1; // Side direction sign.
                V edge=Z*(sign*half); // Side offset, m.
                Q(Red,front+edge,back+edge,high+edge,top+edge,edge);
                Beam(White,front+edge,top+edge,.13f,.13f);
            }
            Q(Red,back-Z*half,back+Z*half,high+Z*half,high-Z*half,-X);
            Sheet(Roof,top+X*.29f-Z*3.28f,top+X*.29f+Z*3.28f,
                  high-X*.29f+Z*3.28f,high-X*.29f-Z*3.28f,Y,
                  0,6.56f/Scale(Roof),0,10.18f/Scale(Roof));
            Beam(Steel,top+X*.29f-Z*3.28f,top+X*.29f+Z*3.28f,.17f,.17f);
            Door(front-Z*.8f,Z,X,1.78f,2.59f,false);
            Window(front+Z*1.56f+Y*1.96f,Z,X,1.13f,1.05f,true);
            WallLamp(front-Z*2.16f+Y*2.95f,X);
        }

        // p is the crate foot, m. w,d,h are dimensions, m. seed is a variation index.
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

        // p is the mast foot, m. f is the arm unit direction.
        void YardLight(V p,V f)
        {
            Drum(Steel,p,.135f,.083f,5.85f,10);
            Drum(Pile,p,.23f,.19f,.32f,10);
            V arm=p+Y*5.67f+f*1.08f; // Lantern suspension, m.
            Beam(Steel,p+Y*5.67f,arm,.105f,.105f);
            Beam(Steel,p+Y*4.98f,arm-f*.21f,.062f,.062f);
            Drum(Steel,arm-Y*.23f,.41f,.13f,.23f,12,true,true);
            Drum(Lamp,arm-Y*.49f,.29f,.33f,.26f,12,true,true);
        }

        // p is the buoy foot, m. seed selects its scale.
        void Float(V p,int seed)
        {
            float radius=.23f+.075f*H(seed,7); // Maximum float radius, m.
            Drum(Orange,p,.42f*radius,radius,.24f,12,false);
            Drum(Orange,p+Y*.24f,radius,radius*.94f,.19f,12,false);
            Drum(White,p+Y*.43f,radius*.94f,radius*.81f,.1f,12,false);
            Drum(Orange,p+Y*.53f,radius*.81f,radius*.27f,.18f,12);
            Drum(Steel,p+Y*.71f,.041f,.041f,.093f,8);
        }

        // Working quay, buildings, lights and fishing equipment.
        void Works()
        {
            Quay();
            Shed(179,290.2f,X,22.4f,11.3f,6.15f,3.62f,400);
            Shed(183.2f,308.35f,Z,14.2f,12.6f,5.72f,3.08f,500);
            Shed(156.4f,307.3f,X,15.8f,12.9f,4.8f,2.64f,600);
            Store();

            for(int i=0;i<12;i++) // i is a cargo position.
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

            for(int i=0;i<4;i++) // i is a rope coil index.
            {
                V p=P(208.6f,289.8f+i*6.5f)+Y*(Deck+.047f); // Coil centre, m.
                for(int j=0;j<2;j++) // j is a turn of rope.
                    Ring(Rope,p,X,Z,.27f+j*.091f,.044f,12,4);
            }
            for(int i=0;i<6;i++) // i is a stored float index.
                Float(P(195.3f+(i%3)*.69f,310.5f+(i/3)*.73f)+Y*Deck,970+i);
        }

        // Lighthouse and its exposed rock foundation.
        void Lighthouse()
        {
            V p=P(LightE,LightN); // Tower axis at sea level, m.
            V basePoint=p+Y*Plinth; // Tower footing, m.
            const int sides=32; // Tower revolution segments.

            Drum(Rock,p+Y*6.1f,6.12f,5.08f,Plinth-6.49f,sides);
            Drum(Steel,basePoint-Y*.39f,5.1f,5.1f,.39f,sides,true,true);
            Drum(White,basePoint,3.73f,3.56f,1.13f,sides);
            Drum(White,basePoint+Y*1.13f,3.56f,2.17f,16.28f,sides);
            Drum(Steel,basePoint+Y*17.41f,2.19f,2.24f,.29f,sides);
            Drum(White,basePoint+Y*17.7f,2.24f,2.81f,.67f,sides);
            Drum(Steel,basePoint+Y*18.37f,3.13f,3.13f,.32f,sides,true,true);
            Drum(White,basePoint+Y*18.69f,1.91f,1.91f,.68f,24);
            Drum(Steel,basePoint+Y*19.37f,2.02f,2.02f,.16f,24,true,true);

            for(int i=0;i<16;i++) // i is a gallery post index.
            {
                V f=Rad(Turn*i/16); // Radial unit vector.
                V q=basePoint+f*2.96f+Y*18.68f; // Post foot, m.
                Drum(Steel,q,.043f,.041f,1.14f,6,false);
            }
            Ring(Steel,basePoint+Y*19.79f,X,Z,2.96f,.054f,32,5);
            Ring(Steel,basePoint+Y*19.25f,X,Z,2.96f,.033f,32,5);

            Drum(Lamp,basePoint+Y*19.53f,1.47f,1.47f,2.24f,24,true,true);
            for(int i=0;i<12;i++) // i is a lantern mullion index.
            {
                V f=Rad(Turn*i/12); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=basePoint+f*1.67f+Y*20.65f; // Mullion centre, m.
                Solid(Steel,q,t*.055f,Y*1.18f,f*.075f);
            }

            Drum(Steel,basePoint+Y*21.77f,1.96f,1.96f,.17f,24,true,true);
            Drum(Steel,basePoint+Y*21.94f,2.12f,1.49f,.49f,24,true,true);
            Drum(Steel,basePoint+Y*22.43f,1.49f,.64f,.53f,24);
            Drum(Steel,basePoint+Y*22.96f,.64f,.24f,.18f,20);
            Drum(Steel,basePoint+Y*23.14f,.15f,.076f,1.19f,10);

            for(int i=0;i<3;i++) // i is a tower window index.
            {
                float h=4.75f+i*4.23f; // Window elevation above footing, m.
                V f=Rad(PI*.5f+(i%2==0?.18f:-.32f)); // Window outward unit normal.
                V t=V.Cross(Y,f); // Window horizontal unit axis.
                float radius=3.56f-(h-1.13f)*1.39f/16.28f; // Tower radius, m.
                V q=basePoint+Y*h+f*(radius+.064f); // Opening centre, m.
                Solid(Steel,q,t*.32f,Y*.68f,f*.091f);
                Panel(Pane,q+f*.1f,t*.235f,Y*.575f,f);
                Solid(White,q-Y*.72f+f*.09f,t*.4f,Y*.065f,f*.155f);
            }
            Door(basePoint+X*3.62f,Z,X,1.31f,2.42f,false);

            for(int i=0;i<17;i++) // i is a foundation boulder index.
            {
                V f=Rad(Turn*i/17); // Radial unit vector.
                V t=V.Cross(Y,f); // Tangential unit vector.
                V q=p+f*(5.4f+2.8f*H(i,101))+Y*(Plinth-2.19f+.48f*R(i,102)); // Block centre, m.
                Block(q,t,f,1.47f+.64f*H(i,103),1.57f,1.87f,49000+i);
            }
        }

        public NeedleArt()
        {
            List<Station> front=Stations(Path,false,71,false); // Exposed fracture profiles.
            Mainland(front);
            OrganPipes(Stations(Path,false,4071,true),true);
            OrganPipes(front,false);
            HarbourButtresses();
            Talus(front,0);
            Talus(front,1);

            V[] shore=NeedleSound.Map.Land[2]; // Island waterline, world m.
            var loop=new V[shore.Length+1]; // The same, closed, land on the same side as the mainland's.
            for(int i=0;i<loop.Length;i++)loop[i]=shore[(shore.Length-i)%shore.Length]; // i is an island vertex.
            List<Station> isle=Stations(loop,true,8071,false); // Island profiles.
            Mainland(isle);
            OrganPipes(Stations(loop,true,12071,true),true);
            OrganPipes(isle,false);
            Talus(isle,0);

            ChartedWater.Stack[] stacks=NeedleSound.Map.Stacks; // Charted needles.
            for(int i=0;i<stacks.Length;i++)Needle(stacks[i],310000+i*1000,i>0); // i is a needle index.
            Lighthouse();
            Works();
            open.Clear();
        }

        // Periodic physically based materials. Colour is sRGB. Normal and Mask are linear.
        public sealed class Maps
        {
            public const int Size=1024; // Texture side length, pixels.
            public readonly byte[] Colour=new byte[Size*Size*4]; // Albedo RGBA, bytes.
            public readonly byte[] Normal=new byte[Size*Size*4]; // Tangent-space normal RGBA, bytes.
            public readonly byte[] Mask=new byte[Size*Size*4]; // Metal, AO, unused, smoothness, bytes.

            // x is a normalised channel. Result is an eight-bit sample.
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

            // x is a periodic phase. Result is boundary distance, cycles.
            static float Seam(float x)=>Abs(Frac(x+.5f)-.5f);

            // r,g,b are sRGB byte values. Result is normalised sRGB.
            static V RGB(float r,float g,float b)=>new V(r,g,b)/255;

            // Periodic noise fields shared by all materials.
            static class Fields
            {
                internal static readonly float[] Broad=new float[Size*Size]; // Large noise, fraction.
                internal static readonly float[] Mid=new float[Size*Size]; // Medium noise, fraction.
                internal static readonly float[] Fine=new float[Size*Size]; // Fine noise, fraction.
                internal static readonly float[] Grit=new float[Size*Size]; // Grain, fraction.
                internal static readonly float[] Rain=new float[Size*Size]; // Vertical runoff, fraction.
                internal static readonly float[] Vein=new float[Size*Size]; // Mineral field, fraction.
                internal static readonly float[] Warp=new float[Size*Size]; // Fracture warp, fraction.

                static Fields()
                {
                    for(int j=0;j<Size;j++) // j is the texture row, pixels.
                    for(int i=0;i<Size;i++) // i is the texture column, pixels.
                    {
                        int q=j*Size+i; // Pixel index.
                        float u=(i+.5f)/Size,v=(j+.5f)/Size; // Texel centre, repeats.
                        float w=Noise(u,v,7,9); // First distortion field, fraction.
                        float z=Noise(u+.31f,v+.12f,11,8); // Second distortion field, fraction.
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

                const int n=Size; // Tile width, pixels.
                float[] relief=new float[n*n]; // Physical surface relief, m.
                float scale=Scale(surface); // Physical tile width, m.

                for(int j=0;j<n;j++) // j is the texture row, pixels.
                for(int i=0;i<n;i++) // i is the texture column, pixels.
                {
                    int q=j*n+i,k=q*4; // Pixel and byte indices.
                    float u=(i+.5f)/n,v=(j+.5f)/n; // Texel centre, repeats.
                    float broad=Fields.Broad[q],mid=Fields.Mid[q]; // Large and medium variation, fractions.
                    float fine=Fields.Fine[q],grit=Fields.Grit[q]; // Fine variation and grain, fractions.
                    float rain=Fields.Rain[q],vein=Fields.Vein[q]; // Wash and mineral fields, fractions.
                    float bend=Fields.Warp[q]; // Large distortion field, fraction.
                    float grain=.33f*broad+.27f*mid+.24f*fine+.16f*grit; // Composite grain, fraction.
                    float metallic=0,ao=1,smooth=.28f; // Mask channels, fractions.
                    float height=0; // Physical displacement, m.
                    V colour=V.Zero; // Albedo, normalised sRGB.

                    switch(surface)
                    {
                        case Rock:
                        case Ash:
                        case Tide:
                        case Birds:
                        {
                            bool grey=surface==Ash; // Weathered stone flag.
                            float a=grey?v:u,b=grey?u:v; // Mineral coordinates, repeats.
                            float warp=.033f*(bend-.5f)+.017f*(mid-.5f)+.006f*(fine-.5f); // Distortion, repeats.
                            float flute=Noise(u+warp,v,91,13); // Vertical grooves, fraction.
                            float chip=Noise(a+.028f*vein,b+warp,47,61); // Fracture chips, fraction.
                            float bed=Noise(u+.014f*bend,v+warp,11,97); // Bedding variation, fraction.
                            float flake=Noise(a+.013f*mid,b+.011f*vein,172,163); // Fine chips, fraction.
                            float fault=Seam(7*v+.51f*vein+.16f*mid+.051f*fine); // Bed joint distance, cycles.
                            float fissure=Seam(11*u+.59f*bend+.25f*vein+.058f*fine); // Fissure distance, cycles.
                            float crack=(1-Ease(.005f,.036f,fault))*Ease(.34f,.66f,mid); // Broken bed, fraction.
                            float split=(1-Ease(.004f,.034f,fissure))*Ease(.43f,.71f,vein); // Fine fissure, fraction.
                            float pits=Ease(.64f,.9f,chip*.53f+flake*.27f+fine*.2f); // Vesicles, fraction.
                            float wash=Ease(.43f,.77f,rain+.18f*(bend-.5f)); // Damp runoff, fraction.
                            float quartz=(1-Ease(.007f,.028f,Seam(4*a+3*b+.92f*vein+.16f*mid)))
                                         *Ease(.59f,.82f,mid); // Mineral threads, fraction.
                            float oxide=Ease(.66f,.85f,.42f*vein+.35f*rain+.23f*chip); // Iron leaching, fraction.
                            float value=.5f+.25f*broad+.17f*mid+.14f*flute+.16f*bed+
                                        .13f*flake+.11f*grit-.2f*wash-.32f*crack-.26f*split-.16f*pits; // Brightness.
                            V dark=grey?RGB(59,65,71):RGB(48,55,64); // Dark mineral colour, sRGB.
                            V light=grey?RGB(85,89,89):RGB(76,80,83); // Pale mineral colour, sRGB.
                            colour=V.Lerp(dark,light,vein)*value;
                            colour+=RGB(43,41,37)*quartz;
                            colour=V.Lerp(colour,RGB(104,79,52),oxide*.36f);
                            height=.046f*(broad-.5f)+.031f*(vein-.5f)+.024f*(flute-.5f)
                                  +.023f*(chip-.5f)+.016f*(bed-.5f)+.011f*(flake-.5f)
                                  +.0052f*(fine-.5f)+.0028f*(grit-.5f)
                                  -.025f*crack-.019f*split-.014f*pits;
                            ao=1-.45f*crack-.37f*split-.22f*pits;
                            smooth=.15f+.12f*bed+.22f*wash;

                            if(surface==Tide)
                            {
                                float kelp=Ease(.49f,.75f,.49f*vein+.29f*rain+.22f*fine); // Algal film.
                                colour=V.Lerp(colour*.69f,RGB(43,51,37)*(.67f+.49f*grain),kelp*.76f);
                                smooth=.49f+.32f*rain-.1f*pits;
                                height*=.78f;
                            }

                            if(surface==Birds)
                            {
                                float flow=Noise(u+.008f*vein,v,157,7); // Narrow chalk trails.
                                float colony=Noise(u+.028f*bend,v+.019f*mid,17,13); // Colony distribution.
                                float flecks=Noise(u+.013f*vein,v+.01f*mid,93,108); // Local flecks.
                                float chalk=Ease(.56f,.76f,.46f*colony+.21f*rain+.18f*flow+.15f*grit); // Deposit density.
                                float centre=.77f+.11f*(vein-.5f); // Occupied ledge, repeats.
                                float concentrated=1-Ease(.03f,.22f,Abs(v-centre)); // Ledge concentration.
                                float drip=Ease(.61f,.81f,.68f*flow+.32f*rain); // Runoff streaks.
                                float speck=Ease(.64f,.84f,.53f*flecks+.28f*colony+.19f*grit); // Chalk flecks.
                                float stain=Sat(1.5f*chalk*(.42f+.84f*concentrated)+
                                                1.6f*speck*(.35f+concentrated)+
                                                .75f*drip*Ease(.23f,.7f,v)*(1-Ease(.83f,.96f,v))); // Total coverage.
                                colour=V.Lerp(colour,RGB(228,227,214)*(.86f+.2f*grain),stain);
                                height+=stain*.0046f;
                                smooth=Mix(smooth,.17f,stain);
                            }
                            break;
                        }

                        case Grass:
                        case Lip:
                        {
                            float moss=Noise(u+.05f*mid,v+.044f*broad,29,31); // Moss cushions.
                            float blades=Noise(u+.014f*vein,v,259,97); // Individual grass fibres.
                            float soil=Ease(.58f,.84f,.47f*vein+.31f*mid+.22f*grit); // Exposed peat.
                            float straw=Ease(.42f,.72f,.45f*broad+.31f*blades+.24f*fine); // Wind-burnt grass.
                            colour=V.Lerp(RGB(62,73,41),RGB(104,103,60),straw*.8f);
                            colour=V.Lerp(colour,RGB(61,56,41),soil*.7f);
                            colour*=.69f+.31f*moss+.24f*blades+.17f*grit;
                            height=.039f*(moss-.5f)+.019f*(mid-.5f)+.011f*(blades-.5f)
                                  +.006f*(grit-.5f)-.015f*soil;
                            ao=.75f+.25f*moss;
                            smooth=.14f+.13f*rain;

                            if(surface==Lip)
                            {
                                float edge=.37f+.34f*(vein-.5f)+.25f*(blades-.5f); // Ragged boundary, repeats.
                                float cover=Ease(edge-.07f,edge+.07f,v)*(1-Ease(.93f,1,v)); // Turf coverage.
                                V peat=V.Lerp(RGB(47,48,43),RGB(83,68,43),moss); // Rooted peat, sRGB.
                                colour=V.Lerp(peat*(.74f+.49f*grain),colour,cover);
                                height+=.014f*cover;
                            }
                            break;
                        }

                        case Red:
                        case Roof:
                        {
                            float phase=30*u; // Corrugation phase, cycles.
                            float wave=.5f+.5f*Cos(Turn*phase); // Corrugation profile.
                            float lap=1-Ease(.006f,.03f,Seam(3*u)); // Sheet overlap.
                            float joint=1-Ease(.003f,.016f,Seam(v)); // Horizontal joint.
                            float dx=Seam(6*u),dy=Seam(4*v); // Fastener offsets, cycles.
                            float bolt=1-Ease(.00042f,.0023f,dx*dx+dy*dy); // Fastener coverage.
                            float edge=Max(lap,joint); // Edge exposure.
                            float streak=Noise(u+.004f*mid,v,137,6); // Rust runoff.
                            float rust=Ease(.6f,.82f,.31f*rain+.23f*vein+.17f*mid+.09f*grit+
                                            .11f*streak+.16f*edge+.061f*(1-wave)); // Rust coverage.
                            float faded=Ease(.34f,.8f,.35f*broad+.38f*rain+.27f*streak); // Paint fading.
                            V paint=surface==Red?V.Lerp(RGB(118,44,35),RGB(154,65,51),faded):
                                                V.Lerp(RGB(78,84,88),RGB(129,129,120),faded); // Sheet colour.
                            colour=paint*(.82f+.12f*wave+.064f*mid+.055f*grit-.11f*joint);
                            colour=V.Lerp(colour,RGB(126,67,38)*(.69f+.54f*grain),rust);
                            colour=V.Lerp(colour,RGB(82,80,72),bolt);
                            height=.019f*wave+.0025f*lap+.0017f*joint+.0028f*bolt
                                  +.0007f*(grit-.5f)+.0012f*rust;
                            metallic=(surface==Roof?.59f:.055f)*(1-rust);
                            metallic=Mix(metallic,.78f,bolt);
                            ao=1-.12f*edge-.075f*(1-wave);
                            smooth=.31f+.19f*wave+.09f*rain-.24f*rust;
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
                            V timber=surface==Wood?V.Lerp(RGB(106,85,62),RGB(163,145,118),bleach):
                                                   V.Lerp(RGB(48,41,34),RGB(85,76,61),bleach); // Timber colour.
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
                            colour=RGB(225,222,207)*(.88f+.10f*broad+.05f*grit-.17f*leak-.04f*course);
                            colour=V.Lerp(colour,RGB(133,126,109),spall);
                            height=.004f*(mid-.5f)+.002f*(fine-.5f)+.0015f*(grit-.5f)
                                  -.003f*spall-.001f*course;
                            ao=1-.14f*spall;
                            smooth=.19f+.12f*rain;
                            break;
                        }

                        case Chalk:
                        {
                            colour=RGB(218,218,205)*(.85f+.23f*grain);
                            height=.0023f*(fine-.5f)+.001f*(grit-.5f);
                            smooth=.14f+.08f*rain;
                            break;
                        }

                        case Steel:
                        {
                            float rust=Ease(.59f,.81f,.37f*rain+.29f*vein+.22f*mid+.12f*grit); // Rust coverage.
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
                            V paint=surface==Gear?RGB(48,104,105):RGB(206,78,32); // Equipment colour, sRGB.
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

                float dz=2*scale/n; // Physical distance across derivative samples, m.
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
