using System.Threading.Tasks;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Bell Bank's coast for the main game, which brings its own boat, sky, clock and fish. The practice stays as it was.
    public sealed partial class BellPractice
    {
        bool visiting; // Built by the main game. The practice's own loop never starts.
        static Task<BellArt> drawing; // The scenery being worked out on another thread. Null until asked for, and again once it is built.
        // Starts working the scenery out, so a crew likely to come here does not wait for it. Safe to call again.
        public static void Prepare()=>drawing??=Task.Run(()=>new BellArt());
        // Drops scenery that was worked out but never built, so that the next game starts afresh.
        public static void Forget()=>drawing=null;
        // ocean and eyes: the scene's sea and camera. surfaces: textured materials, or null for flat colours. pier: see the field.
        public static BellPractice Visit(Ocean ocean,Camera eyes,Material[] surfaces,GameObject pier)
        {
            Prepare();var task=drawing;drawing=null;var art=task.Result; // Waits here if nobody asked early enough. After an error the next visit tries again.
            var b=new GameObject("Bell Bank").AddComponent<BellPractice>();
            b.visiting=true;b.ocean=ocean;b.eyes=eyes;b.portSurfaces=surfaces;b.pier=pier;
            try
            {
                b.Coast(art);
                foreach(var at in BellPort.Lanterns) // The practice sets its own light, so only the main game gets these.
                    Floodlight.Hang(b.transform,BellWater.P(at.X,at.Z).U()+Vector3.up*at.Y,BellWater.P(at.X,at.Z).U()+Vector3.up*.65f,Floodlight.DockLux);
                return b;
            }
            catch{b.gameObject.SetActive(false);Destroy(b.gameObject);throw;} // Nothing of half a coast stays behind. Unity destroys it only at the end of the frame, so hide it first.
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
