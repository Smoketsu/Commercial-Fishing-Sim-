using System;
using System.Globalization;
using static System.MathF;

namespace Minnow
{
    // Bottom-up RGBA, shared by the dash, IMGUI and the portable capture tool.
    public sealed class HelmFace
    {
        public const int Width=896, Height=384;
        const string Glyphs="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.%!-<°+/";
        const int Ivory=0xFFF4DB, Sea=0x70E1D1, Silver=0xADC7CB, Amber=0xFFBE58,
            Coral=0xFF7855, Edge=0x425D64, Ink=0x091820, Slate=0x142C35;
        public readonly byte[] Pixels=new byte[Width*Height*4];
        readonly byte[] background,font;
        static readonly CultureInfo Invariant=CultureInfo.InvariantCulture;
        public HelmFace(byte[] coverage)
        {
            if(coverage.Length!=48*60*Glyphs.Length) throw new ArgumentException("Marine glyph strip");
            font=coverage;
            Fill(0,0,Width,Height,Edge);
            Fill(3,3,Width-6,Height-6,Ink);
            Dial(142,20,4,"KNOTS");
            Dial(754,30,5,"EST RPM");
            // Keep the centerline free for heading, the steering arrow and the wheel.
            for(int side=-1;side<=1;side+=2)
            {
                for(int i=0;i<5;i++)
                {
                    int h=i%4==0 ? 20:10;
                    Fill(446+side*(104+i*14),48-h/2,4,h,Edge);
                }
                for(int i=1;i<=70;i++)
                    Radial(448,185,i*side,72,73,1,Edge);
                for(int i=1;i<=5;i++)
                    Radial(448,185,14*i*side,i==5 ? 66:69,78,2,side<0 ? Coral:Sea);
            }
            Fill(446,106,5,14,Ivory);
            Fill(12,273,872,2,Edge);
            Fill(12,284,260,88,Slate);
            Fill(278,284,244,88,Slate);
            Fill(528,284,92,88,Slate);
            Fill(626,284,258,88,Slate);
            background=(byte[])Pixels.Clone();
        }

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
                    for(int i=0;i<(int)(48*scale);i++)
                    {
                        int a=font[row+(int)(i/scale)];
                        if(a!=0) Pixel(left+i,top+j,color,a);
                    }
                }
            }
        }
        void Ray(int x,float degrees,int from,int to,int width,int color)
        {
            float a=degrees*PI/180;
            for(int i=from;i<=to;i++)
                Dot(x+(int)Round(i*Sin(a)),140-(int)Round(i*Cos(a)),width,color);
        }
        void Dial(int x,int stop,int interval,string caption)
        {
            Dot(x,140,125,Edge);
            Dot(x,140,122,Slate);
            Dot(x,140,115,Ink);
            for(int i=0;i<=stop*2;i++)
            {
                float degrees=252f*i/(stop*2)-126;
                bool major=i%(interval*2)==0;
                Ray(x,degrees,major ? 93:103,111,major ? 2:1,major ? Ivory:Silver);
                if(major)
                {
                    float a=degrees*PI/180;
                    bool end=i==0 || i==stop*2;
                    Label((i/2).ToString(),x+(int)((end ? 80:75)*Sin(a)),140-(int)(75*Cos(a))-(end ? 13:0),end ? 18:21,Ivory);
                }
            }
            Label(caption,x,234,21,Silver);
            if(stop==30) Label("X100",x,103,15,Silver);
        }
        void Needle(int x,float degrees,int color)
        {
            Ray(x,degrees,-14,50,4,color);
            Ray(x,degrees,50,90,3,color);
            Ray(x,degrees,90,106,2,color);
            Dot(x,140,13,Silver);
            Dot(x,140,9,Ink);
            Dot(x,140,4,color);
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
        void Wheel(float rudder)
        {
            const int x=448,y=185;
            float turn=70*rudder;
            int accent=Abs(turn)<1 ? Ivory:turn<0 ? Coral:Sea;
            Dot(x,y,43,Ivory);
            Dot(x,y,36,Ink);
            for(int i=0;i<8;i++)
            {
                float angle=turn+i*45;
                Radial(x,y,angle,7,49,3,Ivory);
                Radial(x,y,angle,48,51,5,Ivory);
            }
            Dot(x,y,14,Ivory);
            Dot(x,y,9,Ink);
            Dot(x,y,5,accent);
            // The outlined arrow rides the rim. Straight up is amidships.
            float a=turn*PI/180,s=Sin(a),c=Cos(a);
            void Arrow(int tip,int height,int half,int color)
            {
                for(int k=0;k<=height;k++)
                {
                    int w=k*half/height;
                    int cx=x+(int)Round((tip-k)*s),cy=y-(int)Round((tip-k)*c);
                    int dx=(int)Round(w*c),dy=(int)Round(w*s);
                    Line(cx-dx,cy-dy,cx+dx,cy+dy,1,color);
                }
            }
            Radial(x,y,turn,51,73,10,Ink);
            Arrow(94,29,24,Ink);
            Radial(x,y,turn,51,73,6,accent);
            Arrow(90,22,18,accent);
        }

        void Motion(HelmReadout r)
        {
            const int x=320;
            // The ship belongs to the speed dial. The lever belongs to the tach.
            bool moving=r.Motion!=0,drift=!moving && r.Knots>.14f;
            int c=moving || drift ? Sea:Silver;
            foreach(int side in Sides)
            {
                Line(x,144,x+side*16,159,3,c);
                Line(x+side*16,159,x+side*12,186,3,c);
                if(moving)
                {
                    int y=r.Motion>0 ? 119:209;
                    Line(x,y,x+side*13,y+r.Motion*11,4,c);
                }
                else if(drift)
                {
                    int edge=x+side*36;
                    Line(edge,166,edge-side*8,158,3,c);
                    Line(edge,166,edge-side*8,174,3,c);
                }
            }
            Fill(x-13,183,26,6,c);
            Fill(x-6,160,12,13,c);
            Label(moving ? r.Motion>0 ? "AHEAD":"ASTERN":drift ? "DRIFT":"STILL",x,237,26,c,101);
            int command=(int)Round(r.Throttle*100);
            int dx=(int)Round(24*r.Throttle/(r.Throttle<0 ? .55f:1));
            Line(554,189,598,189,4,Amber);
            Dot(576,187,14,Amber);
            Dot(576,187,7,Ink);
            Line(576,176,576+dx,136+Math.Abs(dx)/3,5,Amber);
            Dot(576+dx,136+Math.Abs(dx)/3,12,Amber);
            Label(command==0 ? "N":(command>0 ? "+":"-")+Abs(command)+"%",576,237,30,Amber,103);
        }
        static readonly int[] Sides={-1,1};

        void Waves(int x,int y,int c)
        {
            for(int i=-24;i<24;i++)
                Dot(x+i,y+(int)Round(3*Sin(i*PI/12)),2,c);
        }
        void Pump(bool on)
        {
            // Overboard discharge. Both silhouette and brightness change.
            int c=on ? Sea:Silver;
            if(on) Fill(528,284,92,88,0x103F43);
            int bg=on ? 0x103F43:Slate;
            Fill(542,342,40,7,c);
            Fill(551,332,22,11,c);
            Dot(562,324,18,c);
            Dot(562,324,10,bg);
            Dot(562,324,4,c);
            Line(562,311,592,311,5,c);
            Line(592,311,599,318,5,c);
            Fill(594,318,11,11,c);
            Fill(590,326,19,5,c);
            if(on)
            {
                for(int i=-1;i<=1;i++)
                    Line(599+i*6,337,599+i*10,350-Math.Abs(i)*3,2,c);
                Waves(576,359,c);
            }
            else
            {
                Line(547,357,605,299,6,Slate);
                Line(547,357,605,299,3,Silver);
            }
        }
        void Engine(Instruments e)
        {
            bool warning=e.Red!=0 || e.Forecast!=0 || e.Blocked!=0;
            int c=e.Red!=0 ? Coral:warning ? Amber:Sea;
            int bg=e.Red!=0 ? 0x64271F:warning ? 0x4B361C:Slate;
            if(warning) Fill(12,284,260,88,bg);
            // Coolant thermometer.
            Dot(55,309,8,c);
            Fill(47,309,17,29,c);
            Dot(55,337,13,c);
            Fill(52,308,7,20,bg);
            for(int i=0;i<3;i++) Fill(68,304+i*9,10,4,c);
            Waves(55,358,c);
            Label(e.Heat+"%",171,warning ? 309:328,warning ? 32:40,Ivory);
            if(warning)
            {
                string main=e.Red!=0 ? "REDLINE":e.Forecast!=0 ? "RED "+e.Forecast+" S":"";
                if(e.Blocked!=0) main+=main.Length==0 ? "INTAKE":" / INTAKE";
                Label(main,174,349,26,c,177);
            }
        }
        void Water(HelmReadout r)
        {
            var w=r.Water;
            int c=w.Alarm ? Coral:w.Slow ? Amber:Sea;
            if(w.Slow) Fill(278,284,244,88,w.Alarm ? 0x64271F:0x4B361C);
            foreach(int s in Sides)
            {
                Line(321+26*s,306,321+17*s,346,3,c);
                Line(321+17*s,346,321,352,3,c);
            }
            Waves(321,320,c);
            Waves(321,333,c);
            Label(One(w.Points),434,w.Slow ? 308:328,w.Slow ? 32:40,Ivory,151);
            if(w.Slow) Label(w.Critical>0 ? "SINK "+One(Ceiling(r.Remaining*10)/10)+" S":
                w.Alarm ? "ALARM":"SLOW",434,349,26,c,160);
            Pump(w.Pump!=0);
        }
        void Dock(HelmReadout r)
        {
            int c=!r.Inside ? Silver:r.Safe ? Sea:Amber;
            int bg=r.Inside && !r.Safe ? 0x4B361C:Slate;
            Fill(626,284,258,88,bg);
            Dot(668,306,10,c);
            Dot(668,306,4,bg);
            Fill(665,314,7,42,c);
            Fill(651,320,35,6,c);
            foreach(int s in Sides)
            {
                Line(668,356,668+18*s,348,3,c);
                Line(668+18*s,348,668+23*s,337,3,c);
                Line(668+23*s,337,668+13*s,341,3,c);
            }
            Label("<"+One(r.Limit)+" KN",760,328,31,Ivory,117);
            if(!r.Inside) Fill(833,325,32,6,c);
            else if(r.Safe)
            {
                Line(830,329,843,341,4,c);
                Line(843,341,866,313,4,c);
            }
            else for(int y=311;y<=330;y+=19)
            {
                Line(833,y,849,y+14,4,c);
                Line(865,y,849,y+14,4,c);
            }
        }
        static string One(float v)=>v.ToString("F1",Invariant);

        public void Paint(HelmReadout r)
        {
            Buffer.BlockCopy(background,0,Pixels,0,Pixels.Length);
            Needle(142,r.SpeedAngle,Sea);
            Needle(754,r.TachAngle,Amber);
            Label(One(r.Knots),142,184,43,Ivory,92);
            Label((10*Round(r.Rpm/10)).ToString(Invariant),754,184,35,Ivory,88);
            Label(r.Degrees.ToString("000",Invariant)+"°",448,48,65,Ivory);
            Wheel(r.Rudder);
            Motion(r);
            Engine(r.Engine);
            Water(r);
            Dock(r);
        }
    }
}
