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

        // Share of the sideways pull left for a fish at this angle from straight ahead, radians: all of it up to 90 degrees, none from 150.
        // Without it the rod and the view would flip from one side to the other when a fish crosses behind the player.
        static float Beside(float angle)=>1-RodMotion.Ramp((Abs(angle)-90*Rad)/(60*Rad));
        // How a pull turns the view: down by up to 1.6 degrees, and to the side the fish is on by up to 3. fish: its place from the eye, metres. tug: see RailPlayback.Tug.
        public static Q Drawn(V fish,float tug)
        {
            float angle=Atan2(fish.X,fish.Z); // To the fish, radians.
            return Q.CreateFromYawPitchRoll(RodMotion.Give(tug)*Beside(angle)*Math.Clamp(.15f*angle,-3*Rad,3*Rad),1.6f*tug*Rad,0);
        }

        // Angles to a point seen from the eye, degrees: to the right, and down.
        static (float right,float down) Angles(V p)=>(Atan2(p.X,p.Z)/Rad,Atan2(-p.Y,Sqrt(p.X*p.X+p.Z*p.Z))/Rad);
        // Share of the zoom and turn for a target there, 0 to 1: none far to the side, almost straight down or behind.
        static float Share(V p)
        {
            var (right,down)=Angles(p);
            return p.Z>.01f ? (1-RodMotion.Ramp((Abs(right)-30)/32))*(1-RodMotion.Ramp((Abs(down)-68)/18)):0;
        }
        // The surface disturbance is visible through a dive. Aim partway down
        // the leader, avoiding a hard lock on the moving mouth under a wave.
        // localTarget: the target from the eye, metres. levelTarget: the same for an eye that looks the same way but level. For a player who
        // looks down, a fish under or just behind their feet counts as ahead in the first, never in the second. The smaller share of the two counts.
        public void Step(V localTarget,V levelTarget,bool active,float dt)
        {
            var (horizontal,vertical)=Angles(localTarget);
            float weight=active ? Min(Share(localTarget),Share(levelTarget)):0;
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
        // fish: the hooked fish's place from the eye, metres. The rod swings to the side it runs to, as far as it pulls.
        public static void Rig(RodMotion rod,float fov,float aspect,bool fighting,V fish,out V grip,out Q aim)
        {
            float half=Tan(fov*Rad*.5f);
            grip=rod.Grip;
            grip.Y*=Math.Clamp(half/.65f,.8f,1);
            aim=rod.Aim;
            if(!fighting) return;
            grip.X+=.032f;
            grip.Z+=Max(0,.67f-half)*.55f;
            aim=Q.CreateFromAxisAngle(V.UnitY,.09f)*aim;
            // angle: to the fish from the hands, radians. toward: how far the rod may turn to it, .7 at most.
            float angle=Atan2(fish.X-grip.X,fish.Z-grip.Z),toward=Math.Clamp(angle,-.7f,.7f);
            var shaft=V.Transform(V.UnitZ,aim);
            aim=Q.CreateFromAxisAngle(V.UnitY,.9f*RodMotion.Give(rod.Tug)*Beside(angle)*(toward-Atan2(shaft.X,shaft.Z)))*aim;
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
            // The same to the sides, for a fish that swings the rod in a narrow window. edge: angle from the middle of the view to
            // nearly its side. left, right: how far the shaft must turn back from each, radians.
            float edge=Atan(half*aspect*.92f),left=0,right=0;
            p=V.UnitZ*RodMotion.Fore;joint=Q.Identity;
            for(int i=0;i<RodMotion.Sections;i++)
            {
                joint*=rod.Joint(i);
                p+=V.Transform(V.UnitZ*RodMotion.Section,joint);
                var offset=V.Transform(p,aim);
                float radius=Max(.01f,Sqrt(offset.X*offset.X+offset.Z*offset.Z)),point=Atan2(offset.X,offset.Z); // point: angle to this part of the rod.
                float Room(float x,float z)=>Asin(Math.Clamp((x*Cos(edge)+z*Sin(edge))/radius,0,1)); // How far past the edge angle this point may turn, because the grip is nearer the middle.
                left=Max(left,-edge-Room(grip.X,grip.Z)-point);
                right=Max(right,point-edge-Room(-grip.X,grip.Z));
            }
            aim=Q.CreateFromAxisAngle(V.UnitY,left-right)*aim;
        }
    }
}
