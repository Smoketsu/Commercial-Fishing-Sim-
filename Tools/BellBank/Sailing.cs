using System;
using Minnow;
using static System.MathF;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
// Reuse the team's 0.9.4 reduced ocean model without copying or tuning it.
static partial class OceanBench
{
    public static void BankTrials()
    {
        for(int i=0;i<4;i++)
        for(int dir=0;dir<2;dir++)
        {
            var r=(V[])BellWater.Routes[i].Clone();if(dir==1)Array.Reverse(r);
            var m=new Model(dir==0?0:3);
            m.Sea.Amplitude=.14f;
            m.yaw=Soundings.Bearing(r[1]-r[0])/deg;m.position+=r[0]-Fishery.Flat(m.Pose.Origin);
            int j=1,k=0;float gap=1000,lever=0,steer=0;
            for(;k<45000;k++)
            {
                var f=m.Pose;var p=Fishery.Flat(f.Origin);float d=V.Distance(p,r[j]);
                if(j<r.Length-1&&d<6.6f){j++;d=V.Distance(p,r[j]);}
                if(j==r.Length-1&&d<5&&Harbor.Speed(f)<2)break;
                gap=Min(gap,Map.Clearance(p));
                float err=Danger.Delta(Soundings.Bearing(r[j]-p),f.Heading);
                float speed=Min(4.6f,d*.19f+.35f);
                if(Abs(err)>18)speed=Min(speed,2.2f);
                float goal=Math.Clamp((-Hydro.Drag(speed)+1.45f*(speed-m.surge))*6400/13900,-.55f,1);
                lever+=Math.Clamp(goal-lever,-.54f*dt,.54f*dt);
                steer+=Math.Clamp(Math.Clamp(err*.058f-f.Angular.Y*1.8f,-1,1)-steer,-.05f,.05f);
                m.Step(lever,steer,.2f);
            }
            Console.WriteLine($"Model {Names[i]} {(dir==1?"home, six slots":"out, empty")} {k*dt:F1}s vs empty planner {Distance(r)/4.6f:F1}s. min gap {gap:F1}m, goal {j}, speed {Harbor.Speed(m.Pose):F1}kn");
            Require(k<45000&&gap>6.3f&& (dir==0||Harbor.Safe(m.Pose)),"bank transit");
        }
        var stop=new Model(0);stop.Sea.Amplitude=.14f;
        stop.velocity.Z=4.6f;float gas=.43f;var start=stop.Pose.Origin;
        for(int k=0;k<1500&&Harbor.Speed(stop.Pose)>2;k++)
        {
            if(k>=100)gas=Max(-.55f,gas-.54f*dt);
            stop.Step(gas,0,.2f);
        }
        Console.WriteLine($"Model 4.6 m/s, 2 s reaction then astern to 2 kn {Inlet.Range(stop.Pose.Origin,start):F1}m");
        Require(Harbor.Speed(stop.Pose)<=2,"stop");
    }
}
