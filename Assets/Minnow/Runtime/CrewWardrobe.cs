using System;
using UnityEngine;

namespace Minnow
{
    /// <summary>What Tools/Crew/export.py wrote to Wardrobe.json: every paint, every piece to wear and the finished looks.</summary>
    [Serializable]
    public sealed class CrewWardrobe
    {
        [Serializable] public sealed class Paint
        {
            public string Key,Hex;                               // Name of the surface, and its usual sRGB colour.
            public float Rough,Metal;                            // 0 polished to 1 matt. 1 is bare metal.
        }
        [Serializable] public sealed class Slot
        {
            public string Key;                                   // outfit, hat, hair, eyewear, boots or extra.
            public string[] Items;                               // Everything that fits there. "none" leaves it bare.
        }
        [Serializable] public sealed class Dye {public string Key,Hex;} // A paint, and the colour that replaces it.
        [Serializable] public sealed class Look
        {
            public string Name,Shape;                            // Who this is, and the name of the body's FBX.
            public string[] Worn;                                // One item per slot, in the order of Slots.
            public Dye[] Dyes;
        }
        public Paint[] Paints;                                   // Left to right on the paint strip.
        public Slot[] Slots;
        public Look[] Looks;                                     // The first six are the six crew places.

        /// <summary>True when look wears the piece called name, such as hat_crab.</summary>
        public bool Wears(Look look,string name)
        {
            for(int i=0;i<Slots.Length;i++)
            {
                string piece=Slots[i].Key+"_"+look.Worn[i];
                // A cap or a bare head fits under the raincoat's hood. Any other hat needs the hood down.
                if(piece=="outfit_raincoat" && Hat(look)!="none" && Hat(look)!="cap")piece+="_down";
                if(piece==name)return true;
            }
            return name.StartsWith("body_");
        }
        string Hat(Look look)=>look.Worn[Array.FindIndex(Slots,s=>s.Key=="hat")];

        /// <summary>Fills strip with look's colours. frost: 0 for none to 1 for white.</summary>
        public void Colour(Texture2D strip,Look look,float frost)
        {
            for(int i=0;i<Paints.Length;i++)
            {
                string hex=Paints[i].Hex;
                foreach(var dye in look.Dyes)if(dye.Key==Paints[i].Key)hex=dye.Hex;
                ColorUtility.TryParseHtmlString("#"+hex,out var colour);
                strip.SetPixel(i,0,Color.Lerp(colour,new Color(.86f,.93f,.96f),frost));
            }
            strip.Apply(false);
        }
    }
}
