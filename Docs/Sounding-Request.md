# Astra request: The Sounding

Status: ready to send. Astra runs through Codex on Nate's PC, on the ChatGPT plan, never the billed API.

Goes with it: the chosen photos, `chart.png`, `station.jpg` (our own concept, cropped from `Docs/BellBank/Harbors.png`), `Assets/Minnow/Core/SoundingWater.cs` (the map, which may not change), `BellWater.cs` (for `P`, `EN` and `Gap`) and the newest `NeedleArt.cs` (round 7 from the kit) (class layout, texture and block code to follow).

## Text

Write one complete C# 9 file, `SoundingArt.cs`, for a Unity 6 HDRP fishing game. It makes the shapes and textures of a coast from code. Return only the file. Use System, System.Collections.Generic and System.Numerics. No UnityEngine, files, network or time. The same input always gives the same result.

**The place.** The Sounding is the last and strangest water in the game: a red coast where the tide is far too big, and a harbor that does not stay where it was. Everything in it is real somewhere. The rock, tide and weirs are the Bay of Fundy's. The station is an Alaskan survey pier. The houses are Newfoundland houses that families floated to new harbors on log rafts and barrels. The strangeness comes from scale and arrangement, never from fantasy shapes. No monsters, ruins, runes or glowing rock.

**The tide is the main idea.** It is dead low water, and the sea is at height 0. The high-water mark is at 12 m (`SoundingWater.Tide`) and runs dead level through the whole map, over every cliff, rock, pile and stake. By height:

| Height, m | What it looks like |
| --- | --- |
| -3 to 1 | Wet, nearly black rock and mud, continuing below the water |
| 0 to 6 | Hanging olive and yellow-brown rockweed, thick on ledges and thin on steep faces |
| 6 to 10 | Smooth, wet, dark red rock with barnacles and a few green streaks |
| 10 to 12.5 | A pale, dried salt and barnacle edge. This level line must read from 400 m away |
| above 12.5 | Dry red-brown rock, then soil, roots and wind-bent spruce |

A crew 3 m above the water must feel that they are sailing on the bottom of something.

**Build all of this.**

1. *Mainland and Weir Island*, `Land[0]` and `Land[1]`. Red cliffs 25 to 60 m high, and up to 90 m on the Split (the hooked cape with its tip at 850 east, 765 north). The rock is coarse conglomerate in tilted beds 1 to 6 m thick, with sandstone between them, cut by deep vertical joints. Undercut notches and arches below the high-water mark, fallen blocks at the foot, fresh pale scars, red gullies with fans of rubble. Dark, uneven spruce forest along the top, thin and dead near the edge. One cliff function that takes a polyline.
2. *Flowerpot rocks*, `Pots`. Each has its own shape: a waist 45 to 65% of the full width at 3 to 6 m, widest above 12 m, leaning beds, a cap of soil with 3 to 9 spruce trees. Two of them are joined by a broken arch stump, or cracked through. `Radius` is the widest reach at any height and `Tall` the rock without trees.
3. *Station*, on `Land[2]` and `Land[3]`. Because of the tide these are floating pontoons that slide up and down on steel guide piles 16 m tall, weedy below 6 m. The deck is flat and clear at 0.65 m, because people walk on it. On the quay: a weathered corrugated survey hut about 9 by 6 m with one lit window, a braced lattice mast 16 m tall with four small pale blue lamps on a crossbar as in `station.jpg`, a cable winch, instrument crates and coils. On the pier: three bollards along the east edge, tyre fenders, three amber lamp posts.
4. *Trestle*, `Land[4]`. A long timber trestle on tall crossed piles, with its deck at 14 m, so that it towers over the boat at low water. Amber lamp posts every 24 m. A steep hinged gangway leads down from its south end to the quay, inside the outlines.
5. *Houses*, `Houses`. Five plain two-storey wooden houses with weathered white, ochre, green and red boards, small windows, brick chimneys and one or two lit panes. Each floats on its own raft of logs and barrels, a little low at one corner, with chains and tow lines. All different.
6. *Old Harbor*, on the shore between 420 and 640 east around 1100 north. Only what stayed behind when the houses left: rows of empty foundation posts, steps that lead nowhere, a leaning slipway. All of it above the high-water mark or stained by it.
7. *Weirs*, `Weirs`. Rings of uneven stakes 13 to 15 m tall with cross poles, sagging net between 2 and 10 m, and one gap, seen from outside.

**Public interface.** Class `Minnow.SoundingArt`, with the same public members, meanings and winding as the attached `NeedleArt`, except those only its needles use. Add a second lamp surface `BlueLamp`. Add `string Group` to `Piece`: `Shore` for everything fixed to the seabed, `Station`, `Gangway`, and `House0` to `House4`. The game raises the sea by moving `Shore` down, and moves the floating groups between harbors, so no piece may mix two groups, and no group may hide a hole that shows when another one moves. World metres, Y up. The visible side of a,b,c is the side that `Cross(b-a,c-a)` points to.

**Learned from earlier regions.** Walls looked like regular pleats from far away, cliffs like folded paper, textures like carpet close by, rock patterns repeated, stains looked like separate square patches, boulders looked dropped on the ground, and bands were spaced like shelves. So vary shapes at three sizes (about 60 m, 15 m and 3 m), break the wall in plan with buttresses and bays that cast large shadows, make beds of different thickness as geometry, and hide texture repeats. Judge it at 20, 100 and 400 m.

**Limits.**

- Boats stop at the lines in `SoundingWater`. Nothing may stand outside them from 1 m below to 12 m above low water, except piles, fenders, chains and tow lines, by at most 0.6 m. Rock higher up may overhang by at most 1.5 m.
- At most 300,000 triangles and 24 surfaces, all used. Textures of 1024 pixels that tile without a seam.
- Every surface faces its open side, the undersides of waists, notches, arches and decks too.
- Comment every constant, field, parameter and local value with its meaning and unit.
- Overcast light. Rock is muted red-brown, not orange. Spruce is dark green, not black.

**Answer.** One csharp code block with the whole file, never a patch. After it, in at most 350 words: what differs from the photos, then a list called SAW of the pictures you really looked at, then up to 6 openly licensed Wikimedia Commons photos, by page address, that would help you in the next pass, and what you are unsure of.

**Also checked by program.**

- C# 9. Only `System`, `System.Collections.Generic`, `static System.MathF`, `V=System.Numerics.Vector3` and `UV=System.Numerics.Vector2`. No reflection, threads, unsafe code, console or unseeded random. Building takes under 2 seconds.
- A piece spans at most 300 m. All geometry that stands in the water goes down to at least -3 m.
- Choose rock with fields in world x and z, never by grid square and never by distance along the shore alone. Mesh rows follow the beds. Keep large blotches out of the tiled textures.
- Beds must not become layer cake: they pinch out, shift at faults and are cut by joints and gullies.
- At height 0 there is rock or mud within 3 m of every charted shore point.
- Nothing sticks out past the pier's east face at e=213.68, where the boat ties up.
- Seen from a deck 3 m above the sea, 20 m to 1.5 km away, in haze with a mean free path of 2,100 m. Light comes from the south-east, 45 degrees up.
- `NeedleArt.cs` is attached to show the layout only. `ChartedWater` and `NeedleSound` do not exist here: use `SoundingWater` and `BellWater`.
- Take rock colours from the photos of Cape Blomidon and the close flowerpots. The far flowerpot photo is strongly edited.
- Write original work. Learn from the photos, don't copy them.

## After each answer

1. Read the code before running it. It may use only the three namespaces above.
2. Compile it. Send back compile errors only.
3. Draw it from the views below, 1280 by 720, eyes 3 m above the water, with haze and with back faces in magenta.
4. Compare with the photos, then send Astra the pictures, the photos and our own findings, biggest first.

| View | From | To | Compare with |
| --- | --- | --- | --- |
| Station | P(300,330) | P(150,350), 8 m up | `station.jpg`, floating dock with tall piles |
| Houses and trestle | P(290,440) | P(175,520), 8 m up | Tall wharf at low tide, floated house |
| Flowerpots close | P(395,600) | P(365,695), 14 m up | Hopewell Rocks at low tide |
| Flowerpots far | P(420,330) | P(360,690), 14 m up | Hopewell Rocks from a distance |
| The Split | P(700,560) | P(860,770), 30 m up | Five Islands |
| Cliff close | P(270,850) | P(195,860), 12 m up | Weedy cliff foot, tide line |
| Cliff from 400 m | P(620,650) | P(220,800), 25 m up | Red Fundy cliffs |
| Weir | P(420,390) | P(480,325), 7 m up | Deer Island weir |
| Old Harbor | P(530,1000) | P(520,1120), 14 m up | Abandoned outport |

## Checks

| Check | Pass |
| --- | --- |
| Back faces from 40 points on the water | None |
| Shapes outside the map's lines, by height | Within the limits |
| Triangles and surfaces | Within the limits |
| Two runs | Identical |
| `Shore` lowered by 6 and 12 m | No holes, no floating trees, Station and Houses still make sense |
