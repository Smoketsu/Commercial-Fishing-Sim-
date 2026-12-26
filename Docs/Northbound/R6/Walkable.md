# Walkable Northbound

One player can walk the whole 34 m crab boat, use its stairs and ladders, and stand twelve crew posts. This is a separate practice scene. It does not touch Sea Trial, the other boats, saves or the network code.

**Unity status: first run on 2026-12-21, Unity 6000.0.58f1, Windows.** Scene generation, both Play Mode tests (`WholeShipTour`, `CrewPosts`) and all 222 Edit Mode tests pass. The Windows player builds, opens on the working deck and closes without errors in its log. See [First Unity run](#first-unity-run) for what was fixed, what still looks wrong and what was not tested.

## Try it in Unity

1. In the repository folder run `python Tools/Northbound/R6/FBX/Unpack.py`.
2. Copy `Assets/Minnow` into the Unity project as usual.
3. Choose **Minnow → Northbound → Generate and open walkable ship**. Pick the `Tools/Northbound/R6/FBX/Ready/Full` folder when asked. The first run imports the ship and its textures. Later runs reuse that copy.
4. Press Play and click the picture to capture the mouse.

| Key | What it does |
|---|---|
| WASD, Shift | Walk, run |
| E | Climb a ladder, take a crew post, leave a post |
| T | Calm, moderate or rough sea |
| C | Show or hide the six static crew figures |
| K | Start or stop the guided tour of the whole ship |
| H, Esc | Hide the key list, release the mouse |

**Minnow → Northbound → Build Windows walkable ship** writes `Build/NorthboundWalk/NorthboundWalk.exe`. For an unattended build use `-batchmode -executeMethod Minnow.Editor.NorthboundWalkBuilder.Batch -nbFull <Ready/Full folder> -nbPlayer`.

## What was changed on the ship

The source model is untouched. The builder leaves these parts out, because they block the only way through a stairwell:

- A guard rail across the foot of the bridge stair.
- A bundle of cables and two ceiling lamps hanging in the engine stairwell.
- One 2 cm deck seam line that crossed the open stairwell.

It also adds the three top steps of the engine stair, which the model does not have. These are worth fixing in the next version of the ship model.

## How it works

- **Two ships.** `Ship` is what you see and it rolls with the sea. `Collision` is invisible and never moves. The player walks on the still one and the camera is placed at the same spot on the moving one, so nobody slides or falls through in a swell. The roll does not push the player yet.
- **Swell.** The ship lies on the water drawn around it: six height samples give its rise, trim and roll, eased over half a second (`Ease` in `NorthboundWalk.cs`). In a test with the ship moving on its own, rough seas came through the mess floor.
- **Collision is two-sided.** Unity only collides with the front of a triangle, and 940 closed parts of the model are inside out, including the engine room floor. The builder adds every collision triangle facing both ways.
- **Stairs** are covered by hidden slopes level with the step edges. The player's step-up is switched off on them (`onStair`), because Unity lifts the player by the step height before moving sideways and that jammed the head under the engine stair opening.
- **Paint.** The ship is coloured by vertex paint, which Unity's standard HDRP material ignores. The builder turns it into tinted materials and one small colour palette. On small props with shaded paint, such as the binoculars, each triangle gets one flat colour.
- **Sea below deck.** The water surface passes through the lower deck. An invisible sheet hides it in the stairwells. While your eyes are below the main deck a second sheet in front of the camera (`Cover`) hides it everywhere. Both need **Rendering > Water > Exclusion** in the HDRP quality assets, which the builder now turns on. That is a project-wide setting.
- **Sea in her rooms.** In a storm a wave can stand higher than the main deck. In the game the second sheet is therefore also on while the camera is in the house, on the bridge or in the forecastle (`NorthboundHull.Room`). Unseen walls just outside those rooms (`NorthboundHull.SeaWalls`, drawn with `SeaThroughOpenings.shader`) then let the sea show again wherever nothing solid stands before them, which is in the open doors and the windows. A new door or window needs no change. Seen from the deck, a wave still shows inside an open door.

## Files

| File | Purpose |
|---|---|
| `Assets/Minnow/Resources/Northbound/Walk.json` | Every position: ramps, ladders, posts, lamps, tour |
| `Assets/Minnow/Runtime/Northbound/NorthboundLayout.cs` | Reads that file |
| `Assets/Minnow/Runtime/Northbound/NorthboundWalk.cs` | Player, camera, posts, ladders, tour, swell |
| `Assets/Minnow/Editor/Northbound/NorthboundWalkBuilder.cs` | Builds the scene from the FBX |
| `Assets/Minnow/PlayTests/NorthboundSmoke.cs` | Play Mode tests: full tour, and every crew post with a picture |
| `Tools/Northbound/R6/WalkCheck.py` | Checks the layout against the ship without Unity |

## Settings in Walk.json

Points are `[starboard, up, forward]` in metres from the centre of the transom at main deck height. Decks are at 3.15 (bridge), 2.38 (foredeck), 0 (main) and -2.85 (lower).

| Name | Meaning |
|---|---|
| `spawn` | Where the player starts, and returns after going overboard |
| `body.radius`, `body.height`, `body.eye` | Half the player's width, their height, and the camera height, in metres |
| `body.step`, `body.slope` | Tallest ledge walked up in metres, steepest slope in degrees |
| `ignore` | Meshes whose names start with these are not solid |
| `ramps`: `low`, `high`, `width` | Foot, head and width of each hidden stair slope |
| `treads`: `min`, `max` | Corners of each added step |
| `cuts`: `mesh`, `min`, `max` | Ship mesh and box. Triangles wholly inside the box are left out |
| `paint`: `mesh`, `min`, `max`, `at` | A marking the model raises as a thin slab: ship mesh, box, and where the flat paint lies on the box's thinnest axis. Only the slab's outer face stays, moved to `at` |
| `ladders`: `path` | x, y, z triples from the bottom standing point to the top one |
| `lamps`: `at`, `range`, `power` | Position, reach in metres, brightness in candela |
| `posts`: `name`, `duty` | Text shown to the player |
| `posts`: `figure` | Static crew figure hidden while the player has the post |
| `posts`: `floor`, `eye`, `yaw`, `pitch` | Deck height, camera position, starting view in degrees to starboard and down |
| `tour`: `at`, `ladder` | End of each leg, and whether the leg is a ladder |

The settings inside each script are explained beside them.

## Checked outside Unity

Run `python Tools/Northbound/R6/Unpack.py full`, then `python Tools/Northbound/R6/WalkCheck.py` (Python 3.10+, NumPy, about 20 seconds). It fills a 5 cm grid with the real ship and confirms that 204 m² can be reached on foot, that all twelve posts and both ladders are in reach, and that the 151 m tour is clear on every leg.

It treats the player as a simple cylinder on a level ship. It cannot see inside-out surfaces or Unity's step-up, and it passed while the player was stuck on the engine stair in Unity. Real collision, appearance, lighting and frame rate need Unity.

## First Unity run

Pictures are in [Unity/Walk](Unity/Walk): the twelve crew posts, and the ship, stairs, hold and foredeck.

Fixed in this run:

- The player stuck halfway down the engine stair, head against the deck edge.
- The player sank 12 cm into the engine room floor and could not climb out.
- The guided tour logged an error each time it started a ladder.
- Rough seas showed inside the mess: 96 of 383 samples had water above the house floor, by up to 1.27 m. After the fix, none of 648 did.
- Cabins and the lower deck were too dark. Lamps are five times brighter.
- Sunlit bridge glass turned milky. Its colour is now 40% as strong.

Still wrong or worth a look:

- The Hook and guide view has the hauler drum across its right third.
- The three added engine stair steps are plain grey, without the orange edge of the others.
- The bow stair walls are plain dark panels with a bright spot from the lamp.
- In a calm sea the sky and water are as dark as dusk. This is the lighting shared with the other boats.
- In rough seas a crest can briefly come about 15 cm over the open working deck.
- The 940 inside-out parts are worth turning round in the next ship model.

Fixed later, in version 33, and not yet seen in Unity:

- Lamps reflected as bright white spots in the bridge windows. The one near the horizon is the forward bridge lamp. The one lower down, seen only from the tall view, is the mess lamp, whose light casts no shadows and so passes the floor. `GlassSoft` in `NorthboundWalkBuilder.cs` is the size of a lamp's shine, 1.5 m instead of HDRP's 2.5 cm, for the 12 lamps less than 15 m from the stern. Only those reach a window, and the ones on the lower deck could show in the mess windows from close by. Their rooms stay as bright, but galvanized steel there shines less sharply. The 8 lamps further forward are unchanged.

Not tested: walking by keyboard and mouse, the tour in the Windows build, other graphics settings or PCs, long sessions, and frame rate. A rough reading was about 100 frames per second at 1955x746 in the editor with other installs running, so do not rely on it.

## Not included

- Working controls at the posts. Taking a post gives you the view and the duty text only.
- Other players or moving crew. The six figures are the model's fixed figures.
- Swimming and the stern recovery ladder. Going overboard puts you back on deck.
- Carrying a tote, crew sliding in rough seas, and performance runs.
