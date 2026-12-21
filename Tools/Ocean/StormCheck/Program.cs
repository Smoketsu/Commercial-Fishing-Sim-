using System;
using System.Globalization;
using System.IO;
using System.Numerics;
using Minnow;
using static System.MathF;
using V=System.Numerics.Vector3;

// Run on the integrated net build, from the repository root. Prescribed
// poses and a level sea isolate the presentation logic from Unity/PhysX.
class StormCheck
{
    sealed class Level:ISea {public float Height(V p)=>0;}
    static readonly Level sea=new Level();
    static void Require(bool ok,string why){if(!ok)throw new Exception(why);}
    static void Main()
    {
        CultureInfo.CurrentCulture=CultureInfo.InvariantCulture;
        var fx=new SailingWater();
        int step=-WakeCourse.Payout,braking=0;
        foreach(var line in File.ReadLines("Docs/Ocean/Storm-Integration/Unity/GearWake/StormWake.csv"))
        {
            if(line.StartsWith("step,"))continue;
            var row=line.Split(',');
            float Read(int n)=>float.Parse(row[n]);
            Require(Read(0)==step,"Gap in GearWake source");
            var origin=new V(Read(4),.8f,Read(5));
            var q=Quaternion.CreateFromAxisAngle(V.UnitY,Read(6)*PI/180);
            float speed=Read(7)/1.94384f;
            var f=new Frame(origin,q,V.Transform(V.UnitZ*speed,q),V.Zero,origin);
            fx.Step(f,sea,(step+WakeCourse.Payout)*Motor.Dt,1,Read(8),1);
            if(step==1120)Console.WriteLine($"22.4 s: {Read(7):F3} kn, recorded wash {Read(15):F3}, flat-water braking foam {fx.BrakeFoam:F3}");
            if(step>=WakeCourse.Reverse && Abs(speed)<1 && Read(15)<-.4f)
            {
                Require(fx.BrakeFoam>.08f,"No braking foam at step "+step);
                braking++;
            }
            if(speed<=-1.8f || Read(8)>0)Require(fx.BrakeFoam==0,"Boil outlasted braking");
            step++;
        }
        Require(step==WakeCourse.Steps && braking>0,"Incomplete replay");
        Console.WriteLine($"PASS {braking} low-speed reverse-thrust steps on flat water");
#if HAS_NET
        Crew();
#else
        Console.WriteLine("SKIP six-seat front passage requires integrated NetGear");
#endif
    }

#if HAS_NET
    static void Crew()
    {
        var w=new Watch();
        w.FitNet(true);
        w.StartTrip(StormFront.PracticeSeed);
        w.Risk.Practice(true);
        for(ulong id=1;id<=5;id++)Require(w.Join(id)>=0,"Join");
        w.Crew[0].Board(Deck.Pilot);w.Crew[0].Mode=Mode.Helm;w.Pilot=1;
        ref var mate=ref w.Crew[1];
        mate.Board(new V(-.78f,0,-4.12f));mate.Yaw=239;mate.Pitch=44;
        var net=w.NetRig;
        Require(w.NetRequest(2,NetOrder.Claim,net.Revision) && w.NetRequest(2,NetOrder.Pay,net.Revision),"Winch");
        var input=new Command[6];
        // Travel east into the practice front, with the net streaming aft.
        Frame Pose(int i)
        {
            V p=new V(8+4*Motor.Dt*i,.8f,33);
            return new Frame(p,Quaternion.CreateFromAxisAngle(V.UnitY,PI/2),V.UnitX*4,V.Zero,p);
        }
        int strikes=0,joined=-1;
        for(int i=0;i<4500;i++)
        {
            input[1]=WakeCourse.Mate(i);
            w.Tick(input,Pose(i),Pose(i+1),sea);
            if(w.Risk.HitNow)
            {
                strikes++;
                Require(w.Risk.Storm && net.Count>=3 && net.Length>=5,"No deployed net at impact");
                int revision=net.Revision;
                Require(w.Join(2)<0 && w.Join(6)==5 && w.Join(7)<0,"Late join capacity");
                Require(net.Revision==revision && w.Pilot==1,"Late join reset stations");
                joined=i;
            }
            if(joined>=0)Require(w.Find(6)==5 && net.Count>=3,"Lost crew or net after entry");
        }
        Require(strikes==1 && !w.Risk.Storm && w.Risk.End==Loss.None,"Front did not pass exactly once");
        Console.WriteLine($"PASS sixth seat at {joined*Motor.Dt:F2}s, {net.Length:F2} m deployed after passage, strikes={strikes}, outcome={w.Risk.End}");
        w.Reset();
        Require(net.Count==0 && net.Owner==0 && net.Reaction==V.Zero && !w.Risk.Storm,"Stale gear or storm after reset");
        for(ulong id=1;id<=6;id++)Require(w.Find(id)>=0,"Seat lost after reset");
        Console.WriteLine("PASS six seats retained and net cleared on reset");
    }
#endif
}
