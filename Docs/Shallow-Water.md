# Shallow water

Natural shores now shelve. Get too close and the keel touches the bottom, so the crew has a reason to watch the depth.

## In play

- **Depth sounder.** It appears at the top of the screen when there is less than 3 m of water under the keel now, or within the next 10 seconds on this course. Below 1 m it turns red and an alarm sounds once. Everybody aboard sees it.
- **Running aground.** Tin Minnow touches about 4 m from a natural shore and the Blue Heron about 5.5 m. The bottom takes part of her weight and holds her back. Go astern to get off.
- **Damage.** Striking the bottom at about 6 knots or more opens the seam on the side that struck. Pump and patch it as after a squall. A slower touch does no damage. Practice without danger never does.
- **Calmer sea.** Waves shrink to half height close to a beach and inside the harbor, and return to full height in open water.
- The harbor within 60 m of the buyer's berth is dredged, so docking is unchanged. Prices, quota, tows and saves are unchanged.
- **Chart.** Depths on the chart follow the same shores. Fishing grounds and fish keep their places, because only the last 15 m before land changed.

To try it, host a test company, point the bow at a natural shore, press **F1** and choose **Run aground ahead**.

## How it stays the same on every screen

The depth is worked out from the chart on each computer. The host alone pushes the hull, and guests see her through the normal boat position. Wave height travels in the snapshot's existing `Gain`. No network message or protocol number changed.

## Where the code is, and what each value means

Paths are under `Assets/Minnow`.

| File | Purpose |
| --- | --- |
| `Core/Shoals.cs` | The shore slope, the push of the bottom, the sounder's numbers and the shelter from waves. Also `Watch.Aground`, `Watch.Stuck` and the damage rule |
| `Core/Grounds.cs`, `Core/BellWater.cs` | `Depth` applies the slope at Gull Inlet and Bell Bank |
| `Core/InletMainland.cs` | `Gap`: true distance to the mainland coast |
| `Runtime/Vessel.cs` | Applies the push to the hull, on the host |
| `Runtime/SeaTrial.Shallows.cs` | The sounder on screen, its sounds and the test tool |
| `Runtime/SeaTrial.Danger.cs` | `SetFront` sends the wave height |
| `Tests/ShoalScenarios.cs`, `PlayTests/ShoalSmoke.cs` | Tests outside and inside Unity |

| Value | Setting | Meaning |
| --- | --- | --- |
| `Rise` | 0.0393 | Depth is this times the squared metres from shore. It meets the old depth about 15 m out |
| `Dredged` | 60 m | Radius round the berth that stays deep. The shore slope returns over the next 15 m |
| `Wake` | 10 s | How far ahead the sounder looks along the course |
| `Shallow`, `Shoaling` | 3 m, 1 m | Water under the keel at which the sounder appears, and turns red |
| `Hard` | 3 m/s | Speed at which a strike opens a seam |
| `Stiff`, `Damp` | 150, 12 | How firmly the bottom pushes back per metre sunk in, and how it soaks up the blow |
| `Friction` | 0.25 | Share of the weight on the bottom that resists sliding |
| `Sunk`, `Most` | 0.8 m, 60 m/s² | Limits that keep a single step gentle |
| `Draft` | 0.68 m, 1.2 m | Hull below flat water: Tin Minnow, Blue Heron |
| `Aground`, `Stuck` | | Host only: the keel is on the bottom, and for how many ticks she has lain there almost still |

## A new region

Its `Depth` must end with `Min(Shoals.Shelve(p,gap), ...)`, where `gap` is the distance to the nearest shore, and its `Beam` bound must allow for the same slope. `BellWater` is the example.

## Limits

- The bottom is felt at twelve points under the hull, so a rock smaller than about 2 m could pass between them.
- There are no shoals away from the shores yet.
