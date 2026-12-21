// 1.1 Underwater trial. Only the payout finish time is newly parameterized.
using System;
using System.Numerics;
using static System.MathF;
using V = System.Numerics.Vector3;

namespace Minnow.Marine.Seine
{
    // Wet-end experiment. Positions in m, Y up. Frame travels with mean surface current.
    public readonly struct Net
    {
        public const float Radius=17, Draw=19, Web=5, Tau=2*PI;
        public readonly float Shoot,Time, Gap, Top, Foot, Haul, Sink, Wait;
        public Net(float time,float sink=.30f,float wait=4,float shoot=5.5f)
        {
            Shoot=shoot;Time=time; Sink=sink; Wait=wait;
            Gap=Max(0,(Shoot-time)*2.28f/Radius);
            float u=Math.Clamp((time-Shoot-wait)/Draw,0,1);
            // Specified winch envelope with a smooth start and stop.
            Haul=u*u*(3-2*u);
            Foot=Radius*(1-Haul);
            Top=Foot+3.55f*Haul;
        }
        public float Age(float angle)
        {
            if(angle<0) angle+=Tau;
            return Max(0,Time-Shoot+(Tau-angle)*Radius/2.28f);
        }
        public float Depth(float angle)
        {
            float inset=Top-Foot;
            return Min(Sink*Age(angle),Sqrt(Web*Web-inset*inset));
        }
        public float Surface(float angle)=>Min(1,Foot)*(.065f*Sin(Top*Cos(angle)*1.4f+Time*1.7f)+.045f*Sin(Top*Sin(angle)*2-Time*2));
        public (V,V) Edge(float a)
        {
            V n=new V(Cos(a),0,Sin(a));
            return (Top*n+V.UnitY*Surface(a),Foot*n+V.UnitY*(Surface(a)-Depth(a)));
        }
        public readonly struct Section
        {
            // Positive clearance points toward the center of the set.
            public readonly float Clearance, Below, Depth, A;
            public readonly V N, Tangent;
            public readonly bool Open;
            public Section(Net g,V p)
            {
                float r=Sqrt(p.X*p.X+p.Z*p.Z);
                A=Atan2(p.Z,p.X);if(A<0)A+=Tau;
                Open=A>Tau-g.Gap;
                Depth=g.Depth(A); float y=g.Surface(A)-p.Y;
                Below=y-Depth;
                float slope=(g.Top-g.Foot)/Max(.001f,Depth);
                N=V.Normalize(new V(-Cos(A),slope,-Sin(A)));
                Tangent=new V(-Sin(A),0,Cos(A));
                Clearance=(g.Top-r-slope*Math.Clamp(y,0,Depth))/Sqrt(1+slope*slope);
            }
        }
        public Section At(V p)=>new Section(this,p);
    }

    public enum Route { Inside, Gap, Under }
    public class Swimmer
    {
        public int Id;
        public V P,Velocity;
        public float Level,ExitTime=-1,Turn=-1,Closest;
        public Route Route;
        public int Contacts;
        public const float Skin=.095f;
        public V Aim(Net g,V cohort,V heading,V repel,bool atlantic=false)
        {
            var s=g.At(P);
            if(Route!=Route.Inside)
                return new V(1.75f,.25f*(-2.4f-P.Y),-.53f+.4f*Sin(Id));
            float t=g.Time, depth=Level+.24f*Sin(t*1.8f+Id);
            V free=new V(1.28f+.22f*Cos(Id*2), (depth-P.Y)*1.2f,.04f+.18f*Sin(t+Id));
            if(Turn>=0 && !s.Open && s.Below<0) free=1.36f*s.Tangent+.65f*V.UnitY*(depth-P.Y)-.82f*s.N;
            V school=free+(atlantic?.27f:.16f)*(cohort-P)+(atlantic?.46f:.32f)*(heading-Velocity)+repel;
            float feel=(atlantic?1.67f:1.35f)+.24f*Cos(Id*3);
            if(!s.Open && s.Clearance<feel && s.Below<.10f)
            {
                float w=Math.Clamp((feel-s.Clearance)/.87f,0,1);
                if(Turn<0) Turn=t;
                // A shallow lip offers a dive. Otherwise peel off and follow the wall.
                bool dive=s.Below>(atlantic?-.31f:-.52f) && s.Depth<3.1f && g.Haul<.45f;
                V slide=dive?new V(1.15f,-1.05f,-.2f):
                   1.60f*s.Tangent+s.N*(.28f+1.1f*Max(0,.68f-s.Clearance))
                   +V.UnitY*1.25f*(depth-P.Y);
                school=V.Lerp(school,slide+.55f*repel,w);
            }
            return Limit(school,2.42f);
        }
        static V Limit(V v,float max)=>v.LengthSquared()>max*max?V.Normalize(v)*max:v;

        // Bound relative travel between geometry samples. Resolve the inward component
        // of a moving wall separately from swimming speed. Do not re-enter the trial.
        public void Step(Net prev,Net g,V aim,float dt)
        {
            Velocity+=Limit(aim-Velocity,dt*4.8f);
            int count=Math.Max(1,(int)Ceiling(((Velocity.Length()+3)*dt+Abs(prev.Top-g.Top))/.025f));
            for(int i=1;i<=count;i++)
            {
                float k=i/(float)count;
                Net at=i==count?g:new Net(prev.Time+(g.Time-prev.Time)*k,g.Sink,g.Wait,g.Shoot);
                V q=P+Velocity*(dt/count);
                if(Route==Route.Inside)
                {
                    q.Y=Min(q.Y,-.32f);
                    // At lock the lower aperture has vanished. Keep the body above the apex.
                    if(at.Foot==0)q.Y=Max(q.Y,-at.Depth(0)+2*Skin);
                    var s=at.At(q);
                    if(s.Open||s.Below>Skin)
                    {
                        float radius=Sqrt(q.X*q.X+q.Z*q.Z);
                        if(radius>=(s.Open?at.Top:at.Foot))
                        {
                            Route=s.Open?Route.Gap:Route.Under;ExitTime=at.Time;
                        }
                    }
                    else if(s.Clearance<Skin)
                    {
                        Contacts++;
                        q+=s.N*(Skin-s.Clearance);
                        Velocity-=s.N*Min(0,V.Dot(Velocity,s.N));
                    }
                    if(Route==Route.Inside && !s.Open && s.Below<=0)
                        Closest=Min(Closest,at.At(q).Clearance);
                }
                P=q;
            }
        }
    }
}
