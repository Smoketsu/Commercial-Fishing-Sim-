using System.IO;

namespace Minnow
{
    /// <summary>
    /// What the dock pays, as numbered lists. A contract names its list and keeps it to its last day, so a later list never changes a sale already in a save.
    /// Guide: Docs/Prices.md.
    /// </summary>
    public static class Prices
    {
        public const byte First=0;     // The list of every company from before the lists had numbers.
        public const byte Now=1;       // The list of every contract signed today. Saved by number: to change a price that has been published, add a list and raise this.
        public static byte At {get;private set;}=Now; // The list of the trip being sailed. Rod fish and the labels over fish are priced by it.
        /// <summary>Sets At. Called wherever the region of a trip is set. list: of the contract.</summary>
        public static void Use(byte list)=>At=list;

        /// <summary>Cents for one fresh animal of the usual size. See FishMark.Worth for the others. fish: its kind. list: First to Now.</summary>
        public static int Of(MarketFish fish,byte list)=>fish switch {
            MarketFish.Mackerel=>2500, MarketFish.Herring=>3750, MarketFish.Cod=>4000, MarketFish.Halibut=>5500,
            MarketFish.KingCrab=>list==First?1250:2500,
            MarketFish.JonahCrab=>list==First?1250:2500,
            MarketFish.Shrimp=>3750,   // A scoop of shrimp.
            MarketFish.Squid=>3750,    // Ten squid.
            MarketFish.Pollock=>2500, MarketFish.Salmon=>3750, MarketFish.Tuna=>60000, MarketFish.Skipjack=>3750, MarketFish.Scallop=>3750,
            _=>throw new InvalidDataException("Unpriced species") };
        /// <summary>Cents for a gutted cod of the usual size.</summary>
        public static int CutCod(byte list)=>5000;
        /// <summary>Cents for a fresh rod fish of the usual size, whatever its kind.</summary>
        public static int Rod(byte list)=>2500;
        /// <summary>Dollars a company with this list for contract one begins with.</summary>
        public static int Start(byte list)=>200;
        /// <summary>True for a list this build knows.</summary>
        public static bool Known(byte list)=>list<=Now;
    }
}
