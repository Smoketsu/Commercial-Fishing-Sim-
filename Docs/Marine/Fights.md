# Fights and herring

Fixes for findings 2 and 3 in the [Unity reply for 1.8](../Integration-Reply-1.8-marine-species.md). The tables come from the portable checks. Unity played the merged fixes on 22 December 2026, see [Played in Unity](#played-in-unity). It played the steadier prompts the same day.

## Atlantic herring rolling belly-up

Nothing is wrong with the model. Herring lean over now and then to flash a silver side. The Atlantic one was told to lean up to 57°, the Pacific one 36°. At 57° a level camera looks at the white belly. Both now use 36°, the setting of the Pacific fish that looked upright in Unity.

![Atlantic herring at its furthest lean, before at 57° and after at 36°](Herring-Roll.png)

*The shipped mesh in the viewer's camera position, drawn outside Unity. Before on top, after below.*

| Variable | File | Meaning |
|---|---|---|
| `HerringRoll` | `Marine/Core/Regional.cs` | Furthest lean in degrees, 36. Used by the regional swim path and the older five-species school, which had 66. |

## Pollock won without pumping

**Cause.** The fight code is shared. With the reel held, a tight line came in at up to 2.2 m a second whatever the rod was doing, and reeling lowered the load. Pumping only saved time. The main game has the same behavior.

**Reproduced.** The practice station played by the Unity report's method (reel or ease by prompt, mouse still) reached the rail in 13.9 s for Atlantic mackerel and 10.3 s for Atlantic pollock. The Unity logs show 13.8 s and 10.3 s.

**Decision, 21 December 2026.** Nate chose to ask for skill only on tougher fish. Mackerel is the beginner's fish and keeps its easy fight, where pumping and aiming simply lands it sooner. The review studies favored an easy first hour, and the economy study showed that slower catches make the first quota much harder.

**Fix.** Pollock in species practice now turns on a `demanding` rule. The main game never does. It only has mackerel on rods, and its results are identical to before. Cod, halibut and herring are not caught by rod.

| Variable | File | Meaning |
|---|---|---|
| `demanding` | `Core/FishFight.cs` | Turns the rule on for one fight. Off unless the caller asks. `Marine/Core/Handling.cs` asks for every fish but mackerel. |
| `CrankShare` | `Core/FishFight.cs` | 0.2. Share of reel speed left on a tight line with the rod aimed at the fish. It falls to nothing as the aim goes off. Slack still comes in at full speed. |
| `MisaimLoad` | `Core/FishFight.cs` | 0.9. Line load added per second when reeling with the rod pointed fully the wrong way. |
| `guide` | `Marine/Core/Practice.cs` | Remembers whether the pump stroke is going up or down, so the prompt can say so. |

The prompt "Follow the lead" is now "Reel and lift", "Reel and lower" or "Ease off". The message format has not changed.

## Prompts that flickered

The Unity runs showed the pollock prompt switching between "Recover slack", "Run" and "Reel and lower" many times a second. The slack prompt had one limit, 0.06 m, for both on and off, and a tight line hovers around it. The prompt now takes its slack and ease hints from `FightGuide`, the guide the main game already uses. It has separate limits for on and off:

| Hint | Comes on | Goes off |
|---|---|---|
| Recover slack | Slack over 0.25 m, or 1.45 m during a run | Slack at 0.06 m, or 0.35 m during a run |
| Run / Ease off | A run starts, or load over 72% | The run is over and load is at 46% or less |

Most prompt changes in any one second, on the same station:

| Fish | Buttons only, before | Buttons only, after | Pump and aim, before | Pump and aim, after |
|---|---|---|---|---|
| Atlantic mackerel | 20 | 3 | 13 | 4 |
| Pacific mackerel | 18 | 4 | 14 | 4 |
| Atlantic pollock | 36 | 3 | 49 | 4 |
| Alaska pollock | 44 | 3 | 20 | 4 |

`Flips` in `Tools/Marine/FightReport.cs` counts these, and the checks fail above 5.

The scripted players follow the prompts, so their times moved a little. The fight itself did not change. Pollock on buttons alone is still not landed in 60 s.

### Same station, same fish as the Unity report

"Before" is before the pollock rule. "After" includes the steadier prompts.

| Fish | Buttons only, before | Buttons only, after | Pump and aim, before | Pump and aim, after |
|---|---|---|---|---|
| Atlantic mackerel | 13.9 s | 14.7 s | 5.2 s | 5.4 s |
| Pacific mackerel | 10.8 s | 14.0 s | 5.2 s | 5.5 s |
| Atlantic pollock | 10.3 s | Not landed in 60 s | 4.6 s | 10.6 s |
| Alaska pollock | 10.2 s | Not landed in 60 s | 4.9 s | 10.7 s |

### 220 fights per row

Fish landed within 60 s, then the median time of those landed. Two rails, five distances from 5 to 19 m, 22 run patterns. Mackerel uses the rule-off column in play, pollock the rule-on column.

| Fish | Player | Rule off | Rule on |
|---|---|---|---|
| Atlantic mackerel | Buttons only | 220/220, 8.7 s | 100/220, 25.4 s |
| Atlantic mackerel | Buttons and aim | 220/220, 6.3 s | 137/220, 25.7 s |
| Atlantic mackerel | Buttons and pump | 220/220, 6.0 s | 220/220, 19.4 s |
| Atlantic mackerel | Pump and aim | 220/220, 5.0 s | 220/220, 11.5 s |
| Pacific mackerel | Buttons only | 220/220, 6.5 s | 163/220, 20.9 s |
| Pacific mackerel | Buttons and aim | 220/220, 6.1 s | 187/220, 20.9 s |
| Pacific mackerel | Buttons and pump | 220/220, 5.7 s | 220/220, 15.5 s |
| Pacific mackerel | Pump and aim | 220/220, 4.9 s | 220/220, 10.5 s |
| Atlantic pollock | Buttons only | 220/220, 6.4 s | 129/220, 19.3 s |
| Atlantic pollock | Buttons and aim | 220/220, 6.1 s | 149/220, 15.5 s |
| Atlantic pollock | Buttons and pump | 220/220, 5.1 s | 220/220, 10.2 s |
| Atlantic pollock | Pump and aim | 220/220, 4.8 s | 220/220, 9.2 s |
| Alaska pollock | Buttons only | 220/220, 6.3 s | 132/220, 27.7 s |
| Alaska pollock | Buttons and aim | 220/220, 6.2 s | 132/220, 23.6 s |
| Alaska pollock | Buttons and pump | 220/220, 5.0 s | 220/220, 9.9 s |
| Alaska pollock | Pump and aim | 220/220, 4.7 s | 220/220, 9.5 s |

Someone who never pumps can still land a fish that is hooked close or swims in. Lines rarely break for them (at most 5 in 220). They mostly stop making progress until they pump. For pollock it is the pumping that counts. They dive more than they turn, so aiming adds little.

### If the main game used the same rule

| Player | Now | With the rule |
|---|---|---|
| Buttons only | 220/220, 9.4 s | 0/220 |
| Pump and aim | 220/220, 4.9 s | 220/220, 13.5 s |

These numbers are why the main game's mackerel stays as it is.

## Played in Unity

Unity 6000.0.58f1, main at `e8787f8`, before the steadier prompts. Solo host, scripted input. No Console errors or warnings, and all 8 marine Edit Mode tests passed.

| Run | Landed | Seconds from hook-up to the rail |
|---|---|---|
| Atlantic mackerel, buttons only | Yes | 13.9 |
| Atlantic mackerel, pump and aim | Yes | 5.3 |
| Atlantic pollock, buttons only (played twice) | No, stopped at 63.7 | - |
| Atlantic pollock, pump and aim | Yes | 10.2 |

Both herring kept their backs up, with a furthest lean of 36.0°. The Pacific one climbs steeply towards the camera late in the look, which shows its shaded underside for about a second. "Ease off" never came up, because the load peaked at 68% and it needs 72%. Two connected players were not tested.

### With the steadier prompts

Same setup at `43fdc2a`. No Console errors or warnings.

| Run | Seconds to the rail | Most prompt changes in a second, before | After |
|---|---|---|---|
| Atlantic mackerel, buttons only | 14.7 | 20 | 3 |
| Atlantic mackerel, pump and aim | 5.6 | 11 | 4 |
| Atlantic pollock, buttons only | Not landed, stopped at 63.7 | 37 | 3 |
| Atlantic pollock, pump and aim | 10.7 | 20 | 4 |

One flash is left. When a run starts, "Recover slack" can show for as little as 0.04 s between "Brace for a run" and "Run".

## Run it again

```sh
dotnet run -c Release --project Tools/Marine              # all checks, including these limits
dotnet run -c Release --project Tools/Marine -- --fights  # the tables above
```

`Tools/Marine/FightReport.cs` plays the fights. In Unity, `Unity/PlayDriver.cs.txt` takes the modes `swim`, `mackerel`, `pollock`, `mackerel-skilled` and `pollock-skilled`. It needs the new prompts, so it no longer drives builds from before this change.
