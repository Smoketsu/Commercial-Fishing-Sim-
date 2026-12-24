using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Where the water of a leaking seam flies: streams out of an open crack, or spray past the edges of a loose plate.
    // Drawing only. Nothing is stored: every drop's place follows from its number and the clock, so all screens agree.
    // Places are metres from the middle of the crack or plate. X points away from the wall, Y up and Z along it.
    public static class LeakWater
    {
        public const int Streams=4;       // Streams out of an open crack.
        public const int Links=10;        // Points along the unbroken part of one stream.
        public const int Drops=620;       // Loose drops. Past Flying they bounce off the floor.
        const int Flying=500;             // Drops that come from the wall itself.
        const int Gaps=13;                // Places round the plate's edge where water squirts out.
        const float Whole=.5f;            // Share of its fall over which a stream stays in one piece. The rest is drops.
        const float Fall=9.8f;            // Gravity, metres a second squared.
        const float Wide=.215f,Tall=.145f;// Half the plate, a little inside its edge, so the water comes from behind it.

        // A number from 0 to 1 that is always the same for drop n. salt: which of its properties this is for.
        static float Mix(int n,int salt)
        {
            uint h=(uint)n*2654435761u^(uint)(salt+1)*2246822519u; // Scrambled bits.
            h^=h>>15;h*=3266489917u;h^=h>>13;
            return (h&0xffffff)/(float)0x1000000;
        }
        // Seconds until something that starts at height y with upward speed up reaches the floor. floor: how far that is below the middle.
        static float Air(float y,float up,float floor)=>(up+Sqrt(up*up+2*Fall*Max(0,y+floor)))/Fall;
        static V Start(int k)=>new V(0,.05f*Sin(k*2.4f),(k-1.5f)*.05f);        // Where stream k leaves the crack.
        static V Speed(int k,float time)=>new V(2.05f+.5f*Mix(k,9)+.1f*Sin(time*(5+k)),.5f*Mix(k,8),(k-1.5f)*.2f); // How fast, metres a second.

        // k: stream. link: point along it, 0 at the crack to Links-1 where it breaks into drops. time: seconds. radius: half its thickness there, metres.
        public static V Stream(int k,int link,float time,float floor,out float radius)
        {
            V at=Start(k),way=Speed(k,time);
            float share=link/(Links-1f),t=share*Whole*Air(at.Y,way.Y,floor);    // t: seconds since this water left the crack.
            float ripple=Sin(26*(t-time)*2.4f+k*2)+.6f*Sin(41*(t-time)*2.4f+k); // Lumps that run along with the water.
            radius=.0085f*(1-.93f*share*share)*(1+.24f*ripple*share);
            at+=way*t;at.Y-=.5f*Fall*t*t;
            at.Z+=.012f*share*Sin(19*(t-time)+k*3);
            return at;
        }
        // n: drop. plate: a plate hangs over the crack. force: how hard the water comes past it, 1 for a loose plate and a little more in a surge. floor: how far it is below the middle.
        // at: its place. way: its speed, metres a second. radius: half its thickness, metres. False when this drop does not show now.
        public static bool Drop(int n,float time,bool plate,float force,float floor,out V at,out V way,out float radius)
        {
            at=way=default;radius=0;
            if(plate && Mix(n,0)>force)return false;
            bool splash=n>=Flying;
            float beat=splash?.34f:.52f;                                        // Seconds from one start of this drop to the next.
            float turn=time/beat+Mix(n,1);
            int life=(int)Floor(turn);                                          // Counts its starts, so that it flies another way each time.
            float t=(turn-life)*beat;                                           // Seconds since it started.
            int q=n+Drops*(life&1023);                                          // Number of this one flight.
            float a=Mix(q,2),b=Mix(q,3),c=Mix(q,4);                             // Its three rolls of the dice.
            radius=.0014f+.0032f*a*a;
            if(plate)
            {
                if(splash)return false;                                         // It lands too scattered to splash.
                int gap=n%Gaps;                                                 // The gap it squirts from.
                float edge=(Mix(gap,5)+.05f*(c-.5f)+1)%1*2*(Wide+Tall),side=gap%2==0?-1:1; // Place along the top or bottom edge, then up an end.
                bool level=edge<2*Wide;                                         // On the top or bottom edge.
                at=level?new V(0,side*Tall,edge-Wide):new V(0,edge-2*Wide-Tall,side*Wide);
                float speed=(.9f+1.1f*Mix(gap,6)+.7f*b)*(.45f+.55f*force),fan=1.1f*(a-.5f)+.5f*(Mix(gap,7)-.5f); // Out from under that edge and along it, metres a second.
                way=new V(.15f+.7f*Mix(gap,8)+.3f*c,level?side*speed:fan,level?fan:side*speed);
                radius*=.72f;
            }
            else
            {
                int k=n%Streams;                                                // The stream it breaks away from.
                at=Start(k);way=Speed(k,time)*(.8f+.28f*Mix(q,5));
                way+=new V(0,.5f*(b-.5f)*b,.7f*(c-.5f)*Abs(c-.5f)*2);
                if(splash)
                {
                    at+=way*Air(at.Y,way.Y,floor);at.Y=-floor;                  // Where the stream lands.
                    way=new V(.9f*(b-.25f),.5f+1.1f*a,1.5f*(c-.5f));
                }
            }
            at+=way*t;at.Y-=.5f*Fall*t*t;way.Y-=Fall*t;
            return at.Y>=-floor && at.X>=0;
        }
    }
}
