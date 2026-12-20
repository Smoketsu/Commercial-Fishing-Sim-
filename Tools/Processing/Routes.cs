using System;
using System.Collections.Generic;
using System.Linq;
using Minnow;
using Minnow.Processing;
using static Minnow.Processing.Station;
using V = System.Numerics.Vector3;

partial class Test
{
    static void Routes()
    {
        // Static reach from the aisle at 50 mm spacing. Add one torso to each
        // fitting and require an actual accepted aim, including the last locker.
        foreach (bool big in new[] { false, true })
        {
            var d = new Drill(big, 1);
            d.Join(1);
            d.Join(2);
            for (int i = 0; i < 300; i++)
                d.Step();
            Assert(d.View.Age[0] > d.View.Age[1]);
            var v = d.View;
            var todo = new Queue<(int x, int z)>();
            var visited = new HashSet<(int, int)>();
            var cells = new List<V>();
            todo.Enqueue((0, 0));
            while (todo.Count > 0)
            {
                var k = todo.Dequeue();
                if (!visited.Add(k))
                    continue;
                var cell = new V(k.x * .05f, 0, k.z * .05f);
                if (Line.Solid(cell, big))
                    continue;
                if (big ? Math.Abs(cell.X) > 3.15f || Math.Abs(cell.Z) > 4.45f : !Deck.Supported(cell) || Deck.Blocked(cell, 1.78f, 0))
                    continue;
                cells.Add(cell);
                todo.Enqueue((k.x - 1, k.z));
                todo.Enqueue((k.x + 1, k.z));
                todo.Enqueue((k.x, k.z - 1));
                todo.Enqueue((k.x, k.z + 1));
            }
            bool Can(Station s, V p)
            {
                var point = v.Point(s);
                if (V.DistanceSquared(Fishery.Flat(point), p) > 1.45f * 1.45f)
                    return false;
                if (s == Chest && !big && !IceAccess.Reach(p, 0))
                    return false;
                if (s == Pad && (big ? V.Distance(p, point) > .92f : !Fishery.AtPad(p, v.Slots)))
                    return false;
                v.Crew[0].Pos = p;
                var gap = point - p - V.UnitY * 1.61f;
                return v.Aim(0, MathF.Atan2(gap.X, gap.Z) * 57.29578f, MathF.Atan2(-gap.Y, Fishery.Flat(gap).Length()) * 57.29578f, out _, out _) == s;
            }
            var stations = big ? new[] { A, B, Brake, Chest, Table, Silver, Cod, Sorter, Cutter, Icer, Output, Pump } : new[] { A, B, Brake, Chest };
            foreach (var s in stations)
                Assert(cells.Any(p => Can(s, p)), "no access " + s);
            v.Winner = 0;
            for (int i = 0; i < (big ? 12 : 6); i++)
            {
                v.Slots = i;
                Assert(cells.Any(p => Can(Pad, p)), "no pad " + i);
            }
            if (!big)
                foreach (var point in new[] { Deck.Landing, Deck.Pilot, Deck.Hatch, Fishery.Flat(Deck.Rack) })
                    Assert(cells.Any(p => V.DistanceSquared(p, point) < .8f * .8f), "rescue lane");
            Console.WriteLine($"PASS  {(big ? "Heron" : "Minnow")} {cells.Count} reachable floor samples, all work positions and pads");
        }
        var b = new Test(true);
        b.Offer(1);
        b.Tip(1);
        b.Act(Work.Draw, A);
        var start = new V(-1, 0, 1);
        b.l.Drop(1, start);
        for (int i = 0; i < 40; i++)
            b.l.Step(.17f);
        float x = b.l.Position(0).X;
        Assert(x < -.9999f && x >= -1.191f);
        b.w.Crew[1].Pos = start;
        b.w.Crew[1].Braced = 1;
        for (int i = 0; i < 50; i++)
            b.l.Step(-.17f);
        Assert(b.l.Position(0).X == x);
        Console.WriteLine("PASS  rolling deck tray stop and Q steady");
    }
}
