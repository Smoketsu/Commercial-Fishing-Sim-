using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // The Sounding's map: a boat fits at the berth and along every named route, and nothing stands inside anything else.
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
                        float gap=SoundingWater.Clearance(V.Lerp(route[i-1],route[i],(float)s/steps)); // Metres of open water there.
                        Check(gap>9,SoundingWater.Names[r]+" is blocked before turn "+i+", gap "+gap);
                    }
                }
            }
            var marks=new System.Collections.Generic.List<SoundingWater.Mark>(); // Every rock, weir and house.
            marks.AddRange(SoundingWater.Pots);marks.AddRange(SoundingWater.Weirs);marks.AddRange(SoundingWater.Houses);
            for(int i=0;i<marks.Count;i++)
            {
                foreach(var shore in SoundingWater.Land)Check(BellWater.Gap(marks[i].Point,shore)>marks[i].Radius,"Mark "+i+" touches the shore");
                for(int j=0;j<i;j++)
                    Check(V.Distance(marks[i].Point,marks[j].Point)>marks[i].Radius+marks[j].Radius,"Marks "+i+" and "+j+" touch");
            }
        }
    }
}
