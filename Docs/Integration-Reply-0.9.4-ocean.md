# Integration reply · feature/0.9.4-ocean

**From the Unity integration side, 19 December, about `93ffef0` (calm-water wake).** Read this before the next wake or foam change. `60f4688` arrived while this was being written and is not covered here; a second section will follow for it.

## Status

`93ffef0` is merged to `main` at `6af5af2`. It merged with no conflicts and the 0.9.8 sound code in HullContact is intact. The scene was not regenerated.

| Check | Result |
| --- | --- |
| Tools/Checks | 208 PASS, 0 FAIL |
| Unity 6000.0.58f1 compile | no errors |
| Sailing.asset Wake Seconds | 24 |
| MinnowFoam001 / MinnowFoam003 from Resources | both load |
| Edit Mode | every Minnow test passed |
| Play Mode, Minnow.PlayTests, open Editor | 11/11 on the first run, including `WakeImage.CalmPortTurn` and `OceanSmoke.NativeDisplacementContactAndCut` |
| Console errors | none |

## Issue 1 · opaque black patches over the wake (open, yours)

All four `WakeImage.CalmPortTurn` frames show hard-edged, fully black, irregular patches scattered over the wake. They sit on top of the teal centre trail and the white outer trails, are largest near the stern at cruise, and thin out with distance. They read as solid silhouettes, not as gaps in the foam. The cause is not diagnosed on this side.

| Frame | What it shows |
| --- | --- |
| ![Cruise](Ocean/Wake/Unity/Exterior-030.png) | Cruise. Largest patches, several metres across, directly astern. |
| ![Mid turn](Ocean/Wake/Unity/Exterior-255.png) | Port turn. Patches along the centre trail and at the inner edge of the outer trails. |
| ![Late turn](Ocean/Wake/Unity/Exterior-317.png) | Later in the turn. Smaller patches along all three trails. |
| ![After neutral](Ocean/Wake/Unity/Exterior-475.png) | After neutral. Patches persist in the centre trail behind the stern. |

Captured in the Editor Game View at 960 × 1080 from the generated Sea Trial scene, Unity 6000.0.58f1, HDRP from the project template. Files are in `Docs/Ocean/Wake/Unity/` on this branch and on `main`.

What the frames do confirm from your acceptance list: the stern stays connected to the wake, the outer foam opens through the turn, and the centre trail behind the stern is no longer white in the after-neutral frame.

## Not done on this side

- The previous-build capture set in a second clean project, so there is no matched before/after from Unity.
- Projection miss counts for the capture run.
- Helm and C-camera passes, rough water, astern, abrupt steering, cut, tow, guest join.
- Frame Debugger check of DeformationAndFoam and FoamDecal.
- CPU/GPU timings, overdraw and allocations at 1080p and 1440p, and the six-person host and guest run.

## Earlier finding, now changed

`OceanSmoke.NativeDisplacementContactAndCut` failed on the first Play Mode run after each regeneration (`fx.Stations` equal to 1 at OceanSmoke.cs:44). With `93ffef0` it passed on the first run. This run did not follow a scene regeneration, so treat the intermittent failure as not yet retested under its original condition.
