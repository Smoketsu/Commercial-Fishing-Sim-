# The Sounding

The last region, for contract six onward. **Status:** only its map exists. It is not in `Region.All`, so no contract can go there, and no code outside its own check uses it. Its look comes first.

It is **Seward, Alaska**, at true size: one real commercial fishing port, with nothing mixed in from other places. The first version mixed the Bay of Fundy, Newfoundland and Seward, and looked strange. Its three art rounds are in the history of this file's branch.

## Where the data comes from

| Part | Source |
| --- | --- |
| Shoreline, breakwaters, docks, floats | [Overture Maps](https://overturemaps.org), © OpenStreetMap contributors, ODbL. Needs a line in the game's credits |
| Sea floor | [USGS Data Series 374](https://pubs.usgs.gov/ds/374/), heights from mean high water. Public domain |

The survey uses the old 1927 map datum. Its points were moved 116 m west and 60 m south, which is where its waterline matches the mapped shore best.

## The chart

The chart is turned, so that its east is Seward's south and its north is Seward's east. The long fish dock then stands exactly where every region has its first pier, and the boat starts at its end. Height 0 is mean high water.

The tide at Seward falls about 3 m. Depths are measured from high water, so take 3 m off for low tide. The wide mud flats at the head of the bay (north of the ship dock on the chart) are under a metre or two at high water. `Depth` knows that, but `Clearance` does not.

The kraken is parked. The deep water in the chart's north-east is left empty for it.

## Names and values

All in [SoundingWater.cs](../Assets/Minnow/Core/SoundingWater.cs), which [chart.py](../Tools/Seward/chart.py) writes.

| Name | Meaning |
| --- | --- |
| `Width`, `Height` | Size of the chart: 2,000 by 1,500 m |
| `P`, `EN` | Chart metres to world point, and back |
| `Land` | Shore and rock breakwaters. Boats stop at these lines |
| `Docks` | Fish docks, ship dock and coal loader |
| `Floats` | Floats, with room for the boats tied to them. That room is a guess |
| `Mark.Point`, `Radius` | Middle and reach of a cluster of piles |
| `Piles` | All pile clusters that stand alone |
| `Routes`, `Names` | Clear ways out from the berth, and what they are called |
| `Floor`, `Step`, `Columns` | Measured depth in whole metres, 25 m between numbers, and numbers in one row |
| `Depth` | Metres of water at a point |
| `Clearance` | Metres to the nearest of all these, or to the chart's edge |

Check: `dotnet run -c Release --project Tools/Checks -- only Sounding`.
