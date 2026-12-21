// 1.2 processing review, scoped intake excerpt with expanded practice kinds.
using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace Minnow.Marine.Intake
{
    public enum Kind : byte
    {
        Mackerel, Cod, Herring, Halibut, Pollock
    }
    public enum Station : byte
    {
        A, B, Table, Silver, Cod, Sorter, Cutter, Icer, Chest, Output, Tray0, Tray1, Tray2, Tray3, Tray4, Tray5, Pad, Brake, Pump, Buffer
    }
    public enum Work : byte
    {
        None, Draw, Recover, Park, Pass, Deposit, Lid, Ice, Seal, Lift, Stow, Lay, Sort, Sweep,
        Undo, Stroke, Collect, Feed, Route, Divert, Stop, Clear, Run, Refill, Pump, Brake, Tip, Ring, Throw, Swim, Release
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
        public int Cents(int clock)
        {
            if(Frozen>0)return Frozen;
            int fresh=Kind switch {
                Kind.Mackerel=>2500, Kind.Herring=>3750, Kind.Cod=>Cut?5000:4000,
                Kind.Halibut=>5500, _=>throw new InvalidOperationException("Unpriced")
            };
            return fresh*Grade(clock)/100;
        }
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
                    (kinds[i] != Kind.Mackerel && (!Heron || kinds[i] != Kind.Cod && kinds[i]!=Kind.Herring)))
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
        static void Move(List<Item> from, List<Item> to, int count)
        {
            for (int i = 0; i < count; i++)
                to.Add(from[i]);
            from.RemoveRange(0, count);
        }
    }
}
