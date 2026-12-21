using System;
using Minnow.Spill;
using V = System.Numerics.Vector2;
class Program
{
    static void Check(bool ok, string why)
    {
        if (!ok) throw new Exception(why);
    }
    static int Run(int hands, Origin source)
    {
        var sim = new SpillTrial(1, source);
        sim.Join(1, 0); sim.Join(2, 1);
        sim.Release();
        int last = 0;
        var picture = new SpillFrame();
        var guest = new SpillFrame();
        byte[] previous = null;
        for (int t = 0; t < 430; t++)
        {
            for (int i = 0; i < hands; i++)
            {
                int sign = i == 0 ? 1 : -1;
                bool push = t >= 130 && t < 260;
                float angle = sign * (t < 182 ? .269f : .10f);
                V walk = new V(0, push ? 1 : 0);
                sim.Drive((ulong)i + 1, 1, t + 1, walk, angle, push);
            }
            sim.Step();
            var b = sim.Bed;
            Check(b.Received >= last && b.Loose + b.Falling + b.Received == b.Count && b.Count <= sim.Total, "accounting");
            if (t % 11 == 0 || t == 429)
            {
                picture.Capture(sim);
                var raw = picture.Encode();
                Check(raw.Length <= 722 && guest.Read(raw) && !guest.Read(raw), "baseline / duplicate");
                if (previous != null) Check(!guest.Read(previous), "late snapshot");
                Check(guest.Tick == sim.Tick && guest.Count == b.Count && guest.Falling == b.Falling &&
                    guest.Received == b.Received && guest.Crew[1].Down == sim.Crew[1].Down, "guest state");
                for (int j = 0; j < b.Count; j++)
                    Check(guest.Fish[j].State == b.At(j).State &&
                        V.Distance(guest.Fish[j].Position, b.At(j).Center) < .001f, "guest pose");
                previous = raw;
            }
            last = b.Received;
            for (int i = 0; i < b.Count; i++)
            {
                var f = b.At(i);
                Check(f.Id.Offset == i && f.Id.Lot == 1 && f.Id.Source == source, "identity");
                Check(Math.Abs(f.Center.X) < SpillBed.Width && Math.Abs(f.Center.Y) < SpillBed.Bow, "bounds");
                if (f.State != Phase.Loose) Check(SpillBed.InHatch(f.Center), "miss credited");
            }
        }
        Check(sim.Bed.Count == sim.Total, "incomplete spill");
        if (source == Origin.Trawl)
            for (int i = 0; i < 2; i++) Check((sim.Bed.Touches(i) > 0) == (i < hands), "per-seat contact");
        Console.WriteLine($"{source} {hands} hands: {last}/{sim.Total}, contacts {sim.Bed.Touches(0)} + {sim.Bed.Touches(1)}");
        return last;
    }
    static void Stress()
    {
        var s = new SpillTrial(42, Origin.Trawl);
        s.Join(1, 0); s.Join(2, 1);
        s.Bed.Open = false;
        var frame = new SpillFrame();
        var guest = new SpillFrame();
        for (int k = 0; k < 3000; k++)
        {
            if (k % 13 == 0) s.Release();
            if (k == 1500) s.Bed.Open = true;
            if (k == 1700) s.Leave(2);
            if (k == 1750) s.Join(3, 1);
            s.Drive(1, 42, k + 1, new V(MathF.Cos(k * .013f), MathF.Sin(k * .037f)), MathF.Sin(k * .023f) * 2.9f, k % 90 < 57);
            if (k % 5 != 0) s.Drive(k < 1750 ? 2UL : 3UL, 42, k + 1, new V(MathF.Sin(k * .032f), .66f), MathF.Sin(k * .027f) * 3, k % 110 < 80);
            s.Step();
            if (k < 1500) Check(s.Bed.Received + s.Bed.Falling == 0, "closed hatch leak");
            if (k > 96) Check(s.Bed.Count == 96, "repeat release");
            if (k == 1751) guest = new SpillFrame();
            if (k % 7 == 0)
            {
                frame.Capture(s);
                Check(guest.Read(frame.Encode()) && guest.Count == s.Bed.Count && guest.Received == s.Bed.Received, "late join");
            }
            for (int j = 0; j < s.Bed.Count; j++)
            {
                var f = s.Bed.At(j);
                Check(Math.Abs(f.Center.X) <= SpillBed.Width && Math.Abs(f.Center.Y) <= SpillBed.Bow, "stress bounds");
            }
            foreach (var player in s.Crew) Check(!SpillBed.InHatch(player.Position), "crew fell through");
        }
        Check(s.Bed.Received > 0 && s.Bed.Touches(0) > 0 && s.Bed.Touches(1) > 0, "both pushers");
        Console.WriteLine($"3000 ticks / 60 s, gate opened at 30 s, rejoin at 35 s: {s.Bed.Received} received, {s.Bed.Falling} falling, {s.Bed.Loose} loose");
    }
    static void Main()
    {
        int zero = Run(0, Origin.Trawl), single = Run(1, Origin.Trawl), pair = Run(2, Origin.Trawl);
        Check(pair > single && single > zero, "cooperation regression");
        Check(Run(2, Origin.Brail) > 0, "scoop");
        var bed = new SpillBed { Open = false };
        V lip = new V(0, 1.9f);
        Check(bed.TrySpill(new Tag(9, 2, Origin.Trawl), lip, V.Zero, 0), "intake");
        Check(!bed.TrySpill(new Tag(9, 2, Origin.Brail), lip, V.Zero, 0), "duplicate");
        for (int i = 0; i < 60; i++) bed.Step(V.Zero, default, default);
        Check(bed.Loose == 1, "closed gate");
        bed.Open = true;
        bed.Step(V.Zero, default, default);
        Check(bed.Falling == 1 && bed.Received == 0, "fall");
        bed.Open = false;
        for (int i = 0; i < 50; i++) bed.Step(V.Zero, default, default);
        Check(bed.Received == 1 && !bed.TrySpill(new Tag(9, 2, Origin.Trawl), lip, V.Zero, 0), "once");
        for (int i = 0; i < 95; i++) Check(bed.TrySpill(new Tag(10, i, Origin.Brail), lip, V.Zero, 0), "slot");
        Check(!bed.TrySpill(new Tag(10, 95, Origin.Brail), lip, V.Zero, 0), "capacity");
        var a = new SpillTrial(7, Origin.Trawl);
        Check(a.Join(1, 0) && !a.Join(1, 1) && a.Join(2, 1) && !a.Join(3, 1), "seat");
        Check(!a.Drive(3, 7, 1, V.Zero, 0, true) && !a.Drive(2, 6, 1, V.Zero, 0, true)
            && !a.Drive(2, 7, 1, V.Zero, float.NaN, true), "authority");
        Check(a.Drive(2, 7, 1, V.Zero, 0, true) && !a.Drive(2, 7, 1, V.Zero, 0, false), "sequence");
        a.Step(); Check(a.Crew[1].Down, "push");
        for (int i = 0; i < SpillTrial.Timeout; i++) a.Step();
        Check(!a.Crew[1].Down, "timeout");
        a.Leave(2);
        Check(!a.Drive(2, 7, 3, V.Zero, 0, true) && a.Join(4, 1), "rejoin");
        var prev = new SpillFrame(); prev.Capture(a);
        var next = new SpillFrame(); next.Capture(new SpillTrial(8, Origin.Brail));
        Check(prev.Read(next.Encode()) && !prev.Read(new byte[6]), "reset");
        Stress();
        Console.WriteLine("PASS   custody, blades, gate, authority, reconnect, snapshots and reset");
    }
}
