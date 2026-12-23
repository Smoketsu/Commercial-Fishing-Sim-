using System;
using System.Linq;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Every line of the key list starts with a key the game can draw, and each group shows once.
        static void MenuKeys()
        {
            foreach(Boat boat in Enum.GetValues(typeof(Boat)))foreach(RailKit rig in Enum.GetValues(typeof(RailKit)))for(int i=0;i<8;i++)
            {
                var groups=MenuWords.Keys(boat,rig,(i&1)!=0,(i&2)!=0,(i&4)!=0);
                foreach(var line in groups.SelectMany(g=>g.Lines))
                {
                    var parts=PromptLine.Read(line);
                    Check(parts.Count==1 && parts[0].Keys.Length>0,"no key in: "+line);
                    // The page has room for about 24 letters on a line.
                    Check((parts[0].Before==""?0:parts[0].Before.Length+2)+parts[0].Words.Length<=24,"too long: "+line);
                }
                Check(groups.Select(g=>g.Title).Distinct().Count()==groups.Count,"a group twice");
            }
        }
        // What an ad says an item catches is what the company may then land.
        static void MenuCatches()
        {
            foreach(Installation item in Enum.GetValues(typeof(Installation)))foreach(var fish in MenuWords.Catches(item))
            {
                Check(Commercial.Permits(fish,owned=>owned==item),$"{item} does not land {fish}");
                Check(CommercialHold.Price(fish)>0,"no price for "+fish);
            }
        }
    }
}
