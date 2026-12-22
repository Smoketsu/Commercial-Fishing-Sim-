using UnityEngine;

namespace Minnow
{
    /// <summary>Everything needed to dress a crew member. The boat and the main menu point at the same one.</summary>
    public sealed class CrewCloset : ScriptableObject
    {
        public TextAsset wardrobe;                               // Wardrobe.json.
        public GameObject heads;                                 // Every head part, shared by all bodies.
        public GameObject[] bodies;                              // One model per body, with its outfits.
        public Material[] paints;                                // One per set of textures, named after it: Skin, Hair, Gear, Fisherman-oilskins and so on.
        CrewWardrobe clothes;
        public CrewWardrobe Clothes=>clothes??=JsonUtility.FromJson<CrewWardrobe>(wardrobe.text);
    }
}
