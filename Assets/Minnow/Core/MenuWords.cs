using System;
using System.Collections.Generic;
using Minnow.Heron;

namespace Minnow
{
    /// <summary>
    /// The words of the desk, the shop and the F1 menu that depend on the boat, the gear or the job. Rules only, so they can be
    /// tested without Unity. SeaTrial.Desk.cs, SeaTrial.Shop.cs and SeaTrial.Pause.cs draw them. Guide: Docs/Menus.md.
    /// </summary>
    public static class MenuWords
    {
        /// <summary>What the shop calls an item.</summary>
        public static string Name(Installation item)=>item switch
        {
            Installation.Net=>"Ring net",Installation.LineKit=>"Longline",Installation.Heron=>"Blue Heron",
            Installation.Northbound=>"Northbound",Installation.Rack=>"Longline rack",Installation.Icer=>"Ice machine",_=>Upgrade.Of(item)?.Name??item.ToString()
        };
        /// <summary>The same in a sentence, such as "a ring net".</summary>
        public static string One(Installation item)=>item is Installation.Heron or Installation.Northbound?"the "+Name(item):
            (item==Installation.Icer?"an ":"a ")+Name(item).ToLowerInvariant();
        /// <summary>What it catches where the company can sail. The ad shows each one with its price.</summary>
        public static MarketFish[] Catches(Installation item)=>Array.FindAll(item switch
        {
            Installation.Net=>new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Salmon},
            Installation.LineKit=>new[]{MarketFish.Cod,MarketFish.Halibut},Installation.Gillnet=>GillRig.Kinds,
            Installation.Heron=>new[]{MarketFish.Mackerel,MarketFish.Herring,MarketFish.Shrimp,MarketFish.Scallop,MarketFish.Pollock,MarketFish.Salmon,MarketFish.Skipjack},Installation.Northbound=>new[]{MarketFish.JonahCrab,MarketFish.KingCrab},_=>Array.Empty<MarketFish>()
        },Region.Holds);
        /// <summary>Why the shop does not sell an item now, or null when it does. b: the company.</summary>
        public static string Closed(Company b,Installation item)
        {
            if(b.Trade==null)return "Not on sale";
            if(b.Trade.Owns(item))return "Yours";
            if(b.Trade.Offered(b,item))return null;
            int cleared=b.Period-(b.Stage==TripStage.Cleared?0:1); // Contracts finished so far.
            if(cleared<Commercial.Opens(item))return $"After contract {Commercial.Opens(item)}";
            if(Upgrade.Of(item)?.Before is Upgrade first && !b.Trade.Owns(first.Item))return "Needs the "+first.Name.ToLowerInvariant();
            if(!Commercial.Allowed(item,cleared,b.Trade.Owns))return item is Installation.Net or Installation.LineKit or Installation.Gillnet?"Only fits Tin Minnow":"Needs the Blue Heron";
            if(b.Trade.Strands(b,item))return "Finish this contract first";
            return "After the next payday";
        }
        public static string Fish(MarketFish fish)=>fish==MarketFish.KingCrab?"King crab":fish==MarketFish.JonahCrab?"Jonah crab":fish.ToString();
        /// <summary>
        /// What a box of rod fish is called on the pay sheet. The books count the fish in a box and not their kinds, and Gull Inlet
        /// has two. place: where the day was fished.
        /// </summary>
        public static string RodFish(RegionId place)=>place==RegionId.GullInlet?"fish":Fish(Region.Of(place).Rod).ToLowerInvariant();
        public static string Weather(TripWeather sky)=>sky switch
        {
            TripWeather.Fair=>"Fair weather",TripWeather.Rough=>"A strong squall every day",TripWeather.Freezing=>"Freezing spray",_=>"Changing weather"
        };

        /// <summary>
        /// The keys for the job the player is on, in groups. A line is written like a prompt: a key, two spaces and what it does.
        /// rig: gear on Tin Minnow's rail. ice: spray freezes here. power: the boat has a power board to work.
        /// practice: no company, so there is nothing to sell.
        /// </summary>
        public static List<(string Title,string[] Lines)> Keys(Boat boat,RailKit rig,bool ice,bool power,bool practice)
        {
            var groups=new List<(string,string[])>{
                ("Walking",new[]{"WASD  Walk","Shift  Run","Space  Jump","E  Use what you look at","G  Put down","Q  Hold on"}),
                ("Wheel",practice?new[]{"E  Take or leave the wheel","WASD  Engine and steering","Hold Space  Hard stop","X  Anchor","C  Outside camera","N  Chart and sonar"}:
                    new[]{"E  Take or leave the wheel","WASD  Engine and steering","Hold Space  Hard stop","X  Anchor","C  Outside camera","N  Chart and sonar","M  Tie up or cast off","Hold H  Sell for the day"})};
            if(boat==Boat.BlueHeron)groups.Add(("Blue Heron",new[]{"E  Use a station","R  Open or latch a rack","G  Put a crate down","Hold Q  Push loose crates","Hold LMB  Sort crabs, shuck"}));
            if(boat==Boat.BlueHeron && PoleRig.Here)groups.Add(("Poles",new[]{"E  Take a pole or throw bait","R  Spray on or off","Look down  Lower the hook","Flick up  Swing the fish aboard","G  Hang the pole up"}));
            else if(boat==Boat.Northbound)groups.Add(("Crab pots",new[]{"E  Use a station","LMB  Winch and brake","RMB  Guide, hook and pull","G  Put a basket down"}));
            else if(rig==RailKit.Net)groups.Add(("Ring net",new[]{"E  Take winch or marker","LMB  Pay out","Shift + LMB  Close, then haul","RMB  Brake","X  Stop","R  Take a fish"}));
            else if(rig==RailKit.Longline)groups.Add(("Longline",new[]{"Hold LMB  Bait at a tub","E  Next step","LMB  Run the line","Shift + LMB  Run it slowly","RMB  Brake","R  Let line out",
                "X  Emergency stop","Shift + X  Unlock cutting","Z  Cut the hook","Shift + Z  Cut the line","Ctrl + Z  Give up the line"}));
            else if(rig==RailKit.Squid)groups.Add(("Squid",new[]{"E  Take line or lamps","RMB  Let line out","LMB + RMB  Haul in turn","R  Take squid","G  Put down","X  Cut line, lamps out","W + S  Lamps on or off","A + D  Lean the lamps"}));
            else if(rig==RailKit.Gill)groups.Add(("Gillnet",new[]{"E  Throw, hook, free fish","Hold LMB  Haul","R  Take fish","G  Put down","X  Let go, throw back"}));
            else if(rig==RailKit.Tuna)groups.Add(("Tuna",new[]{"E  Use what you stand at","LMB  Wind or throw","RMB  Ease or tighten the drag","LMB + RMB  Pull in turn","R  Rope the tail","G  Tip the ice out"}));
            if(boat==Boat.TinMinnow && rig is RailKit.None or RailKit.Gill)groups.Add(("Rod",new[]{"R  Take rod, fish or box","LMB  Cast, strike and wind","RMB  Ease the line","X  Cut the line","B  Change bait"}));
            groups.Add(("Trouble",new[]{"P  Bilge pump","T  Take a patch","LMB  Tighten bolts","B  Clear the intake"}));
            if(ice)groups.Add(("Ice",new[]{"E  Take the mallet","R  Take the pusher","Hold LMB  Swing or push","G  Put it down"}));
            if(power)groups.Add(("Power board",new[]{"U  Use","Y  Select","J  Release","K  Stop"}));
            groups.Add(("Crew",new[]{"V  Radio, or deckhand","MMB  Point, hold for orders","E  Pull up a crewmate","I  Take a break","L  Rock paper scissors","Tab  Money and catch"}));
            return groups;
        }
    }
}
