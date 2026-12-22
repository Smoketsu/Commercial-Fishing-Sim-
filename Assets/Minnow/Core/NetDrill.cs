using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A practice driver produces ordinary commands from observed state. Never
    // advance the drum, move the hull or assume a request reached its owner.
    public sealed class NetDrill
    {
        public static readonly V Feet=new V(-.78f,0,-4.12f);
        public bool Full {get;private set;}
        public bool Hauling {get;private set;}
        public bool Recovered {get;private set;}
        public float Maximum {get;private set;}
        int firstFull=-1,claimed=-1,retry;
        public void Observe(int tick,float length,NetDrive drive,int count)
        {
            Maximum=MathF.Max(Maximum,length);
            if(!Full && drive==NetDrive.Brake && count==NetGear.MaxNodes && length>=NetGear.Capacity)
            {Full=true;firstFull=tick;}
            if(Full && drive==NetDrive.Recovering)Hauling=true;
            if(Hauling && drive==NetDrive.Brake && count==0 && length==0)Recovered=true;
        }

        public static void Steer(ref Command c,Frame f,float throttle,float length,bool full)
        {
            // Steer to port while setting, ease off before the last panels.
            float forward=V.Dot(f.Velocity,f.Direction(V.UnitZ));
            float target=full ? 0:2.28f*Math.Clamp((108-length)/13,0,1);
            float desired=target==0 ? 0:Math.Clamp(.15f+.35f*(target-forward),0,.62f);
            c.Z=Math.Clamp((desired-throttle)/(.54f*Motor.Dt),-1,1);
            c.X=full ? 0:-Math.Clamp(target/1.5f,0,1);
        }

        // A skipper setting a ring to catch fish: turn to port, then bring the port quarter back beside the marker.
        // marker: the marker's world position. length: metres of net out. pinned: the ring is closed, so stop.
        public static void Return(ref Command c,Frame f,float throttle,float length,V marker,bool pinned)
        {
            float forward=V.Dot(f.Velocity,f.Direction(V.UnitZ)); // Speed through the water, metres per second.
            float speed=2.28f,turn=-.92f;                         // Wanted speed, and wheel from -1 port to 1 starboard.
            if(length>62 || pinned)
            {
                V to=f.Local(marker)-NetGear.Roller;to.Y=0;        // Marker seen from the roller, deck metres.
                float ahead=MathF.Max(1,to.Z),side=to.X+1.8f;     // Pass with the marker 1.8 m outside the roller.
                turn=Math.Clamp(MathF.Atan2(side,ahead)*3.2f,-1,1);
                speed=to.Z<-1 ? -.5f : Math.Clamp(to.Z*.16f,.15f,2.28f);
            }
            if(pinned)speed=turn=0;
            float desired=speed==0 ? 0 : Math.Clamp(.018f*speed*speed*MathF.Sign(speed)+.08f*speed+.35f*(speed-forward),-.35f,.62f);
            c.Z=Math.Clamp((desired-throttle)/(.54f*Motor.Dt),-1,1);
            c.X=turn;
        }

        public NetOrder? Operate(ref Command c,int tick,bool owned,NetDrive drive,float load,bool slip)
        {
            if(Recovered)return null;
            if(!owned)
            {
                claimed=-1;
                if(tick<retry || drive!=NetDrive.Brake)return null;
                retry=tick+35;
                return NetOrder.Claim;
            }
            if(claimed<0)claimed=tick;
            if(!Full && tick-claimed<90 || Full && tick-firstFull<140)return null;
            c.Keys=Buttons.Reel;
            if(Full)c.Keys|=Buttons.Sprint;
            if(drive!=NetDrive.Brake || tick<retry || slip || Full && load>3200)return null;
            retry=tick+35;
            return Full ? NetOrder.Recover:NetOrder.Pay;
        }
    }
}
