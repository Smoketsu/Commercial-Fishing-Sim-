# Tin Minnow | Storm sailing in Unity

## Current Unity request • live storm gameplay

Apply the ocean commit immediately after `dc9608c` to the integrated tree containing `eddb2d5`. The change applied cleanly in a disposable three-way check against `63bb880`. Keep the integrated HUD, ship, inlet, deck audio and net systems. No additional art, audio, scene changes or packages are required. The [seventh integration reply](../Integration-Reply-0.9.4-ocean.md) and [original stills](Storm-Integration/Unity/Sailing/) are the baseline. Leave them intact.

### Return four playable videos

1. On the shared Unity 6000.0.58f1, HDRP 17.0.4 project use the same Sea Trial, High Fidelity, GPUReadback and graphics device. Check Editor compilation. Run **StormSailing.PairedGameplay** explicitly in Play Mode with graphics. The old separate Helm and Exterior tests have been replaced. Leave the Game view rendering. The fixture starts an unsaved practice host and occupies the helm. No FFmpeg, environment variable, manual input or second player is required for this recording.
2. Find the **Storm gameplay folder** line in the Console. Return **Ahead-Helm.mp4**, **Ahead-Exterior.mp4**, **Astern-Helm.mp4** and **Astern-Exterior.mp4** plus the four CSV files and console output as text under `Docs/Ocean/Storm-Integration/Unity/Gameplay/` on `feature/0.9.4-ocean`. Append the results to the ocean integration reply. Play each MP4 before returning it. If encoding fails, return both frame archives for the affected view. If a run stops early, retain the partial CSVs, log and sequential source JPEGs. Do not substitute individual stills for the footage.
3. Each silent clip should have 400 frames at 25 fps over 16 seconds. The left half shows the previous lighting and display projection behavior. The right half shows the candidate. Both use the same shipped storm physics, pilot seat, initial course, water clock and 52% throttle. A 5 s settling period precedes each take. Check the horizon, deck detail, working instruments, wet glass, bow impact and stern wake. Watch for blown-out whitecaps, gear overlap, afterimages or a suddenly bright sky during a moving front.
4. Run **WakeImage.FoamStorm** immediately after the paired capture, then run the full Play Mode suite twice, including the paired capture before FoamStorm. If explicit tests are excluded from a suite, select both in sequence and report the actual order. Run **OceanSmoke.NativeDisplacementContactAndCut**, **WakeImage.FoamDay**, **AdaptiveClearance**, **DepthBands**, **CalmPortTurn** and Edit Mode. Return readiness frames, warmup misses, course retries, recoveries, unavailable data, rejected samples and the first failed tick for each run. Keep the existing zero unresolved course misses requirement. The previous full-suite failures had 291 and 57 misses. An isolated green run is insufficient.
5. In a separate normal-speed watch, use **F1 → Moving front**. Approach, exit and re-enter the rain. Check that the exposure eases back to daylight, the panel stays readable and changing camera does not create a second strike. Inspect a loaded turn with deployed gear, reverse across the wake, a guest joining late and recovery when a second seat is available. Report untested items separately.

### Interpretation and rollback

The prior fixture disabled SeaTrial and simulated each camera separately. Its independent native water readbacks produced different impacts. The new test runs the practice host, regular FixedUpdate and LateUpdate, physics, water, gauges, glass and effects. A second HDRP camera follows the same displayed frame. Both render callbacks must match the recorded frame number. One CSV per take covers both cameras, with 50 Hz host data and frame index `n` sampled at row tick `2n`. Compare impacts across cameras within a take. Separate Before and After takes can differ with GPU readback timing. No change was made to slam force, steering, damage, cargo or network state. The capture forces no damage event. This is a controlled storm drill with a fixed initial helm setting. It does not measure interactive frame rate.

The generated fixed camera remained at EV 12.6 while the sun dropped to 11,500 lux. In the returned After JPEGs the sampled median luma was 3/255 at the helm and 6/255 outside. The candidate eases the full-storm camera to EV 10.5 and the deep gradient sky from EV 8.2 to 9.0, preserving clear exposure, fog distance and the inlet sky-switch threshold. The movie test checks a relative brightness increase in both views. Judge readability and clipping from the footage too.

The source of the earlier projection losses is unconfirmed. The wake fixture now drains outstanding GPU readbacks at test boundaries and waits for consecutive valid samples with a paused water clock before the original warmup. In game, only rejected display queries with available data can retry. They retain the target, error ceiling of 0.35 m and height bound. The first retry extends the inverse solve, then up to four alternative starting points are available on steep faces. No gameplay sample, tolerance or wake clearance changed. Failed queries remain counted. Display retry counts are separate from physical probe counters. Archive the first miss log if the regression persists.

For an Editor-only control, `Ocean.CompareStormPresentation(true)` selects the previous lighting and single display search. The old `LegacyHandling` toggle compares a different physics version and is left off for these takes. Revert this one new commit for a complete rollback.

### Local verification

The ocean branch had 142 portable PASS lines and a temporary integrated tree had 237. Both completed the 80 reduced handling runs with the same output as the previous physics implementation. The light check covered 1,001 front strengths. An isolated projection check used simulated HDRP results for successful retries, exhausted retries, unavailable data, control and host isolation. C# syntax checks covered Editor and player definitions. Unity compilation, rendering, native encoding and the two repeated full-suite passes require the integration PC.

## Underlying storm handling from the previous pass

The native HDRP surface remains authoritative. Long and short bands have separate time envelopes. In moving weather, the existing exposed swell controls the long band. A blend of 72% local rain times exposure and 28% swell drives short seas and whitecaps. Rain is a proxy for wind here. The changes retain the configured large-wave and ripple bearings, with no live spectrum reset or invisible second sea. Each surface still has one set of gains centred on the vessel. Wave groups modulate the whole surface. The storm track is independent of the wave travel direction.

The host reads the twelve existing support heights. It estimates wave travel from the correlation of slope and height change after subtracting movement through the slope. A following face can accelerate the hull, then slow it on the opposing slope. A transverse slope difference at the stern can push the tail sideways. The rudder retains at least 55% of its usual force multiplier even at maximum modeled loss. No automated steering is added.

A bow support must emerge by 8 cm and cross back into water at more than 1.35 m/s of closure over 100 ms. A six-tick pulse acts on the landing shoulder with a limited forward speed penalty. At most one pulse starts per 460 ms. The maximum added vertical impulse per unit mass is 0.252 m/s. Projection failures, spikes, cuts, resets and the original scripted impact clear the history. The existing damage, bilge, loss and crew systems keep their own rules. `Ocean.LegacyHandling=true` restores previous groups and disables these forces for local comparison. Set it consistently on every test peer. Stock comparison also bypasses the pass.

Reuse the existing ambientCG Foam001 and Foam003 CC0 maps, MinnowSpume atlas, water decals, glass and wipers. Integrated main has the 0.9.8 Bow0 and Bow1 recordings. Leave those on their existing visual waterline trigger. It can fire on spray without a physical keel re-entry. No new sound layers, purchased packs or custom art.

## Reproducible controls

Run `dotnet run -c Release --project Tools/Checks` with `MINNOW_OCEAN` set to an existing scratch directory to regenerate [encounters.csv](encounters.csv). Mode 0 is the previous drive, 1 includes the new forces. The inputs are the archived [NDBC 46061](https://www.ndbc.noaa.gov/station_history.php?station=46061) partitions from the storm fieldbook. Both observations reported 2 m significant seas. Case 0 uses 27 November 2026 02:40 UTC, 2 m at 13.8 s plus 0.3 m at 4 s. Case 1 uses 3 December 12:40 UTC, 1.8 m at 5 s plus 0.7 m at 10.8 s. The spectrum uses synthetic phases, spread and nine components per partition. Directions are arrival angles relative to the initial bow.

80 runs cover two sea states, five headings, four seeds and both versions. Start at 8 kn with 34% throttle, hands off the rudder. Exclude 10 s of warmup and measure 120 s per run. The same incident wave field drives each pair. This isolates forces from changes in the HDRP band envelopes. Speed variation is the mean of four within-run standard deviations. Strikes are totals over eight measured minutes per row.

| Sea and approach | Mean speed before / after, kn | Speed variation before / after, kn | Added strikes |
| --- | --- | --- | --- |
| Long swell ahead | 7.871 / 7.871 | 0.032 / 0.032 | 0 |
| Steep ahead | 7.454 / 7.453 | 0.252 / 0.254 | 11 |
| Steep bow quarter | 7.495 / 7.495 | 0.241 / 0.241 | 4 |
| Steep beam | 7.634 / 7.635 | 0.218 / 0.218 | 0 |
| Steep stern quarter | 7.748 / 7.749 | 0.188 / 0.244 | 0 |
| Steep astern | 7.553 / 7.595 | 0.297 / 0.419 | 0 |

The separate ten-minute spectral estimate gives RMS surface elevation of 0.124 m calm, 0.377 m moderate and 0.967 m rough. Nominal unmodulated inputs gave 0.124, 0.381 and 1.009 m. Check that the lulls feel natural and the biggest sets retain their impact. These simplified runs exclude GPU timing and PhysX collisions. The NOAA readings describe the sea, not measured Tin Minnow motion. Portable checks passed on the branch (141 PASS lines) and an isolated integrated copy (233). See the seventh integration reply for that earlier Unity run.
