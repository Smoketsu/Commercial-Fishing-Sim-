# Tune the engine

On the way out, one or two of the crew keep two needles in the green by turning two valves. A tuned engine runs up to 6 percent faster. Status: the rules are checked without Unity on all three boats. Not yet played in Unity or over a network.

## How to play

1. Go to the engine: the stern hatch of Tin Minnow, opened with **E**, or the engine room of the bigger boats. Press **B  Tune the engine**.
2. Move the mouse **left and right** for the left valve, and **up and down** for the right one. The needles jump every few seconds.
3. With both needles in the green the bar fills. A perfect tune takes 18 seconds.
4. Leave a needle in the red for more than half a second and the engine backfires, with a bang and black smoke. That costs a quarter of a perfect tune.
5. **B** leaves. Walking away does too.

- When a second player joins, each has one valve and turns it by moving the mouse left and right.
- The speed lasts after you leave. A perfect tune takes three minutes to wear off.
- A fouled intake or a leak comes first. A choked engine gets nothing from its tune.
- Tuning does not heat or cool the engine, and earns nothing.

## How it works

The engine pushes each needle in a pattern that everybody works out from the same clock, so a guest's needles follow the mouse without waiting. Guests send where their valves are with their normal input, and the host works out the needles again and decides. It sends the result at each change of hands, ten times a second while somebody is tuning, and otherwise once a second.

| File | What it does |
| --- | --- |
| [Tuning.cs](../Assets/Minnow/Core/Tuning.cs) | Rules: needles, places, tune and backfires |
| [TuneDial.cs](../Assets/Minnow/Core/TuneDial.cs) | Shapes of the gauge and the valve |
| [SeaTrial.Tuning.cs](../Assets/Minnow/Runtime/SeaTrial.Tuning.cs) | Mouse, gauges, messages, sounds and smoke |
| [Vessel.cs](../Assets/Minnow/Runtime/Vessel.cs) | Multiplies the engine's push by `Watch.Boost` |

### Rules, in `Tuning`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Panel` | 80 | `Command.Panel` while someone turns the valves |
| `Full`, `Open` | 200, 100 | Whole numbers for a perfect tune and a valve turned all the way |
| `Green`, `Red` | 0.24, 0.85 | How far from the middle the green ends and the red begins. The gauge ends at 1 |
| `Rise`, `Slip`, `Rest` | 18, 40, 180 | Seconds to a perfect tune, to lose it with a needle out of the green, and to lose it with nobody there |
| `Gain` | 0.12 | Extra push of a perfect tune, as a share of the usual |
| `Patience`, `Calm` | 30, 100 | Ticks of 1/50 second in the red before a backfire, and before the next can come |
| `Loss` | 0.25 | Share of a perfect tune that a backfire costs |

### State, in `Tuning`

| Variable | Meaning |
| --- | --- |
| `Tune` | How well she runs, 0 to `Full` |
| `First`, `Second` | Crew places at the engine, 1 to 6, or 0 |
| `Left`, `Right` | How far each valve is turned |
| `Bangs` | Backfires so far. It wraps round |

In `Watch`, `Valves` is that state, `tune` is the same without rounding, `hot` counts ticks in the red and `calm` counts down after a backfire. The valves travel in `Command.HandYaw` and `Command.HandPitch`, which only the sorting table uses otherwise.

### This screen, in `SeaTrial`

| Variable | Value | Meaning |
| --- | --- | --- |
| `ValveTurn` | 0.033 | How far a valve goes for one degree that the view would have turned |
| `PuffTime`, `Puffs` | 1.6, 7 | Seconds that smoke stays, and soft balls of it, drawn by `Resources/Vices/BackfireSmoke.shader` |
| `tuneSeen`, `tuneShared` | | Last state received, and last one sent |
| `tuning`, `valves` | | Whether this player has the valves, and where they have them |
| `tuneClock`, `bangAt` | | The clock between two updates, and the time of the last backfire |
| `tuneGauge`, `tuneWheel`, `puffs`, `soot` | | Pictures of the gauge and valve, the smoke and its paint |
| `Protocol` | 346, commercial 347, test company 350, practices 348 to 355 | Everybody needs the same build |

`TuneDial.Size` (170), `Wheel` (96) and `Turn` (80) are the sizes of a gauge and a valve, and the degrees from straight up to the end of a gauge.

## Checks

- `dotnet Tools/Checks/bin/Release/net8.0/Checks.dll only Tune`: `TuneEngine` plays it alone, with two and with rough hands on all three boats. `TuneNeedles` proves that the needles stay in reach, never look after themselves, and forgive a slow connection.
- `TuneSmoke` in Play Mode compares the speed before and after, and looks for the smoke.
