using System;
using System.Linq;
using Minnow;
using Minnow.Longline;
using V=System.Numerics.Vector3;
using static System.Console;
System.Globalization.CultureInfo.CurrentCulture=System.Globalization.CultureInfo.InvariantCulture;
if(args.Contains("--bottom")){BottomTrace.Run();return;}
if(args.Contains("--hauler")){HaulerTrace.Run();return;}
// "only Lesson" runs just the Tin Minnow scenarios whose name starts with Lesson, as in Tools/Checks.
if(args.Length==2 && args[0]=="only"){DeckKitScenarios.Log=WriteLine;foreach(var test in DeckKitScenarios.All.Where(t=>t.Method.Name.StartsWith(args[1]))){test();WriteLine("PASS "+test.Method.Name);}return;}
CrewDrillChecks.Run();
int checks=0;
void Check(bool ok,string message){checks++;if(!ok)throw new Exception(message);}
BaitChecks.Run(Check);
DeploymentChecks.Run(Check);
void Do(Set s, Act a,int i=0,int id=1)
{
    var c=s.Crew[id];int rev=s.Revision,seq=c.Seq+1;
    bool Try()=>s.Send(id,s.Epoch,rev,c.Lease,seq,a,i);
    Check(Try(),$"{a} {i} failed at {s.Stage} h{s.Next+1} {s.Call} load {s.Load} side {s.Side} {s.Eased}");
    Check(!Try(),"duplicate "+a);
}
void Bait(Set s,int i,int id=1){foreach(var a in new[]{Act.Take,Act.Lift,Act.Seat,Act.Park})Do(s,a,i,id);}
void Wait(Trial t,int n){for(int j=0;j<n;j++)t.Update();}
void Home(Trial t,bool b,bool reload,bool cut=false)
{
    var s=t.Gear;var bank=(PracticeBank)s.Stock;
    if(reload)s.Join(2);
    if(!b){t.Centre.Z-=72;Wait(t,3);}
    Do(s,b?Act.PickB:Act.PickA);Do(s,Act.Thread);
    for(int j=0;j<12;j++)
    {
        int i=b?11-j:j;
        Check(s.Next==i,"order");Do(s,Act.Run);
        for(int k=0;k<1500&&s.Stage==Stage.Haul&&!s.Snagged;k++)t.Update();
        if(s.Snagged)
        {
            Check(i==6,"snag id");float before=s.Left;
            Wait(t,5);Check(s.Left==before&&s.Load>0,"brake");t.Course=90;Wait(t,80);
            if(cut)
            {
                Do(s,Act.Inspect);Do(s,Act.CutMain);Check(s.Lost==1&&s.Stage==Stage.Soak,"cut");
                t.Course=0;t.Centre.Z=b?4.03f:76.03f;Wait(t,3);Do(s,b?Act.PickA:Act.PickB);
                Check(s.Current.Id==(b?1:12),"other end");s.Finish();Check(bank.Held==0,"closed");return;
            }
            Do(s,Act.Ease);Wait(t,78);Do(s,Act.Brake);
            Check(!s.Send(1,s.Epoch,s.Revision,1,s.Crew[1].Seq+1,Act.Test),"broadside test");
            t.Course=0;Wait(t,20);Do(s,Act.Test);Do(s,Act.Run);
            for(int k=0;k<2000&&s.Stage==Stage.Haul;k++)t.Update();
        }
        Check(s.Stage==Stage.Rail,"arrival");
        var h=s.Current;int air=h.Air;
        if(h.Reserved)
        {
            Do(s,Act.Support);if(s.Stage==Stage.Rail)Do(s,Act.Support);
            Check(h.Air>=0&&h.Air==air,"air");
        }
        Do(s,Act.Unhook);
        if(h.Cargo==Cargo.Tray)
        {
            Check(!s.Send(1,s.Epoch,s.Revision,1,s.Crew[1].Seq+1,Act.Run),"output block");
            Do(s,Act.LiftTray);
            if(i==2){s.Leave(1);s.Join(1);Check(h.Cargo==Cargo.Dropped,"drop");Do(s,Act.LiftTray);}
            s.Crew[1].Pos=Set.Table;Do(s,Act.Lay);Do(s,Act.Ice);s.Crew[1].Pos=Set.Control;
        }
        if(reload&&!h.Bait)Bait(s,i,2);
    }
    Do(s,Act.Stow);
    Check(s.Baited==(reload?12:3)&&s.Loose==0&&s.Spent==9&&s.Returned==12&&bank.Held==0&&
          bank.Captures==6&&s.Count(Cargo.Iced)==6,"accounting");
    WriteLine($"Known {(b?"B":"A")} | {s.Baited} baited, {s.Spent} spent, {s.Returned} returned, {s.Count(Cargo.Iced)} iced | {s.Tick*.02:F2}s incl scripted soak & approach");
}
foreach(bool b in new[]{true,false})foreach(int v in new[]{0,1,2})Home(new Trial(1,Drill.Soaked,1607,12,v==1?9:0),b,v==1,v==2);
{
 var t=new Trial(22,Drill.Seven);var s=t.Gear;
 Do(s,Act.Run);Wait(t,4);Check(s.Snagged,"practice snag");Do(s,Act.Inspect);Do(s,Act.CutLeader);Check(s.Next==5,"branch");
 Do(s,Act.Run);Wait(t,5);s.SwitchedOff=true;Wait(t,1);float d=s.Left;s.SwitchedOff=false;Wait(t,50);
 Check(d==s.Left&&s.Driver==0,"power");Do(s,Act.Run);s.Leave(1);Check(s.Drive==Drive.Brake,"disconnect");
 s.Join(1);Do(s,Act.Emergency);Do(s,Act.Reset);
 s.Interlock(false);Check(!s.Send(1,22,s.Revision,s.Crew[1].Lease,99,Act.Run),"net mutex");
 s.Finish();s.Finish();Check(((PracticeBank)s.Stock).Held==0,"finish");
}
{
 var s=new Set(1,1,12,false,1);s.Join(1);s.Join(2);
 Do(s,Act.Take);Check(!s.Send(2,1,s.Revision,1,1,Act.Take,1),"race");
 Do(s,Act.Pass,2);Do(s,Act.Lift,0,2);s.Leave(2);s.Leave(2);Check(s.Loose==1,"cancel");
 Check(!s.Send(1,2,s.Revision,1,2,Act.Take),"epoch");
}
{
 var w=new Watch();w.EnableGrounds(32);var g=w.Grounds;long op=0;
 var live=new GroundsBridge(w,k=>Species.None,()=>++op);
 var f=g.Groups[1].Sample(0,g.Tick);var p=f.Point-V.UnitY*f.Depth;
 Check(!live.Find(p,g.Tick,out _),"no mackerel");
 var mock=new GroundsBridge(w,k=>Species.Cod,()=>++op);
 Check(mock.Find(p,g.Tick,out var a)&&mock.Reserve(ref a),"bridge");
 Check(g.Reserve(g.NextRodOperation(),a.Group,g.Tick,1u<<a.Index,1)==0,"rod contention");
 Check(mock.Close(a,true)&&!mock.Close(a,true)&&g.Captured==1,"debit");
}
foreach(int seats in new[]{2,4,6})
{
 var t=new Trial(17,Drill.Soaked);var s=t.Gear;var random=new Random(16);
 for(int i=2;i<=seats;i++)s.Join(i);
 var views=Enumerable.Range(0,seats).Select(_=>new Packet.View()).ToArray();
 var queue=new System.Collections.Generic.List<(int due,int who,byte[] data)>();
 int sent=0,dropped=0,rejected=0;
 for(int i=0;i<20;i++)
 {
    int victim=2+i%(seats-1);
    s.Crew[1].Pos=Set.Control;
    if(i==0){Do(s,Act.PickB);Do(s,Act.Thread);}
    Do(s,Act.Run);s.Fall(victim);Check(s.Driver==0&&s.Overboard==victim,"stop");
    s.Crew[1].Pos=Set.Ring;Do(s,Act.ThrowRing);Do(s,Act.Pull);Check(s.Overboard==0,"rescue");
    for(int z=0;z<50;z++)
    {
        t.Update();
        if(z%5==0)for(int k=0;k<seats;k++)
        {
            sent++;if(random.NextDouble()<.02){dropped++;continue;}
            queue.Add((s.Tick+(z==5?12:3),k,Packet.Write(t,k+1)));
        }
        foreach(var m in queue.Where(m=>m.due<=s.Tick).ToArray())
        {if(!views[m.who].Read(m.data))rejected++;queue.Remove(m);}
    }
 }
 var bytes=Packet.Write(t,1);
 Check(bytes.Length<1150&&rejected>0,"wire");
 foreach(var view in views)Check(view.State.Overboard==0&&view.State.Hooks.All(h=>h.Place!=Place.Sea||h.Kind==0),"privacy");
 WriteLine($"{seats} seats | 20 rescue state cycles / {sent} public views / {dropped} dropped / {rejected} stale / {bytes.Length} bytes");
}

{
    var t=new BottomWatch();var s=t.Gear;var bank=(PracticeBank)s.Stock;
    bool floor=true,limited=true,jaw=true,slack=true;
    float roll=0,yaw=0,pullCod=0,pullFlat=0;
    int contact=0,steals=0;
    for(int tick=1;tick<5000&&s.Stage!=Stage.Done;tick++)
    {
        t.Step();
        for(int i=0;i<6;i++)
        {
            var h=s.Hooks[i];if(h.Place!=Place.Sea)continue;
            var b=h.Branch;var pose=BottomWatch.See(h);
            float gap=V.Distance(h.P,b.Eye);
            floor&=b.Eye.Y>=-BottomWatch.Depth;
            limited&=gap<=Gangion.Length+.0001f;
            if(gap<Gangion.Length-.006f)slack&=b.Pull==V.Zero;
            if(h.Soak==BottomWatch.Decision(h.Id)&&(i==0||i==1||i==5))
            {
                jaw&=pose.Visible&&V.Distance(pose.Mouth,b.Eye)<.001f;
                if(h.Reserved)contact++;
                if(h.Stripped)steals++;
            }
            if(i==1){yaw=Math.Max(yaw,Math.Abs(b.Yaw));pullCod=Math.Max(pullCod,b.Pull.Length());}
            if(i==5){roll=Math.Max(roll,Math.Abs(b.Bank));pullFlat=Math.Max(pullFlat,b.Pull.Length());}
        }
    }
    Check(floor&&limited,"hook floor & length");
    Check(slack,"slack transmits no load");
    Check(contact==2&&steals==1&&jaw,"featured fish contact");
    Check(yaw>.48f&&roll>.58f&&pullFlat>pullCod&&pullCod>200,"species motion and load");
    Check(s.Stage==Stage.Done&&s.Returned==6&&s.Spent==5&&s.Baited==1,"short set ledger");
    Check(bank.Held==0&&bank.Captures==3&&s.Count(Cargo.Iced)==3,"one claim per landing");
    t=new BottomWatch();s=t.Gear;
    while(s.Tick<BottomWatch.HaulTick+72)t.Step();
    t.Auto=false;
    Check(t.Send(Act.Brake),"stop observation hauler");
    float held=s.Left;
    for(int i=0;i<60;i++)t.Step();
    Check(s.Drive==Drive.Brake&&s.Left==held,"persistent brake");
    Check(t.Send(Act.Ease),"release line");
    for(int i=0;i<40;i++)t.Step();
    Check(s.Left>held+.7f&&s.Load==0,"ease to unload");
    s.Finish();s.Finish();bank=(PracticeBank)s.Stock;
    Check(bank.Held==0&&bank.Releases==3&&bank.Captures==0,"cancel returns claims once");
    WriteLine("Underwater | 6 returned, 3 iced, 2 stripped, 1 intact | brake, ease, contact, clearance, closure");
}
HaulerChecks.Run(Check);
Comparisons.Run();
Coop.Checks();

{
 var t=new Trial(7,Drill.OpenWater);var s=t.Gear;
 Do(s,Act.ArmA);Do(s,Act.ReleaseA);Do(s,Act.Run);
 for(int i=0;i<380;i++){t.Centre.Z+=.04f;t.Centre.X+=.012f*MathF.Sin(.012f*i);t.Update();}
 Do(s,Act.Brake);Do(s,Act.ReleaseB);Check(s.Released==2,"short set");
 Check(s.Hooks[0].P.X>1&&s.Hooks[0].P.Z>4,"curve");
 Check(!s.Send(1,7,s.Revision,1,s.Crew[1].Seq+1,Act.ReleaseB),"single end");
 s.Finish();
}
{
 var t=new Trial(8,Drill.Soaked);var s=t.Gear;
 Do(s,Act.PickB);Do(s,Act.Thread);
 for(int n=0;n<3;n++)
 {
   Do(s,Act.Run);
   for(int k=0;k<1250&&s.Stage==Stage.Haul;k++)t.Update();
   if(s.Current.Reserved){Do(s,Act.Support);if(s.Stage==Stage.Rail)Do(s,Act.Support);}
   Do(s,Act.Unhook);
   if(s.At(Cargo.Tray)!=null)
   {
     Do(s,Act.LiftTray);s.Crew[1].Pos=Set.Table;
     Do(s,Act.Lay);
     if(n==1)Do(s,Act.Ice);
     else
     {
        Do(s,Act.Portion);
        Check(s.Loose==1&&s.Count(Cargo.Bait)==1&&s.Count(Cargo.Iced)==1,"cod to bait");
        Check(!s.Send(1,8,s.Revision,1,s.Crew[1].Seq+1,Act.Portion),"no double sale");
     }
     s.Crew[1].Pos=Set.Control;
   }
 }
 s.Finish();Check(s.Count(Cargo.Iced)==1,"retain committed iced");
}
{
    // Two seats, one authoritative descending set. The operator never teleports
    // gear or calls BottomWatch.Step. The second seat clears the tray.
    var t=new Trial(17,Drill.Seabed);var s=t.Gear;s.Join(2);
    var guest=new Packet.View();
    Check(s.Stage==Stage.Soak&&s.Released==6&&s.Hooks[0].P.Y> -6,"descent");
    while(s.Tick<BottomWatch.HaulTick)t.Step();
    Check(s.Hooks[0].Stripped&&s.Hooks[1].Reserved&&s.Hooks[5].Reserved,"soak");
    Check(guest.Read(Packet.Write(t,2))&&guest.State.Hooks.All(h=>h.Kind==Species.None),"observer privacy");
    Do(s,Act.PickA);Do(s,Act.Thread);
    for(int i=0;i<6;i++)
    {
        var h=s.Hooks[i];
        Do(s,Act.Run);
        if(i==1)
        {
            for(int j=0;j<30;j++)t.Step();
            Do(s,Act.Ping,0,2);Do(s,Act.Brake);
            Check(s.Driver==0&&!s.Requesting,"brake acknowledged");
            Do(s,Act.Run,0,2);s.Leave(2);t.Step();
            Check(s.Drive==Drive.Brake&&s.Current==h,"relief disconnect");
            s.Join(2);Do(s,Act.Run);
        }
        for(int j=0;j<1600&&s.Stage==Stage.Haul;j++)t.Step();
        Check(s.Stage==Stage.Rail&&s.Current==h,"same hook reached rail");
        if(h.Reserved)
        {
            Check(h.Air>=0&&h.Branch.Attached,"surface crossing");
            if(h.Kind==Species.Halibut)Do(s,Act.Steady,0,2);
            Do(s,Act.Support);
        }
        Do(s,Act.Unhook);
        t.Step();
        if(h.Cargo!=Cargo.Tray)continue;
        Check(guest.Read(Packet.Write(t,2))&&guest.State.Hooks[i].Cargo==Cargo.Tray,"replicated landing");
        Do(s,Act.LiftTray,0,2);
        s.Crew[2].Pos=Set.Table;Do(s,Act.Lay,0,2);Do(s,Act.Ice,0,2);
        s.Crew[2].Pos=Set.Control;
    }
    Do(s,Act.Stow);
    Check(s.Returned==6&&s.Spent==5&&s.Count(Cargo.Iced)==3&&((PracticeBank)s.Stock).Held==0,"full retrieval");
    WriteLine($"Seabed to deck, two modeled seats, {s.Tick*Set.Dt:F2}s, 6 returned, 3 iced");
}
DeckKitScenarios.Log=WriteLine;
foreach(var test in DeckKitScenarios.All){test();WriteLine("PASS Tin Minnow kit "+test.Method.Name);}
WriteLine($"PASS {checks} counted assertions plus comparison and cooperation checks");
