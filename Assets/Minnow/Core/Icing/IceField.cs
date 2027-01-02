using System;

namespace Minnow.Icing
{
    // One fixed surface that collects ice. This is the static description only.
    public struct Patch
    {
        public string Id;            // stable name. The first two letters are its WS-01 zone
        public double F, S, U,       // m, where its ice sits
            Area,                    // m^2 exposed
            NS, NF,                  // unit direction the face points, starboard and forward
            Up,                      // 0..1, extra catch because part of it faces the sky
            Open,                    // 0..1, how little the rest of the boat shelters it
            DS, DF,                  // direction broken ice slides once it lands
            Glide;                   // m it slides to clear the structure
        public bool Powered;         // powered deck gear, the only kind the Heat Trace talent helps
        public string Zone => Id.Substring(0, 2);
    }

    // A piece or heap of broken ice lying on deck.
    public struct Chunk
    {
        public int Grams;            // 0 means the slot is free
        public byte From;            // patch index it came off, kept so every kilogram stays traceable
        public double S, F,          // m, position on deck
            VS, VF,                  // m/s
            Glide;                   // m still to slide clear of the structure it fell from
    }

    // Where ice forms on one boat, and the deck its broken pieces slide over. Metres, as in Patch.
    public delegate void Clearing(ref double s, ref double f); // moves a loose piece out of anything solid
    public sealed class IcePlan
    {
        public Patch[] Patches;          // surfaces that collect ice
        public int Brake = -1, Pot = -1, // the heated crane brake and the swinging pot, or -1 on a boat without them
            Bite = IceField.Bite;        // g broken by one good strike
        public double Stern, Bow, Sill;  // m, furthest aft and forward a piece can lie, and how far inboard the sill holds it
        public Func<double, double> Half; // m, deck half width at a station F
        public Clearing Eject;
        public static readonly IcePlan WhiteShelf = new IcePlan { Patches = IceField.Patches, Brake = IceField.Brake, Pot = IceField.Pot,
            Stern = IceDeck.Stern, Bow = IceDeck.Bow - 1, Sill = IceDeck.Sill, Half = IceDeck.Half, Eject = IceDeck.Eject };
    }

    public enum Hit : byte { None, Broke, Bare, Choked }

    // Owns every gram of ice: attached -> cracked -> loose on deck -> over the side, or melted -> drained.
    // Whole grams, so the books balance exactly.
    public sealed class IceField
    {
        public const int
            Bite = 5000,             // g broken by one good strike
            Skin = 200,              // less than this many g counts as bare metal
            Slots = 40,              // most separate heaps on deck
            FallTicks = 20;          // ticks between the crack and the ice landing
        public const double
            Dt = .02,                // s per tick
            Stick = .14, Drag = .10, // friction of ice on wet steel, at rest and moving
            HeatGrams = 600;         // g melted per second by the two-unit heater

        static Patch P(string id, double f, double s, double u, double area, double ns, double nf, double open,
            double up = 0, double ds = 0, double df = 0, double glide = 0, bool powered = false) => new Patch
            { Id = id, F = f, S = s, U = u, Area = area, NS = ns, NF = nf, Open = open, Up = up, DS = ds, DF = df, Glide = glide, Powered = powered };

        // The SR, PR, RK and BR groups average out to exactly the WS-01 zone positions.
        public static readonly Patch[] Patches =
        {
            P("SR1", 7.4, 4.5, 1.1, 3, 1, 0, 1), P("SR2", 9.4, 4.5, 1.1, 3, 1, 0, 1),
            P("SR3", 12.6, 4.5, 1.1, 3, 1, 0, 1), P("SR4", 14.6, 4.5, 1.1, 3, 1, 0, 1),
            P("PR1", 7.4, -4.5, 1.1, 3, -1, 0, 1), P("PR2", 9.4, -4.5, 1.1, 3, -1, 0, 1),
            P("PR3", 12.6, -4.5, 1.1, 3, -1, 0, 1), P("PR4", 14.6, -4.5, 1.1, 3, -1, 0, 1),
            P("RK1", 4.7, 2.2, 2.8, 4, 1, 0, .8, ds: 1, glide: 1.6), P("RK2", 6.9, 2.2, 2.8, 4, 1, 0, .8, ds: 1, glide: 1.6),
            P("RK3", 8, 0, 2.8, 4, 0, 1, .6, df: 1, glide: .7), P("RK4", 3.6, 0, 2.8, 4, 0, -1, .6, df: -1, glide: .7),
            P("BR1", 11, 3.6, 1.5, 2, 1, 0, .8, df: -1, glide: 1.5, powered: true),
            P("HT1", 19, 2, 2.6, 3, .7, 0, .7, .2, df: -1, glide: .7), P("HT2", 19, -2, 2.6, 3, -.7, 0, .7, .2, df: -1, glide: .7),
            P("BW1", 28, 3.4, 1.2, 5, .7, .7, 1), P("BW2", 28, -3.4, 1.2, 5, -.7, .7, 1),
            P("PT1", 11, 3.4, 1.3, 5, 1, 0, .8, df: 1, glide: 1.7),
        };
        public static readonly int Count = Patches.Length;
        public static readonly int Brake = Index("BR1"), Pot = Index("PT1");
        public static readonly string[] Zones = { "SR", "PR", "RK", "BR", "HT", "BW", "PT" };
        public static int Index(string id) => Array.FindIndex(Patches, p => p.Id == id);

        public readonly IcePlan Plan;    // the boat this ice is on
        public readonly int[]
            Attached,                    // g frozen on
            Cracked,                     // g broken but still falling. Same height, same weight
            Fall,                        // ticks until the cracked ice lands
            Revision,                    // goes up on every accepted strike, so one piece cannot be broken twice
            Removed;                     // g gone over the side, by where it started
        public readonly Chunk[] Loose = new Chunk[Slots];
        public int Started,              // g placed when the run began
            Deposited,                   // g frozen on since
            Water,                       // g of meltwater still aboard beside the brake
            Melted,                      // g melted in total
            Drained;                     // g of meltwater that has left through the drain
        public double PotS = 3.4, PotF = 11, PotU = 1.3;       // m, where the pot actually is
        public double LoadS = 3.4, LoadF = 11, LoadU = 1.3;    // m, where its weight acts: the crane head while it hangs
        public bool PotGone;                                   // the crew cut it away
        readonly double[] due;                                 // fraction of a gram waiting to freeze on
        double melt;                                           // fraction of a gram waiting to melt
        int tick;

        public IceField(IcePlan plan = null)
        {
            Plan = plan ?? IcePlan.WhiteShelf;
            int n = Plan.Patches.Length;
            Attached = new int[n]; Cracked = new int[n]; Fall = new int[n]; Revision = new int[n]; Removed = new int[n]; due = new double[n];
        }

        public void Place(int patch, int grams) { Attached[patch] += grams; Started += grams; }

        // Position of the ice on a patch, metres.
        public void Where(int i, out double s, out double f, out double u)
        {
            s = Plan.Patches[i].S; f = Plan.Patches[i].F; u = Plan.Patches[i].U;
            if (i == Plan.Pot) { s = PotS; f = PotF; u = PotU; }
        }

        // This patch's ice falls straight into the sea, so it needs no landing slot. A swinging pot may come back inboard first.
        static bool Outboard(IcePlan plan, int i) => i != plan.Pot && Math.Abs(plan.Patches[i].S) >= plan.Half(plan.Patches[i].F);
        // No room on deck for ice from patch i. cracked: g still falling off each patch. loose: heaps on deck.
        public static bool Full(IcePlan plan, int i, int[] cracked, Chunk[] loose)
        {
            if (Outboard(plan, i)) return false;
            int free = 0;                                      // slots left once everything still falling has landed
            foreach (var c in loose) if (c.Grams == 0) free++;
            for (int k = 0; k < cracked.Length; k++) if (k != i && cracked[k] > 0 && !Outboard(plan, k)) free--;
            return free <= 0;
        }

        // One mallet strike. most limits the grams, 0 for this boat's usual bite. Only the WS-01 table check uses another value.
        public Hit Strike(int i, int most = 0)
        {
            if (most == 0) most = Plan.Bite;
            if (Attached[i] < Skin) return Hit.Bare;
            if (Full(Plan, i, Cracked, Loose)) return Hit.Choked;
            int g = Math.Min(most, Attached[i]);               // g coming off
            if (Attached[i] - g < Skin) g = Attached[i];
            Attached[i] -= g;
            if (Cracked[i] == 0) Fall[i] = FallTicks;
            Cracked[i] += g;
            Revision[i]++;
            return Hit.Broke;
        }

        void Land(int i)
        {
            Where(i, out double s, out double f, out _);
            int g = Cracked[i];
            Cracked[i] = 0;
            if (Math.Abs(s) >= Plan.Half(f)) { Removed[i] += g; return; }   // knocked off a pot hanging outboard
            for (int k = 0; k < Slots; k++)
                if (Loose[k].Grams == 0)
                {
                    Loose[k] = new Chunk { Grams = g, From = (byte)i, S = s, F = f, Glide = Plan.Patches[i].Glide };
                    return;
                }
            throw new InvalidOperationException("no slot for falling ice");
        }

        // Ice growth. reduce is the fraction Heat Trace takes off powered gear, 0 unless it applies.
        public void Grow(in IceWeather w, double heading, double speed, double reduce = 0)
        {
            for (int i = 0; i < Attached.Length; i++)
            {
                if (i == Plan.Pot && PotGone) continue;
                due[i] += w.Deposit(Plan.Patches[i], heading, speed) * Dt * (Plan.Patches[i].Powered ? 1 - reduce : 1);
                int g = (int)due[i];
                due[i] -= g; Attached[i] += g; Deposited += g;
            }
        }

        // Heater on the brake. Water stays aboard until the drain takes it, and leaves only once.
        public void Warm(bool on)
        {
            if (on)
            {
                melt += HeatGrams * Dt;
                int g = Math.Min((int)melt, Attached[Plan.Brake]);
                melt -= (int)melt;
                Attached[Plan.Brake] -= g; Water += g; Melted += g;
            }
            int run = Math.Min(Water, Water / 250 + 1);        // g draining this tick, about five seconds to empty
            Water -= run; Drained += run;
        }

        // A pusher blade at (s, f) facing (ds, df) and moving forward carries any loose ice it touches.
        public void Push(double s, double f, double ds, double df, double speed)
        {
            for (int k = 0; k < Slots; k++)
            {
                ref Chunk c = ref Loose[k];
                if (c.Grams == 0 || c.Glide > 0) continue;
                double x = (c.S - s) * df - (c.F - f) * ds;    // m, along the blade
                double y = (c.S - s) * ds + (c.F - f) * df;    // m, ahead of the blade
                if (Math.Abs(x) > .65 || y < -.35 || y > .3) continue;
                c.S += ds * (.3 - y); c.F += df * (.3 - y);
                c.VS = ds * speed; c.VF = df * speed;
                if (Math.Abs(c.S) >= Plan.Half(c.F)) { Removed[c.From] += c.Grams; c = default; }
            }
        }

        // Falling and sliding. roll is rad, starboard down positive. pitch is rad, bow up positive.
        public void Step(double roll, double pitch)
        {
            tick++;
            double aS = 9.81 * Math.Sin(roll), aF = -9.81 * Math.Sin(pitch); // m/s^2 downhill
            for (int k = 0; k < Slots; k++)
            {
                ref Chunk c = ref Loose[k];
                if (c.Grams == 0) continue;
                if (c.Glide > 0)
                {
                    double d = Math.Min(c.Glide, .02);         // m this tick, 1 m/s
                    c.S += Plan.Patches[c.From].DS * d; c.F += Plan.Patches[c.From].DF * d; c.Glide -= d;
                    if (c.Glide < 1e-9) c.Glide = 0;
                    continue;
                }
                double v = Math.Sqrt(c.VS * c.VS + c.VF * c.VF); // m/s
                if (v < .02 && Math.Sqrt(aS * aS + aF * aF) < Stick * 9.81) { c.VS = c.VF = 0; }
                else
                {
                    c.VS += aS * Dt; c.VF += aF * Dt;
                    v = Math.Sqrt(c.VS * c.VS + c.VF * c.VF);
                    double keep = v < 1e-9 ? 0 : Math.Max(0, v - Drag * 9.81 * Dt) / v; // share of speed left after friction
                    c.VS *= keep; c.VF *= keep;
                    c.S += c.VS * Dt; c.F += c.VF * Dt;
                }
                double s0 = c.S, f0 = c.F;                       // m, where it slid to
                Plan.Eject(ref c.S, ref c.F);
                // A fitting in the way stops it. Otherwise it would gather speed against it and stay there long after the boat rolls back.
                if (c.S != s0) c.VS = 0;
                if (c.F != f0) c.VF = 0;
                // The sill holds sliding ice aboard. Only a pusher lifts it over.
                double edge = Plan.Half(c.F) - Plan.Sill;
                if (Math.Abs(c.S) > edge) { c.S = Math.Sign(c.S) * edge; c.VS = 0; }
                if (c.F < Plan.Stern || c.F > Plan.Bow) { c.F = Math.Min(Math.Max(c.F, Plan.Stern), Plan.Bow); c.VF = 0; }
            }
            // Last, so ice lands exactly below where it broke and only starts to slide on the next tick.
            for (int i = 0; i < Attached.Length; i++) if (Cracked[i] > 0 && --Fall[i] <= 0) Land(i);
            if (tick % 10 == 0) Merge();
        }

        // Pieces from the same patch lying together become one heap at their shared centre, which keeps every moment.
        void Merge()
        {
            for (int a = 0; a < Slots; a++)
                for (int b = a + 1; b < Slots; b++)
                {
                    ref Chunk p = ref Loose[a]; ref Chunk q = ref Loose[b];
                    if (p.Grams == 0 || q.Grams == 0 || p.From != q.From || p.Glide > 0 || q.Glide > 0) continue;
                    double ds = p.S - q.S, df = p.F - q.F;
                    if (ds * ds + df * df > .25) continue;
                    double t = q.Grams / (double)(p.Grams + q.Grams); // share of the joint heap that came from q
                    p.S += (q.S - p.S) * t; p.F += (q.F - p.F) * t;
                    p.VS += (q.VS - p.VS) * t; p.VF += (q.VF - p.VF) * t;
                    p.Grams += q.Grams; q = default;
                }
        }

        // Cutting the pot away takes its ice with it.
        public void Abandon()
        {
            PotGone = true;
            Removed[Plan.Pot] += Attached[Plan.Pot] + Cracked[Plan.Pot];
            Attached[Plan.Pot] = Cracked[Plan.Pot] = 0;
        }

        // Hands each ice load to its reader once, with a stable name. This is what the real hull would consume.
        public void Visit(Action<string, double, double, double, double> give)
        {
            for (int i = 0; i < Attached.Length; i++)
            {
                int g = Attached[i] + Cracked[i];
                if (g == 0) continue;
                if (i == Plan.Pot) give(Plan.Patches[i].Id, g * .001, LoadS, LoadF, LoadU);
                else give(Plan.Patches[i].Id, g * .001, Plan.Patches[i].S, Plan.Patches[i].F, Plan.Patches[i].U);
            }
            for (int k = 0; k < Slots; k++)
                if (Loose[k].Grams > 0) give("LOOSE" + k, Loose[k].Grams * .001, Loose[k].S, Loose[k].F, 0);
            if (Water > 0) give("MELT", Water * .001, Plan.Patches[Plan.Brake].S, Plan.Patches[Plan.Brake].F, 0);
        }
        public Mass Weigh()
        {
            var m = new Mass();
            Visit((id, kg, s, f, u) => m.Add(kg, s, f, u));
            return m;
        }

        public int LooseGrams(string zone = null)
        {
            int g = 0;
            foreach (var c in Loose) if (c.Grams > 0 && (zone == null || Plan.Patches[c.From].Zone == zone)) g += c.Grams;
            return g;
        }
        // Frozen on plus still falling, for one zone or the whole boat.
        public int FixedGrams(string zone = null) => Sum(Attached, zone) + Sum(Cracked, zone);
        public int RemovedGrams(string zone = null) => Sum(Removed, zone);
        int Sum(int[] list, string zone)
        {
            int g = 0;
            for (int i = 0; i < Attached.Length; i++) if (zone == null || Plan.Patches[i].Zone == zone) g += list[i];
            return g;
        }
        public int Aboard => FixedGrams() + LooseGrams() + Water;
        // Zero whenever every gram is accounted for.
        public int Imbalance => Started + Deposited - Aboard - RemovedGrams() - Drained;
    }
}
