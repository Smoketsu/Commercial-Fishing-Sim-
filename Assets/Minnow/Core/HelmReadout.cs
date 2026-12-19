using System;
using V=System.Numerics.Vector3;
using static System.MathF;

namespace Minnow
{
    // Local instrument damping only. No ownership, physics or replication here.
    public struct HelmReadout
    {
        public const float SpeedScale=20, TachScale=3000;
        public float Knots, NeedleKnots, Rpm, Heading, Throttle, Rudder, Limit;
        public bool Safe, Inside;
        public Instruments Engine;
        public Bilge Water;
        public int Motion;
        public int Degrees=>(int)Round(Heading)%360;
        public float Remaining=>Max(0,Bilge.Grace-Water.Critical)*Motor.Dt;
        public float SpeedAngle=>Sweep(NeedleKnots/SpeedScale);
        public float TachAngle=>Sweep(Rpm/TachScale);
        static float Sweep(float fraction)=>252*Math.Clamp(fraction,0,1)-126;
        static float Wrap(float a)=>(a%360+360)%360;
        int epoch;
        bool initialized;
        // Only the overlay depends on camera choice. The bridge panel stays live.
        public static bool Visible(ulong me,ulong pilot,Mode mode,PortView screen,bool connected,bool exterior)=>
            exterior && connected && screen==PortView.Sailing && me!=0 && me==pilot && mode==Mode.Helm;

        public void Sample(Frame pose,float throttle,float rudder,Instruments panel,Bilge water,
            int rank,int vesselEpoch,float dt)
        {
            bool snap=!initialized || epoch!=vesselEpoch;
            initialized=true;
            epoch=vesselEpoch;
            float gain=snap ? 1:1-Exp(-Max(0,dt)*12);
            Heading=Wrap(Heading+gain*(Wrap(pose.Heading-Heading+180)-180));
            Knots=Harbor.Speed(pose);
            NeedleKnots+=gain*(Knots-NeedleKnots);
            Throttle=Math.Clamp(throttle,-.55f,1);
            Rudder=Math.Clamp(rudder,-1,1);
            // Indication only. Running diesel idle to rated command, no shaft sensor.
            float target=700+2100*Abs(Throttle);
            Rpm+=(snap ? 1:1-Exp(-Max(0,dt)*5))*(target-Rpm);
            V bow=Fishery.Flat(pose.Direction(V.UnitZ));
            float along=V.Dot(bow,pose.Velocity)*Harbor.MetresToKnots/Max(.001f,bow.Length());
            if(snap || Motion*along<.06f) Motion=0;
            if(Abs(along)>.14f) Motion=Sign(along);
            Engine=panel;
            Water=water;
            Limit=Harbor.DockLimit(rank);
            Inside=Harbor.Inside(pose);
            Safe=Harbor.Safe(pose,rank);
        }
    }
}
