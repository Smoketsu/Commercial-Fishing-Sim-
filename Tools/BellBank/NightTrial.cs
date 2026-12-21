using System;
using System.IO;
using Minnow;
using static System.MathF;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
static partial class OceanBench
{
    public static void ScreenTrial()
    {
        int open=0,checks=0;
        float prev=0;
        for(int i=0;i<3600;i++)
        {
            float a=i*.1f,g=BellNight.Transmission(a);
            Require(g>=0&&g<=1&&Abs(g-prev)<.011f,"smooth sector");
            if(a<=18||a>=109)Require(g==0,"dark over the quay");
            if(a>=33&&a<=94)Require(g==1,"clear offshore");
            prev=g;
            if(g==0)continue;
            open++;
            // Check the centreline and both edges of the 7-degree beam.
            // Start outside the rock footing. Only the plan view is tested.
            for(int edge=-1;edge<=1;edge++)
            {
                V axis=Soundings.Unit(a+3.5f*edge);
                for(int d=25;d<=510;d+=5)
                {
                    V point=Fishery.Flat(BellNight.Lens)+axis*d;
                    foreach(var polygon in Land)
                        Require(Gap(point,polygon)>0,"screen leaks over land");
                    checks++;
                }
            }
        }
        Require(open==909&&BellNight.Transmission(385.5f)==.5f&&BellNight.Transmission(-258.5f)==.5f,"wrapped edges");
        Console.WriteLine($"PASS Bell Point screen, 3600 angles, {open} transmitted, {checks} footprint samples clear of charted land");
    }
    public static void Night(string folder=null,bool late=false)
    {
        var r=BellNight.Home;var m=new Model(3);var trip=BellNight.Prepare();
        m.yaw=Soundings.Bearing(r[1]-r[0])/deg;m.position+=r[0]-Fishery.Flat(m.Pose.Origin);
        m.Sea.Course=1.93f;m.Sea.Amplitude=.53f;
        Require(trip.Left==20500&&trip.Loose==0&&!trip.Tied&&trip.Nav.Display.Route.Count==4,"loaded watch");
        Require(trip.Route(1,true,r[0])&&trip.Nav.Display.Route.Count==4&&trip.Nav.Display.Route.At(2)==r[3],"night retrace");
        Require(BellNight.Bearing(12)==BellNight.Bearing(0)&&BellNight.Bearing(3)==140,"optic");
        var read=new HelmReadout();
        var face=folder==null?null:new HelmFace(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
        using var data=folder==null?null:new BinaryWriter(File.Create(Path.Combine(folder,"voyage.bin")));
        using var panel=folder==null?null:new BinaryWriter(File.Create(Path.Combine(folder,"panel.bin")));
        using var log=folder==null?null:new StreamWriter(Path.Combine(folder,"buyer.csv"));
        log?.WriteLine("seconds,left,boxes,fish,lines,hold,done,sold,warning,east,north,speed,heading");
        void Vec(V v){data.Write(v.X);data.Write(v.Y);data.Write(v.Z);}
        if(folder!=null)
        {
            using var mesh=new BinaryWriter(File.Create(Path.Combine(folder,"teeth.bin")));
            void Write(V v){mesh.Write(v.X);mesh.Write(v.Y);mesh.Write(v.Z);}
            foreach(var v in BellPassage.Columns())Write(v);
            for(int i=0;i<BellPassage.Bursts;i++)Write(BellPassage.Break(i));
        }
        int leg=1,tied=-1,done=-1,warnings=0;
        float lever=0,steer=0,gap=999,reef=999,post=999;
        for(int k=0;k<22000;k++)
        {
            var f=m.Pose;var p=Fishery.Flat(f.Origin);float d=V.Distance(p,r[leg]);
            if(leg<r.Length-1&&d<6.6f){leg++;d=V.Distance(p,r[leg]);Console.WriteLine($"Change {k*dt:F1}s {EN(p)} to {Soundings.Bearing(r[leg]-p):F0}");}
            gap=Min(gap,Map.Clearance(p));
            reef=Min(reef,Inlet.Range(p,Reef)-ReefRadius);
            post=Min(post,Inlet.Range(p,P(233,312)));
            post=Min(post,Inlet.Range(p,P(233,288)));
            float err=Danger.Delta(Soundings.Bearing(r[leg]-p),f.Heading);
            float speed=Min(4.6f,d*.19f+.35f);
            if(Abs(err)>18)speed=Min(speed,2.2f);
            if(leg==3)speed=Min(speed,2.35f+Max(0,d-40)*.06f);
            if(leg==4)speed=Min(1.9f,d*.071f+.27f);
            float goal=Math.Clamp((-Hydro.Drag(speed)+1.45f*(speed-m.surge))*6400/13900,-.55f,1);
            lever+=Math.Clamp(goal-lever,-.54f*dt,.54f*dt);
            steer+=Math.Clamp(Math.Clamp(err*.058f-f.Angular.Y*1.8f,-1,1)-steer,-.05f,.05f);
            if(tied<0&&leg==4&&d<3.2f&&Harbor.Safe(f))
            {
                Require(trip.Tie(f),"lines");tied=k;
                Console.WriteLine($"Tied at {k*dt:F2}s {EN(p)}, {Harbor.Speed(f):F2} kn, {trip.Left/50f:F2}s to close");
            }
            if(tied>=0){lever=0;steer=0;}
            trip.Boat.Throttle=lever;
            warnings|=1<<trip.Warning;
            trip.Step(f,0,!late&&tied>=0&&k-tied>=100);
            if(trip.Done&&done<0)done=k;
            read.Sample(f,lever,steer,default,default,0,1,dt);
            if(data!=null&&k%2==0)
            {
                log.WriteLine(FormattableString.Invariant($"{k*dt:F2},{trip.Left},{trip.Boxes},{trip.Fish},{(tied>=0?1:0)},{trip.HoldTicks},{(trip.Done?1:0)},{trip.Sold},{trip.Warning},{EN(p).X:F2},{EN(p).Z:F2},{read.Knots:F2},{f.Heading:F1}"));
                data.Write(m.Sea.Time);data.Write(m.Sea.Course);data.Write(m.Sea.Amplitude);
                Vec(f.Origin-P(0,0));Vec(f.Direction(V.UnitX));Vec(f.Direction(V.UnitY));Vec(f.Direction(V.UnitZ));
                data.Write(read.Knots);data.Write(lever);data.Write(steer);data.Write(Map.Depth(p));data.Write(read.Heading);
                for(int i=0;i<16;i++)data.Write(0f);
                for(int i=0;i<2;i++){Vec(BellAir.Boat(i,k*dt,out V course));Vec(course);}
                if(k%10==0){face.Paint(read);panel.Write(face.Pixels);}
            }
            if(done>=0&&k-done>=250)break;
            m.Sea.Amplitude=.12f+.41f*BellPassage.Exposure(p);
            if(tied<0)m.Step(lever,steer,.2f);
            else
            {
                m.Step(0,0,.2f);
                m.position+=p-Fishery.Flat(m.Pose.Origin);
                m.velocity=V.UnitY*m.velocity.Y;
            }
        }
        Console.WriteLine($"Result {done*dt:F2} s. Late {trip.Preview.Late}, {trip.Sold} cash, credit {trip.Credit}, chart {gap:F2} reef {reef:F2} posts {post:F2}");
        Require(trip.Credit==(late?0:900)&&trip.Boxes==6,"night credit");
        Require(tied>=0&&done>=0&&warnings==7&&gap>6.3f&&post>6.3f&&reef>25&&trip.Preview.Late==late&&trip.Fish==24&&trip.Sold==(late?450:900),"night run");
        Console.WriteLine("PASS return watch, load, sweep, retrace, both warnings and settlement");
    }
}
