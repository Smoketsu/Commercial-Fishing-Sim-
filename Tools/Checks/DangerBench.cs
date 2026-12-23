using System;
using Minnow;
using System.Numerics;

// Synthetic 10 ms delivery clock. Fixed prepared positions isolate timing,
// grip, exposure and stow state from helm navigation and human reaction.
static class DangerBench
{
    sealed class Water : ISea {public float Height(Vector3 p)=>0;}
    static void Require(bool ok,string what) {if(!ok) throw new Exception(what);}
    public static void Run(int size)
    {
        var rng=new Random(800+size);
        var sea=new Water();
        var hull=new Frame(Vector3.UnitY,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.UnitY);
        int lost=0,total=0,worst=0;
        bool Drop()
        {
            total++;
            if(rng.NextDouble()>=.02) return false;
            lost++;return true;
        }
        for(int run=0;run<20;run++)
        {
            var w=new Watch();
            var cmd=new Command[6];
            for(ulong id=1;id<=(ulong)size;id++) w.Join(id);
            w.StartTrip(run);
            w.Risk.Water.Holes=3;
            w.Crew[0].Board(Deck.Hatch);
            w.Act(0,ActionKey.OpenHatch,hull);
            Require(w.Safety(1,SafetyAction.PumpOn,w.Crew[0].Revision,hull),"Pump failed");
            // Host is the swimmer. The last guest must haul through packet loss.
            ref var swimmer=ref w.Crew[0];
            swimmer.Mode=Mode.Swim;
            swimmer.Pos=new Vector3(0,-1.21f,-20);
            swimmer.Exposed=Danger.Exposure-50;
            w.Line=new Ring{State=RingMode.Floating,Point=swimmer.Pos+Vector3.UnitY*1.3f};
            w.Act(0,ActionKey.Use,hull);
            int guest=size-1;
            w.Crew[guest].Board(new Vector3(1.5f,0,-4.8f));
            var stream=new InputWindow();
            var sent=new Command[600];
            int[] delivery=new int[sent.Length];
            for(int ms=0;ms<9000;ms+=10)
            {
                int seq=ms/20+1;
                if(ms%20==0)
                {
                    sent[seq]=new Command{Seq=seq,Keys=Buttons.Reel};
                    if(!Drop()) delivery[seq]=ms+50;
                }
                if(ms>=50 && (ms-50)%20==0)
                {
                    int received=(ms-50)/20+1;
                    if(delivery[received]==ms)
                        for(int k=Math.Max(1,received-2);k<=received;k++) stream.Push(sent[k]);
                }
                if(ms%20==0)
                {
                    cmd[guest]=stream.Take();
                    w.Tick(cmd,hull,hull,sea);
                    Require(swimmer.Mode!=Mode.Swim && w.Risk.End==Loss.None,"Lost swimmer");
                    // Return snapshot takes the other 50 ms.
                    if(ms%40==0 && !Drop() && swimmer.Mode==Mode.Deck)
                    {worst=Math.Max(worst,ms+50);break;}
                }
            }
            Require(swimmer.Mode==Mode.Deck && swimmer.Pos==Deck.Landing && swimmer.Exposed==0 && w.Line.State==RingMode.Rack &&
                w.Risk.Water.Total>0 && !w.Risk.Water.Sunk,"Bad rescue state");
        }
        Console.WriteLine($"PASS  {size} crew, 20 active-flood hauls, {lost}/{total} synthetic losses, last recovery visible by {worst} ms");
    }
}
