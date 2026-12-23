# Version 7 pictures: lights and Needle Sound

Copied from the test run's output. The light pictures come from `LightImages`, run at 11:26 on December 23, 2026, converted from PNG at quality 88.
`frames.csv` is that run's own list (picture, mean ms a frame). It also has rows for pictures that are not in this folder.
The seven `needle-*` pictures come from the local test `WorldViews`, run at 13:43 to 13:50. The test wrote them as JPG, quality 88. They are copied unchanged.

## Cameras of the needle pictures
Chart metres east and north, then height above the sea. Field of view 60 degrees, 1920x1080, clear weather, second 420 of a 1260 s day.

| Picture | Camera | Looks at |
|---|---|---|
| needle-island-west-day | 860, 500, 4 | 1080, 560, 20 |
| needle-island-south-day | 1100, 350, 4 | 1120, 560, 20 |
| needle-island-east-day | 1400, 600, 4 | 1130, 570, 20 |
| needle-island-north-day | 1120, 790, 4 | 1130, 570, 20 |
| needle-island-wet-edge-day | 920, 500, 2.5 | 960, 500, 0.5 |
| needle-4th-day | 710, 520, 4 | 770, 540, 12 |
| needle-8th-day | 1600, 800, 4 | 1700, 830, 22 |

## The longest frame on arrival
Lines in the log (`out/v7fix/world.log`, lines 603, 1167 and 1275):

    VIEWS arrive GullInlet: call 0 ms, longest frame after it 182 ms
    VIEWS arrive IceStrait: call 0 ms, longest frame after it 3961 ms
    VIEWS arrive NeedleSound: call 0 ms, longest frame after it 6502 ms

How it was measured (`WorldViews.cs`): in Play Mode in the Unity Editor, not in a build, one run, vSync off, two cameras.
The test calls `Region.Use(place)`, then takes the longest of the next 120 frames with `Time.realtimeSinceStartup`:

    for(int i=0;i<120;i++){float a=Time.realtimeSinceStartup;yield return null;worst=Mathf.Max(worst,Time.realtimeSinceStartup-a);}

No profiler capture was found in the run's output or the project's top folders, and the log does not say which calls took the time.

What the code says (read, not measured):
- `NeedleView.Visit` and the `IceScenery` constructor wait for the coast, which another thread works out (`task.Result`, `drawing.Result`).
- The game starts that work early: `SeaTrial.Payday.cs:298` calls `Expect` for the region of the contract and of each offer.
  The Ice Strait practice in the main menu does so too.
- The test jumps to the region without calling `Expect`. Unless the session's own offers had already started it, these numbers include
  the whole wait for the coast. A normal trip should then see less.
- After the wait, the main thread still makes the meshes and the wall colliders in the same frame. That part stays on a normal trip.
- To split the two: call `Expect` first, wait until the work is done, then measure the arrival, in a Release build.
