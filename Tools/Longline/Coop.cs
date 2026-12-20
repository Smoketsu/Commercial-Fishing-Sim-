using Minnow.Longline;
using System;
using System.Collections.Generic;
using System.Linq;
using V=System.Numerics.Vector3;
public static class Coop
{
    static void Require(bool ok,string message){if(!ok)throw new Exception(message);}
    // Scheduled command and public view delivery. No Unity transport is involved.
    public static void Network(int seats)
    {
        var t=new Trial(2,Drill.Empty);var s=t.Gear;var rng=new Random(1607+seats);
        var q=new List<(int when,Action run)>();var views=new Packet.View[seats+1];
        int time=0,attempts=0,drops=0,delivered=0,accepted=0;
        void Schedule(Action task,bool reliable)
        {
            int due=time+50;
            while(true)
            {
                attempts++;
                if(rng.NextDouble()>=.02)break;
                drops++;if(!reliable)return;due+=100;
            }
            q.Add((due,task));
        }
        void Broadcast()
        {
            for(int i=1;i<=seats;i++)
            {
                int id=i;byte[] data=Packet.Write(t,id);
                Schedule(()=>views[id].Read(data),false);
            }
        }
        void Advance(int milliseconds)
        {
            int until=time+milliseconds;
            for(;time<until;time+=10)
            {
                if(time%20==0)t.Step();
                if(time%80==0)Broadcast();
                foreach(var m in q.Where(m=>m.when<=time).ToArray()){m.run();q.Remove(m);}
            }
        }
        for(int i=1;i<=seats;i++){s.Join(i);s.Crew[i].Pos=new V(-.95f,0,5.2f);views[i]=new Packet.View();}
        void Post(int id,Act a,int slot)
        {
            var snapshot=views[id].State;var c=snapshot.Crew[id];int seq=c.Seq+1,rev=snapshot.Revision,lease=c.Lease;
            Schedule(()=>
            {
                bool Request()=>t.Command(id,2,rev,lease,seq,a,slot);
                if(Request())accepted++;
                Require(!Request(),"duplicate command");delivered++;
            },true);
        }
        Advance(600);
        for(int i=1;i<=seats;i++)Post(i,Act.Take,0);
        Advance(600);for(int i=1;i<=seats;i++)Post(i,Act.Lift,0);
        Advance(600);Require(s.Hooks[0].Claim!=0&&s.Hooks.Count(h=>h.Claim!=0)==1,"race");
        for(int i=1;i<=seats;i++)Post(i,Act.Cancel,0);
        Advance(600);Require(s.Loose==12,"cancel");
        for(int start=0;start<12;start+=seats)
            foreach(var a in new[]{Act.Take,Act.Lift,Act.Seat,Act.Park})
            {
                for(int i=1;i<=seats;i++)Post(i,a,start+i-1);
                Advance(500);
            }
        Require(s.Baited==12&&s.Loose==0&&s.Hooks.All(h=>h.Claim==0),"ready");
        Console.WriteLine($"Model {seats} seats, 50 ms each way, p=.02 | sends {attempts}, drops {drops}, commands {delivered}, accepted {accepted}");
    }
    public static void Checks()
    {
        foreach(int n in new[]{2,4,6})
        {
            Network(n);
            for(int cycle=1;cycle<=20;cycle++)
            {
                var trial=new Trial(cycle,Drill.Soaked);var set=trial.Gear;
                for(int id=2;id<=n;id++)set.Join(id);
                int victim=1+cycle%n;int rescuer=victim%n+1;
                set.Crew[victim].Pos=Set.Control;
                bool Request(int id,Act action)=>trial.Command(id,cycle,set.Revision,1,set.Crew[id].Seq+1,action,0);
                Require(Request(victim,Act.PickB)&&Request(victim,Act.Thread)&&Request(victim,Act.Run),"buoy");
                trial.Step();set.Fall(victim);float held=set.Left;
                set.Crew[rescuer].Pos=new V(1.71f,0,.62f);
                Require(Request(rescuer,Act.ThrowRing)&&Request(rescuer,Act.Pull),"ring");
                trial.Step();
                Require(held==set.Left&&set.Driver==0&&!set.Crew[victim].Swim&&set.Overboard==0,"reboarding");
                set.Finish();Require(((PracticeBank)set.Stock).Held==0,"exit");
            }
            Console.WriteLine($"{n} seats | 20 independent B pickup / fall / throw / pull / close cycles");
        }
        foreach(int count in new[]{8,12,16})
        {
            var t=new Trial(3,Drill.OpenWater,1607,count);var s=t.Gear;
            Require(Packet.Write(t,1).Length<1150,"packet");
            for(float z=.4f;z<12;z+=.05f)Require(Trial.Clear(new V(2.58f,0,z)),"rescue route");
            for(int i=0;i<count;i++)foreach(float height in new[]{.99f,1.34f})
                Require(V.Distance(new V(-1.03f,height,s.Slot(i).Z),s.Slot(i))<.81f,"glove reach");
        }
        foreach(bool viaA in new[]{false,true})
        {
            var t=new Trial(8,Drill.Soaked);var s=t.Gear;
            bool Do(Act a)=>t.Command(1,8,s.Revision,1,s.Crew[1].Seq+1,a,0);
            s.Crew[1].Yaw=90;Require(!Do(Act.PickB)&&s.Misses==1,"miss");
            s.Crew[1].Yaw=-90;Require(Do(Act.PickB)&&Do(Act.Thread)&&Do(Act.Run),"pickup");
            s.Join(2);int old=s.Revision;s.Leave(1);
            Require(!s.Send(2,8,old,1,1,Act.Run)&&s.Send(2,8,s.Revision,1,2,Act.Run),"handoff");
            s.Join(1);Require(!s.Send(1,8,s.Revision,1,99,Act.Run),"old lease");
            if(viaA){s.Tick=62999;t.Step();}else s.Finish();
            Require(s.Stage==Stage.Closed&&((PracticeBank)s.Stock).Held==0,"tow / closing");
            Require(float.IsNaN(s.Latest(false,500,1,true))&&Set.WatchSeconds(4)==12,"chart");
        }
        var demo=new Trial(1,Drill.Seven);var g=demo.Gear;
        bool Send(Act a,int id=1)=>demo.Command(id,1,g.Revision,g.Crew[id].Lease,g.Crew[id].Seq+1,a,0);
        g.Join(2);g.Crew[2].Pos=new V(-.825f,.72f,14.5f);
        Require(Send(Act.Helm,2)&&Send(Act.Run),"stations");demo.Step();
        Require(g.Snagged&&Send(Act.Ease),"drill");
        for(int n=1;n<=80;n++)demo.Step();
        Require(Send(Act.Brake)&&!Send(Act.Test),"angle");
        int steps=0;
        while(g.Side>.27f&&steps<500)
        {
            demo.Move(2,1,1,++steps,-1,0,0,0,false);demo.Step();
        }
        demo.Move(2,1,1,++steps,0,0,0,0,false);demo.Step();
        Require(Send(Act.Test)&&Send(Act.Run),"turn and free");
        for(int n=0;n<1000&&g.Stage==Stage.Haul;n++)demo.Step();
        Require(Send(Act.Unhook)&&g.Current.Id==6&&g.Current.Kind==Species.Halibut,"next catch");
        Require(Send(Act.Run),"haul six");
        for(int n=0;n<1200&&g.Stage==Stage.Haul;n++)demo.Step();
        Require(Send(Act.Support)&&Send(Act.Support)&&Send(Act.Unhook)&&Send(Act.LiftTray),"cradle");
        Require(Send(Act.Gloves),"gloves");
        for(int j=0;j<150;j++)demo.Step();
        Require(g.Carry(1)!=null,"safe first 3 s");
        Console.WriteLine($"Hook 07 live core steering inputs, corrected in {steps*.02:F2}s, 06 landed, 150 ticks safe");
    }
}
