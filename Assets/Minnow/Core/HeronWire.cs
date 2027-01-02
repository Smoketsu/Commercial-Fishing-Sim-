using System;
using System.IO;
using V=System.Numerics.Vector3;

namespace Minnow.Heron
{
    public static class HeronWire
    {
        public const byte Layout=143; // Raise when the fields below or the choice of a bench (HeronWatch.Context) change. Also the practice scene's protocol number.
        // Snapshots contain all moving cargo, including after a late join. A dropped datagram
        // never strands a crate. The host alone accepts commands and assigns crew slots.
        public static byte[] Write(HeronWatch w,int seat)
        {
            using var m=new MemoryStream(1100);
            using var p=new BinaryWriter(m);
            p.Write((byte)seat);p.Write((byte)w.Scenario);p.Write(w.Tick);p.Write(w.Revision);p.Write(w.Mark);p.Write(w.DrillStart);
            p.Write(w.X);p.Write(w.Z);p.Write(w.Heading);p.Write(w.Throttle);p.Write(w.Rudder);
            p.Write(w.Speed);p.Write(w.Roll);p.Write(w.Pitch);p.Write(w.Heave);p.Write(w.NetTime);p.Write(w.Drop);p.Write(w.Wind);
            p.Write((sbyte)w.Pilot);p.Write((byte)w.Storm);p.Write((byte)w.NetPhase);p.Write((byte)w.Raw);
            p.Write((byte)w.Sorted);p.Write((byte)w.Cut);p.Write((byte)w.Waiting);p.Write((byte)w.Fault);
            p.Write(w.Locked);p.Write(w.Brake);p.Write(w.Panel);p.Write(w.Serviced);p.Write(w.Power);p.Write(w.Damage);
            p.Write(w.Made);p.Write(w.Hit);p.Write(w.LostToDeck);
            foreach(var h in w.Crew){
                p.Write(h.Active);if(!h.Active)continue;
                p.Write(h.Pos.X);p.Write(h.Pos.Y);p.Write(h.Pos.Z);p.Write(h.Yaw);p.Write(h.Pitch);
                p.Write(h.Stun);p.Write(h.Climb);p.Write(h.Box);p.Write(h.Brace);p.Write(h.Duck);
            }
            for(int i=0;i<12;i++){p.Write((byte)w.Count[i]);p.Write(w.Shut[i]);p.Write((byte)Math.Round(w.Gate[i]*255));p.Write((byte)w.Strapped[i]);}
            for(int i=0;i<96;i++){
                var b=w.Loose[i];if(!b.On)continue;
                p.Write((byte)i);p.Write((sbyte)Math.Round(120*b.X));p.Write((ushort)Math.Round(b.Z*1000));
                p.Write((byte)Math.Clamp((int)(b.Y*100),0,255));p.Write((byte)b.Tilt);
            }
            p.Write((byte)255);return m.ToArray();
        }
        // anyone: also accept a packet whose seat is empty. The main game sends one packet to everybody, and nobody may be on deck.
        public static HeronWatch Read(byte[] packet,out int seat,bool anyone=false)
        {
            using var m=new MemoryStream(packet,false);using var p=new BinaryReader(m);
            seat=p.ReadByte();var mode=p.ReadByte();
            if(seat>=6||mode>4)throw new InvalidDataException();
            var w=new HeronWatch((Run)mode);
            w.Tick=p.ReadInt32();w.Revision=p.ReadInt32();w.Mark=p.ReadInt32();w.DrillStart=p.ReadInt32();
            w.X=p.ReadSingle();w.Z=p.ReadSingle();w.Heading=p.ReadSingle();w.Throttle=p.ReadSingle();w.Rudder=p.ReadSingle();
            w.Speed=p.ReadSingle();w.Roll=p.ReadSingle();w.Pitch=p.ReadSingle();w.Heave=p.ReadSingle();
            w.NetTime=p.ReadSingle();w.Drop=p.ReadSingle();w.Wind=p.ReadSingle();
            w.Pilot=p.ReadSByte();w.Storm=p.ReadByte();w.NetPhase=p.ReadByte();w.Raw=p.ReadByte();
            w.Sorted=p.ReadByte();w.Cut=p.ReadByte();w.Waiting=p.ReadByte();w.Fault=p.ReadByte();
            w.Locked=p.ReadBoolean();w.Brake=p.ReadBoolean();w.Panel=p.ReadBoolean();w.Serviced=p.ReadBoolean();w.Power=p.ReadBoolean();w.Damage=p.ReadBoolean();
            w.Made=p.ReadInt32();w.Hit=p.ReadInt32();w.LostToDeck=p.ReadInt32();
            foreach(var h in w.Crew){
                h.Active=p.ReadBoolean();if(!h.Active)continue;
                h.Pos=new V(p.ReadSingle(),p.ReadSingle(),p.ReadSingle());h.Yaw=p.ReadSingle();h.Pitch=p.ReadSingle();
                h.Stun=p.ReadSingle();h.Climb=p.ReadSingle();h.Box=p.ReadBoolean();h.Brace=p.ReadBoolean();h.Duck=p.ReadBoolean();
            }
            for(int i=0;i<12;i++){w.Count[i]=p.ReadByte();w.Shut[i]=p.ReadBoolean();w.Gate[i]=p.ReadByte()/255f;w.Strapped[i]=p.ReadByte();}
            for(int i=p.ReadByte();i!=255;i=p.ReadByte()){
                if(i>=96||w.Loose[i].On)throw new InvalidDataException();
                w.Loose[i]=new FreeBox{On=true,X=p.ReadSByte()/120f,Z=p.ReadUInt16()*.001f,Y=p.ReadByte()*.01f,Tilt=p.ReadByte()};
            }
            if(m.Position!=m.Length||!anyone&&!w.Crew[seat].Active||w.Pilot>=6||w.Waiting>2)throw new InvalidDataException();
            return w;
        }
    }
    public static class HeronUI
    {
        public static string Prompt(HeronWatch w,int i)
        {
            var h=w.Crew[i];var job=w.Context(i);int b=w.Bay(h.Pos);
            if(h.Stun>0)return "Hit by a crate  /  recovering";
            if(h.Climb>0)return "On the ladder";
            if(h.Box&&h.Lower&&b<0&&w.Nearest(h.Pos)>=0)return "Hold Q  Walk to push crates";
            if(h.Lower&&b>=0&&job!=Job.Pickup)
            {
                string prefix=HeronDeck.Name(b)+"  "+w.Count[b]+"/8     ";
                if(w.Shut[b])return prefix+"R  Open gate";
                if(w.Scenario==Run.Spill&&b==2&&w.Tick<502)return prefix+"R  Secure missed latch";
                if(w.Gate[b]<.97f)return prefix+"Opening...";
                return prefix+(h.Box?w.Count[b]<8?"E  Stack    ":"Full    ":w.Count[b]>w.Strapped[b]?"E  Take box    ":"")+"R  Latch";
            }
            if(w.Scenario==Run.Spill&&!w.Shut[2]&&h.Lower&&job==Job.None&&!h.Box&&w.Tick<502)
                return "Rack P3 is open. Latch it";
            switch(job){
                case Job.Helm:return w.Pilot==i?"WASD  Engine and steering     E  Leave":w.Pilot>=0?"Wheel in use":"E  Take the wheel";
                case Job.Net:return w.NetTime>0?(Math.Abs(w.Knots)>3.5f?"Slow down to resume":"Winch  "+w.NetTime.ToString("0.0")+" s"):
                    !w.Power?"Restore power":Math.Abs(w.Knots)>3?"Slow below 3 kn":w.Made>92?"Hold limit reached":w.NetPhase==0?"E  Shoot net":"E  Haul net";
                case Job.Sort:return "E  Sort catch  /  "+w.Raw+" waiting";
                case Job.Cut:return "E  Process catch  /  "+w.Sorted+" sorted";
                case Job.Pack:return "E  Take iced crate  /  "+w.Cut+" ready";
                case Job.Load:return w.CanFeed?"E  Feed chute":"Chute blocked. Take it to the ice bench";
                case Job.Return:return "E  Put crate on ice bench";
                case Job.Unlock:case Job.Lock:return w.Locked?(w.Fault!=0||w.Damage?"Locked  /  service below":"E  Release deck lock"):"E  Lock feed";
                case Job.Wind:return "Hold E  Wind down  "+(int)(w.Wind*100)+"%";
                case Job.Inspect:return w.Panel?"E  Refit inspection panel":"E  Remove inspection panel";
                case Job.Brake:return "E  Set brake";
                case Job.Reset:return "E  Reset brake and drive";
                case Job.Take:return w.Drop>0?"Indexing...":"E  Take from chute";
                case Job.Pickup:return "E  Pick up loose crate    "+(w.Context(i,true) is Job.Ladder or Job.Escape?"R  Go up":"Hold Q  Push it aside");
                case Job.Repair:return w.Locked?"E  Repair handwheel":"Lock feed on deck before repair";
                case Job.Power:return w.Power?"E  Isolate auxiliary power":"E  Restore power";
                case Job.Chart:return w.Made==0?"E  Plot fishing course 012°":"E  Plot return course 192°";
                case Job.Ladder:case Job.Escape:return h.Lower?"E  Go up":"E  Go below";
                default:return h.Box?(h.Lower?"Face a rack to stack it":"Carry to the chute on the right"):
                    w.Fault==1&&!w.Locked?"Chute jammed. Lock the feed on deck":h.Lower?"Forward escape ladder   /   aft engine room":"Winch at the stern, cutting left, chute right";
            }
        }
        public static string Status(HeronWatch w)
        {
            string chute=w.Damage?"CRANK HIT":w.Fault==1?"JAM":w.Locked?"LOCKED":!w.Power?"POWER OFF":w.Waiting==2?"FULL":w.Drop>0?"MOVING":"READY";
            return $"Catch {w.CatchKg} kg    Sort {w.Raw}    Cut {w.Sorted}    Ice {w.Cut}    Chute {w.Waiting}/2  {chute}"+(w.Mark==0?"":"    Course "+w.Mark.ToString("000")+"°");
        }
    }
}
