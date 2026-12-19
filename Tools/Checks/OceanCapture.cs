using System;
using System.IO;
using System.Numerics;
using V=System.Numerics.Vector3;
using Minnow;

// Optional binary input for offline rendering. Same C# forces, world stations
// and droplets as the portable comparison. No Unity samples in these tracks.
static partial class OceanBench
{
    static void Capture(string folder)
    {
        foreach(bool stock in new[]{true,false})
        foreach(int shot in new[]{0,1})
        {
            var m=new Model(shot==0?0:-1);
            m.Sea.Course=shot==0?.32f:MathF.PI/2;
            m.Sea.Amplitude=shot==0?(stock?.047f:.17f):(stock?.29f:.4f);
            var fx=new SailingWater();
            using var b=new BinaryWriter(File.Create(Path.Combine(folder,(stock?"stock":"launch")+shot+".bin")));
            void Vec(V v){b.Write(v.X);b.Write(v.Y);b.Write(v.Z);}
            for(int i=-500;i<(shot==0?1000:300);i++)
            {
                float t=i*.02f;
                float gas=shot==1 || t>=12 ? 0:Math.Clamp((t-2.6f)*.54f,0,.85f);
                m.Step(gas,t>=7 && t<11.8f?-.78f:0,stock?0:.2f);
                var f=m.Pose;
                if(!stock)fx.Step(f,m.Sea,m.Sea.Time,1,gas,0);
                if(i<0||i%2!=0)continue;
                b.Write(m.Sea.Time);b.Write(m.Sea.Course);b.Write(m.Sea.Amplitude);
                Vec(f.Origin);Vec(f.Direction(V.UnitX));Vec(f.Direction(V.UnitY));Vec(f.Direction(V.UnitZ));
                b.Write(m.surge*knots);b.Write(gas);b.Write(fx.Wash);
                b.Write(fx.Count);b.Write(fx.Drops);
                for(int k=0;k<fx.Count;k++)
                {
                    var a=fx.Patches[k];a.Position.Y=m.Sea.Height(a.Position);
                    Vec(a.Position);Vec(a.Forward);b.Write(a.Width);b.Write(a.Length);b.Write(a.Foam);b.Write(a.Lift);b.Write(a.Seed);
                }
                for(int k=0;k<fx.Drops;k++)
                {
                    var d=fx.Spray[k];Vec(d.Position);b.Write(d.Size);b.Write(1-d.Age/d.Life);
                }
            }
        }
    }
}
