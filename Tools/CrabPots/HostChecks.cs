using System;
using Minnow.Pots;
using static Minnow.Pots.PotStation;

static class HostChecks
{
    static void Verify(bool ok, string label)
    {
        if (!ok) throw new InvalidOperationException(label);
    }
    public static void Run()
    {
        const int run = 78;
        var manual = new CrabHaulHost(run);
        var replay = new CrabHaulHost(run, true);
        int b = manual.Claim(Brake, 0, run, true);
        int g = manual.Claim(Guide, 7, run, true);
        Verify(b > 0 && g > 0 && manual.Claim(Guide, 4, run, true) == 0, "exclusive seat");
        Verify(!manual.Input(Guide, 7, run - 1, g, 1, true, false), "old generation");
        Verify(!manual.Input(Brake, 7, run, b, 1, true, true), "sender");
        Verify(!manual.Input(Guide, 7, run, g, 1, true, false, true), "early latch");
        Verify(!manual.Advance(), "await fresh input");
        double peak = 0, delta = 0;
        var previous = manual.Read();
        for (int tick = 0; tick < 1000; tick++)
        {
            if (tick == 533)
            {
                manual.Leave(7);
                Verify(!manual.Advance() && manual.Tick == tick, "disconnect during brake");
                g = manual.Claim(Guide, 7, run, true);
                Verify(g > 1 && !manual.Input(Guide, 7, run, g - 1, 2000, true, true), "old lease");
            }
            Verify(manual.Input(Brake, 0, run, b, tick + 1, true, tick >= 462 && tick < 729), "brake");
            Verify(manual.Input(Guide, 7, run, g, tick + 1, true, tick >= 601 && tick < 653, tick == 905), "guide");
            Verify(!manual.Input(Guide, 7, run, g, tick + 1, true, true), "duplicate");
            Verify(manual.Advance() && replay.Advance(), "advance");
            var m = manual.Read();
            var r = replay.Read();
            Verify(m.NewerThan(previous) && !previous.NewerThan(m), "stale snapshot");
            Verify(double.IsFinite(m.S) && double.IsFinite(m.U) && m.Tension >= 0 && m.Paid > 0, "state");
            Verify(Math.Abs(m.S - previous.S) < .13 && Math.Abs(m.U - previous.U) < .13, "displacement");
            Verify(m.RailN == 0 && r.RailN == 0, "rail");
            delta = Math.Max(delta, Math.Abs(m.S - r.S));
            peak = Math.Max(peak, m.Tension);
            previous = m;
        }
        Verify(manual.Read().Secured && replay.Read().Secured && !manual.Advance(), "secured");
        var expiry = new CrabHaulHost(79);
        b = expiry.Claim(Brake, 1, 79, true);
        g = expiry.Claim(Guide, 2, 79, true);
        expiry.Input(Brake, 1, 79, b, 1, true, true);
        expiry.Input(Guide, 2, 79, g, 1, true, true);
        for(int i = 0; i < 15; i++) Verify(expiry.Advance(), "timeout window");
        Verify(!expiry.Advance() && expiry.Paused, "heartbeat timeout");
        Verify(expiry.Claim(Brake, 3, 79, false)==0 && expiry.Claim(Brake, 3, 79, true)>0, "takeover");
        Console.WriteLine($"PASS host loop | 1000 ticks, 2 simulated senders | peak sampled {peak:F0} N | max brake quantization offset {delta:F4} m");
    }
}
