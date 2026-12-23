# Storm recovery 0.8.1 · Unity handoff

> **0.9** · Follow [Full Loop](FullLoop.md) for current setup, save format and protocol 15. The earlier instructions below document the previous build.

Use `feature/0.8.1-storm-recovery`, based on [Danger 0.8](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/3eebba44925a05e00ae246ca613742195da8da8d). This pass covers warning readability, damage feedback and the return to port. The [repair, exposure and loss rules](Danger.md#what-the-crew-can-do) and [deferred crew quota decision](Payday-Economy.md#deferred-balance-decision--revisit-after-live-q1-trials) stand.

## Run the sequence

1. Follow [Windows setup](../README.md#first-launch-on-windows) in a separate Unity 6.0 LTS HDRP copy. Preserve local edits and back up company saves. Use a fresh slot for loss testing. CFY3 remains the save format.
2. Run **Minnow → 1 Generate and open Sea Trial**. This step builds Pier 07, the towline, beacon, rain mesh holder, revised seam spray and network prefab. No manual references or extra packages are needed. Old generated scenes lack these references.
3. Run the Edit Mode and Play Mode suites, including `SquallAndFloodDrills`, `PracticeRecovery` and `PaydayWaitsAtPier`. Build Windows via **Minnow → 2**. Every peer needs protocol **14**.
4. Choose **Host practice**. Use the shortcuts below on the host. Practice has no ledger. After a return it resets the boat, sailors, water and equipment and removes the practice stand-in.

| Host input | What should happen |
| --- | --- |
| F4 | A 25-second warning shows the wave bearing and how to reduce the hit. Watch the sky, visibility, wind, driven rain and foam. Turn toward the wave or slow to 5 knots. Brace with Q. |
| F5 | Both seams spray in otherwise calm water. Listen on each side, inspect the hatch and switch the pump on with P. Take a patch with T, then [bolt it over the seam](Repairs.md). Pumping alone cannot outrun both leaks. |
| F2 | Skip the drill and begin the 8-second sinking shot, then 10 seconds of tow. |
| Left Shift + F2 | Preview a full crew wipe. The tug takes the intact boat home. |
| Left Ctrl + F2 | Preview the 10-second deadline tow and its separate caption. |
| Space during recovery | The host skips the remaining shots for all peers. Guests cannot skip. Esc opens a disconnect option. |
| F8 during a drill | Reset before the loss. During the return use Space. |

For an unforced loss in practice, use F5 and leave both leaks open. The unpumped bilge crosses 100 after about 25 seconds, then the grace period lasts 10 seconds. Test a save by pumping early and patching a seam. On a fresh practice run, start F4 and use F6 to send the only sailor overboard. Leave them in the water to see a wipe.

## What the code does

- The host runs the existing buoyancy and flood logic until loss. The local presentation uses the replicated warning time for the lighting transition and rain. The seawater preset still changes at phase boundaries. Shelter suppresses nearby rain. Stereo positioning comes from the two leak sources. Wind, pump, hull stress, alarm, wave impact, diesel and tug horn are generated locally.
- A company loss or late arrival first commits a single settlement through Payday. If the write fails, use the existing retry screen. The sequence begins only after the write succeeds. An on-time sale goes directly to the pier. A flood or wipe loses the unsold catch. A late tow earns half of latched boxes and no quota credit. There is no extra recovery charge.
- The physical boat is secured at the berth during the presentation. The render hull lists toward the heavier side and settles stern-first. A fade skips salvage work. Pier 07 takes up the line, builds a wake and tows the refloated boat. This is a staged return with a level horizon. The tug has no colliders, player stations or simulated towing forces. A wipe or missed deadline starts at the tug.
- `Core/Recovery.cs` samples both hulls, the camera and a sagging line between moving endpoints. The host advances at 50 Hz. Every snapshot carries kind, side and tick. Clients advance at most 80 ms between snapshots and take the next available pose. The shot never finishes on client time alone. The raw snapshot stays at 1,192 bytes in the portable layout check by encoding sea state and weather as bytes. Profile actual NGO traffic including headers.
- `Runtime/SeaTrial.Recovery.cs` drives the shot and suppresses interactions and payroll until return. Its clock is intentionally transient. Loading a saved settlement opens payroll directly. A guest joining the running host sees the current shot. A skip changes only presentation and readiness for payroll.
- `Editor/Loft.Tug.cs` and `Editor/BoatBuilder.Recovery.cs` generate the tug and fittings. The wash reuses 26 surface markers. Rain uses one dynamic mesh. Check GPU time and water query cost in the profiler.

## Verification

Run `dotnet run -c Release --project Tools/Checks`. All 62 scenarios passed locally, including exact timing, direction of list, line attachment, take-up, fade and relative camera geometry. Existing day-three tests passed loss precedence, failed writes, retries and payroll reloads. The core and procedural geometry compiled against .NET Standard 2.1. All 72 C# files parsed as C# 9.

The portable recovery bench completed 180 timelines across the three outcomes, including 90 guests entering mid-tow. The synthetic downstream path used 50 ms one-way delay with up to 12 ms jitter, 2% random loss and deliberately missing transition packets. It dropped 989 of 40,560 updates in total. The slowest simulated guest saw completion 160 ms after the host. A separate local check exercised the C# port and presentation adapters against scene and transport stand-ins. It covered a guest rejoining at tick 512, payroll rejection during tow, host skip and an unsigned wipe reload.

**Unity compilation, rendered gameplay, Windows builds and live NGO are unverified.** Prioritize these checks before beginning 0.9.

1. Play a real company loss with two machines. Compare flood cause, list, shot order, hawser attachment, guest camera and final receipt. Repeat with six clients total under the [latency proxy](Testing.md#100-ms-and-2-link). Inspect any snapshot oversize warnings. Confirm the receipt does not flash before the first scene.
2. Drop a guest during sinking and reconnect during tow. Try to open equipment and payroll. Skip once near the cut, once late and once from a guest. Verify a single day and one payroll. Close the host during a saved loss and reopen with the same callsign. Test write failures in a disposable slot.
3. Check HDRP water against the sides and towline, especially the transition from storm to swell. Check rain visibility on deck, cockpit shelter, the timing of the horn and wash, stereo leak direction and beacon brightness. Inspect 16:9, ultrawide and 4:3 framing. Check for duplicated sounds, stuck inputs, lingering tug geometry, changed field of view or a locked cursor after disconnect.
4. Record the commit, Unity version, logs, frame times and side-by-side footage. Repeat the [moving rescue cases](Danger.md#verification-and-remaining-work). Tune the shots and mixer against that footage before changing the rules.

## Reproduce the animation preview

The film uses the same tug mesh and 360 samples of the same return motion. The six-second storm introduction compresses gameplay time. Blender supplies its own sea, scenery and lighting. The edit adds captions, rain and an original stereo mix. No movie file is needed in the Unity project.

From the repository root use .NET 8, Blender 4.3, Python with NumPy, SciPy and Pillow, and FFmpeg with x264. The finishing script looks for Barlow Condensed and DM Mono under `FONTS` and falls back to DejaVu.

```sh
dotnet run -c Release --project Tools/Loft -- boat.json
blender -b -P Tools/Loft/Preview.py -- boat.json Tin-Minnow-Yard.blend 1440
dotnet run -c Release --project Tools/Recovery -- storm.json
mkdir -p stormshots
blender -b Tin-Minnow-Yard.blend --python-exit-code 1 -P Tools/Recovery/Storm.py -- storm.json "$PWD/stormshots"
python Tools/Recovery/Finish.py stormshots storm.json Minnow-Storm-Recovery.mp4
```
