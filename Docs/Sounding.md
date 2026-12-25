# The Sounding

The last region, for contract six onward. **Status:** open. Its contracts are offered from contract six, for as long as a company goes on.

It is **Seward, Alaska**, at true size: one real commercial fishing port, with nothing mixed in from other places. The first version mixed the Bay of Fundy, Newfoundland and Seward, and looked strange. Its three art rounds are in the history of this file's branch.

## Where the data comes from

| Part | Source |
| --- | --- |
| Shoreline, breakwaters, docks, floats | [Overture Maps](https://overturemaps.org), © OpenStreetMap contributors, ODbL. Credited in Settings |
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

The land around the water is [SoundingLand.cs](../Assets/Minnow/Core/SoundingLand.cs): 216,424 triangles and 7 surfaces. `Canopy` covers the forested slopes with about one spruce to every 130 m² (`room`). About half the walls of the homes have one lit window (`lit`), and so do about a third of the windows in the harbor buildings. [land.py](../Tools/Seward/land.py) writes its tables, `SoundingLand.Data.cs`, from the USGS survey and open elevation tiles. The tiles hold false towers on the bay and in the valley, which the script removes. The home places are mapped where the map has them and guessed along the real streets elsewhere. Home colors, home heights and single trees are guesses. The kind of ground follows height and steepness.

| Name | Meaning |
| --- | --- |
| `Surfaces` | `LandNear`, `LandFar`, `ShoreRock`, `ShoreStone`, `Spruce`, `HomeWall`, `HomeRoof` |
| `Pieces` | The finished shapes. Each `Piece` has `Surface`, `Group` (always `Fixed`), `Points`, `Normals` and `Uv` |
| `Maps.Colour`, `Normal`, `Mask`, `Size` | The three pictures of a surface, and their width in pixels |
| `Maps.Grain` | Fine unevenness that repeats 60 times over the mountains, as HDRP's detail map |
| `NearPoint`, `NearFace`, `FarPoint`, `FarFace` | Packed corners and triangles of the harbor land and of the mountains |
| `NearE`, `NearN`, `NearSize`, `FarE`, `FarN`, `FarSize` | Edges and size of those two squares, chart metres |
| `NearKind`, `FarKind` | Packed kind of ground: forest, brush, rust, rock, snow, grass, yard, road, mud, lake |
| `Shore`, `Homes`, `Trees` | Packed shore line, homes and spruces |

The harbor itself is [SoundingArt.cs](../Assets/Minnow/Core/SoundingArt.cs), modeled by Astra from photos of Seward: 205,634 triangles and 20 surfaces. Each variable is explained in the file. `Pieces` in the group `Floating` rise and fall with the tide, `Fixed` ones do not.

Detailed models replace the plain shapes one by one. [SoundingBuilder.cs](../Assets/Minnow/Editor/SoundingBuilder.cs) puts them into one prefab, `SoundingGear`, which `SoundingView` shows with the coast. Each is one `Put` line:

| Name | Meaning |
| --- | --- |
| `name` | The model's folder in `Assets/Minnow/Art/Astra` |
| `x`, `z` | World metres east and north, as `index.csv` of the exported shapes gives them (chart metres minus 225 and 396) |
| `y` | Height of its origin above the sea, 0 for models made on the old shape's axes |
| `yaw` | Degrees about the vertical |
| `size` | How much bigger the model is shown |
| `mirror` | Swaps its east and west ends, so that a second boat of a kind looks different |
| `far` | Share of the screen's height below which it is hidden, unless the model has a light copy |

`totes` lists where three totes stood on each other, as `x`, `z` and `yaw`, one `Put` for each. `sunk` is the `y` that hides the lowest pallet of a pile in the deck, so that three show. `SoundingView.Models` is the number of models that `Put` places, 19 lines and 19 columns of totes, and `SoundingView.Whole` checks that each has its shape. The old shape's lines go from `SoundingArt`, and its triangles are added to `triangles` in their place. For the boats at the fish dock, `hidden` does both: the old boat is counted but not kept, except for its mooring lines. The cranes, the hoist, the hose reel, the ice shed, the forklift, the net heap, all pallets and the columns of three totes work the same way. The harbor shares out a fixed number of triangles, so without that other gear and boats would change.

A model can have loose see-through netting in a second file, `<Name>-Net.fbx` with `<Name>-Net.png`. `AstraModels` adds it at every distance, as for `NetHeap`.

## In the game

`RegionId.TheSounding` is 5 (4 is kept for the White Shelf). It is offered from contract six. To close it, remove `Open=true` from its row in [Region.cs](../Assets/Minnow/Core/Region.cs). Its fish are herring, cod, halibut and salmon, with pollock for the rods. `Share` is 85, a guess until crews have sailed it.

[SoundingMap.cs](../Assets/Minnow/Core/SoundingMap.cs) turns the chart into water a boat sails in:

| Name | Meaning |
| --- | --- |
| `Id`, `Map` | The region's name in the code, and the one copy of its water |
| `Land`, `Stacks` | Everything solid: shore, docks, floats and other things, then pile clusters |
| `Bottom`, `Herring`, `Banks` | Longline, net and rod grounds, with the fish in each |
| `Floor`, `Depth` | Measured depth, and the depth the hull meets, which rises to a beach at the real shore and is never 0 in open water |

[SoundingView.cs](../Assets/Minnow/Runtime/SoundingView.cs) shows it: `Sight` is how far the camera sees there (16,000 m), `Shard` is one mesh to be, `Along` its tangents, and `block` (400 m) the square whose pieces are joined. `Prepare` works the shapes out on another thread (`drawing`, then `shapes`) and, once the textures are loaded, builds the coast out of sight, one of its `steps` after another for up to `Slice` (4 ms) in a frame. `ready` is that coast, hidden under `under` until `Visit` shows it, `built` tells that it is complete, and `Ready` tells both. In the editor and development builds `Visit` logs how long it had to wait. `SeaTrial.Kit` loads its 27 materials when a contract there is on offer, so they take no video memory before that. `SeaTrial.sight` holds the camera's usual distance, and `Ocean.Clear` thins the haze in good weather, four times here. Generate the Sea Trial scene again to get the textures.

Not in yet: the tide (3 m in Seward), and Gull Inlet's quay stalls at the dock.

Credits, shown in the menu under Settings, last tab: © OpenStreetMap contributors and Overture Maps Foundation (map, ODbL). Sea floor: U.S. Geological Survey Data Series 374.

Check: `dotnet run -c Release --project Tools/Checks -- only Sounding`.
