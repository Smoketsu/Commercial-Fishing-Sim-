using System;
using System.Collections.Generic;
using System.IO;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Every hit that left a mark on the hull this trip. The host adds to it and sends the whole list, so a late joiner sees the same dents.
    public sealed class HullBlows
    {
        public const int Most=12;       // Dents kept. After that a new hit deepens the nearest one.
        const float Together=1.5f;      // Hits closer than this many metres make one deeper dent.
        const float Least=100000;       // Joules that the plating springs back from. About 1.4 knots square against a pier.
        const float Largest=1e9f;       // Joules nothing here reaches. Keeps the sum of many hits a sane number.
        const int Size=32;              // Bytes one hit takes in a packet.
        readonly List<HullHit> hits=new List<HullHit>();
        public IReadOnlyList<HullHit> Hits=>hits;
        public int Revision {get;private set;} // Rises with every change.
        public V Last {get;private set;}       // Where the newest hit struck, deck metres. Nothing reads it yet: the sound is heard all over the ship.

        // True when the hit leaves a mark.
        public bool Add(HullHit hit)
        {
            if(!Sane(hit) || hit.Energy<Least)return false;
            int near=-1;                       // Dent closest to it.
            for(int i=0;i<hits.Count;i++)
                if(near<0 || V.DistanceSquared(hits[i].Point,hit.Point)<V.DistanceSquared(hits[near].Point,hit.Point))near=i;
            if(near>=0 && (hits.Count==Most || V.Distance(hits[near].Point,hit.Point)<Together))
            {
                var old=hits[near];var worst=hit.Energy>old.Energy?hit:old; // The harder one decides place and direction.
                hits[near]=new HullHit(worst.Point,worst.Push,Math.Min(Largest,old.Energy+hit.Energy),worst.Groove);
            }
            else hits.Add(hit);
            Last=hit.Point;Revision++;
            return true;
        }
        public void Clear(){if(hits.Count==0)return;hits.Clear();Revision++;}

        static bool Sane(HullHit h)=>float.IsFinite(h.Point.LengthSquared()) && h.Point.Length()<100 &&
            Math.Abs(h.Push.Length()-1)<.01f && h.Energy>0 && h.Energy<=Largest &&
            h.Groove>=0 && h.Groove<=5; // Metres. NaN fails too.

        // epoch: the trial these belong to.
        public byte[] Write(int epoch)
        {
            using var to=new MemoryStream();using var w=new BinaryWriter(to);
            void Put(V v){w.Write(v.X);w.Write(v.Y);w.Write(v.Z);}
            w.Write(epoch);w.Write(Revision);Put(Last);w.Write((byte)hits.Count);
            foreach(var h in hits){Put(h.Point);Put(h.Push);w.Write(h.Energy);w.Write(h.Groove);}
            return to.ToArray();
        }
        // Null when the packet is damaged.
        public static HullBlows Read(byte[] data,out int epoch)
        {
            const int head=21; // Bytes before the first hit.
            epoch=0;
            if(data==null || data.Length<head || data[head-1]>Most || data.Length!=head+data[head-1]*Size)return null;
            using var r=new BinaryReader(new MemoryStream(data));
            V Get()=>new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            epoch=r.ReadInt32();
            var made=new HullBlows{Revision=r.ReadInt32(),Last=Get()};
            for(int n=r.ReadByte();n>0;n--)
            {
                var h=new HullHit(Get(),Get(),r.ReadSingle(),r.ReadSingle());
                if(!Sane(h))return null;
                made.hits.Add(h);
            }
            return made;
        }
    }

    public sealed partial class Watch
    {
        public readonly HullBlows Blows=new HullBlows(); // Marks on the hull this trip. A guest's copy stays empty.
        // Host. Ice, piers and the bottom call this. shortcut: only the Northbound keeps dents of those, let the Blue Heron too when
        // knocking her about should show. Her model can bend, but until then only the kraken dents her, see Watch.Press.
        public bool Strike(HullHit hit)=>Deck.Boat==Boat.Northbound && Blows.Add(hit);
        // Host, when the keel runs onto the bottom. f: the hull. where: sum of the deck places that touch.
        void StrikeBottom(Frame f,V where)
        {
            V at=where*(Hydro.Keel/where.Y); // Middle of those places. All of them lie at keel height.
            V way=V.Transform(Fishery.Flat(f.Velocity),System.Numerics.Quaternion.Conjugate(f.Rotation)); // Her velocity, deck axes.
            // The bottom rises ahead of her, so it meets the plating between straight down and the way she goes.
            V outward=V.Normalize(V.Normalize(way)*.5f-V.UnitY);
            Strike(HullHit.From(at,-way,outward,Deck.Pick(0,HeronHull.DryKg,NorthboundHull.DryKg)));
        }
    }
}
