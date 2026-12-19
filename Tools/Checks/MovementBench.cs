using System;
using System.Numerics;
using Minnow;
using V=System.Numerics.Vector3;

static class MovementBench
{
    sealed class Water : ISea { public float Height(V p)=>0; }
    public static void Run()
    {
        var sea=new Water();
        var hull=new Frame(V.UnitY*.8f,Quaternion.Identity,V.Zero,V.Zero,V.Zero);
        foreach(float fraction in new[]{0f,.12f,.18f})
        {
            float peak=0;
            for(int tick=0;tick<3000;tick++)
            {
                float tilt=12*MathF.Sin(tick*Motor.Dt*1.23f)*MathF.PI/180;
                var rotation=Quaternion.CreateFromAxisAngle(V.UnitZ,tilt);
                var eye=Quaternion.Slerp(Quaternion.Identity,rotation,Presence.Comfort(fraction,false,false));
                V up=V.Transform(V.UnitY,eye);
                peak=MathF.Max(peak,MathF.Abs(MathF.Atan2(up.X,up.Y))*180/MathF.PI);
            }
            Console.WriteLine($"12 degree roll, influence {fraction:F2}, eye peak {peak:F2} degrees");
        }
        // Feed an acceleration candidate through the same collision path using
        // scaled commands. This experiment never changes the shipping motor.
        foreach(bool ramp in new[]{false,true})
        {
            Sailor a=default;
            a.Id=1;
            a.Board(new V(0,0,-2));
            Presence track=default;
            int contacts=0,tick=0;
            float axis=0;
            void Drive(float target)
            {
                float rate=target==0 ? .6f:.4f;
                axis=ramp ? axis+Math.Clamp(target-axis,-rate,rate):target;
                Motor.Step(ref a,new Command{X=axis},hull,hull,sea,0);
                if((track.Observe(++tick,0,0,a,hull)&Contact.Step)!=0) contacts++;
            }
            int start=0,reverse=0;
            do {Drive(1);start+=20;} while(axis<1);
            for(int i=0;i<17;i++) Drive(1);
            do {Drive(-1);reverse+=20;} while(axis>-1);
            float release=a.Pos.X;
            for(int i=0;i<10;i++) Drive(0);
            Console.WriteLine($"Ramp={ramp}: full {start} ms, full reversal {reverse} ms, coast {Math.Abs(a.Pos.X-release):F4} m, contacts {contacts}");
        }
        foreach(var key in new[]{(Buttons)0,Buttons.Sprint,Buttons.Duck})
        {
            Sailor s=default;
            s.Board(new V(0,0,-2));
            float Move(float x)
            {
                float before=s.Pos.X;
                Motor.Step(ref s,new Command{X=x,Keys=key},hull,hull,sea,0);
                return (s.Pos.X-before)/Motor.Dt;
            }
            float first=Move(1);
            for(int i=0;i<8;i++) Move(1);
            float speed=Move(1);
            float turn=Move(-1);
            float p=s.Pos.X;
            for(int i=0;i<25;i++) Move(0);
            Console.WriteLine($"Motor {key}: first 20ms {first:F2}, steady {speed:F2}, first reverse {turn:F2} m/s, coast {Math.Abs(s.Pos.X-p):F4} m");
        }
    }
}
