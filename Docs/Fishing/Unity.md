# 0.9.2 fishing overhaul · Unity handoff

Use the complete `feature/0.9.2-fishing` branch. Base main was `7ad96af66b6cd133ce7b7f4d87fa047f600df93b`. Keep other development branches separate. [Portable results and reproduction](Results.md) cover the matched fights, network model and first-quota risk.

## Build

1. Preserve local Unity edits and back up Payday. Use [the existing setup](../../README.md#first-launch-on-windows) in a separate Unity 6000.0 LTS HDRP project. Copy the branch's Assets/Minnow including metadata and run **Minnow → 1 Generate and open Sea Trial**. No new packages, bindings or Inspector assignments.
2. Run Edit Mode (78 scenarios) and Play Mode. Build once via **Minnow → 2** and distribute that exact Windows build. Keep protocol 15 and CFY4. An older client could connect but would show the old cues.
3. **Start with Host practice and a fresh player.** Give only the goal of getting one fish into the ice chest. Record time to first dip, strike, rail and deposit. Check the five-minute goal. Ask what the arrow meant, what made them ease, why a fish escaped, whether their view felt comfortable and whether they want another cast.

## Controls for the second attempt

**R** takes the rod. Aim at a school and click **LMB** to cast. Release, wait for the full dip and click **LMB** to strike. Hold **LMB** to wind. Follow the arrow sideways. Lower toward the water and lift back to level with a small mouse sweep. Wind on the way down to keep the gain. During a run or overload hold **RMB** to ease, then return to **LMB** for slack. At the rail release and click **LMB** again to swing aboard. The existing deck pickup, ice chest and packing sequence follows.

**B** still changes bait before casting. **G** parks a live rod, **X** cuts the line. **R** requests or accepts a pass, **Q** vetoes. F1 leaves the host simulation running. F3 shows hook ID, revision, depth, slack, pull, load, payout and pitch.

## Live checks still needed

- **Solo** at 1080p, muted and with sound. Compare a tap to a true bite and Quick Strike. Look for one owner mark and one drag burst. Try both baits, FOV 55/78/105, reduced roll, low sensitivity, looking away, monochrome, light sky, foam, swell and storm. Check grip, sleeve, crank and line continuity, marker clamping and the HUD near work prompts. Test holding LMB, pulsing, following only the prompts and recovering from excessive ease. Delay the return to winding until a fish slips away.
- **Two players** on LAN, then [100 ms RTT and 2% loss](../Testing.md#100-ms-and-2-link). Switch during a dip, a run and a half-raised stroke. Test consent, veto, walk-away, F1, park, overboard, disconnect and rejoin. The crew sees the splash and rod. Only the angler gets the strike cue. No replay on rejoin, no extra stroke or renewed fish. Compare F3 IDs. Verify one swing, pickup, deposit and contribution, then sale, payroll and reload.
- **Six players** with one build and six open mics. Strike together, cross lines, pass a rod, reserve four lifts, park two alongside and finish after stowage. Check fresh-player throughput across a Q1 trip. Profile 25 Hz world traffic, 50 Hz inputs, actual NGO and transport headers, drops, oversize warnings, HDRP sample counts and frame time. Send the Unity patch, branch SHA, test XML, logs, first bad tick and both recordings for a mismatch.

## Shared edits to reconcile

- `SeaTrial.Controls.cs` skips the work strip and generic prompt when the fishing HUD owns the action. `SeaTrial.cs` destroys the generated bite clip on teardown. Neither changes camera motion, input capture or network handling.
- `Tests/Scenarios.cs` registers five new cases. `Tests/CommsScenarios.cs`, `Tests/FightScenarios.cs` and `Tools/Checks/FightBench.cs` pass separate state to each direct solver call. `Tools/Checks/Program.cs` registers both benchmarks. Keep sibling registrations. `AnglingBench.cs` waits for observed deck contact within a deadline.
- The state lives in Watch per rail. Use a distinct `FightState` per hook in custom direct tests. Keep the same state through transfers. No changes to CrewPeer, the wire layout, saves, movement, ocean, hull, stowage, pricing, quota or XP rules.
