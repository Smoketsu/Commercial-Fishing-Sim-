using V=System.Numerics.Vector3;

namespace Minnow
{
    // How the water of a region looks: color, what shows through it, glow, small ripples and whitecaps. Runtime/Ocean.cs shows it.
    // Nothing here changes the swell, so boats float and handle the same in every look. See Docs/Water-Looks.md.
    public sealed class SeaLook
    {
        public V Color;          // Color of the light that comes back out of the water: red, green and blue. May pass 1, because Glow only lets a part of it show.
        public V Through;        // Color that hulls, ropes and fish take on under water, 0 to 1. A channel near 1 reaches far, one at 0 is gone first.
        public float Down;       // Metres until a channel at 0 in Through has 2% left. The way counts double, down and back up, so things fade in half of it.
        public V Glow;           // How much of the color shows everywhere (X), on high water (Y) and on steep crests (Z), 0 to 1.
        public float Ripple;     // Strength of the small ripples against the settings asset. 1 is the same.
        public float Foam;       // Amount of whitecaps against the settings asset. 1 is the same.

        static readonly SeaLook
            Gull=new SeaLook{Color=new V(.19f,.88f,.98f),Through=new V(0,.52f,.48f),Down=13,Glow=new V(1,.8f,.9f),Ripple=1,Foam=1},                // Blue-green, home.
            Bell=new SeaLook{Color=new V(.21f,.81f,.40f),Through=new V(.10f,.60f,.22f),Down=8,Glow=new V(1,.85f,.95f),Ripple=.85f,Foam=1.05f},     // Bottle green, thick.
            Needle=new SeaLook{Color=new V(.035f,.29f,.67f),Through=new V(0,.55f,.72f),Down=30,Glow=new V(1,.7f,.8f),Ripple=1.25f,Foam=.9f},      // Clear and dark.
            Ice=new SeaLook{Color=new V(.62f,1.38f,1.60f),Through=new V(.10f,.42f,.52f),Down=5.5f,Glow=new V(1,.7f,.8f),Ripple=.6f,Foam=.75f},     // Pale steel blue, heavy.
            Shelf=new SeaLook{Color=new V(.12f,.24f,.30f),Through=new V(.05f,.32f,.40f),Down=9,Glow=new V(1,.7f,.8f),Ripple=1.35f,Foam=1.5f},      // Dark slate, torn up by white.
            Sounding=new SeaLook{Color=new V(.78f,2.35f,2.30f),Through=new V(.20f,.45f,.42f),Down=3,Glow=V.One,Ripple=.8f,Foam=.9f};               // Milky turquoise from the glaciers.

        // The look of a region. Always the same object for the same region, so Ocean.Look can tell whether anything changed.
        public static SeaLook Of(RegionId id)=>id switch
        {
            RegionId.BellBank=>Bell,
            RegionId.NeedleSound=>Needle,
            RegionId.IceStrait=>Ice,
            RegionId.WhiteShelf=>Shelf,
            RegionId.TheSounding=>Sounding,
            _=>Gull
        };
    }
}
