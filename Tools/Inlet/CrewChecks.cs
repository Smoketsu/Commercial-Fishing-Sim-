using System;
using System.Numerics;
using Minnow;
using static Minnow.InletMotionSet;
using V=System.Numerics.Vector3;

static class CrewChecks
{
    public static void Run()
    {
        var rig=new InletMotionSet();
        var f=new InletFrame();
        var maxArm=0f;var maxLeg=0f;var maxGap=0f;var maxStep=0f;
        V[] last=new V[4];
        V[] rope=new V[RopePoints],before=new V[RopePoints];     // Mac's round rope now and a 120th of a second ago.
        var along=new float[RopePoints];                         // Metres of rope up to each point.
        float mark=0,thin=9,thick=0,total=0;                              // The spot of rope at a fixed place on the coil, the least and most its surface is stretched, and its mean drawn length.
        float ropeStep=0,ropeGap=0,roller=1,paid=0;                       // Farthest a point moved, farthest it is from the drawing hand, and the rope run so far.
        V End(InletPose p)=>p.Position+V.Transform(V.UnitZ*p.Scale.Z,p.Rotation);
        void Gap(V a,V b)=>maxGap=Math.Max(maxGap,V.Distance(a,b));
        for(int k=0;k<=7200;k++)
        {
            f.Shift=k/120f;rig.Sample(f);
            float run=rig.Rope(f.Shift,rope,along);
            if(k>0 && !(run>=paid && run-paid<.01f))throw new Exception("Rope runs back or jumps at "+f.Shift);
            paid=run;
            float back=0;int at=RopePoints-1;                    // Back along the coil from its end to a place .5 m away, which does not move.
            for(;back<.5f;at--)back+=V.Distance(rope[at],rope[at-1]);
            float spot=along[at]+(back-.5f)-run;
            if(k>0 && !(spot<=mark+.0005f && mark-spot<.012f))throw new Exception($"Rope on the coil slides back or jumps by {spot-mark} at {f.Shift}");
            mark=spot;
            for(int i=1;i<RopePoints;i++)
            {
                float stretch=(along[i]-along[i-1])/V.Distance(rope[i-1],rope[i]);
                thin=Math.Min(thin,stretch);thick=Math.Max(thick,stretch);total+=V.Distance(rope[i-1],rope[i])/7201;
            }
            var draws=rig.Pose(InletMotion.Joint,Slot(1,Joint.Glove,MathF.Sin(f.Shift*2*MathF.PI/3.85f)>0?5:0),default,f).Position;
            float near=float.MaxValue;
            for(int i=0;i<RopePoints;i++)
            {
                near=Math.Min(near,V.Distance(rope[i],draws));
                if(k>0)ropeStep=Math.Max(ropeStep,V.Distance(rope[i],before[i]));
                if(i>0)for(int j=0;j<=4;j++)                     // Points of each straight piece, against the roller's axis.
                {
                    var p=V.Lerp(rope[i-1],rope[i],j/4f)-(Fairlead-V.UnitY*.07f);
                    if(MathF.Abs(p.X)<.15f)roller=Math.Min(roller,MathF.Sqrt(p.Y*p.Y+p.Z*p.Z));
                }
                before[i]=rope[i];
            }
            ropeGap=Math.Max(ropeGap,near);
            for(int id=0;id<2;id++)
            {
                InletPose Get(Joint j,int offset=0)=>rig.Pose(InletMotion.Joint,Slot(id,j,offset),default,f);
                for(int i=0;i<2;i++)
                {
                    int r=i*5,s=i*2-1;
                    var upper=Get(Joint.Arm,r);var cuff=Get(Joint.Cuff,r);var hand=Get(Joint.Glove,r);
                    var thigh=Get(Joint.Thigh,r);var shin=Get(Joint.Calf,r);
                    Gap(End(upper),cuff.Position);Gap(End(cuff),hand.Position);
                    Gap(End(thigh),shin.Position);Gap(End(shin),Boot(s));
                    maxArm=Math.Max(maxArm,upper.Scale.Z);
                    maxLeg=Math.Max(maxLeg,thigh.Scale.Z);
                    if(k>0)maxStep=Math.Max(maxStep,V.Distance(last[id*2+i],hand.Position));
                    last[id*2+i]=hand.Position;
                    if(id==1)
                    {
                        var straight=Get(Joint.Hawser);
                        Gap(hand.Position,i==0?straight.Position:End(straight));
                        Gap(Get(Joint.Lead).Position,Fairlead);
                        Gap(End(Get(Joint.Spill)),Coil);
                    }
                    else
                    {
                        var p=Get(Joint.Tote).Position;
                        if(p.Y<.30f)throw new Exception("Scale penetration");
                        if(p.Y>.30f)Gap(hand.Position,p+new V(.32f*s,.288f,-.085f));
                    }
                }
            }
        }
        Console.WriteLine($"Crew 7201 samples | longest half arm {maxArm:F5} leg {maxLeg:F5} m | joint/grip error {maxGap:F7} m | peak hand step {maxStep:F4} m");
        Console.WriteLine($"Rope {paid/60:F3} m/s | farthest from the drawing hand {ropeGap:F4} m | peak step {ropeStep:F4} m | nearest to the roller's axis {roller:F4} m");
        Console.WriteLine($"Rope surface stretched {thin:F2} to {thick:F2} times | mean length {total:F3} m");
        if(!(thin>.6f && thick<1.5f))throw new Exception("The surface of Mac's rope is stretched too far");
        if(!(ropeGap<.05f && ropeStep<.02f && roller>.078f && roller<.095f))throw new Exception("Mac's rope leaves his hand, jumps, or misses the roller"); // The roller's radius is .055 and the rope's .027.
        if(!(maxGap<.00001f && maxArm<.354f && maxLeg<.4f && maxStep<.035f))
            throw new Exception("Dock rig out of bounds");
    }
}
