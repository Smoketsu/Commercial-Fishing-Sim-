using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Presentation only. X points east, Z points north. Never advances the trip.
    public static class InletSun
    {
        public const float Span=Harbor.DayTicks*Motor.Dt;
        public static V Direction(float elapsed)
        {
            float phase=PI*Math.Clamp(elapsed/Span,0,1);
            float elevation=(6+47*Sin(phase))*PI/180;
            return new V(Cos(phase)*Cos(elevation),Sin(elevation),-Sin(phase)*Cos(elevation));
        }
    }
}
