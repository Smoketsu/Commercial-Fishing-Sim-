using System;
using System.IO;
using System.Linq;
using System.Numerics;
using Minnow;
using Minnow.Processing;
using static Minnow.Processing.Station;
using V = System.Numerics.Vector3;

partial class Test
{
    static void Assert(bool ok, string label = "failure")
    {
        if (!ok)
            throw new Exception(label);
    }
    readonly Watch w = new Watch();
    readonly Line l;
    long serial;
    Test(bool big = false, int seats = 2)
    {
        w.Reset();
        for (ulong i = 1; i <= (ulong)seats; i++)
            w.Join(i);
        l = new Line(w, big, 1, 7);
    }
    void Offer(int id, int count = 4, Kind kind = Kind.Mackerel, int age = 0, bool mixed = false)
    {
        Assert(l.Offer(1, 7, id, 1 + (id - 1) / 3, (id - 1) % 3 * 4, 1, Enumerable.Range(0, count)
            .Select(i => mixed && i % 2 == 0 ? Kind.Mackerel : kind).ToArray(), Enumerable.Repeat(l.Clock - age, count).ToArray()), "offer");
    }
    Result Intake(int id, int well, Line.Intake action, long op = 0, int guard = 0) =>
        l.Transfer(1, 7, op == 0 ? ++serial : op, id, l.Source(id), l.Rev, 1, well, action, true, guard);
    void Tip(int id, int well = 0)
    {
        Assert(Intake(id, well, Line.Intake.Reserve).Ok, "reserve");
        Assert(Intake(id, well, Line.Intake.Tip).Ok, "tip");
    }
    Result Act(Work job, Station s, int arg = 0, int seat = 0, bool ok = true)
    {
        V p = Fishery.Flat(Line.Point(l.Heron, s, l.Slots));
        if (s == Chest && !l.Heron)
            p.X = -.82f;
        if (s >= Tray0 && s <= Tray5)
            p = l.Position((int)s - 10);
        w.Crew[seat].Pos = p;
        var r = l.Do((ulong)seat + 1, 1, 7, ++serial, l.Rev, job, s, arg, w.Fishing.Hold.Revision);
        Assert(ok == r.Ok, $"{job} {s} {r.Reason} at {l.Clock}");
        return r;
    }
    void PackBox(bool drawn = false)
    {
        if (!drawn)
            Act(Work.Draw, l[A].Count > 0 ? A : B);
        if (!l.Lid)
            Act(Work.Lid, Chest);
        Act(Work.Deposit, Chest);
        Act(Work.Ice, Chest);
        Act(Work.Seal, Chest);
        Act(Work.Lift, Chest);
        Act(Work.Stow, Pad);
    }
    static void GroundTransfer()
    {
        var t = new Test();
        t.w.EnableGrounds(83);
        var pop = t.w.Grounds;
        var school = pop.Groups[1];
        school.Start(10, 10);
        long a = pop.NextRodOperation(), b = pop.NextRodOperation();
        Assert(pop.Reserve(a, 1, pop.Tick, 1, 1) == 1 && pop.Reserve(b, 1, pop.Tick, 2, 1) == 2);
        Assert(pop.Reserve(43, 1, pop.Tick, 1023, 12) == 1020);
        int captured = pop.Close(43, true);
        Assert(captured == 8 && pop.Close(43, true) == 0);
        for (int n = 0; n < captured / 4; n++) t.Offer(n + 1);
        var outlet = new V(-1.78f, 1.25f, -3.49f);
        Assert(Line.OverRim(false, outlet, V.UnitX * .299f));
        Assert(!Line.OverRim(false, outlet, V.UnitX * .30f));
        Assert(!Line.OverRim(false, outlet + V.UnitX, V.Zero));
        Assert(!Line.OverRim(false, outlet, V.UnitX * float.NaN));
        Assert(t.Intake(1, 0, Line.Intake.Reserve).Ok);
        Assert(!t.l.Transfer(1,7,202,1,1,t.l.Rev,1,0,Line.Intake.Tip,false).Ok);
        Assert(t.Intake(1, 0, Line.Intake.Tip, 203).Accepted == 4);
        Assert(t.Intake(1, 0, Line.Intake.Tip, 203).Accepted == 4);
        t.PackBox();
        t.l.Cut(1);
        Assert(t.l.Lost == 4 && t.l.Delivered == 4 && t.l.Stowed == 10000);
        Assert(pop.Close(a,true) == 1 && pop.Close(b,false) == 1 && pop.Captured == 9 && school.Available == 1);
        Console.WriteLine("PASS  real grounds ledger, 2 rod claims, 8 net, 4 stowed, 4 cut, speed boundary, one capture debit");
    }
    static void Net()
    {
        var x = new Test();
        var l = x.l;
        for (int i = 1; i <= 3; i++)
            x.Offer(i);
        Assert(!l.Offer(1, 7, 9, 1, 0, 1, new[] { Kind.Mackerel }, new[] { 0 }));
        x.Tip(1);
        x.Tip(2, 1);
        Assert(!x.Intake(3, 0, Line.Intake.Reserve, 301).Ok && !x.Intake(3, 0, Line.Intake.Reserve, 302).Ok && l.High && l.Aboard == 8 && l.Wet == 4 && l.Lost == 0);
        int before = l.Rev;
        x.Act(Work.Draw, A);
        Assert(!l.Do(2, 1, 7, 999, before, Work.Draw, A).Ok && !l.Do(2, 1, 6, 1000, l.Rev, Work.Draw, A).Ok);
        Assert(x.Intake(3, 0, Line.Intake.Reserve).Ok);
        var r = x.Intake(3, 0, Line.Intake.Tip, 304);
        Assert(r.Accepted == 4 && x.Intake(3, 0, Line.Intake.Tip, 304).Revision == r.Revision && l.Aboard == 12);
        x.PackBox(true);
        x.PackBox();
        x.PackBox();
        Assert(l.Delivered == 12 && l.Stowed == 30000 && l.Slots == 3 && l.Aboard == 0);
        Console.WriteLine("PASS  8 aboard / 4 held, blocked twice, replayed tip, three latches $300 / $0 banked");
        var y = new Test();
        y.Offer(1, 2);
        y.Offer(2);
        y.Offer(3);
        y.Tip(1);
        y.Tip(2);
        Assert(y.l.Left(2) == 2);
        y.Act(Work.Draw, A);
        y.l.Disconnect(1);
        y.l.Disconnect(1);
        y.Act(Work.Recover, Tray0, seat: 1);
        Assert(y.Intake(3, 1, Line.Intake.Reserve).Ok);
        y.l.Cut(1);
        y.l.Cut(1);
        Assert(y.l.Aboard == 4 && y.l.Lost == 6 && y.l.Space(1) == 4);
        var z = new Test();
        z.Offer(1);
        z.Offer(2, 3);
        z.Offer(3);
        z.Tip(1);
        z.Tip(2, 1);
        Assert(!z.Intake(3, 1, Line.Intake.Override, 800, 99).Ok);
        for (int i = 0; i < 2; i++)
            Assert(z.Intake(3, 1, Line.Intake.Override, 801, 100).Lost == 3);
        Assert(z.l.Lost == 3 && z.l.Aboard == 8);
        var a = new Test();
        a.Offer(1);
        a.Offer(2);
        Assert(a.Intake(1, 0, Line.Intake.Reserve).Ok && !a.Intake(2, 0, Line.Intake.Reserve).Ok);
        a.w.Fishing.Hold.Clock = 500;
        a.l.Step(0);
        Assert(a.l.Space(0) == 4);
        Assert(!a.l.Do(1, 1, 7, 55, a.l.Rev, Work.Draw, A).Ok);
        a.Tip(1);
        a.Act(Work.Draw, A);
        a.Act(Work.Brake, Brake, seat: 1);
        a.Act(Work.Park, A);
        Assert(!a.Intake(2, 0, Line.Intake.Reserve).Ok);
        a.l.Finish();
        a.l.Finish();
        Assert(a.l.Lost == 8 && !a.l.Do(1, 1, 7, 99, a.l.Rev, Work.Draw, A).Ok);
        Console.WriteLine("PASS  partial well, cancellation, disconnect twice, recover, cut, overflow, timeout, epoch, stop and reset");
    }
    static void Price()
    {
        var x = new Test();
        x.Offer(1);
        x.Tip(1);
        ref var f = ref x.w.Fishing;
        f.Hold.Clock = 11999;
        f.Hold.Land();
        f.Hold.Land();
        f.A = new Rod { Phase = RodPhase.Held, Owner = 2, Fish = 8 };
        x.Act(Work.Draw, A);
        x.Act(Work.Deposit, Chest, ok: false);
        x.Act(Work.Lid, Chest);
        Assert(x.Act(Work.Deposit, Chest).Accepted == 1 && x.l[Tray0].Count == 3 && f.Hold.CurrentCents == 7500);
        f.Hold.Clock++;
        Assert(f.Hold.CurrentCents == 7000);
        x.Act(Work.Park, A);
        x.Act(Work.Ice, Chest, ok: false);
        x.w.Crew[1].Pos = x.w.Crew[0].Pos;
        Assert(x.w.FishRequest(2, FishAction.Deposit, 0, 0, default), "rod landed");
        Assert(f.Hold.CurrentCents == 9500 && f.Pending == 0);
        x.Act(Work.Ice, Chest);
        f.Hold.Clock = 24000;
        Assert(f.Hold.CurrentCents == 9500);
        x.Act(Work.Seal, Chest);
        x.Act(Work.Lift, Chest);
        x.Act(Work.Stow, Pad);
        x.Act(Work.Recover, Tray0);
        x.Act(Work.Deposit, Chest);
        Assert(f.Hold.CurrentCents == 3750);
        foreach (int outcome in new[] { 0, 1, 2, 3 })
        {
            string dir = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
            string path = Path.Combine(dir, "trial");
            try
            {
                var p = new Payday(new Company(), b => PortCodec.Save(path, b), 12);
                var ids = new[] { Guid.NewGuid(), Guid.NewGuid() };
                p.Join(ids[0], "A", 1);
                p.Join(ids[1], "B", 2);
                Assert(p.Depart(1, p.Book.Revision));
                int gen = p.Book.Generation;
                var dock = new Frame(Harbor.Berth, Quaternion.Identity, V.Zero, V.Zero, V.Zero);
                p.Observe(new Frame(Harbor.Berth + V.UnitX * 14, Quaternion.Identity, V.Zero, V.Zero, V.Zero));
                if (outcome == 0)
                {
                    Assert(p.SetLines(1, gen, p.Book.Lines, dock, true));
                    Assert(p.Bell(1, gen, p.Book.Lines, dock, f));
                }
                else if (outcome == 1)
                {
                    while (p.Left > 1)
                        p.Tick(f);
                    Assert(p.Tick(f));
                }
                else
                    Assert(p.Tick(f, outcome == 2 ? Loss.Flood : Loss.Wipe));
                Assert(!p.Bell(1, gen, p.Book.Lines, dock, f) && !p.Tick(f));
                var reload = PortCodec.Load(path);
                Assert(reload.Last.Gross == (outcome == 0 ? 133 : outcome == 1 ? 48 : 0));
                Assert(reload.Banked == (outcome == 0 ? 133 : 0));
                int rev = p.Book.Revision;
                Assert(p.Pay(1, rev, new[] { 5, 0 }) && !p.Pay(1, rev, new[] { 5, 0 }) && PortCodec.Load(path).Members[0].Wallet == 5);
            }
            finally { if (Directory.Exists(dir)) Directory.Delete(dir, true); }
        }
        Console.WriteLine("PASS  rod vs tray, tick zero, both grades, iced partial, bell/tow/flood/wipe, CFY4 reload and payroll once");
    }
    void Advance(int n)
    {
        while (n-- > 0)
            l.Step(0);
    }
    void Feed(int i)
    {
        Offer(i, 4, Kind.Cod);
        Tip(i);
        Act(Work.Draw, A);
        Act(Work.Feed, Sorter);
    }
    static void Machines()
    {
        foreach (bool hot in new[] { false, true })
        {
            var v = new Test(true);
            if (hot)
            {
                v.Feed(1);
                v.Advance(200);
            }
            int first = v.l.Drives[0].Completed;
            for (int k = 0; k < 4; k++)
            {
                if (v.l[Sorter].Count == 0)
                    v.Feed(k + 1 + first);
                v.Advance(200);
                if (v.l[Output].Count > 0)
                {
                    v.Act(Work.Seal, Output);
                    v.Act(Work.Lift, Output);
                    v.Act(Work.Stow, Pad);
                }
            }
            int sorted = v.l.Drives[0].Completed - first, cut = v.l.Drives[1].Completed;
            Console.WriteLine($"16s {(hot ? "primed" : "cold")}: sorted {sorted}, cut {cut}, iced {v.l.Drives[2].Completed}, latched {v.l.Boxes}");
            Assert(cut == (hot ? 2 : 1) && sorted == (hot ? 3 : 4));
        }
        var x = new Test(true);
        x.Feed(1);
        x.Advance(310);
        var d = x.l.Drives[1];
        x.Act(Work.Pump, Pump);
        x.Advance(12000);
        Assert(d.Elapsed == 110 && d.Trip && x.l[Cutter][0].Air == 0);
        x.Act(Work.Pump, Pump);
        x.Advance(5);
        Assert(d.Elapsed == 110);
        x.Act(Work.Run, Cutter);
        x.Advance(590);
        x.Act(Work.Seal, Output);
        x.Act(Work.Lift, Output);
        x.Act(Work.Stow, Pad);
        Assert(x.l.Stowed == 16000);
        x.Feed(2);
        x.Advance(600);
        x.Feed(3);
        x.Advance(301);
        Assert(x.l.Jam);
        x.Act(Work.Clear, Cutter, ok: false);
        x.Act(Work.Stop, Cutter);
        x.Act(Work.Clear, Cutter);
        x.Act(Work.Run, Cutter);
        // A trip under load changes the point of seizure. Only finish retained travel.
        int remaining = d.Duration - d.Elapsed;
        Assert(remaining > 0 && remaining < d.Duration);
        x.Advance(remaining - 1);
        Assert(d.Completed == 2);
        x.Advance(1);
        Assert(d.Completed == 3);
        var m = new Test(true);
        m.Offer(1, 4, Kind.Cod, 0, true);
        m.Tip(1);
        m.Act(Work.Draw, A);
        m.Act(Work.Lay, Table);
        m.Act(Work.Sweep, Table, 0, ok: false);
        m.Act(Work.Sort, Table, 1, ok: false);
        for (int k = 0; k < 4; k++)
            m.Act(Work.Sort, Table, k % 2);
        m.Act(Work.Stroke, Cod);
        m.Act(Work.Stroke, Cod, ok: false);
        m.Act(Work.Collect, Cod);
        m.PackBox(true);
        Assert(m.l.Stowed == 9000);
        Console.WriteLine("PASS  valid species, single premium, jam lockout, retained power progress and age");
    }
    static readonly string Results = Path.Combine(AppContext.BaseDirectory, "Evidence");
    static void Main()
    {
        System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        GroundTransfer();
        Net();
        Price();
        Machines();
        Refinement();
        WalkingCrew();
        Routes();
        More();
    }
    static partial void More();
}
