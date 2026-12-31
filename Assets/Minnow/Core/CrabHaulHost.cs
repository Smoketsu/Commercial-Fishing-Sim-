using System;

namespace Minnow.Pots
{
    public enum PotStation : byte { Brake, Guide }

    // The network layer supplies authenticated sender and authoritative reach separately.
    // One instance per practice run. Only the host advances it, including in solo practice.
    public sealed class CrabHaulHost
    {
        public const int Hz = 50, Transition = 150, LastTick = 1000, PotId = 3;
        public const int InputLifetime = 15;
        public const double TableS = 3.10, TableF = 20.0;
        public readonly int Generation;
        public readonly bool Replay;
        public int Tick { get; private set; }
        public bool Paused { get; private set; }
        public int EndTick {get; private set;} = LastTick;
        public bool Complete => Tick >= EndTick;
        readonly CrabSet cycle;
        int transfer=-1;
        readonly Pickup pickup = new Pickup();
        public double Haul{set=>pickup.haul=value;} // What the winch's speed is multiplied by, see Refit.
        Landing landing;
        bool braked, lowering;
        int brakeTick=-1, lowerTick=-1;
        int serviceTick;

        sealed class Seat
        {
            public ulong Owner;
            public int Lease, Sequence, At;
            public bool Taken, Active, Latch, Fresh;
        }
        readonly Seat brake = new Seat(), guide = new Seat();
        Seat Get(PotStation s) => s == PotStation.Brake ? brake : s == PotStation.Guide ? guide : null;
        // limit: ticks before a full cycle gives up. Above CrabSet.Timeout the crew also gets that long at the table.
        public CrabHaulHost(int generation, bool replay = false, bool fullCycle = false, int limit = CrabSet.Timeout)
        {
            Generation = generation;
            Replay = replay;
            if(fullCycle)
            {
                if(replay) throw new ArgumentException("Cycle requires both seats");
                cycle=new CrabSet(pickup);
                EndTick=limit;
                return;
            }
            for (int i = 0; i < 800; i++) AdvancePickup(i);
        }
        void AdvancePickup(int i)
        {
            var order = Pickup.Demo(i * .02);
            for (int j = 0; j < 20; j++) pickup.Step(order);
        }
        public int Claim(PotStation role, ulong sender, int generation, bool eligible)
        {
            var s = Get(role);
            if (s == null || !eligible || generation != Generation || Replay || Complete) return 0;
            if (s.Taken) return s.Owner == sender ? s.Lease : 0;
            s.Owner = sender;
            s.Taken = true;
            s.Sequence = 0;
            s.At = serviceTick;
            return ++s.Lease;
        }
        public void Leave(ulong sender)
        {
            foreach (var s in new[] { brake, guide })
                if (s.Taken && s.Owner == sender)
                {
                    s.Taken = s.Active = s.Latch = false;
                    Paused = true;
                    brake.Fresh = guide.Fresh = false;
                    brake.Active = guide.Active = guide.Latch = false;
                }
        }
        public bool Input(PotStation role, ulong sender, int generation, int lease, int seq,
                          bool eligible, bool active, bool latch = false)
        {
            var s = Get(role);
            if (s == null || !s.Taken || s.Owner != sender || generation != Generation ||
                s.Lease != lease || seq <= s.Sequence || Complete) return false;
            if (!eligible) { Leave(sender); return false; }
            if (latch && (role != PotStation.Guide || active || (landing == null ? cycle==null || cycle.Phase!=SetPhase.Feeding : !landing.ready))) return false;
            s.At = serviceTick;
            s.Sequence = seq; s.Fresh = true;
            s.Active = active;
            s.Latch = latch;
            return true;
        }
        // The fixture freezes simulation time when a seat is missing. The adapter must
        // still service claims, disconnects and heartbeats on every transport tick.
        public bool Advance()
        {
            if (Complete) return false;
            if (!Replay)
            {
                if (brake.Taken && serviceTick - brake.At >= InputLifetime) Leave(brake.Owner);
                if (guide.Taken && serviceTick - guide.At >= InputLifetime) Leave(guide.Owner);
                Paused = !brake.Taken || !guide.Taken || !brake.Fresh || !guide.Fresh;
                serviceTick++;
                if (Paused) return false;
            }
            if(cycle!=null && landing==null)
            {
                cycle.Advance(Tick,brake.Active,guide.Active,guide.Latch);
                if(cycle.Transfer)
                {
                    transfer=Tick+1;
                    landing=new Landing(pickup,1.66,99,99,4.32);
                    if(EndTick<=CrabSet.Timeout)EndTick=System.Math.Min(EndTick,transfer+850);
                }
            }
            else if (Tick < Transition)
            {
                AdvancePickup(800 + Tick);
                if (Tick + 1 == Transition)
                    landing = new Landing(pickup, 1.66, 99, 99, 4.32);
            }
            else
            {
                var keys = PotInputs.Example(Tick);
                bool pressed = Replay ? (keys & PotKeys.Brake) != 0 : brake.Active;
                if(cycle!=null && !cycle.BrakeReady)
                {
                    // A held haul control cannot double as a brake command.
                    cycle.BrakeReady=!pressed;
                    pressed=false;
                }
                if (!braked && pressed) { brakeTick = Tick; landing.brake = landing.t; braked = true; }
                if (braked && !lowering && !pressed) { lowerTick = Tick; landing.down = landing.t; lowering = true; }
                bool pull = Replay ? (keys & PotKeys.Pull) != 0 : guide.Active;
                bool latch = Replay ? (keys & PotKeys.Latch) != 0 : guide.Latch;
                for (int j = 0; j < 20; j++) landing.Step(.001, pull ? 1 : 0, latch);
            }
            guide.Latch = false;
            Tick++;
            return true;
        }

        // Hangs a pot that missed the table back at the start of the lift to it, with the brake free again.
        // shortcut: the pot jumps back in one tick, lower it on the winch first when the solver can run backwards
        public void Relift()
        {
            if(cycle==null || landing==null || landing.locked)return;
            landing=new Landing(pickup,1.66,99,99,4.32);
            transfer=Tick;braked=lowering=cycle.BrakeReady=false;brakeTick=lowerTick=-1;
        }

        // Full render state for a single test pot. All linear coordinates are metres
        // in the transom frame. A client does not need to run either solver.
        public struct Pose
        {
            public int Generation, Tick, Id, EndTick, ReleasedAt, ContactAt, SetAt, CastAt, HaulAt, TransferAt;
            public SetPhase Phase;
            public double WaveTime, Tilt, BuoyS, BuoyU, BuoyF, GaffS, GaffU, GaffF, Feed, Gate;
            public bool Clear, Power, Pulling;
            public bool Done => EndTick>0 && Tick>=EndTick;
            public double S, U, Angle, EyeS, EyeU, HookS, HookU, Paid, Tension, GuideLoad;
            public double Roll, Heave, Immersion, RailN, TableN, PeakRail, PeakTable, PeakLine;
            public int BrakeTick, LowerTick;
            public bool Braking, Seated, Secured, Paused;
            public bool NewerThan(Pose other) => Generation == other.Generation && Id == other.Id && Tick > other.Tick;
        }
        public Pose Read()
        {
            var a = landing;
            var b = new Pose { BrakeTick=brakeTick, LowerTick=lowerTick, Generation = Generation, Tick = Tick, Id = PotId, Paused = Paused };
            b.EndTick=EndTick;
            if(cycle!=null)
            {
                cycle.Fill(ref b);
                b.TransferAt=transfer; b.Power=brake.Active; b.Pulling=guide.Active;
                b.Clear=guide.Active && cycle.ReleasedAt<0;
                if(!cycle.Picking) return b;
                if(a!=null) b.Phase=a.locked?SetPhase.Secured:SetPhase.Landing;
            }
            if (a == null)
            {
                b.S = 4.5 + pickup.px; b.U = pickup.pz - pickup.Bottom; b.Angle = pickup.angle;
                b.EyeS = 4.5 + pickup.eyeX; b.EyeU = pickup.eyeZ - pickup.Bottom;
                b.HookS = 4.5 + pickup.anchorX; b.HookU = pickup.anchorZ - pickup.Bottom;
                b.Paid = pickup.paid; b.Tension = pickup.tension; b.Immersion = 1;
            }
            else
            {
                b.S = TableS + a.x; b.U = a.z; b.Angle = a.a;
                b.EyeS = TableS + a.ex; b.EyeU = a.ez;
                b.HookS = TableS + a.hook; b.HookU = a.arm;
                b.Paid = a.length; b.Tension = a.tension; b.GuideLoad = a.tag;
                b.Roll = a.roll; b.Heave = a.heave; b.Immersion = (Tick == Transition || Tick == transfer) ? 1 : a.wet;
                b.Braking = a.held; b.Seated = a.ready; b.Secured = a.locked;
                b.PeakRail = a.peakRail; b.PeakTable = a.peakTable; b.PeakLine = a.peakT;
                b.RailN = a.rail; b.TableN = a.table;
            }
            return b;
        }
    }
}
