using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // World metres, host ticks. Until is the signed time until the middle passes Region.Squalls,
    // never an impact deadline. A snapshot alone reconstructs the entire track.
    public readonly struct StormFront
    {
        public const int PracticeSeed=207, PracticeTicks=5000;
        public const float Core=.48f;
        public readonly V Center;
        public readonly float X,Z,Speed,Power; // Rain radii in metres, speed east in metres a second, strength 0 to 1.
        public readonly float Climb;           // Speed north, metres a second. Only where the region's path slants.
        public bool Active=>Power>0;

        public StormFront(int seed,int until)
        {
            uint h=unchecked((uint)seed*2654435761u);
            h^=h>>16;
            Power=h%5==0 ? 0:.85f+.01f*((h>>24)%16);
            Speed=((seed&1)==1 ? -1:1)*(3+.1f*((h>>15)%17));
            // Extend the rain radii by 60% along the track and double them across it.
            X=1.6f*(130+(h>>20)%31);
            Z=2f*(90+(h>>11)%21);
            var path=Region.Now;               // Where this region's squalls go.
            Climb=Speed*path.Slant;
            float t=-until*Motor.Dt;           // Seconds since the middle passed path.Squalls.
            Center=path.Squalls+new V(Speed*t,0,(int)((h>>6)%131)-55+Climb*t);
        }
        static float Fade(float x)
        {
            x=Math.Clamp(x,0,1);
            return x*x*(3-2*x);
        }
        public float Radius(V p)
        {
            if(!Active)return float.PositiveInfinity;
            float x=(p.X-Center.X)/X,z=(p.Z-Center.Z)/Z;
            return Sqrt(x*x+z*z);
        }
        public float Rain(V p)=>Power*Fade((1-Radius(p))/.68f);

        // Wind shadow falls off downwind of the shelf and Needle Point.
        // Reference coordinates only. Coast geometry remains with Gull Inlet.
        float Lee(V p,float x,float z,float radius)
        {
            float run=(p.X-x)*Sign(Speed);
            return run<=0 ? 0:Fade((radius-Abs(p.Z-z))/(radius*.4f))*Fade((4*radius-run)/(2*radius));
        }
        public float Exposure(V p)
        {
            float harbor=Fade((V.Distance(Fishery.Flat(p),Harbor.Berth)-20)/30);
            if(Region.Coast!=null)return harbor; // The two lees below are Gull Inlet's.
            return harbor*(1-.86f*Max(Lee(p,77,-16,20),Lee(p,-36,-47,11)));
        }
        public float Swell(V p)
        {
            if(!Active)return 0;
            float lead=Fade((1.55f-Radius(p))/1.04f);
            float tail=Fade((1.8f-Radius(p+new V(Speed,0,Climb)*27))/1.6f);
            return Power*Max(lead,.52f*tail)*Exposure(p);
        }
        // The swell to draw and float on: the squall's, or the region's steady wind where that is higher.
        public float Sea(V p)=>Max(Swell(p),Region.Breeze?.Invoke(p)??0);
        public bool Dangerous(V p)=>Active && Radius(p)<=Core && Exposure(p)>.45f;

        // Intersection with the moving ellipse under constant ground velocity.
        // Projection is advisory only. Recalculate after every course change.
        public float Eta(Frame f)
        {
            if(!Active)return float.PositiveInfinity;
            float x=(f.Origin.X-Center.X)/X,z=(f.Origin.Z-Center.Z)/Z;
            float u=(f.Velocity.X-Speed)/X,v=(f.Velocity.Z-Climb)/Z;
            float a=u*u+v*v,b=x*u+z*v,c=x*x+z*z-Core*Core;
            float disc=b*b-a*c;
            if(c>0 && (disc<0 || a<1e-10f || b>=0))return float.PositiveInfinity;
            float t=c<=0 ? 0:c/(-b+Sqrt(disc));
            if(Exposure(f.Origin+f.Velocity*t)>.45f)return t;
            // Entering under cover can still lead out of the lee before the
            // core passes. Sample only this case inside the warning horizon.
            float end=a<1e-10f ? Danger.Warning*Motor.Dt:Min(Danger.Warning*Motor.Dt,(-b+Sqrt(Max(0,disc)))/a);
            if(f.Velocity.X*f.Velocity.X+f.Velocity.Z*f.Velocity.Z>.001f)
                for(float next=t+.25f;next<=end;next+=.25f)
                    if(Exposure(f.Origin+f.Velocity*next)>.45f)return next;
            return float.PositiveInfinity;
        }
    }
}
