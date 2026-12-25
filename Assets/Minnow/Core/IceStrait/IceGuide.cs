using System;
using V = System.Numerics.Vector3;

namespace Minnow.Icing
{
    // Words and aim for the ice, shared by every screen. It only reads.
    public static class IceGuide
    {
        // The iced patch nearest the middle of the view, or -1. feet: deck metres. yaw, pitch: degrees, pitch positive down. eye: eye height, metres.
        public static int Aim(IceState s, V feet, float yaw, float pitch, float eye)
        {
            float a = yaw * MathF.PI / 180, b = pitch * MathF.PI / 180;                                  // the same angles in radians
            var look = new V(MathF.Sin(a) * MathF.Cos(b), -MathF.Sin(b), MathF.Cos(a) * MathF.Cos(b)); // where the person looks, on deck
            int best = -1; float close = -2;
            for (int i = 0; i < s.Attached.Length; i++)
            {
                if (s.Attached[i] < IceField.Skin || !BoatIce.InReach(feet, yaw, i)) continue;
                var p = BoatIce.Plan.Patches[i];
                float dot = V.Dot(look, V.Normalize(new V((float)p.S, (float)p.U, (float)p.F) - feet - V.UnitY * eye)); // 1 straight ahead
                if (dot > close) { close = dot; best = i; }
            }
            return best;
        }
        public static bool AtRack(V feet) => BoatIce.AtRack(feet) && Deck.Nearby(feet, Mode.Deck, 0) == Fixture.None;
        // Prompt for one person's hands, or null when the ice has nothing to say. aim: what Aim gave.
        // other: what else a key does where they stand with a tool, or null. It comes second, because only two actions fit on the screen.
        public static string Hint(IceState s, IceHand h, int aim, V feet, string other = null)
        {
            if (!h.Has) return AtRack(feet) ? "E  Take mallet     R  Take pusher" : null;
            string also = string.IsNullOrWhiteSpace(other) ? "" : "     " + other;
            if (h.Tool == Tool.Pusher) return "Hold LMB  Push ice overboard" + also + "     G  Put down";
            if (aim < 0) return "G  Put down mallet" + also;
            if (IceField.Full(BoatIce.Plan, aim, s.Cracked, s.Loose)) return "Push the loose ice overboard first     G  Put down";
            string left = s.Attached[aim] < 1000 ? "under 1" : ((s.Attached[aim] + 500) / 1000).ToString(); // Kilograms on the patch.
            return $"Hold LMB  Break ice, {left} kg     G  Put down";
        }
        // Total and the side it hangs on. bad: enough to start worrying.
        public static string Load(IceState s, out bool bad)
        {
            double pull = s.Pull, lean = Math.Abs(pull) / BoatIce.Awash; // kg m, and the share of what puts a rail under
            bad = lean > .5;
            return $"Ice   {s.Grams / 1000} kg" + (lean < .25 ? "" : pull < 0 ? "   Heavy to port" : "   Heavy to starboard");
        }
        public static string Sky(IceState s, out bool bad)
        {
            bad = s.Wash != 0 || s.Spray > 20;
            return s.Wash != 0 ? (s.Wash == Bilge.Port ? "Port" : "Starboard") + " rail under   Clear the ice" : s.Freezing ? $"Freezing spray   {s.Spray}%" : "Sheltered   No ice forming";
        }
    }
}
