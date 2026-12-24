using System;
using System.Linq;
using V = System.Numerics.Vector3;

namespace Minnow.Icing
{
    // The lesson with Ice Strait's mallet and pusher, on Tin Minnow beside the pier, where no new ice forms.
    // How lessons work is in Core/Tutorial.cs. Guide: Docs/Tutorials.md.
    public static class IceTutorial
    {
        const int Load = 24000;                  // g of ice put on each of the two places. Six strikes.
        const float Hand = 1.1f;                 // m above the deck, for a marker at the rack

        // w: the host's rules.
        public static Tutorial Make(Watch w)
        {
            int rail = Index("SR2"), roof = Index("RF1"); // Patches with ice, both on the side away from the quay and close to the rack.
            bool iced = false;                   // the ice has been put aboard
            bool Has(Tool tool) => w.IceHands.Any(h => h.Has && h.Tool == tool);
            bool Clean(int i) => iced && w.Ice.Attached[i] < IceField.Skin;
            // Ice that froze on since doesn't count, or a pusher could never finish out in the spray.
            bool Swept() => w.Ice.Cracked[roof] == 0 && w.Ice.LooseGrams() == 0;
            Func<V?> At(int i) => () => new V((float)BoatIce.Plan.Patches[i].S, (float)BoatIce.Plan.Patches[i].U, (float)BoatIce.Plan.Patches[i].F);
            Func<V?> rack = () => BoatIce.Rack + V.UnitY * Hand;
            void Help(Frame hull)
            {
                w.Park(hull);                    // Anchored, so she can't drift off into freezing spray.
                if (iced || w.Ice == null) return; // The trip fits the ice just before its first tick.
                iced = true;
                w.Ice.Place(rail, Load); w.Ice.Place(roof, Load);
            }
            V? Heap()                            // the loose ice, wherever it slid to
            {
                foreach (var c in w.Ice.Loose) if (c.Grams > 0) return new V((float)c.S, .3f, (float)c.F);
                return null;
            }
            return new Tutorial(TutorialKind.Ice, "No ice forms in shelter or at piers", new[]
            {
                new TutorialStep("Take the mallet", () => Has(Tool.Mallet) || Clean(rail) && Clean(roof), rack, "Too much ice puts a rail under"),
                new TutorialStep("Break the rail ice", () => Clean(rail), At(rail), "It falls straight into the sea"),
                new TutorialStep("Break the roof ice", () => Clean(roof), At(roof), "This lands on deck and still weighs"),
                new TutorialStep("Swap it for the pusher", () => Has(Tool.Pusher) || Swept(), rack, "Put the mallet down first"),
                new TutorialStep("Push the ice overboard", Swept, Heap, "Keep the blade down and walk"),
            }, Help, at => (at == 1 || at == 2) && !Has(Tool.Mallet) ? 0 : at == 4 && !Has(Tool.Pusher) ? 3 : at);
        }
        static int Index(string id) => Array.FindIndex(BoatIce.Plan.Patches, p => p.Id == id); // id: a patch's name, see BoatIce.
    }
}
