using Minnow.Pots;
using static Minnow.Pots.PotStation;

static class SetChecks
{
    static void Check(bool ok,string why)
    {
        if(!ok) throw new InvalidOperationException(why);
    }
    static void Step(PotPair pair,PotKeys cmd)
    {
        int t=pair.Host.Tick;
        var remote=pair.Local==Brake?Guide:Brake;
        Check(pair.Enqueue(0,19,t,PotInputs.For(pair.Local,cmd)) &&
              pair.Enqueue(pair.Guest,19,t,PotInputs.For(remote,cmd)) && pair.Step(),"step "+t);
    }
    public static void Run()
    {
        var p=new PotPair(19,77,Brake,true);
        for(int i=0;i<200;i++) Step(p,PotKeys.Brake|PotKeys.Latch);
        Check(p.Host.Read().Phase==SetPhase.Ready && !p.Host.Read().Secured,"solo launch");
        for(int i=0;i<50;i++) Step(p,PotKeys.Brake|PotKeys.Pull);
        Check(p.Host.Read().Tilt>.04,"rams");
        for(int i=0;i<55;i++) Step(p,PotKeys.Pull);
        Check(p.Host.Read().Tilt==0 && p.Host.Read().ReleasedAt<0,"abort before release");
        for(int i=0;i<810;i++) Step(p,i<235?PotKeys.Brake|PotKeys.Pull:PotKeys.None);
        for(int i=0;i<140;i++) Step(p,PotKeys.Brake|PotKeys.Latch);
        Check(p.Host.Read().Phase==SetPhase.Set,"haul without hook");
        for(int i=0;i<280;i++) Step(p,PotKeys.Pull);
        Check(p.Host.Read().Phase==SetPhase.Feeding,"delayed hook");
        Step(p,PotKeys.Latch);
        for(int i=0;i<120;i++) Step(p,PotKeys.None);
        Check(p.Host.Read().Phase==SetPhase.Power && p.Host.Read().HaulAt<0,"no power");
        for(int i=0;i<400;i++) Step(p,PotKeys.Brake);
        for(int i=0;i<75;i++) Step(p,PotKeys.None);
        var stopped=p.Host.Read();
        Step(p,PotKeys.None);
        Check(stopped.Phase==SetPhase.Hauling && p.Host.Read().Paid==stopped.Paid,"hauler pause");
        while(p.Host.Read().TransferAt<0 && !p.Host.Complete) Step(p,PotKeys.Brake);
        Check(!p.Host.Complete,"late transfer");
        for(int i=0;i<100;i++) Step(p,PotKeys.Brake);
        Check(p.Host.Read().BrakeTick<0,"held haul should not brake");
        Console.WriteLine("PASS release interlock, abort, delayed pickup, gate, haul pause, brake reset");
        var reference=new List<CrabHaulHost.Pose>();
        var baseline=new PotPair(19,77,Brake,true);
        var prev=baseline.Host.Read();
        double max=0;
        while(!baseline.Host.Complete)
        {
            Step(baseline,PotInputs.Example(baseline.Host.Tick,PotRun.SetScript));
            var state=baseline.Host.Read();
            Check(state.Tick==prev.Tick+1 && state.Id==3 && double.IsFinite(state.Paid) &&
                Math.Abs(state.U-prev.U)<.16 && Math.Abs(state.S-prev.S)<.12,"jump "+state.Tick);
            if(state.Phase==SetPhase.Set)Check(Math.Abs(state.U-CrabSet.Rest)<.012,"rest");
            max=Math.Max(max,state.Tension);
            reference.Add(state); prev=state;
        }
        Check(PotInputs.CyclePassed(prev) && max<11000,"full set or excessive line load "+max);
        Console.WriteLine($"PASS cycle {prev.ReleasedAt}/{prev.ContactAt}/{prev.SetAt}/{prev.CastAt}/{prev.HaulAt}/{prev.TransferAt}/{prev.Tick} line sample max {max:F1} N rail {prev.PeakRail:F1} N table {prev.PeakTable:F1} N");
        int count=0;
        foreach(var role in new[]{Brake,Guide})
        foreach(int fps in new[]{24,30,60,144})
        foreach(int at in new[]{117,390,1188,1780,2660})
        {
            var run=new PotPair(19,77,role,true);
            var guest=role==Brake?Guide:Brake;
            bool left=false;
            for(int frame=0;frame<fps*75 && !run.Host.Complete;frame++)
            {
                int upper=Math.Min(run.Host.EndTick,Math.Min(frame*50/fps,run.Host.Tick+16));
                while(run.LocalNext<upper)
                {
                    int k=run.LocalNext;
                    Check(run.Enqueue(0,19,k,PotInputs.For(role,PotInputs.Example(k,PotRun.SetScript))),"local");
                }
                int until=Math.Min(upper,frame*50/fps-5-(frame%47<4?5:0));
                while(run.RemoteNext<until)
                {
                    int k=run.RemoteNext;
                    Check(run.Enqueue(run.Guest,19,k,PotInputs.For(guest,PotInputs.Example(k,PotRun.SetScript))),"guest");
                    Check(!run.Enqueue(run.Guest,19,k,0),"duplicate");
                }
                while(run.Step())
                {
                    var q=run.Host.Read();
                    Check(reference[q.Tick-1].Equals(q),"cycle mismatch "+q.Tick);
                    if(q.Tick!=at)continue;
                    run.Detach();
                    Check(!run.Step() && run.Host.Paused && run.Host.Tick==at,"pause");
                    run.Attach(82);left=true;
                    Check(!run.Enqueue(77,19,at,0) && !run.Enqueue(82,18,at,0),"bad lease");
                }
            }
            Check(left && PotInputs.CyclePassed(run.Host.Read()),"rejoin");
            count++;
        }
        Console.WriteLine($"PASS {count} delayed cycles, both roles, 4 frame rates, 5 rejoin phases, identical poses");
    }
}
