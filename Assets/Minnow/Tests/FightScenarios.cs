using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void DiveAndBreach()
        {
            var t=new Trip();t.Hook();
            float deepest=0,highest=0,left=0,right=0;
            for(int i=0;i<200;i++)
            {
                t.Wait(1);
                var r=t.w.Fishing.A;
                Check(r.Fish!=0 && Math.Abs(r.Point.Y+r.Depth)<.001f,"Lost flat sea reference");
                deepest=Math.Max(deepest,r.Depth);
                highest=Math.Max(highest,-r.Depth);
                left=Math.Min(left,r.Pull);
                right=Math.Max(right,r.Pull);
            }
            Check(deepest>1 && highest>.1f && left<-.15f && right>.15f,"No dive, breach or turn");
        }

        static void SlackAndTransfer()
        {
            var a=new Trip();a.Hook();
            a.keys[0].Keys=Buttons.Ease;a.Wait(55);
            var before=a.w.Fishing.A;
            Check(before.Slack>.5f && before.Tension<.1f,"Easing did not create slack");
            Check(a.Ask(1,FishAction.Take) && a.Ask(0,FishAction.Accept),"Pass during dive");
            var after=a.w.Fishing.A;
            Check(after.Slack==before.Slack && after.Depth==before.Depth && after.Fish==before.Fish,
                "Pass rewound swimmer");
            FightState windingState=default;
            var winding=after;
            FightState idleState=default;
            var idle=after;
            for(int i=0;i<8;i++)
            {
                FishFight.Step(ref winding,ref windingState,0,a.hull,new Command{Yaw=-90,Keys=Buttons.Reel},sea);
                FishFight.Step(ref idle,ref idleState,0,a.hull,new Command{Yaw=-90},sea);
                Check(winding.Slack>0 && V.Distance(winding.Point,idle.Point)<.001f,
                    "Loose line towed a fish");
            }
            Check(winding.Payout<idle.Payout && winding.Slack<idle.Slack,"Slack was not retrieved");
            a.Reel(1);
            Check(a.Ask(1,FishAction.Lift),"Lift");
            a.Secure(0);
            Check(a.w.Fishing.Hold.Total==1,"Lost slack-line handoff");
        }

        static void SidePressure()
        {
            var t=new Trip();t.Hook();
            FightState followState=default;
            var follow=t.w.Fishing.A;
            FightState resistState=default;
            var resist=follow;
            // First fish heads towards +Z from the port side.
            for(int i=0;i<30;i++)
            {
                FishFight.Step(ref follow,ref followState,0,t.hull,new Command{Yaw=-65,Keys=Buttons.Reel},sea);
                FishFight.Step(ref resist,ref resistState,0,t.hull,new Command{Yaw=-115,Keys=Buttons.Reel},sea);
            }
            Check(resist.Tension>follow.Tension+.01f && resist.Payout>follow.Payout+.02f,
                "Opposing a cross-run did not increase resistance");
            var slack=new RodMotion(RodPhase.Fighting,1,1,.4f,0,false,.9f,.8f);
            var left=new RodMotion(RodPhase.Fighting,1,1,.4f,0,false,-.9f);
            var right=new RodMotion(RodPhase.Fighting,1,1,.4f,0,false,.9f);
            Check(left.Tip().X<-.1f && right.Tip().X>.1f && Math.Abs(slack.Tip().X)<.001f,
                "Blank ignored sideways load or slack");
        }

        static void BowLength()
        {
            V tip=new V(.3f,2,-1);
            foreach(V span in new[]{V.Zero,V.UnitY*-4,new V(-12,-3,4),new V(.01f,-4,0)})
            foreach(float extra in new[]{0,.08f,.63f,3,12})
            {
                var line=new LineArc(tip,tip+span,extra);
                float length=0;
                for(int i=1;i<=LineArc.Steps;i++) length+=V.Distance(line.At(i-1),line.At(i));
                Check(line.At(0)==tip && line.At(LineArc.Steps)==tip+span,"Line detached");
                Check(Math.Abs(length-span.Length()-extra)<.009f,"Line length mismatch");
            }
        }

        static void ContactEffects()
        {
            var v=new RailPlayback();
            var rod=new Rod{Owner=3,Phase=RodPhase.Fighting,Fish=7,DepthMm=1200,Point=-1.2f*V.UnitY,Timer=55};
            for(int i=0;i<60;i++) v.Sample(rod,0,i,.02f,false,false);
            Check(v.Splash.Spray==V.Zero && v.Wake==0,"Deep fish caused surface spray");
            rod.Point.Y=.12f;rod.DepthMm=-120;
            v.Sample(rod,0,60,.02f,false,false);
            rod.Point.X+=.45f;
            v.Sample(rod,0,67,.14f,false,false);
            Check(v.Splash.Spray.Y>0 && v.Splash.Foam.X>0 && v.Splash.Centre.Length()<.001f,
                "Missing or drifting splash");
            for(int i=68;i<140;i++) v.Sample(rod,0,i,.02f,false,false);
            Check(v.Splash.Foam==V.Zero && v.Splash.Wash==V.Zero,"Ripples never ended");
            v.Sample(default,0,1,.02f,false,false);
            Check(v.Splash.Spray==V.Zero && v.Wake==0 && v.Slack==0,"Stale effects after reset");
        }

        // The company's rods leave a beginner time. Easing a whole second late lands nearly every fish. Never easing still loses many.
        static void BeginnerFight()
        {
            // late: ticks after a run starts, and after it ends, before the player changes buttons. Returns fish landed out of 100.
            int Landed(int late)
            {
                var hull=new Trip().hull;V socket=hull.World(Deck.Socket(0));int landed=0;
                for(int id=1;id<=100;id++)
                {
                    V mouth=Fishery.Flat(socket)-V.UnitX*(8+id%9); // Hooked 8 to 16 m out.
                    var r=new Rod{Phase=RodPhase.Fighting,Owner=1,Fish=id,Point=mouth,Tension=.26f,Payout=V.Distance(socket,mouth)};
                    FightState state=default;bool easing=false;int same=0; // same: ticks since the run began or ended.
                    for(int k=0;k<3000 && r.Phase==RodPhase.Fighting;k++)
                    {
                        same=r.Surge==easing?0:same+1;
                        if(same>late)easing=!easing;
                        FishFight.Step(ref r,ref state,0,hull,new Command{Yaw=-90,Keys=easing?Buttons.Ease:Buttons.Reel},sea);
                    }
                    if(r.Phase==RodPhase.Alongside)landed++;
                }
                return landed;
            }
            int slow=Landed(50),never=Landed(9999);
            Check(slow>=90 && never>=20 && never<=70,$"a second late {slow}, never easing {never}");
        }

        sealed class Swell : ISea
        {
            public float Time;
            public float Height(V world)=>.35f*MathF.Sin(1.7f*Time+.28f*world.X);
        }
        static void FightOnSwell()
        {
            var swell=new Swell();
            for(int n=0;n<6;n++)
            {
                swell.Time=0;float sign=n<3 ? -1:1;
                var f=new Frame(V.UnitY*.8f,Quaternion.Identity,V.Zero,V.Zero,V.Zero);
                V p=Deck.Socket(n)+V.UnitX*(11*sign);
                p.Y=swell.Height(p);
                FightState rState=default;
                var r=new Rod{Owner=1,Fish=1+n,Phase=RodPhase.Fighting,Point=p,
                    Payout=V.Distance(f.World(Deck.Socket(n)),p),Tension=.26f};
                for(int i=0;i<850 && r.Phase==RodPhase.Fighting;i++)
                {
                    float time=swell.Time=i*.02f;
                    var roll=Quaternion.CreateFromAxisAngle(V.UnitZ,.14f*MathF.Sin(time*1.8f));
                    V origin=V.UnitY*(.8f+.21f*MathF.Sin(time*1.7f));
                    f=new Frame(origin,roll,V.Zero,V.Zero,origin);
                    var cmd=new Command{Yaw=90*sign,Keys=r.Surge ? Buttons.Ease:Buttons.Reel};
                    FishFight.Step(ref r,ref rState,n,f,cmd,swell);
                    Check(r.Phase!=RodPhase.Broken && r.Tension>=0 && r.Tension<1,"Invalid swell load");
                    Check(sign*f.Local(r.Point).X>2.15f,"Swimmer passed into the hull");
                }
                Check(r.Phase==RodPhase.Alongside,"Swell stranded a fish");
            }
        }
    }
}
