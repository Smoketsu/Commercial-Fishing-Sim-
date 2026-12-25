using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text.Json;
using Minnow;

static partial class Trials
{
    static void Legacy(string folder)
    {
        // Old checkpoint layouts with one signed day, two crew, one full mackerel box.
        foreach(int v in new[]{2,3,4})
        {
            string path=Path.Combine(folder,"legacy"+v);
            using var mem=new MemoryStream();using var w=new BinaryWriter(mem);
            w.Write(0x30594643+v*0x1000000);w.Write((byte)1);w.Write((byte)TripStage.Paid);
            foreach(int i in new[]{3,5,840,0,1})w.Write(i);
            w.Write((byte)2);
            for(int i=0;i<2;i++)
            {
                w.Write(Guid.NewGuid().ToByteArray());w.Write("Crew"+i);w.Write(i*10);
                if(v>=4){w.Write((ushort)0);for(int j=0;j<4;j++){w.Write((ushort)0);w.Write((byte)1);w.Write((ushort)0);}}
            }
            w.Write((byte)1);
            foreach(int i in new[]{1,17,200,0,12000,0,0,0,4,0})w.Write(i);
            w.Write(false);if(v>=3)w.Write((byte)0);
            void List(params int[] x){w.Write((byte)x.Length);foreach(int i in x)w.Write(i);}
            List(0,1);List(0,10);List(10000);if(v>=4)List(0,0);
            byte[] data=mem.ToArray(),source=data.Concat(SHA256.HashData(data)).ToArray();
            File.WriteAllBytes(path,source);
            PortCodec.CreateTrialCopy(path,path+".trial");
            var trial=PortCodec.Load(path+".trial");
            Check(trial.Trade!=null && trial.Cash==290 && trial.Last.InBox(0)==4,"legacy CFY5 copy");
            var b=PortCodec.Load(path);
            var copy=PortCodec.ReadReport(PortCodec.Report(b));
            Check(b.Cash==290&&copy.Last.InBox(0)==4&&copy.Members[1].Wallet==10&&copy.Members.All(m=>m.Profile==Guid.Empty)
                &&source.SequenceEqual(File.ReadAllBytes(path)),"legacy read");
            source[7]^=1;File.WriteAllBytes(path+".bad",source);
            try{PortCodec.Load(path+".bad");throw new Exception("corrupt");}catch(InvalidDataException){}
        }
        Console.WriteLine("PASS CFY2/3/4 synthetic signed day -> public report, no original changed, corrupt copy rejected");
    }

    static Company First(string folder,int seats,Fishery cargo)
    {
        string path=Path.Combine(folder,"fixture");
        var p=new Payday(new Company(),b=>PortCodec.Save(path,b),27);
        var ids=Enumerable.Range(0,seats).Select(i=>Guid.NewGuid()).ToArray();
        void Join(){for(int k=0;k<seats;k++)Check(p.Join(ids[k],"Crew "+k,(ulong)k+1)==k,"join");}
        Join();
        Check(p.Choose(1,p.Book.Revision,true,1),"guest captain");
        if(seats>2)Check(p.Choose(1,p.Book.Revision,false,2),"mate");
        for(int day=1;day<=3;day++)
        {
            Check(p.Depart(2,p.Book.Revision),"sail");
            var b=p.Book;
            var fish=cargo;
            // Supplemental Q1 boxes on days 2 and 3 for the six-seat rollover fixture.
            if(seats==6)
            {
                int count=day==1?4:6;
                while(fish.Hold.Slots<count)
                {
                    for(int j=0;j<4;j++)fish.Hold.Land();
                    fish.Hold.FrozenCents=fish.Hold.CurrentCents;fish.Hold.Latch();
                }
            }
            for(int i=0;i<Harbor.DayTicks-1;i++)p.Tick(fish);
            var dock=Pose(Harbor.Berth);p.Observe(Pose(default));
            Check(p.SetLines(1,b.Generation,b.Lines,dock,true),"tie");
            int revision=b.Revision;
            Check(p.Bell(2,b.Generation,b.Lines,dock,fish)&&!p.Bell(1,b.Generation,b.Lines,dock,fish),"bell");
            var guest=PortCodec.ReadReport(PortCodec.Report(p.Book));
            Check(PortSync.Resolve(true,-1,revision,(byte)guest.Generation,false,guest)==PortView.Waiting&&
                PortSync.Resolve(true,-1,guest.Revision,(byte)guest.Generation,true,guest)==PortView.Return&&
                PortSync.Resolve(true,-1,guest.Revision,(byte)guest.Generation,false,guest)==PortView.Desk,"stale report");
            Console.WriteLine($"TRACE {seats} seats day {day} tick 62999 host rev {p.Book.Revision} guest rev {guest.Revision} credit {guest.Banked} stage {guest.Stage}");
            p=new Payday(PortCodec.Load(path),x=>PortCodec.Save(path,x),27);Join();
            var wages=new int[seats];wages[0]=10;
            int rev=p.Book.Revision;
            Check(p.Pay(2,rev,wages)&&!p.Pay(2,rev,wages),"sign once");
        }
        Check(p.Book.Stage==TripStage.Cleared&&p.Book.Members[0].Wallet==30,"Q1");
        return p.Book;
    }
    static void Ledger(int seats,Fishery cargo)
    {
        string dir=Directory.CreateTempSubdirectory("ops19-").FullName;
        try
        {
            if(seats==2)Legacy(dir);
            var q=First(dir,seats,cargo);
            var file=Path.Combine(dir,"pier.ops19");
            var j=new Journal(file,q);
            var quote=j.Inspect(1,Fit.Net);
            Check(!j.Confirm(0,quote,true)&&!j.Confirm(1,quote,false)&&!j.Confirm(1,quote with{Dollars=0},true)
                &&!j.Confirm(1,j.Inspect(1,Fit.Heron),true),"unauthorized fit");
            Check(j.Crew(1,false)&&j.Public.Captain==(seats==2?0:2)&&j.Crew(1,true)&&!j.Confirm(1,quote,true),"authority");
            int captain=j.Public.Captain;
            var buy=j.Inspect(captain,Fit.Net);var other=new Journal(file);
            j.FailNext=true;
            Check(!j.Confirm(captain,buy,true)&&j.Frozen&&new Journal(file).Public.Cash==q.Cash,"interrupted");
            Check(j.Retry()&&!j.Confirm(captain,buy,true)&&!other.Confirm(captain,buy,true),"concurrent writers");
            j=new Journal(file);
            Check(j.Public.Cash==q.Cash-600&&j.Public.Credit==q.Banked&&j.Public.Owned.Length==1,"reload");
            for(int day=1;day<=3;day++)
            {
                Check(j.Sail(captain,j.Public.Revision),"Q2");
                int target=seats==2?1120:2080;
                Check(j.Public.Target==target&&j.Public.Credit==(day-1)*900,"signature");
                var m=Full(j.Generation,6,FishId.Herring);
                int rev=j.Public.Revision;
                Check(!j.CloseAtHost(rev,m with{Epoch=m.Epoch-1},Loss.None)&&j.CloseAtHost(rev,m,Loss.None)
                    &&!j.CloseAtHost(rev,m,Loss.None),"trip");
                j=new Journal(file);
                var pay=new int[seats];pay[1]=5;
                j.FailNext=true;rev=j.Public.Revision;
                Check(!j.Pay(captain,rev,pay)&&j.Frozen,"pay paused");pay[1]=500;
                Check(j.Retry()&&!j.Pay(captain,rev,pay)&&j.Public.Wallets[1]==5*day,"pay replay");
            }
            Check(j.Public.Stage=="Cleared"&&j.Public.Credit==2700,"Q2 clearance");
            foreach(var fit in new[]{Fit.Heron,Fit.Rack,Fit.Icer})
                Check(j.Confirm(captain,j.Inspect(captain,fit),true),"buy "+fit);
            Check(j.Public.Credit==2700&&j.Sail(captain,j.Public.Revision),"Q3");
            int before=j.Public.Cash;
            var late=Full(j.Generation,12,FishId.Halibut,63000);
            Check(j.CloseAtHost(j.Public.Revision,late,Loss.None)&&j.Public.Cash==before+1320&&j.Public.Credit==0,"tow");
            Check(j.Pay(captain,j.Public.Revision,new int[seats])&&j.Sail(captain,j.Public.Revision),"recover");
            Check(j.CloseAtHost(j.Public.Revision,late with{Trip=j.Generation,Epoch=j.Generation},Loss.Flood)&&j.Public.Cash==before+1320,"deadline disaster");
            var snapshot=new Journal(file).Public;
            Console.WriteLine($"PASS {seats} seats | Q1 cleared, gear once, Q2 signed and paid, Q3 tow then flood | {JsonSerializer.Serialize(snapshot)}");
        }
        finally {Directory.Delete(dir,true);}
    }
}
