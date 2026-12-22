using System;
using System.Collections.Generic;
using System.Linq;
using Minnow.LiveCatch;
using V = System.Numerics.Vector2;

namespace Minnow
{
    // Plain C# checks. Unity's Edit Mode tests and Tools/LiveCatch both run this same list.
    public static class TankChecks
    {
        const int Hz = TankState.Hz; // Ticks per second.
        static void Check(bool ok, string why) { if (!ok) throw new Exception(why); }

        // A run plus helpers that place crew by hand, so a check does not depend on walking.
        sealed class Bench
        {
            public readonly TankTrial Trial;
            public TankState S => Trial.State;
            int seq;                       // Shared, always rising request number.
            public Bench(int lots = 6, int seated = 3, int rank = 0, int crew = 2)
            {
                Trial = new TankTrial(1, lots, seated, rank);
                for (int i = 1; i <= crew; i++) Check(Trial.Join((ulong)i) == i - 1, "join");
            }
            public Answer Do(int player, V stand, Verb verb, int arg = 0)
            {
                S.Crew[player - 1].Position = stand;
                Check(Trial.Act((ulong)player, 1, ++seq, verb, arg), "request accepted");
                return S.Crew[player - 1].Last;
            }
            public void Run(int ticks) { for (int i = 0; i < ticks; i++) Trial.Step(); }
        }
        // Standing places within reach of each job, metres.
        static readonly V ByPot = new V(1.9f, 11), ByTank = new V(.6f, 20), ByLanding = new V(0, 10.5f),
            ByPanel = new V(-2.3f, 22.5f), ByValve = new V(3.2f, 22.5f);

        public static IEnumerable<(string Name, Action Run)> All()
        {
            yield return ("Outage limits at every backup rank", Limits);
            yield return ("A lost grade never returns or halves twice", Once);
            yield return ("Blocked return: pump turns, water does not", Blocked);
            yield return ("Two faults at once and an empty tank", TwoFaults);
            yield return ("Backup is finite across switching", Finite);
            yield return ("Short outages: gradual recovery", ShortOutages);
            yield return ("New arrival gets its own clock", Arrival);
            yield return ("Moving a basket does not reset its clock", Moving);
            yield return ("Full tank, last place and retry", LastPlace);
            yield return ("Refusals change nothing", Refusals);
            yield return ("Carrier disconnects", Disconnect);
            yield return ("Weight is counted once", Weight);
            yield return ("Ten power units and the bilge request", Power);
            yield return ("Guest copy, late and damaged packets", Packets);
            yield return ("Routes, walls and the port walk", Routes);
            yield return ("Two crew walk a basket from pot to tank", WalkTheJob);
            yield return ("Six random crew, 40 runs", Fuzz);
            yield return ("Trace columns", Trace);
        }

        // Runs one outage and returns the grade left on the first basket.
        static int Outage(int ticks, int rank)
        {
            var b = new Bench(4, 4, rank);
            b.Trial.TripTank(ticks);
            b.Run(ticks + 5 * Hz);
            Check(b.S.Powered, "power came back");
            Check(b.S.Lots.All(l => l.Grade == b.S.Lots[0].Grade), "baskets agree");
            return b.S.Lots[0].Grade;
        }
        static void Limits()
        {
            // The assignment's table: seconds without main power, rank, percent left.
            foreach (var c in new[] { (59, 0, 100), (60, 0, 50), (61, 0, 50), (74, 1, 100), (75, 1, 50), (119, 4, 100), (120, 4, 50) })
                Check(Outage(c.Item1 * Hz, c.Item2) == c.Item3, $"{c.Item1} s at rank {c.Item2}");
            for (int rank = 0; rank <= 4; rank++)
            {
                int edge = TankState.Limit + rank * TankState.ReservePerRank;
                Check(Outage(edge - 1, rank) == 100, "one tick early, rank " + rank);
                Check(Outage(edge, rank) == 50, "exact tick, rank " + rank);
                Check(Outage(edge + 1, rank) == 50, "one tick late, rank " + rank);
            }
        }
        static void Once()
        {
            var b = new Bench(4, 4);
            b.Trial.TripTank(60 * Hz); b.Run(60 * Hz);
            int at = b.S.Lots[0].HalvedAt; // Tick of the only downgrade.
            Check(at == 60 * Hz && b.S.Lots[0].Cents == 12500 && b.S.Lots[0].BaseCents == 25000, "half once");
            b.Run(10 * Hz);
            b.Trial.TripTank(90 * Hz); b.Run(100 * Hz);
            b.Do(1, ByTank, Verb.Unlatch); b.Do(1, ByTank, Verb.Lift); b.Do(1, ByTank, Verb.Seat); b.Do(1, ByTank, Verb.Latch);
            b.Run(100 * Hz);
            Check(b.S.Lots[0].HalvedAt == at && b.S.Lots[0].Cents == 12500, "second outage and reseat");
            Check(new Lot { BaseCents = 25001, HalvedAt = 1 }.Cents == 12501, "half cent rounds up");
        }
        static void Blocked()
        {
            var b = new Bench(4, 4, 4);
            b.Trial.BlockReturn();
            Check(b.S.Powered && b.S.Turning && b.S.Flow == FlowSource.None, "powered but still");
            b.Run(59 * Hz);
            Check(b.S.Reserve == 60 * Hz, "backup is for lost power only");
            Check(b.S.Remaining == Hz, "one second left");
            Check(b.Do(1, ByPanel, Verb.SwitchOff, 5) == Answer.Done && b.Do(1, ByPanel, Verb.SwitchOn, 5) == Answer.Done &&
                b.S.Flow == FlowSource.None, "the breaker does not clear a pipe");
            Check(b.Do(1, ByValve, Verb.ClearReturn) == Answer.Done && b.S.Flow == FlowSource.Main, "cleared");
            b.Run(1);
            Check(b.S.Lots.All(l => l.Grade == 100 && l.NoFlow == 59 * Hz - 1) && b.S.Remaining == -1, "saved");
        }
        static void TwoFaults()
        {
            var b = new Bench(4, 4, 1);
            b.Trial.TripTank(20 * Hz); b.Trial.BlockReturn();
            b.Run(20 * Hz);
            Check(b.S.Powered && b.S.Flow == FlowSource.None && b.S.Reserve == 0, "power back, pipe still blocked");
            b.Run(40 * Hz - 1);
            Check(b.S.Lots[0].Grade == 100, "one tick early");
            b.Run(1);
            Check(b.S.Lots[0].Grade == 50, "no flow from the first tick");
            var empty = new Bench(6, 0);
            empty.Trial.TripTank(); empty.Run(200 * Hz);
            Check(empty.S.Remaining == -1 && empty.S.Lots.All(l => l.Grade == 100), "nothing in the tank to lose");
        }
        static void Finite()
        {
            var b = new Bench(4, 4, 1);
            for (int i = 0; i < 3; i++) { b.Trial.TripTank(5 * Hz); b.Run(10 * Hz); }
            Check(b.S.Reserve == 0 && b.S.Lots[0].NoFlow == 0, "15 s backup covers three 5 s outages");
            b.Trial.TripTank(5 * Hz); b.Run(5 * Hz);
            Check(b.S.Lots[0].NoFlow == 5 * Hz, "nothing left for the fourth");
        }
        // Grade left after a list of { seconds off, seconds on } pairs.
        public static int Pattern(params (int Off, int On)[] pattern)
        {
            var b = new Bench(4, 4);
            foreach (var p in pattern) { b.Trial.TripTank(p.Off * Hz); b.Run((p.Off + p.On) * Hz); }
            return b.S.Lots[0].Grade;
        }
        static void ShortOutages()
        {
            Check(Pattern((35, 5), (25, 1)) == 100, "35 off, 5 on, 25 off peaks at 55 s");
            Check(Pattern((35, 5), (30, 1)) == 50, "35 off, 5 on, 30 off reaches 60 s");
            Check(Pattern((59, 1), (59, 1)) == 50, "one second of water does not save a second long outage");
            Check(Pattern((59, 59), (59, 1)) == 100, "equal time with water recovers fully");
            var b = new Bench(4, 4);
            b.Trial.TripTank(10 * Hz); b.Run(14 * Hz);
            Check(b.S.Lots[0].NoFlow == 6 * Hz, "10 s off, 4 s on leaves 6 s");
            b.Run(20 * Hz);
            Check(b.S.Lots[0].NoFlow == 0, "never below zero");
        }
        static void Arrival()
        {
            var b = new Bench(5, 3);
            b.Trial.TripTank(); b.Run(40 * Hz);
            Check(b.Do(1, ByPot, Verb.Take, 3) == Answer.Done && b.Do(1, ByTank, Verb.Seat, 3) == Answer.Done &&
                b.Do(1, ByTank, Verb.Latch, 3) == Answer.Done, "load during the outage");
            b.Run(20 * Hz);
            Check(b.S.Lots[0].Grade == 50 && b.S.Lots[3].Grade == 100 && b.S.Lots[3].NoFlow == 20 * Hz, "separate clocks");
            b.Run(40 * Hz);
            Check(b.S.Lots[3].HalvedAt == 100 * Hz, "its own 60 s");
        }
        static void Moving()
        {
            var b = new Bench(4, 4);
            b.Trial.TripTank(); b.Run(30 * Hz);
            b.Do(1, ByTank, Verb.Unlatch, 2); b.Do(1, ByTank, Verb.Lift, 2);
            b.Run(10 * Hz);
            Check(b.S.Lots[2].NoFlow == 40 * Hz, "out of the tank is still without water");
            b.Do(1, ByTank, Verb.Seat, 2); b.Do(1, ByTank, Verb.Latch, 2);
            b.Run(20 * Hz);
            Check(b.S.Lots[2].HalvedAt == 60 * Hz, "same clock after reseating");
            var open = new Bench(4, 4); // A seated basket with an open latch has no water port.
            open.Do(1, ByTank, Verb.Unlatch, 0); open.Run(60 * Hz);
            Check(open.S.Flow == FlowSource.Main && open.S.Lots[0].Grade == 50 && open.S.Lots[1].Grade == 100, "open latch");
        }
        static void LastPlace()
        {
            var b = new Bench(6, 3);
            Check(b.Do(1, ByPot, Verb.Take, 3) == Answer.Done, "first player gets the last place");
            Check(b.Do(2, ByPot + new V(0, 1), Verb.Take, 4) == Answer.TankFull && b.S.Lots[4].Place == Place.Pot, "second keeps it in the pot");
            Check(b.Do(1, ByTank, Verb.Seat, 0) == Answer.SlotTaken && b.S.CarriedBy(0) == 3, "still in hand");
            Check(b.Do(1, ByTank, Verb.Seat, 3) == Answer.Done && b.Do(1, ByTank, Verb.Latch, 3) == Answer.Done, "seated");
            // The reply was lost, so the same request arrives again.
            int again = b.S.Crew[0].LastSeq;
            string before = Print(b.S);
            Check(!b.Trial.Act(1, 1, again, Verb.Latch, 3) && b.S.Crew[0].Last == Answer.Done && Print(b.S) == before, "repeat is harmless");
            Check(b.Do(1, ByTank, Verb.Unlatch, 0) == Answer.Done && b.Do(1, ByTank, Verb.Lift, 0) == Answer.Done, "lift one out");
            Check(b.Do(2, ByPot, Verb.Take, 4) == Answer.TankFull, "a carried basket still holds its place");
            Check(b.Do(1, ByLanding, Verb.Land) == Answer.Done && b.Do(2, ByPot, Verb.Take, 4) == Answer.Done, "retry works");
            Check(b.Do(1, ByLanding, Verb.Land) == Answer.HandsEmpty, "landed once");
        }
        static void Refusals()
        {
            var b = new Bench(4, 4);
            string before = Print(b.S);
            Check(b.Do(1, ByTank, Verb.Lift, 0) == Answer.LatchShut, "latch");
            Check(b.Do(1, ByPot, Verb.Unlatch, 0) == Answer.TooFar, "reach");
            Check(b.Do(1, new V(1.3f, 18.5f), Verb.Unlatch, 0) == Answer.TooFar, "through the wall");
            Check(b.Do(1, ByTank, Verb.Seat, 0) == Answer.HandsEmpty, "empty hands");
            Check(b.Do(1, ByTank, Verb.Unlatch, 9) == Answer.NothingThere && b.Do(1, ByPot, Verb.Take, -1) == Answer.NothingThere, "bad number");
            Check(b.Do(1, ByPanel, Verb.SwitchOn, 40) == Answer.NothingThere && b.Do(1, ByPot, (Verb)99) == Answer.NothingThere, "bad verb");
            Check(Print(b.S) == before, "a refusal changed something");
            Check(!b.Trial.Act(9, 1, 1, Verb.Unlatch, 0) && !b.Trial.Act(1, 2, 999, Verb.Unlatch, 0), "stranger or old run");
            Check(!b.Trial.Drive(1, 1, 1, new V(float.NaN, 0), 0) && !b.Trial.Drive(1, 1, 1, new V(9, 0), 0) &&
                !b.Trial.Drive(1, 1, 1, V.Zero, float.NaN), "bad walking command");
        }
        static void Disconnect()
        {
            var b = new Bench(4, 4);
            b.Trial.TripTank(); b.Run(50 * Hz);
            b.Do(1, ByTank, Verb.Unlatch, 1); b.Do(1, ByTank, Verb.Lift, 1);
            b.Trial.Leave(1);
            Check(b.S.Lots[1].Place == Place.Deck && b.S.Lots[1].Position == ByTank, "set down where they stood");
            b.Run(9 * Hz + Hz - 1);
            Check(b.Trial.Join(7) == 0 && b.S.Lots[1].Grade == 100, "rejoin one tick early");
            b.Run(1);
            Check(b.S.Lots[1].HalvedAt == 60 * Hz, "rejoining did not help");
            Check(b.Do(2, ByTank, Verb.PickUp, 1) == Answer.Done, "someone else can finish");
        }
        static void Weight()
        {
            var b = new Bench(5, 3);
            var start = b.S.Weight();
            Check(Math.Abs(start.Kg - (2000 + 5 * 108)) < 1e-9, "starting weight");
            b.Do(1, ByPot, Verb.Take, 3); Check(b.S.Weight().Kg == start.Kg, "carried");
            b.Do(1, ByLanding, Verb.SetDown); Check(b.S.Weight().Kg == start.Kg, "on deck");
            b.Do(1, ByLanding, Verb.PickUp, 3); b.Do(1, ByTank, Verb.Seat, 3); Check(b.S.Weight().Kg == start.Kg, "seated");
            Check(b.S.Weight().KgF > start.KgF && b.S.Weight().KgS < start.KgS, "weight moved forward and inboard");
            var full = b.S.Weight();
            b.Trial.TripTank(); b.Run(5 * Hz); Check(b.S.Weight() == full, "lost flow leaves the water aboard");
            b.Do(1, ByTank, Verb.Lift, 3); b.Do(1, ByLanding, Verb.Land);
            Check(Math.Abs(b.S.Weight().Kg - (start.Kg - 108)) < 1e-9, "ashore");
        }
        static void Power()
        {
            var b = new Bench(4, 4);
            Check(b.S.Used == 10, "ten of ten");
            int cutter = 2, tank = 5, bilge = 6; // Circuit numbers: the bit positions in Load.
            Check(b.Do(1, ByPanel, Verb.SwitchOn, bilge) == Answer.Waiting && b.S.Used == 10 && b.S.Powered, "bilge waits");
            b.Run(3 * Hz);
            b.Do(1, ByPanel, Verb.SwitchOff, cutter);
            Check((b.S.On & Load.Bilge) != 0 && b.S.Used == 10 && b.S.Cut == 3 * Hz, "bilge runs, batch kept");
            Check(b.Do(1, ByPanel, Verb.SwitchOn, cutter) == Answer.Waiting, "cutter waits its turn");
            b.Do(1, ByPanel, Verb.HeatBrake);
            Check(b.S.HeatToBrake && b.S.Used == 10, "moving heat frees no units");
            b.Do(1, ByPanel, Verb.SwitchOff, bilge); b.Run(5 * Hz);
            Check(b.S.Cut == TankState.CutTicks && b.S.Powered, "batch finishes");
            b.Do(1, ByPanel, Verb.SwitchOn, bilge); b.Do(1, ByPanel, Verb.SwitchOff, tank);
            Check(b.S.Flow == FlowSource.None && b.Do(1, ByPanel, Verb.SwitchOn, tank) == Answer.Waiting, "tank gave up its units");
        }
        static void Packets()
        {
            var b = new Bench(6, 3, 2);
            var guest = new TankState();
            byte[] old = b.S.Encode(); // First packet, delivered late below.
            b.Do(1, ByPot, Verb.Take, 3); b.Trial.TripTank(); b.Trial.BlockReturn(); b.Do(2, ByPanel, Verb.HeatBrake);
            b.Run(61 * Hz);
            byte[] data = b.S.Encode();
            Check(data.Length == 339, "packet size " + data.Length);
            guest = guest.Read(data);
            Check(guest != null && Print(guest) == Print(b.S) && guest.Remaining == b.S.Remaining && guest.Flow == b.S.Flow, "guest matches");
            Check(guest.Read(data) == null && guest.Read(old) == null && guest.Read(null) == null && guest.Read(new byte[5]) == null, "repeat, late, short");
            var bad = (byte[])data.Clone(); bad[bad.Length - 32 + 17] = 77; bad[4]++; // Impossible place.
            Check(guest.Read(bad) == null, "damaged");
            Check(guest.Read(new TankTrial(2).State.Encode()).Epoch == 2, "new run replaces the old");
            var edge = new Bench(); // A player at the very edge of reach, and a call on the first tick.
            Check(edge.Do(1, new V(1.941581f, 12.218421f), Verb.Take, 3) == Answer.Done, "host reaches the pot");
            Check(TankState.Near(new TankState().Read(edge.S.Encode()).Crew[0].Position, TankState.Pot), "guest reaches the pot");
            edge.Do(1, ByPot, Verb.CallHold);
            Check(new TankState().Read(edge.S.Encode())?.CallAt > 0, "a call on tick 0 is seen");
        }
        static void Routes()
        {
            foreach (float radius in new[] { TankTrial.Body, .45f }) // .45 leaves room for a basket trolley.
            {
                var seen = Flood(new V(0, 14), radius);
                foreach (var goal in new[] { TankState.Pot, TankState.Landing, TankState.Panel, TankState.Valve,
                    TankState.Slot(0), TankState.Slot(1), TankState.Slot(2), TankState.Slot(3) })
                    Check(seen.Any(p => TankState.Near(p, goal)), $"reach {goal} at {radius}");
                Check(seen.Any(p => p.X < -3.3f && p.Y > 26), "port walk open to the bow");
            }
        }
        // Every open deck point reachable on foot, on a 10 cm grid.
        static HashSet<V> Flood(V from, float radius)
        {
            var seen = new HashSet<V>(); var next = new Queue<(int X, int Y)>(); var done = new HashSet<(int, int)>();
            next.Enqueue(((int)MathF.Round(from.X * 10), (int)MathF.Round(from.Y * 10)));
            while (next.Count > 0)
            {
                var c = next.Dequeue();
                var p = new V(c.X * .1f, c.Y * .1f);
                if (!done.Add(c) || !TankTrial.Open(p, radius)) continue;
                seen.Add(p);
                next.Enqueue((c.X + 1, c.Y)); next.Enqueue((c.X - 1, c.Y)); next.Enqueue((c.X, c.Y + 1)); next.Enqueue((c.X, c.Y - 1));
            }
            return seen;
        }
        // Real walking commands only. Returns seconds from the pot to a latched basket.
        public static float WalkSeconds()
        {
            var b = new Bench(6, 3, 0, 2);
            int seq = 10000, start; // Walking command number, and the tick the lot was taken.
            void Go(V goal)
            {
                for (int i = 0; i < 1500 && V.Distance(b.S.Crew[0].Position, goal) > .12f; i++)
                {
                    V d = goal - b.S.Crew[0].Position;
                    b.Trial.Drive(1, 1, ++seq, new V(0, 1), MathF.Atan2(d.X, d.Y));
                    b.Trial.Step();
                }
                Check(V.Distance(b.S.Crew[0].Position, goal) <= .12f, "walked to " + goal);
            }
            void Use(bool alt, float ahead, Verb expect) // ahead = how far away the player looks, metres
            {
                var hint = b.S.Suggest(0, alt, ahead); // The same prompt a player sees.
                Check(hint.Verb == expect, $"prompt {hint.Verb}, expected {expect}");
                b.Trial.Act(1, 1, ++seq, hint.Verb, hint.Arg);
                Check(b.S.Crew[0].Last == Answer.Done, expect + " " + b.S.Crew[0].Last);
            }
            Go(new V(.2f, 13)); Go(ByPot); start = b.S.Tick; Use(false, 1.5f, Verb.Take);
            Go(new V(.2f, 11.5f)); // Around the second crew member, who stands in the way.
            Go(new V(-.6f, 17.5f)); Go(new V(-.6f, 19.6f)); Go(new V(.55f, 20.3f));
            b.Trial.Drive(1, 1, ++seq, V.Zero, MathF.PI / 2); b.Trial.Step(); // Turn to face the tank.
            Use(false, 1.55f, Verb.Seat); Use(false, 1.55f, Verb.Latch);
            Check(b.S.Suggest(0, false, .75f) == (Verb.Unlatch, 2), "looking down picks the near slot");
            Check(b.S.InSlot(3) == 3 && b.S.Wet(b.S.Lots[3]), "in the water loop");
            return (b.S.Tick - start) / (float)Hz;
        }
        static void WalkTheJob() => Check(WalkSeconds() < 20, "a load takes under 20 s");

        static void Fuzz()
        {
            for (int seed = 0; seed < 40; seed++)
            {
                var rng = new Random(seed);
                var t = new TankTrial(1, 6, rng.Next(5), rng.Next(5));
                var s = t.State;
                var guest = new TankState();
                var half = new int[6];      // First downgrade tick seen for each lot.
                var landed = new bool[6];   // Lots already ashore.
                var ids = new ulong[6];     // Player in each script slot, 0 = away.
                ulong nextId = 1; int seq = 0;
                double weight = s.Weight().Kg;
                V[] spots = { ByPot, ByTank, ByLanding, ByPanel, ByValve };
                for (int tick = 0; tick < 9000; tick++)
                {
                    int who = rng.Next(6);
                    if (ids[who] == 0) { if (t.Join(nextId) >= 0) ids[who] = nextId; nextId++; }
                    else if (rng.Next(400) == 0) { t.Leave(ids[who]); ids[who] = 0; }
                    else
                    {
                        int seat = s.Find(ids[who]);
                        s.Crew[seat].Position = spots[rng.Next(spots.Length)];
                        s.Crew[seat].Yaw = (float)(rng.NextDouble() * 6 - 3);
                        var pick = rng.Next(3) == 0 ? ((Verb)rng.Next(16), rng.Next(-1, 7)) : s.Suggest(seat, rng.Next(3) == 0, .5f + (float)rng.NextDouble() * 1.7f);
                        t.Act(ids[who], 1, ++seq, pick.Item1, pick.Item2);
                        if (rng.Next(4) == 0) Check(!t.Act(ids[who], 1, seq, Verb.Land, 0), "duplicate accepted");
                    }
                    if (rng.Next(1500) == 0) t.TripTank(rng.Next(6000));
                    if (rng.Next(3000) == 0) t.BlockReturn();
                    t.Step();
                    Check(s.Used <= TankState.Capacity && (s.On & ~s.Want) == 0 && s.Aboard <= TankState.Slots, "limits");
                    Check(s.Lots.Where(l => l.Place == Place.Seated).GroupBy(l => l.Where).All(g => g.Count() == 1), "one basket per slot");
                    Check(s.Lots.Where(l => l.Place == Place.Carried).GroupBy(l => l.Where).All(g => g.Count() == 1 && s.Crew[g.Key].Id != 0), "one basket per person");
                    double ashore = 0;
                    for (int i = 0; i < 6; i++)
                    {
                        var l = s.Lots[i];
                        Check(l.Operation == 256 + i + 1 && l.BaseCents == TankTrial.TestCents, "identity");
                        if (half[i] == 0) half[i] = l.HalvedAt;
                        Check(l.HalvedAt == half[i], "second downgrade");
                        Check(!landed[i] || l.Place == Place.Landed, "came back from shore");
                        landed[i] = l.Place == Place.Landed;
                        if (landed[i]) ashore += 108;
                    }
                    Check(Math.Abs(s.Weight().Kg + ashore - weight) < 1e-6, "weight");
                    if (rng.Next(3) == 0) { guest = guest.Read(s.Encode()); Check(guest != null && Print(guest) == Print(s), "guest"); }
                }
            }
        }
        // Decision state as text, for comparing two copies. Positions are left out because packets round them.
        static string Print(TankState s) => $"{s.Epoch} {s.Reserve} {(int)s.On} {s.Blocked} {s.HeatToBrake} {s.Cut}|" +
            string.Join("|", s.Lots.Select(l => $"{l.Operation} {l.Place} {l.Where} {l.Latched} {l.Accepted} {l.NoFlow} {l.HalvedAt} {l.Cents}"));

        static void Trace()
        {
            var rows = Drill(1, 60).Rows;
            Check(rows[0].Split(',').Length == 19 && rows.All(r => r.Split(',').Length == 19), "19 columns");
            Check(rows.Count(r => r.Contains(",grade,")) == 4, "four baskets drop once each");
        }
        // White Shelf combined emergency: full tank, ten units in use, then a bilge request at 5 s.
        // response 0 pauses the cutter, 1 pauses the tank for `seconds`, 2 ends heat instead.
        public static TankTrace Drill(int response, int seconds) => Drill(response, seconds, out _);
        public static TankTrace Drill(int response, int seconds, out TankState end)
        {
            var b = new Bench(4, 4);
            var log = new TankTrace();
            int[] circuit = { 2, 5, 4 }; // Circuit switched off by each response: cutter, tank, heat.
            void Run(int ticks) { for (int i = 0; i < ticks; i++) { log.Note(b.S); b.Trial.Step(); } log.Note(b.S); }
            Run(5 * Hz);
            b.Do(1, ByPanel, Verb.SwitchOn, 6); log.Note(b.S);
            b.Do(1, ByPanel, Verb.SwitchOff, circuit[response]); Run(seconds * Hz);
            b.Do(1, ByPanel, Verb.SwitchOff, 6);
            b.Do(1, ByPanel, Verb.SwitchOn, circuit[response]); Run((85 - seconds) * Hz);
            end = b.S;
            return log;
        }
    }
}
