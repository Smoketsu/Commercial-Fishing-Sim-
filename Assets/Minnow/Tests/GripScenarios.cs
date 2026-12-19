using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Trip WetFish()
        {
            var t=new Trip();
            Aim(t,0,new V(0,0,-4.23f),0);
            Aim(t,1,new V(0,0,-2.13f),180);
            t.w.Fishing.TripSeed=5;
            t.w.Fishing.A=new Rod{Phase=RodPhase.Loose,Fish=310,Revision=6,Timer=44,
                Point=t.w.Crew[0].Pos+new V(.16f,.052f,.43f)};
            Check(t.Ask(0,FishAction.GrabFish) && t.w.Fishing.A.Timer==0,"Fresh grip");
            return t;
        }
        static void GripRelay()
        {
            foreach(byte gloves in new byte[]{0,1})
            {
                var t=WetFish();var w=t.w;
                w.Crew[1].Gloves=gloves;
                for(int i=1;i<=150;i++)
                {
                    t.Wait(1);
                    Check(w.Fishing.A.Owner==1 && w.Fishing.A.Timer==i && FishGrip.Strength(w.Fishing.A)==0,"Safe grip");
                }
                t.Wait(3);
                Check(Hands(t,1,HandAction.Raise,1) && Hands(t,0,HandAction.Wind,1),"Ready and winding");
                t.Wait(26);
                Check(FishGrip.Strength(w.Fishing.A)>.99f && w.Fishing.A.Owner==1,"Thrash warning");
                t.Wait(1);
                var r=w.Fishing.A;
                Check(r.Phase==RodPhase.Thrown && r.Revision==8 && r.Owner==0 && w.Fishing.Pending==1,"Single slip");
                Check(!w.HandRequest(1,HandAction.Release,2,w.Crew[0].Revision,0,7,310,t.hull),"Stale release");
                Check(Hands(t,0,HandAction.Cancel,3) && w.Crew[0].Hands==HandPose.Fumble,"Recoil cancelled");
                t.Wait(15);
                r=w.Fishing.A;
                Check(r.Owner==2 && r.Fish==310 && r.Revision==9 && r.Timer==0 && w.Fishing.Pending==1 &&
                    w.Fishing.Hold.Total==0 && w.Crew[1].Hands==HandPose.Receive,"Catch identity");
                t.Wait(150);
                Check(w.Fishing.A.Timer==150 && FishGrip.Strength(w.Fishing.A)==0,"Receiver safe");
                Check(t.Ask(1,FishAction.DropFish) && w.Fishing.A.Timer==44,"Lost prior deck time");
            }
        }
        static void GripRecovery()
        {
            var t=WetFish();var w=t.w;
            t.Wait(245);
            var r=w.Fishing.A;
            Check(r.Phase==RodPhase.Loose && r.Fish==310 && r.Timer>=44 && w.Fishing.Pending==1,"Unhandled slip");
            Check(t.Ask(1,FishAction.GrabFish) && w.Fishing.A.Timer==0 && w.Fishing.A.Owner==2,"Deck recovery");
            t.Wait(150);
            Check(w.Fishing.A.Owner==2 && FishGrip.Strength(w.Fishing.A)==0,"Recovered grip");
        }
        static void GripProtection()
        {
            var t=WetFish();var w=t.w;
            w.Crew[0].Gloves=1;
            t.Wait(180);
            Check(w.Fishing.A.Owner==1 && FishGrip.Strength(w.Fishing.A)>.99f,"Glove peak");
            t.Wait(1200);
            Check(w.Fishing.A.Owner==1 && w.Fishing.A.Revision==7,"Glove lost fish");
            w.Fishing.A.Timer=ushort.MaxValue;
            t.Wait(1);
            Check(w.Fishing.A.Timer>150 && FishGrip.Beat(w.Fishing.A)==(65536-150)%FishGrip.Period(310),"Timer wrap");
            var early=WetFish();early.Wait(179);Toss(early);early.Wait(1);
            Check(early.w.Crew[0].Hands==HandPose.Follow && early.w.Fishing.A.Phase==RodPhase.Thrown,"Voluntary release");
            var store=WetFish();store.Wait(179);
            Aim(store,0,new V(-.81f,0,-.35f),0);
            store.w.Act(0,ActionKey.OpenIce,store.hull);
            Check(store.Ask(0,FishAction.Deposit),"Deposit during warning");
            store.Wait(2);
            Check(store.w.Fishing.Pending==0 && store.w.Fishing.Hold.Count==1,"Deposit duplicated");
        }
    }
}
