using static System.MathF;
using Q=System.Numerics.Quaternion;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Deck poses use hull axes. Held poses use the carrier's axes. The mesh
    // origin is at the mouth, 19 cm ahead of the centre of the collision proxy.
    public readonly struct CatchPose
    {
        public readonly Q Body,Rear,Fin;
        public readonly V Mouth;
        public CatchPose(Rod rod,int rail,float time,float age)
        {
            float beat=time*27+rod.Fish;
            bool held=rod.Phase==RodPhase.Held;
            float swing=rod.Phase==RodPhase.Swing ? 1-RodMotion.Ramp(age/.76f):0;
            float side=rail<3 ? 1:-1;
            float air=RodMotion.Ramp((rod.Point.Y-.052f)/.075f);
            float roll=held ? .23f+.07f*Sin(beat):-side*(1.57f+air*.57f*Sin(beat*.43f)+swing*3);
            float yaw=held ? PI/2:side*(.89f+.26f*Sin(time*3));
            float twist=FishGrip.Twist(rod);
            yaw+=.28f*twist;
            roll+=.66f*twist;
            Body=Q.CreateFromYawPitchRoll(yaw,held ? -.05f+.29f*twist:-swing*1.37f,roll);
            if(rod.Phase==RodPhase.Thrown)
                Body=Q.CreateFromYawPitchRoll(PI/2+age*5*side,Sin(age*6)*.65f,age*13);
            float flex=held ? .18f+.73f*FishGrip.Strength(rod):.23f+.5f*air;
            Rear=Q.CreateFromAxisAngle(V.UnitY,flex*Sin(beat));
            Fin=Q.CreateFromAxisAngle(V.UnitY,(flex+.25f)*Sin(beat-1.1f));
            Mouth=(held ? V.Zero:rod.Point)+V.Transform(.19f*V.UnitZ,Body);
        }
    }
}
