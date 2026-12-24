using System;
using static System.MathF;

namespace Minnow
{
    // Shapes for tuning the engine, in the same units and colours as RepairDial. Each is baked once for the screen.
    // The road is a flat strip that runs away from the player. Depth 0 is the line where notes are hit, and 1 is its far end.
    public static class TuneDial
    {
        public const int Size=170;             // Width and height of the gauge.
        public const int Wheel=96;             // And of a note, a small valve wheel, and of the ring it has to reach.
        public const float Turn=80;            // Degrees from straight up to either end of the gauge.
        public const int RoadWide=400,RoadTall=420; // Width and height of the road's picture.
        public const float Line=360;           // How far down that picture the hit line is.
        public const float Lane=86;            // Width of one lane at the hit line.
        public const float Flat=.62f;          // Height of a wheel that lies on the road, as a share of its width.
        const float Away=1.6f;                 // How fast things shrink with depth.
        const uint Edge=0x071923ff,Face=0x1d404dff,Snow=0xfffdf0ff,Mint=0x35b978ff,Red=0xe0463cff,Amber=0xffb03aff,Brass=0xffc94aff;

        // Size of things at a depth, as a share of their size at the hit line.
        public static float Scale(float depth)=>1/(1+Away*depth);
        // How far above the hit line that depth is drawn.
        public static float Rise(float depth)=>Line*(1-Scale(depth))/(1-Scale(1));

        // x, y: a point on the gauge, from its top left corner. The colour there, RGBA. Red on the left for no tune, green on the right for a perfect one.
        public static uint Gauge(float x,float y)
        {
            x-=Size*.5f;y=Size*.5f-y;
            float r=Sqrt(x*x+y*y),turn=Atan2(x,y)*180/PI; // turn: degrees from straight up, to the right.
            if(r>82)return 0;
            if(r>72)return Edge;
            float mark=turn/20;                // A mark every 20 degrees.
            if(Abs(turn)<=Turn+1 && r>56 && r<67 && Abs(mark-Round(mark))*20*r*PI/180<1.2f)return Snow;
            return r>46 && r<67 && Abs(turn)<=Turn?turn<-Turn/2?Red:turn<Turn*.7f?Amber:Mint:Face;
        }
        // A note: a valve wheel in the colour of its lane.
        public static uint Valve(float x,float y,uint paint)
        {
            x-=Wheel*.5f;y-=Wheel*.5f;
            float r=Sqrt(x*x+y*y);
            float inside=Max(8-Abs(r-36),r<38?Max(5-Abs(x),5-Abs(y)):-9); // How far inside the rim or a spoke this point is.
            inside=Max(inside,13-r);           // The hub.
            return inside<-3?0:inside<0?Edge:r<9?Snow:paint;
        }
        // The colours of the lanes, from the left.
        public static uint Paint(int lane)=>lane==0?0x43c884ffu:lane==1?0xf0564affu:lane==2?0xffc94affu:0x4aa8f0ffu;
        // Where a note has to be hit. White, so that the screen can colour it.
        public static uint Ring(float x,float y)
        {
            x-=Wheel*.5f;y-=Wheel*.5f;
            float r=Sqrt(x*x+y*y);
            return r>39 && r<46?0xffffffffu:r>36 && r<48?0x071923e0u:r<=36?0x071923a0u:0;
        }
        // The road with its lanes, its brass edges and the hit line.
        public static uint Road(float x,float y)
        {
            float s=1-(Line-y)/Line*(1-Scale(1));  // Scale at this height. Above 1 this side of the line.
            float side=(x-RoadWide*.5f)/s,half=Lanes*Lane*.5f; // From the middle as it would be at the line, and half the road.
            float far=Abs(side)-half;
            if(far>9)return 0;
            if(far>0)return far<2 || far>7?Edge:Brass;
            float near=Abs(side/Lane-Round(side/Lane))*Lane;   // To the nearest edge of a lane.
            return near<1.5f?0x5d8794d0u:0x10303ed0u;
        }
        const int Lanes=EngineBeat.Lanes;
    }
}
