using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum Approach : byte { Direct, DoubleTap, Circle }

    // Replicate only the displacement and feeding pressure of a school. Members
    // are visual samples of that state. They have no identities or network objects.
    public struct Shoal
    {
        public short EastMm,NorthMm;
        public byte Alarm,Loss;
        // Protocol 17 reserves 201..251 for moving surface returns and 255 for an idle slot.
        public bool Moving=>Alarm>200;
        public float Alert=>Moving?(Alarm==255?1:(Alarm-201)/50f):Alarm/200f;
        public float Density=>Moving?1-Loss/255f:1-Loss/510f;
        public V Offset=>new V(EastMm*.001f,0,NorthMm*.001f);
        public float Radius(int index)=>(index==2 ? 11:7)*(.6f+.4f*Density-.2f*Alert);
        public int Count(int index)=>(int)Round(FeedingMotion.Members*Density);
        public void Disturb(bool caught)
        {
            if(caught) Loss=(byte)Min(255,Loss+70);
            else Alarm=(byte)Max((int)Alarm,130);
        }
        public void Step(int index,int clock,V boat,float noise)
        {
            if(Alarm>0) Alarm--;
            if(Loss>0 && clock%12==0) Loss--;
            V offset=Offset;
            V away=Fishery.Flat(Fishery.School(index,clock)+offset-boat);
            float range=away.Length();
            float threat=noise*Math.Clamp((23-range)/12,0,1);
            if(threat>.08f)
            {
                Alarm=(byte)Max((int)Alarm,(int)Round(200*threat));
                offset+=(range>.01f ? away/range:index==0 ? -V.UnitX:V.UnitX)*(.036f*threat);
                if(offset.LengthSquared()>36) offset=V.Normalize(offset)*6;
            }
            else
            {
                float length=offset.Length();
                offset=length>.009f ? offset*(1-.009f/length):V.Zero;
            }
            EastMm=(short)Round(offset.X*1000);
            NorthMm=(short)Round(offset.Z*1000);
        }
    }

    public partial struct Fishery
    {
        public const float Quiet=.36f; // Engine order that fish do not hear, 0 to 1. The rod prompt warns above it.
        public int SchoolCount=>Port.Moving ? (Port.Alarm==255?0:Starboard.Alarm==255?1:Outer.Alarm==255?2:3) : Hold.FirstLanding>0 ? 3:2;
        public Shoal Group(int i)=>i==0 ? Port:i==1 ? Starboard:Outer;
        public V Centre(int i)=>Port.Moving ? Group(i).Offset*100 : School(i,Hold.Clock)+Group(i).Offset;
        public void MoveSchools(Frame frame,float throttle)
        {
            float noise=Math.Clamp((Abs(throttle)-Quiet)/(1-Quiet),0,1);
            Port.Step(0,Hold.Clock,frame.Origin,noise);
            Starboard.Step(1,Hold.Clock,frame.Origin,noise);
            if(SchoolCount==3) Outer.Step(2,Hold.Clock,frame.Origin,noise);
        }
        public void Disturb(int index,bool caught)
        {
            if(index==0) Port.Disturb(caught);
            if(index==1) Starboard.Disturb(caught);
            if(index==2) Outer.Disturb(caught);
        }
        public int FeedingAt(V point)
        {
            for(int i=0;i<SchoolCount;i++)
            {
                float range=Group(i).Radius(i);
                if(V.DistanceSquared(Flat(point),Centre(i))<range*range) return i;
            }
            return -1;
        }

        // Timing is chosen once on the host. Neither a new owner nor a different
        // player's first landing may shorten a bite that has already started.
        public void PlanCast(ref Rod rod,int rail)
        {
            int school=FeedingAt(rod.Point);
            rod.Source=school;
            rod.Forgiving=Hold.FirstLanding==0;
            rod.Wary=school>=0 && (Group(school).Alert>.15f || Group(school).Loss>=128);
            uint seed=unchecked((uint)(TripSeed+Hold.Clock*73+rail*37+rod.Revision*101+rod.Bait*61));
            seed^=seed>>7;
            rod.Style=rod.Wary ? Approach.Circle:(Approach)(seed%3);
            rod.Timer=(ushort)rod.WaitTicks(rail);
        }
    }
}
