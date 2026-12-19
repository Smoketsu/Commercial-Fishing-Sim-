using System;
using System.Linq;
using System.Diagnostics;
using System.Numerics;
using Minnow;
using Minnow.Editor;

static class AirChecks
{
    public static void Run(InletArt art)
    {
        var field=InletAir.Density();
        if(field.Length!=512*512 || field.Min()>50 || field.Max()<195 ||
           !field.SequenceEqual(InletAir.Density()))throw new Exception("Density repeatability or range");
        var anchor=new Vector3(-98,0,71);
        float energy=0,stormEnergy=0;
        for(int i=0;i<2400;i++)
        {
            float t=i/24f;
            var morning=new InletAir(t,25,1,0,0,0);
            var noon=new InletAir(t,630,1,0,0,0);
            var evening=new InletAir(t,1235,1,0,0,0);
            var storm=new InletAir(t,25,1,2,0,1);
            if(morning.Mist!=evening.Mist || noon.Mist>=morning.Mist ||
               storm.Mist!=0 || storm.Clouds!=0 || storm.Strength<=morning.Strength)
                throw new Exception("Air response");
            int m=i%8;
            var a=morning.Lean(anchor,1,9,m);
            var b=new InletAir(t,25,1,0,0,0).Lean(anchor,1,9,m);
            var c=storm.Lean(anchor,1,9,m);
            if(a!=b || !float.IsFinite(c.Length()) || c.Length()>.116f ||
               storm.Ripple(m).Length()>.039f || InletAir.Weights(Vector3.Zero)!=Vector3.Zero)
                throw new Exception("Wind envelope or root");
            energy+=a.LengthSquared();stormEnergy+=c.LengthSquared();
            var west=new InletAir(t,25,-1,0,0,0);
            if(west.Lean(Vector3.Zero,1,9,m).X!=-morning.Lean(Vector3.Zero,1,9,m).X)
                throw new Exception("Wind reversal");
        }
        if(energy<.01f || stormEnergy<energy*3)throw new Exception("Wind energy");
        float last=2;
        for(int i=0;i<=100;i++)
        {
            var air=new InletAir(1,15,-1,1,0,i*.01f);
            if(air.Mist<0 || air.Mist+air.Clouds>last+.00001f)throw new Exception("Front fade");
            last=air.Mist+air.Clouds;
        }

        // Upper bound on CPU motion math. Include all roots before culling and
        // every near vertex. Does not include Unity mesh uploads or GPU passes.
        var ticks=new long[1200];long alloc=0;
        var weights=new Vector3[5792];
        for(int i=0;i<weights.Length;i++)
            weights[i]=InletAir.Weights(new Vector3((i%19)*.02f,(i%37)/37f,.04f));
        float total=0;
        for(int j=-300;j<ticks.Length;j++)
        {
            long before=GC.GetAllocatedBytesForCurrentThread(),start=Stopwatch.GetTimestamp();
            var air=new InletAir(360+j/60f,400,-1,2,0,0);
            foreach(var tree in art.Forest)
                total+=air.Lean(tree.root,tree.yaw,tree.height,tree.model).X;
            for(int k=0;k<8;k++)
            {
                var v=air.Ripple(k);
                for(int i=k;i<weights.Length;i+=8)total+=Vector3.Dot(v,weights[i]);
            }
            if(j<0)continue;
            ticks[j]=Stopwatch.GetTimestamp()-start;
            alloc+=GC.GetAllocatedBytesForCurrentThread()-before;
        }
        if(!float.IsFinite(total) || alloc!=0)throw new Exception("Air calculation allocation or overflow");
        Array.Sort(ticks);
        Console.WriteLine($"Air | 2400 samples, 101 front levels | all roots + {weights.Length} weights | median {ticks[600]*1e6/Stopwatch.Frequency:F1} us, p95 {ticks[1140]*1e6/Stopwatch.Frequency:F1} us | {alloc} B");
    }
}
