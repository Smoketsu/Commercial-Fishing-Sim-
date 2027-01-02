# The Gull Inlet quay's models

`models.py` has one function for each model on the quay, `minnow.py` has the Tin Minnow's fittings, `row.py` has [Lantern Row](../../Docs/Lantern-Row.md) (its pictures come from `row_screens.py`), and `kit.py` has the shapes and surfaces they share. They are written by hand, with no Astra request, and use the same baking, file layout and import settings as `Tools/Astra`.

```
python Tools/Quay/build.py D:/quay-full QuayPost        # one model, about 1 to 4 minutes
python Tools/Quay/build.py D:/quay-full                 # all of them
python Tools/Quay/metas.py QuayPost                     # Unity's settings for a new model, with new ids
```

`D:/quay-full` holds the full-size bakes and stays out of git. Setup is in `Tools/Astra/README.md`. After a change, generate Sea Trial again.

## Where things are

| What | Where |
| --- | --- |
| Texture width and most triangles for each model | `BUDGET` at the end of `models.py` |
| Where each model stands | `Assets/Minnow/Editor/InletArt.Quay.cs` |
| Solid blocks people walk into | `Quayside.Props`. Models fill these sizes, so change both together |
| Distance at which the models appear | `InletView.Near`, 70 m. Farther away, and with low detail on, the old simple shapes show |
| Yard lights | `InletBuilder.Lamps`. They are on when the lamps glow, in the evening and in storms |

The Northbound's working deck (`Pot…`, `HookBlock`, `SignalLamp`, `CrabBasket`, `WellLatch`, `ReturnHandle`) stands where `NorthboundSetter.cs`, `NorthboundPotTrial.cs` and `NorthboundView.cs` put it. The game draws the coloured lens of a signal lamp, the coloured cap on the hauling block and the rods of the rams itself, because they change. The separate pot practice keeps plain shapes. `NetFloat` and `NetFloatYellow` are strung along the net in `NetRigView.cs`, three to a panel. All of them must be listed in `ShipView.GearNames`.

Ice Strait's winter gear (`Ice…`: nets, boxes, pots, drums, tank, pump, boats, sledge, cart, timber, derrick) stands on the pier and quay where `Assets/Minnow/Editor/IceBuilder.cs` puts it, together with some of Gull Inlet's models. `snow`, `dome` and `ridge` lay the snow on it; `skiff`, `netbay`, `netheap` and `frozenboxes` make the kinds that come in more than one version.

The Northbound's buttons, levers and lamps (`HaulerBrake`, `CraneStand`, `IntakePanel`, `CircBox`, `SortButtons`, `ReturnPipe`, `BreakerSet`, `Helm…`) are built from the same `lever`, `button`, `lamp`, `halt`, `toggle` and `plate` as the Blue Heron's `HeronControls`. `NorthboundFit.cs` holds their places, and the boxes around the plain shapes of the R6 model that they replace. A control faces +X, with its origin where that file puts it. `plate` narrows words that are too long for it.

Her deck gear (`ShipCrane`, `ShipHauler`, `ShipLanding`, `ShipRack`, `ShipPotLine`, `ShipPorthole`) is placed by the same file, with x to starboard and z forward. The porthole faces +X like the controls. `slab`, `beam`, `ram`, `pin` and `flange` make plates, girders, hydraulic cylinders, hinge pins and foot plates, and `swing` turns a finished boom to its heading. Three places are fixed by the game: the crane's tip (`NorthboundView.craneTip`), the hauler's drum and sheave (`NorthboundFit.Lead`), and the tops of the pots that `ShipRack` holds. The stowed pots are copies of `CrabPot`. `NorthboundHull.Footing` keeps the crew out of the hauler's mast.

Her furniture (`ShipDinette`, `ShipGalley`, `ShipChair`, `ShipSettee`, `ShipChartTable`) and the end of her engine (`ShipEngineEnd`) come from that file too. All face +X except the dinette, whose benches lie along x. They keep the outlines of the plain shapes, because `NorthboundMap`, where the crew can walk, was made from those. `cushion`, `piping`, `front`, `pull` and `leather` make upholstery and cupboard fronts, and `chartpaper` paints a sea chart.

The Tin Minnow's fittings (`MinnowMast`, `MinnowWindlass`, `MinnowRing`) are in `minnow.py`, which `build.py` joins with the other files. `HullBake.cs` places them. The mast and windlass are written in the boat's own metres, x to starboard, y up from the deck and z forward from amidships, so they belong at her origin and their numbers compare directly with `Loft*.cs`. The life ring's origin is its middle, because it is thrown. All boats share it: `ShipView.NameRing` swaps its colour texture for `Assets/Minnow/Resources/LifeRing/BlueHeron.png` or `Northbound.png`. After a change to the ring, build it once for each boat with the environment variable `RING` set to `BlueHeron` and `Northbound`, copy each `MinnowRing-Colour.png` there, and build it last without `RING`. Three places are fixed by the game: the deck lamps' glass (`Floodlight.cs`), the end of the spar, and the top of the windlass at 1.365 m, which keeps it out of the helmsman's view. The rest of her is drawn by `Loft*.cs`. After changing one of the three, run `far_minnow.py` to make its simple copy, `<Name>-Far.fbx`, for distance and shadows.

The Northbound's gauges are `BridgeGauges`, on three plates set in the dash, and `EngineBoard`, the main engine's own instruments on the bulkhead that faces its after end. `gauge` builds one, `dials.py` says what each shows, and `screens.py` draws the faces. `NorthboundHull.Footing` keeps the crew out of the board. `BilgeLines` is the hose and pipe of the Astra model `BilgePump`, and stands at the same place and turn.

Her bridge has five other models of its own. `BridgeLining` is the panelling, ceiling and window posts, `BridgeFloor` the matting, `BridgeConsole` the desks along the windows, `BridgeOutfit` the monitors, radios, handsets and papers, and `BridgeGlow` everything that is lit. The first two have their origin on the bridge floor above the transom, the other three on the floor under the dash, turned like the controls. `SCREENS` and `LIGHTS` in `models.py` hold the places the parts share. `screens.py` draws the pictures in `Tools/Quay/screens`, and `picture` in `kit.py` lays one flat on a model. The live chart covers the pictures of the two chart screens under way: `NorthboundFit.OverheadChart` must match `SCREENS["overhead chart"]`. `NorthboundHull.Footing` keeps the crew out of the desk on the starboard side.

`RaveButton` is the button marked DO NOT PRESS beside the red mug. `NorthboundView.cs` places it at `NorthboundHull.RaveBox`, and pushes its part `Cap` down along the slope. `rave` in `screens.py` draws the sign. See [Docs/Rave.md](../../Docs/Rave.md).

`LooseGear` holds the small things that slide and fall in a storm: four mugs, their coffee, a plate, a fork, a knife, a flask and a pencil, each a separate part, and the logbook as the model itself. `loose` makes one part. Its size must match its `Kind` in `LooseProps.cs`, which also says where each copy stands. Do not add mugs or plates to the other models: they could not move. See [Docs/Loose-Props.md](../../Docs/Loose-Props.md).

What the harbor workers use: `QuayFairlead` (the roller Mac hauls over) and `QuayBoxFull` (Sol's iced herring) stand in `InletArt.Crew.cs`. Bell Bank's yard gear (`FishTub…`, `DunnageBed`, `PalletPile`, `HoseCoil`, `YardLight`, `WallLight`, `BellCrane`, `BellSteps`, `BellSpout`) stands where `BellBuilder.Yard` puts it. `BellPort` still draws the glowing glass of the lamps, so keep the housings where they are. `FishTubSling` hangs on the crane and `BellYard` moves it; `BellCrane`'s wire must end above it. `tub`, `fish` and `icebed` make more of the same.

The Blue Heron's scallop gear is `ScallopDredge`, `Scallop`, `DeckRock` and `FreeingPort`. `ScallopView.cs` places all of them. The first two have parts that the game moves: `Load`, the catch between the rings, which sinks, and `Top` and `Meat`, the upper shell and what is under it. `loose` with `home=True` bakes such a part apart from the rest and puts it back at the model's origin. `ribs` and `valve` make a shell, `rockface` and `stone` a rock, `shackle` a small bent bar. See [Docs/Scallops.md](../../Docs/Scallops.md).

`rope.py` makes `LaidRope`, the repeating rope surface that `RopeTube.cs` wraps round ropes that move: Mac's line, the boat's mooring lines and her anchor rope.

Letters, bands, stripes and dial marks are always flat paint in the texture, never shapes. Use `words` for letters, `striped` for level bands, and `hazard` and `dialface` as patterns for anything else.

Shapes use Unity's axes: x east toward the water, y up, z north. The comment under each function says where its origin is.
