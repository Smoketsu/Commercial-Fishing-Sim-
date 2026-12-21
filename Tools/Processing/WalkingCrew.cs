using System;
using System.Collections.Generic;
using System.Linq;
using Minnow;
using Minnow.Processing;

partial class Test
{
    // Every seat starts at its normal spawn and steers through the real moving-deck motor.
    // Only snapshots and commands cross the modelled link.
    static void WalkingCrew()
    {
        foreach (var route in new[]{"manual","powered","recovery"})
        foreach (int lag in new[]{0,3,7})
        {
            var d = new Drill(true, 2, true);
            var pilots = Enumerable.Range(0,6).Select(_ => new ProcessingCrew(route)).ToArray();
            var views = pilots.Select(_ => new Picture()).ToArray();
            var jobs = pilots[0].Steps;
            var counts = new int[6];
            var rng = new Random(123 + lag);
            var pending = new Queue<(int due,Action run)>();
            int step = 0, since = 0, retries = 0;
            bool jam = false, shed = false;
            float frozen = -1;
            for (ulong id = 1; id <= 6; id++) d.Join(id);
            d.Project();
            int[] stages = Enumerable.Repeat(-1,6).ToArray();
            for (int tick = 1; step < jobs.Count; tick++)
            {
                if (tick-since>1800)
                {
                    var c = jobs[step];
                    var s = d.Watch.Crew[c.Seat];
                    throw new Exception($"{route} lag {lag} stalled {step} {c} feet {s.Pos} aim {d.View.Aim(c.Seat,s.Yaw,s.Pitch,out int slot,out int peer)} slot {slot} peer {peer} wear {d.View.Wear} {d.View.State[1]} boxes {d.View.Slots}");
                }
                if (tick%3==0)
                {
                    byte[] picture = Image(d.View);
                    int cursor = step;
                    pending.Enqueue((tick+lag, () => {
                        for (int m=1;m<6;m++)
                            if (lag==0 || rng.NextDouble()>.02)
                            {
                                Assert(Read(views[m],picture));
                                stages[m]=cursor;
                            }
                    }));
                }
                while (pending.Count>0 && pending.Peek().due<=tick) pending.Dequeue().run();
                if (step==jobs.Count) break;
                for (int i=0;i<6;i++)
                {
                    int me=i, index=i==0?step:stages[i];
                    if (index < 0 || index >= jobs.Count) continue;
                    var p = i==0 ? d.View : views[i];
                    var pilot = pilots[i];
                    var cmd = pilot.Drive(p,i,index);
                    cmd.Seq=tick;
                    Assert(cmd.Valid);
                    if (i==0) d.Input[me]=cmd;
                    else if (lag==0 || rng.NextDouble()>.02)
                        pending.Enqueue((tick+lag,()=> d.Input[me]=cmd));
                    if (!pilot.Fire) continue;
                    var job=jobs[index];
                    int rev=p.RevisionFor(job.Job,job.At),hold=p.HoldRev,seq=pilot.Sequence;
                    void Act()
                    {
                        if (!pilots[0].Matches(step,me,seq,job.Job,job.At,job.Arg)) return;
                        var result=d.Apply((ulong)me+1,2,seq,rev,hold,job.Job,job.At,job.Arg,cmd.Yaw,cmd.Pitch);
                        if (result!=Cause.OK) { retries++; return; }
                        counts[me]++;
                        step++;
                        since=d.Tick;
                        Assert(!pilots[0].Matches(step,me,seq,job.Job,job.At,job.Arg));
                    }
                    if (i==0) Act();
                    else pending.Enqueue((tick+lag,Act));
                }
                d.Step();
                jam |= d.View.State[1]==Fault.Jam;
                if (d.View.State[1]==Fault.NoPower)
                {
                    if (!shed) frozen=d.View.Progress[1];
                    Assert(frozen>0 && frozen==d.View.Progress[1] && d.View.Count(Station.Cutter)==4);
                    shed=true;
                }
                Assert(d.Line.Total==d.Line.Aboard+d.Line.Wet+d.Line.Delivered+d.Line.Lost);
            }
            Assert(counts.All(n=>n>0) && d.Line.Slots==6 && d.Line.Delivered==24 && d.Line.Lost==0 &&
                d.Line.Stowed==pilots[0].Cents && d.Line.Aboard==0 && d.View.Wet==0);
            Assert(jam==(route=="recovery") && shed==jam);
            Console.WriteLine($"PASS  walk {route} lag={lag}t ticks={d.Tick} actions={string.Join("/",counts)} retries={retries} cents={d.Line.Stowed}");
        }
    }
}
