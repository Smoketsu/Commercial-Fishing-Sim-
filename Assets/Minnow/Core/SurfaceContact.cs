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
        // Unit icosahedron shared by the dynamic spray mesh and preview.
        public const int Jets=42, Rims=84, Strips=Jets+Rims;
        public const int Rows=5;
        public const int FrothCount=Jets*9;
        public const int SprayCapacity=22032+6*(Strips*Rows*2+FrothCount*12)+6528; // The last part is for ski boards and boiling water.
        const float A=.5257311f,B=.8506508f;
        public static ReadOnlySpan<V> Shell=>shell;
        public static ReadOnlySpan<int> Faces=>faces;
        static readonly V[] shell={
            new V(-A,B,0),new V(A,B,0),new V(-A,-B,0),new V(A,-B,0),
            new V(0,-A,B),new V(0,A,B),new V(0,-A,-B),new V(0,A,-B),
            new V(B,0,-A),new V(B,0,A),new V(-B,0,-A),new V(-B,0,A)
        };
        static readonly int[] faces={
            0,11,5, 0,5,1, 0,1,7, 0,7,10, 0,10,11, 1,5,9, 5,11,4, 11,10,2,
            10,7,6, 7,1,8, 3,9,4, 3,4,2, 3,2,6, 3,6,8, 3,8,9, 4,9,5, 2,4,11,
            6,2,10, 8,6,7, 9,8,1
        };
        public static bool Airborne(int j,bool big)=>j<(big ? 156:52);
        // The first lobes carry a fraction of the swimmer's horizontal impulse.
        // At a glove catch, water peels out to the side of that hand.
        public static V Drift(Sailor s,bool entry,float phase)
        {
            if(!entry)
            {
                var forward=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
                return forward*.21f+V.Cross(V.UnitY,forward)*(phase<1 ? -.72f:.72f);
            }
            V v=Fishery.Flat(s.Velocity);
            return v*Min(1.12f,3.1f/Max(.001f,v.Length()));
        }

        // A crest begins as a connected fan of water, narrows into fingers and
        // falls back under gravity. Separate low strips trace the expanding foam.
        // All coordinates are relative to entry, in world axes.
        public struct Strip
        {
            public V root,radial,tangent,carry;
            public float height,reach,width,bend,cut;
            public bool rim;

            public V Point(int row,int side)
            {
                float v=row/(Rows-1f);
                float arc=Sin(v*PI);
                if(rim)
                {
                    float u=v-.5f;
                    return root+tangent*(u*reach)+radial*(side*width*(.23f+.77f*arc)
                        +bend*u*u)+V.UnitY*(height*(.28f+.72f*arc));
                }
                float taper=(1-v*.8f)*(1-.48f*Sin(v*3*PI+cut));
                return root+radial*(reach*v*(.48f+.52f*v))+
                    tangent*(side*width*taper+bend*arc)+V.UnitY*(height*(v+.14f*arc))+carry*v;
            }
        }

        public static bool EntryStrip(int i,float age,float force,V drift,out Strip strip)
        {
            strip=default;
            if(i<0 || i>=Strips || age<0 || age>=Lifetime(true)) return false;
            bool rim=i>=Jets;
            float a=Noise(i+101),b=Noise(i+421),c=Noise(i+731);
            float t=age-(rim ? .13f*a:.042f*a);
            if(t<=0) return false;
            float theta=i*2.399963f+.13f*b;
            var r=new V(Cos(theta),0,Sin(theta));
            strip.radial=r;
            strip.tangent=V.Cross(V.UnitY,r);
            strip.rim=rim;
            float gain=SeaMotion.Ease(t/.044f);
            if(rim)
            {
                float fade=gain*(1-SeaMotion.Ease((t/(1.18f-.13f*a)-.38f)/.62f));
                if(fade<.012f) return false;
                float distance=.22f+(.84f+1.23f*force)*t/(1+.55f*t);
                if(i%3==0) distance*=.62f;
                strip.root=r*(distance+(.16f+.21f*t)*(b-.5f))+drift*(t/(1+3*t));
                strip.height=(.025f+.065f*a)*fade;
                strip.reach=(.09f+.24f*c)*fade;
                strip.bend=-.45f*strip.reach*strip.reach/distance;
                strip.width=(.018f+.032f*b)*fade;
                return true;
            }
            float speed=(1.86f+2.67f*force)*(.66f+.5f*b);
            float lift=t*(speed-4.905f*t);
            float tear=1-SeaMotion.Ease((t-.052f-.052f*a)/(.103f+.21f*c));
            if(lift<.002f || tear<.015f) return false;
            strip.root=r*(.145f+t*(.54f+.72f*a))+drift*(t/(1+2.7f*t));
            strip.reach=t*(.35f+1.37f*c);
            strip.height=lift*(.3f+.54f*tear);
            strip.width=(.046f+.068f*a)*gain*tear;
            strip.bend=(b-.5f)*(.18f+.13f*t);
            strip.cut=c*2*PI;
            strip.carry=drift*(t*.6f);
            return true;
        }

        // The wet state begins after the feet have penetrated the surface.
        // Start with a partially formed crest, once, on the confirmed entry.
        public static float EntryAge(float depth,float impact)
            =>Math.Clamp(depth/Max(2.5f,impact*9),0,.085f);

        public static Bead Froth(int j,float age,float force,V drift)
        {
            if(j<0 || j>=FrothCount || age<=0 || age>=.81f) return default;
            int jet=j/9;
            float a=Noise(jet+101),b=Noise(jet+421),c=Noise(jet+731);
            float u=Noise(j+831),v=Noise(j+151),w=Noise(j+461);
            float t=age-.042f*a-.035f*u;
            if(t<=0) return default;
            float speed=(1.86f+2.67f*force)*(.66f+.5f*b)*(.45f+.64f*v);
            float y=t*(speed-4.905f*t);
            if(y<=0) return default;
            float theta=jet*2.399963f+.13f*b+.41f*(w-.5f);
            V r=new V(Cos(theta),0,Sin(theta));
            float outward=(.91f+.88f*a+1.34f*c)*(.59f+.56f*u);
            V vel=r*outward+drift*(.81f+.44f*w);
            V centre=.205f*r+vel*t+V.UnitY*y;
            float size=(.006f+.023f*(1-v))*(.42f+.58f*w)*SeaMotion.Ease(t/.044f)*
                (1-SeaMotion.Ease((t-.096f)/.63f))*Min(1,y*23);
            V along=vel+V.UnitY*(speed-9.81f*t);
            return new Bead(centre,along*(size*(1.31f+1.09f*u)/Max(.001f,along.Length())),size);
        }

        public static Bead Sample(int j,float age,float scale,bool big,V drift=default)
        {
            float end=Lifetime(big);
            if(age<0 || age>=end || j<0 || j>=Limit(big)) return default;
            float r=Noise(j),u=Noise(j+345),v=Noise(j+511);
            int group=j/4;
            float theta=group*2.39996f+(u-.5f)*.18f;
            var radial=new V(Cos(theta),0,Sin(theta));
            float start=age-Noise(group+86)*(big ? .062f:.026f);
            if(start<=0) return default;
            float gain=SeaMotion.Ease(start/.032f)*(1-SeaMotion.Ease((age/end-.53f)/.47f));
            if(Airborne(j,big))
            {
                // Adjacent points form short crests, then separate into faster
                // droplets. The surface strips outlast the airborne spray.
                float rank=(j%4)/3f;
                float strength=Noise(group+76);
                float speed=(big ? 1.66f+scale*3.52f:1.48f)*
                    (.57f+.64f*strength)*(.57f+.49f*rank);
                float lateral=(big ? 1.02f+scale:.68f)*(.57f+.91f*Noise(group+14))*(.81f+.31f*rank);
                float lift=start*(speed-4.905f*start);
                if(lift<=0) return default;
                V impulse=drift*(.74f+.38f*r);
                V vel=radial*lateral+V.UnitY*(speed-9.81f*start)+impulse;
                float width=(.004f+.015f*(1-rank))*(.7f+.3f*r)*gain*
                    (big ? 1:.62f)*Min(1,lift*35)*(1-.55f*SeaMotion.Ease(start/.48f));
                V p=radial*((big ? .19f:.065f)+lateral*start)+V.UnitY*lift+impulse*start;
                float stretch=1.08f+Min(.93f,vel.Length()*.23f);
                return new Bead(p,V.Normalize(vel)*width*stretch,width);
            }
            float travel=(big ? .19f:.065f)+(.92f+.53f*scale)*start*(.71f+.41f*Noise(group));
            float band=travel+(u-.5f)*(big ? .155f:.08f);
            var centre=radial*band+V.UnitY*(.014f+v*.026f)+drift*(start/(1+3*start));
            float radius=(.012f+.016f*r)*gain*(big ? 1:.67f);
            return new Bead(centre,V.Cross(V.UnitY,radial)*radius*(1.74f+1.03f*v),radius);
        }

        // The wash is baked once. Camera motion and opacity remain independent.
        // Open pockets of air interrupt the frothy leading edge.
        static float Grain(float x,float y)
        {
            int i=(int)Floor(x),j=(int)Floor(y);
            float a=SeaMotion.Ease(x-i),b=SeaMotion.Ease(y-j);
            int k=i+j*7919;
            return (1-b)*((1-a)*Noise(k)+a*Noise(k+1))+b*((1-a)*Noise(k+7919)+a*Noise(k+7920));
        }
        public const int Frames=16;
        public static (float light,float foam,float alpha) Wash(float x,float y,float t)
        {
            float pull=t*(1.38f-t);
            float spread=x+(x-.5f)*.21f*t;
            float a=Grain(9*spread,5*y+2.3f*pull);
            float b=Grain(39*spread+2*a,17*y+3*t),c=Grain(169*spread,88*y+11*t);
            float edge=.465f+.125f*Pow(2*x-1,2)+.215f*(a-.5f)+.125f*(b-.5f)+.046f*(c-.5f);
            float h=edge-y;
            float crest=Exp(-Abs(h)*15);
            float froth=crest*SeaMotion.Ease((b*.52f+c*.48f-.21f)*2.6f);
            float light=Math.Clamp(.13f+.29f*a+.21f*b+.51f*crest,0,1);
            float alpha=SeaMotion.Ease((h+.022f)*21)*(.31f+.25f*b)+.65f*froth;
            return (light,froth,Min(.94f,alpha));
        }

        public static V PaddlePoint(Sailor s,float phase)
        {
            // At the catch, the extended glove enters ahead of the shoulder.
            float side=phase<1 ? -1:1;
            V direction=Motor.Wish(new Command{Yaw=s.Yaw,Z=1});
            return s.Pos+direction*.724f+V.Cross(V.UnitY,direction)*(.15f*side);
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
