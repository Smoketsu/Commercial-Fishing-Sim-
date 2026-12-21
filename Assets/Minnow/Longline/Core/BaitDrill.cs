namespace Minnow.Longline
{
    // One instance per client. Decisions use the same replaceable public view as a player.
    public sealed class BaitDrill
    {
        public int Slot, SharedTicks;
        public bool Complete, SawLoose, SawWrap;
        int last, next=55, observed;
        public bool Balanced(Set s) => s.Stage==Stage.Rack && s.Baited==12 && s.Loose==0 &&
            s.HeldBait==0 && s.Repairs==0;
        public bool Passed(Set s) => Balanced(s) && observed==4095 && SharedTicks>=50 &&
            SawLoose && SawWrap && s.Crew[1].Online && s.Crew[2].Online &&
            s.Crew[1].Target==0 && s.Crew[2].Target==0;

        public Act Read(Set s,int seat)
        {
            if(s.Tick<=last||Complete)return Act.None;
            int elapsed=s.Tick-last;last=s.Tick;
            if(s.Crew[1].Target!=0&&s.Crew[2].Target!=0)
                SharedTicks+=System.Math.Min(elapsed,8);
            for(int i=0;i<12;i++)
            {
                var h=s.Hooks[i];
                if(h.Claim!=0&&h.Claim!=(i<6?1:2))throw new System.InvalidOperationException("Wrong rack owner");
                if(h.Claim!=0)observed|=1<<i;
                if(h.Step==Set.Shallow)SawLoose=true;
                if(h.Step==Set.Wrapped)SawWrap=true;
            }
            int first=seat==1?0:6;
            int index=first;
            while(index<first+6)
            {
                var h=s.Hooks[index];
                if(!h.Bait||h.Claim!=0||h.Step!=Set.Free)break;
                index++;
            }
            Slot=System.Math.Min(index,first+5);
            if(s.Tick<next)return Act.None;
            if(index==first+6)
            {
                if(!Passed(s))return Act.None;
                if(s.Crew[seat].Gesture!=Act.Ping){next=s.Tick+20;return Act.Ping;}
                if(s.Crew[3-seat].Gesture==Act.Ping)Complete=true;
                return Act.None;
            }
            var hook=s.Hooks[Slot];
            var act=s.RackNext(seat,Slot);
            // Recover one shallow bite and one crossed leader on opposite sides.
            if(Slot==2&&act==Act.Seat&&!SawLoose)act=Act.Park;
            if(Slot==9&&act==Act.Park&&!SawWrap)act=Act.CrossLead;
            next=s.Tick+(act==Act.CrossLead||act==Act.Park&&hook.Step==Set.Pierced?39:24);
            return act;
        }
    }
}
