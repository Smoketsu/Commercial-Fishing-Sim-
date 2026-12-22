using System;

namespace Minnow.Icing
{
    public enum Start : byte { WhiteShelf, Mirrored, HighCentred, Clean }
    public enum Post : byte { None, Helm, Brake, Panel }
    public enum Tool : byte { Mallet, Pusher }
    public enum Order : byte { Strike, Use, Drop, Call, Stop, Reset, Secure, Cut, Circuit, Route }
    public enum Call : byte { None, HoldCrane, LoadSecured, ClearStarboard, HeatToBrake, DeckClear }
    // What the host said about a player's last order.
    public enum Reply : byte { None, Done, Broke, Bare, Choked, TooSoon, TooFar, WrongTool, Gone, NotHere, Refused }

    public struct Hand
    {
        public ulong Id;             // network id plus one, 0 means an empty seat
        public double S, F,          // m, position on deck
            Yaw;                     // rad, 0 faces the bow and positive turns to starboard
        public bool Act;             // action button held: pusher down, or the brake station lever
        public Post At;              // station in use
        public int Tool,             // index into IceTrial.Tools, -1 for empty hands
            OrderId,                 // last order accepted for judging, so an old one cannot be replayed
            StruckAt,                // tick of the last strike
            CalledAt;                // tick of the last call
        public Reply Said;           // answer to the last order
        public Call Call;            // last call made
    }
    public struct Item { public Tool Kind; public int Owner; public double S, F; } // Owner is a seat index or -1

    // The host's whole drill. It has no Unity or network code, so the same rules run in the portable checks.
    public sealed class IceTrial
    {
        public const int Seats = 6, Hz = 50,
            Swing = 28,              // fewest ticks between two strikes by one player
            Timeout = 12,            // ticks without input before a player's controls let go
            CallTicks = 250;         // ticks a call stays on screen
        public const double
            Reach = 1.9,             // m from a player to the ice they strike
            Grab = 1.1,              // m to a station or tool
            Pace = 2.3, Pushing = 1.3; // m/s walking, and with a blade down
        public const double RackF = 18.5; // m, where someone stands to take a tool from the rack
        public static double RackS(int tool) => -1.25 + tool * .5; // m, each tool's place along the rack
        public static readonly double[] PostS = { 0, -2.3, 2, 2.9 }, PostF = { 0, 18.4, 12.9, 18.4 }; // m, station positions by Post

        public readonly int Epoch;   // run number. Messages from another run are ignored
        public readonly Start Begin;
        public readonly Sky Sky;
        public readonly bool Landed; // the pot starts already secured
        public int Tick { get; private set; }
        public readonly IceField Ice = new IceField();
        public readonly IceHull Hull = new IceHull();
        public readonly IceHauler Pot = new IceHauler();
        public readonly IceBoard Board = new IceBoard();
        public IceWeather Weather;   // starts from Sky, tests may change single values
        public readonly Hand[] Crew = new Hand[Seats];
        public readonly Item[] Tools = new Item[Seats];
        public double Helm,          // deg compass the skipper has asked for
            Throttle = .6;           // 0..1 of 5 m/s
        public int HeatTrace;        // talent rank 0..4. Talents are not wired up here, tests set it
        public IceTrace Log;         // optional record of the run
        struct Intent { public int Seq, Last; public double S, F, Yaw; public bool Act; } // newest input: sequence, tick, walk -1..1, aim, button
        readonly Intent[] inputs = new Intent[Seats];

        public IceTrial(int epoch, Start begin = Start.WhiteShelf, Sky sky = Sky.Storm, bool landed = false)
        {
            Epoch = epoch; Begin = begin; Sky = sky; Landed = landed;
            Weather = IceWeather.Get(sky);
            Hull.Speed = Throttle * 5;
            if (landed) { Pot.State = PotState.Secured; Pot.Across = 1; }
            int near = begin == Start.Mirrored ? 200000 : 600000, far = 800000 - near; // g on each rail
            if (begin == Start.WhiteShelf || begin == Start.Mirrored)
                for (int i = 0; i < IceField.Count; i++)
                {
                    string z = IceField.Patches[i].Zone;
                    if (z == "SR") Ice.Place(i, near / 4);
                    if (z == "PR") Ice.Place(i, far / 4);
                    if (z == "RK") Ice.Place(i, 100000);
                    if (z == "BR") Ice.Place(i, 100000);
                }
            // The same 1,300 kg with no side to it: all of it high on the middle of the stack.
            if (begin == Start.HighCentred) { Ice.Place(IceField.Index("RK3"), 650000); Ice.Place(IceField.Index("RK4"), 650000); }
            for (int i = 0; i < Seats; i++)
                Tools[i] = new Item { Kind = (Tool)(i % 2), Owner = -1, S = RackS(i), F = RackF };
            Weigh();
            Hull.Step(0); // sets the opening pose without moving time
        }

        public int Find(ulong id) => id == 0 ? -1 : Array.FindIndex(Crew, c => c.Id == id);
        public int People { get { int n = 0; foreach (var c in Crew) if (c.Id != 0) n++; return n; } }
        public bool Join(ulong id)
        {
            int i = Array.FindIndex(Crew, c => c.Id == 0);
            if (id == 0 || i < 0 || Find(id) >= 0) return false;
            Crew[i] = new Hand { Id = id, S = -1.5 + i * .6, F = 16.6, Tool = -1, StruckAt = -Swing, CalledAt = -CallTicks };
            inputs[i] = default;
            return true;
        }
        public void Leave(ulong id)
        {
            int i = Find(id);
            if (i < 0) return;
            LetGo(i);
            Crew[i] = default; inputs[i] = default;
        }
        // Puts a player's tool on the deck where they stand so someone else can use it.
        void LetGo(int i)
        {
            int t = Crew[i].Tool;
            if (t < 0) return;
            Tools[t].Owner = -1; Tools[t].S = Crew[i].S; Tools[t].F = Crew[i].F;
            Crew[i].Tool = -1;
        }

        // Held controls, sent every tick. Late, repeated and malformed ones are refused.
        public bool Drive(ulong id, int epoch, int seq, double walkS, double walkF, double yaw, bool act)
        {
            int i = Find(id);
            if (i < 0 || epoch != Epoch || seq <= inputs[i].Seq || !(Math.Abs(walkS) <= 1) || !(Math.Abs(walkF) <= 1) || !(Math.Abs(yaw) <= 7)) return false;
            inputs[i] = new Intent { Seq = seq, Last = Tick, S = walkS, F = walkF, Yaw = yaw, Act = act };
            return true;
        }

        // One-off actions. number must rise with every order from a player. arg is a patch, call, circuit or route.
        // revision is the patch revision the player saw when they swung.
        public Reply Do(ulong id, int epoch, int number, Order what, int arg = 0, int revision = 0)
        {
            int i = Find(id);
            if (i < 0 || epoch != Epoch || number <= Crew[i].OrderId || Hull.Lost) return Reply.Refused;
            Crew[i].OrderId = number;
            var r = Judge(i, what, arg, revision);
            Crew[i].Said = r;
            if (r == Reply.Done || r == Reply.Broke)
                Log?.Row(this, $"P{i + 1}:{what}", what == Order.Strike ? IceField.Patches[arg].Zone : "", r.ToString());
            return r;
        }
        Reply Judge(int i, Order what, int arg, int revision)
        {
            ref Hand c = ref Crew[i];
            bool brake = c.At == Post.Brake;
            switch (what)
            {
                case Order.Strike:
                    if (c.At != Post.None || c.Tool < 0 || Tools[c.Tool].Kind != Tool.Mallet) return Reply.WrongTool;
                    if (arg < 0 || arg >= IceField.Count) return Reply.Refused;
                    if (Tick - c.StruckAt < Swing) return Reply.TooSoon;
                    if (!InReach(c.S, c.F, c.Yaw, arg)) return Reply.TooFar;
                    c.StruckAt = Tick;
                    // Someone else already broke the piece this player was aiming at.
                    if (revision != Ice.Revision[arg]) return Reply.Gone;
                    var hit = Ice.Strike(arg);
                    return hit == Hit.Broke ? Reply.Broke : hit == Hit.Bare ? Reply.Bare : Reply.Choked;
                case Order.Use: return Use(i);
                case Order.Drop:
                    if (c.Tool < 0) return Reply.Refused;
                    LetGo(i); return Reply.Done;
                case Order.Call:
                    // A call only tells people something. It never changes the load.
                    if (arg < 1 || arg > (int)Call.DeckClear) return Reply.Refused;
                    c.Call = (Call)arg; c.CalledAt = Tick; return Reply.Done;
                case Order.Stop:
                    if (!brake) return Reply.NotHere;
                    Pot.Emergency(); return Reply.Done;
                case Order.Reset: return !brake ? Reply.NotHere : Pot.Reset() ? Reply.Done : Reply.Refused;
                case Order.Secure: return !brake ? Reply.NotHere : Pot.Secure() ? Reply.Done : Reply.Refused;
                case Order.Cut:
                    if (!brake) return Reply.NotHere;
                    if (!Pot.Cut()) return Reply.Refused;
                    Ice.Abandon(); return Reply.Done;
                case Order.Circuit:
                    if (c.At != Post.Panel) return Reply.NotHere;
                    if (arg <= 0 || arg > (int)Load.Bilge || (arg & (arg - 1)) != 0) return Reply.Refused; // exactly one switch
                    Board.Wanted ^= (Load)arg; return Reply.Done;
                case Order.Route:
                    if (c.At != Post.Panel) return Reply.NotHere;
                    if (arg < 0 || arg > 1) return Reply.Refused;
                    Board.Route = (Heat)arg; return Reply.Done;
            }
            return Reply.Refused;
        }
        Reply Use(int i)
        {
            ref Hand c = ref Crew[i];
            if (c.At != Post.None) { c.At = Post.None; return Reply.Done; }
            int best = -1, post = 0; double near = Grab; // closest free tool, closest station, and how far the nearer one is, m
            for (int t = 0; t < Seats; t++)
            {
                double d = Far(c.S, c.F, Tools[t].S, Tools[t].F);
                if (Tools[t].Owner < 0 && d < near) { near = d; best = t; }
            }
            for (int p = 1; p < PostS.Length; p++)
            {
                double d = Far(c.S, c.F, PostS[p], PostF[p]);
                if (d < near) { near = d; post = p; }
            }
            if (post > 0)
            {
                if (Array.Exists(Crew, o => o.Id != 0 && o.At == (Post)post)) return Reply.Refused;
                c.At = (Post)post;
                return Reply.Done;
            }
            if (best < 0) return Reply.TooFar;
            LetGo(i);
            Tools[best].Owner = i; c.Tool = best;
            return Reply.Done;
        }
        public static double Far(double s0, double f0, double s1, double f1) => Math.Sqrt((s0 - s1) * (s0 - s1) + (f0 - f1) * (f0 - f1));
        public bool InReach(double s, double f, double yaw, int patch)
        {
            if (patch == IceField.Pot && Pot.State == PotState.Gone) return false;
            Ice.Where(patch, out double ps, out double pf, out _);
            double d = Far(s, f, ps, pf); // m
            return d <= Reach && (d < .6 || ((ps - s) * Math.Sin(yaw) + (pf - f) * Math.Cos(yaw)) / d > .5);
        }

        void Move(int i)
        {
            ref Hand c = ref Crew[i];
            if (c.Id == 0) return;
            var v = inputs[i];
            if (v.Seq == 0 || Tick - v.Last > Timeout) { c.Act = false; return; }
            c.Act = v.Act; c.Yaw = Math.IEEERemainder(v.Yaw, 2 * Math.PI);
            if (c.At == Post.Helm)
            {
                Helm = ((Helm + v.S * 40 * IceField.Dt) % 360 + 360) % 360;             // 40 deg/s of the asked-for course
                Throttle = Math.Min(1, Math.Max(0, Throttle + v.F * .5 * IceField.Dt));
            }
            if (c.At != Post.None) return;
            double len = Math.Max(1, Math.Sqrt(v.S * v.S + v.F * v.F)); // keeps diagonal walking no faster
            bool blade = Blade(c);
            double go = (blade ? Pushing : Pace) * (Crowded(i) ? .5 : 1) * IceField.Dt / len;   // m this tick at full input
            double sin = Math.Sin(c.Yaw), cos = Math.Cos(c.Yaw), ds = (sin * v.F + cos * v.S) * go, df = (cos * v.F - sin * v.S) * go;
            double s0 = c.S, f0 = c.F;
            if (IceDeck.Clear(c.S + ds, c.F)) c.S += ds;
            if (IceDeck.Clear(c.S, c.F + df)) c.F += df;
            if (blade)
            {
                double ahead = ((c.S - s0) * sin + (c.F - f0) * cos) / IceField.Dt; // m/s the blade really moved forward
                if (ahead > .05) Ice.Push(c.S + sin * .95, c.F + cos * .95, sin, cos, ahead);
            }
        }
        public bool Blade(in Hand c) => c.Act && c.At == Post.None && c.Tool >= 0 && Tools[c.Tool].Kind == Tool.Pusher;
        // Crew squeeze past each other at half speed instead of blocking, so nobody can be shut in on a narrow deck.
        bool Crowded(int i)
        {
            for (int k = 0; k < Seats; k++)
                if (k != i && Crew[k].Id != 0 && Far(Crew[i].S, Crew[i].F, Crew[k].S, Crew[k].F) < .5) return true;
            return false;
        }

        void Weigh()
        {
            Ice.PotS = Pot.PotS; Ice.PotU = Pot.PotU; Ice.PotF = IceHauler.SeatF;
            bool up = Pot.State == PotState.Hanging;
            // A hanging weight pulls on the crane head, so that is where the hull feels it.
            Ice.LoadS = up ? Pot.PotS : Ice.PotS; Ice.LoadF = Ice.PotF; Ice.LoadU = up ? IceHauler.HeadU : Ice.PotU;
            var m = Ice.Weigh();
            if (Pot.State != PotState.Gone) m.Add(IceHauler.PotKg, Ice.LoadS, Ice.LoadF, Ice.LoadU);
            m.Add(IceHauler.PotKg, -IceHauler.SeatS, IceHauler.SeatF, -1.5); // ballast that levels the boat with the pot landed
            Hull.Load(m);
        }

        public void Step()
        {
            if (Hull.Lost) return;
            Tick++;
            for (int i = 0; i < Seats; i++) Move(i);
            Board.Resolve();
            int op = Array.FindIndex(Crew, c => c.Id != 0 && c.At == Post.Brake); // seat working the crane, -1 if nobody
            Pot.Step(IceField.Dt, op >= 0 && Crew[op].Act, (Board.Granted & Load.Winch) != 0,
                Ice.Attached[IceField.Brake] * .001);
            double turn = Math.IEEERemainder(Helm - Hull.Heading, 360), most = 4 * IceField.Dt * Math.Min(1, Hull.Speed / 2); // deg to go, deg allowed this tick
            Hull.Heading = (Hull.Heading + Math.Max(-most, Math.Min(most, turn)) + 360) % 360;
            Hull.Speed += (Throttle * 5 - Hull.Speed) * IceField.Dt / 8;
            Ice.Grow(Weather, Hull.Heading, Hull.Speed, Board.BrakeHeat ? Math.Max(0, Math.Min(4, HeatTrace)) * .1 : 0);
            Ice.Warm(Board.BrakeHeat);
            Weigh();
            Ice.Step(Hull.Roll, Hull.Pitch);
            Hull.Step();
            if (Hull.Lost) Log?.Row(this, "PastRecovery", "", "drill over");
            if (Tick % Hz == 0) Log?.Row(this, "", "ALL", "");
        }
    }
}
