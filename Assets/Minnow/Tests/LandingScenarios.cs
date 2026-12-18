using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void LooseCatch()
        {
            var t=new Trip(3);var w=t.w;
            t.Hook();t.Reel(0);
            int id=w.Fishing.A.Fish;
            Check(t.Ask(0,FishAction.Lift) && !t.Ask(0,FishAction.GrabFish),"Pickup in flight");
            t.Wait(48);
            Check(w.Fishing.Pending==1 && w.Fishing.Hold.Total==0 && w.Fishing.A.Owner==0,"Early credit");
            int rev=w.Fishing.A.Revision;
            t.Stand(2,5);
            Check(!t.Ask(2,FishAction.GrabFish) && !t.Ask(0,FishAction.Take),"Remote grab or blocked rail");
            Check(t.Ask(1,FishAction.GrabFish) && !w.FishRequest(1,FishAction.GrabFish,0,rev,t.hull),"Stale grab");
            Check(!t.Ask(1,FishAction.Deposit) && !t.Ask(1,FishAction.Cut),"Remote deposit or cut");
            w.Leave(2);t.Wait(26);
            Check(w.Fishing.A.Fish==id && t.Ask(0,FishAction.GrabFish),"Disconnect drop");
            w.Act(0,ActionKey.Overboard,t.hull);
            t.Stand(2,0);t.Wait(24);
            Check(t.Ask(2,FishAction.GrabFish) && t.Ask(2,FishAction.DropFish),"Overboard drop");
            t.Wait(24);
            Check(t.Ask(2,FishAction.GrabFish),"Recover after drop");
            w.Crew[2].Board(new V(-.81f,0,-.35f));
            Check(!t.Ask(2,FishAction.Deposit),"Closed chest deposit");
            w.Act(2,ActionKey.OpenIce,t.hull);
            Check(t.Ask(2,FishAction.Deposit) && !t.Ask(2,FishAction.Deposit) &&
                w.Fishing.Hold.Total==1 && w.Fishing.Pending==0 && w.Fishing.A.Owner==0,"Duplicate deposit");
        }

        static void PendingBatch()
        {
            var t=new Trip(2);var w=t.w;
            t.Land();t.Hook();t.Reel(0);
            Check(t.Ask(0,FishAction.Lift),"Second lift");
            w.Crew[1].Board(new V(-.81f,0,-.35f));
            Check(w.IceOpen && !t.Ask(1,FishAction.Ice,-1),"Sealed around pending fish");
            t.Wait(49);
            var loose=w.Fishing.A;
            var pose=new CatchPose(loose,0,1,loose.Timer*Motor.Dt);
            Check(V.Distance(pose.Mouth,loose.Point)<.2f && Math.Abs(pose.Body.LengthSquared()-1)<.001f,"Pose");
            Check(t.Ask(0,FishAction.GrabFish),"Collect pending");
            int rev=w.Fishing.A.Revision;
            w.Reset();
            w.Crew[0].Board(new V(-.81f,0,-.35f));
            w.Act(0,ActionKey.OpenIce,t.hull);
            Check(!w.FishRequest(1,FishAction.Deposit,0,rev,t.hull) && !w.Fishing.Busy(1)
                && w.Fishing.Pending==0 && w.Fishing.Hold.Total==0,"Reset left pending fish");
        }

        static void EscapeGate()
        {
            for(int rail=0;rail<6;rail++)
            for(int cargo=-1;cargo<=1;cargo++)
            {
                var t=new Trip(1);var w=t.w;t.Stand(0,rail);
                w.Cargo=cargo;
                Check(t.Ask(0,FishAction.Take,rail) && t.Ask(0,FishAction.Cast,rail),"Cast");
                t.Wait(w.Fishing.At(rail).Timer);
                Check(t.Ask(0,FishAction.Strike,rail),"Strike");
                for(int j=0;j<950 && w.Fishing.At(rail).Phase==RodPhase.Fighting;j++)
                {
                    t.keys[0].Keys=w.Fishing.At(rail).Surge ? Buttons.Ease:Buttons.Reel;t.Wait(1);
                }
                Check(t.Ask(0,FishAction.Lift,rail),"Swing");
                var last=V.Zero;
                for(int k=1;k<=1200 && w.Fishing.Pending!=0;k++)
                {
                    w.Tick(t.keys,Pose(k-1),Pose(k),sea);
                    var r=w.Fishing.At(rail);
                    if(r.Phase==RodPhase.Swing && Math.Abs(r.Point.X)>2.1f) Check(r.Point.Y>1.15f,"Rail hit");
                    if(r.Phase!=RodPhase.Loose) continue;
                    last=r.Point;
                    Check(last.Y>=.05f && !Deck.Blocked(last,.11f,cargo,.1f),"Trapped fish");
                }
                Check(last.Z<-5.35f && Math.Abs(last.X)<.36f && w.Fishing.At(rail).Phase==RodPhase.Escaped &&
                    w.Fishing.Hold.Total==0 && w.Fishing.SchoolCount==2 && t.Ask(0,FishAction.Take,rail),
                    $"Escape rail {rail} cargo {cargo} ended {last}");
            }
        }
    }
}
