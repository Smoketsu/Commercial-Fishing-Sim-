using System;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Runtime.InteropServices;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using Minnow;
using static Minnow.Soundings;

// Real loopback UDP for the unmanaged plot payload. Fixed delay and independent
// loss are injected locally. No NGO, graphics, transport framing or prediction.
static class GroundLink
{
    public static void Run()
    {
        foreach(int size in new[]{2,4,6})Probe(size);
    }
    static void Probe(int size)
    {
        int count=size-1;
        var live=new PlotState[count];
        var client=new UdpClient[count];
        var host=new UdpClient[count];
        var latency=new List<double>();
        var pop=new Population(83);
        var mate=new Navigator();
        int sent=0,up=0,down=0,rejected=0;
        var rng=new Random(819+size);
        var clock=Stopwatch.StartNew();
        var sentAt=new Dictionary<int,double>();
        var queue=new PriorityQueue<(int i,bool back,byte[] bytes),double>();
        double Now()=>clock.Elapsed.TotalMilliseconds;
        var f=GroundBench.Hull(At(0,-5),10);
        for(int i=0;i<count;i++)
        {
            host[i]=new UdpClient(new IPEndPoint(IPAddress.Loopback,0));
            client[i]=new UdpClient(new IPEndPoint(IPAddress.Loopback,0));
            client[i].Connect((IPEndPoint)host[i].Client.LocalEndPoint);
            host[i].Connect((IPEndPoint)client[i].Client.LocalEndPoint);
        }
        int step=0;
        PlotState final=default;
        while(Now()<12350)
        {
            if(step<60 && Now()>=step*200)
            {
                for(int n=0;n<10;n++){pop.Advance(f.Origin,0,0);mate.Scan(pop,f,1,0,0,0);}
                var state=mate.Display;
                if(step==18 || step==30 || step==40)
                {
                    var verb=step==18?Plot.Mark:step==30?Plot.Add:Plot.Revise;
                    if(!mate.Edit(verb,0,At(12,step),state.Revision,state.Lease,state.Focus.Number,f))throw new Exception("Edit");
                    if(mate.Edit(verb,0,At(0,0),state.Revision,state.Lease,state.Focus.Number,f))throw new Exception("Replay");
                }
                state=mate.Display;state.Epoch=7;final=state;
                var bytes=new byte[Marshal.SizeOf<PlotState>()];
                MemoryMarshal.Write(bytes,in state);
                sentAt[step]=Now();
                for(int i=0;i<count;i++)
                {
                    if(step==23)live[i]=default; // reconnect after mark
                    sent++;
                    if(rng.NextDouble()<.02){down++;continue;}
                    queue.Enqueue((i,false,bytes),Now()+50+(step==39?320:0));
                }
                step++;
            }
            while(queue.TryPeek(out _,out double due) && due<=Now())
            {
                var job=queue.Dequeue();int i=job.i;
                var sender=job.back?client[i]:host[i];
                var receiver=job.back?host[i]:client[i];
                sender.Send(job.bytes,job.bytes.Length);
                IPEndPoint remote=null;
                var received=receiver.Receive(ref remote);
                if(job.back){latency.Add(Now()-sentAt[BitConverter.ToInt32(received)]);continue;}
                var p=MemoryMarshal.Read<PlotState>(received);
                if(p.NewerThan(live[i],7))live[i]=p;else rejected++;
                if(rng.NextDouble()<.02){up++;continue;}
                queue.Enqueue((i,true,BitConverter.GetBytes(p.Tick/10-1)),Now()+50);
            }
            Thread.Sleep(1);
        }
        for(int i=0;i<count;i++)
        {
            if(live[i].MarkNumber==0 || live[i].Route.A!=final.Route.A || live[i].Revision!=final.Revision ||
                live[i].Focus.Number!=final.Focus.Number || final.Tick-live[i].Tick>20 ||
                live[i].Recent!=final.Recent || live[i].Deep!=final.Deep)throw new Exception("State disagreement");
            client[i].Dispose();host[i].Dispose();
        }
        latency.Sort();
        Console.WriteLine($"PASS {size} crew {sent} images of {Marshal.SizeOf<PlotState>()} B. Down {down}, up {up}, stale {rejected}, RTT median {latency[latency.Count/2]:F2} p95 {latency[(int)(latency.Count*.95)]:F2} ms, revision {final.Revision}.");
    }
}
