using System;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void LandmarkRoute()
        {
            Check(Inlet.Light==new V(-36,0,-47) && Inlet.Short==new V(30,0,-55) &&
                Inlet.Tall==new V(45,0,-42),"World anchors");
            for(int z=-200;z<=340;z++)
            for(int x=-8;x<=8;x++)Check(InletShore.Open(new V(x,0,z),true),"Berth or reverse approach");
            for(int i=0;i<900;i++)
            {
                var s=Minnow.Recovery.Sample(ReturnKind.Sinking,i*.02f,1);
                Check(InletShore.Open(s.Eye,false) && InletShore.Open(s.Boat,false,8) &&
                    InletShore.Open(s.Tug,false,7),"Blocked recovery");
            }
            for(int k=0;k<3;k++)
            for(int tick=0;tick<63000;tick+=31)
                Check(InletShore.Open(Fishery.School(k,tick),true,25),"Cast envelope");
            Check(InletShore.Open(new V(6,0,-12),true,8),"Buoy");
        }
        static void MainlandBoundary()
        {
            // Trace the entire wet face and both inside corners at a swimmer's step size.
            for(int i=0;i<InletMainland.Count-1;i++)
            {
                V a=InletMainland.Point(i),b=InletMainland.Point(i+1);
                Check(a.Z<b.Z,"Shore profile reverses");
                for(int j=0;j<51;j++)
                {
                    V p=V.Lerp(a,b,j/51f);p.Y=-.23f;
                    Check(!InletShore.Open(p-V.UnitX*.1f,true),"Mainland gap");
                    if(p.Z>=InletMainland.South-1 && p.Z<=InletMainland.North+1)continue;
                    Check(InletShore.Open(p+V.UnitX*2,true),"Invisible wall");
                    V result=InletShore.Water(p-V.UnitX*.12f,true);
                    Check(InletShore.Open(result,true) && result.Y==p.Y &&
                        V.Distance(result,p)<1.2f,"Shore correction "+p+" -> "+result);
                }
            }
            for(int z=-157;z<-61;z++)
                for(int x=-250;x<=-31;x++)Check(!InletShore.Open(new V(x,0,z),false),"Island seam");
            foreach(float z in new[]{InletMainland.South,InletMainland.North})
            {
                float sign=z==InletMainland.South?-1:1;
                var corner=new V(InletMainland.East(z),-.11f,z);
                V pos=corner+new V(1,0,sign);
                for(int k=0;k<75;k++)
                {
                    V next=InletShore.Water(pos-new V(.09f,0,.09f*sign),false);
                    Check(InletShore.Open(next,false) && V.Distance(pos,next)<.18f,"Corner jump "+pos+" -> "+next);
                    pos=next;
                }
            }
            foreach(V p in new[]{new V(-4800,0,135),new V(-576,0,-5200),new V(-1584,0,5200)})
                Check(!InletShore.Open(p,true) && InletShore.Open(InletShore.Water(p,true),true),"Mainland cap");
        }
        static void WetBoundary()
        {
            MainlandBoundary();
            var frame=new Frame(V.Zero,Q.Identity,V.Zero,V.Zero,V.Zero);
            foreach(bool quay in new[]{false,true})
            {
                foreach(var s in InletShore.Land)
                for(int i=0;i<72;i++)
                {
                    float a=i*MathF.PI/36;
                    V ray=new V(MathF.Cos(a),0,MathF.Sin(a));
                    var p=s.Center+ray*(MathF.Max(s.X,s.Z)*1.6f+1);
                    for(int j=0;j<180;j++)
                    {
                        p=InletShore.Water(p-ray*.12f,quay);
                        Check(InletShore.Open(p,quay),"Wet face "+p);
                    }
                }
                var watch=new Watch{BuyerQuay=quay};watch.Join(1);
                watch.Crew[0].Mode=Mode.Swim;
                watch.Crew[0].Pos=new V(-9,-1,-96);
                var keys=new Command[6];keys[0]=new Command{X=-1};
                for(int i=0;i<260;i++)watch.Tick(keys,frame,frame,sea);
                Check(Math.Abs(watch.Crew[0].Pos.X-(quay?-11.01f:-16.19f))<.04f,"Wrong pier face");
            }
        }
        static void PassageClock()
        {
            for(int seed=0;seed<128;seed++)
            {
                int last=-500,slot=-1,whales=0;
                var f=new InletFrame{AtSea=true,Seed=seed};
                for(int t=0;t<1260;t++)
                {
                    f.Time=t;
                    var p=Inlet.Schedule(f);
                    if(p.Kind==Crossing.None || p.Slot==slot)continue;
                    Check(t-last>=99 && p.Age==0,"Passage spacing");
                    if(p.Kind==Crossing.Whale)whales++;
                    slot=p.Slot;last=t;
                }
                Check(whales<=1,"Whale limit");
            }
            var crew=Staff(2);
            Check(crew.Depart(1,crew.Book.Revision),"Sailing report");
            var copy=PortCodec.ReadReport(PortCodec.Report(crew.Book));
            Check(copy.Last.Seed==crew.Book.Last.Seed && copy.Last.Seed==123,"Seed missing on guest");
            var start=new InletFrame{Seed=8,Time=63,AtSea=true};
            var host=new InletMotionSet();host.Sample(start);
            Check(host.Pass.Kind==Crossing.Porpoises && host.Pass.Age==9,"Known seed");
            var guest=new InletMotionSet();guest.Sample(start);
            Check(guest.Surface[0].Point==host.Surface[0].Point,"Late read");
            start.Shift+=150;guest.Sample(start);
            Check(guest.Surface[1].Point==host.Surface[1].Point,"Pause");
            start.Return=true;guest.Sample(start);Check(!guest.Surface[1].Active,"Tow");
            start.Return=false;start.Storm=true;guest.Sample(start);Check(!guest.Surface[0].Active,"Storm");
            start.Storm=false;guest.Sample(start);Check(guest.Pass.Age==9,"Weather reroll");
            start.Time=0;guest.Sample(start);Check(guest.Pass.Kind==Crossing.None,"Reset");
        }
        static void NoFalseMark()
        {
            var f=new InletFrame{AtSea=true,Preview=Crossing.Porpoises,Time=14.82f};
            var pass=Inlet.Schedule(f);
            var a=Inlet.Cetacean(f,pass,0);
            Check(a.Contact>0,"Review pod");
            f.Rescue=new[]{a.Point};f.Rescues=1;
            Check(Inlet.Cetacean(f,pass,0).Contact==0,"Rescue conflict");
            f.Rescues=0;
            f.Fish.A=new Rod{Phase=RodPhase.Dip,Point=a.Point};
            Check(Inlet.Cetacean(f,pass,0).Contact==0,"Bite conflict");
            f.Fish.A=default;
            f.Fish.Port=new Shoal{Alarm=200,EastMm=4350};
            f.Fish.Hold.FirstLanding=1;
            for(int i=0;i<3;i++)
            {
                pass.North=f.Fish.Centre(i).Z;
                Check(f.Clearance(f.Fish.Centre(i))<0,"Moving school buffer");
                for(int j=0;j<340;j++)
                {
                    pass.Age=j*.1f;a=Inlet.Cetacean(f,pass,0);
                    Check(a.Contact==0 || f.Clearance(a.Point)>0,"Pod disturbed school");
                }
            }
        }
        static void SceneryParity()
        {
            var motion=new InletMotionSet();
            for(int seed=-6;seed<6;seed++)
            {
                var a=new Trip();var b=new Trip();
                foreach(var t in new[]{a,b})
                {
                    t.w.Fishing.TripSeed=seed;
                    t.w.Risk=Danger.Start(seed);
                    t.Wait(14);
                    Check(t.Ask(0,FishAction.Take) && t.Ask(0,FishAction.Cast),"Test cast");
                }
                for(int k=0;k<960;k++)
                {
                    var f=new InletFrame{Seed=seed,AtSea=true,Time=55+k*.02f,Fish=b.w.Fishing};
                    motion.Sample(f);
                    motion.Pose(InletMotion.Bird,k%8,V.Zero,f);
                    a.Wait(1);b.Wait(1);
                    Check(a.w.Fishing.Equals(b.w.Fishing) && a.w.Risk.Equals(b.w.Risk),"Scenery changed simulation");
                }
            }
        }
    }
}
