using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

static class LadderLinkBench
{
    // Direct ladder returns under delayed guest observations and input, without a ring.
    // Prescribed one m/s approach in an oblique wave field. Use retries are intentional.
    public static void Run(int size)
    {
        var watch=new Watch();
        var commands=new Command[6];
        for(int i=0;i<size;i++)watch.Join((ulong)i+1);
        var wave=new OceanBench.Waves{Amplitude=.4f,Course=.75f};
        var rng=new Random(940+size);
        int now=0,lost=0,sent=0,worst=0;
        bool Deliver(){sent++;if(rng.NextDouble()>=.02)return true;lost++;return false;}
        Frame Pose(int ms)
        {
            float t=ms*.001f;
            var p=new Vector3(0,.8f+.18f*MathF.Sin(t),t);
            return new Frame(p,Quaternion.CreateFromYawPitchRoll(0,.03f*MathF.Sin(t),.08f*MathF.Sin(2*t)),
                new Vector3(0,.18f*MathF.Cos(t),1),new Vector3(.03f*MathF.Cos(t),0,.16f*MathF.Cos(2*t)),p);
        }
        for(int cycle=0;cycle<20;cycle++)
        {
            int slot=1+cycle%(size-1),start=now;
            watch.Crew[slot].Board(Deck.Landing);
            var events=new PriorityQueue<Action,int>();
            bool swam=false,climbed=false,done=false;
            Mode seen=Mode.Deck;
            for(;now-start<14000;now+=10)
            {
                while(events.TryPeek(out _,out int time)&&time<=now)events.Dequeue()();
                if(now%20!=0)continue;
                wave.Time=now*.001f;
                watch.Tick(commands,Pose(now-20),Pose(now),wave);
                var mode=watch.Crew[slot].Mode;
                if(mode==Mode.Swim)swam=true;
                if(mode==Mode.Climbing)climbed=true;
                if(now%40==0 && Deliver())events.Enqueue(()=>seen=mode,now+50);
                if(swam && climbed && seen==Mode.Deck && mode==Mode.Deck)
                {
                    done=true;worst=Math.Max(worst,now-start);now+=20;break;
                }
                var input=seen==Mode.Swim?new Command{Z=1,Keys=Buttons.Sprint}:
                    seen==Mode.Deck && !climbed?new Command{Z=-1}:default;
                if(Deliver())events.Enqueue(()=>commands[slot]=input,now+50);
                if(seen==Mode.Swim && now%100==0 && Deliver())
                    events.Enqueue(()=>watch.Act(slot,ActionKey.Use,Pose(now)),now+50);
            }
            if(!done || watch.Crew[0].Pos!=Deck.Spawn(0))throw new Exception($"Ladder {size}/{cycle}");
            commands[slot]=default;
            watch.Crew[slot].Board(Deck.Spawn(slot));
        }
        Console.WriteLine($"PASS  {size} crew, 20 linked ladder cycles, {lost}/{sent} losses, worst {worst} ms");
    }
}
