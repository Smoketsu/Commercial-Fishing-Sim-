using System;

namespace Minnow
{
    // The sonar by itself, for the person at the wheel. The same picture as on the chart table.
    public sealed partial class Plotter
    {
        const int SonarX=742,SonarY=84;            // Its top left corner on the whole screen, pixels.
        public const int SonarW=436,SonarH=338;    // Its size, pixels. The fish's name, direction and distance fit at the bottom.
        public readonly byte[] SonarPixels=new byte[SonarW*SonarH*4]; // RGBA, bottom row first, as a texture wants it.
        // Draws only the sonar, which is far cheaper than Draw. Use a plotter of its own, since it paints over the chart's.
        // f: the boat. state: the shared chart with the fish on it.
        public void Sonar(Frame f,PlotState state)
        {
            Fill(SonarX,SonarY,SonarW,SonarH,0x061820);
            Sector(f,state,false);
            for(int row=0;row<SonarH;row++) // row: counted from the bottom.
                Buffer.BlockCopy(Pixels,4*((H-SonarY-SonarH+row)*W+SonarX),SonarPixels,4*row*SonarW,4*SonarW);
        }
    }
}
