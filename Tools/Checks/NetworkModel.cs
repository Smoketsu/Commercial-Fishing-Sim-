using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

// Exercise the game's input window and reconciliation rules on a synthetic clock.
// This has no Unity transport, physics or game object lifecycle.
static class NetworkModel
{
    sealed class Water : ISea { public float Height(Vector3 p)=>0; }
    public static void Run()
    {
        var rng=new Random(528);
        var sea=new Water();
        var hull=new Frame(Vector3.Zero,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
        var queue=new InputWindow();
        var cmds=new Command[30100];
        var upstream=new Queue<int>();
        var downstream=new Queue<(int time,Sailor state)>();
        Sailor host=default,guest=default;
        host.Board(new Vector3(0,0,-2));
        guest=host;
        int lost=0,total=0;
        float max=0;
        bool Send() {total++;if(rng.NextDouble()>=.02)return true;lost++;return false;}
        for(int t=0;t<=600300;t+=10)
        {
            if(t%20==0 && t<600000)
            {
                int n=t/20+1;
                var c=cmds[n]=new Command{Seq=n,X=n%40<20 ? .8f:-.8f};
                Motor.Step(ref guest,c,hull,hull,sea,0);
                if(Send()) upstream.Enqueue(n);
            }
            while(upstream.Count>0 && (upstream.Peek()-1)*20+50<=t)
            {
                int n=upstream.Dequeue();
                for(int p=Math.Max(1,n-2);p<=n;p++) queue.Push(cmds[p]);
            }
            if(t%20==10)
            {
                Command c=queue.Take();
                if(c.Seq>0) host.Ack=c.Seq;
                Motor.Step(ref host,c,hull,hull,sea,0);
                if(t%40==10 && Send()) downstream.Enqueue((t+50,host));
            }
            while(downstream.Count>0 && downstream.Peek().time<=t)
            {
                Sailor prev=guest;
                guest=downstream.Dequeue().state;
                for(int i=guest.Ack+1;i<=Math.Min(30000,t/20+1);i++) Motor.Step(ref guest,cmds[i],hull,hull,sea,0);
                max=MathF.Max(max,Vector3.Distance(prev.Pos,guest.Pos));
            }
        }
        if(guest.Ack!=host.Ack || Vector3.Distance(host.Pos,guest.Pos)>.0001f || max>.4f)
            throw new Exception("Unresolved correction");
        Console.WriteLine($"PASS  Synthetic link  lost {lost}/{total}, max correction {max:F3} m, final error {Vector3.Distance(host.Pos,guest.Pos):F4} m");
    }
}
