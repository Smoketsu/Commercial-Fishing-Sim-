using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Frame Course(V p,V v)=>new Frame(p,Quaternion.Identity,v,V.Zero,p);
        static void FrontPassage()
        {
            const int seed=StormFront.PracticeSeed;
            var w=new Watch();
            var cmds=new Command[6];
            w.StartTrip(seed);
            w.Risk.Until=1;
            var clear=Course(new V(0,1,170),V.Zero);
            w.Tick(cmds,clear,clear,sea);
            Check(w.Risk.Until==0 && !w.Risk.Spent && !w.Risk.HitNow && w.Risk.Water.Holes==0,"Remote timer damage");
            var beam=Course(new V(0,1,33),V.UnitZ*4);
            w.Tick(cmds,beam,beam,sea);
            Check(w.Risk.HitNow && w.Risk.Spent && w.Risk.Water.Holes==3,"No broadside strike");
            w.Risk.Water=default;
            w.Tick(cmds,clear,clear,sea);
            w.Tick(cmds,beam,beam,sea);
            Check(!w.Risk.HitNow && w.Risk.Water.Holes==0 && w.Risk.Storm,"Repeated strike after repair");
            w.StartTrip(0);
            w.Risk.Until=1;
            w.Tick(cmds,beam,beam,sea);
            Check(!w.Risk.Plan(0).Active && !w.Risk.Spent && !w.Risk.Alert && !w.Risk.Storm &&
                w.Risk.Water.Total==0 && w.Risk.Enabled!=0,"Clear day or safety disabled");
        }
        static void FrontForecast()
        {
            var risk=default(Danger);
            risk.Practice(true);
            var east=Course(new V(8,1,33),V.UnitX*6.3f);
            var initial=risk.Plan(19);
            risk.Advance(19,east);
            Check(!risk.Alert && MathF.Abs(initial.Eta(east)-30.47f)<.1f,"Early warning");
            Check(MathF.Abs(initial.X-220.8f)<.001f && initial.Z==188,"Practice footprint");
            risk.Until=4000;
            initial=risk.Plan(19);
            risk.Advance(19,east);
            Check(risk.Alert && MathF.Abs(initial.Eta(east)-22.24f)<.1f,"Projected approach");
            var north=Course(east.Origin,V.UnitZ*6);
            risk.Advance(19,north);
            Check(!risk.Alert && float.IsPositiveInfinity(risk.Plan(19).Eta(north)),"Stale approach");
            var copy=risk;
            for(int i=0;i<500;i++)risk.Advance(19,north);
            copy.Until-=500;
            var after=risk.Plan(19);
            Check(after.Center==copy.Plan(19).Center && MathF.Abs(initial.Center.X-after.Center.X-44.176f)<.01f,
                "Joining peer or host time");
            risk.Practice(false);
            Check(!risk.Spatial && risk.Alert && risk.Until==Danger.Warning,"Drill change");
            Check(System.Runtime.InteropServices.Marshal.SizeOf<Danger>()==24,"Danger layout");
        }
        static void FrontShelter()
        {
            int west=0,east=0,quiet=0;
            for(int seed=-100;seed<100;seed++)
            {
                var cell=new StormFront(seed,0);
                if(!cell.Active){quiet++;continue;}
                if(cell.Speed<0)east++;else west++;
                Check(cell.X>=208 && cell.X<=256 && cell.Z>=180 && cell.Z<=220,"Front dimensions");
                Check(!cell.Dangerous(Harbor.Berth) && cell.Swell(Harbor.Berth)==0,"Unsafe berth");
                var down=V.UnitX*MathF.Sign(cell.Speed)*30;
                var shelf=new V(77,0,-16);
                Check(cell.Exposure(shelf+down)<.45f && cell.Exposure(shelf-down)>.9f,"Wind shadow");
                var trail=cell.Center-V.UnitX*(1.4f*cell.X*MathF.Sign(cell.Speed));
                Check(cell.Rain(trail)==0 && cell.Swell(trail)>0,"No residual swell");
            }
            // Holding at the berth produces no countdown.
            var lee=new StormFront(StormFront.PracticeSeed,0);
            var idle=Course(Harbor.Berth,V.Zero);
            Check(float.IsPositiveInfinity(lee.Eta(idle)),"Berth warning");
            Check(east>50 && west>50 && quiet>20 && quiet<60,"Forecast variation");
        }
    }
}
