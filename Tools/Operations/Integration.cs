using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Numerics;
using Minnow;
using Minnow.Processing;
using Minnow.Longline;
using Line=Minnow.Processing.Line;
using Station=Minnow.Processing.Station;
using Trial=Minnow.Longline.Trial;
using Drill=Minnow.Longline.Drill;

static partial class Trials
{
    static int serial;
    static void Tip(Line l,int id,int well,bool full=false)
    {
        Result Send(long op,Line.Intake phase)=>l.Transfer(l.Trip,l.Epoch,op,id,l.Source(id),l.Rev,1,well,phase,true);
        var r=Send(++serial,Line.Intake.Reserve);
        if(full){Check(r.Reason==Cause.Full&&l.Left(id)==4,"retain");return;}
        Check(r.Ok,"reserve");
        long key=++serial;
        Check(Send(key,Line.Intake.Tip).Accepted==4,"accept");
        int count=l.Aboard;
        Check(Send(key,Line.Intake.Tip).Accepted==4&&l.Aboard==count,"duplicate");
    }
    static void Use(Line l,Work job,Station s,int seat=0)
    {
        var p=Fishery.Flat(Line.Point(l.Heron,s,l.Slots));
        if(s==Station.Chest&&!l.Heron)p.X=-.82f;
        l.Host.Crew[seat].Pos=p;
        var r=l.Do((ulong)seat+1,l.Trip,l.Epoch,++serial,l.Rev,job,s,0,l.Host.Fishing.Hold.Revision);
        Check(r.Ok,$"{job} {s} {r.Reason}");
    }
    static Fishery Deck(int size)
    {
        var w=new Watch();w.StartTrip(27);w.EnableGrounds(27);
        for(ulong i=1;i<=(ulong)size;i++)w.Join(i);
        var sea=w.Grounds;
        var stock=new IntakeHost(w);
        var edges=new SetBench.EdgePair();
        var s=sea.Groups[1];
        // Controlled school shape, actual moving samples, eligibility, claims and hold.
        s.Start(s.Capacity,s.Capacity);
        for(int k=0;k<50;k++)sea.Advance(Harbor.Berth,0,0);
        w.Fishing.Hold.Clock=sea.Tick;
        edges.Place(s.Center,19,24,0);
        uint bits=edges.Sample(sea,1,sea.Tick);
        long rod=sea.NextRodOperation();
        Check(sea.Reserve(rod,1,sea.Tick,1,1)==1&&stock.Reserve(1,sea.Tick,1)==0,"last fish contest");
        Check(sea.Close(rod,false)==1&&sea.Close(rod,true)==0,"pre-commit escape");
        long lot=stock.Reserve(1,sea.Tick,bits);
        var pieces=stock.Resolve(lot,true);
        Check(pieces.Length==12&&stock.Resolve(lot,true).Length==0&&sea.Close(lot,false)==0,"lot "+pieces.Length);
        var l=new Line(w,false,1,7);
        void Audit()=>stock.Audit(0,l.Delivered,l.Aboard,l.Wet,0,l.Lost);
        for(int i=0;i<3;i++)
        {
            var slice=pieces.Skip(4*i).Take(4).ToArray();
            Check(slice.All(p=>p.Kind==FishId.Mackerel)&&l.Offer(1,7,i+1,lot,slice[0].Offset,1,
                slice.Select(_=>Kind.Mackerel).ToArray(),slice.Select(p=>p.Air).ToArray()),"offer");
        }
        Tip(l,1,0);Tip(l,2,1);Tip(l,3,0,true);Tip(l,3,1,true);Audit();
        Use(l,Work.Brake,Station.Brake,1);
        Use(l,Work.Draw,Station.A);
        Use(l,Work.Brake,Station.Brake,1);
        Tip(l,3,0);Audit();
        for(int i=0;i<3;i++)
        {
            if(i>0)Use(l,Work.Draw,i==1?Station.B:Station.A);
            if(!l.Lid)Use(l,Work.Lid,Station.Chest);
            Use(l,Work.Deposit,Station.Chest);Use(l,Work.Ice,Station.Chest);
            Use(l,Work.Seal,Station.Chest);Use(l,Work.Lift,Station.Chest);Use(l,Work.Stow,Station.Pad);Audit();
        }
        Check(Harbor.Secured(w.Fishing.Hold)==300&&l.Delivered==12,"secured");
        Console.WriteLine($"PASS {size} seats | 12 committed, 2 full refusals, 3 latches, 300 secured");
        return w.Fishing;
    }
    static void Power()
    {
        var w=new Watch();w.Reset();w.Join(1);w.Join(2);
        var board=new Board();
        var l=new Line(w,true,1,7){Power=board};
        Check(l.Offer(1,7,1,1,0,1,Enumerable.Repeat(Kind.Cod,4).ToArray(),new int[4]),"cod");
        Tip(l,1,0);Use(l,Work.Draw,Station.A);Use(l,Work.Feed,Station.Sorter);
        for(int i=0;i<200;i++)l.Step(0);
        Check(l[Station.Cutter].Count==4,"sort");
        for(int i=0;i<700;i++)
        {
            l.SetDemand(i>=200&&i<500);
            w.Fishing.Hold.Clock++;
            l.Step(0,true,i==500?()=>Use(l,Work.Run,Station.Cutter,1):null);
            var supply=board.Breakers.State;
            Check(supply.Used==6&&supply.Units(Circuit.Winch)==2,"power");
            if(i>=200&&i<500)Check(supply.Units(Circuit.Pump)==2&&l.Drives[1].Elapsed==200,"hold");
            Check(l.Drives[1].Completed==(i==699?1:0),"exact tick");
        }
        Check(l.Clock==900&&l[Station.Icer].All(f=>f.Cut&&f.Air==0)&&l[Station.Icer].Count==4,"age");
        Console.WriteLine("PASS AuxBoard + Line | 200 sorter ticks, 400 work + 300 paused, one cut on cutter tick 700");
    }
    static void Return(bool bait)
    {
        var t=new Trial(1,Drill.Soaked);var s=t.Gear;
        var items=new List<Piece>();bool portion=false;
        bool Send(Act a)=>s.Send(1,s.Epoch,s.Revision,s.Crew[1].Lease,s.Crew[1].Seq+1,a);
        void Do(Act a)=>Check(Send(a),a.ToString());
        void Wait(int n){while(n-->0)t.Update();}
        Do(Act.PickB);Do(Act.Thread);
        for(int i=11;i>=0;i--)
        {
            Do(Act.Run);for(int k=0;k<1500&&s.Stage==Stage.Haul&&!s.Snagged;k++)t.Update();
            if(s.Snagged)
            {
                t.Course=90;Wait(80);Do(Act.Ease);Wait(78);Do(Act.Brake);t.Course=0;
                Wait(20);Do(Act.Test);Do(Act.Run);
                for(int k=0;k<2000&&s.Stage==Stage.Haul;k++)t.Update();
            }
            var h=s.Current;
            if(h.Reserved){Do(Act.Support);if(s.Stage==Stage.Rail)Do(Act.Support);}
            Do(Act.Unhook);
            if(h.Cargo!=Cargo.Tray)continue;
            Check(!Send(Act.Run),"output blocked");Do(Act.LiftTray);
            if(items.Count==0){s.Leave(1);s.Join(1);Do(Act.LiftTray);}
            s.Crew[1].Pos=Set.Table;Do(Act.Lay);
            bool use=bait&&!portion&&h.Kind==Species.Cod;
            Do(use?Act.Portion:Act.Ice);portion|=use;
            Check(!Send(Act.Ice),"retry");
            var kind=h.Kind==Species.Halibut?FishId.Halibut:FishId.Cod;
            items.Add(new Piece(1,h.Id-1,h.Sample.Group,h.Sample.Index,kind,h.Air,false,use?-1:s.Tick,
                use?Site.Bait:Site.Box,use?-1:kind==FishId.Cod?0:1));
            s.Crew[1].Pos=Set.Control;
        }
        Do(Act.Stow);
        var m=new Manifest(1,1,1,12,s.Tick,items.ToArray());
        Check(m.LoadCount==(bait?5:6)&&m.Sale(false,Loss.None)==(bait?230:270)&&
            ((PracticeBank)s.Stock).Captures==6&&s.Count(Cargo.Iced)==m.LoadCount,"return");
        Console.WriteLine($"PASS B pickup, snag, dropped tray, recovery | {m.LoadCount} iced, {s.Count(Cargo.Bait)} bait, {m.Sale(false,Loss.None)} whole");
    }
    static Manifest Full(int trip,int capacity,FishId kind,int tick=30000)=>
        new(1,trip,trip,capacity,tick,Enumerable.Range(0,4*capacity)
            .Select(i=>new Piece(1+i/12,i%12,1+i/32,i%32,kind,0,false,1,Site.Box,i/4)).ToArray());
    static void Inventory()
    {
        foreach(int cap in new[]{6,12,20})
        foreach(var pair in new[]{(FishId.Mackerel,100),(FishId.Herring,150),(FishId.Cod,160),(FishId.Halibut,220)})
        {
            var m=Manifest.Read(Full(1,cap,pair.Item1).Snapshot());
            Check(m.Sale(false,Loss.None)==cap*pair.Item2&&m.LoadCount==cap*4,"capacity");
            if(pair.Item1==FishId.Cod)Check((m with{Items=m.Items.Select(p=>p with{Cut=true}).ToArray()}).Sale(false,Loss.None)==cap*200,"cut");
        }
        var h=Full(1,6,FishId.Herring);
        var p=h.Items[0] with {Place=Site.Tub,Slot=-1,Ice=-1};
        var tub=h with {Items=new[]{p}};
        Check(p.Cents(0)==3750&&p.Cents(12000)==3000&&p.Cents(24000)==1875&&tub.Sale(false,Loss.None)==19&&
            tub.Sale(true,Loss.None)==0&&Harbor.Price(3750,false)==38,"partial");
        foreach(var bad in new[]{h with{Version=2},h with{Capacity=7},h with{Items=new[]{p,p}},
            h with{Items=new[]{p with{Kind=FishId.Pollock}}},h with{Items=new[]{p with{Ice=-2}}}})
        {
            try{bad.Snapshot();throw new Exception("accepted invalid cargo");}catch(InvalidDataException){}
        }
        Console.WriteLine("PASS 6/12/20 slots, partial tub, stable IDs, price, invalid payloads");
    }
    static partial void Tests()
    {
        var before=Directory.GetCurrentDirectory();var scratch=Directory.CreateTempSubdirectory("marine19-");
        try{Directory.SetCurrentDirectory(scratch.FullName);MarineChecks.Run();}
        finally{Directory.SetCurrentDirectory(before);scratch.Delete(true);}
        Contest();Inventory();Power();Return(false);Return(true);
        foreach(int size in new[]{2,6})Ledger(size,Deck(size));
    }
}
