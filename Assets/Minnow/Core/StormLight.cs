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

        // The nearest of steps too small to see, for a sky setting that would otherwise change every frame as the sun moves.
        // Frames at the quay took 25 ms instead of 17 while the sky's brightness crept like that. value: EV, or color saturation from 0 to 1.
        public static float Steady(float value)=>MathF.Round(value*50)/50;
    }
}
