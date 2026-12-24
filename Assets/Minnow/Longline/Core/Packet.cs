using System;
using System.IO;
using V=System.Numerics.Vector3;
using Q=System.Numerics.Quaternion;
namespace Minnow.Longline
{
    // Full, replaceable public view. Never include stock, pending decisions or submerged outcomes.
    public static class Packet
    {
        public static byte[] Write(Trial t,int viewer)=>Write(t.Gear,viewer,t.Mode,t.Speed,t.Course);
        // s: host gear. viewer: seat 1-6 that will read this copy. mode: hides more in the blind drill.
        // speed (m/s) and course (degrees) are the practice hull's. The game sends its own hull elsewhere.
        public static byte[] Write(Set s,int viewer,Drill mode,float speed,float course)
        {
            using var buffer=new MemoryStream(1000);
            using var w=new BinaryWriter(buffer);
            void Vec(V v){w.Write(v.X);w.Write(v.Y);w.Write(v.Z);}
            void B(int value)=>w.Write((byte)value);
            w.Write(s.Epoch);w.Write(s.Tick);w.Write(s.Revision);B(viewer);B((int)mode);
            B(s.Hooks.Length);B((int)s.Stage);B((int)s.Drive);B(s.Driver);B(s.Pilot);B(s.Owner);
            B(s.Released);B(s.Next+1);B(s.Crossed);B(s.Overboard);B(s.Steadier);
            w.Write(s.Event);B((int)s.Call);w.Write(s.Armed);w.Write(s.Estop);w.Write(s.Cut);
            w.Write(s.FromB);w.Write(s.Snagged);w.Write(s.SwitchedOff);w.Write(s.Guarded(viewer));
            B(s.Loose);B(s.Spent);B(s.Lost);B(s.Returned);
            B((int)s.Recovery);B(s.Strokes);w.Write(s.StrokeTick);
            w.Write(s.PhysicalDeployment);B((int)s.Phase);B(s.Handler);w.Write(s.PhaseTick);w.Write(s.Lifted);
            Vec(s.AnchorA);Vec(s.AnchorB);Vec(s.A);Vec(s.B);Vec(s.Hull.Origin);
            var q=s.Hull.Rotation;w.Write(q.X);w.Write(q.Y);w.Write(q.Z);w.Write(q.W);
            w.Write(speed);w.Write(course);w.Write(s.Load);w.Write(s.Feed);w.Write(s.Left);w.Write(s.Material);
            w.Write(s.Side);w.Write(s.Slack);w.Write(s.WheelTravel);w.Write(s.Eased);w.Write(s.Track);
            w.Write(s.Meter.LoadN);w.Write(s.Meter.Deflection);w.Write(s.Meter.Knock);
            w.Write(s.Priority);w.Write(s.Boost);B(s.HoldSeat);w.Write(s.HoldUntil);w.Write(s.NetIsolated);
            for(int i=1;i<=6;i++)
            {
                var c=s.Crew[i];w.Write(c.Online);w.Write(c.Swim);w.Write(c.Ring);w.Write(c.Duck);w.Write(c.Gloves);
                w.Write(c.Portion);B(c.Target);w.Write(c.Lease);w.Write(c.Seq);
                Vec(c.Pos);w.Write(c.Yaw);w.Write(c.Pitch);B((int)c.Gesture);w.Write(c.GestureTick);B(c.GestureSlot);
            }
            foreach(var h in s.Hooks)
            {
                bool show=h.Place!=Place.Sea||s.Current==h&&(s.Stage==Stage.Rail||s.Stage==Stage.Supported||
                    mode!=Drill.Read&&s.Stage==Stage.Haul&&h.P.Y> -1);
                B((int)h.Place);B(h.Claim);B(h.Step);B(h.HeldBy);B((int)h.Cargo);B(show?(int)h.Kind:0);
                w.Write(show&&h.Kind!=Species.None?h.Mark(s.Tick).Bits:Hook.Unknown);
                w.Write(show&&h.Reserved);w.Write((show||s.PhysicalDeployment&&s.Stage<=Stage.Soak&&h.Soak==0)&&h.Bait);w.Write(show&&h.Stripped);
                Vec(h.Cargo==Cargo.Dropped?h.Drop:h.P);w.Write(h.Soak);
            }
            return buffer.ToArray();
        }
        public sealed class View
        {
            public Set State;
            public Fitting Fit=Fitting.Needle; // The boat this view belongs to. Both sides know it before joining.
            public Drill Mode;
            public int Me;
            public float Speed,Course;
            public bool Guarded;
            public bool Read(byte[] data)
            {
                using var buffer=new MemoryStream(data);
                using var r=new BinaryReader(buffer);
                int I()=>r.ReadInt32();int B()=>r.ReadByte();float F()=>r.ReadSingle();bool Flag()=>r.ReadBoolean();
                V Vec()=>new V(F(),F(),F());
                int epoch=I(),tick=I(),rev=I();
                if(State!=null&&(epoch<State.Epoch||epoch==State.Epoch&&tick<=State.Tick))return false;
                Me=B();Mode=(Drill)B();int count=B();
                if(State==null||State.Epoch!=epoch)State=new Set(epoch,0,count,fit:Fit);
                var s=State;s.Tick=tick;s.Revision=rev;
                s.Stage=(Stage)B();s.Drive=(Drive)B();s.Driver=B();s.Pilot=B();s.Owner=B();
                s.Released=B();s.Next=B()-1;s.Crossed=B();s.Overboard=B();s.Steadier=B();
                s.Event=I();s.Call=(Call)B();s.Armed=Flag();s.Estop=Flag();s.Cut=Flag();s.FromB=Flag();
                s.Snagged=Flag();s.SwitchedOff=Flag();Guarded=Flag();s.Loose=B();s.Spent=B();s.Lost=B();s.Returned=B();
                s.Recovery=(RecoveryPhase)B();s.Strokes=B();s.StrokeTick=I();
                s.PhysicalDeployment=Flag();s.Phase=(EndPhase)B();s.Handler=B();s.PhaseTick=I();s.Lifted=Flag();
                s.AnchorA=Vec();s.AnchorB=Vec();s.A=Vec();s.B=Vec();s.Hull=new Frame(Vec(),new Q(F(),F(),F(),F()),default,default,default);
                Speed=F();Course=F();s.Load=F();s.Feed=F();s.Left=F();s.Material=F();s.Side=F();s.Slack=F();s.WheelTravel=F();s.Eased=F();s.Track=F();
                s.Meter=new Hauler{LoadN=F(),Deflection=F(),Knock=F()};
                s.Priority=Flag();s.Boost=Flag();s.HoldSeat=B();s.HoldUntil=I();s.NetIsolated=Flag();
                for(int i=1;i<=6;i++)
                {
                    var c=s.Crew[i];c.Online=Flag();c.Swim=Flag();c.Ring=Flag();c.Duck=Flag();c.Gloves=Flag();
                    c.Portion=Flag();c.Target=B();c.Lease=I();c.Seq=I();
                    c.Pos=Vec();c.Yaw=F();c.Pitch=F();c.Gesture=(Act)B();c.GestureTick=I();c.GestureSlot=B();
                }
                foreach(var h in s.Hooks)
                {
                    h.Place=(Place)B();h.Claim=B();h.Step=B();h.HeldBy=B();h.Cargo=(Cargo)B();
                    h.Sample.Kind=(Species)B();h.Told=r.ReadUInt16();h.Reserved=Flag();h.Bait=Flag();h.Stripped=Flag();h.P=Vec();h.Drop=h.P;h.Soak=I();
                }
                return true;
            }
        }
    }
}
