using System;
using System.Numerics;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Minnow;

static class EngineeringBench
{
    sealed class Flat:ISea{public float Height(Vector3 p)=>0;}
    static readonly Flat Sea=new Flat();
    static readonly Frame Hull=new Frame(Vector3.UnitY,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
    static void Assert(bool ok,string what){if(!ok)throw new Exception(what);}
    static Watch Crew(int count)
    {
        var w=new Watch();w.Reset();w.Risk=new Danger{Enabled=1,Until=-5000};
        for(int i=0;i<count;i++)w.Join((ulong)i+1);
        return w;
    }
    public static void Stand(Watch w,int slot,int panel)
    {
        w.Crew[slot].Board(PowerTrial.Point(panel)*new Vector3(.76f,1,1));
    }
    static void Link(int count)
    {
        var rng=new Random(1310+count);int lostUp=0,lostDown=0,up=0,down=0,delay=0,events=0,attempts=0;
        for(int run=0;run<20;run++)
        {
            var watch=Crew(count);var p=new PowerTrial(76+run);Stand(watch,0,1);Stand(watch,1,0);
            var q=new PriorityQueue<Action,int>();var clients=new BenchState[count];
            int clock=0,trip=-1;int[] seen=new int[count];int[] serial=new int[count];int seq=0;
            void Push(int slot,int station,Switch key)
            {
                int sourceEpoch=p.View.Epoch;
                var r=new SwitchRequest{Epoch=sourceEpoch,Sequence=++seq,Station=station,Key=key,
                    Lease=slot==0?p.View.Lease(station):clients[slot].Lease(station),Actor=watch.Crew[slot].Revision};
                ulong id=(ulong)slot+1;
                void Arrive()
                {
                    Assert(p.Submit(watch,id,r),"Host request "+key);
                    Assert(!p.Submit(watch,id,r),"Duplicate "+key);
                }
                if(slot==0){Arrive();return;}
                int due=clock+50;
                while(true){up++;if(rng.NextDouble()>=.02)break;lostUp++;due+=100;}
                q.Enqueue(Arrive,due);
            }
            for(clock=0;clock<=6900;clock+=10)
            {
                while(q.TryPeek(out _,out int when)&&when<=clock)q.Dequeue()();
                if(clock==0)Push(0,1,Switch.Haul);
                if(clock==600)Push(1,0,Switch.PumpOn);
                if(clock==4500)Push(0,1,Switch.Brake);
                if(clock==5100)Push(1,0,Switch.TripReset);
                if(clock==5700){Stand(watch,1,2);Push(1,2,Switch.Inspect);}
                if(clock==6310)Push(1,2,Switch.Resume);
                if(clock%20!=0)continue;
                p.Step(watch);var snap=p.View;
                if(snap.Power.Trips!=0 && trip<0)trip=clock;
                Assert(snap.Power.Used<=6,"Capacity");
                if(snap.Tick%6!=1)continue;
                for(int i=1;i<count;i++)
                {
                    int peer=i;
                    if(clock<1800 && peer==count-1 && count>2)continue; // late observer
                    down++;if(rng.NextDouble()<.02){lostDown++;continue;}
                    void Present()
                    {
                        var past=clients[peer];if(past.Tick>=snap.Tick)return;
                        if(past.Tick!=0 && past.Power.Trips==0 && snap.Power.Trips!=0)
                        {seen[peer]++;events++;delay=Math.Max(delay,clock-trip);}
                        clients[peer]=snap;serial[peer]=snap.Power.Revision;
                    }
                    q.Enqueue(Present,clock+50);q.Enqueue(Present,clock+210);
                }
            }
            for(int n=1;n<count;n++)
                Assert(seen[n]==1 && serial[n]==p.View.Power.Revision && !clients[n].Held,"Transition mismatch");
            Assert(p.View.CutBoxes==0 && !p.View.Held && p.View.Brake,"Resume");attempts++;
        }
        Console.WriteLine($"LINK {count}: {attempts} sessions, trip edges {events}, worst view delay {delay} ms, command drops {lostUp}/{up}, snapshot drops {lostDown}/{down}, attempted payloads {up*Unsafe.SizeOf<SwitchRequest>()+down*Unsafe.SizeOf<BenchState>()} bytes including attempts");
    }
    static void Day(int n,bool emergency,bool prepare)
    {
        var w=Crew(n);var p=new PowerTrial(1);var keys=new Command[6];int serial=0,actions=0,at=0;
        int peak=0,red=0,grade=0,stopped=0,drained=-1,waiting=0;
        int engineer=1,runner=n>=4?2:1,drum=n>=4?3:0;
        void Do(int i,int s,Switch key)
        {
            Stand(w,i,s);
            Assert(p.Submit(w,(ulong)i+1,new SwitchRequest{Station=s,Key=key,Epoch=1,
                Lease=p.View.Lease(s),Actor=w.Crew[i].Revision,Sequence=++serial}),key.ToString());
            actions++;
        }
        for(int tick=0;tick<63000;tick++)
        {
            int t=tick-6000;
            if(t==-200 && prepare){Do(engineer,0,Switch.Preview);Do(engineer,0,Switch.Priority);}
            if(t==-100)Do(drum,1,Switch.Haul);
            if(t==0 && emergency)
            {
                w.Risk.Water.Holes=3;w.Risk.Water.Left=w.Risk.Water.Right=1500;
                Do(engineer,0,Switch.PumpOn);
            }
            if(t==60)w.Crew[engineer].Board(Deck.Hatch);
            if(t==220 && emergency)Do(runner,2,Switch.Divert);
            if(t==320 || t==720)
            {
                if(emergency)
                {
                    w.HatchOpen=true;w.Crew[engineer].Board(Deck.Hatch);
                    Assert(w.Safety(2,SafetyAction.TakePatch,w.Crew[engineer].Revision,Hull),"Take patch");
                    actions++;
                }
            }
            if((t==410 || t==810) && emergency)
            {
                w.Crew[engineer].Pos=Danger.Seam(t==410?1:2);
            }
            if((t>=410 && t<710 || t>=810 && t<1110) && emergency)RepairHand.Seal(ref keys[engineer],w,engineer);
            if((t==710 || t==1110) && emergency)
            {
                Assert(!w.Risk.Water.Open(t==710?1:2),"Repair");actions++;keys[engineer]=default;
            }
            if(t==1100)Do(drum,1,Switch.Brake);
            if(t==1150 && emergency && !prepare)Do(engineer,0,Switch.TripReset);
            if(t==1300 && emergency)Do(runner,2,Switch.Inspect);
            if(t==1310 && emergency)Do(runner,2,Switch.Resume);
            if(t==1400)w.Crew[engineer].Board(Deck.Hatch);
            if(t>1110 && emergency && drained<0 && w.Risk.Water.Total==0)
            {drained=t;Do(engineer,0,Switch.PumpOff);}
            if(t==2200)w.Crew[engineer].Board(Deck.Hatch);
            // Scripted distance transitions, not player movement observations.
            if(t%3000==0 && t>0 && t<45000)w.Throttle=1;
            if(t%3000==1400)w.Throttle=.65f;
            if(t>45000)w.Throttle=0;
            p.Step(w);var b=p.View;w.Tick(keys,Hull,Hull,Sea);
            if(b.Engineer!=0)at++;if(b.Power.Warning>0)waiting++;
            if(b.Power.Units(Circuit.Cutter)==0)stopped++;
            if(b.Cut==0 && !b.Held && b.CompletedAge>=12000)grade++;
            peak=Math.Max(peak,w.Risk.Water.Total);if(w.Readings.Red!=0)red++;
            Assert(!w.Risk.Water.Sunk && b.Power.Used<=6,"Day");
        }
        Assert(!emergency || drained>0,"No drain");
        Console.WriteLine($"DAY {n} {(emergency?prepare?"planned":"trip":"quiet")} inputs+seals={actions} away={1260-at*.02:F2}s red={red*.02:F2}s peak={peak*.02:F2} cutterDown={stopped*.02:F2}s wait={waiting*.02:F2}s dry={Math.Max(0,drained)*.02:F2}s affectedLots={grade}");
    }
    public static void Run()
    {
        Console.WriteLine($"Raw unmanaged sizes {Unsafe.SizeOf<SwitchRequest>()} and {Unsafe.SizeOf<BenchState>()} bytes");
        var rng=new Random(8);var b=new AuxBoard(3);
        for(int i=0;i<200000;i++)
        {
            var grant=b.Resolve((Circuit)rng.Next(32),rng.Next(4)==0,(Circuit)rng.Next(32),(Circuit)rng.Next(32));
            Assert(grant.Used<=6 && (grant.Granted&~grant.Demand)==0 && (grant.Granted&(grant.Trips|grant.Isolated))==0,"Unpowered");
        }
        foreach(int n in new[]{2,4,6}){Link(n);RescueLinkBench.Run(n,true,true);Day(n,false,true);Day(n,true,true);Day(n,true,false);}
    }
}
