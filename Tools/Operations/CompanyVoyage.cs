using System;
using System.Linq;
using System.IO;
using Minnow;
using Minnow.Marine;

// Exercise actual company methods, including the full checkpoint. Only the lead-in cargo and berth are scripted.
sealed class CompanyVoyage
{
    readonly string path=Path.GetRandomFileName();
    readonly Guid[] ids;
    readonly Payday book;
    public int Trip=>book.Book.Generation;
    static void Require(bool ok){if(!ok)throw new InvalidDataException("company route");}
    public CompanyVoyage(bool bottom,int seats)
    {
        ids=Enumerable.Range(0,seats).Select(_=>Guid.NewGuid()).ToArray();
        book=new Payday(Company.Trial(),b=>PortCodec.Save(path,b),27);
        Join(book);
        var rods=default(Fishery);
        for(int n=0;n<6;n++)
        {
            for(int k=0;k<4;k++)rods.Hold.Land();
            rods.Hold.FrozenCents=rods.Hold.CurrentCents;rods.Hold.Latch();
        }
        for(int i=0;i<3;i++){Sail();Land(rods);Pay(book);}
        Buy(Installation.Net);
        if(bottom)
        {
            while(book.Book.Period<2 || !book.Book.Continue) // Contract two lasts two to four days.
            {
                Sail();
                var f=default(Fishery);
                var rows=Enumerable.Range(0,24).Select(j=>new CargoItem(1+j/12,j%12,2,j,MarketFish.Herring,
                    0,110,Custody.Box,j/4,0)).ToArray();
                Require(book.TransferCargo(Trip,0,ref f,rows));Land(f);Pay(book);
            }
            Buy(Installation.Heron);Buy(Installation.Rack);
        }
        var job=book.Book.Offers()[0]; // Sail signs the first offer.
        Sail();
        Require(book.Book.Contract.Equals(job) && book.Book.Target==job.Target);
    }
    void Join(Payday p)
    {
        for(int i=0;i<ids.Length;i++)Require(p.Join(ids[i],"Member "+i,(ulong)i+1)==i);
    }
    void Sail()=>Require(book.Depart(1,book.Book.Revision));
    void Buy(Installation item)=>Require(book.PurchaseFit(1,book.Book.Revision,Trip,item,Commercial.Cost(item),_=>true));
    void Pay(Payday p)
    {
        int rev=p.Book.Revision;int[] wage=new int[ids.Length];wage[1]=1;
        Require(p.Pay(1,rev,wage)&&!p.Pay(1,rev,wage));
    }
    void Land(Fishery state)
    {
        var dock=new Frame(Harbor.Berth,System.Numerics.Quaternion.Identity,default,default,default);
        book.Observe(default);
        Require(book.SetLines(1,Trip,book.Book.Lines,dock,true));
        int g=Trip,l=book.Book.Lines;
        Require(book.Bell(2,g,l,dock,state)&&!book.Bell(1,g,l,dock,state));
    }
    public int Sell(Voyage v,Manifest manifest)
    {
        Require(v.Epoch==Trip && manifest.Trip==Trip && manifest.Epoch==Trip && manifest.Tick==v.Tick);
        v.Reconcile();
        while(Harbor.DayTicks-book.Left<v.Tick)Require(!book.Tick(v.Host.Fishing));
        var rows=manifest.Items.Select(p=>{
            var c=v.Lot(p.Lot)[p.Offset];
            Require(c.Air==p.Air&&c.Fish.Group==p.School&&c.Fish.Index==p.Sample);
            var kind=p.Kind switch { FishId.Mackerel=>MarketFish.Mackerel,FishId.Herring=>MarketFish.Herring,
                FishId.Cod=>MarketFish.Cod,FishId.Halibut=>MarketFish.Halibut,_=>throw new InvalidDataException()};
            var where=p.Place switch { Site.Box=>Custody.Box,Site.Bait=>Custody.Bait,Site.Lost=>Custody.Lost,
                _=>throw new InvalidDataException()};
            return new CargoItem(p.Lot,p.Offset,p.School,p.Sample,kind,p.Air,c.Fish.Grams,where,p.Slot,
                p.Ice,p.Cut,c.Gear==Method.Longline&&c.Hook>0);
        }).ToArray();
        Require(book.TransferCargo(Trip,0,ref v.Host.Fishing,rows)&&
            !book.TransferCargo(Trip,0,ref v.Host.Fishing,rows));
        // Remove practice ownership without invoking its cash register.
        v.Receiver.HandToCompany();
        Require(v.Receiver.Sell()==0 && v.Receiver.Sales==0);
        int prior=book.Book.Cash;
        var guest=PortCodec.ReadReport(PortCodec.Report(book.Book));
        Require(guest.LoadGrams==rows.Where(p=>p.Place==Custody.Box).Sum(p=>p.Grams));
        Land(v.Host.Fishing);
        var loaded=new Payday(PortCodec.Load(path),b=>PortCodec.Save(path,b),27);
        Join(loaded);
        var slip=loaded.Book.Last;
        Require(slip.Gross==manifest.Sale(false,Loss.None)&&slip.Audit.Count==rows.Length&&
            loaded.Book.Cash==prior+slip.Gross && slip.Audit.Sum(p=>p.Grams)==rows.Sum(p=>p.Grams));
        Pay(loaded);
        var disk=PortCodec.Load(path);
        var report=PortCodec.Report(disk);
        Require(PortCodec.ReadReport(report).Cash==prior+slip.Gross-1);
        Console.WriteLine($"PASS CFY5 Q{disk.Period} seats={ids.Length} trip={v.Epoch} items={rows.Length} grams={guest.LoadGrams} sale={slip.Gross} credit={disk.Banked} wallet={disk.Members[1].Wallet} report={report.Length}B");
        return slip.Cargo.Sum(c=>c.Cents);
    }
}
