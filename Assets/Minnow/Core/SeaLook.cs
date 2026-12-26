using V=System.Numerics.Vector3;

namespace Minnow
{
    // How the water of a region looks: color, clarity, glow, small ripples and whitecaps. Runtime/Ocean.cs shows it.
    // Nothing here changes the swell, so boats float and handle the same in every look. See Docs/Water-Looks.md.
    public sealed class SeaLook
    {
        public V Color;          // Color of the light that comes back out of the water: red, green and blue, 0 to 1.
        public float Down;       // Metres one sees down into it.
        public V Glow;           // How much of the color shows everywhere (X), on high water (Y) and on steep crests (Z).
        public float Ripple;     // Strength of the small ripples against Gull Inlet's. 1 is the same.
        public float Foam;       // Amount of whitecaps against Gull Inlet's. 1 is the same.

        // The look of a region. Null in Gull Inlet, which keeps the water of the settings asset.
        public static SeaLook Of(RegionId id)=>id switch
        {
            RegionId.BellBank=>new SeaLook{Color=new V(.050f,.150f,.085f),Down=5,Glow=new V(.28f,.85f,.90f),Ripple=.85f,Foam=1.05f},   // Bottle green.
            RegionId.NeedleSound=>new SeaLook{Color=new V(.014f,.075f,.150f),Down=14,Glow=new V(.26f,.60f,.70f),Ripple=1.25f,Foam=.9f}, // Clear, almost black-blue.
            RegionId.IceStrait=>new SeaLook{Color=new V(.100f,.190f,.215f),Down=4,Glow=new V(.42f,.60f,.65f),Ripple=.6f,Foam=.75f},     // Pale steel blue, heavy.
            RegionId.WhiteShelf=>new SeaLook{Color=new V(.040f,.070f,.085f),Down=6,Glow=new V(.24f,.55f,.60f),Ripple=1.35f,Foam=1.5f},  // Dark slate, torn up by white.
            RegionId.TheSounding=>new SeaLook{Color=new V(.105f,.270f,.265f),Down=2,Glow=new V(.46f,.70f,.75f),Ripple=.8f,Foam=.9f},    // Milky turquoise from the glaciers.
            _=>null
        };
    }
}
