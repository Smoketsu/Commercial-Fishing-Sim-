using System;
using Minnow;
using static System.MathF;
using P=System.Numerics.Vector2;

static partial class OceanBench
{
    // Reduced inverse-displacement stress test. These deliberately folded
    // analytic surfaces are not a replay of the Unity spectrum or GPU data.
    static void WakeTrials()
    {
        Require(!WakeSearch.Accept(float.NaN,0) && !WakeSearch.Accept(20,0) &&
            !WakeSearch.Accept(0,.35f) && !WakeSearch.Accept(0,-1) &&
            !WakeSearch.Accept(0,float.NaN) && WakeSearch.Accept(-1,.3499f),"Wake search bounds");
        for(int i=0;i<WakeSearch.Wide;i++)
            Require(WakeSearch.WideStart(P.Zero,new P(float.NaN),i).Length()<3.51f,"Invalid seed");
        foreach(float amplitude in new[]{0f,.25f,1.5f,2.65f})
        {
            int old=0,misses=0,extra=0;
            const int n=8192;
            for(int k=0;k<n;k++)
            {
                float phase=k*.031f,angle=k*.31f;
                P a=new P(Cos(angle),Sin(angle)),b=new P(-a.Y,a.X);
                P target=new P((k%101)*.31f,(k%53)*.53f);
                P Error(P p)=>p-target+amplitude*(a*Sin(.93f*P.Dot(p,a)+phase)
                    +.75f*b*Sin(1.74f*P.Dot(p,b)-phase*.5f));
                P best=target;
                float lowest=float.PositiveInfinity;
                bool Solve(P p,int iterations)
                {
                    P step=Error(p);
                    float error=step.Length();
                    for(int j=0;j<iterations && error>.015f;j++)
                    {
                        P next=p-step,delta=Error(next);
                        if(delta.Length()<error){p=next;step=delta;error=delta.Length();}
                        else step*=.5f;
                    }
                    if(error<lowest){best=p;lowest=error;}
                    return WakeSearch.Accept(0,error);
                }
                bool ok=Solve(target,10);
                for(int i=0;i<WakeSearch.Local && !ok;i++)ok=Solve(target+WakeSearch.LocalOffset(i),24);
                if(ok)continue;
                old++;
                P seed=best;
                for(int i=0;i<WakeSearch.Wide && !ok;i++)
                {
                    extra++;
                    ok=Solve(WakeSearch.WideStart(target,seed,i),24);
                }
                if(!ok)misses++;
            }
            Console.WriteLine($"Wake model A={amplitude} n={n} local misses={old} remaining={misses} extra calls={extra}");
            Require(amplitude<1 ? extra==0 : old>0 && misses==0,"Inverse wake regression");
        }
    }
}
