using System.Collections.Generic;
using System;
namespace Minnow.Marine.Intake
{
    public sealed partial class Line
    {
        static Kind Local(StockKind k)=>k switch {
            StockKind.Mackerel=>Kind.Mackerel,StockKind.Herring=>Kind.Herring,
            StockKind.Pollock=>Kind.Pollock,StockKind.Cod=>Kind.Cod,
            StockKind.Halibut=>Kind.Halibut,_=>throw new ArgumentException()};
        readonly List<Catch> iced=new List<Catch>();
        public int Boxes {get;private set;}
        public int Sales {get;private set;}
        public bool Room(Catch c)=>!Closed && c.Epoch==Epoch && Bin(Station.Table).Count<4 &&
            !ranges.Contains((c.Op,c.Item));
        // Longline and rod enter the table directly. A refused handoff leaves the sender in control.
        internal bool Place(Catch c)
        {
            if(!Room(c)||c.State!=Fate.Gear||c.Air<0||c.Air>Clock)return false;
            ranges.Add((c.Op,c.Item));
            c.Product=new Item(c.Op,c.Item,Local(c.Fish.Kind),c.Air);
            Bin(Station.Table).Add(c.Product);c.State=Fate.Table;Rev++;return true;
        }
        // A wet lot can be larger than one four-item scoop. Only the accepted
        // contiguous prefix changes hands. Retry a blocked well with the same scoop.
        public int Pour(Voyage v,long lot,int first,int well,ulong actor,bool safe)
        {
            var rows=v.Lot(lot);
            if(v.Receiver!=this||rows==null||first<0||first>=rows.Count||!safe||actor==0||
               rows[first].Gear!=Method.Net||rows[first].State!=Fate.Gear||Space(well)<=0)return 0;
            long scoop=(lot<<4)+(first/4+1);
            if(Source(scoop)<0){
                if(first%4!=0)return 0;
                var kinds=new Kind[Math.Min(4,rows.Count-first)];var air=new int[kinds.Length];
                for(int i=0;i<air.Length;i++){
                    var c=rows[first+i];kinds[i]=Local(c.Fish.Kind);air[i]=c.Air;
                }
                if(!Offer(Trip,Epoch,scoop,lot,first,0,kinds,air))return 0;
            }
            if(Left(scoop)!=Math.Min(4-first%4,rows.Count-first))return 0;
            int start=bins[well].Count;
            if(!Transfer(Trip,Epoch,v.Next(),scoop,Source(scoop),Rev,actor,well,Intake.Reserve).Ok)return 0;
            var r=Transfer(Trip,Epoch,v.Next(),scoop,Source(scoop),Rev,actor,well,Intake.Tip,true);
            for(int i=0;i<r.Accepted;i++){
                var c=rows[first+i];c.Product=bins[well][start+i];c.State=Fate.Table;
            }
            return r.Accepted;
        }
        public bool FinishOne(Catch c,bool prepare=false,bool bait=false)
        {
            if(c==null||c.State!=Fate.Table||c.Epoch!=Epoch||prepare&&bait||
               (prepare||bait)&&c.Fish.Kind!=StockKind.Cod)return false;
            var bin=Array.Find(bins,b=>b.Contains(c.Product));if(bin==null)return false;
            if(!bait){
                int same=iced.FindAll(r=>r.Fish.Kind==c.Fish.Kind).Count;
                if(same%4==0 && Boxes>=6)return false;
                if(same%4==0)Boxes++;
                c.Product.Cut=prepare;
                if(c.Product.Kind!=Kind.Pollock)c.Product.Frozen=c.Product.Cents(Clock);
                c.IceTick=Clock;
                iced.Add(c);
            }
            bin.Remove(c.Product);c.State=bait?Fate.Bait:Fate.Iced;Rev++;return true;
        }
        internal void HandToCompany()
        {
            foreach(var c in iced)if(c.State==Fate.Iced)c.State=Fate.Consigned;
        }
        public int Sell()
        {
            int delta=0;
            foreach(var c in iced)if(c.State==Fate.Iced&&c.Product.Frozen>0){
                delta+=c.Product.Frozen;c.State=Fate.Sold;
            }
            Sales+=delta;return delta;
        }
    }
}
