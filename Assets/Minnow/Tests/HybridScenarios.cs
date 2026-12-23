using System;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void BiteEdge()
        {
            var owner=new RailPlayback();
            var crew=new RailPlayback();
            var late=new RailPlayback();
            var rod=new Rod{Phase=RodPhase.Waiting,Owner=1,Timer=2,Forgiving=true};
            owner.Sample(rod,0,10,.04f,true,false);
            crew.Sample(rod,0,10,.04f,false,false);
            rod.Phase=RodPhase.Dip;
            rod.Timer=(ushort)(rod.BiteTicks+40);
            owner.Sample(rod,0,12,.04f,true,false);
            crew.Sample(rod,0,12,.04f,false,false);
            Check(owner.BiteStarted && owner.OwnerMark && !crew.BiteStarted && !crew.OwnerMark,"Owner/crew bite");
            owner.Sample(rod,0,12,.02f,true,false);
            Check(!owner.BiteStarted && owner.OwnerMark,"Duplicate snapshot replayed bite");
            var pose=owner.Sample(rod,0,18,.1f,true,false);
            crew.Sample(rod,0,18,.1f,false,false);
            Check(pose.Bend>.5f && crew.Splash.Spray.Y>0 && owner.Age>=.1f,"Quick Strike delayed take");
            rod.Give(2);
            crew.Sample(rod,0,20,.04f,true,false);
            late.Sample(rod,0,20,.04f,true,false);
            Check(!crew.BiteStarted && !crew.OwnerMark && !late.BiteStarted && !late.OwnerMark &&
                late.Splash.Spray.Y==0 && late.Age>.5f,"Transfer or join replayed take");
            crew.Sample(rod,0,40,.04f,true,false);
            Check(!crew.BiteStarted && !crew.OwnerMark,"Stall replayed take");
        }

        static void PumpBudget()
        {
            var t=new Trip();t.Hook();
            t.keys[0].Pitch=16;t.Wait(2);
            float start=t.w.Fishing.A.Payout;
            for(int i=1;i<=20;i++) {t.keys[0].Pitch=16-i*.8f;t.Wait(1);}
            float raised=t.w.Fishing.A.Payout;
            Check(raised<start-.3f && t.w.FightAt(0).Fatigue>0,"No work on tracked lift");
            t.keys[0].Pitch=-83;t.Wait(8);
            Check(t.w.Fishing.A.Payout==raised,"Held pitch pumped twice");
            // Lower the same loaded rod with and without taking up the stroke.
            var loose=t.w.Fishing.A;
            var wound=loose;
            var a=t.w.FightAt(0);var b=a;
            for(int k=1;k<=20;k++)
            {
                var cmd=new Command{Pitch=k*.8f,Yaw=-90};
                FishFight.Step(ref loose,ref a,0,t.hull,cmd,sea);
                cmd.Keys=Buttons.Reel;
                FishFight.Step(ref wound,ref b,0,t.hull,cmd,sea);
            }
            Check(Math.Abs(loose.Payout-start)<.001f && wound.Payout<raised,"Lowering retained unreeled gain");
            var held=loose;
            var state=a;
            for(int k=0;k<20;k++)
                FishFight.Step(ref held,ref state,0,t.hull,new Command{Pitch=k%2==0 ? -83:83,Yaw=-90},sea);
            Check(Math.Abs(held.Payout-loose.Payout)<.001f,"Unwound snap spam gained line");
            Check(FishFight.Height(-83)==1 && FishFight.Height(83)==0,"Pitch cap");
        }

        static void PauseAndRegrip()
        {
            var t=new Trip();t.Hook();
            t.keys[0].Pitch=16;t.keys[0].Keys=Buttons.Reel;t.Wait(20);
            float payout=t.w.Fishing.A.Payout;
            // The F1 command retains aim with buttons cleared. A render pause
            // advances no gameplay. The host still steps the fish in the menu.
            var observer=new RailPlayback();
            for(int k=0;k<120;k++) observer.Sample(t.w.Fishing.A,0,20,.02f,true,true,-80);
            t.keys[0].Keys=0;t.Wait(12);
            Check(t.w.Fishing.A.Payout==payout && t.w.Fishing.A.Timer==32,"Menu or view added a stroke");
            Check(t.Ask(0,FishAction.Rack) && t.Ask(0,FishAction.Take),"Immediate regrip");
            t.keys[0].Pitch=0;t.Wait(1);
            Check(t.w.Fishing.A.Payout==payout,"Regrip earned a stroke");
            t.keys[0].Keys=Buttons.Reel;
            for(int tick=0;tick<160 && !t.w.Fishing.A.Surge;tick++) t.Wait(1);
            t.Wait(8);
            var r=t.w.Fishing.A;
            float spent=t.w.FightAt(0).Fatigue;
            Check(r.Surge && spent>0 && t.Ask(1,FishAction.Take) && t.Ask(0,FishAction.Accept),"Mid-run swap");
            var after=t.w.Fishing.A;
            Check(t.w.FightAt(0).Fatigue==spent && r.Timer==after.Timer && r.Fish==after.Fish &&
                r.Payout==after.Payout && r.Tension==after.Tension && r.Slack==after.Slack,"Swap reset fight");
            Check(t.Ask(1,FishAction.Rack),"Park during run");
            t.keys[1].Keys=Buttons.Reel;t.Wait(18);
            Check(t.w.Fishing.A.Fish==r.Fish && t.w.Fishing.A.Timer==r.Timer+18 &&
                t.w.Fishing.A.Winding==0 && t.w.Fishing.A.Payout>r.Payout,"Abandoned rod froze or reeled");
            Check(t.Ask(0,FishAction.Take),"Reclaim parked rod");
            t.Reel(0);
        }

        static void LooseHookRecovery()
        {
            var t=new Trip();t.Hook();
            t.keys[0].Keys=Buttons.Ease;t.Wait(68);
            var r=t.w.Fishing.A;
            var guide=new FightGuide();guide.Observe(r,0,r.Tension);
            Check(r.Slack>.55f && guide.Hint==RodHint.Slack,"No recovery cue");
            t.Reel(0);
            Check(t.Ask(0,FishAction.Lift),"Failed to recover");
            t.Secure(0);
            Check(t.w.Fishing.Hold.Total==1,"Recovered catch duplicated");
            var lost=new Trip();lost.Hook();
            lost.keys[0].Keys=Buttons.Reel|Buttons.Ease;lost.Wait(100);
            Check(lost.w.Fishing.A.Winding==0 && lost.w.Fishing.A.Fish>0,"Ease priority or recovery window");
            Check(lost.Ask(1,FishAction.Take) && lost.Ask(0,FishAction.Accept),"Loose hook pass");
            lost.keys[1].Keys=Buttons.Ease;lost.Wait(210);
            Check(lost.w.Fishing.A.Phase==RodPhase.Escaped && lost.w.Fishing.A.Fish==0 &&
                lost.w.Fishing.Hold.Total==0 && lost.w.Fishing.Pending==0 && !lost.Ask(1,FishAction.Lift),
                "Loose timer reset or phantom catch");
        }

        static void GuidedSix()
        {
            var t=new Trip(6);
            var guides=new FightGuide[6];
            for(int i=0;i<6;i++)
            {
                t.Stand(i,i);
                Check(t.Ask(i,FishAction.Take,i) && t.Ask(i,FishAction.Cast,i),"Six casts");
            }
            t.Wait(180);
            for(int i=0;i<6;i++)
                Check(t.Ask(i,FishAction.Strike,i) && !t.Ask(i,FishAction.Strike,i),"Simultaneous duplicate strike");
            for(int k=0;k<800;k++)
            {
                for(int i=0;i<6;i++)
                {
                    var r=t.w.Fishing.At(i);
                    Check(r.Fish==i+1 && r.Owner==(ulong)(i+1),"Duplicate or missing fish");
                    if(r.Phase!=RodPhase.Fighting) continue;
                    ref var key=ref t.keys[i];
                    if(k%10==0) guides[i].Observe(r,key.Pitch,r.Tension);
                    key.Keys=guides[i].Hint==RodHint.Ease ? Buttons.Ease:Buttons.Reel;
                    key.Yaw+=guides[i].Turn*.55f;
                    key.Pitch=Math.Clamp(key.Pitch+(guides[i].Hint==RodHint.Raise ? -.63f:.63f),0,16);
                }
                t.Wait(1);
            }
            for(int i=0;i<6;i++) Check(t.w.Fishing.At(i).Phase==RodPhase.Alongside,"Guided rail stranded");
            Check(t.w.Fishing.Hold.Total==0 && t.w.Fishing.Pending==0,"Credit before lift");
        }
    }
}
