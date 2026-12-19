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
            Label("HDG",349,53,31,Silver);
            Fill(281,94,334,2,Edge);
            Label("MOTION",359,119,25,Silver);
            Label("LEVER",538,119,25,Silver);
            Fill(445,107,2,64,Edge);
            Fill(281,183,334,2,Edge);
            Label("PORT",317,207,24,Coral);
            Label("STBD",579,207,24,Sea);
            for(int j=-10;j<=10;j++)
                Fill(446+j*15,230,4,j%5==0 ? 20:10,j<0 ? Coral:j>0 ? Sea:Ivory);
            Fill(12,273,872,2,Edge);
            for(int i=0;i<3;i++) Fill(12+292*i,284,288,88,Slate);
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
                    Label((i/2).ToString(),x+(int)(75*Sin(a)),140-(int)(75*Cos(a))-(i==0 || i==stop*2 ? 9:0),21,Ivory);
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
        void Status(int n,string top,string bottom,int colour)
        {
            int x=156+n*292;
            if(colour==Coral || colour==Amber)
            {
                Fill(x-144,284,288,88,colour==Coral ? 0x64271F:0x4B361C);
                Fill(x-144,284,6,88,colour);
            }
            Label(top,x,308,27,Ivory);
            Label(bottom,x,348,27,colour);
        }

        public void Paint(HelmReadout r)
        {
            Buffer.BlockCopy(background,0,Pixels,0,Pixels.Length);
            string One(float v)=>v.ToString("F1",Invariant);
            Needle(142,r.SpeedAngle,Sea);
            Needle(754,r.TachAngle,Amber);
            Label(One(r.Knots),142,184,43,Ivory,92);
            Label((10*Round(r.Rpm/10)).ToString(Invariant),754,184,35,Ivory,88);
            Label(r.Degrees.ToString("000",Invariant)+"°",490,51,68,Ivory);
            Label(r.Motion>0 ? "AHEAD":r.Motion<0 ? "ASTERN":r.Knots>.14f ? "DRIFT":"STILL",
                359,156,32,Sea,156);
            int command=(int)Round(r.Throttle*100);
            Label(command==0 ? "NEUTRAL":(command<0 ? "AST ":"AHD ")+Abs(command)+"%",538,156,30,Amber,158);
            Label("RUDDER "+(int)Round(Abs(r.Rudder)*100)+"%",448,207,24,Ivory,180);
            int cursor=448+(int)Round(r.Rudder*150);
            for(int j=0;j<13;j++) Fill(cursor-j,245+j,1+2*j,1,Ivory);
            var e=r.Engine;
            string fault=e.Red!=0 ? "! REDLINE":e.Forecast!=0 ? "! RED "+e.Forecast+" S":"NORMAL";
            if(e.Blocked!=0) fault=e.Red==0 && e.Forecast==0 ? "! INTAKE FOULED":fault+" / INTAKE";
            Status(0,"HEAT "+e.Heat+"%",fault,e.Red!=0 ? Coral:e.Blocked!=0 || e.Forecast!=0 ? Amber:Sea);
            var w=r.Water;
            string pump=w.Pump!=0 ? "PUMP ON":"PUMP OFF";
            string bilge=w.Critical>0 ? "! SINK "+One(Ceiling(r.Remaining*10)/10)+" S":w.Alarm ? "! ALARM":w.Slow ? "SLOW":"";
            Status(1,"BILGE "+One(w.Points),bilge.Length==0 ? pump:bilge+" / "+pump,w.Alarm ? Coral:w.Slow ? Amber:Sea);
            Status(2,"DOCK < "+One(r.Limit)+" KN",!r.Inside ? "OUTSIDE":r.Safe ? "IN LIMIT":"! TOO FAST",
                !r.Inside ? Silver:r.Safe ? Sea:Amber);
        }
    }
}
