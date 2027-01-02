using UnityEngine;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        float windy;       // Strength of the wind's spray around the boat as shown now, 0 to 1. The wind's sound and the snow follow it too.
        float windyWanted; // The strength it moves to.
        float nextWindy;   // Unscaled time in seconds at which the strength is worked out again. Ice Strait has to look along its whole coast for it.

        // Every frame at sea, before the water around the boat is drawn. Every PC works it out from the boat's place and the waves, which are the same for all.
        // contact: draws the spray.
        void BlowSpray(HullContact contact)
        {
            if(Time.unscaledTime>=nextWindy)
            {
                nextWindy=Time.unscaledTime+.5f;
                windyWanted=SeaSpray.Strength(SeaSpray.Open(display.Hull.Origin),ocean.Severity*.5f,IceNow!=null);
            }
            windy=Mathf.MoveTowards(windy,windyWanted,Time.deltaTime*.25f);
            float cross=ocean.settings?ocean.settings.crossWind*Mathf.Deg2Rad:0; // Way of the wind, radians from east toward north.
            var way=IceNow!=null?-Soundings.Unit(IceStrait.WindFrom): // The wind that the snow flies on.
                V.Lerp(new V(Mathf.Cos(cross),0,Mathf.Sin(cross)),V.UnitX*rainWay,Mathf.Clamp01(rainShown)); // In rain, the way the rain is driven.
            // Two opposite winds can cancel out halfway from one to the other. The spray then keeps its last direction.
            contact.Gale=windy;if(way.LengthSquared()>1e-6f)contact.GaleWay=V.Normalize(way);
        }
    }
}
