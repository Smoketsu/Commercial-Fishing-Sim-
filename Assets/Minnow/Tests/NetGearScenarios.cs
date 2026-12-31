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
        // One press, then the button stays down through waves, lost packets and a swimmer. The haul has to go on each time.
        static void NetHeldButton()
        {
            var s=AtWinch(1);var rig=new NetGear();
            var pay=new Command{Seq=1,Keys=Buttons.Reel};var haul=new Command{Seq=1,Keys=Buttons.Reel|Buttons.Sprint};var up=new Command{Seq=1};
            void Run(Command c,int ticks){while(ticks-->0)rig.Step(Level,sea,s,true,c);}
            bool Order(NetOrder o)=>rig.Request(s,true,o,rig.Revision);
            Check(Order(NetOrder.Claim),"claim");
            Run(pay,20);Check(rig.Drive==NetDrive.Brake,"a button held since before the claim starts nothing");
            Run(up,1);Run(pay,600);Check(rig.Drive==NetDrive.Paying && rig.Length>20,"held button pays out");
            Run(haul,2);Check(rig.Drive==NetDrive.Recovering,"Shift added later hauls");
            Run(default,10);Check(rig.Drive==NetDrive.Brake,"no packets, no power");
            Run(haul,2);Check(rig.Drive==NetDrive.Recovering,"packets again");
            rig.Lock(true);Run(haul,5);Check(rig.Drive==NetDrive.Brake,"brake for a swimmer");
            rig.Lock(false);Run(haul,2);Check(rig.Drive==NetDrive.Recovering,"swimmer aboard");
            // A surge pulls the net off the drum. The motor waits, and hauls on after it.
            float speed=0;V at=Level.Origin;bool slipped=false;
            for(int i=0;i<300;i++)
            {
                speed=i<150?6.25f:0;at+=new V(0,0,speed*Motor.Dt);
                rig.Step(new Frame(at,Quaternion.Identity,new V(0,0,speed),V.Zero,at),sea,s,true,haul);
                slipped|=rig.Relief;
                Check(rig.Drive==NetDrive.Recovering && (!rig.Relief || rig.Speed==0),"hauling through a surge");
            }
            Check(slipped && rig.Speed<-.3f,"moving again after the surge");
            Run(pay,20);Check(rig.Drive==NetDrive.Brake,"letting go of Shift first never pays out");
            Run(up,1);Run(haul,5);Check(Order(NetOrder.Brake),"brake");
            Run(haul,20);Check(rig.Drive==NetDrive.Brake,"a brake by hand needs a fresh press");
            Run(up,1);Run(haul,5);Check(rig.Drive==NetDrive.Recovering,"fresh press");
            rig.Step(Level,sea,s,true,new Command{Seq=1,Keys=haul.Keys|Buttons.Ease});Run(haul,20);Check(rig.Drive==NetDrive.Brake,"right button brakes too");
            // A brake by hand counts too while something else holds the winch: a swimmer or a power cut, or packets that stay away.
            foreach(bool lost in new[]{false,true})foreach(bool mouse in new[]{false,true}) // lost: packets. mouse: the brake comes with the held keys. Otherwise as an order.
            {
                if(lost && mouse)continue; // Nothing arrives then.
                Run(up,1);Run(haul,5);Check(rig.Drive==NetDrive.Recovering,"hauling");
                rig.Lock(!lost);Run(lost?default:haul,10);Check(rig.Drive==NetDrive.Brake,"held up");
                if(mouse)Run(new Command{Seq=1,Keys=haul.Keys|Buttons.Ease},3);else Check(Order(NetOrder.Brake),"the brake is heard");
                rig.Lock(false);Run(haul,20);Check(rig.Drive==NetDrive.Brake,$"stays braked, lost {lost}, mouse {mouse}");
            }
            // A guest orders the haul and brakes before seeing that it began. A power cut comes in between, so the brake is two revisions late.
            Run(up,1);int old=rig.Revision;          // old: what the guest saw last.
            Check(rig.Request(s,true,NetOrder.Recover,old),"order");rig.Lock(true);Check(rig.Revision==old+2,"two steps on");
            Check(rig.Request(s,true,NetOrder.Brake,old,1),"the late brake is heard");rig.Lock(false);Run(haul,20);Check(rig.Drive==NetDrive.Brake,"and stays on");
            Check(Order(NetOrder.Release) && Order(NetOrder.Claim) && !rig.Request(s,true,NetOrder.Brake,old),"but not one from an earlier turn at the winch");
            // The order to haul can overtake the keys it belongs to. Letting go of Shift alone still never pays out.
            Run(up,1);Check(Order(NetOrder.Recover),"order");Run(up,2);Run(haul,20);Check(rig.Drive==NetDrive.Recovering,"hauling after late keys");
            Run(pay,20);Check(rig.Drive==NetDrive.Brake,"late keys never pay out");
            // Inputs and orders reach the host apart, so each order carries the guest's newest input number.
            void Send(Command c,int n,int ticks=2){c.Seq=n;Run(c,ticks);} // n: number of this input.
            bool Late(int revision,int n)=>rig.Request(s,true,NetOrder.Brake,revision,n);
            // The guest lets go and presses again. Both inputs overtake the brake order, which must not end the new press.
            Send(up,100);Send(haul,101,20);old=rig.Revision;Send(up,103);Send(haul,104);Check(rig.Drive==NetDrive.Recovering,"the new press hauls");
            Check(!Late(old,102),"the old brake is too late");Send(haul,105,20);Check(rig.Drive==NetDrive.Recovering,"and hauls on");
            // The other way round: the brake order overtakes the inputs before it, with a button that was up and went down again.
            Send(up,120);Send(haul,121);Check(rig.Drive==NetDrive.Recovering && Late(rig.Revision,125),"the brake comes first");
            Send(up,122);Send(haul,123,20);Check(rig.Drive==NetDrive.Brake,"inputs from before the brake start nothing");
            Send(up,125,1);Send(haul,126);Check(rig.Drive==NetDrive.Recovering,"the next press does");
            // Raising the hands for a pass uses the same button, so it can't take the winch away.
            var w=new Watch();int slot=w.Join(1);w.FitNet(true);w.Crew[slot]=AtWinch(1);
            Check(w.NetRequest(1,NetOrder.Claim,0) && !w.HandRequest(1,HandAction.Raise,1,w.Crew[slot].Revision,0,0,0,Level) && w.Crew[slot].Hands==HandPose.Idle,"hands stay on the winch");
        }
        public static void NetBreakaway()
        {
            // Apply the same surge to a braked motor and an emergency-stopped one.
            NetSurge(false);
            NetSurge(true);
        }
        static void NetSurge(bool stopped)
        {
            var s=AtWinch(1);
            NetGear rig=new NetGear();
            var cmd=new Command{Seq=1,Keys=Buttons.Reel};
            Check(rig.Request(s,true,NetOrder.Claim,0) && rig.Request(s,true,NetOrder.Pay,1),"start");
            for(int i=0;i<240;i++)rig.Step(Pose(i),sea,s,true,cmd);
            Check(rig.Request(s,true,NetOrder.Brake,1),"brake during first acknowledgement");
            if(stopped)Check(rig.Request(s,true,NetOrder.Stop,rig.Revision),"emergency stop before surge");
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
                Check(rig.Load<=5201 && rig.Drive==(stopped ? NetDrive.Stopped : NetDrive.Brake) &&
                    rig.Speed==0 && rig.Owner==(stopped ? 0UL:1UL),"passive slip without motor restart");
            }
            Check(aft< -100 && yielded && rig.Length>held,"surge must pull aft and slip");
            if(!stopped)
            {
                Check(!rig.Request(s,true,NetOrder.Cut,rig.Revision),"unguarded cut");
                Check(rig.Request(s,true,NetOrder.Stop,rig.Revision),"stop under load");
            }
            Check(rig.Request(s,true,NetOrder.Cut,rig.Revision),"cut under load");
            rig.Step(Pose(0),sea,s,true,cmd);
            Check(rig.Load==0 && rig.Count==0 && rig.Drive==NetDrive.Cut,"no ghost force");
        }

        public static void WinchRescue()
        {
            foreach(Mode mode in new[]{Mode.Air,Mode.Stagger,Mode.Down,Mode.Deck})
            {
                var w=Pair();w.FitNet(true);
                var rig=w.NetRig;
                w.Crew[0]=AtWinch(1);
                Check(w.NetRequest(1,NetOrder.Claim,0) && w.NetRequest(1,NetOrder.Pay,1),"start winch");
                rig.Step(Level,sea,w.Crew[0],true,new Command{Seq=1,Keys=Buttons.Reel});
                Check(rig.Speed>0,"motor running");
                w.Crew[0].Yaw=150;
                ref var mate=ref w.Crew[1];
                mate.Board(Deck.Landing);
                mate.Mode=mode;
                if(mode==Mode.Air)
                {
                    mate.Pos=Level.World(new V(0,-.1f,-5.62f));
                    mate.Velocity=-V.UnitY;
                }
                int old=rig.Revision;
                bool caught=Do(w,CrewAction.Grab);
                Check(rig.Owner==0 && rig.Drive==NetDrive.Brake && rig.Speed==0,"brake on rescue press");
                Check(!w.NetRequest(1,NetOrder.Pay,old),"stale payout");
                if(mode==Mode.Deck)
                {
                    Check(!caught && mate.Partner==0,"missed rescue became a prank");
                    continue;
                }
                Check(caught && mate.Mode==Mode.Held && mate.Rescue!=0,"catch "+mode);
                w.Crew[0].Yaw=239;
                Run(w,22);
                Check(Do(w,CrewAction.Release) && mate.Mode==Mode.Deck &&
                    !NetGear.Blocked(mate.Pos,mate.Height),"safe set-down near drum");
            }
        }
        public static void NetHelmRelease()
        {
            for(int n=0;n<3;n++)
            {
                var w=Pair();w.FitNet(true);
                w.Crew[1].Board(Deck.Pilot);
                w.Act(1,ActionKey.Use,Level);
                Check(w.Pilot==2,"guest takes helm");
                w.Throttle=n==1 ? -.4f:.39f;w.Rudder=.6f;w.Risk.Auto=1;
                w.Leave(1);
                Check(w.Throttle!=0 && w.Pilot==2,"deckhand loss must not clear pilot");
                if(n==0)w.Act(1,ActionKey.Use,Level);
                if(n==1)w.Leave(2);
                if(n==2)w.Act(1,ActionKey.Overboard,Level);
                Check(w.Pilot==0 && w.Throttle==0 && w.Rudder==0 && w.Risk.Auto==0,"empty helm "+n);
            }
        }
        public static void NetMarkerReturn()
        {
            var rig=new NetGear();
            var s=AtWinch(1);
            bool Order(NetOrder o)=>rig.Request(s,true,o,rig.Revision);
            var pay=new Command{Seq=1,Keys=Buttons.Reel};
            var haul=new Command{Seq=1,Keys=Buttons.Sprint|Buttons.Reel};
            Check(Order(NetOrder.Claim) && Order(NetOrder.Pay),"start stationary");
            for(int i=0;i<3000;i++)
            {
                rig.Step(Level,sea,s,true,pay);
                Check(rig.ReturnTicks==0,"false marker at rest");
                if(rig.Length>6)Check(rig.Piled,"stationary pile invisible");
            }
            Check(rig.Length==110 && Order(NetOrder.Recover),"full pile recoverable");
            for(int i=0;i<5000 && rig.Count>0;i++)rig.Step(Level,sea,s,true,haul);
            Check(!rig.Piled && rig.Count==0 && Order(NetOrder.Pay),"clear and redeploy");
            float distance=0;
            const float radius=15.5f;
            int window=0;
            for(int i=0;i<3000;i++)
            {
                float speed=distance>2*MathF.PI*radius-6 ? .6f:2.3f;
                distance+=Motor.Dt*speed;
                float a=distance/radius;
                var p=new V(radius*(MathF.Cos(a)-1),.8f,radius*MathF.Sin(a));
                var f=new Frame(p,Quaternion.CreateFromAxisAngle(V.UnitY,-a),
                    new V(-MathF.Sin(a),0,MathF.Cos(a))*speed,new V(0,-speed/radius,0),p);
                rig.Step(f,sea,s,true,pay);
                Check(!rig.Piled,"false pile on port turn");
                if(rig.ReturnTicks==50)window++;
            }
            Check(window>=300 && window<=335,"slow approach pickup window "+window);
            rig.Reset();
            Check(!rig.Piled && rig.ReturnTicks==0,"reset marker");
        }

        static void WinchFeedback()
        {
            var m=new WinchMotion();
            var arms=new Oilskins();
            foreach(int direction in new[]{1,-1,0})
            {
                for(int n=0;n<60;n++)
                {
                    m.Step(.02f,2*direction,4100,true);
                    arms.Begin();
                    for(int side=-1;side<=1;side+=2)
                    {
                        var axis=new V(-MathF.Sin(m.Angle*.017453293f),MathF.Cos(m.Angle*.017453293f),0);
                        var hand=WinchMotion.Grip(side,new V(-.18f,-.46f,.53f),new V(.1f,-.38f,.54f),
                            axis,V.UnitZ,Math.Min(1,n/12f));
                        var elbow=SeaMotion.Bend(side,hand.Wrist,0,out var shoulder);
                        arms.Arm(side,shoulder,elbow,hand);
                    }
                    arms.FinishPair();
                    for(int j=0;j<arms.Used;j++)Check(arms.Points[j].Length()<2,"finite winch glove");
                }
                Check(m.Strain>.75f && m.Slip>.9f && Math.Abs(m.Angle)<=27,"visible load");
                Check(direction==0 ? Math.Abs(m.Angle)<.01f && m.Motor<.01f :
                    m.Angle*direction< -18,"lever follows drive independently of slip");
            }
        }

        static void NetPairCycle()
        {
            var w=Pair();w.FitNet(true);
            w.Crew[0].Board(Deck.Pilot);w.Act(0,ActionKey.Use,Level);
            w.Crew[1].Board(NetDrill.Feet);
            var drill=new NetDrill();
            var rig=w.NetRig;
            var commands=new Command[6];
            var old=Level;
            float speed=0,heading=0;
            var position=Level.Origin;
            bool spread=false;
            for(int tick=1;tick<=12000 && !drill.Recovered;tick++)
            {
                drill.Observe(tick,rig.Length,rig.Drive,rig.Count);
                commands[0]=new Command{Seq=tick};
                commands[1]=new Command{Seq=tick,Yaw=239,Pitch=41};
                if(rig.Owner!=0)NetDrill.Steer(ref commands[0],old,w.Throttle,rig.Length,drill.Full);
                var action=drill.Operate(ref commands[1],tick,rig.Owner==2,rig.Drive,rig.Load,rig.Relief);
                if(action.HasValue)w.NetRequest(2,action.Value,rig.Revision);
                // Lightweight planar fixture, not a substitute for HDRP vessel physics.
                speed+=(w.Throttle*13900/6400+Hydro.Drag(speed))*Motor.Dt;
                float rate=w.Rudder*speed/14.3f;
                heading+=rate*Motor.Dt;
                var rotation=Quaternion.CreateFromAxisAngle(V.UnitY,heading);
                var velocity=V.Transform(V.UnitZ*speed,rotation);
                position+=velocity*Motor.Dt;
                var hull=new Frame(position,rotation,velocity,V.UnitY*rate,position);
                w.Tick(commands,old,hull,sea);
                if(rig.Count>0 && V.Distance(rig.Top(0),hull.World(NetGear.Roller))>15)spread=true;
                old=hull;
            }
            Check(w.Pilot==1 && rig.Owner==2 && spread && drill.Recovered && rig.Load==0,"duo full set and empty haul");
            var early=new NetDrill();
            early.Observe(1,109,NetDrive.Paying,37);
            early.Observe(2,0,NetDrive.Brake,0);
            Check(!early.Recovered && !early.Full,"short payout cannot pass");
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
                Motor.Step(ref a,cmd,Pose(t),Pose(t+1),sea,0,false,RailKit.Net);
                Motor.Step(ref b,cmd,Pose(t),Pose(t+1),sea,0);
            }
            Check(!NetGear.Blocked(a.Pos,a.Height) && b.Pos.X<a.Pos.X-.3f,"practice-only collisions");
        }
    }
}
