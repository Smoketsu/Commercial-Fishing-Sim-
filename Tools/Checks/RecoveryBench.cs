using System;
using System.Collections.Generic;
using Minnow;

// Only the downstream leg carries the shot clock. Approximate a 100 ms
// round trip with +/- 12 ms jitter. A second pass reconnects mid-shot.
static class RecoveryBench
{
    static void Require(bool value,string issue)
    {
        if(!value) throw new Exception(issue);
    }
    public static void Run()
    {
        int arrivals=0,dropped=0,completed=0,worst=0;
        var rng=new Random(817);
        foreach(var kind in new[]{ReturnKind.Sinking,ReturnKind.Wipe,ReturnKind.Late})
        for(int run=0;run<60;run++)
        {
            var host=ReturnClock.Begin(kind,default);
            int end=host.Duration*20;
            bool joining=run%2==1;
            int join=joining ? end-4100:0;
            var incoming=new Queue<(int ms,ReturnClock clock)>();
            for(int ms=0;ms<=end+600;ms+=20)
            {
                if(ms>=join && ms%40==0)
                {
                    // In addition to random loss, suppress a transition packet.
                    if(ms==end || (kind==ReturnKind.Sinking && ms==8000) || rng.NextDouble()<.02)
                        dropped++;
                    else
                    {
                        incoming.Enqueue((ms+50+rng.Next(-12,13),host));
                        arrivals++;
                    }
                }
                host.FinishStep();
            }
            bool towing=false,played=false;
            int received=0;
            ReturnClock guest=default;
            float time=0;
            for(int now=join;now<=end+600;now+=10)
            {
                if(incoming.Count>0 && incoming.Peek().ms<=now)
                {
                    (received,guest)=incoming.Dequeue();
                    if(!guest.Active)
                    {
                        Require(played && towing && now>=end,"Return ended without a tow");
                        worst=Math.Max(worst,now-end);
                        completed++;
                        break;
                    }
                }
                if(!guest.Active) continue;
                var next=guest.PresentationTime(time,(now-received)*.001f);
                Require(next>=time && next<=now*.001f+.001f,"Clock moved backward or led the host");
                time=next;
                var shot=Recovery.Sample(guest.Kind,time,guest.Side);
                if(!played) Require(shot.Sinking==(kind==ReturnKind.Sinking && !joining),"Wrong entry shot");
                Require(!shot.Sinking || !towing,"Replayed sinking");
                towing=!shot.Sinking;
                played=true;
            }
        }
        Require(completed==180,"Guest stranded in recovery");
        Console.WriteLine($"PASS  {completed} recovery timelines including 90 mid-tow joins, {dropped}/{arrivals+dropped} drops including forced misses, worst finish delay {worst} ms");
    }
}
