using System;
using System.IO;
using System.Numerics;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void JobRules()
        {
            var t=new Training();
            var duty=new Duty(t);
            for(int i=0;i<500;i++) duty.Step(false);
            Check(duty.Ticks==0 && duty.Earned==0,"Idle XP");
            duty.Credit(Contribution.Fish);duty.Credit(Contribution.Fish);
            for(int i=0;i<63000;i++) duty.Step(true);
            Check(duty.Earned==92 && Duty.Reward(12000,2)==20 && Duty.Reward(63000,0)==84,"XP caps");
            duty.Credit(Contribution.Box);
            Check(duty.Earned==100 && !t.CanSet(0,0,1),"XP or early unlock");
            t.Award(60);Check(t.CanSet(0,0,1) && !t.CanSet(0,2,2),"Row one");
            t.Award(445);
            Check(t.Points(0)==6 && t.CanSet(0,2,4) && !t.CanSet(0,2,5),"Rank costs");
            Check(t.Award(2100)==1895 && t.Level(0)==20 && t.Points(0)==18,"Signature reserve");
            t.ResetRun();Check(t.Level(0)==1 && t.Best[0]==20,"Logbook");
        }

        static void LockerTransactions()
        {
            bool fail=false;
            string dir=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));
            string path=Path.Combine(dir,"run.bin");
            try
            {
                var p=Staff(2,b=>{if(fail) throw new IOException();PortCodec.Save(path,b);});
                Check(!p.Outfit(2,p.Book.Revision,PortAction.Buy,1),"Broke crew");
                Check(p.Outfit(2,p.Book.Revision,PortAction.Train,2),"Train engineer");
                Check(p.Depart(1,p.Book.Revision),"Departure");
                Check(!p.Outfit(2,p.Book.Revision,PortAction.Train,3),"Trip locked");
                var d=p.WorkFor(2);
                d.Credit(Contribution.Fish);d.Credit(Contribution.Box);
                for(int i=0;i<60000;i++) {d.Step(true);p.Tick(default);}
                Guid id=p.Book.Members[1].Profile;
                p.Leave(2);Check(p.Join(id,"Mate 2",7)==1 && p.WorkFor(7)==d,"Rejoin lost training");
                fail=true;
                Check(!p.Tick(default,Loss.Wipe) && p.Frozen && p.Book.Members[1].Training.XP[2]==0,"Premature XP");
                fail=false;
                Check(p.Retry() && !p.Retry() && PortCodec.Load(path).Members[1].Training.XP[2]==96,"Retry awards");
                Check(p.Pay(1,p.Book.Revision,new[]{0,125}),"Payroll");
                int rev=p.Book.Revision;
                Check(p.Outfit(7,rev,PortAction.Buy,1) && !p.Outfit(7,rev,PortAction.Buy,2),"Stale purchase");
                Check(!p.Outfit(7,p.Book.Revision,PortAction.Buy,1) && p.Outfit(7,p.Book.Revision,PortAction.Buy,2),"Kit ownership");
                Check(p.Outfit(7,p.Book.Revision,PortAction.Spec,2,1,1),"Select");
                Check(!p.Outfit(7,p.Book.Revision,PortAction.Spec,2,1,2),"Unaffordable rank");
                Check(p.Outfit(7,p.Book.Revision,PortAction.Spec,2,0,0) &&
                    p.Outfit(7,p.Book.Revision,PortAction.Spec,2,2,1),"Refund and switch");
                var saved=PortCodec.Load(path);
                var a=saved.Members[1];
                Check(a.Training.Bonus(Talent.EarlyWarning)==1 && a.Training.Has(Gear.Boots) &&
                    a.Training.Has(Gear.Coat) && a.Wallet==0 && saved.Cash==75 && saved.Last.Awards[1]==2096,"Save gear and XP");
                var report=PortCodec.ReadReport(PortCodec.Report(saved));
                Check(report.Members[1].Profile==Guid.Empty && report.Members[1].Training.XP[2]==96,"Report");
                for(int day=2;day<=3;day++)
                    Check(p.Depart(1,p.Book.Revision) && p.Tick(default,Loss.Flood) &&
                        p.Pay(1,p.Book.Revision,new[]{0,0}),"End run");
                var final=PortCodec.Load(path).Members[1].Training;
                Check(final.Kit==0 && final.XP[2]==0 && final.Best[2]==2,"Run failure");
            }
            finally {if(Directory.Exists(dir)) Directory.Delete(dir,true);}
        }

        static void ReportOrdering()
        {
            var p=Staff(2);
            Company Report()=>PortCodec.ReadReport(PortCodec.Report(p.Book));
            PortView View(Company book,int day,bool tow=false)=>PortSync.Resolve(true,day,p.Book.Revision,tow,book);
            Check(p.Depart(1,p.Book.Revision),"Depart");
            var old=Report();
            Check(View(old,100)==PortView.Sailing && View(null,100)==PortView.Waiting,"Initial board");
            int rev=old.Revision;
            Check(p.Tick(default,Loss.Flood),"Loss");
            var current=Report();
            Check(PortSync.Resolve(true,-2,rev,false,current)==PortView.Waiting,"Report ahead on retry");
            Check(View(old,-1,true)==PortView.Return && View(null,-1,true)==PortView.Return,"Joining tow");
            Check(View(old,-1)==PortView.Waiting && View(null,-1)==PortView.Waiting,"Skip ahead");
            Check(View(current,-1)==PortView.Desk && p.Pay(1,p.Book.Revision,new[]{0,0}),"Ready");
            Check(View(current,-1)==PortView.Waiting && View(Report(),-1)==PortView.Desk,"Stale payroll");
            Check(!p.Pay(1,p.Book.Revision,new[]{0,0}),"Duplicate payroll");
        }

        static void StationJobs()
        {
            var w=new Watch();w.Join(1);w.Join(2);w.StartTrip(42);
            var t=new Training{Kit=Gear.Coat};w.Duties[0]=new Duty(t);
            var input=new Command[6];
            var f=new Frame(V.UnitY,Quaternion.Identity,V.Zero,V.Zero,V.Zero);
            Check(w.ExposureLimit(0)==1500 && w.ExposureLimit(1)==1750,"Personal coat");
            Check(!Harbor.Safe(Dock(0,1.1f)) && Harbor.Safe(Dock(0,1.1f),2),"Soft dock");
            Check(!Instruments.Detect(f,V.UnitZ*10,2,0,0) && Instruments.Detect(f,V.UnitZ*10,2,0,4),"Depth");
            Check(!Instruments.Detect(f,new V(8,0,10),0,0,0) && Instruments.Detect(f,new V(8,0,10),0,4,0),"Cone");
            w.Throttle=1;w.HatchOpen=true;w.Crew[0].Board(Deck.Hatch);
            t.Rank[2]=4;t.Pick[2]=2;
            input[0].Panel=1;
            for(int i=0;i<3700;i++)w.Tick(input,f,f,sea);
            Check(w.Readings.Blocked==1 && w.Readings.Forecast>0,"Hot intake prediction");
            for(int i=0;i<900;i++)w.Tick(input,f,f,sea);
            Check(w.Readings.Red==1,"Limiter");
            t.Pick[2]=1;input[0].Panel=2;
            for(int i=0;i<149;i++)w.Tick(input,f,f,sea);
            Check(w.Readings.Clear>0 && w.Readings.Blocked==1,"Clear too soon");
            w.Tick(input,f,f,sea);
            Check(w.Readings.Blocked==0 && w.Readings.Red==0 && w.Duties[0].Contributions==1,"Intake recovery");
        }
    }
}
