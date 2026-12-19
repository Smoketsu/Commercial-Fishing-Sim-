# Tin Minnow · 0.9.9 performance test card

**Unity agent** — Test the integrated Windows build you already have. Record the commit and any local changes. Keep integration moving. Start with the quick check and run the full multiplayer test on a playtest candidate.

## Quick check after a significant change

1. Run **Minnow → 3 Profile three seas (solo host)** in Editor practice. Save the CSV from `Application.persistentDataPath/MinnowProfiles`. It captures 300 measured frame intervals per sea, water query failures and effect counts. Use this to spot changes. Measure the player experience in a standalone build.
2. Use the same test PC, 1920 × 1080, fixed HDRP quality, render scale and graphics API. Record CPU, GPU, RAM, Unity version and settings. Disable VSync, frame caps and dynamic resolution for comparison. Use the same route, weather, camera and crew size for the previous good build and candidate. Keep a cold-start hitch count separately.
3. Warm up for 30 seconds per scene, then record 60 seconds each. Measure elapsed time between frames. Test **Gull Inlet** facing the busy quay, **moderate swell** at cruising speed and **heavy storm** at the helm with bow wash, wipers and radio. Repeat the storm from the deck. Note which features were present.

## Proposed starting budgets

The goal is 60 FPS at 1080p on the recorded reference PC. These are provisional review thresholds until we have a hardware baseline. Apply them separately to the host and each measured guest.

| Metric | Harbor and ordinary sailing | Heavy storm with six crew |
| --- | --- | --- |
| Average FPS | At least 60 | Aim for 60. Investigate below 50. |
| 95th percentile frame time | At most 20 ms | At most 25 ms |
| 99th percentile frame time | At most 33.3 ms | At most 33.3 ms |
| Frames over 50 ms during play | Log each and investigate repeats | Same |

A p95 of 20 ms means 95% of frames took 20 ms or less. Report the worst scene separately. Repeat any missed target or p95 slowdown over 10% twice under matched conditions. Compare the median of three runs. Use a development build to separate CPU, GPU, garbage collection, water and audio costs. Confirm the result in a regular Windows player without an attached profiler. Keep the intended visuals for the first run.

## Multiplayer candidate check

- Run matching binaries on separate machines, starting with host plus one guest, then six total. Include four when available. Compare a clean connection against **100 ms measured round trip and 2% loss per direction** using the [project’s lag proxy instructions](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/main/Docs/Testing.md#100-ms-and-2-link). Record actual RTT, corrections, packet warnings and any simulation backlog. Label clients sharing a PC as a load simulation.
- Repeat the storm capture with a guest captain, active rods, fish transfers, HUD warnings and overlapping crew radio. Check both ends for stutter, double sounds, radio dropouts and missed controls. Compare engine and pump independently. Keep one storm pass with a fixed camera for comparison.
- **GDD acceptance** — At two and six players, run 20 pickup → fall → ring rescue → reboard cycles per crew size on the moving vessel. Rotate swimmers. Require 20/20 with no duplicate item, conflicting outcome, permanent drift or trapped player. Count resets and forced respawns as failures. Follow the [stabilization checklist](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/main/Docs/Stabilization.md) for the separate direct-ladder series.
- During one full three-day company, compare memory, active audio sources and effect counts at the same pier view after each return. Investigate continuing growth after warm-up. Include a reconnect and a tow or skip. Check that alarms stop and payroll settles once.

## Return to Nate

Send one row per scene and machine plus the raw frame data and logs. Mark missing runs **Untested**. Report the worst repeatable hitch, likely cause and first fix to try. Keep gameplay failures separate from frame-rate misses.

| Build / PC / role | Scene / crew | Avg FPS | p95 / p99 ms | Frames >50 ms | RTT / loss | Findings |
| --- | --- | --- | --- | --- | --- | --- |
| | | | | | | |

These are test instructions. No Unity measurements are claimed here.
