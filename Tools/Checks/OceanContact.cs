using System;
using System.IO;
using Minnow;
using V=System.Numerics.Vector3;

static partial class OceanBench
{
    // Repeatable model inputs for both revisions. The optional fixture holds
    // poses and controls only. Each Unity build creates its own effects.
    static void ContactCourse()
    {
        string path=Environment.GetEnvironmentVariable("MINNOW_CONTACT");
        using var output=new BinaryWriter(path==null?Stream.Null:File.Create(path));
        void Vec(V v){output.Write(v.X);output.Write(v.Y);output.Write(v.Z);}
        int frames=0,peakDrops=0,peakFans=0;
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
                for(int j=0;j<water.Drops;j++)if(water.Spray[j].Fan)fans++;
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
        Console.WriteLine($"PASS  {frames} contact frames, peak {peakDrops} drops including up to {peakFans} fans, peak mesh height {peakLift:F2} m");
    }
}
