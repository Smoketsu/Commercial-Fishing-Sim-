using System;
namespace Minnow.Longline
{
    // Each seat reads its own public snapshot.
    public sealed class SettingDrill
    {
        public readonly BaitDrill Rack=new BaitDrill();
        public bool Cross, Relieved, SawPilot, Complete, Follow;
        public float Forward;
        int next,finish;
        public bool Passed(Set s)=>Complete&&s.Stage==Stage.Soak&&s.Settled&&s.Released==12&&
            s.Crossed==0&&s.Drive==Drive.Brake&&s.Loose==0&&Cross&&Relieved&&SawPilot;
        public Act Read(Set s,int id,float speed)
        {
            Forward=0;
            if(!Rack.Complete)return Rack.Read(s,id);
            if(Complete)return Act.None;
            if(s.Pilot==2)SawPilot=true;
            if(s.Crossed>0)Cross=true;
            if(s.Lifted)Relieved=true;
            Follow=id==1&&((s.Released>=2&&s.Released<=4)||s.Phase==EndPhase.Complete);
            if(s.Settled&&s.Crew[1].Online&&s.Crew[2].Online)
            {
                if(finish==0)finish=s.Tick+100;
                if(s.Tick>=finish)Complete=true;
                return Act.None;
            }
            bool canSend=s.Tick>=next;
            Act Request(Act a){next=s.Tick+29;return a;}
            if(id==2)
            {
                if(s.Pilot!=2)
                {
                    if(!Set.InReach(s.Crew[2].Pos,Set.Wheel))Forward=1;
                    else if(canSend)return Request(Act.Helm);
                }
                else
                {
                    // Let the drum overrun once, then track the working feed.
                    float target=Relieved&&s.Crossed==0&&s.Phase==EndPhase.Paying&&
                        s.Released<12&&s.Driver==1?1.84f:0;
                    Forward=Math.Clamp((target-speed)*2,-1,1);
                }
                return Act.None;
            }
            if(!canSend||s.Pilot!=2)return Act.None;
            if(s.Crossed>0)return Request(s.Lifted?Act.Clear:Act.LiftLead);
            switch(s.Phase)
            {
                case EndPhase.Stowed:return Request(Act.ArmA);
                case EndPhase.HeldA:
                case EndPhase.HeldB:
                    if(s.Tick-s.PhaseTick>=42)return Request(s.Phase==EndPhase.HeldA?Act.ReleaseA:Act.ReleaseB);
                    break;
                case EndPhase.FloatA:if(s.Tick-s.PhaseTick>=20)return Request(Act.Weight);break;
                case EndPhase.Paying:
                    if(s.Driver!=0)break;
                    if(s.Released<12)return Request(Act.Run);
                    if(Math.Abs(speed)<.2f)return Request(Act.Weight);
                    break;
                case EndPhase.TailDown:if(s.Tick-s.PhaseTick>=34)return Request(Act.ArmB);break;
            }
            return Act.None;
        }
    }
}
