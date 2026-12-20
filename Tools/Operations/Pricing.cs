using System;
using System.IO;
using System.Linq;
using Minnow;

static partial class Trials
{
    static void Prices(string dir)
    {
        using var f=new StreamWriter(Path.Combine(dir,"prices.csv"));
        f.WriteLine("species,cut,grade,count,cents,on_time,tow");
        foreach(FishId id in new[]{FishId.Mackerel,FishId.Herring,FishId.Cod,FishId.Halibut})
        foreach(bool cut in id==FishId.Cod?new[]{false,true}:new[]{false})
        foreach(int age in new[]{0,12000,24000})
        for(int i=1;i<=4;i++)
        {
            var m=Full(1,6,id);
            m=m with{Items=m.Items.Take(i).Select(p=>p with{Cut=cut,Ice=age}).ToArray()};
            f.WriteLine($"{id},{(cut?1:0)},{(age==0?100:age==12000?80:50)},{i},{m.Items.Sum(p=>p.Cents(m.Tick))},{m.Sale(false,Loss.None)},{m.Sale(true,Loss.None)}");
        }
    }
}
