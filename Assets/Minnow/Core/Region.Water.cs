using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class Region
    {
        // Water of the current region. Null in Gull Inlet, whose depth, coast and schools are built into Grounds.cs.
        public static IPracticeWater Water {get;private set;}
        // Water of any region, also one the game is not in. id: the region. Null for Gull Inlet.
        internal static IPracticeWater WaterOf(RegionId id)=>id switch
        {
            RegionId.BellBank=>BellWater.Map,
            RegionId.NeedleSound=>NeedleSound.Map,
            RegionId.IceStrait=>IceStrait.Map,
            RegionId.WhiteShelf=>WhiteShelf.Map,
            RegionId.TheSounding=>SoundingMap.Map,
            RegionId.NoioBay=>NoioBay.Map,
            _=>null
        };
        // Fish of the rod schools in a water. water: one that WaterOf gives. A practice water no region uses has mackerel.
        internal static StockKind RodOf(IPracticeWater water)
        {
            foreach(var r in All)if(WaterOf(r.Id)==water)return (StockKind)(byte)r.Rod; // Both enums number these fish alike.
            return StockKind.Mackerel;
        }
        static partial void Fill()
        {
            Water=WaterOf(Now.Id);
            if(Water!=null){Coast=Water.Clearance;Bare=Water.Bare;}
            if(Water is WhiteShelf)Crab=WhiteShelf.Crab;
            if(Water is IceStrait strait)Breeze=p=>IceStrait.Chop*strait.Exposure(p);
            if(Water is NoioBay)Lee=NoioBay.Lee;
        }
    }
}
