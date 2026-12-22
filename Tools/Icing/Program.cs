using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using Minnow.Icing;

// Portable checks for the 2.2 icing trial. No Unity, no sockets.
//   dotnet run -c Release --project Tools/Icing                 all checks
//   dotnet run -c Release --project Tools/Icing -- Docs/Icing   also writes the matched-run CSVs there
static class Program
{
    static int passed;
    static void Check(bool ok, string why)
    {
        if (!ok) throw new Exception("FAIL " + why);
        passed++;
    }
    static void Near(double a, double b, double within, string why) => Check(Math.Abs(a - b) <= within, $"{why}: {a:0.####} should be {b:0.####}");
    const double Deg = 180 / Math.PI;

    // ---- WS-01 fixture -------------------------------------------------------------------------------
    static void Fixture()
    {
        using var json = JsonDocument.Parse(File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "White-Shelf-Drill.json")));
        var root = json.RootElement;
        Check(IceTrace.Header == string.Join(",", root.GetProperty("traceColumns").EnumerateArray().Select(c => c.GetString())), "trace columns match WS-01");
        foreach (var z in root.GetProperty("zones").EnumerateArray())
        {
            var t = new IceTrial(1, Start.WhiteShelf, Sky.Paused, true);
            var m = new Mass();
            t.Ice.Visit((id, kg, s, f, u) => { if (id.StartsWith(z.GetProperty("id").GetString())) m.Add(kg, s, f, u); });
            Near(m.Kg, z.GetProperty("kg").GetDouble(), 0, "zone weight");
            Near(m.S / m.Kg, z.GetProperty("S").GetDouble(), 1e-9, "zone S");
            Near(m.F / m.Kg, z.GetProperty("F").GetDouble(), 1e-9, "zone F");
            Near(m.U / m.Kg, z.GetProperty("U").GetDouble(), 1e-9, "zone U");
        }
        int step = root.GetProperty("stepKg").GetInt32() * 1000; // g moved by one diagnostic step
        foreach (var row in root.GetProperty("massChecks").EnumerateArray())
        {
            // The table freezes ice where it drops, so this reads the books before anything slides.
            var ice = new IceTrial(1, Start.WhiteShelf, Sky.Paused, true).Ice;
            foreach (var a in row.GetProperty("actions").EnumerateArray())
            {
                string verb = a.GetString().Split(' ')[0], zone = a.GetString().Split(' ')[1];
                var mine = Enumerable.Range(0, IceField.Count).Where(i => IceField.Patches[i].Zone == zone).ToArray();
                if (verb == "chip")
                {
                    foreach (int i in mine) { Check(ice.Strike(i, step / mine.Length) == Hit.Broke, "chip"); ice.Fall[i] = 1; }
                    ice.Step(0, 0);
                }
                else for (int k = 0; k < IceField.Slots; k++)
                    if (ice.Loose[k].Grams > 0)
                    {
                        // Discharge through the real rule: a pusher taking it over the edge.
                        ref Chunk c = ref ice.Loose[k];
                        c.Glide = 0; c.S = Math.Sign(c.S + 1e-9) * 4.75;
                        ice.Push(c.S - Math.Sign(c.S) * .1, c.F, Math.Sign(c.S), 0, 1);
                    }
            }
            var m = ice.Weigh();
            string name = string.Join(" + ", row.GetProperty("actions").EnumerateArray().Select(x => x.GetString()));
            Near(m.Kg, row.GetProperty("kg").GetDouble(), 1e-6, name + " kg");
            Near(m.S, row.GetProperty("sumKgS").GetDouble(), 1e-6, name + " side moment");
            Near(m.U, row.GetProperty("sumKgU").GetDouble(), 1e-6, name + " height moment");
            Check(ice.Imbalance == 0, "books");
        }
        Console.WriteLine("PASS  WS-01 zones, six weight checks and shared columns");
    }

    // ---- hull ----------------------------------------------------------------------------------------
    // kg at one point on an otherwise clean hull in still water.
    static IceHull Still(double kg, double s, double f, double u, int split = 2, double kick = 0)
    {
        var h = new IceHull { Swell = 0, Split = split, RollRate = kick };
        var m = new Mass(); m.Add(kg, s, f, u);
        h.Load(m);
        return h;
    }
    static IceHull Settle(IceHull h) { for (int i = 0; i < 200 * 50; i++) h.Step(); return h; }
    // Seconds between two starboard peaks after one shove, and the size of the third peak in deg.
    static (double period, double third) Decay(IceHull h)
    {
        var peaks = new List<(double t, double deg)>(); double last = 0;
        for (int i = 0; i < 6000 && peaks.Count < 3; i++)
        {
            h.Step();
            if (last > 0 && h.RollRate <= 0) peaks.Add((h.Time, h.Roll * Deg));
            last = h.RollRate;
        }
        return ((peaks[2].t - peaks[0].t) / 2, peaks[2].deg);
    }
    static void Hull()
    {
        var clean = Settle(Still(0, 0, 0, 0));
        Near(clean.Roll * Deg, 0, 1e-6, "clean boat sits upright");
        Near(clean.Pitch * Deg, 0, .01, "clean boat sits level");
        Near(clean.DeckHeight, 1.4, .01, "clean freeboard");
        double star = Settle(Still(1300, 2, 11, 1.65)).Roll * Deg, port = Settle(Still(1300, -2, 11, 1.65)).Roll * Deg;
        Check(star > 1, "starboard ice leans her to starboard"); Near(star, -port, 1e-6, "mirrored ice mirrors the list");
        double high = Settle(Still(2600, 0, 5.8, 2.8)).Roll * Deg;
        Near(high, 0, 1e-6, "centred high ice leaves the needle centred");
        const double shove = .06; // rad/s, equal opening roll rate
        var c0 = Decay(Still(0, 0, 0, 0, 2, shove)); var low = Decay(Still(2600, 0, 5.8, 0, 2, shove)); var top = Decay(Still(2600, 0, 5.8, 2.8, 2, shove));
        Check(top.period > low.period * 1.02, "the same ice higher up makes her slower to come upright");
        double aft = Settle(Still(1300, 0, 3, 1)).Pitch * Deg, fore = Settle(Still(1300, 0, 27, 1)).Pitch * Deg;
        Check(aft > .05 && fore < -.05, "ice aft lifts the bow and ice forward sinks it");
        Check(Settle(Still(5000, 0, 15, 0)).DeckHeight < clean.DeckHeight - .08, "extra weight costs freeboard");
        double half = 0; // deg, worst gap between the normal and half physics step over a minute of storm
        var a = Still(1300, 2, 11, 1.65); var b = Still(1300, 2, 11, 1.65, 4); a.Swell = b.Swell = 1;
        for (int i = 0; i < 3000; i++) { a.Step(); b.Step(); half = Math.Max(half, Math.Abs(a.Roll - b.Roll) * Deg); }
        Check(half < .25, $"halving the step moves roll by {half:0.000} deg");
        Console.WriteLine($"PASS  hull: 1,300 kg WS-01 list {star:0.00} deg; roll period clean {c0.period:0.00} s, 2,600 kg on deck {low.period:0.00} s, on the stack {top.period:0.00} s");
        Console.WriteLine($"      trim aft {aft:0.00} / forward {fore:0.00} deg; halving the physics step moves roll at most {half:0.000} deg in 60 s of storm");
    }

    // ---- weather -------------------------------------------------------------------------------------
    static int[] Frozen(Sky sky, double heading, double speed, int ticks = 3000)
    {
        var ice = new IceField(); var w = IceWeather.Get(sky);
        for (int i = 0; i < ticks; i++) ice.Grow(w, heading, speed, 0);
        Check(ice.Imbalance == 0, "books");
        return new[] { ice.FixedGrams("SR"), ice.FixedGrams("PR"), ice.FixedGrams(), ice.FixedGrams("BR") };
    }
    static void Weather()
    {
        var out_ = Frozen(Sky.Storm, 0, 3); var back = Frozen(Sky.Storm, 140, 3); // wind 70 deg to starboard, then 70 to port
        Check(out_[0] > 10 * Math.Max(1, out_[1]), "starboard wash ices the starboard rail"); Near(out_[0], back[1], 40, "opposite heading ices the other rail the same");
        Check(Frozen(Sky.DryCold, 0, 3)[2] == 0, "cold without spray makes no ice");
        Check(Frozen(Sky.Mild, 0, 3)[2] == 0, "spray above freezing makes no ice");
        Check(Frozen(Sky.Storm, 0, 1)[2] < out_[2], "slowing down takes on less");
        Check(Frozen(Sky.Storm, 250, 5)[2] == 0, "running before it throws no spray aboard");
        var shut = IceWeather.Get(Sky.Storm);
        Check(IceField.Patches.All(p => shut.Deposit(p, 0, 3) <= IceWeather.Flux * p.Area * shut.Rate * 1000), "never more ice than water arriving");
        double full = 0, traced = 0; // g on the brake without and with rank 4 heat trace
        for (int rank = 0; rank <= 4; rank++)
        {
            var ice = new IceField();
            for (int i = 0; i < 3000; i++) ice.Grow(shut, 0, 3, rank * .1);
            if (rank == 0) full = ice.FixedGrams("BR"); else traced = ice.FixedGrams("BR");
            Near(ice.FixedGrams("BR"), full * (1 - rank * .1), 2, "heat trace rank " + rank); Near(ice.FixedGrams("SR"), out_[0], 0, "heat trace leaves the rail alone");
        }
        var again = new IceField(); int sr = IceField.Index("SR1"); again.Place(sr, 5000);
        Check(again.Strike(sr) == Hit.Broke && again.Strike(sr) == Hit.Bare, "clean metal rings");
        for (int i = 0; i < 3000; i++) again.Grow(shut, 0, 3, 0);
        Check(again.Attached[sr] > 1000, "cleared wet metal ices over again");
        Console.WriteLine($"PASS  weather: one minute puts {out_[2] / 1000.0:0} kg aboard, {out_[0] / 1000.0:0} kg of it on the starboard rail; none in dry cold, mild air or running before the sea");
    }

    // ---- crane and power -----------------------------------------------------------------------------
    static (double lag, double slack) Stop(double iceKg, bool urgent = false, bool blackout = false)
    {
        var h = new IceHauler(); int n = 0;
        for (; n < 100; n++) h.Step(.02, true, true, iceKg);
        double at = h.Slack;
        if (urgent) h.Emergency();
        while (!h.Held && n++ < 1000) h.Step(.02, blackout, !blackout, iceKg);
        return (h.Lag, h.Slack - at);
    }
    static void Gear()
    {
        var clean = Stop(0); var iced = Stop(100); var buried = Stop(5000);
        Near(clean.lag, .3, .021, "clean brake"); Near(iced.lag, 1.3, .021, "100 kg on the brake"); Near(buried.lag, 1.8, .021, "brake delay is bounded");
        Near(iced.slack - clean.slack, .6, .03, "extra line paid out at the same drum speed");
        Near(Stop(5000, true).lag, .12, .021, "ice never slows the emergency stop");
        Near(Stop(100, false, true).lag, 1.3, .021, "losing power coasts to the ordinary brake");
        var h = new IceHauler();
        for (int i = 0; i < 1000; i++) h.Step(.02, false, false, 5000);
        Check(h.Held && h.Across == 0, "a latched brake holds through ice and a blackout");
        for (int i = 0; i < 300; i++) h.Step(.02, true, true, 0);
        Check(!h.Secure(), "cannot secure with the drum turning");
        h.Emergency(); for (int i = 0; i < 10; i++) h.Step(.02, true, true, 0);
        Check(h.Held && h.Tripped, "stop beats the lever"); h.Step(.02, true, true, 0); Check(!h.Turning, "stop needs a reset");
        Check(h.Reset() && !h.Reset(), "local reset");
        while (!h.Calm) h.Step(.02, false, true, 0);
        Check(h.Secure() && !h.Cut() && h.Safe, "secured");
        var s = new IceHauler(); for (int i = 0; i < 60; i++) s.Step(.02, true, true, 0); while (!s.Held) s.Step(.02, false, true, 0);
        Check(!s.Safe, "a stopped drum can still leave the pot swinging");

        var b = new IceBoard(); b.Resolve(); Check(b.Used == 10, "all ten units in use");
        b.Wanted |= Load.Bilge; b.Resolve(); Check(b.Used == 10 && (b.Granted & Load.Bilge) == 0, "the bilge pump waits");
        b.Wanted &= ~Load.Cutter; b.Resolve(); Check((b.Granted & Load.Bilge) != 0 && (b.Granted & Load.Tank) != 0 && (b.Granted & Load.Heat) != 0, "pausing the cutter frees the pump and keeps tank and heat");
        b.Route = Heat.Brake; int used = b.Used; b.Resolve(); Check(b.Used == used && b.BrakeHeat, "rerouting heat makes no spare units");
        var rng = new Random(4);
        for (int i = 0; i < 5000; i++) { b.Wanted = (Load)rng.Next(128); b.Resolve(); Check(b.Used <= 10 && (b.Granted & ~b.Wanted) == 0, "budget"); }

        var t = new IceTrial(1, Start.WhiteShelf, Sky.Paused, true); t.Board.Route = Heat.Brake;
        for (int i = 0; i < 250 * 50; i++) t.Step();
        Check(t.Ice.Attached[IceField.Brake] == 0 && t.Ice.Melted == 100000 && t.Ice.Drained + t.Ice.Water == 100000 && t.Ice.Imbalance == 0, "heat clears the brake and every gram drains once");
        Check(t.Ice.FixedGrams("SR") == 600000, "heat does not warm the deck");
        var hang = new IceTrial(1, Start.Clean, Sky.Paused); hang.Hull.Swell = 0; hang.Ice.Place(IceField.Pot, 50000);
        hang.Step(); double held = hang.Hull.MassKg; hang.Join(1); hang.Crew[0].At = Post.Brake;
        for (int i = 0; i < 1000; i++) hang.Step();
        double list = hang.Hull.Needle;
        Check(hang.Do(1, 1, 1, Order.Cut) == Reply.Done, "cut"); for (int i = 0; i < 3000; i++) hang.Step();
        Near(hang.Hull.MassKg, held - 450, 1e-6, "cutting the pot removes it and its ice once"); Check(hang.Ice.Imbalance == 0 && list > 2 && hang.Hull.Needle < 0, "hanging pot leans her until it goes");
        Console.WriteLine($"PASS  crane: brake takes {clean.lag:0.00} s clean, {iced.lag:0.00} s with 100 kg on it, {buried.lag:0.00} s at worst; emergency stop {Stop(5000, true).lag:0.00} s always; 10-unit budget never exceeded");
    }

    // ---- authority and network -----------------------------------------------------------------------
    static void Authority()
    {
        var t = new IceTrial(7, Start.WhiteShelf, Sky.Paused, true);
        for (ulong id = 1; id <= 6; id++) Check(t.Join(id), "six seats");
        Check(!t.Join(7) && !t.Join(3), "no seventh and no double seat");
        int sr = IceField.Index("SR3");
        void Put(int i, Tool k) { t.Crew[i].S = 3.6; t.Crew[i].F = 13.2 + i * .6; t.Crew[i].Yaw = i == 0 ? 2.1 : 2.6; int n = Array.FindIndex(t.Tools, x => x.Owner < 0 && x.Kind == k); t.Tools[n].Owner = i; t.Crew[i].Tool = n; }
        Put(0, Tool.Mallet); Put(1, Tool.Mallet); Put(2, Tool.Pusher);
        for (int i = 0; i < 30; i++) t.Step();
        int before = t.Ice.Attached[sr], rev = t.Ice.Revision[sr];
        Check(t.Do(1, 6, 1, Order.Strike, sr, rev) == Reply.Refused, "strike from an old run");
        Check(t.Do(1, 7, 1, Order.Strike, sr, rev) == Reply.Broke, "strike");
        Check(t.Do(2, 7, 1, Order.Strike, sr, rev) == Reply.Gone, "two players, one piece: the second strike finds it gone");
        Check(t.Do(1, 7, 1, Order.Strike, sr, rev + 1) == Reply.Refused, "replayed strike");
        Check(t.Do(1, 7, 2, Order.Strike, sr, rev + 1) == Reply.TooSoon, "swing rate");
        Check(t.Do(3, 7, 1, Order.Strike, sr, rev + 1) == Reply.WrongTool, "a pusher is not a mallet");
        Check(t.Do(4, 7, 1, Order.Strike, sr, rev + 1) == Reply.WrongTool, "empty hands");
        for (int i = 0; i < 30; i++) t.Step();
        Check(t.Do(1, 7, 3, Order.Strike, IceField.Index("PR1"), 0) == Reply.TooFar, "reach");
        Check(t.Do(1, 7, 4, Order.Strike, 99) == Reply.Refused && t.Do(9, 7, 1, Order.Drop) == Reply.Refused, "bad patch, stranger");
        Check(before - t.Ice.Attached[sr] == IceField.Bite, "exactly one bite came off");
        Check(t.Do(1, 7, 5, Order.Circuit, (int)Load.Cutter) == Reply.NotHere && t.Do(1, 7, 6, Order.Stop) == Reply.NotHere, "controls need their station");
        var pot = t.Pot.State; Check(t.Do(1, 7, 7, Order.Call, (int)Call.HoldCrane) == Reply.Done && t.Pot.State == pot, "a call moves nothing");
        Check(!t.Drive(1, 7, 1, double.NaN, 0, 0, false) && !t.Drive(1, 7, 1, 2, 0, 0, false) && !t.Drive(1, 6, 1, 0, 0, 0, false), "bad input");
        Check(t.Drive(3, 7, 5, 0, 0, 0, true) && !t.Drive(3, 7, 5, 0, 0, 0, false) && !t.Drive(3, 7, 4, 0, 0, 0, false), "late input");
        t.Step(); Check(t.Crew[2].Act, "blade down"); for (int i = 0; i <= IceTrial.Timeout; i++) t.Step(); Check(!t.Crew[2].Act, "lost link lifts the blade");
        int tool = t.Crew[0].Tool; t.Leave(1); Check(t.Tools[tool].Owner == -1 && t.Find(1) < 0, "a dropped player leaves the tool on deck");
        Check(t.Do(1, 7, 8, Order.Strike, sr, rev + 1) == Reply.Refused, "no ghost strikes"); Check(t.Join(1) && t.Crew[0].Tool == -1, "rejoin");

        var a = new IceFrame(); a.Capture(t); var raw = a.Encode(); var g = new IceFrame();
        Check(raw.Length <= IceFrame.Limit && IceFrame.Read(ref g, raw) && !IceFrame.Read(ref g, raw), "picture, once"); Same(t, g);
        for (int n = 0; n < raw.Length; n++) { var x = new IceFrame(); Check(!IceFrame.Read(ref x, raw[..n]) && x.Tick == 0, "short picture"); }
        Check(!IceFrame.Read(ref g, raw.Concat(new byte[] { 1 }).ToArray()), "long picture");
        var next = new IceTrial(8); next.Step(); a.Capture(next); Check(IceFrame.Read(ref g, a.Encode()) && !IceFrame.Read(ref g, raw), "an old run cannot come back");
        Console.WriteLine("PASS  authority: reach, tool, rate, replay, contested piece, stale run, disconnect, rejoin and damaged pictures");
    }
    static void Same(IceTrial t, IceFrame g)
    {
        Check(t.Ice.Attached.SequenceEqual(g.Attached) && t.Ice.Cracked.SequenceEqual(g.Cracked) && t.Ice.RemovedGrams() == g.Removed && t.Ice.LooseGrams() == g.LooseGrams, "guest and host agree to the gram");
        for (int i = 0; i < 6; i++) Check(t.Crew[i].Id == g.Crew[i].Id && (t.Crew[i].Id == 0 || t.Crew[i].Tool == g.Crew[i].Tool) && Math.Abs(t.Crew[i].S - g.Crew[i].S) < .001, "guest crew");
    }

    // ---- scripted crews ------------------------------------------------------------------------------
    sealed class Outcome { public double MeanLate, PeakStar, PeakPort, Rail = 99, Removed, Aboard, Side, High, Even = -1; public int Tick, Strikes; public string Csv; public bool Lost; }
    // Runs a crew. delay is ticks of one-way lag each way, loss the share of held inputs and pictures dropped.
    static Outcome Run(string name, IceBot[] bots, int seconds, Start start, Sky sky = Sky.Storm, bool landed = true, int delay = 0, double loss = 0, Action<IceTrial> each = null)
    {
        var t = new IceTrial(1, start, sky, landed) { Log = new IceTrace(name) };
        foreach (var b in bots) t.Join(b.Id);
        t.Log.Row(t, "Start", "ALL", "");
        foreach (string z in IceField.Zones) t.Log.Row(t, "", z, "");
        var o = new Outcome(); var rng = new Random(12);
        var shown = bots.Select(_ => new IceFrame()).ToArray(); // the picture each player has
        var number = new int[bots.Length];                      // each player's order count
        var down = new Queue<(int at, int to, byte[] raw)>(); var up = new Queue<(int at, Action go)>();
        var cap = new IceFrame(); double sum = 0; int late = 0;
        for (int k = 1; k <= seconds * 50; k++)
        {
            for (int i = 0; i < bots.Length; i++)
            {
                var b = bots[i]; int seat = i, tick = k; b.Think(shown[i]);
                double s = b.WalkS, f = b.WalkF, y = b.Yaw; bool act = b.Act;
                if (rng.NextDouble() >= loss) up.Enqueue((k + delay, () => t.Drive(b.Id, 1, tick, s, f, y, act)));
                if (b.Ask is Order what) { int arg = b.Arg, rev = b.Rev, n = ++number[i]; up.Enqueue((k + delay, () => { if (t.Do(b.Id, 1, n, what, arg, rev) == Reply.Broke) o.Strikes++; })); }
            }
            while (up.Count > 0 && up.Peek().at <= k) up.Dequeue().go();
            t.Step(); each?.Invoke(t);
            if (t.Hull.Lost) { o.Lost = true; break; }
            if (t.Tick % 3 == 0)
            {
                cap.Capture(t); var raw = cap.Encode(); Check(raw.Length <= IceFrame.Limit, "picture size " + raw.Length);
                for (int i = 0; i < bots.Length; i++) if (rng.NextDouble() >= loss) down.Enqueue((k + delay, i, raw));
            }
            while (down.Count > 0 && down.Peek().at <= k) { var d = down.Dequeue(); IceFrame.Read(ref shown[d.to], d.raw); }
            Check(t.Ice.Imbalance == 0, "books at tick " + k); Check(t.Board.Used <= 10, "budget");
            foreach (var c in t.Crew) Check(c.Id == 0 || IceDeck.Clear(c.S, c.F, .27), "crew stay on deck");
            if (k % 50 != 0 && k % 10 != 0) continue;
            double roll = t.Hull.Roll * Deg; var m = t.Ice.Weigh();
            if (Math.Abs(m.S) < 900 && o.Even < 0) o.Even = k / 50.0;
            // Last 86 s: ten whole waves of the main swell.
            if (k > (seconds - 86) * 50) { sum += roll; late++; o.PeakStar = Math.Max(o.PeakStar, roll); o.PeakPort = Math.Max(o.PeakPort, -roll); o.Rail = Math.Min(o.Rail, Math.Min(t.Hull.Clearance(4.8, 11), t.Hull.Clearance(-4.8, 11))); }
        }
        foreach (string z in IceField.Zones) t.Log.Row(t, "End", z, "");
        var w = t.Ice.Weigh();
        o.MeanLate = sum / Math.Max(1, late); o.Removed = t.Ice.RemovedGrams() * .001; o.Aboard = w.Kg; o.Side = w.S; o.High = w.U; o.Tick = t.Tick; o.Csv = t.Log.ToString();
        return o;
    }
    static IceBot[] Crew(string plan, int people) => Enumerable.Range(0, people).Select(i => IceBot.For(plan, i, (ulong)i + 1)).ToArray();
    static string Row(string name, Outcome o) =>
        $"{name,-34}{o.Aboard,8:0}{o.Removed,9:0}{o.Side,10:0}{o.High,9:0}{o.MeanLate,9:0.00}{o.PeakStar,9:0.0}{o.PeakPort,8:0.0}{o.Rail,8:0.00}" + (o.Even < 0 ? "     never" : $"{o.Even,8:0} s") + (o.Lost ? "  LOST" : "");
    static readonly string Head = $"{"",-34}{"aboard",8}{"removed",9}{"side kgm",10}{"high kgm",9}{"list deg",9}{"peak stb",9}{"port",8}{"rail m",8}{"levelled",10}";

    static void Crews(string folder)
    {
        const int sec = 240;
        var runs = new Dictionary<string, Outcome>();
        void Go(string id, Outcome o) { runs[id] = o; if (folder != null) File.WriteAllText(Path.Combine(folder, id + ".csv"), o.Csv); }
        Console.WriteLine("\nSame storm, same start, two people, four minutes\n" + Head);
        Go("no-action", Run("no-action", Crew("no-action", 2), sec, Start.WhiteShelf)); Console.WriteLine(Row("Nobody clears", runs["no-action"]));
        Go("wrong-side", Run("wrong-side", Crew("wrong-side", 2), sec, Start.WhiteShelf)); Console.WriteLine(Row("Lighter (port) side", runs["wrong-side"]));
        Go("break-only", Run("break-only", Crew("break-only", 2), sec, Start.WhiteShelf)); Console.WriteLine(Row("Break it, never push it off", runs["break-only"]));
        Go("loaded-side", Run("loaded-side", Crew("loaded-side", 2), sec, Start.WhiteShelf)); Console.WriteLine(Row("Loaded (starboard) side", runs["loaded-side"]));
        Go("high-first", Run("high-first", Crew("high-first", 2), sec, Start.WhiteShelf)); Console.WriteLine(Row("High ice first", runs["high-first"]));
        var none = runs["no-action"]; var wrong = runs["wrong-side"]; var right = runs["loaded-side"]; var only = runs["break-only"]; var high = runs["high-first"];
        Check(wrong.Side > none.Side && wrong.MeanLate > none.MeanLate, "clearing the light side makes the list worse");
        Check(right.MeanLate < none.MeanLate * .6 && right.PeakStar < none.PeakStar, "clearing the loaded side brings her back");
        Check(only.Removed == 0 && only.MeanLate > right.MeanLate * 1.5, "breaking ice without pushing it off does not level her");
        Check(high.High < right.High || high.Removed > 0, "high first");

        var mirror = Run("mirror", Array.Empty<IceBot>(), 60, Start.Mirrored, Sky.Paused); var first = Run("first", Array.Empty<IceBot>(), 60, Start.WhiteShelf, Sky.Paused);
        Check(mirror.Side < 0 && mirror.MeanLate < first.MeanLate, "mirrored load leans the other way");

        Console.WriteLine("\nWhole drill from a hanging pot, four minutes, by crew size\n" + Head);
        for (int n = 2; n <= 6; n++)
        {
            var pot = PotState.Hanging; var o = Run("crew-" + n, Crew("drill", n), sec, Start.WhiteShelf, Sky.Storm, false, 0, 0, t => pot = t.Pot.State);
            Go("crew-" + n, o); Console.WriteLine(Row(n + " crew", o));
            Check(pot == PotState.Secured && !o.Lost && o.Removed > 300, n + " crew land the pot and clear ice");
        }
        var lag = Run("lag", Crew("loaded-side", 2), sec, Start.WhiteShelf, Sky.Storm, true, 3, .02); Console.WriteLine(Row("2 crew, modelled 120 ms, 2% loss", lag));
        Check(lag.Removed > right.Removed * .6, "the pair still works through lag");
        Console.WriteLine("PASS  scripted crews");
    }

    static void Stress()
    {
        var rng = new Random(9); var t = new IceTrial(3); var g = new IceFrame(); var a = new IceFrame(); var id = new int[8];
        int big = 0; // bytes, largest picture
        for (ulong p = 1; p <= 6; p++) t.Join(p);
        for (int k = 1; k <= 60000 && !t.Hull.Lost; k++)
        {
            ulong p = (ulong)rng.Next(1, 8);
            if (k % 700 == 0) t.Leave(p); if (k % 900 == 0) t.Join(p);
            if (k % 40 == 0 && t.Find(p) >= 0) { ref Hand h = ref t.Crew[t.Find(p)]; double s = rng.NextDouble() * 9 - 4.5, f = rng.NextDouble() * 30; if (h.At == Post.None && IceDeck.Clear(s, f)) { h.S = s; h.F = f; } }
            t.Drive(p, 3, k, rng.NextDouble() * 2 - 1, rng.NextDouble() * 2 - 1, rng.NextDouble() * 6 - 3, rng.Next(2) == 0);
            int patch = rng.Next(IceField.Count);
            t.Do(p, 3, ++id[p], (Order)rng.Next(rng.Next(3) == 0 ? 10 : 1), rng.Next(4) == 0 ? rng.Next(-2, 130) : patch, t.Ice.Revision[patch]);
            for (int q = 0; q < 6; q++) if (rng.Next(20) == 0) t.Ice.Strike(rng.Next(IceField.Count));
            t.Step(); Check(t.Ice.Imbalance == 0, "stress books");
            foreach (var c in t.Ice.Loose) Check(c.Grams >= 0 && (c.Grams == 0 || Math.Abs(c.S) < 4.9 && c.F > 0 && c.F < 31), "ice stays on deck");
            if (k % 25 == 0) { a.Capture(t); var raw = a.Encode(); big = Math.Max(big, raw.Length); Check(raw.Length <= IceFrame.Limit && IceFrame.Read(ref g, raw), "picture"); Same(t, g); }
        }
        Console.WriteLine($"PASS  {t.Tick / 50} s of random crew: every gram accounted for each tick, largest picture {big} bytes");
    }

    static int Main(string[] args)
    {
        string folder = args.Length > 0 ? args[0] : null;
        if (folder != null) Directory.CreateDirectory(folder);
        try { Fixture(); Hull(); Weather(); Gear(); Authority(); Stress(); Crews(folder); }
        catch (Exception e) { Console.Error.WriteLine(e); return 1; }
        Console.WriteLine($"\n{passed} checks passed");
        return 0;
    }
}
