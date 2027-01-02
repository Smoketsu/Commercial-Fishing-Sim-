using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using static Minnow.Soundings;

namespace Minnow
{
    // Same bottom-up RGBA instrument and marine type strip for Unity and portable review.
    public sealed partial class Plotter
    {
        public const string OpenTable="N  Open the chart";
        public static string TablePrompt(bool moving,bool open,bool occupied,string other)
        {
            if(open)return "";
            if(other!=null)return "Chart in use by "+other;
            if(moving)return OpenTable;
            return occupied ? "Release N  Stop scanning":"Hold N  Scan ahead";
        }

        public const int W=1200,H=700;
        public const int MidX=CX,MidY=CY; // Middle of the chart, screen pixels.
        public static float Fit(float w,float h,float pref)=>Min(w/(W+32),h/(H+44))*Min(1,pref);
        const int X=22,Y=84,R=730,B=550,CX=376,CY=317;
        const int Chalk=0xE5F2EB,Teal=0x60EBD0,Muted=0x93AFB5,Amber=0xFFBF59,
            Ink=0x081922,Hot=0xFF7850,Rule=0x38535A,Blue=0x83CCEF,Land=0xB5AC8B;
        public readonly byte[] Pixels=new byte[W*H*4];
        readonly byte[] baseMap=new byte[W*H*4],font;
        readonly V[] trail=new V[96];
        int tail,size;
        public V Center=At(2,-25);
        public float Zoom=1.8f;
        Region sailed;                    // Region the boat's trail was recorded in.
        public Plotter(byte[] coverage){font=coverage;}
        public static bool OnMap(float x,float y)=>x>=X&&x<R&&y>=Y&&y<B;
        public V World(float x,float y)=>Center+At((x-CX)/Zoom,(CY-y)/Zoom);
        // Screen pixel of a world point, on the sea floor as it was last drawn.
        int East(V p)=>X-ox+(int)Round((p.X-root.X)*Zoom);
        int North(V p)=>Y-oy+(int)Round((root.Z-p.Z)*Zoom);
        // Forgets the trail after a move to another region.
        void Follow(){if(sailed!=Region.Now){sailed=Region.Now;size=tail=0;}}
        // p: the boat, world metres. Adds a point to its trail every 3 m.
        public void Trace(V p)
        {
            Follow();
            if(size>0 && Inlet.Range(p,trail[(tail+95)%96])<3)return;
            trail[tail]=p;tail=(tail+1)%96;size=Math.Min(96,size+1);
        }
        public int Pick(Course route,float x,float y)
        {
            for(int i=0;i<route.Count;i++)if(Inlet.Range(World(x,y),route.At(i))*Zoom<15)return i;
            return -1;
        }
        // Leg of the route under the cursor, numbered by the marker it ends at, or -1.
        // boat: where the first leg starts, world metres. x, y: chart pixels.
        public int PickLeg(Course route,V boat,float x,float y)
        {
            V p=World(x,y),a=Fishery.Flat(boat);
            for(int i=0;i<route.Count;a=route.At(i++))
                if(BellWater.Edge(p,a,route.At(i))*Zoom<8)return i;
            return -1;
        }
        static int Mix(int a,int b,int t)
        {
            int u=255-t;
            return ((((a>>16)*u+(b>>16)*t)/255)<<16)|
                (((((a>>8)&255)*u+((b>>8)&255)*t)/255)<<8)|(((a&255)*u+(b&255)*t)/255);
        }
        bool clip;
        void Dot(int x,int y,int c,int alpha=255)
        {
            if((uint)x>=W || (uint)y>=H || (clip&&!OnMap(x,y)))return;
            int i=4*((H-1-y)*W+x);
            if(alpha<255)c=Mix((Pixels[i]<<16)|(Pixels[i+1]<<8)|Pixels[i+2],c,alpha);
            unchecked{Pixels[i]=(byte)(c>>16);Pixels[i+1]=(byte)(c>>8);Pixels[i+2]=(byte)c;}Pixels[i+3]=255;
        }
        void Fill(int x,int y,int w,int h,int c,int a=255)
        {for(int j=y;j<y+h;j++)for(int i=x;i<x+w;i++)Dot(i,j,c,a);}
        void Disk(int x,int y,int r,int c,int a=255)
        {
            for(int j=-r;j<=r;j++)
            {
                int dx=(int)Sqrt(r*r-j*j);Fill(x-dx,y+j,dx*2+1,1,c,a);
            }
        }
        void Line(int x,int y,int u,int v,int c,int dash=0,int thick=0)
        {
            int n=Math.Max(1,Math.Max(Math.Abs(u-x),Math.Abs(v-y)));
            for(int i=0;i<=n;i++)
            {
                if(dash!=0 && i/dash%2==1)continue;
                int a=x+(int)Round((u-x)*i/(float)n),b=y+(int)Round((v-y)*i/(float)n);
                if(thick!=0)Disk(a,b,thick,c);else Dot(a,b,c);
            }
        }
        void Arc(int x,int y,int r,int color,int dash=0,float sweep=180)
        {
            int n=(int)(r*sweep*.047f)+2;
            for(int i=0;i<=n;i++)
            {
                float a=sweep*(2f*i/n-1)*PI/180;
                if(dash==0 || i/dash%2==0)Dot(x+(int)Round(r*Sin(a)),y-(int)Round(r*Cos(a)),color);
            }
        }
        const string Glyphs="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.%!-<°+/";
        static int Step(char c)=>c==' '?14:c=='I'||c=='.'||c==':'?15:c=='W'||c=='M'||c=='%'?39:30;
        void Text(string text,int x,int y,int height,int color,int max=500,bool center=false)
        {
            text=text.ToUpperInvariant();
            int length=0;
            foreach(char c in text)length+=Step(c);
            if(length==0)return;
            float k=Min(height/41f,max/(float)length),start=x-(center?.5f*k*length:0);
            foreach(char c in text)
            {
                float middle=start+Step(c)*k*.5f;start+=Step(c)*k;
                if(c==':'){Disk((int)middle,y-height/5,1,color);Disk((int)middle,y+height/5,1,color);continue;}
                int glyph=Glyphs.IndexOf(c);
                if(glyph<0)continue;
                int left=(int)Round(middle-24*k),top=(int)Round(y-29*k);
                for(int j=0;j<60*k;j++)
                {
                    int row=Math.Min(59,(int)(j/k))*Glyphs.Length*48+glyph*48;
                    int next=Math.Min(59,(int)((j+.6f)/k))*Glyphs.Length*48+glyph*48;
                    for(int i=0;i<48*k;i++)
                    {
                        int a=Math.Min(47,(int)(i/k)),b=Math.Min(47,(int)((i+.6f)/k));
                        int alpha=(font[row+a]+font[row+b]+font[next+a]+font[next+b])/4;
                        if(alpha>0)Dot(left+i,top+j,color,alpha);
                    }
                }
            }
        }
        // Everything on the screen that stays the same until the region changes.
        void Casing()
        {
            var rng=new Random(901);
            Fill(0,0,W,H,0x0D191D);
            for(int y=0;y<H;y++)for(int x=0;x<W;x++)
            {
                if(x>=16 && y>=16 && x<W-16 && y<H-16)continue;
                int d=Math.Min(Math.Min(x,y),Math.Min(W-1-x,H-1-y));
                int c=d==1||d==14?0x768280:d<=3||d>=12?0x192329:0x394546;
                Dot(x,y,Mix(c,0xB3A388,rng.Next(0,34)));
            }
            foreach(int x in new[]{9,W-10})foreach(int y in new[]{9,H-10})
            {Disk(x,y,6,0x152124);Disk(x,y,4,0x91978C);Line(x-3,y-1,x+3,y+1,Ink);}
            Fill(20,18,1160,57,0x192D32);
            Fill(742,Y,436,B-Y,0x061820);
            Fill(22,560,bankMap?1156:708,70,0x14272C);
            if(!bankMap)Fill(742,560,436,70,0x14272C);
            Fill(22,636,1156,44,0x223439);
            Fill(22,74,1156,2,Rule);
            Text(bankMap?"BELL BANK":Region.Now.Name.ToUpperInvariant(),37,45,25,Chalk);
            if(bankMap)Text("02  /  CHART   +   SOUNDER",259,46,14,Muted);
        }
        // Lines, names and marks over the sea floor.
        void Marks()
        {
            clip=true;
            int grid=bankMap?250:Zoom>5?20:Zoom>2?50:Zoom>.9?100:Zoom>.35?250:500;
            for(int a=bankMap?-3250:-3200;a<=3200;a+=grid)
            {
                int x=East(bankMap?BellWater.P(a,0):At(a,0)),y=North(bankMap?BellWater.P(0,a):At(0,a));
                if(x>X&&x<R)Fill(x,Y,1,B-Y,Chalk,38);
                if(y>Y&&y<B)Fill(X,y,R-X,1,Chalk,38);
            }
            // Counted from the sea floor, so the numbers move with the chart.
            for(int x=X+109-Wrap(ox-46,109);x<R;x+=109)for(int y=Y+81-Wrap(oy-40,81);y<B-10;y+=81)
            {
                var q=World(x,y);float depth=bankMap?BellWater.Map.Depth(q):Depth(q);
                if(depth>0 && x<R-20)Text($"{depth:F0}",x,y,11,0x86ABAE);
            }
            if(bankMap)BankMarks();else foreach(var bank in Banks.All)
            {
                int x=East(bank.Point),y=North(bank.Point),r=(int)(bank.Width*Zoom);
                if(x+r<X||x-r>R||y+r<Y||y-r>B)continue;
                Arc(x,y,r,0x78C6AA,10);
                int first=-r+7*Math.Max(0,(X-x+r)/7),top=-r+7*Math.Max(0,(Y-y+r)/7); // Skip what is off the chart.
                for(int j=top;j<r && y+j<B;j+=7)for(int i=first;i<r && x+i<R;i+=7)
                    if(i*i+j*j<r*r)Disk(x+i,y+j,1,Teal,62);
                int offset=Math.Min(112,r+12);
                if((Zoom>.72f||r>26) && x>X+54 && x<R-54 && y-offset>Y+12 && y-offset<B-12)
                {
                    Fill(x-54,y-offset-10,108,21,Ink,186);
                    Text(bank.Name,x,y-offset,12,Teal,98,true);
                }
            }
            if(!bankMap && Region.Water is SoundingMap)
            {
                int x=East(SalmonRun.Stream),y=North(SalmonRun.Stream),r=(int)(SalmonRun.Closed*Zoom); // Water closed to nets round the salmon stream.
                float dx=x-Math.Clamp(x,X,R),dy=y-Math.Clamp(y,Y,B); // From the nearest point of the visible chart to the stream, pixels.
                if(dx*dx+dy*dy<=(float)r*r) // The label keeps inside the chart, so without this it would stand over open water.
                {
                    Arc(x,y,r,Hot,4);
                    Text("CLOSED TO NETS",Math.Clamp(x,X+70,R-70),Math.Clamp(y,Y+60,B-20),13,Hot,130,true);
                }
            }
            V port=Harbor.Berth;
            int bx=East(port),by=North(port);
            foreach(int a in new[]{-1,1})foreach(int b in new[]{-1,1})
                Disk(bx+(int)(8*a*Zoom),by+(int)(12*b*Zoom),3,a<0?Hot:Teal);
            if(bx>X+6&&bx<R-6&&by>Y+12&&by<B-12)
            {
                int tag=bx>X+104?bx-64:bx+64;
                Fill(tag-38,by-11,76,22,Ink,220);Text("BUYER",tag,by,14,Chalk,65,true);
            }
            if(!bankMap && Region.Water==null && Zoom>1)
            {
                int x=East(Inlet.Light),y=North(Inlet.Light);
                Disk(x,y,5,Ink);Disk(x,y,3,Amber);
                if(x>X+85 && x<R && y>Y+35 && y<B){Line(x,y,x-28,y-21,Chalk);Fill(x-84,y-33,57,21,Ink);Text("LIGHT",x-55,y-23,12,Chalk,48,true);}
                x=East(Instruments.FloatPoint);y=North(Instruments.FloatPoint);
                Arc(x,y,4,Amber);Line(x-4,y+4,x+4,y-4,Amber);
            }
            Fill(32,94,135,34,Ink,228);
            Text(bankMap?"N   /   DEPTH M":"NORTH UP",44,111,14,Chalk);
            Fill(32,502,186,37,Ink,220);
            int bar=(int)(grid*Zoom);
            while(bar>110){grid/=2;bar=(int)(grid*Zoom);}
            Fill(44,519,bar,3,Chalk);Fill(44,513,2,10,Chalk);Fill(44+bar,513,2,10,Chalk);
            Text(grid+" M",54+bar,519,13,Chalk);
            clip=false;
        }
        void Diamond(int x,int y,int r,int color)
        {
            Line(x,y-r,x+r,y,color,0,1);Line(x+r,y,x,y+r,color,0,1);
            Line(x,y+r,x-r,y,color,0,1);Line(x-r,y,x,y-r,color,0,1);
        }
        public JobSpot? Goal;  // The ground the crew's job names. Null in a practice.
        public int Beds;       // Scallop beds worth a tow, a bit each in the order of ScallopGround.All. 0 off the Blue Heron.
        public FlockMarks Birds; // Flocks that the lookouts found.
        public int BirdTick;    // Host tick now, for their age.
        void Route(Frame hull,PlotState state)
        {
            Follow();
            clip=true;V boat=Fishery.Flat(hull.Origin);
            if(Goal is JobSpot goal)
            {
                int x=East(goal.Point),y=North(goal.Point),r=(int)Max(16,45*Zoom),up=Math.Min(112,r+12); // Ring of 45 m, and how far above it the name stands.
                Arc(x,y,r,Hot,0);Arc(x,y,r+1,Hot,0);
                Fill(x-62,y-up-11,124,23,Hot);Text(goal.Name,x,y-up,13,Ink,112,true);
            }
            var beds=ScallopGround.All;
            for(int k=0;k<beds.Length;k++)
            {
                if((Beds>>k&1)==0)continue;
                int x=East(beds[k].Point),y=North(beds[k].Point),r=(int)Max(5,ScallopGround.Radius*Zoom); // Middle and size of the bed, screen pixels.
                Disk(x,y,r,Amber,90);Arc(x,y,r,Amber);
                if(k%ScallopGround.Patches==0 && Zoom>.72f){Fill(x+r+5,y-9,68,18,Ink,186);Text("SCALLOPS",x+r+9,y,12,Amber,60);}
            }
            for(int i=1;i<size;i++)
            {
                var p=trail[(tail+96-i)%96];var q=trail[(tail+95-i)%96];
                Line(East(p),North(p),East(q),North(q),Blue);
            }
            for(int i=0;i<4;i++)
            {
                var t=state.At(i);if(t.Passes<1||t.Age(state.Tick)>120)continue;
                int x=East(t.Fix),y=North(t.Fix),c=t.Live?Amber:Muted;
                Arc(x,y,(int)Min(500,Max(9,t.Error(state.Tick)*Zoom)),c,7);
                Disk(x,y,5,c);
                Text((bankMap?"T":"FISH ")+t.Number,x+10,y+12,13,c);
                if(i==state.Selected && t.PredictOn(bankMap?BellWater.Map:null,state.Tick,boat,Fishery.Flat(hull.Velocity).Length(),out var hit,out _))
                {
                    Line(x,y,East(hit),North(hit),Amber,4,1);Diamond(East(hit),North(hit),8,Amber);
                }
            }
            for(int i=0;i<3;i++)
            {
                if(!Birds.At(i).Fresh(BirdTick))continue;
                int x=East(Birds.At(i).Point),y=North(Birds.At(i).Point); // Middle of the flock, drawn as three gulls.
                for(int k=-1;k<=1;k++)
                    for(int side=-1;side<=1;side+=2)
                    {
                        int gx=x+k*13,gy=y-(k==0?9:0); // The body of this gull.
                        Line(gx,gy,gx+side*4,gy-4,Hot,0,2);Line(gx+side*4,gy-4,gx+side*8,gy-1,Hot,0,2);
                    }
                Text("BIRDS",x,y+12,13,Hot,60,true);
            }
            var route=state.Route;
            V last=boat;
            for(int i=0;i<route.Count;i++)
            {
                var end=route.At(i);int x=East(end),y=North(end);
                int c=(bankMap?BellWater.Map.Leg(last,end):Leg(last,end))?Chalk:Hot;
                Line(East(last),North(last),x,y,c,7,1);
                Disk(x,y,12,c);Disk(x,y,10,Ink);Text((i+1).ToString(),x,y,15,c,18,true);last=end;
            }
            if(state.MarkNumber>0)
            {
                int x=East(state.Mark),y=North(state.Mark);
                Line(x,y,x,y-28,Chalk,0,1);Fill(x,y-27,17,11,Hot);
                Arc(x,y,(int)Min(500,(6+.54f*(state.Tick-state.MarkTick)*.02f)*Zoom),Hot,9);
            }
            int bx=East(boat),by=North(boat);float angle=hull.Heading;
            var tip=boat+Unit(angle)*16/Zoom;
            Line(bx,by,East(boat+Unit(angle)*55),North(boat+Unit(angle)*55),Teal,4);
            for(int i=-1;i<=1;i+=2)
            {
                var wing=boat+Unit(angle+141*i)*14/Zoom;
                Line(East(tip),North(tip),East(wing),North(wing),Chalk,0,2);
                Line(bx,by,East(wing),North(wing),Chalk,0,1);
            }
            Disk(bx,by,4,Teal);clip=false;
        }
        // history: also draw what passed under the boat, below the fish's name.
        void Sector(Frame f,PlotState state,bool history=true)
        {
            const int ox=960,oy=347;
            float half=state.Cone*.5f;
            Text(bankMap?"FWD   /   "+state.Cone+"°":"SONAR AHEAD",758,108,15,Teal);
            Text(bankMap?$"55 M   /   {state.Reach*.1f:F1} M":$"{state.Reach*.1f:F0} M DEEP",1028,108,14,Muted,132);
            float sweep=(state.Tick%150/75f-1)*half;
            for(int j=1;j<=214;j++)
            {
                int w=(int)Min(Sqrt(214*214-j*j),j*Tan(half*PI/180));
                for(int i=-w;i<=w;i++)
                {
                    float delta=Abs(angles[j*215+Math.Abs(i)]*Math.Sign(i)-sweep);
                    Dot(ox+i,oy-j,Mix(0x10353E,0x4B9880,(int)Max(0,100-delta*8)));
                }
            }
            for(int m=10;m<=50;m+=10)
            {
                int r=(int)(m*3.88f);Arc(ox,oy,r,0x357071,0,half);
                Text(m.ToString(),ox+6,oy-r+8,10,Muted);
            }
            Arc(ox,oy,214,Teal,0,half);
            for(int i=-2;i<=2;i++)
            {
                var d=Unit(i*.5f*half);Line(ox,oy,ox+(int)(214*d.X),oy-(int)(214*d.Z),i==0?Chalk:0x4B8883,i==0?4:0);
            }
            Text(bankMap?"PORT":"LEFT",765,244,13,Muted);Text(bankMap?"STBD":"RIGHT",1119,244,13,Muted);
            for(int i=0;i<4;i++)
            {
                var e=state.At(i);if(!e.Live)continue;
                var d=e.Return-f.Origin;
                var q=Unit(Bearing(d)-f.Heading)*Min(210,Inlet.Range(e.Return,f.Origin)*3.88f);
                int x=ox+(int)q.X,y=oy-(int)q.Z;
                int r=e.Progress==100?6+e.Strength*2:18;
                if(y>oy) y=oy-4;
                for(int a=-r*2;a<=r*2;a++)for(int b=-r;b<=r;b++)
                {
                    float v=1-Sqrt(a*a*.25f+b*b)/r+Sin(a*33+b*17+e.Number)*.21f;
                    if(v<=0)continue;
                    Dot(x+a,y+b,v<.25f?0x259CBB:v<.46f?Teal:v<.72f?Amber:Hot,e.Progress==100?232:116);
                }
                if(i==state.Selected)Arc(x,y,r+7,Chalk,6);
                Text((bankMap?"T":"FISH ")+e.Number,x+26,y-12,13,Chalk);
            }
            Fill(752,358,416,1,Rule);
            var t=state.Focus;
            string kind=bankMap&&t.Species==2?"HERRING":((MarketFish)t.Species).ToString().ToUpperInvariant(),dense=t.Strength==3?"DENSE":t.Strength==2?"MEDIUM":"LIGHT";
            string message=!bankMap?(t.Number==0?(Harbor.Speed(f)>5?"SLOW BELOW 5 KN TO SEE WIDER":"NO FISH AHEAD"):
                !t.Live?$"FISH {t.Number} LOST {t.Age(state.Tick):F0} S AGO":t.Conflict!=0?"TWO SCHOOLS CROSSING":
                t.Progress<100?$"READING FISH {t.Number}   {t.Progress}%":$"FISH {t.Number}   {kind}   {(t.Strength==3?"MANY":t.Strength==2?"SOME":"FEW")}"):
                t.Number==0?(Harbor.Speed(f)>5?"SLOW TO 5 KN FOR WIDER SEARCH":"NO ECHO   /   SWEEP TOWARD BIRDS"):
                !t.Live?$"LOST   /   T{t.Number}   {t.Age(state.Tick):F0} S AGO":
                t.Conflict!=0?"CROSSING   /   CHANGE ANGLE":t.Progress<100?$"T{t.Number}   /   RESOLVING   {t.Progress}%":
                $"T{t.Number}   /   LIKELY {kind}   /   "+dense;
            Text(message,760,379,16,t.Live?Amber:Muted,396);
            if(t.Number!=0)
            {
                var at=t.Live?t.Return:t.Fix;
                float angle=Danger.Delta(Bearing(at-f.Origin),f.Heading);
                Text(!bankMap?$"{(angle<0?"LEFT":"RIGHT")} {Abs(angle):F0}°   {Inlet.Range(at,f.Origin):F0} M AWAY   {t.Layer*.1f:F0}-{t.Lower*.1f:F0} M DEEP":
                    $"{(angle<0?"PORT":"STBD")} {Abs(angle):F0}°   /   {Inlet.Range(at,f.Origin):F0} M    /   {t.Layer*.1f:F1}-{t.Lower*.1f:F1} M   /   "+(t.Layer<=25?(t.Lower>50?"MIXED":"SHALLOW"):"DEEP"),760,405,15,Chalk,398);
            }
            else Text(bankMap?"CHECK RANGE / DEPTH / SHORE":"STEER TOWARD DIVING BIRDS",760,405,13,Muted);
            if(!history)return;
            Fill(752,425,416,1,Rule);
            Text(bankMap?"ECHO HISTORY    /    16 S":"UNDER THE BOAT   LAST 16 S",760,442,12,Muted);
            Text(bankMap?"BOTTOM":"SEA FLOOR",1032,442,12,0xC99B6E);
            for(int m=0;m<=30;m+=10)
            {
                Text(m.ToString(),759,462+(int)(m*2.5f),11,Muted);
                Fill(781,462+(int)(m*2.5f),377,1,0x21434B);
            }
            for(int i=0;i<32;i++)
            {
                int x=1146-(int)(11.7f*i);
                int bed=state.Bin(i,state.Bottom,state.OldBottom);
                if(bed>0)
                {
                    Fill(x,462+bed*5,12,542-(462+bed*5),0x674739);
                    Fill(x,462+bed*5,12,2,0xE6AF7C);
                }
                int shallow=state.Bin(i,state.Recent,state.Previous),deep=state.Bin(i,state.Deep,state.OldDeep);
                void Return(int level)
                {
                    if(level==0)return;
                    for(int j=0;j<12;j++)
                    {
                        int y=462+(int)(level*2.5f+1.6f*Sin((x+j)*.28f));
                        Fill(x+j,y-3,1,7,0x227880);Fill(x+j,y-1,1,3,Amber);
                    }
                }
                Return(shallow);if(deep>shallow+2)Return(deep);
            }
        }
        void Section(Population.School s,int tick)
        {
            const int left=50,top=345;
            Fill(32,287,446,201,Ink,244);
            Text($"S{s.Id}   /   DEPTH SLICE   /   {s.Feeding} SHALLOW",46,308,14,Chalk,405);
            Fill(left+33,top,375,125,0x153449);
            Fill(left+33,top,375,20,0x25525B);
            for(int i=0;i<=15;i+=5)
            {
                int y=top+i*8;
                Text(i+" M",left,y,10,Muted,29);
                Line(left+33,y,left+408,y,i==5?Amber:Muted,i==0?0:5);
            }
            for(int i=0;i<s.Capacity;i++)
            {
                if((s.Free&(1u<<i))==0)continue;
                var q=s.Sample(i,tick);
                int x=left+220+(int)((q.Point.X-s.Center.X)*12);
                int y=top+(int)(q.Depth*8);
                if(y>top+122)continue;
                int c=q.Depth<=2.5f?Teal:q.Depth<=5?Amber:Blue;
                Line(x-5,y,x+4,y,c,0,1);Line(x-6,y-3,x-6,y+3,c);
                Dot(x+3,y,Ink);
            }
        }
        public void Inspect(Population sea,PlotState state,int target)
        {
            clip=true;
            for(int i=1;i<sea.Groups.Length;i++)
            {
                var s=sea.Groups[i];int x=East(s.Center),y=North(s.Center);
                if(!OnMap(x,y))continue;
                Arc(x,y,(int)(Zoom*s.Spread),Hot);
                Line(x,y,East(s.Center+s.Velocity*12),North(s.Center+s.Velocity*12),Hot,0,1);
                Fill(x-49,y+16,99,21,Ink);
                Text($"S{i}   {s.Feeding}/{s.Available}/{s.Stock}",x,y+26,12,Hot,94,true);
            }
            clip=false;
            Fill(32,133,320,139,Ink,242);
            Text("HOST TEST   /   SEED "+sea.Seed,44,153,14,Hot);
            Text("SHALLOW / FREE / STOCK",44,177,12,Chalk);
            Text($"LANDED {sea.Captured}   RELEASED {sea.Releases}",44,201,12,Chalk);
            int id=target;
            for(int i=0;i<3 && id==0;i++)if(sea.Visible[i]>0){id=sea.Visible[i];break;}
            if(id>0)
            {
                var s=sea.Groups[id];Section(s,sea.Tick);int mid=0,deep=0;
                for(int i=0;i<s.Capacity;i++)if((s.Free&(1u<<i))!=0)
                {
                    float z=s.Sample(i,sea.Tick).Depth;
                    if(z>5)deep++;else if(z>2.5f)mid++;
                }
                Text($"S{id}   0-2.5 / 5 / 5+ M   {s.Feeding} / {mid} / {deep}",44,225,12,Teal,293);
            }
            var t=state.Focus;
            if(t.Number!=0 && t.Passes>0 && target>0)
            {
                float error=Inlet.Range(t.Fix+t.Drift*t.Age(state.Tick),sea.Groups[target].Center);
                Text($"T{t.Number}   AGE {t.Age(state.Tick):F1} S   /   ERROR {error:F1} M",44,249,12,Amber);
            }
        }
        public bool Compare;
        void Options(Frame hull,float cruise)
        {
            // This is a prior for one two-person, one-rod minute. No stock query here.
            Fill(47,138,656,316,Ink,244);
            Text("FISHING GROUNDS   ONE ROD FOR ONE MINUTE",66,163,16,Teal);
            Text(bankMap?"PLAN ONLY":"ESTIMATES",560,163,13,Amber);
            Text("PLACE",66,196,12,Muted);
            Text("ROUND TRIP + DOCK",278,196,12,Muted);
            Text("CATCH RANGE",518,196,12,Muted);
            for(int i=0;i<Math.Min(6,Banks.All.Length);i++)
            {
                var b=Banks.All[i];
                var r=new Course{Count=1,A=b.Point};
                int y=226+i*32;
                Fill(64,y-16,608,1,Rule);
                Text(b.Name,66,y,14,Chalk,184);
                bool open=r.Length(hull.Origin,out var m,true);
                float time=m/cruise;
                Text(open?$"{Ceiling(time+15)}-{Ceiling(time*1.24f+15)} S":"GO AROUND LAND",278,y,14,open?Chalk:Hot);
                bool net=Array.Exists(HerringGround.All,g=>g.Point==b.Point); // Only a net catches there.
                Text(net?"NET ONLY":b.Zone==Habitat.Offshore?"0-4 FISH":b.Zone==Habitat.Headland?"0-3 FISH":"0-2 FISH",518,y,14,Chalk);
            }
            Text("ALLOW 15 S TO DOCK   /   LOOK FOR BIRDS BEFORE SETTING",66,428,12,Muted,608);
        }
        public void Draw(Frame f,PlotState state,int seconds,bool red,int sea,int load,string alert=null)
        {
            Chart();
            if(!bankMap){Screen(f,state,seconds,red,sea,load,alert);return;}
            Text($"HDG  {(f.Heading+360)%360:000}°",560,45,19,Chalk);
            Text($"{Harbor.Speed(f):F1} KN",746,45,19,Teal);
            Text(seconds<0?"PRACTICE":$"BUYER   {seconds/60:00}:{seconds%60:00}",974,45,21,seconds<120&&seconds>=0?Hot:Chalk);
            Route(f,state);Sector(f,state);
            var t=state.Focus;
            string detail=t.Number==0?"DOTTED AREAS   /   LIKELY HABITAT":t.Conflict!=0?"AMBIGUOUS   /   TRY ANOTHER HEADING":
                t.Passes<1?"KEEP THE ECHO IN THE SECTOR":t.Passes<2?"FIRST FIX   /   MOVE 12 M AND SCAN AGAIN":
                t.PredictOn(BellWater.Map,state.Tick,f.Origin,Fishery.Flat(f.Velocity).Length(),out _,out float eta)?
                $"EST {Bearing(t.Drift):000}°   {t.Drift.Length():F1} M/S   /   MEET IN {eta:F0} S":"NO SAFE LEAD   /   RECHECK SPEED OR FIX";
            Text(detail,38,581,15,Teal,458);
            string note=t.Passes>0?$"FIX +/- {t.Error(state.Tick):F0} M    /    "+(t.Layer>25?"POOR SURFACE SET":t.Lower>50?"MIXED / CHECK SURFACE":"CHECK FOR DIVING BIRDS"):
                "SLOW PASS   /   5 KN OR LESS";
            Text(note,38,608,14,Chalk,454);
            int count=state.Route.Count;
            bool clear=TripLength(state.Route,f.Origin,out var length,false);
            bool back=TripLength(state.Route,f.Origin,out float all,true);
            float cruise=Course.Cruise(f,red,sea,load);
            if(Compare)BankOptions();
            int cost=(int)Ceiling(all/cruise)+15;
            Text(!clear?"BLOCKED   /   ADD BEND":count==0?"NO ROUTE":count==1?$"1 LEG    /    {length:F0} M":$"{count} LEGS    /    {length:F0} M",526,581,15,clear?Chalk:Hot,284);
            Text(!back?"CHECK THE RUN HOME":all<1?"AT BERTH":$"INCL. RETURN   {cost:F0}-{cost+(int)(all*.24f/cruise):F0} S",526,608,14,Muted,280);
            Text(alert??(!back?"RETURN LEG BLOCKED":seconds<0?"NO DEADLINE":$"{Abs(seconds-cost)} S   "+(seconds<cost?"LATE":"SPARE")),840,581,17,
                alert!=null||!back||seconds>=0&&seconds<cost+120?Hot:Teal,312);
            Text(state.MarkNumber==0?"MMB   /   SHARE FIX":$"SHARED T{state.MarkNumber}   /   {(state.Tick-state.MarkTick)*.02f:F0} S OLD",840,608,14,Chalk,312);
            Text("G  BANKS    /    CLICK  PLOT    /    DRAG  MOVE    /    SHIFT  BEND    /    RMB  PAN    /    WHEEL  ZOOM    /    C  CENTER    /    TAB  TARGET    /    I  LEAD    /    H  HOME    /    X  CLEAR",37,658,14,Chalk,1125);
        }
    }
}
