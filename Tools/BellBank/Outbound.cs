using System;
using System.IO;
using Minnow;
using static System.MathF;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // Camera rehearsal only. The helm of the practice scene stays under player control.
    public static void Outbound(string folder=null,bool fog=false)
    {
        var columns=BellPassage.Columns();
        foreach(var v in columns)Require(Fishery.Flat(v).Length()<ReefRadius-8,"rocks inside exclusion");
        Require(columns.Length%3==0&&columns.Length<65536,"basalt index budget");
        for(int i=0;i<columns.Length;i+=3)
            Require(V.Cross(columns[i+1]-columns[i],columns[i+2]-columns[i]).LengthSquared()>.00001f,"basalt triangle");
        V[] gulls=new V[BellPassage.Gulls*BellPassage.WingVertices];
        int bursts=0;
        for(int tick=0;tick<=500;tick++)
        {
            float seconds=tick*.02f;
            for(int i=0;i<BellPassage.Gulls;i++)BellPassage.Gull(i,seconds,gulls,i*BellPassage.WingVertices);
            foreach(var v in gulls)Require(v.Y>.2f&&v.Y<10&&Fishery.Flat(v).Length()<12.35f,"gull envelope");
            for(int i=0;i<BellPassage.Bursts;i++)
            {
                V source=BellPassage.Break(i);
                for(int j=0;j<BellPassage.Spray;j++)
                {
                    V drop=BellPassage.Drop(i,j,seconds,out float size);
                    if(size==0)continue;
                    bursts++;
                    Require(size>0&&size<=1&&drop.Y>.2f&&drop.Y<4.4f&&Fishery.Flat(source+drop).Length()+size<ReefRadius,"spray");
                }
            }
        }
        Require(bursts>1000,"no active spray");
        Console.WriteLine($"PASS {columns.Length/3} basalt triangles, {bursts} live spray samples within exclusion, nine feeding gulls x 501 poses");
        if(folder!=null)
        {
            using var output=new BinaryWriter(File.Create(Path.Combine(folder,"teeth.bin")));
            foreach(var v in columns){output.Write(v.X);output.Write(v.Y);output.Write(v.Z);}
            for(int i=0;i<BellPassage.Bursts;i++)
            {
                var p=BellPassage.Break(i);output.Write(p.X);output.Write(p.Y);output.Write(p.Z);
            }
        }
        var r=BellWater.Routes[1];
        var sim=new Model(0);
        sim.Sea.Course=1.93f;
        sim.Sea.Amplitude=.12f;
        sim.yaw=Soundings.Bearing(r[1]-r[0])/deg;
        sim.position+=r[0]-Fishery.Flat(sim.Pose.Origin);
        var trip=new BellTrip(83);
        trip.Route(1,false,r[0]);
        using var stream=folder==null?null:new BinaryWriter(File.Create(Path.Combine(folder,"voyage.bin")));
        using var panel=folder==null?null:new BinaryWriter(File.Create(Path.Combine(folder,"panel.bin")));
        var face=folder==null?null:new HelmFace(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
        var read=new HelmReadout();
        var plot=fog&&folder!=null?Plotter.Bank(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes")):null;
        if(plot!=null)Directory.CreateDirectory(Path.Combine(folder,"mate"));
        void Vec(V p){stream.Write(p.X);stream.Write(p.Y);stream.Write(p.Z);}
        float lever=0,rudder=0,gap=1000,teeth=1000,pair=1000,maxRoll=0;
        int leg=1,k=0,feeding=0;
        float contact=1000;
        int turn=0;float aim=0;int fixes=0;bool marked=false;
        using var log=!fog||folder==null?null:new StreamWriter(Path.Combine(folder,"fog.csv"));
        log?.WriteLine("seconds,east,north,heading,knots,bed,bank,range,low,pair,reef,layer,lower,passes,progress,conflict,azimuth,distance");
        for(;k<28000;k++)
        {
            var f=sim.Pose;var p=Fishery.Flat(f.Origin);float d=V.Distance(p,r[leg]);
            if(leg<r.Length-1&&d<6.6f){leg++;d=V.Distance(p,r[leg]);}
            gap=Min(gap,Map.Clearance(p));
            teeth=Min(teeth,V.Distance(p,Reef)-ReefRadius);
            pair=Min(pair,V.Distance(p,Pair)-BuoyRadius);
            maxRoll=Max(maxRoll,Abs(sim.roll*deg));
            float err=Danger.Delta(Soundings.Bearing(r[leg]-p),f.Heading);
            float speed=Min(4.6f,d*.19f+.35f);
            if(Abs(err)>18)speed=Min(speed,2.2f);
            if(leg==3)speed=Min(speed,1.23f+Max(0,d-112)*.09f);
            if(fog)
            {
                if(EN(p).X>=712&&EN(p).X<=995)speed=Min(speed,2.5f);
                if(leg==3)
                {
                    var bird=trip.Sea.Groups[2];
                    float range=Inlet.Range(p,bird.Center);
                    if(turn==0&&range<73&&bird.Feeding>0&&Map.Leg(p,bird.Center))
                    {
                        turn=k;
                        aim=Round(Soundings.Bearing(bird.Center-p)/5)*5;
                        Console.WriteLine($"look at {k*dt:F1}s range {range:F1} bearing {aim} hdg {f.Heading:F1}");
                    }
                    if(turn!=0){err=Danger.Delta(aim,f.Heading);speed=1.65f;}
                }
            }
            if(k<65)speed=0;
            float goal=Math.Clamp((-Hydro.Drag(speed)+1.45f*(speed-sim.surge))*6400/13900,-.55f,1);
            lever+=Math.Clamp(goal-lever,-.54f*dt,.54f*dt);
            rudder+=Math.Clamp(Math.Clamp(err*.058f-f.Angular.Y*1.8f,-1,1)-rudder,-.05f,.05f);
            trip.Boat.Throttle=lever;trip.Step(f,2);
            read.Sample(f,lever,rudder,default,default,0,1,dt);
            if(!fog&&k>=360*50&&k<369*50)
            {
                var school=trip.Sea.Groups[2];
                float range=Inlet.Range(p,school.Center);
                Require(school.Feeding>0&&Map.Leg(p,school.Center)&&range<33&&Harbor.Speed(f)<3,"feeding approach");
                Require(V.Dot(school.Center-p,f.Direction(V.UnitX))<0,"school to port");
                contact=Min(contact,range);feeding++;
            }
            if(fog)
            {
                var state=trip.Nav.Display;
                var e=state.Focus;
                if(e.Passes>fixes){fixes=e.Passes;Console.WriteLine($"fix {fixes} {k*dt:F2} range {Inlet.Range(p,e.Return):F1} layer {e.Layer}-{e.Lower}");}
                if(!marked&&e.Passes>=2&&e.Live&&e.Conflict==0)
                    marked=trip.PlotAt(Plot.Mark,f);
                if(plot!=null)
                {
                    plot.Trace(p);
                    if(k%10==0&&(k>=50*139&&k<50*153||k>=50*386&&k<50*410))
                    {
                        if(k>=50*386){plot.Center=P(1575,962);plot.Zoom=3.2f;}
                        else{plot.Center=P(818,720);plot.Zoom=.97f;}
                        plot.Draw(f,trip.Nav.Display,(trip.Left+49)/50,false,0,0);
                        File.WriteAllBytes(Path.Combine(folder,"mate",$"{k/10}.rgba"),plot.Pixels);
                    }
                }
                float b=BellFog.Density(p);
                if(log!=null&&k%2==0)
                {
                    float azimuth=e.Live?Danger.Delta(Soundings.Bearing(e.Return-p),f.Heading):float.NaN;
                    float distance=e.Live?Inlet.Range(p,e.Return):float.NaN;
                    log.WriteLine(FormattableString.Invariant($"{k*dt:F2},{EN(p).X:F2},{EN(p).Z:F2},{f.Heading:F2},{read.Knots:F2},{Map.Depth(p):F2},{b:F4},{BellFog.Range(b):F1},{Inlet.Range(p,Low):F2},{Inlet.Range(p,Pair):F2},{Inlet.Range(p,Reef)-ReefRadius:F2},{e.Layer},{e.Lower},{e.Passes},{e.Progress},{e.Conflict},{azimuth:F1},{distance:F1}"));
                }
                if(turn>0&&k-turn>=50*46)break;
            }
            if(stream!=null&&k%2==0)
            {
                stream.Write(sim.Sea.Time);stream.Write(sim.Sea.Course);stream.Write(sim.Sea.Amplitude);
                Vec(f.Origin-P(0,0));Vec(f.Direction(V.UnitX));Vec(f.Direction(V.UnitY));Vec(f.Direction(V.UnitZ));
                stream.Write(read.Knots);stream.Write(lever);stream.Write(rudder);stream.Write(Map.Depth(p));stream.Write(read.Heading);
                for(int i=1;i<=4;i++)
                {
                    var s=trip.Sea.Groups[i];Vec(EN(s.Center));stream.Write((float)s.Feeding);
                }
                for(int i=0;i<2;i++){Vec(BellAir.Boat(i,k*dt,out V course));Vec(course);}
                if(k%10==0){face.Paint(read);panel.Write(face.Pixels);}
            }
            if(!fog&&leg==3&&d<5&&Harbor.Speed(f)<2)break;
            sim.Sea.Amplitude=.12f+.41f*BellPassage.Exposure(p);
            sim.Step(lever,rudder,.2f);
        }
        if(fog)Require(turn>0&&fixes==2&&marked,"two sounder fixes and a shared mark");
        if(!fog)Require(feeding==450,"missing final approach");
        if(!fog)Console.WriteLine($"PASS {feeding} ticks of feeding activity to port below 3 kn, closest in shot {contact:F2} m");
        Require(k<28000&&gap>6.3f&&teeth>25&&pair>25&&!trip.Done,"passage");
        Console.WriteLine($"PASS simulated outward {k*dt:F2}s, min chart gap {gap:F2} m, clear of reef exclusion by {teeth:F2} m and Pair by {pair:F2} m, max roll {maxRoll:F2} deg");
    }
}
