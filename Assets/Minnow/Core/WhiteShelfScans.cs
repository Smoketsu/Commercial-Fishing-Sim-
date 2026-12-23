using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Scanned rock for the White Shelf's shore (Poly Haven, CC0; see Art/WhiteShelf/scans.txt).
    // Cliff scans are bent along the shore and laid over the bank, so they follow the coast and never show their open backs.
    public sealed partial class WhiteShelfArt
    {
        public const string Scan="Scans"; // Material key: one 4096 px sheet for every scan.

        sealed class Shape
        {
            internal int Kind;  // 0 cliff, 1 boulder, 2 stone, 3 light cliff (half the triangles).
            internal V[] P;     // Points: along, up, outward, m.
            internal int[] I;   // Three point numbers per triangle.
            internal UV[] U;    // Three texture places per triangle.
            internal V Low,High; // Bounds, m.
            internal V Size=>High-Low;
        }

        // A stretch of coast, sampled every metre.
        sealed class Shore
        {
            internal V[] Foot;      // Waterline points, m.
            internal V[] In;        // Unit directions inland.
            internal float[] Lip;   // Height of the bank's upper edge, m.
            internal float[] Low;    // Height of its lower edge, m.
            internal float[][] Back; // Back[i][h]: distance inland at which the ground reaches h m.

            // s: metres along. h: height, m. Returns the ground's distance inland, m.
            internal float At(float s,float h)
            {
                s=Max(0,Min(Foot.Length-1.001f,s));int i=(int)s;h=Max(0,Min(Back[0].Length-1.001f,h));int k=(int)h;
                return Mix(Mix(Back[i][k],Back[i][k+1],h-k),Mix(Back[i+1][k],Back[i+1][k+1],h-k),s-i);
            }
            internal float Top(float s){s=Max(0,Min(Foot.Length-1.001f,s));int i=(int)s;return Mix(Lip[i],Lip[i+1],s-i);}
            internal float Base(float s){s=Max(0,Min(Foot.Length-1.001f,s));int i=(int)s;return Mix(Low[i],Low[i+1],s-i);}
            internal V Point(float s,float inland){s=Max(0,Min(Foot.Length-1.001f,s));int i=(int)s;return V.Lerp(Foot[i],Foot[i+1],s-i)+Inland(s)*inland;}
            internal V Inland(float s){s=Max(0,Min(Foot.Length-1.001f,s));int i=(int)s;return Unit(V.Lerp(In[i],In[i+1],s-i),Z);}
        }

        // f: Scans.bytes as numbers. Returns the scans it holds.
        static List<Shape> Shapes(float[] f)
        {
            var all=new List<Shape>();int o=1; // o: next number to read
            for(int n=(int)f[0];n>0;n--)
            {
                var s=new Shape{Kind=(int)f[o],P=new V[(int)f[o+1]],I=new int[(int)f[o+2]*3],U=new UV[(int)f[o+2]*3],Low=new V(1e9f),High=new V(-1e9f)};
                o+=3;
                for(int i=0;i<s.P.Length;i++,o+=3){V p=new V(f[o],f[o+2],f[o+1]);s.P[i]=p;s.Low=V.Min(s.Low,p);s.High=V.Max(s.High,p);}
                for(int i=0;i<s.I.Length;i+=3,o+=9)for(int j=0;j<3;j++){s.I[i+j]=(int)f[o+j];s.U[i+j]=new UV(f[o+3+j*2],f[o+4+j*2]);}
                all.Add(s);
            }
            return all;
        }

        static List<Shape> Only(List<Shape> all,int kind){var some=new List<Shape>();foreach(Shape s in all)if(s.Kind==kind)some.Add(s);return some;}

        // line: chart corners in walking order. reach: how far inland to look, m. cap: highest lip, m. towers: rock only on the cape's towers.
        Shore Walk(V[] line,float reach,float cap,bool towers=false)
        {
            var foot=new List<V>();
            for(int i=0;i+1<line.Length;i++){int n=Bigger(1,(int)V.Distance(line[i],line[i+1]));for(int k=0;k<n;k++)foot.Add(V.Lerp(line[i],line[i+1],(float)k/n));}
            int count=foot.Count,high=(int)cap+12; // high: heights looked at, m; rock may climb past the lip
            var s=new Shore{Foot=foot.ToArray(),In=new V[count],Lip=new float[count],Back=new float[count][]};
            for(int i=0;i<count;i++)
            {
                V along=Unit(foot[Smaller(count-1,i+7)]-foot[Bigger(0,i-7)],X),side=V.Cross(Y,along);
                s.In[i]=Outside(foot[i]+side*4)<Outside(foot[i]-side*4)?side:-side;
            }
            float[] lip=new float[count],low=new float[count];s.Low=new float[count];
            for(int i=0;i<count;i++)
            {
                var back=s.Back[i]=new float[high];int k=1;float before=0;back[0]=0;
                for(float d=0;d<reach&&k<high;d+=.5f)
                {
                    float h=HeightAt(foot[i]+s.In[i]*d);
                    for(;k<high&&h>=k;k++)back[k]=d-.5f*Sat((h-k)/Max(.01f,h-before));
                    before=Max(before,h);
                }
                int top=k-1;for(;k<high;k++)back[k]=back[k-1]+1.2f; // above the ground that was found: lean back
                // The rock band: the steepest part of the bank, over 45 degrees, measured across 3 m of height.
                int t=Smaller(top,(int)cap);CapeSample form=towers?CapeForm(foot[i]):default;while(!towers&&t>3&&back[t]-back[t-3]>3)t--;
                int b=t;while(b>3&&back[b]-back[b-3]<=4)b--;
                bool rock=t>3;lip[i]=rock?t:0;low[i]=rock?(b<=3?0:b-3):0;
                if(towers){lip[i]=form.Rock<.1f?0:Mix(.7f*form.Height,TowerCrest(foot[i]),Ease(.065f,.87f,form.Rock));low[i]=form.Rock<.1f?0:2;} // the same heights as TowerProfile
            }
            for(int i=0;i<count;i++){float a=0,b=0;int n=0;for(int j=Bigger(0,i-9);j<=Smaller(count-1,i+9);j++)if(lip[j]>0){a+=lip[j];b+=low[j];n++;}s.Lip[i]=lip[i]<=0?0:towers?lip[i]+.6f:a/n;s.Low[i]=n>0?b/n:0;}
            // Even out the ground's own steps, always on the seaward side, so that they neither tear the scans nor stick out of them.
            var front=new float[count][];
            for(int i=0;i<count;i++){front[i]=new float[high];for(int k=0;k<high;k++){float a=1e9f;for(int j=Bigger(0,i-3);j<=Smaller(count-1,i+3);j++)a=Min(a,s.Back[j][k]);front[i][k]=a;}}
            for(int i=0;i<count;i++)for(int k=0;k<high;k++){float a=0;int n=0;for(int j=Bigger(0,i-5);j<=Smaller(count-1,i+5);j++){a+=front[j][k];n++;}s.Back[i][k]=a/n;}
            return s;
        }

        // Bends one cliff scan over the bank. The scans are open sheets, so the sheet stays outside the ground everywhere except
        // along its border, which dips into the bank: no holes, and no open back in sight.
        // The scan keeps its own proportions. What is taller than the bank is cut off below the snow at its upper edge.
        // mid, wide: place and width along the shore, m. low, high: heights as parts of the bank's height. high over 1 climbs the slope above.
        // outward: how far the scan's relief stands out, times its natural size. body: least thickness in front of the bank, m.
        // tilt: sideways lean, m per m of height. taper: run out low at both ends. veil: snow on the border, 0 to 1. snow: extra snow on level places.
        void Drape(Shape shape,Shore shore,float mid,float wide,float low,float high,float outward,float body,float tilt,bool taper,float veil,int seed,float snow)
        {
            mid=Max(wide*.5f+1,Min(shore.Foot.Length-2-wide*.5f,mid)); // a piece past the shore's end would be cut off upright there
            V size=shape.Size;float hand=H(seed,2101)<.5f?-1:1; // hand: -1 mirrors the scan
            int n=shape.P.Length;var p=new V[n];var deep=new bool[n];var cover=new float[n]; // placed points, hidden in the ground, snow from the border
            float lip=shore.Top(mid),under=shore.Base(mid)-1.3f, // heights of the bank's edges at the middle, m; under is just below the beach
                  scale=wide/size.X;                              // times natural size, the same in every direction
            for(int i=0;i<n;i++)
            {
                V v=shape.P[i];float u=(v.X-shape.Low.X)/size.X,t=(v.Y-shape.Low.Y)/size.Y; // place in the scan, 0 to 1
                // Mostly one height for the whole piece: following every dip of the bank would shear it into slanted slabs.
                float s=mid+hand*(u-.5f)*wide,own=shore.Top(s),band=(own>0?Mix(lip,own,.35f):lip)-under,
                      h=under+band*low+t*size.Y*scale,                                            // height, m
                      crest=under+band*high*(taper?.45f+.55f*Ease(0,.34f,Min(u,1-u)):1);          // where the rock ends above, m
                s+=tilt*(t-.5f)*band*(high-low);
                float edge=Min(Min(u,1-u)/.17f,Min(Min((1-t)/.14f,(crest-h)/(.14f*band*(high-low))),low>0?t/.13f:1)); // 0 at the piece's border, 1 well inside
                float full=Ease(0,1,edge+.22f*F(new V(s,0,h),4,2102)),           // the same, with a wandering line
                      stand=body+Max(0,Min(3.4f,v.Z*scale*outward)+.9f),         // thickness here, m
                      show=stand*full-.7f*(1-full);                              // the border ends .7 m inside the bank
                p[i]=shore.Point(s,shore.At(s,h)-show)+Y*h;
                float over=Outside(p[i])-2.2f;if(over>0)p[i]+=shore.Inland(s)*over; // over: past the limit in front of the coast, m
                deep[i]=show<-.35f||p[i].Y<-.6f;
                cover[i]=veil*Ease(1.5f,.1f,show)*Ease(.9f,2.8f,p[i].Y);         // the waves keep the foot free of snow
            }
            V along=shore.Point(mid+1,0)-shore.Point(mid-1,0);
            Emit(shape,p,deep,cover,V.Dot(V.Cross(along*hand,Y),-shore.Inland(mid))>0,snow,shore.Inland(mid));
        }

        // Sets one whole rock. p: ground point, m. size: its longest side, m. sunk: part of its height below the ground.
        void Rock3(Shape shape,V p,float size,float sunk,int seed,float snow)
        {
            V s=shape.Size;float k=size/Max(s.X,s.Z),turn=Turn*H(seed,2110),lean=.32f*R(seed,2111),roll=.32f*R(seed,2112);
            V x=new V(Cos(turn),lean,Sin(turn)),z=new V(-Sin(turn),roll,Cos(turn));x=V.Normalize(x);V y=Unit(V.Cross(z,x),Y);if(y.Y<0)y=-y;z=V.Normalize(z-x*V.Dot(z,x));
            x*=k*(.85f+.4f*H(seed,2113));y*=k*(.8f+.45f*H(seed,2114));z*=k;if(H(seed,2115)<.5f)x=-x;
            int n=shape.P.Length;var q=new V[n];var deep=new bool[n];p.Y-=sunk*s.Y*y.Length();
            for(int i=0;i<n;i++){V v=shape.P[i];q[i]=p+x*v.X+y*(v.Y-shape.Low.Y)+z*v.Z;deep[i]=HeightAt(Flat(q[i]))>q[i].Y+.25f;}
            Emit(shape,q,deep,null,V.Dot(V.Cross(x,y),z)>0,snow,default);
        }

        // Writes one placed scan. p: the placed points. deep: hidden in the ground or the sea. cover: snow from the scan's border, 0 to 1, or null.
        // same: the placement kept left and right. snow: extra snow on level places.
        // inland: unit direction away from the sea, or zero. Triangles that face that way lie folded against the bank and are left out.
        // Snow is a weight per corner. The shader blends PackedSnow over the rock with it, so the edge follows cracks and ledges, not triangles.
        void Emit(Shape shape,V[] p,bool[] deep,float[] cover,bool same,float snow,V inland)
        {
            var normal=new V[p.Length];float sign=same?1:-1; // normal: sums of the faces around each point. sign: which way the scan's triangles turn
            for(int i=0;i<shape.I.Length;i+=3){int a=shape.I[i],b=shape.I[i+1],c=shape.I[i+2];V f=sign*V.Cross(p[b]-p[a],p[c]-p[a]);normal[a]+=f;normal[b]+=f;normal[c]+=f;}
            var white=new float[p.Length]; // snow at each point, 0 to 1
            for(int i=0;i<p.Length;i++)
            {
                normal[i]=Unit(normal[i],Y);V q=p[i];
                float level=Sat(.5f+3*(normal[i].Y-.8f+snow+.14f*F(q,3.1f,2120)+.08f*F(q,1.3f,2121)))*Ease(.8f,1.9f,q.Y); // snow that lies on ledges
                white[i]=Max(level,cover==null?0:cover[i]);
            }
            for(int i=0;i<shape.I.Length;i+=3)
            {
                int a=shape.I[i],b=shape.I[i+1],c=shape.I[i+2];if(deep[a]&&deep[b]&&deep[c])continue;
                V f=sign*V.Cross(p[b]-p[a],p[c]-p[a]);if(f.LengthSquared()<1e-12f||V.Dot(f,inland)>.1f*f.Length())continue; // f: outward, twice the area. T refuses thinner ones too
                T(Scan,p[a],p[b],p[c],f,shape.U[i],shape.U[i+1],shape.U[i+2],normal[a],normal[b],normal[c]);
                Whiten(p[a],p[b],p[c],white[a],white[same?b:c],white[same?c:b]); // f is the triangle's own cross product or its opposite, so T swapped the last two corners exactly when sign is -1
            }
        }

        // a, b, c: corners of the scan triangle that T has just written. ka, kb, kc: its snow, 0 to 1, in the order T wrote the corners.
        void Whiten(V a,V b,V c,float ka,float kb,float kc){List<float> k=Bucket(Scan,a,b,c).Cover;k.Add(ka);k.Add(kb);k.Add(kc);}

        // Gives a bare wall of the terrain the look of the scans, for the sides of the towers that no scan reaches.
        // a, b, c: corners, m. f: outward.
        void Crag(V a,V b,V c,V f)
        {
            V n=V.Cross(b-a,c-a);if(n.LengthSquared()<1e-12f)return;bool turn=V.Dot(n,f)<0;n=V.Normalize(turn?-n:n); // turn: T will swap b and c
            // Mountainside fills the sheet from 0 to .5 across and .5 to 1 upward and is 10 m wide. Folding back and forth over its middle 9 m leaves no seam.
            UV At(V p)=>new UV(.025f+.45f*Fold((Abs(n.X)>Abs(n.Z)?p.Z:p.X)/9),.525f+.45f*Fold(p.Y/9)); // place in the sheet
            float White(V p)=>Sat(.5f+3*(n.Y-.72f+.14f*F(p,3.1f,2120)+.08f*F(p,1.3f,2121)));             // snow on level places
            T(Scan,a,b,c,f,At(a),At(b),At(c));Whiten(a,b,c,White(a),White(turn?c:b),White(turn?b:c));
        }
        static float Fold(float x)=>Abs(2*Frac(x*.5f)-1); // x: any number. Returns 0 to 1, up and down again

        // from: cliff shapes in the order of the sheet: Coastal Cliff 02 in two sections, Coastal Cliff 01 in five, perhaps Mountainside, and Namaqualand Cliff 02 last.
        // a, b: random, 0 to 1. Prefers the last, which has the sharpest cracks and joints, then the first two. The five wide ones have little detail up close.
        static Shape Pick(List<Shape> from,float a,float b)=>
            a<.5f?from[from.Count-1]:a<.82f?from[b<.5f?0:1]:from[2+(int)(b*(from.Count-3))%(from.Count-3)];

        // Rock faces along one shore. tier: height of one course of rock, m; the cape has several courses, a bluff one.
        // light: use the versions with half the triangles. bare: share of places left as snow. climb: most that rock rises past the bank's edge,
        // as a part of the bank's height. stop: triangle limit.
        void RockShore(List<Shape> shapes,Shore shore,float tier,bool light,float bare,float climb,int seed,int stop)
        {
            var cliffs=Only(shapes,light?3:0);var broad=new List<Shape>();foreach(Shape q in cliffs)if(q.Size.X>1.5f*q.Size.Y)broad.Add(q); // an upright scan stands on a low bank like a gravestone
            int length=shore.Foot.Length; // m
            for(float s=4;s<length-4;) // s: middle of the next piece, m along the shore
            {
                int id=seed++;float top=shore.Top(s)-shore.Base(s);V at=shore.Point(s,0); // id: this place's seed. top: height of the bank, m
                if(top<2.4f||Harbour(at)>.04f){s+=5;continue;}
                int rows=Bigger(1,(int)Round(top/tier));bool tower=tier<20;float step=1e9f; // rows: courses of rock. step: narrowest piece, m
                float rise=climb*Ease(-.05f,.42f,F(at,64,2138)); // rock past the bank's edge here: broad high places, low ones between
                for(int r=0;r<rows;r++)
                {
                    int code=id*17+r;var from=tower&&rows>1?cliffs:broad;Shape shape=Pick(from,H(code,2130),H(code,2139));
                    float low=r==0?0:(r-.22f)/rows,high=tower?(r==rows-1?1.1f+.16f*H(code,2136):(r+1.28f)/rows):.82f+.24f*H(code,2136)+rise,      // a bluff's rock reaches different heights
                          tall=(top+1.3f)*(high-low),                                                                       // height, m
                          wide=Max(tower?9:12,tall*shape.Size.X/shape.Size.Y*(1.02f+.3f*H(code,2131)));                     // width, m: always enough scan for the height
                    if(triangles+700<stop&&(tower||rise>.2f*climb&&climb>0||H(code,2132)>=bare))
                        Drape(shape,shore,s+wide*.12f*R(code,2133),wide,low,high,1.05f+.3f*H(code,2134),tower?.8f:.25f+rise,tower?0:.4f*R(code,2137),!tower,tower?.45f:1,code,.05f);
                    step=Min(step,wide);
                }
                s+=step*(rows>1?.6f:.62f);
            }
        }

        // Low tussocks of straw at the upper edge of the rock, in loose groups. A flat six-sided mound each, wide enough to be seen from the water.
        // gap: mean distance between groups, m. stop: triangle limit.
        void Tussocks(Shore shore,float gap,int seed,int stop)
        {
            for(float s=5;s<shore.Foot.Length-5;s+=gap*(.4f+1.2f*H(seed,2150))) // s: middle of the next group, m along the shore
            {
                int id=seed++;float top=shore.Top(s);if(top<2.5f||Harbour(shore.Point(s,0))>.04f)continue; // top: height of the bank's edge, m
                int count=9+(int)(12*H(id,2151)); // tussocks in the group
                for(int j=0;j<count&&triangles+6<stop;j++)
                {
                    int code=id*19+j;float q=s+3.6f*R(code,2152)*(1+H(code,2163)),size=.3f+1.1f*H(code,2153)*H(code,2164);                        // place along the shore and half width, m
                    V p=shore.Point(q,shore.At(q,shore.Top(q))+.2f+4.2f*H(code,2154)*H(code,2155)),along=shore.Inland(q); // middle, m, and the way the straw is combed
                    V side=V.Cross(Y,along);var rim=new V[6];                                                     // rim: corners on the ground, m
                    for(int i=0;i<6;i++){float a=Turn*(i+.4f*R(code,2156+i))/6;V r=p+(along*(.8f*Cos(a))+side*(1.25f*Sin(a)))*size;rim[i]=Flat(r)+Y*(HeightAt(r)-.06f);}
                    V peak=Flat(p)-along*(.2f*size)+Y*(HeightAt(p)+size*(.16f+.16f*H(code,2162)));                 // highest point, leaning downhill, m
                    for(int i=0;i<6;i++)Tri(Grass,rim[i],rim[(i+1)%6],peak,Y);
                }
            }
        }

        // Boulders and stones: at the foot, and a few on the broken upper edge. gap: mean distance between groups, m.
        void Fallen(List<Shape> shapes,Shore shore,float gap,float large,int seed,int stop)
        {
            var boulders=Only(shapes,1);var stones=Only(shapes,2);
            for(float s=3;s<shore.Foot.Length-3;s+=gap*(.4f+1.2f*H(seed,2140)))
            {
                int id=seed++;float top=shore.Top(s);if(top<2||Harbour(shore.Point(s,0))>.04f)continue;
                int n=2+(int)(4*H(id,2141));
                for(int j=0;j<n&&triangles+500<stop;j++)
                {
                    int code=id*13+j;bool big=j==0&&H(code,2142)<.55f,rim=!big&&H(code,2143)<.14f;
                    float size=big?large*(.45f+.55f*H(code,2144)):rim?(1.2f+1.6f*H(code,2144))*Max(1,large*.28f):.6f+1.9f*H(code,2144)*H(code,2145);
                    float q=s+gap*.45f*R(code,2146),d=rim?shore.At(q,shore.Top(q))+.4f:size*.35f-1.2f+3.2f*H(code,2147);
                    V p=shore.Point(q,d);p+=shore.Inland(q)*Max(0,Outside(p)+size*.75f-2.5f);p.Y=Max(-.5f,HeightAt(p));var from=big?boulders:stones;
                    Rock3(from[(int)(H(code,2148)*from.Count)%from.Count],p,size,.3f+.2f*H(code,2149),code,.03f);
                }
            }
        }

        // Covers the cape, the north and west bluffs, then the south coast, within limit triangles.
        void PlaceScans(int limit)
        {
            if(scans==null)return;
            var all=Shapes(scans);int start=triangles;
            var cape=new V[56];for(int i=0;i<cape.Length;i++){float e=700+i*9.8f;cape[i]=P(e,CapeFoot(e));}
            Shore head=Walk(cape,75,68,true),
                  bluff=Walk(new[]{P(690,1180),P(540,1130),P(400,1010),P(260,1040),P(160,960),P(70,930),P(120,800),P(95,660),P(125,520)},34,18),
                  south=Walk(new[]{P(138,252),P(290,185),P(430,95),P(620,60),P(800,130),P(900,90),P(1040,40),P(1110,8)},30,18);
            int Upto(float part)=>start+(int)(limit*part);
            RockShore(all,head,18,false,0,0,61000,Upto(.52f));Fallen(all,head,13,6.5f,62000,Upto(.56f));
            RockShore(all,bluff,30,false,.1f,.7f,63000,Upto(.78f));Fallen(all,bluff,11,3.4f,64000,Upto(.82f));Tussocks(bluff,17,67000,Upto(.85f));
            RockShore(all,south,30,true,.14f,.12f,65000,Upto(.96f));Fallen(all,south,15,3.4f,66000,Upto(.98f));Tussocks(south,22,68000,Upto(1));
        }
    }
}
