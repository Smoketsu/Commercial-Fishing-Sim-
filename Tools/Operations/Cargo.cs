using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json;
using Minnow;
using Minnow.Processing;
using Minnow.Longline;

enum FishId { Mackerel=1, Herring=2, Pollock=3, Cod=4, Halibut=5 }
enum Site { Wet, Well, Table, Cradle, Tub, Box, Bait, Lost }
record Piece(long Lot,int Offset,int School,int Sample,FishId Kind,int Air,bool Cut,int Ice,Site Place,int Slot)
{
    public int Cents(int tick)
    {
        int unit=Kind switch {FishId.Mackerel=>2500,FishId.Herring=>3750,FishId.Cod=>Cut?5000:4000,
            FishId.Halibut=>5500,_=>throw new InvalidDataException("no price")};
        int age=(Ice<0?tick:Ice)-Air;
        return unit*(age>=24000?50:age>=12000?80:100)/100;
    }
}
record Manifest(int Version,int Trip,int Epoch,int Capacity,int Tick,Piece[] Items)
{
    public void Validate()
    {
        void Require(bool b){if(!b)throw new InvalidDataException("cargo");}
        Require(Version==1&&Trip>0&&Epoch>0&&Capacity is 6 or 12 or 20&&Tick>=0&&Tick<=Harbor.DayTicks&&Items!=null&&Items.Length<=512);
        var ids=new HashSet<(long,int)>();
        var samples=new HashSet<(int,int)>();
        foreach(var p in Items)
        {
            Require(p!=null&&p.Lot>0&&p.Offset is >=0 and <16&&p.School>=0&&p.Sample is >=0 and <64&&
                ids.Add((p.Lot,p.Offset))&&samples.Add((p.School,p.Sample))&&Enum.IsDefined(p.Place)&&
                Enum.IsDefined(p.Kind)&&p.Kind!=FishId.Pollock&&(!p.Cut||p.Kind==FishId.Cod)&&
                p.Air>=0&&p.Air<=Tick&&(p.Ice==-1||p.Ice>=p.Air&&p.Ice<=Tick));
            Require(p.Place==Site.Box?p.Slot>=0&&p.Slot<Capacity&&p.Ice>=0:p.Slot==-1);
            Require(p.Place!=Site.Bait||p.Kind==FishId.Cod&&p.Ice<0&&!p.Cut);
        }
        var batches=Items.Where(p=>p.Place is Site.Box or Site.Tub).GroupBy(p=>p.Slot).ToArray();
        Require(batches.Length<=Capacity);
        foreach(var b in batches)Require(b.Count()<=4&&b.All(p=>p.Kind==b.First().Kind));
    }
    public int LoadCount=>Items.Count(p=>p.Place is Site.Well or Site.Table or Site.Cradle or Site.Tub or Site.Box);
    public int Sale(bool tow,Loss loss)
    {
        Validate();
        if(loss!=Loss.None)return 0;
        return Items.Where(p=>p.Place==Site.Box||!tow&&p.Place==Site.Tub).GroupBy(p=>p.Slot)
            .Sum(b=>Harbor.Price(b.Sum(p=>p.Cents(Tick)),tow));
    }
    public byte[] Snapshot(){Validate();return JsonSerializer.SerializeToUtf8Bytes(this);}
    public static Manifest Read(byte[] data)
    {
        if(data.Length>131072)throw new InvalidDataException();
        var m=JsonSerializer.Deserialize<Manifest>(data)??throw new InvalidDataException();
        m.Validate();return m;
    }
}

// One owner per Watch. Operation tokens never come from a peer.
sealed class IntakeHost
{
    readonly Watch host;
    readonly Population sea;
    readonly int initial;
    long op;
    readonly Dictionary<long,(int school,uint bits)> open=new();
    readonly List<Piece> committed=new();
    public IntakeHost(Watch w)
    {
        host=w;sea=w.Grounds??throw new InvalidOperationException();
        initial=sea.Groups.Sum(s=>s.Stock)+sea.Captured;
    }
    public long Allocate()=>sea==host.Grounds&&op<(1L<<48)-1?++op:throw new InvalidOperationException();
    public long Reserve(int id,int tick,uint eligible)
    {
        if(host.Grounds!=sea||tick!=sea.Tick||id<=0||id>=sea.Groups.Length)return 0;
        var kind=sea.Groups[id].Species;
        if(kind!=StockKind.Mackerel&&kind!=BellWater.Ribbon)return 0;
        long lot=Allocate();
        uint bits=sea.Reserve(lot,id,tick,eligible,12);
        if(bits==0)return 0;
        open.Add(lot,(id,bits));return lot;
    }
    public Piece[] Resolve(long lot,bool landed)
    {
        if(host.Grounds!=sea||!open.Remove(lot,out var claim))return Array.Empty<Piece>();
        int count=sea.Close(lot,landed);
        if(count!=System.Numerics.BitOperations.PopCount(claim.bits))throw new InvalidOperationException();
        if(!landed)return Array.Empty<Piece>();
        var kind=sea.Groups[claim.school].Species==StockKind.Mackerel?FishId.Mackerel:FishId.Herring;
        var fish=Enumerable.Range(0,32).Where(i=>(claim.bits&(1u<<i))!=0)
          .Select((i,k)=>new Piece(lot,k,claim.school,i,kind,sea.Tick,false,-1,Site.Wet,-1)).ToArray();
        committed.AddRange(fish);return fish;
    }
    public void Audit(int otherCaptured,int delivered,int aboard,int wet,int bait,int lost)
    {
        int free=sea.Groups.Sum(g=>g.Available),held=sea.Groups.Sum(g=>g.Stock-g.Available);
        if(initial!=free+held+sea.Captured||committed.Count+otherCaptured!=sea.Captured||
            committed.Count!=delivered+aboard+wet+bait+lost)throw new InvalidOperationException("conservation");
    }
}

// The practice plant requests rated loads. One board owns the grants, not a second pump simulation.
sealed class Board : IPower
{
    public readonly AuxBoard Breakers=new();
    public Grant Allocate(int winch,int pump,int sorter,int cutter,int icer)
    {
        Circuit mask=(winch>0?Circuit.Winch:0)|(pump>0?Circuit.Pump:0)|(sorter>0?Circuit.Sorter:0)|
                     (cutter>0?Circuit.Cutter:0)|(icer>0?Circuit.Icer:0);
        var s=Breakers.Resolve(mask,true);
        return new Grant(s.Units(Circuit.Sorter),s.Units(Circuit.Cutter),s.Units(Circuit.Icer),s.Reason(Circuit.Cutter).ToString());
    }
}
