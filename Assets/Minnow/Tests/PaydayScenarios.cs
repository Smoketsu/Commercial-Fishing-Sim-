using System;
using System.Numerics;
using System.IO;

namespace Minnow
{
    public static partial class Scenarios
    {
        static Frame Dock(float offset=0,float speed=0)=>new Frame(
            Harbor.Berth+Vector3.UnitY+Vector3.UnitX*offset,Quaternion.Identity,Vector3.UnitX*speed,Vector3.Zero,Vector3.Zero);

        static Payday Staff(int size,Action<Company> save=null)
        {
            var p=new Payday(new Company(),save??(_=>{}),123);
            for(int i=1;i<=size;i++) Check(p.Join(Guid.NewGuid(),"Mate "+i,(ulong)i)==i-1,"Crew booking");
            return p;
        }

        static void ReturnToBuyer(Payday p)
        {
            p.Observe(Dock(9));
            Check(p.SetLines(1,p.Book.Generation,p.Book.Lines,Dock(),true),"Tie on return");
        }

        static void UnpaidGuestReturn()
        {
            string dir=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));
            string path=Path.Combine(dir,"guest");
            Company restored;
            try
            {
                var first=Staff(2,c=>PortCodec.Save(path,c));
                Check(first.Depart(1,first.Book.Revision),"depart");
                ReturnToBuyer(first);
                Check(first.Bell(2,first.Book.Generation,first.Book.Lines,Dock(),default),"sale");
                restored=PortCodec.Load(path);
            }
            finally {if(Directory.Exists(dir))Directory.Delete(dir,true);}
            var p=new Payday(restored,_=>{},1);
            Check(p.Join(Guid.NewGuid(),"Other",1)==2 && p.Join(restored.Members[0].Profile,"Old",4)==0
                && p.Join(restored.Members[1].Profile,"Crew",5)==1,"reopen under another callsign");
            p.Leave(4);
            Check(!p.Pay(1,p.Book.Revision,new[]{0,10}) && p.Choose(1,p.Book.Revision,true,1),"eligible signer reachable");
            int revision=p.Book.Revision;
            Check(p.Pay(5,revision,new[]{10,0}) && !p.Pay(5,revision,new[]{10,0}) &&
                p.Book.Members[0].Wallet==10 && p.Book.Members[1].Wallet==0,"offline payout once");
        }

        // The save reaches the disk but reports a failure. Retry must notice that and continue.
        static void SavedButReportedFailed()
        {
            // dir and path: a throwaway save. lost: fail the next save after it is written.
            string dir=Path.Combine(Path.GetTempPath(),Guid.NewGuid().ToString("N"));
            string path=Path.Combine(dir,"company");
            bool lost=false;
            void Save(Company c)
            {
                PortCodec.Save(path,c);
                if(lost){lost=false;throw new IOException("lost acknowledgement");}
            }
            try
            {
                var p=Staff(3,Save);
                Check(p.Choose(1,p.Book.Revision,true,2),"guest captain");
                lost=true;
                Check(!p.Depart(3,p.Book.Revision) && p.Frozen,"departure freeze");
                p.Leave(3); // The captain drops out while play is frozen.
                Check(p.Retry() && !p.Frozen && p.Book.Stage==TripStage.Sailing && p.Book.Captain==0,"departure retry");
                ReturnToBuyer(p);
                var t=new Trip();t.Land();
                Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing),"sale");
                // rival: a second game that opened the same save before anyone was paid.
                var rival=new Payday(PortCodec.Load(path),Save,9);
                Check(rival.Join(p.Book.Members[0].Profile,"Mate 1",1)==0,"rival host");
                lost=true;
                Check(!p.Pay(1,p.Book.Revision,new[]{10,0,0}) && p.Retry() &&
                    p.Book.Members[0].Wallet==10 && PortCodec.Load(path).Members[0].Wallet==10,"paid once");
                Check(!rival.Pay(1,rival.Book.Revision,new[]{0,10,0}) && !rival.Retry() && rival.Frozen &&
                    PortCodec.Load(path).Members[0].Wallet==10,"different save refused");
            }
            finally {if(Directory.Exists(dir))Directory.Delete(dir,true);}
        }

        static void BellSafety()
        {
            using var old=new OldPrices();
            var p=Staff(3);
            p.Depart(1,p.Book.Revision);
            var t=new Trip();t.Land();
            int trip=p.Book.Generation;
            p.Observe(Dock());
            Check(!p.SetLines(2,trip,0,Dock(),true) && !p.Bell(2,trip,0,Dock(),default),"Sale at spawn");
            p.Observe(Dock(-9));
            Check(!p.SetLines(2,trip,1,Dock(9),true) && !p.SetLines(1,trip,1,Dock(0,1.1f),true)
                && !p.Bell(2,trip,1,Dock(),default),"Outside, speeding or untied");
            ReturnToBuyer(p);
            int stamp=p.Book.Lines;
            Check(p.SetLines(2,trip,stamp,Dock(),false),"Cast off");
            ReturnToBuyer(p);
            Check(!p.Bell(2,trip,stamp,Dock(),default),"Previous tie");
            p.Observe(Dock(8.1f));
            Check(!p.Book.Tied,"Breakaway");
            ReturnToBuyer(p);
            var sent=PortCodec.ReadReport(PortCodec.Report(p.Book));
            while(p.Left>1) p.Tick(t.w.Fishing);
            p.Leave(3);
            Check(sent.Tied && !p.Bell(3,trip,sent.Lines,Dock(),default) &&
                p.Bell(2,trip,sent.Lines,Dock(),t.w.Fishing) && p.Book.Banked==25,"Last tick with disconnect");
            Check(p.Pay(1,p.Book.Revision,new int[3]) && p.Depart(1,p.Book.Revision),"Next day");
            ReturnToBuyer(p);
            Check(!p.Bell(1,trip,p.Book.Lines,Dock(),default),"Old trip");
        }

        static void ReceiptMath()
        {
            using var old=new OldPrices();
            var t=new Trip();t.Land();
            var tub=t.w.Fishing.Hold;
            Check(tub.NextGradeTicks>0,"Fresh grade");
            tub.Clock+=tub.NextGradeTicks;
            Check(tub.NextGradeTicks==12000 && tub.CurrentCents==2000,"Second grade");
            tub.Clock+=12000;
            Check(tub.NextGradeTicks<0 && tub.CurrentCents==1250,"Lowest grade");
            var d=new Receipt{Boxes=new[]{10000,5750},Packed=4|(3<<3)|(60<<18),LooseCount=1,LooseCents=1250};
            Check(d.Deposited==8 && d.GradeLossCents==3000 && d.OnTimeValue==171 &&
                d.Gross==171 && d.Credit==171,"Grade and batch rounding");
            d.Late=true;
            Check(d.Gross==79 && d.OnTimeValue-d.Gross==92 && d.Credit==0,"Tow loss and loose tub");
        }

        static void ReplayRelief()
        {
            var p=Staff(2);
            p.Depart(1,p.Book.Revision);ReturnToBuyer(p);
            Check(p.Bell(2,p.Book.Generation,p.Book.Lines,Dock(),default) &&
                p.Pay(1,p.Book.Revision,new[]{0,35}),"Original wage");
            p.Choose(1,p.Book.Revision,true,1);
            p.Depart(2,p.Book.Revision);
            var b=p.Book;
            var host=b.Members[0].Profile;
            var guest=b.Members[1].Profile;
            int seed=b.Last.Seed;
            foreach(var m in b.Members) m.Peer=0;
            var r=new Payday(b,_=>{},998);
            Check(r.Join(host,"Captain",1)==0 && r.Choose(1,b.Revision,true,0) &&
                r.Book.Alone && r.Book.Crewed,"Solo replay");
            var solo=new Payday(PortCodec.Copy(r.Book),_=>{},998); // The same company, sailed by one player.
            Check(solo.Depart(1,solo.Book.Revision) && solo.Book.Hired && !solo.Admits(guest) && solo.Refusal.Contains("alone"),"a friend hears why the host cannot take them");
            Check(r.Join(Guid.NewGuid(),"Relief",3)==2 && r.Depart(1,b.Revision),"Replacement crew");
            Check(r.Book.Last.Day==2 && r.Book.Last.Seed==seed && r.Book.Last.Opening==165 &&
                r.Book.Target==840 && !r.Admits(guest) && r.Book.Last.Crew[1]==2,"Same contract");
            ReturnToBuyer(r);
            Check(r.Bell(3,r.Book.Generation,r.Book.Lines,Dock(),default) &&
                r.Pay(1,r.Book.Revision,new[]{0,5}) && r.Join(guest,"Original",4)==1 &&
                r.Book.Members[1].Wallet==35 && r.Book.Members[2].Wallet==5,"Separate wallets");
        }

        static void BuyerTrip()
        {
            using var old=new OldPrices();
            var p=Staff(2);
            Check(p.Depart(1,p.Book.Revision),"Sign");
            var t=new Trip();t.Land();
            ReturnToBuyer(p);
            int stamp=p.Book.Generation;
            Check(!p.Bell(1,stamp,p.Book.Lines,Dock(8.01f),t.w.Fishing) &&
                !p.Bell(1,stamp,p.Book.Lines,Dock(0,-1.2f),t.w.Fishing) && !p.Bell(3,stamp,p.Book.Lines,Dock(),t.w.Fishing),"Unsafe sale");
            Check(p.Bell(2,stamp,p.Book.Lines,Dock(-8,.93f),t.w.Fishing) && !p.Bell(1,stamp,p.Book.Lines,Dock(),t.w.Fishing),"Bell race");
            var b=p.Book;
            Check(b.Cash==225 && b.Banked==25 && b.Owed==815 && b.Last.LooseCount==1,"Whole fish sale");
            Check(!p.Pay(2,b.Revision,new[]{0,0}) && !p.Pay(1,b.Revision,new[]{-1,1})
                && !p.Pay(1,b.Revision,new[]{200,int.MaxValue}) && !p.Pay(1,b.Revision,new[]{0}),"Bad wage");
            Check(p.Pay(1,b.Revision,new[]{225,0}) && !p.Pay(1,b.Revision,new[]{0,0}),"Payroll race");
            Check(p.Book.Cash==0 && p.Book.Banked==25 && p.Book.Members[0].Wallet==225 &&
                p.Book.Last.Wages[1]==0 && p.Depart(1,p.Book.Revision),"Broke crew");
        }

        static void TowAndDeadline()
        {
            using var old=new OldPrices();
            var p=Staff(2);p.Depart(1,p.Book.Revision);
            var t=new Trip();t.Land();t.PackBox(1);
            t.w.Crew[1].Board(Deck.Pad(0));
            Check(t.Ask(1,FishAction.Stow,-1),"Latch");
            t.Land();
            for(int k=0;k<Harbor.DayTicks-1;k++) Check(!p.Tick(t.w.Fishing),"Early tow");
            Check(p.Left==1 && p.Tick(t.w.Fishing) && !p.Tick(t.w.Fishing),"Tow once");
            var b=p.Book;
            Check(b.Last.Late && b.Last.LooseCents==2500 && b.Cash==213 && b.Banked==0 &&
                !p.Bell(1,b.Generation,b.Lines,Dock(),t.w.Fishing),"Late quota credit");
            Check(p.Pay(1,b.Revision,new[]{0,0}) && p.Depart(1,p.Book.Revision),"Day two");
            ReturnToBuyer(p);
            for(int k=1;k<Harbor.DayTicks;k++) p.Tick(default);
            Check(p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),t.w.Fishing) && p.Book.Banked==50 && !p.Book.Last.Late,"Last tick");
        }

        static void CaptainRelief()
        {
            var p=Staff(3);
            var key=p.Book.Members[1].Profile;
            Check(!p.Choose(2,p.Book.Revision,true,1) && p.Choose(1,p.Book.Revision,false,2) &&
                p.Choose(1,p.Book.Revision,true,1),"Pier authority");
            Check(!p.Depart(1,p.Book.Revision) && p.Depart(2,p.Book.Revision),"Guest captain");
            p.Leave(2);
            Check(p.Book.Captain==2 && p.Join(Guid.NewGuid(),"New",5)<0 && p.Join(key,"Back",7)==1 &&
                p.Join(key,"Clone",8)<0 && p.Book.Captain==2,"Mate or duplicate seat");
            p.Leave(3);p.Leave(7);
            ReturnToBuyer(p);
            Check(p.Book.Captain==0 && p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) &&
                p.Pay(1,p.Book.Revision,new[]{0,100,0}) && p.Book.Alone && p.Book.Crewed,"Lone return");
            Check(p.Join(key,"Return",9)==1 && p.Book.Members[1].Wallet==100 && p.Depart(1,p.Book.Revision)
                && p.Book.Target==1020,"Locked quota or wallet");
            var report=PortCodec.ReadReport(PortCodec.Report(p.Book));
            Check(report.Members[1].Profile==Guid.Empty && report.Members[1].Peer==9 && report.Cash==100,"Public report");
        }

        static void FrozenWrite()
        {
            bool blocked=false;
            var p=Staff(2,_=>{if(blocked) throw new IOException("Disk full");});
            p.Depart(1,p.Book.Revision);
            ReturnToBuyer(p);
            blocked=true;
            Check(!p.Bell(1,p.Book.Generation,p.Book.Lines,Dock(),default) && p.Frozen && !p.Tick(default),"Freeze sale");
            p.Leave(2);
            blocked=false;
            Check(p.Retry() && !p.Retry() && p.Book.Online==1,"Sale retry");
            blocked=true;
            Check(!p.Pay(1,p.Book.Revision,new[]{1,2}) && p.Book.Cash==200,"Unwritten debit");
            blocked=false;
            Check(p.Retry() && p.Book.Cash==197 && !p.Pay(1,p.Book.Revision,new[]{1,2}),"Duplicate retry");
        }
    }
}
