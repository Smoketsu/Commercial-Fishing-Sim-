using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Two-bone reach for the crew's arms and legs. Pure geometry, so it is tested without Unity.
    public static class CrewLimb
    {
        // Returns where the elbow or knee goes. hand: where the limb should end. It moves nearer when out of reach,
        // so a sleeve never stretches. root: shoulder or hip. upper, lower: bone lengths in metres. bend: the way the joint points.
        public static V Joint(V root,ref V hand,float upper,float lower,V bend)
        {
            var way=hand-root;
            float asked=way.Length();                           // Distance the caller wants, metres.
            var axis=asked>.0001f ? way/asked:-V.UnitY;
            float d=Math.Clamp(asked,Math.Abs(upper-lower)+.001f,(upper+lower)*.999f);
            hand=root+axis*d;
            var side=bend-axis*V.Dot(bend,axis);                // The part of bend square to the limb.
            if(side.LengthSquared()<.0001f)side=V.Cross(axis,Math.Abs(axis.X)<.9f ? V.UnitX:V.UnitZ);
            float along=(upper*upper-lower*lower+d*d)/(2*d);    // How far down the straight line the joint sits.
            return root+axis*along+V.Normalize(side)*MathF.Sqrt(Math.Max(0,upper*upper-along*along));
        }
    }
}
