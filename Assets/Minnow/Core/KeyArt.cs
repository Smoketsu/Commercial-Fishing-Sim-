using System;

namespace Minnow
{
    public enum KeyShape { Cap,Left,Right,Middle }

    /// <summary>
    /// Paints the pictures of a key and of a mouse with one button lit, once, when the scene loads. Sizes are in readout units.
    /// Rows start at the bottom and each pixel is four bytes: red, green, blue, alpha. Guide: Docs/Prompts.md.
    /// </summary>
    public static class KeyArt
    {
        public const int Scale=3;                         // Pixels for one unit, so it stays sharp on a large screen.
        public const int High=40;                         // Height of every picture.
        public const int CapWide=40,MouseWide=30;         // Widths. A wider key repeats the middle of the cap.
        public const int CapEnd=16;                       // Part at each end of the cap that keeps its shape.
        const int Ring=0x0A2433,Cream=0xFFF3DC,Lip=0xC79F62,Lit=0xEE7A1D; // Outline, face, the key's lower edge, the button to press.

        public static int Wide(KeyShape shape)=>shape==KeyShape.Cap?CapWide:MouseWide;
        // Distance from a point to a box with round corners, below nought inside. x, y: from its middle. a, b: half its size. r: corner.
        static float Box(float x,float y,float a,float b,float r)
        {
            float u=Math.Abs(x)-a+r,v=Math.Abs(y)-b+r;
            return MathF.Sqrt(MathF.Max(u,0)*MathF.Max(u,0)+MathF.Max(v,0)*MathF.Max(v,0))+MathF.Min(MathF.Max(u,v),0)-r;
        }
        public static byte[] Raster(KeyShape shape)
        {
            int w=Wide(shape)*Scale,h=High*Scale;         // Picture size in pixels.
            var image=new byte[w*h*4];
            for(int j=0;j<h;j++)for(int i=0;i<w;i++)
            {
                float x=(i+.5f)/Scale-Wide(shape)*.5f,y=High*.5f-(j+.5f)/Scale; // From the middle, y down.
                int at=(j*w+i)*4;                         // First byte of this pixel.
                for(int c=0;c<3;c++)image[at+c]=(byte)(Ring>>(16-8*c)); // Clear pixels share the outline's colour, so edges stay dark.
                float cover=Math.Clamp(.5f-Scale*(shape==KeyShape.Cap?Box(x,y,19,19,11):Box(x,y,14,19,13)),0,1);
                image[at+3]=(byte)(255*cover);
                // Paints over what is there. distance: below nought inside the shape.
                void Paint(float distance,int colour)
                {
                    float t=Math.Clamp(.5f-Scale*distance,0,1);
                    for(int c=0;c<3;c++)image[at+c]=(byte)MathF.Round(image[at+c]+t*((colour>>(16-8*c)&255)-image[at+c]));
                }
                if(shape==KeyShape.Cap)
                {
                    Paint(Box(x,y,16,16,8),Lip);
                    Paint(Box(x,y+2.5f,16,13.5f,8),Cream);
                    continue;
                }
                float body=Box(x,y,11,16,10);             // The mouse itself.
                Paint(body,Cream);
                float split=y+3;                          // Below nought above the line under the buttons.
                float button=shape==KeyShape.Left?x:shape==KeyShape.Right?-x:MathF.Abs(x)-3.5f; // Below nought on the button to press.
                Paint(MathF.Max(body,MathF.Max(split,button)),Lit);
                Paint(MathF.Max(body,MathF.Abs(split)-1),Ring);
                Paint(MathF.Max(body,MathF.Max(split,MathF.Abs(shape==KeyShape.Middle?MathF.Abs(x)-3.5f:x)-1)),Ring);
            }
            return image;
        }
    }
}
