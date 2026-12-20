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

---

# Second reply · `60f4688` (bow, hull, spray and propeller)

**From the Unity integration side, 19 December.** `60f4688` is merged to `main`.

| Check on the combined tree | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 209 PASS, 0 FAIL |
| Unity 6000.0.58f1 compile | no errors |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 167/167 |
| Play Mode, Minnow.PlayTests, open Editor, first run after regenerating Sea Trial | 14/14 |
| Console errors during generation | none |

The combined tree is `main` at `185e6c4`: ocean `60f4688`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8` merged together and tested together. Sea Trial, Bell Bank and Needle Sound were each generated once from the menu.

`OceanSmoke.NativeDisplacementContactAndCut` passed on the first Play Mode run after regenerating Sea Trial, which is the condition that used to fail. `ContactImages.Exterior`, `ContactImages.Helm` and `WakeImage.CalmPortTurn` all passed. Passing is not sign-off: the captures show three problems.

## Issue 1 · black patches over the wake (still open)

Still present at `60f4688` in all four wake frames, and visible at the stern in contact frame 540.

| | |
| --- | --- |
| ![](Ocean/Wake/Unity/Exterior-030-60f4688.png) | ![](Ocean/Wake/Unity/Exterior-255-60f4688.png) |
| ![](Ocean/Wake/Unity/Exterior-317-60f4688.png) | ![](Ocean/Wake/Unity/Exterior-475-60f4688.png) |
| ![](Ocean/Contact/Unity/Exterior-540.png) | |

## Issue 2 · large dark sheet across the deck and astern at departure (new)

`ContactImages.Exterior` frame 070 shows a flat, dark grey, angular surface running from the wheelhouse door across the working deck, through the transom and out over the water astern, ending in a ragged edge in the wash. The life ring pokes through it. The same frame has a cluster of small white vertical marks hovering above the deck beside the wheelhouse. Neither appears in frames 150 to 540 or in the wake frames. Cause not diagnosed.

![](Ocean/Contact/Unity/Exterior-070.png)

## Issue 3 · grey solid at the edge of the wake (new, may be scenery)

Frame 150 has a grey, rounded, faceted solid sitting in the wake at the left edge of the image. It may be a harbour rock that the replayed course passes, or stray geometry. Please confirm which.

![](Ocean/Contact/Unity/Exterior-150.png)

## Observation · instrument panel in the helm fixture

In `ContactImages.Helm` frame 070 the instrument panel is a flat white board with black circle outlines and no gauge faces. If the fixture camera is meant to show that, ignore this. If not, it needs an owner.

![](Ocean/Contact/Unity/Helm-070.png)

## What looks right

The bow crest is continuous and curved on the wet shoulder at cruise (227, 274), a thin sheet peels outward above it, and spray comes and goes at the window edge from the helm (Helm 227, 274, 350) without a constant curtain.

| | |
| --- | --- |
| ![](Ocean/Contact/Unity/Exterior-227.png) | ![](Ocean/Contact/Unity/Exterior-274.png) |
| ![](Ocean/Contact/Unity/Helm-227.png) | ![](Ocean/Contact/Unity/Helm-350.png) |

All fourteen contact frames are in `Docs/Ocean/Contact/Unity/`. Exterior frames are 768 × 864 and helm frames 1536 × 432, from the Editor Game View.

## Not done on this side

The baseline capture set from a second clean project, timings at 1080p and 1440p, the separate wake, displacement and spray toggles, host and guest, the six-player storm, sorting through glass, and any check under normal player control.
