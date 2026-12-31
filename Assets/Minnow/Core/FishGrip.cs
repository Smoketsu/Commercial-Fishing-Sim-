using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // While Held, Rod.Timer is the age of this grip, independent of the saved deck timer.
    // The host and the two views use the same thrash phase. Rendering never rolls dice.
    public static class FishGrip
    {
        public const int Safe=150,Peak=30,Recover=15;
        public static int Period(int fish)=>112+fish%41;
        public static int Beat(Rod r)=>r.Phase!=RodPhase.Held || r.Timer<=Safe ? -1:
            (r.Timer-Safe)%Period(r.Fish);

        public static float Strength(Rod r)
        {
            int t=Beat(r);
            if(t<=0 || t>=Peak+Recover) return 0;
            return t<Peak ? Sin(t*(PI*.5f/Peak)):Cos((t-Peak)*(PI*.5f/Recover));
        }
        public static float Twist(Rod r)=>Strength(r)*Sin(Beat(r)*.69f);
        public static V Shift(Rod r)
        {
            float power=Strength(r);
            return new V(.029f*Twist(r),power*(.036f-.024f*Cos(Beat(r)*.69f)),.031f*power);
        }
    }

    public sealed partial class Watch
    {
        void GripStep(ref Rod r,int n,int i,Frame hull)
        {
            if(r.Timer==ushort.MaxValue) r.Timer=(ushort)(r.Timer-FishGrip.Period(r.Fish));
            r.Timer++;
            var sailor=Crew[i];
            if(sailor.Gloves!=0 || FishGrip.Beat(r)!=FishGrip.Peak) return;

            // Actual deck speed must exceed ordinary walking. Holding Shift in place is safe.
            bool running=Fishery.Flat(deckMotion[i]).LengthSquared()>3.4f*3.4f;
            int seed=unchecked(Fishing.TripSeed*7919+r.Fish*104729+r.Revision*397+Now);
            var roll=new Random(seed);
            if(roll.Next(100)>=(running ? 25:15)*Fishing.Mark(r).Scale) return; // A long fish gets away more often than a short one.

            // A short wriggle away from the wrists. Never aim at a receiver or a tray.
            V forward=Forward(sailor);
            V side=V.Cross(V.UnitY,forward);
            V kick=forward*(1.75f+.5f*(float)roll.NextDouble())+V.UnitY*1.75f+
                side*((float)roll.NextDouble()-.5f)*.9f;
            V chest=sailor.Pos+V.UnitY*(sailor.Height-.46f);
            if(!TakeFlight(ref r,i,n,hull,chest,chest+forward*.54f,kick))
                DropCatch(ref r,n);
            Pose(i,HandPose.Fumble,19);
        }
    }
}
