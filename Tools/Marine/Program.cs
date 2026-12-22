using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Minnow;
using Minnow.Marine;
using Minnow.Marine.Hauler;
using Minnow.Marine.Seine;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
using static System.Console;
using static System.MathF;
System.Globalization.CultureInfo.CurrentCulture=System.Globalization.CultureInfo.InvariantCulture;
if(args.Length>0&&args[0]=="--fights"){FightReport.Run();return;}
int checks=0;
void Check(bool ok,string reason){checks++;if(!ok)throw new Exception(reason);}
var times=new List<double>();
// The next rod height for an angler who pumps: guide holds the stroke direction, pitch is the height now (0 up, 16 down).
float Pump(ref FightGuide guide,float pitch,Rod rod){
    guide.Observe(rod,pitch,rod.Tension);
    return Math.Clamp(pitch+(guide.Hint==RodHint.Raise?-.63f:.63f),0,16);
}
void Recover(bool reverse,bool bait,bool block)
{
    var v=new Voyage(18,1607);var t=new Trial(18,Drill.Soaked,voyage:v);var s=t.Gear;
    var pending=new List<Catch>();
    void Do(Act a){
        int rev=s.Revision,seq=s.Crew[1].Seq+1;
        bool Send()=>s.Send(1,s.Epoch,rev,s.Crew[1].Lease,seq,a);
        Check(Send(),$"{a}: {s.Stage} #{s.Next+1} {s.Load}");Check(!Send(),"duplicate");
    }
    void Wait(int n){while(n-->0)t.Update();}
    if(!reverse){t.Centre.Z-=72;Wait(3);}
    Do(reverse?Act.PickB:Act.PickA);Do(Act.Thread);
    for(int j=0;j<12;j++){
        Do(Act.Run);
        for(int i=0;i<1600&&s.Stage==Stage.Haul&&!s.Snagged;i++)t.Update();
        if(s.Snagged){
            Check(s.Next==6,"wrong rock");Wait(5);t.Course=90;Wait(80);
            Do(Act.Ease);Wait(78);Do(Act.Brake);t.Course=0;Wait(20);Do(Act.Test);Do(Act.Run);
            for(int i=0;i<2000&&s.Stage==Stage.Haul;i++)t.Update();
        }
        var h=s.Current;Check(s.Stage==Stage.Rail,"rail");
        if(h.Reserved){
            Do(Act.Support);if(s.Stage==Stage.Rail)Do(Act.Support);
            if(h.Id==6){s.Leave(1);s.Join(1);s.Crew[1].Pos=Set.Control;}
        }
        Do(Act.Unhook);
        if(h.Cargo!=Cargo.Tray)continue;
        Do(Act.LiftTray);s.Crew[1].Pos=Set.Table;Do(Act.Lay);
        int air=h.Air;
        if(block&&pending.Count==4){
            Check(!v.Receive(s,h)&&h.Cargo==Cargo.Table,"backpressure");Wait(10);
            Check(v.Receiver.FinishOne(pending[0]),"free");pending.RemoveAt(0);
        }
        Check(v.Receive(s,h)&&!v.Receive(s,h),"handoff");
        var row=v.Lot(h.Sample.Operation)[0];pending.Add(row);
        if(!block){Check(v.Receiver.FinishOne(row,bait:bait&&h.Id==2),"direct");pending.Clear();}
        Check(row.Air==air&&row.Product.Air==air&&row.Hook==h.Id,"age");
        s.Crew[1].Pos=Set.Control;
    }
    Do(Act.Stow);
    foreach(var c in pending)Check(v.Receiver.FinishOne(c,bait:bait&&c.Hook==2),"ice");
    var all=v.Lots.SelectMany(x=>x).OrderBy(x=>x.Hook).ToArray();
    Check(string.Join(",",all.Select(x=>x.Hook))=="2,3,6,8,10,11","hooks");
    Check(all.Count(c=>c.State==Fate.Iced)==(bait?5:6),"count");
    var center=v.HoldCentre(26500,1,out float kg);
    Check(kg>0&&center.X>0&&center.Z<0,"mass placement");
    if(!reverse)WriteLine($"Hydro probe {kg:F3} kg starboard, transverse {center.X*1000:F2} mm, longitudinal {center.Z*1000:F2} mm");
    v.Reconcile();int cash=v.Receiver.Sell();
    Check(v.HoldCentre(26500,1,out float empty).X==0&&empty==0,"sold mass");
    Check(cash==(bait?23000:27000)&&v.Receiver.Sell()==0,"cash");
    WriteLine($"End {(reverse?"B":"A")}  {(bait?5:6)} iced  {(bait?1:0)} bait  {cash} cents  blocked={block}  mm {string.Join(",",all.Select(x=>x.Fish.Millimetres))}");
}
Recover(false,false,false);Recover(true,false,true);Recover(true,true,false);
for(int mode=0;mode<3;mode++){
    var v=new Voyage(20);var net=new SetReplay(v,mode);
    using var w=new BinaryWriter(File.Create($"net{mode}.bin"));
    while(!net.Done){
        net.Step();var g=net.Curtain;
        w.Write(g.Time);w.Write(g.Gap);
        for(int j=0;j<=128;j++){
            var (a,b)=g.Edge((Net.Tau-g.Gap)*j/128);
            foreach(var p in new[]{a,b}){w.Write(p.X);w.Write(p.Y);w.Write(p.Z);}
        }
        foreach(var f in net.School){
            var sec=g.At(f.P);
            if(f.Route==Route.Inside&&!sec.Open&&sec.Below<=0)Check(sec.Clearance>.078f,"panel leak");
            foreach(var p in new[]{f.P,f.Velocity}){w.Write(p.X);w.Write(p.Y);w.Write(p.Z);}w.Write((float)f.Route);
        }
    }
    var rows=v.Lot(net.Wet)??new List<Catch>();
    WriteLine($"Set {mode}: {string.Join("  ",net.School.GroupBy(f=>f.Route).Select(g=>g.Key+" "+string.Join(",",g.Select(f=>f.Id+1))))}  committed {rows.Count}");
    Check(rows.Select(c=>c.Fish.Index).SequenceEqual(net.School.Where(f=>f.Route==Route.Inside).Select(f=>f.Id)),"net IDs");
    foreach(var c in rows)c.Expose(v.Tick);
    for(int i=0;i<rows.Count;){
        int n=v.Receiver.Pour(v,net.Wet,i,0,1,true);
        Check(n>0&&v.Receiver.Pour(v,net.Wet,i,0,1,true)==0,"retry");
        for(int j=0;j<n;j++)Check(v.Receiver.FinishOne(rows[i+j]),"net ice");i+=n;
    }
    Check(v.Receiver.Sell()==3750*rows.Count,"herring");v.Reconcile();
}

foreach(var k in (StockKind[])Enum.GetValues(typeof(StockKind))){
    var sample=Enumerable.Range(1,100000).Select(x=>new Specimen(k,x,(int)k,5)).ToArray();
    var count=sample.Count(f=>f.Trophy());Check(count>870&&count<1130,"rarity");
    WriteLine($"{k}  {count}/100000 exceptional   {sample.Min(f=>f.Grams)} to {sample.Max(f=>f.Grams)} g");
}
foreach(int id in new[]{1,3}){
    var d=new RodDrill(new Voyage(42),id);
    using var w=File.CreateText($"rod{id}.csv");
    var guide=new FightGuide();float pitch=10;
    for(int i=0;i<2400&&d.Hands==null;i++){
        var r=d.Rod;
        float yaw=Soundings.Bearing(r.Point-d.Boat.World(Deck.Socket(3)));
        bool hold=r.Tension<.57f&&(!r.Surge||r.Slack>.1f);
        pitch=Pump(ref guide,pitch,r);
        d.Step(true,hold,!hold&&r.Tension>.53f,yaw,pitch);
        r=d.Rod;
        var p=r.Point-d.Boat.World(Deck.Socket(3));
        if(r.Phase==RodPhase.Fighting)w.WriteLine($"{p.Z},{p.X},{r.Depth},{r.Tension},{r.Slack},{r.Pull},{(r.Warning?1:0)},{(r.Surge?1:0)},{(hold?1:0)}");
    }
    WriteLine($"rod {id}   {d.Rod.Phase}   {d.Trip.Tick}");
    Check(d.Hands!=null,"observant angler");
}
foreach(int k in new[]{1,3}){
    var d=new RodDrill(new Voyage(8),k);
    for(int i=0;i<1300&&d.Rod.Phase<=RodPhase.Fighting;i++)
        d.Step(true,i%7<3,false,90,10);
    WriteLine($"Fixed tap drill {k} -> {d.Rod.Phase}");
    if(k==3)Check(d.Rod.Phase==RodPhase.Broken,"blind taps");
}
var folder=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString());
for(int scenario=0;scenario<3;scenario++){
    var v=new Voyage(30+scenario);
    var row=v.Lot(v.Claim(Method.Rod,1,uint.MaxValue,v.Tick))[0];row.Expose(0);
    var h=new HandOff(v,row);var book=new RecordBook(folder,19);
    Check(!book.Record(row,19),"premature record");
    using var w=File.CreateText($"hands{scenario}.csv");
    for(int tick=0;tick<330;tick++){
        if(tick==184){
            h.Open=scenario==2;
            Check(h.Release(1,scenario==1,scenario==2),"release");
        }
        v.Advance();h.Step(true);
        if(tick<150)Check(h.Buck==0&&h.Mode==Grip.Held,"safe");
        if(scenario==0&&tick>=200&&h.Mode==Grip.Flight)h.Pick(2,HandOff.Palm(2),true,0,true,false);
        var p=h.Position;w.WriteLine($"{p.X},{p.Y},{p.Z},{h.Holder},{h.Buck},{(int)h.Mode}");
    }
    WriteLine($"Handling {scenario} {h.Mode} holder {h.Holder} bounces {h.Bounces}");
    if(scenario==0)Check(h.Holder==2&&h.Mode==Grip.Held,"catch");
    if(scenario==1)Check(h.Mode==Grip.Loose,"deck");
    if(scenario==2){
        Check(h.Mode==Grip.Iced&&v.Receiver.FinishOne(row)&&!v.Receiver.FinishOne(row),"toss");
        Check(row.Air==0&&book.Record(row,19,2),"guest");
        File.WriteAllText(Path.Combine(folder,"trial-19.tsv.pending"),"partial");
        var copy=new RecordBook(folder,19);
        Check(!copy.Record(row,19,2)&&copy.Count==1&&copy.Best(StockKind.Mackerel)!=null,"replay");
    }
    v.Reconcile();
}
Directory.Delete(folder,true);
for(int i=0;i<3;i++){
    int winners=0;var v=new Voyage(90);
    long[] ids={v.Sea.NextRodOperation(),v.Next(),v.Next()};
    for(int j=0;j<3;j++)if(v.Sea.Reserve(ids[(j+i)%3],1,0,1,1)>0)winners++;
    Check(winners==1&&v.Sea.Close(ids[i],true)==1&&v.Sea.Close(ids[i],true)==0,"contest");
}
foreach(int tick in new[]{0,11999,12000,12001,23999,24000,24001}){
    foreach(var pair in new[]{(1,10000),(2,15000),(4,16000),(4,20000),(5,22000)}){
        var item=new Minnow.Marine.Intake.Item(1,0,pair.Item1 switch{
            1=>Minnow.Marine.Intake.Kind.Mackerel,2=>Minnow.Marine.Intake.Kind.Herring,
            4=>Minnow.Marine.Intake.Kind.Cod,_=>Minnow.Marine.Intake.Kind.Halibut},0);
        item.Cut=pair.Item2==20000;
        Check(item.Cents(tick)*4==pair.Item2*(tick<12000?100:tick<24000?80:50)/100,"price");
    }
}
using(var w=File.CreateText("lead.csv")){
 for(int i=0;i<500;i++){
    var c=Signature.Lead(Species.Cod,i,false,false);var h=Signature.Lead(Species.Halibut,i,false,false);
    w.WriteLine($"{c.Side},{c.Newtons},{h.Side},{h.Newtons}");
 }
}
// Continue with packet and station checks.
foreach(int seats in new[]{2,4,6}){
    var rng=new Random(230+seats);
    var p=new Practice(300+seats,1,0);
    var guests=new Minnow.Marine.Display[seats];var queue=new Queue<(int due,int seat,byte[] data)>();
    for(int j=1;j<=seats;j++){p.Join(j);guests[j-1]=new Minnow.Marine.Display();}
    long bytes=0;int dropped=0;byte[] old=null;
    var timer=System.Diagnostics.Stopwatch.StartNew();times.Clear();
    for(int i=0;i<1600;i++){
        if(i==720){p.Leave(2);p.Join(2);guests[1]=new Minnow.Marine.Display();}
        if(i%5==0)for(int j=1;j<=seats;j++){
            if(rng.NextDouble()>.02)queue.Enqueue((i+2+(i%2),j,null));
        }
        while(queue.Count>0&&queue.Peek().due<=i){
            var item=queue.Dequeue();
            if(item.data==null){
                p.Input(item.seat,p.Trip.Epoch,i+1,Keys.Reel,90,10);
            }
            else Check(guests[item.seat-1].Read(item.data),"fresh packet");
        }
        double start=timer.Elapsed.TotalMilliseconds;p.Step();times.Add(timer.Elapsed.TotalMilliseconds-start);
        if(i%4==0){
            var a=p.View.Write();old??=a;
            Check(a.Length<=1200,"view too big");
            for(int j=2;j<=seats;j++){
                bytes+=a.Length;
                if(rng.NextDouble()<.02){dropped++;continue;}
                queue.Enqueue((i+2+(i/4)%2,j,a));
            }
        }
    }
    for(int j=1;j<seats;j++)Check(guests[j].Tick>=1580&&!guests[j].Read(old),"late packet");
    times.Sort();WriteLine($"{seats} seats    loss fixture   {bytes/32} B/s aggregate payload    {dropped} snapshots dropped    practice core p95 {times[1520]:F4} ms");
}
foreach(var longArea in new[]{Waters.Unspecified,Waters.NeedleSound,Waters.WhiteShelf})
{
    bool filming=longArea!=Waters.Unspecified;
    var p=new Practice(101,10,0,area:longArea,lineCamera:filming);p.Join(1);p.Join(2);
    var s=p.Line.Gear;
    int seq=0;
    void Step(Keys key){
        Check(p.Input(1,101,++seq,key,90,10),"key");
        p.Step();
    }
    if(filming){Step(0);Check(p.View.Event==Practice.Standby,"longline waits");Step(Keys.Use);Step(0);}
    Step(Keys.Run);for(int j=0;j<4;j++)Step(0);
    Check(s.Snagged&&p.View.Count==0,"07");Step(Keys.Pay);for(int j=0;j<80;j++)Step(0);Step(Keys.Ease);
    for(int j=0;j<200;j++)Step(Keys.Turn);Step(Keys.Use);Step(0);Step(Keys.Run);
    for(int j=0;j<2000&&s.Stage==Stage.Haul;j++)Step(0);
    Check(s.Stage==Stage.Rail,"07 rail");Step(Keys.Use);Step(0);Step(Keys.Run);
    if(filming)Check(p.View.Event==Practice.Tracking&&p.View.Count==1&&p.View.Fish[0].Kind==StockKind.Halibut,"halibut lift");
    for(int j=0;j<2000&&s.Stage==Stage.Haul;j++)Step(0);
    Check(s.Current.Id==6&&s.Stage==Stage.Rail,"06 rail");
    p.Input(2,101,1,Keys.Help,90,10);Step(0);Step(Keys.Use);
    Check(s.Stage==Stage.Supported,"cradle");
    p.Leave(2);p.Join(2);
    for(int j=0;j<5;j++){Step(0);Step(Keys.Use);}
    Check(p.Trip.Lot(s.Hooks[5].Sample.Operation)[0].State==Fate.Iced,"06 iced");
    p.Trip.Reconcile();WriteLine("07 brake, ease, align, retest -> paired support, reconnect, 06 iced");
}
foreach(int mode in new[]{0,1,2,3,4,5,7,8,9}){
    var p=new Practice(101,mode,1);p.Join(1);
    var guide=new FightGuide();float pitch=10;
    Check(!p.Input(1,99,1,Keys.Run,90,10),"bad epoch");
    for(int i=0;i<1700;i++){
        if(mode==5){
            var rod=p.Rod.Rod;
            float yaw=Soundings.Bearing(rod.Point-p.Rod.Boat.World(Deck.Socket(3)));
            var k=rod.Phase==RodPhase.Dip||rod.Phase==RodPhase.Alongside?Keys.Click:
                rod.Tension<.57f&&(!rod.Surge||rod.Slack>.1f)?Keys.Reel:rod.Tension>.53f?Keys.Ease:0;
            if(p.Rod.Hands!=null)k=p.Rod.Hands.Age==4?Keys.Use:p.Rod.Hands.Age==5?Keys.Chest:0;
            pitch=Pump(ref guide,pitch,rod);
            p.Input(1,101,i+1,k,yaw,pitch);
        }else if(i%2==1)p.Input(1,101,i+1,i%4==1?Keys.Use:0,90,10);
        p.Step();
        if(mode==5&&p.Rod.Hands==null)Check(p.View.Count==0&&!p.View.Prompt.Contains("Pollock"),"hidden");
    }
    if(mode==5)Check(p.Rod.Row.State==Fate.Iced,$"rod to ice {p.Rod.Rod.Phase} {p.Rod.Row.State} {p.View.Prompt} {p.Rod.Hands?.Position} {p.Rod.Hands?.Age}");
    if(mode>=7)Check(p.Trip.Sea.Captured==p.Trip.Lots.SelectMany(x=>x).Count(r=>r.State==Fate.Iced),"pocket to ice");
    p.Trip.Reconcile();WriteLine($"Mode {mode} {p.View.Prompt}");
}
// Continue with the observer and transfer checks.
{
 var c=new Calls(19,null);
 for(int i=0;i<100;i++){
    for(int t=0;t<250;t++)c.Step();
    Check(!c.Call(),"incomplete call");c.Guess=c.Hauler?2:1;c.Action=1;c.Confidence=3;
    Check(c.Call()&&!c.Call(),"one judgment");c.Next();
 }
 Check(c.Matrix.Sum()+c.Control.Sum()==100,"confusion totals");
 WriteLine("100 synthetic form submissions validated. No human recognition data.");
}
{
 var v=new Voyage(511);var h=v.Sea.Groups[4].Sample(2,0);
 Check(v.Find(h.Point-V.UnitY*h.Depth,0,out var s)&&v.Reserve(ref s),"real sample");
 var row=v.Lot(s.Operation)[0];
 Check(v.Close(s,false)&&!v.Close(s,false),"escape");
 s.Operation=0;
 Check(v.Reserve(ref s),"recapture");
 var next=v.Lot(s.Operation)[0];Check(next.Fish.Grams==row.Fish.Grams&&next.Fish.Millimetres==row.Fish.Millimetres,"no reroll");
 Check(v.Close(s,true)&&v.Lose(next)&&!v.Lose(next)&&v.Receiver.Sell()==0,"washout");
 v.Reconcile();v.Advance();Check(v.Claim(Method.Net,2,1,0)==0,"stale");
 v.Host.EnableGrounds(512);Check(v.Claim(Method.Rod,1,1,v.Tick)==0,"replaced");
}
{
 var v=new Voyage(71);var row=v.Lot(v.Claim(Method.Rod,1,1,0))[0];
 var bare=new HandOff(v,row);var glove=new HandOff(v,row);
 bool slipped=false;
 for(int i=0;i<4000;i++){
    v.Advance();bare.Step(false);glove.Step(true);
    Check(glove.Mode==Grip.Held,"glove");
    if(bare.Mode!=Grip.Held){
       Check(i>=150&&bare.Buck>.99f,"peak slip");slipped=true;break;
    }
 }
 Check(slipped,"expected slip");
 Check(glove.Release(1,false),"throw");
 for(int i=0;i<21;i++)glove.Step(true);
 var palm=HandOff.Palm(2);
 Check(!glove.Pick(2,palm,false,2,false,false)&&!glove.Pick(2,palm,false,8,true,false)&&
       !glove.Pick(2,palm,true,0,true,true)&&glove.Pick(2,palm,false,7,true,false),"grace window and rescue");
 WriteLine($"Grip lost on peak at tick {v.Tick}. Glove kept the same sample and caught at grace tick 7.");
}
{
 var v=new Voyage(103);var row=v.Lot(v.Claim(Method.Rod,3,1,0))[0];
 row.Expose(0);Check(v.Deposit(row)&&v.Receiver.FinishOne(row)&&v.Receiver.Sell()==0,"pollock unpriced");
 v.Reconcile();
}
{
    var trophy=Enumerable.Range(1,100000).Select(seed=>new Specimen(StockKind.Halibut,seed,5,5)).OrderByDescending(f=>f.Millimetres).First();
    Check(trophy.Heavy&&trophy.Trophy()&&trophy.Length>1.60f&&trophy.Length<=1.88f,"bench conflict");
    WriteLine($"Measure {trophy.Millimetres} mm / {trophy.Grams} g   cradle 1880   bench 1600   overhang {trophy.Millimetres-1600} mm");
}
foreach(int mode in new[]{3,4}){
    var lab=new Practice(211,mode,0);
    using var trace=new StreamWriter($"bottom{mode}.csv");
    var prior=new Pose[3];
    var origin=lab.Trip.Sea.Groups[mode+1].Center;
    float[] phases={0,2.35f,4.7f};
    for(int tick=1;tick<=2050;tick++){
        lab.Step();
        Check(lab.View.Count==(mode==3?3:1),"bottom sample count");
        for(int i=0;i<lab.View.Count;i++){
            var f=lab.View.Fish[i];var delta=f.P-prior[i].P;
            var ground=lab.Trip.Sea.Groups[mode+1].Sample(i,tick);
            Check(V.Distance(ground.Point,origin+new V(f.P.X,0,f.P.Z))<.0001f&&
                Abs(Soundings.Depth(ground.Point)-ground.Depth-f.P.Y)<.0001f,"sonar and camera agree");
            Check(f.P.Y>=f.Length*(mode==3?.15f:.053f),"bottom clearance");
            Check(Abs(f.Forward.Length()-1)<.0001f,"heading");
            if(mode==4)delta.Y=0; // Level body while rising
            if(tick>1&&delta.Length()>.0005f)
                Check(V.Dot(V.Normalize(delta),f.Forward)>.985f,"heading along track");
            if(mode==4&&tick<=60)Check(f.Beat==0&&(tick==1||delta.Length()<.0001f),"still on bed");
            if(i>0)Check(V.Distance(f.P,prior[i-1].P)>.31f,"cod spacing");
            phases[i]+=.02f*(mode==3?1.45f:.83f)*2*PI*(.6f+.55f*f.Beat);
            float Bend(int j)=>BottomSwim.Bend(f.Kind,j,phases[i],f.Beat);
            Check(Abs(Bend(0))<.17f,"steady head");
            trace.WriteLine($"{tick},{i},{f.Length},{f.P.X},{f.P.Y},{f.P.Z},{f.Forward.X},{f.Forward.Y},{f.Forward.Z},{f.Bank},{f.Beat},{phases[i]},"+string.Join(",",Enumerable.Range(0,8).Select(Bend)));
            prior[i]=f;
        }
    }
    lab.Trip.Reconcile();
}
// Profiles stay on the authoritative stock. Both coasts use the same identity seed.
foreach(var season in new[]{Season.Summer,Season.Winter})
foreach(Waters area in Enum.GetValues(typeof(Waters))){
    if(area==Waters.Unspecified)continue;
    var population=new Voyage(123,27,area,season);
    foreach(var s in population.Sea.Groups.Skip(1))Check(Regional.Has(area,s.Species),"unexpected acoustic target");
    Check(population.Initial==new Voyage(123).Initial,"stock unchanged");
    for(int mode=0;mode<=10;mode++){
        if(!Regional.Allows(area,mode))continue;
        var p=new Practice(713,mode,0,area:area,season:season);
        p.Join(1);
        if(mode<5){
            for(int t=0;t<96;t++){
                p.Step();var d=new Minnow.Marine.Display();
                var bytes=p.View.Write();Check(bytes.Length<1200&&d.Read(bytes)&&!d.Read(bytes),"packet order");
                Check(d.Area==area&&d.Season==season&&d.Count==p.View.Count,"host region");
                var school=p.Trip.Sea.Groups[mode+1];
                for(int i=0;i<d.Count;i++){
                    var f=d.Fish[i];var s=school.Sample(i,p.Trip.Tick);
                    Check(Regional.Has(area,f.Kind)&&f.Length==p.Trip.Identify(f.Kind,mode+1,i).Length,"visible identity");
                    Check(Abs(s.Depth+(mode<3?0:-Soundings.Depth(s.Point))+f.P.Y)<.0001f&&
                        V.Distance(s.Point,school.Center+new V(f.P.X,0,f.P.Z))<.0001f,"acoustic position");
                }
            }
        }else if(mode==5){
            p.Step();Check(p.View.Count==0&&Regional.Has(area,p.Rod.Row.Fish.Kind),"blind rod");
        }else if(mode<=9){
            for(int i=0;i<1800&&!p.Ring.Done;i++)p.Step();
            Check(p.Ring.Done&&p.Trip.Sea.Captured==p.Ring.School.Count(f=>f.Route==Route.Inside),"net closure");
            var lot=p.Trip.Lot(p.Ring.Wet);
            if(lot!=null)Check(lot.All(r=>r.Fish.Area==area)&&!p.Trip.Resolve(p.Ring.Wet,true),"one net claim");
            WriteLine($"{area} {season} set {mode-7} retained {p.Trip.Sea.Captured} / {p.Ring.School.Length}");
        }else{
            p.Step();Check(p.Line.Gear.Current.Id==7&&p.View.Count==0,"blind longline");
            Check(p.Trip.Lots.SelectMany(l=>l).All(c=>c.Fish.Area==area),"longline region");
        }
        p.Trip.Reconcile();
    }
}
foreach(bool atl in new[]{true,false}){
    var site=atl?Waters.GullInlet:Waters.PacificCoast;
    var herring=atl?Waters.BellBank:Waters.IceStrait;
    var shelf=atl?Waters.NeedleSound:Waters.WhiteShelf;
    for(int k=0;k<5;k++){
        var area=k==0?site:k==1?herring:k==2?(atl?Waters.GullInlet:Waters.IceStrait):shelf;
        var p=new Practice(13,k,0,area:area);
        using var trace=new StreamWriter($"region{k}-{(atl?1:0)}.csv");
        var phase=Enumerable.Range(0,16).Select(i=>i*2.35f).ToArray();
        var species=(StockKind)(k+1);
        var rod=k==0||k==2?new RodDrill(new Voyage(15,27,area),k+1):null;
        if(rod!=null)for(int j=0;j<66;j++)rod.Step(true,false,false,90,10);
        var set=k==1?new SetReplay(new Voyage(24,27,area),2):null;
        for(int t=1;t<=(k==4?2400:k==3?2050:450);t++){
            p.Step();float force=0;
            if(rod!=null){
                var r=rod.Rod;rod.Step(false,r.Tension<.55f&&!r.Surge,r.Tension>=.55f,90,10);
                force=k==0?rod.Rod.Pull:rod.Rod.Depth;
            }else if(set!=null){
                set.Step();force=set.School.Count(f=>f.Route!=Route.Inside);
            }else force=Signature.Lead(k==3?Species.Cod:Species.Halibut,t,false,false,atl).Newtons;
            for(int i=0;i<p.View.Count;i++){
                var f=p.View.Fish[i];
                phase[i]+=.02f*Regional.Hertz(f.Kind,atl)*2*PI*(.6f+.55f*f.Beat);
                float Bend(int j)=>k>=3?BottomSwim.Bend(f.Kind,j,phase[i],f.Beat):
                    f.Beat*(.35f+.19f*j+.12f*j*j)*Sin(phase[i]-j*.78f);
                trace.WriteLine($"{t},{i},{f.Length},{f.P.X},{f.P.Y},{f.P.Z},{f.Forward.X},{f.Forward.Y},{f.Forward.Z},{f.Bank},{f.Beat},{phase[i]},"+
                    string.Join(",",Enumerable.Range(0,8).Select(Bend))+$",{force}");
            }
        }
        p.Trip.Reconcile();
    }
}
{
 var recordFolder=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));
 var v=new Voyage(551,27,Waters.GullInlet,Season.Winter);
 var r=v.Lot(v.Claim(Method.Rod,1,1,0))[0];r.Expose(0);
 Check(v.Deposit(r)&&v.Receiver.FinishOne(r),"regional receipt");
 var book=new RecordBook(recordFolder,3);
 Check(book.Record(r,3)&&new RecordBook(recordFolder,3).Best(StockKind.Mackerel).Contains("Gull Inlet / Atlantic mackerel / Winter"),"regional saved record");
 Check(book.Best(StockKind.Mackerel,Waters.PacificCoast)==null&&book.Best(StockKind.Mackerel,Waters.GullInlet)!=null,"no cross-region best");
 Check(!book.Record(r,3),"no duplicate");
 v.Reconcile();Directory.Delete(recordFolder,true);
}
foreach(var area in new[]{Waters.GullInlet,Waters.BellBank,Waters.NeedleSound,Waters.IceStrait,Waters.WhiteShelf}){
    var summer=new Voyage(109,27,area);var winter=new Voyage(110,27,area,Season.Winter);
    var a=summer.Sea.Groups[3];var b=winter.Sea.Groups[3];
    Check(a.Center==b.Center&&a.Velocity.Length()>b.Velocity.Length(),"initial season velocity");
    for(int i=0;i<1050;i++){summer.Advance();winter.Advance();}
    Check(V.Distance(a.Center,b.Center)>.08f,"seasonal migration");
    summer.Reconcile();winter.Reconcile();
}
foreach(bool atl in new[]{true,false}){
    foreach(var season in new[]{Season.Summer,Season.Winter}){
        foreach(int group in new[]{1,3}){
            var site=atl?Waters.GullInlet:group==1?Waters.PacificCoast:Waters.IceStrait;
            var v=new Voyage(104,27,site,season);var d=new RodDrill(v,group);
            var guide=new FightGuide();float pitch=10;
            for(int i=0;i<2400&&d.Hands==null;i++){
                var r=d.Rod;
                float yaw=Soundings.Bearing(r.Point-d.Boat.World(Deck.Socket(3)));
                bool wind=r.Tension<.57f&&(!r.Surge||r.Slack>.1f);
                pitch=Pump(ref guide,pitch,r);
                d.Step(true,wind,!wind&&r.Tension>.53f,yaw,pitch);
            }
            Check(d.Hands!=null,$"landing {site} {group} {season} {d.Rod.Phase}");
            var fish=d.Row.Fish;
            Check(fish.Area==site&&fish.Season==season&&fish.Atlantic==atl,"landed provenance");
            d.Hands.Open=true;
            Check(d.Hands.Deposit()&&v.Receiver.FinishOne(d.Row),"regional processing");
            Check(v.Receiver.Sell()==(group==1?2500:0)&&v.Receiver.Sell()==0,"rod value and retry");
            v.Reconcile();
        }
        var herring=new Practice(318,9,0,area:atl?Waters.BellBank:Waters.IceStrait,season:season);
        herring.Join(1);
        for(int j=1;j<=1600;j++){
            if(j%2==1)herring.Input(1,318,j,j%4==1?Keys.Use:0,90,10);
            herring.Step();
        }
        int n=herring.Trip.Sea.Captured;
        Check(n>0&&herring.Trip.Receiver.Sell()==3750*n&&herring.Trip.Receiver.Sell()==0,"net value");
        herring.Trip.Reconcile();
    }
}
foreach(var area in new[]{Waters.GullInlet,Waters.PacificCoast,Waters.IceStrait})
foreach(int seed in new[]{0,1}){
    var film=new Practice(991,5,seed,area:area,lineCamera:true);
    var blind=new Practice(991,5,seed,area:area);
    film.Join(1);film.Join(2);blind.Join(1);
    film.Input(2,991,1,Keys.Use,90,10);
    for(int j=0;j<180;j++)film.Step();
    Check(film.Trip.Tick==0&&film.View.Event==Practice.Standby,"host starts recording trial");
    var guest=new Minnow.Marine.Display();int fight=0;
    var guide=new FightGuide();float pitch=10;
    for(int i=1;i<=1500&&film.Rod.Hands==null;i++){
        var r=film.Rod.Rod;
        float yaw=Soundings.Bearing(r.Point-film.Rod.Boat.World(Deck.Socket(3)));
        Keys cmd=r.Phase==RodPhase.Dip||r.Phase==RodPhase.Alongside?Keys.Click:
            r.Tension<.57f&&(!r.Surge||r.Slack>.1f)?Keys.Reel:r.Tension>.53f?Keys.Ease:0;
        pitch=Pump(ref guide,pitch,r);
        film.Input(1,991,i,i==1?Keys.Use:cmd,yaw,pitch);blind.Input(1,991,i,cmd,yaw,pitch);
        film.Step();blind.Step();
        Check(film.Rod.Rod.Point==blind.Rod.Rod.Point&&film.View.Load==blind.View.Load,"same solver during recording");
        Check(guest.Read(film.View.Write())&&guest.Lift==film.View.Lift,"camera snapshot");
        if(film.Rod.Rod.Phase==RodPhase.Fighting){
            fight++;
            Check(blind.View.Count==0&&guest.Count==1&&guest.Event==Practice.Tracking,"blind vs camera");
            var pose=guest.Fish[0];
            Check(V.Distance(pose.P+.495f*pose.Length*pose.Forward,guest.Tip)<.0001f&&pose.Kind==film.Rod.Row.Fish.Kind,"mouth and identity");
        }
    }
    Check(fight>50&&film.Rod.Hands!=null&&film.View.Event=="Deck","camera to deck");
    film.Trip.Reconcile();
}
foreach(bool atl in new[]{true,false}){
    // Watch one herring for five minutes: it must flash its side without showing a level camera its belly.
    var fish=new Specimen(StockKind.Herring,27,2,0,atl?Waters.BellBank:Waters.IceStrait);
    float lean=Enumerable.Range(0,15000).Max(t=>Abs(Regional.Track(fish,t*.02f,0).Bank));
    Check(lean>20&&lean<=40,$"herring leans {lean} degrees");
}
FightReport.Verify(Check);
WriteLine($"TOTAL PASS {checks} assertions");
