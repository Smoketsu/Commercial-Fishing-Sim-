using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A seeded crown, fine spray, and a broken trailing rim. The view samples
    // these absolute trajectories at render time, without advancing a second clock.
    public static class SurfaceContact
    {
        public readonly struct Bead
        {
            public readonly V Centre,Long;
            public readonly float Radius;
            public Bead(V centre,V axis,float radius) { Centre=centre;Long=axis;Radius=radius; }
        }
        static float Noise(int i)
        {
            uint n=unchecked((uint)i*747796405u+2891336453u);
            n=unchecked(((n>>((int)(n>>28)+4))^n)*277803737u);
            return ((n>>22)^n)%65536/65536f;
        }

        public static int Limit(bool big)=>big ? 224:76;
        public static float Lifetime(bool big)=>big ? 1.18f:.56f;
        public static Bead Sample(int j,float age,float scale,bool big)
        {
            float end=Lifetime(big);
            if(age<0 || age>=end || j<0 || j>=Limit(big)) return default;
            float r=Noise(j),u=Noise(j+345),v=Noise(j+511);
            int group=j/4;
            float theta=group*2.39996f+(u-.5f)*.24f;
            var radial=new V(Cos(theta),0,Sin(theta));
            float start=age-r*(big ? .076f:.044f);
            if(start<=0) return default;
            float gain=SeaMotion.Ease(start/.043f)*(1-SeaMotion.Ease((age/end-.53f)/.47f));
            if(j<Limit(big)*.52f)
            {
                float speed=(big ? 1.22f+scale*3.4f:1.25f)*(.36f+.82f*v);
                float lateral=(big ? .7f+scale:.48f)*(.34f+1.41f*r);
                float lift=start*(speed-4.905f*start);
                if(lift<0) return default;
                V vel=radial*lateral+V.UnitY*(speed-9.81f*start);
                float width=(.002f+.012f*u*u)*gain*(big ? 1:.67f)*Min(1,lift*22);
                V p=radial*((big ? .165f:.058f)+lateral*start)+V.UnitY*lift;
                return new Bead(p,V.Normalize(vel)*width*(1.2f+Min(2.5f,vel.Length()*.74f)),width);
            }
            float travel=(big ? .17f:.045f)+(.65f+.48f*scale)*start*(.84f+.34f*Noise(group));
            float band=travel+(u-.5f)*(big ? .19f:.095f);
            var centre=radial*band+V.UnitY*(.008f+v*.014f);
            float radius=(.006f+.022f*r*r)*gain*(big ? 1:.7f);
            return new Bead(centre,V.Cross(V.UnitY,radial)*radius*(1.6f+.94f*v),radius);
        }

        public static V PaddlePoint(Sailor s,float phase)
        {
            // At the catch, the extended glove enters ahead of the shoulder.
            float side=phase<1 ? -1:1;
            V direction=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            return s.Pos+direction*.61f+V.Cross(V.UnitY,direction)*(.2f*side);
        }

        public static (float x,float y,float size,float trail) Lens(int j,float age,float motion)
        {
            float t=age/(1.85f+Noise(j+900)*3.7f);
            if(t<0 || t>=1) return default;
            float run=SeaMotion.Ease((t-Noise(j+671)*.46f)*1.42f);
            float x=.006f+.145f*Noise(j+882);
            float speed=Noise(j+17);
            float slide=run*motion*(.035f+.34f*speed);
            float y=.034f+.77f*Noise(j+680)+slide;
            float size=(.005f+.024f*Pow(Noise(j+210),2))*SeaMotion.Ease(t*22)*(1-SeaMotion.Ease((t-.55f)/.45f));
            return ((j&1)==0 ? x:1-x,y,size,motion*speed*Sin(PI*run));
        }
    }
}
