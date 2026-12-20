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
