using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void WalkingCredit()
        {
            var w=new Watch();
            w.Join(1);
            w.StartTrip(16);
            var input=new Command[6];
            var berth=new Frame(Harbor.Berth,Quaternion.Identity,V.Zero,V.Zero,Harbor.Berth);
            void Trial(string name,V start,int steps,Func<int,Command> command,int expected,
                bool moving=false,bool port=false)
            {
                w.Crew[0].Board(start);
                var duty=w.Duties[0]=new Duty(default);
                float distance=0;
                for(int i=0;i<steps;i++)
                {
                    var p=w.Crew[0].Pos;
                    input[0]=command(i);
                    w.Tick(input,moving ? Pose(i):Level,port ? berth:moving ? Pose(i+1):Level,sea);
                    Check(w.Crew[0].Mode==Mode.Deck,name+" left deck");
                    distance+=V.Distance(p,w.Crew[0].Pos);
                }
                Check(duty.Ticks==expected,$"{name} travelled {distance:F3} m, {duty.Ticks}/{steps} activity ticks, expected {expected}");
                if(expected==0 && !port) Check(distance==0,name+" drift");
            }
            var aft=new V(0,0,-2);
            Trial("Alternating",aft,1500,i=>new Command{X=i/10%2==0 ? 1:-1},1500);
            Trial("Straight",Deck.Landing,110,i=>new Command{Z=1},110,true);
            Trial("Idle",aft,1500,i=>default,0,true);
            Trial("Brace",aft,1500,i=>new Command{X=1,Keys=Buttons.Brace},0,true);
            var wall=new V(1.91f,0,-2);
            Trial("Blocked",wall,1500,i=>new Command{X=1},0,true);
            Trial("Along rail",wall,30,i=>new Command{X=1,Z=1},30,true);
            Check(w.Crew[0].Pos.X==wall.X && w.Crew[0].Velocity.X==0 && w.Crew[0].Velocity.Z>2,"Partial block");
            Trial("Grace",aft,250,i=>new Command{X=i==0 ? 1:0},150,true);
            Trial("Berth",aft,20,i=>new Command{X=1},0,false,true);

            var pair=Pair();
            Check(Do(pair,CrewAction.Grab),"Credit grip");
            pair.Duties[0]=new Duty(default);
            pair.Duties[1]=new Duty(default);
            input[0]=new Command{Z=1,Keys=Buttons.Grip};
            for(int i=0;i<80;i++) pair.Tick(input,Pose(i),Pose(i+1),sea);
            Check(pair.Duties[0].Ticks==80 && pair.Duties[1].Ticks==0,"Carrier only");
        }
    }
}
