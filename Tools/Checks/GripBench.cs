using System;
using System.Collections.Generic;
using Minnow;
using V=System.Numerics.Vector3;

sealed partial class InteractionBench
{
    static bool AtPeak(int seed,bool move,bool sprint,bool gloves)
    {
        var b=new InteractionBench(2,false);
        var host=b.w;
        host.Fishing.TripSeed=seed;
        host.Crew[0].Gloves=(byte)(gloves ? 1:0);
        b.keys[0].Z=move ? 1:0;
        b.keys[0].Keys=sprint ? Buttons.Sprint:0;
        // Build speed before the first peak, including on an acceleration-based motor.
        host.Fishing.A.Timer=160;
        for(int i=0;i<20;i++)b.Step();
        Require(host.Fishing.A.Timer==180 || host.Fishing.A.Phase==RodPhase.Thrown,"Unexpected phase at peak");
        return host.Fishing.A.Phase==RodPhase.Thrown;
    }
    public static void GripBench()
    {
        int walking=0,running=0;
        for(int seed=1;seed<=10000;seed++)
        {
            bool walk=AtPeak(seed,true,false,false);
            bool run=AtPeak(seed,true,true,false);
            Require(walk==AtPeak(seed,false,true,false),"Stationary sprint changed odds");
            Require(!walk || run,"Unmatched sprint roll");
            Require(!AtPeak(seed,true,true,true),"Glove slip");
            if(walk)walking++;
            if(run)running++;
        }
        Require(Math.Abs(walking-1500)<150 && Math.Abs(running-2500)<200,"Grip probabilities");
        Console.WriteLine($"PASS  10000 matched peaks each, walk and stationary Shift {walking}, sprint {running}, gloved sprint 0");
        foreach(int count in new[]{2,4,6}) SlipLink(count);
    }

    // Start with the recorded slip. Raise on seeing the warning, allow 200 ms to react.
    // Snapshots can be delayed past the catch. Replicas must never restore the old grip.
    static void SlipLink(int count)
    {
        var rng=new Random(9600+count);
        int lost=0,retries=0;
        for(int run=0;run<20;run++)
        {
            var b=new InteractionBench(count,false);
            var host=b.w;
            b.Place(0,new V(0,0,-4.23f),0);
            b.Place(1,new V(0,0,-2.13f),180);
            host.Crew[1].Gloves=(byte)(run%2);
            host.Fishing.TripSeed=5;
            var views=new Replica[count];
            var queue=new List<(int when,Action receive)>();
            int ready=0;
            for(int ms=0;ms<=4800;ms+=10)
            {
                for(int j=queue.Count-1;j>=0;j--)
                    if(queue[j].when<=ms){queue[j].receive();queue.RemoveAt(j);}
                if(ready==0 && FishGrip.Strength(views[1].State.A)>0)
                {
                    ready=ms+200+50;
                    while(rng.NextDouble()<.02){ready+=100;retries++;}
                }
                if(ms==ready && ready>0)Require(b.Hand(1,HandAction.Raise,1),"Delayed raise");
                if(ms%20!=0 || ms==0)continue;
                b.Step();
                Fishery copy=host.Fishing;
                int stamp=b.tick;
                Require(copy.Pending==1 && copy.A.Fish==310 && copy.Hold.Total==0,"Slip reservation");
                if(stamp==180)Require(copy.A.Phase==RodPhase.Thrown,"Slip not observed");
                views[0].Apply(stamp,copy);
                if(ms%40!=0)continue;
                for(int i=1;i<count;i++)
                {
                    int peer=i;
                    if(rng.NextDouble()<.02){lost++;continue;}
                    queue.Add((ms+50,()=>views[peer].Apply(stamp,copy)));
                    if(stamp==178 || stamp==194)queue.Add((ms+470,()=>views[peer].Apply(stamp,copy)));
                }
            }
            foreach(var v in views)
                Require(v.State.A.Owner==2 && v.State.A.Fish==310 && v.State.A.Revision==9 &&
                    v.State.A.Phase==RodPhase.Held && v.State.Pending==1 && v.State.Hold.Total==0,"Stale grip");
        }
        Console.WriteLine($"PASS  {count} crew, 20/20 slips caught, all replicas converged, {lost} snapshot losses, {retries} retries");
    }
}
