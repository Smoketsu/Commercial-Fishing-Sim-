using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;

namespace Minnow
{
    // Pure presentation. Time is elapsed sailing seconds, shift is the host's
    // continuous animation clock (hands keep working during the pier meeting).
    public enum Crossing { None, Porpoises, Whale }
    public struct InletFrame
    {
        public int Seed;
        public float Time,Shift,Throttle,Wind;
        public bool Storm,AtSea,Buyer,Return;
        public bool OnShow; // The Blue Heron is on display at the quay.
        public Crossing Preview;
        public V Hull,Velocity;
        public Fishery Fish;
        public V[] Rescue;
        public int Rescues;
        public float Late=>Inlet.Ease(810,1110,Time);
        public float Clearance(V point)
        {
            float gap=100;
            for(int i=0;i<Fish.SchoolCount;i++)
            {
                var group=Fish.Group(i);
                gap=Min(gap,Inlet.Range(point,Fish.Centre(i))-group.Radius(i)-6-4*group.Alert);
            }
            for(int i=0;i<6;i++)
            {
                var r=Fish.At(i);
                if(r.Phase>=RodPhase.Waiting && r.Phase<=RodPhase.EmptyWater)
                    gap=Min(gap,Inlet.Range(point,r.Point)-7);
            }
            for(int i=0;i<Rescues;i++) gap=Min(gap,Inlet.Range(point,Rescue[i])-10);
            return gap;
        }
    }

    public struct Passage
    {
        public Crossing Kind;
        public int Slot;
        public float Age,Start,Direction,North;
    }

    public struct SurfacePose
    {
        public V Point;
        public Q Rotation;
        // Contact: how near the surface, 0 to 1; only the checks read it. Breath: size of the spout, 0 to 1.
        // Roll: clock of the tail's beat, radians. Look: turn of the head, radians.
        public float Contact,Breath,Roll,Look;
        public bool Active;
    }

    public static class Inlet
    {
        public static readonly V Light=new V(-36,0,-47), Short=new V(30,0,-55), Tall=new V(45,0,-42),
            Shelf=new V(58,0,-16), Tank=new V(-54,0,-104), Slip=new V(-27.85f,0,-71);
        public const float SealMiddle=.19f; // Middle of a seal's body above its belly, metres.
        public const float Bank=.237f;      // Slope of the ground the seals rest on, radians. It rises toward +X.
        // How an animal lies on that ground. yaw: its heading, radians. slope: 0 level, 1 flat on the bank.
        public static Q Lie(float yaw,float slope=1)=>Q.CreateFromAxisAngle(V.UnitZ,Bank*slope)*Q.CreateFromYawPitchRoll(yaw,0,0);
        public static float Range(V a,V b)=>Fishery.Flat(a-b).Length();
        public static float Ease(float a,float b,float t)
        {
            float u=Math.Clamp((t-a)/(b-a),0,1);
            return u*u*(3-2*u);
        }
        // Independent integer mix. Nothing is consumed by rendering a frame.
        static uint Choice(int seed,int slot)
        {
            unchecked
            {
                uint h=(uint)seed+0x9e3779b9u*(uint)(slot+1);
                h=(h^(h>>16))*0x7feb352du;
                h=(h^(h>>15))*0x846ca68bu;
                return h^(h>>16);
            }
        }
        public static Passage Schedule(in InletFrame f)
        {
            if(!f.AtSea || f.Return || f.Storm || f.Time<0 || f.Time>=1260) return default;
            int slot=(int)(f.Time/180);
            uint h=Choice(f.Seed,slot);
            bool forced=f.Preview!=Crossing.None;
            bool whale=slot==4 && (h>>16)%9==0;
            if(!forced && !whale && h%100>=39) return default;
            float start=forced ? 0 : slot*180+26+(h>>8)%82;
            float age=f.Time-start;
            if(age<0 || age>=36) return default;
            return new Passage{Kind=forced ? f.Preview:whale ? Crossing.Whale:Crossing.Porpoises,
                Age=age,Start=start,Slot=slot,Direction=forced || (h&128)==0 ? 1:-1,
                North=forced || (h&256)==0 ? 82:-31};
        }

        public static SurfacePose Cetacean(in InletFrame f,Passage pass,int index)
        {
            bool whale=index==2;
            if(pass.Kind!=(whale ? Crossing.Whale:Crossing.Porpoises)) return default;
            float t=pass.Age-(index==1 ? 1.26f:0);
            float x=(t-17)*(whale ? 2.35f:2.25f)*pass.Direction;
            float z=whale ? 184+3*Sin(t*.12f):pass.North+2.3f*Sin(t*.18f)+index*2;
            // Stay seaward of the headland even at the ends of a southern run.
            if(!whale && pass.North<0) z+=Ease(19,35,Abs(x))*6;
            V p=new V(x,0,z);
            float safe=whale ? 35:20;
            float away=Math.Clamp((z-f.Hull.Z)*.25f,-1,1);
            float steer=Ease(safe,6,Range(p,f.Hull));
            p.Z+=away*steer*(whale ? 6:4);
            float distance=Range(p,f.Hull);
            float caution=Max(Ease(safe,whale ? 18:10,distance),Ease(6,0,f.Clearance(p)));
            float phase=whale ? (t-9)*.29f:(t-3.4f)*1.1f;
            float arc=Cos(phase);
            float entry=Ease(0,3,t)*Ease(34,30,t);
            float height=whale ? -1.15f+1.17f*arc-5*Ease(13,18,t):-.58f+.64f*arc;
            p.Y=height-(whale ? 6:3)*(1-entry*(1-caution));
            float pitch=Sin(phase)*(whale ? .16f:.34f);
            return new SurfacePose{Active=t>0 && t<34 && p.Y>(whale ? -4:-2.4f),Point=p,
                Rotation=Q.CreateFromYawPitchRoll(Atan2(pass.Direction,.18f*Cos(.18f*t)+away*steer*.45f),pitch,.05f*Sin(t)),
                Roll=phase,Contact=Ease(whale ? -.7f:-.24f,0,p.Y),
                Breath=whale ? Ease(6,6.45f,t)*Ease(9,6.7f,t)*(1-caution):Ease(.94f,1,arc)*entry*(1-caution)};
        }

        public static SurfacePose Seal(in InletFrame f,int index)
        {
            if(f.Return) return default;
            bool cove=index==0;
            float cycle=cove ? 53:69;
            float t=(f.Time+(Choice(f.Seed,12+index)%31))%cycle;
            float glide=Ease(5,21,t)-Ease(39,47,t);
            V p=cove ? Shelf+new V(-2.2f-9*glide,0,2*Sin(.13f*t)):
                new V(12+8*Cos(t*.09106f),0,-33+2*Sin(.09106f*t));
            // Hold the dive in the wake of a passing hull. Project its last
            // few seconds from shared velocity, so a late observer need not
            // carry a local scare timer or start a new encounter.
            var velocity=Fishery.Flat(f.Velocity);
            float seconds=Math.Clamp(V.Dot(f.Hull-p,velocity)/Max(.1f,velocity.LengthSquared()),0,4);
            float dist=Range(p,f.Hull-seconds*velocity);
            float threat=Max(Ease(12+13*Abs(f.Throttle),7,dist),Ease(6,0,f.Clearance(p)));
            float watch=Max(Ease(8,10,t)*Ease(22-5*threat,19-5*threat,t),Ease(31,33,t)*Ease(41,38,t));
            if(!cove) watch=Max(watch,Ease(49,51,t)*Ease(62,59,t));
            if(f.Storm || !f.AtSea) watch=0;
            bool stay=f.Storm || !f.AtSea;                // The cove's seal keeps to its rock.
            float rest=!cove?0:stay?1:1-Ease(3,7,t)*Ease(49,45,t); // 1 on the rock, 0 in the water.
            watch*=1-threat;
            p.Y=-1.9f+watch*1.82f;
            float yaw=-1.57f+.32f*Sin(t*.2f)*(1-rest);    // Heading. On the rock it faces the sea.
            float dip=0;                                  // How far the body slopes down toward the sea, radians.
            if(rest>0)
            {
                // It slides over the rock's edge and dives, and comes back the same way, so it never passes through the stone.
                float slid=2.2f-3*rest;                   // How far its middle is past the edge, metres.
                float free=Ease(1.1f,2.2f,slid);          // 1 where it swims on its own path.
                dip=Bank+(1.15f-Bank)*Ease(-.15f,.7f,slid);
                var edge=new V(-.92f,.77f,0);             // From Shelf. The rock's wall is below it.
                var over=edge+slid*new V(-Cos(dip),-Sin(dip),0)+.2f*new V(-Sin(dip),Cos(dip),0); // Its belly touches the edge.
                p=V.Lerp(Shelf+over,p,free);
                dip*=1-free;
            }
            // Half a turn under water, so that it climbs out nose first, and the other half once it lies on the rock. Also in a storm, so that one never snaps it round.
            if(cove)yaw+=PI*(Ease(41,45,t)+Ease(49.3f,52.5f,t));
            // From straight ahead to the boat, radians, -PI to PI. It loses interest in a boat behind it, so its head never swaps sides.
            float side=IEEERemainder(Atan2(f.Hull.X-p.X,f.Hull.Z-p.Z)-yaw,2*PI);
            return new SurfacePose{Active=true,Point=p,Rotation=Lie(yaw,dip/Bank)*Q.CreateFromYawPitchRoll(0,-.47f*watch,0),
                Look=Math.Clamp(side,-.6f,.6f)*Ease(PI,2.2f,Abs(side))*watch, // Farther than .6 the throat bulges.
                Roll=t,Contact=Ease(-.46f,-.1f,p.Y)*Ease(.44f,.07f,p.Y)};
        }
    }
}
