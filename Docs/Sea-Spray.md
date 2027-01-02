# Spray off the sea

The wind tears spray off the sea. On an ordinary day there is none beside the pier and close to land, and the farther out the boat is, the more there is. A storm adds to it everywhere, and blows up to 30 % of its full spray even close to land. In Ice Strait the spray is stronger still, and the snow is driven sideways in open water.

- **Only to see and hear.** It moves no boat, and ice builds up on the boat exactly as before. Each PC works the spray out from the boat's place and the sea, so nothing is sent.
- **Ordinary day.** Open water gets about a third of the spray of a full storm.
- **Bow.** The boat's own bow spray also grows, by up to 80 %.
- **Wind.** The sound of the wind follows the spray, so it is louder in open water.
- **Cabins.** No spray shows inside the wheelhouse or the hold.

Checked outside Unity: where the spray begins in every region, how the puffs fly, both compiles and the shader. Nobody has seen it in the game yet.

## Numbers to tune

| Name | File | Value | Meaning |
| --- | --- | --- | --- |
| `Near`, `Far` | Core/SeaSpray.cs | 35 m, 280 m | Distance from the nearest shore at which the spray begins, and at which the water counts as fully open |
| `Breeze` | Core/SeaSpray.cs | 0.38 | Strength in open water on an ordinary day, 0 to 1. Raise it for more spray in fair weather |
| `Frost` | Core/SeaSpray.cs | 0.7 | The same in Ice Strait |
| `Cover` | Core/SeaSpray.cs | 0.3 | Share of a storm's spray that is left close to land |
| `Most` | Core/SeaSpray.cs | 300 | Puffs in the air at once at full strength |
| `Drops` | Core/SeaSpray.cs | 5 | Drops that fly with each puff |
| `Life` | Core/SeaSpray.cs | 1.5 s | How long an average puff lasts |
| `Reach` | Core/SeaSpray.cs | 46 m | Distance from the camera in which puffs start |
| .34 in `Spindrift` | Runtime/HullContact.cs | 0.34 | Opacity of a puff |
| 2, 11 in `Spindrift` | Runtime/HullContact.cs | m | A puff is invisible nearer than 2 m from the camera and fully shown from 11 m. In between it would look like a gray blob |
| `Downpour` | Runtime/SeaTrial.Rain.cs | 840 | Raindrops or snowflakes at an amount of 1 |
| `Drops` | Runtime/SeaTrial.Rain.cs | 1400 | Most drops or flakes drawn at once. Only snow in open water passes `Downpour` |

## Other variables

| Name | File | Meaning |
| --- | --- | --- |
| `SeaSpray.Open` | Core/SeaSpray.cs | How open the water is at a place, 0 close to land to 1. In Ice Strait it counts from the wind's side, as the ice on the boat does, and grows from 40 to 110 m from the berth |
| `SeaSpray.Strength` | Core/SeaSpray.cs | Strength of the spray, 0 to 1, from `open`, `sea` (0 calm to 1 storm) and `freezing` (a trip in Ice Strait) |
| `SeaSpray.Step` | Core/SeaSpray.cs | Moves the puffs on by `dt` seconds and starts new ones around `eye`, the camera. `way`: where the wind blows to. `amount`: from `Strength`. `sea`: the drawn water |
| `Puffs`, `Count` | Core/SeaSpray.cs | The puffs, and how many of them are in the air |
| `due` | Core/SeaSpray.cs | Puffs that should have started by now |
| `dice` | Core/SeaSpray.cs | State of the random numbers |
| `Puff.At`, `Velocity` | Core/SeaSpray.cs | World metres, and metres a second |
| `Puff.Age`, `Span` | Core/SeaSpray.cs | Seconds it has flown, and seconds it lasts |
| `Puff.Girth`, `Size` | Core/SeaSpray.cs | Half its length fully grown and now, metres |
| `Puff.Seed` | Core/SeaSpray.cs | Number that gives it its own shape and drops |
| `Puff.Show` | Core/SeaSpray.cs | How much of it is seen, 0 to 1. It swells up and fades away |
| `windy` | Runtime/SeaTrial.SeaSpray.cs | Strength shown now. The wind's sound and the snow use it too |
| `windyWanted` | Runtime/SeaTrial.SeaSpray.cs | Strength it moves to, by at most 0.25 a second |
| `nextWindy` | Runtime/SeaTrial.SeaSpray.cs | Time at which the strength is worked out again, twice a second |
| `Gale`, `GaleWay` | Runtime/HullContact.cs | Strength and direction handed to the water around the boat. `Gale` stays 0 in the practices that draw their own sea |
| `spindrift` | Runtime/HullContact.cs | The puffs around the camera |
| `look` in `Card` | Runtime/HullContact.cs | What the shader paints: -1 a round drop, -3 and below a torn puff |
| `torn`, `gap`, `body` | Runtime/SailingFoam.shader | The ragged pattern of a puff, the metres between it and whatever is behind it, and its opacity. A small gap fades it, so it never cuts a straight line into the boat |
| `rainShown`, `rainWay` | Runtime/SeaTrial.Rain.cs | Amount and direction of the rain or snow last drawn. In rain the spray flies the same way |
| `blown` | Runtime/SeaTrial.Rain.cs | Seconds of ordinary wind that have carried the flakes. It runs up to four times as fast in open water |
| `streak` | Runtime/SeaTrial.Rain.cs | One flake or drop as it is drawn, metres. Up to three times as long in open water |
