# White Shelf icing practice (2.2)

Spray freezes onto one side of a crab boat until she leans and is slow to come upright. The crew finds where the weight is, breaks the ice off and pushes it over the side. This is a separate practice scene. It does not touch the company game, its prices, saves or network messages.

**Status:** the rules are written and tested outside Unity. The Unity scene is written but **has not been opened or run in Unity yet**.

## What a player should learn

1. **Which side matters.** Clearing the lighter side makes the lean worse.
2. **Breaking ice is not removing it.** Broken ice still weighs the boat down until someone pushes it over the edge.
3. **High ice is different.** Ice high on the middle of the pot stack does not lean the boat, but it makes her slower to come back up.

## Results outside Unity

`dotnet run -c Release --project Tools/Icing` runs every check in a few seconds. Add `-- Docs/Icing` to rewrite the recordings in [Docs/Icing](Icing).

Same storm, starting ice and waves, two scripted people, four minutes:

| What they did | Ice left aboard | Ice removed | Average lean at the end | Level again after |
| --- | ---: | ---: | ---: | --- |
| Nothing | 1,620 kg | 0 | 6.0° starboard | never |
| Cleared the lighter port side | 1,422 kg | 215 kg | 7.2° starboard | never |
| Broke starboard and high ice but pushed none off | 1,620 kg | 0 | 7.2° starboard | never |
| Cleared the loaded starboard side | 522 kg | 1,115 kg | 0.4° starboard | 90 s |
| Cleared high ice first | 437 kg | 1,200 kg | 1.1° starboard | 174 s |

"Average lean" covers the last 86 seconds, which is ten waves. "Level" means the ice's side moment first dropped below 900 kg·m. The third row leans more than doing nothing because ice knocked off the stack slides toward the low side.

- **Shared drill:** all six WS-01 weight checks match exactly, and the recording uses the shared column names in order.
- **Boat:** the WS-01 starting ice leans her 3.9°. Mirrored ice leans her the same amount the other way. With 2,600 kg of ice the roll takes 10.1 s with it on deck and 11.4 s with it on the stack, against 9.7 s clean. Halving the physics step changes roll by at most 0.08° over a minute of storm.
- **Crane brake:** 0.30 s to hold when clean, 1.30 s with 100 kg of ice, never more than 1.80 s. The emergency stop takes 0.12 s with any amount.
- **Whole drill:** crews of 2, 3, 4, 5 and 6 each landed the hanging pot, cleared ice and levelled the boat.
- **Bookkeeping:** every gram balanced on every tick of a 20-minute random stress run. The largest picture sent to a guest was 980 bytes.
- **Modelled lag:** the two-person crew still levelled the boat with 60 ms added each way and 2% of messages lost. This was simulated inside the test, not a real network.

## Play it in Unity

1. Import `Assets/Minnow`, generate the Sea Trial, then choose **Minnow → Icing 2.2 → Generate White Shelf practice**.
2. Open `Assets/MinnowGenerated/Icing/Icing.unity`, press Play and choose **Host drill**. Guests choose **Join by IPv4**. UDP 7822, protocol 2222, up to six people.
3. **Minnow → Icing 2.2 → Build Windows player** makes `Build/Icing/Icing.exe`.

| Input | What it does |
| --- | --- |
| WASD, mouse | Walk and look |
| E / G | Use a station or pick up a tool / drop the tool |
| Hold left mouse | Mallet: keep swinging. Pusher: lower the blade, then walk. Crane brake: swing the pot in, let go to brake |
| 1–5 | Call out: hold the crane, load secured, clear starboard, heat to brake, deck clear. At the power panel hold Left Shift |
| At the crane brake | F secure the pot, X emergency stop, R reset, hold K to cut the pot away |
| At the power panel | 1–7 winch, sorter, cutter, icer, tank, heat, bilge. H sends heat to the cabin or the brake |
| At the helm | A/D course, W/S throttle |
| F3 / F4 / F9 | Outside view / level horizon / test numbers |
| Host: F8, F5, F6, F7 | Restart, next starting ice, next weather, pot hanging or already secured |

The host saves a recording to the `Icing` folder in the game's data folder at every restart and on leaving.

## Unity test sheet

| Check | How | Pass |
| --- | --- | --- |
| Compiles and generates | Generate twice | No errors, one `IcingDeck`, no `SeaTrial` |
| Automatic scene test | Play Mode test `IcingSmoke.HostStrikeAndRestart` | Pass |
| Two scripted players | `python Tools/Icing/crew.py Build/Icing/Icing.exe C:/IcingRuns/drill --people 2` | `PASS`, pot secured |
| Matched comparison | Same command with `--plan no-action`, `wrong-side`, `loaded-side`, `high-first`, a new folder each | Same order as the table above |
| Restart for a guest | A guest breaks ice for a minute, the host presses F8, the guest swings again | The mallet works within a second |
| More players | `--people 4` and `--people 6` | `PASS` |
| Looks right | F3 and first person | Ice is easy to see, stays on its surface, the sea stays out of the hull, text does not overlap |
| Nothing floats | Look at the tool rack, rails, pot stack and wheelhouse wall. Drop a mallet and a pusher | Racked tools touch the rack, dropped tools lie flat, ice sits on the rails, stack and wall or on top of them |
| Real players | Two people, voice off | They can name the heavy side and say why breaking ice alone did not level her |

Run in Unity 6000.0.58f1:

- At 5aff8c4 `IcingSmoke` passed, the Windows build succeeded, and still pictures showed the tools on the rack and the ice on the rails, stack and wall.
- At 296afc2 the scripted two-player run passed: pot secured, 1,125 kg of ice removed, final lean 0.77° to one side.
- A dropped pusher was drawn with its handle 10 cm above the deck. That is fixed since, but the fix has not been looked at in Unity.

Not run anywhere yet: real players, four or six players or the matched comparison in the build, controls, sound, real network lag, two PCs, frame rate, memory, and the 20 stop, rescue and reboard cycles in the design.

## How it works

| File in `Assets/Minnow/Core/Icing` | Job |
| --- | --- |
| `IceDeck.cs` | Deck shape and what blocks walking or sliding |
| `IceWeather.cs` | How much spray arrives and how fast it freezes |
| `IceField.cs` | Every gram of ice: frozen on, falling, loose, overboard, melted, drained |
| `IceHull.cs` | How the boat floats and rolls, and the drill's waves |
| `IceGear.cs` | Stand-in crane, brake and ten-unit power board |
| `IceTrial.cs` | The host's rules: players, tools, stations, orders |
| `IceFrame.cs` | The complete picture sent to guests |
| `IceTrace.cs` | The shared WS-01 recording |
| `IceBot.cs` | Scripted crew for tests and recorded runs |

Every variable has its meaning and unit beside it in the code. These are the ones to change when tuning:

| Variable | Now | Meaning |
| --- | ---: | --- |
| `IceWeather.Rate` | 6 | How many times faster than the base formula ice grows |
| `IceWeather.Growth` | 0.04 | cm of ice per hour for each unit of the wind and cold formula, which is Overland (1990) as [NOAA](https://ocean.weather.gov/freezingSpray/) publishes it |
| `IceWeather.Flux` | 0.02 | Most spray water reaching a fully exposed surface, kg per m² per second |
| `IceField.Bite` | 5,000 | Grams broken by one good strike |
| `IceField.HeatGrams` | 600 | Grams the heater melts each second |
| `IceField.Stick`, `Drag` | 0.14, 0.10 | Friction of loose ice at rest and sliding |
| `IceTrial.Swing` | 28 | Fewest ticks between strikes, at 50 ticks a second |
| `IceTrial.Reach` | 1.9 | Metres from a player to ice they can hit |
| `IceTrial.Pace`, `Pushing` | 2.3, 1.3 | Walking speed, and speed with the blade down, m/s |
| `IceHauler.BaseLag`, `LagPerKg`, `MostLag` | 0.3, 0.01, 1.8 | Brake delay in seconds: clean, added per kg of ice, and the limit |
| `IceHauler.StopLag` | 0.12 | Emergency stop delay in seconds, never changed by ice |
| `IceHull.DryKg`, `DryU` | 75,000, −0.5 | Weight of the clean boat in kg and height of its balance point in metres |
| `IceHull.RollDamp` | 0.10 | How quickly rolling dies away |

### Choices to review

- **The practice boat is lighter and tippier than a real 32 m crabber.** On a realistic hull 1,300 kg would lean her too little to see. The ice weights stay as the shared drill sets them.
- **Ice grows faster than in real life** so a run takes minutes.
- **A low sill holds sliding ice aboard.** Only a pusher moves it over the edge.
- **People squeeze past each other at half speed** instead of blocking, so nobody can be trapped on the narrow deck.
- **The sea is the drill's own,** not the main game's water, so the picture and the physics always match.
- **Going over 46° ends the run.** This is a practice limit, not a capsize rule for the game.

### Left out

Falling overboard and rescue, being hit by the pot, the Blue Heron lesson in Ice Strait, talents beyond the Heat Trace calculation, a real tank or power board, and flooding. The live crab tank trial owns the tank columns, which stay blank here.

### Joining the main game later

The same rules now run on Tin Minnow and the Blue Heron in [Ice Strait](Ice-Strait.md). An `IcePlan` holds where ice forms on a boat and the deck its pieces slide over: `Patches`, `Brake`, `Pot`, `Bite`, `Stern`, `Bow`, `Sill`, `Half` and `Eject`. This drill uses `IcePlan.WhiteShelf`.

`IceField.Visit` hands out each ice load once: a stable name, kilograms and position. The real boat should add those to its weight and balance point, and should not add any separate leaning force. The pot's ice acts at the crane head while the pot hangs and at the table once landed. `IceHauler.Need` gives the brake delay. `IceBoard` should be replaced by the real power board's grant.
