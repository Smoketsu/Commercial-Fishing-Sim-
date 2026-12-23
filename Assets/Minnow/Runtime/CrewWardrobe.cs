using System;
using UnityEngine;

namespace Minnow
{
    /// <summary>What Tools/Crew/build.py wrote to Wardrobe.json: every slot, the three bodies, the tints and the six usual looks.</summary>
    [Serializable]
    public sealed class CrewWardrobe
    {
        [Serializable] public sealed class Slot
        {
            public string Key,Title;                             // body, outfit, skin, eyes, nose, mouth, beard, hair, dye or hat, and its name on screen.
            public string[] Items;                               // Everything to choose from. "none" leaves the slot bare.
        }
        [Serializable] public sealed class Shape
        {
            public string Key;                                   // Name of the body's FBX.
            public Vector3 Face,Stretch;                         // Middle of its head in metres, and how far the shared head parts are stretched to fit.
            public float Beard,Mane;                             // Degrees a beard is lifted off the chest, and long hair off the shoulders, with the head level. Below 0 there is room to spare.
        }
        [Serializable] public sealed class Look {public int[] Worn;} // One item index per slot.
        public Slot[] Slots;
        public Shape[] Shapes;                                   // Same order as the body slot's items.
        public string[] Skins,Dyes;                              // sRGB hex of each skin tone and hair colour, in slot order.
        public Look[] Looks;                                     // The six crew places before anyone chooses.

        const string Saved="minnow.crewLook";                    // PlayerPrefs key. Not part of any company save.
        /// <summary>This player's own look, or 0 before they have made one.</summary>
        public static ulong Mine
        {
            get=>ulong.TryParse(PlayerPrefs.GetString(Saved),out ulong look) ? look:0;
            set{PlayerPrefs.SetString(Saved,value.ToString());PlayerPrefs.Save();}
        }
        /// <summary>The items worn in look. place: crew place, 0 to 5, whose usual look fills in when nobody has chosen.</summary>
        public int[] Worn(ulong look,int place)=>CrewLook.Unpack(look,Array.ConvertAll(Slots,s=>s.Items.Length),Looks[place%Looks.Length].Worn);
        /// <summary>Index of the slot called key.</summary>
        public int Find(string key)=>Array.FindIndex(Slots,s=>s.Key==key);
        /// <summary>True when the piece called name, such as hat_duck, belongs on a crew member in worn.</summary>
        public bool Wears(int[] worn,string name)
        {
            if(name.StartsWith("body_"))return true;
            for(int i=0;i<Slots.Length;i++)if(name==Slots[i].Key+"_"+Slots[i].Items[worn[i]])return true;
            return false;
        }
    }
}
