using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Noio Bay's ground, from the hills down over the reefs to the deep sea floor, the mountains behind it, and the top and sides of the pier.
    // The sea floor is the one boats run aground on, because the water is clear enough to steer by it. Exact at each corner of the drawn
    // grid. Between corners it is hardly ever deeper, see Docs/Noio-Bay.md.
    // Hull world metres. East is +X, north is +Z, up is +Y.
    public sealed partial class NoioLand
    {
        const string Ground="Ground",Slab="Slab",Ridge="Ridge",Kit="Kit";
        public static readonly string[] Surfaces={Ground,Slab,Ridge,Kit};
        public const float Deck=.6f;                          // Top of the pier, metres above the sea.
        const float Side=4096;                                // Metres that the ground's one texture covers, from the south-west corner of the drawn ground.
        const float Fine=10,Coarse=80;                        // Metres between two corners on the chart, where they lie on the depth numbers of NoioBay, and at most far from it.
        const float Sag=.1f;                                  // Half the metres by which the two ways to split a square of ground must differ before the shallower one is taken.
        const float Tile=6;                                   // Metres that the pier's texture covers.
        const float Foot=7;                                   // How far down the pier's sides go, metres. Deeper than the dredged berth.
        static readonly int[] lie=Heights(NoioBay.LieText),ridge=Heights(NoioBay.RidgeText); // Heights as stored: the ground, and the mountains.
        static readonly byte[] sand=SoundingLand.Bytes(NoioBay.SandText),mud=SoundingLand.Bytes(NoioBay.MudText);
        static int[] Heights(string text)
        {
            var b=SoundingLand.Bytes(text);var h=new int[b.Length/2];
            for(int i=0;i<h.Length;i++)h[i]=b[2*i]|b[2*i+1]<<8;
            return h;
        }
        public sealed class Piece
        {
            public string Surface;                             // One of Surfaces, or SoundingArt.Lamp for lamp glass.
            public readonly List<V> Points=new List<V>();      // Three for each triangle, world metres.
            public readonly List<V> Normals=new List<V>();     // Shading directions, one for each point.
            public readonly List<UV> Uv=new List<UV>();        // Texture places, one for each point.
        }
        public readonly List<Piece> Pieces=new List<Piece>();
        public NoioLand(){Terrain();Mountains();Pier();Harbor();}

        // One number of a table of the drawn ground, blended between its four nearest. e,n: chart metres.
        static float Read(Func<int,float> table,float e,float n)
        {
            int rows=lie.Length/NoioBay.GroundColumns;
            float x=Math.Clamp((e-NoioBay.GroundE)/NoioBay.GroundStep,0,NoioBay.GroundColumns-1.001f),y=Math.Clamp((n-NoioBay.GroundN)/NoioBay.GroundStep,0,rows-1.001f);
            int i=(int)x,j=(int)y;float u=x-i,v=y-j;           // Whole step, and how far on to the next.
            float At(int a,int b)=>table(b*NoioBay.GroundColumns+a);
            return (At(i,j)*(1-u)+At(i+1,j)*u)*(1-v)+(At(i,j+1)*(1-u)+At(i+1,j+1)*u)*v;
        }
        // Height of the ground above the sea, metres. e,n: chart metres, also past the chart's edge.
        public static float Up(float e,float n)
        {
            float real=Read(i=>lie[i]/20f-300,e,n);
            if(real>10)real=10+(real-10)*.4f;                  // Distances are squeezed to about a quarter, so full height would stand up like a wall.
            float foot=Math.Clamp(-e/400,0,1);                 // 1 inland behind the pier, where the squeezed mountains would hide the real ones.
            if(real>15)real+=(15+30*(1-Exp((15-real)/30))-real)*foot; // At most 45 m high there.
            float ce=Math.Clamp(e,0,ChartedWater.Width),cn=Math.Clamp(n,0,ChartedWater.Height); // The nearest point of the chart.
            float off=Max(Abs(e-ce),Abs(n-cn));                // Metres past its edge.
            if(off>=100)return real;
            V p=ChartedWater.P(ce,cn);
            float shore=float.MaxValue;                        // Metres to the natural shore, negative on land.
            foreach(var land in NoioBay.Coast)shore=Min(shore,BellWater.Gap(p,land));
            float here=shore>0?-NoioBay.Map.Bed(p):Min(-shore*.25f,Max(real,1.2f)); // The charted shore, with a bank behind it.
            return here+(real-here)*off/100;                   // Over 100 m the chart's own ground becomes the survey's.
        }
        // Lines of a grid that is fine over the chart and gets coarser away from it. to: the chart's size. low, high: ends of the drawn ground.
        static float[] Lines(float to,float low,float high)
        {
            var at=new List<float>();
            for(float x=0;x<to;x+=Fine)at.Add(x);
            at.Add(to);
            for(float step=Fine,x=to;x<high;){step=Min(Coarse,step*1.25f);x=Min(high,x+step);at.Add(x);}
            for(float step=Fine,x=0;x>low;){step=Min(Coarse,step*1.25f);x=Max(low,x-step);at.Insert(0,x);}
            return at.ToArray();
        }
        void Terrain()
        {
            float east=NoioBay.GroundE+(NoioBay.GroundColumns-1)*NoioBay.GroundStep,north=NoioBay.GroundN+(lie.Length/NoioBay.GroundColumns-1)*NoioBay.GroundStep;
            float[] x=Lines(ChartedWater.Width,NoioBay.GroundE,east),y=Lines(ChartedWater.Height,NoioBay.GroundN,north);
            int wide=x.Length;
            var at=new V[wide*y.Length];
            Parallel.For(0,y.Length,j=>{for(int i=0;i<wide;i++){V p=ChartedWater.P(x[i],y[j]);p.Y=Up(x[i],y[j]);at[j*wide+i]=p;}});
            V Lean(int i,int j)                                // Shading direction of a corner, from its neighbours.
            {
                V a=at[j*wide+Math.Max(i-1,0)],b=at[j*wide+Math.Min(i+1,wide-1)],c=at[Math.Max(j-1,0)*wide+i],d=at[Math.Min(j+1,y.Length-1)*wide+i];
                return V.Normalize(V.Cross(d-c,b-a));
            }
            const int block=50;                                // Corners along one side of a piece, so the game can skip what is out of sight.
            var parts=new Dictionary<(int,int),Piece>();
            for(int j=0;j+1<y.Length;j++)for(int i=0;i+1<wide;i++)
            {
                V a=at[j*wide+i],b=at[j*wide+i+1],c=at[(j+1)*wide+i+1],d=at[(j+1)*wide+i]; // South-west corner, then counterclockwise.
                if(!parts.TryGetValue((i/block,j/block),out var p))Pieces.Add(parts[(i/block,j/block)]=p=new Piece{Surface=Ground});
                void Corner(int s,int t,V point){p.Points.Add(point);p.Normals.Add(Lean(i+s,j+t));p.Uv.Add(new UV((x[i+s]-NoioBay.GroundE)/Side,(y[j+t]-NoioBay.GroundN)/Side));}
                float sag=(a.Y+c.Y-b.Y-d.Y)/4;                 // Metres that a split from a to c lies above the charted floor in the middle, and one from b to d below it.
                if(Abs(sag)>Sag && Max(Max(a.Y,c.Y),Max(b.Y,d.Y))>-6?sag>0:Abs(a.Y-c.Y)<Abs(b.Y-d.Y)){Corner(0,0,a);Corner(0,1,d);Corner(1,1,c);Corner(0,0,a);Corner(1,1,c);Corner(1,0,b);} // Along the flatter way, so reef edges stay smooth. In shallow water the shallower way, so nobody trusts depth that isn't there.
                else {Corner(0,0,a);Corner(0,1,d);Corner(1,0,b);Corner(1,0,b);Corner(0,1,d);Corner(1,1,c);}
            }
        }
        // The Koʻolau mountains at true size, from the drawn ground's west edge to just behind the crest. Water covers them where the real bay reaches farther in.
        void Mountains()
        {
            int wide=NoioBay.RidgeColumns,rows=ridge.Length/wide;
            float north=NoioBay.GroundN+(lie.Length/NoioBay.GroundColumns-1)*NoioBay.GroundStep; // Where the drawn ground ends.
            var at=new V[ridge.Length];
            for(int j=0;j<rows;j++)
            {
                float n=NoioBay.RidgeN+j*NoioBay.RidgeStep,edge=n<NoioBay.GroundN || n>north?-9:Up(NoioBay.GroundE,n); // edge: height to end at. Under water where no drawn ground follows.
                for(int i=0;i<wide;i++)
                {
                    float near=Math.Clamp((i-wide+11)/10f,0,1);near=near*near*(3-2*near); // 1 at the drawn ground, 0 from 500 m behind it.
                    float up=ridge[j*wide+i]-10;
                    at[j*wide+i]=ChartedWater.P(NoioBay.RidgeE+i*NoioBay.RidgeStep,n)+V.UnitY*(up+(edge-up)*near);
                }
            }
            V Lean(int i,int j)                                // Shading direction of a corner, from its neighbours in sight.
            {
                int Seen(int a,int b)=>ridge[b*wide+a]>0?b*wide+a:j*wide+i;
                V a=at[Seen(Math.Max(i-1,0),j)],b=at[Seen(Math.Min(i+1,wide-1),j)],c=at[Seen(i,Math.Max(j-1,0))],d=at[Seen(i,Math.Min(j+1,rows-1))];
                V up=V.Cross(d-c,b-a);
                return up.LengthSquared()>0?V.Normalize(up):V.UnitY;
            }
            const int block=88;                                // Rows in one piece.
            Piece p=null;
            for(int j=0;j+1<rows;j++)
            {
                if(j%block==0)Pieces.Add(p=new Piece{Surface=Ridge});
                for(int i=0;i+1<wide;i++)
                {
                    int a=j*wide+i,b=a+1,c=b+wide,d=a+wide;    // South-west corner, then counterclockwise.
                    if(ridge[a]==0 || ridge[b]==0 || ridge[c]==0 || ridge[d]==0 || Max(Max(at[a].Y,at[b].Y),Max(at[c].Y,at[d].Y))<-6)continue; // Out of sight behind the crest, or deep down.
                    foreach(int k in Abs(at[a].Y-at[c].Y)<Abs(at[b].Y-at[d].Y)?new[]{a,d,c,a,c,b}:new[]{a,d,b,b,d,c})
                    {p.Points.Add(at[k]);p.Normals.Add(Lean(k%wide,k/wide));p.Uv.Add(new UV((float)(k%wide)/(wide-1),(float)(k/wide)/(rows-1)));}
                }
            }
        }
        // The state pier as a plain slab with straight sides. Harbor puts everything on it.
        void Pier()
        {
            foreach(var outline in NoioBay.Docks)
            {
                var p=new Piece{Surface=Slab};Pieces.Add(p);
                float area=0;                                  // Twice the area inside. Its sign tells which way round the corners go.
                for(int i=0;i<outline.Length;i++){V a=outline[i],b=outline[(i+1)%outline.Length];area+=a.X*b.Z-b.X*a.Z;}
                var ring=new List<V>(outline);if(area<0)ring.Reverse(); // Counterclockwise from above.
                void Tri(V a,V b,V c,V up,Func<V,UV> uv){foreach(var q in new[]{a,b,c}){p.Points.Add(q);p.Normals.Add(up);p.Uv.Add(uv(q));}}
                float along=0;                                 // Metres round the outline.
                for(int i=0;i<ring.Count;i++)
                {
                    V a=ring[i],b=ring[(i+1)%ring.Count],way=V.Normalize(b-a),face=new V(way.Z,0,-way.X),top=V.UnitY*Deck,low=-V.UnitY*Foot; // face: out over the water.
                    float from=along;UV Side(V q)=>new UV((from+V.Dot(q-a,way))/Tile,q.Y/Tile);
                    Tri(a+low,a+top,b+top,face,Side);Tri(a+low,b+top,b+low,face,Side);along+=V.Distance(a,b);
                }
                // The top: cuts off one corner after another that sticks out and has no other corner in it.
                static float Turn(V a,V b,V c)=>(b.X-a.X)*(c.Z-a.Z)-(b.Z-a.Z)*(c.X-a.X);
                for(int tries=0;ring.Count>2 && tries<=ring.Count;)
                {
                    V a=ring[^1],b=ring[0],c=ring[1];
                    bool ear=Turn(a,b,c)>0;
                    for(int i=2;i<ring.Count-1 && ear;i++)ear=!(Turn(a,b,ring[i])>=0 && Turn(b,c,ring[i])>=0 && Turn(c,a,ring[i])>=0);
                    if(ear || Turn(a,b,c)==0)
                    {
                        V up=V.UnitY*Deck;
                        if(ear)Tri(a+up,c+up,b+up,V.UnitY,q=>new UV(q.X/Tile,q.Z/Tile));
                        ring.RemoveAt(0);tries=0;
                    }
                    else{ring.Add(b);ring.RemoveAt(0);tries++;}
                }
            }
        }

        // One texture: color, bumps, and a mask of metal, shade, detail and smoothness, as in the other regions.
        public sealed class Maps
        {
            public readonly byte[] Colour,Normal,Mask;            // Four bytes a pixel, as in SoundingLand.Maps.
            static V C(float r,float g,float b)=>new V(r,g,b)/255;
            // Smooth noise, 0 to 1. seed: another pattern for each.
            static float Noise(float x,float y,int seed)
            {
                int i=(int)Floor(x),j=(int)Floor(y);float u=x-i,v=y-j;u=u*u*(3-2*u);v=v*v*(3-2*v);
                float D(int a,int b){uint h=(uint)(a*374761393+b*668265263+seed*974711);h=(h^h>>13)*1274126177;return ((h^h>>16)&0xffffff)/16777216f;}
                return (D(i,j)*(1-u)+D(i+1,j)*u)*(1-v)+(D(i,j+1)*(1-u)+D(i+1,j+1)*u)*v;
            }
            // Noise of several sizes. size: metres across the largest patches.
            static float Patches(float e,float n,float size,int seed)=>
                .5f*Noise(e/size,n/size,seed)+.27f*Noise(e/size*2.1f,n/size*2.1f,seed+1)+.15f*Noise(e/size*4.3f,n/size*4.3f,seed+2)+.08f*Noise(e/size*8.9f,n/size*8.9f,seed+3);
            static float Ease(float a,float b,float x){x=Math.Clamp((x-a)/(b-a),0,1);return x*x*(3-2*x);}
            // Color of the ground and how much of the fine bumps shows, 0 to 1. e,n: chart metres. up: height. steep: rise over run.
            internal static (V Color,float Rough) Paint(float e,float n,float up,float steep)
            {
                float wide=Patches(e,n,60,1),fine=Patches(e,n,9,5);
                if(up>.25f)
                {
                    V grass=V.Lerp(C(58,84,38),C(104,116,58),fine),forest=V.Lerp(C(22,44,22),C(46,74,32),fine);
                    V color=V.Lerp(grass,forest,Ease(.35f,.55f,wide+Math.Clamp(up/60,0,.25f)));
                    color=V.Lerp(color,V.Lerp(C(112,58,38),C(74,58,46),fine),Ease(.9f,1.5f,steep+fine*.5f)); // Red soil and dark rock where it is steep.
                    return (V.Lerp(C(196,180,142),color,Ease(.6f,1.6f,up+fine)),.8f);          // A narrow beach along the water.
                }
                float share=Read(i=>sand[i]/15f,e,n),silt=Read(i=>mud[i]/15f,e,n);
                // Coral grows in patches with sharp edges, and covers the steep sides of the reefs.
                float bare=Ease(.42f,.58f,share+(wide-.5f)*.9f+(fine-.5f)*.5f-Ease(.15f,.5f,steep)*.6f*(1-silt)); // 1 is plain sand.
                V coral=V.Lerp(V.Lerp(C(64,58,36),C(128,112,66),fine),C(118,104,92),Ease(.6f,.8f,Patches(e,n,23,9))*.6f);
                V white=V.Lerp(C(206,194,160),C(232,222,192),fine);
                V bottom=V.Lerp(coral,white,bare);
                V silted=V.Lerp(C(96,100,78),C(120,120,94),wide);
                return (V.Lerp(bottom,silted,silt*Ease(.1f,.3f,1-steep)),(1-bare)*(1-.7f*silt));
            }
            // Rain has cut the cliffs into upright folds. Depth of a fold, 0 to 1. e,n: chart metres. The folds run downhill, from west to east.
            static float Fold(float e,float n)
            {
                float bend=60*Patches(e,n,700,21),fold=.65f*Noise((n+bend)/95,e/900,31)+.35f*Noise((n+bend)/42,e/500,37);
                return fold*fold*(3-2*fold);
            }
            // The mountains' texture. It covers their whole table once, so its pixels are longer from south to north than from west to east.
            void Cliffs(int size)
            {
                int wide=NoioBay.RidgeColumns,rows=ridge.Length/wide;
                float across=(wide-1)*NoioBay.RidgeStep/size,along=(rows-1)*NoioBay.RidgeStep/size; // Metres from one pixel to the next.
                Parallel.For(0,size,j=>
                {
                    for(int i=0;i<size;i++)
                    {
                        float x=(i+.5f)*across/NoioBay.RidgeStep,y=(j+.5f)*along/NoioBay.RidgeStep; // Place in the table.
                        float High(float a,float b)                      // Height there, metres.
                        {
                            a=Math.Clamp(a,0,wide-1.001f);b=Math.Clamp(b,0,rows-1.001f);int s=(int)a,t=(int)b;float u=a-s,v=b-t;
                            float H(int p,int q)=>ridge[q*wide+p];
                            return (H(s,t)*(1-u)+H(s+1,t)*u)*(1-v)+(H(s,t+1)*(1-u)+H(s+1,t+1)*u)*v-10;
                        }
                        float e=NoioBay.RidgeE+x*NoioBay.RidgeStep,n=NoioBay.RidgeN+y*NoioBay.RidgeStep;
                        float up=High(x,y),dx=High(x+.6f,y)-High(x-.6f,y),dy=High(x,y+.6f)-High(x,y-.6f);
                        float steep=Sqrt(dx*dx+dy*dy)/(1.2f*NoioBay.RidgeStep),cliff=Ease(.35f,.8f,steep); // Rise over run, and 0 on flat land to 1 on the cliffs.
                        float fine=Patches(e,n,120,41),wood=Patches(e,n,420,45),fold=Fold(e,n);
                        V low=V.Lerp(V.Lerp(C(74,96,48),C(38,62,32),Ease(.3f,.6f,wood)),C(118,116,92),Ease(.6f,.75f,fine)*(1-Ease(20,90,up))*.6f); // Woods and fields, with homes low down.
                        V green=V.Lerp(C(20,38,24),C(74,102,52),fold*.8f+fine*.2f);        // The cliffs are green too. Their folds are dark inside.
                        green=V.Lerp(green,C(84,84,72),Ease(1.5f,2.3f,steep+fine*.8f)*.45f); // Bare rock where it is steepest.
                        V color=V.Lerp(low,green,cliff);
                        const float reach=9,deep=40;                     // Metres to each side for the slope of the folds, and how deep they are.
                        float tilt=(Fold(e,n+reach)-Fold(e,n-reach))*deep/(2*reach)*cliff;
                        V bump=V.Normalize(new V(0,-tilt,1));
                        int at=4*(j*size+i);
                        Colour[at]=B(color.X);Colour[at+1]=B(color.Y);Colour[at+2]=B(color.Z);Colour[at+3]=255;
                        Normal[at]=128;Normal[at+1]=B(bump.Y*.5f+.5f);Normal[at+2]=B(bump.Z*.5f+.5f);Normal[at+3]=255;
                        Mask[at]=0;Mask[at+1]=B(1-.35f*cliff*(1-fold));Mask[at+2]=0;Mask[at+3]=B(.1f);
                    }
                });
            }
            public Maps(string surface)
            {
                bool slab=surface==Slab,kit=surface==Kit;
                int size=slab?512:kit?640:2048;                       // Pixels along one side: 1 cm of the pier, 5 cm of the harbor's paint or 2 m of the ground.
                Colour=new byte[size*size*4];Normal=new byte[size*size*4];Mask=new byte[size*size*4];
                if(surface==Ridge){Cliffs(size);return;}
                Parallel.For(0,size,j=>
                {
                    for(int i=0;i<size;i++)
                    {
                        V color;float rough=1,smooth=.2f;
                        if(kit)
                        {
                            int cell=i*Cells/size+Cells*(j*Cells/size);        // Its square of paint. Those past the last one stay black.
                            float fine=Noise(i/3f,j/3f,51),wide=Patches(i,j,40,53);
                            color=cell<Tints.Length?Tints[cell]/255*(.82f+.12f*fine+.16f*wide):V.Zero;
                            smooth=(Tone)cell is Tone.Glass?.85f:(Tone)cell is Tone.Hull or Tone.Blue or Tone.Silver?.45f:.18f;rough=0;
                        }
                        else if(slab)
                        {
                            float a=2*PI*i/size,b=2*PI*j/size;             // Walks round two circles, so the texture repeats without a seam.
                            float stain=Patches(3*Cos(a)+7*Cos(b)+40,3*Sin(a)+7*Sin(b)+40,2.2f,3);
                            color=V.Lerp(C(120,117,108),C(166,162,150),stain);if(i<3 || j<3)color*=.6f; // A joint every 6 m.
                        }
                        else
                        {
                            float e=NoioBay.GroundE+(i+.5f)*Side/size,n=NoioBay.GroundN+(j+.5f)*Side/size;
                            const float step=6;                          // Metres to each side for the slope.
                            float bed=Up(e,n),dx=Up(e+step,n)-Up(e-step,n),dy=Up(e,n+step)-Up(e,n-step);
                            (color,rough)=Paint(e,n,bed,Sqrt(dx*dx+dy*dy)/(2*step));
                            smooth=bed>.25f?.12f:.25f;
                        }
                        int at=4*(j*size+i);
                        Colour[at]=B(color.X);Colour[at+1]=B(color.Y);Colour[at+2]=B(color.Z);Colour[at+3]=255;
                        Normal[at]=Normal[at+1]=128;Normal[at+2]=Normal[at+3]=255; // The shape itself has the big bumps, and the detail map the small ones.
                        Mask[at]=0;Mask[at+1]=230;Mask[at+2]=B(rough);Mask[at+3]=B(smooth);
                    }
                });
            }
            static byte B(float x)=>(byte)(Math.Clamp(x,0,1)*255+.5f);
        }
    }
}
