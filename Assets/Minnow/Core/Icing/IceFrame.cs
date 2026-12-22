using System;
using System.IO;

namespace Minnow.Icing
{
    // Everything a player's screen needs, complete every time, so a late joiner needs nothing else.
    public sealed class IceFrame
    {
        public const int Limit = 1100; // bytes, comfortably inside one unfragmented packet
        public int Epoch, Tick;
        public Start Begin; public Sky Sky;
        public bool Landed;            // this run began with the pot secured
        public readonly int[] Attached = new int[IceField.Count], Cracked = new int[IceField.Count], Revision = new int[IceField.Count]; // g, g, count
        public readonly Chunk[] Loose = new Chunk[IceField.Slots];
        public readonly Hand[] Crew = new Hand[IceTrial.Seats];
        public readonly Item[] Tools = new Item[IceTrial.Seats];
        public int Removed, Water;     // g over the side, g of meltwater aboard
        public double Roll, Pitch,     // rad
            DeckHeight, Needle,        // m, deg
            Heading, Helm, Speed, Throttle, East, North, Time; // deg, deg, m/s, 0..1, m, m, s
        public PotState Pot;
        public double PotS, PotU, Across, Swing, Slack, Lag, Need; // m, m, 0..1, rad, m, s, s
        public bool Turning, Held, Tripped, Safe, Calm, Lost;
        public Load Wanted, Granted;
        public Heat Route;
        public double Spray;           // 0..1 thrown aboard now, for local effects only

        public void Capture(IceTrial t)
        {
            Epoch = t.Epoch; Tick = t.Tick; Begin = t.Begin; Sky = t.Sky; Landed = t.Landed;
            Array.Copy(t.Ice.Attached, Attached, Attached.Length);
            Array.Copy(t.Ice.Cracked, Cracked, Cracked.Length);
            Array.Copy(t.Ice.Revision, Revision, Revision.Length);
            Array.Copy(t.Ice.Loose, Loose, Loose.Length);
            Array.Copy(t.Crew, Crew, Crew.Length);
            Array.Copy(t.Tools, Tools, Tools.Length);
            Removed = t.Ice.RemovedGrams(); Water = t.Ice.Water;
            var h = t.Hull; var p = t.Pot;
            Roll = h.Roll; Pitch = h.Pitch; DeckHeight = h.DeckHeight; Needle = h.Needle; Heading = h.Heading; Helm = t.Helm;
            Speed = h.Speed; Throttle = t.Throttle; East = h.East; North = h.North; Time = h.Time; Lost = h.Lost;
            Pot = p.State; PotS = p.PotS; PotU = p.PotU; Across = p.Across; Swing = p.Swing; Slack = p.Slack; Lag = p.Lag;
            Need = p.Need(t.Ice.Attached[IceField.Brake] * .001);
            Turning = p.Turning; Held = p.Held; Tripped = p.Tripped; Safe = p.Safe; Calm = p.Calm;
            Wanted = t.Board.Wanted; Granted = t.Board.Granted; Route = t.Board.Route;
            Spray = t.Weather.Thrown(h.Heading, h.Speed);
        }

        public byte[] Encode()
        {
            using (var m = new MemoryStream())
            using (var w = new BinaryWriter(m))
            {
                void R(double v) => w.Write((float)v);
                w.Write(Epoch); w.Write(Tick);
                w.Write((byte)Begin); w.Write((byte)Sky);
                w.Write((byte)((Landed ? 1 : 0) | (Turning ? 2 : 0) | (Held ? 4 : 0) | (Tripped ? 8 : 0) | (Safe ? 16 : 0) | (Calm ? 32 : 0) | (Lost ? 64 : 0)));
                for (int i = 0; i < Attached.Length; i++) { w.Write(Attached[i]); w.Write(Cracked[i]); w.Write((ushort)Revision[i]); }
                w.Write(Removed); w.Write(Water);
                foreach (var v in new[] { Roll, Pitch, DeckHeight, Needle, Heading, Helm, Speed, Throttle, East, North, Time, PotS, PotU, Across, Swing, Slack, Lag, Need, Spray }) R(v);
                w.Write((byte)Pot); w.Write((byte)Wanted); w.Write((byte)Granted); w.Write((byte)Route);
                int n = 0;
                foreach (var c in Loose) if (c.Grams > 0) n++;
                w.Write((byte)n);
                for (int k = 0; k < Loose.Length; k++)
                    if (Loose[k].Grams > 0)
                    {
                        w.Write((byte)k); w.Write(Loose[k].Grams); w.Write(Loose[k].From);
                        w.Write((short)Math.Round(Loose[k].S * 1000)); w.Write((short)Math.Round(Loose[k].F * 1000)); // mm
                        w.Write(Loose[k].Glide > 0);
                    }
                foreach (var c in Crew)
                {
                    w.Write(c.Id);
                    if (c.Id == 0) continue;
                    R(c.S); R(c.F); R(c.Yaw);
                    w.Write(c.Act); w.Write((byte)c.At); w.Write((sbyte)c.Tool); w.Write(c.OrderId); w.Write(c.StruckAt); w.Write(c.CalledAt);
                    w.Write((byte)c.Said); w.Write((byte)c.Call);
                }
                foreach (var t in Tools) { w.Write((byte)t.Kind); w.Write((sbyte)t.Owner); R(t.S); R(t.F); }
                return m.ToArray();
            }
        }

        // Replaces the shown picture. False for a damaged one, or one older than what is already shown.
        public static bool Read(ref IceFrame shown, byte[] raw)
        {
            if (raw == null || raw.Length < 12 || raw.Length > Limit) return false;
            int epoch = BitConverter.ToInt32(raw, 0), tick = BitConverter.ToInt32(raw, 4);
            if (epoch < shown.Epoch || (epoch == shown.Epoch && tick <= shown.Tick)) return false;
            var next = new IceFrame();
            try { next.Fill(raw); } catch (Exception e) when (e is IOException || e is IndexOutOfRangeException || e is InvalidDataException) { return false; }
            shown = next;
            return true;
        }
        void Fill(byte[] raw)
        {
            using (var m = new MemoryStream(raw))
            using (var r = new BinaryReader(m))
            {
                double R() { float v = r.ReadSingle(); if (float.IsNaN(v) || float.IsInfinity(v)) throw new InvalidDataException(); return v; }
                Epoch = r.ReadInt32(); Tick = r.ReadInt32();
                Begin = (Start)r.ReadByte(); Sky = (Sky)r.ReadByte();
                int b = r.ReadByte();
                Landed = (b & 1) != 0; Turning = (b & 2) != 0; Held = (b & 4) != 0; Tripped = (b & 8) != 0; Safe = (b & 16) != 0; Calm = (b & 32) != 0; Lost = (b & 64) != 0;
                for (int i = 0; i < Attached.Length; i++) { Attached[i] = r.ReadInt32(); Cracked[i] = r.ReadInt32(); Revision[i] = r.ReadUInt16(); }
                Removed = r.ReadInt32(); Water = r.ReadInt32();
                Roll = R(); Pitch = R(); DeckHeight = R(); Needle = R(); Heading = R(); Helm = R(); Speed = R(); Throttle = R(); East = R(); North = R(); Time = R();
                PotS = R(); PotU = R(); Across = R(); Swing = R(); Slack = R(); Lag = R(); Need = R(); Spray = R();
                Pot = (PotState)r.ReadByte(); Wanted = (Load)r.ReadByte(); Granted = (Load)r.ReadByte(); Route = (Heat)r.ReadByte();
                int n = r.ReadByte();
                for (int k = 0; k < n; k++)
                {
                    int slot = r.ReadByte();
                    Loose[slot] = new Chunk { Grams = r.ReadInt32(), From = r.ReadByte(), S = r.ReadInt16() * .001, F = r.ReadInt16() * .001, Glide = r.ReadBoolean() ? 1 : 0 };
                    if (Loose[slot].From >= IceField.Count) throw new InvalidDataException();
                }
                for (int i = 0; i < Crew.Length; i++)
                {
                    var c = new Hand { Id = r.ReadUInt64(), Tool = -1 };
                    if (c.Id != 0)
                    {
                        c.S = R(); c.F = R(); c.Yaw = R();
                        c.Act = r.ReadBoolean(); c.At = (Post)r.ReadByte(); c.Tool = r.ReadSByte(); c.OrderId = r.ReadInt32(); c.StruckAt = r.ReadInt32(); c.CalledAt = r.ReadInt32();
                        c.Said = (Reply)r.ReadByte(); c.Call = (Call)r.ReadByte();
                        if (c.Tool >= Tools.Length || c.Tool < -1) throw new InvalidDataException();
                    }
                    Crew[i] = c;
                }
                for (int i = 0; i < Tools.Length; i++) Tools[i] = new Item { Kind = (Tool)r.ReadByte(), Owner = r.ReadSByte(), S = R(), F = R() };
                if (m.Position != m.Length) throw new InvalidDataException();
            }
        }
        public int Find(ulong id) => id == 0 ? -1 : Array.FindIndex(Crew, c => c.Id == id);
        public int LooseGrams { get { int g = 0; foreach (var c in Loose) g += c.Grams; return g; } }
        public int FixedGrams { get { int g = 0; for (int i = 0; i < Attached.Length; i++) g += Attached[i] + Cracked[i]; return g; } }
    }
}
