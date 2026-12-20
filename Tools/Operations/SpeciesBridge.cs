using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using Minnow;
using Minnow.Marine;

static class SpeciesBridge
{
    // Snapshot before the practice-only Sell. The company buyer alone would settle this manifest.
    public static Manifest From(Voyage v,int trip,int capacity)
    {
        v.Reconcile();
        var items=new List<Piece>();
        var boxes=new Dictionary<FishId,(int slot,int count)>();
        int next=0;
        foreach(var c in v.Lots.SelectMany(x=>x).OrderBy(c=>c.Op).ThenBy(c=>c.Item))
        {
            if(c.State==Fate.Released)continue;
            if(c.Epoch!=v.Epoch||c.Air<0||c.State is not (Fate.Iced or Fate.Bait or Fate.Lost))
                throw new InvalidDataException("unsettled cargo");
            FishId id=c.Fish.Kind switch{
                StockKind.Mackerel=>FishId.Mackerel, StockKind.Herring=>FishId.Herring,
                StockKind.Cod=>FishId.Cod, StockKind.Halibut=>FishId.Halibut,
                _=>throw new InvalidDataException("unpriced species")};
            int slot=-1;
            if(c.State==Fate.Iced)
            {
                if(!boxes.TryGetValue(id,out var box)||box.count==4)box=(next++,0);
                slot=box.slot;boxes[id]=(slot,box.count+1);
            }
            var row=new Piece(c.Op,c.Item,c.Fish.Group,c.Fish.Index,id,c.Air,c.Product?.Cut??false,c.IceTick,
                c.State==Fate.Iced?Site.Box:c.State==Fate.Bait?Site.Bait:Site.Lost,slot);
            if(c.State==Fate.Iced&&row.Cents(v.Tick)!=c.Product.Frozen)throw new InvalidDataException("value");
            items.Add(row);
        }
        var m=new Manifest(1,trip,v.Epoch,capacity,v.Tick,items.ToArray());
        m.Validate();return m;
    }
}
