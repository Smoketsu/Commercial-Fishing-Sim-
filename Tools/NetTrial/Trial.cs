using System;
using System.Numerics;
using System.IO;
using static System.MathF;
using V = System.Numerics.Vector3;
using Minnow;

namespace SetBench
{
    // Signed winch convention: positive speed pays out. Only host code calls this.
    public sealed class Lead
    {
        public static readonly V Roller = new V(-2.38f, 1.24f, -5.12f);
        public float Rest, Speed, Pull;
        public bool Cut { get; private set; }
        public Lead(float length) { Rest = length; }
        public void Sever() { Cut = true; Speed = Pull = 0; }
        public V Step(Frame hull, V near, V velocity, float demand, bool brake, float dt)
        {
            if (Cut) return V.Zero;
            V a = hull.World(Roller), d = near - a;
            float len = d.Length(); V n = len > 1e-5f ? d / len : V.Zero;
            // Limited motor acceleration. A brake stops winding, but does not delete the load.
            float v = brake ? 0 : Math.Clamp(demand, -2.4f, 2.4f);
            Speed += Math.Clamp(v - Speed, -8 * dt, 8 * dt);
            float next = Math.Clamp(Rest + Speed * dt, .05f, 132);
            Speed = (next - Rest) / dt; Rest = next;
            float e = len - Rest, rate = V.Dot(velocity - hull.At(a), n) - Speed;
            Pull = e <= 0 ? 0 : Max(0, 6000 * e + 450 * rate * Min(1, e / .02f));
            return Pull * n;
        }
    }
    // Host interlock trial. Reads the real deck and helm state, never takes control of steering.
    public sealed class Interlock
    {
        public ulong Owner { get; private set; }
        public int Lease { get; private set; }
        public bool Stopped { get; private set; } = true;
        public bool Brake { get; private set; } = true;
        public static readonly V Foot = new V(-.87f, 0, -4.20f);
        public static bool AtDrum(Watch w, ulong id)
        {
            int i = w.Find(id); return id != 0 && i >= 0 && w.Crew[i].Mode == Mode.Deck &&
                V.DistanceSquared(w.Crew[i].Pos, Foot) < .4f * .4f && !w.Fishing.Busy(id)
                && CrewRules.Available(w.Crew[i], w.Box.Owner, w.Line.User);
        }
        public bool Arm(Watch w, ulong id)
        {
            if (Owner != 0 || !AtDrum(w, id)) return false;
            foreach (var s in w.Crew) if (s.Id != 0 && (Danger.Wet(s.Mode) || s.Mode == Mode.Climbing)) return false;
            Owner = id; Lease++; Stopped = false; Brake = true; return true;
        }
        public void Stop(Watch w)
        {
            if (!Stopped) Lease++;
            w.Throttle = w.Rudder = 0; w.Risk.Auto = 0; Owner = 0; Stopped = Brake = true;
        }
        public bool Tick(Watch w, ulong actor, int lease, bool haul, bool brake, bool stop)
        {
            if (stop || (!Stopped && !AtDrum(w, Owner))) { Stop(w); return false; }
            if (Stopped || Owner != actor || lease != Lease) return false;
            Brake = brake || !haul; return !Brake;
        }
    }
    // Depth gate for an already pinned convex fixture. Only a test fixture supplies closure.
    // All fish IDs and committed quantities come from the branch's Population.
    public sealed class EdgePair
    {
        public const int Count = 32;
        public readonly V[] Floats = new V[Count], Weights = new V[Count];
        readonly FishSample[] fish = new FishSample[Count];
        public void Place(V center, float radius, float age, float purse)
        {
            for (int i = 0; i < Count; i++)
            {
                float a = i * 2 * PI / Count;
                V radial = new V(Cos(a), 0, Sin(a));
                float available = Math.Clamp(age + i * 1.5f, 0, 50) * .30f;
                float spread = radius * (1 - .79f * purse), inset = radius * .21f * purse;
                Floats[i] = center + radial * spread;
                Weights[i] = center + radial * (spread - inset) - V.UnitY * Min(available, Sqrt(Max(0, 25 - inset * inset)));
            }
        }
        public uint Sample(Population sea, int id, int tick)
        {
            int count = sea.Query(id, tick, fish, out _);
            uint keep = 0;
            for (int i = 0; i < count; i++)
            {
                var f = fish[i]; if (f.Depth <= 0) continue;
                bool inside = true;
                for (int j = 0; j < Count; j++)
                {
                    int k = (j + 1) % Count;
                    float da = Floats[j].Y - Weights[j].Y, db = Floats[k].Y - Weights[k].Y;
                    if (Min(da, db) < f.Depth) { inside = false; break; }
                    V a = V.Lerp(Floats[j], Weights[j], f.Depth / da), b = V.Lerp(Floats[k], Weights[k], f.Depth / db);
                    if (V.Cross(b - a, f.Point - a).Y > 0) { inside = false; break; }
                }
                if (inside) keep |= 1u << f.Index;
            }
            return keep;
        }
    }
}
