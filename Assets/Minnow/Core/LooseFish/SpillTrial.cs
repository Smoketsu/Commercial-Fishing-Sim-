using System;
using V = System.Numerics.Vector2;

namespace Minnow.Spill
{
    public struct Hand
    {
        public ulong Id;
        public V Position;
        public float Yaw;
        public bool Down;
        public V Forward => new V(MathF.Sin(Yaw), MathF.Cos(Yaw));
        public Blade Tool => new Blade
        {
            Center = Position + Forward * .83f,
            Along = new V(Forward.Y, -Forward.X),
            Down = Id != 0 && Down
        };
    }

    public sealed class SpillTrial
    {
        public const int Timeout = 12;
        public readonly SpillBed Bed = new SpillBed();
        public readonly Hand[] Crew = new Hand[2];
        public readonly int Epoch;
        public readonly Origin Source;
        public int Tick { get; private set; }
        public bool Released { get; private set; }
        public int Total => Source == Origin.Trawl ? SpillBed.Capacity : 4;
        public static float Roll(int tick) => .119f * MathF.Sin(tick * .019f);
        public static float Pitch(int tick) => .049f * MathF.Sin(tick * .029f);
        struct Intent
        {
            public int Seq, Last;
            public V Walk;
            public float Yaw;
            public bool Down;
        }
        readonly Intent[] inputs = new Intent[2];
        int start;
        public SpillTrial(int epoch, Origin source)
        {
            Epoch = epoch;
            Source = source;
        }
        public bool Join(ulong id, int side)
        {
            if (id == 0 || side < 0 || side > 1 || Crew[side].Id != 0 || Crew[1 - side].Id == id) return false;
            int sign = side == 0 ? -1 : 1;
            V p = new V(sign * 1.47f, -2.53f);
            if (Crew[1 - side].Id != 0 && V.DistanceSquared(p, Crew[1 - side].Position) < .36f) p.X = sign * 2.77f;
            Crew[side] = new Hand { Id = id, Position = p, Yaw = -sign * .36f };
            inputs[side] = default;
            return true;
        }
        public void Leave(ulong id)
        {
            for (int i = 0; i < 2; i++)
                if (Crew[i].Id == id) { Crew[i] = default; inputs[i] = default; }
        }
        public bool Drive(ulong id, int epoch, int seq, V walk, float yaw, bool down)
        {
            int i = Crew[0].Id == id ? 0 : 1;
            if (id == 0 || epoch != Epoch || Crew[i].Id != id || seq <= inputs[i].Seq ||
                !(walk.LengthSquared() <= 2.01f) || !(Math.Abs(yaw) <= 3.142f)) return false;
            inputs[i] = new Intent
            {
                Seq = seq,
                Last = Tick,
                Yaw = yaw,
                Down = down,
                Walk = walk.LengthSquared() > 1 ? V.Normalize(walk) : walk
            };
            return true;
        }
        public void Release()
        {
            if (Released) return;
            Released = true;
            start = Tick;
        }

        void Feed()
        {
            if (!Released || Bed.Count >= Total || (Tick - start) % 8 != 1) return;
            // Eight lanes across the resting mouth, or a single missed scoop.
            int n = Source == Origin.Brail ? 4 : 8;
            int row = Bed.Count / n;
            for (int lane = 0; lane < n; lane++)
            {
                float x = (lane - (n - 1) * .5f) * .233f;
                float j = MathF.Sin((row * 8 + lane) * 31.75f);
                V velocity = new V(x * .72f + j * .26f, 1.4f + .45f * j + .074f * (12 - row));
                Bed.TrySpill(new Tag(Epoch, Bed.Count, Source), new V(x, SpillBed.Mouth + .156f), velocity, j * .48f);
            }
        }

        void Move(int i)
        {
            ref Hand c = ref Crew[i];
            if (c.Id == 0) return;
            Intent v = inputs[i];
            if (Tick - v.Last > Timeout || v.Seq == 0) { c.Down = false; return; }
            float delta = MathF.IEEERemainder(v.Yaw - c.Yaw, 2 * MathF.PI);
            c.Down = v.Down;
            float turn = c.Down ? .042f : .104f;
            c.Yaw = MathF.IEEERemainder(c.Yaw + Math.Clamp(delta, -turn, turn), 2 * MathF.PI);
            V f = c.Forward;
            V step = (f * v.Walk.Y + new V(f.Y, -f.X) * v.Walk.X) * (c.Down ? .026f : .046f);
            V p = c.Position;
            // Resolve axes separately so a deckhand can slide around the rim.
            if (Clear(i, new V(p.X + step.X, p.Y))) p.X += step.X;
            if (Clear(i, new V(p.X, p.Y + step.Y))) p.Y += step.Y;
            c.Position = p;
        }
        bool Clear(int i, V p)
        {
            var other = Crew[1 - i];
            if (other.Id != 0 && V.DistanceSquared(other.Position, p) < .56f * .56f) return false;
            if (Math.Abs(p.X) > SpillBed.Width - .28f || p.Y > SpillBed.Bow - .28f || p.Y < SpillBed.Stern + .28f) return false;
            if (Math.Abs(p.X) < 1.38f && p.Y < SpillBed.Mouth + .28f) return false;
            return Math.Abs(p.X) >= SpillBed.HalfHatch + .28f || p.Y <= SpillBed.Lip - .28f || p.Y >= SpillBed.Back + .28f;
        }
        public void Step()
        {
            Tick++;
            Feed();
            Move(0); Move(1);
            Bed.Step(new V(-9.81f * MathF.Sin(Roll(Tick)), 9.81f * MathF.Sin(Pitch(Tick))), Crew[0].Tool, Crew[1].Tool);
        }
    }
}
