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
