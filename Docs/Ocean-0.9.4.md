# Tin Minnow 0.9.4 | Ocean and vessel physics

Branch `feature/0.9.4-ocean` starts at integrated main `7ad96af66b6cd133ce7b7f4d87fa047f612df93b`. Target Unity 6000.0 LTS HDRP 17.0.x on Windows. Use matching builds on all PCs. The standalone ocean branch uses protocol 15. Preserve the current integrated protocol for net testing. CFY4 and packet sizes are unchanged. This is an isolated integration candidate.

## Water color and storm clearing

Wave heights are unchanged, so boats float and handle as before in steady weather. In presets and drills the swell now takes longer to drop after a storm.

**Water.** HDRP's default scattering returned about 1% of the light and no red, so the sea was close to black anywhere it did not mirror the sky. `Sailing.asset` gets these fields at their defaults without regenerating the scene:

| Field in `OceanSettings` | Default | What it does |
| --- | --- | --- |
| `waterColor` | .045, .16, .175 | Color of light coming back out of the water. |
| `waterGlow` | .30, .75, .80 | How much of it shows everywhere (x), on high water (y) and on steep crests (z). |
| `foamShare` | .65 | Share of whitecaps drawn in a full storm. Calm and middle seas keep all of theirs by day. At night `Whitecaps` takes away as much as a calm sea has, because under lamps it looked like pale animals. |
| `glassCut` | .018 | Roughness added to the surface so it mirrors less like glass. |
| `settleSeconds` | 12 | Seconds for the swell to fall one sea state after the wind drops. Shelter from land still uses `blendSeconds`. |
| `lightSeconds` | 6 | Seconds for sun, sky, fog and exposure to reach a new weather. |

**Clearing.** Three things jumped. The sky changed type in one frame when a squall was about a quarter over the boat. Reflections and ambient light refreshed every 8 seconds. Weather picked in the F1 tools, or a drill that ended, set the light at once.

- `Ocean.Front(amount, cut)`: `amount` is storm strength 0 to 1, or below 0 for the plain weather. `cut` true shows it at once, for tests and captures. Play passes false, which eases.
- `Ocean.light`, `gap`, `tint`, `tintGap`, `fade`: the light the weather asks for, how far the screen was from it at the last jump, the same pair for the sun's color, and the share of the gap still showing.
- `Ocean.Settle()`: shows the sea that is asked for at once. The host calls it when a practice reset, a recovery scene or a trip starts and when a recovery scene ends. Guests call it on the matching new epoch or end, so no storm swell is left over and all boats ride the same water.
- `StormLight.Cover(sky)`: how much cloud hides the open sky. `StormLight.SkyLift(sky, sunY)`: EV added to the daylight sky.
- `StormLight.Steady(value)`: rounds the sky's EV to steps of .02, because HDRP computes the sky's tables again for each new exposure. Under cloud with a low sun, `SkyLift` changed every frame for the first and last 287 seconds of a day. On an RTX 3060, frames at the quay then took 25 ms instead of 17. That this is the cause has yet to be tested in Unity.
- `StormLight.Middle`: the middle weather's sun as a storm strength (.69). The camera now opens up about one stop for it. Before, it got none, so the middle weather looked darker than the storm.
- `InletView.skySeconds`: the time of day the sun, sky and air show. A recovery scene holds it, and the sky and reflections keep following the weather. Before, they stood still in those scenes until the 8 second refresh, so the water changed color in one frame.
- `Low` in `InletAir.shader` and `BellAir.shader`: the lowest clouds, as the sine of the angle above the horizon (.04, or 2.3 degrees). The band under it repeated one row of clouds, which drew thin vertical streaks.
- `InletDaylight.seenLight`, `seenAt`, `drawnLight`, `nextDraw`: the sky's brightness in stops (sky EV plus log2 of the sun's lux) at the last call, when it last changed, the brightness the reflections were last asked to match, and the earliest time to ask again. Reflections refresh after each .07 stops, at most ten times a second, and once more when the sky settles.

**The storm wave.** The big wave that rolls at the boat was a row of 26 stretched white spheres. It is now one crooked breaking crest. `StrikeWave` works out its shape and `StrikeWaveView` draws it with the boat's own foam and water decals. It is only drawn: buoyancy, the hit and its timing are unchanged. [Now and new](Ocean/WaterColor/Storm-wave.jpg), drawn outside Unity.

| In `StrikeWave` | Value | What it does |
| --- | --- | --- |
| `Reach` | 24 m | Distance from the boat where the wave first shows and where it is gone. |
| `Peak` | 1.15 m | Height it lifts the drawn water at full strength. |
| `Swells`, `Deep` | 9, 9 m | Lifted patches along the crest, and their size across it. |
| `Rows`, `Foams`, `Lips` | 61, 21, 9 | Foam rows along the crest, points across the white water and points across the falling lip. |
| `Readings` | 21 | Rows that read the sea's height, in `behind` and `before` the crest. Straight lines join them. |
| `Above` | .1 m | Height of the foam over the water, so the curved wave does not poke through the flat pieces. |
| `Water`, `White`, `Lip`, `Valid` | | The lifted patches, the two foam sheets, and which rows have a known sea height. |

- `Step(hull, beam, stem, stern, offset, way, size, clock, sea)`: the boat and its size, metres from the boat to the crest, the direction it rolls (1 is +X), its strength, the time and the drawn sea.
- Inside `Step`, `strength` fades the ends, `torn` makes parts of the crest break harder, and `Clear` is the distance from the hull, so the wave gives way around the boat and stays off the deck.
- `StrikeWaveView.shown` eases the wave in and out over a second when it starts or stops close to the boat. `Offset` and `Way` hold where it was while it fades. A moving storm sends one wave: after the hit it rolls on by itself at 9 m/s until it is gone. `HullContact.Lifts` is how many decals the boat's own waves may use.

**Rescue scenes.** Sinking, the tow home and the late return used the same white spheres as foam. `ReturnFoam` now lays strips of the boat's own foam on the water, and `ReturnFoamView` draws them.

- `Strips`, `Rows`, `Across` (6, 12, 5): two arms and one strip astern for the boat and again for the tug, rows along a strip, and points in a row. `Points` are the foam's corners and `Valid` says which rows are drawn.
- `Step(shot, beam, stem, stern, sea)`: the scene now, the boat's real size at the waterline, and the drawn sea. Sinking draws both sides, and `under` closes the foam over her as she goes down. `Side` is the hull's real half width, from `TowLaunch.Side`, and `Ahead` turns the strips with each hull. A late return draws no wake for the tug, which is hidden.
- `HullContact.LightFoam()` is public, because these scenes do not run the boat's own wake, which used to be the only thing matching the foam to the light.
- `Ocean.Skylight` is the share of the day's skylight that is left: 1 by day, and 500/72,000 on a night trip, the moon's light against the sun's. `LightFoam` gives it to `FoamRadiance` as `night`, so the wake is dim at night. `HullContact.SmokeLight` is the same light without that share, for the cigarettes and the engine's backfire.
- `ShipView.crest` is down to one hidden sphere. Its paint is still used for swimmers' spray.

**Check the rescue scenes in Unity** with F2, Shift+F2 and Ctrl+F2 on all three boats: foam touches the hull and does not show inside it, and its brightness fits the light.

**Check the storm wave in Unity** with F4 (Drill), from the deck and from outside, on all three boats: no spheres, no foam on the deck, no gap between foam and water, and the wake still draws while it passes.

**Check in Unity.** Compare calm, swell and storm at midday and near sunset. Switch Storm to Calm in F1, and sail out of a moving storm: nothing may jump. Start a sinking (F2) while a storm clears, and watch the late return for 10 seconds: the water may only ease. Calm must look brightest, then swell, then storm, and the horizon must show no upright streaks. Look at a storm near sunset, because `SkyLift` was worked out from typical daylight figures and not measured. Compare frame time during a clearing, because the reflections refresh more often then.

## Current Unity request | Braking wash, close views and six players

Apply the change following `879ca97` to the integrated project with commercial net practice and the latest SeaTrial controls. Keep the integrated protocol, audio, HUD and ship changes. Use the [ninth reply](Integration-Reply-0.9.4-ocean.md) and original GearWake as the baseline. Keep all earlier recordings intact. Return evidence under `Docs/Ocean/Storm-Integration/Unity/GearWake-Braking/` and append the tested revisions, hardware, Unity/HDRP versions, results and any missing runs to the integration reply.

### What changed

At 22.4 s the old CSV shows 1.604 kn ahead with signed wash −0.550. Reverse thrust moved the four prop footprints outboard while the speed-driven trail faded. At low speed a submerged reversing prop now divides part of that foam between the corners and a short central boil. It adds at most one display projection, no displacement decal, and fades away by 1.8 m/s astern. Forces, steering, audio, water search limits and network messages are unchanged. The new CSV field `brake_foam` measures the central patch before depth testing. It cannot prove visibility or occlusion.

### Checked locally

Run `dotnet run -c Release --project Tools/Checks` and `dotnet run -c Release --project Tools/Ocean/StormCheck` from the repo root. The ocean branch lacks NetGear and skips the six-seat portion. On a local copy of integrated `9e04907` with this patch, the portable suite printed 237 PASS lines. The pre-fix patch geometry failed the new braking assertion at 25 Hz. Updated tests cover 25, 50, 60 and 120 Hz, dry and missing prop samples, reset and spray strip attachment on both sides under roll.

The original track replay on flat water produced center foam at all 82 low-speed steps with strong reverse wash. In a separate prescribed course with Watch and NetGear, the sixth seat joined at impact (38.80 s), one strike occurred, 14.51 m remained deployed, and reset cleared the net and retained the crew. These checks use no Unity renderer, network transport or PhysX.

### Unity playback and camera checks

1. Run Edit Mode and Play Mode twice, with graphics. Repeat FoamStorm alone and following PairedGameplay. Include FoamDay, DepthBands, AdaptiveClearance, CalmPortTurn and gear occlusion. Report unavailable, rejected, recovered and budget-limited samples separately from warm-up. Require zero unresolved queries. Keep failed logs and captures.
2. Explicitly run both StormSailing tests below. They each capture a single host with the actual net and scripted winch operator. Within each pair, frame n matches step 2n of that pair's CSV. The two pairs run separately. Compare heading, speed and tick before pairing frames across runs.

| Test | Return continuous 32 s, 25 fps clips | Telemetry |
| --- | --- | --- |
| TurnsAndReverse | StormWake-Exterior.mp4 and StormWake-Transom.mp4 | StormWake.csv |
| CaptainAndDeckhand | CrewWake-Captain.mp4 and CrewWake-Deckhand.mp4 | CrewWake.csv |

3. Check both turns, then watch 19.5–26 s in motion and scrub 22.4 s (frame 560) through zero speed. Compare the unchanged wide camera against the baseline. Check both corners and the center as sternway builds. Reject a hard switch, a bright stationary patch after reversal, foam on top of solid floats or hull, detached spray or an abrupt height jump. Check spray roots during peak roll. Include full-size paired stills at peak turn, braking and sustained reverse. If the line or mesh is too small or hidden, mark it unresolved and return a closer angle. Do not treat an active mesh as visual proof.

### Live crew and performance

1. Use matching standalone builds. In practice choose **Host net rig** and **Join net rig**. Start with a host and one guest, then a host and five guests. Use separate machines for acceptance. Label local clients sharing a PC as a load test. Keep scripted mates off. Run clean first, then repeat with 100 ms measured round trip and 2% loss each direction.
2. Run **Moving front** at normal speed outside sheltered water. Film the captain steering toward the front and a real deckhand operating the winch. Keep the net out through a loaded turn and reverse. Include the exterior bow impact and close transom. Match water clock, vessel pose, gear, rain, blade motion and wake history by host tick. In a second pass start with five, join the sixth at peak weather and verify no duplicate strike or replayed crash. Exercise overboard rescue and reboarding, then a separate F2 tow during the storm. Check for stale wake, net, spray, glass and sounds across the epoch cut. Log any conflicting ownership, trap or forced reset.
3. Profile separately from filming. Follow the [0.9.9 targets on main](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/main/Docs/Minnow-0.9.9-Performance-Targets.md). Launch each normal player with `-stormProfile` alone for measurement. Enable Frame Timing Stats when building. Avoid `-vesselRun`, which drives a different trial. Once all six are present the observer waits 30 s then records 60 s. A crew drop restarts the window. Use a fresh launch for each view. Keep the rig loaded and hold heavy weather over the measuring window. Report partial weather coverage explicitly.
4. Return each player's `MinnowProfiles/Storm-*.csv` from persistent data and the Player log. Label host, guest, view, role and hardware. Report average FPS, p95/p99, frames over 50 ms and actual time in storm. Zero CPU/GPU timings mean unavailable. Inspect weather and sea columns before classifying a run. At 1080p investigate heavy-storm average below 50 FPS, p95 over 25 ms, p99 over 33.3 ms or repeated spikes. Compare to the same route and quality on the previous build. Use a separate development profiler pass for wake, spray and windshield costs. Do not use fixed-step movie capture for timing.

## Previous request | Storm wake and deployed net

Apply the **wake commit immediately after `e648b3d`** on this branch to the integrated tree containing the eighth [Unity reply](Integration-Reply-0.9.4-ocean.md) and commercial net practice. `e648b3d` brings the two existing Unity compilation and startup fixes back to the feature branch. Skip it on integrated builds that already contain them. The independent helm lighting commit `e3197f1` stays separate. Preserve the integrated audio, helm, network, HUD and ship changes.

### Reproduce the rejected searches

1. In Unity 6000.0.58f1 with HDRP 17.0.4, use High Fidelity, GPU readback and the generated Sea Trial. Keep the current tuned water, storm exposure, foam assets, capture seed and clock. Run the portable checks and Edit Mode suite.
2. Run **WakeImage.FoamStorm** alone and immediately after **StormSailing.PairedGameplay**. Run the complete Play Mode suite twice. Include FoamDay, CalmPortTurn, AdaptiveClearance, DepthBands and the existing gear occlusion checks. Preserve the old gameplay videos.
3. Return first wide retry and first missed tick, rejected and unavailable samples, retries, recoveries, budget hits and frame time spikes for each run. Keep warmup separate. Require **zero unresolved searches across ticks −625 through 499**, including the old −64/−63 failures. Daylight should need no wider retries. If a failure remains, send the first target, clock, local and final errors and the console log. Leave the threshold and lead-in intact.

### Return two synced gameplay videos

Run **Minnow.StormSailing.TurnsAndReverse** explicitly in graphics-enabled Play Mode on the integrated project. A skip means the net or graphics dependency is missing and the capture is still outstanding. This is a practice host with a scripted mate and the commercial winch, net solver, floats and mesh. It does not certify network play. The test sets the initial conditions once, then uses live controls and vessel physics for the entire course. Allow six seconds for payout before recording.

| Video time | Maneuver | Inspect |
| --- | --- | --- |
| 0–2 s | Straight with the net deployed | Visible float line and steady stern wash |
| 2–8 s | Port turn | Curved inner trail and port roller clearance |
| 8–16 s | Starboard turn | Crossing foam, marker, mesh and wake continuity |
| 16–19.5 s | Straighten | Older wake stays in place as the boat moves |
| 19.5–32 s | Brake through neutral and back down | Reverse jet, wash direction change, net and transom occlusion |

The Console prints the temporary GearWake folder. Return the following under `Docs/Ocean/Storm-Integration/Unity/GearWake/` with the tested commits, XML, logs and next integration reply. Keep failed captures for review.

- `StormWake-Exterior.mp4` and `StormWake-Transom.mp4`, 960 × 540, 800 frames each at 25 fps. If the encoder fails, return both numbered JPEG archives.
- `StormWake.csv` with 50 Hz host data including payout. Video frame n corresponds to step 2n after payout.
- Inspect both clips in motion for dark gaps, jumping wake height, overly bright foam, spray detachment, and foam drawn through solid hull, floats or gear. Report timestamps and paired stills at maximum turn and during sternway. A live mesh alone cannot establish correct occlusion.

Require both turns over 12 degrees, at least 5 m of deployed net with three or more nodes and an active mesh throughout recording, zero host and display misses, and at least 1.5 continuous seconds moving astern faster than 1 m/s with reverse throttle, negative wash and retained wake stations.

### Change and local evidence

The original display search and five local retries run first. Only unresolved searches with native data available try two staggered rings around the best native candidate. The target stays fixed. Each retry must return a fresh native height within the existing limits of 0.35 m horizontal error and 20 m absolute height, both exclusive. The extra work is capped at 16 starts for each of 12 queries per frame. Unresolved queries still count as misses. Host sampling, forces and visual materials are unchanged.

On four synthetic displacement fields of 8,192 queries each, the two folded cases went from 5 and 215 unresolved points to zero. Flat and gentle fields needed zero extra calls. A separate eight-heading exercise using the integrated Watch and NetGear with reduced vessel dynamics and translational net reaction kept about 14.5 m out. Port turns measured 52–71 degrees, starboard 80–92 degrees and sustained sternway 6.84–7.96 seconds. The simplified vessel omits the off-centre torque from net reaction. Unity must still verify HDRP, PhysX and visible results.

## Storm lighting, paired gameplay and wake regression | Previous Unity request

Apply the ocean commit after `dc9608c`. Run **StormSailing.PairedGameplay** and the full-suite wake checks in the [current integration handoff](Ocean/Storm-Sailing.md). Return the four gameplay videos, telemetry and repeated wake results under `Docs/Ocean/Storm-Integration/Unity/Gameplay/`. Keep [the seventh reply](Integration-Reply-0.9.4-ocean.md) and the original stills intact.

## Wake refinement | Previous Unity request

Apply the two ocean commits after `7557daa` in order, starting with `94741a7`, to the integrated tree containing `486ac61`. Preserve the integrated HullContact sound and listener code. The [fifth reply](Integration-Reply-0.9.4-ocean.md) and the original Lighting images are the baseline. Keep their files intact. Use the existing Sea Trial, High Fidelity, GPUReadback and fixed EV 12.6.

1. Run **WakeImage.FoamDay** and **WakeImage.FoamStorm** in Play Mode in the Editor with graphics. Return the complete logged folders on the ocean branch under `Docs/Ocean/Wake/Unity/Refinement/Day/` and `Docs/Ocean/Wake/Unity/Refinement/Storm/`. Include Unity and HDRP versions and the Wake console log. Return partial images and errors on failure. Day produces 30 PNGs, Storm 34.
2. **Pair** shows the last shipped lighting and tangent mesh on the left and the revised production material and mesh on the right. Return 030 cruise, 255 port turn, 317 late turn and 475 neutral. Include **GearPair** at 030 and 475. Each half is a 960 × 1080 capture. Keep the original **Before**, **After**, **Repeat** and gear PNGs. The controls use the previous lit model, not the original glowing shader.
3. Time scale and the water clock pause while the readback settles. Compare Before and Repeat first. Report control changes, any remaining jumps in wave position or stale frames, and display misses. The storm **LightOnly** shot uses the new light with the old tangent mesh. Compare it to After for gaps at 317 and 475. Confirm white foam in daylight, a visible trail near the brightness of native whitecaps during the storm, and no illuminated ribbon through the fog.
4. Check **GearBefore**, **GearAfter** and **GearRepeat** at full size for the buoy waterline, float tip, line, ladder and transom. **GearGuard** shows rejected fragments in magenta. **GearNoWash** and **GearNoWashRepeat** suppress the three history strips and the four prop boils. Native foam and the rest of the contact mesh stay visible. Compare both controls against GearAfter to isolate those seven draws. Report changes or missing coverage. Check thin edges separately. The fixtures use posed gear. Also run a live pass with deployed gear, reverse across the trail and capture the exterior and helm during a moving front at low and high sun.
5. Run **WakeImage.AdaptiveClearance**, **WakeImage.DepthBands**, **WakeImage.CalmPortTurn** and **OceanSmoke.NativeDisplacementContactAndCut**. Profile CPU projection count, HullContact time and GPU time during actual sailing. Exclude the Editor comparison mesh, PNG readbacks and writes. Report extra cost in rough water.

### Scope and local evidence

The overlay responds to sun and diffuse skylight separately. At 37° elevation its scene-linear luminance goes from 3,180 to 4,306 in daylight and 542 to 1,159 in storm. The latter is about 27% of the new clear value before fog and camera processing. The weather sky exposure is a proxy for overcast. Native water, exposure, the 8–16 cm sea depth allowance, gameplay and network state are unchanged.

The opaque depth comparison now accounts for mesh lift. Along the viewing ray it tests 4.5 cm lower for history and 10 cm lower for the prop boils, capped at 22 cm of ray distance. The rendered depth against water is unchanged. The editor control retains the old guard. Verify the lower buoy edge and the thin fishing line without creating a halo or clipping open water. In particular confirm the HDRP depth texture still represents opaque geometry at this pass.

The additional queries use the display channel only. Calm water retains three vertices per row and no extra queries. As the sea builds, two shoulder samples support each row. Long spans over 3 m receive a middle row. Extra fitting fades between ages 12 and 18 s. A failed shoulder query keeps the local tangent. A failed station still breaks the strip.

The portable suite passed including 1,152 reduced sea cases and 32 drive comparisons. Over 6,144 synthetic cross-swell samples, mean vertical error went from 0.379 to 0.112 m and points more than 16 cm submerged fell from 1,340 to 560. Those counts measure geometry on a sine wave, not missing pixels in Unity. Shader stages passed isolated compilation and SPIR-V validation with stubbed HDRP inputs. Native captures and performance remain open.

## Foam lighting | Previous Unity capture request

Start with the integrated adaptive wake from [the latest reply](Integration-Reply-0.9.4-ocean.md). Apply the lighting commit as a patch. Keep the integrated HullContact audio changes. No scene or pipeline changes are needed. Leave the earlier Adaptive and DepthBands images intact.

The overlay used nearly white RGB at every light level. It now reads the sun's current intensity, color and elevation plus the weather sky exposure. The foam palette modulates that light, HDRP applies camera exposure through its shader multiplier, and fog reduces the contrast against the rendered water with distance. This covers the wake, prop boils, bow contact, spray and overwash. Native HDRP Water and foam, depth clearance, simulation, weather, audio and fishing are unchanged. Sky fill and distance fog are approximations for the Sea Trial volume. Local shadows and volumetric light shafts are outside this change.

1. Run **WakeImage.FoamDay** and **WakeImage.FoamStorm** as Play Mode tests in the Editor with graphics and the same Sea Trial, HDRP High Fidelity, GPUReadback and fixed exposure. Copy the logged folders to `Docs/Ocean/Wake/Unity/Lighting/Day/` and `Docs/Ocean/Wake/Unity/Lighting/Storm/` on the ocean branch. Return all **20 original PNGs per run** plus the Wake logs and Unity/HDRP versions. Send partial results and errors if a run fails.
2. Compare **Unlit**, **Lit**, **Repeat** at 030 cruise, 255 and 317 in the turn, and 475 in neutral. Compare within each preset. The unlit controls bypass only the new light and fog factors. All three use the same adaptive depth and opaque guard. Check for persistent glow, lost spray detail, dull or muddy daylight whites and a disappearing storm trail. Compare native whitecaps to the spray and wake. Confirm the two controls agree. Highlight counts are screen-space clues and include unrelated surfaces.
3. Check **GearUnlit**, **GearLit**, **GearGuard** and **GearRepeat** at 030 and 475. Review the buoy, fine line, float and transom at full resolution. Report any changed guard interiors or zero coverage. Check live deployed gear separately. Test the approach and departure of a moving front at low and high sun. Look for abrupt brightness jumps, trails visible through fog and low-angle leaks. Include a live exterior and helm capture in the squall and note GPU cost if available.
4. Also run **WakeImage.AdaptiveClearance** and **OceanSmoke.NativeDisplacementContactAndCut**. Keep regression captures separate. Share any projection misses with the frame and preset.

Local checks passed for the portable suite including 1,152 sea runs and 32 drive comparisons. At a 37° sun angle the model predicts storm foam luminance at 17% of clear before exposure and fog. The 100-step front test checks a continuous decrease. The shader was compiled offline with HDRP inputs stubbed. Unity compilation and the final appearance still need verification.

## Adaptive stern wake | Previous capture request

Use the combined tree that includes `cf4d9cd` and the [third integration reply](Integration-Reply-0.9.4-ocean.md). Apply SailingFoam.shader and WakeImage.cs together. Reuse the same generated Sea Trial, HDRP High Fidelity and GPUReadback. No scene regeneration, profile, physics, network, vessel or gear changes are required. The normal material now uses the adaptive correction. The earlier fixed 8 cm trial is still available in DepthBands.

1. Run **Minnow.PlayTests.WakeImage.AdaptiveClearance** in the open Editor with graphics. Return all **20 original 960 × 1080 PNGs** from the logged MinnowWake directory to `Docs/Ocean/Wake/Unity/Adaptive/` on this branch with the Wake console lines, Unity and HDRP versions, and any warnings. Keep the previous DepthBands files. Please return the captures even if the trial fails visual review.
2. Compare **Exterior** (original), **Adaptive** (new normal material) and **Repeat** (original again) at **030** cruise, **255** in the port turn, **317** later in the turn and **475** in neutral. These are the previous camera and path. Check that controls match. Look for remaining holes, detached edges, foam on the transom and bright overlaps. Preserve dark water between lanes.
3. At 030 and 475 there are also **GearBefore**, **GearAdaptive**, **GearGuard** and **GearRepeat** close-ups with copies of the actual practice pot buoy, fishing float and line across the center wake. They are posed test objects. Inspect the ladder, hull stripe, buoy edges, float tip and line at full resolution. GearGuard marks in magenta the fragments that would have passed shifted depth but are blocked by the original opaque depth. This overlay is diagnostic only. Compare the same pixels in the other three shots. A zero sample count is inconclusive, not a pass. Check narrow lines by eye even if the interior check is clean.
4. Confirm with **WakeImage.CalmPortTurn** and **OceanSmoke.NativeDisplacementContactAndCut**. Check an actual vessel reversing and crossing its trail, plus deployed gear from the integrated fishing builds. Include low and overhead angles. Transparent or late-drawn objects that do not contribute opaque depth need separate inspection. If any leaks occur, record frame and camera, then inspect the depth pyramid and ForwardOnly draw at that pixel. Report GPU time and material errors.

### Implementation and local checks

The three historical wake strips widen and use progressively farther-spaced rows. The depth allowance ramps in over the first 0.02–0.16 seconds. It then grows smoothly from 8 cm to 16 cm between ages 0.30 and 2 seconds. It fades at grazing angles, is capped at 24 cm along the ray and is disabled within 1 m of the camera. Only projected Z changes. The hardware depth test stays enabled. Where a solid is present, ties within eight 24-bit depth steps favor that solid. This keeps rounding differences at the intersection from drawing isolated bright pixels. The original projected depth also has to pass against HDRP's opaque depth pyramid, read with LoadCameraDepth. The short prop footprints, bow, spray, water surface and shared samplers are unchanged.

The isolated shader test used the same 12 kn mesh and 32 phases per ripple setting as the earlier offline experiment. These percentages measure missed triangle coverage including feathered edges. They do not measure the number of visible holes in Unity.

| Synthetic ripples | Original | Fixed 8 cm | Adaptive |
| --- | ---: | ---: | ---: |
| Half amplitude | 1.89% | 0.011% | 0.004% |
| Reference | 18.26% | 0.445% | 0.142% |
| 1.5× amplitude | 27.76% | 3.312% | 0.861% |

Flat-surface control images matched. A rectangular plate, a disk and two thin diagonal lines placed 1, 5, 10, 15 and 19 cm in front of the wake had zero changed foreground pixels in the guarded test. Both depth conventions passed isolated HLSL compilation and SPIR-V validation. Tools/Checks matched the previous run. An additional offline replay used the same four cameras and two close-ups with the Tin Minnow mesh, the C# trail and dimension-matched gear approximations. Early tests showed isolated changes at nearly equal depths. After the tolerance adjustment, switching only the depth shift on and off with the opaque guard active changed zero visible foreground samples above 0.003 per linear color channel across those six views. Native Editor import, gear captures and in-game validation are pending.

## Previous stern wake investigation | Fixed 8 cm diagnostic

Compare the original [cruise frame](Ocean/Wake/Unity/Exterior-030.png) and [second run](Ocean/Wake/Unity/Exterior-030-60f4688.png). The dark islands move. Both runs passed the display miss assertion. A sample near (330,940) from the top left of the original frame has median RGB (0,10,6), very close to open water. The trail shader has a positive teal color floor and the center jet has an opacity floor where density is high. Water showing through is the leading explanation. The editor captures alone cannot distinguish depth rejection, a gap in mesh coverage and a later draw.

HullContact.Show samples one height and normal per station per lane. Its tangent plane sits 42 mm above that point. The outer vertices can be metres away. TrialBuilder sets cpuEvaluateRipples to false, Ocean enables visible ripples and the display projection excludes deformation. Check the active waterScriptInteractionsMode before attributing any residual to CPU sampling. The mesh can cross the visible surface even with zero projection misses. Do not change the shared water simulation or the buoyancy sampler for this test.

### Run in the Editor on the combined scene

1. Take WakeImage.cs and SailingFoam.shader together. Leave the current scene and Sailing settings in place. The extra shader variant is enabled only on a temporary material by **Minnow.PlayTests.WakeImage.DepthBands**. The production path is unchanged. Run that test in an open Editor with graphics. Use the logged MinnowWake folder. Record Unity, HDRP, resolution, active water script interactions mode and any errors.
2. Return the four PNGs per tick for 030, 255, 317 and 475 plus the Wake log lines. **Exterior** is normal. **Trial08** tests up to 8 cm of extra vertical clearance by changing projected depth only. **Depth** compares all five copies of the identical trail geometry against one depth buffer in one draw. **Repeat** restores normal rendering. The test pauses scaled time between captures. Check that the controls match before comparing the other images. Rendering history or late readbacks can shift the water.
3. Inspect the interior of the center and outer lanes away from hull, gear and land. The diagnostic covers the full mesh including intentionally transparent edges. A color in the mask indicates the smallest tested depth allowance at which any trail triangle at that pixel passes. The allowance fades near the transom and at grazing angles, with a 24 cm limit along the ray.

| Depth image | Interpretation |
| --- | --- |
| Cyan | Passes at normal depth. If dark, inspect foam alpha and later draws. |
| Yellow | First passes at up to 4 cm extra. |
| Orange | First passes at up to 8 cm extra. |
| Purple | Needs the 16 cm trial. |
| Red | Only the footprint reference passed. This can include legitimate foreground occlusion. |
| No diagnostic tint | No trail triangle there. Check strip joins, winding and projection misses. |

4. A patch that stays dark in both controls, aligns with yellow or orange and fills in Trial08 demonstrates depth rejection. Check pixel history to identify which draw wrote the occluding depth. The log counts approximate yellow/orange pixels dark in both controls and how many brightened. Its thresholds assume these captures' exposure. Do not use them for automatic visual sign-off. If the mask is cyan across the hole, inspect ForwardOnly and the subsequent transparent draws. Check the trial against gear and the stern before choosing a shipping adjustment. Keep normal depth testing enabled.
5. Rerun **ContactImages.Exterior** and **ContactImages.Helm**. Return 070, 150 and 540 as well as the bow spray comparison requested below. The integrated fixture disables SeaTrial before InletView.Show moves its staged animals off the origin. InletArt.Animals places a Minke and Downwind spout there. The fin tip (0,3.042,-1.872) projects to pixel (388,293) in 070 and the nose projects to (53,387) in 150. Both match the reported intrusions. The test now temporarily hides only those unplaced wildlife roots and restores them on exit. No changes to live scenery, vessel position or instruments. This is separate from the wake at Z above 200 m.

### Offline control

![Stern wake depth experiment](Ocean/Wake/DepthTrial.jpg)

The experiment used the 12 kn course mesh at tick 274, the project textures and compiled vertex and fragment functions with a replacement projection wrapper, a flat sampled surface and synthetic depth. A top-down perspective camera at 18 m recorded 640 × 800 pixels. Four waves had amplitudes of 47, 29, 22 and 13 mm. The measure is the rejected fraction of the projected triangle footprint, including feathered edges. These are not Unity measurements or estimates of the percentage of visible foam lost in game.

| Ripple amplitudes | Original rejection | With up to 8 cm extra |
| --- | ---: | ---: |
| Flat control | 0% | 0% |
| Half | 1.89% | 0.01% |
| As specified | 18.26% | 0.44% |
| 1.5 times | 27.76% | 3.31% |

Each nonzero case used 32 phases. The flat images matched exactly. The HLSL stages compiled and passed SPIR-V validation with and without the test keyword. The C# files passed syntax checks and Tools/Checks output matched the previous run. Native Unity compilation, the depth capture and the final choice of clearance are pending.

## Bow spray attachment | Unity retest

Compare to `60f4688`. The [integration reply](Integration-Reply-0.9.4-ocean.md) at `7069ef4` covers the earlier wake only. Keep its captures and the integrated audio work. Apply both the contact pass and the attachment revision if coming from `93ffef0`. Use the existing scene, rig, HDRP Water and materials. No new dependencies, controls, network data, physics changes or scene regeneration.

[Low starboard close-up, frame 227](Ocean/Contact/Attached.jpg) · [Helm through the starboard window, frame 350](Ocean/Contact/SheetHelm.jpg)

These are offline model comparisons with the previous version on the left or top. They use the boat mesh, matched poses, C# contact and spray data and compiled foam fragment functions. Synthetic waves, depth, lighting and glass differ from HDRP. The editor still needs to confirm that the crest meets the visible plating.

- The previous broad airborne sprites could move away from the hull as a unit. The new sheet shares two positions at each rib with the bow crest, which builds closer to the plate. Its outer edge curls aft. Moving spray starts on a valid edge of the sheet. A stationary impact can still splash at the sampled bow waterline. Lost projections interrupt the mesh. The atlas now textures the thinning edge.
- Packets split into 16 small droplets that start together and separate under their own launch velocities, shared gravity and wind. Short streaks use projected velocity relative to the vessel. The storm sheet, glass, wipers, prop drive, persistent track and host sampling contract are unchanged.
- Run `Minnow.PlayTests.ContactImages.Exterior` and `.Helm` on both builds with wake, displacement and spray enabled. Return 227 and 274 at cruise and 350 and 398 in the turn. Include 2–3 seconds of motion at the low camera if possible. Inspect the visible seam against the red stripe, especially when rolling out of the water. Watch for a floating wall of foam, droplets from a dry shoulder, a cut through the base or spray visible inside the cabin. The helm should see intermittent individual drops beyond the side glass.
- The additional quads need profiling. The 625-frame course peaked at 224/256 source slots, 51 packets and 987 drawn droplets. The cruise mean was 586 small quads versus 122 mixed quads before. The old large translucent cards are gone. Compare CPU mesh upload, GPU overdraw and allocations in the same warmed shots. No additional display projections are needed. The F3 source counter is not the rendered quad count.

### Portable verification

`dotnet run --project Tools/Checks -c Release` passed. Regenerated ContactCourse.bytes matched exactly. All 30,880 sampled root positions coincided and all 1,518 sampled forward launches were within 0.1 mm of a valid edge. The peak sampled contact surface rose from 0.69 to 0.80 m above the model sea, excluding the curled sheet and airborne droplets. Extra tests checked 1,477 launches at 25, 50 and 120 Hz with missing starboard projections during the last second. The previous and revised logs match outside the contact measurements, including 1,152 reduced sea runs and 32 drive comparisons. The isolated foam fragment compiled and passed SPIR-V validation. Unity shader import and Play Mode remain outstanding.

## Earlier bow, hull, spray and propeller pass | 60f4688

The baseline is the merged wake at `93ffef0` (integrated in `6af5af2`). This pass keeps the 24-second track, native HDRP 17 Water, vessel forces, shared sampling contract and multiplayer payloads. It changes the immediate water contact only. Take the changes as a patch on the integrated game and retain the audio upgrades in HullContact. No changes to the production camera, rig, controls, boat mesh, crew, shoreline, fishing or overboard systems.

### Visual targets

[Acceleration and prop wash](Ocean/Contact/Prop.jpg) · [Starboard bow at cruise](Ocean/Contact/Starboard.jpg) · [Spray through the side window](Ocean/Contact/Helm.jpg)

These are offline comparisons. The earlier wake is on the left or top. The synthetic renderer uses the 0.9.4 loft, both compiled SailingFoam fragment functions, C# poses, spray and mesh samples. It approximates surface projection, compositing, illumination and distant terrain. It omits native decal injection, exposure, pane reflections, live instruments, animated controls and crew. The side-window shot crops in from the helm. The small stern camera is a review inset only. No window at the helm provides a clear view of the actual screw.

- At departure the prop wash should begin while the hull barely moves. Powered reverse throws water around both transom corners. Watch the older trail continue to disperse after neutral.
- At 12 kn look for a continuous curved crest at each wet shoulder. A thin sheet peels outward above it. White spray should come and go at the window edges. No constant spray curtain at the wheel.
- In the port turn check the two sides independently. A shoulder lifting clear should lose its crest. A failed projection must leave a gap instead of a triangle down to sea level. Keep the sealed cabin depression and the previous storm wash over the forepeak.
- Use the same Sailing asset and scene references. Include the new SailingWater.Contact.cs and Resources/MinnowSpume.png with their metadata. The latter is an original, linear 4×4 spray atlas. Regenerate with `python Tools/Ocean/spume.py` from the repo root. It bakes a deterministic particle fan. At runtime the existing pooled particles supply trajectory, gravity and wind. The short-range churn uses the existing native surface and deep foam channels plus a textured overlay. It does not model underwater propeller blades or solve cavitation.

### Unity comparison

1. Run clean generated Sea Trial copies on the same graphics hardware and quality settings. For the baseline, copy only ContactImages.cs, ContactCourse.bytes and both meta files into PlayTests. For the candidate, include the complete patch. The F1 stock mode disables contact and cannot reproduce the prior wake.
2. Run **Minnow.PlayTests → ContactImages.Exterior** and **ContactImages.Helm** in Editor Play Mode with graphics enabled. Both tests log a temporary folder containing seven PNGs each. Return both sets from both revisions with Unity and HDRP versions, timing and any console errors. Normal and close lenses vary per shot. Images exclude preview labels and the review inset.
3. Run **OceanSmoke.NativeDisplacementContactAndCut**, including the first run after regeneration. Verify the resource, camera, deformation and foam passes. Report any intermittent station count failure with the simulation clock and display misses. Check **WakeImage.CalmPortTurn** for long-trail regressions. Repeat the shots under normal player control to verify the live waterline. The fixture replays poses against a different wave field, so exact splash timing will differ from the model.
4. Use warm 1080p and 1440p runs for cost comparisons. Toggle wake, displacement and spray separately. Check host and guest plus a six-player storm. Inspect transparent sorting through glass, depth near the rail, fog, rapid yaw, cuts, FPS drops and wake continuity after reversal. Never feed display-only queries into buoyancy.

| Frames at 25 fps | Pass | Captures |
| --- | --- | --- |
| 0–99 | Calm departure with throttle ramp | 070 |
| 100–299 | Bow quarter and low close-up at cruise | 150, 227, 274 |
| 300–474 | Hard port turn through moderate swells | 350, 398 |
| 475–624 | Low-speed approach, astern thrust and neutral | 540 |

### Portable measurements

Run `dotnet run --project Tools/Checks -c Release`. To regenerate the fixture, set MINNOW_CONTACT to an output file and compare that file with Assets/Minnow/PlayTests/ContactCourse.bytes. It holds 850 little-endian records of 80 bytes, including 75 warm-up frames for each maneuver. Each record holds shot and simulation step as two int32 values followed by float32 clock, lever, origin, xyzw rotation, velocity, angular velocity and centre of mass. The input model steps at 50 Hz. The preview samples the effects every second tick. Editor playback updates the contact mesh at 25 Hz.

The 625-frame model peaked at 205 of 256 spray slots including up to 47 animated fans. Mean values below cover 7.00–11.96 s at approximately 12 kn. Crest values refer to the highest overlay vertex per frame relative to the synthetic sea. They are not measurements of HDRP water height.

| Metric | Earlier wake | Contact pass |
| --- | ---: | ---: |
| Mean highest bow overlay point | 0.17 m | 0.46 m |
| Mean displayed droplets and fans | 29 | 122 |
| Mean contact mesh vertices | 534 | 1,296 |
| Mean display projection requests | 100 | 132 |

These counts assume successful projections. Each side adds twenty height requests and replaces four old hull patches. No new gameplay probes or decals. All 82 portable scenarios, 1,152 reduced sea runs and 32 drive comparisons passed. Additional checks cover contact geometry, invalid projections, reset, the disabled path, spray and reverse. Verify actual GPU and CPU cost in Unity before accepting these settings.

## Calm-water wake comparison | Unity handoff

Compare against `f613e30cd4a2577b7853c35e2f89169b2de1678f` on this feature branch. This pass changes local rendering only. Keep the integrated 0.9.8 sound changes to HullContact when applying the visual edits. No edits to the vessel solver, rudder, hull mesh, cameras, weather, saves or network. Keep the existing scene, shaders and GUIDs. Copy both Resources images and their importer metadata. A previously configured 0.9.4 scene needs no new references. Confirm **Sailing → Wake Seconds** is 24 on the active asset. The tuning range is 8–30 s and the path also has a 224-station distance cap.

[Exterior at cruise](Ocean/Wake/Cruise.jpg) and [exterior after turning to port](Ocean/Wake/Port.jpg) show the previous version on the left and this candidate on the right. These are offline reference frames from the branch's lofted vessel and both versions of SailingWater and the SailingFoam fragment program. The preview converts the HLSL fragment functions through SPIR-V to GLSL, reconstructs the overlay geometry, and uses synthetic waves, lighting, camera and compositing. It omits native HDRP decal displacement and foam injection. The existing Tools/Ocean movies use an older patch-only representation. Use the new Unity capture for acceptance.

### Reproduction and evidence

The matched model used a dry 6,400 kg hull and a 50 Hz step. Set OceanBench.Model(0) sea time to 10, amplitude to 0.14 m and course to 0.06 rad. Start 35 s before the clip. Use 70% ahead, launch assist 0.2 and port rudder −0.79 from 5 s until 11 s. Centre the rudder and cut to neutral at 16 s. Both sides used the same pose, sun, phase, exposure and 51° vertical lens for 500 frames at 25 fps. Cruise was 12.06 kn, falling to 10.78 kn at rudder release. Heading change reached 98°. These are reduced-model results.

| Mean over the first 125 displayed frames | Previous | Revised |
| --- | ---: | ---: |
| History limit | 8 s | 24 s |
| Furthest retained position aft of transom | 48.0 m | 146.9 m |
| Overlay surface projections per frame | 149.1 | 154.2 |
| Mesh vertices including ordinary spray | 1,429 | 711 |

Retained distance includes fading samples. The full length need not appear white. Counts assume successful projections and exclude common bow and prop contact probes. They do not measure frame time. The portable suite passed before and after, including 82 scenarios, 1,152 reduced sea trials and 32 drive comparisons. Wake tests now check track position, taper lifetime, spacing, bounded counts and reversal at 25/50/60/120 Hz. Fragment checks passed with glslang and spirv-val. Unity import, shader variants, actual frames, native foam persistence and live network behavior remain unverified.

### Capture in Unity 6000.0 with HDRP 17.0.x

1. Use separate clean generated Sea Trial projects with the same graphics settings. For the previous build, copy only WakeImage.cs and its meta from this change into PlayTests. Keep the previous water code intact. The F1 stock setting changes the whole ocean and is unsuitable as the previous wake.
2. Run **Minnow.PlayTests → WakeImage.CalmPortTurn** with graphics enabled in both. It uses the generated camera, a 25 s warm-up, interpolated one-second horizontal route samples and water-height following. Roll and pitch are level for repeatability. This is a visual fixture. The test logs a temporary directory containing Exterior-030.png, Exterior-255.png, Exterior-317.png and Exterior-475.png. Return both sets at native resolution with Unity/HDRP versions, console errors and projection misses. Confirm the stern stays connected, outer foam opens through the turn and neutral kills white prop churn before the older track disappears.
3. Run **OceanSmoke.NativeDisplacementContactAndCut** and repeat the route at the helm and with the normal exterior C camera on a live vessel. Inspect the low rail for clipping or hovering, then rough water, astern, abrupt steering, cut, tow and guest join. Watch for a stale ribbon across a reset. HDRP owns an independent near-field foam buffer which can decay after mesh clearing. Check the Frame Debugger for DeformationAndFoam and FoamDecal. Confirm surface and deep foam remain local and the wheelhouse shelter never emits.
4. Compare CPU/GPU timings, display queries, misses, overdraw and allocations at 1080p and 1440p with wake, spray and displacement individually toggled. Check a six-person host and guest. Keep gameplay queries unchanged. Inspect for overly bright foam at different exposures. Report actual player images before signing off.

### Free asset provenance

The two unchanged 1K JPG opacity maps come from ambientCG [Foam001](https://ambientcg.com/view?id=Foam001) and [Foam003](https://ambientcg.com/view?id=Foam003), released under [CC0](https://docs.ambientcg.com/license/). The matching imports are MinnowFoam001.jpg and MinnowFoam003.jpg in Runtime/Resources, with linear sampling, repeat wrap and mipmaps. Missing maps fall back to procedural breakup. No external package is required.

## Moving squalls | December 19 integration amendment

This section supersedes earlier references to an unchanged storm schedule. Regenerate Sea Trial to link the new SquallBank component and shader. Keep one matching build on all PCs. The last padding byte of the 24-byte Danger value now carries local weather and strike flags. Protocol 15 and CFY4 sizes stay fixed. An older build would still interpret the clock as an impact deadline.

### Storm size and silhouette correction

The playtest branch drew a capped tube under a dome. That geometry reproduced the reported mushroom shape. The earlier sky preview had used a separate renderer. SquallBank now draws the back faces of a box only to bound a depth-clipped field of cloud and slanting rain. A 64³ R8 noise texture drives motion in storm coordinates. The weather shader integrates up to eight rain and twenty cloud samples. No new package, renderer feature, water replacement or scene object is required if the existing SquallBank is already linked. Keep both existing asset GUIDs. The cloud can span much farther along the horizon than the wind and rain reaching the boat.

- Import the matching SquallBank.cs, SquallBank.shader and StormFront.cs changes together. Check for shader messages on Direct3D and confirm the bank draws behind the cabin and mast. Confirm the generated camera has a 3500 m far clip. Check angled views, including looking back after exit. Inspect glass and transparent water sorting against the live depth buffer.
- Run **Minnow.PlayTests → SquallImage.SquallFillsHorizon** with HDRP graphics enabled. The test uses the generated camera at (0, 3, 33), heading 090°, elevation 7.6°, vertical FOV 51°. It logs a temporary directory containing Clear.png, Front-560m.png and Inside.png. Three sky patches must differ from clear at 20%, 50% and 80% of the frame width. This detects missing outer cloud coverage. Inspect the captures for a realistic silhouette and keep a separate capture through the actual windshield.
- The offline comparison compiled the old and new HLSL shading functions for an independent renderer. The offline sky, water, compositing, depth and exposure differ from the player. Play Mode, visual quality, GPU cost and multiplayer remain to be verified in Unity. Profile the transparent draw at 1080p and 1440p on a clear horizon, on approach and inside the bank. Record GPU time with the renderer enabled and disabled at a fixed forecast tick.

### How to reproduce

1. Host a practice watch, take the helm and use **F1 → Moving front**. This starts forecast 207 without changing the fishing seed or teleporting the boat. The centre starts at X 440 m, Z 33 m and travels west at 4.4 m/s. It crosses X zero after 100 s. Looking east, watch for the dark cloud shelf, rain shaft and occasional sheet lightning. The storm keeps moving when you turn.
2. For comparison with the offline tracks, start near X 8 m, Z 33 m on 090° at about 12.2 kn before triggering the front. Hold 72% throttle. Six seconds in, turn to port and steady on 025°. The altered track should avoid a core warning. Check for beam roll at the rain edge, a dry bilge and a receding bank to starboard. F8 resets the watch. Repeat on 090° without turning. Expect a single starboard or port seam near the leading core boundary with the bow aligned. Heading errors over 45° above 5 kn still open both seams. A repaired boat can re-enter the same storm without another strike.
3. Test F4 in practice for the original 25 s stationary drill. F5 opens both seams. Presets 1–3 leave moving practice and retain existing bilge water. F8 clears the watch. Only the host controls practice. Run Play Mode test BankTravelsWithHostClock, inspect the cloud shader and window sorting in a Windows player and compare rain on deck against rain seen through the wheelhouse windows. Check a late join before and after impact, packet loss, and a reset or tow during passage. The bank should disappear on the cut and no stale crash should play on join.

### Company weather and boundaries

The trip seed determines a clear day (about one in five) or one eastbound or westbound squall. The existing day clock sets the time its centre crosses X zero, or the middle of the region's own path where it has one. See [Where the squall goes](Danger.md#where-the-squall-goes). The 25 s warning now predicts entry along the boat's ground velocity relative to the moving ellipse. The host applies damage, loose load, crew response and the vessel impulse only on the first exposed entry within 48% of the rain ellipse radii. The advisory recomputes each tick. Rain can fall under cover. Berth shelter and the downwind sides of Needle Point and the shelf reduce swell exposure. These two wind shadows use fixed 0.9.7 reference coordinates. Recheck them against the integrated shoreline if the landmarks move.

HDRP Water remains the single shared ocean. The ship's location controls smooth spectrum gains, foam and local sky exposure. Wind orientation and patch size stay fixed to preserve native wave phase. The bank has world coordinates. A remote observer still sees the same underlying water bands as the crew, so simultaneous independent sea states on distant boats would need another pass. The preview chart is a diagnostic overlay. No navigation instrument, new network channel, save change, shoreline geometry, audio asset or permanent HUD panel is included.

### Matched portable runs

Run `dotnet run --project Tools/Checks -c Release`. To export both 50 Hz traces, set MINNOW_OCEAN to an existing output directory first. The avoid and enter folders contain heavy.csv, heavy.bin, heavy-sheet.bin and windscreen.bin. The extra CSV columns starting at zero-based index 19 are hull X/Z, storm X/Z, rain radii X/Z, swell, rain, normalized distance, seam mask, warning and wiper cycles. Both 69 s runs use identical approach inputs through 6 s and the same forecast. The capture uses the Watch damage rules and reduced four-wave hull model. Local swell sets synthetic wave scale from 0.14 to 1.60 m. Dynamic bilge loading, GPU readback, network conditions and real HDRP rendering require Unity verification.

| Route | Nearest normalized radius | Peak absolute pitch | Peak absolute roll | Stem crossings | Wiper cycles | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Turn to 025° | 1.034 | 3.10° | 9.93° | 0 | 0 | No impact |
| Hold 090° | 0.000 | 17.37° | 5.77° | 7 | 13 | Starboard seam at 31.18 s |

For forecast 207 the rain ellipse now measures 441.6 × 376 m across, previously 276 × 188 m. The new radii expand the physical area 3.2 times, including the hazardous core. Practice starts farther east to allow a clear approach. Company passage timing, speed, clear-day frequency and the one-strike rule are unchanged. On the direct run, time in rain increased from 27.68 s to 44.24 s and time in the core from 13.56 s to 21.50 s.

The detour takes the swell more abeam. The direct route pitches harder. The stability contract fixture now uses seeds 810–814 so all five day-two unattended hulls encounter real cores. The timed drill retains separate checks for brace and bow response.

## Unity agent | first run

1. Preserve the working Unity copy, tuning and generated metadata. Apply the branch source delta to a separate copy of the installed project. For a fresh project use the [installer instructions](../README.md). This repo contains importable source. The playtest scene, package lock, quality overrides and modified Hull.asset were unavailable here.
2. Resolve compilation and run **Minnow → 1 Generate and open Sea Trial**. This creates or reuses `Assets/MinnowGenerated/Sailing.asset`, keeps the existing Hull.asset and wires the two shader references and contact view. Regenerate twice and check both asset GUIDs and any local values. The trial scene itself is regenerated. No additional packages, prefabs or inspector wiring.
3. Record Editor patch, package version, active quality, water simulation resolution and interaction mode. Check the generator log, graphics default and each quality asset for Water and Water Decals. Check camera overrides for Transparent Objects, Refraction, Water and Water Decals, and global Water Rendering. The generator preserves the project's CPU simulation or GPU readback choice. Verify infinite OceanSeaLake, Script Interactions on and CPU Evaluate Ripples off. Keep the native simulation clock running.
4. Run Minnow.Tests and Minnow.PlayTests with graphics and UDP 7777 available. New Play Mode case `NativeDisplacementContactAndCut` checks real height variation, separate counters, display geometry, a preset transition and the tow cut. It requires both shaders and injects a starting velocity. Save XML and the first compiler, shader or play error. This test cannot confirm visible displacement by itself.
5. **Host practice → F1 → Ocean comparison** cycles Tuned, Stock, Water only, Wake only and No displacement. Stock restores the generator's old ocean inputs and stock drive. Water only retains tuned propulsion and native waves but stops contact effects and sound. Wake only removes spray. No displacement removes native pressure decals but keeps the local surface overlay and droplets. Solo comparison clears on connect or guest arrival. A/B swaps can reallocate the water simulation. Let the surface settle before measuring. F8 resets the hull, gear and crew. It does not rewind the waves.
6. Use F3 after warm-up. Note gameplay and display queries and their misses separately. A first failed projection logs a warning. Fifty consecutive gameplay misses set the unavailable flag. A probe change over 0.65 m in less than 60 ms with less than 0.6 m of travel increments Spikes. Inspect single spikes against adjacent supports, previous frame timing and GPU readback. Gameplay keeps the existing zero fallback. A missed prop query holds the prior immersion. Display contact skips failed samples. Discard flat or failed runs. Investigate rising misses even below the existing 5% smoke threshold.

## First capture

Keep weather clear, sea 1, gain 1, empty ballast, original heading, no damage, zero initial speed and no manual lamp. Use identical resolution, time, lens, exposure, quality and pilot height. For controlled comparisons in the Editor, pause after warm-up and set `trial.ocean.water.simulationTime` to 10 seconds via the debugger at the same reset tick for each take. Record actual starting clock, pose and support because readback may trail a rendered frame.

- Film one continuous exterior C view at the stern quarter. Start at idle. At 2.6 s hold W to 85% then release. At 7 s steer to port for 4.8 s. At 12 s use F1 Neutral, close F1 and coast through 20 s. The prop should churn before the hull travels much. Check the split bow wave, different shoulder strengths, curved trail and the faster loss of churn than wake. Repeat with S to zero and through reverse, then with a short low-power dock approach.
- Repeat with the helm looking forward, then a fixed low starboard camera. For matching offline framing use a temporary capture camera in the test copy with identical HDRP frame settings, no extra listener and local eye/target in metres. Helm (0.22,1.63,2.57) to (0.1,0.56,10), vertical FOV 65°. Rail (2.65,0.77,1.7) to (3.68,-1.02,6.7), FOV 60°. Check foam at the waterline, rail clearance, moving reflections and direction from the helm. Keep camera changes out of production.
- For a beam sea choose 2, F1 Port, then Starboard and Unload. Steer across the dominant wave direction. In a side view compare local y = −0.8 m at the shoulders, stem and transom against displayed crests, recorded probe heights and list on both PCs. The boot stripe is above the nominal waterline. Compare an empty hold with six four-fish boxes and a side leak. A load to port should lower the port rail.
- F4 must still signal the scheduled east or west crest and apply one impulse at Until zero. F5 tests leaks. F2 and Space exercise return and skip. Check reset, a second trip, time correction, reconnect, quiet crew, the ladder and a moving tow. No lingering sailing geometry during the cinematic shots.

## Native water decisions

Reviewed Unity's [three simulation bands](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/water-water-system-simulation.html), [foam](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/water-foam-in-the-water-system.html), [water decals](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/water-deform-a-water-surface.html), [synchronization](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/synchronize-water-surfaces.html), [quality tradeoffs](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition@17.0/manual/water-quality-and-performance-decisions.html) and [6000.0 package source](https://github.com/Unity-Technologies/Graphics/tree/6000.0/staging/Packages/com.unity.render-pipelines.high-definition/Runtime/Water) reporting 17.0.4. Check the installed patch before accepting native results.

Stock changed wind between 13, 32 and 57 km/h, used 0.34, 0.68 and 1 for band zero and 72% of that for band one. A newly added WaterSurface defaults to foam off. Stock did not enable it. Camera and asset setup already requested Water. There is no evidence from the actual playtest machine that its projections worked or failed.

In WaterSurface.Simulation.cs changing speed, chaos, orientation or patch size invalidates spectrum data. Band multipliers are separate rendering inputs also used by height searches. Keep a 54 km/h spectrum at 32°, chaos 0.51, with local ripples at 10 km/h and 68°. This is a fixed spectral input, independent of reported weather. Use a three-second blend per adjacent preset, smaller modulations of the two bands and smoothness, plus native foam with a wind curve that reaches full influence at 55 km/h. Keep foam enabled through transitions to avoid a resource change. No current, extra weather event or global lighting changes.

| Sea | Long / short / foam | Stock estimated RMS height | Tuned estimated RMS height |
| --- | --- | ---: | ---: |
| Calm | .10 / .17 / .08 | .020 m | .124 m |
| Moderate | .35 / .44 / .32 | .258 m | .381 m |
| Storm | 1.00 / .98 / .78 | 1.038 m | 1.009 m |

OceanSpectrum sums expected variance over independent 256² Phillips modes and two 500 m / ~68 m bands before horizontal remapping, fades and gusts. These estimates guided the presets. They are independent of the synthetic sea trials below. Confirm visible crests and CPU heights in Unity.

HDRP handles whitecaps and local pressure through up to 14 pooled WaterDecals, sharing a cached 64² footprint in a 64 m region. SailingRidge targets HDRP 17.0's DeformationAndFoam atlas pass and writes pressure, surface foam and deep foam into the X, Y and Z channels. Check the installed package's pass name, target tag, atlas and Frame Debugger in both Editor and player. Native foam injection has independent texture history. A separate mesh makes the old track easy to clear exactly on cuts and keeps visible contact if decals are unavailable. SailingFoam draws the local patches, three connected trails and ballistic spray. Inspect transparent order through glass and over steep faces. A tangent plane is an approximation on a breaking crest. If the optional pressure pass fails, compare No displacement and keep the overlay.

## Heavy storm revision

Only rough conditions gain energy. On Sailing.asset check stormLift (.10, .08, .14), lipForward 7.36 and lipHeight .95 after regeneration. A zero stormLift restores the previous spectrum gains. Native band amplitudes remain clamped at 1. This raises estimated rough height RMS from .913 to 1.009 m. The separate synthetic trial increases its four-component scale from .82 to 1.60 m. That earlier clip had just .41 m theoretical RMS, the new one .79 m. These short waves have different slopes and periods from HDRP. **Do not expect the video angles or a guaranteed breaking wave from a given preset.** Match actual support heights, pitch and roll distributions in Unity before accepting. The steering, camera stabilization, mass, restoring moment and network protocol are unchanged.

With the dry hull settled for 10 seconds at 72%, turn fully to port at 6 s, center at 10.6 s, then ease to 32% starting at 14 s. In the reduced 50 Hz test the earlier sea reached 10.17° pitch, 6.03° roll and stayed .44 m below the center lip. The stronger sea reached 14.99° pitch, 14.88° roll and rose 1.07 m above the lip. Water crossed at 4.00–4.62 and 6.64–7.06 seconds. The prop went fully dry for 93 of 1,000 steps compared with 45 previously. The same rudder commands turned the boat 84° versus 91°. No scripted disaster impulse in either run. With 750 kg port ballast and 85% throttle in beam seas the selected model peaked at 27.04° in the 30 s matrix. Check loaded maneuverability, the ladder, wheelhouse visibility and rescue timing especially carefully.

- The three display probes across the lip feed a 31 × 51 mesh and up to 384 additional droplets. The sheet transports excess height aft for 2.5 m and stops ahead of the windshield. Spray off disables both. Test port and starboard entries, missing samples and recovery cuts. Contact tests exercise 25, 50 and 120 Hz. Watch for transparent sorting through glass.
- Six more rough-only display samples drive one pooled negative deformation beneath the wheelhouse. Check for an uninterrupted ocean outside the hull and a dry console inside. Confirm the second material has its own atlas entry and correct orientation. Without native deformation, including No displacement mode, high crests can intersect the console. The pressure footprint and sheet never change gameplay water samples. Verify the local cabin center z 2.62 m, 4.12 × 5.28 m feathered footprint and lip against the 0.9.5 refit.
- With MINNOW_OCEAN set, OceanBreakers exports rough and heavy tracks at 50 Hz. CSV fields are seconds, heading, bow-up pitch, roll, knots, lever, rudder, lap, hiss, impact, wash, spray count, origin height, prop immersion, center and starboard excess, sheet strength, spray off the sheet and cabin depression. The binary uses OceanCapture format with both drop pools combined. The matching sheet stream stores an int32 count followed by world XYZ and opacity as float32 per vertex each tick. Offline playback uses every second sample at 25 fps, or every sample for the close replay.

## Windshield and automatic wipers

Regenerate Sea Trial after importing. TrialBuilder links HullContact to the WindshieldView on the displayed hull and references WetPane.shader for builds. Loft.House replaces only the two stationary wiper pipes with three blades and six linkage arms. Merge those changes into the 0.9.5 house, keeping its refit and panel. The front glazing dimensions matched refit 7236fc0 at inspection. If the front windows move, update WetGlass.Centre, Spacing, Up and clearances together. Keep Wiper blades and Wiper link 0 through 5 as direct children. The bake is already parked.

- In the tuned rough sea, approach a steep crest at the helm. Check for a deposit once the sheet reaches 80% of the distance aft. Whitecaps, the storm flag or ordinary bow spray alone should leave the blades parked. WetGlass uses the three transported water heights and projected gravity. No key binding, crew authority, gameplay visibility penalty or RPC was added. Each machine simulates cosmetic moisture locally. Exact drops and sweep timing may differ across peers.
- After about .58 s the linkage starts a 1.48 s round trip. Another pass follows and a fresh hit renews the request. Watch for drops confined to the three panes, thin runoff, cleared arcs and residual water above and below the rubber. Check from inside, outside, the shortest and tallest pilots and during a turn. F8, recovery cuts and disabling spray should clear the film and park the blades. Confirm the horizon stays open at rest.
- Verify shader compilation, camera color sampling, dynamic resolution, clipping against the glass seals, lighting and sorting in the Editor and player. Inspect GC and texture updates during a storm. One 576 × 256 R8 field covers all panes at 50 Hz, with up to 1,200 moving beads. WetPane uses the HDRP color pyramid, so later transparent effects may differ from the preview. Dry glass skips texture uploads. Keep the wiper sounds in the preview as an audio reference for 0.9.8.
- WiperSweep covers 25, 50, 60 and 120 fps. OceanBreakers saw three cycles in the heavy trace and none in the previous rough trace. With MINNOW_OCEAN set, windscreen.bin follows heavy.bin tick for tick. Each little-endian record contains float32 arm angle in degrees about the pane normal relative to park, float32 XYZ blade offset, int32 bead count and completed cycles since clear, then a byte wet flag. Only wet records include 147,456 row-major bytes of film starting at the bottom left. The closer offline replay uses every tick at 25 fps. No change to the production camera.

## Ownership and tuning

- `Hydro.DriveFactor` adds up to 20% ahead thrust at lever ≥0.60 and speed ≤3.5 m/s. It ramps in above 0.25 lever, fades smoothly to zero extra at 6.5 m/s and is disabled at redline. No reverse assist. The measured prop depth ramps thrust from 35% when fully exposed to full at 0.32 m immersion, with a 0.2 s full-scale transition. Existing support, rudder, heat, redline drag, flood factor, throttle ramp, docking limits and talents remain. Steering is still speed dependent.
- Twelve supports stay at x = 0, ±1.78 m and z = ±1.43, ±4.29 m. They sit inside the broad waterplane before the bow taper. They are force locations rather than exact plating vertices. The deck is 0.80 m above mean water at dry equilibrium. Stock mass, inertia and draft stay in Hull.asset. Ballast and bilge change mass and center. The supported 32 kg tote, fish and boxes still apply downward point forces. They do not change inertial mass.
- For 0.9.5 retune stem 6.18, transom 5.5, half-beam 2.3 and prop depth 1.28 m in Sailing.asset. Recheck the shoulder fractions against Loft.Shell, support footprint, prop and draft together. Keep changes to the mesh, deck and gauges separate.
- SailingWater uses signed surge, angular point velocity, immersion change, per-side cooldown and jet effort. A 224-station ring spaces the path at 1.05 m, fades by 24 seconds by default and caps spray at 256 droplets. HullContact has four synthesized sound sources with gain on Sailing.asset and reduced levels during radio and danger. Listen alongside fish, alarms and crew. Sailing geometry never modifies ISea.Height, swimming, fishing or the ring. Queries exclude deformation. No new hazard, leak, RPC, network field or impulse.
- Before the moving squall amendment, shared edits covered TrialBuilder setup, SeaTrialProfile CSV, SeaTrial connect/display and guest clock, SeaTrial.Controls F1/F3, Scenarios.All and Tools/Checks registration and linked harness. Retain sibling additions in those locations. Keep the existing camera, HUD behavior, crest and recovery pool, CrewPeer, settlement, movement and fishing code. The displayed frame and interpolated effort drive local contact. Guests slew small clock errors up to ±16%, rebase on join, epoch changes or over one second of error, and clear stale contact after 320 ms. Test jitter and late joins during a front because the blend phase is reconstructed locally.

## Measurements outside Unity

Run `dotnet run -c Release --project Tools/Checks`. There were 73 passing scenarios before, 79 after. To export the full results set MINNOW_OCEAN to an existing scratch directory before running. See [32 drive comparisons](Ocean/drive.csv) and [1,152 sea trials](Ocean/seas.csv). The speed trials assume full immersion and no heat, using the stock 0.54/s ramp or an instantaneous step. Pressing W to full takes 1.86 s. All speeds in knots.

| Dry case | W to 5 / 10 | Step to 5 / 10 | 30 s | Coast to <2 |
| --- | --- | --- | ---: | ---: |
| Stock | 2.22 / 4.04 s | 1.30 / 3.12 s | 14.87 | 35.71 m |
| Selected | 2.02 / 3.48 s | 1.06 / 2.52 s | 14.87 | 35.71 m |
| Flat +20% thrust | 2.00 / 3.38 s | 1.06 / 2.44 s | 16.54 | 38.60 m |
| +27% thrust for ~15% cruise | 1.94 / 3.22 s | 1.00 / 2.28 s | 17.09 | 39.50 m |

At +750 kg W to 5 / 10 fell from 2.40 / 4.58 to 2.16 / 3.88 s. Top speed stayed 13.93. At 85% dry cruise stayed 13.51. From the same 10 knots dry, instant neutral gave 25.74 m for both and holding S from full to neutral gave 34.58 → 34.92 m. Full-rudder lateral displacement at 180° from 10 knots was 31.85 → 31.86 m. Cutting power 2.4 seconds into that turn ended 31.10 → 31.21 m from the origin. The low-lever harbor reversal crossed zero after 2.44 seconds in both. The faster cruise took more room to stop.

The reduced 50 Hz solver integrates heave, pitch, roll, horizontal velocity and yaw with approximate angular coupling. Inputs are four fixed travelling components scaled by .14, .40, .82 and 1.60 m, four headings, four levers, six load cases and three response models. Each row uses 10 s run-in, 30 s observation and 10 s flat settling. Load 0 is empty, ±1 ballast, ±2 sixty flood points and 3 six full boxes. Negative is port. The hold uses weight alone. The tote is omitted to isolate loading. Drift is displacement from the start including run-in. Wet rail means aft deck edge at y=0. Settling is the last deviation from the final pose exceeding a combined .2° or .02 m scale. Projections are analytical, so native fallback counts are NA.

At moderate idle, head sea RMS pitch was 1.78° and beam RMS roll 2.19°. Port and starboard ballast gave +4.81° and −5.03° mean list. The hull settled within 2.16 s in the original selected cases and within 2.62 s in the new heavy cases. The moored model returned to within 1 cm after a shove. The rising and easing front with one scripted strike peaked at 12.68° roll. The relative comparison subtracts 55% of fixed-world surface velocity, bounded at ±1 m/s before scaling. It reduced dry-prop ticks from 2,441 to 1,221 and wet rail ticks from 3,778 to 1,759 across the original three sea scales but raised maximum settling to 2.32 s and increased beam roll. Keep existing damping pending real readback timing. Review ventilation in rough head seas.

Synthetic 50 ms each way, 2% loss on each leg, prepared positions and scripted motion. Twenty moving pickup, overboard, throw, catch and haul cycles plus twenty direct ladder cycles passed at **each** of 2, 4 and 6 crew in oblique swell. Worst ring time 7.40 s and ladder 2.38 s. Existing flat runs, 180 recovery timelines and the stationary deck tests passed. The new five-minute turn test checks bounded history. A separate compatibility build covered the core, scenario sources, vessel and ocean adapters against .NET Standard 2.1 with older Unity references, temporary Rigidbody name substitutions and HDRP stand-ins.

## Open checks and reproduction

Unity compilation, shader variants, visual immersion, Edit and Play Mode, Windows, PhysX, actual HDRP projections, sound balance, comfort and live NGO remain unverified. Run [Testing.md](Testing.md) with 20 ring and 20 direct ladder returns per size in real moving rough water at 100 ms measured RTT and 2% loss. Log every failure, reset, drift and ownership conflict. Repeat handoffs and reconnects, line tension, loose cargo, late tow, sinking, skip and return. Keep the five other crew planted for a six-person control.

Use **Minnow → 3 Profile three seas** in solo practice for each F1 mode. It waits for the blend and warm-up before collecting 300 frame intervals, gameplay and display misses, probe spikes and peak effect counts. Confirm water query CPU cost and allocations in a Windows development build. Profile both sides of a six-player storm. Return hardware, graphics API, resolution, quality, CPU/GPU times, frame percentiles, allocation bytes per frame, F3 deltas and captured views. The offline renderer cannot measure those costs.

For the two preview films, use a scratch directory containing `runs`. Export `boat.json` there with Tools/Loft, run the checks with MINNOW_OCEAN pointing to runs, then run `Tools/Ocean/edit.py` and `Tools/Ocean/sound.py` by absolute path from scratch. Dependencies are Python with NumPy, Pillow, SciPy, ModernGL, EGL, FFmpeg and optional Barlow Condensed and DM Mono. The C# capture supplies pose, foam stations and droplets. The separate renderer uses a synthetic surface, illustrative scales .047/.17 calm and .29/.40 beam, matched wave phase, inputs, lenses and light. The continuous film has a separate stereo audition. The hull export is static apart from the vessel motion. The movies are offline illustrations and cannot verify HDRP displacement, prop timing in a live build or Unity's mixer.
