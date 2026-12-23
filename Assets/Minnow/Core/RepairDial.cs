using System;
using static System.MathF;

namespace Minnow
{
    // Shapes for the two repair games, in the same units and colours as FightDial. Each is baked once for the screen.
    public static class RepairDial
    {
        public const int Width=260,Height=140; // Size of the hook's half circle.
        public const int Radius=112;           // From its centre to the middle of its band.
        public const int Ring=40;              // Size of the ring round one bolt.
        const uint Edge=0x071923ff,Snow=0xfffdf0ff,Mint=0x73edcfff; // Outline, light parts, and the part that is done.

        // x, y: a point on the half circle, whose centre is at the middle of the bottom edge less 10. The colour there, RGBA.
        public static uint Arc(float x,float y)
        {
            x-=Width*.5f;y=Height-10-y;
            float r=Sqrt(x*x+y*y),turn=Atan2(x,y)*180/PI; // turn: degrees right of straight up.
            float band=7-Abs(r-Radius);                   // How far inside the band this point is.
            float end=(90-Abs(turn))*r*PI/180;            // And how far from its nearer end.
            float inside=Min(band,end);
            if(inside<-2)return 0;
            if(inside<0)return Edge;
            float mark=turn/15;                           // A mark every 15 degrees.
            return Abs(mark-Round(mark))*15*r*PI/180<1.1f?Snow:0x0c2537b0;
        }
        // level: how tight the bolt is, 0 to 2. Each step turns half of the ring green, clockwise from the top.
        public static Func<float,float,uint> Bolt(int level)=>(x,y)=>
        {
            x-=Ring*.5f;y=Ring*.5f-y;
            float r=Sqrt(x*x+y*y),inside=3-Abs(r-14); // inside: how far inside the ring this point is.
            if(inside<-1.6f)return 0;
            if(inside<0)return Edge;
            return level==2 || level==1 && x>0?Mint:Snow;
        };
    }
}
