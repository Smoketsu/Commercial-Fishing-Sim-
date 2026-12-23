using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Bell Bank's coast for the main game, which brings its own boat, sky, clock and fish. The practice stays as it was.
    public sealed partial class BellPractice
    {
        bool visiting; // Built by the main game. The practice's own loop never starts.
        // ocean and eyes: the scene's sea and camera. surfaces: textured materials, or null for flat colours.
        public static BellPractice Visit(Ocean ocean,Camera eyes,Material[] surfaces)
        {
            var b=new GameObject("Bell Bank").AddComponent<BellPractice>();
            b.visiting=true;b.ocean=ocean;b.eyes=eyes;b.portSurfaces=surfaces;
            b.Coast();
            foreach(var at in BellPort.Lanterns) // The practice sets its own light, so only the main game gets these.
                Floodlight.Hang(b.transform,BellWater.P(at.X,at.Z).U()+Vector3.up*at.Y,BellWater.P(at.X,at.Z).U()+Vector3.up*.65f,Floodlight.DockLux);
            return b;
        }
        // seconds: the host's clock, so every player hears the bells together. boat: the hull. gain: the player's environment volume.
        public void Present(float seconds,V boat,float gain)
        {
            foreach(var bell in bells)bell.volume=.82f*gain;
            surf.volume=.52f*gain;ice.volume=.28f*gain;
            MoveCoast(seconds,boat);
        }
    }
}
