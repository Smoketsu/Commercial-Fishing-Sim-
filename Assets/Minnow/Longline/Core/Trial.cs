using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow.Longline
{
    public enum Drill:byte { Empty, Soaked, Seven, OpenWater, Harbor, Read, Seabed, Baiting, Deployment }
    public sealed class Trial
    {
        public readonly Set Gear;
        public readonly SoundSea Sea=new SoundSea();
        public readonly Drill Mode;
        public float Speed, Course, Throttle, Turn, Sway;
        public V Centre;
        public Frame Frame;
        public const float Deg=PI/180;
        static readonly V Mid=new V(0,0,9.25f);
        public Trial(int epoch,Drill mode,int seed=1607,int count=12,int extra=0)
        {
            Mode=mode;
            bool known=mode!=Drill.OpenWater&&mode!=Drill.Harbor;
            Gear=new Set(epoch,seed,known?12:count,known,(known?12:count)+extra);
            Gear.PhysicalRack=mode==Drill.Baiting||mode==Drill.Deployment;
            Gear.PhysicalDeployment=mode==Drill.Deployment;
            Centre=Mid-Set.Guide;Centre.Y=0;
            // Start in the same descending six-hook set as the observation bench.
            // Only seed positions and bite timing. All work still goes through Command.
            if(mode==Drill.Seabed)
            {
                BottomWatch.Seed(Gear);
                Centre.Z=Mid.Z-Set.Guide.Z;
                Centre.X-=.43f;
                Gear.Loose+=extra;
                Update();
                return;
            }
            var s=Gear;bool blind=mode==Drill.Read;s.Join(1);Update();
            if(mode!=Drill.Soaked&&mode!=Drill.Seven&&!blind)return;
            for(int i=0;i<12;i++)foreach(var a in new[]{Act.Take,Act.Lift,Act.Seat,Act.Park})Must(a,i);
            Must(Act.ArmA);Must(Act.ReleaseA);Must(Act.Run);
            for(int t=0;t<2400&&s.Released<12;t++){Centre.Z+=.04f;Update();}
            Must(Act.ReleaseB);
            for(int t=0;t<650;t++)Update();
            if(mode==Drill.Soaked)return;
            Must(Act.PickB);Must(Act.Thread);
            for(int i=11;i>=7;i--)
            {
                Must(Act.Run);
                for(int t=0;t<1500&&s.Stage==Stage.Haul;t++)Update();
                if(s.Current.Reserved){Must(Act.Support);if(s.Stage==Stage.Rail)Must(Act.Support);}
                Must(Act.Unhook);
                if(s.At(Cargo.Tray)!=null)
                {
                    Must(Act.LiftTray);s.Crew[1].Pos=new V(.55f,0,6);
                    Must(Act.Lay);Must(Act.Ice);s.Crew[1].Pos=new V(-.87f,0,4.8f);
                }
            }
            // Place the rail broadside of the rock. The next haul command loads the snag.
            Course=blind?-22:90;Centre=s.Current.P+new V(2,0,1)-V.Transform(Set.Guide-Mid,Q.CreateFromAxisAngle(V.UnitY,Course*Deg));
            if(blind)s.BlindPending=true;
            Centre.Y=0;Sway=0;Update();
        }
        void Must(Act a,int i=0)
        {
            var s=Gear;
            if(!Command(1,s.Epoch,s.Revision,s.Crew[1].Lease,s.Crew[1].Seq+1,a,i))
                throw new InvalidOperationException($"Drill {a} / {i} at {s.Stage} {s.Call} with {s.Released}");
        }
        public void JoinDeck(int seat)
        {
            Gear.Join(seat);ResetMove(seat);
            if(Mode!=Drill.Baiting&&Mode!=Drill.Deployment||seat>2)return;
            var hand=Gear.Crew[seat];
            hand.Pos=new V(-1.02f,0,seat==1?4.84f:5.5f);
            hand.Yaw=seat==1?-77:-103;
            hand.Pitch=40;
        }
        public bool Command(int id,int epoch,int rev,int lease,int seq,Act a,int i)
        {
            if(Mode==Drill.Harbor&&a!=Act.Ping&&a!=Act.Brake&&a!=Act.Emergency&&a!=Act.Reset)return false;
            if(!Gear.Send(id,epoch,rev,lease,seq,a,i))return false;
            var c=Gear.Crew[id];c.Gesture=a;c.GestureTick=Gear.Tick;c.GestureSlot=i;
            return true;
        }
        public static bool Clear(V p)
        {
            if(p.X< -3.06f||p.X>3.06f||p.Z<.35f||p.Z>16.1f)return false;
            if(p.X< -1.27f&&p.Z>4.1f&&p.Z<9.17f)return false;
            if(p.X< -.82f&&p.Z<2.15f||p.X<-.79f&&p.X> -2.1f&&p.Z>2.85f&&p.Z<4.2f)return false;
            if(p.X>.89f&&p.X<2.25f&&p.Z>5.36f&&p.Z<10.25f)return false;
            if(p.Z>14.65f&&p.X> -1.95f&&p.X<1.98f)return false;
            return true;
        }
        public void Move(int id,int epoch,int lease,int serial,float x,float z,float yaw,float pitch,bool duck)
        {
            if(id<1||id>6||epoch!=Gear.Epoch||!(Abs(x)<=1&&Abs(z)<=1&&Abs(yaw)<=360&&Abs(pitch)<=90))return;
            var c=Gear.Crew[id];
            if(c.Lease!=lease||!c.Online||c.Swim||serial<=moves[id])return;
            moves[id]=serial;c.Yaw=yaw;c.Pitch=pitch;c.Duck=duck;
            velocity[id]=new V(x,0,z);c.LastMove=Gear.Tick;
        }
        readonly V[] velocity=new V[7];
        readonly int[] moves=new int[7];
        public void ResetMove(int id){moves[id]=0;velocity[id]=default;}
        public void Step()
        {
            var s=Gear;
            if(s.Stage==Stage.Closed)return;
            Turn=0;
            for(int id=1;id<=6;id++)
            {
                var c=s.Crew[id];if(!c.Online||c.Swim)continue;
                var v=s.Tick-c.LastMove>13?default:velocity[id];
                if(s.Pilot==id)
                {
                    Turn=v.X*22;Throttle=Math.Clamp(Throttle+v.Z*.03f,-1.6f,4);
                    continue;
                }
                v=V.Transform(v,Q.CreateFromAxisAngle(V.UnitY,c.Yaw*Deg))*(c.Duck?.024f:.055f)/Max(1,v.Length());
                var p=c.Pos;p.X+=v.X;if(Clear(p))c.Pos=p;
                p=c.Pos;p.Z+=v.Z;if(Clear(p))c.Pos=p;
                c.Pos.Y=.72f*Math.Clamp((c.Pos.Z-11.5f)/1.05f,0,1);
            }
            if(s.Overboard!=0||s.Pilot==0)Throttle=0;
            Speed+=Math.Clamp(Throttle-Speed,-.045f,.035f);
            var f=Frame.Direction(V.UnitZ);var right=Frame.Direction(V.UnitX);
            // Integrate the capped guide reaction exactly once on this kinematic practice hull.
            var force=s.Reaction;force.Y=0;
            Speed+=V.Dot(force,f)*Set.Dt/26500;
            Sway=Sway*.97f+V.Dot(force,right)*Set.Dt/26500;
            float moment=V.Cross(Frame.World(Set.Guide)-Centre,force).Y;
            Course+=(Turn+Math.Clamp(moment/35000,-1.2f,1.2f))*Set.Dt;
            Centre+=(f*Speed+right*Sway)*Set.Dt;Centre.Y=0;
            Update();
        }
        public void Update()
        {
            var s=Gear;Sea.Time=s.Tick*Set.Dt;
            var rot=Q.CreateFromYawPitchRoll(Course*Deg,.014f*Cos(Sea.Time),.037f*Sin(1.15f*Sea.Time));
            var p=Centre+V.UnitY*(1.2f+Sea.Height(Centre));
            Frame=new Frame(p-V.Transform(Mid,rot),rot,V.Transform(new V(Sway,0,Speed),rot),V.UnitY*(Turn*Deg),p);
            s.Step(Frame,Sea,s.SwitchedOff?0:s.RequiredUnits);
        }
    }
}
