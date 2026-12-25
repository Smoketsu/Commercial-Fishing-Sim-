using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Alternate stance and recovery in the visual deck frame. On contact the
    // support boot is fixed to a metre offset, independent of roll and heave.
    public struct BootContact
    {
        const float Front=.23f,Back=.36f;                    // How far ahead of the hip a flat boot lands and how far behind it leaves the deck, metres for the Fisherman.
        public V Anchor {get;private set;}
        public bool Planted {get;private set;}
        /// <summary>How far the toe points down, degrees. Below 0 the heel lands first. Whoever draws the boot adds CrewMotion.Roll to its ankle, so that the end on the deck stays there and a swinging sole clears it.</summary>
        public float Tilt {get;private set;}
        /// <summary>The walk went off another way since the last frame, by 11 degrees or more, with this boot in the air.</summary>
        public bool Swerved {get;private set;}
        /// <summary>How far the body had already walked on past the landing in the frame where this boot was put down, metres on the deck. 0 when it was put down in the middle of a step.</summary>
        public V Gone {get;private set;}
        V direction;                                         // The way they moved when it landed, or last frame if it is in the air.

        static float Length(float pace)=>Math.Clamp(.55f+.126f*pace,.72f,1.26f); // Of one step, metres. As in Presence.
        /// <summary>How long a boot stays down, in steps. pace: metres a second. legs: leg length against the Fisherman's. ahead: 1 walking the way they face, 0 sideways, -1 backward.</summary>
        public static float Hold(float pace,float legs=1,float ahead=1)=>(Front+Back)*Reach(pace,legs,ahead)/Length(pace);
        // How far the boots go against Front and Back. Slow steps are short ones, as the hips hardly drop for them, and so are steps backward, which lift no heel.
        static float Reach(float pace,float legs,float ahead)=>legs*Math.Min(1,.55f+.14f*pace)*(1+.2f*Math.Min(0,ahead));

        // foot: the resting boot. forward: the way they move. phase: 0 to 2, see Presence. side: -1 left, 1 right. pace: metres a second.
        // weight: how much of the walk shows, 0 to 1. legs, ahead: as in Hold.
        public V Sample(V foot,V forward,float phase,int side,float pace,float weight,float legs=1,float ahead=1)
        {
            if(pace<=.2f || forward.LengthSquared()<.01f)
            {
                this=default;
                return V.Zero;
            }
            float cycle=(phase+(side>0 ? 1:0))%2;
            float reach=Reach(pace,legs,ahead),front=Front*reach,back=Back*reach,hold=Hold(pace,legs,ahead);
            float roll=ahead>0 ? ahead:.4f*ahead;             // A boot rolls over its toe going forward, and only a little going back.
            Swerved=false;
            if(cycle<hold)
            {
                if(!Planted || V.Dot(forward,direction)<.6f || V.DistanceSquared(Anchor,foot)>(back+.05f)*(back+.05f))
                {
                    direction=forward;
                    Anchor=foot+forward*(front-cycle*Length(pace));
                    Gone=cycle<.25f ? forward*(cycle*Length(pace)):V.Zero; // Later than a quarter step it is no landing, but a change of pace or direction.
                    Planted=true;
                }
                float down=cycle/hold,off=SeaMotion.Ease((down-.45f)/.55f); // 0 to 1 through its time on deck, and through lifting the heel.
                Tilt=roll*(42*off-14*(1-SeaMotion.Ease(down*4)));
                return Anchor-foot;
            }
            Swerved=!Planted && V.Dot(forward,direction)<.98f;direction=forward;
            Planted=false;
            float t=(cycle-hold)/(2-hold);
            float lift=MathF.Pow(MathF.Sin(MathF.PI*t),1.3f)*(1-.35f*t);
            Tilt=roll*(42-56*SeaMotion.Ease((t-.1f)/.85f));
            return forward*((front+back)*SeaMotion.Ease(t)-back)+V.UnitY*(legs*(.03f+.05f*weight)*lift);
        }
    }
}
