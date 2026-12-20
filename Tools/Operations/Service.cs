// Adapted from processing 8284f25, Tools/Processing/{Program,Comparison}.
using V=System.Numerics.Vector3;
using System;
using System.Linq;
using System.IO;
using Minnow;
using Minnow.Processing;
using static Minnow.Processing.Station;

class Test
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
        l = new Line(w, big, 1, 7){Power=new Board()};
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
    public static void Measure(string Results)
    {
        Directory.CreateDirectory(Results);
        using var csv = new StreamWriter(Path.Combine(Results, "processing.csv"));
        csv.WriteLine("load,crew,mode,first_s,last_s,cents,grade_pct,lost,backlog_s,stopped_s,decisions,hands_by_seat_s,idle_by_seat_s,boxes,goal_90s");
        foreach (string load in new[] { "pair", "burst", "mixed", "aging", "jam", "pump", "sustained" })
            foreach (int crew in new[] { 2, 3, 4, 5, 6 })
                foreach (string mode in new[] { "manual", "powered", "mixed" })
                    new Test(true, crew).Trial(load, crew, mode, csv);
        Console.WriteLine("PASS  105 matched crew/load/mode runs, all cargo reconciled");
        foreach (int qty in Enumerable.Range(1,12))
            foreach (int crew in Enumerable.Range(2,5))
                foreach (string mode in new[]{"manual","powered","mixed"})
                    new Test(true,crew).Trial("cod"+qty,crew,mode,csv,qty);

    }
    void Trial(string load, int crew, string mode, StreamWriter csv,int qty=0)
    {

        int batches = load switch
        {
            "pair" => 1,
            "burst" => 3,
            "sustained" => 9,
            "jam" => 5,
            _ => 4
        };
        int size = load == "pair" ? 2 : 4;
        var busy = new int[crew];
        var hands = new int[crew];
        var decisionLock = new int[20];
        var roles = new int[crew];
        var rescue = new int[crew];
        int tick = 0, first = -1, waiting = 0, off = 0, choices = 0, grade = 0, rotate = 0, issued = 0;
        bool pump = load == "pump", manual = mode == "manual";
        w.Fishing.Hold.Clock = 12000;
        // Work commits at the end of a reserved service interval. A prior choice may
        // leave its station idle, but no one can start two services simultaneously.
        var work = new Work[crew];
        var dest = new Station[crew];
        var detail = new int[crew];
        if(qty>0)batches=(qty+3)/4;
        int goal = qty>0?qty:size*batches;
        for (; tick < 18000 && l.Delivered < goal; tick++)
        {
            if (tick % ((load == "burst") ? 25 : 175) == 0 && issued < batches)
                Offer(++issued, qty>0?Math.Min(4,qty-(issued-1)*4):size, load == "burst" || load == "pair" ? Kind.Mackerel : Kind.Cod, load == "aging" ? 11200 : 0, load == "mixed");
            if (pump && (tick == 530 || tick == 980))
            {
                // External engineering request, independent of available line labor.
                l.SetDemand(tick == 530);
            }
            bool back = false;
            for (int k = 1; k <= issued; k++)
                if (l.Left(k) > 0)
                {
                    if (l.Space(0) == 4)
                        Tip(k);
                    else if (l.Space(1) == 4)
                        Tip(k, 1);
                    else
                        back = true;
                }
            l.Step(.08f * MathF.Sin(tick * .025f));
            if (back || l.Drives.Any(d => d.State == Fault.Blocked))
                waiting++;
            if (!manual && l.Drives.Any(d => d.State == Fault.NoPower || d.State == Fault.Reset || d.State == Fault.Jam || d.State == Fault.Stopped))
                off++;
            for (int a = 0; a < crew; a++)
            {
                if (busy[a] <= 0)
                    continue;
                hands[a]++;
                if (--busy[a] > 0)
                    continue;
                var s = dest[a];
                var job = work[a];
                int arg = detail[a];
                if (job == Work.Stow)
                {
                    var b = l[Line.Tray(l.Held((ulong)a + 1))];
                    foreach (var fish in b)
                        grade += fish.Frozen * 100 / (fish.Kind == Kind.Mackerel ? 2500 : fish.Cut ? 5000 : 4000);
                    if (first < 0)
                        first = tick;
                }
                if (job != Work.Swim)
                    Act(job, s, arg, a);
                decisionLock[(int)s] = 0;
                if (job == Work.Draw || job == Work.Lay || job == Work.Feed || job == Work.Stroke || job == Work.Sort ||
                    job == Work.Ice || job == Work.Refill || job == Work.Stop || job == Work.Run || job == Work.Swim)
                    choices++;
            }
            if (l.Delivered == goal)
                break;
            for (int i = 0; i < crew; i++)
            {
                int a = (i + rotate) % crew;
                if (busy[a] > 0)
                    continue;
                int t = l.Held((ulong)a + 1);
                bool Start(Work j, Station s, int ticks, int arg = 0)
                {
                    if (decisionLock[(int)s] != 0)
                        return false;
                    busy[a] = ticks + (MathF.Sin(tick * .025f) > .75f ? 7 : 0);
                    decisionLock[(int)s] = 1;
                    work[a] = j;
                    dest[a] = s;
                    detail[a] = arg;
                    return true;
                }
                if (pump && tick >= 530 && tick < 980 && rescue[a] == 0 && rescue.Sum() < 2)
                {
                    if (Start(Work.Swim, (Station)(10 + a), 300))
                        rescue[a] = 1;
                    continue;
                }
                if (t >= 0)
                {
                    if (l.Sealed(t))
                    {
                        Start(Work.Stow, Pad, 85);
                        continue;
                    }
                    var b = l[Line.Tray(t)];
                    if (roles[a] == 2)
                    {
                        if (l[Sorter].Count == 0)
                            Start(Work.Feed, Sorter, 44);
                        continue;
                    }
                    if (roles[a] == 3)
                    {
                        if (l[Table].Count == 0)
                            Start(Work.Lay, Table, 58);
                        continue;
                    }
                    if (l.Stage == Pack.Filling && l[Chest].Count == 0 && l.Lid)
                        Start(Work.Deposit, Chest, 66);
                    else if (!l.Lid)
                        Start(Work.Lid, Chest, 22);
                    continue;
                }
                if (l[Output].Count > 0 && Start(l.Output == Pack.Iced ? Work.Seal : Work.Lift, Output, 32))
                    continue;
                if (l[Chest].Count > 0 && Start(l.Stage == Pack.Filling ? Work.Ice : l.Stage == Pack.Iced ? Work.Seal : Work.Lift, Chest,
                    l.Stage == Pack.Filling ? 100 : 32))
                    continue;
                if (l.Jam && !l.Drives[1].Stopped && Start(Work.Stop, Cutter, 26))
                    continue;
                if (l.Jam && l.Drives[1].Stopped && Start(Work.Clear, Cutter, 110))
                    continue;
                if (!manual && !l.Jam && l.Drives[1].Powered && (l.Drives[1].Trip || l.Drives[1].Stopped) && Start(Work.Run, Cutter, 35))
                    continue;
                if (!manual && l.Ice == 0 && Start(Work.Refill, Icer, 82))
                    continue;
                bool diverted = mode == "mixed" && (load == "pair" || load == "aging" || l.Jam || l.Pump || l[Sorter].Count > 0 || l[Station.Buffer].Count > 0);
                if (l[Cod].Count > 0)
                {
                    int uncut = Enumerable.Range(0, l[Cod].Count).FirstOrDefault(k => !l[Cod][k].Cut);
                    if (!l[Cod][uncut].Cut && !(mode == "mixed" && load == "aging"))
                    {
                        if (Start(Work.Stroke, Cod, 118, uncut))
                            continue;
                    }
                    else if ((l[Cod].Count == 4 || !l[Table].Any(f => f.Kind == Kind.Cod)) && Start(Work.Collect, Cod, 35))
                    {
                        roles[a] = 4;
                        continue;
                    }
                }
                if (l[Silver].Count > 0 && (l[Silver].Count == 4 || !l[Table].Any(f => f.Kind == Kind.Mackerel)) && Start(Work.Collect, Silver, 35))
                {
                    roles[a] = 4;
                    continue;
                }
                if (l[Table].Count > 0)
                {
                    var b = l[Table];
                    var side = b[0].Kind == Kind.Cod ? Cod : Silver;
                    if (l[side].Count < 4 && decisionLock[(int)side] == 0 && Start(b.All(f => f.Kind == b[0].Kind) ? Work.Sweep : Work.Sort, Table, 38, (int)b[0].Kind))
                        continue;
                }
                if (!l.Lid && (manual || diverted) && Start(Work.Lid, Chest, 22))
                    continue;
                if (l[A].Count + l[B].Count == 0)
                    continue;
                Station well = l[A].Count > 0 && (l[B].Count == 0 || l[A][0].Air <= l[B][0].Air) ? A : B;
                if (decisionLock[(int)well] != 0)
                    well = well == A ? B : A;
                if (l[well].Count == 0)
                    continue;
                bool hand = manual || diverted;
                int role = !hand ? 2 : l[well].All(f => f.Kind == Kind.Mackerel) || mode == "mixed" && load == "aging" ? 4 : 3;
                // Reserve a worker at the exit. Never fill every pair of hands with waiting inputs.
                int carriers = Enumerable.Range(0, crew).Count(k => l.Held((ulong)k + 1) >= 0 || busy[k] > 0 && work[k] == Work.Draw);
                if (carriers >= crew - 1 || role == 3 && l[Table].Count > 0 || role == 2 && l[Sorter].Count > 0)
                    continue;
                if (Start(Work.Draw, well, 37))
                    roles[a] = role;
            }
            if (tick % 50 == 0)
                rotate = (rotate + 1) % crew;
            Assert(l.Total == l.Aboard + l.Wet + l.Lost + l.Delivered, "conservation");
        }
        Assert(l.Delivered == goal, $"stalled {load} {crew} {mode} {l.Delivered} {string.Join(",", roles)} {string.Join(",", Enumerable.Range(0, 16).Select(k => l[(Station)k].Count))}");
        string Times(int[] times) => string.Join("|", times.Select(t => (t * .02).ToString("F2")));
        csv.WriteLine($"{load},{crew},{mode},{first * .02:F2},{tick * .02:F2},{l.Stowed},{grade / (double)goal:F2},{l.Lost},{waiting * .02:F2},{off * .02:F2},{choices},{Times(hands)},{Times(hands.Select(n => tick - n).ToArray())},{l.Boxes},{tick <= 4500}");
    }

}
