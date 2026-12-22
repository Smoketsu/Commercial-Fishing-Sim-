using System;
using V = System.Numerics.Vector2;

namespace Minnow.LiveCatch
{
    // The host's rules for one practice run. Nothing here is saved, sold or shared with the main game.
    // Order inside a tick: the past interval is charged first, then restorations and new requests apply.
    // So water back after 2,999 ticks (59.98 s) saves the catch, and after 3,000 ticks (60 s) does not.
    public sealed class TankTrial
    {
        public const int Timeout = 12;       // Ticks a walking command stays valid without a new one.
        public const float Body = .28f;      // Half the width of a crew member, metres.
        public const float Walk = .046f;     // Metres per tick with empty hands (2.3 m/s).
        public const float Push = .026f;     // Metres per tick moving a basket on its trolley (1.3 m/s).
        public const int TestCents = 25000;  // Test value of a lot: the $250 example, not an approved price.
        public const int TestGrams = 100000; // Test weight of a lot from the shared layout, 100 kg.

        // Solid boxes as { left, right, aft, forward } in metres. The door is in the aft wall.
        public static readonly float[][] Walls =
        {
            new[] { 2.35f, 4.45f, 9.95f, 12.05f },   // pot cage and sorting table
            new[] { -1.5f, -.5f, 10.1f, 10.9f },     // landing table
            new[] { .9f, 2.5f, 19.2f, 20.8f },       // tank
            new[] { -3f, -1.4f, 18.9f, 19.1f },      // aft wall, port of the door
            new[] { .2f, 3.75f, 18.9f, 19.1f },      // aft wall, starboard of the door
            new[] { -3.05f, -2.9f, 18.9f, 25.5f },   // port wall
            new[] { 3.65f, 3.8f, 18.9f, 25.5f },     // starboard wall
            new[] { -3.05f, 3.8f, 25.3f, 25.5f },    // forward wall
        };
        public const float Rail = 4.65f, Aft = 9f, Fore = 27f; // Walkable deck limits, metres.

        public readonly TankState State;
        struct Intent
        {
            public int Seq, At;  // Number of the newest walking command, and the tick it arrived.
            public V Step;       // Wanted direction. X is sideways, Y is ahead of the player.
            public float Yaw;    // Wanted facing, radians.
        }
        readonly Intent[] walking = new Intent[TankState.Seats];
        int restoreAt = -1; // Tick when the practice power fault repairs itself. -1 means never.

        // lots = baskets in this run, seated = how many start in the tank, rank = Reserve Air rank.
        public TankTrial(int epoch, int lots = 6, int seated = 3, int rank = 0)
        {
            if (epoch < 1 || lots < 0 || lots > TankState.MaxLots || seated < 0 ||
                seated > Math.Min(lots, TankState.Slots) || rank < 0 || rank > 4) throw new ArgumentOutOfRangeException();
            State = new TankState
            { Epoch = epoch, Rank = (byte)rank, Reserve = rank * TankState.ReservePerRank, Lots = new Lot[lots] };
            for (int i = 0; i < lots; i++)
                State.Lots[i] = new Lot
                {
                    Operation = ((long)epoch << 8) + i + 1, BaseCents = TestCents, Grams = TestGrams, Count = 20,
                    Place = i < seated ? Place.Seated : Place.Pot, Where = (byte)(i < seated ? i : 0),
                    Latched = i < seated, Accepted = i < seated
                };
            Supply();
        }

        // Returns the crew seat, or -1 when the crew is full.
        public int Join(ulong id)
        {
            if (id == 0 || State.Find(id) >= 0) return -1;
            for (int i = 0; i < TankState.Seats; i++)
            {
                if (State.Crew[i].Id != 0) continue;
                V start = new V(i % 2 == 0 ? .2f : 1.2f, 12.5f + i / 2);
                // Step aside when someone is standing on the starting mark.
                for (int n = 0; n < 40 && !Clear(i, start); n++) start = new V(-3.6f + n % 8 * .7f, 13 + n / 8);
                State.Crew[i] = new Hand { Id = id, Position = start };
                walking[i] = default;
                return i;
            }
            return -1;
        }
        // A player who leaves puts the basket down where they stand. It is never lost.
        public void Leave(ulong id)
        {
            int seat = State.Find(id);
            if (seat < 0) return;
            int held = State.CarriedBy(seat);
            if (held >= 0) PutDown(held, State.Crew[seat].Position);
            State.Crew[seat] = default;
            walking[seat] = default;
        }
        void PutDown(int lot, V at)
        {
            ref Lot l = ref State.Lots[lot];
            l.Place = Place.Deck; l.Where = 0; l.Position = at;
        }

        // seq = command number, step = wanted direction, yaw = wanted facing in radians.
        public bool Drive(ulong id, int epoch, int seq, V step, float yaw)
        {
            int seat = State.Find(id);
            if (seat < 0 || epoch != State.Epoch || seq <= walking[seat].Seq ||
                !(step.LengthSquared() <= 2.01f) || !(Math.Abs(yaw) <= 3.142f)) return false;
            walking[seat] = new Intent
            { Seq = seq, At = State.Tick, Yaw = yaw, Step = step.LengthSquared() > 1 ? V.Normalize(step) : step };
            return true;
        }

        // One request from a player. A repeated seq changes nothing, and the first reply stays readable
        // in Crew[seat].Last, so a player who lost the reply can safely ask again.
        // arg = lot, slot or circuit number depending on the verb. Returns true when it was new.
        public bool Act(ulong id, int epoch, int seq, Verb verb, int arg)
        {
            int seat = State.Find(id);
            if (seat < 0 || epoch != State.Epoch || seq <= State.Crew[seat].LastSeq) return false;
            Answer reply = Decide(seat, verb, arg);
            State.Crew[seat].LastSeq = seq;
            State.Crew[seat].Last = reply;
            return true;
        }
        Answer Decide(int seat, Verb verb, int arg)
        {
            var s = State;
            V at = s.Crew[seat].Position;
            int held = s.CarriedBy(seat); // Lot in this player's hands, or -1.
            switch (verb)
            {
                case Verb.Take:
                    if ((uint)arg >= s.Lots.Length || s.Lots[arg].Place != Place.Pot) return Answer.NothingThere;
                    if (!TankState.Near(at, TankState.Pot)) return Answer.TooFar;
                    if (held >= 0) return Answer.HandsFull;
                    // Taking a lot claims one of the four places until it is landed, so a carried
                    // basket always has somewhere to go. When none is left it stays in the pot.
                    if (s.Aboard >= TankState.Slots) return Answer.TankFull;
                    s.Lots[arg].Place = Place.Carried; s.Lots[arg].Where = (byte)seat;
                    return Answer.Done;
                case Verb.PickUp:
                    if ((uint)arg >= s.Lots.Length || s.Lots[arg].Place != Place.Deck) return Answer.NothingThere;
                    if (!TankState.Near(at, s.Lots[arg].Position)) return Answer.TooFar;
                    if (held >= 0) return Answer.HandsFull;
                    s.Lots[arg].Place = Place.Carried; s.Lots[arg].Where = (byte)seat;
                    return Answer.Done;
                case Verb.SetDown:
                    if (held < 0) return Answer.HandsEmpty;
                    PutDown(held, at);
                    return Answer.Done;
                case Verb.Land:
                    if (held < 0) return Answer.HandsEmpty;
                    if (!TankState.Near(at, TankState.Landing)) return Answer.TooFar;
                    s.Lots[held].Place = Place.Landed; s.Lots[held].Where = 0; s.Lots[held].LandedAt = s.Tick;
                    return Answer.Done;
                case Verb.Seat:
                case Verb.Latch:
                case Verb.Unlatch:
                case Verb.Lift:
                    if ((uint)arg >= TankState.Slots) return Answer.NothingThere;
                    if (!TankState.Near(at, TankState.Slot(arg))) return Answer.TooFar;
                    int there = s.InSlot(arg); // Lot already in that slot, or -1.
                    if (verb == Verb.Seat)
                    {
                        if (held < 0) return Answer.HandsEmpty;
                        if (there >= 0) return Answer.SlotTaken;
                        ref Lot l = ref s.Lots[held];
                        l.Place = Place.Seated; l.Where = (byte)arg; l.Accepted = true; l.Latched = false;
                        return Answer.Done;
                    }
                    if (there < 0) return Answer.NothingThere;
                    if (verb != Verb.Lift) { s.Lots[there].Latched = verb == Verb.Latch; return Answer.Done; }
                    if (s.Lots[there].Latched) return Answer.LatchShut;
                    if (held >= 0) return Answer.HandsFull;
                    s.Lots[there].Place = Place.Carried; s.Lots[there].Where = (byte)seat;
                    return Answer.Done;
                case Verb.ClearReturn:
                    if (!TankState.Near(at, TankState.Valve)) return Answer.TooFar;
                    if (!s.Blocked) return Answer.NothingThere;
                    s.Blocked = false;
                    return Answer.Done;
                case Verb.SwitchOn:
                case Verb.SwitchOff:
                    if ((uint)arg > 6) return Answer.NothingThere;
                    if (!TankState.Near(at, TankState.Panel)) return Answer.TooFar;
                    return Switch((Load)(1 << arg), verb == Verb.SwitchOn);
                case Verb.HeatCabin:
                case Verb.HeatBrake:
                    if (!TankState.Near(at, TankState.Panel)) return Answer.TooFar;
                    s.HeatToBrake = verb == Verb.HeatBrake;
                    return Answer.Done;
                case Verb.CallHold:
                case Verb.CallOpen:
                    s.Call = verb; s.CallBy = (byte)seat; s.CallAt = Math.Max(1, s.Tick); // 0 means no call.
                    return Answer.Done;
                default: return Answer.NothingThere;
            }
        }
        Answer Switch(Load circuit, bool on)
        {
            if (on) State.Want |= circuit; else State.Want &= ~circuit;
            if (circuit == Load.Tank) { State.Tripped = false; restoreAt = -1; }
            Supply();
            return on && (State.On & circuit) == 0 ? Answer.Waiting : Answer.Done;
        }
        // Running circuits keep their units. Waiting ones start only when enough units are free.
        void Supply()
        {
            State.On &= State.Want;
            for (int bit = (int)Load.Bilge; bit != 0; bit >>= 1)
            {
                Load more = State.On | (State.Want & (Load)bit); // Supply if this circuit were added.
                if (TankState.Units(more) <= TankState.Capacity) State.On = more;
            }
        }

        // Practice fault: the tank breaker drops out. forTicks = when it comes back by itself, 0 = never.
        public void TripTank(int forTicks = 0)
        {
            State.Want &= ~Load.Tank;
            State.Tripped = true;
            Supply();
            restoreAt = forTicks > 0 ? State.Tick + forTicks : -1;
        }
        // Practice fault: the return pipe blocks. The pump keeps its power and keeps turning.
        public void BlockReturn() => State.Blocked = true;

        public void Step()
        {
            var s = State;
            FlowSource flow = s.Flow; // Water state during the interval now ending.
            s.Tick++;
            for (int i = 0; i < s.Lots.Length; i++)
            {
                ref Lot l = ref s.Lots[i];
                if (!l.Accepted || !l.Aboard) continue;
                if (l.Place == Place.Seated && l.Latched && flow != FlowSource.None)
                {
                    // Crab recovers gradually: one second of water repays one second without.
                    // A lost grade never comes back.
                    if (!l.Halved && l.NoFlow > 0) l.NoFlow--;
                    continue;
                }
                if (!l.Halved && ++l.NoFlow >= TankState.Limit) l.HalvedAt = s.Tick;
            }
            // Backup starts whenever main power is missing. It cannot tell that a pipe is blocked.
            if (!s.Powered && s.Reserve > 0) s.Reserve--;
            if ((s.On & Load.Cutter) != 0) s.Cut++;
            if (s.Tick == restoreAt) Switch(Load.Tank, true);
            for (int i = 0; i < TankState.Seats; i++) Move(i);
        }

        void Move(int i)
        {
            ref Hand c = ref State.Crew[i];
            Intent v = walking[i];
            if (c.Id == 0 || v.Seq == 0 || State.Tick - v.At > Timeout) return;
            c.Yaw = v.Yaw;
            V f = c.Forward;
            V step = (f * v.Step.Y + new V(f.Y, -f.X) * v.Step.X) * (State.CarriedBy(i) >= 0 ? Push : Walk);
            // Try each direction alone so a player slides along a wall instead of sticking.
            if (Clear(i, c.Position + new V(step.X, 0))) c.Position += new V(step.X, 0);
            if (Clear(i, c.Position + new V(0, step.Y))) c.Position += new V(0, step.Y);
        }
        bool Clear(int seat, V p)
        {
            for (int i = 0; i < TankState.Seats; i++)
                if (i != seat && State.Crew[i].Id != 0 && V.DistanceSquared(State.Crew[i].Position, p) < 4 * Body * Body)
                    return false;
            return Open(p, Body);
        }
        // True when a circle of this radius fits on the open deck.
        public static bool Open(V p, float radius)
        {
            if (Math.Abs(p.X) > Rail - radius || p.Y < Aft + radius || p.Y > Fore - radius) return false;
            foreach (var w in Walls)
                if (p.X > w[0] - radius && p.X < w[1] + radius && p.Y > w[2] - radius && p.Y < w[3] + radius) return false;
            return true;
        }
    }
}
