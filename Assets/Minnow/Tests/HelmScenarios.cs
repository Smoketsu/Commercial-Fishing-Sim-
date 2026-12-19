using System;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Frame AtBuyer(float lateral,float forward,float bearing=0)=>
            new Frame(Harbor.Berth,Quaternion.CreateFromAxisAngle(V.UnitY,bearing*MathF.PI/180),
                new V(lateral,3,forward),default,default);
        static void MarineSpeed()
        {
            var d=new HelmReadout();
            d.Sample(AtBuyer(1.2f,0),0,0,default,default,0,1,0);
            Check(d.Motion==0 && MathF.Abs(d.Knots-2.3326f)<.001f && !d.Safe && d.NeedleKnots==d.Knots,"Lateral drift");
            d.Sample(AtBuyer(1.2f,0),0,0,default,default,4,1,0);
            Check(d.Safe && d.Limit==2.4f,"Soft Dock");
            for(int k=0;k<=4;k++)
            {
                float edge=Harbor.DockLimit(k)/Harbor.MetresToKnots;
                foreach(float delta in new[]{-.0001f,0,.0001f})
                {
                    var f=AtBuyer(0,edge+delta);
                    d.Sample(f,0,0,default,default,k,1,.02f);
                    Check(d.Safe==Harbor.Safe(f,k) && d.Safe==(d.Knots<d.Limit),"Strict unrounded cutoff");
                    if(delta!=0) Check(d.Safe==(delta<0),"Rounded speed crossed threshold");
                }
            }
            d.Sample(Level,0,0,default,default,4,1,.02f);
            Check(!d.Inside && !d.Safe,"Open sea is not the berth");
        }
        static void MarineDrive()
        {
            var d=new HelmReadout();
            d.Sample(AtBuyer(0,3,359),0,0,default,default,0,1,0);
            Check(d.Motion==1 && d.Throttle==0 && d.Rpm==700,"Coasting");
            d.Sample(AtBuyer(0,.05f,1),-.55f,-1,default,default,0,1,.05f);
            Check(d.Degrees==0 && d.Motion==1 && d.Rudder==-1 && d.Rpm>700 && d.Rpm<1855,"North / damping");
            d.Sample(AtBuyer(0,-.04f),-.55f,0,default,default,0,1,.02f);
            Check(d.Motion==0,"Direction hysteresis");
            d.Sample(AtBuyer(0,-3),-.55f,1,default,default,0,1,.02f);
            Check(d.Motion==-1 && d.Rudder==1 && d.Throttle<0,"Reverse");
            d.Sample(AtBuyer(0,0,205),1,0,default,default,0,2,0);
            Check(d.Degrees==205 && d.Motion==0 && d.NeedleKnots==0 && d.Rpm==2800,"Epoch snap");
            d.Sample(AtBuyer(0,0,359.9f),0,0,default,default,0,3,.02f);
            Check(d.Degrees==0,"Rounded north");
        }
        static void MarineAlarm()
        {
            var d=new HelmReadout();
            foreach(int units in new[]{2499,2500,3999,4000,4999,5000})
            {
                var w=new Bilge{Left=units};
                w.Step();
                var e=new Instruments{Blocked=1,Red=1,Heat=100};
                d.Sample(Level,0,0,e,w,0,1,0);
                Check(d.Water.Slow==(units>=2500) && d.Water.Alarm==(units>=4000) &&
                    (d.Water.Critical!=0)==(units>=5000),"Delayed bilge");
                Check(d.Engine.Blocked==1 && d.Engine.Red==1 && d.Engine.Forecast==0,"Unearned forecast");
            }
            var water=new Bilge{Left=5000};
            for(int i=0;i<499;i++) water.Step();
            d.Sample(Level,0,0,new Instruments{Forecast=4},water,0,1,0);
            Check(!d.Water.Sunk && d.Remaining==Motor.Dt && d.Engine.Forecast==4,"Grace / earned forecast");
            var sunk=water;
            sunk.Step();
            Check(sunk.Sunk,"Grace must end after 500 ticks");
            water.Pump=1;
            water.Step();
            d.Sample(Level,0,0,default,water,0,1,0);
            Check(d.Water.Pump==1 && d.Water.Critical==0 && d.Water.Alarm && d.Engine.Red==0,"Recovery");
        }
        static void HelmRelief()
        {
            var w=new Watch();
            w.Join(1);w.Join(8);
            bool Visible(int i,bool exterior=true)=>HelmReadout.Visible(w.Crew[i].Id,w.Pilot,w.Crew[i].Mode,PortView.Sailing,true,exterior);
            for(int i=0;i<2;i++) w.Crew[i].Board(Deck.Pilot);
            w.Act(1,ActionKey.Use,Level);
            Check(!Visible(1,false) && Visible(1,true) && !Visible(1,false),"Guest helm camera round trip");
            Check(!Visible(0,true),"Non-pilot overlay");
            foreach(var state in new[]{PortView.Waiting,PortView.Desk,PortView.Return})
                Check(!HelmReadout.Visible(8,8,Mode.Helm,state,true,true),"Stale HUD");
            Check(!HelmReadout.Visible(8,8,Mode.Ghost,PortView.Sailing,true,true) &&
                !HelmReadout.Visible(8,8,Mode.Helm,PortView.Sailing,false,true),"Ghost or detached");
            w.Act(1,ActionKey.Use,Level);
            Check(!Visible(1),"Release");
            w.Act(0,ActionKey.Use,Level);
            Check(!Visible(0,false) && Visible(0,true) && !Visible(1),"Pilot change");
            w.Leave(1);
            Check(w.Pilot==0 && !Visible(0),"Lost pilot");
            w.Act(1,ActionKey.Use,Level);
            w.Reset();
            Check(w.Pilot==0 && !Visible(1),"Trial reset");
        }

        static void BusyDeck()
        {
            // Four casting footprints, a guest skipper and a loaded runner. Cycle
            // all 15 sets of four. The skipper is a different ID from the host.
            for(int side=-1;side<=1;side++)
            for(int skip=0;skip<5;skip++)
            for(int other=skip+1;other<6;other++)
            {
                var w=new Watch{Cargo=side,IceOpen=true,HatchOpen=true};
                for(ulong j=1;j<=6;j++) w.Join(j);
                w.Crew[1].Board(Deck.Pilot);
                w.Act(1,ActionKey.Use,Level);
                int id=2;
                for(int j=0;j<6;j++)
                {
                    Check(!Deck.Blocked(Deck.Spawn(j),1.96f,side),"Blocked spawn");
                    if(j!=skip && j!=other) w.Crew[id++].Board(Deck.Casting(j));
                }
                w.Crew[0].Board(new V(-.82f,0,IceStation.Z));
                Check(Fishery.AtIce(w.Crew[0].Pos) && w.Pilot==2,"Chest approach");
                w.Fishing.Hold.Carrier=1;
                w.Fishing.Hold.Stage=Pack.Closed;
                w.Fishing.Hold.Count=4;
                var input=new Command[6];
                int tick=0;
                void MoveTo(V end)
                {
                    for(int j=0;j<250;j++)
                    {
                        var diff=end-w.Crew[0].Pos;
                        if(diff.Length()<.033f) return;
                        var dir=V.Normalize(diff);
                        input[0]=new Command{Z=Math.Min(1,diff.Length()/.067f),Yaw=MathF.Atan2(dir.X,dir.Z)*57.29578f};
                        w.Tick(input,Pose(tick),Pose(tick+1),sea);
                        tick++;
                        V p=w.Crew[0].Pos,box=p+dir*.56f;
                        Check(w.Fishing.Hold.Carrier==1 && w.Crew[0].Mode==Mode.Deck,"Dropped load");
                        Check(!Deck.Blocked(box,1.6f,side,.35f),"Carry blocked at "+box);
                        for(int i=2;i<6;i++)
                            Check(V.Distance(w.Crew[i].Pos,box)>.64f && V.Distance(w.Crew[i].Pos,p)>.56f,"Crew overlap");
                    }
                    throw new Exception("Busy route failed "+end);
                }
                MoveTo(new V(0,0,IceStation.Z));
                MoveTo(new V(0,0,-4.35f));
            }
        }
    }
}
