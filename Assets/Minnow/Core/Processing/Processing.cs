using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace Minnow.Processing
{
    public enum Kind : byte
    {
        Mackerel, Cod
    }
    public enum Station : byte
    {
        A, B, Table, Silver, Cod, Sorter, Cutter, Icer, Chest, Output, Tray0, Tray1, Tray2, Tray3, Tray4, Tray5, Pad, Brake, Pump, Buffer
    }
    public enum Work : byte
    {
        None, Draw, Recover, Park, Pass, Deposit, Lid, Ice, Seal, Lift, Stow, Lay, Sort, Sweep,
        Undo, Stroke, Collect, Feed, Route, Divert, Stop, Clear, Run, Refill, Pump, Brake, Tip, Ring, Throw, Swim, Release, Pace
    }
    public enum Fault : byte
    {
        Idle, Running, Blocked, Warning, Jam, Stopped, NoPower, Reset, EmptyIce
    }
    public enum Cause : byte
    {
        OK, Full, Stale, Invalid, Busy, Reach, Missing, Unsafe, Lost, Held
    }
    public readonly struct Result
    {
        public readonly int Accepted, Remaining, Lost, Revision;
        public readonly Cause Reason;
        public bool Ok => Reason == Cause.OK;
        public Result(int rev, Cause reason, int accepted = 0, int remaining = 0, int lost = 0)
        {
            Revision = rev;
            Reason = reason;
            Accepted = accepted;
            Remaining = remaining;
            Lost = lost;
        }
    }
    public sealed class Item
    {
        public readonly long Lot;
        public readonly int Index;
        public readonly Kind Kind;
        public readonly int Air;
        public bool Cut
        {
            get; internal set;
        }
        public int Frozen
        {
            get; internal set;
        }
        internal Item(long lot, int index, Kind kind, int air)
        {
            Lot = lot;
            Index = index;
            Kind = kind;
            Air = air;
        }
        public int Grade(int clock) => clock - Air >= 24000 ? 50 : clock - Air >= 12000 ? 80 : 100;
        public int Cents(int clock) => Frozen > 0 ? Frozen : (Kind == Kind.Mackerel ? 25 : Cut ? 50 : 40) * Grade(clock);
    }

    // Host-only. Nothing here queries a school or reopens a closed stock operation.
    public sealed partial class Line
    {
        sealed class Scoop
        {
            public int Version, Well = -1, Expiry, Reserved;
            public ulong Operator;
            public readonly List<Item> Fish = new List<Item>(4);
        }
        readonly Dictionary<long, Scoop> scoops = new Dictionary<long, Scoop>();
        readonly HashSet<(long, int)> ranges = new HashSet<(long, int)>();
        readonly Dictionary<(ulong, long), Result> results = new Dictionary<(ulong, long), Result>();
        readonly List<Item>[] bins = new List<Item>[20];
        public IReadOnlyList<Item> this[Station s] => bins[(int)s];
        List<Item> Bin(Station s) => bins[(int)s];
        public readonly Watch Host;
        public readonly bool Heron;
        public readonly int Trip, Epoch;
        public int Rev
        {
            get; private set;
        }
        public int Lost
        {
            get; private set;
        }
        public int Delivered
        {
            get; private set;
        }
        public int Total => ranges.Count;
        public int Clock => Host.Fishing.Hold.Clock;
        public int Wet
        {
            get
            {
                int n = 0;
                foreach (var s in scoops.Values)
                    n += s.Fish.Count;
                return n;
            }
        }
        public int Aboard
        {
            get
            {
                int n = 0;
                foreach (var b in bins)
                    n += b.Count;
                return n;
            }
        }
        public bool High => bins[0].Count + bins[1].Count >= 6;
        public bool Closed
        {
            get; private set;
        }
        // Tokens cover the contents of a gesture's source, including identical replacements.
        // All other operations retain the line-wide optimistic concurrency check.
        public int BoardVersion { get; private set; }
        public int CodVersion { get; private set; }
        public int ChestVersion { get; private set; }
        public static bool AtStow(bool big, V pos, int slot) => slot >= 0 && (big
            ? slot < 12 && V.DistanceSquared(pos, Point(true, Station.Pad, slot)) <= .95f * .95f
            : Fishery.AtPad(pos, slot));

        public bool Brake
        {
            get; private set;
        }
        public Line(Watch host, bool heron, int trip, int epoch)
        {
            Host = host;
            Heron = heron;
            Trip = trip;
            Epoch = epoch;
            for (int i = 0; i < 20; i++)
                bins[i] = new List<Item>(4);
        }
        // 1.1 supplies a stable contiguous slice of its committed lot after first air.
        public bool Offer(int trip, int epoch, long scoop, long lot, int first, int version, Kind[] kinds, int[] air)
        {
            if (Closed || Trip != trip || epoch != Epoch || scoop <= 0 || lot <= 0 || first < 0 || version < 0 ||
                scoops.ContainsKey(scoop) || kinds == null || air == null || kinds.Length != air.Length ||
                air.Length < 1 || air.Length > 4 || first > 12 - air.Length)
                return false;
            for (int i = 0; i < air.Length; i++)
                if (air[i] < 0 || air[i] > Clock || ranges.Contains((lot, first + i)) ||
                    (kinds[i] != Kind.Mackerel && (!Heron || kinds[i] != Kind.Cod)))
                    return false;
            var s = new Scoop { Version = version };
            for (int i = 0; i < air.Length; i++)
            {
                ranges.Add((lot, first + i));
                s.Fish.Add(new Item(lot, first + i, kinds[i], air[i]));
            }
            scoops.Add(scoop, s);
            Rev++;
            return true;
        }
        public int Source(long id) => scoops.TryGetValue(id, out var s) ? s.Version : -1;
        public int Left(long id) => scoops.TryGetValue(id, out var s) ? s.Fish.Count : 0;
        public int Space(int well)
        {
            if (well < 0 || well > 1)
                return 0;
            int n = 4 - bins[well].Count;
            foreach (var s in scoops.Values)
                if (s.Well == well)
                    n -= s.Reserved;
            return n;
        }
        static void Release(Scoop s)
        {
            s.Well = -1;
            s.Operator = 0;
            s.Reserved = 0;
            s.Expiry = 0;
        }
        public void Cancel(ulong actor)
        {
            foreach (var s in scoops.Values)
                if (actor != 0 && s.Operator == actor)
                {
                    Release(s);
                    Rev++;
                }
        }
        public void Cut(long lot)
        {
            if (Closed)
                return;
            foreach (var s in scoops.Values)
                if (s.Fish.Count > 0 && s.Fish[0].Lot == lot)
                {
                    Lost += s.Fish.Count;
                    s.Fish.Clear();
                    s.Version++;
                    Release(s);
                    Rev++;
                }
        }
        // Host-side helper for the 1.1 adapter. Supply the outlet in hull space,
        // and subtract Frame.At(outletWorld) once before comparing speeds.
        public static bool OverRim(bool big, V outlet, V relativeVelocity)
        {
            V centre = (Point(big, Station.A) + Point(big, Station.B)) * .5f;
            V offset = outlet - centre;
            return Math.Abs(offset.X) < .36f && Math.Abs(offset.Z) < .39f &&
                offset.Y >= 0 && offset.Y < float.PositiveInfinity &&
                relativeVelocity.LengthSquared() < .30f * .30f;
        }
        public enum Intake : byte
        {
            Reserve, Tip, Override
        }
        // Trusted net adapter validates the swing, guarded override and lease. IDs are
        // global per trip for net operations. Retrying a refusal returns the refusal.
        public Result Transfer(int trip, int epoch, long op, long scoop, int source, int expected, ulong actor,
            int well, Intake phase, bool tipSafe = false, int guardedTicks = 0)
        {
            if (trip != Trip || epoch != Epoch || op <= 0 || actor == 0)
                return new Result(Rev, Cause.Invalid);
            if (results.TryGetValue((0, op), out var old))
                return old;
            scoops.TryGetValue(scoop, out var s);
            Result Done(Cause reason, int n = 0, int lost = 0) => results[(0, op)] = new Result(Rev, reason, n, s?.Fish.Count ?? 0, lost);
            if (Closed || s == null || s.Fish.Count == 0 || well < 0 || well > 1)
                return Done(Cause.Missing);
            if (source != s.Version || expected != Rev)
                return Done(Cause.Stale);
            if (Brake)
                return Done(Cause.Held);
            int room = Space(well);
            if (phase == Intake.Reserve)
            {
                if (s.Operator != 0)
                    return Done(Cause.Busy);
                if (room == 0)
                    return Done(Cause.Full);
                s.Operator = actor;
                s.Well = well;
                s.Reserved = Math.Min(room, s.Fish.Count);
                s.Expiry = Clock + 500;
                Rev++;
                return Done(Cause.OK);
            }
            bool spill = phase == Intake.Override;
            if (!tipSafe || (!spill && phase != Intake.Tip) || spill && guardedTicks < 100)
                return Done(Cause.Unsafe);
            if (s.Operator != 0 && (s.Operator != actor || s.Well != well))
                return Done(Cause.Busy);
            if (!spill && (s.Operator != actor || Clock >= s.Expiry))
                return Done(Cause.Missing);
            int take = Math.Min(s.Fish.Count, room + s.Reserved);
            if (!spill)
                take = Math.Min(take, s.Reserved);
            // Never discard fish which could fit in the other well or reserved space.
            int overflow = spill ? Math.Max(0, s.Fish.Count - (8 - bins[0].Count - bins[1].Count)) : 0;
            Move(s.Fish, bins[well], take);
            if (overflow > 0)
            {
                s.Fish.RemoveRange(s.Fish.Count - overflow, overflow);
                Lost += overflow;
            }
            Release(s);
            s.Version++;
            Rev++;
            return Done(Cause.OK, take, overflow);
        }
        public void Finish()
        {
            if (Closed)
                return;
            Closed = true;
            Lost += Wet + Aboard;
            foreach (var s in scoops.Values)
            {
                s.Fish.Clear();
                Release(s);
            }
            foreach (var b in bins)
                b.Clear();
            Array.Clear(Owner, 0, 6);
            Rev++;
        }
        static void Move(List<Item> from, List<Item> to, int count)
        {
            for (int i = 0; i < count; i++)
                to.Add(from[i]);
            from.RemoveRange(0, count);
        }

        internal readonly ulong[] Owner = new ulong[6];
        internal readonly V[] Parked = new V[6];
        readonly float[] velocity = new float[6];
        public int Held(ulong id) => id == 0 ? -1 : Array.IndexOf(Owner, id);
        public static Station Tray(int i) => (Station)(10 + i);
        public ulong Carrier(int i) => Owner[i];
        public V Position(int i) => Parked[i];
        public void Drop(ulong id, V feet)
        {
            int t = Held(id);
            if (t < 0)
                return;
            Owner[t] = 0;
            Parked[t] = Fishery.Flat(feet);
            origin[t] = feet.X;
            velocity[t] = 0;
            Rev++;
        }
        public void Disconnect(ulong id)
        {
            int i = Host.Find(id);
            Cancel(id);
            if (i >= 0)
                Drop(id, Host.Crew[i].Pos);
        }
        public static V Point(bool big, Station s, int slot = 0)
        {
            switch (s)
            {
                case Station.A:
                case Station.B:
                    return new V(big ? -2.45f : -1.78f, .85f, (big ? -3f : -3.49f) + (s == Station.A ? -.17f : .17f));
                case Station.Brake:
                    return big ? new V(-2.4f, 1, -3.65f) : new V(-1.65f, 1, -4.22f);
                case Station.Chest:
                    return big ? new V(1.65f, .82f, 1.65f) : IceStation.Opening;
                case Station.Pad:
                    return big ? new V(slot < 6 ? -.8f : .8f, .05f, 3.85f - slot % 6 * 1.25f) : Deck.Pad(slot);
                case Station.Table:
                    return new V(1.65f, .9f, -1.4f);
                case Station.Silver:
                    return new V(1.65f, .9f, -.58f);
                case Station.Cod:
                    return new V(1.65f, .9f, .25f);
                case Station.Pump:
                    return new V(1.8f, 1, -3.35f);
                case Station.Sorter:
                    return new V(-2.45f, .9f, -1.65f);
                case Station.Buffer:
                    return new V(-2.45f, 1, -.94f);
                case Station.Cutter:
                    return new V(-2.45f, .9f, -.15f);
                case Station.Icer:
                    return new V(-2.45f, .9f, 1.35f);
                case Station.Output:
                    return new V(-2.45f, .88f, 2.65f);
                default:
                    return V.Zero;
            }
        }
        public static bool Solid(V p, bool big)
        {
            if (!big)
                return Math.Abs(p.X + 1.78f) < .64f && Math.Abs(p.Z + 3.49f) < .67f;
            return Math.Abs(p.X + 2.45f) < .77f && p.Z > -4.02f && p.Z < 3.42f ||
                Math.Abs(p.X - 1.65f) < .73f && p.Z > -2.1f && p.Z < 2.42f ||
                Math.Abs(p.X - 1.8f) < .55f && Math.Abs(p.Z + 3.35f) < .56f;
        }
        public int Boxes
        {
            get; private set;
        }
        public int Secured
        {
            get; private set;
        }
        public int Slots => Heron ? Boxes : Host.Fishing.Hold.Slots;
        public int Stowed => Heron ? Secured : Host.Fishing.Hold.StoredCents;
        public bool Lid => Host.IceOpen;
        public Pack Stage
        {
            get; private set;
        }
        public int Next => Slots;
        public bool Free(ulong id)
        {
            int i = Host.Find(id);
            return i >= 0 && CrewRules.Available(Host.Crew[i], Host.Box.Owner, Host.Line.User) &&
                !Host.Fishing.Busy(id) && Held(id) < 0 && Host.Crew[i].Patch == 0;
        }
        static bool Uniform(List<Item> b)
        {
            for (int i = 1; i < b.Count; i++)
                if (b[i].Kind != b[0].Kind)
                    return false;
            return true;
        }
        int Empty()
        {
            for (int i = 0; i < 6; i++)
                if (bins[10 + i].Count == 0)
                    return i;
            return -1;
        }
        public Result Do(ulong actor, int trip, int epoch, long op, int expected, Work work, Station at, int arg = 0, int holdRev = -1)
        {
            if (actor == 0 || op <= 0 || trip != Trip || epoch != Epoch)
                return new Result(Rev, Cause.Invalid);
            if (results.TryGetValue((actor, op), out var old))
                return old;
            int a = Host.Find(actor), t = Held(actor);
            Result Done(Cause reason, int n = 0)
            {
                if (reason == Cause.OK)
                {
                    Rev++;
                    // Pass and park carry the current aim too, but do not edit that station.
                    if (work != Work.Pass && work != Work.Park)
                    {
                        if (at == Station.Chest) ChestVersion = Rev;
                        if (at == Station.Table || work == Work.Divert || work == Work.Undo)
                            BoardVersion = Rev;
                        if (at == Station.Cod || ((work == Work.Sort || work == Work.Sweep) && (arg & 1) != 0))
                            CodVersion = Rev;
                    }
                }
                return results[(actor, op)] = new Result(Rev, reason, n, t < 0 ? 0 : bins[10 + t].Count);
            }
            if (Closed || a < 0 || expected != Rev)
                return Done(Cause.Stale);
            var s = Host.Crew[a];
            if (!CrewRules.Available(s, Host.Box.Owner, Host.Line.User) || Host.Fishing.Owned(actor) >= 0 || s.Patch != 0)
                return Done(Cause.Busy);
            ref CatchHold h = ref Host.Fishing.Hold;
            if (h.Carrier == actor && work != Work.Stow && work != Work.Park)
                return Done(Cause.Busy);
            if ((at == Station.Chest || at == Station.Pad) && !Heron && holdRev != h.Revision)
                return Done(Cause.Stale);
            int j = (int)at - 10;
            var target = j >= 0 && j < 6 ? Parked[j] : Point(Heron, at, Slots);
            if (work != Work.Park && work != Work.Pass && V.DistanceSquared(s.Pos, Fishery.Flat(target)) > 1.52f * 1.52f)
                return Done(Cause.Reach);
            if (!Heron && at == Station.Chest && !IceAccess.Reach(s.Pos, Host.Cargo))
                return Done(Cause.Reach);
            var tray = t < 0 ? null : bins[t + 10];
            if (work == Work.Stow && at == Station.Pad && !AtStow(Heron, s.Pos, Slots))
                return Done(Slots >= (Heron ? 12 : 6) ? Cause.Full : Cause.Reach);
            if (work == Work.Park)
            {
                if (t >= 0)
                {
                    Drop(actor, s.Pos);
                    return Done(Cause.OK);
                }
                if (h.Carrier == actor && Host.FishRequest(actor, FishAction.Return, -1, h.Revision, default))
                    return Done(Cause.OK);
            }
            if (work == Work.Pass && t >= 0 && arg >= 0 && arg < 6)
            {
                var peer = Host.Crew[arg];
                if (!Free(peer.Id) || V.DistanceSquared(peer.Pos, s.Pos) > 1.65f * 1.65f)
                    return Done(Cause.Busy);
                Owner[t] = peer.Id;
                return Done(Cause.OK, tray.Count);
            }
            if (work == Work.Recover && t < 0 && j >= 0 && j < 6 && Owner[j] == 0 && bins[j + 10].Count > 0)
            {
                Owner[j] = actor;
                return Done(Cause.OK, bins[j + 10].Count);
            }
            if (at == Station.Brake && work == Work.Brake)
            {
                Brake = !Brake;
                if (Brake)
                    foreach (var scoop in scoops.Values)
                        Release(scoop);
                return Done(Cause.OK);
            }
            if (at == Station.A || at == Station.B)
            {
                var well = Bin(at);
                if (work != Work.Draw || well.Count == 0 || t >= 0 && sealedTray[t])
                    return Done(Cause.Invalid);
                if (t < 0)
                    t = Empty();
                if (t < 0)
                    return Done(Cause.Full);
                tray = bins[10 + t];
                if (tray.Count > 0 && (!Uniform(tray) || !Uniform(well) || well[0].Kind != tray[0].Kind))
                    return Done(Cause.Invalid);
                if (arg < 0 || arg > 4) return Done(Cause.Invalid);
                int count = Math.Min(arg == 0 ? 4 : arg, Math.Min(4 - tray.Count, well.Count));
                if (count == 0)
                    return Done(Cause.Full);
                Move(well, tray, count);
                Owner[t] = actor;
                return Done(Cause.OK, count);
            }
            if (at == Station.Chest && work == Work.Lid)
            {
                Host.IceOpen = !Host.IceOpen;
                return Done(Cause.OK);
            }
            if (!Heron)
            {
                if (at == Station.Chest && work == Work.Deposit && t >= 0 && Host.IceOpen && h.Room)
                {
                    int n = Math.Min(tray.Count, 4 - h.Count - Host.Fishing.Pending);
                    if (n <= 0)
                        return Done(Cause.Full);
                    for (int k = 0; k < n; k++)
                        h.Land(tray[k].Air);
                    tray.RemoveRange(0, n);
                    Delivered += n;
                    if (tray.Count == 0)
                        Owner[t] = 0;
                    return Done(Cause.OK, n);
                }
                FishAction action = work switch
                {
                    Work.Ice => FishAction.Ice,
                    Work.Seal => FishAction.Seal,
                    Work.Lift => FishAction.Carry,
                    Work.Stow => FishAction.Stow,
                    _ => FishAction.Rack
                };
                if (t < 0 && action != FishAction.Rack && at == (work == Work.Stow ? Station.Pad : Station.Chest)
                    && Host.FishRequest(actor, action, -1, holdRev, default))
                    return Done(Cause.OK);
                return Done(Cause.Invalid);
            }
            if (work == Work.Pace && at == Station.Brake && t < 0)
            {
                Steady = !Steady;
                return Done(Cause.OK);
            }
            var why = Operate(actor, work, at, arg, ref t, out int moved);
            return Done(why, moved);
        }
    }
}
