using System;
using System.Collections.Generic;
using System.Numerics;
using Minnow;

// Synthetic 50 ms per leg, 2% independent loss. All decisions use received
// copies. Retry dropped intents, duplicate stale lifts and lose some controls.
static class AnglingBench
{
    sealed class Sea : ISea { public float Height(Vector3 p)=>.11f*MathF.Sin(p.X); }
    public static void Run(int size)
    {
        var host=new Watch();
        var sea=new Sea();
        var f=new Frame(Vector3.UnitY*.8f,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.UnitY*.8f);
        var keys=new Command[6];
        var copies=new Fishery[size];
        var pending=new PriorityQueue<Action,int>();
        var rng=new Random(627+size);
        int clock=0,sent=0,lost=0,slowest=0;
        bool Drop()
        {
            sent++;
            if(rng.NextDouble()>=.02) return false;
            lost++;return true;
        }
        void Request(int i,FishAction action,int delay=50)
        {
            int rev=copies[i].A.Revision;
            while(Drop()) delay+=100;
            pending.Enqueue(()=>host.FishRequest((ulong)i+1,action,0,rev,f),clock+delay);
        }
        void Advance(int duration)
        {
            for(int end=clock+duration;clock<end;clock+=10)
            {
                while(pending.TryPeek(out _,out int when) && when<=clock) pending.Dequeue()();
                if(clock%20!=0) continue;
                for(int i=0;i<size;i++)
                {
                    int slot=i;
                    var rod=copies[i].A;
                    var button=rod.Owner==(ulong)i+1 && rod.Phase==RodPhase.Fighting ?
                        (rod.Surge ? Buttons.Ease : Buttons.Reel) : (Buttons)0;
                    if(!Drop()) pending.Enqueue(()=>keys[slot].Keys=button,clock+50);
                }
                host.Tick(keys,f,f,sea);
                if(clock%40!=0) continue;
                for(int i=0;i<size;i++)
                {
                    if(Drop()) continue;
                    int slot=i;var snapshot=host.Fishing;
                    pending.Enqueue(()=>copies[slot]=snapshot,clock+50);
                }
            }
        }
        void Require(bool value,string step)
        {
            if(!value) throw new Exception($"Angling {size} at {clock} ms failed at {step}");
        }
        for(int i=0;i<size;i++) {host.Join((ulong)i+1);keys[i].Yaw=-90;}
        for(int run=0;run<20;run++)
        {
            host.Reset();
            while(RodFish.Sort(Region.Now.Id,host.Fishing.TripSeed,run+1,false,20)!=0 || RodFish.Sort(Region.Now.Id,host.Fishing.TripSeed,run+1,false,40)!=0)host.Fishing.TripSeed++; // A mackerel, because these players do not pump.
            for(int i=0;i<size;i++) host.Crew[i].Board(Deck.Casting(0));
            Advance(360);
            Request(0,FishAction.Take);Advance(500);
            Request(0,FishAction.Cast);Advance(3650);
            Require(copies[0].A.Phase==RodPhase.Dip,"bite");
            Request(0,FishAction.Strike);Advance(500);
            int id=copies[0].A.Fish;
            Require(id!=0,"strike");
            for(int i=1;i<size;i++) Request(i,FishAction.Take);
            Advance(400);
            ulong winner=copies[0].A.Challenger;
            Require(winner>1,"challenge");
            Request(0,FishAction.Accept);Advance(500);
            foreach(var c in copies) Require(c.A.Owner==winner && c.A.Fish==id,"handoff");
            for(int j=0;j<350 && copies[(int)winner-1].A.Phase==RodPhase.Fighting;j++) Advance(50);
            Require(host.Fishing.A.Phase==RodPhase.Alongside,"reel");
            for(int i=0;i<size;i++) {Request(i,FishAction.Lift); Request(i,FishAction.Lift,420);}
            // Lost lift requests add 100 ms per retry. Wait for observed contact,
            // allowing at most 1.4 s including the swing and return snapshots.
            for(int ms=0;ms<1400 && Array.Exists(copies,c=>c.A.Phase!=RodPhase.Loose);ms+=20)
                Advance(20);
            foreach(var c in copies) Require(c.Hold.Total==0 && c.A.Fish==id && c.A.Phase==RodPhase.Loose,$"deck {c.A.Phase} timer={c.A.Timer} host {host.Fishing.A.Phase} timer={host.Fishing.A.Timer} id {id} rev {c.A.Revision}");
            for(int i=0;i<size;i++) Request(i,FishAction.GrabFish);
            Advance(490);
            int helper=(int)copies[0].A.Owner-1;
            Require(helper>=0,"grab");
            foreach(var c in copies) Require(c.A.Fish==id && c.A.Owner==(ulong)helper+1,"single pickup");
            host.Crew[helper].Board(new Vector3(-.81f,0,-.35f));
            host.Act(helper,ActionKey.OpenIce,f);
            for(int i=0;i<size;i++) {Request(i,FishAction.Deposit);Request(i,FishAction.Deposit,280);}
            Advance(500);
            foreach(var c in copies)
                Require(c.Hold.Total==1 && c.A.Fish==0 && c.Hold.FirstLanding>0,"exactly one landing");
            slowest=Math.Max(slowest,host.Fishing.Hold.FirstLanding);
        }
        Console.WriteLine($"PASS  Angling {size} crew, 20 handoffs and single landings, slowest {slowest*Motor.Dt:F2}s, {lost}/{sent} lost");
    }
}
