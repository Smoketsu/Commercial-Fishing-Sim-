# Ask Astra for a 3D model

Give a sentence, get a textured model in the Unity project. OpenAI's Astra cannot output a mesh file. It writes a Blender script instead. `build.py` runs that script, bakes the textures and takes pictures. Astra looks at the pictures and corrects its work up to two times.

## Make or change a model

```
python Tools/Astra/astra.py LobsterTrap "Weathered wooden lobster trap, 0.9 m long" --tris 6000
python Tools/Astra/astra.py LobsterTrap --change "Make the netting green"
```

Give real dimensions in the request. Then in Unity choose **Minnow → Import Astra models** and drag the prefab from `Assets/MinnowGenerated/Astra` into a scene. Unity writes a `.meta` file beside each new file on first import. Commit those as Unity wrote them. A hand-made one with only an id makes Unity import the textures as cube maps.

| Option | Meaning | Default |
| --- | --- | --- |
| `name` | Model name, letters and digits only | required |
| `request` | What to make | required for a new model |
| `--change` | What to change on an existing model | none |
| `--picture` | Reference picture to show Astra, `.png` or `.jpg`. Repeat it for more. Pictures are sent to OpenAI and not saved with the model | none |
| `--tris` | Triangle budget for the whole model | 8000, or the saved budget |
| `--size` | Texture width and height in pixels | 1024 |
| `--rounds` | How many times Astra reviews its own pictures | 2 |
| `--effort` | How hard Astra thinks: low, medium, high, xhigh, max | medium |
| `--model` | OpenAI model name | gpt-6.3-astra |
| `--via` | `plan` uses your ChatGPT plan through Codex. `api` uses a billed OpenAI API key | plan |

## Files for each model

| File | Contents |
| --- | --- |
| `Assets/Minnow/Art/Astra/<Name>/<Name>.fbx` | The mesh in metres, front facing Unity +Z, base at zero |
| `<Name>-Colour.png`, `-Normal.png`, `-Mask.png` | HDRP maps. Mask is metallic, occlusion, unused, smoothness |
| `Tools/Astra/Models/<Name>.png` | Four-view picture to review before opening Unity |
| `Tools/Astra/Models/<Name>.py` | Astra's Blender script, reused by `--change` |
| `Tools/Astra/Models/<Name>.json` | Every request made, triangle budget and measured size |

## Where the models are used

`AstraModels.Place` puts a prefab into a scene while a menu builds it. It imports the models first if that hasn't been done. Generate the scene again after pulling a new model.

| Scene | Builder | Models |
| --- | --- | --- |
| Sea Trial, net and longline kits | `BoatBuilder` keeps one hidden copy of each in `ShipView.gear`. `NetRigView`, `NetCatchView` and `LineKitView` copy them when that kit is aboard | NetWinchFrame, NetDrum, NetRoller, NetControlStand, NetLever, NetBoom, PackingCod, PackingMackerel, PackingHerring, FlagBuoy, FlagBuoyWhite, LandingWell, HaulerStand, HaulerSheave, LineTub, LineWeight, FishBox, LandedHalibut, BrailScoop |
| Player's own hands | `GloveHand` puts the glove round what a hand holds and bends it. `FishView.Hold` uses it for the rod, fish and hauler, and for a crate or pusher on the Blue Heron, `SeaTrial.ShowOwnArms` for empty hands | WorkGlove |
| Sea Trial, Northbound | The same hidden copies. `NorthboundView` copies it for the pot at the rail | CrabPot |
| Sea Trial, Blue Heron | The same hidden copies. `TrawlView` copies them for the trawl deck | DeckPusher, FishHatch, LooseMackerel, LooseHerring, CodEnd |
| Fish-packing practice | `ProcessingBuilder.Swap` and `Fish` | LandingWell, StopPost, LiftBasket, SortingTable, FishTote, ToteLid, IceScoop, FilletKnife, WorkGlove, OilskinSleeve, PackingCod, PackingMackerel, CodLoin |
| Longline practice | `LonglineBuilder` | BaitTable, BaitTray, LineControlBox, LineHaulerWheel, NetLever, LineWeight |

The quay in Gull Inlet has its own models, all named Quay..., built by `Tools/Quay` and placed by `InletArt.Quay.cs`. It also uses LineTub.

`Tools/Quay` also builds the Blue Heron's deck fittings, named Heron.... They are among the hidden copies in `ShipView.gear`. `HeronFit` puts them aboard, with LandingWell, PackingCod and QuayRopeCoil, and leaves out the plain shapes of her mesh bundle that they replace.

LobsterTrap, RoundBuoy, ShrimpScoop, KingCrab, KingCrabFar, KingCrabEggs, Squid, SquidFar, SquidLamp, SquidBasket, SquidJig, JigReel, LineCod, LiveMackerelFar, Puffin, PuffinFar, HerringGull, HerringGullFar, Eider, EiderFar, Gannet and GannetFar are not placed in a scene yet. HatchCover, TowHandle, LiveMackerel, JunkGnome, JunkDuck, JunkCrate, JunkBarrel, JunkBathtub, JunkSuitcase, JunkFlamingo, JunkDisco, JunkTrophy, JunkGlove and GrapnelHook are among the hidden copies in `ShipView.gear`, for the water skiing and sea junk games. HarbourSeal, HarbourPorpoise and MinkeWhale are in Gull Inlet, placed by `InletArt.Animals.cs`. TableCrab, TableFish and LooseShrimp are on the sorting tables, drawn by `ShrimpView.cs`. ShrimpScoop is for the Blue Heron's shrimp table. LooseShrimp is a very light heap for shrimp more than half a metre from the player. KingCrabFar is the light king crab for more than a metre away. KingCrabEggs turns KingCrab into an egg-carrying female: same place, turn and scale. SquidFar is the light squid for the school and full baskets. LineCod is a 0.72 m cod with full detail on both sides, for the longline, where PackingCod is still enlarged. LiveMackerel is a swimming mackerel for the rods, nose at its origin: turn `Peduncle` and then `Fork`, which the game must make a child of it, to beat the tail. LiveMackerelFar is its light copy for schools. HatchCover and TowHandle are for water skiing: the cover's top is at its origin, and the handle's bar runs along x through its origin. JunkGnome, JunkDuck, JunkFlamingo, JunkDisco, JunkTrophy and JunkGlove are sea junk finds. JunkDisco turns about y, and JunkGlove is stretched along y as one piece. JunkCrate, JunkBarrel, JunkBathtub and JunkSuitcase are hollow, with a child `Lid` that turns about x at the back edge. GrapnelHook stands on its prongs, with its eye on top. Puffin is a whole bird in flight with children `LeftWing` and `RightWing`, which turn at the shoulder, and `Sitting`, a second whole bird afloat with the waterline at y 0: show either the flying parts or `Sitting`. HerringGull and Eider are built the same way. PuffinFar, HerringGullFar and EiderFar have the same parts for distance; `far_bird.py` makes them. JigReel stands on the rail and turns its `Drum`. SquidLamp hangs from a pipe through its origin, and its bulb is a separate child `Glass`. Keep its material one-sided: the near wall of the bulb is left out, so you look inside. HarbourSeal turns its `Head`; after baking it again, run `python Tools/Astra/light_joint.py HarbourSeal Head`, or a black gap opens at its throat; HarbourPorpoise and MinkeWhale swing their `Flukes`. On TableCrab, turn `ClawL` and `ClawR` to lift an arm, and `PincerL` and `PincerR`, which must first be made children of them, to open a claw. `loose_fish.py` makes a light fish, such as LooseMackerel or LooseHerring, from a detailed one. `shrimp_heap.py` piles copies of PinkShrimp into the two heaps, and `far_king_crab.py` makes KingCrabFar from KingCrab, SquidFar from Squid and LiveMackerelFar from LiveMackerel. SquidLamp's normal map was corrected after baking, so building it again from its script gives a dark bulb. PinkShrimp has only its script here; `build.py` makes the model again.

## Texture sizes

`shrink.py` makes the textures the game uses from the full-size bakes. Git keeps only these copies.

| Width of colour and normal maps | Models |
| --- | --- |
| 2048 | BaitTable, BrailScoop, CodEnd, CrabPot, DeckPusher, FishHatch, HarbourSeal, HatchCover, HaulerStand, HeronCanopy, HeronLine, HeronPackTable, JunkCrate, KingCrab, LandingWell, Lighthouse, LineCod, LineControlBox, LineTub, LiveMackerel, MenuBuoy, MinkeWhale, MossBoat, NetBoom, NetWinchFrame, OilskinSleeve, PotTable, PotTableBed, QuayCrane, QuayDeckA, QuayDeckB, QuayGableCold, QuayGableNorth, QuayGableSouth, QuayNameBoard, QuayWallNorth, QuayWallSouth, SortingTable |
| 512 | CrabBasket, GrapnelHook, HeronFenderOrange, HeronFenderYellow, HookBlock, LiveMackerelFar, LooseHerring, LooseMackerel, LooseShrimp, PotBuoy, PotMarker, PotRam, QuayFender, QuayHook, QuayHose, QuayLadder, QuayLamp, QuayPile, SquidFar, SquidJig |
| 256 | EiderFar, GannetFar, HeronMark, HerringGullFar, NetFloat, NetFloatYellow, PotStop, PuffinFar, ReturnHandle, SignalLamp, WellLatch |
| 1024 | All others |

The mask map is 1024 wide at most. The large pieces and the sleeve, which is always close to the player's eyes, looked blurred at 1024 from normal playing distance. The others did not.

## Setup

- Python 3.13 and `pip install bpy==5.3.1` (Blender as a Python package, about 1 GB). Blender itself is not needed.
- `pip install numpy pillow` for `shrink.py`.
- `npm install -g @openai/codex`. Both routes need Codex, because its sandbox isolates Astra's scripts.
- To use your ChatGPT plan: `codex login` and sign in with ChatGPT in the browser. Usage counts toward the plan's Codex allowance. The tool stops, rather than billing, if Codex is not signed in with ChatGPT.
- To use the API: add `--via api` and set `OPENAI_API_KEY`. The project's cloud environment already supplies the key. Requests are billed to that OpenAI account.
- The token count is printed at the end either way.
- `python Tools/Astra/far_crab_pot.py` makes the crab pot's simple far version, with flat see-through netting that doesn't shimmer. **Import Astra models** uses any `<Name>-Far.fbx` and `<Name>-Net.png` it finds.
- `python Tools/Astra/test_astra.py` checks the build, textures, FBX direction and isolation without contacting OpenAI.

## Limits

- `WorkGlove` has bones. After it is built again, run `python Tools/Astra/rig_glove.py Assets/Minnow/Art/Astra/WorkGlove/WorkGlove.fbx`, which adds them and checks that no joint gets too thin.
- A model is one mesh, plus any moving parts the request asks for. Say which part moves and where it turns, for example "the tail is a moving part that swings at its root". It arrives as a child object named after the part, with its origin on the hinge and the same texture. Models that existed before this need a new request or `--change` to get one.
- No transparency, animation or colliders. Only the crab pot has a far version.

## Safety

Astra's scripts are code written by an outside AI, so they run inside Codex's sandbox. A script can read only Python, Blender, Codex's program files and `build.py`. It can write only to one temporary folder, and it has no network. Before each script runs, `build.py` tries to open a private file in the home folder and to reach the network. If either works, it stops and the script is not run. The import check in `build.py` only catches mistakes.
