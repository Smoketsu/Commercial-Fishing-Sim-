using System;
using System.Globalization;
using System.IO;

namespace Minnow
{
    /// <summary>
    /// What the dock pays, as numbered lists. A contract names its list and keeps it to its last day, so a later list never changes a sale already in a save.
    /// The game moves the catch in pieces: one piece is what hangs on a rod, lies in a hand or fills a quarter of a box. Each piece stands for Pack animals.
    /// Guide: Docs/Prices.md.
    /// </summary>
    public static class Prices
    {
        public const byte First=0;     // The list of every company from before the lists had numbers.
        public const byte Now=1;       // The list of every contract signed today, with the prices of real docks. Saved by number: to change a price that has been published, add a list and raise this.
        internal static byte Opening=Now; // The list of contract one of a new company. Only tests change it.
        public static byte At {get;private set;}=Now; // The list of the trip being sailed. Rod fish, labels and counts go by it.
        /// <summary>Sets At. Called wherever the region of a trip is set. list: of the contract.</summary>
        public static void Use(byte list)=>At=list;
        /// <summary>True for a list this build knows.</summary>
        public static bool Known(byte list)=>list<=Now;

        /// <summary>Cents that a real dock pays for one animal of the usual size. Sources: Docs/Prices.md. 0 for a kind nobody buys.</summary>
        public static int Each(MarketFish fish)=>fish switch {
            MarketFish.Mackerel=>50, MarketFish.Herring=>14, MarketFish.Pollock=>400, MarketFish.Salmon=>1050, MarketFish.Cod=>2000, MarketFish.Halibut=>17500,
            MarketFish.Tuna=>260000, MarketFish.Skipjack=>2200, MarketFish.Squid=>72, MarketFish.Shrimp=>5, MarketFish.Scallop=>120,
            MarketFish.JonahCrab=>130, MarketFish.KingCrab=>6800,
            MarketFish.Haddock=>533, MarketFish.Wolffish=>800, MarketFish.Redfish=>34, MarketFish.BlackRockfish=>200, MarketFish.AtkaMackerel=>40, _=>0 };
        /// <summary>Animals that one piece of the catch stands for. Small fish come up by the line or the basket. 1 where a piece is a single animal. list: First to Now.</summary>
        public static int Pack(MarketFish fish,byte list)=>list==First?(fish==MarketFish.Squid?SquidRig.Ten:1):fish switch {
            // These two also come up on the rods, where every kind pays Rod. So a piece of each is worth that much.
            MarketFish.Mackerel=>32, MarketFish.Pollock=>4,
            MarketFish.Haddock=>3, MarketFish.Wolffish=>2, MarketFish.Redfish=>47, MarketFish.BlackRockfish=>8, MarketFish.AtkaMackerel=>40, // Only on the rods.
            MarketFish.Herring=>200, MarketFish.Salmon=>3, MarketFish.Cod=>3, MarketFish.Skipjack=>5,
            MarketFish.Squid=>50, MarketFish.Shrimp=>1000, MarketFish.Scallop=>40, MarketFish.JonahCrab=>20, _=>1 };

        /// <summary>Cents for one fresh piece of the usual size. See FishMark.Worth for the others. list: First to Now.</summary>
        public static int Of(MarketFish fish,byte list)
        {
            if(fish<MarketFish.Mackerel || fish>MarketFish.Scallop)throw new InvalidDataException("Unpriced species");
            return list!=First?Each(fish)*Pack(fish,list):fish switch {
                MarketFish.Mackerel=>2500, MarketFish.Pollock=>2500, MarketFish.Cod=>4000, MarketFish.Halibut=>5500, MarketFish.Tuna=>60000,
                MarketFish.KingCrab=>1250, MarketFish.JonahCrab=>1250, _=>3750 };
        }
        /// <summary>Cents for a piece of gutted cod of the usual size. Gutting adds a quarter.</summary>
        public static int CutCod(byte list)=>Of(MarketFish.Cod,list)*5/4;
        /// <summary>Cents for a fresh piece of rod fish of the usual size, whatever its kind: 32 mackerel at 50 cents, or 4 pollock at $4.</summary>
        public static int Rod(byte list)=>list==First?2500:1600;
        /// <summary>The power of its length that a fish is paid by: 3 is by weight, like a real dock. The first list paid by length. A tuna's size number already goes by weight.</summary>
        public static int Power(MarketFish fish,byte list)=>list==First || fish==MarketFish.Tuna?1:3;

        /// <summary>Animals in so many pieces, as a screen writes it: 1,600. At today's trip's list.</summary>
        public static string Count(MarketFish fish,int pieces)=>Say(pieces*Pack(fish,At));
        /// <summary>The same for a number that is already in animals.</summary>
        public static string Say(int animals)=>animals.ToString("N0",CultureInfo.InvariantCulture);
    }
}
