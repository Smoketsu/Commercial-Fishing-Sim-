using System;

namespace Minnow.Longline
{
    public sealed partial class Set
    {
        // The existing Step byte is carried per hook. Only the host mutates it.
        public const int Free=0, Raised=1, Seated=2, Pierced=3, Shallow=4, Wrapped=5, PickedBait=6;
        public bool PhysicalRack;
        public int Repairs
        {
            get
            {
                int n=0;
                foreach(var h in Hooks)if(h.Step==Shallow||h.Step==Wrapped)n++;
                return n;
            }
        }
        public static bool RackAction(Act a) => a>=Act.Take&&a<=Act.Park || a>=Act.Pierce&&a<=Act.Untwist;
        public Act RackNext(int id,int i)
        {
            if(!CanWork(i))return Act.None;
            var c=Crew[id];var h=Hooks[i];
            if(c.Target!=0&&c.Target!=i+1||h.Claim!=0&&h.Claim!=id)return Act.None;
            if(h.Step==Wrapped)return !c.Portion?Act.Untwist:Act.None;
            if(h.Step==Shallow)return !c.Portion?Act.Reseat:Act.None;
            if(h.Claim==id)return h.Step switch
            {
                PickedBait=>Act.Lift, Raised=>Act.Pierce, Pierced=>Act.Seat, Seated=>Act.Park, _=>Act.None
            };
            if(h.Bait)return Act.None;
            return c.Portion?Act.Lift:Loose>0?Act.Take:Act.None;
        }

        bool RackWork(int id,Act a,int i)
        {
            var c=Crew[id];
            if(!CanWork(i)||!InReach(c.Pos,Slot(i))||Driver==id||Pilot==id)return false;
            var h=Hooks[i];
            bool owns=h.Claim==id&&c.Target==i+1;
            if(owns&&Tick-h.RackTick<8)return false;
            bool early=a==Act.Park&&owns&&h.Step==Pierced;
            bool crossed=a==Act.CrossLead&&owns&&h.Step==Seated;
            if(!early&&!crossed&&a!=RackNext(id,i))return false;
            switch(a)
            {
                case Act.Take:
                    Loose--;c.Portion=true;h.Claim=id;c.Target=i+1;h.Step=PickedBait;
                    break;
                case Act.Lift:
                    h.Claim=id;c.Target=i+1;h.Step=Raised;
                    break;
                case Act.Pierce:
                    h.Step=Pierced;
                    break;
                case Act.Seat:
                    h.Step=Seated;h.Bait=true;h.Stripped=false;c.Portion=false;Signal(Call.Seat);
                    break;
                case Act.Park:
                    if(early){h.Bait=true;h.Stripped=false;c.Portion=false;}
                    h.Step=early?Shallow:Free;h.Claim=c.Target=0;
                    Signal(early?Call.Slack:Call.Ready);
                    break;
                case Act.Reseat:
                    h.Bait=false;c.Portion=true;h.Claim=id;c.Target=i+1;h.Step=Pierced;
                    break;
                case Act.CrossLead:
                    h.Step=Wrapped;Signal(Call.Cross);
                    break;
                case Act.Untwist:
                    h.Step=owns?Seated:Free;Signal(Call.Clear);
                    break;
                default:return false;
            }
            h.RackTick=Tick;
            return true;
        }
    }
}
