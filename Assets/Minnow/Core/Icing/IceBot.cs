using System;
using System.Collections.Generic;

namespace Minnow.Icing
{
    public enum Job : byte { LandPot, HeatBrake, RunBeforeIt, Break, Sweep }

    // A scripted crew member for repeatable runs. It sees only the picture a real player gets and acts only
    // through the same inputs, so it can drive a seat in the portable checks and in the Unity scene.
    public sealed class IceBot
    {
        public readonly ulong Id;            // the seat it plays
        public readonly Queue<Job> Jobs;     // work in order. Break and Sweep never finish
        public readonly string[] Zones;      // zones to break, first one first
        public double WalkS, WalkF, Yaw;     // held inputs for this tick
        public bool Act;
        public Order? Ask;                   // one-off order for this tick, if any
        public int Arg, Rev;                 // its argument and patch revision
        public int AtHeap = -1;              // loose ice slot being pushed
        int target = -1;                     // patch being broken, kept so it does not dither between neighbours
        int wait;                            // ticks before another one-off order
        bool pushing;                        // blade is down and walking outboard
        List<int> path = new List<int>();    // grid cells still to walk
        double goalS = -99, goalF;           // m, where the path leads
        int plan;                            // ticks since the path was made
        const double Cell = .3;              // m, grid spacing for finding a way round things
        const int Wide = 33, Long = 105;     // cells across and along

        // The scripted plans used by both the portable checks and the Unity launcher. seat counts from 0.
        public static IceBot For(string plan, int seat, ulong id)
        {
            if (plan == "drill")
            {
                var jobs = new[] { new[] { Job.LandPot, Job.Break }, new[] { Job.HeatBrake, Job.Sweep }, new[] { Job.RunBeforeIt, Job.Break },
                    new[] { Job.Sweep }, new[] { Job.Break }, new[] { Job.Sweep } }; // one list per seat, two people are enough
                return new IceBot(id, jobs[seat % jobs.Length], seat == 4 ? new[] { "RK", "HT", "BW" } : new[] { "SR", "BR", "PT", "RK" });
            }
            string[] zones = plan == "wrong-side" ? new[] { "PR", "HT" } : plan == "high-first" ? new[] { "RK", "SR", "BR" } : new[] { "SR", "BR", "RK" };
            bool idle = plan == "no-action" || (plan == "break-only" && seat > 0);
            return new IceBot(id, idle ? new Job[0] : new[] { seat % 2 == 0 ? Job.Break : Job.Sweep }, zones);
        }
        public override string ToString() => $"seat {Id} patch {target} heap {AtHeap}"; // for run logs
        public IceBot(ulong id, IEnumerable<Job> jobs, params string[] zones) { Id = id; Jobs = new Queue<Job>(jobs); Zones = zones; }

        public void Think(IceFrame v)
        {
            WalkS = WalkF = 0; Act = false; Ask = null;
            int me = v.Find(Id);
            if (me < 0 || Jobs.Count == 0) return;
            if (wait > 0) wait--;
            var c = v.Crew[me];
            Job job = Jobs.Peek();
            if (job == Job.LandPot) { if (v.Pot != PotState.Hanging && c.At == Post.None) { Jobs.Dequeue(); return; } Land(v, c); }
            else if (job == Job.HeatBrake) HeatUp(v, c);
            else if (job == Job.RunBeforeIt) Steer(v, c);
            else if (job == Job.Break) BreakIce(v, c);
            else Sweep(v, c);
        }

        void Say(Order what, int arg = 0, int rev = 0)
        {
            if (wait > 0) return;
            Ask = what; Arg = arg; Rev = rev; wait = 12; // about a round trip, so an order is not repeated before its result is seen
        }
        bool Take(IceFrame v, in Hand c, Post p)
        {
            if (c.At == p) return true;
            if (c.At != Post.None) Say(Order.Use);
            else if (Go(c, IceTrial.PostS[(int)p], IceTrial.PostF[(int)p], .7)) Say(Order.Use);
            return false;
        }
        void Land(IceFrame v, in Hand c)
        {
            if (v.Pot != PotState.Hanging)
            {
                if (c.Call != Call.LoadSecured) Say(Order.Call, (int)Call.LoadSecured); else Say(Order.Use);
                return;
            }
            if (!Take(v, c, Post.Brake)) return;
            if (v.Across < 1) Act = true;
            else if (v.Held && v.Calm) Say(Order.Secure);
        }
        void HeatUp(IceFrame v, in Hand c)
        {
            if (v.Route == Heat.Brake) { if (c.At == Post.Panel) Say(Order.Use); else Jobs.Dequeue(); return; }
            if (Take(v, c, Post.Panel)) Say(Order.Route, (int)Heat.Brake);
        }
        void Steer(IceFrame v, in Hand c)
        {
            const double away = 250; // deg, running before a sea from 70
            double turn = Math.IEEERemainder(away - v.Helm, 360);
            if (Math.Abs(turn) < 3) { if (c.At == Post.Helm) Say(Order.Use); else Jobs.Dequeue(); return; }
            if (Take(v, c, Post.Helm)) WalkS = Math.Sign(turn);
        }
        bool Hold(IceFrame v, in Hand c, Tool kind)
        {
            if (c.Tool >= 0 && v.Tools[c.Tool].Kind == kind) return true;
            int best = -1; double near = 999; // closest free tool and its distance, m
            for (int i = 0; i < v.Tools.Length; i++)
            {
                double d = IceTrial.Far(c.S, c.F, v.Tools[i].S, v.Tools[i].F);
                if (v.Tools[i].Owner < 0 && v.Tools[i].Kind == kind && d < near) { near = d; best = i; }
            }
            // Stand closest to the wanted tool, since the host hands over the nearest one.
            if (best >= 0 && (Go(c, v.Tools[best].S, v.Tools[best].F, .12) || (near < .75 && Nearest(v, c) == best))) Say(Order.Use);
            return false;
        }
        static int Nearest(IceFrame v, in Hand c)
        {
            int best = -1; double near = 999; // m
            for (int i = 0; i < v.Tools.Length; i++)
            {
                double d = IceTrial.Far(c.S, c.F, v.Tools[i].S, v.Tools[i].F);
                if (v.Tools[i].Owner < 0 && d < near) { near = d; best = i; }
            }
            return best;
        }

        void BreakIce(IceFrame v, in Hand c)
        {
            if (!Hold(v, c, Tool.Mallet)) return;
            if (target < 0 || v.Attached[target] < IceField.Bite || Buried(v, target)) target = Pick(v, c);
            if (target < 0) return;
            double ps = IceField.Patches[target].S, pf = IceField.Patches[target].F; // m, ice position
            Stand(target, out double s, out double f);
            if (!Go(c, s, f, .25)) return;
            Yaw = Math.Atan2(ps - c.S, pf - c.F);
            if (v.Tick - c.StruckAt >= 40) Say(Order.Strike, target, v.Revision[target]);
        }
        // Thick ice in the wanted order first, then thin crust, so it does not run back for every fresh kilogram.
        int Pick(IceFrame v, in Hand c)
        {
            foreach (int least in new[] { 20000, IceField.Bite }) // g
                foreach (string zone in Zones)
                {
                    int best = -1; double near = 999; // best patch in this zone and its distance, m
                    for (int i = 0; i < IceField.Count; i++)
                    {
                        if (IceField.Patches[i].Zone != zone || v.Attached[i] < least || Buried(v, i)) continue;
                        if (i == IceField.Pot && v.Pot != PotState.Secured) continue;
                        double d = IceTrial.Far(c.S, c.F, IceField.Patches[i].S, IceField.Patches[i].F);
                        if (Taken(v, c, Tool.Mallet, IceField.Patches[i].S, IceField.Patches[i].F)) d += 20; // leave it to them unless nothing else is left
                        if (d < near) { near = d; best = i; }
                    }
                    if (best >= 0) return best;
                }
            return -1;
        }
        // True when someone else with the same tool is already closer to that spot.
        static bool Taken(IceFrame v, in Hand c, Tool kind, double s, double f)
        {
            double mine = IceTrial.Far(c.S, c.F, s, f); // m
            foreach (var o in v.Crew)
                if (o.Id != 0 && o.Id != c.Id && o.Tool >= 0 && v.Tools[o.Tool].Kind == kind && IceTrial.Far(o.S, o.F, s, f) < mine) return true;
            return false;
        }
        // Leaves a patch alone once a good heap lies below it, so the sweeper gets room.
        static bool Buried(IceFrame v, int patch)
        {
            int g = 0; // g from this patch still lying where it fell or slid to
            foreach (var h in v.Loose) if (h.Grams > 0 && h.From == patch) g += h.Grams;
            return g >= 40000 && Array.Exists(v.Crew, c => c.Id != 0 && c.Tool >= 0 && v.Tools[c.Tool].Kind == Tool.Pusher);
        }
        // Somewhere clear to swing from, facing the ice and out of the way of the falling pieces.
        static void Stand(int patch, out double s, out double f)
        {
            var p = IceField.Patches[patch];
            double best = 999; s = p.S; f = p.F; // shortest distance found, m
            for (double a = 0; a < 6.28; a += .26)
            {
                double x = p.S + 1.6 * Math.Sin(a), y = p.F + 1.6 * Math.Cos(a); // m, a trial spot around the ice
                if (!IceDeck.Clear(x, y, .34)) continue;
                double score = Math.Abs(x) * .1 + (p.DS * Math.Sin(a) + p.DF * Math.Cos(a))
                    + Math.Max(0, -Math.Sign(p.S) * Math.Sin(a)); // off the slide, and clear of the line a pusher takes to the rail
                if (score < best) { best = score; s = x; f = y; }
            }
        }

        void Sweep(IceFrame v, in Hand c)
        {
            if (!Hold(v, c, Tool.Pusher)) return;
            if (AtHeap >= 0 && (v.Loose[AtHeap].Grams == 0 || v.Loose[AtHeap].Glide > 0)) { AtHeap = -1; pushing = false; }
            if (AtHeap < 0)
            {
                double best = 0; // kg of leverage per metre walked, so big far-out heaps win
                for (int k = 0; k < v.Loose.Length; k++)
                {
                    var h = v.Loose[k];
                    if (h.Grams == 0 || h.Glide > 0) continue;
                    double worth = h.Grams * .001 / (3 + IceTrial.Far(c.S, c.F, h.S, h.F));
                    if (Taken(v, c, Tool.Pusher, h.S, h.F)) worth *= .1;
                    if (worth > best) { best = worth; AtHeap = k; }
                }
                if (AtHeap < 0) return;
            }
            var heap = v.Loose[AtHeap];
            int side = heap.S >= 0 ? 1 : -1;            // nearest edge
            double s = heap.S - side * 1.45, f = Math.Min(Math.Max(heap.F, .65), 29); // m, start of the push
            double most = IceDeck.Half(heap.F) - IceDeck.Body - .02; // m, as far outboard as a person fits
            if (pushing)
            {
                if (Math.Abs(heap.F - c.F) > .5 || (c.S - heap.S) * side > -.4 || c.S * side >= most) { pushing = false; return; }
                Yaw = Math.Atan2(side, (heap.F - c.F) * .8); WalkF = 1; Act = true;
                return;
            }
            if (Go(c, s, f, .16)) { pushing = true; Yaw = side * Math.PI / 2; }
        }

        // Walks round obstacles. True once within close metres.
        bool Go(in Hand c, double s, double f, double close)
        {
            double d = IceTrial.Far(c.S, c.F, s, f); // m to go
            if (d <= close) { path.Clear(); goalS = -99; return true; }
            if (IceTrial.Far(s, f, goalS, goalF) > .2 || ++plan > 100) { Route(c, s, f); goalS = s; goalF = f; plan = 0; }
            while (path.Count > 0 && IceTrial.Far(c.S, c.F, S(path[0]), F(path[0])) < .2) path.RemoveAt(0);
            double ts = path.Count > 0 ? S(path[0]) : s, tf = path.Count > 0 ? F(path[0]) : f; // m, next point to walk to
            Yaw = Math.Atan2(ts - c.S, tf - c.F);
            WalkF = path.Count == 0 ? Math.Min(1, Math.Max(.25, d / .3)) : 1;
            return false;
        }
        static double S(int cell) => (cell % Wide - Wide / 2) * Cell;
        static double F(int cell) => (cell / Wide) * Cell;
        void Route(in Hand c, double s, double f)
        {
            path.Clear();
            int from = Near(c.S, c.F), to = Near(s, f);
            if (from < 0 || to < 0 || from == to) return;
            var came = new int[Wide * Long]; // cell each cell was reached from, -1 if unreached
            for (int i = 0; i < came.Length; i++) came[i] = -1;
            var open = new Queue<int>(); open.Enqueue(to); came[to] = to;
            while (open.Count > 0 && came[from] < 0)
            {
                int k = open.Dequeue();
                for (int n = 0; n < 8; n++)
                {
                    int x = k % Wide + (n < 3 ? -1 : n < 5 ? 0 : 1), y = k / Wide + (n == 0 || n == 3 || n == 5 ? -1 : n == 1 || n == 6 ? 0 : 1);
                    int q = y * Wide + x;
                    if (x < 0 || y < 0 || x >= Wide || y >= Long || came[q] >= 0 || !IceDeck.Clear(S(q), F(q), .32)) continue;
                    came[q] = k; open.Enqueue(q);
                }
            }
            if (came[from] < 0) return;
            for (int k = came[from]; k != to; k = came[k]) path.Add(k);
        }
        static int Near(double s, double f)
        {
            int best = -1; double near = 1.2; // closest standable cell and its distance, m
            int cx = (int)Math.Round(s / Cell) + Wide / 2, cy = (int)Math.Round(f / Cell);
            for (int y = Math.Max(0, cy - 3); y <= Math.Min(Long - 1, cy + 3); y++)
                for (int x = Math.Max(0, cx - 3); x <= Math.Min(Wide - 1, cx + 3); x++)
                {
                    int k = y * Wide + x;
                    double d = IceTrial.Far(s, f, S(k), F(k));
                    if (d < near && IceDeck.Clear(S(k), F(k), .32)) { near = d; best = k; }
                }
            return best;
        }
    }
}
