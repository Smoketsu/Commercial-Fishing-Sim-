using System;
using System.IO;
using System.Linq;
using Minnow.Longline;
using V=System.Numerics.Vector3;
static class Comparisons
{
    public static void Run()
    {
        using var file=new StreamWriter("longline-results.csv");
        file.WriteLine("seed,case,eligible,crosses,stripped,reserved,peak_N,haul_s,braked_s,release_s");
        foreach(var name in new[]{"aligned","fast","bunched","barren","early","late","broadside"})
        {
            double[] sum=new double[8];
            for(int seed=1600;seed<1616;seed++)
            {
                var t=new Trial(1,Drill.OpenWater,seed);var s=t.Gear;
                void Do(Act a,int i=0)
                {
                    if(!s.Send(1,1,s.Revision,1,s.Crew[1].Seq+1,a,i))throw new Exception($"{name} {seed} {a} {s.Stage} {s.Next} {s.Call} {s.Load} {s.Side}");
                }
                void Wait(int n){while(n-->0)t.Update();}
                if(name=="barren"){t.Centre.X=25;Wait(2);}
                for(int i=0;i<12;i++)foreach(var a in new[]{Act.Take,Act.Lift,Act.Seat,Act.Park})Do(a,i);
                Do(Act.ArmA);Do(Act.ReleaseA);Do(Act.Run);
                for(int z=0;z<4500&&s.Released<12;z++)
                {
                    float speed=s.Fouls>0?2:name=="fast"?3.8f:name=="bunched"?0:2;
                    t.Centre.Z+=speed*.02f;t.Update();
                    if(s.Crossed>0){Wait(50);Do(Act.Clear);Do(Act.Run);}
                }
                if(s.Released!=12)throw new Exception("payout");
                Do(Act.ReleaseB);Wait(50*(name=="early"?10:name=="late"?180:60));
                var result=new double[]{s.Hooks.Count(h=>h.Eligible),s.Fouls,s.Hooks.Count(h=>h.Stripped),s.Hooks.Count(h=>h.Reserved),0,0,0,0};
                Do(Act.PickB);Do(Act.Thread);int start=s.Tick;
                for(int n=0;n<12;n++)
                {
                    // Move the test carriage back a station. Preserve the same guide coordinate for each heading.
                    var p=s.Current.P;t.Course=name=="broadside"?90:0;
                    t.Centre=new V(p.X,0,p.Z)+(name=="broadside"?new V(4.03f,0,-3.53f):new V(3.53f,0,4.03f));
                    Wait(2);Do(Act.Run);
                    for(int q=0;q<1800&&s.Stage==Stage.Haul;q++)
                    {
                        t.Update();
                        if(s.Snagged)
                        {
                            Wait(name=="broadside"?180:50);
                            t.Course=0;t.Centre=new V(p.X+3.53f,0,p.Z+4.03f);
                            Do(Act.Ease);Wait(91);Do(Act.Brake);Wait(2);Do(Act.Test);Do(Act.Run);
                        }
                    }
                    if(s.Stage!=Stage.Rail)throw new Exception("stall");
                    if(s.Current.Reserved){Do(Act.Support);if(s.Stage==Stage.Rail)Do(Act.Support);}
                    Wait(25);Do(Act.Unhook);
                    if(s.At(Cargo.Tray)!=null){Do(Act.LiftTray);s.Crew[1].Pos=Set.Table;Do(Act.Lay);Wait(90);Do(Act.Ice);s.Crew[1].Pos=Set.Control;}
                }
                Do(Act.Stow);
                result[4]=Math.Round(s.Peak);result[5]=(s.Tick-start)/50d;result[6]=s.Stopped/50d;result[7]=s.SnagTicks/50d;
                s.Finish();
                if(((PracticeBank)s.Stock).Held!=0||s.Baited+s.Spent!=12||s.Returned!=12)throw new Exception("conservation");
                for(int i=0;i<sum.Length;i++)sum[i]+=result[i];
                file.WriteLine(seed+","+name+","+string.Join(",",result));
            }
            Console.WriteLine(name+" "+string.Join(" ",sum.Select(v=>(v/16).ToString("F2"))));
        }
    }
}
