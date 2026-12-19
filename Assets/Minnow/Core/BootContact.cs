using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Alternate stance and recovery in the visual deck frame. On contact the
    // support boot is fixed to a metre offset, independent of roll and heave.
    public struct BootContact
    {
        public V Anchor {get;private set;}
        public bool Planted {get;private set;}
        V direction;

        public V Sample(V foot,V forward,float phase,int side,float pace,float weight)
        {
            if(pace<=.2f || forward.LengthSquared()<.01f)
            {
                this=default;
                return V.Zero;
            }
            float cycle=(phase+(side>0 ? 1:0))%2;
            float reach=Math.Clamp(.12f+.024f*pace,.14f,.25f);
            float length=Math.Clamp(.55f+.126f*pace,.72f,1.26f);
            float hold=2*reach/length;
            if(cycle<hold)
            {
                if(!Planted || V.Dot(forward,direction)<.6f || V.DistanceSquared(Anchor,foot)>.36f*.36f)
                {
                    direction=forward;
                    Anchor=foot+forward*(reach-cycle*length);
                    Planted=true;
                }
                return Anchor-foot;
            }
            Planted=false;
            float t=(cycle-hold)/(2-hold);
            float lift=MathF.Sin(MathF.PI*t);
            return forward*(reach*(2*SeaMotion.Ease(t)-1))+V.UnitY*(lift*lift*.124f*weight);
        }
    }
}
