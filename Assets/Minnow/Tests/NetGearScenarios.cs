using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Sailor AtWinch(ulong id)=>new Sailor{Id=id,Mode=Mode.Deck,Pos=new V(-.78f,0,-4.12f),Yaw=239,Pitch=44};
        public static void WinchAuthority()
        {
            var watch=new Watch();
            int i=watch.Join(1),j=watch.Join(2);
            watch.Crew[i]=AtWinch(1);watch.Crew[j]=AtWinch(2);
            Check(!watch.NetRequest(1,NetOrder.Claim,0),"no kit in normal trial");
            watch.FitNet(true);
            var rig=watch.NetRig;
            bool Order(ulong id,NetOrder order)=>watch.NetRequest(id,order,rig.Revision);
            watch.Crew[i].Yaw=0;
            Check(!Order(1,NetOrder.Claim),"behind operator");
            watch.Crew[i]=AtWinch(1);
            watch.Box.Owner=1;
            Check(!Order(1,NetOrder.Claim),"occupied hands");
            watch.Box.Owner=0;
            Check(Order(1,NetOrder.Claim) && !Order(2,NetOrder.Claim),"exclusive console");
            int old=rig.Revision;
            Check(Order(1,NetOrder.Pay) && !Order(2,NetOrder.Recover),"direction interlock");
            var input=new Command[6];
            input[i]=new Command{Seq=1,Yaw=239,Pitch=44,Keys=Buttons.Reel};
            input[j]=new Command{Seq=1,Yaw=239,Pitch=44};
            for(int n=0;n<100;n++)watch.Tick(input,Pose(n),Pose(n+1),sea);
            Check(rig.Length>3 && rig.Count>=2,"live Watch tick feeds");
            Check(Order(2,NetOrder.Stop) && rig.Speed==0 && rig.Owner==0,"crew stop");
            Check(!watch.NetRequest(1,NetOrder.Pay,old) && !Order(1,NetOrder.Pay),"no stale restart");
            Check(Order(2,NetOrder.ResetStop) && rig.Drive==NetDrive.Brake,"reset leaves brake set");
            Check(Order(2,NetOrder.Recover),"fresh reverse");
            watch.Leave(2);
            Check(rig.Owner==0 && rig.Drive==NetDrive.Brake && rig.Speed==0,"disconnect");
            Check(Order(1,NetOrder.Stop) && Order(1,NetOrder.Cut) && rig.Drive==NetDrive.Cut,"guarded cut");
            Check(rig.Reaction==V.Zero && rig.Count==0 && !Order(1,NetOrder.Claim),"load gone");
            watch.Reset();
            Check(rig.Drive==NetDrive.Brake && rig.Count==0,"reset kit");
        }
        public static void NetDeployment()
        {
            var rig=new NetGear();
            Sailor s=AtWinch(1);
            bool Order(NetOrder order)=>rig.Request(s,true,order,rig.Revision);
            Check(Order(NetOrder.Claim) && Order(NetOrder.Pay),"claim");
            var cmd=new Command{Seq=1,Keys=Buttons.Reel};
            for(int i=0;i<2300;i++)
            {
                rig.Step(Pose(i),sea,s,true,cmd);
                Check(rig.Load<=5201 && rig.Count<=37,"bounded reaction");
                for(int n=0;n<rig.Count;n++)
                {
                    Check(rig.Lead(n).Y<rig.Top(n).Y && V.Distance(rig.Lead(n),rig.Top(n))<5.1f,"wet panel");
                    if(n>0)Check(rig.Released(n)>rig.Released(n-1),"panel age");
                }
                if(i==450)Check(rig.Top(0).Y-rig.Lead(0).Y>4 && rig.Top(rig.Count-1).Y-rig.Lead(rig.Count-1).Y<2,"sinking front");
            }
            Check(rig.Length==110 && rig.Drive==NetDrive.Brake && rig.Count==37,"drum limit");
            Check(Order(NetOrder.Recover),"recover");
            cmd.Keys|=Buttons.Sprint;
            var f=Pose(2300); f=new Frame(f.Origin,f.Rotation,V.Zero,V.Zero,f.Centre);
            for(int i=0;i<7500 && rig.Count>0;i++)rig.Step(f,sea,s,true,cmd);
            Check(rig.Length==0 && rig.Speed==0 && rig.Reaction==V.Zero,"empty recovery "+rig.Length);
            Check(Order(NetOrder.Pay),"redeploy");
            cmd.Keys=Buttons.Reel;
            rig.Step(f,sea,s,true,cmd);
            rig.Step(f,sea,s,true,default);
            Check(rig.Drive==NetDrive.Brake,"lost input");
            s.Pos=Deck.Landing;
            rig.Step(f,sea,s,true,cmd);
            Check(rig.Owner==0,"left console");
        }
        public static void NetBreakaway()
        {
            var s=AtWinch(1);
            NetGear rig=new NetGear();
            var cmd=new Command{Seq=1,Keys=Buttons.Reel};
            Check(rig.Request(s,true,NetOrder.Claim,0) && rig.Request(s,true,NetOrder.Pay,1),"start");
            for(int i=0;i<240;i++)rig.Step(Pose(i),sea,s,true,cmd);
            Check(rig.Request(s,true,NetOrder.Brake,1),"brake during first acknowledgement");
            float held=rig.Length;
            bool yielded=false;
            float aft=0;
            for(int i=0;i<350;i++)
            {
                V origin=new V(0,.8f,9.6f+.125f*i);
                var hull=new Frame(origin,Quaternion.Identity,new V(0,0,6.25f),V.Zero,origin);
                rig.Step(hull,sea,s,true,cmd);
                yielded|=rig.Relief;
                aft=MathF.Min(aft,rig.Reaction.Z);
                Check(rig.Load<=5201 && rig.Drive==NetDrive.Brake && rig.Speed==0,"brake keeps motor stopped");
            }
            Check(aft< -100 && yielded && rig.Length>held,"surge must pull aft and slip");
            Check(!rig.Request(s,true,NetOrder.Cut,rig.Revision),"unguarded cut");
            Check(rig.Request(s,true,NetOrder.Stop,rig.Revision),"stop under load");
            Check(rig.Request(s,true,NetOrder.Cut,rig.Revision),"cut under load");
            rig.Step(Pose(0),sea,s,true,cmd);
            Check(rig.Load==0 && rig.Count==0 && rig.Drive==NetDrive.Cut,"no ghost force");
        }

        public static void NetClearance()
        {
            var watch=new Watch();int i=watch.Join(1);
            watch.FitNet(true);
            for(int n=1;n<=2;n++)
            {
                watch.Crew[i].Board(Deck.Casting(n));
                Check(!watch.FishRequest(1,FishAction.Take,n,watch.Fishing.At(n).Revision,Pose(0)),"masked rail");
            }
            for(int n=0;n<6;n++)Check(!NetGear.Blocked(Deck.Spawn(n),1.78f) && !NetGear.Blocked(Deck.Pad(n),1.78f),"pads and spawns");
            Check(!NetGear.Blocked(Deck.Landing,1.78f) && !NetGear.Blocked(Deck.Hatch,1.78f),"rescue and service");
            var a=AtWinch(1);var b=a;
            var cmd=new Command{X=-1};
            for(int t=0;t<20;t++)
            {
                Motor.Step(ref a,cmd,Pose(t),Pose(t+1),sea,0,false,true);
                Motor.Step(ref b,cmd,Pose(t),Pose(t+1),sea,0);
            }
            Check(!NetGear.Blocked(a.Pos,a.Height) && b.Pos.X<a.Pos.X-.3f,"practice-only collisions");
        }
    }
}
