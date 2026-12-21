using System;
using System.IO;
using V = System.Numerics.Vector2;

namespace Minnow.Spill
{
    // Every picture is complete, including spent slots. Slot i is offset i in
    // this trial's single lot. Live receivers must retain the original tags.
    public sealed class SpillFrame
    {
        public int Epoch, Tick, Count, Received, Falling;
        public bool Open, Released;
        public Origin Source;
        public readonly Hand[] Crew = new Hand[2];
        public readonly int[] Touches = new int[2];
        public struct Pose
        {
            public V Position;
            public float Yaw;
            public int Fall;
            public Phase State;
        }
        public readonly Pose[] Fish = new Pose[SpillBed.Capacity];

        public void Capture(SpillTrial s)
        {
            Epoch = s.Epoch;
            Tick = s.Tick;
            Count = s.Bed.Count;
            Received = s.Bed.Received;
            Falling = s.Bed.Falling;
            Open = s.Bed.Open;
            Released = s.Released;
            Source = s.Source;
            for (int i = 0; i < 2; i++) { Crew[i] = s.Crew[i]; Touches[i] = s.Bed.Touches(i); }
            for (int i = 0; i < Count; i++)
            {
                var f = s.Bed.At(i);
                V d = f.B - f.A;
                Fish[i] = new Pose { Position = f.Center, Yaw = MathF.Atan2(d.X, d.Y), Fall = f.FallTicks, State = f.State };
            }
        }
        // 12 byte header, two 19 byte operators and 7 bytes per fish.
        public const int Header = 50, Stride = 7, MaxBytes = Header + Stride * SpillBed.Capacity;
        static void Put(BinaryWriter w, V p, float yaw)
        {
            w.Write((short)MathF.Round(p.X * 1000));
            w.Write((short)MathF.Round(p.Y * 1000));
            w.Write((short)MathF.Round(yaw * 10000));
        }
        static V Get(BinaryReader r) => new V(r.ReadInt16() * .001f, r.ReadInt16() * .001f);

        public byte[] Encode()
        {
            var data = new byte[Header + Stride * Count];
            using var w = new BinaryWriter(new MemoryStream(data));
            w.Write(Epoch); w.Write(Tick); w.Write((byte)Count); w.Write((byte)Source);
            w.Write(Open); w.Write(Released);
            for (int i = 0; i < 2; i++)
            {
                var c = Crew[i];
                w.Write(c.Id); Put(w, c.Position, c.Yaw); w.Write(c.Down); w.Write(Touches[i]);
            }
            for (int i = 0; i < Count; i++)
            {
                Pose p = Fish[i];
                Put(w, p.Position, p.Yaw);
                w.Write((byte)(p.State == Phase.Loose ? 0 : p.Fall + 1));
            }
            return data;
        }

        public bool Read(byte[] data)
        {
            if (data == null || data.Length < Header || data.Length > MaxBytes || data.Length != Header + Stride * data[8] ||
               data[9] > 1 || data[10] > 1 || data[11] > 1) return false;
            using var r = new BinaryReader(new MemoryStream(data));
            int epoch = r.ReadInt32(), tick = r.ReadInt32();
            if (epoch < 1 || tick < 0 || epoch < Epoch || (epoch == Epoch && tick <= Tick)) return false;
            for (int j = Header + 6; j < data.Length; j += Stride)
                if (data[j] > SpillBed.DropTicks + 1) return false;
            Epoch = epoch; Tick = tick; Count = r.ReadByte(); Source = (Origin)r.ReadByte();
            Open = r.ReadBoolean(); Released = r.ReadBoolean();
            for (int i = 0; i < 2; i++)
            {
                Crew[i] = new Hand { Id = r.ReadUInt64(), Position = Get(r), Yaw = r.ReadInt16() * .0001f, Down = r.ReadBoolean() };
                Touches[i] = r.ReadInt32();
            }
            Received = Falling = 0;
            for (int i = 0; i < Count; i++)
            {
                V pos = Get(r);
                float yaw = r.ReadInt16() * .0001f;
                int age = r.ReadByte() - 1;
                Phase state = age < 0 ? Phase.Loose : age < SpillBed.DropTicks ? Phase.Falling : Phase.Received;
                if (state == Phase.Falling) Falling++;
                if (state == Phase.Received) Received++;
                Fish[i] = new Pose { Position = pos, Yaw = yaw, Fall = Math.Max(0, age), State = state };
            }
            return true;
        }
    }
}
