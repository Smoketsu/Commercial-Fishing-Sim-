using System;
using System.IO;
using V = System.Numerics.Vector3;
using Q = System.Numerics.Quaternion;

namespace Minnow.Processing
{
    // Horizontal drift is tolerated. A tap remains an equivalent accessibility input.
    public static class KnifeGuide
    {
        public static bool Tap(float x, float y) => x*x + y*y <= 144;
        public static float Travel(float x, float y) => Math.Clamp((-y - Math.Max(0, Math.Abs(x) - 18) * .65f) / 76f, 0f, 1f);
        public static bool Complete(float x, float y) => Tap(x,y) || Travel(x,y) >= 1;
    }

    // The wire picture contains no balances, lot IDs, exposure ledger or historical events.
    public sealed class Picture
    {
        public int Tick, Epoch, Rev, HoldRev, Slots, Cents, Wet, Ice, Wear, Winner, Pending;
        public int BoardVersion, CodVersion, ChestVersion;
        public bool Steady;
        public int RevisionFor(Work w, Station s) => Expected(w, s, Rev, BoardVersion, CodVersion, ChestVersion);
        internal static int Expected(Work w, Station s, int revision, int board, int cod, int chest)
        {
            if (s == Station.Cod && w == Work.Stroke) return cod;
            if (s == Station.Table && (w == Work.Sort || w == Work.Sweep)) return board;
            if (s == Station.Chest && (w == Work.Ice || w == Work.Seal)) return chest;
            return revision;
        }
        public bool Heron, Lid, Brake, Pump, Whole, High;
        public float Swing;
        public Pack Stage, Output;
        public Ring Ring;
        public readonly Sailor[] Crew = new Sailor[6];
        public readonly int[] ActionTick = new int[6], Grade = new int[20], Space = new int[2], Age = new int[2];
        public readonly byte[] CutSlot = new byte[6];
        public readonly Work[] Action = new Work[6];
        public readonly Station[] Target = new Station[6];
        public readonly int[] Owner = new int[6];
        public readonly bool[] Seal = new bool[6];
        public readonly V[] Parked = new V[6];
        public readonly byte[,] Fish = new byte[20, 4]; // zero empty, one silver, two cod, three dressed
        public readonly Fault[] State = new Fault[3];
        public readonly float[] Progress = new float[3];
        public int Find(ulong actor)
        {
            for (int i = 0; i < 6; i++)
                if (Crew[i].Id == actor)
                    return i;
            return -1;
        }
        public int Held(int seat) => Array.IndexOf(Owner, seat);
        public int Count(int s)
        {
            int n = 0;
            while (n < 4 && Fish[s, n] != 0)
                n++;
            return n;
        }
        public int Count(Station s) => Count((int)s);
        public V Point(Station s) => s >= Station.Tray0 && s <= Station.Tray5 ? Parked[(int)s - 10] : Line.Point(Heron, s, Slots);
        public static float Roll(int tick) => .09f * MathF.Sin(.026f * tick);
        public static Frame Pose(int tick)
        {
            float t = .02f * tick;
            V p = new V(0, .82f + .12f * MathF.Sin(t), 0);
            return new Frame(p, Q.CreateFromYawPitchRoll(0, .035f * MathF.Sin(t), Roll(tick)),
                new V(0, .12f * MathF.Cos(t), 0), new V(.035f * MathF.Cos(t), 0, .117f * MathF.Cos(1.3f * t)), p);
        }
        // Only the host sends a picture. Each datagram is a complete baseline.
        public void Write(BinaryWriter b)
        {
            void Vec(V p)
            {
                b.Write(p.X);
                b.Write(p.Y);
                b.Write(p.Z);
            }
            b.Write(Epoch);
            b.Write(Tick);
            b.Write(Rev);
            b.Write(HoldRev);
            b.Write(BoardVersion);
            b.Write(CodVersion);
            b.Write(ChestVersion);
            b.Write(Steady);
            b.Write(Heron);
            b.Write(Lid);
            b.Write(Brake);
            b.Write(Pump);
            b.Write(Whole);
            b.Write(High);
            b.Write(Swing);
            b.Write(Slots);
            b.Write(Cents);
            b.Write(Wet);
            b.Write(Ice);
            b.Write(Wear);
            b.Write(Winner);
            b.Write(Pending);
            b.Write((byte)Stage);
            b.Write((byte)Output);
            b.Write(Space[0]);
            b.Write(Space[1]);
            b.Write(Age[0]);
            b.Write(Age[1]);
            b.Write((byte)Ring.State);
            b.Write(Ring.User);
            Vec(Ring.Point);
            for (int i = 0; i < 6; i++)
            {
                var s = Crew[i];
                b.Write(s.Id);
                Vec(s.Pos);
                b.Write(s.Yaw);
                b.Write(s.Pitch);
                b.Write((byte)s.Mode);
                b.Write(s.Braced);
                b.Write(s.Progress);
                b.Write(Owner[i]);
                b.Write(Seal[i]);
                Vec(Parked[i]);
                b.Write(ActionTick[i]);
                b.Write((byte)Action[i]);
                b.Write((byte)Target[i]);
                b.Write(CutSlot[i]);
            }
            for (int i = 0; i < 20; i++)
            {
                b.Write(Grade[i]);
                for (int j = 0; j < 4; j++)
                    b.Write(Fish[i, j]);
            }
            for (int i = 0; i < 3; i++)
            {
                b.Write((byte)State[i]);
                b.Write(Progress[i]);
            }
        }
        public bool Read(BinaryReader b)
        {
            V Vec() => new V(b.ReadSingle(), b.ReadSingle(), b.ReadSingle());
            int epoch = b.ReadInt32(), tick = b.ReadInt32();
            if (epoch < Epoch || epoch == Epoch && tick <= Tick)
                return false;
            Epoch = epoch;
            Tick = tick;
            Rev = b.ReadInt32();
            HoldRev = b.ReadInt32();
            BoardVersion = b.ReadInt32();
            CodVersion = b.ReadInt32();
            ChestVersion = b.ReadInt32();
            Steady = b.ReadBoolean();
            Heron = b.ReadBoolean();
            Lid = b.ReadBoolean();
            Brake = b.ReadBoolean();
            Pump = b.ReadBoolean();
            Whole = b.ReadBoolean();
            High = b.ReadBoolean();
            Swing = b.ReadSingle();
            Slots = b.ReadInt32();
            Cents = b.ReadInt32();
            Wet = b.ReadInt32();
            Ice = b.ReadInt32();
            Wear = b.ReadInt32();
            Winner = b.ReadInt32();
            Pending = b.ReadInt32();
            Stage = (Pack)b.ReadByte();
            Output = (Pack)b.ReadByte();
            Space[0] = b.ReadInt32();
            Space[1] = b.ReadInt32();
            Age[0] = b.ReadInt32();
            Age[1] = b.ReadInt32();
            Ring.State = (RingMode)b.ReadByte();
            Ring.User = b.ReadUInt64();
            Ring.Point = Vec();
            for (int i = 0; i < 6; i++)
            {
                Crew[i] = new Sailor
                {
                    Id = b.ReadUInt64(),
                    Pos = Vec(),
                    Yaw = b.ReadSingle(),
                    Pitch = b.ReadSingle(),
                    Mode = (Mode)b.ReadByte(),
                    Braced = b.ReadByte(),
                    Progress = b.ReadSingle()
                };
                Owner[i] = b.ReadInt32();
                Seal[i] = b.ReadBoolean();
                Parked[i] = Vec();
                ActionTick[i] = b.ReadInt32();
                Action[i] = (Work)b.ReadByte();
                Target[i] = (Station)b.ReadByte();
                CutSlot[i] = b.ReadByte();
            }
            for (int i = 0; i < 20; i++)
            {
                Grade[i] = b.ReadInt32();
                for (int j = 0; j < 4; j++)
                    Fish[i, j] = b.ReadByte();
            }
            for (int i = 0; i < 3; i++)
            {
                State[i] = (Fault)b.ReadByte();
                Progress[i] = b.ReadSingle();
            }
            return true;
        }
        public Station Aim(int seat, float yaw, float pitch, out int index, out int peer)
        {
            var self = Crew[seat];
            var eye = self.Pos + V.UnitY * 1.61f;
            float a = pitch * .017453293f;
            V dir = Motor.Wish(new Command { Z = 1, Yaw = yaw }) * MathF.Cos(a) - V.UnitY * MathF.Sin(a);
            index = 0;
            peer = -1;
            float best = .81f;
            var result = (Station)255;
            for (int i = 0; i < 19; i++)
            {
                var s = (Station)i;
                if (!Heron && i > 1 && i < 8 || !Heron && (i == 9 || i == 18))
                    continue;
                if (i >= 10 && i <= 15 && (Owner[i - 10] >= 0 || Count(i) == 0))
                    continue;
                if (i == 16 && Held(seat) < 0 && Winner != seat)
                    continue;
                var point = Point(s);
                if (V.DistanceSquared(Fishery.Flat(point), self.Pos) > 2.31f)
                    continue;
                float score = V.Dot(dir, V.Normalize(point - eye));
                if (score <= best)
                    continue;
                best = score;
                result = s;
                if (s == Station.Table || s == Station.Cod)
                {
                    float along = (eye + dir * ((point.Y - eye.Y) / Math.Min(-.05f, dir.Y))).Z - point.Z;
                    index = Math.Clamp((int)MathF.Round(along / .14f + 1.5f), 0, Math.Max(0, Count(i) - 1));
                }
            }
            if (Held(seat) >= 0)
                for (int i = 0; i < 6; i++)
                {
                    if (i == seat || Crew[i].Id == 0 || V.Distance(Crew[i].Pos, self.Pos) > 1.65f)
                        continue;
                    float score = V.Dot(dir, V.Normalize(Crew[i].Pos + V.UnitY * 1.22f - eye));
                    if (score > Math.Max(.92f, best))
                    {
                        peer = i;
                        best = score;
                    }
                }
            return result;
        }
    }

    public sealed class Drill : ISea
    {
        public readonly Watch Watch = new Watch();
        public readonly Picture View = new Picture();
        public readonly Command[] Input = new Command[6];
        public readonly Line Line;
        public int Tick
        {
            get; private set;
        }
        public float Height(V p) => 0;
        int next = 1, swing, well, offered;
        readonly bool allCod;
        long transfer;
        readonly int[] last = new int[6];
        readonly int batches;
        const ulong Lift = 999999;
        public Drill(bool big, int epoch, bool codOnly = false)
        {
            Watch.Reset();
            Line = new Line(Watch, big, 1, epoch);
            batches = big ? 6 : 3;
            allCod = codOnly;
            PresentScoop();
            Project();
        }
        void PresentScoop()
        {
            if (next <= batches && next > offered)
            {
                int id = ++offered;
                bool big = Line.Heron, codOnly = allCod;
                var kinds = new Kind[4];
                for (int j = 0; j < 4; j++)
                    if (big && (codOnly || id == 1 || id == 3 || id == 4 || id == 6 || id == 2 && j % 2 == 1))
                        kinds[j] = Kind.Cod;
                Line.Offer(1, Line.Epoch, id, 1 + (id - 1) / 3, (id - 1) % 3 * 4, 1, kinds, new[] { Line.Clock, Line.Clock, Line.Clock, Line.Clock });
            }
        }
        public int Join(ulong actor)
        {
            int i = Watch.Join(actor);
            if (i >= 0)
            {
                Watch.Crew[i].Board(new V(i % 2 == 0 ? -.68f : .65f, 0, -2.65f + i / 2 * 1.12f));
                Input[i] = new Command { Yaw = 270, Pitch = 35 };
                last[i] = 0;
                View.ActionTick[i] = -100;
                View.Action[i] = Work.None;
                View.CutSlot[i] = 0;
            }
            return i;
        }
        public void Leave(ulong actor)
        {
            Line.Disconnect(actor);
            Watch.Leave(actor);
        }
        public void Step()
        {
            int tick = ++Tick;
            var before = Picture.Pose(tick - 1);
            var pose = Picture.Pose(tick);
            if (!Line.Heron)
            {
                for (int i = 0; i < 6; i++)
                    prior[i] = Watch.Crew[i].Pos;
                Watch.Tick(Input, before, pose, this);
                for (int i = 0; i < 6; i++)
                {
                    ref var s = ref Watch.Crew[i];
                    if (s.Id != 0 && s.Mode == Mode.Deck && Line.Solid(s.Pos, false))
                    {
                        s.Pos = prior[i];
                        s.Velocity = V.Zero;
                    }
                }
            }
            else
            {
                for (int i = 0; i < 6; i++)
                {
                    ref var s = ref Watch.Crew[i];
                    if (s.Id == 0)
                        continue;
                    var cmd = Input[i];
                    s.Yaw = cmd.Yaw;
                    s.Pitch = cmd.Pitch;
                    s.Braced = (byte)(cmd.Has(Buttons.Brace) ? 1 : 0);
                    V v = Motor.Wish(cmd) * (s.Braced != 0 ? 1.1f : Line.Held(s.Id) >= 0 ? 2.25f : 3.6f);
                    if (s.Braced == 0)
                        v.X -= MathF.Sin(Picture.Roll(tick)) * 2;
                    V p = s.Pos;
                    p.X = Math.Clamp(p.X + .02f * v.X, -3.15f, 3.15f);
                    if (!Line.Solid(p, true))
                        s.Pos = p;
                    p = s.Pos;
                    p.Z = Math.Clamp(p.Z + .02f * v.Z, -4.45f, 4.45f);
                    if (!Line.Solid(p, true))
                        s.Pos = p;
                }
            }
            Line.Step(Picture.Roll(tick));
            if (!Line.Brake)
                PresentScoop();
            if (Line.Brake)
                swing = 0;
            else if (next <= batches)
            {
                if (swing == 0 && (Line.Space(0) >= 4 || Line.Space(1) >= 4))
                {
                    well = Line.Space(0) >= 4 ? 0 : 1;
                    if (Line.Transfer(1, Line.Epoch, ++transfer, next, Line.Source(next), Line.Rev, Lift, well, Line.Intake.Reserve).Ok)
                        swing = 1;
                }
                else if (swing > 0 && (swing += Line.Steady ? 1 : 2) >= 239)
                {
                    if (Line.Transfer(1, Line.Epoch, ++transfer, next, Line.Source(next), Line.Rev, Lift, well, Line.Intake.Tip, true).Ok)
                        next++;
                    swing = 0;
                }
            }
            Project();
        }
        readonly V[] prior = new V[6];
        public Cause Apply(ulong actor, int epoch, int seq, int rev, int hold, Work job, Station at, int arg, float yaw, float pitch)
        {
            int seat = Watch.Find(actor);
            if (actor == 0 || seat < 0 || epoch != Line.Epoch || seq <= last[seat] || !(Math.Abs(yaw) <= 360 && Math.Abs(pitch) <= 90))
                return Cause.Stale;
            last[seat] = seq;
            ref var s = ref Watch.Crew[seat];
            if (!Line.Heron && (job == Work.Swim || job == Work.Ring || job == Work.Throw || job == Work.Release))
            {
                var station = Deck.Nearby(s.Pos, s.Mode, 0);
                if (job == Work.Ring && s.Mode != Mode.Swim && station != Fixture.Ring)
                    return Cause.Reach;
                if (job == Work.Swim || job == Work.Ring)
                    Line.Drop(actor, s.Pos);
                s.Yaw = yaw;
                s.Pitch = pitch;
                Watch.Act(seat, job == Work.Swim ? ActionKey.Overboard : job == Work.Throw ? ActionKey.Throw :
                    job == Work.Release ? ActionKey.Drop : ActionKey.Use, Picture.Pose(Tick));
                return Cause.OK;
            }
            var aimed = View.Aim(seat, yaw, pitch, out _, out int peer);
            if (job == Work.Pass ? arg != peer : job != Work.Park && at != aimed)
                return Cause.Reach;
            // Only rebase a gesture when its source is unchanged. Destination capacity,
            // inventory, actor, item kind and hold revision are checked again inside Do.
            if (rev != Picture.Expected(job, at, Line.Rev, Line.BoardVersion, Line.CodVersion, Line.ChestVersion))
                return Cause.Stale;
            var result = Line.Do(actor, 1, epoch, seq, Line.Rev, job, at, arg, hold);
            if (result.Ok)
            {
                View.ActionTick[seat] = Tick;
                View.Action[seat] = job;
                if (job == Work.Stroke) View.CutSlot[seat] = (byte)arg;
                View.Target[seat] = at;
                if (job == Work.Brake)
                    swing = 0;
                Project();
            }
            return result.Reason;
        }
        public void Project()
        {
            var v = View;
            var h = Watch.Fishing.Hold;
            v.Tick = Tick;
            v.Epoch = Line.Epoch;
            v.Heron = Line.Heron;
            v.Rev = Line.Rev;
            v.BoardVersion = Line.BoardVersion;
            v.CodVersion = Line.CodVersion;
            v.ChestVersion = Line.ChestVersion;
            v.Steady = Line.Steady;
            v.HoldRev = h.Revision;
            v.Ring = Watch.Line;
            v.Pending = Watch.Fishing.Pending;
            v.Stage = Line.Heron ? Line.Stage : h.Stage;
            v.Lid = Line.Lid;
            v.Output = Line.Output;
            v.Brake = Line.Brake;
            v.Pump = Line.Pump;
            v.Whole = Line.Whole;
            v.Swing = swing / 239f;
            v.High = Line.High;
            v.Space[0] = Line.Space(0);
            v.Space[1] = Line.Space(1);
            v.Slots = Line.Slots;
            v.Cents = Line.Stowed;
            v.Wet = Line.Wet + 4 * (batches - offered);
            v.Ice = Line.Ice;
            v.Wear = Line.Wear;
            Array.Copy(Watch.Crew, v.Crew, 6);
            v.Winner = h.Carrier == 0 ? -1 : Watch.Find(h.Carrier);
            for (int i = 0; i < 6; i++)
            {
                v.Owner[i] = Line.Carrier(i) == 0 ? -1 : Watch.Find(Line.Carrier(i));
                v.Seal[i] = Line.Sealed(i);
                v.Parked[i] = Line.Position(i);
            }
            for (int i = 0; i < 20; i++)
            {
                var b = Line[(Station)i];
                v.Grade[i] = 100;
                if (i < 2)
                    v.Age[i] = b.Count == 0 ? 0 : (Line.Clock - b[0].Air) / 50;
                for (int j = 0; j < 4; j++)
                {
                    if (j >= b.Count)
                    {
                        v.Fish[i, j] = 0;
                        continue;
                    }
                    var f = b[j];
                    v.Fish[i, j] = (byte)(f.Cut ? 3 : f.Kind == Kind.Cod ? 2 : 1);
                    v.Grade[i] = Math.Min(v.Grade[i], f.Frozen == 0 ? f.Grade(Line.Clock) : f.Frozen / (f.Kind == Kind.Mackerel ? 25 : f.Cut ? 50 : 40));
                }
            }
            if (!Line.Heron && h.Count > 0)
            {
                v.Grade[8] = h.CurrentCents / (25 * h.Count);
                for (int j = 0; j < h.Count; j++)
                    v.Fish[8, j] = 1;
            }
            for (int i = 0; i < 3; i++)
            {
                v.State[i] = Line.Drives[i].State;
                v.Progress[i] = Line.Drives[i].Progress;
            }
        }
    }
}
