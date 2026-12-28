using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum Switch : byte
    {
        Leave, Preview, Normal, Priority, PumpOn, PumpOff, TripReset, CutOff, CutOn, DriveOff, DriveOn,
        Haul, Brake, ArmDrive, Divert, HoldCut, Inspect, Resume, ClearJam, ArmLine, Stop
    }
    public struct SwitchRequest
    {
        public int Epoch, Sequence, Actor, Lease;
        public Switch Key;
        public int Station;
    }
    public struct BenchState
    {
        public Supply Power;
        public int Epoch, Tick, BoardLease, DrumLease, LineLease, LastTick, LastStation;
        public byte Engineer, Operator, Processor;
        public Switch Last;
        public ulong LastSender;
        public int CompletedAge, IceAge, Cut, Sort, Ice, CutBoxes, SortBoxes, IceBoxes, Age, FrozenAge, Bypass, Hopper, Turns;
        public bool Pump, Priority, Ready, Preview, Brake, Guard, Jam, StopDrive, StopLine, Held, Shed;
        public int Projected=>AuxBoard.Draw(Power.Demand|Circuit.Winch);
        public int CutLot=>CutBoxes+1;
        public int CutGrade=>Age>=24000?50:Age>=12000?80:100;
        public int Lease(int i)=>i==0?BoardLease:i==1?DrumLease:LineLease;
        public byte Seat(int i)=>i==0?Engineer:i==1?Operator:Processor;
        public string CutStatus=>StopLine?"STOP LATCHED":Jam?"JAM":(Power.Trips&Circuit.Cutter)!=0?"TRIPPED":
            (Power.Isolated&Circuit.Cutter)!=0?"ISOLATED":Shed?"PAUSED / PUMP":Held?"PAUSED":
            Power.Units(Circuit.Cutter)>0?"CUTTING":"WAITING";
    }

    // Unsaved simulated consumers. No commercial stock, XP, motion forces or settlement.
    public sealed class PowerTrial
    {
        public static readonly V Board=new V(2.14f,0,-2.7f), Drum=new V(-2.14f,0,-4.86f), Line=new V(-2.14f,0,-3.36f);
        public static V Point(int i)=>i==0?Board:i==1?Drum:Line;
        public const float Reach=1.19f;
        public BenchState View=>state;
        BenchState state;
        readonly AuxBoard board;
        readonly ulong[] owners=new ulong[3], senders=new ulong[6];
        readonly int[] last=new int[6];
        Circuit isolated, reset;
        bool haul;
        public PowerTrial(int epoch,int warningTicks=150)
        {
            board=new AuxBoard(warningTicks);
            state=new BenchState{Epoch=epoch,Brake=true,Hopper=8,FrozenAge=-1};
        }
        // stop: they want the emergency stop, which the shark harpoon in their hands does not prevent.
        static bool CanUse(Watch w,int slot,int station,bool stop=false)
        {
            var s=w.Crew[slot];
            return (stop?CrewRules.Available(s,w.Box.Owner,w.Line.User):w.EmptyHands(s)) && s.Patch==0 &&
                w.Fishing.Hold.Carrier!=s.Id && !w.Fishing.Busy(s.Id) &&
                V.DistanceSquared(s.Pos,Point(station))<=Reach*Reach;
        }
        void Touch(int i)
        {
            if(i==0)state.BoardLease++;
            else if(i==1)state.DrumLease++;
            else state.LineLease++;
        }
        void Owner(int i,ulong id,int slot)
        {
            owners[i]=id;
            if(i==0)state.Engineer=(byte)(slot+1);
            else if(i==1)state.Operator=(byte)(slot+1);
            else state.Processor=(byte)(slot+1);
            if(i==1 && id==0)Park();
            Touch(i);
        }
        void Park(){haul=false;state.Brake=true;}
        void ReleaseInvalid(Watch w)
        {
            for(int i=0;i<3;i++)
            {
                if(owners[i]==0)continue;
                int slot=state.Seat(i)-1;
                if(w.Crew[slot].Id!=owners[i] || !CanUse(w,slot,i))Owner(i,0,-1);
            }
        }
        public void Obstruct()
        {
            state.Jam=state.Held=true;state.Guard=false;Touch(2);
        }
        public bool Submit(Watch w,ulong sender,SwitchRequest r)
        {
            int i=r.Station,slot=w.Find(sender);
            if(sender==0 || slot<0 || r.Epoch!=state.Epoch || (uint)i>2 || w.Risk.End!=Loss.None ||
                w.Risk.Enabled==0 || w.Crew[slot].Revision!=r.Actor || !CanUse(w,slot,i,r.Key==Switch.Stop))return false;
            ReleaseInvalid(w);
            if(senders[slot]!=sender){senders[slot]=sender;last[slot]=0;}
            if(r.Sequence<=last[slot])return false;
            last[slot]=r.Sequence;
            // Any nearby free crew member may stop. An old stop is harmlessly conservative.
            if(r.Key==Switch.Stop)
            {
                Park();state.StopDrive=state.StopLine=state.Held=true;state.Guard=false;
                Touch(1);Touch(2);
            }
            else
            {
                if(r.Lease!=state.Lease(i) || owners[i]!=0 && owners[i]!=sender)return false;
                if(r.Key==Switch.Leave)
                {
                    if(owners[i]!=sender)return false;
                    Owner(i,0,-1);return true;
                }
                if(!Act(i,r.Key))return false;
                for(int j=0;j<3;j++)if(j!=i && owners[j]==sender)Owner(j,0,-1);
                Owner(i,sender,slot);
            }
            state.LastSender=sender;state.Last=r.Key;state.LastStation=i;state.LastTick=state.Tick+1;return true;
        }
        bool Act(int station,Switch key)
        {
            if(station==0)
            {
                switch(key)
                {
                    case Switch.Preview:state.Preview=true;break;
                    case Switch.Priority:state.Priority=true;break;
                    case Switch.Normal:state.Priority=false;break;
                    case Switch.PumpOn:state.Pump=true;break;
                    case Switch.PumpOff:state.Pump=false;break;
                    case Switch.CutOff:isolated|=Circuit.Cutter;state.Held=true;state.Guard=false;Touch(2);break;
                    case Switch.CutOn:isolated&=~Circuit.Cutter;break;
                    case Switch.DriveOff:isolated|=Circuit.Winch;Park();Touch(1);break;
                    case Switch.DriveOn:isolated&=~Circuit.Winch;break;
                    case Switch.TripReset:
                        if(state.Power.Trips==0 || (state.Power.Trips&isolated)!=0 ||
                            AuxBoard.Draw(state.Power.Demand|state.Power.Trips)>6)return false;
                        reset=state.Power.Trips;break;
                    default:return false;
                }
            }
            else if(station==1)
            {
                switch(key)
                {
                    case Switch.Brake:Park();break;
                    case Switch.ArmDrive:if(!state.StopDrive)return false;state.StopDrive=false;break;
                    case Switch.Haul:
                        if(state.StopDrive || (isolated&Circuit.Winch)!=0 || !state.Brake)return false;
                        haul=true;break;
                    default:return false;
                }
            }
            else
            {
                switch(key)
                {
                    case Switch.Divert:if(state.Hopper<4)return false;state.Bypass+=4;state.Hopper-=4;break;
                    case Switch.HoldCut:state.Held=true;state.Guard=false;break;
                    case Switch.ArmLine:if(!state.StopLine)return false;state.StopLine=false;break;
                    case Switch.ClearJam:if(!state.Jam || !state.Held || state.Power.Units(Circuit.Cutter)>0)return false;
                        state.Jam=false;break;
                    case Switch.Inspect:if(state.Jam || !state.Held || state.StopLine)return false;state.Guard=true;break;
                    case Switch.Resume:
                        if(!state.Held || state.Jam || state.StopLine || !state.Guard ||
                            ((isolated|state.Power.Trips)&Circuit.Cutter)!=0 || state.Power.Requested-(state.Pump?0:state.Power.Units(Circuit.Pump))>4)return false;
                        state.Held=state.Guard=state.Shed=false;break;
                    default:return false;
                }
            }
            return true;
        }
        // Call immediately before the single owning Watch.Tick. The mock line
        // runs independent, back-to-back fixtures so the same draw can persist.
        public void Step(Watch w)
        {
            if(w.Risk.End!=Loss.None || w.Risk.Enabled==0)return;
            ReleaseInvalid(w);
            var previous=state.Power;
            Circuit requests=state.StopLine?0:Circuit.Sorter|Circuit.Icer;
            if(!state.Held)requests|=Circuit.Cutter;
            if(haul)requests|=Circuit.Winch;
            if(state.Pump)requests|=Circuit.Pump;
            var p=state.Power=board.Resolve(requests,state.Priority,isolated,reset);
            reset=0;
            if(((p.Paused|p.Trips)&Circuit.Cutter)!=0 && !state.Held)
            {
                state.Shed=p.Paused!=0;state.Held=true;state.Guard=false;Touch(2);
            }
            // Never store a denied lever command for an automatic start later.
            if((haul || previous.Units(Circuit.Winch)>0) && p.Units(Circuit.Winch)==0){Park();Touch(1);}
            state.Brake=p.Units(Circuit.Winch)==0;
            state.Ready=state.Preview && !state.StopDrive && (isolated&Circuit.Winch)==0 && state.Projected<=6;
            if(!state.Brake)state.Turns++;
            w.Risk.Water.Pump=(byte)(p.Units(Circuit.Pump)>0?1:0);
            state.Tick++;state.Age++;state.IceAge++;
            if(p.Units(Circuit.Cutter)>0 && ++state.Cut==400)
            {
                state.Cut=0;state.CutBoxes++;state.CompletedAge=state.Age;state.Age=0;
            }
            if(p.Units(Circuit.Sorter)>0 && ++state.Sort==200){state.Sort=0;state.SortBoxes++;}
            if(p.Units(Circuit.Icer)>0 && ++state.Ice==300){state.Ice=0;state.IceBoxes++;state.FrozenAge=state.IceAge;state.IceAge=0;}
        }
    }
}

namespace Minnow
{
    public sealed partial class Watch
    {
        // Called only by the host's unsaved practice shortcut. Use the stock
        // engine and talent path for all heat after the initial condition.
        public void PracticeIntake()
        {
            heat=68;Readings.Heat=68;Readings.Red=Readings.Blocked=Readings.Clear=0;
        }
    }
}
