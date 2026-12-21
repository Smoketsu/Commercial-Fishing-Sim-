using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow.Longline
{
    // A private host review of the last metres of a short set. The study starts
    // after release. Decision times are staged, the actual gear and claims run at 50 Hz.
    public sealed class BottomWatch
    {
        public const float Depth=9;
        public const int HaulTick=1100;
        public readonly Set Gear=new Set(1,1607,12,true);
        readonly SoundSea water=new SoundSea();
        public bool Auto=true;
        public int AtRail,RunTicks;
        float z;
        public static int Decision(int id)=>id==1?184:id==2?433:id==6?762:50;
        public BottomWatch()
        {
            Seed(Gear);
        }
        internal static void Seed(Set s)
        {
            s.Join(1);s.Observation=true;s.Bottom=_=>Depth;s.Flow=new V(.133f,0,.026f);
            s.Owner=1;s.Stage=Stage.Soak;s.Released=6;s.Material=6*Set.Spacing;
            s.Loose=6;s.A=V.Zero;s.B=new V(0,0,36);
            for(int i=0;i<6;i++)
            {
                var h=s.Hooks[i];h.Place=Place.Sea;h.Bait=true;
                h.P=new V(.04f*Sin(i*3),-Depth+4.33f+.18f*Cos(i*1.5f),5.76f*i);
                h.Velocity=new V(.14f,-.43f,.04f);
            }
        }
        public bool Send(Act a)
        {
            var s=Gear;
            return s.Send(1,s.Epoch,s.Revision,s.Crew[1].Lease,s.Crew[1].Seq+1,a);
        }
        void Require(Act a){if(!Send(a))throw new InvalidOperationException($"Bottom review {Gear.Tick} {Gear.Stage} {a}");}
        public void Step()
        {
            var s=Gear;float t=s.Tick*Set.Dt;water.Time=t;
            if(s.Tick==HaulTick){Require(Act.PickA);Require(Act.Thread);}
            if(s.Stage==Stage.Haul&&s.Drive==Drive.Brake&&Auto)Require(Act.Slow);
            if(s.Stage==Stage.Rail||s.Stage==Stage.Supported)
            {
                if(++AtRail>=18)
                {
                    if(s.Current.Reserved)Require(Act.Support);
                    else
                    {
                        Require(Act.Unhook);AtRail=RunTicks=0;
                        if(s.At(Cargo.Tray)!=null)
                        {
                            Require(Act.LiftTray);s.Crew[1].Pos=Set.Table;
                            Require(Act.Lay);Require(Act.Ice);s.Crew[1].Pos=new V(-.87f,0,4.8f);
                        }
                    }
                }
            }
            if(s.Stage==Stage.Tail)Require(Act.Stow);
            if(s.Stage==Stage.Haul&&s.Drive>=Drive.Slow)RunTicks++;
            if(s.Stage==Stage.Haul&&Auto&&s.Drive==Drive.Slow&&
                RunTicks>(s.Current.Reserved?220:38))Require(Act.Run);
            float speed=s.Stage==Stage.Haul?Math.Clamp(5.76f*s.Next-z,0,1.09f):0;
            z+=speed*Set.Dt;
            var guide=new V(-.43f,2.28f+.09f*Sin(t*1.7f),z);
            V origin=guide-Set.Guide;
            s.Step(new Frame(origin,Q.Identity,new V(0,.153f*Cos(t*1.7f),speed),default,origin),water,s.RequiredUnits);
        }
        public struct Pose
        {
            public V Mouth;
            public float Yaw,Pitch,Bank,Beat,Phase,Jaw,Length;
            public bool Visible,Flat;
            public float Joint(int i)
            {
                if(i<8)return Gangion.Bend(Flat,i,Phase,Beat);
                if(i==8)return Jaw*19;
                if(i<=10)return (i==9?-1:1)*(1+Sin(Phase*.46f))*2.6f;
                if(i<=12)return (i==11?-1:Flat?.08f:1)*(5+4*Cos(Phase*.46f))*Beat;
                return 4+3*Sin(Phase);
            }
        }
        public static Pose See(Hook h)
        {
            var b=h.Branch;float age=(h.Soak-Decision(h.Id))*Set.Dt;
            bool flat=h.Id==6;
            var pose=new Pose{Flat=flat,Length=flat?1.23f:h.Id==1?.56f:.76f,
                Mouth=b.Eye,Visible=h.Place==Place.Sea&&h.Soak>0&&(h.Id==1||h.Id==2||flat)};
            if(!pose.Visible)return pose;
            if(h.Reserved)
            {
                pose.Yaw=b.Yaw;pose.Pitch=b.Pitch;pose.Bank=b.Bank;
                pose.Beat=b.Effort;pose.Phase=b.Phase;pose.Jaw=b.Open;
                return pose;
            }
            float approach=flat?5.65f:h.Id==1?3.35f:4.92f;
            pose.Visible=age>=-approach&&age<2.9f;
            float v=Gangion.Smooth(-age/approach);
            float shy=.155f*Gangion.Smooth(-age/.34f);
            float lunge=Gangion.Smooth((age+.64f)/.55f);
            float depart=Gangion.Smooth(age/2.1f);
            float x=(flat?1.18f:1.44f)*v+shy;
            float y=flat?.048f+.119f*Sin(PI*v):.125f+.21f*v;
            float drift=(flat?.37f:.28f)*Sin(v*PI*1.43f);
            pose.Mouth+=new V(x,y*(1-lunge),drift);
            pose.Phase=b.Phase+age*(flat?3.3f:7.85f);
            pose.Pitch=(flat?.027f:.098f)+(flat?.062f:.17f)*lunge;
            pose.Yaw=.27f*Sin(PI*v);
            pose.Beat=(flat?.31f:.56f)+.17f*Sin(age*3)+lunge*.7f;
            pose.Jaw=Gangion.Smooth((age+.36f)/.22f)*(1-Gangion.Smooth((age+.09f)/.17f));
            if(h.Stripped)
            {
                pose.Mouth+=new V(-1.91f*depart,.42f*Gangion.Smooth(age/.74f),.78f*depart);
                pose.Pitch=.27f-.45f*Gangion.Smooth(age/.49f);
                pose.Yaw=.42f*Gangion.Smooth(age/.65f);pose.Beat=1.26f;
            }
            return pose;
        }
    }
}
