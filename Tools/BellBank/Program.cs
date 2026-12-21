using System;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using Minnow;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
partial class Bench
{
    const string dir="Docs/BellBank/";
    static void Check(bool ok,string why){if(!ok)throw new Exception(why);}
    static Frame F(V p,float h=0,float speed=0)=>new Frame(p,Quaternion.CreateFromAxisAngle(V.UnitY,h*MathF.PI/180),Soundings.Unit(h)*speed,V.Zero,p);
    static float[] xy(V p)=>new[]{EN(p).X,EN(p).Z};
    static void Export()
    {
        float[][] pts(V[] a)=>a.Select(xy).ToArray();
        var data=new{rocks=new[]{0,1}.Select(i=>BellRocks.Faces(i).Select(v=>new[]{v.X,v.Z,v.Y})),Id,Width,Height,Grid,ReefRadius,BuoyRadius,Names,Ids,low=xy(Low),pair=xy(Pair),reef=xy(Reef),
            land=Land.Select(pts),habitat=Patches.Select(pts),shelter=pts(Shelter),routes=Routes.Select(pts),
            depth10m=Enumerable.Range(0,151).Select(y=>Enumerable.Range(0,201).Select(x=>(int)Math.Round(Map.Depth(P(10*x,10*y)))))};
        File.WriteAllText(dir+"BellBank.json",JsonSerializer.Serialize(data));
        var coast=Enumerable.Range(0,InletMainland.Count).Select(i=>InletMainland.Point(i)).Where(p=>Math.Abs(p.Z)<550).Select(p=>new[]{p.X,p.Z});
        File.WriteAllText(dir+"Gull.json",JsonSerializer.Serialize(new{coast,land=InletShore.Land.Select(s=>new[]{s.Center.X,s.Center.Z,s.X,s.Z}),banks=Banks.All.Select(b=>new{b.Name,x=b.Point.X,z=b.Point.Z,b.Width})}));
    }
    static void Survey()
    {
        Check(EN(Harbor.Berth)==new V(225,0,300),"datum");
        for(int i=0;i<4;i++)
        {
            var r=Routes[i];float gap=1000,mid=1000;
            for(int k=1;k<r.Length;k++)
            {
                var a=r[k-1];var b=r[k];
                Check(Map.Leg(a,b)&&Map.Leg(b,a),"route "+i);
                for(int j=0;j<=1000;j++)
                {
                    V p=V.Lerp(a,b,j*.001f);
                    gap=Math.Min(gap,Map.Clearance(p));
                    if(Inlet.Range(p,Harbor.Berth)>60)mid=Math.Min(mid,Map.Clearance(p));
                }
            }
            Console.WriteLine($"PASS {Names[i]} both ways {Distance(r):F1} m, min gap {gap:F1} m, beyond 60 m {mid:F1} m, spare s (8 min empty/4/4+front; 3 min 4/slow) {BellTrip.Margin(i,8,0):F1} {BellTrip.Margin(i,8,4):F1} {BellTrip.Margin(i,8,4,true):F1} {BellTrip.Margin(i,3,4):F1} {BellTrip.Margin(i,3,4,false,true):F1}");
            Check(mid>6.3+8+12,"8 m drift + 12 m rescue envelope");
            // Circular 36 m fillets, tangent to the legs, sampled in both directions.
            for(int k=1;k<r.Length-1;k++)
            {
                V u=V.Normalize(r[k]-r[k-1]),v=V.Normalize(r[k+1]-r[k]);
                float d=36*MathF.Tan(MathF.Acos(V.Dot(u,v))/2);
                V start=r[k]-u*d,end=r[k]+v*d,c=start+V.Normalize(v-u*V.Dot(u,v))*36,prior=start;
                for(int j=1;j<=100;j++){
                    V p=c+36*V.Normalize(V.Lerp(start-c,end-c,j/100f));
                    Check(Map.Leg(p,prior,14.3f)&&Map.Leg(prior,p,14.3f),"fillet");prior=p;
                }
            }
        }
        var line=Routes[1];
        foreach(var p in new[]{P(407,448),Low,P(999,670),Pair})
            Console.WriteLine($"  {EN(p)} min direct axis {Enumerable.Range(1,3).Min(k=>Edge(p,line[k-1],line[k])):F2}");
        Check(!Map.Leg(Routes[0][3],Routes[1][3])&&!Map.Beam(Routes[1][3],Routes[0][3],3),"reef");
        Check(!Map.Leg(Routes[1][1],Routes[1][1]+V.Normalize(Routes[1][1]-Harbor.Berth)*620),"missed turn");
        Check(!Map.Leg(P(220,300),P(100,300))&&!Map.Leg(P(500,500),P(2100,400)),"quay + bounds");
        Check(Math.Abs(Course.Cruise(F(P(900,400),0,3),true,2,24)-3)<.001,"measured speed");
        Console.WriteLine("PASS blocked shortcut, missed first turn, occlusion, quay, bounds, loaded observed speed, 36 m fillets. 4.6 m/s, 2 s reaction + 0.6 m/s² braking = 26.84 m.");
    }
    static void Seeds()
    {
        var buf=new FishSample[32];int samples=0;
        for(int i=1;i<=100;i++)
        {
            var a=Map.Spawn(i);var b=Map.Spawn(i);
            Check(a.Groups[1].Center!=Map.Spawn(i+1).Groups[1].Center,"day");
            for(int j=0;j<=63000;j++)
            {
                if(j%500==0)for(int k=1;k<=4;k++)
                {
                    var s=a.Groups[k];
                    Check(s.Center==b.Groups[k].Center&&Gap(s.Center,Patches[s.Home])<0,"replay/habitat "+i+"/"+k);
                    if(k==1)Check(Map.Leg(Routes[0][3],s.Center)&&s.Feeding>0,"coastal");
                    int count=a.Query(k,j,buf,out _);
                    for(int n=0;n<count;n++)
                    {
                        var q=buf[n];samples++;
                        Check(q.Depth>0&&q.Depth<Map.Depth(q.Point)&&Map.Clearance(q.Point)>0,"sample");
                    }
                }
                if(j<63000){a.Advance(Harbor.Berth,0,0);b.Advance(Harbor.Berth,0,0);}
            }
        }
        Console.WriteLine($"PASS 100/100 replay + next day, 63000 ticks each, reachable lee & {samples} sample checks every 10 s incl. endpoints");
    }
    static BellTrip Set(int seed,int mode,out int n)
    {
        var t=new BellTrip(seed);var s=t.Sea.Groups[2];var center=Routes[1][3];
        // Matched 13 s observation and 13 s reposition. Exact placement after observation is scripted.
        V bird=new V(MathF.Round(s.Center.X/20)*20,0,MathF.Round(s.Center.Z/20)*20);
        V target=mode==0?center+Soundings.Unit(seed*137.5f)*60:bird;
        Frame f=default;
        for(int j=0;j<650;j++)
        {
            f=F(bird-V.UnitZ*(43-j*.030f),0,1.5f);
            t.Step(f,mode==2?2UL:0UL);
        }
        var e=t.Nav.Display.Focus;
        n=e.Passes;
        if(mode==2&&n==2)target=e.Fix+e.Drift*19;
        f=F(target-V.UnitZ*18);
        for(int j=0;j<650;j++)t.Step(f,0);
        Check(t.Cast(f,false),"cast");
        for(int j=0;j<400;j++)t.Step(f,0);
        return t;
    }
    static void Search()
    {
        using var w=new StreamWriter(dir+"Sets.csv");
        w.WriteLine("seed,strategy,passes,wet,empty");
        for(int m=0;m<3;m++)
        {
            int empty=0,fish=0,leads=0;
            for(int i=1;i<=100;i++)
            {
                var t=Set(i,m,out int passes);int n=t.Pending;if(i==83)Console.WriteLine($"seed83 mode={m} passes={passes} err={V.Distance(t.SetPoint,t.Sea.Groups[2].Center)} n={n}");
                if(n==0)empty++;fish+=n;if(passes==2)leads++;
                w.WriteLine($"{i},{m},{passes},{n},{(n==0?1:0)}");
            }
            Console.WriteLine($"PASS mode {m}, 100 sets, empty {empty}, reserved {fish}, two fixes {leads}");
        }
    }
    static void Trip(bool late)
    {
        var t=Set(83,2,out _);
        Check(t.Pending>0,"empty scripted haul");
        int held=t.Pending,rev=t.Revision;
        var f=F(t.SetPoint-V.UnitZ*18);
        t.Brake();for(int j=0;j<140;j++)t.Step(f,0,false,true);
        Check(t.Transfers==0&&t.Pending==held,"brake");t.Brake();
        for(int j=0;j<100;j++)t.Step(f,0,false,true);
        Check(!t.Transfer(rev)&&t.Transfers==1&&t.Sea.Captured==held,"retry");
        while(t.Pack()){}
        Check(t.Fish==held && t.Boat.Fishing.Hold.Total==held,"latch");
        Check(!t.Tie(f)&&!t.Tie(F(Harbor.Berth,0,1.04f)),"speed");
        Check(!t.Tie(F(P(225,313))) && t.Day.Book.Stage==TripStage.Sailing,"entrance");
        Check(t.Preview.Gross==0,"never bank before confirmation");
        f=F(Harbor.Berth);
        Check(t.Tie(f),"tie");
        int warnings=0;
        while(t.Left>43){warnings|=1<<t.Warning;t.Step(f,0);}
        for(int j=0;j<43;j++)t.Step(f,0,!late);
        t.Step(f,0,true);
        Check(warnings==7&&t.Done&&t.Preview.Late==late&&t.Credit==(late?0:t.Sold)&&t.Sold==t.Preview.Boxes.Sum(c=>Harbor.Price(c,late)),"deadline");
        Check(!t.Day.Bell(1,t.Day.Book.Generation,t.Day.Book.Lines,f,default),"repeat");
        Console.WriteLine($"PASS tow={late}, both warnings, 43 ticks / last tick, speed, repeated confirmation, {held} secured. Practice cash {t.Sold}, credit {t.Credit}");
    }
    static void Interactions()
    {
        var t=new BellTrip(83);var s=t.Sea.Groups[1];var f=F(s.Center-V.UnitZ*34,0,1.5f);
        for(int j=0;j<149;j++)t.Step(f,2);
        Check(!t.PlotAt(Plot.Mark,f),"early");t.Step(f,2);
        Check(t.PlotAt(Plot.Mark,f),"mark");
        for(int j=0;j<450;j++)t.Step(f,2);
        Check(t.Nav.Display.Focus.Passes==1,"stationary");
        var old=t.Nav.Display;f=F(f.Origin+V.UnitZ*13,0,1.5f);
        t.Step(f,1);
        Check(!t.Nav.Edit(Plot.Clear,0,default,old.Revision,old.Lease,0,f)&&!t.PlotAt(Plot.Mark,f),"lease");
        for(int j=0;j<150;j++)t.Step(f,1);
        Check(t.PlotAt(Plot.Lead,f),"new mate");
        for(int j=0;j<1250;j++)t.Step(F(Harbor.Berth),0);
        Check(t.Nav.Display.Route.Count==0&&t.Nav.Display.MarkNumber==0,"stale lead");
        f=F(Routes[0][3]);t.Step(f,2);
        Check(t.PlotAt(Plot.Add,f,Routes[1][3])&&!BellTrip.Length(f.Origin,t.Nav.Display.Route,out _),"blocked");
        t.PlotAt(Plot.Clear,f);
        for(int j=0;j<6;j++)Check(t.PlotAt(Plot.Add,f,Harbor.Berth)==(j<5),"cap");
        Check(t.Route(0,true,f.Origin),"return");
        for(int k=0;k<4;k++)
        {
            V end=Routes[k][Routes[k].Length-1];
            Check(t.Route(k,true,end)&&BellTrip.Length(end,t.Nav.Display.Route,out float len)
                &&MathF.Abs(len-Distance(Routes[k]))<.1f,"retraced length");
        }
        t.Step(f,0);
        f=F(s.Center-V.UnitZ*12);
        Check(t.Cast(f,true),"rod");
        var bank=t.Sea;
        uint net=bank.Reserve(52,1,bank.Tick,uint.MaxValue,12);
        Check(net!=0&&s.Available==s.Stock-13,"rod/net");
        Check(bank.Close(52,false)==12&&bank.Close(52,true)==0,"release");
        t.Cut();Check(s.Available==s.Stock,"cut");
        var deep=new BellTrip(83);var pos=deep.Sea.Groups[3].Center;
        f=F(pos-V.UnitZ*30);for(int j=0;j<150;j++)deep.Step(f,2);
        Check(deep.Nav.Display.Focus.Layer>50&&deep.Nav.Display.Focus.Strength==3,"deep");
        f=F(pos-V.UnitZ*18);deep.Cast(f,false);for(int j=0;j<400;j++)deep.Step(f,0);
        Check(deep.Pending==0,"deep set");
        Console.WriteLine("PASS mark, stationary, handoff, lease, stale lead, blocked route, waypoint cap, shared stock, deep miss");
    }
    static void Main(string[] args)
    {
        if(args.Length==1&&args[0]=="--beam"){OceanBench.BeamTrial();return;}
        if(args.Length==2)
        {
            if(args[0]=="--beacon")
            {
                File.WriteAllText(Path.Combine(args[1],"beacon.json"),JsonSerializer.Serialize(BellPort.Lighthouse().Faces.ToDictionary(k=>k.Key,k=>k.Value.Select(v=>new[]{v.X,v.Y,v.Z}))));
                var depth=BellNight.BeamDepth(new BellPort());
                File.WriteAllBytes(Path.Combine(args[1],"scatter.r8"),BellNight.BeamScatter(depth));
                using var file=new BinaryWriter(File.Create(Path.Combine(args[1],"beam.f32")));
                foreach(var range in depth)file.Write(range);
                return;
            }
            if(args[0]=="--night"){OceanBench.Night(args[1]=="test"?null:args[1]);return;}
            if(args[0]=="--fog"){OceanBench.Outbound(args[1],true);return;}
            if(args[0]=="--outbound"){OceanBench.Outbound(args[1]);return;}
            if(args[0]=="--air"){Air(args[1]);return;}
            if(args[0]=="--shift"){Shift(args[1]);return;}
            if(args[0]=="--surfaces"){Surfaces(args[1]);return;}
            if(args[0]=="--port"){Port(args[1]);return;}
            throw new ArgumentException("Unknown Bell Bank export");
        }
        if(args.Length==1){Film(args[0]);return;}
        Air();Shift();Surfaces(null);Port();Export();Survey();Replay();
        OceanBench.BankTrials();OceanBench.Outbound();FogTrial();OceanBench.BeamTrial();OceanBench.Night();OceanBench.Night(null,true);OceanBench.Outbound(null,true);Interactions();Trip(false);Trip(true);Search();Seeds();
    }
}
