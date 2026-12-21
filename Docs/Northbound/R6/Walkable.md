# Walkable Northbound

One player can walk the whole 34 m crab boat, use its stairs and ladders, and stand twelve crew posts. This is a separate practice scene. It does not touch Sea Trial, the other boats, saves or the network code.

**Unity status: not yet run.** The checks outside Unity pass (see below). Unity results will be added here.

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
- **Stairs** are covered by hidden slopes level with the step edges.
- **Paint.** The ship is coloured by vertex paint, which Unity's standard HDRP material ignores. The builder turns it into tinted materials and one small colour palette. On small props with shaded paint, such as the binoculars, each triangle gets one flat colour.
- **Sea below deck.** The water surface passes through the lower deck. An invisible sheet hides it in the stairwells, and it is switched off while your eyes are below the main deck.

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
| `ladders`: `path` | x, y, z triples from the bottom standing point to the top one |
| `lamps`: `at`, `range`, `power` | Position, reach in metres, brightness in candela |
| `posts`: `name`, `duty` | Text shown to the player |
| `posts`: `figure` | Static crew figure hidden while the player has the post |
| `posts`: `floor`, `eye`, `yaw`, `pitch` | Deck height, camera position, starting view in degrees to starboard and down |
| `tour`: `at`, `ladder` | End of each leg, and whether the leg is a ladder |

The settings inside each script are explained beside them.

## Checked outside Unity

Run `python Tools/Northbound/R6/Unpack.py full`, then `python Tools/Northbound/R6/WalkCheck.py` (Python 3.10+, NumPy, about 20 seconds). It fills a 5 cm grid with the real ship and confirms that 204 m² can be reached on foot, that all twelve posts and both ladders are in reach, and that the 151 m tour is clear on every leg.

It treats the player as a simple cylinder on a level ship. Real collision, appearance, lighting and frame rate need Unity.

## Not included

- Working controls at the posts. Taking a post gives you the view and the duty text only.
- Other players or moving crew. The six figures are the model's fixed figures.
- Swimming and the stern recovery ladder. Going overboard puts you back on deck.
- Carrying a tote, crew sliding in rough seas, and performance runs.
