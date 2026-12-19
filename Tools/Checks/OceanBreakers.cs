using System;
using System.IO;
using Minnow;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // Same helm trace and starting phase in both synthetic seas. The run-in
    // uses the same throttle, so achieved starting speeds differ slightly.
    static void Breakers(string folder)
    {
        foreach(float amplitude in new[]{.82f,1.60f})
        {
            bool heavy=amplitude>1;
            var m=new Model(0);
            m.Sea.Time=17;m.Sea.Course=.06f;m.Sea.Amplitude=amplitude;
            var fx=new SailingWater();
            var glass=fx.Glass;
            using var drops=new BinaryWriter(folder==null || !heavy?Stream.Null:File.Create(Path.Combine(folder,"windscreen.bin")));
            string name=heavy?"heavy":"rough";
            using var stream=folder==null?Stream.Null:File.Create(Path.Combine(folder,name+".bin"));
            using var b=new BinaryWriter(stream);
            using var sheet=new BinaryWriter(folder==null?Stream.Null:File.Create(Path.Combine(folder,name+"-sheet.bin")));
            using var q=folder==null?TextWriter.Null:new StreamWriter(Path.Combine(folder,name+".csv"));
            void Vec(V v){b.Write(v.X);b.Write(v.Y);b.Write(v.Z);}
            int crossings=0,sweeps=0;
            bool over=false;
            float rudder=0,gas=.72f,pitch=0,roll=0,clearance=-10;
            for(int i=-500;i<1000;i++)
            {
                float t=i*dt;
                gas=Math.Clamp(gas+(i>=700?-.54f*dt:0),.32f,.72f);
                rudder+=.12f*((i>=300 && i<530?-1:0)-rudder);
                m.Step(gas,rudder,.2f);
                var f=m.Pose;
                int before=glass.Cycles;
                fx.Step(f,m.Sea,m.Sea.Time,1,gas,1);
                if(i<0)continue;
                if(glass.Cycles>before)sweeps++;
                if(heavy && folder!=null)
                {
                    drops.Write(glass.Angle);drops.Write(glass.Offset.X);
                    drops.Write(glass.Offset.Y);drops.Write(glass.Offset.Z);
                    drops.Write(glass.Count);drops.Write(glass.Cycles);
                    drops.Write(glass.Wet);
                    if(glass.Wet)drops.Write(glass.Film);
                }
                var tip=f.World(new V(0,fx.LipHeight,fx.Lip));
                var shoulder=f.World(new V(1.4f,.91f,6.73f));
                float excess=m.Sea.Height(tip)-tip.Y;
                if(excess>0 && !over)crossings++;
                over=excess>0;
                clearance=Math.Max(clearance,excess);
                pitch=Math.Max(pitch,Math.Abs(m.pitch*deg));
                roll=Math.Max(roll,Math.Abs(m.roll*deg));
                if(folder==null)continue;
                q.WriteLine(FormattableString.Invariant($"{t},{f.Heading},{-m.pitch*deg},{m.roll*deg},{m.surge*knots},{gas},{rudder},{fx.Lap},{fx.Hiss},{fx.Slap},{fx.Wash},{fx.Drops},{f.Origin.Y},{m.prop},{excess},{m.Sea.Height(shoulder)-shoulder.Y},{fx.Overwash},{fx.Flecks},{fx.Shelter}"));
                sheet.Write(fx.Overwash>0?fx.Sheet.Length:0);
                if(fx.Overwash>0)foreach(var vertex in fx.Sheet)
                {
                    sheet.Write(vertex.Position.X);sheet.Write(vertex.Position.Y);
                    sheet.Write(vertex.Position.Z);sheet.Write(vertex.Opacity);
                }
                b.Write(m.Sea.Time);b.Write(m.Sea.Course);b.Write(m.Sea.Amplitude);
                Vec(f.Origin);Vec(f.Direction(V.UnitX));Vec(f.Direction(V.UnitY));Vec(f.Direction(V.UnitZ));
                b.Write(m.surge*knots);b.Write(gas);b.Write(fx.Wash);
                b.Write(fx.Count);b.Write(fx.Drops+fx.Flecks);
                for(int k=0;k<fx.Count;k++)
                {
                    var a=fx.Patches[k];a.Position.Y=m.Sea.Height(a.Position);
                    Vec(a.Position);Vec(a.Forward);b.Write(a.Width);b.Write(a.Length);
                    b.Write(a.Foam);b.Write(a.Lift);b.Write(a.Seed);
                }
                for(int k=0;k<fx.Drops+fx.Flecks;k++)
                {
                    var d=k<fx.Drops?fx.Spray[k]:fx.Spindrift[k-fx.Drops];
                    Vec(d.Position);b.Write(d.Size);b.Write(1-d.Age/d.Life);
                }
            }
            Require(heavy?sweeps>=2:sweeps==0,"Windshield response");
            Require(!glass.Sweeping && glass.X== -WetGlass.Travel,"Wiper park");
            Require(heavy?crossings>=2 && roll>11 && roll<23:crossings==0 && roll<9,"Storm response");
            Require(fx.Overwash==0 && fx.Flecks==0,"Breaker did not drain");
            Console.WriteLine($"PASS  {name} turn: {pitch:F2} pitch, {roll:F2} roll, {crossings} stem crossings, {sweeps} sweeps, peak water minus lip {clearance:F2} m");
        }
    }
}
