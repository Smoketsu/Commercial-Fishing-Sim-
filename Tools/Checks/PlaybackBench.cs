using System;
using System.Collections.Generic;
using Minnow;

// Measures how evenly a guest sees the boat move, as it was drawn before Playback and with it. No Unity.
// The host makes 50 ticks a second, but only on its frames, and sends every second one. The guest reads them on its own frames.
static class PlaybackBench
{
    const double Speed=6.5;                                    // Boat speed, m/s.
    static double Place(double t)=>Speed*t;                    // Boat along its course at host time t, metres.
    static double Height(double t)=>.8*Math.Sin(2*Math.PI*t/5);// Boat on a storm swell, metres.

    // Results of one run. Off: distance of a frame's step from what the boat sailed in that time, cm.
    // Rough: seconds from the trouble at t=20 to the last step more than 3 cm off.
    sealed record Result(double Off95,double OffWorst,double Lag,double Wrong,double Longest,double Rough);

    // host, guest: frames a second. delay, spread: network time and how much it varies, seconds. loss: share lost.
    // gap: seconds at t=20 without any update. smooth: use Playback.
    // freeze: seconds the host stands still at t=20, which its clock loses for good. nap: the same for the guest's screen, which misses them.
    static Result Drive(double host,double guest,double delay,double spread,double loss,double gap,double freeze,double nap,bool smooth)
    {
        var rng=new Random(40);
        var air=new List<(double Due,int Tick)>();             // Updates on their way.
        int tick=0;
        for(int f=0;f/host<60;f++)
            for(double t=f/host;(tick+1)*.02<=(t<20?t:t-freeze);)
            {
                if(t>20 && t<20+freeze)break;
                tick++;
                if(tick%2!=0)continue;
                bool dropped=rng.NextDouble()<loss;
                double due=t+delay+spread*rng.NextDouble();
                if(!dropped && !(t>20 && t<20+gap))air.Add((due,tick));
            }
        air.Sort();
        var clock=new Playback<(double X,double Y)>();
        int older=0,latest=0,next=0;                           // Newest two ticks, and the next update to read.
        double received=0,was=double.NaN,lag=0,wrong=0,still=0,longest=0,rough=0,last=0; // last: Playback's tick a frame earlier.
        var off=new List<double>();
        for(int f=0;f/guest<59;f++)
        {
            double now=f/guest+.0031;
            if(now>20 && now<20+nap)continue;
            for(;next<air.Count && air[next].Due<=now;next++)
            {
                int got=air[next].Tick;
                if(got<=latest)continue;
                clock.Arrive(got,(Place(got*.02),Height(got*.02)),now,latest==0);
                older=latest;latest=got;received=now;
            }
            if(older==0)continue;
            double x,y,shown;                                  // Boat as drawn, and the host time that is.
            if(smooth)
            {
                var (a,b,share)=clock.Show(now);
                if(clock.Tick<last)throw new Exception("The clock runs back");
                last=clock.Tick;
                x=a.X+(b.X-a.X)*share;y=a.Y+(b.Y-a.Y)*share;shown=clock.Tick*.02;
            }
            else
            {
                double share=Math.Clamp((now-received)/((latest-older)*.02),0,1);
                shown=(older+(latest-older)*share)*.02;
                x=Place(older*.02)+(Place(latest*.02)-Place(older*.02))*share;
                y=Height(older*.02)+(Height(latest*.02)-Height(older*.02))*share;
            }
            double step=x-was;was=x;
            if(now<5)continue;                                 // Settling in.
            if(step<-1e-6 && smooth)throw new Exception("The boat jumps back");
            still=step<.01*Speed/guest?still+1/guest:0;longest=Math.Max(longest,still);
            off.Add(Math.Abs(step-Speed/guest)*100);
            if(now>20 && off[^1]>3)rough=now-20-freeze-nap;
            lag+=now-(now<20?0:freeze)-shown;wrong=Math.Max(wrong,Math.Abs(y-Height(shown))*100);
        }
        off.Sort();
        return new Result(off[(int)(off.Count*.95)],off[^1],lag/off.Count*1000,wrong,longest,rough);
    }

    // A new trip shows at once and never as a slide from the old place. A rescue scene draws nothing for 20 s, then motion is even at once.
    static void Cuts()
    {
        var clock=new Playback<double>();
        double was=0;                                          // Last place drawn, metres.
        for(int f=0;f<3000;f++)                                // 60 a second. Updates arrive on the first frame after each 40 ms.
        {
            double now=100+f/60d;                              // The guest's clock is not the host's.
            int tick=2*(int)(f/60d*25)+2,before=2*(int)((f-1)/60d*25)+2;
            bool trip=tick>=1000,scene=f>=1800;                // New trip at 20 s, 5 km away. Scene from 25 s until it.
            if(f==0 || tick!=before)clock.Arrive(tick,trip?5000+tick*.13:tick*.13,now,f==0 || trip && before<1000);
            if(scene && f<2900)continue;
            var (a,b,share)=clock.Show(now);
            double x=a+(b-a)*share;
            if(x>200 && x<5000)throw new Exception("Slid between two trips");
            if(f>60 && Math.Abs(x-was)<1 && Math.Abs(x-was-6.5/60)>.02 && f>1300)throw new Exception($"Uneven after a cut: {x-was:F3} m at frame {f}");
            was=x;
        }
    }

    // Two odd starts. A guest whose clock matches the host's still waits a moment, and a frame of 2 s never turns the clock back.
    static void Starts()
    {
        var match=new Playback<double>();match.Arrive(100,0,2,true);
        if(!(match.Tick<99))throw new Exception("No delay for a guest whose clock matches the host's");
        var hang=new Playback<double>();hang.Arrive(100,0,100,true);hang.Show(100.21);
        hang.Arrive(218,0,102.21,false);hang.Arrive(220,0,102.21,false);
        double was=0;                                          // Clock one frame earlier, ticks.
        for(double now=102.21;now<104;now+=1/60d)
        {
            hang.Show(now);
            if(hang.Tick<was)throw new Exception("The clock runs back after a long frame");
            was=hang.Tick;
        }
    }

    public static void Run()
    {
        Cuts();Starts();
        foreach(var (name,host,guest,delay,spread,loss,gap,freeze,nap) in new[]{
            ("same PC",60d,60d,.001,.001,0d,0d,0d,0d),("same PC, 59 and 61 fps",59,61,.001,.001,0,0,0,0),("fast guest",60,144,.001,.001,0,0,0,0),
            ("slow guest",60,30,.001,.001,0,0,0,0),("good link",60,60,.03,.01,0,0,0,0),("poor link",60,60,.05,.06,.03,0,0,0),
            ("half a second lost",60,60,.03,.01,0,.5,0,0),
            ("host loses 0.2 s",60,60,.03,.01,0,0,.2,0),("host loses 0.5 s",60,60,.03,.01,0,0,.5,0),("host loses 1 s",60,60,.03,.01,0,0,1,0),
            ("guest hangs 2 s",60,60,.03,.01,0,0,0,2)})
        {
            var before=Drive(host,guest,delay,spread,loss,gap,freeze,nap,false);
            var after=Drive(host,guest,delay,spread,loss,gap,freeze,nap,true);
            if(after.Off95>.5 || after.Lag>before.Lag+10 || after.Wrong>2 || loss+gap+freeze+nap==0 && after.OffWorst>.5 || loss==0 && after.Rough>1)
                throw new Exception("Uneven or late playback: "+name+" "+after);
            Console.WriteLine($"PASS  {name,-24} step {Speed/guest*100,5:F1} cm, 95% within {before.Off95,5:F1} -> {after.Off95,4:F1} cm, worst {before.OffWorst,5:F1} -> {after.OffWorst,5:F1} cm, "+
                $"behind host {before.Lag,3:F0} -> {after.Lag,3:F0} ms, height wrong by {after.Wrong:F1} cm, longest stop {before.Longest*1000:F0} -> {after.Longest*1000:F0} ms, rough for {after.Rough:F1} s");
        }
    }
}
