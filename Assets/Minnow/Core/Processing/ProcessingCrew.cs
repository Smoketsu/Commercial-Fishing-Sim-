using System;
using System.Collections.Generic;
using V = System.Numerics.Vector3;
using static Minnow.Processing.Station;

namespace Minnow.Processing
{
    // Test itinerary only. Each player steers using its own last received picture.
    // The host advances one cue only after a matching, accepted gameplay operation.
    public sealed class ProcessingCrew
    {
        public readonly struct Cue
        {
            public readonly int Seat, Arg;
            public readonly Work Job;
            public readonly Station At;
            public Cue(int player, Work job, Station at, int arg)
            {
                Seat = player - 1;
                Job = job;
                At = at;
                Arg = arg;
            }
            public override string ToString() => $"P{Seat+1} {Job} {At}";
        }

        public readonly string Route;
        public readonly List<Cue> Steps = new List<Cue>();
        public int Cents => Route == "recovery" ? 116000 : 120000;
        public ProcessingCrew(string route)
        {
            if (route != "manual" && route != "powered" && route != "recovery")
                throw new ArgumentException("Unknown processing route", nameof(route));
            Route = route;
            void Add(int player, Work action, Station station, int arg = 0) =>
                Steps.Add(new Cue(player, action, station, arg));
            void Receive(int batch, bool hand)
            {
                Add(2, Work.Draw, batch % 2 == 0 ? A : B, 4);
                Add(2, Work.Pass, Tray0, 2); // Receiver index 2 = player 3.
                Add(3, hand ? Work.Lay : Work.Feed, hand ? Table : Sorter);
            }
            void Finish(Station from)
            {
                Add(6, Work.Seal, from);
                Add(6, Work.Lift, from);
                Add(6, Work.Stow, Pad);
            }
            void Hand(bool prepare, bool open)
            {
                Add(4, Work.Sweep, Table, 1);
                if (open) Add(5, Work.Lid, Chest);
                if (prepare)
                    for (int fish = 0; fish < 4; fish++) Add(1, Work.Stroke, Cod, fish);
                Add(5, Work.Collect, Cod);
                Add(5, Work.Deposit, Chest);
                Add(5, Work.Ice, Chest);
                Finish(Chest);
            }
            void Service()
            {
                Add(1, Work.Stop, Cutter);
                Add(1, Work.Clear, Cutter);
                Add(1, Work.Run, Cutter);
            }
            if (route == "manual")
            {
                for (int k = 0; k < 6; k++)
                {
                    Receive(k, true);
                    Hand(true, k == 0);
                }
                return;
            }
            if (route == "powered")
            {
                Add(4, Work.Pace, Brake);
                for (int k = 0; k < 6; k++)
                {
                    if (k == 1) Add(4, Work.Pace, Brake);
                    if (k == 3 || k == 5) Service();
                    if (k == 2 || k == 5) Add(5, Work.Refill, Icer);
                    Receive(k, false);
                    Finish(Output);
                }
                return;
            }

            // Trip in mid-cut. Divert a second scoop at the sorter and stow whole
            // cod while the original load is still under the blade.
            Receive(0, false);
            Add(4, Work.Pump, Pump, 1);
            Receive(1, false);
            Add(3, Work.Divert, Sorter);
            Hand(false, true);
            Add(4, Work.Pump, Pump);
            Add(1, Work.Run, Cutter);
            Finish(Output);
            Receive(2, false);
            Finish(Output);
            Add(5, Work.Refill, Icer);
            Receive(3, false);
            Service(); // wait for actual jam rather than a wall-clock delay
            Finish(Output);
            Receive(4, false);
            Finish(Output);
            Add(2, Work.Pace, Brake); // Protect the last cut from a second overload.
            Receive(5, false);
            Finish(Output);
        }

        public bool Matches(int step, int seat, int sequence, Work job, Station at, int arg)
        {
            if (step < 0 || step >= Steps.Count || sequence / 10000 != step + 1) return false;
            var c = Steps[step];
            return c.Seat == seat && c.Job == job && c.At == at && c.Arg == arg;
        }

        bool Ready(Picture p, Cue c)
        {
            switch (c.Job)
            {
                case Work.Draw: return p.Count(c.At) == 4;
                case Work.Pass: return p.Held(c.Seat) >= 0 && p.Held(c.Arg) < 0 &&
                    V.Distance(p.Crew[c.Arg].Pos, ReceiveSpot) < .17f;
                case Work.Feed: return p.Count(Sorter) == 0;
                case Work.Divert: return p.Count(Sorter) == 4 && p.Count(Table) == 0;
                case Work.Seal: return p.Count(c.At) == 4 &&
                    (c.At == Chest ? p.Stage : p.Output) == Pack.Iced;
                case Work.Pump: return c.Arg == 1 ?
                    !p.Pump && p.Progress[1] >= .25f && p.Progress[1] < .90f :
                    p.Pump && p.State[1] == Fault.NoPower && p.Slots == 1;
                case Work.Stop: return Route == "recovery" ? p.State[1] == Fault.Jam : p.Wear >= 70;
                case Work.Clear: return p.State[1] == Fault.Stopped && p.Wear > 0;
                case Work.Run: return p.State[1] == Fault.Stopped || p.State[1] == Fault.Reset;
                default: return true;
            }
        }

        static readonly V ReceiveSpot = new V(-.29f, 0, -2.97f);
        static V Standing(Picture p, Station at)
        {
            var target = Fishery.Flat(p.Point(at));
            if (at == Pad) return target + V.UnitX * .51f;
            return new V(target.X < 0 ? -1.39f : .63f, 0, target.Z);
        }
        V Position(Picture p, Cue c, int me)
        {
            if (c.Job == Work.Pass && me == c.Arg) return ReceiveSpot;
            if (c.Seat == me) return c.Job == Work.Pass ? new V(-1.39f, 0, -3) : Standing(p, c.At);
            switch (me)
            {
                case 0: return Standing(p, Route == "manual" ? Cod : Cutter);
                case 1: return new V(-1.39f, 0, -3.02f);
                case 2: return c.Job == Work.Draw ? ReceiveSpot :
                    new V(-.42f, 0, -1.99f);
                case 3: return Route == "recovery" ? Standing(p, Pump) :
                    Route == "manual" ? Standing(p, Table) : new V(-.45f, 0, -3.89f);
                case 4: return Route == "manual" ? new V(.67f, 0, .89f) : Standing(p, Icer);
                default: return new V(-.14f, 0, 2.25f);
            }
        }

        // Camera, feet and mouse belong to this one participant. No pose writes.
        int previous = -1, lastTick, settled = -1, nextTry, attempts;
        float yaw, pitch;
        public float Pull { get; private set; }
        public bool Fire { get; private set; }
        public int Sequence { get; private set; }
        public Command Drive(Picture p, int me, int step)
        {
            Fire = false;
            Pull = 0;
            var command = new Command { Keys = Buttons.Brace, Yaw = yaw, Pitch = pitch };
            if (step < 0 || step >= Steps.Count || me < 0 || me >= 6) return command;
            if (step != previous)
            {
                previous = step;
                settled = -1;
                nextTry = attempts = 0;
            }
            var c = Steps[step];
            var pos = p.Crew[me].Pos;
            var delta = Position(p,c,me) - pos;
            var focus = c.Job == Work.Pass ? p.Crew[me == c.Arg ? c.Seat : c.Arg].Pos + V.UnitY * 1.22f : p.Point(c.At);
            if (c.Job == Work.Stroke) focus.Z += (c.Arg - 1.5f) * .14f;
            if (c.Job == Work.Seal && c.At == Output && p.Count(Output) == 0)
            {
                var busy = p.Count(Sorter) > 0 ? Sorter : p.Count(Cutter) > 0 ? Cutter : Icer;
                focus = p.Point(busy);
            }
            if (delta.Length() > .64f) focus = pos + V.Normalize(delta) * 2 + V.UnitY;
            var gap = focus - pos - V.UnitY * 1.61f;
            float heading = MathF.Atan2(gap.X, gap.Z) * 57.29578f;
            float tilt = MathF.Atan2(-gap.Y, Fishery.Flat(gap).Length()) * 57.29578f;
            float turn = 3.8f * Math.Clamp(p.Tick - lastTick, 0, 6);
            lastTick = p.Tick;
            yaw += Math.Clamp((heading - yaw + 540) % 360 - 180, -turn, turn);
            if (yaw > 180) yaw -= 360;
            if (yaw < -180) yaw += 360;
            pitch += Math.Clamp(tilt - pitch, -turn, turn);
            command.Yaw = yaw;
            command.Pitch = pitch;
            var dir = Motor.Wish(new Command { Yaw = yaw, Z = 1 });
            float gain = Math.Min(2.65f, .98f / Math.Max(.01f, delta.Length()));
            command.X = (dir.Z * delta.X - dir.X * delta.Z) * gain;
            command.Z = V.Dot(delta, dir) * gain;
            if (me != c.Seat || p.Tick < nextTry) return command;
            var aimed = p.Aim(me,yaw,pitch,out int slot,out int peer);
            bool aligned = c.Job == Work.Pass ? peer == c.Arg :
                aimed == c.At && (c.Job != Work.Stroke || slot == c.Arg);
            if (!aligned || delta.Length() > .145f || !Ready(p,c))
            {
                settled = -1;
                return command;
            }
            if (settled < 0) settled = p.Tick;
            int elapsed = p.Tick - settled;
            if (c.Job == Work.Stroke) Pull = Math.Min(1, elapsed / 40f);
            if (elapsed < (c.Job == Work.Stroke ? 40 : c.Job == Work.Clear ? 48 : 19)) return command;
            Fire = true;
            Sequence = (step + 1) * 10000 + ++attempts;
            nextTry = p.Tick + 40;
            settled = -1;
            return command;
        }
    }
}
