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
| Sea Trial, net and longline kits | `BoatBuilder` keeps one hidden copy of each in `ShipView.gear`. `NetRigView`, `NetCatchView` and `LineKitView` copy them when that kit is aboard | NetWinchFrame, NetDrum, NetRoller, NetControlStand, NetLever, NetBoom, PackingCod, PackingMackerel, PackingHerring, FlagBuoy, FlagBuoyWhite, LandingWell, HaulerStand, HaulerSheave, LineTub, LineWeight, FishBox, LandedHalibut, LineCod, BrailScoop |
| Player's own hands | `GloveHand` puts the glove round what a hand holds and bends it. `FishView.Hold` uses it for the rod, fish and hauler, and for a crate or pusher on the Blue Heron, `SeaTrial.ShowOwnArms` for empty hands and for the wrench, the ice mallet and the ice pusher | WorkGlove |
| Sea Trial, Northbound | The same hidden copies. `NorthboundView` copies it for the pot at the rail, and `NorthboundFit` for the eight stowed ones. `BaitView` copies the others for the [bait station](../../Docs/Bait.md) | CrabPot, BaitTable, FilletKnife, PackingHerring |
| Sea Trial, Blue Heron | The same hidden copies. `TrawlView` copies them for the trawl deck | DeckPusher, FishHatch, LooseMackerel, LooseHerring, CodEnd |
| Fish-packing practice | `ProcessingBuilder.Swap` and `Fish` | LandingWell, StopPost, LiftBasket, Sockeye, SortingTable, FishTote, ToteLid, IceScoop, FilletKnife, WorkGlove, OilskinSleeve, PackingCod, PackingMackerel, CodLoin |
| Longline practice | `LonglineBuilder` | BaitTable, BaitTray, LineControlBox, LineHaulerWheel, NetLever, LineWeight |

The quay in Gull Inlet has its own models, all named Quay..., built by `Tools/Quay` and placed by `InletArt.Quay.cs`. It also uses LineTub.

`Tools/Quay` also builds the Blue Heron's deck fittings, named Heron.... They are among the hidden copies in `ShipView.gear`. `HeronFit` puts them aboard, with LandingWell, PackingCod and QuayRopeCoil, and leaves out the plain shapes of her mesh bundle that they replace. HeronHelm, made by Astra, is her console and navigation bench in the ship's own axes, so it goes at her origin. Its blank screens and dials lie 3.5 to 5 mm behind the old ones, which `HeronFit.faces` keeps, because the game lights them. HeronHull, HeronWheelhouse, HeronGantry, HeronNetGear, HeronRails, HeronMast, HeronWinchPower, HeronRescue, HeronHold (fish hold and the engine room's walls), HeronEngine, HeronHullSigns (name, home port, warning signs and the paint on her deck), HeronSigns (the signs of the rooms below) and HeronLiftSigns (hazard stripes of the fish lift) go at her origin too, instead of the bundle parts in `HeronFit.gone`. HeronGateSigns has the stripes of one lift gate. `HeronFit` hangs a copy on each of the two gates, so that it moves with them. The Northbound has the same: NorthboundHull, NorthboundHouse, NorthboundForedeck, NorthboundDeck, NorthboundFloors, NorthboundRails, NorthboundMast, NorthboundEngine, NorthboundStairs (the passage below deck; the flights are in the house and the foredeck), NorthboundWells, NorthboundColdHold, NorthboundHullSigns and NorthboundSigns go at her origin instead of the meshes in `NorthboundFit.gone`. Ice bends those in `NorthboundDents.Detailed`, so `AstraModels` keeps them readable.

LobsterTrap, RoundBuoy and ShrimpScoop are not placed in a scene yet. TunaRod points along +z with its origin in the upper hand; its children `Spool` and `Crank` turn about x. `TunaRodView.cs` draws the two of the tuna trip and bends the blank, so its FBX must stay readable (Read/Write in the import settings). Gaff points along +z too, with its origin in the after hand and its hook hanging toward -y. TunaHarpoon has the same origin and direction, its line along the lower side, and a child `Dart` that comes off. TailRope lies flat, its open loop toward +z. `TunaView.cs` draws all three, and makes the gaff's pole as long as the reach needs, so Gaff must stay readable as well. Pollock, the Atlantic one, has its nose at the origin and points along +z. `FishBake.cs` cuts it into the parts of a live mackerel and lays it on its side for the trawl, so Pollock and PollockFar must stay readable too. AlaskaPollock and Sockeye are used the same way, with their Far copies. Bluefin and BluefinFar are the same way round, and it lays them on their side for the tuna trip. JonahCrab stands on its origin, and `far_king_crab.py` makes JonahCrabFar, for full baskets. JonahCrabEggs turns it into an egg-carrying female: same place, turn and scale. All three are on the Northbound in Gull Inlet, drawn by `NorthboundView.cs`. RodReel is Tin Minnow's six fishing rods: `TackleBake.Rod` places it when Sea Trial is generated and hangs `Blank0` to `Blank9` on each other, so that the rod bends. BeerCan, Cigarette, DieBone and DieRed are for the crew's breaks, drawn by `ViceView.cs`. Cigarette has a child `Ember`, the glowing tip. Squid, SquidFar, SquidLamp, SquidBasket, SquidJig and JigReel are aboard for squid fishing, drawn by `SquidView.cs`. KingCrab, with KingCrabEggs on the females, is on the Northbound's sorting table, and KingCrabFar is there from farther away and in the crab baskets. HarbourSeal, HarbourPorpoise and MinkeWhale are in Gull Inlet, placed by `InletArt.Animals.cs`. TableCrab, TableFish and LooseShrimp are on the sorting tables, drawn by `ShrimpView.cs`. ShrimpScoop is for the Blue Heron's shrimp table. LooseShrimp is a very light heap for shrimp more than half a metre from the player. KingCrabFar is the light king crab for more than a metre away. KingCrabEggs turns KingCrab into an egg-carrying female: same place, turn and scale. SquidFar is the light squid for the school and full baskets. LineCod is the 0.72 m cod on the longline, with full detail on both sides because it hangs. LiveMackerel is the rods' fish: on the line, in the hand, on deck and in the ice tray. LiveMackerelFar is its light copy for the feeding schools. `TackleBake.Fish` places both when Sea Trial is generated and makes `Fork` a child of `Peduncle`, so that the tail beats. LiveMackerel is also among the hidden copies in `ShipView.gear`, with HatchCover, TowHandle, JunkGnome, JunkDuck, JunkCrate, JunkBarrel, JunkBathtub, JunkSuitcase, JunkFlamingo, JunkDisco, JunkTrophy, JunkGlove and GrapnelHook, for the water skiing and sea junk games. So are IceMallet and IcePusher for the ice, PowerBoard, RepairPlate and RepairWrench for repairs, and BilgePump in the Northbound's engine room. CatchBucket is the bucket of the lure game, drawn by `TrailView.cs`, which folds its child `Handle` down over the rim. IntakeStrainer and IntakeHook were made for the flat grating of an earlier version, and no longer fit the sea strainer. The hatch cover's top is at its origin, and the tow handle's bar runs along x through its origin. JunkGnome, JunkDuck, JunkFlamingo, JunkDisco, JunkTrophy and JunkGlove are sea junk finds. JunkDisco turns about y, and JunkGlove is stretched along y as one piece. JunkCrate, JunkBarrel, JunkBathtub and JunkSuitcase are hollow, with a child `Lid` that turns about x at the back edge. GrapnelHook stands on its prongs, with its eye on top. The birds, from Puffin to the end of `ShipView.GearNames`, and their light copies such as PuffinFar are drawn by `BirdView.cs`. Puffin is a whole bird in flight with children `LeftWing` and `RightWing`, which turn at the shoulder, and `Sitting`, a second whole bird afloat with the waterline at y 0: show either the flying parts or `Sitting`. The other birds are built the same way. Every bird's light copy, such as PuffinFar, has the same parts for distance; `far_bird.py` makes them. JigReel stands on the rail and turns its `Drum`. SquidLamp hangs from a pipe through its origin, and its bulb is a separate child `Glass`. Keep its material one-sided: the near wall of the bulb is left out, so you look inside. HarbourSeal turns its `Head`; after baking it again, run `python Tools/Astra/light_joint.py HarbourSeal Head`, or a black gap opens at its throat; HarbourPorpoise and MinkeWhale swing their `Flukes`. On TableCrab, turn `ClawL` and `ClawR` to lift an arm, and `PincerL` and `PincerR`, which must first be made children of them, to open a claw. `loose_fish.py` makes a light fish, such as LooseMackerel or LooseHerring, from a detailed one. `shrimp_heap.py` piles copies of PinkShrimp into the two heaps, and `far_king_crab.py` makes KingCrabFar from KingCrab, SquidFar from Squid, LiveMackerelFar from LiveMackerel and PollockFar from Pollock. SquidLamp's normal map was corrected after baking, so building it again from its script gives a dark bulb. PinkShrimp has only its script here; `build.py` makes the model again.

## Texture sizes

`shrink.py` makes the textures the game uses from the full-size bakes. Git keeps only these copies.

| Width of colour and normal maps | Models |
| --- | --- |
| 4096 | DockBoatA, LaidUpSeiner |
| 2048 | AlaskaPollock, BaitTable, BellCrane, Bluefin, BrailScoop, BridgeConsole, BridgeFloor, BridgeGauges, BridgeGlow, BridgeLining, BridgeOutfit, CodEnd, CrabPot, DeckPusher, DockBoatB, DockBoatC, DockCrane, DockForklift, EngineBoard, FishHatch, FishTubOpen, HarborTug, HarbourSeal, HatchCover, HaulerStand, HelmDash, HelmOverhead, HeronCanopy, HeronEngine, HeronGantry, HeronHelm, HeronHold, HeronHull, HeronHullSigns, HeronLine, HeronMast, HeronNetGear, HeronPackTable, HeronRails, HeronSigns, HeronWheelhouse, IceCart, IceShed, JunkCrate, KingCrab, LandingWell, Lighthouse, LineCod, LineControlBox, LineTub, LiveMackerel, MenuBuoy, MinkeWhale, MinnowMast, MossBoat, NetBoom, NetHeap, NetWinchFrame, NorthboundCabins, NorthboundColdHold, NorthboundDeck, NorthboundEngine, NorthboundFloors, NorthboundForedeck, NorthboundHouse, NorthboundHull, NorthboundHullSigns, NorthboundMast, NorthboundRails, NorthboundSigns, NorthboundStairs, NorthboundWells, OilDrums, OilskinSleeve, OldDory, PotTable, PotTableBed, PowerBoard, QuayCrane, QuayDeckA, QuayDeckB, QuayGableCold, QuayGableNorth, QuayGableSouth, QuayNameBoard, QuayWallNorth, QuayWallSouth, RodReel, ShipChartTable, ShipCrane, ShipDinette, ShipEngineEnd, ShipGalley, ShipHauler, ShipRack, Sockeye, SortingTable, TimberHoist, TunaHarpoon, TunaRod |
| 512 | BilgeLines, BreakerSet, CrabBasket, DieBone, DieRed, DunnageBed, GrapnelHook, HelmClutch, HelmThrottle, HeronFenderOrange, HeronFenderYellow, HeronGateSigns, HeronLiftSigns, HookBlock, HoseCoil, IceDrumBlue, IceDrumRed, IceFuelPump, IceNetPost, IntakeHook, LiveMackerelFar, LooseHerring, LooseMackerel, LooseShrimp, MinnowRing, PotBuoy, PotMarker, PotRam, QuayFairlead, QuayFender, QuayHook, QuayHose, QuayLadder, QuayLamp, QuayPile, RepairWrench, ShipPorthole, SortButtons, SquidFar, SquidJig, WallLight, YardLight |
| 256 | AlaskaPollockFar, ArcticTernFar, BaldEagleFar, BlackBackedGullFar, BlackGuillemotFar, BlackScoterFar, BluefinFar, Cigarette, CrestedAukletFar, DoubleCrestedCormorantFar, EiderFar, EmperorGooseFar, FulmarFar, GannetFar, GlaucousWingedGullFar, GreatSkuaFar, HarlequinFar, HeronMark, HerringGullFar, HornedPuffinFar, KittiwakeFar, KittlitzsMurreletFar, LongTailedDuckFar, ManxShearwaterFar, MarbledMurreletFar, MurreFar, NetFloat, NetFloatYellow, PelagicCormorantFar, PigeonGuillemotFar, PollockFar, PotStop, PuffinFar, RazorbillFar, ReturnHandle, ReturnPipe, SignalLamp, SockeyeFar, StellersEiderFar, TuftedPuffinFar, WellLatch |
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
- A model with a `<Name>-Glow.png` is lit in the colours of that picture. `python Tools/Astra/glow.py` paints it for the models in its list `LAMPS`; run it again after each new bake of one of them.
- Two pieces that share a surface bake black and flicker in the game. `build.py` lifts the smaller one by 1.5 mm and prints how many sides it lifted (`apart`).
- `python Tools/Quay/far_minnow.py HeronHelm` makes a boat fitting's simple version, `<Name>-Far.fbx`, for shadows and distance: about 4,000 triangles, within 10 mm of the detailed one, same textures. Its size limits are in the script's `FAR`, and the changeover in `AstraModels.Share`. No Astra request.
- `python Tools/Astra/far_bird.py <folder of the bird> <folder of the light copy> [step]` makes a bird's light copy for the distance: about 500 triangles, one 256 texture, same part names and pivots. `step` is the fineness of the skin in bird lengths; leave it out, or give `.0018` when a thin tail breaks off, as for LongTailedDuck. No Astra request.
- `python Tools/Astra/signs.py draw <Name> <rooms.py> <out>`, then the same with `place` and the folder of the finished models, makes warning signs, labels and names as flat cards that lie on the walls. `heron_signs.py`, `heron_hull_signs.py`, `heron_lift_signs.py` and `heron_gate_signs.py` list the Blue Heron's. A model whose name ends in `Signs` gets a see-through material without a shadow. No Astra request. `northbound_hull_signs.py` and `heron_hull_signs.py` also list the paint on the two working decks (lines, arrows, dashes). `strip_marks.py` took out the raised blocks that Astra had modelled for it. Lettering, lines and stripes are always paint, never shapes. Values for paint, of kind `mark`:

  | Name | Meaning |
  | --- | --- |
  | `text` | Shape: `line`, `dash`, `arrow` or `hazard` (leaning stripes) |
  | `tone` | Colour of the paint, red, green and blue from 0 to 255 |
  | `w`, `h` | Size of the card, metres. `turn=90` lays `w` along the ship |
  | `wear` | 0 is new. Higher lets more of the surface show through |
  | `px` | Picture points per metre |
  | `lift` | Metres in front of the surface |
  | `arm` | Thickness of an arrow's arms along the card, metres |
  | `stripes` | How many hazard stripes |
  | `loose` | The surface is in no finished model, such as the fish lift in `BlueHeron.bytes`. The card then lies exactly at `at` |
  | `SHEET` | For the whole list: width of the picture, 2048 when left out |
- `python Tools/Astra/northbound_foredeck_edge.py Assets/Minnow/Art/Astra` added the rail across the back edge of the Northbound's foredeck and the pale plating beside it. It has run. Run it again only on a new NorthboundForedeck from Astra.
- `python Tools/Astra/northbound_clear_stairs.py Assets/Minnow/Art/Astra` cleared the Northbound's stairs and her hold ladder. Astra had copied what stood across them in the R6 model. `cuts` in `Walk.json` leaves most of that out of the R6 model, but does not reach these files. It has run, and stops by itself on files it already changed. Run it again only on a new NorthboundHouse, NorthboundEngine, NorthboundRails or NorthboundStairs from Astra, then `far_minnow.py` for the same four. Its variables:

  | Name | Meaning |
  | --- | --- |
  | `SIDES` | Starboard place of the rails on each side of them, and which way is away from the stairs (1 starboard, -1 port) |
  | `OUT`, `IN` | How far the guard round the opening moved out, .048 m, and the handrails moved in, .04 m, so that they no longer run through each other |
  | `DECKS` | Heights of the main deck and the bridge, which both have such a guard |
  | `TREAD` | Middle of the highest step the engine stair had. The three steps above it are copies |
  | `HATCH` | Where the pipe, conduit and cable tray under the deck now start, 11.62 m forward of the transom. The hatch of the hold ladder ends at 11.41 |
- `python Tools/Astra/test_astra.py` checks the build, textures, FBX direction and isolation without contacting OpenAI.

## Limits

- `WorkGlove` has bones. After it is built again, run `python Tools/Astra/rig_glove.py Assets/Minnow/Art/Astra/WorkGlove/WorkGlove.fbx`, which adds them and checks that no joint gets too thin.
- A model is one mesh, plus any moving parts the request asks for. Say which part moves and where it turns, for example "the tail is a moving part that swings at its root". It arrives as a child object named after the part, with its origin on the hinge and the same texture. Models that existed before this need a new request or `--change` to get one.
- No transparency, except on models named `...Signs`. No animation or colliders. Only the crab pot has a far version.

## Safety

Astra's scripts are code written by an outside AI, so they run inside Codex's sandbox. A script can read only Python, Blender, Codex's program files and `build.py`. It can write only to one temporary folder, and it has no network. Before each script runs, `build.py` tries to open a private file in the home folder and to reach the network. If either works, it stops and the script is not run. The import check in `build.py` only catches mistakes.
