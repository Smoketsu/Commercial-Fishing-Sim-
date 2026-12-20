using System;
using System.IO;
using Minnow.Longline;
using V=System.Numerics.Vector3;

public static class HaulerTrace
{
    public static void Run()
    {
        using var w=new StreamWriter("hauler.csv");
        w.WriteLine("case,tick,drive,travel,feed,load,needle,dial,side,kick,volume,pitch,rope,sag,pinned,angle,ease,hold,boost,pressure");
        void Row(Set s,int id)
        {
            var m=s.Meter;
            w.WriteLine($"{id},{s.Tick},{(int)s.Drive},{s.WheelTravel},{s.Feed},{s.Load},{m.LoadN},{m.Dial},{m.Deflection},{m.Knock},{m.Motor(s.Feed)},{m.Pitch(s.Feed)},{m.Rope(s.Feed)},{m.Sag(s.Slack)},{(s.Snagged?1:0)},{s.Side},{s.Eased},{s.HoldSeat},{(s.Boost?1:0)},{m.Pressure}");
        }
        var drill=new BottomWatch();var s=drill.Gear;
        for(int i=0;i<4000&&s.Stage!=Stage.Done;i++)
        {
            drill.Step();
            if(s.Stage==Stage.Haul&&(s.Next==1||s.Next==5))Row(s,s.Next==1?0:1);
        }
        if(s.Stage!=Stage.Done)throw new Exception("short set");
        var trial=new Trial(7,Drill.Seven);s=trial.Gear;
        s.Join(2);s.Crew[2].Pos=new V(-.825f,.72f,14.5f);
        void Do(Act a,int id=1)
        {
            var c=s.Crew[id];
            if(!trial.Command(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,0))throw new Exception(a.ToString());
        }
        Do(Act.Helm,2);
        for(int i=0;i<470;i++)
        {
            if(i==21)Do(Act.Run);
            if(i==208)Do(Act.Ease);
            if(i==287)Do(Act.Brake);
            if(i>=240)trial.Move(2,s.Epoch,1,i,i<410?-1:0,0,0,0,false);
            if(i==425){Do(Act.Test);Do(Act.Run);}
            trial.Step();Row(s,2);
        }
        if(s.Snagged||s.Feed<=0)throw new Exception("snag did not release");
        Console.WriteLine("07 held, eased, aligned and resumed with two seats");
    }
}
