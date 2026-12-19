using System;
using System.IO;
using Minnow;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // Same helm trace and starting phase in both synthetic seas. The run-in
    // uses the same throttle, so achieved starting speeds differ slightly.
    static void Routes(string folder)
    {
        foreach(string route in new[]{"avoid","enter"})
        {
            var path=folder==null ? null:Directory.CreateDirectory(Path.Combine(folder,route)).FullName;
            Breakers(path,route);
        }
    }
    static void Breakers(string folder,string route=null)
    {
        foreach(float amplitude in new[]{.82f,1.60f})
        {
            bool heavy=amplitude>1;
            if(route!=null && !heavy)continue;
            var m=new Model(0);
            m.Sea.Time=17;m.Sea.Course=.06f;m.Sea.Amplitude=amplitude;
            var watch=new Watch();
            var commands=new Command[6];
            if(route!=null)
            {
                watch.StartTrip(StormFront.PracticeSeed);
                watch.Risk.Until=StormFront.PracticeTicks+1;
                m.yaw=MathF.PI/2;
                m.position+=new V(-53,0,33);
                m.velocity.X=5.3f;
                m.Sea.Course=m.yaw+.06f;
            }
            int hits=0,impact=-1,rainTicks=0,coreTicks=0;
            float peak=0,nearest=10;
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
            for(int i=-500;i<(route==null?1000:3450);i++)
            {
                float t=i*dt;
                var prev=m.Pose;
                if(route!=null)
                {
                    if(i>=0)watch.Tick(commands,prev,prev,m.Sea);
                    var cell=watch.Risk.Plan(watch.Fishing.TripSeed);
                    if(watch.Risk.HitNow){hits++;impact=i;m.Strike();}
                    float strength=cell.Swell(prev.Origin);
                    float radius=cell.Radius(prev.Origin);
                    nearest=Math.Min(nearest,radius);
                    if(i>=0 && radius<1)rainTicks++;
                    if(i>=0 && radius<=StormFront.Core)coreTicks++;
                    peak=Math.Max(peak,strength);
                    m.Sea.Amplitude=.14f+1.46f*strength;
                    // Turn to 025 degrees after the common run-in.
                    float wheel=route=="avoid" && i>=300 ?
                        Math.Clamp((25-prev.Heading)*.09f-prev.Angular.Y*3,-1,1):0;
                    rudder+=.12f*(wheel-rudder);
                }
                else
                {
                    gas=Math.Clamp(gas+(i>=700?-.54f*dt:0),.32f,.72f);
                    rudder+=.12f*((i>=300 && i<530?-1:0)-rudder);
                }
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
                var front=watch.Risk.Plan(watch.Fishing.TripSeed);
                q.Write(FormattableString.Invariant($"{t},{f.Heading},{-m.pitch*deg},{m.roll*deg},{m.surge*knots},{gas},{rudder},{fx.Lap},{fx.Hiss},{fx.Slap},{fx.Wash},{fx.Drops},{f.Origin.Y},{m.prop},{excess},{m.Sea.Height(shoulder)-shoulder.Y},{fx.Overwash},{fx.Flecks},{fx.Shelter}"));
                if(route!=null)q.Write(FormattableString.Invariant($",{prev.Origin.X},{prev.Origin.Z},{front.Center.X},{front.Center.Z},{front.X},{front.Z},{front.Swell(prev.Origin)},{front.Rain(prev.Origin)},{front.Radius(prev.Origin)},{watch.Risk.Water.Holes},{(watch.Risk.Alert?1:0)},{glass.Cycles}"));
                q.WriteLine();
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
            if(route!=null)
            {
                Require(route=="avoid" ? coreTicks==0 : coreTicks>=1000 && rainTicks>=2000,
                    "Front crossing duration");
                Console.WriteLine($"PASS  {route}: {rainTicks*dt:F2} s rain, {coreTicks*dt:F2} s core, {hits} hits, tick {impact}, nearest {nearest:F3}, peak {peak:F2}, {pitch:F2} pitch, {roll:F2} roll, {crossings} crossings, {sweeps} sweeps, holes {watch.Risk.Water.Holes}");
                Require(route=="avoid" ? hits==0 && watch.Risk.Water.Total==0 && nearest>StormFront.Core:
                    hits==1 && (watch.Risk.Water.Holes==1 || watch.Risk.Water.Holes==2) && peak>.95f,"Moving storm route");
                continue;
            }
            Require(heavy?sweeps>=2:sweeps==0,"Windshield response");
            Require(!glass.Sweeping && glass.X== -WetGlass.Travel,"Wiper park");
            Require(heavy?crossings>=2 && roll>11 && roll<23:crossings==0 && roll<9,"Storm response");
            Require(fx.Overwash==0 && fx.Flecks==0,"Breaker did not drain");
            Console.WriteLine($"PASS  {name} turn: {pitch:F2} pitch, {roll:F2} roll, {crossings} stem crossings, {sweeps} sweeps, peak water minus lip {clearance:F2} m");
        }
    }
}
