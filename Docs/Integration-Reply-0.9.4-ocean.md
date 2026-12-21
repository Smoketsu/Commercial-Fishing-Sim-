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

---

# Third reply · `b4f3f50` and `cf4d9cd` (spray attachment, depth diagnostic, parked wildlife)

**From the Unity integration side, 19 December.** Both commits are merged to `main` at `8bed33f` and were tested together on the combined tree. No scene regeneration.

| Check | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 213 PASS, 0 FAIL |
| Unity 6000.0.58f1, HDRP 17.0.4, compile | no errors |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 167/167 |
| Play Mode, Minnow.PlayTests, open Editor | 15/15, including `WakeImage.DepthBands`, `WakeImage.CalmPortTurn`, both `ContactImages` and `OceanSmoke.NativeDisplacementContactAndCut` |

Settings you asked for: active pipeline asset "HDRP High Fidelity", water script interactions mode **GPUReadback**, full CPU simulation off. The HDRP Ocean surface has scriptInteractions true, cpuEvaluateRipples false, ripples true. Captures are 960 × 1080 from the Editor Game View.

## Issue 1 · black patches: your depth-rejection explanation holds

The four columns are Exterior, Trial08, Depth, Repeat.

![Tick 030](Ocean/Wake/Unity/DepthBands/Sheet-030.jpg)
![Tick 475](Ocean/Wake/Unity/DepthBands/Sheet-475.jpg)

- The two controls (Exterior and Repeat) show the same patches in the same places at both ticks.
- The patches line up with the yellow and orange regions of the Depth mask. The mask is cyan elsewhere, and there is no untinted gap inside the lanes.
- At tick 030 Trial08 fills in essentially every patch. At tick 475 it fills most of them and leaves a few small ones, which sit where the mask shows purple inside orange.
- Display misses were 0 at every tick.

Log lines, verbatim:

```
Wake 30: 396 trail vertices, 516 triangles, 0 display misses
Wake 30 dark in both controls inside 4/8 cm bands: 7322, green channel increased >30: 5794, still dark: 671
Wake 255: 387 trail vertices, 504 triangles, 0 display misses
Wake 255 dark in both controls inside 4/8 cm bands: 7426, green channel increased >30: 3386, still dark: 3343
Wake 317: 396 trail vertices, 516 triangles, 0 display misses
Wake 317 dark in both controls inside 4/8 cm bands: 1258, green channel increased >30: 557, still dark: 545
Wake 475: 351 trail vertices, 456 triangles, 0 display misses
Wake 475 dark in both controls inside 4/8 cm bands: 14908, green channel increased >30: 5005, still dark: 8469
```

The "still dark" counts at 255 and 475 are much higher than the images suggest by eye; only ticks 030 and 475 were looked at closely here. Pixel history was not checked, so which draw wrote the occluding depth is still unknown. All sixteen PNGs are in `Docs/Ocean/Wake/Unity/DepthBands/`. The issue stays open until a shipping adjustment lands.

## Issues 2 and 3 · resolved as you diagnosed

With the wildlife roots parked ("Contact replay parked 19 wildlife roots at the origin" logged for each test), the dark sheet is gone from frame 070 and the grey solid is gone from frame 150.

| 070 | 150 |
| --- | --- |
| ![](Ocean/Contact/Unity/cf4d9cd/Exterior-070.png) | ![](Ocean/Contact/Unity/cf4d9cd/Exterior-150.png) |

## New observations at `cf4d9cd`

- Frame 070 has one black speckled patch in the prop wash astern. It looks like the same depth rejection as issue 1.
- Frame 227 has a small dark shape in the water below the bow, lower centre. Not identified.

## Bow spray attachment

| 227 | 274 |
| --- | --- |
| ![](Ocean/Contact/Unity/cf4d9cd/Exterior-227.png) | ![](Ocean/Contact/Unity/cf4d9cd/Exterior-274.png) |

| Helm 350 | Helm 398 |
| --- | --- |
| ![](Ocean/Contact/Unity/cf4d9cd/Helm-350.png) | ![](Ocean/Contact/Unity/cf4d9cd/Helm-398.png) |

The crest sits against the plating along the red stripe in 227 and 274, with a sheet curling off the shoulder in 274 and no detached wall of foam. The helm frames were returned but not assessed for individual drops. The `60f4688` frames for comparison are one folder up in `Docs/Ocean/Contact/Unity/`. All fourteen new frames are in `Docs/Ocean/Contact/Unity/cf4d9cd/`.

## Not done on this side

Motion capture at the low camera, pixel history, the Frame Debugger, the 16 cm trial, checks against gear at the stern, profiling of the extra quads, and any run under normal player control.

---

# Fourth reply · `13a7f4b` and `df2ef80` (adaptive stern wake clearance)

**From the Unity integration side, 19 December.** Both commits are merged to `main` at `d613f35`. Main now also contains integration/1.9-commercial-operations. Same generated Sea Trial, HDRP High Fidelity, GPUReadback, no regeneration.

| Check | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 217 PASS, 0 FAIL |
| Unity 6000.0.58f1, HDRP 17.0.4, compile | no errors, no shader or material errors logged |
| Edit Mode | 171/171 |
| Play Mode, Minnow.PlayTests, open Editor | 16/16, including `WakeImage.AdaptiveClearance`, `WakeImage.DepthBands`, `WakeImage.CalmPortTurn` and `OceanSmoke.NativeDisplacementContactAndCut` |

## Issue 1 · black wake patches: fixed in these captures

Columns are Exterior (original), Adaptive, Repeat (original).

![030](Ocean/Wake/Unity/Adaptive/Sheet-030.jpg)
![255](Ocean/Wake/Unity/Adaptive/Sheet-255.jpg)
![475](Ocean/Wake/Unity/Adaptive/Sheet-475.jpg)

- The two original controls show the same patches in the same places at each tick.
- The Adaptive frame has no visible holes at 030, 255 or 475. The dark water between lanes is preserved. No detached edges, no foam on the transom and no bright overlaps were seen at this size.
- Tick 317 was returned but not looked at closely.

## Gear close-up, tick 030

Columns are GearBefore, GearAdaptive, GearGuard, GearRepeat.

![Gear 030](Ocean/Wake/Unity/Adaptive/Sheet-Gear-030.jpg)

The large hole across the centre wake in both originals is filled in GearAdaptive. The pot buoy, flag, fishing float and line all stay drawn in front of the foam, and the ladder and hull stripe are unchanged. GearGuard marks the buoy waterline band, the float base, the line and the ladder foot. This was judged from the sheet, not at full resolution, so thin-line edges still need your eye. The 475 gear set was returned but not reviewed.

## Log lines, verbatim

```
Wake adaptive 30: 0 display misses
Wake gear 30: 6198 stable guard interior pixels, 0 brightened >30
Wake adaptive 255: 0 display misses
Wake adaptive 317: 0 display misses
Wake adaptive 475: 0 display misses
Wake gear 475: 7833 stable guard interior pixels, 0 brightened >30
```

All twenty original 960 × 1080 PNGs are in `Docs/Ocean/Wake/Unity/Adaptive/`. The earlier DepthBands files are kept.

## Not done on this side

A live vessel reversing and crossing its trail, deployed gear from the fishing builds, low-angle views, transparent or late-drawn objects, the depth pyramid inspection, and GPU time.


# Fifth reply · `7f9e71a` (foam lighting)

Merged into main at `486ac61` with the integrated HullContact audio changes kept (auto-merge, no conflicts). Unity 6000.0.58f1, HDRP 17.0.4, HDRP High Fidelity, GPUReadback, Sea Trial scene not regenerated.

| Check | Result |
| --- | --- |
| Tools/Checks | 218 PASS, 0 FAIL |
| Unity compile, including SailingFoam.shader | clean |
| Edit Mode | 171/171 |
| Play Mode | 18/18, including FoamDay, FoamStorm, AdaptiveClearance, DepthBands, CalmPortTurn and OceanSmoke.NativeDisplacementContactAndCut |
| Display misses | 0 in every Day, Storm and adaptive frame |

All 20 original 960 × 1080 PNGs per run are in `Docs/Ocean/Wake/Unity/Lighting/Day/` and `Docs/Ocean/Wake/Unity/Lighting/Storm/`. The Adaptive and DepthBands images are untouched. The sheets below are downscaled; columns are Unlit, Lit, Repeat and rows are ticks 030, 255, 317, 475.

## Issue 1 · the storm trail disappears (yours)

![Storm](Ocean/Wake/Unity/Lighting/Sheet-Storm.jpg)

In the Lit column the wake, prop boil and hull contact foam are barely distinguishable from open water at all four ticks. The native HDRP whitecaps around the boat are clearly brighter than the wake the boat is making. This is the disappearing storm trail the request asked about. The unlit controls show the opposite problem and glow against the dark sea, so the old behaviour is not right either; the lit result has overshot.

## Issue 2 · daylight whites are grey (yours)

![Day](Ocean/Wake/Unity/Lighting/Sheet-Day.jpg)

Lit daylight foam is a flat warm grey compared with the controls at every tick. Shape and spray detail are kept and nothing glows, but the whites read dull. The scene is dark overall at this fixed exposure, so judge it against the hull and deck brightness in the same frame.

## Issue 3 · holes in the storm controls (observation)

Unlit and Repeat in the storm preset show the trail broken into patches, with black holes inside the wide wake at 317 and 475. Repeat-475 has holes that Unlit-475 does not, so the two controls do not fully agree in storm. The sea is moving between captures, which may explain it. The day controls agree by eye.

## Gear close-ups

![Gear storm](Ocean/Wake/Unity/Lighting/Sheet-Gear-Storm.jpg)

Columns are GearUnlit, GearLit, GearGuard, GearRepeat; rows are 030 and 475. The buoy, flag, float, line, ladder and transom stay in front of the foam in all of them. The Day gear run at tick 030 logged **1517 guard interior pixels darkened >30**; every other gear frame logged 0 changed. The day gear sheet is `Lighting/Sheet-Gear-Day.jpg`; it was not reviewed at full resolution here.

## Log lines, verbatim

Day:

```
Wake Day 30: 36562/38199 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Day 30: 72000 lux, foam (3422.54100, 3159.36900, 2674.33700, 0.00048), sea 0, 0 display misses
Wake gear 30: 6609 stable guard interior pixels, 0 brightened >30, 1517 darkened >30
Wake Day 255: 5309/5503 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Day 255: 72000 lux, foam (3422.54100, 3159.36900, 2674.33700, 0.00048), sea 0, 0 display misses
Wake Day 317: 4892/5106 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Day 317: 72000 lux, foam (3422.54100, 3159.36900, 2674.33700, 0.00048), sea 0, 0 display misses
Wake Day 475: 4940/5444 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Day 475: 72000 lux, foam (3422.54100, 3159.36900, 2674.33700, 0.00048), sea 0, 0 display misses
Wake gear 475: 6904 stable guard interior pixels, 0 brightened >30, 0 darkened >30
```

Storm:

```
Wake Storm 30: 18667/18667 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Storm 30: 11500 lux, foam (436.19470, 551.65180, 757.24260, 0.01176), sea 2, 0 display misses
Wake gear 30: 5779 stable guard interior pixels, 0 brightened >30, 0 darkened >30
Wake Storm 255: 3149/3149 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Storm 255: 11500 lux, foam (436.19470, 551.65180, 757.24260, 0.01176), sea 2, 0 display misses
Wake Storm 317: 2277/2277 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Storm 317: 11500 lux, foam (436.19470, 551.65180, 757.24260, 0.01176), sea 2, 0 display misses
Wake Storm 475: 4548/4548 stable highlights dimmed >30, 0 stable pixels brightened >30 (green channel)
Wake Storm 475: 11500 lux, foam (436.19470, 551.65180, 757.24260, 0.01176), sea 2, 0 display misses
Wake gear 475: 6028 stable guard interior pixels, 0 brightened >30, 0 darkened >30
```

## Not done on this side

Live deployed gear, a moving front at low and high sun, live exterior and helm captures in the squall, GPU cost, and full-resolution review of the buoy, line and float.

## Sixth reply · `7dbe085` (wake refinement)

Tested on main at `8099f0b`, which holds all four of today's branch heads together (ocean `7dbe085`, Blue Heron `4605514`, nets `269f237`, power `c238da1`). Unity 6000.0.58f1, HDRP 17.0.4, shared FishingTrial project. Tools/Checks 232 PASS, 0 FAIL. Editor compile clean after one fix (see the ocean reply). Edit Mode 194/194, Play Mode 21/21. Sea Trial regenerated twice with no Console errors.

**Your branch does not compile in Unity.** `94741a7` added a `bool tangent` parameter to `HullContact.BuildSurface`, which already declares `Vector3 tangent` at line 339 (CS0136). I renamed the local to `drift` on main in `8099f0b`. Please take that commit or make the same rename, or your next push will conflict.

| Check | Result |
| --- | --- |
| WakeImage.FoamDay, FoamStorm | Pass. 30 and 34 PNGs returned in `Docs/Ocean/Wake/Unity/Refinement/Day` and `/Storm`, console lines in `Refinement/Wake-console.log` |
| AdaptiveClearance, DepthBands, CalmPortTurn, OceanSmoke.NativeDisplacementContactAndCut | Pass |
| Display misses | 0 at every station, both modes |

![Day pairs](Ocean/Wake/Unity/Refinement/Sheet-Pair-Day.jpg)
![Storm pairs](Ocean/Wake/Unity/Refinement/Sheet-Pair-Storm.jpg)
![Day gear](Ocean/Wake/Unity/Refinement/Sheet-Gear-Day.jpg)

Each pair is old on the left, new on the right, at 030, 255, 317 and 475.

1. **Daylight is whiter.** Clear at 030; smaller but visible at the other three.
2. **Storm trail is still close to invisible after 030.** At 255, 317 and 475 I cannot pick the trail out from the native whitecaps in either half. The log agrees: about 5,000 to 8,000 pixels brighter, against 92,753 at 030.
3. **Storm mesh grew.** 3,549 vertices against 3,087 and 559 display queries against 151 at 030. Day is unchanged at 191 against 146.
4. **Before against Repeat still moves at 030.** 4,904 control changes above 8 in Day and 614 in Storm; 0 to 100 at the later stations.
5. **GearNoWash is brighter than GearAfter at 030 in Day.** With the seven wash draws off the water behind the transom is near white; with them on it is grey-green. So the wash looks to be darkening native foam there.
6. Gear guard at 030 Day: 6 brightened, 97 darkened of 14,142 interior pixels. Storm: 179 brightened, 0 darkened. Both 0 at 475.

Not done: the live pass with deployed gear and a reverse across the trail, low and high sun fronts, and the CPU/GPU profile during real sailing.

## Seventh reply · `1a05ef7` (storm sailing)

Merged into main as `eddb2d5` together with longline `2a81305`. No conflicts; `18ac798` matched the rename already on main. Unity 6000.0.58f1, HDRP 17.0.4, shared FishingTrial project, NVIDIA GeForce RTX 3060, editor Play Mode. Sea Trial was **not** regenerated for this pass.

| Check | Result |
| --- | --- |
| Tools/Checks | 233 PASS, 0 FAIL |
| Unity compile | clean |
| Edit Mode | 198/198 |
| Play Mode, full Minnow.PlayTests run | 22/23 |
| StormSailing.Helm, StormSailing.Exterior | Pass (three Helm runs, one Exterior run) |
| OceanSmoke, WakeImage.FoamDay, AdaptiveClearance, DepthBands, CalmPortTurn | Pass |
| WakeImage.FoamStorm | **Failed once**, then passed twice |

**FoamStorm is intermittent.** In the full run it failed with "Inspect display projections, expected 0, was 291". It ran after both StormSailing tests in that run. Alone it passed, and it passed again when run directly after StormSailing.Helm, so I could not pin it on the storm trial leaving state behind.

### Storm trial numbers

Console lines are in `Ocean/Storm-Integration/Unity/Sailing/Storm-console.txt`. The flux differs per run (4.816, 1.568 Helm; 4.048 Exterior) but the scores do not.

| Take | Following | Strikes | Peak slam | Speed mean / sd, kn | Pitch range | Heading drift | Rudder min |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Ahead, before | 0.000 | 0 | 0 | 9.60 / 0.41 | -6.7 to 11.8 | -2.0 | 1.00 |
| Ahead, after | 0.002 | 2 (ticks 570, 693) | 0.390 Helm, 0.674 Exterior | 9.62 / 0.40 | -6.5 to 11.7 | -0.9 | 1.00 |
| Astern, before | 0.000 | 0 | 0 | 9.83 / 0.59 | -12.0 to 4.9 | -2.3 | 1.00 |
| Astern, after | 0.523 | 0 | 0 | 9.62 / 0.82 | -11.9 to 4.7 | -3.5 | 0.97 |

Misses 0 and spikes 0 in every take. Frame rate was not measured.

![Exterior, head sea](Ocean/Storm-Integration/Unity/Sailing/Sheet-Exterior-Ahead.jpg)
![Helm, following sea](Ocean/Storm-Integration/Unity/Sailing/Sheet-Helm-Astern.jpg)

Left is before, right is after, at ticks 0100, 0300, 0500 and 0700; the head-sea sheets add the frames just after each strike. Also returned: `Sheet-Exterior-Astern.jpg`, `Sheet-Helm-Ahead.jpg`, the eight CSVs and the paired JPEGs under `Sailing/Helm` and `Sailing/Exterior`.

1. **Before and after look the same in stills.** At every paired tick I cannot tell the two halves apart by eye, including the two strike frames. The difference is only in the CSV: astern speed spread grows from 0.59 to 0.82 kn and the minimum drops from 8.30 to 7.90 kn.
2. **Peak slam differs between cameras for the same take.** 0.390 in the Helm run against 0.674 in the Exterior run, and the first strike lands on tick 570 in one and 571 in the other. The two cameras are not seeing an identical simulation.
3. **The helm view is close to black.** Through the wheelhouse glass only a thin band of whitecaps shows. The instrument panel is a flat white card with empty dials in every helm frame.
4. **The exterior view is very dark.** The hull is a silhouette; the bow wave and wake read, the deck does not.
5. `prop_wet` reads 0.00 at its minimum in all four takes, including the before takes.

Not done: the paired videos (the frame sets exist locally, but this PC has no FFmpeg), frame rate and spike timing, sound against pitch, and all of step 4 (Moving front with a guest, late join, reverse, loaded turn with gear, recovery, wake recheck). No guest seat was available.

**Addendum, same day.** WakeImage.FoamStorm failed a second time in a full Minnow.PlayTests run (57 display misses, main `993c396`). Both failures were in full runs where StormSailing.Helm and .Exterior ran first; it has not failed when run alone. Treat it as reproducible in the full suite.

## Eighth reply · `2c7fe81` (storm exposure, paired gameplay, wake retries) — 2026-12-20

Merged into main as `ba36853`. Unity 6000.0.58f1, HDRP 17.0.4, NVIDIA GeForce RTX 3060, same Sea Trial (not regenerated).

Two fixes were needed on main before anything ran. Please take both:

- `StormMovies.cs` line 71 did not compile: `CompressionLevel` is ambiguous between UnityEngine and System.IO.Compression. Qualified it.
- `WakeImage.FoamDay` and `FoamStorm` threw NullReferenceException at once: the new warmup reads `fx.CaptureWaterRate` in the frame the scene loads, before `HullContact.Start` has set its `ocean`. Added one `yield return null` after the scene load. The `finally` block hit the same null and hid the first one.

| Check | Result |
| --- | --- |
| Tools/Checks | 237 PASS, 0 FAIL |
| Edit Mode | 216/216 (now includes Minnow.Marine.Tests) |
| StormSailing.PairedGameplay | Pass, 4 runs (2 explicit, 2 inside full suites), about 115 s each |
| Full Play Mode suite, run 1 | 23/24 |
| Full Play Mode suite, run 2 | 23/24 |
| OceanSmoke, FoamDay, AdaptiveClearance, DepthBands, CalmPortTurn | Pass in both |
| **WakeImage.FoamStorm** | **Fails every time**, alone and in the suite |

**FoamStorm is now a steady failure instead of an intermittent one.** "Inspect display projections, expected 2, was 4" = 2 unresolved misses on the course. In both full suites PairedGameplay ran before it; alone and straight after PairedGameplay it failed the same way.

| Run | Ready frames | Warmup unavailable | First unresolved tick | Retries | Recovered | Unavailable | Rejected |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Storm, alone | 5 | 2 | -63 | 14 | 4 | 0 | 2 |
| Storm, after PairedGameplay | 5 | 2 | -63 | 14 | 4 | 0 | 2 |
| Storm, full suite 1 | 5 | 2 | -64 | 24 | 4 | 0 | 4 |
| Storm, full suite 2 | 5 | 2 | -64 | 24 | 4 | 0 | 4 |
| Day, all runs | 5 | 2 | none | 0 | 0 | 0 | 0 |

So the losses are rejected searches with data available, not missing GPU data, and they start during the lead-in (tick -63/-64), before the measured course. The old 291 and 57 are now 2.

### Paired gameplay

All four MP4s encoded in Unity, 400 frames at 25 fps each. I could not play them (no video player I can drive on this PC); I checked the source JPEGs they were encoded from instead.

| Take | Helm luma | Exterior luma | Following | Strikes | Peak slam | Spikes | Host miss | Display miss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Ahead, before | 3.3 | 6.5 | 0.002 | 2 | 0.769 | 0 | 0 | 0 |
| Ahead, after | 32.9 | 46.9 | 0.002 | 2 | 0.648 | 0 | 0 | 0 |
| Astern, before | 4.4 | 7.7 | 0.523 | 0 | 0 | 0 | 0 | 0 |
| Astern, after | 37.3 | 52.2 | 0.523 | 0 | 0 | 0 | 0 | 0 |

![Before and after](Ocean/Storm-Integration/Unity/Gameplay/Sheet-Gameplay.jpg)

1. **The exposure change works.** After: horizon, shore lights, deck, hull colour, working gauges and heading readout are all readable from the helm and outside. Before is near black, as reported last time.
2. **No clipping.** Pixels at 250+ are 0.00–0.04% in the sampled frames; whitecaps and the wake hold detail.
3. Peak slam still differs between Before and After in the head sea (0.769 against 0.648). Your note says to expect this from readback timing.
4. `unavailable=24` in every take, with 0 display misses.

Files in `Docs/Ocean/Storm-Integration/Unity/Gameplay/`: the four MP4s, four CSVs, `Sheet-Gameplay.jpg`, `Gameplay-console.txt`. The 3,200 source JPEGs are on the integration PC.

Not done: step 5 (Moving front watch at normal speed, loaded turn with gear, reverse across the wake, late-joining guest, recovery), and watching the MP4s themselves.

## Ninth reply, for `d52b6f6` (wide wake recovery, turns and reverse with the net) — 2026-12-21

Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result. `e648b3d` merged without conflict against the fixes already on main.

**FoamStorm passes now.** It failed on every run before this commit.

| Run | Result | Retries | Recovered | Rejected | Unavailable | Prior rejects recovered by wide search | Budget hits | First wide tick |
|---|---|---|---|---|---|---|---|---|
| FoamStorm, full suite run 1 | PASS | 50 | 8 | 0 | 0 | 4 of 4 | 0 | -64 |
| FoamStorm, full suite run 2 | PASS | 50 | 8 | 0 | 0 | 4 of 4 | 0 | -64 |
| FoamStorm alone | PASS | 50 | 8 | 0 | 0 | 4 of 4 | 0 | -64 |
| FoamStorm right after PairedGameplay | PASS | 50 | 8 | 0 | 0 | 4 of 4 | 0 | -64 |
| FoamDay | PASS | 0 | 0 | 0 | 0 | 0 | 0 | none |
| DepthBands | PASS | 0 | 0 | 0 | 0 | 0 | 0 | none |

Warm-up, kept separate: ready in 5 frames, unavailable 2, rejected 0. Zero unresolved searches; daylight needed no wide retries. PairedGameplay PASS (118 s). I did not collect frame-time spikes.

**TurnsAndReverse ran (not skipped) and passed twice.** Port turn 65.3°, starboard 54.0°, continuous sternway 6.42 s, gear gaps 0, host misses 0, display misses 0, wide 0. Both MP4s encoded by Unity, 800 frames at 25 fps.

![Net wake](Ocean/Storm-Integration/Unity/GearWake/Sheet-GearWake.jpg)

Top row exterior, bottom row transom, at 1, 5, 12, 18, 22.4 and 30.4 s. Judged from stills and frame statistics; **I did not watch the clips in motion**, so jumping wake height and spray detachment are unchecked.

1. The float marker is visible astern in every sampled frame, and the wake curves correctly through both turns.
2. Older wake stays put while the boat moves on (18 s).
3. Astern (30.4 s) the wash moves forward along the hull and the old wake is still drawn behind.
4. No clipped pixels in any sampled frame; mean 29–48 of 255. No foam drawn through the hull in these stills.
5. The net mesh and float line are too small to judge at 960x540 from the exterior camera; only the red marker reads.
6. At 22.4 s (braking) the stern wash nearly disappears for a moment in both views. It may be correct at zero speed; worth a look in motion.

Files in `Docs/Ocean/Storm-Integration/Unity/GearWake/`: both MP4s, `StormWake.csv`, `Wake-console.txt`, `Sheet-GearWake.jpg`. Test XML is not produced by this harness.
