using System;
using System.IO;
using Minnow;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // Measure the nearest drawn edge independently of the emitter. Never
    // count a line across a gap or across opposite sides of the vessel.
    static bool OnLip(SailingWater water,V p)
    {
        const int cols=SailingWater.PeelWidth;
        for(int side=0;side<2;side++)
        for(int row=0;row<SailingWater.PeelRows-1;row++)
        {
            int rib=side*SailingWater.Ribs+row;
            if(!water.ValidRib[rib] || !water.ValidRib[rib+1])continue;
            for(int col=1;col<cols-1;col++)
            {
                int n=(side*SailingWater.PeelRows+row)*cols+col;
                var a=water.Peel[n];
                var b=water.Peel[n+cols];
                if(a.Foam<=0 && b.Foam<=0)continue;
                V edge=b.Position-a.Position;
                float sq=edge.LengthSquared();
                if(sq<1e-10f)continue;
                float t=Math.Clamp(V.Dot(p-a.Position,edge)/sq,0,1);
                if(V.DistanceSquared(p,V.Lerp(a.Position,b.Position,t))<1e-8f)return true;
            }
        }
        return false;
    }
    sealed class SprayWater : ISea
    {
        public bool Hole;
        public float Height(V p)=>Hole && p.X>2.55f?float.NaN:0;
    }
    static void CheckSprayRates()
    {
        // Cover the capture cadence and faster live display updates.
        foreach(int hz in new[]{25,50,120})
        {
            var water=new SailingWater();
            var sea=new SprayWater();
            int left=0,right=0;
            for(int i=0;i<hz*3;i++)
            {
                float t=i/(float)hz;
                V o=new V(0,.8f,6*t);
                var pose=new Frame(o,System.Numerics.Quaternion.Identity,V.UnitZ*6,V.Zero,o-V.UnitY*.85f);
                sea.Hole=i>=2*hz;
                water.Step(pose,sea,t,1,.7f,0);
                for(int k=0;k<water.Drops;k++)
                {
                    var d=water.Spray[k];
                    if(d.Age!=0)continue;
                    Require(OnLip(water,d.Position),"Spray lost the crest at "+hz+" Hz");
                    if(d.Position.X<0)left++;else right++;
                }
            }
            Require(left>0 && right>0 && left>right,"Missing asymmetric spray coverage");
            Console.WriteLine($"PASS  {hz} Hz bow spray, {left+right} launches on valid edges with a starboard projection gap in the final second");
        }
    }
    // Repeatable model inputs for both revisions. The optional fixture holds
    // poses and controls only. Each Unity build creates its own effects.
    static void CheckFoamLight()
    {
        float Linear(float v)=>MathF.Pow((v+.055f)/1.055f,2.4f);
        float Luma(V c)=>V.Dot(c,new V(.2126f,.7152f,.0722f));
        float elevation=MathF.Sin(37*MathF.PI/180);
        V Front(float f)
        {
            var sun=V.Lerp(new V(1,.92f,.78f),new V(.73f,.82f,1),f);
            return SailingWater.FoamRadiance(72000-60500*f,elevation,
                new V(Linear(sun.X),Linear(sun.Y),Linear(sun.Z)),10-1.8f*f);
        }
        V day=Front(0),storm=Front(1);
        float start=Luma(day),previous=start;
        for(int k=1;k<=100;k++)
        {
            float now=Luma(Front(k*.01f));
            Require(now<previous && previous-now<start*.02f,"Foam jumps during front passage");
            previous=now;
        }
        float ratio=Luma(storm)/start;
        Require(ratio>.1f && ratio<.25f && storm.Z>storm.X && day.X>day.Z,"Foam weather response");
        var sky=SailingWater.FoamRadiance(0,1,V.One,10);
        Require(sky.X>0 && sky==SailingWater.FoamRadiance(72000,-.1f,V.One,10),"Sun below horizon");
        Require(Luma(SailingWater.FoamRadiance(72000,.1f,V.One,10))<start,"Low sun");
        Require(MathF.Abs(Luma(SailingWater.FoamRadiance(0,1,V.One,9))/Luma(sky)-.5f)<.0001f,"Sky EV");
        Console.WriteLine($"PASS  Foam light at 37 degrees, clear {start:F0}, storm {Luma(storm):F0} ({ratio:P1}), 100 continuous steps");
    }

    static void ContactCourse()
    {
        CheckFoamLight();
        CheckSprayRates();
        string path=Environment.GetEnvironmentVariable("MINNOW_CONTACT");
        using var output=new BinaryWriter(path==null?Stream.Null:File.Create(path));
        void Vec(V v){output.Write(v.X);output.Write(v.Y);output.Write(v.Z);}
        int frames=0,peakDrops=0,peakFans=0,peakSpecks=0,launches=0,roots=0;
        float peakLift=0;
        for(int shot=0;shot<3;shot++)
        {
            var m=new Model(0);
            m.Sea.Time=10;
            m.Sea.Course=shot==1?.39f:.06f;
            m.Sea.Amplitude=shot==1?.48f:.14f;
            var water=new SailingWater{Wind=new V(.3746f,0,.92718f)};
            for(int i=-800;i<(shot==0?600:shot==1?350:300);i++)
            {
                float t=i*dt;
                float lever=shot==0 ? Math.Clamp((t-.52f)*.54f,0,1)-Math.Clamp((t-4.4f)*.24f,0,.30f)
                    : shot==1 ? .7f
                    : Math.Clamp(.12f-(t-.15f)*.54f,-.55f,.12f)+Math.Clamp((t-4.25f)*.54f,0,.55f);
                m.Step(lever,shot==1 && t>.5f && t<5.5f?-.89f:0,.2f);
                var hull=m.Pose;
                water.Step(hull,m.Sea,m.Sea.Time,1,lever,shot==1?.5f:0);
                if(i%2!=0 || i< -150)continue;
                output.Write(shot);output.Write(i);output.Write(m.Sea.Time);output.Write(lever);
                Vec(hull.Origin);
                var q=hull.Rotation;
                output.Write(q.X);output.Write(q.Y);output.Write(q.Z);output.Write(q.W);
                Vec(hull.Velocity);Vec(hull.Angular);Vec(hull.Centre);
                if(i<0)continue;
                frames++;
                int fans=0;
                for(int side=0;side<2;side++)
                for(int row=0;row<SailingWater.PeelRows;row++)
                {
                    int rib=side*SailingWater.Ribs+row;
                    if(!water.ValidRib[rib])continue;
                    int n=(side*SailingWater.PeelRows+row)*SailingWater.PeelWidth;
                    for(int k=0;k<2;k++)
                    {
                        Require(water.Peel[n+k].Position==water.Contact[rib*SailingWater.Across+1+k].Position,"Open spray seam");
                        roots++;
                    }
                }
                for(int j=0;j<water.Drops;j++)
                {
                    var d=water.Spray[j];
                    if(d.Fan)fans++;
                    if(d.Age==0 && water.Speed>.25f)
                    {
                        Require(OnLip(water,d.Position),"Detached spray origin");
                        launches++;
                    }
                    for(int k=0;k<(d.Fan?SailingWater.PacketSize:1);k++)
                    {
                        var s=SailingWater.Fragment(d,k);
                        Require(float.IsFinite(s.Point.LengthSquared()+s.Velocity.LengthSquared())
                            && s.Radius>0 && s.Radius<.013f && s.Opacity>=0 && s.Opacity<=1,"Invalid spray fragment");
                        if(d.Age==0)Require(s.Point==d.Position,"Offset fragment at birth");
                    }
                }
                peakSpecks=Math.Max(peakSpecks,water.Drops+fans*(SailingWater.PacketSize-1));
                peakDrops=Math.Max(peakDrops,water.Drops);
                peakFans=Math.Max(peakFans,fans);
                for(int j=0;j<water.Contact.Length;j++)
                {
                    if(!water.ValidRib[j/SailingWater.Across])continue;
                    var v=water.Contact[j];
                    Require(float.IsFinite(v.Position.LengthSquared()) && v.Foam>=0 && v.Foam<=1,"Invalid bow surface");
                    peakLift=Math.Max(peakLift,v.Position.Y-m.Sea.Height(v.Position));
                }
                if(shot==0 && i==0)Require(water.Count+water.Drops==0,"Stationary wash");
                if(shot==0 && i==500)Require(fans>0 && m.surge*knots>11.9f,"Missing cruise spray");
                if(shot==2 && i==150)Require(water.Wash<-.5f && water.Drops==0,"Reverse flow");
            }
        }
        Require(frames==625 && peakLift>.4f && peakFans>0,"Incomplete hull comparison");
        Require(launches>0 && roots>0,"Missing spray attachment samples");
        Console.WriteLine($"PASS  {frames} contact frames, peak {peakDrops} emitters including up to {peakFans} packets, peak mesh height {peakLift:F2} m");
        Console.WriteLine($"PASS  {roots} shared vertices, {launches} spray origins, peak {peakSpecks} rendered specks");
    }
}
