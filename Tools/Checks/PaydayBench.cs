using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;

static class PaydayBench
{
    static readonly Frame dock=new Frame(Harbor.Berth,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero);
    static void Require(bool ok,string test) {if(!ok) throw new Exception(test);}
    static void Return(Payday p)
    {
        p.Observe(new Frame(Vector3.Zero,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero));
        Require(p.SetLines(1,p.Book.Generation,p.Book.Lines,dock,true),"Tie");
    }
    static Fishery Catch(int count,int age=0)
    {
        var state=new Fishery();
        ref var h=ref state.Hold;
        while(count>0)
        {
            for(int k=0;k<4 && count>0;k++,count--) h.Land();
            h.Clock+=age;h.FrozenCents=h.CurrentCents;h.Latch();
        }
        return state;
    }
    // 10 ms scheduler, 50 ms each way. Resend dropped reliable intents
    // after 100 ms. The deadline is evaluated only at host arrival.
    static void Races()
    {
        int onTime=0,tows=0,sent=0,lost=0;
        var rng=new Random(701);
        int Delay()
        {
            int elapsed=50;
            while(true)
            {
                sent++;
                if(rng.NextDouble()>=.02) return elapsed;
                elapsed+=100;lost++;
            }
        }
        foreach(int crew in new[]{2,6})
        for(int run=0;run<30;run++)
        {
            int writes=0;
            var p=new Payday(new Company(),_=>writes++,run);
            for(int i=0;i<crew;i++) p.Join(Guid.NewGuid(),"Crew "+i,(ulong)i+1);
            p.Choose(1,p.Book.Revision,true,1);
            p.Depart(2,p.Book.Revision);
            Return(p);
            var cargo=Catch(4);
            var wire=PortCodec.Report(p.Book);
            int remaining=run%2==0 ? 2:6;
            while(p.Left>remaining) p.Tick(cargo);
            int[] bell=new int[crew];
            for(int i=0;i<crew;i++) bell[i]=Delay();
            int first=bell.Min();
            for(int ms=0;ms<=bell.Max()+100;ms+=10)
            {
                if(ms>0 && ms%20==0) p.Tick(cargo);
                for(int i=0;i<crew;i++) if(ms==bell[i] || ms==bell[i]+100)
                    p.Bell((ulong)i+1,PortCodec.ReadReport(wire).Generation,PortCodec.ReadReport(wire).Lines,dock,cargo);
            }
            bool late=first>=remaining*20;
            if(late) tows++;else onTime++;
            Require(writes==2 && p.Book.Last.Late==late && p.Book.Banked==(late?0:100),"Closing race");
            wire=PortCodec.Report(p.Book);
            var wages=Enumerable.Repeat(0,crew).ToArray();wages[0]=5;
            var arrivals=Enumerable.Range(1,crew).Select(i=>(peer:(ulong)i,time:Delay()+Delay())).OrderBy(x=>x.time);
            foreach(var pair in arrivals)
            {
                int rev=PortCodec.ReadReport(wire).Revision;
                Require(p.Pay(pair.peer,rev,wages)==(pair.peer==2),"Captain race");
                Require(!p.Pay(pair.peer,rev,wages),"Repeated payroll");
            }
            Require(writes==3 && p.Book.Cash==(late?245:295) && p.Book.Members[0].Wallet==5 &&
                p.Book.Members[1].Wallet==0,"Raced balance");
        }
        Console.WriteLine($"PASS  {onTime} bell wins and {tows} tow wins, 60 single payrolls, {lost}/{sent} synthetic losses");
    }

    static void Wrecks(string root)
    {
        foreach(var reason in new[]{Loss.Flood,Loss.Wipe})
        foreach(int size in new[]{2,6})
        {
            var ids=Enumerable.Range(0,size).Select(_=>Guid.NewGuid()).ToArray();
            string path=Path.Combine(root,"loss"+reason+size);
            bool fault=false;
            Payday Load()
            {
                var p=new Payday(PortCodec.Load(path),b=>{
                    if(fault) throw new IOException("Test failure");
                    PortCodec.Save(path,b);
                },42);
                for(int i=0;i<size;i++) Require(p.Join(ids[i],"Crew "+i,(ulong)i+1)==i,"Loss reconnect");
                return p;
            }
            var p=Load();
            for(int day=1;day<=3;day++)
            {
                Require(p.Depart(1,p.Book.Revision),"Pre-wreck departure");
                if(day<3)
                {
                    Return(p);
                    Require(p.Bell(1,p.Book.Generation,p.Book.Lines,dock,Catch(24)),"Eligible prior sale");
                }
                else
                {
                    fault=true;
                    Require(!p.Tick(Catch(24),reason) && p.Frozen && !p.Tick(default,reason),"Lost wreck checkpoint");
                    fault=false;
                    Require(p.Retry() && !p.Retry(),"Retry settlement");
                    p=Load();
                    Require(p.Book.Last.Disaster==reason && p.Book.Last.Gross==0 && p.Book.Last.Deposited==24 &&
                        p.Book.Stage==TripStage.Settlement && !p.Tick(default,reason),"Spent day on disk");
                }
                var pay=new int[size];pay[1]=10;
                Require(p.Pay(1,p.Book.Revision,pay),"Disaster wages");
            }
            p=Load();
            Require(p.Book.Banked==1200 && p.Book.Cash==1370 && p.Book.Members[1].Wallet==30 &&
                p.Book.Stage==(size==2 ? TripStage.Cleared:TripStage.Failed),"Disaster final balance");
        }
        Console.WriteLine("PASS  4 day-three loss contracts, forced save retries, unsigned and final reloads");
    }

    public static void Run()
    {
        using var list=new Scenarios.OldPrices(); // These books count in fish of $25.
        Races();
        string root=Path.Combine(Path.GetTempPath(),"minnow-"+Guid.NewGuid().ToString("N"));
        try
        {
            Wrecks(root);
            var ids=Enumerable.Range(0,6).Select(_=>Guid.NewGuid()).ToArray();
            int runs=0;
            foreach(int size in Enumerable.Range(2,5))
            foreach(bool success in new[]{false,true})
            {
                string path=Path.Combine(root,"crew"+runs);
                Payday Load()
                {
                    var session=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),9873+runs);
                    for(int i=0;i<size;i++) Require(session.Join(ids[i],"Deckhand"+i,(ulong)i+1)==i,"Restore seats");
                    return session;
                }
                var p=Load();
                int bank=0,cash=200;
                for(int day=1;day<=3;day++)
                {
                    Require(p.Depart(1,p.Book.Revision),"Depart");
                    int seed=p.Book.Last.Seed;
                    var old=p;
                    p=Load();
                    Require(p.Book.Stage==TripStage.Replay && p.Book.Last.Day==day &&
                        p.Depart(1,p.Book.Revision) && p.Book.Last.Seed==seed && p.Left==63000,"Replay only unfinished trip");
                    Return(old);
                    Require(!old.Bell(1,old.Book.Generation,old.Book.Lines,dock,default) && old.Frozen,"Stale writer");
                    int fish=success ? size==4 ? 14+2*day:24:1;
                    if(success)
                    {
                        Return(p);
                        int stamp=p.Book.Generation;
                        Require(p.Bell(2,stamp,p.Book.Lines,dock,Catch(fish)) && p.Book.Last.InBox(0)==4 && !p.Bell(1,stamp,p.Book.Lines,dock,Catch(fish)),"Duplicate bell");
                        bank+=fish*25;cash+=fish*25;
                    }
                    else
                    {
                        var f=Catch(fish);
                        for(int k=0;k<Harbor.DayTicks;k++) p.Tick(f);
                        cash+=13;
                    }
                    p=Load();
                    Require(p.Book.Stage==TripStage.Settlement && p.Book.Banked==bank && p.Book.Cash==cash &&
                        !p.Depart(1,p.Book.Revision) && !p.Bell(2,p.Book.Generation,p.Book.Lines,dock,Catch(24)),"Reload before pay");
                    int[] wages=day==3 && size==4 && success ? new[]{50,0,125,75}:new int[size];
                    int rev=p.Book.Revision;
                    Require(p.Pay(1,rev,wages) && !p.Pay(1,rev,wages),"Pay once");
                    cash-=wages.Sum();
                    p=Load();
                    Require(p.Book.Cash==cash && p.Book.Banked==bank && p.Book.Last.Wages.SequenceEqual(wages)
                        && p.Book.Members.Select(m=>m.Wallet).SequenceEqual(wages) &&
                        !p.Pay(1,p.Book.Revision,wages),"Reload after pay");
                    if(size==4 && success) Console.WriteLine($"Day {day}  sold {bank}, owed {p.Book.Owed}, cash {cash}");
                }
                Require(p.Book.Stage==(success ? TripStage.Cleared:TripStage.Failed) && p.Book.Continue==success &&
                    p.Book.Offers().Length==(success ? 3:0) && (success || !p.Depart(1,p.Book.Revision)),"Failure ends the company, success offers more work");
                byte[] bad=File.ReadAllBytes(path);bad[20]^=1;File.WriteAllBytes(path,bad);
                try {Load();throw new Exception("Corrupt save accepted");} catch(InvalidDataException) {}
                runs++;
            }
            var partial=Catch(5,24000).Hold;
            Require(Harbor.Secured(partial)==63 && Harbor.Secured(partial,true)==31 &&
                Harbor.Secured(Catch(5,12000).Hold)==100,"Batch grade and rounding");
            Console.WriteLine($"PASS  {runs} Q1 contracts, 30 replay checkpoints, 60 settlement/payroll reloads, 30 stale writer rejections");
        }
        finally {if(Directory.Exists(root)) Directory.Delete(root,true);}
    }
}
