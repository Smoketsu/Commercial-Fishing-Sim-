using System;
using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Pose samples in metres, relative to the school or the float's water contact.
    public readonly struct Swimmer
    {
        public readonly V Mouth;
        public readonly Q Body,Rear,Fin;
        public Swimmer(V mouth,V heading,float beat,float bank)
        {
            Mouth=mouth;
            float level=Sqrt(heading.X*heading.X+heading.Z*heading.Z);
            Body=Q.CreateFromYawPitchRoll(Atan2(heading.X,heading.Z),-Atan2(heading.Y,level),bank);
            Rear=Q.CreateFromAxisAngle(V.UnitY,.3f*Sin(beat));
            Fin=Q.CreateFromAxisAngle(V.UnitY,.52f*Sin(beat-1.1f));
        }
    }

    public static class FeedingMotion
    {
        public const int Members=24,Leaders=3; // Fish drawn in a full school, and how many of them feed at the top.
        const float Cycle=4.8f;
        static float Beat(float time,int index,int member)
        {
            float u=time+index*.83f-member*1.6f;
            return u-Cycle*Floor(u/Cycle);
        }
        static V Track(float t,int index,int j,Shoal group)
        {
            float scale=index==2 ? 1.48f:1;
            float a=.72f*t+index*1.71f-j*.37f+.19f*Sin(1.73f*t+j);
            float radius=(1.42f+.45f*Cos(j*4.1f)+.22f*Cos(1.7f*t+j))*scale*(1+.35f*(j/8)); // Every eight fish make a wider ring.
            float h=-.81f-.24f*Sin(a*3+j*1.2f)-.085f*(j%5);
            if(j<Leaders)
            {
                float d=Abs(Beat(t,index,j)-.85f);
                h+=(.21f-h)*(1-RodMotion.Ramp(d/.66f))*group.Density;
            }
            // The front of an alarmed school dives and fans out, breaking up the boil.
            float scatter=group.Alert;
            return new V(radius*Sin(a)+scatter*Sin(j*2.1f),h-1.15f*scatter,
                .74f*radius*Cos(a)+.48f*Sin(j*2.34f)+scatter*Cos(j*2.1f));
        }
        public static Swimmer Member(float t,int index,int j,Shoal group)
        {
            var mouth=Track(t,index,j,group);
            var tangent=Track(t+.02f,index,j,group)-Track(t-.02f,index,j,group);
            return new Swimmer(mouth,tangent,14*t+j*2.8f,.32f*Sin(t*2+j));
        }
        public static Disturbance Boil(float t,int index,int j,Shoal group)
        {
            float age=Beat(t,index,j)-.73f;
            if(age<0 || age>1.26f) return default;
            var at=Track(t-age,index,j,group);
            float strength=RodMotion.Ramp((at.Y+.18f)/.27f);
            return new Disturbance(Fishery.Flat(at),age,1.14f*strength);
        }
        public static V Bird(float t,int index,int j,Shoal group)
        {
            float a=2*PI*(t/Cycle-j/3f)+index;
            var orbit=new V(3.4f*Sin(a),2.85f+.56f*Cos(2*a+j),3.15f*Cos(a));
            float d=Beat(t,index,j)-1;
            var target=Fishery.Flat(Track(t-d,index,j,group))+new V(d*2,.42f,-d);
            return V.Lerp(orbit,target,(1-RodMotion.Ramp(Abs(d)/.95f))*(1-group.Alert)*group.Density);
        }
        public static Q Facing(V direction,float bank)
        {
            float flat=Sqrt(direction.X*direction.X+direction.Z*direction.Z);
            return Q.CreateFromYawPitchRoll(Atan2(direction.X,direction.Z),-Atan2(direction.Y,flat),bank);
        }
    }

    public readonly struct BaitMotion
    {
        public readonly V Float,Hook;
        public readonly float Tap,Lean;
        public readonly bool Visitor;
        public readonly Swimmer Fish;
        static float Pulse(float u)=>1-RodMotion.Ramp(Abs(u)/.097f);
        public BaitMotion(Rod rod,int rail,float age,float time,V towardsSchool)
        {
            bool dip=rod.Phase==RodPhase.Dip;
            float wait=rod.WaitTicks(rail)*Motor.Dt;
            float progress=dip ? 1:Math.Clamp((age-RodMotion.Impact)/(wait-RodMotion.Impact),0,1);
            Visitor=rod.Source>=0 && (dip || rod.Phase==RodPhase.Waiting && age>=RodMotion.Impact);
            Tap=Visitor && !dip && rod.Style==Approach.DoubleTap ?
                Pulse(progress-.51f)+Pulse(progress-.76f):0;
            float taken=dip ? RodMotion.Ramp(age/.12f):0;
            Lean=Sin(time*4)*.07f+Tap*.37f+taken*.55f;
            Float=new V(0,.055f-.044f*Tap-.2f*taken+.009f*Sin(5*time),0);
            float sway=(1-taken)*.043f*Sin(time*3+rail);
            Hook=Float+new V(sway,-rod.LeaderLength,.018f*(1-taken)*Cos(4*time));
            V direction=Fishery.Flat(towardsSchool);
            if(direction.LengthSquared()<.04f) direction=rail<3 ? -V.UnitX:V.UnitX;
            direction=V.Normalize(direction);
            float angle=rod.Style==Approach.Circle ? 3.85f*(1-progress):.38f*Sin(5*progress);
            V radial=V.Transform(direction,Q.CreateFromAxisAngle(V.UnitY,angle));
            float remaining=1-RodMotion.Ramp(progress);
            if(rod.Style==Approach.DoubleTap)
            {
                // Approach, touch and back off twice before committing.
                remaining=(1-RodMotion.Ramp(progress/.53f))*.86f+
                    .14f*(1-RodMotion.Ramp((progress-.76f)/.24f));
                remaining*=1-Tap;
            }
            if(rod.Style==Approach.Circle) remaining=1-RodMotion.Ramp((progress-.22f)/.78f);
            float reach=rod.Bait==0 ? 2.22f:1.56f;
            V mouth=Hook+(radial*reach-V.UnitY*.63f)*remaining;
            var heading=-radial+V.UnitY*(.24f-.44f*taken);
            if(rod.Style==Approach.Circle)
                heading-=V.Cross(V.UnitY,radial)*Min(1,remaining*3)*1.45f;
            Fish=new Swimmer(mouth,heading,time*17+rail,.18f*Sin(time*3)+Tap*.31f);
        }
    }
}
