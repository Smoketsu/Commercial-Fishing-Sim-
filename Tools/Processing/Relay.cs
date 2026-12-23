using System;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Numerics;
using Minnow;
using Minnow.Processing;
using static Minnow.Processing.Station;
using V = System.Numerics.Vector3;

partial class Test
{
    static byte[] Image(Picture v)
    {
        using var stream = new MemoryStream();
        using var writer = new BinaryWriter(stream);
        v.Write(writer);
        return stream.ToArray();
    }
    static bool Read(Picture v, byte[] bytes)
    {
        using var r = new BinaryReader(new MemoryStream(bytes));
        return v.Read(r);
    }
    static partial void Link()
    {
        foreach (int size in new[] { 2, 4, 6 })
        {
            var random = new Random(1220 + size);
            int lost = 0, sent = 0, ms = 0;
            int Delay()
            {
                int n = 50;
                sent++;
                while (random.NextDouble() < .02)
                {
                    n += 100;
                    lost++;
                    sent++;
                }
                return n;
            }
            for (int run = 0; run < 20; run++)
            {
                var d = new Drill(false, 1);
                var w = d.Watch;
                var line = d.Line;
                for (int i = 0; i < size; i++)
                    d.Join((ulong)i + 1);
                int mate = 1 + run % (size - 1);
                ulong id = (ulong)mate + 1;
                void Step(int ticks)
                {
                    for (int j = 0; j < ticks; j++)
                        d.Step();
                }
                Step(257);
                Assert(d.View.High && line.Wet == 4 && line.Aboard == 8);
                var old = Image(d.View);
                var v = new Picture();
                Assert(Read(v, old));
                int op = 0;
                void Send(Work job, Station at, int who = 0, int arg = 0)
                {
                    int revision = d.View.RevisionFor(job, at);
                    int hold = w.Fishing.Hold.Revision;
                    var s = w.Crew[who];
                    var eye = s.Pos + V.UnitY * 1.61f;
                    var gap = (job == Work.Pass ? w.Crew[mate].Pos + V.UnitY * 1.22f : d.View.Point(at)) - eye;
                    float yaw = MathF.Atan2(gap.X, gap.Z) * 57.29578f;
                    float pitch = MathF.Atan2(-gap.Y, Fishery.Flat(gap).Length()) * 57.29578f;
                    int up = Delay(), down = Delay();
                    ms += up + down;
                    Step((up + 10) / 20);
                    var cause = d.Apply(s.Id, 1, ++op, revision, hold, job, at, arg, yaw, pitch);
                    Assert(cause == Cause.OK, $"send {job} {at} {cause} {s.Pos}");
                    Assert(d.Apply(s.Id, 1, op, revision, hold, job, at, arg, yaw, pitch) == Cause.Stale);
                    Step(down / 20);
                    Assert(Read(v, Image(d.View)) && !Read(v, old) && v.Rev == line.Rev);
                    Assert(line.Total == line.Aboard + line.Wet + line.Delivered + line.Lost);
                }
                w.Crew[0].Board(new V(-.86f, 0, -4.07f));
                d.Project();
                Send(Work.Brake, Brake);
                w.Crew[0].Board(new V(-.86f, 0, -3.49f));
                w.Crew[mate].Board(new V(-.85f, 0, -2.37f));
                d.Project();
                Send(Work.Draw, A);
                Send(Work.Pass, Tray0, 0, mate);
                Assert(v.Held(mate) == 0);
                Send(Work.Park, A, mate);
                w.Crew[0].Board(new V(1.45f, 0, -4.85f));
                d.Input[0] = new Command { Seq = 1, Yaw = 190, Pitch = 12 };
                Step(1);
                w.Act(0, ActionKey.Use, Picture.Pose(d.Tick));
                w.Act(mate, ActionKey.Overboard, Picture.Pose(d.Tick));
                Step(40);
                w.Act(0, ActionKey.Throw, Picture.Pose(d.Tick));
                for (int k = 0; k < 280 && w.Crew[mate].Mode == Mode.Swim; k++)
                {
                    Step(1);
                    if (w.Line.State != RingMode.Floating)
                        continue;
                    V dir = Fishery.Flat(w.Line.Point - w.Crew[mate].Pos);
                    if (dir.LengthSquared() > .01f)
                        dir = V.Normalize(dir);
                    d.Input[mate] = new Command { X = dir.X, Z = dir.Z, Keys = Buttons.Sprint };
                    if (V.Distance(w.Crew[mate].Pos + V.UnitY * 1.2f, w.Line.Point) < 1.95f)
                        w.Act(mate, ActionKey.Use, Picture.Pose(d.Tick));
                }
                Assert(w.Crew[mate].Mode == Mode.Towed, "ring attach " + run);
                d.Input[mate] = default;
                d.Input[0].Keys = Buttons.Reel;
                for (int i = 0; i < 400 && w.Crew[mate].Mode != Mode.Deck; i++)
                    Step(1);
                Assert(w.Crew[mate].Mode == Mode.Deck && line.Aboard == 8 && line.Wet == 4 && line.Brake, "reboard");
                w.Crew[mate].Board(line.Position(0) + V.UnitX * .42f);
                d.Project();
                Send(Work.Recover, Tray0, mate);
                w.Crew[0].Board(new V(-.86f, 0, -4.07f));
                d.Project();
                Send(Work.Brake, Brake);
                Step(125);
                for (int k = 0; k < 3; k++)
                {
                    if (k > 0)
                    {
                        w.Crew[mate].Board(new V(-.85f, 0, -3.43f));
                        d.Project();
                        Send(Work.Draw, k == 1 ? B : A, mate);
                    }
                    w.Crew[mate].Board(new V(-.82f, 0, -.35f));
                    d.Project();
                    if (k == 0)
                        Send(Work.Lid, Chest, mate);
                    Send(Work.Deposit, Chest, mate);
                    Send(Work.Ice, Chest, mate);
                    Send(Work.Seal, Chest, mate);
                    Send(Work.Lift, Chest, mate);
                    w.Crew[mate].Board(Deck.Pad(k) + V.UnitX * .24f);
                    d.Project();
                    Send(Work.Stow, Pad, mate);
                }
                Assert(v.Slots == 3 && v.Cents == 30000 && v.Wet == 0 && v.Count(8) == 0 && line.Lost == 0);
            }
            Console.WriteLine($"PASS  {size} crew 20/20 delayed relays + rescues, {lost}/{sent} modeled drops, mean {ms * 2.0 / (sent - lost):F1} ms, {Image(new Picture()).Length} B baseline");
        }
        var kit = "well stop basket board bin guide sort cut chill cleats blade snag chest out tote cap frost silver cod loin glove knife scoop".Split(' ');
        File.WriteAllText(Path.Combine(Results, "parts.json"), JsonSerializer.Serialize(kit.ToDictionary(k => k, Kit.Make), new JsonSerializerOptions { IncludeFields = true }));
    }
}
