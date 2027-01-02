using System;
namespace Minnow
{
    // The integrated sun drops from 72,000 to 11,500 lux. Compensate part
    // of that loss at the lens. Keep direct light, fog and foam coupled.
    public static class StormLight
    {
        // Stops the camera opens up. intensity: storm strength, 0 to 1. It follows the sun's own fall, so
        // the light on deck only ever dims as a storm comes and only ever brightens as it leaves.
        public static float Stops(float intensity)
        {
            float lux=72000f-60500f*Math.Clamp(intensity,0,1);
            return 2.1f*MathF.Log(72000f/lux)/MathF.Log(72000f/11500f);
        }

        // The middle weather's sun, 30,000 lux, as a storm strength, so the camera opens up for it as well.
        public const float Middle=(72000f-30000f)/60500f;

        // Lift only deep cloud. The stock gradient is 8.2 EV at full rain.
        public static float Overcast(float sky)=>sky+.64f*MathF.Max(0,9.45f-sky);

        // How much storm cloud hides the open sky, 0 to 1. sky: EV from Overcast, 10 when clear and 9 in full rain.
        public static float Cover(float sky)=>Math.Clamp(10-sky,0,1);

        // EV added to the daylight sky. The clear sky dims with a low sun and with the storm's
        // weaker sun, so give a covered sky some of that back. sunY: sine of the sun's height.
        // shortcut: the lift is worked out from typical daylight figures, tune it if a dusk storm looks wrong in Unity.
        public static float SkyLift(float sky,float sunY)=>sky-10+1.6f*Cover(sky)*Math.Clamp((.6f-sunY)/.5f,0,1);

        // The nearest of steps too small to see, for the sky's exposure, which would otherwise change every frame as the sun moves.
        // Frames at the quay took 25 ms instead of 17 while the sky's brightness crept like that. value: EV.
        public static float Steady(float value)=>MathF.Round(value*50)/50;

        // Share of the sunlight that may light up the haze. intensity: storm strength, 0 to 1. Under thick cloud no beams come through,
        // and at full strength rain in front of the eye would turn several times brighter than the rain behind it. Trial.
        public static float SunHaze(float intensity)=>MathF.Max(.05f,1-intensity);

        // How strongly a lamp lights up the haze around it, 1 as in nature and 16 the most HDRP takes. The game shows the night far brighter
        // than it is, so a natural beam would be too faint to see. This gives every lamp a beam of the same brightness, whatever its strength.
        // sight: metres until two thirds is lost in haze, 2100 in clear weather and 85 in full rain. candela: the lamp's strength.
        // white: the brightness that the camera shows as white, nits.
        public static float LampHaze(float sight,float candela,float white)
        {
            float beam=.1f*MathF.Cbrt(2100/Math.Clamp(sight,1,2100)); // Brightness of the beam one metre from the lamp, as a share of white: 0.1 in clear air, 0.29 in full rain. Trial.
            // Seen from the side, haze at that distance sends back candela/(4*sight) nits along the whole line of sight.
            return Math.Clamp(beam*white*4*sight/MathF.Max(1,candela),0,16);
        }
    }
}
