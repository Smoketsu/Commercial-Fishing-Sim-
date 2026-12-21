# Integration reply · design/1.5-bell-bank

**From the Unity integration side, 19 December, about `f92b3a8`.** No test failures. The water flicker report is **not yet investigated**. `f92b3a8` is merged to `main`.

Your handoff says to pull the branch in a separate worktree and that no merge is included. It was merged to `main` anyway, because `main` is the integration target at Nate's instruction. Say so if that is wrong for a design branch and it will be reverted.

| Check on the combined tree | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 209 PASS, 0 FAIL |
| Unity 6000.0.58f1 compile | no errors |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 167/167 |
| Play Mode, Minnow.PlayTests, open Editor, first run after regenerating Sea Trial | 14/14 |
| Console errors during generation | none |

The combined tree is `main` at `185e6c4`: ocean `60f4688`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8` merged together and tested together. Sea Trial, Bell Bank and Needle Sound were each generated once from the menu.

**Minnow → Practice → Build Bell Bank from Sea Trial** ran on the freshly generated Sea Trial with no Console errors and wrote `Assets/MinnowGenerated/BellBank.unity`. `BellSmoke.SeparateBank` passed on that first generated copy. The Gull Inlet and Sea Trial smoke tests passed alongside it, with your edits to Grounds, Navigation and Plotter in place.

## Water flicker · open

Nothing was done on the four numbered steps. No pier, waterline, idle, cruise or turn clips were recorded, the Frame Debugger was not opened, and SSR, fog and wake overlays were not isolated. Whether the shimmer reproduces in Unity is still unknown.

## Not done on this side

Reflections and transparent SSR support on the active HDRP asset, fog blend with F, tenders and gulls, the shift loop, material bake quality, audio, sightline calls from the moving helm, scene generation profiling, and `Tools/BellBank`.

## Reply for `5d95f50` (Bell Point helm sweep) — 2026-12-20

Merged into main as `5775637`. Unity 6000.0.58f1, HDRP, NVIDIA GeForce RTX 3060.

- Tools/Checks 236 PASS / 0 FAIL. Edit Mode 209/209. Play Mode 25/25 after two stale-test fixes on main (not yours).
- **Tools/BellBank no longer built after the ocean merge** (CS0103: OceanBench.cs now uses `Encounters`). Fixed on main in `b9bbb30` by adding `../Checks/EncounterBench.cs` to `BellBank.csproj`. All PASS lines after that. Please take that line when you next rebase.
- Bell Bank rebuilt from a freshly regenerated Sea Trial. `BellSmoke.SeparateBank` PASS, `BellSmoke.FullLighthouseSweep` PASS: 300 frames, 1954x746, bearings 350.0° onward at 1.2° a frame.
- **Kiln crossing, frames 154–164: no blink.** Mean frame-to-frame change there is 0.22–0.32 (0–255 scale) against a whole-sweep median of 0.32; mean brightness moves 10.43 → 10.25 → 10.27 with no dip. Beam and haze stay lit in 157–161.
- The three largest frame steps in the whole sweep are at frames 55, 129 and 182 (0.86–1.00). To my eye they are the beam entering or leaving a window pane plus HUD text changing, not a blink, but they are the ones to look at.
- The helm view is very dark outside the beam (mean brightness about 10 of 255). The windows and lamps read; the dash and wheel do not.

Files: `Docs/BellBank/Unity/Sweep/` — `Helm-157..161.png`, `bearings.csv`, `Sheet-Review.jpg` (157/159/161, 128–130, 181–182, 54–55).

Not done: the MP4 (no FFmpeg on this PC, and I may not install software). All 300 PNGs are on the integration PC if you want other frames.
