using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;

namespace Minnow.Processing
{
    public interface IPower
    {
        // Engineering answers the complete request atomically each host tick.
        Grant Allocate(int winch, int pump, int sorter, int cutter, int icer);
    }
    public readonly struct Grant
    {
        public readonly int Sorter, Cutter, Icer;
        public readonly string Reason;
        public Grant(int s, int c, int i, string reason)
        {
            Sorter = s;
            Cutter = c;
            Icer = i;
            Reason = reason;
        }
    }
    public sealed class SixUnits : IPower
    {
        public Grant Allocate(int winch, int pump, int sorter, int cutter, int icer)
        {
            bool shed = winch + pump + sorter + cutter + icer > 6;
            return new Grant(sorter, shed ? 0 : cutter, icer, shed ? "Pump priority" : "");
        }
    }
    public sealed class Drive
    {
        public readonly int Duration, Draw;
        public int Elapsed
        {
            get; internal set;
        }
        public int Completed
        {
            get; internal set;
        }
        public bool Stopped
        {
            get; internal set;
        }
        public bool Trip
        {
            get; internal set;
        }
        public bool Powered { get; internal set; } = true;
        public Fault State
        {
            get; internal set;
        }
        public Drive(int cycle, int draw)
        {
            Duration = cycle;
            Draw = draw;
        }
        public float Progress => Elapsed / (float)Duration;
    }
    public sealed partial class Line
    {
        public IPower Power = new SixUnits();
        public Grant Granted
        {
            get; private set;
        }
        public readonly Drive[] Drives = { new Drive(200, 1), new Drive(400, 2), new Drive(300, 1) };
        public bool Pump
        {
            get; private set;
        }
        public void SetDemand(bool pump)
        {
            if (!Closed && Heron && Pump != pump)
            {
                Pump = pump;
                Rev++;
            }
        }
        public bool Whole
        {
            get; private set;
        }
        public int Ice { get; private set; } = 2;
        // Accumulate actual loaded knife travel. Idle, blocked and stopped time are free.
        // A lost feed under load leaves extra debris once per trip. No random failures.
        const int JamLoad = 12000;
        int debrisLoad;
        public bool Steady { get; private set; }
        public int Wear => 100 * debrisLoad / JamLoad;
        public bool Debris => Wear >= 70;
        public bool Jam => debrisLoad >= JamLoad;
        public static int RequestedLoad(bool brake, bool steady, bool pump) =>
            (brake ? 0 : steady ? 1 : 2) + (pump ? 2 : 0) + (steady ? 3 : 4);
        readonly bool[] sealedTray = new bool[6];
        public bool Sealed(int i) => sealedTray[i];
        public Pack Output
        {
            get; private set;
        }
        public bool Filled(Station s) => s == Station.Output ? Output == Pack.Closed : Stage == Pack.Closed;
        static bool Fits(List<Item> b, Item item) => b.Count < 4 && (b.Count == 0 || b[0].Kind == item.Kind);
        void Freeze(List<Item> b)
        {
            foreach (var f in b)
                f.Frozen = f.Cents(Clock);
        }
        Cause Operate(ulong actor, Work w, Station at, int arg, ref int t, out int n)
        {
            n = 0;
            List<Item> tray = t < 0 ? null : bins[t + 10];
            if (t >= 0 && sealedTray[t])
            {
                if (w != Work.Stow || at != Station.Pad || Boxes >= 12 ||
                   !AtStow(true, Host.Crew[Host.Find(actor)].Pos, Boxes))
                    return Cause.Invalid;
                n = tray.Count;
                foreach (var f in tray)
                    Secured += f.Frozen;
                Delivered += n;
                tray.Clear();
                sealedTray[t] = false;
                Owner[t] = 0;
                Boxes++;
                return Cause.OK;
            }
            if (w == Work.Pump && at == Station.Pump && t < 0)
            {
                Pump = !Pump;
                return Cause.OK;
            }
            if (at > Station.Output)
                return Cause.Invalid;
            var b = Bin(at);
            if (t >= 0)
            {
                if (w == Work.Deposit && at == Station.Chest && Lid && Stage == Pack.Filling && Boxes < 12 && Uniform(tray) && Fits(b, tray[0]))
                    n = Math.Min(tray.Count, 4 - b.Count);
                else if ((w == Work.Lay && at == Station.Table || w == Work.Feed && at == Station.Sorter) && b.Count == 0)
                    n = tray.Count;
                if (n == 0)
                    return Cause.Invalid;
                Move(tray, b, n);
                Owner[t] = tray.Count == 0 ? 0 : actor;
                return Cause.OK;
            }
            if (at == Station.Table && (w == Work.Sort || w == Work.Sweep))
            {
                int index = arg >> 1;
                if (index < 0 || index >= b.Count || b[index].Kind != (Kind)(arg & 1))
                    return Cause.Invalid;
                var to = Bin((arg & 1) == 0 ? Station.Silver : Station.Cod);
                if (to.Count == 4)
                    return Cause.Full;
                if (w == Work.Sweep)
                {
                    if (!Uniform(b))
                        return Cause.Invalid;
                    n = Math.Min(b.Count, 4 - to.Count);
                    Move(b, to, n);
                }
                else
                {
                    to.Add(b[index]);
                    b.RemoveAt(index);
                    n = 1;
                }
                return Cause.OK;
            }
            if (at == Station.Cod || at == Station.Silver)
            {
                if (b.Count == 0)
                    return Cause.Missing;
                if (w == Work.Stroke && at == Station.Cod && arg >= 0 && arg < b.Count && !b[arg].Cut)
                {
                    b[arg].Cut = true;
                    n = 1;
                    return Cause.OK;
                }
                if (w == Work.Undo && Bin(Station.Table).Count < 4)
                {
                    Move(b, Bin(Station.Table), 1);
                    n = 1;
                    return Cause.OK;
                }
                if (w == Work.Collect && (t = Empty()) >= 0)
                {
                    n = b.Count;
                    Move(b, bins[t + 10], n);
                    Owner[t] = actor;
                    return Cause.OK;
                }
            }
            if ((at == Station.Chest && Lid || at == Station.Output) && b.Count > 0)
            {
                bool manual = at == Station.Chest;
                Pack stage = manual ? Stage : Output;
                if (w == Work.Ice && manual && stage == Pack.Filling)
                {
                    Freeze(b);
                    Stage = Pack.Iced;
                    return Cause.OK;
                }
                if (w == Work.Seal && stage == Pack.Iced)
                {
                    if (manual)
                        Stage = Pack.Closed;
                    else
                        Output = Pack.Closed;
                    return Cause.OK;
                }
                if (w == Work.Lift && stage == Pack.Closed && (t = Empty()) >= 0)
                {
                    n = b.Count;
                    Move(b, bins[t + 10], n);
                    Owner[t] = actor;
                    sealedTray[t] = true;
                    if (manual)
                        Stage = Pack.Filling;
                    else
                        Output = Pack.Filling;
                    return Cause.OK;
                }
            }
            if (at >= Station.Sorter && at <= Station.Icer)
            {
                var d = Drives[(int)at - 5];
                if (w == Work.Stop && !d.Stopped)
                {
                    d.Stopped = true;
                    return Cause.OK;
                }
                if (w == Work.Clear && at == Station.Cutter && d.Stopped && debrisLoad > 0)
                {
                    debrisLoad = 0;
                    return Cause.OK;
                }
                if (w == Work.Run && (d.Stopped || d.Trip) && d.Powered && !(at == Station.Cutter && Jam))
                {
                    d.Stopped = d.Trip = false;
                    return Cause.OK;
                }
                if (w == Work.Route && at == Station.Sorter)
                {
                    Whole = !Whole;
                    return Cause.OK;
                }
                if (w == Work.Refill && at == Station.Icer && Ice < 3)
                {
                    Ice = 3;
                    return Cause.OK;
                }
                if (w == Work.Divert && at == Station.Sorter && b.Count > 0 && Bin(Station.Table).Count == 0)
                {
                    n = b.Count;
                    Move(b, Bin(Station.Table), n);
                    d.Elapsed = 0;
                    return Cause.OK;
                }
            }
            return Cause.Invalid;
        }
        // Call once after Watch.Tick. Heron has no rod simulation, so it advances its own clock.
        public void Step(float roll)
        {
            if (Closed)
                return;
            if (Heron)
                Host.Fishing.Hold.Clock++;
            foreach (var s in scoops.Values)
                if (s.Operator != 0 && Clock >= s.Expiry)
                {
                    Release(s);
                    Rev++;
                }
            for (int i = 0; i < 6; i++)
            {
                if (bins[10 + i].Count == 0)
                    continue;
                if (Owner[i] != 0)
                {
                    int seat = Host.Find(Owner[i]);
                    if (seat < 0 || Host.Crew[seat].Mode != Mode.Deck)
                        Drop(Owner[i], Parked[i]);
                    else
                        Parked[i] = Host.Crew[seat].Pos;
                }
                else
                {
                    // A parked tray slides through a short tether travel, then hits its stop.
                    bool held = false;
                    for (int j = 0; j < 6 && !held; j++)
                    {
                        var person = Host.Crew[j];
                        held = person.Id != 0 && person.Braced != 0 && Free(person.Id) && V.DistanceSquared(person.Pos, Parked[i]) < .85f * .85f;
                    }
                    velocity[i] = held ? 0 : Math.Clamp(.94f * velocity[i] - .1962f * MathF.Sin(roll), -.45f, .45f);
                    V p = Parked[i];
                    float x = p.X + velocity[i] * .02f;
                    p.X = Math.Clamp(x, origin[i] - .19f, origin[i] + .19f);
                    if (p.X != x)
                        velocity[i] = 0;
                    if (!Solid(p, Heron) && (Heron || !Deck.Blocked(p, 1, 0, .15f)))
                        Parked[i] = p;
                }
            }
            if (!Heron)
                return;
            Granted = Power.Allocate(Brake ? 0 : Steady ? 1 : 2, Pump ? 2 : 0, 1, Steady ? 1 : 2, 1);
            Advance(2, Granted.Icer);
            Advance(1, Granted.Cutter);
            if (bins[6].Count == 0 && bins[19].Count > 0)
            {
                Move(bins[19], bins[6], bins[19].Count);
                Rev++;
            }
            Advance(0, Granted.Sorter);
        }
        readonly float[] origin = new float[6];
        void Advance(int i, int grant)
        {
            Drive d = Drives[i];
            var b = bins[5 + i];
            d.Powered = grant >= (i == 1 && Steady ? 1 : d.Draw);
            if (!d.Powered)
            {
                if (!d.Trip)
                {
                    if (i == 1 && !d.Stopped && d.Elapsed > 0 && d.Elapsed < d.Duration)
                        debrisLoad = Math.Min(JamLoad, debrisLoad + 400 * b.Count);
                    d.Trip = true;
                    Rev++;
                }
                d.State = Fault.NoPower;
                return;
            }
            if (d.Stopped)
            {
                d.State = Fault.Stopped;
                return;
            }
            if (i == 1 && Jam)
            {
                d.State = Fault.Jam;
                return;
            }
            if (d.Trip)
            {
                d.State = Fault.Reset;
                return;
            }
            if (b.Count == 0)
            {
                d.State = i == 1 && Debris ? Fault.Warning : Fault.Idle;
                return;
            }
            if (i == 2 && Ice == 0)
            {
                d.State = Fault.EmptyIce;
                return;
            }
            if (i == 1 && d.Elapsed < d.Duration)
            {
                if (Steady && (Clock & 1) != 0)
                {
                    d.State = Debris ? Fault.Warning : Fault.Running;
                    return;
                }
                debrisLoad = Math.Min(JamLoad, debrisLoad + b.Count * (Steady ? 1 : 3));
                if (Jam)
                {
                    d.State = Fault.Jam;
                    Rev++;
                    return;
                }
            }
            d.State = i == 1 && Debris ? Fault.Warning : Fault.Running;
            if (d.Elapsed < d.Duration && ++d.Elapsed == d.Duration && i == 0)
                d.Completed++;
            if (d.Elapsed < d.Duration)
                return;
            if (i == 0)
            {
                // Split the two species once. A blocked destination keeps its own fish.
                for (int k = 0; k < b.Count;)
                {
                    var fish = b[k];
                    int target = fish.Kind == Kind.Cod && !fish.Cut && !Whole ? 6 : 7;
                    if (target == 6 && (Drives[1].Elapsed != 0 || bins[6].Count == 4))
                        target = 19;
                    if ((target != 19 && Drives[target - 5].Elapsed != 0) || !Fits(bins[target], fish))
                    {
                        k++;
                        continue;
                    }
                    bins[target].Add(fish);
                    b.RemoveAt(k);
                    Rev++;
                }
                if (b.Count > 0)
                {
                    d.State = Fault.Blocked;
                    return;
                }
            }
            else if (i == 1)
            {
                if (bins[7].Count > 0)
                {
                    d.State = Fault.Blocked;
                    return;
                }
                foreach (var f in b)
                    f.Cut = true;
                Move(b, bins[7], b.Count);
            }
            else
            {
                if (bins[9].Count > 0)
                {
                    d.State = Fault.Blocked;
                    return;
                }
                Freeze(b);
                Move(b, bins[9], b.Count);
                Ice--;
                Output = Pack.Iced;
            }
            if (i != 0)
                d.Completed++;
            d.Elapsed = 0;
            Rev++;
        }
    }
}
