using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // The Sounding's map: a boat fits at the berth and along every named route, with enough water under it.
        static void SoundingChart()
        {
            Check(SoundingWater.Clearance(Harbor.Berth)>10 && SoundingWater.Clearance(SoundingWater.P(20,20))<0,"Berth or land");
            Check(SoundingWater.Names.Length==SoundingWater.Routes.Length,"Route names");
            for(int r=0;r<SoundingWater.Routes.Length;r++)
            {
                var route=SoundingWater.Routes[r]; // Turns of one route, world metres.
                for(int i=1;i<route.Length;i++)
                {
                    int steps=(int)V.Distance(route[i-1],route[i])+1; // One check a metre.
                    for(int s=0;s<=steps;s++)
                    {
                        V p=V.Lerp(route[i-1],route[i],(float)s/steps);
                        float gap=SoundingWater.Clearance(p),deep=SoundingWater.Depth(p); // Open water beside the boat and under it, metres.
                        Check(gap>9,SoundingWater.Names[r]+" is blocked before turn "+i+", gap "+gap);
                        Check(deep>4,SoundingWater.Names[r]+" is too shallow before turn "+i+", depth "+deep);
                    }
                }
            }
            // The measured floor: a harbor of some 8 m, and deep water in the bay.
            float harbor=SoundingWater.Depth(Harbor.Berth),bay=SoundingWater.Depth(SoundingWater.P(1900,1400));
            Check(harbor>5 && harbor<12 && bay>100,"Sea floor, harbor "+harbor+", bay "+bay);
        }
    }
}
