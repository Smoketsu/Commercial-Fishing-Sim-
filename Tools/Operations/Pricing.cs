using System;
using System.IO;
using System.Linq;
using Minnow;

static partial class Trials
{
    // Drive the economics export from the same receiver and receipt used by Payday.
    // The earlier model remains an independent reference for all 60 combinations.
    static void Prices(string dir)
    {
        using var f=new StreamWriter(Path.Combine(dir,"prices.csv"));
        f.WriteLine("species,cut,grade,count,cents,on_time,tow");
        foreach(FishId id in new[]{FishId.Mackerel,FishId.Herring,FishId.Cod,FishId.Halibut})
        foreach(bool cut in id==FishId.Cod?new[]{false,true}:new[]{false})
        foreach(int age in new[]{0,12000,24000})
        for(int i=1;i<=4;i++)
        {
            var reference=Full(1,6,id);
            reference=reference with{Items=reference.Items.Take(i).Select(p=>p with{Cut=cut,Ice=age}).ToArray()};
            var kind=Enum.Parse<MarketFish>(id.ToString());
            var items=Enumerable.Range(0,i).Select(k=>new CargoItem(1,k,1,k,kind,0,500,Custody.Box,
                0,age,cut,kind==MarketFish.Halibut)).ToArray();
            var hold=new CommercialHold(1,6);
            Check(hold.Transfer(1,0,age,0,items),"pricing transfer");
            var slip=new Receipt{Cargo=hold.Batches(age)};
            int cents=slip.Cargo.Single().Cents,paid=slip.Gross;
            slip.Late=true;
            Check(cents==reference.Items.Sum(p=>p.Cents(reference.Tick)) &&
                paid==reference.Sale(false,Loss.None) && slip.Gross==reference.Sale(true,Loss.None) && slip.Credit==0,
                "commercial price mismatch");
            f.WriteLine($"{id},{(cut?1:0)},{(age==0?100:age==12000?80:50)},{i},{cents},{paid},{slip.Gross}");
        }
        Console.WriteLine("PASS 60 exact-cent commercial prices, grades, partial boxes and tow values");
    }
}
