// Draws Bell Bank from the boat without Unity. See README.md. All positions are chart metres: X east, Y up, Z north.
using System;using System.Collections.Generic;using System.IO;using System.Linq;using System.Threading.Tasks;
using V=System.Numerics.Vector3;using UV=System.Numerics.Vector2;using Minnow;using static Minnow.BellWater;
static partial class Program
{
    // One texture set with its smaller copies. Size: pixels along an edge. Colour, Normal: linear values for each level.
    sealed class Paint
    {
        public V Tint=V.One;public List<V[]> Colour,Normal;public int Size;public float Glow;
    }
    // One triangle. P: corners. N: corner normals. T: texture coordinates. M: paint.
    struct Tri{public V A,B,C,Na,Nb,Nc;public UV Ta,Tb,Tc;public Paint M;}
    static readonly List<Tri> tris=new();               // The whole scene.
    static readonly Dictionary<string,Paint> paints=new(); // Paints by colour or surface key.
    static float Lin(float c)=>c<=.04045f?c/12.92f:MathF.Pow((c+.055f)/1.055f,2.4f); // sRGB to linear.
    static V Hex(string c)=>new(Lin(Convert.ToInt32(c.Substring(0,2),16)/255f),Lin(Convert.ToInt32(c.Substring(2,2),16)/255f),Lin(Convert.ToInt32(c.Substring(4,2),16)/255f));
    // bytes: RGBA pixels. colour: true for sRGB colour, false for a normal map.
    static List<V[]> Chain(byte[] bytes,int size,bool colour)
    {
        var top=new V[size*size];
        for(int i=0;i<top.Length;i++){float r=bytes[4*i]/255f,g=bytes[4*i+1]/255f,b=bytes[4*i+2]/255f;top[i]=colour?new V(Lin(r),Lin(g),Lin(b)):new V(2*r-1,2*g-1,2*b-1);}
        var all=new List<V[]>{top};
        for(int s=size/2;s>0;s/=2){var up=all[^1];var a=new V[s*s];for(int y=0;y<s;y++)for(int x=0;x<s;x++)a[y*s+x]=(up[4*y*s+2*x]+up[4*y*s+2*x+1]+up[(2*y+1)*2*s+2*x]+up[(2*y+1)*2*s+2*x+1])*.25f;all.Add(a);}
        return all;
    }
    static readonly Dictionary<string,(List<V[]>,List<V[]>)> maps=new(); // BellFinish textures by kind.
    // c: colour key of today's scene, textured as BellPractice does it. flat: no texture.
    static Paint Old(string c,bool flat=false)
    {
        string id=c+flat;if(paints.TryGetValue(id,out var p))return p;
        p=paints[id]=new Paint{Tint=Hex(c),Glow=c=="FFD588"?3:0};string k=flat?"":BellFinish.Key(c);
        if(k!=""){if(!maps.TryGetValue(k,out var m)){var b=new BellFinish.Maps(k);maps[k]=m=(Chain(b.Colour,BellFinish.Maps.Size,true),Chain(b.Normal,BellFinish.Maps.Size,false));}p.Colour=m.Item1;p.Normal=m.Item2;p.Size=BellFinish.Maps.Size;}
        return p;
    }
    // Adds flat-shaded triangles. at: offset. smooth centre: normals point away from it when given.
    static void Put(IList<V> f,string c,V at=default,bool flat=false)
    {
        var m=Old(c,flat);
        for(int i=0;i+2<f.Count;i+=3)
        {
            V a=f[i]+at,b=f[i+1]+at,d=f[i+2]+at,n=V.Cross(b-a,d-a);if(n.LengthSquared()<1e-12f)continue;V u=V.Normalize(n);
            tris.Add(new Tri{A=a,B=b,C=d,Na=u,Nb=u,Nc=u,Ta=BellFinish.Project(f[i],n,c),Tb=BellFinish.Project(f[i+1],n,c),Tc=BellFinish.Project(f[i+2],n,c),M=m});
        }
    }
    static void Ball(V c,V half,string paint) // An ellipsoid like Unity's sphere. half: radii.
    {
        V P(int i,int j){float a=i*MathF.PI/12,b=j*MathF.PI/12;return new V(MathF.Cos(a)*MathF.Sin(b),MathF.Cos(b),MathF.Sin(a)*MathF.Sin(b));}
        var m=Old(paint,true);
        for(int i=0;i<24;i++)for(int j=0;j<6;j++){V a=P(i,j),b=P(i,j+1),d=P(i+1,j+1),e=P(i+1,j);void T(V x,V y,V z){V N(V q)=>V.Normalize(q/half);V A=c+x*half,B=c+y*half,C=c+z*half;if(V.Cross(B-A,C-A).LengthSquared()<1e-12f)return;if(V.Dot(V.Cross(B-A,C-A),x+y+z)<0){(y,z)=(z,y);(B,C)=(C,B);}tris.Add(new Tri{A=A,B=B,C=C,Na=N(x),Nb=N(y),Nc=N(z),M=m});}T(a,b,d);T(a,d,e);}
    }
    static List<V> Cap(V[] poly,float h) // Ear clipping, as BellPractice.Terrain. poly: chart outline.
    {
        var ring=new List<V>(poly);float area=0;V a=poly[^1];foreach(var b in poly){area+=a.X*b.Z-b.X*a.Z;a=b;}if(area<0)ring.Reverse();
        float X(V u,V v,V w)=>(v.X-u.X)*(w.Z-u.Z)-(v.Z-u.Z)*(w.X-u.X);var o=new List<V>();
        while(ring.Count>2){bool ear=false;for(int i=0;i<ring.Count;i++){V u=ring[(i+ring.Count-1)%ring.Count],v=ring[i],w=ring[(i+1)%ring.Count];if(X(u,v,w)<=0||ring.Exists(p=>p!=u&&p!=v&&p!=w&&X(u,v,p)>=0&&X(v,w,p)>=0&&X(w,u,p)>=0))continue;foreach(var p in new[]{u,w,v})o.Add(p+V.UnitY*h);ring.RemoveAt(i);ear=true;break;}if(!ear)break;}
        return o;
    }
    static void Today() // The coast exactly as the game builds it now.
    {
        foreach(var b in new BellPort().Faces)Put(b.Value,b.Key);
        for(int id=0;id<Land.Length;id++)
        {
            var poly=Land[id].Select(EN).ToArray();float h=id>=3?.65f:2.6f;V a=poly[^1];var wall=new List<V>();int edge=0;
            foreach(var b in poly){if(!(id==0&&edge>=10&&edge<14)){V l=-6*V.UnitY,t=h*V.UnitY;wall.AddRange(new[]{a+l,b+l,b+t,a+l,b+t,a+t,b+t,b+l,a+l,a+t,b+t,a+l});}a=b;edge++;}
            Put(wall,id>=3?"55636A":"464A44",flat:true);Put(Cap(id==0?BellPort.DryCap().Select(EN).ToArray():poly,h),id>=3?"777872":"666B51");
        }
        var rng=new Random(83);
        for(int j=0;j<3600;j++){var p=P(rng.Next(2000),rng.Next(1500));var en=EN(p);if(V.Distance(p,Harbor.Berth)<100||(en.X<223&&en.Z>105&&en.Z<500))continue;for(int k=0;k<3;k++){float r=MathF.Min(83,-Gap(p,Land[k]))*.83f;if(r<12)continue;Ball(en,new V(r,r*(.7f+(float)rng.NextDouble())*.5f,r),j%3==0?"515953":"475048");}}
        V reef=EN(Reef);Put(BellRocks.Faces(0),"343B3E",reef);Put(BellRocks.Faces(1),"454A49",reef);Put(BellPassage.Columns(),"454A49",reef);
    }
    static void Buoys() // Today's two marks, for scale.
    {
        for(int i=0;i<2;i++){V q=EN(i==0?Low:Pair);var f=new List<V>();void Box(V c,V s){for(int k=0;k<3;k++){V U(int z)=>z%3==0?V.UnitX*s.X/2:z%3==1?V.UnitY*s.Y/2:V.UnitZ*s.Z/2;V u=U(k),v=U(k+1),w=U(k+2);foreach(int g in new[]{1,-1}){V o=c+u*g;V a=o-v-w,b=o+v-w,d=o+v+w,e=o-v+w;f.AddRange(g>0?new[]{a,b,d,a,d,e}:new[]{a,d,b,a,e,d});}}}Box(q,new V(3,1.7f,3));Box(q+V.UnitY*2,new V(.33f,4+i*2,.33f));Box(q+V.UnitY*3,new V(1.5f,1.5f,1.5f));Put(f,"EDAB37",flat:true);}
    }
#if ART
    static void New() // Astra's coast. Parts of BellPort that stay are added by BellArt itself.
    {
        foreach(var b in BellPort.Gear().Faces)Put(b.Value,b.Key);
        var art=new BellArt();
        foreach(var piece in art.Pieces.Concat(art.Lighthouse))
        {
            if(!paints.TryGetValue("*"+piece.Surface,out var m))
            {
                m=paints["*"+piece.Surface]=new Paint();
                if(Array.IndexOf(BellArt.Surfaces,piece.Surface)<0){m.Tint=Hex(piece.Surface);m.Glow=piece.Surface==BellArt.Lamp?3:0;}
                else{var b=new BellArt.Maps(piece.Surface);m.Size=BellArt.Maps.Size;m.Colour=Chain(b.Colour,m.Size,true);m.Normal=Chain(b.Normal,m.Size,false);}
            }
            for(int i=0;i<piece.Points.Count;i+=3)tris.Add(new Tri{A=piece.Points[i],B=piece.Points[i+1],C=piece.Points[i+2],Na=piece.Normals[i],Nb=piece.Normals[i+1],Nc=piece.Normals[i+2],Ta=piece.Uv[i],Tb=piece.Uv[i+1],Tc=piece.Uv[i+2],M=m});
        }
        Limits.Check(art);
    }
#endif
    static readonly V sun=V.Normalize(new V(.55f,.62f,-.42f)); // Towards the sun, behind thin cloud in the south-east.
    static void Main(string[] x) // x[0]: folder for pictures. x[1]: "check" paints wrong-facing triangles magenta. x[2...]: only these views.
    {
        var clock=System.Diagnostics.Stopwatch.StartNew();
#if ART
        New();
#else
        Today();
#endif
        Buoys();Console.WriteLine($"{tris.Count} triangles, {clock.Elapsed.TotalSeconds:0.0} s");
        // Name, eye east/north/height, target east/north/height, half of the horizontal view angle in radians.
        var shots=new (string,float,float,float,float,float,float,float)[]{
            ("1-arrival",345,300,3,180,308,20,.56f),("2-quay-close",238,297,3.2f,185,303,6,.62f),("3-fjord",470,520,3,60,360,85,.62f),
            ("4-teeth-far",560,585,3,870,830,14,.33f),("5-teeth-near",752,762,3,872,832,17,.52f),("6-island",600,560,3,850,420,8,.55f),
            ("7-east-head",1260,470,3,1500,150,10,.55f),("8-home-from-sea",1100,700,3,60,330,90,.42f)};
        bool check=x.Length>1&&x[1]=="check";
        foreach(var s in shots)if(x.Length<3||x.Skip(2).Any(s.Item1.Contains)){Shot(x[0],check,s.Item1,new V(s.Item2,s.Item4,s.Item3),new V(s.Item5,s.Item7,s.Item6),s.Item8);Console.WriteLine($"{s.Item1} {clock.Elapsed.TotalSeconds:0.0} s");}
    }
    static V Sky(V d)=>V.Lerp(new V(.55f,.6f,.64f),new V(.3f,.36f,.42f),MathF.Pow(Math.Clamp(d.Y,0,1),.6f)); // d: direction.
    static void Shot(string dir,bool check,string name,V eye,V to,float half)
    {
        const int W=2560,H=1440;const float Fog=1700; // Picture before it is halved, pixels, and haze length, metres.
        V f=V.Normalize(to-eye),r=V.Normalize(V.Cross(V.UnitY,f)),u=V.Cross(f,r);float k=W/2/MathF.Tan(half); // View axes and focal length in pixels.
        var z=new float[W*H];var id=new int[W*H];Array.Fill(z,float.MaxValue);Array.Fill(id,-1);
        V Cam(V p){p-=eye;return new V(V.Dot(p,r),V.Dot(p,u),V.Dot(p,f));}
        const int Bands=8;var all=tris; // Rows are split between threads.
        Parallel.For(0,Bands,band=>
        {
            int lo=H*band/Bands,hi=H*(band+1)/Bands-1;var poly=new List<V>(4);var src=new V[3];
            for(int q=0;q<all.Count;q++)
            {
                var t=all[q];src[0]=Cam(t.A);src[1]=Cam(t.B);src[2]=Cam(t.C);if(src[0].Z<.3f&&src[1].Z<.3f&&src[2].Z<.3f)continue;
                if(!check&&V.Dot(V.Cross(t.B-t.A,t.C-t.A),eye-t.A)<=0)continue;
                poly.Clear();for(int i=0;i<3;i++){V a=src[i],b=src[(i+1)%3];if(a.Z>.3f)poly.Add(a);if((a.Z>.3f)!=(b.Z>.3f))poly.Add(V.Lerp(a,b,(.3f-a.Z)/(b.Z-a.Z)));}
                for(int i=2;i<poly.Count;i++)Raster(poly[0],poly[i-1],poly[i],q);
            }
            void Raster(V a,V b,V c,int q)
            {
                float ax=W/2+k*a.X/a.Z,ay=H/2-k*a.Y/a.Z,bx=W/2+k*b.X/b.Z,by=H/2-k*b.Y/b.Z,cx=W/2+k*c.X/c.Z,cy=H/2-k*c.Y/c.Z,A=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax);if(MathF.Abs(A)<1e-6f)return;
                float x0=MathF.Max(0,MathF.Min(ax,MathF.Min(bx,cx))),x1=MathF.Min(W-1,MathF.Max(ax,MathF.Max(bx,cx))),y0=MathF.Max(lo,MathF.Min(ay,MathF.Min(by,cy))),y1=MathF.Min(hi,MathF.Max(ay,MathF.Max(by,cy)));
                float ia=1/a.Z,ib=1/b.Z,ic=1/c.Z;
                for(int y=(int)MathF.Ceiling(y0);y<=y1;y++)for(int i=(int)MathF.Ceiling(x0);i<=x1;i++){float w1=((i-ax)*(cy-ay)-(y-ay)*(cx-ax))/A,w2=((bx-ax)*(y-ay)-(by-ay)*(i-ax))/A,w0=1-w1-w2;if(w0<0||w1<0||w2<0)continue;float Z=1/(w0*ia+w1*ib+w2*ic);int o=y*W+i;if(Z<z[o]){z[o]=Z;id[o]=q;}}
            }
        });
        // Shadow picture from the sun, S pixels wide over 2*R metres round the middle of the view.
        const int S=4096;const float R=420;V mid=eye+f*MathF.Min(R*.8f,V.Distance(eye,to)),sr=V.Normalize(V.Cross(V.UnitY,sun)),su=V.Cross(sun,sr);var dep=new float[S*S];Array.Fill(dep,float.MinValue);
        V Lit(V p){p-=mid;return new V((V.Dot(p,sr)/R*.5f+.5f)*S,(V.Dot(p,su)/R*.5f+.5f)*S,V.Dot(p,sun));}
        Parallel.For(0,Bands,band=>{int lo=S*band/Bands,hi=S*(band+1)/Bands-1;foreach(var t in all){V a=Lit(t.A),b=Lit(t.B),c=Lit(t.C);float A=(b.X-a.X)*(c.Y-a.Y)-(b.Y-a.Y)*(c.X-a.X);if(MathF.Abs(A)<1e-6f)continue;
            float x0=MathF.Max(0,MathF.Min(a.X,MathF.Min(b.X,c.X))),x1=MathF.Min(S-1,MathF.Max(a.X,MathF.Max(b.X,c.X))),y0=MathF.Max(lo,MathF.Min(a.Y,MathF.Min(b.Y,c.Y))),y1=MathF.Min(hi,MathF.Max(a.Y,MathF.Max(b.Y,c.Y)));
            for(int y=(int)MathF.Ceiling(y0);y<=y1;y++)for(int i=(int)MathF.Ceiling(x0);i<=x1;i++){float w1=((i-a.X)*(c.Y-a.Y)-(y-a.Y)*(c.X-a.X))/A,w2=((b.X-a.X)*(y-a.Y)-(b.Y-a.Y)*(i-a.X))/A;if(w1<0||w2<0||w1+w2>1)continue;float d=a.Z+w1*(b.Z-a.Z)+w2*(c.Z-a.Z);ref float o=ref dep[y*S+i];if(d>o)o=d;}}});
        float Shade(V p){V s=Lit(p);int X=(int)s.X,Y=(int)s.Y;if(X<2||Y<2||X>S-3||Y>S-3)return 1;float n=0;for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++)if(dep[(Y+j)*S+X+i]<s.Z+.6f)n++;return n/9;}
        V Tap(List<V[]> c,int size,UV t,float lod){int l=Math.Clamp((int)(lod+.5f),0,c.Count-1),s=size>>l;float a=(t.X-MathF.Floor(t.X))*s-.5f,b=(t.Y-MathF.Floor(t.Y))*s-.5f;int i=(int)MathF.Floor(a),j=(int)MathF.Floor(b);float p=a-i,q=b-j;V G(int m,int n)=>c[l][((n+s)%s)*s+(m+s)%s];return V.Lerp(V.Lerp(G(i,j),G(i+1,j),p),V.Lerp(G(i,j+1),G(i+1,j+1),p),q);}
        var px=new V[W*H];
        Parallel.For(0,H,y=>
        {
            for(int i=0;i<W;i++)
            {
                int o=y*W+i;V d=f*k+r*(i-W/2)+u*(H/2-y),dn=V.Normalize(d);V sky=Sky(dn),haze=Sky(new V(1,.03f,0));
                float sea=d.Y<0?eye.Y/-d.Y*k:float.MaxValue; // Depth of the flat sea.
                if(id[o]<0&&sea==float.MaxValue){px[o]=sky;continue;}
                if(sea<z[o]){V p=eye+d*(sea/k);float w=MathF.Sin(p.X*1.7f+p.Z*.6f)+MathF.Sin(p.Z*2.3f-p.X*.9f)+MathF.Sin(p.X*.31f+p.Z*.42f);float D=V.Distance(p,eye);w*=MathF.Exp(-D/120);float fr=.04f+.96f*MathF.Pow(1-Math.Clamp(-dn.Y+.05f*w+.04f,0,1),5);px[o]=V.Lerp(haze,V.Lerp(new V(.012f,.028f,.036f),sky*.85f,fr*.75f),MathF.Exp(-D/Fog));continue;}
                var t=all[id[o]];V g=V.Cross(t.B-t.A,t.C-t.A);float gl=g.Length();V gn=g/gl;V at=eye+d*(z[o]/k);
                float w1=V.Dot(V.Cross(at-t.A,t.C-t.A),g)/(gl*gl),w2=V.Dot(V.Cross(t.B-t.A,at-t.A),g)/(gl*gl),w0=1-w1-w2;
                V n=w0*t.Na+w1*t.Nb+w2*t.Nc;n=n.LengthSquared()>1e-6f?V.Normalize(n):gn;V c=t.M.Tint;bool back=V.Dot(gn,eye-at)<0;
                if(check&&back){px[o]=new V(1,0,1);continue;}
                if(t.M.Colour!=null)
                {
                    UV e1=t.Tb-t.Ta,e2=t.Tc-t.Ta,uv=t.Ta*w0+t.Tb*w1+t.Tc*w2;float det=e1.X*e2.Y-e1.Y*e2.X;
                    float lod=.5f*MathF.Log2(MathF.Max(1e-9f,MathF.Abs(det)*t.M.Size*(float)t.M.Size/gl*(z[o]/k)*(z[o]/k)/MathF.Max(.15f,MathF.Abs(V.Dot(gn,dn)))));
                    c*=Tap(t.M.Colour,t.M.Size,uv,lod);
                    if(MathF.Abs(det)>1e-12f){V m=Tap(t.M.Normal,t.M.Size,uv,lod),T=((t.B-t.A)*e2.Y-(t.C-t.A)*e1.Y)/det,B=((t.C-t.A)*e1.X-(t.B-t.A)*e2.X)/det;T-=n*V.Dot(T,n);B-=n*V.Dot(B,n);if(T.LengthSquared()>1e-12f&&B.LengthSquared()>1e-12f)n=V.Normalize(V.Normalize(T)*m.X+V.Normalize(B)*m.Y+n*MathF.Max(m.Z,.05f));}
                }
                float day=MathF.Max(0,V.Dot(n,sun))*Shade(at+gn*.4f);V light=new V(1.15f,1.08f,.98f)*day*1.25f+V.Lerp(new V(.16f,.17f,.17f),new V(.62f,.68f,.74f),.5f+.5f*n.Y);
                px[o]=V.Lerp(haze,t.M.Glow>0?c*t.M.Glow:c*light,MathF.Exp(-V.Distance(at,eye)/Fog));
            }
        });
        using var w=new BinaryWriter(new BufferedStream(File.Create(Path.Combine(dir,name+".ppm")),1<<20));w.Write(System.Text.Encoding.ASCII.GetBytes($"P6 {W/2} {H/2} 255\n"));
        for(int y=0;y<H;y+=2)for(int i=0;i<W;i+=2){V c=(px[y*W+i]+px[y*W+i+1]+px[(y+1)*W+i]+px[(y+1)*W+i+1])*.25f*1.25f;foreach(float v in new[]{c.X,c.Y,c.Z}){float t=v*(2.51f*v+.03f)/(v*(2.43f*v+.59f)+.14f);t=Math.Clamp(t,0,1);w.Write((byte)(255*(t<=.0031308f?12.92f*t:1.055f*MathF.Pow(t,1/2.4f)-.055f)));}}
    }
}
