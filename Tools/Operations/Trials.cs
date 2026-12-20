using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;
using Minnow.Longline;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;

// Reuse one 64-sample stock across all three lines. Offset sample time, never reset it.
sealed class DayBank : IStock
{
    public readonly PracticeBank Day=new();
    public int Offset;
    public bool Find(V p,int tick,out Sample s)=>Day.Find(p,Offset+tick,out s);
    public bool Reserve(ref Sample s)=>Day.Reserve(ref s);
    public bool Close(Sample s,bool landed)=>Day.Close(s,landed);
}
static partial class Trials
{
    static void Check(bool ok,string why){if(!ok)throw new Exception(why);}
    static Frame Pose(V p,float speed=0)=>new(p,Quaternion.Identity,V.UnitZ*speed,V.Zero,p);
    static void Bell(string folder)
    {
        using var file=new StreamWriter(Path.Combine(folder,"pockets.csv"));
        file.WriteLine("seed,plan,leg_s,first,second,rod,move_s,passes1,passes2,legal,rod_first");
        foreach(string plan in new[]{"Direct","Visual","Shelter","WestLip","Mixed","Rods"})
        for(int seed=1;seed<=100;seed++)
        {
            var t=new BellTrip(seed);
            int route=plan=="Shelter"?0:plan=="WestLip"?3:1;
            double leg=Distance(Routes[route])/Course.Cruise(default,false,0,0);
            int start=route==0?1:route==3?4:2;
            int other=start==1?1:start==2?4:2;
            var sea=t.Sea;
            void Skip(double sec){for(int i=0;i<(int)Math.Round(sec*50);i++)sea.Advance(Harbor.Berth,0,0);}
            Skip(leg);
            int rod=0;
            bool legal=true;
            V from=Routes[route].Last();
            int Pocket(int id,out int passes)
            {
                var s=sea.Groups[id];
                V bird=new(MathF.Round(s.Center.X/20)*20,0,MathF.Round(s.Center.Z/20)*20);
                V target=bird;
                for(int j=0;j<650;j++)t.Step(Pose(bird-V.UnitZ*(43-j*.03f),1.5f),plan=="Visual"?0UL:2UL);
                var e=t.Nav.Display.Focus;
                passes=e.Passes;
                if(passes==2)target=e.Fix+e.Drift*19;
                var f=Pose(target-V.UnitZ*18);
                legal&=Map.Leg(from,f.Origin);
                from=f.Origin;
                for(int j=0;j<650;j++)t.Step(f,0);
                if(plan is "Mixed" or "Rods")
                {
                    // Scripted cast positions. No synthetic bites. A real fight is not modeled.
                    for(int i=0;i<(plan=="Mixed"?4:12);i++)
                    {
                        long op=sea.NextRodOperation();
                        if(sea.Dip(target,i%6,i,op)==id)rod+=sea.Close(op,true);
                        else sea.Close(op,false);
                    }
                    if(plan=="Rods"){Skip(8);return 0;}
                }
                if(!legal||!t.Cast(f,false)){legal=false;Skip(8);return 0;}
                for(int j=0;j<400;j++)t.Step(f,0);
                int n=t.Pending;
                for(int j=0;j<100&&t.Pending>0;j++)t.Step(f,0,false,true);
                if(t.Pending>0)throw new Exception("pocket did not transfer");
                while(t.Pack()){}
                return n;
            }
            int first=Pocket(start,out int pass1);int rodFirst=rod;
            Skip(120); // repeatable deck delay before the next observation
            double move=V.Distance(from,sea.Groups[other].Center)/Course.Cruise(default,false,0,first+rod);
            Skip(move);
            int second=Pocket(other,out int pass2);
            Check(sea.Captured==first+second+rod && sea.Groups.All(g=>g.Available==g.Stock),"pocket stock");
            file.WriteLine($"{seed},{plan},{leg:F3},{first},{second},{rod},{move:F3},{pass1},{pass2},{(legal?1:0)},{rodFirst}");
        }
    }

    // Based on Tools/Longline/Comparisons. Position the practice carriage at each guide.
    // Count landings at support, including bites during recovery, separately from soak reservations.
    static void Lines(string folder)
    {
        using var file=new StreamWriter(Path.Combine(folder,"lines.csv"));
        file.WriteLine("seed,set,reserved,landed,cod,halibut,spent,seconds,snag_s,first_air_s,mean_ice_s");
        for(int seed=1600;seed<1616;seed++)
        {
            var bank=new DayBank();
            for(int cycle=1;cycle<=3;cycle++)
            {
                var s=new Set(cycle,seed+cycle-1,stock:bank);
                s.Join(1);
                var water=new SoundSea();
                V centre=new V(0,0,9.25f)-Set.Guide;centre.Y=0;
                void Do(Act a,int index=0)=>Check(s.Send(1,s.Epoch,s.Revision,1,s.Crew[1].Seq+1,a,index),$"{a} {s.Stage}");
                void Wait(int ticks)
                {
                    while(ticks-->0)
                    {
                        water.Time=s.Tick*Set.Dt;
                        var rot=Quaternion.CreateFromYawPitchRoll(0,.014f*MathF.Cos(water.Time),.037f*MathF.Sin(1.15f*water.Time));
                        var p=centre+V.UnitY*(1.2f+water.Height(centre));
                        s.Step(new Frame(p-V.Transform(new V(0,0,9.25f),rot),rot,V.Zero,V.Zero,p),water,s.RequiredUnits);
                    }
                }
                Wait(1);
                for(int i=0;i<12;i++)foreach(var a in new[]{Act.Take,Act.Lift,Act.Seat,Act.Park})Do(a,i);
                Do(Act.ArmA);Do(Act.ReleaseA);Do(Act.Run);
                for(int z=0;z<4500&&s.Released<12;z++){centre.Z+=.04f;Wait(1);}
                Do(Act.ReleaseB);Wait(3000);
                int wet=bank.Day.Held,prior=bank.Day.Captures,delay=0;
                Do(Act.PickB);Do(Act.Thread);
                for(int n=0;n<12;n++)
                {
                    var p=s.Current.P;
                    centre=new V(p.X+3.53f,0,p.Z+4.03f);
                    Wait(2);Do(Act.Run);
                    for(int q=0;q<1800&&s.Stage==Stage.Haul;q++)
                    {
                        Wait(1);
                        if(s.Snagged){Wait(50);Do(Act.Ease);Wait(91);Do(Act.Brake);Wait(2);Do(Act.Test);Do(Act.Run);}
                    }
                    Check(s.Stage==Stage.Rail,"haul");
                    if(s.Current.Reserved){Do(Act.Support);if(s.Stage==Stage.Rail)Do(Act.Support);}
                    Wait(25);Do(Act.Unhook);
                    if(s.At(Cargo.Tray)!=null)
                    {
                        Do(Act.LiftTray);s.Crew[1].Pos=Set.Table;Do(Act.Lay);Wait(90);
                        delay+=s.Tick-s.At(Cargo.Table).Air;Do(Act.Ice);s.Crew[1].Pos=Set.Control;
                    }
                }
                Do(Act.Stow);
                int k=bank.Day.Captures-prior;
                int cod=s.Hooks.Count(h=>h.Cargo==Cargo.Iced&&h.Kind==Species.Cod);
                int air=s.Hooks.Where(h=>h.Cargo==Cargo.Iced).Select(h=>h.Air).DefaultIfEmpty(-1).Min();
                Check(s.Count(Cargo.Iced)==k&&s.Spent+s.Baited==12&&bank.Day.Held==0,"line stock");
                file.WriteLine($"{seed},{cycle},{wet},{k},{cod},{k-cod},{s.Spent},{s.Tick/50d},{s.SnagTicks/50d},{air/50d},{delay/50d/Math.Max(1,k):F3}");
                s.Finish();bank.Offset+=s.Tick;
            }
        }
    }
    static void Main(string[] args)
    {
        if(args.Length==3&&args[0]=="trial-copy")
        {
            PortCodec.CreateTrialCopy(args[1],args[2]);
            var trial=PortCodec.Load(args[2]);
            Console.WriteLine($"CFY5 trial copy created · Q{trial.Period} · {trial.Stage} · ${trial.Cash}");
            return;
        }
        if(args.Length==2&&args[0]=="service"){Test.Measure(args[1]);return;}
        if(args.Length==2&&args[0]=="prices"){Prices(args[1]);return;}
        if(args.Length==1){Directory.CreateDirectory(args[0]);Test.Measure(args[0]);Prices(args[0]);Lines(args[0]);Bell(args[0]);}
        else Tests();
    }
    static partial void Tests();
}
