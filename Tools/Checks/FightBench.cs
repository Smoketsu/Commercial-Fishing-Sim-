using System;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

// Run after the strike to isolate how steering, drag and retrieve input affect the same hook.
static class FightBench
{
    sealed class Flat : ISea {public float Height(V p)=>0;}
    public static void Run()
    {
        var sea=new Flat();
        Frame Hull(float x)=>new Frame(new V(x,.8f,0),Quaternion.Identity,V.Zero,V.Zero,V.Zero);
        Rod Hook(int rail,int id,float metres)
        {
            V socket=Hull(0).World(Deck.Socket(rail));
            V point=Fishery.Flat(socket)+(rail<3 ? -1:1)*V.UnitX*metres;
            return new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Point=point,
                Tension=.26f,Payout=V.Distance(socket,point)};
        }
        float Load(float speed)
        {
            FightState rState=default;
            var r=Hook(0,1,11);
            for(int k=1;k<=80;k++)
                FishFight.Step(ref r,ref rState,0,Hull(speed*k*Motor.Dt),new Command{Yaw=-90,Keys=Buttons.Reel},sea);
            if(r.Phase!=RodPhase.Fighting) throw new Exception("Premature release in boat comparison");
            return r.Tension;
        }
        float follow=Load(-1.5f),idle=Load(0),away=Load(1.5f);
        if(!(follow<idle && idle<away)) throw new Exception("Load did not track boat direction");
        Console.WriteLine($"PASS  Same port hook, 1.6 s winding at ±1.5 m/s. Follow {follow:P1}, neutral {idle:P1}, away {away:P1}");
        int total=0,lockedBreaks=0;
        float slowest=0,peak=0;
        for(int rail=0;rail<6;rail++)
        foreach(float length in new[]{5f,8f,11f,15f,19f})
        for(int id=1;id<=22;id++)
        {
            FightState rState=default;
            var r=Hook(rail,id,length);
            var f=Hull(0);
            var cmd=new Command{Yaw=rail<3 ? -90:90};
            FightState lockedState=default;
            var locked=r;
            for(int k=0;k<1500 && r.Phase==RodPhase.Fighting;k++)
            {
                if(locked.Phase==RodPhase.Fighting)
                {
                    cmd.Keys=Buttons.Reel;
                    FishFight.Step(ref locked,ref lockedState,rail,f,cmd,sea);
                }
                cmd.Keys=r.Surge ? (r.Slack>.08f ? 0:Buttons.Ease):Buttons.Reel;
                FishFight.Step(ref r,ref rState,rail,f,cmd,sea);
                if(!(r.Tension>=0 && r.Tension<1 && float.IsFinite(r.Point.LengthSquared())))
                    throw new Exception("Invalid hook state");
                peak=Math.Max(peak,r.Tension);
            }
            if(r.Phase!=RodPhase.Alongside)
                throw new Exception($"Unlandable rod {rail}, length {length} m, pattern {id}, phase {r.Phase}");
            slowest=Math.Max(slowest,r.Timer*Motor.Dt);
            if(locked.Phase==RodPhase.Broken) lockedBreaks++;
            total++;
        }
        Console.WriteLine($"PASS  {total} managed fights alongside, slowest {slowest:F2}s, peak {peak:P1}. Always winding broke {lockedBreaks}/{total}.");
    }
}
