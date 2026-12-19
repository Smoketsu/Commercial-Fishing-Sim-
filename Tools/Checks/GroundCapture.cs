using System;
using System.IO;
using System.Numerics;
using System.Diagnostics;
using System.Runtime.InteropServices;
using Minnow;
using static Minnow.Soundings;
using V=System.Numerics.Vector3;

static class GroundCapture
{
    public static void Render(string output)
    {
        var chart=new Plotter(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
        var mate=new Navigator();
        var sea=new Population(83);
        var s=sea.Groups[1];
        Console.WriteLine($"Seed 83 {s.Center} {s.Velocity}. Plot {Marshal.SizeOf<PlotState>()} B");
        using var frames=File.Create(output);
        var cpu=new Stopwatch();var art=new Stopwatch();
        V start=s.Center-Unit(6)*52;
        var pier=new Plotter(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes")){Compare=true};
        pier.Draw(GroundBench.Hull(Harbor.Berth,0),new PlotState{Cone=64,Reach=120},1260,false,0,0,"PIER PREVIEW   /   ESC CLOSE");
        for(int n=0;n<18;n++)frames.Write(pier.Pixels);
        int count=0;
        for(int tick=1;tick<=1800;tick++)
        {
            float time=tick*.02f;
            var boat=start+Unit(6)*Math.Min(44,1.7f*time);
            if(tick==1)for(float i=0;i<1;i+=.05f)chart.Trace(V.Lerp(Harbor.Berth,start,i));
            chart.Trace(boat);
            var hull=GroundBench.Hull(boat,time<23?6:6+Math.Min(90,(time-23)*25),time>26?0:1.7f);
            cpu.Start();
            sea.Advance(boat,time>20 && time<24?1:.12f,Harbor.Speed(hull));
            mate.Scan(sea,hull,1,0,0,0);
            cpu.Stop();
            var p=mate.Display;
            if(tick==240)mate.Edit(Plot.Mark,0,default,p.Revision,p.Lease,p.Focus.Number,hull);
            if(tick==700)mate.Edit(Plot.Lead,0,default,p.Revision,p.Lease,p.Focus.Number,hull);
            if(tick==1500)mate.Edit(Plot.Home,0,default,p.Revision,p.Lease,0,hull);
            if(tick%100==0)Console.WriteLine($"{time:F0} s  {p.Focus.Number} live {p.Focus.Progress} pass {p.Focus.Passes} lead {p.Route.Count} free {s.Feeding} {s.Center}");
            if(tick%10!=0)continue;
            if(tick==400){chart.Zoom=4.2f;chart.Center=boat+Unit(6)*19;}
            if(tick==1400){chart.Zoom=1.84f;chart.Center=At(5,-29);}
            art.Start();
            chart.Draw(hull,p,1260-18-tick/50,false,0,0);
            if(time>=19 && time<=30)chart.Inspect(sea,p,1);
            art.Stop();
            frames.Write(chart.Pixels);count++;
        }
        Console.WriteLine($"Mean simulation + scan {cpu.Elapsed.TotalMilliseconds/1.8:F1} us. Display {art.Elapsed.TotalMilliseconds/count:F2} ms");
        // Controlled deep fixture, same scanner, max Deep Scan. No surface members.
        sea=new Population(83);mate=new Navigator();
        var deep=sea.Groups[4];deep.Center=At(216,-98);
        var f=GroundBench.Hull(At(216,-135),0);
        chart=new Plotter(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes")){Center=At(198,-105),Zoom=1.5f};
        for(int i=0;i<640;i++)
        {
            sea.Advance(f.Origin,0,0);mate.Scan(sea,f,1,0,4,0);
            if(i>=440 && i%10==0)
            {
                chart.Draw(f,mate.Display,965-i/50,false,0,0);
                frames.Write(chart.Pixels);
            }
        }
        Console.WriteLine($"Deep {mate.Display.Focus.Layer*.1f} - {mate.Display.Focus.Lower*.1f}");
    }
}
