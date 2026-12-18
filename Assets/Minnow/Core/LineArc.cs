using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A visual bow between the animated tip and the actual hook. Solve for length
    // on the same polyline the renderer draws, including a near-vertical leader.
    public readonly struct LineArc
    {
        public const int Steps=16;
        readonly V tip,hook,sag;
        public LineArc(V tip,V hook,float slack)
        {
            this.tip=tip;
            this.hook=hook;
            V span=hook-tip;
            sag=V.Zero;
            if(slack<=.001f) return;
            V direction=span.LengthSquared()>.000001f ? V.Normalize(span):V.UnitY;
            V bow=direction*direction.Y-V.UnitY;
            // Let a vertical loop bow sideways instead of doubling back on itself.
            if(bow.LengthSquared()<.015f) bow=V.UnitX-direction*direction.X;
            bow=V.Normalize(bow);
            float target=span.Length()+slack,low=0,high=target*.5f;
            for(int k=0;k<11;k++)
            {
                float mid=(low+high)*.5f;
                sag=bow*mid;
                float length=0;
                V prev=tip;
                for(int i=1;i<=Steps;i++)
                {
                    V p=At(i);
                    length+=V.Distance(prev,p);
                    prev=p;
                }
                if(length<target) low=mid; else high=mid;
            }
            sag=bow*((low+high)*.5f);
        }
        public V At(int i)
        {
            float u=i/(float)Steps;
            return V.Lerp(tip,hook,u)+sag*(4*u*(1-u));
        }
    }

    // A short burst at the contact point plus two delayed rings. Horizontal motion
    // never drags a previously emitted ring along with a diving fish.
    public readonly struct Disturbance
    {
        public readonly V Centre,Foam,Wash,Spray;
        public Disturbance(V centre,float age,float energy)
        {
            Centre=centre;
            Foam=Ring(age,energy);
            Wash=Ring(age-.16f,energy*.72f);
            float t=Math.Clamp(age/.46f,0,1);
            Spray=age<=0 || age>=.46f ? V.Zero:
                new V(.18f+t,4*t*(1-t),.18f+t)*(energy*(1-RodMotion.Ramp((t-.72f)/.28f)));
        }
        static V Ring(float age,float energy)
        {
            if(age<=0 || age>=1.1f) return V.Zero;
            float t=age/1.1f;
            float radius=energy*(.14f+1.38f*(1-(1-t)*(1-t)));
            return new V(radius,.65f*(1-t),radius*.87f);
        }
    }
}
