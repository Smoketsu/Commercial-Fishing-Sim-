using System;
using System.IO;
using System.Numerics;
using Minnow;
namespace SetBench
{
    class Moving
    {
        // Diagnostic only. Center a stationary fixture using the time-zero school position.
        // This intentionally measures exposure to dispersion and drift, not physical yield.
        public static void Run()
        {
            using var f = File.CreateText("schools.csv");
            f.WriteLine("seed,school,delay_s,initial_available,in_final_slice,open_footprint,open_at_ideal_center,closed_at_ideal_center,open_at_previous_fix,open_at_two_fix_lead");
            var ring = new EdgePair();
            foreach (int seed in new[] { 27, 44, 83, 88 })
            {
                var pop = new Population(seed);
                var centers = new Vector3[pop.Groups.Length]; var second = new Vector3[centers.Length];
                for (int id = 1; id < centers.Length; id++) centers[id] = pop.Groups[id].Center;
                for (int tick = 0; tick <= 3500; tick++)
                {
                    if (tick > 0) pop.Advance(Harbor.Berth, 0, 0);
                    if (tick == 450) for (int j = 1; j < centers.Length; j++) second[j] = pop.Groups[j].Center;
                    if (tick != 0 && tick != 2370 && tick != 3500 && tick != 2820) continue;
                    for (int id = 1; id < centers.Length; id++)
                    {
                        int Slice(Vector3 center, float purse)
                        {
                            ring.Place(center, 17, 20, purse);
                            uint mask = ring.Sample(pop, id, tick);
                            int count = 0; while (mask != 0) { mask &= mask - 1; count++; }
                            return count;
                        }
                        var group = pop.Groups[id];
                        Vector3 last = tick == 0 ? centers[id] : second[id];
                        Vector3 lead = tick == 0 ? last : last + (last - centers[id]) * ((tick - 450) / 450f);
                        f.WriteLine($"{seed},{id},{tick / 50.0:F1},{group.Available},{Slice(centers[id], 1)},{Slice(centers[id], 0)},{Slice(group.Center, 0)},{Slice(group.Center, 1)},{Slice(last, 0)},{Slice(lead, 0)}");
                    }
                }
            }
        }
    }
}
