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
        // Water speed past the rudder, m/s. RudderForce times this is the push that turns the boat.
        // surge: the boat's own speed ahead, m/s. Negative when she moves astern.
        // throttle: the lever, -1 to 1. Ahead, the propeller throws water straight at the rudder, so a burst swings
        // a slow boat. A propeller's jet and the boat's speed add as squares, so the jet matters less as she speeds up.
        // Astern the jet goes the other way and the rudder stays weak.
        public static float RudderFlow(float surge,float throttle)
        {
            const float astern=1.35f; // Flow taken away by full astern, m/s.
            const float jet=21.3f;    // Full ahead's jet squared, m2/s2. 4.6 m/s at rest, 1.35 extra at Tin Minnow's top speed.
            if(throttle<=0)return surge+throttle*astern;
            float square=surge*MathF.Abs(surge)+jet*throttle; // Signed, so ahead power first cancels sternway.
            return MathF.Sign(square)*MathF.Sqrt(MathF.Abs(square));
        }
        // Hard stop: slows the boat evenly in whatever direction she moves, m/s2, and lets her settle without a jerk.
        // velocity: over the ground. From full speed it takes about 3, 3 and 5 seconds: Tin Minnow, Blue Heron, Northbound.
        // Tin Minnow's limit stays below what makes a loose tote slide (Tote.Step).
        public static V Brake(V velocity)
        {
            velocity.Y=0;
            float speed=velocity.Length();
            return speed<1e-4f?V.Zero:velocity/-speed*MathF.Min(Deck.Pick(2.6f,1.5f,.9f),2*speed);
        }
        public static float Drag(float speed) => -speed*(.085f+.026f*MathF.Abs(speed));
    }
}
