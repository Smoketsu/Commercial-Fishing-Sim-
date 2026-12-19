using System;
using System.Globalization;
using static System.MathF;

namespace Minnow
{
    // One bottom-up RGBA surface for the physical panel, HUD and portable capture.
    public sealed class HelmFace
    {
        public const int Width=896, Height=384;
        const string Glyphs="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.%!-<°+/";
        const int Blue=0x79DBFF, White=0xE1E8EC, Dark=0x08090C, LcdInk=0x06242C,
            Red=0xFF392E, Amber=0xFFC356, Green=0x49F6AA, Muted=0x95A0AA;
        public readonly byte[] Pixels=new byte[Width*Height*4];
        readonly byte[] background,font;
        static readonly CultureInfo Invariant=CultureInfo.InvariantCulture;
        static readonly int[] Sides={-1,1};
        // Positions in face pixels, also used for the raised trim in Loft.
        public readonly struct Gauge
        {
            public readonly int X,Y,R;
            public Gauge(int x,int y,int radius) {X=x;Y=y;R=radius;}
        }
        public static readonly Gauge Heat=new Gauge(109,103,80),Bilge=new Gauge(109,281,80),
            Tach=new Gauge(349,152,139),Speed=new Gauge(607,117,102),Helm=new Gauge(607,298,75);
        const int Lever=791, LeverY=172;
        public HelmFace(byte[] coverage)
        {
            if(coverage.Length!=48*60*Glyphs.Length) throw new ArgumentException("Marine glyph strip");
            font=coverage;
            // Powder coat, rolled lip and brushed instrument rings are rendered once.
            var grain=new Random(19);
            for(int y=0;y<Height;y++)
            for(int x=0;x<Width;x++)
            {
                int edge=Math.Min(Math.Min(x,Width-x-1),Math.Min(y,Height-y-1));
                int c=35+(int)(8*Cos((x+2*y)*.007f))+grain.Next(-4,5);
                if(edge<3) c=edge==1 ? 66:17;
                Pixel(x,y,Rgb(c,c+1,c+5));
            }
            foreach(int i in Sides) foreach(int j in Sides)
            {
                int x=448+i*440,y=192+j*180;
                Dot(x,y,8,Dark);
                Dot(x,y,6,0xCED2D6);
                Line(x-3,y-2,x+3,y+2,1,0x3D4348);
            }
            Scale(Tach,30,5);
            Scale(Speed,20,5);
            Scale(Heat,100,50);
            Scale(Bilge,100,50);
            Bezel(Helm);
            Label("RPM X100",Tach.X,Tach.Y-32,17,Blue);
            Label("EST",Tach.X,Tach.Y+34,14,Blue);
            Label("KN",Speed.X,Speed.Y-26,17,Blue);
            Thermometer(Heat.X,Heat.Y-23,Blue);
            Hull(Bilge.X,Bilge.Y-23,Blue);
            LCD(Tach.X,Tach.Y+74,108,37);
            LCD(Speed.X,Speed.Y+55,86,34);
            LCD(Lever,55,142,61);
            for(int i=-5;i<=5;i++)
            {
                Radial(Helm.X,Helm.Y,14*i,Math.Abs(i)%5==0 ? 51:56,61,2,i==0 ? White:Blue);
                Radial(Lever,LeverY,i*14,Math.Abs(i)%5==0 ? 55:62,68,2,White);
            }
            Label("R",Lever-63,LeverY+3,18,White);
            Label("F",Lever+63,LeverY+3,18,White);
            Bezel(new Gauge(Lever,LeverY,48));
            for(int i=0;i<4;i++) Bezel(new Gauge(238+i*74,319,16));
            background=(byte[])Pixels.Clone();
        }

        static int Rgb(int r,int g,int b)=>Math.Clamp(r,0,255)<<16|Math.Clamp(g,0,255)<<8|Math.Clamp(b,0,255);
        void Pixel(int x,int y,int rgb,int a=255)
        {
            int k=4*((Height-1-y)*Width+x);
            Pixels[k]=(byte)(((rgb>>16)*a+Pixels[k]*(255-a))/255);
            Pixels[k+1]=(byte)((((rgb>>8)&255)*a+Pixels[k+1]*(255-a))/255);
            Pixels[k+2]=(byte)(((rgb&255)*a+Pixels[k+2]*(255-a))/255);
            Pixels[k+3]=255;
        }
        void Fill(int x,int y,int w,int h,int rgb)
        {
            for(int j=y;j<y+h;j++)
                for(int i=x;i<x+w;i++) Pixel(i,j,rgb);
        }
        void Dot(int x,int y,int r,int rgb)
        {
            for(int i=-r;i<=r;i++)
            {
                int h=(int)Sqrt(r*r-i*i);
                Fill(x+i,y-h,1,2*h+1,rgb);
            }
        }
        static int Advance(char c)=>c==' ' ? 14:c=='.' || c=='I' ? 15:c=='W' || c=='M' || c=='%' ? 39:30;
        void Label(string text,int x,int y,int size,int color,int max=276)
        {
            int length=0;
            foreach(char c in text) length+=Advance(c);
            float scale=Min(size/41f,max/(float)length);
            float start=x-length*scale*.5f;
            foreach(char c in text)
            {
                int glyph=Glyphs.IndexOf(c);
                float cx=start+Advance(c)*scale*.5f;
                start+=Advance(c)*scale;
                if(glyph<0) continue;
                int left=(int)Round(cx-24*scale),top=(int)Round(y-29*scale);
                for(int j=0;j<(int)(60*scale);j++)
                {
                    int row=((int)(j/scale)*Glyphs.Length+glyph)*48;
                    int row2=(Math.Min(59,(int)((j+.6f)/scale))*Glyphs.Length+glyph)*48;
                    for(int i=0;i<(int)(48*scale);i++)
                    {
                        int p=(int)(i/scale),q=Math.Min(47,(int)((i+.6f)/scale));
                        int a=(font[row+p]+font[row+q]+font[row2+p]+font[row2+q]+2)/4;
                        if(a!=0) Pixel(left+i,top+j,color,a);
                    }
                }
            }
        }
        void Line(int x,int y,int u,int v,int radius,int color)
        {
            int n=Math.Max(1,Math.Max(Math.Abs(u-x),Math.Abs(v-y)));
            for(int i=0;i<=n;i++)
                Dot(x+(int)Round(i*(u-x)/(float)n),y+(int)Round(i*(v-y)/(float)n),radius,color);
        }
        void Radial(int x,int y,float angle,int start,int end,int radius,int color)
        {
            float a=angle*PI/180,dx=Sin(a),dy=-Cos(a);
            Line(x+(int)Round(start*dx),y+(int)Round(start*dy),
                x+(int)Round(end*dx),y+(int)Round(end*dy),radius,color);
        }
        void Bezel(Gauge d)
        {
            int r=d.R;
            float band=r>=100 ? 12:r>=70 ? 8:r>=40 ? 6:3;
            for(int j=-r-3;j<=r+9;j++)
            for(int i=-r-6;i<=r+6;i++)
            {
                int x=d.X+i,y=d.Y+j;
                if(x<0 || y<0 || x>=Width || y>=Height) continue;
                float dist=Sqrt(i*i+j*j),t=r-dist;
                if(t<0)
                {
                    float shadow=r+6-Sqrt(i*i+(j-4)*(j-4));
                    if(shadow>0) Pixel(x,y,0,Math.Min(180,(int)(shadow*22)));
                    continue;
                }
                float z=t/band;
                if(z<1.34f)
                {
                    // Bright outer roll, dark gasket, narrow polished inner lip.
                    float a=Atan2(j,i);
                    float shine=Cos(4*a+.35f)+.55f*Sin(9*a+z)+.26f*Cos(18*a);
                    int c=z<.09f ? 75:z<.76f ? (int)(214+36*shine+28*Sin(z*6)):
                        z<.94f ? 25:z<1.18f ? (int)(190-41*shine):30;
                    Pixel(x,y,Rgb(c,c+3,c+8));
                }
                else
                {
                    float h=(float)j/r;
                    float sheen=Max(0,-h-.09f)*(.9f-.25f*i/r);
                    int c=7+(int)(sheen*sheen*62+4*(1-dist/r));
                    Pixel(x,y,Rgb(c,c+1,c+5));
                }
            }
        }
        void Scale(Gauge d,int stop,int interval)
        {
            Bezel(d);
            int n=stop==100 ? 10:stop;
            for(int i=0;i<=n;i++)
            {
                float a=240f*i/n-120;
                int value=i*stop/n;
                bool major=value%interval==0;
                int r=(int)(d.R*.795f);
                Radial(d.X,d.Y,a,r-(major ? d.R/11:d.R/21),r,major ? 2:1,Blue);
                if(!major) continue;
                float angle=a*PI/180;
                int at=(int)(d.R*(stop==100 ? .535f:.545f));
                Label(value.ToString(Invariant),d.X+(int)Round(at*Sin(angle)),d.Y-(int)Round(at*Cos(angle)),
                    stop==100 ? 14:stop==20 ? 17:20,Blue);
            }
        }
        void LCD(int x,int y,int w,int h)
        {
            Fill(x-w/2-4,y-h/2-4,w+8,h+8,0x393F44);
            Fill(x-w/2-4,y-h/2-4,w+8,h+6,0x020509);
            for(int i=0;i<w;i++)
            {
                float s=(float)i/w;
                int k=(int)(33*Cos(s*4.5f+.9f)+10*s);
                Fill(x-w/2+i,y-h/2,1,h,Rgb(60+k,207+k,230+k));
            }
            Fill(x-w/2,y-h/2,w,2,0x1597B1);
        }
        // Seven-segment glass with a slight right lean.
        static readonly int[] Masks={63,6,91,79,102,109,125,7,127,111};
        void Digits(string value,int x,int y,int h)
        {
            int w=h*54/100, gap=Math.Max(8,h/3), r=h>=35 ? 3:2;
            int length=value.Length*(w+gap);
            int l=x-(length-gap)/2;
            foreach(char ch in value)
            {
                int mask=Masks[ch-'0'];
                int top=y-h/2,bot=y+h/2;
                void Bar(int bit,int a,int b,int u,int v)
                {
                    if((mask&bit)==0) return;
                    int n=Math.Max(Math.Abs(a-u),Math.Abs(b-v));
                    for(int i=0;i<=n;i++)
                    {
                        int width=Math.Min(r,Math.Min(i+1,n-i+1));
                        Dot(a+(u-a)*i/n,b+(v-b)*i/n,width,LcdInk);
                    }
                }
                Bar(1,l+5,top,l+w-1,top);
                Bar(2,l+w+2,top+3,l+w+1,y-3);
                Bar(4,l+w+1,y+3,l+w,bot-3);
                Bar(8,l+3,bot,l+w-3,bot);
                Bar(16,l+1,y+3,l,bot-3);
                Bar(32,l+2,top+3,l+1,y-3);
                Bar(64,l+4,y,l+w-2,y);
                l+=w+gap;
            }
        }
        void Needle(Gauge d,float angle)
        {
            float a=angle*PI/180,dx=Sin(a),dy=-Cos(a);
            int reach=(int)(d.R*.83f);
            Radial(d.X+1,d.Y+2,angle,0,reach,3,0x260B10);
            for(int i=0;i<=reach;i++)
            {
                int x=d.X+(int)Round(dx*i),y=d.Y+(int)Round(dy*i);
                int width=i<reach*.6f ? 3:2;
                Dot(x,y,width,0xEA171F);
            }
            Radial(d.X,d.Y,angle,0,reach,1,0xFF624A);
            int hub=d.R/7;
            Dot(d.X,d.Y+1,hub+1,0x030305);
            Dot(d.X,d.Y-1,hub,0x515157);
            Dot(d.X,d.Y,hub,0x19191D);
            Dot(d.X,d.Y-2,hub-3,0x212125);
        }
        void Thermometer(int x,int y,int c)
        {
            Line(x-3,y-9,x-3,y+5,2,c);
            Dot(x-3,y+5,5,c);
            Fill(x+2,y-9,7,3,c);
            Fill(x+2,y-3,5,3,c);
        }
        void Hull(int x,int y,int c)
        {
            foreach(int s in Sides)
            {
                Line(x+s*16,y-9,x+s*10,y+8,2,c);
                Line(x+s*10,y+8,x,y+10,2,c);
            }
            for(int i=-11;i<=11;i++) Dot(x+i,y+(int)Round(2*Sin(i*.53f)),1,c);
        }
        void Wheel(float rudder)
        {
            int x=Helm.X,y=Helm.Y;
            float turn=70*rudder;
            Dot(x,y,32,White);
            Dot(x,y,27,Dark);
            for(int i=0;i<8;i++)
            {
                float a=turn+i*45;
                Radial(x,y,a,5,38,2,White);
                Radial(x,y,a,37,39,3,White);
            }
            Dot(x,y,9,White);
            Dot(x,y,5,Dark);
            float s=Sin(turn*PI/180),c=Cos(turn*PI/180);
            Radial(x,y,turn,33,55,4,Red);
            for(int i=0;i<=17;i++)
            {
                int u=x+(int)Round((64-i)*s),v=y-(int)Round((64-i)*c);
                int dx=(int)Round(.72f*i*c),dy=(int)Round(.72f*i*s);
                Line(u-dx,v-dy,u+dx,v+dy,1,Red);
            }
        }
        void Control(HelmReadout r)
        {
            Digits(r.Degrees.ToString("000",Invariant),Lever-8,55,41);
            Dot(Lever+54,39,7,LcdInk);
            Dot(Lever+54,39,3,0x45D5EC);
            float a=70*r.Throttle/(r.Throttle<0 ? .55f:1);
            Radial(Lever,LeverY,a,-26,28,13,0x0A0A0B);
            Radial(Lever,LeverY-2,a,-26,28,11,0x55565B);
            Radial(Lever,LeverY,a,-26,28,10,0x292A2D);
            Radial(Lever,LeverY,a,9,36,3,White);
            int command=(int)Round(r.Throttle*100);
            Label(command==0 ? "N":(command>0 ? "+":"-")+Math.Abs(command)+"%",Lever,242,28,White);
            Label(r.Motion>0 ? "AHEAD":r.Motion<0 ? "ASTERN":r.Knots>.14f ? "DRIFT":"STILL",
                Lever,278,24,Blue);
        }
        void Lamp(int x,int color)
        {
            if(color!=0)
                for(int i=-22;i<=22;i++) for(int j=-22;j<=22;j++)
                {
                    float d=Sqrt(i*i+j*j);
                    if(d>=15 && d<22) Pixel(x+i,319+j,color,(int)((22-d)*12));
                }
            Dot(x,319,12,Dark);
            Dot(x,319,10,color==0 ? 0x462426:color);
            Dot(x-2,316,6,color==0 ? 0x61393D:color==Red ? 0xFF7B52:color==Amber ? 0xFFE7A6:0xA8FFCD);
            Dot(x-4,314,2,color==0 ? Muted:White);
        }
        void Annunciators(HelmReadout r)
        {
            var e=r.Engine;
            var w=r.Water;
            Lamp(238,e.Blocked==0 ? 0:Amber);
            if(e.Blocked!=0) Label("INTAKE",238,354,18,Amber,70);
            else
            {
                for(int i=-1;i<=1;i++) Fill(222,343+i*5+6,33,3,White);
                Line(223,355,231,364,2,White);
                Line(253,355,245,364,2,White);
                Fill(231,362,15,4,White);
            }
            Lamp(312,e.Red!=0 ? Red:e.Forecast!=0 ? Amber:0);
            if(e.Red!=0) Label("HOT",312,354,21,Red);
            else if(e.Forecast!=0) Label(e.Forecast+" S",312,354,21,Amber,64);
            else Thermometer(312,355,White);
            Lamp(386,w.Slow ? w.Alarm ? Red:Amber:0);
            if(w.Slow) Label(w.Critical>0 ? One(Ceiling(r.Remaining*10)/10)+" S":w.Alarm ? "ALARM":"SLOW",
                386,354,20,w.Alarm ? Red:Amber,73);
            else Hull(386,355,White);
            bool on=w.Pump!=0;
            Lamp(460,on ? Green:0);
            int c=on ? Green:White;
            Dot(451,352,10,c);
            Dot(451,352,5,Dark);
            Fill(439,362,24,4,c);
            Line(451,344,471,344,3,c);
            Line(471,344,476,351,3,c);
            Fill(470,350,13,4,c);
            if(on) for(int i=-1;i<=1;i++) Line(476+i*4,358,476+i*6,365,1,c);
            else
            {
                Line(444,368,474,338,4,0x242428);
                Line(444,368,474,338,2,White);
            }
        }
        void Dock(HelmReadout r)
        {
            int c=!r.Inside ? Muted:r.Safe ? Green:Amber;
            const int x=728;
            Dot(x,315,7,c);
            Dot(x,315,3,Dark);
            Fill(x-2,321,5,30,c);
            Fill(x-12,326,25,4,c);
            foreach(int s in Sides)
            {
                Line(x,351,x+s*14,343,2,c);
                Line(x+s*14,343,x+s*16,336,2,c);
                Line(x+s*16,336,x+s*9,339,2,c);
            }
            Label("<"+One(r.Limit),789,333,29,White,80);
            if(!r.Inside) Fill(838,330,24,5,c);
            else if(r.Safe)
            {
                Line(836,332,846,342,3,c);
                Line(846,342,864,320,3,c);
            }
            else for(int y=320;y<=334;y+=14)
            {
                Line(837,y,850,y+11,3,c);
                Line(863,y,850,y+11,3,c);
            }
        }
        static string One(float v)=>v.ToString("F1",Invariant);
        public void Paint(HelmReadout r)
        {
            Buffer.BlockCopy(background,0,Pixels,0,Pixels.Length);
            Needle(Tach,r.TachAngle*(120f/126));
            Needle(Speed,r.SpeedAngle*(120f/126));
            Needle(Heat,2.4f*r.Engine.Heat-120);
            Needle(Bilge,2.4f*Min(100,r.Water.Points)-120);
            Label(r.Engine.Heat+"%",Heat.X,Heat.Y+40,20,Blue,65);
            Label(One(r.Water.Points),Bilge.X,Bilge.Y+40,20,Blue,65);
            Digits((10*Round(r.Rpm/10)).ToString(Invariant),Tach.X,Tach.Y+74,28);
            Label(One(r.Knots),Speed.X,Speed.Y+55,28,LcdInk,78);
            Wheel(r.Rudder);
            Control(r);
            Annunciators(r);
            Dock(r);
        }
    }
}
