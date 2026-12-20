using System;
using Minnow;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
partial class Bench
{
    // Discrete-event unit test for 5 Hz replaceable display baselines only. No network I/O.
    static void Replay()
    {
        foreach(int seats in new[]{2,4,6})
        {
            var trip=new BellTrip(83);trip.Route(1,false,Harbor.Berth);
            var plot=trip.Nav;plot.Display.Epoch=83;
            var rx=new PlotState[seats-1];
            int drops=0,stale=0;
            V origin=trip.Sea.Groups[2].Center;
            for(int k=0;k<100;k++)
            {
                for(int i=0;i<10;i++)
                {
                    var f=F(origin-V.UnitZ*(43-(k*10+i)*.03f),0,1.5f);
                    trip.Step(f,k<25?(ulong)seats:1);
                    if(k==20&&i==9)Check(trip.PlotAt(Plot.Mark,f),"shared fix");
                }
                var pkt=plot.Display;
                for(int i=0;i<rx.Length;i++)
                {
                    if(k==65)rx[i]=default;
                    if((k+11*i)%50==7){drops++;continue;}
                    // The same 50 ms one-way offset on every baseline preserves order.
                    // Inject an extra delayed copy after a fresher baseline for each peer.
                    var previous=rx[i];
                    if(pkt.NewerThan(previous,83))rx[i]=pkt;
                    if(k==87&&!previous.NewerThan(rx[i],83))stale++;
                }
            }
            foreach(var p in rx)
                Check(p.Tick==1000&&p.MarkNumber>0&&p.Route.Count==3&&!p.NewerThan(default,84),"rejoin/epoch");
            Check(drops==2*rx.Length&&stale==rx.Length,"delivery");
            for(int j=0;j<6100;j++)trip.Step(F(Harbor.Berth),1);
            Check(plot.Display.MarkNumber==0&&plot.Display.Focus.Number==0,"expiry");
            Console.WriteLine($"PASS {seats} synthetic seats, {drops}/{100*rx.Length} display packets dropped, {stale} delayed copies rejected, rejoin, epoch and expiry");
        }
    }
}
