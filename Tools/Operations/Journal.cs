using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Text.Json;
using System.Security.Cryptography;
using Minnow;

// Experimental, host-only Q2/Q3 journal. No production save path or network registration.
// The revision is the unique command slot. Reject retransmissions, including after reload.
enum Fit { Net, Heron, Rack, Icer }
record Entry(string Verb,int Seat,int[] Data,Manifest Hold=null);
record Archive(int Version,Guid Company,byte[] Q1,Entry[] Events);
record Quote(Guid Company,int Revision,int Seat,Fit Item,int Dollars);
record Summary(int Revision,int Cash,int Credit,int Target,int Period,int Day,int Captain,int[] Wallets,Fit[] Owned,string Stage);
sealed class Journal
{
    readonly string path;
    Archive log,pending;
    public bool Frozen=>pending!=null;
    public bool FailNext;
    sealed class State
    {
        public int Cash,Credit,Target,Period=1,Days=3,Captain,Online,Generation,Seats;
        public string Stage="Cleared";
        public HashSet<Fit> Owned=new();
        public int[] Wallets,Roster;
        public bool Connected(int i)=>i>=0&&i<Wallets.Length&&(Online&(1<<i))!=0;
        public int Mate,Host;
    }
    State state;
    public Summary Public=>new(log.Events.Length,state.Cash,state.Credit,state.Target,state.Period,state.Days,
        state.Captain,(int[])state.Wallets.Clone(),state.Owned.Order().ToArray(),state.Stage);
    public Journal(string file,Company q1=null)
    {
        if(!file.EndsWith(".ops19",StringComparison.Ordinal))throw new ArgumentException("disposable journal only");
        path=file;
        if(q1!=null)
        {
            log=new Archive(1,Guid.NewGuid(),PortCodec.Report(q1),Array.Empty<Entry>());
            state=Replay(log);
            using var output=new FileStream(path,FileMode.CreateNew,FileAccess.Write);
            Write(output,log);
        }
        else {log=Read();state=Replay(log);}
    }
    static void Require(bool b){if(!b)throw new InvalidDataException("invalid commercial operation");}
    static int Cost(Fit item)=>item switch {Fit.Net=>600,Fit.Heron=>1800,Fit.Rack=>450,Fit.Icer=>350,_=>throw new InvalidDataException()};
    static State Replay(Archive a)
    {
        Require(a!=null&&a.Version==1&&a.Company!=Guid.Empty&&a.Events!=null&&a.Events.Length<=4096);
        Company b=PortCodec.ReadReport(a.Q1);
        Require(b.Seat(1)>=0&&b.Stage==TripStage.Cleared&&b.Days.Count==3&&b.Days.All(d=>d.Signer>=0&&d.Crew.Contains(d.Signer))&&
                b.Target>0&&b.Banked>=b.Target&&b.Online<=6&&b.Members.Count<=18);
        var s=new State{Cash=b.Cash,Credit=b.Banked,Target=b.Target,Captain=b.Captain,Mate=b.Mate,Host=b.Seat(1),
            Wallets=b.Members.Select(m=>m.Wallet).ToArray(),Generation=b.Generation};
        for(int i=0;i<b.Members.Count;i++)if(b.Connected(i))s.Online|=1<<i;
        foreach(var e in a.Events)
        {
            int i=e.Seat;var d=e.Data;
            Require(d!=null&&s.Stage!="Failed");
            if(e.Verb=="crew")
            {
                Require(i>=0&&i<s.Wallets.Length&&d.Length==1&&d[0] is 0 or 1);
                if(d[0]==1)
                {
                    Require(s.Stage!="Sailing"||s.Roster.Contains(i));
                    s.Online|=1<<i;
                    Require(System.Numerics.BitOperations.PopCount((uint)s.Online)<=6);
                }
                else s.Online&=~(1<<i);
                bool Eligible(int k)=>s.Connected(k)&&(s.Stage!="Unpaid"||s.Roster.Contains(k));
                if(!Eligible(s.Captain))s.Captain=Eligible(s.Mate)?s.Mate:Eligible(s.Host)?s.Host:Eligible(i)?i:-1;
                continue;
            }
            if(e.Verb=="land")
            {
                var m=e.Hold;
                Require(i==-1&&s.Stage=="Sailing"&&m!=null&&d.Length==1&&d[0] is >=0 and <=2);
                Require(m.Items!=null&&m.Items.All(p=>p!=null&&(s.Period>=3||p.Kind is FishId.Mackerel or FishId.Herring)));
                Require(m.Capacity==(s.Owned.Contains(Fit.Heron)?12:6)&&m.Trip==s.Generation&&m.Epoch==s.Generation);
                bool late=m.Tick==Harbor.DayTicks;
                int amount=m.Sale(late,(Loss)d[0]);
                s.Cash=checked(s.Cash+amount);
                if(!late)s.Credit+=amount;
                s.Stage="Unpaid";
                continue;
            }
            Require(i==s.Captain&&s.Connected(i));
            switch(e.Verb)
            {
                case "buy":
                    Require((s.Stage=="Cleared"||s.Stage=="Pier")&&d.Length==2);
                    var item=(Fit)d[0];
                    Require(Cost(item)==d[1]&&s.Cash>=d[1]&&s.Owned.Add(item));
                    int cleared=s.Period-(s.Stage=="Cleared"?0:1);
                    Require(item==Fit.Net?cleared>=1&&!s.Owned.Contains(Fit.Heron):
                        cleared>=2&&s.Owned.Contains(Fit.Heron));
                    s.Cash-=d[1];
                    break;
                case "sail":
                    Require(s.Stage=="Cleared"||s.Stage=="Pier");
                    s.Roster=Enumerable.Range(0,s.Wallets.Length).Where(s.Connected).ToArray();
                    Require(s.Roster.Length is >=2 and <=6);
                    if(s.Stage=="Cleared")
                    {
                        Require(++s.Period<=3);
                        s.Seats=s.Roster.Length;s.Target=(s.Period==2?1600:2300)*(70+15*(s.Seats-2))/100;
                        s.Credit=s.Days=0;
                    }
                    s.Generation++;s.Days++;s.Stage="Sailing";
                    break;
                case "pay":
                    Require(s.Stage=="Unpaid"&&s.Roster.Contains(i)&&d.Length==s.Roster.Length);
                    for(int k=0;k<d.Length;k++)
                    {
                        Require(d[k]>=0&&d[k]<=s.Cash);
                        s.Cash-=d[k];s.Wallets[s.Roster[k]]=checked(s.Wallets[s.Roster[k]]+d[k]);
                    }
                    s.Stage=s.Days<3?"Pier":s.Credit>=s.Target?"Cleared":"Failed";
                    break;
                default:throw new InvalidDataException();
            }
        }
        return s;
    }
    static void Write(FileStream f,Archive a)
    {
        byte[] data=JsonSerializer.SerializeToUtf8Bytes(a);
        Require(data.Length<=4194304);
        f.Write(SHA256.HashData(data));f.Write(data);f.Flush(true);
    }
    Archive Read()
    {
        Require(new FileInfo(path).Length is >32 and <=4194336);
        var data=File.ReadAllBytes(path);
        Require(SHA256.HashData(data.AsSpan(32)).AsSpan().SequenceEqual(data.AsSpan(0,32)));
        return JsonSerializer.Deserialize<Archive>(data.AsSpan(32));
    }
    bool Apply(int revision,Entry entry)
    {
        if(Frozen||revision!=log.Events.Length)return false;
        var copy=JsonSerializer.Deserialize<Entry>(JsonSerializer.SerializeToUtf8Bytes(entry));
        var next=log with {Events=log.Events.Append(copy).ToArray()};
        try {Replay(next);}catch(InvalidDataException){return false;}
        pending=next;return Retry();
    }
    public bool Retry()
    {
        if(!Frozen)return false;
        try
        {
            using var guard=new FileStream(path+".lock",FileMode.OpenOrCreate,FileAccess.Write,FileShare.None);
            var disk=Read();
            if(disk.Company!=log.Company||disk.Events.Length!=log.Events.Length)return false;
            using(var f=new FileStream(path+".tmp",FileMode.Create,FileAccess.Write))Write(f,pending);
            if(FailNext){FailNext=false;throw new IOException("interrupted write");}
            File.Move(path+".tmp",path,true);
            log=pending;state=Replay(log);pending=null;return true;
        }catch(IOException){return false;}catch(UnauthorizedAccessException){return false;}
    }
    // Seats are resolved by the host, never taken from a network payload.
    public Quote Inspect(int seat,Fit item)=>new(log.Company,log.Events.Length,seat,item,Cost(item));
    public bool Confirm(int seat,Quote q,bool compatible)=>compatible&&q.Company==log.Company&&seat==q.Seat&&
        Apply(q.Revision,new Entry("buy",seat,new[]{(int)q.Item,q.Dollars}));
    public bool Crew(int seat,bool online)=>Apply(log.Events.Length,new Entry("crew",seat,new[]{online?1:0}));
    public bool Sail(int seat,int rev)=>Apply(rev,new Entry("sail",seat,Array.Empty<int>()));
    public int Generation=>state.Generation;
    public bool CloseAtHost(int rev,Manifest cargo,Loss loss)=>Apply(rev,new Entry("land",-1,new[]{(int)loss},cargo));
    public bool Pay(int seat,int rev,params int[] wages)=>Apply(rev,new Entry("pay",seat,wages));
}
