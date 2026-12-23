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

The chart is turned, so that its east is Seward's south and its north is Seward's east. The long fish dock then stands exactly where every region has its first pier, and the boat starts at its end. Height 0 is mean high water. Two pieces are wider than in the real harbor, because the game needs them: the pier crews walk on and the quay beside it.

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
| `Others` | Bridges down to the floats, buildings that reach over the water, and the fishing boats along the fish dock |
| `Mark.Point`, `Radius` | Middle and reach of a cluster of piles |
| `Piles` | All pile clusters that stand alone |
| `Routes`, `Names` | Clear ways out from the berth, and what they are called |
| `Floor`, `Step`, `Columns` | Measured depth in whole metres, 25 m between numbers, and numbers in one row |
| `Depth` | Metres of water at a point |
| `Clearance` | Metres to the nearest of all these, or to the chart's edge |

Where the scenery stands is in [SoundingPlan.cs](../Assets/Minnow/Core/SoundingPlan.cs), written by the same script:

| Name | Meaning |
| --- | --- |
| `Walk.Name`, `A`, `B`, `Boats` | One straight piece of a float or ramp: real name, its ends, and how boats are tied to it |
| `Walks`, `Ramps` | All floats, and all bridges from the shore down to them |
| `House.Name`, `Tall`, `A` to `D` | A building: real name, height to the eaves (mostly a guess) and its four corners |
| `Houses` | The mapped buildings around the harbor |

The land around the water is [SoundingLand.cs](../Assets/Minnow/Core/SoundingLand.cs): 130,991 triangles and 7 surfaces. [land.py](../Tools/Seward/land.py) writes its tables, `SoundingLand.Data.cs`, from the USGS survey and open elevation tiles. The tiles hold false towers on the bay and in the valley, which the script removes. The home places are mapped where the map has them and guessed along the real streets elsewhere. Home colors, home heights and single trees are guesses. The kind of ground follows height and steepness.

| Name | Meaning |
| --- | --- |
| `Surfaces` | `LandNear`, `LandFar`, `ShoreRock`, `ShoreStone`, `Spruce`, `HomeWall`, `HomeRoof` |
| `Pieces` | The finished shapes. Each `Piece` has `Surface`, `Group` (always `Fixed`), `Points`, `Normals` and `Uv` |
| `Maps.Colour`, `Normal`, `Mask`, `Size` | The three pictures of a surface, and their width in pixels |
| `NearPoint`, `NearFace`, `FarPoint`, `FarFace` | Packed corners and triangles of the harbor land and of the mountains |
| `NearE`, `NearN`, `NearSize`, `FarE`, `FarN`, `FarSize` | Edges and size of those two squares, chart metres |
| `NearKind`, `FarKind` | Packed kind of ground: forest, brush, rust, rock, snow, grass, yard, road, mud, lake |
| `Shore`, `Homes`, `Trees` | Packed shore line, homes and spruces |

The harbor itself is [SoundingArt.cs](../Assets/Minnow/Core/SoundingArt.cs), modeled by Astra from photos of Seward: 229,984 triangles and 20 surfaces. Each variable is explained in the file. `Pieces` in the group `Floating` rise and fall with the tide, `Fixed` ones do not.

Check: `dotnet run -c Release --project Tools/Checks -- only Sounding`.
