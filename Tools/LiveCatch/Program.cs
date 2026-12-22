using System;
using System.IO;
using Minnow;
using Minnow.LiveCatch;

// dotnet run -c Release --project Tools/LiveCatch [-- folder for the trace CSV files]
int failed = 0; // Number of checks that threw.
foreach (var (name, run) in TankChecks.All())
{
    try { run(); Console.WriteLine("PASS  " + name); }
    catch (Exception e) { failed++; Console.WriteLine($"FAIL  {name}: {e.Message}"); }
}

Console.WriteLine($"\nPot to latched basket, one crew walking: {TankChecks.WalkSeconds():0.0} s");

Console.WriteLine("\nOpen rule, percent of value left       starts fresh   adds up");
foreach (var (label, pattern) in new (string, (int, int)[])[]
{
    ("35 s off, 5 s on, 25 s off", new[] { (35, 5), (25, 1) }),
    ("59 s off, 1 s on, 59 s off", new[] { (59, 1), (59, 1) }),
    ("six 10 s flickers", new[] { (10, 5), (10, 5), (10, 5), (10, 5), (10, 5), (10, 5) }),
    ("three 10 s flickers", new[] { (10, 5), (10, 5), (10, 5) }),
    ("one 60 s outage", new[] { (60, 1) }),
})
{
    var (fresh, added) = TankChecks.Compare(pattern);
    Console.WriteLine($"{label,-38}{fresh,8}%{added,12}%");
}

Console.WriteLine("\nBilge request at 10 of 10 units         tank value   cutter ticks worked in 90 s");
string[] names = { "pause cutter", "pause tank", "end heat" }; // What the crew switches off.
foreach (var (response, seconds) in new[] { (0, 60), (1, 59), (1, 60), (2, 60) })
{
    var trace = TankChecks.Drill(response, seconds, out var end);
    int dollars = 0; // Test value of all four baskets through the game's own rounding.
    foreach (var lot in end.Lots) dollars += Harbor.Price(lot.Cents, false);
    Console.WriteLine($"{names[response] + $" for {seconds} s",-38}{"$" + dollars,8}{end.Cut,16}");
    if (args.Length > 0)
        File.WriteAllLines(Path.Combine(args[0], $"WS-01-{names[response].Replace(' ', '-')}-{seconds}.csv"), trace.Rows);
}

int half = new Lot { BaseCents = TankTrial.TestCents, HalvedAt = 1 }.Cents; // One reduced basket, cents.
Console.WriteLine($"\nLate tow, open question. Full basket ${Harbor.Price(TankTrial.TestCents, true)}, " +
    $"reduced basket ${Harbor.Price(half, true)} if both cuts apply or ${Harbor.Price(half, false)} if only one does");
return failed;
