using System;
using Minnow;
using static Minnow.BellWater;
using static System.MathF;

partial class Bench
{
    static void FogTrial()
    {
        var report=new BellReport();
        var trip=new BellTrip(83);
        var boat=Harbor.Berth;
        Check(trip.Route(1,false,boat),"load practice route");
        var state=trip.Nav.Display;
        state.Tick=500;
        Check(!report.Valid(state,boat)&&!report.ReadBack(state,boat),"no call");
        Check(report.Send(state,boat)&&report.Line(state,boat).Contains("048°"),"mate call");
        Check(report.ReadBack(state,boat)&&!report.ReadBack(state,boat),"read once");
        state.Tick+=499;
        Check(report.Valid(state,boat),"age 9.98");
        state.Tick++;
        Check(!report.Valid(state,boat)&&!report.ReadBack(state,boat),"age 10");
        Check(report.Send(state,boat),"repeat");state.Revision++;
        Check(!report.Valid(state,boat),"plot edit");
        state.A=new Echo{Number=9,Seen=state.Tick,Passes=1,Layer=8,Lower=65,Progress=100};
        bool IncludesEcho()=>report.Send(state,boat)&&report.Line(state,boat).Contains("T9");
        Check(!IncludesEcho(),"no premature ID");
        state.A.Passes=2;
        Check(IncludesEcho(),"two fixes");
        state.A.Conflict=1;
        Check(!IncludesEcho(),"crossing echoes");
        state.A.Conflict=0;state.A.Seen--;
        Check(!IncludesEcho(),"stale echo");
        state.Route.A=Reef;
        Check(!report.Send(state,boat)&&report.Line(state,boat)=="","blocked leg clears prior report");
        state.Route=default;
        Check(!report.Send(state,boat),"empty plot");
        Check(BellFog.Density(boat)==0&&BellFog.Density(P(760,635))==1,"clear berth and dense bank");
        Check(BellFog.Contrast(250,0)>.75f&&BellFog.Contrast(250,1)<.002f,"fade");
        Check(BellFog.Contrast(49,BellFog.Density(P(990,700)))>.5f,"paired mark");
        float prev=0;
        for(int i=0;i<=20000;i++)
        {
            float b=BellFog.Density(P(.1f*i,670));
            Check(b>=0&&b<=1&&Abs(b-prev)<.0053f,"field continuity");
            prev=b;
        }
        Console.WriteLine("PASS fog profile, 20,001 positions, report expiry, plot edits, readback, blocked legs and echo quality");
    }
}
