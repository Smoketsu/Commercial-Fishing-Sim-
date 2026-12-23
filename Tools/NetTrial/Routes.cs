using System;
using System.IO;
using System.Numerics;
using Minnow;
using static System.Math;
namespace SetBench
{
    // Reduced 2D force model with prescribed control inputs. No wave or reaction coupling.
    static class Routes
    {
        const double Dt = .02;
        static (double gap, double hold, double minSide, double web) Track(bool wide, double driftX, double driftZ, bool follow, double shift, double timing = 0)
        {
            double u = 0, v = 0, w = 0, angle = 0, x = 0, z = 0, lever = .18, rudder = wide ? -.744 : -.846; // Wheel that holds each ring's radius.
            double period = wide ? 51.957 : 46.676, release = period - 10.2 + shift, slow = period - 3.2 + timing;
            double mx = 0, mz = 0, closest = 100, hold = 0, maxhold = 0, minSide = 100, px = 0, pz = 0, web = 0;
            for (int k = -1800; k <= (period + .8) / Dt; k++)
            {
                double t = k * Dt;
                if (t > slow) lever = u > .55 ? Max(-.35, lever - .54 * Dt) : Min(0, lever + .54 * Dt);
                if (!follow && t > release) rudder *= .88;
                double a = Sin(angle), b = Cos(angle);
                double fx = x - 2.38 * b - 5.12 * a, fz = z + 2.38 * a - 5.12 * b;
                if (k == 0) { mx = fx; mz = fz; }
                if (k > 0)
                {
                    double dx = mx + t * driftX - fx, dz = mz + t * driftZ - fz;
                    double gx = dx * b - dz * a, gz = dx * a + dz * b;
                    double vx = (fx - px) / Dt - driftX, vz = (fz - pz) / Dt - driftZ;
                    web += Dt * Sqrt(vx * vx + vz * vz);
                    if (t > period / 2)
                    {
                        double gap = Sqrt(dx * dx + dz * dz);
                        // Conservative rectangular buoy exclusion out to the bow overhang.
                        if (gz >= -.38 && gz <= 12.66) minSide = Min(minSide, .08 - gx);
                        if (vx * vx + vz * vz <= 1.44)
                        {
                            closest = Min(closest, gap);
                            if (gap <= 3.5 && gx < 0) { hold += Dt; maxhold = Max(hold, maxhold); }
                            else hold = 0;
                        }
                        else hold = 0;
                    }
                }
                px = fx; pz = fz;
                double flow = Hydro.RudderFlow((float)u, (float)lever);
                double du = lever * 13900 / 6400 + Hydro.Drag((float)u);
                double dv = -v * (1.3 + .4 * Abs(v)) - rudder * flow * 950 / 6400;
                w += (rudder * flow * 950 * 4.75 / 6400 - 6 * w) * Dt / 11.9; w *= 1 - .6 * Dt;
                double da = w * Dt, un = u + du * Dt, vn = v + dv * Dt;
                u = un * Cos(da) + vn * Sin(da); v = vn * Cos(da) - un * Sin(da);
                angle += da;
                x += Dt * (u * Sin(angle) + v * Cos(angle)); z += Dt * (u * Cos(angle) - v * Sin(angle));
            }
            return (closest, maxhold, minSide, web * 1.04);
        }
        public static void Run()
        {
            using var f = File.CreateText("returns.csv");
            f.WriteLine("route,drift_m_s,heading_deg,exit_offset_s,slow_offset_s,min_slow_gap_m,window_s,marker_side_margin_m,web_m,pass");
            foreach (bool wide in new[] { false, true })
            {
                var control = Track(wide, 0, 0, true, 0);
                Console.WriteLine($"wide={wide} circular control margin {control.minSide:F2} m");
                if (control.minSide >= 0) throw new Exception("Negative control missed");
                foreach (double speed in new[] { 0, .04, .08 })
                {
                    int passed = 0, adjusted = 0, both = 0, count = speed == 0 ? 1 : 12;
                    for (int i = 0; i < count; i++)
                    {
                        double x = speed * Cos(i * PI / 6), z = speed * Sin(i * PI / 6);
                        bool possible = false, any = false;
                        for (int k = -5; k <= 5; k++)
                            for (int j = -10; j <= 10; j++)
                            {
                                var a = Track(wide, x, z, false, j * .20, k * .4);
                                bool ok = a.hold >= 1 && a.minSide >= .35 && a.web <= (wide ? 124 : 110);
                                if (k == 0 && j == 0 && ok) passed++;
                                if (k == 0) possible |= ok; any |= ok;
                                f.WriteLine($"{(wide ? "wide" : "tight")},{speed},{30 * i},{j * .2:F1},{k * .4:F1},{a.gap:F3},{a.hold:F2},{a.minSide:F3},{a.web:F2},{ok}");
                            }
                        if (possible) adjusted++; if (any) both++;
                    }
                    Console.WriteLine($"{(wide ? "wide" : "tight")} drift {speed:F2} fixed {passed}/{count}, best exit {adjusted}/{count}, both {both}/{count}");
                    if (speed == 0 && passed != 1) throw new Exception("Still water miss");
                }
            }
        }
    }
}
