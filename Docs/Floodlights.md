# Lights on the boats and docks

Shade in the game is nearly black at dusk and in storms. These lamps light the places where the crew works. [Floodlight.cs](../Assets/Minnow/Runtime/Floodlight.cs) makes them all. They are only drawn: no rule and no network packet knows them.

- **Boats.** Two deck floods on each of the three boats, hung in lamps that her model already has: on Tin Minnow's mast, under the aft edge of the Blue Heron's roof, and at the front corners of the Northbound's bridge roof. The deck light switch works them, and they are on when a trip starts. On a squid night they burn low.
- **Docks.** One light under each lantern on the quays of Needle Sound and Bell Bank, and under the three yard lamps in Ice Strait. They are always on. `InletBuilder.Lamps` hangs one in each of Gull Inlet's five quay lamps, which shine in the evening and in storms.
- **Bell Bank's practice** keeps its own night light, so it has none of these.

| Name | Where | What it holds |
|---|---|---|
| `DimLux` | Floodlight.cs | The same on a squid night, 500 from each of the two floods. A squid lamp gives 4,000. Trial |
| `DeckLux`, `DockLux` | Floodlight.cs | Light where a lamp points, lux: 9000 on deck, 20000 on a quay, whose dark planks showed nothing at 4000. The clear noon sun gives 72,000 |
| `Hang(parent, from, at, lux, cone, inner)` | Floodlight.cs | Makes one lamp. `parent`: what it hangs on. `from`: the lamp. `at`: the middle of what it lights. `lux`: light there. `cone`: degrees across, 110 if not given. `inner`: share of the cone lit in full before the light fades toward the edge, percent, 0 if not given. HDRP reads this and not Unity's `innerSpotAngle` |
| `Quay(parent, lamp, floor, yard, off)` | Floodlight.cs | Hangs the light of one quay lantern. `lamp`: its underside. `floor`: height of the planks. On the open yard it shines up to 3 m out from the wall behind it, and in the lanes between the sheds 1.5 m, or 0.5 m if it hangs less than 3 m high. Straight down, a wall lantern lit a hard patch of over 40,000 lux on its own wall. `off`: level unit direction away from that wall, zero for a lantern on a post, which shines straight down in the lanes. `yard`: 0 on Bell Bank's quay, which has many lanterns. The quays with few give the light, lux, that reaches 2.5 times the lantern's height into the yard, 14 m at most, in a cone of 120 degrees: 20000 on Needle Sound's dark planks, and 10000 on Ice Strait's snow. By HDRP's formula half of Needle Sound's yard then gets over 9,000 lux, where it got 400, and half of Ice Strait's over 1,800, where it got 8 |
| `Boat(hull, made, lux)` | Floodlight.cs | The two floods of the boat that sails. `lux`: light of each on the deck. `hull`: her drawn hull. `made`: gets the glass's material, for the caller to destroy |
| `ShipView.DeckLight(on)` | ShipView.cs | Switches the floods and the small glow `workLight` together |
| `floods`, `floodsOf`, `floodsDim`, `floodPaint` | ShipView.cs | The floods, the boat they were built for, whether they were built to burn low, and their materials. Built again when either changes |
| `DimDeck` | ShipView.cs | True on a squid night. The floods then burn at `DimLux` |
| `NoFloods` | ShipView.cs | True in a scene with its own deck lights |
| `Watch.Lamp` | Watch.cs | The switch. True from the start |
| `NeedleArt.Lamps`, `BellPort.Lanterns` | Core | Where the quays' lanterns hang. `NeedleArt.Lamps` also has `Out`, the direction away from each one's wall |

The four [squid](Squid.md) lamps use `Hang` too, with their own light in `SquidView.Glow`.

Limits: only the boat's two deck lamps cast shadows, and only on High graphics, so other light also reaches under decks and roofs. Each fades out 250 m from the camera. On High they draw glowing cones in the haze, see [Light in the fog](Light-In-Fog.md).
