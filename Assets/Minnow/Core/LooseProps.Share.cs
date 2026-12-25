using System;
using System.IO;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // What the host tells the guests about the loose things. Every packet is complete, so a lost one or a late guest needs no repair.
    public sealed partial class LooseProps
    {
        const int Head=13,Size=10;           // Bytes before the first thing in a packet, and for each thing.
        const float Beat=.12f;               // A guest takes this long to reach the place in the newest packet, seconds. They come every .1 s.
        const float Tick=PI/128;             // One step of an angle in a packet, radians.
        Prop[][] aims;                       // Guest: where things go, by room. Null before the first packet of a trip.
        float[][] left;                      // Guest: seconds until each gets there.
        bool drawn=true;                     // Guest: nothing changed since the last Glide.
        public bool Fresh {get;private set;} // Host: something moved since the last Write.
        public bool Quiet {get;private set;} // Guest: this is how things were when they joined. It is not news, so nothing breaks or is heard.

        // Host. epoch: the trial this belongs to. Null when everything is in its place.
        public byte[] Write(int epoch)
        {
            Fresh=false;
            using var to=new MemoryStream();using var w=new BinaryWriter(to);
            ulong gone=0;byte count=0;       // One bit for each thing that is gone, and how many follow.
            w.Write(epoch);w.Write(gone);w.Write(count);
            int n=0;                         // Number of a thing, counted through all rooms.
            foreach(var room in Rooms)
                foreach(var p in room.Props)
                {
                    int number=n++;
                    if(p.Gone){gone|=1ul<<number;continue;}
                    if(p.At==p.Home+V.UnitY*(p.Kind.Height/2) && p.Way==p.Turned && p.Spin==0 && p.Lean==0)continue;
                    count++;
                    w.Write((byte)(p.Down>0?number|128:number));          // The highest bit: it lies on the floor.
                    foreach(float at in new[]{p.At.X,p.At.Y,p.At.Z})w.Write((short)Round(at*1000)); // Millimetres. No boat reaches 32 m from her middle.
                    foreach(float turn in new[]{p.Way,p.Lean,p.Spin})w.Write((byte)((int)Round(turn/Tick)&255));
                }
            if(gone==0 && count==0)return null;
            w.Seek(4,SeekOrigin.Begin);w.Write(gone);w.Write(count);
            return to.ToArray();
        }
        // The trial a packet belongs to, or -1 when it is damaged.
        public static int Epoch(byte[] data)=>data==null || data.Length<Head || data.Length!=Head+data[Head-1]*Size?-1:BitConverter.ToInt32(data,0);

        // Guest. data: from Write, for this boat and this trip. False when it is damaged, and then nothing changes.
        public bool Read(byte[] data)
        {
            int all=0;
            foreach(var room in Rooms)all+=room.Props.Length;
            if(Epoch(data)<0)return false;
            for(int k=Head;k<data.Length;k+=Size)if((data[k]&127)>=all)return false;
            Quiet=aims==null;
            if(Quiet)
            {
                aims=Array.ConvertAll(Rooms,room=>(Prop[])room.Props.Clone());
                left=Array.ConvertAll(Rooms,room=>new float[room.Props.Length]);
            }
            ulong gone=BitConverter.ToUInt64(data,4);
            int n=0,next=Head;                                            // next: the place in data of the next thing that is listed. They come in order.
            for(int r=0;r<Rooms.Length;r++)
                for(int i=0;i<aims[r].Length;i++)
                {
                    ref var a=ref aims[r][i];int number=n++;
                    if((gone>>number&1)!=0)
                    {
                        if(a.Gone)continue;                               // It may still be on its way down here.
                        a.Gone=true;a.At.Y=Rooms[r].Floor+a.Reach;
                    }
                    else if(next<data.Length && (data[next]&127)==number)
                    {
                        float Place(int k)=>BitConverter.ToInt16(data,next+1+2*k)*.001f;
                        a.At=new V(Place(0),Place(1),Place(2));
                        a.Way=data[next+7]*Tick;a.Lean=data[next+8]*Tick;a.Spin=data[next+9]*Tick;
                        a.Down=data[next]>127?1:0;a.Gone=false;
                        next+=Size;
                    }
                    else continue;
                    left[r][i]=Quiet?0:Beat;
                    if(Quiet)Rooms[r].Props[i]=a;
                    else Rooms[r].Props[i].Down=a.Down;                   // At once: with steady updates a glide never ends before the next one starts.
                }
            drawn=false;
            return true;
        }
        // Guest, once a frame. Moves everything toward its place in the newest packet. dt: seconds since the last frame. Returns whether anything changed.
        public bool Glide(float dt)
        {
            if(aims==null || drawn || dt<=0)return false;
            drawn=true;
            for(int r=0;r<Rooms.Length;r++)
                for(int i=0;i<aims[r].Length;i++)
                {
                    float wait=left[r][i];
                    if(wait<=0)continue;
                    ref var p=ref Rooms[r].Props[i];var a=aims[r][i];
                    if(dt>=wait){p=a;left[r][i]=0;continue;}
                    float share=dt/wait;                                  // Part of the way that is left, covered now.
                    float Turn(float from,float to)=>from+IEEERemainder(to-from,2*PI)*share;
                    p.At=V.Lerp(p.At,a.At,share);
                    p.Way=Turn(p.Way,a.Way);p.Lean=Turn(p.Lean,a.Lean);p.Spin=Turn(p.Spin,a.Spin);
                    left[r][i]=wait-dt;drawn=false;
                }
            return true;
        }
    }
}
