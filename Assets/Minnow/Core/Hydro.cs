using System;
using V = System.Numerics.Vector3;
namespace Minnow
{
    public static class Hydro
    {
        public const int Points=12;
        public static V Sample(int i) => new V((i%3-1)*Deck.Pick(1.78f,2.2f,3.05f),Keel,(i/3-1.5f)*Deck.Pick(2.86f,4.6f,9));
        public const float HeronKeel=-2.5f;
        public static float Keel=>Deck.Pick(-1.48f,HeronKeel,NorthboundHull.Keel); // Height of the buoyancy probes, deck metres.
        // Per-probe support at rest equals one twelfth of the empty hull weight.
        public static float Lift(float depth,float verticalSpeed,float emptyMass,float draft,float damping)
        {
            if (depth<=0) return 0;
            float support=9.81f*depth/draft-damping*verticalSpeed*MathF.Min(1,depth/.28f);
            return Math.Clamp(support,0,34)*emptyMass/Points;
        }
        public static V Centre(float dry,float ballast,int side) =>
            (new V(0,Deck.Pick(-.85f,-1.1f,-1.1f),0)*dry + Deck.Cargo(side)*ballast)/(dry+ballast);
        public static V LoadedCentre(V centre,float baseMass,Bilge water,float kgPerPoint)
        {
            float port=water.Left*(kgPerPoint/50),starboard=water.Right*(kgPerPoint/50);
            return (centre*baseMass+new V(-1.28f,-1.14f,-1.7f)*port+
                new V(1.28f,-1.14f,-1.7f)*starboard)/(baseMass+port+starboard);
        }
        // Retain fine docking control and the stock cruise, neutral and astern curves.
        public static float DriveFactor(float lever,float surge,float boost)
        {
            float power=Math.Clamp((lever-.25f)/.35f,0,1);
            float fade=Math.Clamp((6.5f-surge)/3f,0,1);
            return 1+boost*power*fade*fade*(3-2*fade);
        }
        public static float Drag(float speed) => -speed*(.085f+.026f*MathF.Abs(speed));
    }
}
