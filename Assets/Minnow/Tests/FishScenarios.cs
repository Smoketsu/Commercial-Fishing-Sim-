using System;
using System.Linq;
using V=System.Numerics.Vector3;
namespace Minnow
{
    public static partial class Scenarios
    {
        sealed class Trip
        {
            public readonly Watch w=new Watch();
            public Frame hull=new Frame(new V(0,.8f,0),System.Numerics.Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            public readonly Command[] keys=new Command[6];
            public Trip(int crew=2)
            {
                w.Reset();
                for(int i=0;i<crew;i++) {w.Join((ulong)i+1); Stand(i,0);}
            }
            public void Stand(int i,int n)
            {
                w.Crew[i].Board(Deck.Casting(n));
                keys[i]=new Command{Yaw=n<3 ? -90:90};
                w.Crew[i].Yaw=keys[i].Yaw;
            }
            public void Wait(int ticks)
            {
                for(int t=0;t<ticks;t++){w.Tick(keys,hull,hull,sea);Each?.Invoke();}
            }
            public Action Each; // Runs after every tick when set.
            public bool Ask(int i,FishAction action,int n=0)=>w.FishRequest(w.Crew[i].Id,action,n,
                n==-1 ? w.Fishing.Hold.Revision:w.Fishing.At(n).Revision,hull);
            public void Hook()
            {
                Check(Ask(0,FishAction.Take) && Ask(0,FishAction.Cast),"Take/cast");
                Wait(w.Fishing.A.Timer);
                Check(Ask(0,FishAction.Strike) && w.Fishing.A.Fish>0,"Hook failed");
            }
            public void Reel(int i)
            {
                for(int k=0;k<1500 && w.Fishing.A.Phase==RodPhase.Fighting;k++)
                {
                    keys[i].Keys=w.Fishing.A.Surge ? Buttons.Ease:Buttons.Reel;
                    Wait(1);
                }
                keys[i].Keys=0;
                Check(w.Fishing.A.Phase==RodPhase.Alongside,"Reel to rail");
            }
            public void Secure(int i,int n=0)
            {
                if(w.Fishing.At(n).Phase==RodPhase.Swing) Wait(48);
                Check(Ask(i,FishAction.GrabFish,n),"Collect fish at rail "+n);
                w.Crew[i].Board(new V(-.81f,0,-.35f));
                w.Act(i,ActionKey.OpenIce,hull);
                Check(Ask(i,FishAction.Deposit,n),"Deposit at chest");
                Stand(i,n);
            }
            public void Land()
            {
                Hook();Reel(0);
                Check(Ask(0,FishAction.Lift),"Lift");
                Secure(0);
            }
            public void PackBox(int i)
            {
                w.Crew[i].Board(new V(-.81f,0,-.35f));
                w.Act(i,ActionKey.OpenIce,hull);
                Check(Ask(i,FishAction.Ice,-1) && Ask(i,FishAction.Seal,-1) && Ask(i,FishAction.Carry,-1),"Pack");
            }
        }

        static void FirstFishCircuit()
        {
            var t=new Trip(1);var w=t.w;
            w.Reset();
            void WalkTo(V to)
            {
                for(int j=0;j<120;j++)
                {
                    var diff=to-w.Crew[0].Pos;
                    if(diff.Length()<.025f) {t.keys[0]=default;return;}
                    V dir=diff/(3.35f*Motor.Dt*(w.Fishing.Hold.Carrier==1 ? .72f:1));
                    if(dir.LengthSquared()>1) dir=V.Normalize(dir);
                    t.keys[0]=new Command{X=dir.X,Z=dir.Z};
                    t.Wait(1);
                }
                throw new Exception($"Fish route blocked at {w.Crew[0].Pos} heading to {to}");
            }
            V corner=new V(-.70f,0,-1.50f);
            WalkTo(corner);WalkTo(Deck.Casting(0));
            t.keys[0]=new Command{Yaw=-90};t.Wait(1);
            Check(Fishery.Nearest(w.Crew[0].Pos)==0,"Find port rod");
            t.Hook();t.Reel(0);
            Check(t.Ask(0,FishAction.Lift),"Lift on route");
            t.Wait(55);
            Check(t.Ask(0,FishAction.GrabFish),"Grab on route");
            WalkTo(corner);WalkTo(new V(-.81f,0,-.35f));
            w.Act(0,ActionKey.OpenIce,t.hull);
            Check(w.IceOpen && t.Ask(0,FishAction.Deposit) && t.Ask(0,FishAction.Ice,-1) && t.Ask(0,FishAction.Seal,-1)
                && t.Ask(0,FishAction.Carry,-1),"Chest operation");
            WalkTo(Deck.Pad(0));
            Check(t.Ask(0,FishAction.Stow,-1) && w.Fishing.Hold.InSlot(0)==1 &&
                w.Fishing.Hold.Clock<15000,"First fish route");
        }

        static void BoatPull()
        {
            var t=new Trip();t.Hook();
            var old=t.hull;
            for(int i=0;i<250 && t.w.Fishing.A.Phase==RodPhase.Fighting;i++)
            {
                var p=old.Origin+V.UnitX*.10f;
                var next=new Frame(p,old.Rotation,V.UnitX*5,V.Zero,p);
                t.w.Tick(t.keys,old,next,sea);
                if(i==89) Check(t.w.Fishing.A.Tension>.4f,"No load before the surge");
                old=next;
            }
            Check(t.w.Fishing.A.Phase==RodPhase.Broken,"Moving away must load the hook");
        }

        static void TransferLiveFish()
        {
            var t=new Trip(3);var w=t.w;
            t.Hook();
            var r=w.Fishing.A;
            Check(!t.Ask(0,FishAction.Take,7) && !t.Ask(0,FishAction.Take,1),"Two rods");
            Check(t.Ask(1,FishAction.Take) && !t.Ask(2,FishAction.Take),"Contested rod");
            t.keys[0].Keys=Buttons.Brace;t.Wait(1);
            Check(w.Fishing.A.Owner==1 && w.Fishing.A.Challenger==0,"Brace veto");
            t.keys[0].Keys=0;t.Wait(1);
            w.SetPranks(false);
            Check(t.Ask(1,FishAction.Take),"Request");
            t.Wait(76);Check(w.Fishing.A.Owner==1,"Consent bypass");
            Check(t.Ask(1,FishAction.Take) && t.Ask(0,FishAction.Accept),"Pass");
            Check(w.Fishing.A.Owner==2 && w.Fishing.A.Fish==r.Fish && w.Fishing.A.Payout==r.Payout,"Hook changed");
            Check(!w.FishRequest(1,FishAction.Rack,0,r.Revision,t.hull),"Stale release");
            t.Reel(1);
            Check(!t.Ask(0,FishAction.Lift) && t.Ask(1,FishAction.Lift) && !t.Ask(1,FishAction.Lift),"Duplicate lift");
            t.Secure(0);
            Check(w.Fishing.Hold.Total==1 && w.Fishing.Hold.FirstLanding<15000,"Five minutes");
        }

        static void RecoverFishingGear()
        {
            var t=new Trip();var w=t.w;t.Hook();
            int fish=w.Fishing.A.Fish;
            Check(t.Ask(1,FishAction.Take),"Borrow");
            t.Wait(75);
            Check(w.Fishing.A.Owner==2,"Tug timeout");
            w.Leave(2);
            Check(t.Ask(0,FishAction.Take) && w.Fishing.A.Fish==fish,"Disconnect lost fish");
            w.Act(0,ActionKey.Overboard,t.hull);
            Check(w.Fishing.A.Owner==0 && !t.Ask(0,FishAction.Take),"Overboard owner");
            w.Join(3); t.Stand(1,0);
            Check(t.Ask(1,FishAction.Take),"Reclaim");
            t.Reel(1);Check(t.Ask(1,FishAction.Lift),"Recovered hook");
            t.Secure(1);
            t.PackBox(1);int rev=w.Fishing.Hold.Revision;
            w.Leave(3);w.Join(4);
            w.Crew[1].Board(new V(-.81f,0,-.35f));
            w.Act(1,ActionKey.CloseIce,t.hull);
            Check(!t.Ask(1,FishAction.Carry,-1),"Lift through closed lid");
            w.Act(1,ActionKey.OpenIce,t.hull);
            Check(w.Fishing.Hold.Carrier==0 && t.Ask(1,FishAction.Carry,-1),"Lost sealed box");
            w.Crew[1].Board(Deck.Pad(0));
            Check(!w.FishRequest(4,FishAction.Stow,-1,rev,t.hull) && t.Ask(1,FishAction.Stow,-1),"Stale stow");
            Check(w.Fishing.Hold.Total==1 && w.Fishing.Hold.StoredCents==1600,"Counting");
            int old=w.Fishing.A.Revision;
            w.Reset();t.Stand(1,0);
            Check(!w.FishRequest(4,FishAction.Take,0,old,t.hull) && w.Fishing.Hold.Total==0,"Stale reset");
        }

        static void BiteAndBreak()
        {
            var t=new Trip();var w=t.w;
            Check(t.Ask(0,FishAction.Take),"Take");
            w.Crew[0].Yaw=90;
            Check(!t.Ask(0,FishAction.Cast),"Inboard cast");
            w.Crew[0].Yaw=-90;w.Crew[0].Pitch=-80;
            Check(t.Ask(0,FishAction.Cast),"Long cast");t.Wait(150);
            Check(w.Fishing.A.Phase==RodPhase.EmptyWater,"Off school bite");
            Check(t.Ask(0,FishAction.Cast),"Retry");t.Wait(w.Fishing.A.Timer);t.Wait(w.Fishing.A.Timer);
            Check(w.Fishing.A.Phase==RodPhase.Missed,"Dip expired");
            Check(t.Ask(0,FishAction.Bait) && t.Ask(0,FishAction.Cast),"Bait");
            t.Wait(w.Fishing.A.Timer);Check(t.Ask(0,FishAction.Strike),"Strike");
            t.keys[0].Keys=Buttons.Reel;t.Wait(400);
            Check(w.Fishing.A.Phase==RodPhase.Broken && w.Fishing.A.Fish==0 && w.Fishing.Hold.Total==0,"Line break");
            Check(t.Ask(0,FishAction.Cast),"Free tackle");
        }

        static void SixRodsOneTub()
        {
            var t=new Trip(6);var w=t.w;
            for(int i=0;i<6;i++)
            {
                t.Stand(i,i);
                Check(t.Ask(i,FishAction.Take,i) && t.Ask(i,FishAction.Cast,i),"Cast rail "+i);
            }
            t.Wait(180);
            for(int i=0;i<6;i++) Check(t.Ask(i,FishAction.Strike,i),"Dip rail "+i);
            for(int k=0;k<650;k++)
            {
                for(int i=0;i<6;i++) t.keys[i].Keys=w.Fishing.At(i).Surge ? Buttons.Ease:Buttons.Reel;
                t.Wait(1);
            }
            for(int i=0;i<6;i++)
            {
                Check(t.Ask(i,FishAction.Lift,i)==(i<4),"Tub limit");
            }
            Check(!w.Fishing.CanLift && w.Fishing.Pending==4 && w.Fishing.Hold.Count==0,"Capacity reservation");
            for(int i=0;i<4;i++) t.Secure(i,i);
            Check(w.Fishing.Hold.Total==4 && w.Fishing.E.Fish!=w.Fishing.F.Fish,"Two reserved hooks");
            t.PackBox(0);w.Crew[0].Board(Deck.Pad(0));
            Check(t.Ask(0,FishAction.Stow,-1) && t.Ask(4,FishAction.Lift,4) && t.Ask(5,FishAction.Lift,5),"Resume");
            t.Secure(4,4);t.Secure(5,5);
            Check(w.Fishing.Hold.Total==6 && w.Fishing.Hold.InSlot(0)==4,"Six catches");
        }

        static void IceAndStow()
        {
            using var old=new OldPrices();
            var t=new Trip();var w=t.w;
            while(Enumerable.Range(1,7).Any(n=>new[]{20f,40f}.Any(d=>RodFish.Sort(Region.Now.Id,w.Fishing.TripSeed,n,false,d)>1)))w.Fishing.TripSeed++; // Seven mackerel, because Reel does not pump.
            t.Land();t.Wait(12000);t.Land();
            Check(w.Fishing.Hold.CurrentCents==4500,"Separate ages");
            w.Crew[1].Board(new V(-.81f,0,-.35f));
            w.Act(1,ActionKey.CloseIce,t.hull);
            Check(!t.Ask(1,FishAction.Ice,-1),"Closed chest");
            t.PackBox(1);t.Wait(24001);
            Check(w.Fishing.Hold.CurrentCents==4500,"Ice did not preserve grades");
            Check(!t.Ask(1,FishAction.Stow,-1),"Remote pad");
            for(int j=0;j<6;j++)
            {
                if(j>0) {t.Land();t.PackBox(1);}
                w.Crew[1].Board(Deck.Pad(j));
                Check(t.Ask(1,FishAction.Stow,-1) && !t.Ask(1,FishAction.Stow,-1),"Duplicate box");
            }
            Check(w.Fishing.Hold.Total==7 && w.Fishing.Hold.StoredCents==17000 && !w.Fishing.Hold.Room,"Six latched boxes");
            Check(t.Ask(0,FishAction.Take) && !t.Ask(0,FishAction.Cast),"Seventh box");
        }
    }
}
