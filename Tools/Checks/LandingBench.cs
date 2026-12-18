using System;
using System.Numerics;
using Minnow;

// Inject a fish at the rail to vary its kick phase independently of the fight.
static class LandingBench
{
    sealed class Sea : ISea { public float Height(Vector3 p)=>0; }
    public static void Run()
    {
        int cases=0,escaped=0,fast=2000,slow=0;
        var ocean=new Sea();
        var keys=new Command[6];
        for(int rail=0;rail<6;rail++)
        for(int cargo=-1;cargo<=1;cargo++)
        for(int id=1;id<=24;id++)
        {
            var w=new Watch();
            w.Reset();w.Join(1);
            w.Cargo=cargo;
            w.Crew[0].Board(Deck.Casting(rail));
            var r=new Rod{Owner=1,Fish=id,Phase=RodPhase.Alongside,Revision=2};
            ref var f=ref w.Fishing;
            switch(rail)
            {
                case 0:f.A=r;break; case 1:f.B=r;break; case 2:f.C=r;break;
                case 3:f.D=r;break; case 4:f.E=r;break; default:f.F=r;break;
            }
            Frame Pose(float t)
            {
                float ro=.2f*MathF.Sin(2*t+id);
                var q=Quaternion.CreateFromYawPitchRoll(.03f*t,.095f*MathF.Cos(t),ro);
                var p=new Vector3(0,.8f+.3f*MathF.Sin(t),3*t);
                return new Frame(p,q,Vector3.UnitZ*3,Vector3.Zero,p);
            }
            var old=Pose(0);
            if(!w.FishRequest(1,FishAction.Lift,rail,2,old)) throw new Exception("Lift denied");
            cases++;
            for(int tick=1;tick<=1500;tick++)
            {
                var now=Pose(Motor.Dt*tick);
                w.Tick(keys,old,now,ocean);
                old=now;
                var rod=f.At(rail);
                if(rod.Phase==RodPhase.Escaped)
                {
                    if(f.Pending!=0 || f.Hold.Total!=0) throw new Exception("Escape counted");
                    escaped++;fast=Math.Min(tick,fast);slow=Math.Max(tick,slow);
                    break;
                }
                if(tick==56 && !Fishery.CanGrab(Deck.Casting(rail),rod,cargo))
                    throw new Exception($"Unreachable at rail {rail}, cargo {cargo}, fish {id}");
                if(tick==1500) throw new Exception($"Stuck at {rod.Point}, rail {rail}, cargo {cargo}, fish {id}");
            }
        }
        Console.WriteLine($"PASS  {escaped}/{cases} reachable then escaped through stern in {fast*.02:F2}–{slow*.02:F2}s");
    }
}
