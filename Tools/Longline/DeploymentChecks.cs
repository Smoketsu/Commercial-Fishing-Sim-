using System;
using System.Linq;
using Minnow.Longline;
using V=System.Numerics.Vector3;

static class DeploymentChecks
{
    public static void Run(Action<bool,string> check)
    {
        foreach(bool recover in new[]{false,true})
        foreach(int period in new[]{4,8,12})
        {
            var t=new Trial(201,Drill.Deployment);
            t.JoinDeck(1);t.JoinDeck(2);
            var s=t.Gear;
            var actors=new[]{null,new SettingDrill(),new SettingDrill()};
            actors[1].Recover=actors[2].Recover=recover;
            var views=new[]{null,new Packet.View(),new Packet.View()};
            int last=0;
            var positions=new V[12];float jump=0;
            for(int j=0;j<6400;j++)
            {
                t.Step();
                for(int n=0;n<s.Released&&s.Stage<=Stage.Soak;n++)
                {
                    if(n<last)jump=Math.Max(jump,V.Distance(s.Hooks[n].P,positions[n]));
                    positions[n]=s.Hooks[n].P;
                }
                if(s.Released!=last)
                {
                    check(s.Released==last+1&&s.Material>=s.Released*Set.Spacing-.001f,"in order");
                    last=s.Released;
                }
                for(int id=1;id<=2;id++)
                {
                    if(j%period!=id-1)continue;
                    var state=views[id];var snapshot=Packet.Write(t,id);
                    if(!state.Read(snapshot)||snapshot.Length>=1150)throw new Exception("deployment packet");
                    var v=state.State;var hand=v.Crew[id];var actor=actors[id];
                    if(v.Hooks.Any(h=>h.Place==Place.Sea&&(h.Kind!=Species.None||h.Reserved)))
                        throw new Exception("submerged outcome sent");
                    var act=actor.Read(v,id,state.Speed);
                    t.Move(id,v.Epoch,hand.Lease,j+1,0,actor.Forward,id==1?-83:0,15,false);
                    if(act!=Act.None&&!t.Command(id,v.Epoch,v.Revision,hand.Lease,hand.Seq+1,act,actor.Rack.Slot))
                        throw new Exception($"seat {id} rejected {act} at {s.Tick} speed {state.Speed} marker {s.Hull.Local(s.B)}");
                }
                if(actors[1].Complete&&actors[2].Complete)break;
            }
            Console.WriteLine($"Setting period {period}, tick {s.Tick}, {s.Phase}, {s.Released} out, {s.Fouls} cross, {s.Hooks.Count(h=>h.Soak>0)} wet, max travel {jump:F3} m, {Packet.Write(t,1).Length} bytes");
            if(recover)
            {
                for(int id=1;id<=2;id++)check(actors[id].Returned(views[id].State),"return drill "+id+" "+s.Stage+" "+s.Recovery);
                continue;
            }
            for(int id=1;id<=2;id++)check(actors[id].Passed(views[id].State),"paired trial "+id);
            check(jump<.11f,"continuous descent");
            check(s.Fouls==1&&s.Hooks.All(h=>h.Soak>0)&&s.Baited+s.Spent==12,"complete ledger");
            check(V.Distance(s.AnchorA,s.A)<=16.1f&&V.Distance(s.AnchorB,s.B)<=16.1f,"pendants");
            check(s.AnchorB.Z-s.AnchorA.Z>55,"actual helm travel");
        }
        for(int seats=2;seats<=6;seats++)
        foreach(int count in new[]{8,12,16})
        {
            var trial=new Trial(230+seats,Drill.OpenWater,1607,count);
            var s=trial.Gear;s.PhysicalRack=s.PhysicalDeployment=true;
            for(int id=1;id<=seats;id++)trial.JoinDeck(id);
            for(int id=1;id<=seats;id++)s.Crew[id].Pos=Set.Control;
            bool Send(int id,Act a,int i=0)
            {
                var c=s.Crew[id];
                return trial.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,i);
            }
            void Step(int ticks){while(ticks-->0)trial.Step();}
            for(int start=0;start<count;start+=seats)
                foreach(var a in new[]{Act.Take,Act.Lift,Act.Pierce,Act.Seat,Act.Park})
                {
                    for(int id=1;id<=seats&&start+id<=count;id++)
                        if(!Send(id,a,start+id-1))throw new Exception("bank rotation "+a);
                    Step(10);
                }
            check(Send(seats,Act.ArmA),"rotate lift");Step(18);
            check(Send(seats,Act.ReleaseA),"rotate launch");Step(80);
            check(Send(1,Act.Weight),"rotate lead");Step(80);
            check(Send(1,Act.Run),"rotate drive");
            for(int n=0;n<3000&&s.Released<count;n++){trial.Centre.Z+=.038f;trial.Update();}
            Step(3);
            check(s.Released==count&&s.Drive==Drive.Brake&&Send(seats,Act.Weight),"rotate tail");
            check(Send(1,Act.ArmB),"rotate B");Step(20);
            check(Send(1,Act.ReleaseB),"cast B");Step(600);
            check(s.Settled&&s.Baited+s.Spent==count&&Packet.Write(trial,seats).Length<1150,"settled moving stock");
            bool b=seats%2==0;
            var target=b?s.B:s.A;
            var delta=target-s.Hull.World(Set.Guide)+new V(1,0,0);delta.Y=0;
            trial.Centre+=delta;Step(3);
            check(Send(1,b?Act.PickB:Act.PickA)&&!Send(1,Act.Thread)&&!Send(1,Act.Run),"catch before threading");
            trial.Centre.Z+=.1f;trial.Update();
            check(s.Stage==Stage.Soak&&s.Misses==1&&s.Released==count,"lost approach releases catch");
            Step(3);
            check(Send(1,b?Act.PickB:Act.PickA),"second approach");
            Step(24);
            for(int stroke=0;stroke<7&&s.Recovery==RecoveryPhase.Hooked;stroke++)
            {
                check(Send(1+stroke%seats,Act.Draw)&&!Send(1,Act.Draw),"one stroke at a time");
                Step(24);
            }
            check(s.Recovery==RecoveryPhase.AtRail&&!Send(1,Act.Thread)&&Send(seats,Act.Belay),"cleat");
            s.Leave(seats);Step(30);
            check(s.Recovery==RecoveryPhase.Belayed&&Send(1,Act.Thread)&&Send(1,Act.Run),"handoff under support");
            Step(115);
            s.SwitchedOff=true;Step(2);
            float remaining=s.Left;Step(50);
            check(s.Drive==Drive.Brake&&remaining>0&&s.Left==remaining&&!Send(1,Act.Run),"blackout holds suspended anchor");
            s.SwitchedOff=false;Step(2);
            trial.JoinDeck(seats);
            s.Crew[seats].Pos=Set.Control; // The returning operator must be at the lever.
            check(Send(seats,Act.Run),"other seat takes hauler");
            Step(30);s.Leave(seats);remaining=s.Left;Step(10);
            check(s.Drive==Drive.Brake&&s.Left==remaining&&Send(1,Act.Run),"driver leaves");
            Step(900);
            var v=new Packet.View();v.Read(Packet.Write(trial,1));
            check(v.State.Recovery==RecoveryPhase.AtRoller&&v.State.Drive==Drive.Brake&&
                V.Distance(v.State.WorkingAnchor,s.Hull.World(Set.Guide))<.02f,"weight at roller");
            check(!Send(1,Act.Run)&&Send(1,Act.StowWeight)&&Send(1,Act.Slow)&&s.Stage==Stage.Haul,"clear roller for first branch");
        }
        {
            var t=new Trial(203,Drill.Deployment);var s=t.Gear;
            t.JoinDeck(1);t.JoinDeck(2);
            bool Do(int id,Act a){var c=s.Crew[id];return t.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,0);}
            void Wait(int n){while(n-->0)t.Step();}
            check(Do(1,Act.ArmA),"start reset test");
            s.Crew[1].Pos=Set.Table;Wait(2);
            check(s.Handler==0&&Do(2,Act.ArmA),"walk away returns buoy");
            Wait(18);check(Do(2,Act.ReleaseA),"release on takeover");Wait(80);
            check(Do(2,Act.Weight),"drop weight");Wait(75);
            check(Do(2,Act.Slow),"slow drive");
            for(int n=0;n<42;n++){t.Centre.Z+=.07f;t.Update();}
            check(s.Load>3000&&s.Reaction.Z<0&&s.Call==Call.Slow,"overspeed warning and drag");
            for(int n=0;n<50;n++){t.Centre.Z+=.07f;t.Update();}
            check(s.Drive==Drive.Brake&&s.Crossed>0&&!Do(2,Act.LiftLead),"loaded leader blocked");
            Wait(12);check(s.Load>Set.LiftLimit&&!Do(2,Act.LiftLead),"no release under static tension");
            for(int n=0;n<170;n++){t.Centre.Z-=.03f;t.Update();}
            Wait(12);check(Do(2,Act.LiftLead),"lift unloaded cross");
            s.Leave(2);Wait(25);s.Crew[1].Pos=Set.Control;
            check(Do(1,Act.Clear)&&Do(1,Act.Slow),"disconnect recovery");
            s.Leave(1);float held=s.Material;Wait(100);
            check(s.Drive==Drive.Brake&&s.Material==held,"persistent brake on driver loss");
        }
        {
            var t=new Trial(202,Drill.Deployment);var s=t.Gear;
            t.JoinDeck(1);t.JoinDeck(2);
            bool Do(int id,Act a){var c=s.Crew[id];return t.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,0);}
            void Wait(int n){while(n-->0)t.Step();}
            check(!Do(1,Act.ReleaseA)&&Do(1,Act.ArmA)&&!Do(2,Act.ArmA)&&!Do(1,Act.ReleaseA),"exclusive grip");
            s.Leave(1);
            check(!s.Armed&&s.Handler==0&&Do(2,Act.ArmA),"reclaim disconnected buoy");
            t.JoinDeck(1);Wait(35);
            check(!Do(1,Act.ReleaseA)&&Do(2,Act.ReleaseA)&&!Do(1,Act.Run)&&!Do(1,Act.Weight),"ballistic gate");
            Wait(7);check(s.A.Y>1&&s.Phase==EndPhase.CastA,"buoy airborne");
            Wait(75);check(s.Phase==EndPhase.FloatA&&Do(1,Act.Weight)&&!Do(2,Act.Run),"first weight");
            Wait(65);check(Do(1,Act.Run)&&!Do(2,Act.Weight),"drive lock");
            Wait(40);s.SwitchedOff=true;Wait(2);
            float held=s.Material;
            t.Centre.Z+=3;Wait(25);
            check(s.Drive==Drive.Brake&&s.Load>0&&s.Reaction.Z<0&&s.Material==held,"brake holds under load");
            s.SwitchedOff=false;Wait(2);check(Do(2,Act.Run),"resume");
            Wait(470);check(s.Crossed==1&&!Do(1,Act.Clear)&&Do(1,Act.LiftLead)&&!Do(2,Act.Clear),"cross sequence");
            Wait(22);check(Do(2,Act.Clear)&&s.Slack==0&&Do(2,Act.Run),"handoff");
            for(int i=0;i<200&&s.Released==0;i++){t.Centre.Z+=.04f;t.Update();}
            check(s.Released==1&&Do(2,Act.Brake)&&!Do(2,Act.Weight),"slow before tail");
            Wait(15);check(Do(2,Act.Weight)&&!Do(1,Act.ReleaseB)&&!Do(1,Act.Run),"short set secure");
            check(Do(2,Act.ArmB)&&Do(2,Act.Drop)&&Do(1,Act.ArmB),"return support");
            Wait(20);check(Do(1,Act.ReleaseB)&&s.Stage==Stage.Setting,"tail airborne");
            Wait(100);check(s.Stage==Stage.Soak&&s.Released==1,"tail splash");
        }
    }
}
