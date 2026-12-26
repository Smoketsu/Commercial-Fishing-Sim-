# Making the game run faster

What costs time, what was done about it, and how to measure it. The graphics levels are in [Graphics.md](Graphics.md).

## Where the processor's time goes

Per frame on the home PC (RTX 3060), in the Unity editor, Low, measured on December 23, 2026 with `GraphicsSmoke.WhereTheTimeGoes`:

| | Lying still | Under way |
| --- | --- | --- |
| Whole frame | 12.0 ms | 18.8 ms |
| Main thread | 8.0 ms | 11.1 ms |
| The game's drawing scripts (`LateBehaviourUpdate`) | 1.5 ms | 3.6 ms |
| Heights of the sea asked for | 21 | 194 |

The game's own rules are not the cost. Outside Unity, one step of the rules takes about .02 ms with six players, one frame of the wake about .05 ms and the birds of a region about .01 ms, without the sea itself. What remains under way is the search for the sea's height, for the wake, the spray and the hull.

## The faster search

HDRP finds a height with `ProjectPointOnWaterSurface`, which runs as ordinary C#. It also has the same search as a Burst job, `WaterSimulationSearchJob`, which Unity turns into much faster machine code. `WaterSearch` runs that job for one place at a time, so nothing that asks for a height had to change. Exactness and number of steps are the same, so the waves, the boat's ride and the wake stay as they were, apart from rounding.

Measured on the home PC on December 24, 2026 with `SpeedSmoke`. Under way is the Tin Minnow, the average of four passes with each search in turn. Both searches were asked for about as many heights: 233 and 235 a frame in the editor, 219 and 219 in the build.

| | Editor, old | Editor, new | Windows build, old | Windows build, new |
| --- | --- | --- | --- | --- |
| One search | 10.7 to 14.4 µs | 2.9 to 3.2 µs | 12.8 to 17.0 µs | 2.0 to 2.3 µs |
| Whole frame under way | 21.1 ms | 19.3 ms | 11.0 ms | 8.9 ms |
| Slowest 5% of frames begin at | 23.0 ms | 21.3 ms | 12.1 ms | 9.9 ms |
| `LateBehaviourUpdate` | 3.7 ms | 2.5 ms | 3.8 ms | 2.2 ms |

None of 1,500 heights in calm, swell or storm was more than 1 cm apart, and no search failed. The build was a development test build and its window size was not confirmed, so compare old with new only. The main thread sets the frame time there: about 8.9 ms, against 3.8 ms for the graphics card.

| Name | Where | Meaning |
| --- | --- | --- |
| `WaterSearch.Find(water,query,out hit)` | `Runtime/WaterSearch.cs` | One search. `water`: the sea. `query`: place and exactness. `hit`: the answer |
| `Slow` | same | Use HDRP's ordinary search |
| `target`, `start` | same | The place asked for, and where the search begins, world metres |
| `found`, `normal` | same | The point on the water, and its slope |
| `candidate`, `direction` | same | The undisturbed point it came from, and the way the water's current runs there |
| `error`, `steps` | same | How far off the answer is in metres, and the steps taken |
| `sea` | in `Find` | The waves of this moment, read back from the graphics card, or worked out on the processor, as HDRP is set |
| `searcher` | `Runtime/Ocean.cs` | The one `WaterSearch` in use |
| `SlowSearch` | `Runtime/Ocean.cs` | Switches to the old search, for comparing |

The job does not report a failed search. It leaves the found point at exactly zero then, so `Find` asks HDRP's ordinary search, which does report it.

### Version 31

The same measurement in the Windows test player at 49d1b5f1, December 26, 2026, Low, one run:

| | Lying still | Under way |
| --- | --- | --- |
| Whole frame | 5.75 ms | 7.66 ms |
| Of that, the main thread waits for the last picture to be shown | 2.4 ms | 2.9 ms |
| `LateBehaviourUpdate` | 1.06 ms | 2.14 ms |
| Heights of the sea asked for | 19 | 184 |

At 2.0 to 2.3 µs a search, the 165 extra heights take about .35 ms, or a third of what the scripts gain under way. Searching for them all at once in one job could save at most that, about 5% of a frame that is already at 130 a second, so it was left. What the other .7 ms is has not been measured. Before any work on it, put a timer around each part of the wake, the spray and the hull.

## Arriving at Needle Sound

The shapes of Needle Sound take seconds to work out. That happens on other threads and starts when a contract there is on the desk. A crew that got there sooner made the game stand still until the shapes were ready: 4.30 s and 4.19 s in two runs on the home PC. That happens when a contract is signed at once, when a company resumes at sea there, and when a guest joins there.

Now the game does not wait for them. If the shapes are not ready, the invisible walls that stop hulls and swimmers stand at once, and the scenery follows a little each frame. So such a crew sees open sea for a few seconds. A crew that arrives later finds the whole coast there, as before.

The work itself is shorter too, because three steps of it now use every core. In Mono on a cloud machine with four cores it went from about 1.9 s to 1.45 s, and all 808 pieces came out exactly the same. 

Measured on December 25, 2026 with a host and two guests in three windows on the home PC, development build, 1280x720, High, at most 60 frames a second. The script's own pictures cost about .1 s each, and the old way was not measured like this.

| | Longest frame, host | Longest frame, guests | Scenery complete after arrival |
| --- | --- | --- | --- |
| Contract signed at once | .46 s | .32 and .25 s | 2.9 s host, 2.4 s guests |
| After a minute at the desk | .26 s | .30 and .25 s | at once |
| A guest who joins there | | .37 and .46 s in two runs | 3.0 s |

A boat steered straight at the pier after a late arrival was stopped there half a second before the scenery was complete.

| Name | Where | Meaning |
| --- | --- | --- |
| `drawing` | `Runtime/NeedleView.cs` | The shapes being worked out, before a coast has taken them |
| `shapes` | same | The same, once this coast has taken them |
| `steps` | same | What is left to build, one mesh for each step |
| `Built` | same | All the scenery is there |
| `Slice` | same | How long a frame goes on starting steps of a late coast, .004 s. A single step can take longer |
| `early` | in `Visit` | The shapes were ready, so the coast is built whole |
| `surfaces` | same | The coast's materials, kept for a second try |
| `again`, `Pause` | same | If late scenery fails, the walls stay and it is tried again after 5 s. If it fails although the shapes were ready, the walls go too until the next try |
| `looks` | `Core/NeedleArt.cs`, `TuffDraw` | Mineral, normals and texture places of each rock face, worked out side by side before the faces are added in order |

In a development build the log says `[NEEDLE] built the coast in ... s`, or `[NEEDLE] shapes not ready, built only the walls in ... s` and later `[NEEDLE] the late scenery is complete`. `TestMenuSmoke.SailsToNeedleSound` signs at once, so it usually takes the late way.

## Hosting a company

The game stood still for about 0.7 s when a company was hosted: 715 to 842 ms in the editor and 723 to 1,193 ms in a Windows build on the home PC, December 25, 2026. With the Blue Heron built beforehand the longest frame was 37 to 53 ms. She lies at the quay in every company, and building her meant unpacking 480,726 corners and a picture of 4096 by 4096 pixels.

Now her shapes are read on another thread from the moment the scene starts. Her picture is saved as an ordinary compressed one when Sea Trial is generated, so Unity loads it with the scene. The parts of the bundle that detailed models replace are read but get no mesh. **Generate Sea Trial again**, or the picture is still unpacked while the game waits. A crew that hosts within a second or so of the start still waits for the rest of the reading.

By the numbers of the formats, the picture takes about 22 MB on the graphics card instead of 89 MB, and makes the build up to 22 MB bigger.

Measured with version 28 on December 25, 2026, in the Windows test player:

| What | Version 27 | Version 28 |
| --- | --- | --- |
| Longest frame when hosting at once | 723 to 1,193 ms | 390 ms the first time after a start, then 42 and 43 ms |
| The same after 10 s in the menu, first time after a start | not measured | 461 and 532 ms |
| Building her model | about 690 ms in the editor | 6 to 12 ms |
| Longest frame of a guest who joins a resumed company at the pier | 1.23 s | 0.44 s |
| Memory of the graphics card, High, menu | 3,554 MB | 3,582 MB |
| The same, hosted | 3,508 MB | 3,450 MB |

The memory is that of the whole card, measured once each. She looks the same by eye beside version 27, on High and Low, by day and night. Her port side was not in the pictures.

### The first time after a start

A recording of the first hosting, 630 ms with Unity's profiler on, showed what was left. Times overlap a little:

| Part of the longest frame | Time |
| --- | --- |
| Loading the desk's pictures and lettering when it is first drawn | 222 ms |
| Compiling the game's code as it is first used | 167 ms, and about 95 ms in the frame before |
| The test menu's lettering | 74 ms |
| Reading one figure's shape from the disk as it is first drawn | 58 ms |

The first two now happen while the menu is up, in `Runtime/SeaTrial.Ahead.cs`: the pictures in the background, the code for about 4 ms of each frame, and never during a trip. The other two are left as they were. Someone who hosts within the first seconds still waits for what is not ready.

On the home PC, test player started afresh each time, longest frame when hosting, one run each:

| Version | After 10 s in the menu | After 30 s |
| --- | --- | --- |
| 28 | 532 or 461 ms | not measured |
| 29 | 324 ms | 294 ms |

The host call itself takes another 119 to 155 ms in the frame before. Everything is ready 8 to 9 s after the scene opens, and no method fails to compile. Until then the menu runs at 60 frames a second with small hitches: on High 26 frames above 33 ms, the longest 100 ms, and on Low about 10, the longest 50 ms.

| Name | Where | Meaning |
| --- | --- | --- |
| `AheadSlice` | `Runtime/SeaTrial.Ahead.cs` | Longest to compile in one frame, 0.004 s. One big method can take longer |
| `deskKept` | same | The desk's pictures and lettering that are loaded. Unity would drop them if nothing held them |
| `failed` | same | How many methods could not be compiled. The test wants 0 |
| `compiled` | same | True once all the code is compiled. It stays so until the program ends |
| `Fonts` | `Runtime/PaperLook.cs` | Names of the desk's lettering |

Compiling a method also sets up the static fields it uses, so a static field must not need `OnGUI`, a trip or an object of the scene. Types with a written-out static constructor are skipped, because compiling any of their methods runs it, and those of the coasts take up to 2 s. In a development build the log names every method that could not be compiled, and says `[AHEAD]` when it is done.

| Name | Where | Meaning |
| --- | --- | --- |
| `HeronBundle` | `Runtime/Heron/HeronBundle.cs` | The model read out of `BlueHeron.bytes`. Its `Part`s are groups of triangles, `Swatches` the plain colours, `Skin` the picture as a JPEG |
| `Points`, `Normals`, `Uv`, `Triangles`, `Offset` | `HeronBundle.Part` | Shapes of one group, and where it sits |
| `Plain`, `Lit` | same | The triangles of the helm and the navigation displays, split into those that stay dark and those that glow |
| `heronShapes` | `Runtime/ShipView.cs` | The reading, from the start of the scene until she is built |
| `heronSkin` | same | Her picture as an asset. Empty in a scene generated before there was one |
| `atlas` | `Runtime/Heron/HeronView.cs` | The picture unpacked from the bundle, when there is no asset, as in the Blue Heron practice scene |
| `Skin(model)` | `Editor/Heron/HeronBuilder.cs` | Saves the picture as `MinnowGenerated/BlueHeronSkin.jpg`. `model`: the bundle |

## Starting the game

On the home PC, December 25, 2026, from an ordinary hard disk, release builds in a 1280 by 720 window, from starting the program until the menu answers a click:

| Build | Time |
| --- | --- |
| Version 26, not opened since the morning | 36.4 s. The window came after 10.3 s, the menu's signs after 35.3 s |
| Version 26, right after that | 7.0 s |
| Version 27, opened a few minutes earlier | 6.9 and 6.8 s |

The only known difference between the first two is what Windows still had in memory, so reading the disk is the likely cause. The window stayed empty and answered nothing during those 25 s.

Release builds at b0be5826, the same way. "First" is a fresh copy that Windows does not have in memory yet, not a start after the PC was restarted:

| Build | First start | Right after |
| --- | --- | --- |
| Hard disk, packed, two rounds | 26.7 and 28.8 s | 6.9 and 7.1 s |
| Hard disk, unpacked, two rounds | 34.4 and 38.8 s | 7.0 and 6.8 s |
| Hard disk, packed, with the old `LoadScene`, two rounds | 27.8 and 26.9 s | 7.1 and 7.0 s |
| SSD, packed, one round | 11.7 s | 6.9 s |
| SSD, unpacked, one round | 11.5 s | 7.9 s |

- The release build packs its data with LZ4HC. That saves about 9 s of the first start from a hard disk, and the folder takes 1.80 GB instead of 3.21 GB. The zip is 1.67 GB either way.
- The scene loads in the background, and the window says LOADING. In those builds the word came only 13 to 15 s after the window: it was black and answered nothing for about 11 s. The word's fonts waited for the scene, so it now gets two frames to be drawn before the scene is asked for.
- Frames are not held to the screen while the scene loads. Unity loads in small steps between frames, and waiting for the screen after each step made later starts 3 s slower.

Packed builds from the hard disk, December 26, 2026:

| Build | LOADING on a first start, after the window opens | Menu answers on a later start |
| --- | --- | --- |
| 3ba5d6c2, before LOADING was drawn first | 13 to 15 s, measured at b0be5826 | 7.0, 6.9 and 6.9 s |
| d900ff4c, LOADING drawn first | 5.1 and 4.9 s | 10.1, 9.9 and 9.9 s |
| The same without waiting for the screen | 5.1 s | 7.6, 7.0 and 8.1 s |
| Version 30 | not measured | 7.9, 7.1, 7.1 and 7.1 s |
| Version 31 | not measured | 7.1, 7.1, 7.2 and 8.4 s |

A larger share of each frame for handing pictures to the graphics card (`QualitySettings.asyncUploadTimeSlice`) was tried as well, and did not help: 10.7, 9.3 and 9.7 s.

| Name | Where | Meaning |
| --- | --- | --- |
| `loading` | `Runtime/TrialMenu.cs` | True while the picked scene is on its way in. The keys that leave a trial do nothing until it is there |
| `Load(scene)` | same | Loads that scene, after two frames in which LOADING can be drawn. `scene`: its path |
| `usual` | same | How much of each frame Unity may spend on loading during play. Raised while the first scene loads, then put back |
| `sync` | same | How many screen refreshes each frame waits for. 0 while the first scene loads, then put back, unless a recording picked its own frame rate or `-vesselRun` is measuring |
| `measuring` | same | True when the program was started with `-vesselRun`, which needs frames that don't wait for the screen |
| `BuildOptions.CompressWithLz4HC` | `Package` in `Editor/AllTrialsBuilder.cs` | Packs the release build's data. Development builds stay unpacked, because they build faster |

## Tests

In Unity, Play Mode, with a visible Game view and nothing else running. Generate Sea Trial first.

- `SpeedSmoke.QuickSearchFindsTheSameSea` compares 1,500 heights in calm, swell and storm, and logs the time of each search.
- `SpeedSmoke.SpeedUnderWay` logs frame times under way with the old and the new search in turn. About a minute.
- `SpeedSmoke.BlueHeronIsReadyForACompany` builds her after three seconds in the menu and logs the time.
- `SpeedSmoke.MenuGetsTheGameReady` checks that the desk's pictures are loaded and the code is compiled in the menu, and logs how long it takes.
- `SpeedSmoke.WhatIsDrawn` lists the shapes with the most triangles and parts on each boat, and the memory that pictures take. Run it by name.
