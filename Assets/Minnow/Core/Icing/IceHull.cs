using System;

namespace Minnow.Icing
{
    // A small portable hull. Water pushes up on 24 columns, weight acts at the true centre of mass, and nothing
    // else can tilt it: there is no hidden lean torque and no upright assist. It is lighter and more tender than
    // a real 32 m crabber so the fixed WS-01 weights can be seen. Game tuning, not naval architecture.
    public sealed class IceHull
    {
        public const double
            Gravity = 9.81,          // m/s^2
            DryKg = 75000,           // kg, clean boat
            DryF = 15, DryU = -.5,   // m, clean centre of mass
            Draft = 1.6,             // m of hull under water when clean
            Freeboard = 1.4,         // m from the water to the deck when clean
            RollArm = 3.6, PitchArm = 8,          // m, radii of gyration that set how lazily it turns
            RollDamp = .10, PitchDamp = .9, HeaveDamp = 1.2; // 1/s, water resistance to each motion
        static readonly double[] ColS = { -2.55, -.85, .85, 2.55 };                 // m, column positions across
        static readonly double[] ColF = { 2.5, 7.5, 12.5, 17.5, 22.5, 27.5 };       // m, column positions along
        const double Lift = DryKg * Gravity / (Draft * 24); // N per metre of immersion for each column

        public double
            Roll, Pitch,             // rad. Starboard down and bow up are positive
            RollRate, PitchRate,     // rad/s
            Height,                  // m, centre of mass above still water
            HeightRate,              // m/s
            Needle;                  // deg, the damped tilt needle: smooths roll so a standing list shows through it
        double soft;                 // deg, first of the needle's two smoothing stages
        public double East, North;   // m, distance travelled
        public double Heading, Speed;// deg compass, m/s
        public double Time;          // s since the run began
        public double Swell = 1;     // multiplier on wave height, 0 for still water
        public int Split = 2;        // physics steps per tick. Doubling it halves the step
        public bool Lost;            // rolled past the point where this drill means anything
        public double MassKg, CentreS, CentreF, CentreU; // kg and m, last total weight and its centre
        double inertiaRoll, inertiaPitch;                // kg*m^2
        bool settled;                // false until the first load has been set

        public const double SwellFrom = 70;              // deg compass the main swell comes from
        // Height in m of the drill's own sea at a world point and time. The screen draws this same surface.
        public static double Sea(double east, double north, double time) =>
            Train(east, north, time, SwellFrom, .45, 8.6) + Train(east, north, time, SwellFrom + 25, .18, 6.1);
        static double Train(double e, double n, double t, double from, double high, double period)
        {
            double w = 2 * Math.PI / period, k = w * w / Gravity, a = from * Math.PI / 180; // rad/s, rad/m, rad
            return high * Math.Sin(-k * (e * Math.Sin(a) + n * Math.Cos(a)) - w * t);
        }
        double Wave(double east, double north) => Swell == 0 ? 0 : Swell * Sea(east, north, Time);

        // Sets the total load. The deck stays where it is, only the balance point moves.
        public void Load(Mass extra)
        {
            Mass m = extra;
            m.Add(DryKg, 0, DryF, DryU);
            Turn(-CentreS, -CentreF, -CentreU, out _, out _, out double deckWas); // deck origin above the old centre, m
            MassKg = m.Kg; CentreS = m.S / m.Kg; CentreF = m.F / m.Kg; CentreU = m.U / m.Kg;
            Turn(-CentreS, -CentreF, -CentreU, out _, out _, out double deckNow);
            if (settled) Height += deckWas - deckNow;
            else { Height = Freeboard - deckNow; settled = true; }
            double spreadS = m.SS - m.Kg * CentreS * CentreS, spreadF = m.FF - m.Kg * CentreF * CentreF,
                spreadU = m.UU - m.Kg * CentreU * CentreU; // kg*m^2, second moments about the shared centre
            inertiaRoll = DryKg * RollArm * RollArm + spreadS + spreadU;
            inertiaPitch = DryKg * PitchArm * PitchArm + spreadF + spreadU;
        }

        // Rotates a hull offset (m) into level axes: starboard, forward, up.
        void Turn(double s, double f, double u, out double ws, out double wf, out double wu)
        {
            double cr = Math.Cos(Roll), sr = Math.Sin(Roll), cp = Math.Cos(Pitch), sp = Math.Sin(Pitch);
            ws = s * cr + u * sr;
            double up = u * cr - s * sr;
            wu = up * cp + f * sp; wf = f * cp - up * sp;
        }
        // Height of the deck origin above still water, m. Drawing and tests use it.
        public double DeckHeight { get { Turn(-CentreS, -CentreF, -CentreU, out _, out _, out double u); return Height + u; } }
        // Height of a deck-edge point above the local water, m.
        public double Clearance(double s, double f)
        {
            Turn(s - CentreS, f - CentreF, -CentreU, out double ws, out double wf, out double wu);
            World(ws, wf, out double e, out double n);
            return Height + wu - Wave(e, n);
        }
        void World(double s, double f, out double e, out double n)
        {
            double h = Heading * Math.PI / 180, c = Math.Cos(h), d = Math.Sin(h);
            e = East + f * d + s * c; n = North + f * c - s * d;
        }

        public void Step(double tick = .02)
        {
            if (Lost) return;
            double dt = tick / Split; // s
            for (int k = 0; k < Split; k++)
            {
                Time += dt;
                double h = Heading * Math.PI / 180;
                East += Math.Sin(h) * Speed * dt; North += Math.Cos(h) * Speed * dt;
                double push = 0, tr = 0, tp = 0; // N total lift, N*m rolling and pitching moments
                foreach (double s in ColS)
                    foreach (double f in ColF)
                    {
                        // Each column runs from the keel to the deck, so a buried deck edge stops helping.
                        Turn(s - CentreS, f - CentreF, -Draft - Freeboard - CentreU, out double ws, out double wf, out double wu);
                        World(ws, wf, out double e, out double n);
                        double depth = Math.Min(Draft + Freeboard, Math.Max(0, Wave(e, n) - Height - wu)); // m under water
                        double force = Lift * depth;                                                    // N
                        // Lift acts at the middle of the wet length, which moves sideways as the hull leans.
                        Turn(s - CentreS, f - CentreF, -Draft - Freeboard + depth / 2 - CentreU, out ws, out wf, out _);
                        push += force; tr -= force * ws; tp += force * wf;
                    }
                HeightRate += (push / MassKg - Gravity - HeaveDamp * HeightRate) * dt;
                RollRate += (tr / inertiaRoll - RollDamp * RollRate) * dt;
                PitchRate += (tp / inertiaPitch - PitchDamp * PitchRate) * dt;
                Height += HeightRate * dt; Roll += RollRate * dt; Pitch += PitchRate * dt;
                double deg = Roll * 180 / Math.PI;
                soft += (deg - soft) * dt / 4; Needle += (soft - Needle) * dt / 4;
                if (Math.Abs(Roll) > .8) { Lost = true; RollRate = PitchRate = HeightRate = 0; return; }
            }
        }
    }
}
