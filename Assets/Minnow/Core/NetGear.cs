using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum NetOrder : byte { Claim, Release, Pay, Recover, Brake, Stop, ResetStop, Cut }
    public enum NetDrive : byte { Brake, Paying, Recovering, Stopped, Cut }

    // One per practice Watch. Positions are world metres, lengths are wet headline metres.
    // The stowed tail between the roller and the water is outside the length counter.
    public sealed class NetGear
    {
        public const float Capacity=110, Pitch=3, Drop=5;
        public const int MaxNodes=37; // ceil(110 / 3)
        public static readonly V Roller=new V(-2.38f,1.24f,-5.12f);
        public static readonly V Lever=new V(-1.28f,1.08f,-4.42f);
        public static readonly Block Drum=new Block("Net winch",-1.68f,.63f,-4.96f,.96f,1.26f,.74f);
        public static readonly Block Console=new Block("Net controls",-1.3f,.54f,-4.44f,.27f,1.08f,.32f);
        public static readonly Block Davit=new Block("Brail pedestal",-2.1f,1.3f,-4.20f,.25f,2.6f,.25f);
        public static readonly Block Well=new Block("Receiving well",-1.78f,.425f,-3.49f,.72f,.85f,.78f);
        public static bool Blocked(V p,float height,float radius=Deck.Radius)=>
            Drum.Contains(p,radius,height)||Console.Contains(p,radius,height)||
            Davit.Contains(p,radius,height)||Well.Contains(p,radius,height);
        public static bool Masked(int n)=>n==1 || n==2;
        public static bool Reach(Sailor s,bool aim)
        {
            if(s.Id==0 || s.Mode!=Mode.Deck || s.Pos.Z> -3.56f || s.Pos.X>-.2f) return false;
            V eye=s.Pos+V.UnitY*(s.Height-.15f),d=Lever-eye;
            if(d.LengthSquared()>1.42f*1.42f) return false;
            for(int j=1;j<10;j++)
            {
                V p=eye+d*(j*.1f);
                if(Drum.Contains(p,.01f,.01f)||Well.Contains(p,.01f,.01f)||Davit.Contains(p,.01f,.01f))return false;
            }
            if(!aim)return true;
            float pitch=s.Pitch*.017453293f;
            V facing=Motor.Wish(new Command{Yaw=s.Yaw,Z=1})*MathF.Cos(pitch)-V.UnitY*MathF.Sin(pitch);
            return V.Dot(facing,d)>.77f*d.Length();
        }
        public ulong Owner {get;private set;}
        public int Revision {get;private set;}
        public NetDrive Drive {get;private set;}
        public float Length {get;private set;}
        public float Speed {get;private set;}
        public V Reaction {get;private set;}
        public bool Relief {get;private set;}
        public int Count {get;private set;}
        public int ReturnTicks {get;private set;}
        public bool Piled {get;private set;}
        bool departed;
        void ClearApproach()
        {
            ReturnTicks=0;
            departed=Piled=false;
        }
        public float Load=>Reaction.Length();
        public V Top(int i)=>top[i];
        public V Lead(int i)=>lead[i];
        public int Released(int i)=>released[i];
        readonly V[] top=new V[MaxNodes],lead=new V[MaxNodes],velocity=new V[MaxNodes],
            bottomVelocity=new V[MaxNodes],before=new V[MaxNodes],bottomBefore=new V[MaxNodes];
        readonly int[] released=new int[MaxNodes];
        int clock,wait;
        bool Moving=>Drive==NetDrive.Paying || Drive==NetDrive.Recovering;
        public void Reset()
        {
            ClearApproach();Count=clock=0;Length=0;Reaction=V.Zero;Relief=false;
            Set(NetDrive.Brake,0);
        }
        void Set(NetDrive drive,ulong owner)
        {
            Drive=drive;Owner=owner;Revision++;Speed=0;wait=0;
        }
        public void Leave(ulong id)
        {
            if(id!=0 && Owner==id)Set(NetDrive.Brake,0);
        }
        public bool Request(Sailor s,bool free,NetOrder order,int revision)
        {
            if(s.Id==0 || Drive==NetDrive.Cut)return false;
            if(order==NetOrder.Stop && Reach(s,false) && Drive!=NetDrive.Stopped)
            {
                Set(NetDrive.Stopped,0);return true;
            }
            // Reliable edges share one ordered channel. A very short click can be
            // released before the client receives the new running revision.
            if(order==NetOrder.Brake && s.Id==Owner && Moving &&
               (revision==Revision || revision==Revision-1))
            {Set(NetDrive.Brake,Owner);return true;}
            if(order==NetOrder.Release && s.Id==Owner &&
               (revision==Revision || (Moving && revision==Revision-1)))
            {Leave(s.Id);return true;}
            if(revision!=Revision || !free || !Reach(s,Owner!=s.Id)) return false;
            if(Drive==NetDrive.Stopped)
            {
                if(order==NetOrder.Cut && Count>0)
                {
                    Reset();Set(NetDrive.Cut,0);return true;
                }
                if(order!=NetOrder.ResetStop)return false;
                Set(NetDrive.Brake,s.Id);return true;
            }
            if(order==NetOrder.Claim && Owner==0){Set(NetDrive.Brake,s.Id);return true;}
            if(s.Id!=Owner || Moving)return false;
            if(order==NetOrder.Pay && Length<Capacity)Set(NetDrive.Paying,Owner);
            else if(order==NetOrder.Recover && Length>0)Set(NetDrive.Recovering,Owner);
            else return false;
            wait=6;
            return true;
        }

        static V Limit(V v,float limit)
        {
            float d=v.LengthSquared();
            return d>limit*limit ? v*(limit/MathF.Sqrt(d)):v;
        }
        // Tension only. Slack folds rather than pushing the next panel away.
        static void Span(ref V a,ref V b,float rest)
        {
            V d=b-a;float length=d.Length();
            if(length<=rest)return;
            V fix=d*(.5f*(length-rest)/length);
            a+=fix;b-=fix;
        }
        static void Anchor(ref V p,V end,float length)=>p=end+Limit(p-end,length);
        void Flow(int i,V[] points,V[] speeds,float target,float spring,float damping)
        {
            V p=points[i],v=speeds[i];
            v.Y+=(spring*(target-p.Y)-damping*v.Y)*Motor.Dt;
            float drag=1/(1+Motor.Dt*(.84f+.56f*v.Length()));
            v.X*=drag;v.Z*=drag;
            points[i]=p+Limit(v,7)*Motor.Dt;
        }
        public void Step(Frame f,ISea sea,Sailor operatorState,bool free,Command input)
        {
            const float dt=Motor.Dt;
            clock++;
            if(Owner!=0 && (operatorState.Id!=Owner || !free || !Reach(operatorState,false)))Leave(Owner);
            if(Moving)
            {
                bool held=input.Seq>0 && input.Has(Buttons.Reel) &&
                    input.Has(Buttons.Sprint)==(Drive==NetDrive.Recovering);
                if(input.Has(Buttons.Ease) || (!held && wait==0)) Set(NetDrive.Brake,Owner);
                else if(held)
                {
                    wait=0;
                    float target=Drive==NetDrive.Paying ? 2.55f : -1.75f*Math.Clamp(1-Load/5600,.15f,1);
                    Speed+=Math.Clamp(target-Speed,-dt*4,dt*4);
                }
                else wait--;
            }
            // Passive clutch can yield under strain even when the motor is stopped.
            Relief=Load>3600 && Length<Capacity && Count>0;
            if(Relief && Drive==NetDrive.Recovering)Set(NetDrive.Brake,Owner);
            float slip=Relief ? Math.Clamp((Load-3600)/900,0,1.4f):0;
            Length=Math.Clamp(Length+dt*(Speed+slip),0,Capacity);
            if((Drive==NetDrive.Paying && Length>=Capacity) ||
               (Drive==NetDrive.Recovering && Length<=0))Set(NetDrive.Brake,Owner);
            int n=Math.Min(MaxNodes,(int)MathF.Ceiling(Length/Pitch));
            if(n==0){ClearApproach();Count=0;Reaction=V.Zero;Relief=false;return;}

            V roller=f.World(Roller);
            V wet=roller+f.Direction(new V(-.41f,0,-.41f));
            wet.Y=sea.Height(wet)+.08f;
            for(int i=Count;i<n;i++)
            {
                top[i]=wet;lead[i]=wet-V.UnitY*.12f;
                velocity[i]=bottomVelocity[i]=V.Zero;released[i]=clock;
            }
            Count=n;
            for(int i=0;i<n;i++)
            {
                before[i]=top[i];bottomBefore[i]=lead[i];
                float water=sea.Height(top[i])+.08f;
                float depth=MathF.Min(Drop,.12f+(clock-released[i])*dt*.92f);
                Flow(i,top,velocity,water,48,10);
                Flow(i,lead,bottomVelocity,water-depth,11,5);
            }
            int last=n-1;
            float tail=Length-last*Pitch;
            V pull=top[last]-wet;
            float dist=pull.Length();
            V unit=dist>.0001f ? pull/dist : V.Zero;
            float separating=V.Dot(velocity[last]-f.At(roller),unit)-Speed;
            float tension=dist<tail-.035f ? 0 : MathF.Max(0,(dist-tail)*9200+separating*460);
            // Solve from the free marker to the feed, then propagate back through the net.
            for(int k=0;k<6;k++)
            {
                Anchor(ref top[last],wet,tail+.025f);
                Anchor(ref lead[last],wet,tail+.25f);
                for(int j=0;j<n;j++)
                {
                    int i=k%2==0 ? last-j:j;
                    if(i>0)
                    {
                        Span(ref top[i-1],ref top[i],Pitch);
                        Span(ref lead[i-1],ref lead[i],Pitch);
                    }
                    Span(ref top[i],ref lead[i],Drop);
                    lead[i].Y=MathF.Min(lead[i].Y,top[i].Y-.06f);
                }
            }
            Anchor(ref top[last],wet,tail+.025f);
            Anchor(ref lead[last],wet,tail+.25f);
            // Sum horizontal panel spans. The marker alone can be near the
            // roller on both a clean return and a pile of unspread floats.
            float spread=0;
            V drag=V.Zero;
            for(int i=0;i<n;i++)
            {
                V span=top[i]-(i==last ? wet:top[i+1]);span.Y=0;
                spread+=span.Length();
                velocity[i]=Limit((top[i]-before[i])/dt,7);
                bottomVelocity[i]=Limit((lead[i]-bottomBefore[i])/dt,7);
                V v=(velocity[i]+bottomVelocity[i])*.5f;v.Y=0;
                drag-=v*(v.Length()*9f*MathF.Min(Pitch,Length-i*Pitch));
            }
            V line=top[last]-roller;
            Reaction=Limit(Limit(drag,2100)+line*(MathF.Min(tension,4800)/MathF.Max(.05f,line.Length())),5200);
            V relative=velocity[0]-f.At(roller);relative.Y=0;
            V offset=f.Local(top[0])-Roller;offset.Y=0;
            // Clear the approach after hauling back to the first panel, even
            // if the operator pays out again before the last float is aboard.
            if(Length<=Pitch)departed=false;
            else if(offset.LengthSquared()>5f*5f)departed=true;
            Piled=Length>=2*Pitch && spread<Length*.30f;
            ReturnTicks=departed && !Piled && Length>=Capacity*.7f && offset.X<=0 &&
                offset.LengthSquared()<=3.5f*3.5f && relative.Length()<=1.2f
                ? Math.Min(50,ReturnTicks+1) : 0;
        }
    }

    public sealed partial class Watch
    {
        public NetGear NetRig {get;private set;}
        // Returns false when the longline kit already uses the port rail.
        public bool FitNet(bool fitted)
        {
            if(fitted && lineFitted)return false;
            NetRig=fitted ? new NetGear():null;return true;
        }
        bool FreeForNet(Sailor s)=>CrewRules.Available(s,Box.Owner,Line.User) && !Fishing.Busy(s.Id) &&
            s.Patch==0 && s.Hands==HandPose.Idle;
        public bool NetRequest(ulong id,NetOrder order,int revision)
        {
            int slot=Find(id);
            return id!=0 && slot>=0 && NetRig!=null && NetRig.Request(Crew[slot],FreeForNet(Crew[slot]),order,revision);
        }
        void StepNet(Command[] inputs,Frame f,ISea sea)
        {
            if(NetRig==null)return;
            int i=NetRig.Owner==0 ? -1 : Find(NetRig.Owner);
            NetRig.Step(f,sea,i<0 ? default:Crew[i],i>=0 && FreeForNet(Crew[i]),i<0 ? default:inputs[i]);
        }
    }
}
