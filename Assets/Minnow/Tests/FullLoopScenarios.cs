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

        // The First mate's sonar skills belong to the captain now, and saves from before that are converted when they are read.
        static void MateIntoCaptain()
        {
            var t=new Training();t.XP[0]=400; // Level 6: 5 points for steering and sonar together.
            t.Rank[0]=2;
            Check(t.Free(0)==3 && t.CanSet(1,1,2) && !t.CanSet(1,1,3),"sonar shares the captain's points");
            t.Pick[1]=1;t.Rank[1]=2;
            Check(t.Free(0)==1 && t.Bonus(Talent.WideSweep)==2 && !t.CanSet(0,0,3) && t.CanSet(0,0,1) && t.CanSet(1,2,2),"both rows");

            // An old company: focus, experience, best level and ranks per sailor as the last version wrote them.
            // a: captain experience, b: first mate experience, ra and rb: the ranks of the two rows, left: the sonar rank afterwards.
            void Old(int a,int b,int ra,int rb,int left)
            {
                var p=Staff(2,x=>{});var m=p.Book.Members[1].Training;
                m.Focus=(Job)Training.Sonar;m.Pick[1]=2;m.Rank[0]=(byte)ra;m.Rank[1]=(byte)rb;
                m.XP[0]=a;m.XP[1]=b;m.Best[0]=(byte)m.Level(0);m.Best[1]=(byte)Math.Max(9,m.Level(1));
                Check(Training.Cost(ra)<=m.Points(0) && Training.Cost(rb)<=m.Points(1),"a save the old version allowed");
                p.Book.Days.Add(new Receipt{Day=1,Opening=p.Book.Cash,Signer=0,Crew=new[]{0,1},Wages=new[]{0,0},Awards=new[]{92,1096}});
                p.Book.Stage=TripStage.Paid;
                var book=PortCodec.ReadReport(PortCodec.Report(p.Book));var n=book.Members[1].Training;string what=a+" + "+b;
                Check(n.Focus==Job.Captain && n.XP[0]==Math.Min(2400,a+b) && n.XP[1]==0 && n.Best[0]==Math.Max(9,n.Level(0)) && n.Best[1]==1,"experience "+what);
                Check(n.Rank[0]==ra && n.Rank[1]==left && n.Pick[1]==2 && n.Free(0)>=0,"skills "+what);
                Check(book.Last.Awards[0]==92 && book.Last.Awards[1]==96,"receipt "+what);
                Check(PortCodec.Report(PortCodec.ReadReport(PortCodec.Report(book))).AsSpan().SequenceEqual(PortCodec.Report(book)),"converted once "+what);
            }
            Old(0,0,0,0,0);Old(0,505,0,4,4);Old(210,210,1,2,2);
            Old(60,130,1,2,1);Old(300,300,3,3,2); // Points left after steering: 1, then 2. The sonar keeps the rank they pay for.
            Old(2400,2400,4,4,4);   // Over the cap.

            // A real file as the last version wrote it, with a First mate in it. The first save keeps a copy, later ones don't.
            string dir=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N")),file=Path.Combine(dir,"run.bin");
            try
            {
                var old=Staff(2,x=>PortCodec.Save(file,x));
                var mate=old.Book.Members[1].Training;mate.Focus=(Job)Training.Sonar;mate.XP[1]=130;mate.Best[1]=3;mate.Pick[1]=1;mate.Rank[1]=1;
                old.Book.Generation++;PortCodec.Save(file,old.Book);
                byte[] before=File.ReadAllBytes(file);string copy=file+".first-mate-"+old.Book.Generation;
                foreach(var kept in Directory.GetFiles(dir,"*first-mate*"))File.Delete(kept);
                var book=PortCodec.Load(file);Check(book.Members[1].Training.XP[0]==130 && File.ReadAllBytes(file).AsSpan().SequenceEqual(before),"opening changes no file");
                book.Generation++;PortCodec.Save(file,book);
                Check(File.ReadAllBytes(copy).AsSpan().SequenceEqual(before),"the old save is kept");
                Check(PortCodec.Load(copy).Members[1].Training.XP[0]==130,"and still opens");
                book.Generation++;PortCodec.Save(file,book);
                Check(Directory.GetFiles(dir,"*first-mate*").Length==1 && PortCodec.Load(file).Members[1].Training.Rank[1]==1,"one copy only");
            }
            finally{if(Directory.Exists(dir))Directory.Delete(dir,true);}

            // The company's rules: nobody can train as First mate, and the captain's sonar row goes through the usual order.
            var c=Staff(2,x=>{});
            Check(!c.Outfit(1,c.Book.Revision,PortAction.Train,1) && !c.Outfit(1,c.Book.Revision,PortAction.Train,4) &&
                !c.Outfit(1,c.Book.Revision,PortAction.Train,-1) && !c.Outfit(1,c.Book.Revision,PortAction.Train,256),"no such job");
            c.Book.Members[0].Training.Award(130);
            Check(c.Outfit(1,c.Book.Revision,PortAction.Spec,0,0,1) && c.Outfit(1,c.Book.Revision,PortAction.Spec,1,1,1) &&
                !c.Outfit(1,c.Book.Revision,PortAction.Spec,1,1,2) && c.Book.Members[0].Training.Free(0)==0,"one point each");
            foreach(Job j in Training.Jobs)Check(Training.Name((int)j).Length>0,"name of "+j);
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
            PortView View(Company book,int day,bool tow=false)=>PortSync.Resolve(true,day,p.Book.Revision,(byte)p.Book.Generation,tow,book);
            Check(p.Depart(1,p.Book.Revision),"Depart");
            var old=Report();
            Check(View(old,100)==PortView.Sailing && View(null,100)==PortView.Waiting,"Initial board");
            Check(PortSync.Resolve(true,100,old.Revision+1,(byte)old.Generation,false,old)==PortView.Sailing && PortSync.Resolve(true,100,old.Revision-1,(byte)old.Generation,false,old)==PortView.Sailing,"a box booked at sea keeps the guest at work");
            Check(PortSync.Resolve(true,-1,old.Revision+1,(byte)old.Generation,false,old)==PortView.Waiting,"but not in port");
            int rev=old.Revision;
            Check(p.Tick(default,Loss.Flood),"Loss");
            var current=Report();
            Check(PortSync.Resolve(true,-2,rev,(byte)old.Generation,false,current)==PortView.Waiting,"Report ahead on retry");
            Check(View(old,-1,true)==PortView.Return && View(null,-1,true)==PortView.Return,"Joining tow");
            Check(View(old,-1)==PortView.Waiting && View(null,-1)==PortView.Waiting,"Skip ahead");
            Check(View(current,-1)==PortView.Desk && p.Pay(1,p.Book.Revision,new[]{0,0}),"Ready");
            Check(View(current,-1)==PortView.Waiting && View(Report(),-1)==PortView.Desk,"Stale payroll");
            Check(!p.Pay(1,p.Book.Revision,new[]{0,0}),"Duplicate payroll");
            // The next trip. Its first snapshot and its report arrive apart, in either order.
            Check(p.Depart(1,p.Book.Revision),"departs again "+p.Error);
            var next=Report();
            Check(next.Generation!=old.Generation && View(next,100)==PortView.Sailing,"the next trip");
            Check(View(old,100)==PortView.Waiting,"the last trip's books with this trip's snapshot");
            Check(PortSync.Resolve(true,100,old.Revision,(byte)old.Generation,false,next)==PortView.Waiting,"this trip's books with the last trip's snapshot");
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
            for(int i=0;i<11200;i++)w.Tick(input,f,f,sea);
            Check(w.Readings.Blocked!=0 && w.Readings.Forecast>0,"Hot intake prediction");
            for(int i=0;i<900;i++)w.Tick(input,f,f,sea);
            Check(w.Readings.Red==1,"Limiter");
            t.Pick[2]=1;w.Throttle=0;
            for(int i=0;i<70;i++){RepairHand.Clear(ref input[0],w);w.Tick(input,f,f,sea);}
            Check(w.Readings.Blocked==0 && w.Readings.Red==0 && w.Duties[0].Contributions==1,"Intake recovery");
        }
    }
}
