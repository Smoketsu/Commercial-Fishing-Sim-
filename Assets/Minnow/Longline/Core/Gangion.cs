using System;
using static System.MathF;
using V=System.Numerics.Vector3;
namespace Minnow.Longline
{
    // One physical branch per deployed hook. World Y is positive up. The hook
    // eye follows the jaw. Only the tension pulling away from the knot does work.
    public sealed class Gangion
    {
        public const float Length=.94f;
        public V Eye,Velocity,Pull;
        public float Phase,Effort,Yaw,Pitch,Bank,Open,Strain,Elapsed,Lift,Shock;
        public bool Started,Attached;
        public static float Smooth(float f)
        {
            f=Math.Clamp(f,0,1);return f*f*(3-2*f);
        }
        public static float Bend(bool flat,int j,float phase,float effort)
        {
            // Same rear-biased travelling wave as the revised 1.8 rigs.
            float rear=Max(0,j-1);
            float angle=flat?.07f+.16f*rear+.14f*rear*rear:.16f+.32f*rear+.26f*rear*rear;
            return angle*effort*Sin(phase-j*(flat?.68f:.76f));
        }
        public void Step(Hook h,float time,float floor,V current,bool loaded,float standOff=0)
        {
            const float dt=Set.Dt;
            var tie=h.P;
            if(!Started)
            {
                Started=true;Eye=tie+new V(.55f,.28f,.13f);
                Velocity=current;Phase=h.Id*1.3f;
            }
            bool flat=h.Kind==Species.Halibut;
            if(h.Reserved&&!Attached)
            {
                Attached=true;Elapsed=0;Shock=1;Pitch=flat?.095f:.27f;Effort=flat?.89f:1.18f;
                Velocity+=new V(-.49f,.26f,-.42f);
            }

            var flow=new V(current.X,0,current.Z);
            var axis=flow.LengthSquared()>.0001f?V.Normalize(flow):V.UnitX;
            var side=V.Cross(axis,V.UnitY);
            float bed=floor+.046f;
            var aim=tie+axis*.66f+side*(.07f+.067f*Sin(1.9f*time+h.Id));
            aim.Y=Max(bed,tie.Y+.19f*Min(1,Abs(h.Velocity.Y)));
            if(h.Soak>0)aim.Y=Max(tie.Y-.68f,bed+.018f+standOff+.012f*Sin(1.7f*time));
            if(h.Stripped&&standOff>0)aim.Y=bed+.004f;
            var accel=(aim-Eye)*12-Velocity*5.9f+flow*.4f;
            if(h.Reserved)
            {
                Elapsed+=dt;
                Shock=Max(0,Shock-dt*.84f);
                Lift=Math.Clamp(Lift+(loaded?dt*2.6f:-dt*.88f),0,1);
                float t=Elapsed;
                float burst=flat?Pow(.5f+.5f*Sin(t*3.35f+.27f*Sin(t*1.7f)),2):
                    Pow(.5f+.5f*Sin(t*6.6f+1.3f*Sin(t*2.36f)),5);
                float effort=flat?.18f+.43f*burst:.30f+.74f*burst;
                effort+=Shock*.7f+Lift*(flat?.55f:.68f);
                Effort+=(effort-Effort)*.16f;
                Phase+=dt*(flat?4.08f+3.86f*Effort:7.47f+6.24f*Effort);
                float sweep=Sin(t*(flat?2.15f:4.84f))*(.13f+.43f*Lift+.2f*Shock);
                float surge=.83f+(.22f+.32f*burst)*Lift+.15f*burst+.45f*Shock;
                float dive=flat?.96f+.29f*burst:.66f+.46f*burst;
                float y=flat?.11f+.045f*burst:.18f+.085f*burst;
                bed=floor+y;
                aim=tie+axis*(surge-.38f*Lift)+side*sweep;
                aim.Y=Max(bed,tie.Y+.12f-dive*Lift-.18f*Shock);
                accel=(aim-Eye)*(flat?27:45)-Velocity*(flat?6.1f:7.2f);
                if(flat)accel.Y+=Sin(Phase)*Effort*1.63f;
                else accel+=side*(Sin(Phase)*Effort*4.6f);
                float airborne=Smooth((Eye.Y-floor-.28f)/(flat?1.24f:.78f));
                float roll=flat?(.06f+.74f*airborne)*Sin(t*3.53f):.29f*Sin(Phase*.53f);
                Yaw+=((flat?.31f:.56f)*Sin(t*(flat?1.52f:3.6f))+.24f*sweep-Yaw)*.12f;
                Pitch+=((flat?.075f:.17f)*(1-airborne)-airborne*(.65f+.21f*Sin(Phase*.64f))-Pitch)*.13f;
                Bank+=(roll-Bank)*.14f;
                Open=.07f+.15f*(1+Sin(Phase*.45f))+.54f*Shock;
            }
            Velocity+=accel*dt;
            Eye+=Velocity*dt;
            if(Eye.Y<bed){Eye.Y=bed;Velocity.Y=Max(0,Velocity.Y);}
            var d=Eye-tie;float len=d.Length();var n=d/Max(len,.0001f);
            float impulse=Max(0,len-Length)/dt;
            if(impulse>0)
            {
                Eye=tie+n*Length;
                // Project the outward component only, retaining tangential swimming.
                Velocity-=n*Max(0,V.Dot(n,Velocity));
            }
            // Small rendered movements produce a readable, bounded game load.
            float demand=Attached&&h.Reserved?Min(1,impulse*3.6f):0;
            Strain+=(demand-Strain)*(demand>Strain?.41f:.18f);
            if(len<Length-.005f)Strain=0;
            Pull=n*Strain*(flat?1110:580);
        }
    }
}
