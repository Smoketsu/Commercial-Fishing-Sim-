# Astra request: Seward harbor, round 1

Astra runs through Codex on Nate's PC, on the ChatGPT plan, never the billed API.

Goes with it: the photos named below from `E:\MinnowTest\sounding-art\seward\photos`, `chart.png`, `SoundingWater.cs` and `SoundingPlan.cs` (the map, which may not change), `BellWater.cs` (for `P`, `EN` and `Gap`) and the newest `NeedleArt.cs` (class layout, texture and block code to follow).

## Text

Write one complete C# 9 file, `SoundingArt.cs`, for a Unity 6 HDRP fishing game. It makes shapes and textures from code. Return only the file. Use System, System.Collections.Generic and System.Numerics. No UnityEngine, files, network or time. The same input always gives the same result.

**The place.** This is the boat harbor of Seward, Alaska, a real commercial fishing port, at true size. The owner threw out the last version because it mixed several places and looked strange. His words: "Can we pull together one cohesive place and just model off that?" So copy Seward. Add nothing that is not in the photos or the map, and nothing fantastic. If a photo and your imagination differ, the photo wins. It must look like a place where people work every day.

**Where things stand** comes from the map, never from you. `SoundingWater` has the shore, docks, floats and piles that stop boats. `SoundingPlan` has the middle line of every float and ramp, how boats are tied to it, and the outline of every building. Height 0 is high water. The chart is turned: chart east is Seward's south.

**Build only this. Land, hills, mountains, the town behind and the sea are made by another class.**

1. *Fish dock*, `Docks[0]`, which holds the pier P(130,283) to P(213.68,317), and the quay `Docks[1]`. Every trip starts here, so it gets the most care. Weathered timber planks with gaps, deck level and clear at 0.65 m because people walk on it. Heavy cap beams, rows of round dark brown-black piles about 0.35 m thick going down to -9 m, vertical fender timbers and steel ladders on the faces, near-black shade between the piles. On it, along the edges and never in the way: steel mooring bollards and cleats, stacked pallets, blue and gray fish totes, a blue folding dock crane, coiled hose, black T-shaped lamp poles, orange-pink buoys in a heap. Keep the whole east edge open, and a clear walk at least 6 m wide.
2. *Fish plant*, the house named "Icicle Seafoods, Inc.". Two storeys, long, low-pitched roof with vents and pipes, faded pale blue-gray corrugated metal with rust runs under the fixings, one row of small white-framed windows upstairs, open lit loading bays below toward the water. A cream and gray shed beside it. No real company or boat names and no logos anywhere.
3. *Harbor buildings*, the other `Houses` within 90 m of the water. Two storeys, gray or slate-blue lap siding, brown or gray standing-seam metal roofs, wood balconies, some standing partly on piles. The row of small ones is shops in orange, teal and blue with steep roofs. Buildings farther back are plain but not bare: windows, doors, eaves.
4. *Floats*, all `Walks`. Main floats 2.8 m wide with the deck 0.5 m above the water, silver-gray planks across, a raised square rail on short blocks along both edges, dark wet timber sides. `G Float` and `Z Float` are the newer kind: tan-gray concrete with oval hatch covers, the same rail. Where `Boats` is `Across`, finger floats 1 m wide and 8 m long stand at right angles on both sides, about every 9 m, with a white bumper at each end. Piles in steel collars: dark timber, and on the newer floats pale galvanized steel with a white cone cap, tops 4 to 5 m above the water. White power posts 1 m tall with pointed caps, a few yellow hoop ladders, red fire boxes and orange life-ring cabinets.
5. *Ramps*, all `Ramps`: silver aluminum truss bridges 1.5 m wide with zigzag sides, some with a blue top rail, from the bank at about 2.5 m down to the float.
6. *Moored boats.* At least seven kinds, each correct as a boat, with hull, sheer line, stem, transom, house, windows, rails and rigging, in different sizes and colors:
   - seiner of 16 to 18 m: white hull, dark red stripe, high flared bow, house forward with rounded front windows, A-shaped gray mast, boom with a black power block, aluminum skiff on the stern;
   - longliner or tender of 15 to 20 m: pale gray, boxy house, metal shelter over the back deck, orange-pink buoys tied along the rail;
   - bare aluminum work boat of 9 to 12 m with square windows;
   - old wooden troller of 11 to 13 m: white with a black band, curved wheelhouse, two tall poles;
   - white cabin boats of 7 to 10 m, two kinds, many with blue canvas; and a sailboat with a covered boom.
   The big fishing boats lie along the `Along` floats and on both sides of the fish dock's head but never within 25 m of P(225,300). The small ones fill about three quarters of the slips, bows in or out, with gaps, never in a perfect row. Boats sit in the water at a believable depth and never cut through a float, a pile or each other.
7. *Single piles*, `Piles`, the small docks `Docks[2]` to `Docks[5]`, and the *coal loader and ship dock*, `Docks[6]` and `Docks[7]`: a long thin pale blue steel conveyor on piles rising to a dark blue loader at its outer end, and a wide timber ship dock on close-set piles with black fenders and yellow bollards. These are seen from 200 m, so keep them light.
8. *Rock breakwaters*, the two long arms in `Land` (from about P(219,512) to P(762,395), and from P(576,397) to P(785,221)). Even, flat-topped banks of loose, broken dark gray rock, blocks of 0.5 to 1.5 m with a few larger, top about 3 m above the water, slopes near 35 degrees reaching down to -4 m. The charted line is the water's edge. Real loose rock: angular, all sizes mixed, no rows, no repeated block standing out.

**Public interface.** Class `Minnow.SoundingArt`, with the same public members, meanings and winding as the attached `NeedleArt`, except those only its needles use. Add `string Group` to `Piece`: `Fixed` for what stands on the seabed or shore, `Floating` for floats, float furniture and boats. Ramps are `Fixed`. No piece mixes the two. World metres, Y up. The visible side of a,b,c is the side that `Cross(b-a,c-a)` points to.

**Learned from earlier regions.** Walls looked like regular pleats, textures like carpet close by, patterns repeated, stains looked like separate square patches, and boulders looked dropped on the ground. So vary, but keep the order of a working harbor: straight docks, level floats, upright piles that lean a degree at most.

**Limits.**

- At most 230,000 triangles in all: about 90,000 for boats, 60,000 for docks and floats, 30,000 for buildings, 50,000 for rock. At most 20 surfaces, all used. Put parts seen only from far away in far fewer triangles.
- Textures of 1024 pixels that tile without a seam. All textures together are made in under 4 seconds in a release build, and the shapes in under 1.5 seconds.
- Nothing may stand outside the lines in `SoundingWater` between -1 and 8 m by more than 0.6 m, except boats and finger floats inside `Floats`, which may pass them by 1.5 m, and rigging above 3 m.
- Every surface faces its open side, undersides of docks, floats and roofs too. Hulls are closed.
- Comment every constant, field, parameter and local value with its meaning and unit.
- Usual light is overcast, layered gray. Colors are weathered and muted, with small strong accents: blue canvas, orange-pink buoys, dark red stripes.

**Answer.** One csharp code block with the whole file, never a patch. After it, in at most 350 words: what differs from the photos, then a list called SAW of the pictures you really looked at, and what you are unsure of.

**Also checked by program.**

- C# 9. Only `System`, `System.Collections.Generic`, `static System.MathF`, `V=System.Numerics.Vector3` and `UV=System.Numerics.Vector2`. No reflection, threads, unsafe code, console or unseeded random.
- A piece spans at most 300 m.
- Seen from a deck 3 m above the sea, from 5 m to 800 m away. Light comes from the south-east, 45 degrees up.
- Write original work. Learn from the photos, don't copy them.

**Pictures**, in this order: 07 fish dock and plant, 01 old timber floats, 02 concrete float and seiner bow, 03 seiner, shed and ramp, 04 harbor with rock wall, 05 harbor panorama, 08 boats under the mountain, 09 fishing boat, 10 wooden boat hauled out, 06 buildings on piles, 11 hanging rack, 12 ship dock piles, 14 rock bank, then the chart. Photos 02, 03, 06, 08, 12 and 14 are strongly edited: take shapes from them, but color from 01, 04, 07 and 09.

## Views

Chart metres; eyes 3 m above the water, 1280 by 720.

| View | From | To | Compare with |
| --- | --- | --- | --- |
| berth | P(226,300) | P(150,296), 3 m up | 07 |
| dock | P(262,268) | P(170,300), 3 m up | 07 |
| plant | P(190,240) | P(56,185), 6 m up | 07 |
| slips | P(410,150) | P(459,210), 2 m up | 01, 03 |
| boats | P(340,385) | P(330,408), 3 m up | 02, 09 |
| harbor | P(430,370) | P(300,120), 5 m up | 05, 08 |
| entrance | P(800,330) | P(560,430), 4 m up | 04 |
| wall | P(640,420) | P(655,455), 1 m up | 04, 14 |
| conveyor | P(860,480) | P(500,600), 10 m up | 12 |

## Checks

| Check | Pass |
| --- | --- |
| Back faces from points on the water | None |
| Shapes outside the map's lines, by height | Within the limits |
| Triangles, surfaces and build time | Within the limits |
| Two runs | Identical |
| `Floating` lowered by 3 m | No boat or float cuts through a dock, and ramps still make sense |
