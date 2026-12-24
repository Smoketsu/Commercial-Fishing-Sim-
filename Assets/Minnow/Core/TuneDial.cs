using System;
using static System.MathF;

namespace Minnow
{
    // Shapes for tuning the engine, in the same units and colours as RepairDial. Each is baked once for the screen.
    public static class TuneDial
    {
        public const int Size=170;             // Width and height of a gauge.
        public const int Wheel=96;             // And of a valve.
        public const float Turn=80;            // Degrees from straight up to the end of a gauge.
        const uint Edge=0x071923ff,Face=0x1d404dff,Snow=0xfffdf0ff,Mint=0x35b978ff,Red=0xe0463cff,Brass=0xffc94aff;

        // x, y: a point on the gauge, from its top left corner. The colour there, RGBA.
        public static uint Gauge(float x,float y)
        {
            x-=Size*.5f;y=Size*.5f-y;
            float r=Sqrt(x*x+y*y),turn=Abs(Atan2(x,y)*180/PI); // turn: degrees from straight up.
            if(r>82)return 0;
            if(r>72)return Edge;
            if(r>50 && r<65)                   // The coloured band.
            {
                if(turn<=Tuning.Green*Turn)return Mint;
                if(turn>=Tuning.Red*Turn && turn<=Turn+8)return Red;
            }
            float mark=turn/20;                // A mark every 20 degrees.
            return turn<=Turn+1 && r>56 && r<65 && Abs(mark-Round(mark))*20*r*PI/180<1.2f?Snow:Face;
        }
        public static uint Valve(float x,float y)
        {
            x-=Wheel*.5f;y-=Wheel*.5f;
            float r=Sqrt(x*x+y*y);
            float inside=Max(5-Abs(r-38),r<40?Max(4-Abs(x),4-Abs(y)):-9); // How far inside the rim or a spoke this point is.
            inside=Max(inside,10-r);           // The hub.
            return inside<-2?0:inside<0?Edge:r<10 || y>0 || Abs(x)>4 || r>33?Brass:Red; // One red spoke shows how far it is turned.
        }
    }
}
