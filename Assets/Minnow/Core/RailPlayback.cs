using System;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // One per visible rail, outside the snapshot. Interpolate between observations,
    // never advance through a bite, landing or transfer without host confirmation.
    public struct RailPlayback
    {
        Rod previous;
        bool seen;
        float phaseTime,rotation,crankSpeed,visualTime;
        int lastClock;
        public V Point { get; private set; }
        public float Age { get; private set; }
        public float Turns=>rotation;
        public RodMotion Sample(Rod rod,int rail,int clock,float delta,bool local,bool reel)
        {
            bool restart=!seen || clock<lastClock || clock-lastClock>12;
            bool changed=restart || rod.Phase!=previous.Phase || rod.Fish!=previous.Fish;
            if(restart) rotation=0;
            // Fill gaps between snapshots at render rate. Stop after two ticks during a stall.
            float sample=clock*Motor.Dt;
            float now=visualTime=changed ? sample:Math.Clamp(visualTime+delta,sample,sample+2*Motor.Dt);
            if(changed)
            {
                phaseTime=now-(restart ? 1:0);
                crankSpeed=0;
            }
            // A live transfer keeps the same point and shaft angle. Only a new observation
            // can change the remote retrieve rate. Boat motion alone does not wind the reel.
            if(rod.Owner==0 || rod.Phase!=RodPhase.Fighting) crankSpeed=0;
            else if(local) crankSpeed=reel ? 1.4f:0;
            else if(!changed && clock>lastClock)
            {
                float rate=V.Distance(Fishery.Flat(rod.Point),Fishery.Flat(previous.Point))/
                    ((clock-lastClock)*Motor.Dt);
                crankSpeed=rate>1.14f && (!rod.Surge || rod.Tension>previous.Tension) ? 1.4f:0;
            }
            if(clock!=lastClock || now<sample+2*Motor.Dt)
                rotation=(rotation+Math.Clamp(delta,0,.08f)*crankSpeed)%1;
            Point=changed || !rod.Fishing ? rod.Point:
                V.Lerp(Point,rod.Point,1-MathF.Exp(-27*delta));
            Age=rod.Phase==RodPhase.Alongside || rod.Phase==RodPhase.Broken ?
                now-phaseTime:RodMotion.Age(rod,rail)+(now-sample);
            previous=rod;
            lastClock=clock;
            seen=true;
            return new RodMotion(rod.Phase,Age,now,rod.Tension,rotation,rod.Surge);
        }
    }
}
