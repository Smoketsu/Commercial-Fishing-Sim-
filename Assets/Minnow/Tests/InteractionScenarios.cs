using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static bool Hands(Trip t,int i,HandAction a,int seq,int n=0)
        {
            var r=t.w.Fishing.At(n);
            var s=t.w.Crew[i];
            return t.w.HandRequest(s.Id,a,seq,s.Revision,n,r.Revision,r.Fish,t.hull);
        }
        static void Aim(Trip t,int i,V p,float yaw,float pitch=0)
        {
            t.w.Crew[i].Board(p);
            t.keys[i].Yaw=t.w.Crew[i].Yaw=yaw;
            t.keys[i].Pitch=t.w.Crew[i].Pitch=pitch;
        }
        static Rod LoadFish(ulong owner,int id=91)=>new Rod{Phase=RodPhase.Held,Owner=owner,Revision=8,Fish=id};
        static void Toss(Trip t,int i=0,int n=0,int wait=0)
        {
            Check(Hands(t,i,HandAction.Wind,10,n),"Wind");
            t.Wait(wait);
            Check(Hands(t,i,HandAction.Release,11,n),"Release");
            Check(!Hands(t,i,HandAction.Release,11,n) && !Hands(t,i,HandAction.Wind,9,n),"Duplicate or stale");
        }
        static void ChestEdges()
        {
            foreach(var p in new[]{new V(-1.64f,0,-1.30f),new V(-.36f,0,-.35f),new V(-.81f,0,-.35f),new V(-1.79f,0,.56f)})
            {
                Check(!Deck.Blocked(p,1.78f,0) && Deck.Nearby(p,Mode.Deck,0)==Fixture.Ice && Fishery.AtIce(p),"Accessible edge "+p);
                var t=new Trip();t.w.Crew[0].Board(p);t.w.Fishing.A=LoadFish(1);
                t.w.Act(0,ActionKey.OpenIce,t.hull);
                Check(t.Ask(0,FishAction.Deposit) && !t.Ask(0,FishAction.Deposit),"Edge deposit");
            }
            foreach(var p in new[]{new V(-2.32f,0,-.35f),new V(-1,0,1.01f),new V(-1.64f,0,-.35f)})
                Check(!Fishery.AtIce(p) && Deck.Nearby(p,Mode.Deck,0)!=Fixture.Ice,"Blocked edge");
        }
        static void SharedGloves()
        {
            var t=new Trip();var w=t.w;
            for(int i=0;i<2;i++)
            {
                Check(!Hands(t,i,HandAction.Equip,1),"Remote gloves");
                Aim(t,i,new V(-.79f,0,-.34f),-16,33);
                Check(Hands(t,i,HandAction.Equip,2) && !Hands(t,i,HandAction.Equip,2) && w.Crew[i].Gloves==1,"Supply");
            }
            Check(Hands(t,1,HandAction.Return,3) && !Hands(t,1,HandAction.Return,4),"Return");
            var seat=w.ReleaseSeat(1);
            Check(w.Join(5)==0 && w.Crew[0].Gloves==0 && seat.Gloves==1 && seat.Hands==HandPose.Idle,"Equipment leaked");
            seat.Id=6;w.Crew[w.Join(6)]=seat;
            Check(w.Crew[w.Find(6)].Gloves==1,"Reconnect");
            w.Reset();
            Check(w.Crew[w.Find(6)].Gloves==0,"Trip reset");
        }
        static Trip PassTrial(bool gloves=false)
        {
            var t=new Trip(3);var w=t.w;
            Aim(t,0,new V(-1.45f,0,-3.5f),90);
            Aim(t,1,new V(1.45f,0,-3.5f),-90);
            Aim(t,2,new V(1.45f,0,-3.5f),-90);
            w.Crew[1].Gloves=(byte)(gloves ? 1:0);
            w.Fishing.A=LoadFish(1);
            Check(Hands(t,1,HandAction.Raise,1),"Ready");
            Toss(t);
            return t;
        }
        static void GloveWindow()
        {
            foreach(bool gloves in new[]{false,true})
            {
                var clean=PassTrial(gloves);clean.Wait(26);
                Check(clean.w.Fishing.A.Owner==2 && clean.w.Fishing.A.Fish==91,"Clean pass "+clean.w.Fishing.A.Phase+" "+clean.w.Fishing.A.Point+" "+clean.w.Crew[1].Hands+" "+clean.w.Fishing.Event(0));
                for(int early=1;early<=10;early++)
                {
                    var t=PassTrial(gloves);t.Wait(17-early);
                    Check(Hands(t,1,HandAction.Lower,2),"Lower");
                    t.Wait(25);
                    Check((t.w.Fishing.A.Owner==2)==(gloves && early<=Watch.GraceTicks),"Grace "+gloves+" early "+early);
                }
                var blocked=PassTrial(gloves);
                blocked.w.Crew[1].Pos=new V(-1,0,1.4f);
                blocked.w.Crew[1].Yaw=blocked.keys[1].Yaw=180;
                blocked.w.Fishing.A.Point=blocked.hull.World(new V(-1,1.25f,.72f));
                blocked.Wait(40);
                Check(blocked.w.Fishing.A.Owner==0,"Cabin wall");
            }
        }
        static void PassSafety()
        {
            var t=PassTrial();var w=t.w;
            Check(Hands(t,2,HandAction.Raise,1),"Second contender");
            w.Leave(1);
            t.Wait(30);
            Check(w.Fishing.A.Owner==2 && w.Fishing.Pending==1 && w.Fishing.A.Fish==91 &&
                !Hands(t,1,HandAction.Release,2),"Single winner, fresh press");
            Check(Hands(t,1,HandAction.Wind,3) && t.Ask(1,FishAction.DropFish) &&
                !Hands(t,1,HandAction.Release,4) && w.Fishing.A.Phase==RodPhase.Loose,"Drop cancels");
            var lost=PassTrial(true);
            lost.w.Act(1,ActionKey.Overboard,lost.hull);
            lost.Wait(150);
            Check(lost.w.Fishing.A.Owner==0 && lost.w.Fishing.A.Phase!=RodPhase.Thrown,"Overboard");
            var cancel=PassTrial(true);
            Check(Hands(cancel,1,HandAction.Lower,2) && Hands(cancel,1,HandAction.Cancel,3),"Cancel");
            cancel.Wait(26);Check(cancel.w.Fishing.A.Owner==0,"Cancelled catch");
            var before=new Trip();before.w.Fishing.A=LoadFish(1);
            Check(Hands(before,0,HandAction.Wind,1),"Wind");
            before.w.Leave(1);
            Check(before.w.Fishing.A.Phase==RodPhase.Loose && before.w.Fishing.Pending==1,"Disconnect before launch");
        }
        static Trip ToIce(float x=-1.64f,float pitch=-2)
        {
            var t=new Trip(3);var w=t.w;
            w.IceOpen=true;t.Wait(24);
            Aim(t,0,new V(x,0,-3.43f),0,pitch);
            Aim(t,1,new V(-.8f,0,-.35f),0);
            w.Fishing.A=LoadFish(1);
            Toss(t);
            return t;
        }
        // sort: what the fish are, see RodFish.Sort.
        static void SeedTray(Trip t,int count,int sort=0)
        {
            for(int i=0;i<count;i++)
            {
                t.w.Fishing.F=LoadFish(2,201+i);t.w.Fishing.F.Sort=sort;
                Check(t.Ask(1,FishAction.Deposit,5),"Preload via hand delivery");
            }
        }
        static void ExposureSurvivesThrow()
        {
            using var old=new OldPrices();
            var t=new Trip();var w=t.w;
            t.Hook();t.Reel(0);
            int air=w.Fishing.Hold.Clock;
            Check(t.Ask(0,FishAction.Lift),"lift");
            t.Wait(48);
            Check(t.Ask(0,FishAction.GrabFish),"grab");
            w.IceOpen=true;
            Aim(t,0,new V(-1.64f,0,-3.43f),0,-2);
            Aim(t,1,new V(-.8f,0,-.35f),0);
            t.Wait(24);
            w.Fishing.Hold.Clock=air+11999;
            Toss(t);t.Wait(60);
            Check(w.Fishing.Hold.Total==1 && w.Fishing.Hold.CurrentCents==2000,"first air survives throw");
            w.Fishing.Hold.Clock=air+24000;
            Check(w.Fishing.Hold.CurrentCents==1250,"eight minute threshold");
        }

        static void ReservedThrows()
        {
            using var old=new OldPrices();
            var t=ToIce();var w=t.w;
            SeedTray(t,3);
            w.Fishing.D=new Rod{Phase=RodPhase.Alongside,Fish=98,Owner=3};
            t.Stand(2,3);
            Check(!w.Fishing.CanLift && !t.Ask(2,FishAction.Lift,3) && !t.Ask(1,FishAction.Ice,-1),"Pending capacity");
            t.Wait(60);
            Check(w.Fishing.Pending==0 && w.Fishing.Hold.Count==4 && t.Ask(1,FishAction.Ice,-1),"Fourth arrival");
            var pair=ToIce();w=pair.w;
            SeedTray(pair,2);
            Aim(pair,2,new V(-1.58f,0,-3.43f),0,-2);
            w.Fishing.B=LoadFish(3,92);Toss(pair,2,1);
            for(int i=0;i<60;i++)
            {
                pair.Wait(1);
                Check(w.Fishing.Hold.Count!=3 && w.Fishing.Pending+w.Fishing.Hold.Count==4,"Same-tick reservations");
            }
            Check(w.Fishing.Hold.Count==4 && w.Fishing.Hold.CurrentCents==10000 && t.w.Fishing.Hold.StoredCents==0,"Two arrivals");
            var mouth=ToIce();
            Aim(mouth,1,new V(-.92f,0,-.68f),-90,26);
            Check(Hands(mouth,1,HandAction.Raise,1),"Ready at mouth");
            mouth.Wait(60);
            Check(mouth.w.Fishing.A.Owner==2 && mouth.w.Fishing.Hold.Count==0 && mouth.Ask(1,FishAction.Deposit),"Intercept before ice");
        }
        static void WorkingHands()
        {
            var t=new Trip();var w=t.w;
            int seq=0;
            bool Arm()=>Hands(t,0,HandAction.Raise,++seq);
            foreach(Mode m in new[]{Mode.Air,Mode.Swim,Mode.Towed,Mode.Ghost,Mode.Climbing,Mode.Down,Mode.Held,Mode.Helm})
            {
                w.Crew[0].Mode=m;
                Check(!Arm(),"Catch while "+m);
            }
            w.Crew[0].Board(Deck.Spawn(0));
            w.Crew[0].Partner=2;Check(!Arm(),"Grip");w.Crew[0].Partner=0;
            w.Box.Owner=1;Check(!Arm(),"Tote");w.Box.Owner=0;
            w.Line.User=1;Check(!Arm(),"Ring");w.Line.User=0;
            w.Fishing.Hold.Carrier=1;Check(!Arm(),"Box");w.Fishing.Hold.Carrier=0;
            w.Fishing.B.Owner=1;Check(!Arm(),"Rod");w.Fishing.B.Owner=0;
            w.Fishing.B.Challenger=1;Check(!Arm(),"Tug");w.Fishing.B.Challenger=0;
            w.Crew[0].Board(new V(1.6f,0,-4.9f));
            w.Line.State=RingMode.Attached;Check(!Arm(),"Haul");w.Line=default;
            Aim(t,0,new V(0,0,-3),180);
            w.Crew[1].Pos=new V(0,0,-4);w.Crew[1].KnockDown();
            Check(!Arm(),"Rescue must win");
            w.Crew[1].Board(Deck.Spawn(1));
            Check(Arm(),"Free hands");
            w.Fishing.A=LoadFish(1);
            Check(Hands(t,0,HandAction.Wind,++seq),"Wind");
            int actor=w.Crew[0].Revision;
            Check(!w.HandRequest(1,HandAction.Release,++seq,actor,0,8,92,t.hull) &&
                  !w.HandRequest(1,HandAction.Release,++seq,actor,0,7,91,t.hull) &&
                  !w.HandRequest(2,HandAction.Release,1,w.Crew[1].Revision,0,8,91,t.hull),"Bad release");
            Check(Hands(t,0,HandAction.Cancel,++seq) && !Hands(t,0,HandAction.Release,++seq),"Focus loss");
        }
        static void RelayFromHook()
        {
            var t=new Trip(3);var w=t.w;w.SetPranks(false);
            t.Hook();t.Reel(0);
            int id=w.Fishing.A.Fish;
            Check(t.Ask(0,FishAction.Lift),"Landing");
            t.Wait(56);
            int age=w.Fishing.A.Timer;
            Check(t.Ask(0,FishAction.GrabFish),"Pickup");
            Aim(t,0,new V(-1.45f,0,-3.5f),90);
            Aim(t,1,new V(1.45f,0,-3.5f),-90);
            Aim(t,2,new V(-.8f,0,-.35f),-90);
            w.Act(2,ActionKey.OpenIce,t.hull);
            Check(Hands(t,1,HandAction.Raise,1),"Ready");
            Toss(t);t.Wait(25);
            Check(w.Fishing.A.Owner==2 && w.Fishing.A.Fish==id && t.Ask(1,FishAction.DropFish),"Pass");
            Check(w.Fishing.A.Timer==age && t.Ask(1,FishAction.GrabFish),"Loose timer retained");
            V d=IceStation.Tray-w.Crew[1].Pos;
            t.keys[1].Yaw=MathF.Atan2(d.X,d.Z)*180/MathF.PI;t.keys[1].Pitch=6.8f;
            Toss(t,1,0,35);t.Wait(60);
            Check(w.Fishing.Hold.Count==1 && w.Fishing.Hold.FirstLanding>0 && w.Fishing.Pending==0 &&
                !t.Ask(1,FishAction.Deposit) && !t.Ask(1,FishAction.GrabFish),"Hook to tray once");
            t.PackBox(2);
            w.Crew[2].Board(Deck.Pad(0));
            Check(t.Ask(2,FishAction.Stow,-1) && !t.Ask(2,FishAction.Stow,-1) &&
                w.Fishing.Hold.BatchCents(0)==1600 && w.Fishing.Hold.Total==1,"Latch once");
        }
        static void PassSettlement()
        {
            using var old=new OldPrices();
            foreach(bool sink in new[]{true,false})
            {
                var p=Staff(2);Check(p.Depart(1,p.Book.Revision),"Depart");
                var t=ToIce();var w=t.w;
                SeedTray(t,1);
                ReturnToBuyer(p);
                int gen=p.Book.Generation,lines=p.Book.Lines;
                Check(sink ? p.Tick(w.Fishing,Loss.Flood):p.Bell(1,gen,lines,Dock(),w.Fishing),"End in flight");
                Check(!p.Bell(1,gen,lines,Dock(),w.Fishing) && !p.Tick(w.Fishing,Loss.Flood) &&
                    p.Book.Last.Uncollected==1 && p.Book.Last.Deposited==1 &&
                    p.Book.Banked==(sink ? 0:25),"Count in flight exactly once");
                w.Reset();t.Wait(50);
                Check(w.Fishing.Pending==0 && w.Fishing.Hold.Total==0,"No carry over");
            }
        }
        static void HardMiss()
        {
            for(int fixture=0;fixture<4;fixture++)
            {
                var t=ToIce(fixture==1 ? -1.33f:-1.64f);
                var w=t.w;
                if(fixture==0) {t.Wait(7);w.Act(1,ActionKey.CloseIce,t.hull);}
                if(fixture==2) {w.IceOpen=false;w.Fishing.Lid=0;}
                if(fixture==3) w.Fishing.Hold.Slots=6;
                t.Wait(150);
                Check(w.Fishing.Hold.Total==0 && w.Fishing.A.Phase!=RodPhase.Thrown,"Rim or closing lid");
            }
            var seaPass=new Trip();
            seaPass.w.Fishing.A=LoadFish(1);
            Toss(seaPass,wait:35);seaPass.Wait(180);
            Check(seaPass.w.Fishing.Hold.Escaped==1 && seaPass.w.Fishing.Pending==0,"Single sea loss");
            var gone=ToIce();gone.w.Reset();gone.Wait(70);
            Check(gone.w.Fishing.Hold.Total==0 && gone.w.Fishing.Pending==0,"Reset in flight");
        }
    }
}
