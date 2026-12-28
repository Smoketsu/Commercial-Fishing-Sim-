using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Seward's land around the harbor: slopes and mountains, shore, homes and trees. Real heights and streets, see Docs/Sounding.md.
    // SoundingArt builds the docks, floats, boats, rock arms and the buildings near the water.
    // Hull world metres. East is +X, north is +Z, up is +Y. Height 0 is high water.
    public sealed partial class SoundingLand
    {
        const string Near="LandNear",Far="LandFar",Rock="ShoreRock",Stone="ShoreStone",Tree="Spruce",Wall="HomeWall",Roof="HomeRoof";
        public static readonly string[] Surfaces={Near,Far,Rock,Stone,Tree,Wall,Roof};
        public sealed class Piece
        {
            public string Surface;                             // One of Surfaces, or SoundingArt.Lamp for a lit window.
            public string Group="Fixed";                       // Stands on the seabed, like SoundingArt's Fixed.
            public readonly List<V> Points=new List<V>();      // Three for each triangle, world metres.
            public readonly List<V> Normals=new List<V>();     // Shading directions, one for each point.
            public readonly List<UV> Uv=new List<UV>();        // Texture places, one for each point.
        }
        public readonly List<Piece> Pieces=new List<Piece>();

        // Unpacks one table of SoundingLand.Data.cs or NoioBay.Data.cs.
        internal static byte[] Bytes(string text)
        {
            using var from=new DeflateStream(new MemoryStream(Convert.FromBase64String(text)),CompressionMode.Decompress);
            using var to=new MemoryStream();
            from.CopyTo(to);return to.ToArray();
        }
        static int[] Shorts(string text)
        {
            var b=Bytes(text);var o=new int[b.Length/2];
            for(int i=0;i<o.Length;i++)o[i]=b[2*i]|b[2*i+1]<<8;
            return o;
        }
        // Triangle corners are stored as steps from the corner before.
        static int[] Corners(string text)
        {
            var b=Bytes(text);var o=new int[b.Length/4];int at=0;
            for(int i=0;i<o.Length;i++)o[i]=at+=b[4*i]|b[4*i+1]<<8|b[4*i+2]<<16|b[4*i+3]<<24;
            return o;
        }
        static V At(float e,float n,float up){V p=SoundingWater.P(e,n);p.Y=up;return p;} // Chart metres and height to a world point.
        static float Up(int v)=>v*.05f-100;                                              // Stored height to metres.
        // Same pseudo random number, 0 to 1, for the same whole numbers.
        static float Dice(int a,int b){uint h=(uint)(a*374761393+b*668265263);h=(h^h>>13)*1274126177;return ((h^h>>16)&0xffffff)/16777216f;}

        Piece Add(string surface){var p=new Piece{Surface=surface};Pieces.Add(p);return p;}
        // One triangle. Its visible side is the one Cross(b-a,c-a) points to.
        static void Tri(Piece p,V a,V b,V c,V na,V nb,V nc,UV ua,UV ub,UV uc)
        {
            p.Points.Add(a);p.Points.Add(b);p.Points.Add(c);
            p.Normals.Add(na);p.Normals.Add(nb);p.Normals.Add(nc);
            p.Uv.Add(ua);p.Uv.Add(ub);p.Uv.Add(uc);
        }
        static void Quad(Piece p,V a,V b,V c,V d,UV ua,UV ub,UV uc,UV ud)
        {
            V n=V.Normalize(V.Cross(b-a,c-a));
            Tri(p,a,b,c,n,n,n,ua,ub,uc);Tri(p,a,c,d,n,n,n,ua,uc,ud);
        }

        public SoundingLand(){Ground(Near,NearPoint,NearFace,NearE,NearN,NearSize,.1f);Ground(Far,FarPoint,FarFace,FarE,FarN,FarSize,.5f);Shores();Town();Forest();Canopy();}

        // One height map. step: metres in one stored position step. Split in squares, so the game can skip what is out of sight.
        void Ground(string surface,string points,string faces,float e,float n,float size,float step)
        {
            int[] q=Shorts(points),f=Corners(faces);
            var p=new V[q.Length/3];var up=new V[p.Length];var uv=new UV[p.Length]; // Corners, their shading directions and texture places.
            for(int i=0;i<p.Length;i++)
            {
                p[i]=At(e+q[3*i]*step,n+q[3*i+1]*step,Up(q[3*i+2]));
                uv[i]=new UV(q[3*i]*step/size,q[3*i+1]*step/size);
            }
            for(int i=0;i<f.Length;i+=3)
            {
                V c=V.Cross(p[f[i+1]]-p[f[i]],p[f[i+2]]-p[f[i]]); // Longer for bigger triangles, so those count more.
                for(int k=0;k<3;k++)up[f[i+k]]+=c;
            }
            const int cut=4;                    // Squares along one side.
            var parts=new Piece[cut*cut];
            for(int i=0;i<f.Length;i+=3)
            {
                UV m=(uv[f[i]]+uv[f[i+1]]+uv[f[i+2]])/3; // Middle of the triangle on the map, 0 to 1.
                int k=Math.Clamp((int)(m.X*cut),0,cut-1)+cut*Math.Clamp((int)(m.Y*cut),0,cut-1);
                parts[k]??=Add(surface);
                int a=f[i],b=f[i+1],c=f[i+2];
                Tri(parts[k],p[a],p[b],p[c],V.Normalize(up[a]),V.Normalize(up[b]),V.Normalize(up[c]),uv[a],uv[b],uv[c]);
            }
        }

        // Banks along the mapped shoreline: broken rock around the port, stones along the town.
        void Shores()
        {
            int[] q=Shorts(Shore);int count=q.Length/3;
            // Steps down the bank: metres toward the sea, and height. Rock is steeper.
            var bank=new[]{(-13f,2.35f),(-7f,2.45f),(-3f,1.6f),(0f,.15f),(2.2f,-1.1f),(8f,-4.4f)};
            var beach=new[]{(-14f,2.3f),(-8f,1.9f),(-3f,.75f),(0f,.05f),(2.4f,-1.1f),(9f,-4.2f)};
            V Spot(int i)=>At(NearE+q[3*i]*.1f,NearN+q[3*i+1]*.1f,0);
            int from=0;
            while(from<count)
            {
                int to=from+1;while(to<count&&q[3*to+2]<2)to++; // A new run starts where 2 is added.
                V[] last=null;Piece piece=null;float along=0;
                for(int i=from;i<to;i++)
                {
                    V d=V.Normalize(Spot(Math.Min(i+1,to-1))-Spot(Math.Max(i-1,from))); // Way along the shore, land on the left.
                    V sea=new V(d.Z,0,-d.X);                                            // Straight out to sea.
                    bool rock=(q[3*i+2]&1)==1;var shape=rock?bank:beach;
                    var row=new V[shape.Length];
                    for(int k=0;k<row.Length;k++)
                    {
                        float r=Dice(i,k)-.5f,s=k==3?0:1;                               // Uneven, but true to the map at the waterline.
                        row[k]=Spot(i)+sea*(shape[k].Item1+r*(rock?1.1f:1.8f)*s);row[k].Y=shape[k].Item2+(Dice(k+9,i)-.5f)*(rock?.7f:.35f)*s*(k==0?0:1);
                    }
                    if(i>from)along+=V.Distance(Spot(i-1),Spot(i));
                    if(last!=null)
                    {
                        if(piece==null||piece.Surface!=(rock?Rock:Stone)||piece.Points.Count>2400)piece=Add(rock?Rock:Stone);
                        float a=(along-V.Distance(Spot(i-1),Spot(i)))/5,b=along/5;       // One texture tile is 5 m.
                        for(int k=1;k<row.Length;k++)
                            Quad(piece,last[k-1],row[k-1],row[k],last[k],new UV(a,shape[k-1].Item1/5),new UV(b,shape[k-1].Item1/5),new UV(b,shape[k].Item1/5),new UV(a,shape[k].Item1/5));
                    }
                    last=row;
                }
                from=to;
            }
        }

        // Plain homes: walls with windows, a gable roof with eaves. The wall texture holds eight colors, one above the other.
        void Town()
        {
            int[] q=Shorts(Homes);const int fields=7; // Numbers for each home.
            Piece walls=null,roofs=null,lit=Add(SoundingArt.Lamp); // lit: windows with a light on, so the town shows in the dark.
            for(int h=0;h<q.Length/fields;h++)
            {
                if(h%200==0){walls=Add(Wall);roofs=Add(Roof);}
                int o=h*fields;float a=q[o+3]*.0001f,l=q[o+4]*.05f,w=q[o+5]*.05f,tall=q[o+6]*.1f; // Turn in radians, half length, half width and wall height in metres.
                V m=At(NearE+q[o]*.1f,NearN+q[o+1]*.1f,Up(q[o+2])),x=new V(Cos(a),0,Sin(a)),z=new V(-x.Z,0,x.X),y=V.UnitY;
                if(w>l){(l,w)=(w,l);(x,z)=(z,-x);}
                int color=(int)(Dice(h,3)*8),cover=(int)(Dice(h,4)*Dice(h,9)*4),floors=tall>4.4f?2:1;
                V[] c={m-x*l-z*w,m+x*l-z*w,m+x*l+z*w,m-x*l+z*w}; // Ground corners, counted counterclockwise from above.
                float high=tall/floors,v0=(color+.02f)/8,v1=(color+.98f)/8;
                for(int k=0;k<4;k++)
                {
                    V p=c[k],r=c[(k+1)%4];float u=Dice(h,k+5),wide=Max(1,Round(V.Distance(p,r)/4))/8; // Whole windows only.
                    u=Floor(u*8)/8;
                    Quad(walls,p-y*2.5f,p,r,r-y*2.5f,new UV(u,v0),new UV(u,v0+.004f),new UV(u+wide,v0+.004f),new UV(u+wide,v0)); // Footing into the slope.
                    for(int s=0;s<floors;s++)
                        Quad(walls,p+y*s*high,p+y*(s+1)*high,r+y*(s+1)*high,r+y*s*high,new UV(u,v0),new UV(u,v1),new UV(u+wide,v1),new UV(u+wide,v0));
                }
                for(int k=0;k<4;k++)
                {
                    if(Dice(h,k+20)>.45f)continue;                                      // About half the walls have a light on.
                    V p=c[k],r=c[(k+1)%4],d=V.Normalize(r-p),face=V.Normalize(V.Cross(y,r-p)); // Wall ends, way along the wall, and way out of it.
                    float panes=Max(1,Round(V.Distance(p,r)/4)),wide=V.Distance(p,r)/panes;    // Windows in a row, and metres from one to the next.
                    V glass=p+d*(wide*(Floor(Dice(h,k+30)*panes*.999f)+.5f))+y*(high*((floors>1&&Dice(h,k+40)>.5f?1:0)+.52f))+face*.04f; // Middle of the lit one.
                    V side=d*(wide*.14f),half=y*(high*.19f);                                  // Half its glass, sideways and up.
                    Quad(lit,glass-side-half,glass-side+half,glass+side+half,glass+side-half,UV.Zero,UV.UnitY,UV.One,UV.UnitX);
                }
                float rise=Min(3.4f,w*(.55f+.35f*Dice(h,6))),over=.45f;V top=m+y*(tall+rise); // Ridge height and eaves, metres.
                foreach(int e in new[]{-1,1})
                {
                    V p=m+x*(l*e)+y*tall;V n=x*e;UV t=new UV(0,v1-.01f),t2=new UV(.02f,v1-.01f),t3=new UV(.01f,v1-.006f);
                    V left=p-z*(w*e),right=p+z*(w*e),peak=top+x*(l*e);
                    Tri(walls,left,peak,right,n,n,n,t,t3,t2);
                    V ea=m-x*(l+over)*e+z*e*(w+over)+y*(tall-over*rise/w),eb=m+x*(l+over)*e+z*e*(w+over)+y*(tall-over*rise/w),ra=top-x*(l+over)*e,rb=top+x*(l+over)*e;
                    float c0=(cover+.05f)/4,c1=(cover+.95f)/4;
                    Quad(roofs,ra,ea,eb,rb,new UV(0,c1),new UV(0,c0),new UV(l/4,c0),new UV(l/4,c1));V d=y*.16f;
                    Quad(roofs,ra-d,rb-d,eb-d,ea-d,new UV(0,c1),new UV(l/4,c1),new UV(l/4,c0),new UV(0,c0));
                }
            }
        }

        // Spruces of two stacked cones. Forests farther up are in Canopy.
        void Forest()
        {
            int[] q=Shorts(Trees);const int sides=5;Piece piece=null;
            for(int t=0;t<q.Length/4;t++)
            {
                if(t%400==0)piece=Add(Tree);
                float tall=q[4*t+3]*.1f,turn=Dice(t,1)*6.28f;V m=At(NearE+q[4*t]*.1f,NearN+q[4*t+1]*.1f,Up(q[4*t+2])); // Height in metres and foot.
                float lean=(Dice(t,2)-.5f)*.05f;
                bool full=SoundingWater.Clearance(m)>-260; // Trees far from the water are one plain cone.
                for(int layer=0;layer<(full?2:1);layer++)
                {
                    float low=layer==0?.02f:.38f,high=layer==0&&full?.66f:1f,wide=tall*(layer==0?.17f:.11f)*(.8f+.4f*Dice(t,layer+3));
                    V tip=m+new V(lean*tall,high*tall,lean*tall);
                    for(int s=0;s<sides;s++)
                    {
                        float a=turn+layer*.6f+s*(2*PI)/sides,b=turn+layer*.6f+(s+1)*(2*PI)/sides;
                        V da=new V(Cos(a),0,Sin(a)),db=new V(Cos(b),0,Sin(b)),up=V.UnitY*.45f;
                        V pa=m+da*wide+V.UnitY*(low*tall),pb=m+db*wide+V.UnitY*(low*tall);
                        Tri(piece,pa,tip,pb,V.Normalize(da+up),V.Normalize(da+db+up*3),V.Normalize(db+up),new UV(s/2f,low*tall/8),new UV(s/2f+.25f,high*tall/8),new UV(s/2f+.5f,low*tall/8));
                        if(layer==1&&full)Tri(piece,pa,m+V.UnitY*(low*tall),pb,-V.UnitY,-V.UnitY,-V.UnitY,new UV(.5f,0),new UV(.25f,.2f),new UV(0,0));
                    }
                }
            }
        }

        // The forest higher up, one plain three-sided cone for each tree. Every tree stands on a triangle of the near ground.
        void Canopy()
        {
            const float room=130;                       // Ground for each tree, square metres.
            int[] q=Shorts(NearPoint),f=Corners(NearFace);byte[] kind=Bytes(NearKind);Piece piece=null;int count=0; // count: trees so far.
            V Spot(int i)=>At(NearE+q[3*i]*.1f,NearN+q[3*i+1]*.1f,Up(q[3*i+2]));
            for(int t=0;t<f.Length;t+=3)
            {
                V a=Spot(f[t]),b=Spot(f[t+1])-a,c=Spot(f[t+2])-a; // A corner, and the ways to the other two.
                V slope=V.Cross(b,c);if(slope.Y<.4f*slope.Length())continue; // The ground's upward direction. No trees on cliffs.
                int trees=(int)(Abs(b.X*c.Z-b.Z*c.X)*.5f/room+Dice(t,50));
                for(int k=0;k<trees;k++)
                {
                    float u=Dice(t+k*7919,51),v=Dice(t+k*7919,52);if(u+v>1){u=1-u;v=1-v;} // Place in the triangle.
                    V m=a+b*u+c*v;var (e,n)=((m-At(0,0,0)).X-NearE,(m-At(0,0,0)).Z-NearN);  // The tree's foot, and metres from the map's south-west corner.
                    int i=Math.Clamp((int)(e/NearSize*NearCells),0,NearCells-1),j=Math.Clamp((int)(n/NearSize*NearCells),0,NearCells-1);
                    if(kind[j*NearCells+i]!=0||m.Y<3)continue;                              // 0 is forest.
                    if(count%400==0)piece=Add(Tree);
                    float tall=13+11*Dice(count,53),wide=tall*(.16f+.07f*Dice(count,54)),turn=Dice(count,55)*6.28f; // Metres, and radians.
                    V tip=m+V.UnitY*tall;count++;
                    V Foot(V d)=>m+d*wide-V.UnitY*(2+(slope.X*d.X+slope.Z*d.Z)/slope.Y*wide); // A corner of the foot, 2 m under the sloping ground. d: way out from the trunk.
                    for(int s=0;s<3;s++)
                    {
                        float from=turn+s*(2*PI)/3,to=from+(2*PI)/3;                          // This side's edges, radians.
                        V da=new V(Cos(from),0,Sin(from)),db=new V(Cos(to),0,Sin(to)),up=V.UnitY*.45f;
                        Tri(piece,Foot(da),tip,Foot(db),V.Normalize(da+up),V.Normalize(da+db+up*3),V.Normalize(db+up),new UV(s/2f,0),new UV(s/2f+.25f,tall/8),new UV(s/2f+.5f,0));
                    }
                }
            }
        }

        // One texture: color, bumps, and a mask of metal, shade, detail and smoothness, as in the other regions.
        public sealed class Maps
        {
            public const int Size=1024;                               // Pixels along one side.
            public readonly byte[] Colour=new byte[Size*Size*4];      // Red, green, blue, 255.
            public readonly byte[] Normal=new byte[Size*Size*4];      // Bump direction.
            public readonly byte[] Mask=new byte[Size*Size*4];        // Metal, shade, detail, smoothness.
            // Colors of the kinds of ground in SoundingLand.Data.cs, in tools' order: forest, green brush, rusty brush, rock, snow, grass, yard, road, mud, lake.
            static readonly V[] Tint={C(25,35,28),C(62,74,47),C(84,74,57),C(84,84,88),C(206,214,222),C(92,98,66),C(112,110,104),C(78,78,79),C(94,90,82),C(52,72,74)};
            static readonly V[] Paint={C(196,190,176),C(168,156,132),C(108,92,76),C(92,116,120),C(150,155,156),C(128,66,54),C(98,112,96),C(186,178,150)}; // Home walls.
            static readonly V[] Metal={C(84,86,88),C(82,74,68),C(66,84,98),C(72,90,80)};                                                                // Home roofs.
            static V C(float r,float g,float b)=>new V(r,g,b)/255;
            // Smooth noise, 0 to 1, that repeats after period steps.
            static float Noise(float x,float y,int period,int seed)
            {
                int i=(int)Floor(x),j=(int)Floor(y);float u=x-i,v=y-j;u=u*u*(3-2*u);v=v*v*(3-2*v);
                int M(int k)=>(k%period+period)%period;
                float a=Dice(M(i)+seed*917,M(j)),b=Dice(M(i+1)+seed*917,M(j)),c=Dice(M(i)+seed*917,M(j+1)),d=Dice(M(i+1)+seed*917,M(j+1));
                return (a+(b-a)*u)*(1-v)+(c+(d-c)*u)*v;
            }
            // Noise of several sizes, first with period waves across the texture. x,y: 0 to 1.
            static float Rough(float x,float y,int period,int seed,int sizes)
            {
                float sum=0,all=0,weight=1;
                for(int k=0;k<sizes;k++){sum+=weight*Noise(x*period,y*period,period,seed+k);all+=weight;weight*=.55f;period*=2;}
                return sum/all;
            }
            // Distance to the nearest of scattered stones, 0 in its middle, and that stone's own number, 0 to 1. cells: stones across the texture.
            static (float,float,float) Stones(float x,float y,int cells,int seed)
            {
                x*=cells;y*=cells;int i=(int)Floor(x),j=(int)Floor(y);float first=9,second=9,id=0;
                for(int b=j-1;b<=j+1;b++)for(int a=i-1;a<=i+1;a++)
                {
                    int p=(a%cells+cells)%cells+seed*131,r=(b%cells+cells)%cells;
                    float dx=a+.1f+.8f*Dice(p,r)-x,dy=b+.1f+.8f*Dice(p,r+7001)-y,d=Sqrt(dx*dx+dy*dy);
                    if(d<first){second=first;first=d;id=Dice(p,r+3001);}else if(d<second)second=d;
                }
                return (first,second-first,id);
            }
            public Maps(string surface)
            {
                var height=new float[Size*Size];                       // Bump height, in pixels.
                byte[] kind=surface==Near?Bytes(NearKind):surface==Far?Bytes(FarKind):null;
                int cells=surface==Near?NearCells:FarCells;
                System.Threading.Tasks.Parallel.For(0,Size,j=>
                {
                    for(int i=0;i<Size;i++)
                    {
                        float x=(i+.5f)/Size,y=(j+.5f)/Size;           // Place in the texture, 0 to 1.
                        float shade=.9f,smooth=.2f,metal=0,bump=0;V color;
                        if(kind!=null)
                        {
                            // Edges between kinds of ground are bent by noise, so the table's squares don't show.
                            float fine=Rough(x,y,256,3,2),wide=Rough(x,y,48,7,3),bend=surface==Near?3.2f:2.4f;
                            float cx=x*cells+(Rough(x,y,96,11,3)-.5f)*bend,cy=y*cells+(Rough(x,y,96,17,3)-.5f)*bend;
                            int a=Math.Clamp((int)cx,0,cells-2),b=Math.Clamp((int)cy,0,cells-2);float u=Math.Clamp(cx-a,0,1),v=Math.Clamp(cy-b,0,1);
                            V Look(int p,int r)=>Tint[kind[r*cells+p]];
                            color=(Look(a,b)*(1-u)+Look(a+1,b)*u)*(1-v)+(Look(a,b+1)*(1-u)+Look(a+1,b+1)*u)*v;
                            int own=kind[(int)(b+v+.5f)*cells+(int)(a+u+.5f)];
                            float mottled=own==0?1.1f:own==4?.12f:own>5?.25f:.6f; // How uneven each kind of ground is.
                            color*=1+(fine-.5f)*mottled+(wide-.5f)*mottled*.7f;bump=(fine-.5f)*(own==0?3:own==4||own>5?.6f:2.2f);smooth=own==4?.35f:own==9?.7f:.14f;
                        }
                        else if(surface==Rock||surface==Stone)
                        {
                            bool rock=surface==Rock;
                            var big=Stones(x,y,rock?6:15,1);var small=Stones(x,y,rock?17:34,2);
                            bool under=big.Item2<(rock?.1f:.13f);var s=under?small:big; // Small stones fill the gaps between big ones.
                            float edge=Min(1,s.Item2*(rock?6:4)),grain=Rough(x,y,64,5,3);
                            V dark=C(70,72,74),light=C(122,121,116),rust=C(110,93,76);
                            color=V.Lerp(dark,light,s.Item3);if(s.Item3>.86f)color=V.Lerp(color,rust,.6f);
                            color*=(.35f+.65f*edge)*(.75f+.5f*grain)*(under?.8f:1);
                            bump=(edge*(under?3:9)+grain*(rock?5:2)+s.Item3*3);shade=.4f+.6f*edge;smooth=.22f+.12f*(1-s.Item3);
                        }
                        else if(surface==Tree)
                        {
                            float twig=Rough(x,y,32,3,4),row=.5f+.5f*Sin((y*7+(Rough(x,y,8,9,2)-.5f)*1.6f)*(2*PI)); // Drooping rows of branches.
                            color=V.Lerp(C(20,30,25),C(54,72,55),twig*.7f+row*.35f);bump=twig*7+row*7;shade=.45f+.55f*row;smooth=.12f;
                        }
                        else if(surface==Wall)
                        {
                            int band=(int)(y*8);float v=y*8-band,u=x*8-Floor(x*8);  // Color, height in the storey and place beside one window, 0 to 1.
                            color=Paint[band]*(.9f+.2f*Rough(x,y,64,band+3,3));
                            float lap=v*13-Floor(v*13);bump=(1-lap)*2;color*=.86f+.14f*Min(1,lap*5);
                            float du=Abs(u-.5f)*4,dv=Abs(v-.52f)*2.8f;              // Metres from the window's middle.
                            if(du<.72f&&dv<.68f){color=C(196,194,186);bump=4;}
                            if(du<.6f&&dv<.56f){bool bar=du<.04f;color=bar?C(190,188,180):V.Lerp(C(26,34,40),C(62,76,86),v);bump=bar?3:0;smooth=bar?.3f:.8f;}
                            if(v<.06f||v>.96f)color*=.72f;
                        }
                        else
                        {
                            int band=(int)(y*4);float seam=x*16-Floor(x*16);        // Standing seams of a metal roof.
                            color=Metal[band]*(.82f+.36f*Rough(x,y,32,band+5,4));bool ridge=seam<.07f;bump=ridge?4:0;metal=.25f;smooth=.36f;if(ridge)color*=1.12f;
                        }
                        int k=4*(j*Size+i);height[j*Size+i]=bump;
                        Colour[k]=B(color.X);Colour[k+1]=B(color.Y);Colour[k+2]=B(color.Z);Colour[k+3]=255;
                        Mask[k]=B(metal);Mask[k+1]=B(shade);Mask[k+2]=128;Mask[k+3]=B(smooth);
                    }
                });
                for(int j=0;j<Size;j++)for(int i=0;i<Size;i++)
                {
                    float H(int a,int b)=>height[(b+Size)%Size*Size+(a+Size)%Size];
                    V n=V.Normalize(new V((H(i-1,j)-H(i+1,j))*.25f,(H(i,j-1)-H(i,j+1))*.25f,1));
                    int k=4*(j*Size+i);Normal[k]=B(n.X*.5f+.5f);Normal[k+1]=B(n.Y*.5f+.5f);Normal[k+2]=B(n.Z*.5f+.5f);Normal[k+3]=255;
                }
            }
            // Fine unevenness laid over the mountains, which are too wide for one texture. As HDRP reads it: brightness, bump up, smoothness, bump right.
            // 128 changes nothing. It only darkens, because HDRP brightens towards white, which looked like patches of snow in the forest.
            public static byte[] Grain()
            {
                var made=new byte[Size*Size*4];
                System.Threading.Tasks.Parallel.For(0,Size,j=>
                {
                    float At(int i,int k)=>Rough((i+.5f)/Size,(k+.5f)/Size,9,23,6); // Height, 0 to 1. It repeats without a seam.
                    for(int i=0;i<Size;i++)
                    {
                        int k=4*(j*Size+i);float h=At(i,j);
                        V n=V.Normalize(new V((At(i-1,j)-At(i+1,j))*28,(At(i,j-1)-At(i,j+1))*28,1));
                        made[k]=B(.5f-.5f*h);made[k+1]=B(n.Y*.5f+.5f);made[k+2]=128;made[k+3]=B(n.X*.5f+.5f);
                    }
                });
                return made;
            }
            static byte B(float x)=>(byte)(Math.Clamp(x,0,1)*255+.5f);
        }
    }
}
