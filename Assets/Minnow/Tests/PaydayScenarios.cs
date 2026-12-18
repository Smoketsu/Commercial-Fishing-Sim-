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

        static void BuyerTrip()
        {
            var p=Staff(2);
            Check(p.Depart(1,p.Book.Revision),"Sign");
            var t=new Trip();t.Land();
            int stamp=p.Book.Revision;
            Check(!p.Bell(1,stamp,Dock(8.01f),t.w.Fishing) &&
                !p.Bell(1,stamp,Dock(0,-1.2f),t.w.Fishing) && !p.Bell(3,stamp,Dock(),t.w.Fishing),"Unsafe sale");
            Check(p.Bell(2,stamp,Dock(-8,.93f),t.w.Fishing) && !p.Bell(1,stamp,Dock(),t.w.Fishing),"Bell race");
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
            var p=Staff(2);p.Depart(1,p.Book.Revision);
            var t=new Trip();t.Land();t.PackBox(1);
            t.w.Crew[1].Board(Deck.Pad(0));
            Check(t.Ask(1,FishAction.Stow,-1),"Latch");
            t.Land();
            for(int k=0;k<Harbor.DayTicks-1;k++) Check(!p.Tick(t.w.Fishing),"Early tow");
            Check(p.Left==1 && p.Tick(t.w.Fishing) && !p.Tick(t.w.Fishing),"Tow once");
            var b=p.Book;
            Check(b.Last.Late && b.Last.LooseCents==2500 && b.Cash==213 && b.Banked==0 &&
                !p.Bell(1,b.Revision,Dock(),t.w.Fishing),"Late quota credit");
            Check(p.Pay(1,b.Revision,new[]{0,0}) && p.Depart(1,p.Book.Revision),"Day two");
            for(int k=1;k<Harbor.DayTicks;k++) p.Tick(default);
            Check(p.Bell(1,p.Book.Revision,Dock(),t.w.Fishing) && p.Book.Banked==50 && !p.Book.Last.Late,"Last tick");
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
            Check(p.Book.Captain==0 && p.Bell(1,p.Book.Revision,Dock(),default) &&
                p.Pay(1,p.Book.Revision,new[]{0,100,0}) && !p.Depart(1,p.Book.Revision),"Lone return");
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
            blocked=true;
            Check(!p.Bell(1,p.Book.Revision,Dock(),default) && p.Frozen && !p.Tick(default),"Freeze sale");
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
