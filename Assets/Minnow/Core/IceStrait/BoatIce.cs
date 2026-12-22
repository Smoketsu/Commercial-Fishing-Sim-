using System;
using System.IO;
using V = System.Numerics.Vector3;

namespace Minnow.Icing
{
    // Orders a player sends. Lower and Raise move a pusher's blade.
    public enum IceAct : byte { TakeMallet, TakePusher, PutAway, Strike, Lower, Raise }
    // What one crew member is doing about the ice.
    public struct IceHand
    {
        public bool Has;             // a tool is in hand
        public Tool Tool;            // which one, when Has is set
        public bool Down;            // the pusher's blade is on the deck
        public byte Since;           // ticks since the last strike, stops at 255
        public Reply Said;           // answer to the last order
    }

    // Ice on a boat that sails in the main game. White Shelf's weather, ice and strike rules, on the real deck.
    // Deck metres: F is the game's Z, S its X and U its Y.
    public static class BoatIce
    {
        public const double Grab = 1.1; // m from the tool rack to the person taking a tool
        static Patch P(string id, double s, double f, double u, double area, double ns, double nf, double open = 1, double up = 0, double df = 0, double glide = 0) =>
            new Patch { Id = id, S = s, F = f, U = u, Area = area, NS = ns, NF = nf, Open = open, Up = up, DF = df, Glide = glide };

        // RF2 slides past the fish chest, where there is room to push.
        // Ice struck off a rail falls outboard. Ice from the roof, house and net drum lands on deck and has to be pushed off.
        static readonly IcePlan small = new IcePlan
        {
            Patches = new[]
            {
                P("SR1", 2.3, -3.5, .95, 2, 1, 0), P("SR2", 2.3, -.4, .95, 2, 1, 0), P("SR3", 2.3, 2.7, .95, 2, 1, 0),
                P("PR1", -2.3, -3.5, .95, 2, -1, 0), P("PR2", -2.3, -.4, .95, 2, -1, 0), P("PR3", -2.3, 2.7, .95, 2, -1, 0),
                P("RF1", 1, 1.5, 2.6, 2, .7, .5, .9, .3, -1, 1.6), P("RF2", -1, 1.5, 2.6, 2, -.7, .5, .9, .3, -1, 3),
            },
            Bite = 4000, Stern = -5.1, Bow = 5.1, Sill = .3, Half = f => 2.3, Eject = Clear
        };
        static readonly IcePlan big = new IcePlan
        {
            Patches = new[]
            {
                P("SR1", 3.3, -6.5, 1, 11, 1, 0), P("SR2", 3.3, -2, 1, 11, 1, 0), P("SR3", 3.3, 1.8, 1, 11, 1, 0),
                P("PR1", -3.3, -5.4, 1, 11, -1, 0), P("PR2", -3.3, -2, 1, 11, -1, 0), P("PR3", -3.3, 2.2, 1, 11, -1, 0),
                P("HS1", 2.3, 3.2, 3.5, 9, .8, .6, .9, .2, -1, 2.2), P("HS2", -2.3, 3.2, 3.5, 9, -.8, .6, .9, .2, -1, 1.85),
                P("DR1", -2.2, -7.7, 2.1, 8, -.8, 0, .7, .3, 1, 1.4),
            },
            Bite = 20000, Stern = -8.6, Bow = 3.2, Sill = .3, Half = f => 3.3, Eject = Clear
        };
        // The boat Deck says is sailing.
        public static IcePlan Plan => Deck.Big ? big : small;
        // Where someone stands to take a tool: against the cabin's aft wall, or beside the chute guard on the Blue Heron.
        public static V Rack => Deck.Big ? new V(2.5f, 0, -.8f) : new V(1.25f, 0, .35f);
        // Sideways pull of the ice, kg times metres off the middle, that puts the low rail under. Tuned in Docs/Ice-Strait.md.
        public static double Awash => Deck.Big ? 11000 : 900;

        // Slides a loose piece out of the nearest face of any solid fitting it has drifted into.
        static void Clear(ref double s, ref double f)
        {
            const double gap = .2; // m kept between the piece and the face so a pusher can get at it
            var plan = Plan;
            foreach (var b in Deck.Blocks)
            {
                double s0 = b.Centre.X - b.Size.X / 2, s1 = b.Centre.X + b.Size.X / 2, f0 = b.Centre.Z - b.Size.Z / 2, f1 = b.Centre.Z + b.Size.Z / 2; // faces, m
                if (b.Centre.Y - b.Size.Y / 2 > .4 || b.Centre.Y + b.Size.Y / 2 < .1) continue; // overhead, or level with the deck
                // The rails, the transom and the bow are the edges Sill, Stern and Bow already hold ice at.
                if (s0 > plan.Half(f) - .5 || s1 < .5 - plan.Half(f) || f1 < plan.Stern || f0 > plan.Bow) continue;
                if (s <= s0 - gap || s >= s1 + gap || f <= f0 - gap || f >= f1 + gap) continue;
                double a = s - s0 + gap, c = s1 + gap - s, d = f - f0 + gap, e = f1 + gap - f; // depth past each face, m
                // Fittings against a rail leave only their inboard side free.
                if (s0 < .6 - plan.Half(f)) a = 99;
                if (s1 > plan.Half(f) - .6) c = 99;
                double least = Math.Min(Math.Min(a, c), Math.Min(d, e));
                if (least == a) s = s0 - gap; else if (least == c) s = s1 + gap; else if (least == d) f = f0 - gap; else f = f1 + gap;
            }
        }

        // Can someone standing at feet and facing yaw degrees hit this patch? The host and the prompt ask the same question.
        public static bool InReach(V feet, float yaw, int patch)
        {
            if (feet.Y < -.5f || Danger.InCabin(feet)) return false; // below deck or indoors
            var p = Plan.Patches[patch];
            double s = p.S - feet.X, f = p.F - feet.Z, d = Math.Sqrt(s * s + f * f), a = yaw * Math.PI / 180; // offsets, distance and facing
            return d <= IceTrial.Reach && (d < .6 || (s * Math.Sin(a) + f * Math.Cos(a)) / d > .5);
        }
        public static bool AtRack(V feet) => feet.Y > -.5f && IceTrial.Far(feet.X, feet.Z, Rack.X, Rack.Z) < Grab;
    }

    // What a screen needs to show the ice, sent whole every time so someone who joins late needs nothing else.
    public sealed class IceState
    {
        public const int MostBytes = 530,         // 29 + 10 a patch + 10 a heap, for the bigger boat
            BoatByte = 8, BigBit = 8;             // which byte says what boat it is, and the bit that is set for the Blue Heron
        public int Tick, Sea;                     // host tick, 0 when there is no ice, and the trip it belongs to
        public bool Freezing;                     // spray is freezing on now
        public byte Wash;                         // side taking water over the rail, as Bilge.Port or Bilge.Starboard
        public byte Spray;                        // 0..100, how much is coming aboard
        public readonly int[] Attached = new int[BoatIce.Plan.Patches.Length], // g frozen on each patch
            Cracked = new int[BoatIce.Plan.Patches.Length];                    // g broken and still falling
        public readonly ushort[] Revision = new ushort[BoatIce.Plan.Patches.Length]; // strikes each patch has taken
        public readonly Chunk[] Loose = new Chunk[IceField.Slots];             // heaps on deck
        public readonly IceHand[] Hands = new IceHand[6];                      // by crew slot

        public int Grams { get { int g = 0; for (int i = 0; i < Attached.Length; i++) g += Attached[i] + Cracked[i]; foreach (var c in Loose) g += c.Grams; return g; } }
        // Sideways pull of all of it, kg times metres off the middle. Positive to starboard.
        public double Pull { get { double m = 0; for (int i = 0; i < Attached.Length; i++) m += (Attached[i] + Cracked[i]) * BoatIce.Plan.Patches[i].S; foreach (var c in Loose) m += c.Grams * c.S; return m * .001; } }
        public byte[] Write()
        {
            using var m = new MemoryStream(MostBytes); using var w = new BinaryWriter(m);
            w.Write(Tick); w.Write(Sea); w.Write((byte)(Wash | (Freezing ? 4 : 0) | (Deck.Big ? BigBit : 0))); w.Write(Spray);
            for (int i = 0; i < Attached.Length; i++) { w.Write(Attached[i]); w.Write(Cracked[i]); w.Write(Revision[i]); }
            foreach (var h in Hands) { w.Write((byte)((h.Has ? 1 : 0) | (h.Down ? 2 : 0) | (byte)h.Tool << 2)); w.Write(h.Since); w.Write((byte)h.Said); }
            int n = 0; foreach (var c in Loose) if (c.Grams > 0) n++;
            w.Write((byte)n);
            for (int k = 0; k < Loose.Length; k++)
                if (Loose[k].Grams > 0) { w.Write((byte)k); w.Write(Loose[k].Grams); w.Write(Loose[k].From); w.Write((short)(Loose[k].S * 1000)); w.Write((short)(Loose[k].F * 1000)); } // mm
            return m.ToArray();
        }
        // Null for a damaged message, or one written on the other boat.
        public static IceState Read(byte[] raw)
        {
            if (raw == null || raw.Length > MostBytes) return null;
            try
            {
                using var r = new BinaryReader(new MemoryStream(raw));
                var s = new IceState { Tick = r.ReadInt32(), Sea = r.ReadInt32() };
                byte bits = r.ReadByte();
                if ((bits & BigBit) != 0 != Deck.Big) return null;
                s.Wash = (byte)(bits & 3); s.Freezing = (bits & 4) != 0; s.Spray = r.ReadByte();
                for (int i = 0; i < s.Attached.Length; i++) { s.Attached[i] = r.ReadInt32(); s.Cracked[i] = r.ReadInt32(); s.Revision[i] = r.ReadUInt16(); }
                for (int i = 0; i < 6; i++) { byte b = r.ReadByte(); s.Hands[i] = new IceHand { Has = (b & 1) != 0, Down = (b & 2) != 0, Tool = (Tool)(b >> 2 & 1), Since = r.ReadByte(), Said = (Reply)r.ReadByte() }; }
                for (int n = r.ReadByte(); n > 0; n--)
                {
                    int k = r.ReadByte();
                    s.Loose[k] = new Chunk { Grams = r.ReadInt32(), From = r.ReadByte(), S = r.ReadInt16() * .001, F = r.ReadInt16() * .001 };
                    if (s.Loose[k].From >= s.Attached.Length) return null;
                }
                return r.BaseStream.Position == raw.Length ? s : null;
            }
            catch (Exception e) when (e is IOException || e is IndexOutOfRangeException) { return null; }
        }
    }
}
