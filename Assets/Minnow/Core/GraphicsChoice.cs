using System.Text.RegularExpressions;
namespace Minnow
{
    /// <summary>How much the graphics card is asked to do. The numbers are saved, so keep their order.</summary>
    public enum GraphicsLevel {Low,Medium,High}

    /// <summary>What each graphics level draws, and which one suits a computer. Rules only, so they are tested without Unity.</summary>
    public readonly struct GraphicsChoice
    {
        public readonly float Scale;         // Percent of the screen's width and height the 3D picture is drawn at. Text and menus stay sharp.
        public readonly int ShadowPixels;    // Pixels across each layer of the sun's shadow.
        public readonly int ShadowLayers;    // How often the scene is drawn again for the sun's shadow.
        public readonly float ShadowReach;   // Metres from the eye to the last sun shadow. Farther off, the sun shines through everything, which at dusk lights stripes on shaded cliffs.
        public readonly bool Extras;         // Soft corner shade, contact shadows, light in the fog and mirrored objects.
        public readonly bool FineWater;      // Splits the sea into smaller triangles near the eye. The waves themselves never change.
        public readonly bool FineShore;      // Full trees, their shadows and small quay details at Gull Inlet.
        public readonly bool Polish;         // Glow around bright lights, and sharpened edges when a smaller picture is enlarged.
        public readonly int Halved;          // How often the width and height of the pictures on models are halved. 1 takes a quarter of the memory.
        GraphicsChoice(float scale,int pixels,int layers,float reach,bool extras,bool water,bool shore,bool polish,int halved)
        {
            Scale=scale;ShadowPixels=pixels;ShadowLayers=layers;ShadowReach=reach;Extras=extras;FineWater=water;FineShore=shore;Polish=polish;Halved=halved;
        }
        /// <summary>High is the picture the game had before there was a choice, with longer sun shadows.</summary>
        public static GraphicsChoice Of(GraphicsLevel level)=>
            level==GraphicsLevel.Low ? new GraphicsChoice(60,1024,2,120,false,false,false,false,1):
            level==GraphicsLevel.Medium ? new GraphicsChoice(80,1024,4,250,false,true,true,true,0):
            new GraphicsChoice(100,2048,4,500,true,true,true,true,0);

        /// <summary>The level for a computer that has not chosen one.</summary>
        /// <param name="card">Name of the graphics card, as Unity reports it.</param>
        /// <param name="memory">Its video memory in megabytes. A built-in one may report the computer's own memory, so its name counts first.</param>
        public static GraphicsLevel Suggest(string card,int memory)
        {
            card=card ?? "";
            bool Has(string pattern)=>Regex.IsMatch(card,pattern,RegexOptions.IgnoreCase);
            bool builtIn=Has("Intel") && !Has(@"Arc.*\b[AB]\d{3}")            // Only Arc A and B cards, such as A770, are separate cards.
                || Has("Radeon") && !Has(@"\bRX\b|\bPro\b|Radeon VII")
                || Has("Basic Render|Remote Display|llvmpipe|VMware|VirtualBox"); // No card at all.
            if(builtIn || memory<3500)return GraphicsLevel.Low;
            return memory<7000 ? GraphicsLevel.Medium:GraphicsLevel.High;
        }
    }
}
