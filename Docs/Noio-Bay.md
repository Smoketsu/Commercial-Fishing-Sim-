# Noio Bay

The warm-water region, offered from contract eight onward, to companies that own the Blue Heron or can buy her. **Status:** open since 2 January 2027, when Nate asked for it in the main game to playtest it there. The place is in the game: water, sea floor, hills, mountains, harbor, birds and chart. Its main job is [pole-and-line tuna](Poles.md). Nobody has played a whole day there by hand yet. The bay was first seen in Unity on 27 December 2026, see [Check in Unity](#check-in-unity). So were the poles.

It is **Kāneʻohe Bay on Oʻahu, Hawaii**, with the pier at Heʻeia Kea as home. Nate chose the place on 25 December 2026 and said yes to the [map](https://claude.ai/artifact/DDqGKKqvB22UeM6mYHUDYY) on 27 December. The name is invented: the noio is the black noddy, the bird that shows Hawaiian fishermen where the tuna are.

## What is real

| Part | Source |
| --- | --- |
| Sea floor and hills | NOAA's [coastal elevation models](https://www.ncei.noaa.gov/products/coastal-elevation-models). US government work |
| Shore and state pier | [Overture Maps](https://overturemaps.org), © OpenStreetMap contributors, ODbL. Credited in Settings |
| Where sand, coral and mud lie | A Copernicus Sentinel-2 picture of 13 June 2026. Credited in Settings |

The bay is larger than a chart, so distances are squeezed to about a quarter. Depths are true, except in two dredged ways: the berth and the channel out. Heights above 10 m are cut to 40%, because hills at full height on so short a distance would stand like walls. The Koʻolau mountains are not squeezed at all: they stand 5 km behind the pier at full height, as in the real view from it. The squeezed hills in front of them are held under 45 m, or they would hide them. The survey ends in the south, so the ridge dies away there. The old fishpond counts as land, because a wall closes it.

The islet of Kapapa and the sandbar are only shapes here. Kapapa has a shrine, and people tell of burials on the sandbar. Neither is mentioned in the game.

**A signed job there.** `PortCodec` refuses any save, copy or host's report that holds a job in a region without fish. `PortCodec` does not ask whether a region is open, on purpose: tests close and open regions while jobs there go on. The check is `NoioJobs`.

**Not for real navigation.** The depths were not compared with a nautical chart.

## The harbor

The restroom stands where the real one does. The store with its porch, the harbor office, the landing shed, fuel, trucks, palms and gear are what stands on such a pier, not a copy of it. Two wooden sampans, the old Hawaiian tuna boats, and seven small boats lie in the slips. Hulls stop at them.

Everything is simple shapes painted from one picture with a square for each color, about 39,000 triangles in one material. That makes it cheap to draw. Better models can replace single things later.

Boards on piles mark the ways: red triangles to starboard of a boat that comes home, green squares to port, as on American waters. Eight lanterns light the pier at night.

White water shows where the swell first meets the outer reefs. It is only a picture, laid by the same [surf](Water-Techniques.md) that breaks on every coast, and it keeps 40 m off the ways out. Each strip thins out over its last 12 m. Piles, marks and moored boats have none, because foam round them would look like a reef.

**The lagoon is sheltered**, as the real one is. The outer reef breaks the swell, so only a fifth of a squall's waves reach the water west of chart east 750. From there to 1150 they grow to full size. A crew can run home and wait a squall out in the lagoon. It also keeps the drawn sea off the pier and the sandbar: the game draws all water as rough as it is at the boat.

## Steering by color

The water is the point of this region, so it is clear and has a floor.

- **Bright turquoise** is shallow sand. **Dark green-brown** is coral. **Deep blue** is safe.
- Reefs and the sandbar are no walls. They keep about 30 cm of water, and a boat that sails over them runs aground, as on any other shoal. The way off is the same tow.
- The floor that shows is close to the one a keel touches, and where they differ it shows shallower water, not deeper. `NoioGround` finds both equal at the corners of the drawn triangles. Between them, where the water is under 3.5 m deep, 0.1% of 60,000 places are drawn over 30 cm too deep, and 2.3% over 30 cm too shallow. Before the corners were moved to the places of the depth numbers, 4% were too deep.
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
| `Breakers` | NoioBay.Data.cs | Lines where waves break over the reefs, each with the open sea on its right |
| `Taper` | Surf.cs | 12. Metres over which a breaker thins out towards each end |
| `torn`, `whole` | Surf.shader | On an outer reef, where `Along` is below 0. `torn` is a slow noise in patches of 5 and 2 metres, 0 to 1, that moves both edges of the white. `whole` is the share of the white that is left, with gaps along the breaker. Without them a breaker looks like a strip cut out of paper |
| `Surfed` | NoioBay.cs | The coast and the pier: what may have white water |
| `Lee(p)`, `Region.Lee` | NoioBay.cs, Region.cs | Share of a squall's waves that reaches a place, 0 to 1. `StormFront.Exposure` asks for it, so the danger of a squall follows it too |
| `Quiet`, `Inside`, `Outside` | NoioBay.cs | .2, 750 and 1150: that share in the lagoon, and the chart metres east where it starts to grow and where it is full. A guess, not tuned by playing |
| `Coast`, `Docks` | NoioBay.Data.cs | Outlines of the natural shore, and of the pier |
| `Names`, `Routes` | NoioBay.Data.cs | The nine places to fish later, and the clear way to each from the berth |
| `FloorText`, `LieText`, `SandText`, `MudText` | NoioBay.Data.cs | Packed tables: depth of the chart, height of the drawn ground, share of sand against coral, share of mud. The comment beside each gives its units |
| `Map`, `One` | NoioBay.cs | The one chart, and what makes it when it is first asked for |
| `Land` | NoioBay.cs | `Coast`, `Docks`, the boats in their slips and the marks. Boats and swimmers stop at these |
| `Tone`, `Tints`, `Cells` | NoioLand.Harbor.cs | The colors of the harbor's paint, their red, green and blue, and squares along one side of the picture |
| `marks`, `moored` | NoioLand.Harbor.cs | Place and color of each mark. Place, bow direction in degrees from north, length and kind of each moored boat |
| `poles`, `PoleLine` | NoioLand.Harbor.cs | The piles between the slips: metres east of each, and metres north of them all |
| `Moored()`, `Marks()` | NoioLand.Harbor.cs | Their outlines, for `Land` |
| `Lamps` | NoioLand.Harbor.cs | Each lantern's glass (`At`) and the way it lights (`Out`) |
| `kit`, `glow`, `Next()` | NoioLand.Harbor.cs | The piece being filled, the lamp glass, and what starts a new piece |
| `Tri`, `Quad`, `Block`, `Post` | NoioLand.Harbor.cs | A triangle, a four-sided face, a box and a round post. `face` is the side one sees it from |
| `Berth`, `House`, `Shed`, `Yard`, `Truck`, `Slips`, `Hull`, `Daymark`, `Planting`, `Palm`, `Bush` | NoioLand.Harbor.cs | What each one draws. Their numbers are explained beside them |
| `Stacks`, `Banks`, `Bottom`, `Herring` | NoioBay.cs | Empty. The bay has no free fish for the rods and no kelp or herring grounds. Its skipjack and bait are in NoioFish.cs, see [Poles.md](Poles.md) |
| `Floor(c)`, `Depth(p)`, `Bed(p)` | NoioBay.cs | Measured depth, depth a boat meets (0 in anything solid), and depth that is drawn (runs on under the pier) |
| `Surfaces` | NoioLand.cs | Names of the materials: the ground, the pier's slab, the mountains, and the harbor's paint (`Kit`) |
| `Deck`, `Foot`, `Tile` | NoioLand.cs | Height of the pier, how far its sides go down, and metres its texture covers |
| `Side`, `Fine`, `Coarse` | NoioLand.cs | Metres the ground's one texture covers (4,096), and metres between corners on the chart (10, the same places as the numbers of `Floor`) and far from it (up to 80) |
| `Sag`, `sag` | NoioLand.cs | .1. A square of ground whose two ways of splitting differ by more than twice this, in metres, is split the shallower way, down to 6 m deep. `sag` is half that difference for one square |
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

1. From the berth (225, 310), 5 m up, looking down at (260, 390): sand and coral should show, up to 10.6 m down.
2. From (470, 960), 7 m up, towards (640, 930): deep blue that turns bright at the sandbar.
3. From (980, 250), 130 m up, towards (700, 900): the whole reef.
4. The same three in a storm and at night.
5. From (222, 318), 5 m up, towards (150, 293): the pier, the harbor and the mountains. By night too, for the lanterns.
6. Time per frame at 1 to 3 on Low and High, against The Sounding from its berth. This is 176,000 triangles, against 460,000 there at most.
7. Look for land or reef that pokes through in wave troughs, and for flicker along the waterline.

**Seen on 27 December 2026**, at commit `ddc9a246`, on Nate's PC. The clear water, reefs, harbor and mountains look right by day, and the coast appears 0.85 s after the first visit. A forced storm bared flat patches of the sandbar and washed over the pier, square foam lay round the marks, and breakers ended square. A second run in calm weather showed the marks clean and no more zigzag along the reef edge. Breakers still looked cut out, so `torn` and `whole` above tear their edges. A third run showed that this works and leaves Gull Inlet's surf alone, but the lines had become thin. In calm weather `size` on a reef is therefore now .45 of a storm's in place of .22, and the white is 60 cm wider, both not yet seen. One corner of the reef edge near (470, 960) looks straighter than before. That is the price of never drawing water deeper than a keel finds it, so it stays. With the boat at (420, 429) in a squall, the shelter takes the sea's strength from 1.98 down to 0.40: the pier stays dry, and only small patches of the sandbar's far edge fall dry in the troughs, as a real sandbar does. No squall has been seen over the sandbar itself or the outer reef. Time per frame at noon in calm weather, at 1920 × 1080 on an RTX 3060: 4.8 to 5.4 ms on Low and 9.0 to 10.0 ms on High, about the same as Gull Inlet and The Sounding. From 130 m up, the coral and the near hills show a repeating grid. No player gets that high, so it stays for now.

## Next

Play a day there by hand, alone and with two or more players, and the tutorial for the [poles](Poles.md) to its end. In Unity only scripted play tests have fished so far, and the tutorial has only been started. [Poles.md](Poles.md#play-it-by-hand) has the quickest ways in. `Open=false` in [Region.cs](../Assets/Minnow/Core/Region.cs) takes the bay off every desk again. A contract already signed there can still be finished.

Its postcard for the job table is `MenuCard-NoioBay.jpg`, see [Menus.md](Menus.md). It has not been seen in Unity yet.

Done outside Unity: the quota, the tutorial, the shop's list of fish, and the scripted companies in `CareerWhole` and `CampaignTrial`. The boat needs 10.8 minutes from the pier to the reef edge and home, about as long as the longest way in [The Sounding](Sounding.md), which has 85. So `Share` stays 80.

After that, more fish, and squall paths of its own. Squalls take Gull Inlet's path here, see [Danger.md](Danger.md).
