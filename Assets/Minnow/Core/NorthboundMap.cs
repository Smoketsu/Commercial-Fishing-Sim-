namespace Minnow
{
    // Written by Tools/Northbound/R6/DeckMap.py from the real ship. Do not edit by hand.
    // Raw deflate of [layer, along, across] bytes, highest footing first. Byte 0: nobody can stand here.
    // 1-249: footing at byte * 0.05 -4 m. From 250: on stair ramp (byte - 250).
    static class NorthboundMap
    {
        public const int Layers=3,Long=684,Wide=184,Ramp=250; // Size of the grid, and the first ramp byte.
        public const float Cell=0.05f,Side=-4.6f,Low=-4f;     // Cell size, port edge and height of byte 0, metres.
        // One row for each stair: metres forward of the transom and height at its foot, then at its head.
        public static readonly float[,] Ramps={
            {8.83f,0f,6.353f,3.15f},
            {8.885f,-2.85f,6.66f,0f},
            {29.79f,-2.85f,27.05f,0f}
        };
        public const string Data=
            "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";
    }
}
