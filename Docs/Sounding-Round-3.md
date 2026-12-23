# The Sounding, design round 3

Start from round 2, `Assets/Minnow/Core/SoundingArt.cs` (SHA-256 b2b416b6…890).

## Text

Round 2 fixed the pillars: from 400 m the coast now shows long tilted beds, large corners and rubble. Keep that. This round has four places to repair. Replace the named method where a new number can't do it, and leave everything else alone.

**WHAT IS WRONG, biggest first**

1. **THE TIP OF THE SPLIT IS PLAIN BLOCKS** (700 to 400 m, and from 150 m). It is the landmark every trip passes. It shows two smooth orange boxes, a smooth dark green ramp behind them, and a thin horn of basalt standing alone.
   Cause: `LandHeight` makes the steps from `TipDistance`, as S-curves in one direction, so each step is a flat platform with a smooth ramp. Reaches 18 to 20 are short, so each has one or two flat faces. `Interior` and `Summit` join the lips to `Rear`, 17.7 m inland, with big triangles, which is the ramp. The cap ends where `LandHeight` drops, so its last piece stands up as a horn.
   Five Islands ends in a broken ridge. Instead: the ridge falls to the sea in three broken risers of 12 to 22 m, set at different angles, not parallel to each other. Each has the same beds as the wall beside it, joints, an undercut and fallen blocks of 2 to 6 m on the bench below. Benches 4 to 14 m wide, uneven, sloping seaward by 5 to 15 degrees, bare rubble and rock with little soil, never a smooth green sheet. The basalt cap thins out towards the tip and ends in a ragged, stepped edge 5 to 12 m high with loose blocks below it. No horn. The lowest riser meets the high-water mark, and below it the foot is cut by one deep notch. Use at least 6,000 triangles between TipDistance 0 and 60. It must not turn into stairs, a pyramid or a smooth nose.
2. **THE SEAWEED LIES FLAT LIKE PAINT, AND THE WALL ABOVE IT IS SMOOTH** (20 to 60 m). The boat is closest to this all day.
   Cause: weed is a contour cut into the wall's own triangles by `TideTriangle`, so it has no thickness. `WeedColony` runs only where `Hump` is over .79 and one draw in three succeeds, and its cushions are at most .47 m thick on the flat shelf. Nothing hangs. In `WetWall`, `S` and `Sin` curves with 14 rows make one long smooth hollow, with a gloss along it.
   In the photos rockweed is a heavy fleece, 0.3 to 0.9 m thick, that hangs down from every ledge, with shadow under its lower edge and wet rock showing between clumps. Instead:
   a) Build overlapping hanging clumps as low domes that point down: 0.8 to 2.5 m wide, 1 to 3 m long, 0.25 to 0.8 m thick, with a ragged lower edge that stands clear of the rock, in rows like loose shingles. They cover 50 to 70% of the wall between 0.5 and 5 m, dense on ledges and boulders, thin on steep parts, and only within 80 m of a route or of the pots. Farther away keep the contour, with a darker tone at its lower edge.
   b) Put the same clumps round the feet of all flowerpots and on boulders.
   c) Repaint `Rockweed` as strands that hang down and end in small bladders, dark olive, brown and a little yellow, rough, with dark gaps. No flat green.
   d) Between 5 and 10.5 m break the wall: hollows 1 to 6 m wide and 0.5 to 2 m deep, blunt ribs between them, ledges that stop and start, wet seams. Smoothness at most 0.45 in the mask, varying over 0.5 to 2 m, so that no long shine appears.
   e) The pale line is 0.4 to 1.6 m thick with drips and gaps below. Its top stays level at 12.7 m.
3. **CLOSE BY, DRY ROCK IS BIG FLAT TRIANGLES WITH DRAWN DARK BANDS** (20 to 60 m).
   Cause: `BrokenFace` splits a panel several metres wide into four flat triangles round one point, each with its own hard normal. The undercut of a hard bed is one dark strip of even width.
   Instead, on walls within 80 m of a route: panels of 0.8 to 2 m with 0.1 to 0.5 m of relief, soft normals inside a bed and hard edges only at joints and bed edges, crumbled bed ends, stones that stand out, hollows where stones fell. Undercuts vary from 0 to 1.2 m in height, close completely in places, and get their dark from depth, not from a dark material. In `FundyConglomerate` make the pebbles of 2 to 20 cm clear to see from 30 m, in grey, white, dark red and brown.
4. **OLD HARBOR DOES NOT READ AS A PLACE** (120 m). A plain, straight bank with four copies of the same frame and ramp.
   Instead: 14 to 20 foundations of thick posts and stone sills in three uneven rows that climb the bank, no two alike; two house frames with a fallen roof; one chimney standing alone; paths and steps between them; one broad slipway, 7 m wide, that runs from the terrace to below the weed, with its rails and a rotten winch; three broken wharf cribs of log and stone at the foot, weedy up to 6 m. The bank is as rough as other shores, with grass and young spruce coming back between the foundations. All of it within the map's lines.

**SMALLER,** only if triangles allow: the flowerpots' ledges still run round like a screw thread: tilt the beds as planes through the whole pot, let them pinch out, and break them at joints. Close the hairline slits where rubble meets the wall.

**KEEP** the beds, faults, big corners, gullies and rubble of round 2 everywhere else, the outlines of the flowerpots, the houses, trestle, gangway, station, weirs and mast, the `Group` split, the level high-water mark, and the map. Their numbers must stay exactly the same.

**BUDGET.** At most 400,000 triangles, 390,500 are used. Free what you need first: spruce uses 70,000 and 50,000 is enough (the back row and trees over 300 m from any route can be simpler). Rock and weed more than 400 m from a route can be coarser. 24 surfaces at most, all in use. All other rules stay.

**The tests:** the Split from P(700,560) and from 150 m must look like broken rock against the sky. From 25 m the seaweed must throw a shadow and hang.
