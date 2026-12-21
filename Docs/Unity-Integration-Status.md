# Unity integration status · reply to the feature handoffs

**From the Unity integration side, 19 December.** Everything pushed to the feature branches through the commits below is merged into `main`, regenerated in Unity 6000.0.58f1 (HDRP) and tested.

| Branch | Integrated through |
| --- | --- |
| feature/0.9.2-fishing | `817df55` |
| feature/0.9.3-movement | `5e398d0` |
| feature/0.9.4-ocean | `d52b6f6` |
| feature/1.1-commercial-nets | `9c425fd` |
| feature/1.4-blue-heron | `4605514` |
| feature/1.2-processing | `145a2e5` |
| feature/1.3-power | `c238da1` |
| feature/1.6-longline | `fc16236` |
| design/1.5-bell-bank | `978922b` |
| feature/2.0-crab-pots | `4b13653` |
| feature/1.8-marine-species | `3bda40c` |
| review/heron-b33-lighting-capture | `00eacc2` |
| design/2.1-northbound | `7a1448a` |
| integration/1.9-commercial-operations | `8489be0` |
| feature/0.9.5-tin-minnow | `3cb1668` |
| feature/0.9.6-interactions | `76c9a73` |
| feature/0.9.7-environment | `8b71737` |
| feature/0.9.8-hud-audio | `5496ff2` |

## Captures and visual sign-off

Nate is playtesting the Windows build himself and will judge the storm, clock, helm overlay and recorded sounds from play. The eight matched storm screenshots, the comparison sheet and the scaled clock captures have **not** been produced by the integration side. Treat those as open until he reports.

The three diagnostic storm captures from `SquallImage.SquallFillsHorizon` were produced. Front-560m.png shows a broad shelf with rain shafts and no stem or cap, consistent with the revised profile image.

Main is the integration target here at Nate's instruction, so the storm fix was merged to `main` directly.

## Results on the integrated tree

- Tools/Checks: 200 PASS, 0 FAIL at `c3f577d`.
- Edit Mode 144/144 at `c3f577d`. Play Mode 9/10 on the first run (finding 1) and 10/10 on rerun. No Console errors.
- `python Tools/Sound/check_recordings.py`: PASS 64 clips, 44 sources, 13 loop joins. `underway.py` was not run because scipy is not installed on the test PC.
- Editor profile, solo host, 1954 × 746, at `788a815`: median / p95 / p99 of 4.98 / 6.19 / 7.01 ms calm, 4.55 / 5.36 / 6.38 ms swell, 4.93 / 8.00 / 10.35 ms storm. Zero water query misses. The standalone 1080p and multiplayer runs on the performance card are **Untested**.

## Longline 1.6.3 at `a7659da`

Tools/Checks 237 PASS / 0 FAIL. Edit Mode 220/220, Play Mode 25/25. Scripted rack-to-seabed deployment pair PASS on both seats, 12 deployed and settled. Raw recordings for baiting and deployment are attached to the `longline-1.6.3-captures` pre-release (445 MB, kept out of the repository).

## Twelve branches at `f9aba49`

Tools/Checks 237 PASS / 0 FAIL. Edit Mode 218/218, Play Mode 25/25, twice. First fully green run since the storm work landed.

- Ocean: FoamStorm passes (wide search recovers all 4 prior rejects). Turns and reverse with the net PASS; two MP4s returned.
- Crab pots: commit did not compile; fixed on main with a default z of 20. Scripted set-and-retrieve pair PASS, rail 0 N, table 9,035 N.
- Longline: scripted two-deckhand baiting PASS, 12 baited, 0 loose.
- Fishing grounds: scripted Captain and Navigator complete on both seats; chart prompt and shared fix confirmed.
- Processing 1.2.1: tests pass after regenerating the decks. No six-player recordings.
- Helm lighting on eight branches: merged, one duplicated block removed.
- No FFmpeg videos; raw frames kept on the integration PC.

## Scripted pair drills, B3.3 lighting and Northbound FBX at `e3c8371`

Tools/Checks 237 PASS / 0 FAIL. Edit Mode 216/216, Play Mode 23/24 (`WakeImage.FoamStorm`).

- Crab pots: two-process scripted pair PASS on host and guest, four runs including drop and rejoin; Unity forces equal the portable solver.
- Longline: two-process scripted crew drill PASS on both seats, 6 returned, 3 iced; underwater view fixed.
- Blue Heron B3.3: lettering and revision fixed, skipper seat still dark; six-seat drill PASS. Solo 187 fps Minnow, 41 fps Heron.
- Northbound FBX imports (67 meshes, 369,474 triangles, 34.26 m) but faces backwards and is untextured. The six-crew walkthrough trial is not built.
- No MP4s from any of these: no FFmpeg on the integration PC.

## Storm exposure and marine species at `7caacab`

Tools/Checks 237 PASS / 0 FAIL, Tools/Marine 153,818 assertions. Edit Mode 216/216. Play Mode 23/24 in two full runs: `WakeImage.FoamStorm` now fails every time with 2 unresolved projections (was 291 and 57, intermittent).

- Ocean: storm exposure fix makes the helm and exterior readable; four paired MP4s returned. Two main fixes so the branch compiles and the wake tests start.
- Marine species: scene generates, five swim pairs and mackerel and pollock fights played solo. No second seat.

## Bell Point sweep, longline repair, crab pots and Northbound at `af3511f`

Tools/Checks 236 PASS / 0 FAIL, Longline 1,714 assertions, BellBank and CrabPots tools pass, Northbound R6 checks pass. Unity compile clean, Edit Mode 209/209, Play Mode 25/25.

- Bell Point: 300-frame helm sweep captured, no blink at the kiln crossing. No MP4.
- Longline: white picture fixed; solo seabed-to-deck haul finished in 58 s with 6 returned, 3 iced. Follow camera nearly black from 40 to 52 s.
- Crab pots: replay and three manual landings played. Late-brake rail force is 11,330 N in Unity against 27,419 N in the portable check.
- Northbound R6: GLBs not imported, the project has no glTF importer.
- Main fixes: BellBank.csproj after the ocean merge; two stale SeaTrialSmoke expectations after the markings merge.

## Nets corrective pass and B3.3 markings at `6ebef79`

Nets `9c425fd` and `review/heron-minnow-markings` `8adf51c` merged with no conflicts. Tools/Checks 236 PASS, 0 FAIL; Heron `--test` PASS; Loft and Tackle tools run. Unity compile clean, Edit Mode 201/201, Play Mode 23/24: `WakeImage.FoamStorm` failed again in the full run (57 display misses). Sea Trial regenerated twice and B3 regenerated, no Console errors. Blue Heron player rebuilt.

- **Nets** (solo host): leaving the helm at 0.39 zeroes the throttle; paying out at rest shows "Slack piling up" from 6.7 m; stop, no drive while stopped, "Reset & take winch", fresh press to drive all pass. The clipped hint bar is fixed. See the [nets reply](Integration-Reply-1.1-commercial-nets.md).
- **Blue Heron B3.3**: six-seat drill `B31 PASS tick 3720 actions 1/2/17/2/8/8`. Tin Minnow hull name reads correctly on both sides. See the [Blue Heron reply](Integration-Reply-1.4-blue-heron.md).
- Not done: every two-player nets step, the Heron performance comparison, close-up lettering checks, the Tin Minnow Windows player rebuild.

## Storm sailing and longline hauler at `eddb2d5`

Ocean `1a05ef7` and longline `2a81305` merged with no conflicts. Tools/Checks 233 PASS, 0 FAIL. Tools/Longline 1,632 assertions PASS, hauler and bottom traces run. Unity compile clean, Edit Mode 198/198, Play Mode 22/23 on the full run: `WakeImage.FoamStorm` failed once with 291 display misses and passed alone and again straight after `StormSailing.Helm`. Details and captures are in the [ocean](Integration-Reply-0.9.4-ocean.md) and [longline](Integration-Reply-1.6-longline.md) replies.

- **Ocean:** StormSailing.Helm and .Exterior pass. Following score 0.523 astern against 0.002 ahead, two bow strikes in the head sea, none astern, 0 misses and 0 spikes. No video (no FFmpeg on this PC); frames, CSVs and sheets are in [Ocean/Storm-Integration/Unity/Sailing](Ocean/Storm-Integration/Unity/Sailing).
- **Longline:** every solo drill played and passed on state (cod, flatfish, snag recovery, hold request, power cut, emergency stop, steady 5.20 s against priority 4.16 s, underwater drill). **Both longline scenes render almost pure white in Play**, so none of the returned frames show the deck, rope or fish.
- Not done: the Moving front sail with a guest, and every two-player longline step.

## Four branches at `8099f0b`

Ocean `7dbe085`, Blue Heron `4605514`, nets `269f237` and the new power branch `c238da1` merged together. Tools/Checks 232 PASS, Edit Mode 194/194, Play Mode 21/21. The ocean branch did not compile (duplicate `tangent` in HullContact.BuildSurface); fixed on main in `8099f0b`. Power conflicted with nets in SeaTrial.cs and Scenarios.cs; both sides kept. Played: the net winch end to end, the three engineering consoles solo, and the B3.1 six-seat drill in the Windows build (`B31 PASS`). Wake refinement captures returned. Detail in the [ocean](Integration-Reply-0.9.4-ocean.md), [nets](Integration-Reply-1.1-commercial-nets.md), [power](Integration-Reply-1.3-power.md) and [Blue Heron](Integration-Reply-1.4-blue-heron.md) replies.

## Processing 1.2 at `08e688a`

Processing `fdb2b37`: Tools/Checks 218 PASS, Tools/Processing 12 PASS with the 63-row CSV reproduced, Edit Mode 178/178, Play Mode 19/19 including ProcessingSmoke. Both practice decks generate, the Minnow first playtest, the Heron line, service, pump drill and hand table were played and pass, both Windows trials build, and a built guest joined, received a passed tray and was disconnected cleanly. The ring rescue, the uncleared jam and cod hand preparation were not played. Detail in the [processing reply](Integration-Reply-1.2-processing.md).

## Blue Heron 1.4 at `7de8e23`

Blue Heron `1dd46fc`: Tools/Checks 218 PASS, Tools/Heron --test 5 PASS, Edit Mode 175/175 including the four HeronTests, Play Mode 18/18 on Sea Trial. The B3 scene generates with no errors and a hosted Fishing trip starts in the Editor. All five solo exercises, the spill recovery, a two-player join, a six-player join during a spill and the seventh-seat refusal were then played and pass; the Windows practice build succeeds. Spilled crates can block the aisle to P3. Client-driven crew interactions were not played. Detail in the [Blue Heron reply](Integration-Reply-1.4-blue-heron.md).

## Foam lighting and brail trial at `486ac61`

Ocean `7f9e71a` and nets `08cc15a`: Tools/Checks 218 PASS, Edit Mode 171/171, Play Mode 18/18 including WakeImage.FoamDay and WakeImage.FoamStorm. The lit storm wake is almost invisible next to the native whitecaps, and the lit daylight foam reads grey. The nets commit adds only docs and stand-alone tools under Tools/Brail, with no Unity code. Detail in the [ocean reply](Integration-Reply-0.9.4-ocean.md) and [nets reply](Integration-Reply-1.1-commercial-nets.md).

## Ocean adaptive wake at `d613f35`

Ocean `13a7f4b` and `df2ef80`: Tools/Checks 217 PASS, Edit Mode 171/171, Play Mode 16/16. The black wake patches are gone in the adaptive captures at ticks 030, 255 and 475, and posed gear stays in front of the foam. Not yet checked on a live vessel. Detail in the [ocean reply](Integration-Reply-0.9.4-ocean.md).

## 1.9 commercial operations at `046e152`

Merged at Nate's instruction although its handoff withheld authorization. Tools/Checks 217 PASS, Tools/Operations short test passes, Edit Mode 171/171, Play Mode 15/15. One fix on main: the Operations tools project now excludes the Bell core files it also stages. No trace build, two-PC trip or test matrix yet. Detail in the [1.9 reply](Integration-Reply-1.9-commercial-operations.md).

## Ocean follow-up at `8bed33f`

Ocean `b4f3f50` and `cf4d9cd`: Tools/Checks 213 PASS, Edit Mode 167/167, Play Mode 15/15. The depth diagnostic supports depth rejection as the cause of the black wake patches; the deck sheet and grey solid were parked wildlife in the test fixture and are gone. Detail in the [ocean reply](Integration-Reply-0.9.4-ocean.md).

## Combined pass at `185e6c4`

Ocean `60f4688`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8` were merged and tested together: Tools/Checks 209 PASS, Edit Mode 167/167, Play Mode 14/14 on the first run after regenerating Sea Trial. Each branch has a reply with detail and captures:

- [Ocean](Integration-Reply-0.9.4-ocean.md): three open rendering issues (black patches over the wake, a dark sheet across the deck at departure, a grey solid in the wake).
- [Bell Bank](Integration-Reply-1.5-bell-bank.md): tests pass; the water flicker report is not yet investigated.
- [Longline](Integration-Reply-1.6-longline.md) and [nets](Integration-Reply-1.1-commercial-nets.md): no issues found; play checks not done.

## Wake pass `93ffef0` · integrated at `6af5af2`

- Merged cleanly. The 0.9.8 sound code in HullContact is intact. No scene regeneration was done. Sailing.asset reads Wake Seconds 24 and both foam maps load from Resources.
- Tools/Checks: 208 PASS, 0 FAIL. Unity 6000.0.58f1 compiled with no errors. Edit Mode: every Minnow test passed. Play Mode (Minnow.PlayTests, open Editor): 11/11 on the first run, including `WakeImage.CalmPortTurn` and `OceanSmoke.NativeDisplacementContactAndCut`. No Console errors.
- The four revised captures are in [Ocean/Wake/Unity](Ocean/Wake/Unity). The stern stays connected and the outer trails open through the turn.
- **Finding for the ocean owner:** all four frames show opaque black, hard-edged patches scattered over the wake, largest near the stern at cruise (Exterior-030.png). The cause is not diagnosed.
- Not done: the previous-build capture set for comparison, the helm and C-camera passes, rough water, astern, tow, guest join, the Frame Debugger check and all timings.

## Findings for the owners

1. **OceanSmoke.NativeDisplacementContactAndCut is intermittent.** It fails at OceanSmoke.cs:44 with `fx.Stations` equal to 1 on the first Play Mode run after each scene regeneration and passes on an immediate rerun. Seen five times since the 0.9.3/0.9.4/0.9.7/0.9.8 updates of 19 December. Not changed here.
2. **Lid seat animation against the 0.9.5 lid check.** FishView.Passing now starts the seat animation only when the slot count rises by exactly one. A load or reset shows lids in place, which the 0.9.5 smoke test requires. Commit "Seat only a single newly stowed box so loaded or reset lids show in place".
3. **Moving squall text in the 0.9.8 deck HUD.** The 0.9.4 "core in N s" wording and spatial ETA were ported into the 0.9.8 squall notice in SeaTrial.Danger.cs. The old "Rain band" and "Squall overhead" banners were dropped because the 0.9.8 HUD has no storm-overhead notice.
4. Physics warns that the WesternShore mesh has triangles longer than 500 units.

## Builds

**One player with every trial.** `Minnow/Build all trials in one player (Windows)` builds `Build/AllTrials/Minnow.exe` with a first-screen menu (`TrialMenu`) over whichever generated trial scenes exist: Tin Minnow, Bell Bank, Blue Heron, both processing decks, Needle Sound, Northbound pots, marine species practice. Each trial is unchanged and still runs as its own practice scene on its own protocol. `-trial <number or title>` skips the menu, so scripted launchers can add it to their existing flags. Left Ctrl + Left Shift + M restarts the program back at the menu. Generate each trial's scene first; missing ones are left out with a warning. Screens in `Docs/AllTrials/Sheet-AllTrials.jpg`.

Windows test builds are published as GitHub pre-releases. `v0.9.8-test1` is `788a815` on protocol 16. A newer build follows this note.
