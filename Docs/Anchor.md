# Hard stop and anchor

Two controls for the captain, on all three boats. Status: the rules and forces pass their checks outside Unity. Not yet run in Unity.

## In play

- **Hard stop.** Hold **Space** at the wheel. The engine goes to neutral and the boat stops in whatever direction she moves. From full speed the Tin Minnow needs about 3 seconds and 7 m, the Blue Heron 3 seconds and 8 m, and the Northbound 5 seconds and 12 m. You can still steer.
- **Anchor.** Press **X** at the wheel to drop it, at any speed. The boat stops by herself while it sinks. Once it is down and she is nearly still, it holds. **X** raises it again, at once.
- **Free hands.** The anchor holds with nobody at the wheel, so the captain can leave it and help with the catch.
- **Any depth.** It reaches the bottom everywhere. It sinks 12 m a second, so it takes 5 seconds in the deepest water of Gull Inlet, 58 m.
- **Wind and waves.** She still rises, pitches and rolls with the sea, but does not drift away. No storm tears the anchor loose.
- **Throttle.** While the anchor is down the engine stays in neutral. Raise it first.
- **Everyone sees it.** All players get a notice, "Anchor going down" and then "Anchor holding", and see the rope at the bow.
- **Autopilot.** The hard stop and the anchor both end a drawn path. A new one can be drawn once the anchor is up.
- It comes up by itself when the boat ties up, digs into the bottom, is taken in tow, or starts a new trip.

## Where the code is, and what each value means

The host decides everything. The hard stop travels as the run button (`Buttons.Sprint`) of the captain's normal input, which means nothing else at the wheel and is kept when a packet is late, and the anchor as two new `ActionKey` values, so a guest at the wheel has the same controls.

| Name | Where | Meaning |
| --- | --- | --- |
| `AnchorState` | Core/BoatAnchor.cs | `Up`, `Dropping` (sinking, and the boat is being stopped) or `Holding` |
| `Watch.Anchored` | Core/BoatAnchor.cs | The anchor's state on the host |
| `Watch.AnchorAt` | Core/BoatAnchor.cs | Where the boat is held, in world metres. Set when it starts to hold |
| `Watch.HardStop` | Core/BoatAnchor.cs | True while the hull is being braked: Space is held or the anchor is dropping. Never under tow |
| `braking` | Core/BoatAnchor.cs | The captain holds Space this tick |
| `sinking` | Core/BoatAnchor.cs | Ticks of 1/50 second until the anchor reaches the bottom |
| `Fall` | 12 m/s | How fast it sinks |
| `Still` | 0.5 m/s | Speed below which it bites, about 1 knot |
| `Watch.HelmPrompt` | Core/BoatAnchor.cs | The prompt at the wheel. `anchor`: its state. `throttle`: the lever. `speed`: over the ground, m/s. Empty while the engine drives ahead |
| `Hydro.Brake` | Core/Hydro.cs | Braking in m/s² for a `velocity`: at most 2.6 Tin Minnow, 1.5 Blue Heron, 0.9 Northbound, and less in the last moment so she settles gently |
| `ActionKey.DropAnchor`, `RaiseAnchor` | Core/Watch.cs | The captain's two orders. Two, so a repeated press cannot undo itself |
| `Snapshot.Anchored` | Runtime/CrewPeer.cs | The state sent to every player. It fills a spare byte, so the message keeps its size |
| `Vessel.HoldLines` | Runtime/Vessel.cs | The hold itself, the same spring that holds the boat at the pier |
| `cable`, `paid` | Runtime/ShipView.cs | The rope at the bow, and the share of it that is out, 0 to 1 |
| `Protocol`, `TestProtocol` | Runtime/SeaTrial.cs | 218 ordinary, 219 commercial, 222 test company. All players need the same build |

In this joined version the practice modes have new numbers too, 220 to 226, because friends already have an older build that would otherwise be let in.

## Checks

`dotnet run -c Release --project Tools/Checks -- only HardStop` stops, anchors and frees each boat with a guest at the wheel. `only AnchorRules` covers who may use it and when it comes up by itself.
