using System;

namespace Minnow
{
    [Flags] public enum Circuit : byte { None=0, Winch=1, Sorter=2, Cutter=4, Icer=8, Pump=16, All=31 }
    public enum SupplyStop : byte { Idle, Running, Waiting, PumpPriority, Tripped, Isolated }

    public struct Supply
    {
        public Circuit Demand, Granted, Trips, Paused, Isolated, NextTrip;
        public int Revision, Warning;
        public bool Priority;
        public int Used=>AuxBoard.Draw(Granted);
        public int Requested=>AuxBoard.Draw(Demand);
        public int Units(Circuit c)=>AuxBoard.Draw(Granted & c);
        public SupplyStop Reason(Circuit c)=>
            (Trips&c)!=0 ? SupplyStop.Tripped : (Isolated&c)!=0 ? SupplyStop.Isolated :
            (Paused&c)!=0 ? SupplyStop.PumpPriority : (Granted&c)!=0 ? SupplyStop.Running :
            (Demand&c)!=0 ? SupplyStop.Waiting : SupplyStop.Idle;
    }

    // Only the host owns these latches. Consumers always submit desired state.
    public sealed class AuxBoard
    {
        public const int Capacity=6;
        readonly int grace;
        public Supply State {get;private set;}
        public AuxBoard(int warningTicks=150) {grace=Math.Max(1,warningTicks);}
        public static int Draw(Circuit mask)=>
            ((mask&Circuit.Winch)!=0?2:0)+((mask&Circuit.Sorter)!=0?1:0)+
            ((mask&Circuit.Cutter)!=0?2:0)+((mask&Circuit.Icer)!=0?1:0)+((mask&Circuit.Pump)!=0?2:0);
        static Circuit Shed(Circuit load)
        {
            if((load&Circuit.Cutter)!=0)return Circuit.Cutter;
            if((load&Circuit.Sorter)!=0)return Circuit.Sorter;
            if((load&Circuit.Icer)!=0)return Circuit.Icer;
            return Circuit.None;
        }
        public Supply Resolve(Circuit request,bool priority,Circuit isolate=0,Circuit reset=0)
        {
            var old=State;
            var s=old;
            s.Isolated=isolate&Circuit.All;
            s.Priority=priority;
            var live=request&Circuit.All&~(s.Trips|s.Isolated);
            // Reset is a cold operation. It cannot assert demand for a consumer.
            var eligible=reset&s.Trips&~(request|isolate);
            if(Draw(live|eligible)<=Capacity)s.Trips&=~eligible;
            s.Paused=0;
            if(priority && (live&Circuit.Pump)!=0 && Draw(live)>Capacity)
            {
                s.Paused=live&Circuit.Cutter;
                live&=~s.Paused;
            }
            s.Warning=Draw(live)>Capacity ? old.Warning+1:0;
            if(s.Warning>=grace)
            {
                while(Draw(live)>Capacity)
                {
                    var drop=Shed(live);
                    s.Trips|=drop;
                    live&=~drop;
                }
                s.Warning=0;
            }
            s.Demand=live;
            s.NextTrip=s.Warning>0 ? Shed(live):0;
            // Preserve existing grants during the grace window. Stable order for ties.
            s.Granted=old.Granted&live;
            for(int bit=16;bit!=0;bit>>=1)
            {
                var candidate=s.Granted|(live&(Circuit)bit);
                if(Draw(candidate)<=Capacity)s.Granted=candidate;
            }
            if(old.Granted!=s.Granted || old.Demand!=live || old.Priority!=priority ||
                old.Isolated!=s.Isolated || old.Trips!=s.Trips || old.Paused!=s.Paused)s.Revision++;
            State=s;
            return s;
        }
    }
}
