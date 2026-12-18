using System;
using System.Numerics;
using Minnow;

// Sample every rail, both baits and different cast times through the real host loop.
// Compare the received bite plan with a late reader who missed all the approach frames.
static class FeedingBench
{
    sealed class Sea : ISea { public float Height(Vector3 p)=>0; }
    public static void Run()
    {
        var f=new Frame(Vector3.UnitY*.8f,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
        var sea=new Sea();
        int[] styles=new int[3];
        int[] low={999,999},high={0,0};
        int landed=0;
        for(int rail=0;rail<6;rail++)
        for(int bait=0;bait<2;bait++)
        for(int j=0;j<12;j++)
        {
            var host=new Watch();
            host.Reset();host.Join(1);host.Join(2);
            var keys=new Command[6];
            for(int i=0;i<2;i++)
            {
                host.Crew[i].Board(Deck.Casting(rail));
                host.Crew[i].Yaw=keys[i].Yaw=rail<3 ? -90:90;
            }
            Rod Read()=>host.Fishing.At(rail);
            void Check(bool ok)
            {
                if(!ok) throw new Exception($"Feeding rail {rail}, bait {bait}, offset {j} at {host.Fishing.Hold.Clock}");
            }
            void Send(ulong who,FishAction action)=>Check(host.FishRequest(who,action,rail,Read().Revision,f));
            void Tick()=>host.Tick(keys,f,f,sea);
            for(int k=0;k<j*23;k++) Tick();
            Send(1,FishAction.Take);
            if(bait!=0) Send(1,FishAction.Bait);
            Send(1,FishAction.Cast);
            var plan=Read();
            styles[(int)plan.Style]++;
            low[bait]=Math.Min(low[bait],plan.Timer);
            high[bait]=Math.Max(high[bait],plan.Timer);
            for(int k=0;k<plan.Timer;k++)
            {
                if(k==plan.Timer*3/4)
                {
                    Send(2,FishAction.Take);
                    Send(1,FishAction.Accept);
                    var late=new RailPlayback();
                    late.Sample(Read(),rail,host.Fishing.Hold.Clock,.02f,true,false);
                    Check(Read().Owner==2 && Read().Style==plan.Style && Read().Fish==0 &&
                        Math.Abs(late.Age-k*Motor.Dt)<.001f);
                }
                Check(Read().Phase==RodPhase.Waiting);
                Tick();
            }
            Check(Read().Phase==RodPhase.Dip && Read().Timer==plan.BiteTicks);
            Send(2,FishAction.Strike);
            for(int k=0;k<1200 && Read().Phase==RodPhase.Fighting;k++)
            {
                keys[1].Keys=Read().Surge ? Buttons.Ease:Buttons.Reel;
                Tick();
            }
            Send(2,FishAction.Lift);
            for(int k=0;k<53;k++) Tick();
            Send(1,FishAction.GrabFish);
            host.Crew[0].Board(new Vector3(-.81f,0,-.35f));
            host.Act(0,ActionKey.OpenIce,f);
            Send(1,FishAction.Deposit);
            Check(host.Fishing.Hold.Total==1 && host.Fishing.Group(rail/3).Loss==70);
            landed++;
        }
        if(Array.IndexOf(styles,0)>=0) throw new Exception("Unexercised approach");
        Console.WriteLine($"PASS  {landed} pre-bite transfers and landings. Direct {styles[0]}, taps {styles[1]}, circle {styles[2]}. First strip {low[0]*.02:F2}–{high[0]*.02:F2}s, jig {low[1]*.02:F2}–{high[1]*.02:F2}s");
    }
}
