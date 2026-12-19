using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

// Synthetic messages only. A dropped reliable operation retries after 100 ms.
// Snapshots have no retry. Force a duplicate to arrive after the first release.
static class ClaimBench
{
    sealed class Water : ISea { public float Height(Vector3 point)=>0; }

    public static void Run(int size)
    {
        var rng=new Random(301+size);
        var host=new Watch();
        var water=new Water();
        var frame=new Frame(Vector3.UnitY*.8f,Quaternion.Identity,Vector3.UnitZ*2,Vector3.UnitY*.09f,Vector3.UnitY*.8f);
        var inputs=new Command[6];
        var copies=new Tote[size];
        var events=new PriorityQueue<Action,int>();
        int clock=0,claims=0,sent=0,lost=0;
        bool Drop()
        {
            sent++;
            if(rng.NextDouble()>=.02) return false;
            lost++;return true;
        }
        void Reliable(Action op,int delay)
        {
            while(Drop()) delay+=100;
            events.Enqueue(op,clock+delay);
        }
        void Advance(int duration)
        {
            int end=clock+duration;
            for(;clock<end;clock+=10)
            {
                while(events.TryPeek(out _,out int when) && when<=clock) events.Dequeue()();
                if(clock%20==0)
                {
                    var next=frame.Advance(Motor.Dt);
                    host.Tick(inputs,frame,next,water);
                    frame=next;
                }
                if(clock%40!=0) continue;
                for(int j=0;j<size;j++)
                {
                    if(Drop()) continue;
                    int slot=j;var state=host.Box;
                    events.Enqueue(()=>copies[slot]=state,clock+50);
                }
            }
        }
        for(int i=0;i<size;i++)
        {
            host.Join((ulong)i+1);
            host.Crew[i].Board(new Vector3(Tote.Home.X,0,Tote.Home.Z+.9f));
            inputs[i].Yaw=180;
        }
        void Agree(ToteMode expected)
        {
            if(host.Box.Mode!=expected) throw new Exception("Wrong authoritative state");
            foreach(var copy in copies)
                if(copy.Revision!=host.Box.Revision || copy.Mode!=expected || copy.Owner!=host.Box.Owner)
                    throw new Exception("Replica failed to converge");
        }
        for(int trial=0;trial<20;trial++)
        {
            host.Box.Restore();Advance(250);Agree(ToteMode.Deck);
            for(int j=0;j<size;j++)
            {
                ulong client=(ulong)j+1;
                int revision=copies[j].Revision;
                void Take(){if(host.HandleTote(client,ToteAction.Take,revision,frame)) claims++;}
                Reliable(Take,50);
                Reliable(Take,1300);
            }
            Advance(320);Agree(ToteMode.Held);
            var winner=host.Box.Owner;
            int ticket=host.Box.Revision;
            Reliable(()=>host.HandleTote(winner,ToteAction.Drop,ticket,frame),50);
            Advance(1550);Agree(ToteMode.Deck);
            if(host.Box.Owner!=0 || claims!=trial+1) throw new Exception("Stale claim or extra owner");
        }
        Console.WriteLine($"PASS  {size} contenders  {claims}/20 single winners, all replicas converged, {lost}/{sent} messages lost");
    }
}
