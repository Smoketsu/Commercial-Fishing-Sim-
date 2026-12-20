using System;
using System.Linq;
using Minnow.Longline;
using V=System.Numerics.Vector3;

public static class HaulerChecks
{
    static bool Send(Set s,Act a,int id=1,int arg=0)
    {
        var c=s.Crew[id];return s.Send(id,s.Epoch,s.Revision,c.Lease,c.Seq+1,a,arg);
    }
    public static void Run(Action<bool,string> check)
    {
        var gauge=new Hauler();
        for(int j=0;j<100;j++)gauge.Sample(980,180);
        check(gauge.Motor(0)==0&&gauge.Rope(0)==0&&gauge.Knock<.001f,"held load stays quiet");
        check(gauge.LoadN>979&&gauge.Deflection>0&&gauge.Pitch(.7f)<new Hauler().Pitch(.7f),"load response");
        for(int j=0;j<100;j++)gauge.Sample(0,0);
        check(gauge.Deflection<.001f&&gauge.Dial<.001f,"no phantom tension");
        byte[] initial=null;
        for(int draw=0;draw<3;draw++)
        {
            var t=new Trial(123,Drill.Read,draw);var s=t.Gear;
            for(int j=0;j<120;j++)t.Step();
            var before=Packet.Write(t,1);
            if(initial==null)initial=before;
            check(before.SequenceEqual(initial),"same pre-pull public bytes "+draw);
            check(Send(s,Act.Slow),"start reading");
            var guest=new Packet.View();float max=0,min=0;int reversals=0,sign=0;
            bool privateSample=true;
            for(int n=0;n<200;n++)
            {
                t.Step();var m=s.Meter;
                if(n%4==0)
                {
                    guest.Read(Packet.Write(t,1));
                    privateSample&=guest.State.Meter.LoadN==m.LoadN&&guest.State.Meter.Knock==m.Knock&&
                        guest.State.Meter.Deflection==m.Deflection&&guest.State.Current.Kind==Species.None;
                }
                if(n<24)continue;
                max=Math.Max(max,m.Deflection);min=Math.Min(min,m.Deflection);
                int next=m.Deflection>.08f?1:m.Deflection<-.08f?-1:0;
                if(next!=0){if(sign!=0&&sign!=next)reversals++;sign=next;}
            }
            check(s.Current.Id==7&&s.Current.Kind==(draw==0?Species.Cod:draw==1?Species.Halibut:Species.None),"sample");
            Console.WriteLine($"Read {draw} | {initial.Length} bytes, swing {min:F2} to {max:F2}, {reversals} reversals, {s.Meter.LoadN:F0} N, {s.Feed:F2} m/s");
            check(privateSample,"private until rail");
            check(draw==2?s.Snagged&&s.Meter.LoadN>3500&&s.Feed==0&&s.Drive==Drive.Brake:s.Feed>0&&max-min>.1f,"feel");
            check(draw==0?reversals>=4:draw==1?reversals<=3&&reversals>=1:reversals==0,"distinct swing in standard practice pose");
            if(draw==2)
            {
                s.Join(2);s.Crew[2].Pos=new V(-.82f,.72f,14.5f);
                check(Send(s,Act.Helm,2)&&Send(s,Act.Ease),"unstick blind draw");
                for(int j=0;j<80;j++)t.Step();
                check(Send(s,Act.Brake),"secure blind draw");
                for(int j=1;j<=120&&s.Side>.29f;j++)
                {
                    t.Move(2,s.Epoch,1,j,1,0,0,0,false);t.Step();
                }
                check(Send(s,Act.Test)&&Send(s,Act.Run),"blind helm recovery");
            }
            for(int j=0;j<1100&&s.Stage==Stage.Haul;j++)t.Step();
            check(s.Stage==Stage.Rail&&guest.Read(Packet.Write(t,1))&&guest.State.Current.Kind==s.Current.Kind,"rail reveal");
            if(draw<2)
            {
                check(Send(s,Act.Support),"first support");
                if(draw==1)check(Send(s,Act.Support),"second support");
            }
            check(Send(s,Act.Unhook)&&s.Next==5,"return 07");
            s.Finish();check(((PracticeBank)s.Stock).Held==0,"trial cleanup");
        }
        foreach(int seats in new[]{2,4,6})
        {
            var t=new Trial(12,Drill.Read,0);var s=t.Gear;
            for(int id=2;id<=seats;id++)s.Join(id);
            s.Crew[2].Pos=new V(-.91f,0,5.42f);
            check(Send(s,Act.Run),"live line");
            for(int i=0;i<85;i++)t.Step();
            var old=Packet.Write(t,2);float before=s.Left;
            check(Send(s,Act.Ping,seats)&&s.Requesting&&!Send(s,Act.Ping,1),"single hold call");
            for(int i=0;i<12;i++)t.Step();
            var v=new Packet.View();
            check(v.Read(Packet.Write(t,2))&&!v.Read(old)&&v.State.HoldSeat==seats&&s.Left<before,"advisory persists over dropped views");
            check(Send(s,Act.Brake)&&!s.Requesting&&s.Driver==0,"brake acknowledges");
            t.Step();check(v.Read(Packet.Write(t,2))&&!v.State.Requesting&&!v.Read(old),"stale call ignored");
            float paid=s.Left;
            for(int i=0;i<60;i++)t.Step();
            check(s.Left==paid&&Send(s,Act.Run,2)&&s.Driver==2,"relief");
            var bank=(PracticeBank)s.Stock;int held=bank.Held;
            s.Leave(2);t.Step();
            check(s.Drive==Drive.Brake&&s.Left==paid&&bank.Held==held,"no loss on disconnect");
            s.Join(2);check(!s.Send(2,s.Epoch,s.Revision,1,999,Act.Run),"stale handoff");
            check(Send(s,Act.Run)&&Send(s,Act.Ping,2),"resume");
            s.Leave(2);check(!s.Requesting,"requester left");
            s.Finish();check(bank.Held==0,"all claims released");
        }
        {
            var t=new Trial(2,Drill.Read,1);var s=t.Gear;
            s.Join(2);
            check(Send(s,Act.Slow)&&Send(s,Act.Ping,2)&&Send(s,Act.Neutral)&&s.Requesting,"neutral is not brake confirmation");
            for(int n=0;n<200;n++)t.Step();
            check(!s.Requesting&&s.Drive==Drive.Neutral,"advisory expires without operating the drive");
        }
        for(int power=0;power<3;power++)
        {
            var t=new Trial(8,Drill.Read,0);var s=t.Gear;
            s.Join(2);s.Crew[2].Pos=Set.Wheel;
            check(!Send(s,Act.SelectPump,2,1),"selector reach");
            s.Crew[2].Pos=Set.Selector;
            check(Send(s,Act.Run),"run");
            int rev=s.Revision;
            check(Send(s,Act.SelectPump,2,1)&&s.Driver==1&&rev==s.Revision&&s.RequiredUnits==3,"healthy lift choice");
            s.Step(t.Frame,t.Sea,power);
            check(power<2?s.Driver==0&&s.Feed==0&&s.Drive==Drive.Brake:!s.Boost&&s.Feed>0,"fall back then latch");
            t.Step();check(power<2?s.Driver==0:s.Boost,"restore without auto-start");
        }
        foreach(bool priority in new[]{false,true})
        {
            var t=new Trial(7,Drill.Read,1);var s=t.Gear;
            check(Send(s,Act.SelectPump,1,priority?1:0)&&Send(s,Act.Run),"select from S1");
            int n=0,shared=0;
            while(s.Stage==Stage.Haul&&n++<1000)
            {
                // A second consumer requests one spare unit each tick on a three-unit bus.
                if(s.RequiredUnits<3)shared++;
                t.Step();
            }
            check(s.Stage==Stage.Rail&&s.Driver==0&&s.RequiredUnits==0,"landed stopped");
            Console.WriteLine($"{(priority?"Priority":"Steady")} | {n*.02:F2}s to rail, {shared*.02:F2}s spare capacity on 3 unit bench");
        }
    }
}
