using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // The button marked DO NOT PRESS beside the red mug on the Northbound's bridge. It is a Party like the disco ball's, see Party.cs,
    // with its own music and lights. Guide: Docs/Rave.md.
    public static class Rave
    {
        public const byte On=2;                      // Party.On while it lasts. The disco ball uses 1.
        public const float Reach=1.6f;               // Metres from the eyes to the button to press it.
        public const float Aim=.94f;                 // How straight they must look at it: within 20 degrees.
        public const float Low=.3f;                  // Share of the light that is left just before the next beat.
        const float Fade=.17f;                       // Seconds in which the light of a beat falls to about a third.
        const float Slow=16;                         // Seconds once around the colours with fewer flashes. As long as the music, so that they meet where it starts over.
        // Middle of the button and of the loudspeakers over the windows, deck metres.
        public static readonly V Button=NorthboundHull.RaveBox+V.UnitY*.08f,Speaker=NorthboundHull.RaveBox+new V(-2.5f,2.1f,2.6f);

        // free: on their feet with empty hands.
        public static bool Offer(Sailor s,Frame hull,bool free)
        {
            if(Deck.Boat!=Boat.Northbound || !free || s.Mode!=Mode.Deck)return false;
            V to=hull.World(Button)-hull.World(s.Pos+V.UnitY*1.6f);float d=to.Length();
            return d<Reach && V.Dot(to/d,SeaJunk.Look(s,hull))>Aim;
        }
        // Brightness, Low to 1, at this time in the music, seconds. One soft flash on each beat is two a second. Above three a second
        // can bring on a seizure, so never add more. calm: the player has chosen fewer flashes, and the light stays even.
        public static float Glow(float time,bool calm)=>calm?.75f:Low+(1-Low)*MathF.Exp(-(time-MathF.Floor(time/Disco.Beat)*Disco.Beat)/Fade);
        // Place on the wheel of colours, 0 to 1. It jumps with each beat, or drifts when calm.
        public static float Shade(float time,bool calm)
        {
            float turns=calm?time/Slow:MathF.Floor(time/Disco.Beat)*.382f;
            return turns-MathF.Floor(turns);
        }
    }

    public sealed partial class Watch
    {
        // Player id presses the button. The music starts, takes over from the disco ball's, or stops. False when they cannot reach it.
        public bool PressRave(ulong id,Frame hull)
        {
            int i=id==0?-1:Find(id);
            if(!JunkFree(i) || junkTick-partySwitch<Disco.Switch || !Rave.Offer(Crew[i],hull,true))return false;
            StartParty(Party.On==Rave.On?(byte)0:Rave.On,id);
            return true;
        }
    }
}
