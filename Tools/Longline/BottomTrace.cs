using System;
using System.IO;
using System.Linq;
using Minnow.Longline;
using V=System.Numerics.Vector3;
public static class BottomTrace
{
    public static void Run()
    {
        var t=new BottomWatch();var s=t.Gear;
        using var log=new StreamWriter("bottom.csv");
        int[] stages=new int[6];float max=0;
        for(int n=0;n<6800;n++)
        {
            t.Step();
            for(int i=0;i<6;i++)
            {
                var h=s.Hooks[i];var b=h.Branch;var f=BottomWatch.See(h);
                if(h.Place==Place.Sea)
                {
                    float len=V.Distance(h.P,b.Eye);
                    if(!(len<=Gangion.Length+.0001f)||b.Eye.Y< -9)throw new Exception("branch constraint");
                    max=Math.Max(max,len);
                    if(h.Reserved&&h.Soak==BottomWatch.Decision(h.Id))Console.WriteLine($"Contact {h.Id} {s.Tick*.02:F2}s");
                    if(h.Soak==1)Console.WriteLine($"Settled {h.Id} {s.Tick*.02:F2}s");
                    if(h.Stripped&&h.Soak==BottomWatch.Decision(h.Id))Console.WriteLine($"Stolen {h.Id} {s.Tick*.02:F2}s");
                    if(h.Soak>0&&h.P.Y> -8.9f&&stages[i]==0){Console.WriteLine($"Lift {h.Id} {s.Tick*.02:F2}s");stages[i]++;}
                    if(h.Air==s.Tick)Console.WriteLine($"Air {h.Id} {s.Tick*.02:F2}s");
                }
                void Vec(V v)=>log.Write($"{v.X:F5},{v.Y+9:F5},{v.Z:F5},");
                log.Write($"{s.Tick},{h.Id},");Vec(h.P);Vec(b.Eye);Vec(f.Mouth);
                log.Write($"{f.Yaw:F5},{f.Pitch:F5},{f.Bank:F5},{f.Beat:F5},{f.Phase:F5},{f.Jaw:F5},{f.Length:F3},");
                log.Write($"{(f.Visible?1:0)},{(h.Bait?1:0)},{(h.Reserved?1:0)},{b.Strain:F4},{s.Load:F2},{s.Feed:F3},{s.Next},{(int)h.Place},");
                Vec(s.Hull.World(Set.Guide));log.WriteLine(string.Join(",",Enumerable.Range(0,14).Select(j=>f.Joint(j).ToString("F3"))));
            }
            if(s.Stage==Stage.Done)break;
        }
        Console.WriteLine($"Done {s.Stage} {s.Tick} {s.Spent} spent {s.Returned} returned {s.Count(Cargo.Iced)} iced {max} m");
    }
}
