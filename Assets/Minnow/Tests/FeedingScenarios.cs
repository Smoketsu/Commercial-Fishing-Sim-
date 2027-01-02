using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void QuietApproach()
        {
            var quiet=new Trip();var loud=new Trip();
            loud.w.Throttle=1;
            quiet.Wait(110);loud.Wait(110);
            var a=quiet.w.Fishing;var b=loud.w.Fishing;
            Check(a.Port.Offset==V.Zero && a.Port.Alarm==0,"Idle engines scattered fish");
            Check(b.Port.Offset.X< -2 && b.Starboard.Offset.X>2 && b.Port.Alert>.4f,
                "Schools did not evade the engine on both sides");
            Check(b.Port.Radius(0)<a.Port.Radius(0),"Disturbance did not affect the feeding area");
            Check(b.Outer.Offset==V.Zero && b.FeedingAt(b.Centre(2))<0,"Early outer-school leak");
            loud.w.Throttle=0;loud.Wait(600);
            Check(loud.w.Fishing.Port.Offset==V.Zero && loud.w.Fishing.Port.Alarm==0,
                "Quiet water never recovered");
        }

        static void BaitPlans()
        {
            int styles=0;
            for(int clock=0;clock<90;clock++)
            for(int rail=0;rail<6;rail++)
            for(byte bait=0;bait<2;bait++)
            {
                int bank=rail/3;
                var f=new Fishery{Hold=new CatchHold{Clock=clock}};
                var r=new Rod{Bait=bait,Revision=clock+5,Point=f.Centre(bank),Owner=1,Phase=RodPhase.Waiting};
                f.PlanCast(ref r,rail);
                styles|=1<<(int)r.Style;
                Check(r.Forgiving && r.BiteTicks>=120 && r.Timer==r.WaitTicks(rail),"Tutorial timing");
                Check(RodMotion.Age(r,rail)==0 && r.Source==bank,"Cast started early");
                var copy=r;
                r.Give(2);r.Winding=1;f.Hold.FirstLanding=1;
                Check(r.Style==copy.Style && r.WaitTicks(rail)==copy.Timer && r.BiteTicks==copy.BiteTicks &&
                    r.Source==bank && r.Forgiving,"Handoff changed a bite plan");
                f.PlanCast(ref r,rail);
                Check(!r.Forgiving && r.BiteTicks<copy.BiteTicks,"Progression ignored");
            }
            Check(styles==7,"Missing bite profile");
        }

        static void FalseTap()
        {
            var t=new Trip();
            Check(t.Ask(0,FishAction.Take),"Take for tap");
            // Wait for a genuine double-tap cast time using the public host selection rule.
            for(int j=0;j<70;j++)
            {
                var candidate=t.w.Fishing.A;
                candidate.Revision++;
                candidate.Point=t.w.Fishing.Centre(0);
                t.w.Fishing.PlanCast(ref candidate,0);
                if(candidate.Style==Approach.DoubleTap) break;
                t.Wait(1);
            }
            Check(t.Ask(0,FishAction.Cast),"Cast for tap");
            var f=t.w.Fishing;var r=f.A;
            Check(r.Style==Approach.DoubleTap && r.Source==0,"Wrong approach");
            float wait=r.Timer*Motor.Dt;
            int contact=(int)MathF.Round((RodMotion.Impact+.51f*(wait-RodMotion.Impact))/Motor.Dt);
            t.Wait(contact);
            f=t.w.Fishing;r=f.A;
            var pose=new BaitMotion(r,0,RodMotion.Age(r,0),f.Hold.Clock*Motor.Dt,f.Centre(0)-r.Point);
            Check(pose.Tap>.9f && pose.Visitor && pose.Float.Y>-.012f,"Tap looked like a dip");
            Check(t.Ask(0,FishAction.Strike) && t.w.Fishing.A.Phase==RodPhase.Waiting && t.w.Fishing.A.Timer>r.Timer+20 &&
                RodMotion.Age(t.w.Fishing.A,0)>=RodMotion.Impact && t.w.Fishing.Hold.Total==0 && t.w.Fishing.Port.Alarm==0,
                "An early strike only makes the fish wait");
            for(int j=0;j<30;j++){t.Wait(20);t.Ask(0,FishAction.Strike);} // Clicking all the time never hooks one.
            Check(t.w.Fishing.A.Phase==RodPhase.Waiting && t.w.Fishing.A.Fish==0,"Clicking without looking caught a fish");
            t.Wait(t.w.Fishing.A.Timer);
            Check(t.w.Fishing.A.Phase==RodPhase.Dip && t.Ask(0,FishAction.Strike),"No bite after an early strike");
        }

        static void SchoolPressure()
        {
            var t=new Trip();t.Hook();
            var f=t.w.Fishing;
            Check(f.A.Source==0 && f.Port.Loss==0,"A hook alone depleted a school");
            Check(t.Ask(1,FishAction.Take) && t.Ask(0,FishAction.Accept),"Pass");
            t.Reel(1);
            Check(t.Ask(1,FishAction.Lift) && !t.Ask(1,FishAction.Lift),"Double landing");
            t.Secure(0);
            f=t.w.Fishing;
            Check(f.Port.Count(0)<FeedingMotion.Members && f.Starboard.Count(1)==FeedingMotion.Members && f.Port.Loss==70,
                "Wrong school or double depletion");
            Check(f.SchoolCount==3 && f.FeedingAt(f.Centre(2))==2,"Outer school did not unlock");
            t.Wait(900);
            Check(t.w.Fishing.Port.Loss==0,"School never refilled");
            t.w.Reset();
            Check(t.w.Fishing.SchoolCount==2 && t.w.Fishing.Port.Alarm==0,"Reset retained pressure");
        }

        // Plenty of fish on every day, and an engine order the prompt calls quiet scares none of them.
        static void FullSea()
        {
            for(int seed=1;seed<=10;seed++)
            {
                var pop=Population.WithHerring(seed);int rods=0,herring=0; // Schools of each kind.
                for(int i=1;i<pop.Groups.Length;i++)
                {
                    var s=pop.Groups[i];
                    Check(s.Stock>=26 && s.Stock<=Population.MaxFish,"small school "+s.Stock);
                    if(s.Species==StockKind.Herring)herring++;else rods++;
                }
                Check(rods==50 && herring==HerringGround.All.Length && herring==18,$"{rods} mackerel and {herring} herring schools");
                var near=pop.Groups[1];
                for(int t=0;t<200;t++)pop.Advance(near.Center,Fishery.Quiet,8);
                Check(near.Alarm==0,"a quiet engine scattered the school");
                for(int t=0;t<200;t++)pop.Advance(near.Center,1,2);
                Check(near.Feeding==0,"a loud engine did not");
            }
        }

        static void FeedingCues()
        {
            var group=new Shoal();
            var hidden=new Shoal{Alarm=200};
            int boils=0;
            for(int tick=0;tick<240;tick++)
            for(int j=0;j<3;j++)
            {
                float time=tick*Motor.Dt;
                var fish=FeedingMotion.Member(time,0,j,group);
                Check(Math.Abs(fish.Body.LengthSquared()-1)<.0001f,"Invalid swimmer pose");
                var mark=FeedingMotion.Boil(time,0,j,group);
                if(mark.Spray.Y>0) boils++;
                Check(FeedingMotion.Boil(time,0,j,hidden).Spray==V.Zero,"Deep fish made spray");
                Check(FeedingMotion.Member(time,0,j,hidden).Mouth.Y<0,"Scattered fish breached");
            }
            Check(boils>30,"No active feeding");
            var rod=new Rod{Phase=RodPhase.Dip,Source=0};
            var take=new BaitMotion(rod,0,.2f,4,V.UnitX);
            Check(take.Visitor && take.Float.Y<-.12f && take.Fish.Mouth==take.Hook,"Dip missed hook");
            rod.Phase=RodPhase.Waiting;rod.Source=-1;
            Check(!new BaitMotion(rod,0,2,2,V.UnitX).Visitor,"Off-school fish");
        }
    }
}
