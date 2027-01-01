# Tune the engine

On the way out, one or two of the crew play the engine like a guitar game: hit the right button at the right time. A tuned engine runs up to 6 percent faster. Status: the rules are checked without Unity on all three boats. This version has not been played in Unity or over a network yet.

## How to play

1. Go to the engine: the stern hatch of Tin Minnow, opened with **E**, or the engine room of the bigger boats. Press **B  Tune for more speed**.
2. Small valve wheels come down four lanes. Press **A**, **S**, **D** or **F** when a wheel reaches the ring of its lane.
3. Every note you hit revs the engine for a moment and makes her run better. 32 good notes in all give a perfect tune, about 15 seconds alone.
4. A missed wheel or a wrong button clunks and costs a little. Four in a row make the engine backfire, with a bang and a cloud of smoke, and cost a fifth of a perfect tune.
5. A perfect tune ends the game for everybody at the engine. She revs up, the message **Engine tuned, full speed** appears, and she stays perfect for three minutes. Until then the prompt says **Engine tuned** and there is nothing to do.
6. After that the tune wears off, and **B  Tune for more speed** is back. The longer you wait, the more notes it takes.
7. **B** leaves early. So do **E**, **G**, **W** and Space, and eight misses in a row. When the game ends by itself, A, S and D do not walk, and F picks up no tote, until you have not tapped them for a second.

- A second player can join. Both play the same notes, and all their hits count.
- A soft thump and a line on the road mark each beat. Everybody near the engine hears the revs.
- The speed lasts after you leave. A perfect tune holds for three minutes and then takes three more to wear off. One that is not perfect starts to wear off at once.
- A fouled intake or a leak comes first. A choked engine gets nothing from its tune.
- Tuning does not heat or cool the engine, and earns nothing.

## How it works

The notes follow the host's clock, smoothed on each screen. A player's own screen judges the timing, so a slow connection never causes a miss. Guests send two running totals, notes hit and notes missed, with their normal input, and the host adds what is new. It sends the result at each change of hands, when a perfect tune starts or stops holding, five times a second while somebody is tuning, and otherwise once a second.

| File | What it does |
| --- | --- |
| [Tuning.cs](../Assets/Minnow/Core/Tuning.cs) | Rules: what notes are worth, places at the engine and backfires |
| [EngineBeat.cs](../Assets/Minnow/Core/EngineBeat.cs) | The notes, and `TuneHands`, which judges the timing |
| [TuneDial.cs](../Assets/Minnow/Core/TuneDial.cs) | Shapes of the road, the wheels, the rings and the gauge |
| [SeaTrial.Tuning.cs](../Assets/Minnow/Runtime/SeaTrial.Tuning.cs) | Buttons, road, messages, revs and smoke |
| [Vessel.cs](../Assets/Minnow/Runtime/Vessel.cs) | Multiplies the engine's push by `Watch.Boost` |

### Rules, in `Tuning`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Panel` | 80 | `Command.Panel` while someone plays |
| `Full` | 200 | Whole number for a perfect tune |
| `Good`, `Bad` | 1/32, 1/50 | Share of a perfect tune won by a note that was hit, and lost by a bad one |
| `Hold` | 180 | Seconds that a perfect tune stays perfect. Nobody can play until then |
| `Rest` | 180 | Seconds that a perfect tune takes to go after that, with nobody there |
| `Gain` | 0.12 | Extra push of a perfect tune, as a share of the usual |
| `Patience`, `Loss` | 4, 0.2 | Bad notes in a row before a backfire, and the share of a perfect tune that it costs |
| `GoodWrap`, `BadWrap` | 300, 80 | Where the two totals start over on their way to the host |

### The notes, in `EngineBeat`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Step` | 7 | Ticks of 1/50 second for one step. Eight steps make a bar. Raise it to slow the game down |
| `Beat` | 4 | Steps from one beat to the next |
| `Lanes` | 4 | Buttons, from left to right |
| `Notes` | text | One character for each step: the lane of the note there, or a dot for none |

### One player, in `TuneHands`

| Variable | Meaning |
| --- | --- |
| `Slack` | 6.5 ticks, 0.13 seconds: how early or late still counts |
| `Good`, `Bad` | Notes hit, and notes missed or wrong, ever |
| `Row` | Bad ones since the last good one |
| `Next` | First step that has not been judged |

### State, in `Tuning`

| Variable | Meaning |
| --- | --- |
| `Tune` | How well she runs, 0 to `Full`. Rounded down, so it is `Full` only while a perfect tune holds |
| `Done` | True while `Tune` is `Full`: the game is over for now. Worked out, not sent |
| `First`, `Second` | Crew places at the engine, 1 to 6, or 0 |
| `Bangs` | Backfires so far. It wraps round |

In `Watch`, `Valves` is that state, `tune` is the same without rounding, and `holding` is the seconds until a perfect tune starts to wear off. For each crew place, `goods` and `bads` are the last totals seen, and `rows` counts bad notes in a row. The totals travel in `Command.HandYaw` and `Command.HandPitch`, which only the sorting table uses otherwise.

### This screen, in `SeaTrial`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Ahead` | 80 | Ticks before its time that a note appears at the far end of the road |
| `GiveUp` | 8 | Bad notes in a row after which the player lets go |
| `Settle` | 1 | Seconds without a tap, after the game ends by itself, until A, S and D walk again and F takes a tote |
| `Finish` | 1.2 | Seconds that she revs when the tune is perfect and the game ends |
| `settled` | | Time when they walk again |
| `EngineFace` | | Point the player looks at, metres on the boat. On the Northbound it is inside the front of the engine |
| `bangFrom`, `bangWay` | | Where the smoke starts and the way it spreads. On the bigger boats a player gets it in the face, 0.8 m ahead and across the view. Everybody else sees it at the engine |
| `bangPale` | 0.55 or 0 | Brightness of the smoke on the screen, whatever the daylight. Pale for the players on the bigger boats and for everybody on the Northbound, whose engine rooms are dark. 0 is black soot in daylight, which stays as dark at night (the shader's limit of 0.6). The shader calls it `_Pale` |
| `wide`, `share` | | Metres the smoke spreads to either side, and how much of the daylight the black soot gets: less on the Blue Heron |
| `PuffTime`, `Puffs` | 1.6, 7 | Seconds that smoke stays, and soft balls of it, drawn by `Resources/Vices/BackfireSmoke.shader` |
| `tuneSeen`, `tuneShared` | | Last state received, and last one sent |
| `tuning`, `hands` | | Whether this player is at it, and what they have hit and missed |
| `tuneClock`, `heard` | | Place in the notes in ticks, and the last beat that was heard here |
| `revs`, `revving`, `revUntil` | | The engine revving, how far she is revved up, and until when she climbs. The sound is `Rev`, a recorded fishing boat, see [the credits](Recorded-Sound-Credits.md) |
| `tappedAt`, `struckAt`, `slipAt`, `bangAt` | | Times of the last press and hit in each lane, of the last bad note and of the last backfire |
| `tuneGauge`, `tuneRoad`, `tuneRing`, `tuneWheels` | | Pictures of the gauge, the road, a ring and each lane's note |
| `puffs`, `soot` | | The smoke and its paint |
| `Protocol` | 618, commercial 619, test company 622, practices 620 to 629 | Everybody needs the same build |

In `TuneDial`, `Size` (170) and `Wheel` (96) are the widths of the gauge and a note, `Turn` (80) the degrees from straight up to either end of the gauge, `RoadWide` (400) and `RoadTall` (420) the size of the road, `Line` (360) how far down it the rings are, `Lane` (86) the width of a lane there, `Flat` (0.62) how flat a wheel lies, and `Away` (1.6) how fast things shrink with distance.

## Checks

- `dotnet Tools/Checks/bin/Release/net8.0/Checks.dll only Tune`: `TuneEngine` plays it alone, with two and with every note missed on all three boats, and checks that a perfect tune ends the game, holds and then wears off. `TuneNotes` proves that the notes can be hit, that a little early or late is fine, and that pressing all the buttons at once gets nowhere.
- `TuneSmoke` in Play Mode compares the speed before and after, and looks for the smoke.
