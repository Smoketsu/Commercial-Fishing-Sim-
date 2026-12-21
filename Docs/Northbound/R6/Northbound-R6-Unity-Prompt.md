# Unity handoff 2.1 · Northbound R6 with six crew

Integrate the 34 m Northbound A2 R6 crabber into a playable Unity HDRP trial. I want to walk the ship in first person while all six crew are working and see where performance drops. Return actual Windows player footage, measurements and a clear verdict on readiness for a six-player playtest.

## Start with the real vessel

Use [Commercial Fishing Simulator](https://github.com/Smoketsu/Commercial-Fishing-Sim-) in a clean worktree from current main. Record the base and tested commits. R6 source 4eec647 was merged as c766233. Read the [integration reply](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/f069181db333244d5e4cd2894558d7af3e0da3a1/Docs/Integration-Reply-2.1-northbound.md). The portable checks passed, but Unity never imported Northbound. Keep new work in an isolated trial and preserve existing vessels, scenes, saves and other agents’ work.

1. Use the attached Northbound-R6-Unity-FBX.zip. Read its import notes and bind the textures from Materials.json. If the attachment is missing, run `python Tools/Northbound/R6/Unpack.py` and convert with an available Blender installation or use an already approved glTF importer. If neither is available, report the import blocker and request the FBX. Preserve existing package restrictions.
2. Check scale, orientation, vertex tint, instrument lettering, normal maps, bridge glass and night lighting. Use the full ship aboard. Use the exterior only for distance testing. Verify the 23 station markers against Stations.json. Disable the six static crew meshes. Add simple colliders, deck-relative movement, usable stairs and ladders, distinct spawns, and interaction points. Keep the deck connected to vessel motion.
3. Build a repeatable Windows trial with host/join commands. Reuse the Blue Heron six-client approach in Tools/Heron/Launch-Six.ps1 where practical. Run the project checks and relevant Edit Mode and Play Mode tests. Record failures and distinguish existing regressions.

## Put six crew to work

Run one host and five independently connected guests with matching binaries. Show six unique network IDs and the same ship state from host and guest. If limited to one PC, use scripted client processes, keep one camera playable and label the run **single-PC load simulation**. Identify human, scripted and unavailable seats. Six local avatars alone do not establish multiplayer.

| Seat | Action during the same haul |
|---|---|
| Guest captain | Hold heading in swell and watch the brake operator from the helm. |
| First mate | Track the buoy, call the approach and watch the blind spot. |
| Chief engineer | Monitor machinery and pump demand as the hauler takes load. |
| Deckhand 1 | Recover the buoy and control haul speed and braking. |
| Deckhand 2 | Guide the pot to the table and secure the latch. |
| Processor | Carry a basket to intake, handle a refusal and reroute to a live well. |

Check the latest 2.0 crab work before binding it. The earlier standalone replay used a placeholder deck. Verify live station ownership, brake timing and agreement on the landing. Label every scripted event, static instrument and missing interaction. If the haul is blocked, still deliver the occupied walkthrough and sailing benchmarks. Keep an unfinished haul separate from a successful traversal.

Test crew crossing with a tote at the lower bow turn and aft cabin exit, first level and then under roll. Check deck sliding, snagging, clipping, ladder transitions, recovery after going overboard and a guest reconnect under load. Verify both helm sightlines, including the low target behind the table. Log desync, duplicate actions, radio dropouts and stuck players.

## Show me the run

- Record a continuous 3–5 minute first-person walkthrough in the standalone build with game audio. Start at the helm and look through both working windows. Walk through the mess, bunks and lockers, then out to the crane, hauling rail, table and intake. Go below to sorting, bypass, live wells, hold and engine room. Return topside. Use playable routes, include transitions and show any obstruction.
- Include a short guest-deckhand view of the same haul and a rough-sea exterior pass showing the hull, wake and distance transition. Keep the main take clean. Provide a separate diagnostic clip with FPS, frame time, crew count and RTT.
- Prefer 1080p H.264 MP4 with audio. If encoding is unavailable, save sequential frames at a known cadence, synchronized game audio and timing data for encoding elsewhere. Report actual capture rate, cuts and missing audio. Keep Blender renders, free-camera shots and Editor footage clearly separate.

## Measure performance without recording overhead

Follow [the project test card](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/main/Docs/Minnow-0.9.9-Performance-Targets.md). Record hardware, Unity version, graphics API, build type, resolution, HDRP settings, render scale and machine layout. Use 1920 × 1080 with fixed quality, VSync off, uncapped FPS and dynamic resolution off. Warm up for 30 seconds and measure at least 60 seconds per scenario in a regular Windows player without an attached profiler.

Compare solo and six crew at the busy quay, cruising in swell, a loaded haul, the engine room, and heavy storm from helm and deck. Match weather, routes and cameras. Record host and guest separately. If available, compare clean networking with measured 100 ms RTT and 2% packet loss per direction. Keep single-PC contention separate from independent-machine results.

| Provisional target | Average FPS | p95 frame time | p99 frame time |
|---|---:|---:|---:|
| Harbor and ordinary sailing | ≥60 | ≤20 ms | ≤33.3 ms |
| Six crew in heavy storm | Aim for 60, investigate below 50 | ≤25 ms | ≤33.3 ms |

Log every frame over 50 ms and separate cold-start hitches. Repeat misses or a p95 regression over 10% twice and report the median of three runs. Diagnose the worst segment with a separate development capture covering main thread, render thread, GPU, draw calls, memory, garbage collection, water and network corrections. Confirm any fix in the regular player. Do not infer FPS gains from triangle counts.

## Return to Nate

Lead with the playable video link and a verdict of ready, needs fixes or blocked. Include one row per scene, crew size and machine with average FPS, p95/p99, >50 ms hitches, RTT and loss. Link raw timing CSVs, logs, test results, launch commands and the tested commit. Timestamp the worst hitch and the tightest crew crossing. Mark each unrun check **Untested**, explain why and identify the next fix. Separate multiplayer, visual and performance findings.
