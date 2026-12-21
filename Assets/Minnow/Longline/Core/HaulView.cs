using System;
using V=System.Numerics.Vector3;
namespace Minnow.Longline
{
    // Presentation constraints for the port rail on the practice hull. The hook
    // and fish share this anchor. No gameplay position or catch decision changes.
    public static class HaulView
    {
        public static bool OnDeck(Set s,Hook h) => s.Stage>=Stage.Rail || h.Cargo!=Cargo.None ||
            (s.Stage>=Stage.Picked && !h.Reserved);

        public static float Alongside(Set s,Hook h)
        {
            if(s.Stage!=Stage.Haul || h!=s.Current || !h.Reserved)return 0;
            return Gangion.Smooth((s.Hull.Local(h.Branch.Eye).Y+4.2f)/2.4f);
        }

        public static V Jaw(Set s,Hook h)
        {
            var p=s.Hull.Local(h.Branch.Eye);
            p.X+=(Math.Min(-3.78f,p.X)-p.X)*Alongside(s,h);
            return s.Hull.World(p);
        }

        public static V Lens(V local)
        {
            // Hull half beam 3.4 m. Ease outboard before the camera reaches
            // the keel, then release above the bulwark.
            float weight=Gangion.Smooth((local.Y+4.5f)/2.2f)*(1-Gangion.Smooth((local.Y-1.3f)/.75f));
            local.X+=(Math.Min(-3.95f,local.X)-local.X)*weight;
            return local;
        }
    }
}
