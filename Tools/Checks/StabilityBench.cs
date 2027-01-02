using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;

// End-to-end rules test. Hull poses and catches are fixtures. Simulate the
// full work and storm clocks, rather than calling settlement with a loss flag.
static class StabilityBench
{
    sealed class Sea : ISea {public float Height(Vector3 p)=>0;}
    static void Need(bool value,string why) {if(!value) throw new Exception(why);}
    public static void Run()
    {
        using var list=new Scenarios.OldPrices(); // These books count in fish of $25.
        string dir=Path.Combine(Path.GetTempPath(),"minnow-qa-"+Guid.NewGuid().ToString("N"));
        try
        {
            for(int size=2;size<=6;size++) Contract(size,Path.Combine(dir,size+".bin"));
        }
        finally {if(Directory.Exists(dir)) Directory.Delete(dir,true);}
    }

    static void Contract(int size,string path)
    {
        var profiles=Enumerable.Range(1,size).Select(_=>Guid.NewGuid()).ToArray();
        bool fault=false;
        void Save(Company b)
        {
            if(fault) throw new IOException("Simulated full disk");
            PortCodec.Save(path,b);
        }
        var w=new Watch();
        var sea=new Sea();
        var cmd=new Command[6];
        var f=new Frame(Vector3.UnitY,Quaternion.Identity,Vector3.UnitZ,Vector3.Zero,Vector3.UnitY);
        var dock=new Frame(Harbor.Berth,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Harbor.Berth);
        // Seeds 810–814 put the unattended hull inside a real core on day two.
        var p=new Payday(new Company(),Save,808+size);
        ulong captain=2;
        for(int i=0;i<size;i++)
        {
            ulong id=(ulong)i+1;
            Need(p.Join(profiles[i],"Crew"+i,id)==i && w.Join(id)==i,"Spawn");
        }
        Need(p.Choose(1,p.Book.Revision,true,1),"Appoint guest");
        Need(p.Outfit(1,p.Book.Revision,PortAction.Train,(int)Job.Engineer),"Engineer focus");
        for(int day=1;day<=3;day++)
        {
            bool flood=day==2;
            Need(p.Depart(captain,p.Book.Revision),"Guest departure");
            w.StartTrip(p.Book.Last.Seed);
            for(int i=0;i<size;i++) w.Duties[i]=p.WorkFor(w.Crew[i].Id);
            if(day>1) Need(w.ExposureLimit(1)==Danger.Exposure-250,"Lost coat");
            w.Crew[1].Board(Deck.Pilot);w.Act(1,ActionKey.Use,f);
            Need(w.Pilot==captain,"Helm");
            w.Crew[0].Board(Deck.Hatch);w.Act(0,ActionKey.OpenHatch,f);
            if(!flood) Need(w.Safety(1,SafetyAction.PumpOn,w.Crew[0].Revision,f),"Pump");
            cmd[0]=new Command{Keys=Buttons.Brace,Panel=1};
            cmd[1]=new Command{Panel=1};
            w.Throttle=1;
            p.Observe(f);
            int trip=p.Book.Generation;
            for(int t=1;t<=60000;t++)
            {
                if(t%5000==0 && t<=30000)
                {
                    for(int k=0;k<4;k++) w.Fishing.Hold.Land();
                    w.Fishing.Hold.FrozenCents=w.Fishing.Hold.CurrentCents;
                    w.Fishing.Hold.Latch();
                }
                if(t==12100) {Need(w.Readings.Red==1,"Expected redline");w.Throttle=0;}
                if(t>=12100 && t<12400 && w.Readings.Blocked!=0) RepairHand.Clear(ref cmd[0],w);
                if(t==12400) {Need(w.Readings.Blocked==0 && w.Readings.Red==0,"Intake");cmd[0]=new Command{Keys=Buttons.Brace,Panel=1};}
                w.Tick(cmd,f,f,sea);
                if(flood && w.Risk.Spent) w.Risk.Water.Holes=1; // A stopped boat rides the squall out dry, so spring a seam for the loss.
                fault=w.Risk.End!=Loss.None;
                Need(!p.Tick(w.Fishing,w.Risk.End),"Unexpected commit");
                if(fault) break;
            }
            Need(w.Risk.Until<0 && w.Fishing.Hold.Slots==6,"Storm or load missing");
            if(flood)
            {
                Need(w.Risk.Spent && w.Risk.End==Loss.Flood && p.Frozen && PortCodec.Load(path).Stage==TripStage.Sailing,"Uncommitted sinking");
                fault=false;
                Need(p.Retry() && !p.Retry(),"Retry loss");
            }
            else
            {
                Need(w.Risk.Water.Total==0 && p.SetLines(captain,trip,p.Book.Lines,dock,true),"Return");
                Need(p.Bell(captain,trip,p.Book.Lines,dock,w.Fishing),"Sell");
            }
            Need(!p.Bell(captain,trip,p.Book.Lines,dock,w.Fishing) &&
                p.Book.Last.Gross==(flood ? 0:600) && p.Book.Last.Deposited==24,"Receipt");
            Need(p.LastDuty(0).EngineTicks==p.Book.Last.Ticks && p.LastDuty(0).LongestQuiet>=6000 &&
                p.LastDuty(1).GhostTicks==0 && p.LastDuty(1).LongestQuiet==0,"Activity measurements");
            var tow=ReturnClock.Begin(ReturnClock.Cause(p.Book.Last),w.Risk.Water);
            w.Reset();
            if(flood)
            {
                Need(tow.Kind==ReturnKind.Sinking,"Loss presentation");
                var stale=PortCodec.ReadReport(PortCodec.Report(p.Book));
                int prior=p.Book.Revision;
                while(tow.Active)
                {
                    if(tow.Tick==ReturnClock.SinkTicks)
                    {
                        w.Leave(captain);p.Leave(captain);
                        Need(p.Book.Captain==0,"Captain relief");
                    }
                    if(tow.Tick==ReturnClock.SinkTicks+100)
                    {
                        captain=42;
                        Need(p.Join(profiles[1],"Crew1",captain)==1 && w.Join(captain)==1,"Mid-tow rejoin");
                    }
                    Need(PortSync.Resolve(true,-1,p.Book.Revision,(byte)p.Book.Generation,true,stale)==PortView.Return,"Early payroll");
                    tow.FinishStep();
                }
                var current=PortCodec.ReadReport(PortCodec.Report(p.Book));
                Need(PortSync.Resolve(true,-1,prior,(byte)p.Book.Generation,false,current)==PortView.Waiting &&
                    PortSync.Resolve(true,-1,current.Revision,(byte)p.Book.Generation,false,stale)==PortView.Waiting &&
                    PortSync.Resolve(true,-1,current.Revision,(byte)p.Book.Generation,false,current)==PortView.Desk,"Payroll ordering");
                Need(!p.Pay(captain,prior,new int[size]),"Stale captain");
            }
            ulong signer=flood ? 1:captain;
            int rev=p.Book.Revision;
            var wages=Enumerable.Repeat(day==1 ? 125:0,size).ToArray();
            Need(p.Pay(signer,rev,wages) && !p.Pay(signer,rev,wages),"Single payment");
            if(day==1)
            {
                foreach(var a in w.Crew.Take(size))
                {
                    int before=p.Book.Revision;
                    Need(p.Outfit(a.Id,before,PortAction.Buy,1) &&
                        !p.Outfit(a.Id,before,PortAction.Buy,2) &&
                        p.Outfit(a.Id,p.Book.Revision,PortAction.Buy,2),"Concurrent locker");
                }
                Need(p.Outfit(captain,p.Book.Revision,PortAction.Spec,0,0,1),"Soft Dock");
            }
            if(flood) Need(p.Choose(1,p.Book.Revision,true,1),"Reappoint captain");
            var check=PortCodec.Load(path);
            Need(check.Days.Count==day && check.Last.Signer==(flood ? 0:1) &&
                check.Members.All(a=>a.Wallet==0) && check.Last.Awards.Length==size,"Persistence");
        }
        var b=PortCodec.Load(path);
        bool pass=size<=4;
        Need(b.Banked==1200 && b.Cash==1400-size*125 &&
            b.Stage==(pass ? TripStage.Cleared:TripStage.Failed) && b.Members[1].Training.Best[0]>=2 &&
            b.Members.All(a=>a.Training.Kit==(pass ? Gear.Boots|Gear.Coat:0)),"Final company");
        Console.WriteLine($"PASS  Storm contract {size} crew, {b.Stage}, banked {b.Banked}/{b.Target}, treasury {b.Cash}, one sinking, one retry, one captain reconnect");
    }
}
