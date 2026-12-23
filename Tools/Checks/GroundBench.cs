using System;
using System.IO;
using System.Linq;
using System.Diagnostics;
using System.Numerics;
using System.Runtime.InteropServices;
using Minnow;
using static Minnow.Soundings;
using V=System.Numerics.Vector3;

static class GroundBench
{
    sealed class Flat:ISea{public float Height(V p)=>0;}
    static readonly Flat water=new Flat();
    public static Frame Hull(V p,float angle,float speed=0)=>new Frame(p+V.UnitY*.8f,
        Quaternion.CreateFromAxisAngle(V.UnitY,angle*MathF.PI/180),Unit(angle)*speed,V.Zero,p);
    struct Trial
    {
        public int First,Fish,Miss;
        public float Distance,Error,Spare;
        public bool Second,Bend;
    }
    static Trial Run(int seed,int mode)
    {
        var w=new Watch();w.Join(1);w.Join(2);w.EnableGrounds(seed);
        w.Fishing.TripSeed=seed;
        var keys=new Command[6];
        var hull=Hull(Harbor.Berth,0);
        w.Crew[0].Board(Deck.Stations[1].Point);
        keys[0].Panel=(byte)(mode>=2?1:0);
        var trial=new Trial{Error=-1};
        void Step(V p,float angle,float speed)
        {
            var next=Hull(p,angle,speed);
            trial.Distance+=Inlet.Range(hull.Origin,p);
            w.Tick(keys,hull,next,water);
            hull=next;
        }
        int Time()=>w.Fishing.Hold.Clock;
        V boat=Harbor.Berth;
        V goal=Banks.All[0].Point;
        // Scripted flat-water run. Coarse visual sightings are taken once at the
        // start of each approach. No agent reads a school velocity or future state.
        void Sail(V to,float speed,int limit)
        {
            if(!Leg(boat,to))return;
            float angle=Bearing(to-boat);
            while(Inlet.Range(to,boat)>.1f && Time()<limit)
            {
                boat+=Unit(angle)*Math.Min(Inlet.Range(to,boat),speed*.02f);
                Step(boat,angle,speed);
            }
        }
        V Sight()
        {
            var fish=w.Fishing;float distance=80;V dest=goal;
            for(int i=0;i<fish.SchoolCount;i++)
            {
                var c=fish.Centre(i);
                float d=Inlet.Range(c,boat);
                if(d<distance && Leg(boat,c))
                {
                    distance=d;
                    dest=At(MathF.Round(c.X/10)*10,MathF.Round(c.Z/10)*10);
                }
            }
            return dest;
        }
        Sail(At(0,-39),4,15000);
        int tries=0;
        while(Time()<15000 && w.Fishing.Hold.Count<4)
        {
            V aim=mode==0 ? goal:Sight();
            int observed=0;
            if(mode>=2)
            {
                float bearing=Bearing(aim-boat);
                float stop=Math.Max(0,Inlet.Range(aim,boat)-43);
                Sail(boat+Unit(bearing)*stop,2.4f,15000);
                int end=Math.Min(15000,Time()+190);
                while(Time()<end && w.Mate.Display.Focus.Progress!=100)Step(boat,bearing,0);
                var echo=w.Mate.Display.Focus;
                if(echo.Progress==100)
                {
                    aim=echo.Fix;observed=w.Mate.MarkedId;
                    if(mode==3 && Inlet.Range(boat,aim)>24)
                    {
                        int until=Math.Min(15000,Time()+510);
                        while(Time()<until)
                        {
                            float heading=Bearing(aim-boat);
                            var q=boat+Unit(heading)*.029f;
                            if(!InletShore.Open(q,true,7))break;
                            boat=q;Step(boat,heading,1.45f);
                        }
                        echo=w.Mate.Display.Focus;
                        if(echo.Predict(Time(),boat,2.5f,out var lead,out _))
                        {aim=lead;trial.Second=true;observed=w.Mate.MarkedId;}
                    }
                }
            }
            // Put the port socket abeam. Aiming is frozen through the cast.
            V stopAt=aim+At(13.14f,1.5f);
            if(mode>0 || tries==0)Sail(stopAt,2.5f,15000);
            if(Time()>=15000)break;
            if(observed>0 && trial.Error<0)trial.Error=Inlet.Range(aim,w.Grounds.Groups[observed].Center);
            for(int i=0;i<100;i++)Step(boat,0,0);
            w.Crew[1].Board(Deck.Casting(0));w.Crew[1].Yaw=keys[1].Yaw=-90;
            bool Act(FishAction action)=>w.FishRequest(2,action,0,w.Fishing.A.Revision,hull);
            if(w.Fishing.A.Owner==0 && !Act(FishAction.Take))throw new Exception("Take");
            if(!Act(FishAction.Cast))throw new Exception("Cast");
            tries++;
            void Wait(int count){for(int j=0;j<count;j++)Step(boat,0,0);}
            Wait(w.Fishing.A.Timer+14);
            if(w.Fishing.A.Phase!=RodPhase.Dip || !Act(FishAction.Strike))
            {trial.Miss++;Wait(65);continue;}
            while(w.Fishing.A.Phase==RodPhase.Fighting)
            {
                keys[1].Keys=w.Fishing.A.Surge ? Buttons.Ease:Buttons.Reel;
                Wait(1);
            }
            keys[1].Keys=0;
            if(!Act(FishAction.Lift)){trial.Miss++;continue;}
            Wait(53);
            if(!Act(FishAction.GrabFish))throw new Exception("Grab");
            w.Crew[1].Board(At(-.81f,-.35f));
            if(!w.IceOpen)w.Act(1,ActionKey.OpenIce,hull);
            if(Time()>15000)break;
            if(!Act(FishAction.Deposit))throw new Exception("Ice");
            Wait(175);
        }
        var h=w.Fishing.Hold;
        trial.First=h.FirstLanding>15000?0:h.FirstLanding;
        trial.Fish=h.Total;
        Course home=new Course();
        if(!home.Length(boat,out float back,true))
        {
            trial.Bend=true;
            float best=float.MaxValue;
            // Enumerate manual turns on the chart. Never steer the game hull.
            for(int x=-80;x<=160;x+=10)
            for(int z=-100;z<=120;z+=10)
            {
                home.A=At(x,z);home.Count=1;
                if(home.Length(boat,out float via,true))best=Math.Min(via,best);
            }
            back=best;
        }
        trial.Spare=back>=float.MaxValue?-1:1260-300-15-back/2.5f;
        return trial;
    }
    public static void Profile()
    {
        var hull=Hull(At(0,-6),5);
        foreach(int size in new[]{2,4,6})
        foreach(bool moving in new[]{false,true})
        {
            var w=new Watch();var keys=new Command[6];
            for(int i=0;i<size;i++)w.Join((ulong)(i+1));
            if(moving)w.EnableGrounds(83);
            w.Crew[0].Board(Deck.Stations[1].Point);
            keys[0].Panel=1;
            var times=new double[5];
            for(int run=-1;run<5;run++)
            {
                if(moving)w.EnableGrounds(83);
                long begin=Stopwatch.GetTimestamp();
                for(int n=0;n<1000;n++)w.Tick(keys,hull,hull,water);
                double ms=Stopwatch.GetElapsedTime(begin).TotalMilliseconds;
                if(run>=0)times[run]=ms;
            }
            Array.Sort(times);
            Console.WriteLine($"Crew {size} moving {moving}, median {times[2]:F2} us/tick");
        }
    }
    public static void Endurance()
    {
        System.Threading.Tasks.Parallel.For(1,101,new System.Threading.Tasks.ParallelOptions{MaxDegreeOfParallelism=4},seed=>{
            var pop=new Population(seed);
            var samples=new FishSample[32];
            var last=pop.Groups.Select(s=>s.Center).ToArray();
            for(int t=1;t<=Harbor.DayTicks;t++)
            {
                pop.Advance(At(3,40+30*MathF.Sin(t*.001f)),t%6000<900?1:0,0);
                if(t%50!=0)continue;
                for(int i=1;i<pop.Groups.Length;i++)
                {
                    var s=pop.Groups[i];
                    if(!Leg(last[i],s.Center,s.Spread) || Inlet.Range(last[i],s.Center)>4 ||
                        s.Available!=s.Capacity)throw new Exception($"Coast {seed} {i} {t}");
                    last[i]=s.Center;
                    if(t%500!=0)continue;
                    int n=pop.Query(i,t,samples,out _);
                    int shallow=0;
                    for(int j=0;j<n;j++)
                    {
                        var q=samples[j];
                        if(!InletShore.Open(q.Point,true,0)||q.Depth<0 ||q.Depth>=Depth(q.Point))
                            throw new Exception($"Depth {seed} {i} {t} {q.Depth}");
                        if(q.Depth<=2.5f)shallow++;
                    }
                    if(shallow!=s.Feeding)throw new Exception($"Feeding {seed} {i} {t}: {shallow} vs {s.Feeding}");
                }
            }
        });
        Console.WriteLine("PASS 100 complete days, 32 schools each, 1 s sweeps and 10 s depth checks");
    }
    public static void Sweep(string path)
    {
        const int days=100;
        var data=new Trial[4,days];
        using var csv=new StreamWriter(path);
        csv.WriteLine("seed,mode,firstTicks,fish,misses,metres,errorMetres,spareSeconds,lead,bend");
        for(int seed=1;seed<=days;seed++)
        {
            var a=new Population(seed);var first=a.Groups[1];
            V approach=first.Center-V.UnitX*13;
            if(first.Feeding==0 || !Leg(Harbor.Berth,first.Center) || !Leg(first.Center,approach) ||
               !Leg(approach,first.Center) || !Leg(first.Center,Harbor.Berth) || new Population(seed).Groups[1].Center!=first.Center)
                throw new Exception("Starter "+seed);
        }
        Console.WriteLine("PASS  100 reachable starts and replays");
        System.Threading.Tasks.Parallel.For(0,days,new System.Threading.Tasks.ParallelOptions{MaxDegreeOfParallelism=4},j=>{
            for(int mode=0;mode<4;mode++)data[mode,j]=Run(j+1,mode);
        });
        for(int mode=0;mode<4;mode++)
        {
            var runs=Enumerable.Range(0,days).Select(i=>data[mode,i]).ToArray();
            int seed=0;
            foreach(var t in runs)csv.WriteLine(FormattableString.Invariant($"{++seed},{mode},{t.First},{t.Fish},{t.Miss},{t.Distance:F1},{t.Error:F2},{t.Spare:F1},{t.Second},{t.Bend}"));
            float Percent(float[] a,float q)=>a.Length==0?-1:a.OrderBy(v=>v).ElementAt((int)Math.Ceiling(a.Length*q)-1);
            var times=runs.Where(t=>t.First>0).Select(t=>t.First*.02f).ToArray();
            var errors=runs.Where(t=>t.Error>=0).Select(t=>t.Error).ToArray();
            Console.WriteLine($"{mode}: first med {Percent(times,.5f):F2} p90 {Percent(times,.9f):F2} under 5 {times.Length} empty {runs.Count(t=>t.Fish==0)} catch/min {runs.Average(t=>t.Fish)/5:F3} misses {runs.Sum(t=>t.Miss)} dist {runs.Average(t=>t.Distance):F1} error {Percent(errors,.5f):F2} n={errors.Length} spare {runs.Average(t=>t.Spare):F1} blocked {runs.Count(t=>t.Spare<0)} bends {runs.Count(t=>t.Bend)} leads {runs.Count(t=>t.Second)}");
        }
        Console.WriteLine("Slower second "+Enumerable.Range(0,days).Count(i=>data[2,i].First>0 && (data[3,i].First==0||data[3,i].First>data[2,i].First)));
    }
}
