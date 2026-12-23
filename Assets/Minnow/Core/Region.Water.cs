using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class Region
    {
        // Water of the current region. Null in Gull Inlet, whose depth, coast and schools are built into Grounds.cs.
        internal static IPracticeWater Water {get;private set;}
        static partial void Fill()
        {
            Water=Now.Id switch
            {
                RegionId.BellBank=>BellWater.Map,
                RegionId.NeedleSound=>NeedleSound.Map,
                RegionId.IceStrait=>IceStrait.Map,
                RegionId.WhiteShelf=>WhiteShelf.Map,
                RegionId.TheSounding=>SoundingMap.Map,
                _=>null
            };
            if(Water!=null){Coast=Water.Clearance;Bare=Water.Bare;}
            if(Water is WhiteShelf)Crab=WhiteShelf.Crab;
            if(Water is IceStrait strait)Breeze=p=>IceStrait.Chop*strait.Exposure(p);
        }
    }
}
