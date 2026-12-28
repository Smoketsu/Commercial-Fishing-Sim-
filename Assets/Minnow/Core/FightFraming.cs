using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // All corrections are relative to this frame's unmodified eye, never the
    // last rendered camera. They have no path back into commands or prediction.
    public struct FightFraming
    {
        const float Rad=PI/180;
        float yaw,pitch,zoom;
        public float VerticalFov(float setting)=>setting-zoom*Min(16,Max(0,setting-55));
        public Q Rotation=>Q.CreateFromYawPitchRoll(yaw*Rad,pitch*Rad,0);

        // How far a pull of the fish takes the view down. tug: see RailPlayback.Tug. 1.6: the most, in degrees.
        public static Q Dip(float tug)=>Q.CreateFromAxisAngle(V.UnitX,1.6f*tug*Rad);

        // The surface disturbance is visible through a dive. Aim partway down
        // the leader, avoiding a hard lock on the moving mouth under a wave.
        public void Step(V localTarget,bool active,float dt)
        {
            float horizontal=Atan2(localTarget.X,localTarget.Z)/Rad;
            float vertical=Atan2(-localTarget.Y,Sqrt(localTarget.X*localTarget.X+
                localTarget.Z*localTarget.Z))/Rad;
            float weight=active && localTarget.Z>.01f ?
                (1-RodMotion.Ramp((Abs(horizontal)-30)/32))*
                (1-RodMotion.Ramp((Abs(vertical)-68)/18)):0;
            dt=Math.Clamp(dt,0,.1f);
            float Approach(float current,float desired,float speed)
            {
                float delta=(desired-current)*(1-Exp(-7*dt));
                return current+Math.Clamp(delta,-speed*dt,speed*dt);
            }
            yaw=Approach(yaw,weight*Math.Clamp(horizontal*.45f+5,-8,8),32);
            pitch=Approach(pitch,weight*Math.Clamp((vertical-1)*.83f,-12,36),56);
            zoom+=(weight-zoom)*(1-Exp(-3.1f*dt));
        }

        // Compose the local grip and shaft independently of the lens. Protect
        // the high tip at narrow FOV while retaining the player's lift stroke.
        public static void Rig(RodMotion rod,float fov,float aspect,bool fighting,out V grip,out Q aim)
        {
            float half=Tan(fov*Rad*.5f);
            grip=rod.Grip;
            grip.Y*=Math.Clamp(half/.65f,.8f,1);
            aim=rod.Aim;
            if(!fighting) return;
            grip.X+=.032f;
            grip.Z+=Max(0,.67f-half)*.55f;
            aim=Q.CreateFromAxisAngle(V.UnitY,.09f)*aim;
            // Bound the whole bent shaft, including the hook-set peak. A small
            // downward cant keeps the tip below the top edge even at 55 degrees.
            float limit=Atan(half*.83f);
            var p=V.UnitZ*RodMotion.Fore;
            var joint=Q.Identity;
            float cant=0;
            for(int i=0;i<RodMotion.Sections;i++)
            {
                joint*=rod.Joint(i);
                p+=V.Transform(V.UnitZ*RodMotion.Section,joint);
                var offset=V.Transform(p,aim);
                float radius=Sqrt(offset.Y*offset.Y+offset.Z*offset.Z);
                float margin=(grip.Z*Sin(limit)-grip.Y*Cos(limit))/Max(.01f,radius);
                cant=Max(cant,Atan2(offset.Y,offset.Z)-limit-Asin(Math.Clamp(margin,0,1)));
            }
            aim=Q.CreateFromAxisAngle(V.UnitX,cant)*aim;
            grip.X=Min(grip.X,grip.Z*half*aspect*.68f);
        }
    }
}
