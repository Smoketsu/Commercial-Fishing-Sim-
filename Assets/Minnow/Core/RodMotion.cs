using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Cosmetic rig, in metres and radians. Local +Z runs from the grip towards the tip.
    // The timeline comes from a rail, never from the player who happens to hold it.
    public readonly struct RodMotion
    {
        public const int Sections=10;
        public const float Section=.174f, Fore=.306f, TailJoint=.239f, FinJoint=.34f;
        public static readonly V Axle=new V(-.043f,-.082f,.055f);
        public static readonly V Handle=new V(-.082f,.05f,0);
        public static readonly V Drum=new V(0,-.087f,.12f);
        public static float Guide(int n)=>.010f+.033f*Pow(1-n/(float)Sections,2);
        public static V Eye(int n)=>new V(0,-Guide(n+1),Section);
        public readonly V Grip,Left;
        public readonly Q Aim,Crank,Rotor,Rear,Fin;
        public readonly float Bend,Flight,Roll,Pitch,Whip,Surface,SideLoad,Tug;
        public static float Ramp(float t)
        {
            t=Math.Clamp(t,0,1);
            return t*t*(3-2*t);
        }
        public static float Age(Rod r,int rail)=>Motor.Dt*(r.Phase switch
        {
            RodPhase.Waiting=>r.WaitTicks(rail)-r.Timer,
            RodPhase.Dip=>Math.Max(0,r.BiteTicks-r.Timer),
            _=>r.Timer
        });
        public const float Impact=.94f;
        // How much of the way a pull takes the rod, the hands and the view to the fish, 0 to 1. All the way from half strength.
        public static float Give(float tug)=>Math.Min(1,2*tug);
        // tug: how hard the fish pulls right now, 0 to 1, see RailPlayback.Tug. It takes the tip toward the water and the hands after it.
        public RodMotion(RodPhase phase,float age,float time,float load,float turns,bool surge=false,float pullSide=0,float slack=0,float height=0,bool warning=false,float tug=0)
        {
            bool cast=phase==RodPhase.Waiting, fight=phase==RodPhase.Fighting;
            bool hanging=phase==RodPhase.Alongside, bite=phase==RodPhase.Dip;
            float back=cast ? Ramp(age/.24f)-Ramp((age-.24f)/.16f):0;
            float release=cast ? Ramp((age-.26f)/.15f)-Ramp((age-.41f)/.31f):0;
            Flight=cast ? Ramp((age-.34f)/(Impact-.34f)):1;
            float strike=fight ? Ramp(age/.13f)-Ramp((age-.14f)/.4f):0;
            float lift=hanging ? Ramp(age/.48f):0;
            float dip=bite ? Ramp(age/.06f)*(1-.65f*Ramp((age-.10f)/.28f)):0;
            float pump=fight ? height*Ramp(age/.32f):0;
            float reel=turns*PI*2;
            float pull=fight ? Ramp(age/.18f):hanging ? 1-lift:0;
            float shake=Sin(23*time)+.4f*Sin(41*time);
            float taut=1-Ramp(slack/.45f);
            if(!fight) tug=0;
            Tug=tug;
            SideLoad=pullSide*taut*(1-.6f*Give(tug)); // A pull has already turned the rod to the fish, see FightFraming.Rig, so less sideways bend is left.
            pull*=taut;


            float effort=load*pull;
            Pitch=14+.9f*Sin(2.3f*time)+54*back-10*release+24*strike+12*pump+
                4*pull+7*effort+22*lift-9*dip-13*tug+(phase==RodPhase.Broken ? 13*Exp(-age*6)*Sin(19*age):0);
            Roll=-9+4*back+2*Sin(reel)+5*effort-11*SideLoad;
            Aim=Q.CreateFromYawPitchRoll(( -17+11*back-4*pump+10*SideLoad)*PI/180,-Pitch*PI/180,Roll*PI/180);
            Grip=new V(.157f+.035f*back+.009f*Sin(reel),-.166f+.087f*back+.026f*strike+
                .014f*pump+.005f*Sin(time*2.3f),.401f-.087f*back+.045f*release-.025f*pump+.065f*Give(tug));
            Crank=Q.CreateFromAxisAngle(V.UnitX,reel);
            Rotor=Q.CreateFromAxisAngle(V.UnitZ,-reel*4);
            Left=Axle+V.Transform(Handle,Crank);
            // Whip reverses on release. Under load the last third takes most of the bend.
            Bend=(5+39*dip+28*pull+55*effort+17*lift+11*strike+
                (surge ? 9:warning ? 5:0)*taut+shake*(pull*3+lift*4)-24*back+26*release)*PI/180;
            // Keep tail phase continuous across changes of pace.
            float beat=19*time;
            if(fight) beat+=.5f*Sin(6*age)*load;
            Whip=Sin(beat);
            Rear=Q.CreateFromAxisAngle(V.UnitY,Whip*.42f);
            Fin=Q.CreateFromAxisAngle(V.UnitY,Sin(beat-1.1f)*.66f);
            Surface=Sin(time*8.3f);
        }

        public Q Joint(int n)
        {
            float a=n/(float)Sections,b=(n+1f)/Sections;
            return Q.CreateFromYawPitchRoll(SideLoad*.62f*(b*b-a*a),Bend*(b*b-a*a),0);
        }
        public V Tip()
        {
            V p=V.UnitZ*Fore;
            Q rotation=Q.Identity;
            for(int i=0;i<Sections;i++)
            {
                rotation*=Joint(i);
                p+=V.Transform(i==Sections-1 ? Eye(i):V.UnitZ*Section,rotation);
            }
            return p;
        }
    }
}
