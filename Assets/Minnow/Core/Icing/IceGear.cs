using System;

namespace Minnow.Icing
{
    [Flags] public enum Load : byte { None = 0, Winch = 1, Sorter = 2, Cutter = 4, Icer = 8, Tank = 16, Heat = 32, Bilge = 64 }
    public enum Heat : byte { Cabin, Brake }

    // Stand-in for the engineering owner's board, using the WS-01 ten-unit fixture.
    public sealed class IceBoard
    {
        public const int Limit = 10; // units the generator can give
        public Load Wanted = Load.Winch | Load.Sorter | Load.Cutter | Load.Icer | Load.Tank | Load.Heat; // switches the crew has on
        public Load Granted;         // circuits actually powered
        public Heat Route;           // the one heat circuit goes to the cabin or the brake, never both
        static readonly Load[] Order = { Load.Bilge, Load.Tank, Load.Heat, Load.Winch, Load.Cutter, Load.Sorter, Load.Icer }; // who is served first when units free up, the same as the live tank trial
        public static int Units(Load mask)
        {
            int n = 0;
            foreach (var c in Order) if ((mask & c) != 0) n += c == Load.Sorter || c == Load.Icer ? 1 : 2;
            return n;
        }
        public int Used => Units(Granted);
        // A running circuit keeps its power. A new one waits until there is room. Nothing is dropped automatically.
        public void Resolve()
        {
            Granted &= Wanted;
            foreach (var c in Order)
                if ((Wanted & c) != 0 && Units(Granted | c) <= Limit) Granted |= c;
        }
        public bool BrakeHeat => (Granted & Load.Heat) != 0 && Route == Heat.Brake;
    }

    public enum PotState : byte { Hanging, Secured, Gone }

    // Stand-in for the 2.0 pot hauler: one pot on a crane, an ordinary brake that ice slows, and an emergency stop it cannot.
    public sealed class IceHauler
    {
        public const double
            PotKg = 400,             // kg, empty pot 300 plus test catch 100
            BaseLag = .3,            // s from brake command to hold with a clean brake
            MostLag = 1.8,           // s, the worst ice can ever make it
            LagPerKg = .01,          // s added by each kg of ice on the brake
            StopLag = .12,           // s, emergency stop. Ice never changes this
            Drum = .6,               // m/s of line while the drum turns
            Cross = .25,             // share of the crossing covered each second while the drum turns
            OutS = 6.6, SeatS = 3.4, SeatF = 11, HeadU = 5.6, // m, hanging and landed positions and the crane head height
            Sling = 3;               // m, pendulum length
        public PotState State;
        public double Across,        // 0 outboard .. 1 over the table
            Swing, SwingRate,        // rad and rad/s from vertical
            Slack,                   // m of line that ran out after the crew asked for the brake
            Lag,                     // s, how long the last stop took
            Clock;                   // s since the current brake command
        public bool Turning,         // drum is moving
            Held = true,             // brake has bitten and stays latched until the drum is run again
            Tripped;                 // emergency stop used, needs a local reset
        bool urgent;                 // the brake command in progress is the emergency one
        public double Need(double iceKg) => Math.Min(MostLag, BaseLag + LagPerKg * iceKg);
        public bool Calm => Math.Abs(Swing) < .05 && Math.Abs(SwingRate) < .09;
        // The pot decides this, not anyone's radio call.
        public bool Safe => State != PotState.Hanging || (Held && Calm);
        public double PotS => State == PotState.Hanging ? OutS + (SeatS - OutS) * Across + Sling * Math.Sin(Swing) : SeatS;
        public double PotU => State == PotState.Hanging ? 2.1 : 1.3;

        public void Emergency()
        {
            Tripped = true;
            if (Turning && !urgent) { urgent = true; Clock = 0; }
        }
        public bool Reset() { if (!Tripped || Turning) return false; Tripped = false; return true; }
        public bool Secure()
        {
            if (State != PotState.Hanging || !Held || Turning || Across < 1 || !Calm) return false;
            State = PotState.Secured; Swing = SwingRate = 0; return true;
        }
        public bool Cut()
        {
            if (State != PotState.Hanging) return false;
            State = PotState.Gone; Turning = false; Held = true; Swing = SwingRate = 0; return true;
        }

        // run is the operator's lever, power the winch grant, iceKg the ice on the brake.
        public void Step(double dt, bool run, bool power, double iceKg)
        {
            if (State != PotState.Hanging) { Turning = false; return; }
            bool was = Turning && Across < 1; // the trolley was moving
            if (run && power && !Tripped)
            {
                Turning = true; Held = urgent = false; Clock = 0;
            }
            else if (Turning)
            {
                // Letting go, losing power and leaving the station all ask for the brake. The drum coasts until it bites.
                Clock += dt;
                Slack += Drum * dt;
                if (Clock >= (urgent ? StopLag : Need(iceKg)) - 1e-9)
                {
                    Turning = urgent = false; Held = true; Lag = Clock;
                }
            }
            if (Turning) Across = Math.Min(1, Across + Cross * dt);
            bool now = Turning && Across < 1;
            double v = (OutS - SeatS) * Cross; // m/s, trolley speed inboard. Starting or stopping it sets the pot swinging
            if (was != now) SwingRate += (now ? v : -v) / Sling;
            SwingRate += (-9.81 / Sling * Math.Sin(Swing) - .35 * SwingRate) * dt;
            Swing += SwingRate * dt;
        }
    }
}
