using System;
using System.Numerics;
using static System.MathF;

static partial class OceanBench
{
    static void Maneuvers()
    {
        foreach(float boost in new[]{0,.2f})
        {
            // Cross a rising front, then remove the prescribed forcing. One lateral
            // impulse at the crest, decomposed using the same lever arm as Vessel.
            var m=new Model(0);
            m.Sea.Course=1.3f;
            float peak=0;
            for(int i=0;i<3500;i++)
            {
                float t=i*dt;
                m.Sea.Amplitude=.14f+.68f*Min(Math.Clamp((t-4)/10,0,1),Math.Clamp((56-t)/10,0,1));
                if(i==1250)m.Strike();
                m.Step(0,0,boost);
                peak=Max(peak,Abs(m.roll)*deg);
            }
            Require(peak<35 && Abs(m.roll)*deg<4,"Crest recovery");
            // Low-power throttle through neutral into astern on the original control ramp.
            var dock=new Model(0);
            dock.Sea.Amplitude=.14f;
            float gas=0,turn=0,stop=0;
            for(int i=0;i<600;i++)
            {
                gas=i<200?Min(.22f,gas+dt*.54f):Max(-.35f,gas-dt*.54f);
                dock.Step(gas,i<200?.5f:0,boost);
                if(i==199)turn=dock.yaw*deg;
                if(i>200 && dock.surge<=0 && stop==0)stop=(i-200)*dt;
            }
            Require(turn>0 && stop>0 && dock.surge<0,"Harbor reversal");
            Console.WriteLine($"PASS  Boost {boost:P0} crest peak {peak:F2} deg, harbor turn {turn:F2} deg, reverse through zero {stop:F2} s");
        }
    }
}
