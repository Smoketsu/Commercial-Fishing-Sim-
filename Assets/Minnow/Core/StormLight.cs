using System;
namespace Minnow
{
    // The integrated sun drops from 72,000 to 11,500 lux. Compensate part
    // of that loss at the lens. Keep direct light, fog and foam coupled.
    public static class StormLight
    {
        public static float Stops(float intensity)
        {
            float t=Math.Clamp((intensity-.35f)/.65f,0,1);
            return 2.1f*t*t*(3-2*t);
        }

        // Leave the environment team's 9.55 EV change of sky type in place.
        // Lift only deep cloud. The stock gradient is 8.2 EV at full rain.
        public static float Overcast(float sky)=>sky+.64f*MathF.Max(0,9.45f-sky);
    }
}
