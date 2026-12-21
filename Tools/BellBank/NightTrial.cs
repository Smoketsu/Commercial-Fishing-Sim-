using System;
using System.IO;
using Minnow;
using static System.MathF;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
static partial class OceanBench
{
    public static void BeamTrial()
    {
        var port=new BellPort();
        var depth=BellNight.BeamDepth(port);
        // Compare against direct two-sided ray casts, without the angular or height culling.
        float Trace(V ray)
        {
            V start=new V(154,28,365);
            float nearest=510;
            foreach(var vertices in port.Faces.Values)
            for(int k=0;k<vertices.Count;k+=3)
            {
                V a=vertices[k],e=vertices[k+1]-a,f=vertices[k+2]-a;
                V p=V.Cross(ray,f),v=start-a;
                float det=V.Dot(e,p);
                if(Abs(det)<1e-7f)continue;
                float u=V.Dot(v,p)/det;
                if(u<-.00001f||u>1.00001f)continue;
                V q=V.Cross(v,e);
                float b=V.Dot(ray,q)/det;
                if(b<-.00001f||b+u>1.00001f)continue;
                float r=V.Dot(f,q)/det;
                if(r>2)nearest=Min(r,nearest);
            }
            return nearest;
        }
        int compared=0;
        for(int a=0;a<360;a+=15)
        foreach(int row in new[]{4,12,20})
        {
            V ray=Soundings.Unit(a)+V.UnitY*((row-14)*.008f);
            float hit=Trace(ray);
            Require(Abs(depth[row*BellNight.Columns+a*4]-hit)<.05f,$"direct cast at {a} row {row} vs {hit}");
            compared++;
        }
        Console.WriteLine($"PASS {compared} direct ray checks within five centimetres of the table");
        var fog=BellNight.BeamScatter(depth);
        float Fog(float bearing,int slice)
        {
            float col=(bearing%360+360)%360*2;
            int n=BellNight.FogColumns,i=(int)col%n,offset=(slice*BellNight.Rows+12)*n;
            return (fog[offset+i]+(col-(int)col)*(fog[offset+(i+1)%n]-fog[offset+i]))/255f;
        }
        Require(Fog(270,56)==0 && Fog(180,4)==1 && Fog(90,14)==1,"ridge, near field, open water");
        Require(Fog(180,14)>.8f&&Fog(180,14)<.97f,"soft partial shadow");
        foreach(int hz in new[]{24,25,30,60,120})
        {
            float peak=0,minimum=1;
            for(int i=0;i<hz*2;i++)
            {
                float a=150+i*30f/hz;
                float light=Fog(a,14);
                minimum=Min(minimum,light);
                peak=Max(peak,Abs(light-Fog(a+30f/hz,14)));
            }
            Require(peak<.05f&&minimum>.8f,"kiln flash");
            Console.WriteLine($"PASS {hz} Hz kiln sweep at 112 m, min transmission {minimum:F3}, largest step {peak:F3}");
        }
        float At(int deg)=>depth[12*BellNight.Columns+4*deg];
        for(int i=0;i<360;i+=15)Console.Write($"{i}={At(i):F1} ");
        Console.WriteLine();
        int hits=0;
        foreach(float range in depth)
        {
            Require(range>2&&range<=BellNight.Reach,"finite light path");
            if(range<BellNight.Reach)hits++;
        }
        Require(At(90)==510&&At(180)>47&&At(180)<50&&At(270)>151&&At(270)<510,"sea, stack, ridge");
        Require(At(171)>100&&At(189)>100,"stack only shadows its footprint");
        Require(At(0)>75&&At(135)>100&&At(225)>100,"beam continues behind the old screen");
        Console.WriteLine($"PASS continuous rotation, {depth.Length} depth samples, {hits} hits, {depth.Length-hits} clear");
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
