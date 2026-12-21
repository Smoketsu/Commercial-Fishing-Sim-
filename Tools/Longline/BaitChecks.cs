using System;
using Minnow.Longline;

static class BaitChecks
{
    public static void Run(Action<bool,string> check)
    {
        foreach(int period in new[]{4,8,12})
        {
            var t=new Trial(24,Drill.Baiting);
            t.JoinDeck(1);t.JoinDeck(2);
            var s=t.Gear;
            var actors=new[]{null,new BaitDrill(),new BaitDrill()};
            var views=new[]{null,new Packet.View(),new Packet.View()};
            for(int j=0;j<1800;j++)
            {
                t.Step();
                for(int id=1;id<=2;id++)
                {
                    if(j%period!=id-1)continue;
                    var state=views[id];
                    var snapshot=Packet.Write(t,id);
                    if(!state.Read(snapshot)||snapshot.Length>=1150)throw new Exception("rack packet");
                    var v=state.State;var hand=v.Crew[id];var actor=actors[id];
                    var act=actor.Read(v,id);
                    if(act!=Act.None&&!t.Command(id,v.Epoch,v.Revision,hand.Lease,hand.Seq+1,act,actor.Slot))
                        throw new Exception($"seat {id} rejected {act} tick {s.Tick}");
                    if(s.Loose+s.HeldBait+s.Baited!=12)throw new Exception("lost or duplicated portion");
                }
                if(actors[1].Complete&&actors[2].Complete)break;
            }
            for(int id=1;id<=2;id++)
                check(actors[id].Complete&&actors[id].Passed(s),"both deckhands acknowledge the same rack");
            s.Leave(2);
            check(actors[1].Complete&&actors[1].Balanced(s),"guest shutdown after rack acknowledgement");
            Console.WriteLine($"Baiting {period} ticks per snapshot: {s.Tick*Set.Dt:F2}s, {s.Baited} parked, {actors[1].SharedTicks} simultaneous ticks");
        }
        {
            var t=new Trial(91,Drill.Baiting);
            var s=t.Gear;t.JoinDeck(1);t.JoinDeck(2);
            bool Do(int id,Act act,int i=0)
            {
                var c=s.Crew[id];
                return t.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,act,i);
            }
            void Wait(){for(int j=0;j<10;j++)t.Step();}
            check(Do(1,Act.Take)&&!Do(2,Act.Take)&&s.Loose==11,"single hook reservation");
            check(!Do(1,Act.Lift),"minimum movement time");
            check(Do(1,Act.Pass,2)&&s.Hooks[0].Claim==2&&s.HeldBait==1,"pass reserved portion");
            check(Do(2,Act.Pass,1)&&s.Hooks[0].Claim==1&&s.Loose==11,"pass back without duplication");
            Wait();check(Do(1,Act.Lift),"lift");Wait();
            check(!Do(1,Act.Seat)&&Do(1,Act.Pierce),"pierce required");Wait();
            s.Leave(1);check(s.Loose==12&&s.Hooks[0].Claim==0,"pierced cancellation");
            t.JoinDeck(1);
            foreach(var a in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Seat,Act.CrossLead})
            {check(Do(2,a),"cross "+a);Wait();}
            s.Leave(2);
            check(s.Hooks[0].Bait&&s.Hooks[0].Step==Set.Wrapped&&s.Loose==11,"tangle retained");
            check(Do(1,Act.ArmA)&&!Do(1,Act.ReleaseA),"wrapped bank blocks launch");
            check(Do(1,Act.Untwist)&&Do(1,Act.ReleaseA),"other seat recovers bank");
        }
        {
            var t=new Trial(92,Drill.Baiting);
            var s=t.Gear;
            foreach(var a in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Park,Act.ArmA,Act.ReleaseA,Act.Run})
            {
                var c=s.Crew[1];
                check(t.Command(1,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,0),"shallow "+a);
                for(int j=0;j<10;j++)t.Step();
            }
            for(int j=0;j<200&&s.Released==0;j++){t.Centre.Z+=.04f;t.Update();}
            check(s.Released==1&&s.Hooks[0].Stripped&&s.Spent==1&&s.Loose==11,"shallow cut washes off once");
        }
        foreach(int count in new[]{2,3,4,5,6})
        {
            var t=new Trial(93,Drill.Baiting);var s=t.Gear;
            for(int id=1;id<=count;id++){t.JoinDeck(id);s.Crew[id].Pos=Set.Control;}
            foreach(var a in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Seat,Act.Park})
            {
                for(int id=1;id<=count;id++)
                {
                    var c=s.Crew[id];
                    check(t.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,id-1),"parallel "+a);
                }
                for(int j=0;j<10;j++)t.Step();
            }
            check(s.Baited==count&&s.HeldBait==0&&s.Loose==12-count,"parallel inventory");
        }
    }
}
