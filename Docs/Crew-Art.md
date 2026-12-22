# Crew characters and cosmetics

Three body shapes share one 68-bone skeleton, and everything the crew wears is a separate piece. Any piece fits any body.
The art is made in `Tools/Crew` and the game dresses each deckhand when the boat loads.

## How it fits together

| Part | What it does |
|---|---|
| `Tools/Crew/crew.py` | The bodies, clothes, paints and finished looks |
| `Tools/Crew/look.py`, `sheet.py` | Review pictures and contact sheets |
| `Tools/Crew/test_crew.py` | Checks skin weights, symmetry, triangle count, reach, and every piece on every body |
| `Tools/Crew/export.py` | Writes `Assets/Minnow/Art/Crew`: one FBX per body and `Wardrobe.json` |
| `Editor/CrewArt.cs` | Import settings, and hands the models to the generated boat |
| `Runtime/CrewWardrobe.cs` | Reads `Wardrobe.json`: what a look wears and its colours |
| `Runtime/CrewFigure.cs` | One modelled crew member: clothes, joints, hands, face, wet and ice |
| `Core/CrewLimb.cs` | Two-bone reach for arms and legs, tested without Unity |

The old box crew is still there, unseen, and still takes every pose. After each frame's posing the figure reads the
boxes and bends real joints to match. Movement, collision, reach and the network did not change.
If `crewBodies` or `wardrobe` on `ShipView` is empty, the box crew is drawn as before.

## Wardrobe.json

| Field | Meaning |
|---|---|
| `Paints` | One column of the paint strip each. `Key` name, `Hex` usual colour, `Rough` 0 polished to 1 matt, `Metal` 1 for bare metal |
| `Slots` | `Key` slot name, `Items` what fits there. `none` leaves it bare |
| `Looks` | `Name`, `Shape` (which FBX), `Worn` (one item per slot, in slot order), `Dyes` (paints with another colour) |

The first six looks belong to the six crew places. They are cosmetic and local: nothing is saved, sold or sent.

## Add a cosmetic

1. Write a function in `crew.py` named slot, underscore, item, such as `hat_teapot(m, look, J)`. `m` is the mesh to add to,
   `look` the character, `J` the joints. Design it on the plain body. The shapes stretch it to fit.
2. Add `teapot` to its slot in `WARDROBE`, and any new colour to `PAINT`.
3. Run `python Tools/Crew/test_crew.py`, then `python Tools/Crew/export.py`. Both need `pip install bpy==5.3.1`.
4. Rebuild the trial scenes in Unity.

## Known limits

- Players cannot choose or unlock clothes yet. That needs a menu, a network field and a decision about saves.
- First-person hands are still the old gloves and sleeves.
- Paint is flat colour. The grain and wear in the Blender pictures are not in the game.
- Arms stretch up to 1.4 times to reach a grip, as the box sleeves do.
- `Freeze` exists on the figure, but no weather calls it yet.
