using System;
using Minnow;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Underwater
{
    partial class Trial
    {
        static void Checks()
        {
            // Exercise the same contact path as the recorded fish with an oversized impulse.
            Swimmer Rush(float t,float a,float y)
            {
                var dir=new V(Cos(a),0,Sin(a));
                var f=new Swimmer{P=16.91f*dir+y*V.UnitY,Velocity=20*dir};
                f.Step(new Net(t),new Net(t+.02f),f.Velocity,.02f);
                return f;
            }
            var hit=Rush(3,.35f,-1);
            Check(hit.Route==Route.Inside && hit.Contacts>0 && new Net(3.02f).At(hit.P).Clearance>.094f,"mesh penetration");
            Check(Rush(3,-.14f,-1).Route==Route.Gap,"open end");
            Check(Rush(6,-.14f,-1).Route==Route.Under,"shallow hem");
            Check(Rush(9,-.14f,-1).Route==Route.Inside,"sunk hem");
            var closed=new Net(29);
            var down=new Swimmer{P=new V(0,-3.3f,0),Velocity=-20*V.UnitY};
            down.Step(closed,closed,down.Velocity,.02f);
            Check(down.Route==Route.Inside && closed.At(down.P).Clearance>0,"sealed bottom");
            var swept=new Swimmer{P=new V(0,-1,13)};
            for(int i=500;i<1450;i++)swept.Step(new Net(i*.02f),new Net((i+1)*.02f),V.Zero,.02f);
            Check(swept.Route==Route.Inside && swept.Contacts>0 && closed.At(swept.P).Clearance>.09f,"contracting wall");
            for(int k=0;k<=1475;k++)
            {
                var g=new Net(.02f*k);
                for(int j=0;j<=32;j++)
                {
                    var (a,b)=g.Edge((Net.Tau-g.Gap)*j/32);
                    Check(V.Distance(a,b)<=5.0001f && b.Y<=a.Y+.00001f,"overlong or inverted web");
                }
            }
            var s=new Population(27);
            s.Groups[1].Start(16,16);
            Check(s.Reserve(40,1,0,1,1)==1,"prior claim");
            uint eligible=s.Reserve(41,1,0,uint.MaxValue,20);
            Check((eligible&1)==0 && s.Close(41,true)==12,"stock conflict or cap");
            Check(s.Close(40,false)==1 && s.Groups[1].Available==4,"release");
            Console.WriteLine("Contact, aperture, web length, stock contention and release checks passed.");
        }
    }
}
