using System;
using V = System.Numerics.Vector2;

namespace Minnow.Spill
{
    public enum Origin : byte { Brail, Trawl }
    public enum Phase : byte { Loose, Falling, Received }

    // Lot and original offset are stable across transfers, unlike a visual pool index.
    public readonly struct Tag
    {
        public readonly long Lot;
        public readonly int Offset;
        public readonly Origin Source;
        public Tag(long lot, int offset, Origin source)
        {
            Lot = lot;
            Offset = offset;
            Source = source;
        }
    }

    public struct Blade
    {
        public V Center, Along;
        public bool Down;
        public const float Half = .75f;
    }

    // Deck metres (x,z). Two contacting lobes constrained to one length allow
    // off-centre hits to turn fish. Only the mouth of the chute leaves the plane.
    // This is the practice deck. HeronTrawl lays the same fish on the Blue Heron's deck.
    public class SpillBed
    {
        public const int Capacity = 96;
        public const float Width = 3.2f, Stern = -3.6f, Bow = 3.6f;
        public const float Mouth = -1.58f, Lip = 1.15f, Back = 2.55f, HalfHatch = 1f;
        public const float Radius = .073f, Spine = .137f;
        const float Dt = .01f;
        public struct Fish
        {
            public Tag Id;
            public Phase State;
            public V A, B;
            internal V VA, VB, OldA, OldB;
            public int FallTicks;
            internal float Firm; // Share of Radius that it keeps others off by, see TrySpill.
            public V Center => (A + B) * .5f;
        }

        readonly Fish[] pool = new Fish[Capacity];
        public Fish At(int slot) => pool[slot];
        public int Count { get; private set; }
        public int Received { get; private set; }
        public int Falling { get; private set; }
        public int Loose => Count - Received - Falling;
        public bool Open = true;
        public int Touches(int side) => touches[side];
        readonly int[] touches = new int[2];
        public const int DropTicks = 18;
        public static bool InHatch(V p) => Math.Abs(p.X) < HalfHatch && p.Y > Lip && p.Y < Back;
        // The three things that differ between decks: where a fish may be put, where it drops, and what is solid.
        protected virtual bool Fits(V p) => Math.Abs(p.X) <= Width - .15f && p.Y >= Stern + .15f && p.Y <= Bow - .15f;
        protected virtual bool Over(V p) => InHatch(p);
        protected virtual bool Leaves(int slot, V p) => Over(p); // The same for what lies in one place of the pool. On the Heron rocks do not fit through her hatch.
        protected virtual void Hold(ref V p) => Walls(ref p);
        // Drops one loose fish straight into the hatch, as when somebody throws it in. slot: its place in the pool.
        public bool Toss(int slot)
        {
            if (slot < 0 || slot >= Count || pool[slot].State != Phase.Loose) return false;
            pool[slot].State = Phase.Falling;
            Falling++;
            return true;
        }
        const float Heap = .1f, Rest = .36f;    // Firm of a fish that drops into a heap, and of one that has lain there for a while. Trial.
        const float Slump = (Rest - Heap) / 400; // How much it grows in each step, so a heap slides apart for four seconds.
        static bool Finite(V p) => Math.Abs(p.X) < 10000 && Math.Abs(p.Y) < 10000;

        // False leaves custody with the caller. One bed per live set, no recycling
        // even after receipt. Retry identity is lot + offset, independent of method.
        // heap: it falls in among others and may lie on them. They then share their place on deck, and DeckPile tells how high each one lies.
        // Without it every fish has the deck for itself, as in the practice. firm: what Fish.Firm was in the last bed, for one that lay there already, or 0.
        public bool TrySpill(Tag id, V center, V velocity, float yaw, bool heap = false, float firm = 0)
        {
            if (Count == Capacity || id.Lot <= 0 || id.Offset < 0 ||
                !Finite(center) || !Finite(velocity) || !(Math.Abs(yaw) <= 360) || !Fits(center))
                return false;
            for (int i = 0; i < Count; ++i)
                if (pool[i].Id.Lot == id.Lot && pool[i].Id.Offset == id.Offset) return false;
            V d = new V(MathF.Sin(yaw), MathF.Cos(yaw)) * (Spine * .5f);
            pool[Count++] = new Fish { Id = id, A = center - d, B = center + d, VA = Limit(velocity), VB = Limit(velocity), Firm = firm > 0 ? firm : heap ? Heap : 1 };
            return true;
        }

        static V Limit(V v) => v.LengthSquared() > 16 ? V.Normalize(v) * 4 : v;
        static V Slide(V v, V gravity)
        {
            v += gravity * Dt;
            float speed = v.Length();
            return speed < .008f ? V.Zero : Limit(v * (.994f - .008f / speed));
        }

        // room: how far each of them keeps the other off, metres.
        static void Separate(ref V a, ref V b, float room)
        {
            V d = b - a;
            float d2 = d.LengthSquared();
            if (d2 >= 4 * room * room) return;
            V shift = d2 < 1e-10f ? new V(room, 0) : d * (room / MathF.Sqrt(d2) - .5f);
            a -= shift;
            b += shift;
        }

        static void Walls(ref V p)
        {
            p.X = Math.Clamp(p.X, -Width + Radius, Width - Radius);
            p.Y = Math.Clamp(p.Y, Stern + Radius, Bow - Radius);
            if (Math.Abs(p.X) < 1.10f + Radius && p.Y < Mouth + Radius)
            {
                if (1.10f - Math.Abs(p.X) < Mouth - p.Y) p.X = (p.X < 0 ? -1 : 1) * (1.10f + Radius);
                else p.Y = Mouth + Radius;
            }
        }

        static bool Push(ref V p, Blade blade)
        {
            if (!blade.Down) return false;
            V side = blade.Along;
            V d = p - blade.Center;
            float along = Math.Clamp(V.Dot(d, side), -Blade.Half, Blade.Half);
            V normal = d - side * along;
            const float clear = Radius + .031f;
            float d2 = normal.LengthSquared();
            if (d2 >= clear * clear) return false;
            p += d2 < 1e-10f ? new V(-side.Y, side.X) * clear : normal * (clear / MathF.Sqrt(d2) - 1);
            return true;
        }

        static void SpineConstraint(ref Fish f)
        {
            V d = f.B - f.A;
            V correction = d.LengthSquared() < 1e-10f ? new V(Spine * .5f, 0) :
                d * (Spine * .5f / d.Length() - .5f);
            f.A -= correction;
            f.B += correction;
        }

        // One 50 Hz host tick. Inputs are validated, deck-local, kinematic blades.
        public void Step(V gravity, Blade port, Blade starboard)
        {
            for (int i = 0; i < Count; ++i)
            {
                ref Fish f = ref pool[i];
                if (f.State != Phase.Falling || ++f.FallTicks < DropTicks) continue;
                f.State = Phase.Received;
                Falling--;
                Received++;
            }
            for (int sub = 0; sub < 2; sub++)
            {
                for (int i = 0; i < Count; i++)
                {
                    ref Fish f = ref pool[i];
                    if (f.State != Phase.Loose) continue;
                    f.OldA = f.A; f.OldB = f.B;
                    f.A += Slide(f.VA, gravity) * Dt;
                    f.B += Slide(f.VB, gravity) * Dt;
                    if (f.Firm < Rest) f.Firm += Slump;
                }
                for (int pass = 0; pass < 3; pass++)
                {
                    for (int i = 0; i < Count; i++)
                    {
                        ref Fish f = ref pool[i];
                        if (f.State != Phase.Loose) continue;
                        for (int j = i + 1; j < Count; j++)
                        {
                            ref Fish other = ref pool[j];
                            if (other.State != Phase.Loose ||
                                V.DistanceSquared(f.Center, other.Center) > .40f * .40f) continue;
                            float room = f.Firm == 1 && other.Firm == 1 ? Radius : Radius * (f.Firm + other.Firm) * .5f;
                            Separate(ref f.A, ref other.A, room);
                            Separate(ref f.A, ref other.B, room);
                            Separate(ref f.B, ref other.A, room);
                            Separate(ref f.B, ref other.B, room);
                        }
                        if (Push(ref f.A, port) | Push(ref f.B, port)) touches[0]++;
                        if (Push(ref f.A, starboard) | Push(ref f.B, starboard)) touches[1]++;
                        SpineConstraint(ref f);
                        Hold(ref f.A);
                        Hold(ref f.B);
                    }
                }
                for (int i = 0; i < Count; i++)
                {
                    ref Fish f = ref pool[i];
                    if (f.State != Phase.Loose) continue;
                    f.VA = Limit((f.A - f.OldA) / Dt);
                    f.VB = Limit((f.B - f.OldB) / Dt);
                    if (!Open || !Leaves(i, f.Center)) continue;
                    f.State = Phase.Falling;
                    Falling++;
                }
            }
        }
    }
}
