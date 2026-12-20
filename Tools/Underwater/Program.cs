using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Underwater
{
    partial class Trial
    {
        static void Check(bool pass,string message){if(!pass)throw new Exception(message);}
        const int Hz=50;
        static void Main()
        {
            Checks();
            Run("set",10.25f,-.5f,.30f,4);
            Run("lead",4.85f,-.5f,.30f,4);
            Run("later-draw",10.25f,-.5f,.30f,8);
        }
        static void Run(string name,float startX,float offset,float sink,float wait)
        {
            var sea=new Population(27); var stock=sea.Groups[1];
            stock.Start(16,16); stock.Radius=3.25f; stock.Alarm=0;
            var sample=new FishSample[32]; int n=sea.Query(1,0,sample,out var view);
            var fish=new Swimmer[n]; var aim=new V[n];
            for(int i=0;i<n;i++)
            {
                V p=sample[i].Point-view.Center+new V(startX,-sample[i].Depth,offset);
                fish[i]=new Swimmer{Id=sample[i].Index,P=p,Level=p.Y,Velocity=new V(1.25f,0,0),Closest=17};
            }
            using var w=new BinaryWriter(File.Create(name+".bin"));
            using var csv=File.CreateText(name+".csv");
            csv.WriteLine("seconds,tag,x_m,y_m,z_m,local_drop_m,route");
            uint mask=0;
            int caught=-1;
            var prev=new Net(0,sink,wait);
            for(int tick=0;tick<=(Net.Shoot+wait+Net.Draw+1)*Hz;tick++)
            {
                var g=new Net(tick/(float)Hz,sink,wait);
                if(tick>0)
                {
                    sea.Advance(Harbor.Berth,0,0);
                    for(int i=0;i<n;i++)
                    {
                        var f=fish[i]; V cohort=f.P, heading=f.Velocity, repel=V.Zero;
                        int near=1;
                        foreach(var other in fish)
                        {
                            if(other==f || other.Route!=f.Route)continue;
                            V d=f.P-other.P;float len=d.Length();
                            if(len>3.5f)continue;
                            cohort+=other.P;heading+=other.Velocity;near++;
                            if(len<.93f)repel+=d/Max(len,.01f)*(.93f-len)*3;
                        }
                        aim[i]=f.Aim(prev,cohort/near,heading/near,repel);
                    }
                    for(int i=0;i<n;i++)fish[i].Step(prev,g,aim[i],1f/Hz);
                }
                if(tick==(int)((Net.Shoot+wait+Net.Draw)*Hz))
                {
                    Check(g.Foot==0,"premature lock");
                    foreach(var f in fish)if(f.Route==Route.Inside)mask|=1u<<f.Id;
                    uint reserved=sea.Reserve(41,1,sea.Tick,mask,12);
                    Check(reserved==mask,"unexpected missing fish");
                    caught=sea.Close(41,true);
                }
                foreach(var f in fish)
                {
                    var section=g.At(f.P);
                    Check(float.IsFinite(f.P.LengthSquared()),"numeric fault");
                    if(f.Route==Route.Inside && !section.Open && section.Below<=0)
                        Check(section.Clearance>.08f,"leak through panel");
                    if(tick%5==0 || (f.ExitTime>=0 && g.Time-f.ExitTime<.0199f))
                        csv.WriteLine($"{g.Time:F2},{f.Id+1},{f.P.X:F3},{f.P.Y:F3},{f.P.Z:F3},{(section.Open?0:section.Depth):F3},{f.Route}");
                }
                {
                    void Point(V p){w.Write(p.X);w.Write(p.Y);w.Write(p.Z);}
                    w.Write(g.Time);w.Write(g.Gap);w.Write(g.Top);w.Write(g.Foot);
                    for(int j=0;j<=256;j++)
                    {
                        var edges=g.Edge((Net.Tau-g.Gap)*j/256);
                        Point(edges.Item1);Point(edges.Item2);
                    }
                    foreach(var f in fish){Point(f.P);Point(f.Velocity);w.Write((float)f.Route);}
                }
                prev=g;
            }
            int gap=fish.Count(f=>f.Route==Route.Gap), under=fish.Count(f=>f.Route==Route.Under);
            int inside=BitOperations.PopCount(mask);
            Check(gap+under+inside==n && caught==inside,"conservation");
            Check(name!="lead" ? gap==4 && under==3 && fish[11].Route==Route.Under && fish[9].Route==Route.Gap :
                gap==0 && under==4 && fish[11].Route==Route.Inside && fish[11].Turn>0,"film regression");
            foreach(var f in fish)
                Console.WriteLine($"#{f.Id+1:00} {f.Route,6} exit {f.ExitTime,5:F2} reaction {f.Turn,5:F2}");
            Console.WriteLine($"{name} gap {gap} under {under} inside {inside} claimed {caught}");
            Check(sea.Close(41,true)==0 && stock.Stock+caught==n,"double booking");
        }
    }
}
