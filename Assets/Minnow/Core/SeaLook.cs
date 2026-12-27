using Random=System.Random;
using static System.MathF;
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

        // The noon sun is yellow, so Color holds more blue than the sea shows. Under storm cloud the light is blue and would turn every sea bright cyan.
        // Color is multiplied by this there: red, green and blue. Worked out from Unity's storm pictures, see Docs/Water-Looks.md.
        public static readonly V Overcast=new V(2.2f,1.35f,.66f);

        static readonly SeaLook
            Gull=new SeaLook{Color=new V(.17f,.45f,.81f),Through=new V(0,.52f,.48f),Down=13,Glow=new V(1,.8f,.9f),Ripple=1,Foam=1},                // Blue-green, home.
            Bell=new SeaLook{Color=new V(.18f,.45f,.54f),Through=new V(.10f,.60f,.22f),Down=8,Glow=new V(1,.85f,.95f),Ripple=.85f,Foam=1.05f},     // Bottle green, thick.
            Needle=new SeaLook{Color=new V(.11f,.28f,.70f),Through=new V(0,.50f,.60f),Down=24,Glow=new V(1,.7f,.8f),Ripple=1.25f,Foam=.9f},      // Clear and dark.
            Ice=new SeaLook{Color=new V(.28f,.60f,1.14f),Through=new V(.10f,.42f,.52f),Down=5.5f,Glow=new V(1,.7f,.8f),Ripple=.6f,Foam=.75f},     // Pale steel blue, heavy.
            Shelf=new SeaLook{Color=new V(.15f,.26f,.46f),Through=new V(.05f,.32f,.40f),Down=9,Glow=new V(1,.7f,.8f),Ripple=1.35f,Foam=1.5f},      // Dark slate, torn up by white.
            Sounding=new SeaLook{Color=new V(.26f,.82f,1.28f),Through=new V(.20f,.45f,.42f),Down=3,Glow=V.One,Ripple=.8f,Foam=.9f},               // Milky turquoise from the glaciers.
            Noio=new SeaLook{Color=new V(.02f,.18f,.95f),Through=new V(0,.84f,.94f),Down=17,Glow=new V(1,.8f,.9f),Ripple=.9f,Foam=.9f};          // Clear. Its floor makes it turquoise, and without one it is deep blue.

        // Strength of the ripples over a square of sea that repeats, row by row, from .3 in a calm streak to 1. Real wind leaves such streaks lying along it.
        // size: points on a side. wind: way it blows, degrees.
        public static float[] Streaks(int size,float wind)
        {
            const int waves=24;                         // Slow waves added up into the pattern.
            var dice=new Random(4);
            float a=wind*PI/180,cos=Cos(a),sin=Sin(a);
            var sum=new float[size*size];
            float power=0;                              // Sum of the squares of the waves' heights, which gives the pattern's usual size.
            for(int n=0;n<waves;n++)
            {
                float across=2+7*(float)dice.NextDouble(),along=4*(float)dice.NextDouble()-2; // Crests over the square, across the wind and along it.
                int x=(int)Round(along*cos-across*sin),z=(int)Round(along*sin+across*cos);    // Whole ones, or the square would not repeat.
                float height=1/(1+across),phase=2*PI*(float)dice.NextDouble();
                power+=height*height/2;
                for(int i=0;i<sum.Length;i++)sum[i]+=height*Cos(2*PI*(x*(i%size)+z*(i/size))/size+phase);
            }
            for(int i=0;i<sum.Length;i++)
            {
                float share=System.Math.Clamp((sum[i]/Sqrt(power)+1.3f)/.9f,0,1); // 0 in the middle of a streak. About a fifth of the sea is under 1/2.
                sum[i]=.3f+.7f*share*share*(3-2*share);
            }
            return sum;
        }
        // The look of a region. Always the same object for the same region, so Ocean.Look can tell whether anything changed.
        public static SeaLook Of(RegionId id)=>id switch
        {
            RegionId.BellBank=>Bell,
            RegionId.NeedleSound=>Needle,
            RegionId.IceStrait=>Ice,
            RegionId.WhiteShelf=>Shelf,
            RegionId.TheSounding=>Sounding,
            RegionId.NoioBay=>Noio,
            _=>Gull
        };
    }
}
