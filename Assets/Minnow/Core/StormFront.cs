using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // World metres, host ticks. Until is the signed time until the middle passes its path's Point,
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
            var paths=Region.Now.Squalls;      // Ways a squall can go in this region.
            uint pick=(h^h>>13)*0xc2b2ae35u;   // The hash mixed once more. Seeds of days that follow each other are evenly spaced, and h alone sends them down the same path.
            pick^=pick>>16;
            var path=paths[pick%paths.Length]; // Today's.
            Climb=Speed*path.Slant;
            float t=-until*Motor.Dt;           // Seconds since the middle passed path.Point.
            Center=path.Point+new V(Speed*t,0,(int)((h>>6)%131)-55+Climb*t);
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
            if(Region.Coast!=null)return harbor*(Region.Lee?.Invoke(p)??1); // The two lees below are Gull Inlet's.
            return harbor*(1-.86f*Max(Lee(p,77,-16,20),Lee(p,-36,-47,11)));
        }
        public float Swell(V p)
        {
            if(!Active)return 0;
            float lead=Fade((1.55f-Radius(p))/1.04f);
            float tail=Fade((1.8f-Radius(p+new V(Speed,0,Climb)*27))/1.6f);
            return Power*Max(lead,.52f*tail)*Exposure(p);
        }
        const float Gust=.5f; // Sea and wind under the cloud but outside the rain, as a share of the squall's own.
        // How much sea and wind the cloud over p brings, 0 to Gust. The drawn cloud reaches much farther than the rain, and the sea must not lie flat under it.
        float Under(V p)
        {
            if(!Active)return 0;
            float x=.54f*(p.X-Center.X)/X,z=.325f*(p.Z-Center.Z)/Z; // Place under the cloud, 1 at its edge. It thins out from .7, and so does the sea. The same two numbers as cover in SquallBank.shader.
            return Gust*Power*Fade((1-Sqrt(x*x+z*z))/.3f);
        }
        // The swell to draw and float on: the squall's, the one under its cloud, or the region's steady wind, whichever is highest.
        public float Sea(V p)=>Max(Max(Swell(p),Under(p)*Exposure(p)),Region.Breeze?.Invoke(p)??0);
        // The wind that raises short waves and whitecaps, 0 to 1.
        public float Wind(V p)=>Max(Rain(p),Under(p))*Exposure(p);
        public bool Dangerous(V p)=>Active && Radius(p)<=Core && Exposure(p)>.45f;

        // Metres along X from the boat f to the big wave, which reaches it just as the storm's core does. 1000 when it never will.
        // ahead: seconds until the moment of f and this storm is on screen. Both must be of one moment: beside a boat about as fast as the storm, a few centimetres are many seconds.
        public float Crest(Frame f,float ahead=0)
        {
            float t=Eta(f),way=Sign(Speed);        // Seconds left on this course, and which way the wave rolls along X.
            if(t>200)return 1000;
            // It rolls at the storm's speed. If the boat runs before it, it still gains that much on the boat, or it would hang beside it for minutes.
            return -way*(Speed*way+Max(0,-f.Velocity.X*way))*(t+ahead);
        }

        // Intersection with the moving ellipse under constant ground velocity.
        // Projection is advisory only. Recalculate after every course change.
        public float Eta(Frame f)
        {
            if(!Active)return float.PositiveInfinity;
            float x=(f.Origin.X-Center.X)/X,z=(f.Origin.Z-Center.Z)/Z;
            float u=(f.Velocity.X-Speed)/X,v=(f.Velocity.Z-Climb)/Z;
            float a=u*u+v*v,b=x*u+z*v,c=x*x+z*z-Core*Core;
            float disc=b*b-a*c;
            if(c>0 && (disc<0 || b>=0))return float.PositiveInfinity; // b is 0 for a boat that keeps pace with the storm.
            float t=c<=0 ? 0:c/(-b+Sqrt(disc));
            if(Exposure(f.Origin+f.Velocity*t)>.45f)return t;
            // Entering under cover can still lead out of the lee before the
            // core passes. Sample only this case inside the warning horizon.
            float end=a==0 ? Danger.Warning*Motor.Dt:Min(Danger.Warning*Motor.Dt,(-b+Sqrt(Max(0,disc)))/a);
            if(f.Velocity.X*f.Velocity.X+f.Velocity.Z*f.Velocity.Z>.001f)
                for(float next=t+.25f;next<=end;next+=.25f)
                    if(Exposure(f.Origin+f.Velocity*next)>.45f)return next;
            return float.PositiveInfinity;
        }
    }
}
