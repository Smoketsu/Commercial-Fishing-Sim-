using System;
using System.Globalization;
using System.Linq;
using System.Numerics;
using Minnow;

// Paired sensitivity study, not a rod or navigation bot. Each day consumes
// the same random draws in every variant, even if the hold fills early.
static class Program
{
    enum Trial { Reference, SlowFishing, FastFishing, SlowIce, EarlyTurn, LateTurn, OneTow, EqualThroughput }
    const int Samples=1000, Seed=71001;
    // Avoid serial correlations between the first draws of adjacent Random seeds.
    static int DaySeed(int run,int day)
    {
        unchecked
        {
            uint x=(uint)(Seed+run*3+day);
            x=(x^(x>>16))*0x7feb352du;
            x=(x^(x>>15))*0x846ca68bu;
            return (int)((x^(x>>16)) & 0x7fffffffu);
        }
    }
    static Frame At(Vector3 p)=>new Frame(p,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
    static readonly Frame Dock=At(Harbor.Berth), Grounds=At(Vector3.Zero);
    static void Require(bool ok) {if(!ok) throw new Exception("Contract invariant failed");}

    // Timings are assumptions in seconds. A successful delivery includes the
    // time spent on misses. The single tub blocks deliveries while packing.
    static Fishery Day(int n,int run,int day,Trial trial,out int arrival)
    {
        var rng=new Random(DaySeed(run,day));
        double Draw(double low,double high)=>low+(high-low)*rng.NextDouble();
        double time=Draw(70,150),home=Draw(80,160),pace=Draw(.70,1.35);
        int cutoff=trial==Trial.LateTurn ? 1160:trial==Trial.EarlyTurn ? 1080:1110;
        double scale=trial==Trial.EqualThroughput ? 1.36:1+.18*(n-2);
        double interval=60*pace/scale;
        if(trial==Trial.SlowFishing) interval*=1.25;
        if(trial==Trial.FastFishing) interval*=.75;
        var state=new Fishery();
        ref var h=ref state.Hold;
        int Tick(double seconds)=>(int)Math.Round(seconds*50);
        while(h.Room)
        {
            double next=time+interval*Draw(.45,1.55);
            if(next>cutoff) break;
            time=next;
            h.Clock=Tick(time);
            h.Land();
            if(h.Count<4) continue;
            double ice=time+Draw(5,15)+(trial==Trial.SlowIce ? 90:0);
            if(ice+10>cutoff) break;
            h.Clock=Tick(ice);h.FrozenCents=h.CurrentCents;
            time=ice+10;
            h.Latch();
        }
        double turn=h.Slots==6 ? time:cutoff;
        if(trial==Trial.OneTow) home=day==1 ? 1261:Math.Min(140,home);
        arrival=Math.Min(Harbor.DayTicks,Tick(turn+home));
        h.Clock=arrival;
        Require(h.Total<=24 && h.Slots<=6);
        return state;
    }

    static void Sweep(Trial trial,int n)
    {
        int[] bank=new int[Samples];
        int cleared=0,tows=0,clean=0,cleanWins=0,full=0,fish=0,gross=0,gradeLoss=0;
        var ids=Enumerable.Range(1,n).Select(i=>new Guid(i,0,0,new byte[8])).ToArray();
        var zero=new int[n];
        for(int run=0;run<Samples;run++)
        {
            int lost=0;
            var p=new Payday(new Company(),_=>{},Seed+run);
            for(int seat=0;seat<n;seat++)
                Require(p.Join(ids[seat],"Crew "+seat,(ulong)seat+1)==seat);
            for(int day=0;day<3;day++)
            {
                Require(p.Depart(1,p.Book.Revision));
                var state=Day(n,run,day,trial,out int arrival);
                var h=state.Hold;
                fish+=h.Total;
                if(h.Total==24) full++;
                gradeLoss+=2500*h.Total-h.StoredCents-h.CurrentCents;
                p.Observe(Grounds);
                // Actual host clock and expiry. The synthetic hold has already
                // been aged to the time the sale or tow is processed.
                for(int i=0;i<arrival;i++) p.Tick(state);
                if(arrival<Harbor.DayTicks)
                {
                    Require(p.SetLines(1,p.Book.Generation,p.Book.Lines,Dock,true));
                    Require(p.Bell(2,p.Book.Generation,p.Book.Lines,Dock,state));
                }
                else lost++;
                var d=p.Book.Last;
                Require(d.Late==(arrival==Harbor.DayTicks) && d.Ticks==arrival && d.Credit<=600);
                Require(p.Pay(1,p.Book.Revision,zero));
            }
            var b=p.Book;
            Require(b.Finished && b.Target==Harbor.Target(n) && b.Cash-200==b.Days.Sum(d=>d.Gross));
            bank[run]=b.Banked;
            bool win=b.Stage==TripStage.Cleared;
            Require(win==(b.Banked>=b.Target) && b.Banked<=1800);
            if(win) cleared++;
            if(lost==0) {clean++;if(win) cleanWins++;}
            if(lost>0) Require(b.Banked<=1200);
            if(trial==Trial.OneTow) Require(lost==1);
            gross+=b.Cash-200;
            tows+=lost;
        }
        Array.Sort(bank);
        double Avg(int x)=>x/(double)Samples;
        int P(int q)=>bank[Samples*q/100-1];
        Console.WriteLine($"{trial},{n},{Harbor.Target(n)},{Samples},{cleared},{Avg(cleared)*100:F1},{bank.Average():F2},{P(10)},{P(50)},{P(90)},{Avg(gross):F2},{Avg(fish):F2},{Avg(gradeLoss)/100:F2},{full},{tows},{clean},{cleanWins}");
    }
    static void Main()
    {
        CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
        Require(Enumerable.Range(0,Samples*3).Select(i=>DaySeed(i/3,i%3)).Distinct().Count()==Samples*3);
        Console.WriteLine("scenario,crew,quota,contracts,clears,clear_pct,mean_credit,p10_credit,p50_credit,p90_credit,mean_sales,mean_fish,mean_grade_loss,full_days,tow_days,no_tow_contracts,no_tow_clears");
        foreach(Trial trial in Enum.GetValues(typeof(Trial)))
            for(int n=2;n<=6;n++) Sweep(trial,n);
    }
}
