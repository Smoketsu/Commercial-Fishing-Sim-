using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public enum NetOrder : byte { Claim, Release, Pay, Recover, Brake, Stop, ResetStop, Cut, Hook }
    public enum NetDrive : byte { Brake, Paying, Recovering, Stopped, Cut }

    // What a player's mouse asks of the ring net's winch, one drawn frame at a time. It runs on their own PC, because the host can miss any of it.
    public sealed class WinchMouse
    {
        public int Presses {get;private set;}=1; // One more than the presses of the left button since the game started, see Command.Press. 0 would mean a script.
        bool pressed,released,held; // The left button went down in this frame, was let go in it, and is down at its end. All three can be true on a slow frame.
        bool braked;                // The right button is down, or was in the last frame, or was clicked in this one.
        bool clicked,right,shift;   // The right button went down in this frame. It is down. Shift is down.
        bool spent;                 // This press met the right button. It runs nothing any more, even when its inputs arrive before the brake order.
        bool hauls;                 // This press met Shift. It never pays the net out, so Shift can be let go first.
        // Every frame, wherever the player is, before Order.
        // Which of two buttons changed first within a frame is unknown. It then takes the choice that leaves the winch still.
        public void Frame(bool pressed,bool released,bool held,bool clicked,bool right,bool shift)
        {
            if(pressed)Presses++;
            braked=clicked || right || this.right;
            spent=held && (braked || spent && !pressed);
            hauls=held && (shift || this.shift || hauls && !pressed);
            this.pressed=pressed;this.released=released;this.held=held;this.clicked=clicked;this.right=right;this.shift=shift;
        }
        // The keys to send while this player has the winch, or may have it already. The left button only counts once Frame has seen it go down.
        public Buttons Keys(Buttons keys)=>held && !spent && (!hauls || (keys&Buttons.Sprint)!=0) ? keys : keys&~Buttons.Reel;
        // The order this frame gives while this player has the winch, or null. by: the press it belongs to.
        // drive: what the winch does on this player's screen.
        public NetOrder? Order(NetDrive drive,out int by)
        {
            by=Presses;
            if(clicked || braked && pressed)return NetOrder.Brake;
            if(released)
            {
                if(held)by--; // It ends the press before the new one.
                return NetOrder.Brake;
            }
            if(!pressed || drive!=NetDrive.Brake || hauls && !shift)return null;
            return shift ? NetOrder.Recover : NetOrder.Pay;
        }
    }

    // One per Watch with a net fitted. Positions are world metres, lengths are wet headline metres.
    // The stowed tail between the roller and the water is outside the length counter.
    public sealed class NetGear
    {
        public const float Capacity=110, Pitch=3, Drop=5;
        // What it takes to hook the marker of a net that catches fish. The tips on screen name the same numbers.
        public const float HookNear=14;           // Farthest the marker may be from the roller, metres.
        public const float HookPace=3.09f;        // Fastest the boat may pass it, metres per second. This is 6 knots.
        public const float HookNet=Capacity*.3f;  // Least net that must be out, metres.
        public const float HookSide=2.4f;         // Farthest the marker may be to starboard of the roller, metres. This is the middle of the stern.
        const float HookReel=2;                   // Speed at which a hooked marker is drawn in to the roller, metres per second.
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
        // Set by NetHaul when this net can catch fish. Off in the plain winch practice, whose limits stay stricter.
        public bool Catching;
        public float Haul=1;          // What the drum's hauling speed is multiplied by, see Refit.
        // The marker is hooked to the boat, so the net is a closed ring. Haul then draws the bottom shut first.
        public bool Pinned {get;private set;}
        // How far the bottom is drawn shut: 0 fully open, 1 shut.
        public float Purse {get;private set;}
        // Metres of net that must stay in the water, so a pocket with fish in it cannot be wound onto the drum.
        public float Keep;
        // Someone is in the water or the drum has no power. Stops powered motion, never the brake.
        public bool Locked {get;private set;}
        const float PurseSeconds=8;   // Time to draw the bottom shut under a light load.
        const float Gathered=.03f;    // Spacing of the weights when shut, as a share of Pitch.
        float Near=>Catching?HookNear:3.5f;       // Marker must be this close to the roller, metres.
        float Closing=>Catching?HookPace:1.2f;   // and this slow beside it, metres per second,
        public float Shortest=>Catching?HookNet:Capacity*.7f; // with at least this much net out, metres.
        float gap; // Metres the hooked marker still has to be drawn in, so it does not jump to the boat. Below 0 until the next step measures it.
        float under; // The same for the bottom line below the marker. It hangs deep, so it starts farther away.
        public bool MarkerReady=>ReturnTicks==50;
        public void Lock(bool locked)
        {
            Locked=locked;
            if(locked && Moving)Set(NetDrive.Brake,Owner);
        }
        void ClearApproach()
        {
            ReturnTicks=0;Purse=0;
            departed=Piled=Pinned=false;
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
            ClearApproach();Count=clock=0;Length=Keep=0;Locked=false;Reaction=V.Zero;Relief=false;
            Set(NetDrive.Brake,0);
        }
        int taken; // Revision at which the present owner took the winch.
        // The owner's presses of the button, by their own count, see Command.Press. Inputs can be lost and can overtake orders, and this still tells one press from the next.
        int press;  // The newest one the host has heard of.
        int spent;  // Never more than press, and neither goes down before the winch changes hands. This one and those before it start nothing any more: it was braked by hand, or began before they took the winch.
        void Set(NetDrive drive,ulong owner)
        {
            Revision++;if(owner!=Owner){taken=Revision;press=spent=0;}
            Drive=drive;Owner=owner;Speed=0;wait=0;
        }
        // Starts the motor for whoever has the winch. False when the net cannot go that way now.
        // by: the press that asks for it, or 0 for a script's order.
        bool Start(NetOrder order,int by)
        {
            if(Moving || Locked)return false;
            if(order==NetOrder.Pay && Length<Capacity && !Pinned)Set(NetDrive.Paying,Owner);
            else if(order==NetOrder.Recover && Length>Keep)Set(NetDrive.Recovering,Owner);
            else return false;
            press=Math.Max(press,by);wait=6;
            return true;
        }
        public void Leave(ulong id)
        {
            if(id!=0 && Owner==id)Set(NetDrive.Brake,0);
        }
        // by: how often the sender had pressed the button when they gave the order, see Command.Press. 0 for a script, whose orders always count.
        public bool Request(Sailor s,bool free,NetOrder order,int revision,int by=0)
        {
            if(s.Id==0 || Drive==NetDrive.Cut)return false;
            if(order==NetOrder.Stop && Reach(s,false) && Drive!=NetDrive.Stopped)
            {
                Set(NetDrive.Stopped,0);return true;
            }
            // Reliable edges share one ordered channel. A very short click can be
            // released before the client receives the new running revision.
            // It also counts while a swimmer, a power cut or missing packets already brake the winch, so that it doesn't go on by itself afterwards.
            // Such a stop can come between the order to haul and this one, so any revision counts from when they took the winch.
            // It ends its own press. When the host has heard of a newer one, it is too late.
            if(order==NetOrder.Brake && s.Id==Owner && (Moving || Drive==NetDrive.Brake) &&
               revision>=taken && revision<=Revision && (by==0 || by>=press))
            {if(Moving)Set(NetDrive.Brake,Owner);spent=press=Math.Max(press,by);return true;}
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
                Set(NetDrive.Brake,s.Id);spent=press=by;return true;
            }
            // The operator or a free deckhand beside them can hook the marker. The drum brakes as the ring closes.
            if(order==NetOrder.Hook)
            {
                if(!Catching || Pinned || !MarkerReady)return false;
                gap=-1;Pinned=true;ReturnTicks=0;Piled=false;Set(NetDrive.Brake,Owner);return true;
            }
            if(order==NetOrder.Claim && Owner==0){Set(NetDrive.Brake,s.Id);spent=press=by;return true;}
            return s.Id==Owner && (by==0 || by>spent && by>=press) && Start(order,by);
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
            press=Math.Max(press,input.Press);
            bool now=input.Seq>0 && input.Press==press; // Not a late input, from before a press the host has already heard of. Number 0 means that no packet came.
            bool down=now && input.Has(Buttons.Reel),ease=now && input.Has(Buttons.Ease);
            if(ease)spent=press;
            // A late packet, a swimmer or a power cut also brakes the winch. It goes on by itself while the button is still held.
            if(Drive==NetDrive.Brake && Owner!=0 && press>spent && down)
                Start(input.Has(Buttons.Sprint)?NetOrder.Recover:NetOrder.Pay,press);
            if(Moving)
            {
                bool held=down && input.Has(Buttons.Sprint)==(Drive==NetDrive.Recovering); // And Shift fits the way it runs.
                if(ease)Set(NetDrive.Brake,Owner);
                else if(!held && wait==0)Set(NetDrive.Brake,Owner);
                else if(held)
                {
                    wait=0;
                    float target=Drive==NetDrive.Paying ? 2.55f : -1.75f*Haul*Math.Clamp(1-Load/5600,.15f,1);
                    Speed+=Math.Clamp(target-Speed,-dt*4,dt*4);
                }
                else wait--;
            }
            // Passive clutch can yield under strain even when the motor is stopped.
            Relief=Load>3600 && Length<Capacity && Count>0;
            if(Relief && Drive==NetDrive.Recovering)Speed=0; // The motor waits for the pull to drop, then hauls on.
            float slip=Relief ? Math.Clamp((Load-3600)/900,0,1.4f):0;
            float feed=Speed; // Net leaving the drum, metres per second. Negative while hauling.
            if(Pinned && Drive==NetDrive.Recovering)
            {
                // The purse line comes in before any net. After that both ends of the ring come in together.
                if(Purse<1){Purse=MathF.Min(1,Purse-Speed/1.75f*dt/PurseSeconds);feed=0;}
                else feed=2*Speed;
            }
            Length=Math.Clamp(Length+dt*(feed+slip),MathF.Min(Length,Keep),Capacity);
            if((Drive==NetDrive.Paying && Length>=Capacity) ||
               (Drive==NetDrive.Recovering && Length<=Keep))Set(NetDrive.Brake,Owner);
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
            float separating=V.Dot(velocity[last]-f.At(roller),unit)-feed;
            float tension=dist<tail-.035f ? 0 : MathF.Max(0,(dist-tail)*9200+separating*460);
            // Solve from the free marker to the feed, then propagate back through the net.
            float sole=Pitch*(1-(1-Gathered)*Purse); // Most a weight may be from the next, metres.
            if(Pinned && gap<0)
            {
                // Less the slack that Anchor leaves each of them below.
                gap=MathF.Max(0,(top[0]-wet).Length()-.3f);
                under=MathF.Max(0,(lead[0]-wet).Length()-.5f);
            }
            // The emergency stop, or someone in the water, also stops the marker coming in. It goes on from there.
            if(Pinned && !Locked && Drive!=NetDrive.Stopped)
            {
                gap=MathF.Max(0,gap-HookReel*dt);under=MathF.Max(0,under-HookReel*dt);
            }
            for(int k=0;k<6;k++)
            {
                if(Pinned){Anchor(ref top[0],wet,.3f+gap);Anchor(ref lead[0],wet,.5f+under);}
                Anchor(ref top[last],wet,tail+.025f);
                Anchor(ref lead[last],wet,tail+.25f);
                for(int j=0;j<n;j++)
                {
                    int i=k%2==0 ? last-j:j;
                    if(i>0)
                    {
                        Span(ref top[i-1],ref top[i],Pitch);
                        Span(ref lead[i-1],ref lead[i],sole);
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
            Piled=!Pinned && Length>=2*Pitch && spread<Length*.30f;
            ReturnTicks=departed && !Piled && !Pinned && Length>=Shortest && offset.X<=(Catching?HookSide:0) &&
                offset.LengthSquared()<=Near*Near && relative.Length()<=Closing
                ? Math.Min(50,ReturnTicks+(Catching?2:1)) : 0; // Half a second beside the marker, or a second in the winch practice.
        }
    }

    public sealed partial class Watch
    {
        public NetGear NetRig {get;private set;}
        // Returns false when the longline kit already uses the port rail.
        // catching: a net that can land fish, rather than the plain winch practice.
        public bool FitNet(bool fitted,bool catching=false)
        {
            if(fitted && (lineFitted || squidFitted || tunaFitted || gillFitted))return false;
            NetRig=fitted ? new NetGear{Catching=catching}:null;return true;
        }
        bool FreeForNet(Sailor s)=>EmptyHands(s) && !Fishing.Busy(s.Id) &&
            s.Patch==0 && s.Hands==HandPose.Idle;
        public bool NetRequest(ulong id,NetOrder order,int revision,int by=0) // by: see NetGear.Request.
        {
            int slot=Find(id);
            return id!=0 && slot>=0 && NetRig!=null && NetRig.Request(Crew[slot],FreeForNet(Crew[slot]),order,revision,by);
        }
        void StepNet(Command[] inputs,Frame f,ISea sea)
        {
            if(NetRig==null)return;
            NetRig.Haul=Refit.Haul;
            int i=NetRig.Owner==0 ? -1 : Find(NetRig.Owner);
            NetRig.Step(f,sea,i<0 ? default:Crew[i],i>=0 && FreeForNet(Crew[i]),i<0 ? default:inputs[i]);
        }
    }
}
