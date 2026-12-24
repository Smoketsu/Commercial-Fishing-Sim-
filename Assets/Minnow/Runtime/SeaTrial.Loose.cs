using System;
using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        int looseTrip=-1;               // Trip on which the loose things last moved, its Epoch.
        float looseHeard;               // Time from which the next one may be heard, seconds. A whole table of plates may fall at once.
        Action<V,float> looseLanded;    // Hears them land. Made once, so that a frame makes no garbage.

        // Lets mugs, plates and the like slide and fall. In port, and at the start of a trip, they are all back in their places.
        // frame: the boat as drawn, with her speeds. stalled: no news from the host, so she stands still on this screen.
        void ShowLoose(Frame frame,bool stalled)
        {
            bool tidy=display.DayClock<0 || display.Epoch!=looseTrip;
            looseTrip=display.Epoch;
            if(stalled && !tidy)return;
            looseLanded??=(at,speed)=>
            {
                if(Time.unscaledTime<looseHeard)return;
                looseHeard=Time.unscaledTime+.15f;
                Spot("Latch",at,Mathf.Clamp(speed*.08f,.08f,.3f));
            };
            view.ShowLoose(frame,Time.deltaTime,tidy,looseLanded);
        }
    }
}
