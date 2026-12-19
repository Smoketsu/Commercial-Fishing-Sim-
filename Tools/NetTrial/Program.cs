using System;
using System.IO;
using System.Numerics;
using static System.MathF;
using V = System.Numerics.Vector3;
using Minnow;
namespace SetBench
{
    class Program
    {
        static void Require(bool x, string message) { if (!x) throw new Exception(message); }
        const float dt = .02f;
        static Frame Pose(float t, int seed)
        {
            float a = t * 1.4f + seed * .65f; V pos = new V(t * .13f, .8f + .11f * Sin(a), 0);
            return new Frame(pos, Quaternion.CreateFromAxisAngle(V.UnitZ, .035f * Sin(a)),
                new V(.13f, .154f * Cos(a), 0), V.UnitZ * .049f * Cos(a), pos - .85f * V.UnitY);
        }
        class Water : ISea { public float Height(V p) => 0; }
        static void Main()
        {
            System.Globalization.CultureInfo.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
            string output = Path.Combine(Path.GetTempPath(), "Minnow-NetTrial-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(output);
            Directory.SetCurrentDirectory(output);
            Console.WriteLine("CSV output: " + output);
            Stock(); Moving.Run(); Winch(); Rescues(false, false); Rescues(true, false); Rescues(true, true); Routes.Run();
        }
        static void Stock()
        {
            var w = new Watch(); w.EnableGrounds(83); Population g = w.Grounds; var s = g.Groups[1];
            s.Center = new V(100, 0, 100); s.Radius = 1; s.CoreDepth = 14; s.Alarm = 0; s.Start(10, 10);
            var net = new EdgePair(); net.Place(s.Center, 17, 20, 1);
            long a = g.NextRodOperation(), b = g.NextRodOperation();
            Require(g.Reserve(a, 1, g.Tick, 1, 1) == 1 && g.Reserve(b, 1, g.Tick, 2, 1) == 2, "rod");
            uint m = net.Sample(g, 1, g.Tick); Require(m == 1020, "eligible IDs");
            Require(g.Reserve(1, 1, g.Tick, m, 12) == m && g.Reserve(1, 1, g.Tick, m, 12) == 0, "reserve retransmission");
            Require(g.Close(1, true) == 8 && g.Close(1, true) == 0 && g.Close(a, true) == 1 && g.Close(b, false) == 1, "commit");
            Require(g.Captured == 9 && s.Stock == 1 && s.Available == 1, "conservation");
            var next = new Population(92); s = next.Groups[1]; s.Center = new V(100, 0, 100); s.Radius = 1; s.CoreDepth = 14; s.Alarm = 0;
            s.Start(22, 0); Require(net.Sample(next, 1, 0) == 0, "deep");
            s.Start(22, 5); Require(net.Sample(next, 1, 0) == 31, "mixed");
            s.Alarm = 1; Require(net.Sample(next, 1, 0) == 0, "dive");
            s.Alarm = 0; s.Start(22, 22);
            Require(net.Sample(next, 1, 1) == 0, "stale");
            m = net.Sample(next, 1, 0);
            Require(next.Reserve(2, 1, 0, m, 12) == 4095 && next.Close(2, false) == 12 && s.Available == 22, "cap and release");
            Console.WriteLine("Shared stock OK: 10 eligible, 2 rod claims, 8 net. Duplicate / stale / deep / mixed / dive / cap / release passed.");
        }
        static void Winch()
        {
            using var file = File.CreateText("winch.csv");
            file.WriteLine("mode,time_s,rest_m,pull_N,yaw_Nm");
            foreach (string mode in new[] { "lock", "drive", "ease" })
            {
                V n = new V(-.48f, -.6f, -.64f), anchor = Lead.Roller + n * 10;
                var line = new Lead(10 - 676f / 6000); float peak = 0;
                for (int i = 0; i <= 100; i++)
                {
                    float h = Min(i * .009f, .22f), vy = i > 0 && i <= 24 ? .9f : 0;
                    V o = h * V.UnitY; var f = new Frame(o, Quaternion.Identity, vy * V.UnitY, V.Zero, o - .85f * V.UnitY);
                    float cmd = i > 0 && i <= 25 ? (mode == "ease" ? .40f : mode == "drive" ? -.25f : 0) : 0;
                    V force = line.Step(f, anchor, V.Zero, cmd, cmd == 0, .01f);
                    if (i == 0) Require(Abs(line.Pull - 676) < 1, "preload");
                    peak = Max(peak, line.Pull); file.WriteLine($"{mode},{i * .01f:F2},{line.Rest:F4},{line.Pull:F2},{V.Cross(f.World(Lead.Roller) - f.Centre, force).Y:F2}");
                }
                Console.WriteLine($"{mode} peak {peak:F1} N");
                line.Sever(); Require(line.Step(Pose(0, 0), anchor, V.Zero, 0, true, .01f) == V.Zero, "cut");
            }
            var slack = new Lead(30); Require(slack.Step(Pose(1, 1), V.Zero, V.UnitX * 12, 0, true, .01f) == V.Zero, "slack");
        }
        static void Rescues(bool aim, bool lag)
        {
            string name = lag ? "delayed" : aim ? "verified" : "baseline";
            using var f = File.CreateText(name + ".csv");
            f.WriteLine("crew,run,casualty,first_reel_s,board_s,peak_exposure_s,success");
            foreach (int size in new[] { 2, 6 })
            {
                int passed = 0;
                for (int j = 0; j < 20; j++)
                {
                    int victim = j % 2, helper = 1 - victim;
                    var w = new Watch(); w.StartTrip(83); w.Risk = new Danger { Enabled = 1, Until = 5000 };
                    for (int i = 1; i <= size; i++) w.Join((ulong)i);
                    w.Crew[0].Board(Deck.Pilot); w.Act(0, ActionKey.Use, Pose(0, j));
                    w.Crew[1].Board(Interlock.Foot); w.Throttle = .18f;
                    var brake = new Interlock(); Require(brake.Arm(w, 2), "arm"); int lease = brake.Lease;
                    Require(brake.Tick(w, 2, lease, true, false, false), "drive");
                    Require(!brake.Tick(w, 2, lease, true, true, false), "brake wins");
                    Require(brake.Tick(w, 2, lease, true, false, false), "resume");
                    w.Act(victim, ActionKey.Overboard, Pose(0, j));
                    Require(!brake.Tick(w, 2, lease, true, false, true) && w.Throttle == 0 && brake.Brake, "all stop");
                    if (helper == 0) w.Act(0, ActionKey.Use, Pose(0, j));
                    var input = new Command[6]; var water = new Water(); int first = -1, finished = -1, exposed = 0;
                    int wp = 0; var route = new[] { new V(0, 0, helper == 0 ? -4.61f : -4.2f), new V(1.43f, 0, -4.73f) };
                    var rng = new Random(j + 50 * size);
                    var ackRandom = new Random(j + 50 * size + 432);
                    var queue = new Command[950]; int acknowledged = 0;
                    var replies = new int[950]; int aimSent = int.MaxValue;
                    int due = 0; ActionKey pending = default; int actor = -1;
                    void Send(int from, ActionKey action, int now)
                    {
                        if (actor >= 0) return;
                        if (!lag) { w.Act(from, action, Pose(now * dt, j)); return; }
                        actor = from; pending = action; due = now + 2;
                        while (ackRandom.NextDouble() < .02) due += 5;
                    }
                    for (int k = 1; k < 900; k++)
                    {
                        var frame = Pose(k * dt, j);
                        acknowledged = Math.Max(acknowledged, replies[k]);
                        if (k == due && actor >= 0) { w.Act(actor, pending, frame); actor = -1; }
                        var cmd = new Command { Seq = k }; var p = w.Crew[helper].Pos;
                        if (k > 25 && wp < 2)
                        {
                            V d = route[wp] - p; if (d.Length() < (lag ? .21f : .085f)) wp++;
                            else { var dir = V.Normalize(d); cmd.X = dir.X; cmd.Z = dir.Z; }
                        }
                        else if (wp == 2)
                        {
                            V d = frame.Local(w.Crew[victim].World(frame)) - p;
                            cmd.Yaw = Atan2(d.X, d.Z) * 180 / PI; cmd.Pitch = 35; aimSent = Math.Min(aimSent, k);
                            if (w.Line.State == RingMode.Rack && w.Crew[victim].Mode == Mode.Swim) Send(helper, ActionKey.Use, k);
                            else if (w.Line.State == RingMode.Held && (!aim || (
                                acknowledged >= aimSent && Abs(Danger.Delta(cmd.Yaw, w.Crew[helper].Yaw)) < 4 &&
                                Abs(w.Crew[helper].Pitch - cmd.Pitch) < 2))) Send(helper, ActionKey.Throw, k);
                            else if (w.Line.State == RingMode.Floating) Send(victim, ActionKey.Use, k);
                            else if (w.Line.State == RingMode.Attached) cmd.Keys = Buttons.Reel;
                        }
                        if (rng.NextDouble() > .02) queue[k + (lag ? 2 : 0)] = cmd;
                        if (queue[k].Seq > input[helper].Seq) input[helper] = queue[k];
                        w.Tick(input, Pose((k - 1) * dt, j), frame, water);
                        if (lag) { if (ackRandom.NextDouble() > .02) replies[k + 3] = w.Crew[helper].Ack; }
                        else acknowledged = w.Crew[helper].Ack;
                        Require(brake.Brake && w.Throttle == 0 && !brake.Tick(w, 2, lease, true, false, false), "stale motor command");
                        exposed = Math.Max(exposed, w.Crew[victim].Exposed);
                        if (first < 0 && w.Crew[victim].Mode == Mode.Towed && input[helper].Has(Buttons.Reel)) first = k;
                        if (w.Crew[victim].Mode == Mode.Deck) { finished = k; break; }
                    }
                    bool ok = first > 0 && finished > first && w.Line.State == RingMode.Rack && w.Crew[victim].Pos == Deck.Landing;
                    if (ok) passed++; else Console.WriteLine($"miss in {name} trial {j} {w.Crew[helper].Pos} {w.Line.State} {w.Line.Point} {w.Crew[victim].Pos}");
                    f.WriteLine($"{size},{j},{(victim == 0 ? "helm" : "drum")},{first * dt:F2},{finished * dt:F2},{exposed * dt:F2},{ok}");
                }
                Console.WriteLine($"{name} {size} seats: {passed}/20"); if (aim) Require(passed == 20, "rescue trials");
            }
        }
    }
}
