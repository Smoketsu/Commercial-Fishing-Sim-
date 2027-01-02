using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;

// Scripted 20-minute work shifts and fresh landings, not a prediction of
// human catch rates. Exercise real holds, sales, training, gear and disk saves.
static class LoopBench
{
    static void Need(bool ok,string what){if(!ok) throw new Exception(what);}
    public static void Run()
    {
        using var list=new Scenarios.OldPrices(); // These books count in fish of $25.
        string dir=Path.Combine(Path.GetTempPath(),"minnow-"+Guid.NewGuid().ToString("N"));
        try
        {
            for(int size=2;size<=6;size++)
            {
                string path=Path.Combine(dir,size+".bin");
                var ids=Enumerable.Range(1,size).Select(_=>Guid.NewGuid()).ToArray();
                for(int day=1;day<=3;day++)
                {
                    var p=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),900+day);
                    for(int i=0;i<size;i++) Need(p.Join(ids[i],"Crew"+i,(ulong)i+1)==i,"Reload profile");
                    for(int i=0;i<size;i++)
                    {
                        ulong id=(ulong)i+1;int job=(int)Training.Jobs[i%3]; // Each sailor trains one job all quarter.
                        if(day==1 && job!=0) Need(p.Outfit(id,p.Book.Revision,PortAction.Train,job),"Focus");
                        if(day>1)
                        {
                            int item=day-1;
                            Need(p.Outfit(id,p.Book.Revision,PortAction.Buy,item),"Gear");
                            Need(p.Outfit(id,p.Book.Revision,PortAction.Spec,job,i%3,day-1),"Talent");
                        }
                    }
                    Need(p.Depart(1,p.Book.Revision),"Depart");
                    var people=Enumerable.Range(1,size).Select(i=>p.WorkFor((ulong)i)).ToArray();
                    foreach(var d in people){d.Credit(Contribution.Fish);d.Credit(Contribution.Box);}
                    for(int tick=0;tick<60000;tick++)
                    {
                        foreach(var d in people) d.Step(true);
                        Need(!p.Tick(default),"Early settlement");
                    }
                    var f=new Fishery();
                    for(int box=0;box<6;box++)
                    {
                        for(int k=0;k<4;k++) f.Hold.Land();
                        f.Hold.FrozenCents=f.Hold.CurrentCents;
                        f.Hold.Latch();
                    }
                    var h=new Frame(Harbor.Berth,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Harbor.Berth);
                    p.Observe(new Frame(Vector3.Zero,Quaternion.Identity,Vector3.Zero,Vector3.Zero,Vector3.Zero));
                    Need(p.SetLines(1,p.Book.Generation,p.Book.Lines,h,true),"Lines");
                    Need(p.Bell(1,p.Book.Generation,p.Book.Lines,h,f),"Sale");
                    Need(p.Pay(1,p.Book.Revision,Enumerable.Repeat(day==1 ? 50:day==2 ? 75:0,size).ToArray()),"Pay");
                }
                var saved=PortCodec.Load(path);
                Need(saved.Stage==TripStage.Cleared && saved.Days.Count==3 && saved.Banked==1800 &&
                    saved.Cash==2000-size*125 && saved.Target==Harbor.Target(size,Prices.First),"Accounts");
                for(int i=0;i<size;i++)
                {
                    var a=saved.Members[i];int job=(int)Training.Jobs[i%3];
                    Need(a.Wallet==0 && a.Training.XP[job]==288 && a.Training.Rank[job]==2 &&
                        a.Training.Kit==(Gear.Boots|Gear.Coat),"Locker lost");
                }
                Console.WriteLine($"PASS  Q1 {size} crew, target {saved.Target}, sold {saved.Banked}, treasury {saved.Cash}, 288 XP each");
            }
        }
        finally {if(Directory.Exists(dir)) Directory.Delete(dir,true);}
    }
}
