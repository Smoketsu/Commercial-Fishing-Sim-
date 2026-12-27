# Noio Bay

The warm-water region, planned for contract eight onward. **Status:** closed. Its water, sea floor, hills, mountains, birds and chart are in the game. Its harbor and fish are not, so no desk offers it. Nobody has seen it in Unity yet.

It is **Kāneʻohe Bay on Oʻahu, Hawaii**, with the pier at Heʻeia Kea as home. Nate chose the place on 25 December 2026 and said yes to the [map](https://claude.ai/artifact/DDqGKKqvB22UeM6mYHUDYY) on 27 December. The name is invented: the noio is the black noddy, the bird that shows Hawaiian fishermen where the tuna are.

## What is real

| Part | Source |
| --- | --- |
| Sea floor and hills | NOAA's [coastal elevation models](https://www.ncei.noaa.gov/products/coastal-elevation-models). US government work |
| Shore and state pier | [Overture Maps](https://overturemaps.org), © OpenStreetMap contributors, ODbL. Credited in Settings |
| Where sand, coral and mud lie | A Copernicus Sentinel-2 picture of 13 June 2026. Credited in Settings |

The bay is larger than a chart, so distances are squeezed to about a quarter. Depths are true, except in two dredged ways: the berth and the channel out. Heights above 10 m are cut to 40%, because hills at full height on so short a distance would stand like walls. The Koʻolau mountains are not squeezed at all: they stand 5 km behind the pier at full height, as in the real view from it. The squeezed hills in front of them are held under 45 m, or they would hide them. The survey ends in the south, so the ridge dies away there. The old fishpond counts as land, because a wall closes it.

The islet of Kapapa and the sandbar are only shapes here. Kapapa has a shrine, and people tell of burials on the sandbar. Neither is mentioned in the game.

**A signed job there.** No desk offers the bay while it is closed, but a save that already holds a job there still loads and sails, as in every region. Today only an edited save can.

**Not for real navigation.** The depths were not compared with a nautical chart.

## Steering by color

The water is the point of this region, so it is clear and has a floor.

- **Bright turquoise** is shallow sand. **Dark green-brown** is coral. **Deep blue** is safe.
- Reefs and the sandbar are no walls. They keep about 30 cm of water, and a boat that sails over them runs aground, as on any other shoal. The way off is the same tow.
- The floor that shows is the one a keel touches. The check `NoioGround` compares both at every corner.
- Most of the lagoon inside the reefs has a muddy floor of one dull green, so there is little to see there except beside the reefs.

The look is `Noio` in [SeaLook.cs](../Assets/Minnow/Core/SeaLook.cs), and [Water looks](Water-Looks.md) explains every number. It was chosen in a preview that uses HDRP's own formula for light under water and the light of the other regions' Unity pictures. How bright the floor is against the water is a guess in that preview, so look at it first in Unity.

## Names and values

The numbers in `NoioBay.Data.cs` and the checks on them come from [chart.py](../Tools/Warm/chart.py). To write them again:

`python3 Tools/Warm/chart.py <data folder> <folder for pictures> Assets/Minnow/Core/NoioBay.Data.cs`

The data folder is the project's `warm-region/data`. Without the last argument it only draws the map.

| Name | File | What it holds |
| --- | --- | --- |
| `Step`, `Columns` | NoioBay.Data.cs | Metres between two depths of the chart (10), and how many are in a row |
| `GroundE`, `GroundN`, `GroundStep`, `GroundColumns` | NoioBay.Data.cs | The drawn ground reaches past the chart. Its west and south edge in chart metres, metres between two numbers (20), and numbers in a row |
| `RidgeE`, `RidgeN`, `RidgeStep`, `RidgeColumns`, `RidgeText` | NoioBay.Data.cs | The same for the mountains, at true size with 50 m between numbers. Their table ends where the drawn ground begins. 0 marks what lies behind the crest and is not drawn |
| `Coast`, `Docks` | NoioBay.Data.cs | Outlines of the natural shore, and of the pier |
| `Names`, `Routes` | NoioBay.Data.cs | The nine places to fish later, and the clear way to each from the berth |
| `FloorText`, `LieText`, `SandText`, `MudText` | NoioBay.Data.cs | Packed tables: depth of the chart, height of the drawn ground, share of sand against coral, share of mud. The comment beside each gives its units |
| `Map`, `One` | NoioBay.cs | The one chart, and what makes it when it is first asked for |
| `Land` | NoioBay.cs | `Coast`, then `Docks`. Boats and swimmers stop at these |
| `Stacks`, `Banks`, `Bottom`, `Herring` | NoioBay.cs | Empty until the region has fish |
| `Floor(c)`, `Depth(p)`, `Bed(p)` | NoioBay.cs | Measured depth, depth a boat meets (0 in anything solid), and depth that is drawn (runs on under the pier) |
| `Surfaces` | NoioLand.cs | Names of the materials: the ground, the pier's slab and the mountains |
| `Deck`, `Foot`, `Tile` | NoioLand.cs | Height of the pier, how far its sides go down, and metres its texture covers |
| `Side`, `Fine`, `Coarse` | NoioLand.cs | Metres the ground's one texture covers (4,096), and metres between corners on the chart (8) and far from it (up to 80) |
| `lie`, `ridge`, `sand`, `mud` | NoioLand.cs | The packed tables, unpacked |
| `Up(e,n)` | NoioLand.cs | Height of the drawn ground at a chart place. On the chart it follows `Bed`, and over the next 100 m it turns into the survey |
| `Lines`, `Terrain`, `Pier` | NoioLand.cs | The grid's lines, the ground (about 129,000 triangles in pieces), and the slab |
| `Mountains` | NoioLand.cs | The mountains, about 50,000 triangles. Their last 500 m bend down or up to meet the drawn ground, or go under water where none follows |
| `Maps.Fold(e,n)`, `Maps.Cliffs(size)` | NoioLand.cs | Depth of the upright folds that rain cut into the cliffs, 0 to 1, and the mountains' texture. The folds are only painted and bumped, because 50 m between corners is too coarse for them |
| `Maps.Paint(e,n,up,steep)` | NoioLand.cs | Color of the ground, and how much fine relief it shows. `up` is its height, `steep` its rise over run |
| `Maps.Colour`, `Normal`, `Mask` | NoioLand.cs | The pictures the scene generator saves: color, bumps, and metal, shade, relief and smoothness |
| `BellSurfaceBake.Noio()` | BellSurfaceBake.cs | Saves both materials. Lumps 8 m wide repeat over the ground, because its own texture has 2 m to a pixel |
| `NoioView.Prepare`, `Forget`, `Visit` | NoioView.cs | Works the shapes out on another thread, drops them, and builds the coast with its walls |

## Check in Unity

Generate Sea Trial first. Then run the play test `ShowsNoioBay` and take pictures from these places, at noon in calm weather. Numbers are chart metres east and north (`ChartedWater.P`).

1. From the berth (225, 310), 5 m up, looking down at (260, 390): sand and coral 6 m down should show.
2. From (470, 960), 7 m up, towards (640, 930): deep blue that turns bright at the sandbar.
3. From (980, 250), 130 m up, towards (700, 900): the whole reef.
4. The same three in a storm and at night.
5. Time per frame at 1 to 3 on Low and High, against The Sounding from its berth.
6. Look for land or reef that pokes through in wave troughs, and for flicker along the waterline.

## Next

Island scenery (the Koʻolau mountains, the harbor's buildings, palms), channel markers and breakers on the outer reef. Then pole-and-line tuna, the region's main job.
