using System;
using System.Numerics;
using Minnow;

static class ToteBench
{
    sealed class Waves : ISea
    {
        public float Time;
        public float Height(Vector3 p) => .25f*MathF.Sin(.7f*p.X+.3f*p.Z+Time);
    }
    // Sweep across typical work areas, including an obstructed reach and low ceilings.
    public static void Run()
    {
        Vector3[] feet={new Vector3(1.9f,0,-1.5f),new Vector3(0,0,-4.7f),
            new Vector3(0,0,2.4f),new Vector3(-.7f,0,-.8f),
            new Vector3(0,0,-2),new Vector3(1.8f,0,2)};
        var sea=new Waves();
        int wet=0,dry=0,stuck=0;
        foreach(var p in feet)
        for(int yaw=0;yaw<360;yaw+=10)
        for(int pitch=-75;pitch<=75;pitch+=15)
        {
            Sailor s=new Sailor{Id=1,Yaw=yaw,Pitch=pitch,Pos=p};
            Frame now=new Frame(new Vector3(0,.8f,0),Quaternion.Identity,new Vector3(0,0,3),
                new Vector3(0,.105f,0),new Vector3(0,.8f,0));
            Tote box=Tote.Initial;
            box.Point=Tote.Hand(s,0);
            box.Owner=1; box.Mode=ToteMode.Held;
            box.Request(ToteAction.Throw,box.Revision,s,now,0,default);
            for(int t=0;t<350 && box.Mode==ToteMode.Flight;t++)
            {
                var next=now.Advance(Motor.Dt);
                sea.Time=t*Motor.Dt;
                box.Step(now,next,sea,0);
                now=next;
            }
            if(box.Owner!=0 || !float.IsFinite(box.Point.LengthSquared())) throw new Exception("Invalid tote");
            if(box.Mode==ToteMode.Floating) wet++;
            else if(box.Mode==ToteMode.Deck && Deck.Supported(box.Point) &&
                !Deck.Blocked(box.Point-Vector3.UnitY*Tote.HalfHeight,2*Tote.HalfHeight,0,Tote.Radius)) dry++;
            else if(++stuck<=5) Console.WriteLine($"Stuck at {p}, yaw {yaw}, pitch {pitch}, {box.Mode}, {now.Local(box.World(now))}");
        }
        Console.WriteLine($"Throw sweep  {dry} deck, {wet} water, {stuck} unresolved");
        if(stuck!=0 || wet==0 || dry==0) throw new Exception("Throw sweep failure");
    }
}
