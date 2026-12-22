You are the art lead for the coast of a realistic commercial fishing game. Answer in your reply only. Do not run commands or write files.

THE WHITE SHELF, design round 1. New file, WhiteShelfArt.cs. Attached code: WhiteShelf.cs (the map) and NeedleArt.cs (your own work for another region, the class layout, texture and block code to follow).

REAL PLACES. Invented harbor, based on Unalaska and Dutch Harbor in the Aleutian Islands, Alaska.

| Part of the map | Copies |
| --- | --- |
| Land[1], Ballast Mountain, north | Mount Ballyhoo: a broad, treeless, snow-covered mountain with one sharp summit and dark bluffs at its foot |
| Land[0], south and west hills | The hills around Captains Bay: softer, rounded, deep snow, no trees anywhere |
| Land[2], the spit | Dutch Harbor's gravel spit: a natural breakwater, only 2 to 4 m high |
| Stacks, the Priest | Priest Rock at the mouth of Unalaska Bay: a leaning dark pillar beside a cape |
| Land[3] to Land[5], Cold Storage No. 5 | The working docks of Dutch Harbor: crab pots in huge stacks, plain metal plant buildings, floodlights |

OWNER'S WORDS about how to work: "getting real world examples". The photos are the judge. The painting only sets the harbor's mood.

WHAT TO BUILD, largest first. Large shapes must be right before any detail.

1. BALLAST MOUNTAIN. Photo 074 is the judge: a broad, calm, white mountain. 280 to 420 m high. One sharp summit toward the west end, a slightly curved ridge behind it with a second, flatter top about 40 m lower, then a long slope that falls east at only 15 to 25 degrees to the cape. The side toward the water climbs at 30 to 45 degrees in large smooth snowfields. Wind-packed snow covers 80 to 85% of it. Dark rock shows in three places only: a broken band just under the summit ridge, thin dotted lines of outcrop that run slantwise across the snowfields, and the bluffs at its foot.
   The bluffs are 8 to 30 m high, rough, brown-black, and half free of snow. Toward the cape they grow into real sea cliffs of 40 to 70 m, with gullies 20 to 60 m apart that hold snow.
   Not: evenly spaced pleats or gullies all over, triangles of rock scattered like confetti, a perfect cone, layer cake. Calm large shapes are right here. Detail belongs low down, near the boats.

2. SOUTH AND WEST HILLS. 60 to 190 m high and rounded. Snow with patches of flattened straw-colored grass 5 to 30 m across, mostly on windward humps, and rock only in the low shore bluffs, 4 to 18 m high. Behind the harbor the land rises gently for the first 60 m so that the buildings read against snow.

3. THE SPIT. 2 to 4 m high with a rounded back. Dark wet cobbles at the waterline, a pale storm ridge of gravel on the east side, snow and dead beach grass along the middle, driftwood logs in the wrack line. One steel light post, 9 m, on its south tip. It must look low: the horizon shows over it from a boat.

4. THE PRIEST. One leaning pillar, 58 m, wider at the base, with a notched top and a flat, broken shelf at the waterline. The two small stacks are ruins of the same rock. Wind-packed snow on the south-west side only, bird stains that run down and fade.

5. COLD STORAGE NO. 5. Fishing industry, plain and used, not pretty.
   - Pier Land[3]: deck 0.65 m above the water, flat and clear, because people walk on it. Steel and timber piles, tire fenders, ice along the edges, bollards at the east edge.
   - Pot yard Land[5]: king crab pots in stacks. One pot is a steel frame 2.1 x 2.1 x 0.86 m with dark netting and an orange or white buoy and coiled line inside. Stacks 4 to 7 high in uneven rows with walkways, some leaning by a few degrees, snow on the top pots. Aim for 150 to 220 pots. Build the ones in front as frames, the hidden ones as netted boxes.
   - Buyer's shed Land[4]: gray corrugated steel hall, 59 x 24 m, 9 m to the eaves, low gable roof with snow, one open lit door to the pier, rust below the bolts.
   - Behind it on land: a larger cold store, about 80 x 30 x 12 m, gray siding, a dark blue low roof and rows of small windows as in photo 074, with an inclined conveyor to the shed and a small steel tower.
   - Four floodlight masts, 18 to 22 m, each with four lamps on a cross arm. Two of them stand at P(120,300) and P(120,430). These are the harbor's fixed lights: they must be the tallest, brightest things there and be seen from P(1300,500).

THE RULE THAT MAKES THIS REGION. Weather comes in from the open east. Snow lies on the lee side (west and south-west) of every shape and in hollows. East faces of low shapes (bluffs, spit, stacks, humps) are scoured to dark rock, grass or gravel. The mountain stays white. This is how it must differ from Ice Strait, which has deep even snow on layered steps.

LEAVE EMPTY. No scenery within 250 m of P(1610,400). A drifting light comes there later. Don't build it.

COLORS. Snow off-white, at most 0.80 linear, blue-gray only in shade and wind crust. Rock warm dark gray to brown-black, never pure black. Grass pale straw and dull olive. Few strong colors: buoys, one red container, lamps.

BUDGET. At most 260,000 triangles, 24 surfaces, textures 1024 pixels that tile without a visible seam. Suggested: mountain 80,000, hills 45,000, spit 20,000, stacks 20,000, harbor 95,000. Put triangles where a boat gets close, and leave out hidden faces.

HARD RULES. A program checks every one of them.
- Exactly one csharp code block with the whole file, nothing left out.
- Class Minnow.WhiteShelfArt with the same public members, meanings and winding as NeedleArt: Lamp, Surfaces, Piece, Pieces, Faces, a constructor without arguments, Maps with Size, Colour, Normal and Mask, and Ground(e,n). Add LampPoints, a V[] with the center of every floodlight in world meters.
- C# 9. Only: using System; using System.Collections.Generic; using static System.MathF; using V=System.Numerics.Vector3; using UV=System.Numerics.Vector2; No Unity types, files, network, reflection, threads, unsafe, console or unseeded random. The same result every run, built in under 2 seconds. A piece spans at most 300 m.
- The map's shores and stacks stop boats and stay as they are. Nothing above 0.5 m high stands more than 3 m outside them, aim for 2 m. There is drawn rock, gravel or quay within 3 m of every shore point at the waterline. Geometry goes down to about -6 m.
- Nothing sticks out past the pier's east face at e=213.68, where the boat ties up.
- Winding: Cross(b-a,c-a) points out of the visible side and agrees with Normals. Y is up. Undersides face down. No back of a triangle and no crack may show from the water, the pier or the air: the checker paints them magenta.
- Every constant, field, variable, loop index and parameter has a short comment that says what it is, with its unit.
- Seen from a deck 3 m above the sea, 20 m to 1.5 km away, in haze. Chart e is east, n is north, in meters. WhiteShelf.P(e,n) gives world meters. -BellWater.Gap(p,polygon) is how far inside a polygon p is.
- Write original work. Learn from the photos, don't copy them.

LEARNED IN THE LAST REGION.
- Don't choose rock or snow by grid square, and don't let a shape depend only on the distance along the shore. That gave square patches, stripes and folds. Use fields in world x and z.
- Keep large blotches out of tiled textures, because they repeat from far away. Put large changes in the shape and in the choice of surface.
- Rock textures: grain and embedded stones. No short strokes, which look like carpet.
- Vary ledges and gullies at three sizes, about 150 m, 30 m and 5 m.

JUDGE at 20, 100 and 400 m, in haze, next to the photos.

YOUR OWN REFERENCES. Search for openly licensed photos on Wikimedia Commons of Dutch Harbor, Unalaska, Mount Ballyhoo, Priest Rock and crab pot yards. Name up to six by page link, with what each would teach you. You can't see them in this pass, so we attach them in the next.

ANSWER: the code block, then in at most 350 words: SAW (the pictures you really looked at), your six links, and what you are unsure of.

PICTURES: filled in when the photos are chosen. The painting is target.jpg and the map is map.png.
