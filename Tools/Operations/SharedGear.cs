using System;
using System.Collections.Generic;
using Minnow;
using Minnow.Longline;

// A stale or foreign close must never reach Population.Close, even when lot numbers collide
// after a restart. Only a host Set receives this instance. Nothing from a guest maps to Sample.
sealed class SharedHooks : IStock
{
    readonly Watch watch;
    readonly Population day;
    readonly GroundsBridge inner;
    readonly Dictionary<long,Sample> issued=new();
    public SharedHooks(Watch w,IntakeHost intake)
    {
        watch=w;day=w.Grounds;
        inner=new GroundsBridge(w,k=>k switch{
            (StockKind)FishId.Cod=>Species.Cod,(StockKind)FishId.Halibut=>Species.Halibut,
            _=>Species.None},intake.Allocate);
    }
    public bool Find(System.Numerics.Vector3 p,int tick,out Sample s)=>inner.Find(p,tick,out s);
    public bool Reserve(ref Sample s)
    {
        if(s.Operation!=0||!inner.Reserve(ref s))return false;
        issued.Add(s.Operation,s);return true;
    }
    public bool Close(Sample s,bool landed)
    {
        if(watch.Grounds!=day||!issued.TryGetValue(s.Operation,out var owned)||
           s.Index!=owned.Index||s.Kind!=owned.Kind||s.Group!=owned.Group||s.Tick!=owned.Tick)return false;
        if(!inner.Close(owned,landed))throw new InvalidOperationException("lost ownership");
        issued.Remove(s.Operation);return true;
    }
}
static partial class Trials
{
    static void Contest()
    {
        var w=new Watch();w.StartTrip(34);w.EnableGrounds(34);
        var bank=w.Grounds;
        var gear=new IntakeHost(w);
        var line=new SharedHooks(w,gear);
        var fish=new FishSample[32];
        bank.Query(1,0,fish,out _);
        var p=fish[0].Point;p.Y=-fish[0].Depth;
        Check(!line.Find(p,0,out _),"mackerel cannot become cod");
        bank.Groups[1].Species=(StockKind)FishId.Cod; // local species fixture
        Check(line.Find(p,0,out var sample)&&sample.Kind==Species.Cod,"find");
        var occupied=gear.Reserve(2,0,uint.MaxValue);
        Check(occupied>0&&!line.Close(new Sample{Operation=occupied},true),"foreign close");
        Check(line.Reserve(ref sample)&&sample.Operation!=occupied&&sample.Operation<(1L<<48),"shared op");
        long rod=bank.NextRodOperation();
        Check(bank.Reserve(rod,1,0,1u<<sample.Index,1)==0&&gear.Reserve(1,0,1u<<sample.Index)==0,"already claimed");
        var wrong=sample;wrong.Index++;
        Check(!line.Close(wrong,true)&&line.Close(sample,true)&&!line.Close(sample,true),"identity");
        gear.Resolve(occupied,false);
        gear.Audit(1,0,0,0,0,0);
        var set=new Set(1,11,stock:line);set.Join(1);set.Interlock(false);
        Check(!set.Send(1,1,set.Revision,set.Crew[1].Lease,1,Act.ArmA),"drive mutex");
        bank.Query(1,0,fish,out _);p=fish[0].Point;p.Y=-fish[0].Depth;
        Check(line.Find(p,0,out var old)&&line.Reserve(ref old),"old reservation");
        w.StartTrip(35);w.EnableGrounds(35);
        Check(!line.Close(old,true)&&w.Grounds.Captured==0&&gear.Reserve(2,0,1)==0,"old epoch");
        Console.WriteLine("PASS one Watch population, rod contention, hook identity, foreign close, gear interlock and replacement trip");
    }
}
