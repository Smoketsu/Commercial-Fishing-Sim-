namespace Minnow.Heron
{
    // Centroid of a triangle in the packed B3.3 UV32 atlas, Unity UV origin.
    public static class HeronOptics
    {
        public static bool Backlit(bool dial,float u,float v)
        {
            float x=u*4096,y=(1-v)*4096;
            if(dial)return y>3904 && y<4096 && x>1880 && x<2920;
            return y>2960 && y<3362 && (x<570 || x>580 && x<1150);
        }
    }
}
