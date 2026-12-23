using UnityEngine;

namespace Minnow
{
    // What one region's coast is painted with. It lies in a Resources folder and not in the scene, because Unity loads everything a scene
    // holds at the main menu. SeaTrial.Kit loads it when the crew may sail there.
    public sealed class CoastSurfaces : ScriptableObject
    {
        public const string Folder="Coasts/"; // Where the kits are, inside Resources. Each is named after its RegionId.
        public Material[] materials;          // One for each of the scenery's surfaces, in their order.
        public TextAsset scans;               // Shapes of the White Shelf's scanned rock. Null for other regions.
    }
}
