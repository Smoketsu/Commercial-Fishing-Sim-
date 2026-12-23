using System;
using System.Numerics;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum ReturnKind : byte { None,Sinking,Wipe,Late }

    // Only the host advances this clock. Absolute samples survive missed snapshots.
    public struct ReturnClock
    {
        public const int SinkTicks=400,TowTicks=500;
        public ReturnKind Kind;
        public sbyte Side;
        public ushort Tick;
        public bool Active=>Kind!=ReturnKind.None;
        public int Duration=>TowTicks+(Kind==ReturnKind.Sinking ? SinkTicks:0);
        // Maintain monotonic motion through jitter, then stop extrapolating
        // after two absent 25 Hz snapshots. Only the host can end the return.
        public float PresentationTime(float previous,float age)=>
            MathF.Max(previous,Tick*Motor.Dt+Math.Clamp(age,0,.08f));
        public static ReturnKind Cause(Receipt d)=>d.Disaster==Loss.Flood ? ReturnKind.Sinking :
            d.Disaster==Loss.Wipe ? ReturnKind.Wipe:d.Late ? ReturnKind.Late:ReturnKind.None;
        public static ReturnClock Begin(ReturnKind kind,Bilge water)=>new ReturnClock{
            Kind=kind, Side=(sbyte)(water.Left>=water.Right ? 1:-1)};
        public bool FinishStep()
        {
            if(!Active || ++Tick<Duration) return false;
            this=default;
            return true;
        }
    }

    // Local +Z points down the tow route, Y=0 is still water. These poses are
    // presentation only. No angle, collision or tow force feeds back into a save.
    public struct Recovery
    {
        public V Boat,Tug,Eye,Focus;
        public Quaternion BoatRotation,TugRotation;
        public float TowTime,Fade,Tension,Wake,Wash;
        public const float Cut=4.6f; // Second at which the late return changes to its other camera, with its lens and words.
        public bool Home; // The day ran out. She runs home on her own engine, with no tug and no line.
        public bool Sinking=>TowTime<0;
        public static readonly V Bitt=new V(0,1.99f,-4.22f);   // Where the line is fast on the tug, in her own metres.
        // Where the line is fast on this boat's bow, deck metres.
        public static V Bow=>Deck.Pick(new V(0,1.12f,7.14f),new V(0,1.5f,9.4f),new V(0,2.9f,16.4f));
        public V Hawser(float u)
        {
            V a=Boat+V.Transform(Bow,BoatRotation),b=Tug+V.Transform(Bitt,TugRotation);
            float curve=4*u*(1-u);
            return V.Lerp(a,b,u)+curve*new V(.8f*(1-Tension),-1.44f+1.13f*Tension,0);
        }
        public static float Ease(float a,float b,float t)
        {
            float x=Math.Clamp((t-a)/(b-a),0,1);
            return x*x*(3-2*x);
        }
        static Quaternion Tilt(float bow,float roll,float yaw=0)=>
            Quaternion.CreateFromYawPitchRoll(yaw*PI/180,-bow*PI/180,roll*PI/180);

        public static Recovery Sample(ReturnKind kind,float time,int side)
        {
            // Heights are as on flat water. ShowReturn adds the real waves under each boat, so none hangs over a trough.
            float t=kind==ReturnKind.Sinking ? time-ReturnClock.SinkTicks*Motor.Dt:time;
            var s=new Recovery{TowTime=t,TugRotation=Quaternion.Identity,Home=kind==ReturnKind.Late};
            float afloat=Deck.Pick(.8f,HeronHull.Float,NorthboundHull.Float); // Height of her deck above flat water.
            float laden=Deck.Pick(.25f,0,0);                 // Metres Tin Minnow sits deeper while she is towed or runs home. Empty, her bottom edge is only 11 cm under and shows in every trough.
            float size=Deck.Pick(1,1.35f,2.2f);              // Bigger boats are filmed from further off.
            if(s.Home)
            {
                const float speed=5;                         // Metres a second.
                float travel=speed*t;                        // Metres run since the start.
                s.Wake=.85f;                                 // Strength of the foam along her sides, 0 to 1.
                s.Boat=new V(.2f*Sin(t*.6f),afloat-laden,travel);
                s.BoatRotation=Tilt(1,0,1.2f*Sin(t*.7f));
                // First she passes a low camera off her starboard bow, with the evening sun behind her. Then she draws away from one astern.
                s.Eye=t<Cut?new V(12*size,2.8f,speed*Cut+3*size):new V(-11*size,5+.5f*(t-Cut),speed*Cut-14*size+2.5f*(t-Cut));
                s.Focus=new V(0,1.8f,travel+(t<Cut?1:3));
                s.Fade=Max(1-Ease(0,.56f,t),Ease(9.18f,9.93f,t));
            }
            else if(t<0)
            {
                float a=Ease(0,5.8f,time),b=Ease(3.7f,7.58f,time);
                s.Boat=new V(0,afloat-.34f-.98f*a-8.25f*size*b+.16f*Sin(2.8f*time),time*.2f);
                s.BoatRotation=Tilt(2+20*a-7*b+1.6f*Sin(time*2),side*(6+15*a+12*b)+3*Sin(time*3));
                s.Wash=Ease(.15f,2,time)*(1-Ease(6.55f,7.65f,time));
                s.Eye=new V(Deck.Pick(15.7f,21.2f,41)+time*.26f,4.15f+time*.36f,-8+time*1.98f);
                s.Focus=new V(0,1.46f-a,.6f+2.6f*a);
                s.Fade=Max(1-Ease(0,.33f,time),Ease(7.18f,7.87f,time));
            }
            else
            {
                float pull=Ease(1.3f,4.2f,t);
                float x=Max(0,t-2.8f);
                // Integrate the initial acceleration. Lead increases as the slack comes out.
                float ahead=Bow.Z-7.14f;                     // Metres this boat's bow is ahead of Tin Minnow's. The tug and the first camera move up by it.
                float travel=x<2 ? .65f*x*x:2.6f*(x-1);
                s.Tension=pull;s.Wake=Ease(1.3f,4.8f,t);
                s.Boat=new V(.27f*Sin(t*.71f),afloat-laden-.01f+.12f*Sin(2*t),travel);
                s.Tug=new V(2.1f*(1-Ease(0,4,t)),.08f+.13f*Sin(t*2.24f+1),15.5f+ahead+3.1f*pull+travel);
                s.BoatRotation=Tilt(1.17f*Sin(1.72f*t)+pull,2.3f*Sin(2.38f*t),1.75f*Sin(t*.8f));
                s.TugRotation=Tilt(1.1f*Sin(t*2)+s.Wake,2*Sin(2.7f*t+.3f),-7*(1-pull));
                if(t<3.6f)
                {
                    s.Eye=new V(11+t*.8f,3.6f+t*.3f,travel+6+ahead+t*1.35f);
                    s.Focus=new V(.85f,2.1f,travel+14.5f+ahead);
                }
                else
                {
                    float u=(t-3.6f)/6.4f;
                    s.Eye=new V((32-5*u)*size,8.5f+3*u,travel+14+16*u);
                    s.Focus=new V(0,1.33f,travel+9.8f+ahead*.5f);
                }
                s.Fade=Max(1-Ease(0,.56f,t),Ease(9.18f,9.93f,t));
            }
            return s;
        }
    }
}
