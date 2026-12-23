# Lights on the boats and docks

Shade in the game is nearly black at dusk and in storms. These lamps light the places where the crew works. [Floodlight.cs](../Assets/Minnow/Runtime/Floodlight.cs) makes them all. They are only drawn: no rule and no network packet knows them.

- **Boats.** Two deck floods on each of the three boats, with a housing and a glowing glass. The deck light switch works them, and they are on when a trip starts.
- **Docks.** One light under each lantern on the quays of Needle Sound and Bell Bank, and under the three yard lamps in Ice Strait. They are always on. `InletBuilder.Lamps` hangs one in each of Gull Inlet's five quay lamps, which shine in the evening and in storms.
- **Bell Bank's practice** keeps its own night light, so it has none of these.

| Name | Where | What it holds |
|---|---|---|
| `DeckLux`, `DockLux` | Floodlight.cs | Light where a lamp points, lux: 6000 on deck, 4000 on a quay. The clear noon sun gives 72,000 |
| `Hang(parent, from, at, lux)` | Floodlight.cs | Makes one lamp. `parent`: what it hangs on. `from`: the lamp. `at`: the middle of what it lights. `lux`: light there |
| `Boat(hull, made)` | Floodlight.cs | The two floods of the boat that sails. `hull`: her drawn hull. `made`: gets the materials, for the caller to destroy |
| `ShipView.DeckLight(on)` | ShipView.cs | Switches the floods and the small glow `workLight` together |
| `floods`, `floodsOf`, `floodPaint` | ShipView.cs | The floods, the boat they were built for, and their materials. Built again when the boat changes |
| `NoFloods` | ShipView.cs | True in a scene with its own deck lights |
| `Watch.Lamp` | Watch.cs | The switch. True from the start |
| `NeedleArt.Lamps`, `BellPort.Lanterns` | Core | Where the quays' lanterns hang |

Limits: the lamps cast no shadows, so some light also reaches under decks and roofs. Each fades out 250 m from the camera. They draw no glowing cones in haze (`volumetricDimmer` 0).
