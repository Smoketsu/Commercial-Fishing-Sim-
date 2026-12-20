# Tin Minnow | Storm sailing in Unity

## Integration request

Use the storm handling commit on `feature/0.9.4-ocean` following `18ac798`. On the integrated project skip `18ac798`, which only mirrors the HullContact CS0136 repair already in `8099f0b`. Preserve main's ledger loads, presence, trace and recorded DeckAudio hooks. The storm diff applied with a three-way merge to a disposable copy of main `7289030`. Do not replace the full SeaTrial, Vessel or HullContact files. No change to scene serialization, assets, crew ownership or protocol is required.

1. Import in Unity 6000.0 with HDRP 17.0.4. Use the same generated Sea Trial, High Fidelity and GPUReadback as the last wake check. Verify clean import, run OceanSmoke and the existing tests, then select **StormSailing.Helm** and **StormSailing.Exterior** individually in Editor Play Mode with graphics. Both are explicit tests. Set `MINNOW_STORM_MOVIE=1` before launching the editor for both runs to get motion at 25 fps. Otherwise the tests save a still every two seconds and at each new strike.
2. Copy both logged Storm folders with their CSVs, course flux and console output to `Docs/Ocean/Storm-Integration/Unity/Sailing/` on the ocean branch. Return matched Before and After frames at ticks 0100, 0300, 0500 and 0700, plus any strong re-entry and the matching control. For video, encode each run separately and pair by tick. For example, run this in each camera folder with FFmpeg for the head sea.

   ```sh
   ffmpeg -framerate 25 -pattern_type glob -i 'AheadBefore-*.jpg' -framerate 25 -pattern_type glob -i 'AheadAfter-*.jpg' -filter_complex hstack -c:v libx264 -pix_fmt yuv420p -movflags +faststart Ahead.mp4
   ```

   Repeat for Astern. Only use the movie frame sets for this command. On builds without glob support, sort the zero-padded filenames and supply them as an image list. Left is the prior tuned handling. Right is the candidate.
3. Record hardware, HDRP version, frame rate, misses, spikes and the mean following score by course. Inspect yaw, speed, glass, gear clearance and whether the strongest pitch changes and existing wave sounds make sense together. If a 16 s window has no slam, report zero. Do not insert a staged blow. Return partial results if the assertion on directional response or projections fails.
4. Separately sail **F1 → Moving front** in practice in the integrated game with a guest. Check the swell before rain, shelter, trailing swell, reciprocal courses, a late join, reverse, a loaded turn with gear deployed and recovery. Verify no repeated kick when the front advances, no stale landing on reset, and the same hull motion on both peers. Recheck the wake in daylight and storm. The previous weak late storm trail remains a separate issue.

The capture runs the real Vessel.Drive, PhysX, native water and HullContact. It fixes throttle at 52%, starts near 10 kn, measures the travel sign of the configured axis and uses reciprocal courses. Each take has 5 s of settling followed by 16 s of measurements at 50 Hz. Camera poses use the pilot's eye point and an exterior quarter view. Each camera gets a fresh simulation. Compare clocks and paths before assuming frame agreement. This isolates the rough preset without the moving cloud, live inputs, ship damage or network traffic. The course check expects higher following response astern than ahead. The probe and asset checks must pass. A clean capture alone does not certify multiplayer or normal frame pacing.

## What changed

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

The separate ten-minute spectral estimate gives RMS surface elevation of 0.124 m calm, 0.377 m moderate and 0.967 m rough. Nominal unmodulated inputs gave 0.124, 0.381 and 1.009 m. Check that the lulls feel natural and the biggest sets retain their impact. These simplified runs exclude GPU timing and PhysX collisions. The NOAA readings describe the sea, not measured Tin Minnow motion. Portable checks passed on the branch (141 PASS lines) and an isolated integrated copy (233). Unity results remain pending.
