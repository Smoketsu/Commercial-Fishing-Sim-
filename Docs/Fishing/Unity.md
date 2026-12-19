# 0.9.2 fishing overhaul · Unity handoff

## Follow-up for the integrated HUD

For a project that already includes fishing through `54f6690a`, apply only the follow-up commit on `feature/0.9.2-fishing` after that revision. The fishing fix applies by three-way integration to `788a8156`. Keep the current network protocol, HUD scale preference, deck reservations, sound, passing and interaction changes. No asset regeneration or scene change is needed for this fix alone.

- Run the new **DialMatrixTests.NeedleFollowsFace** Edit Mode cases and the **ScaledDial** simulation. In Game view play at 1280 × 720, 1920 × 1080 and an ultrawide resolution. Change F1 HUD scale between 90%, 100% and 124% and resize during a fight.
- Reproduce the reported view by easing until SLACK. Check for a white indicator across the blue end, then wind through green into yellow. Confirm the needle stays on the arc through a run, the badge remains inside the bend and both direction triangles keep the same height. The prompt and subsequent HUD elements must stay upright. Check again after a pass.
- The old code rotated an already scaled draw around a pivot in logical units. The fishing draw now builds the full indicator pose in logical coordinates, composes it with the current HUD matrix once and restores the parent in a finally block. The preview uses the inverse of that same pose.
- **For the 0.9.8 owner** the integrated `SeaTrial.Panels.cs` also uses `GUIUtility.RotateAroundPivot` in Symbol and its Stroke helper. Check the clock, bearing arrow, box and caption glyphs at non-unit scale. If strokes detach, use `parent * Matrix4x4.TRS(pivot, Quaternion.Euler(0,0,degrees), Vector3.one) * Matrix4x4.Translate(-pivot)` with a logical Vector3 pivot and the immediate parent at each nesting level. Restore each parent after its draw. These deck-owned methods are outside the fishing change.

## Standalone milestone build

Use the complete `feature/0.9.2-fishing` branch. Base main was `7ad96af66b6cd133ce7b7f4d87fa047f600df93b`. Keep other development branches separate. [Portable results and reproduction](Results.md) cover the matched fights, network model and first-quota risk.

1. Preserve local Unity edits and back up Payday. Use [the existing setup](../../README.md#first-launch-on-windows) in a separate Unity 6000.0 LTS HDRP project. Copy the branch's Assets/Minnow including metadata and run **Minnow → 1 Generate and open Sea Trial**. No new packages, bindings or Inspector assignments.
2. Run Edit Mode (83 scenarios) and Play Mode. Build once via **Minnow → 2** and distribute that exact Windows build. Keep protocol 15 and CFY4. An older client could connect but would show the old cues.
3. **Start with Host practice and a fresh player.** Give only the goal of getting one fish into the ice chest. Record time to first dip, strike, rail and deposit. Check the five-minute goal. Ask what the arrow meant, what made them ease, why a fish escaped, whether their view felt comfortable and whether they want another cast.

## Controls for the second attempt

**R** takes the rod. Aim at a school and click **LMB** to cast. Release, wait for the full dip and click **LMB** to strike. Hold **LMB** to wind. Follow the arrow sideways. Lower toward the water and lift back to level with a small mouse sweep. Wind on the way down to keep the gain. During a run or overload hold **RMB** to ease, then return to **LMB** for slack. At the rail release and click **LMB** again to swing aboard. The existing deck pickup, ice chest and packing sequence follows.

**B** still changes bait before casting. **G** parks a live rod, **X** cuts the line. **R** requests or accepts a pass, **Q** vetoes. F1 leaves the host simulation running. F3 shows hook ID, revision, depth, slack, pull, load, payout and pitch.

## Revised meter and camera

The tension dial is 36% larger and sits near the right edge, clear of the cranking hand. The tapered dial reads from blue at the bottom through green and yellow to the upper red end. Follow the white indicator. The brighter, larger triangle gives the direction to turn. If both arrows are outlines, hold your heading. The action below the dial tells you when to raise, lower, ease or recover slack.

**F1 → Fishing focus and gentle zoom** is on by default. It follows only your fighting fish. At the default 78° vertical FOV, the lens eases to 62°. Zoom stops at 55°. The view places the fish slightly left of the rod and follows the water over the hook with a limited sideways correction. Look away to release focus or switch it off to keep the normal camera. Command yaw, pitch, host pressure and pump credit remain independent.

Regenerate the tackle palette so the brighter silver flank is baked. As the hooked fish turns, watch for a flash below the surface and a tail kick in the shallows. The owner gets an extra reflected color boost on the three opaque fish meshes. It fades on deep dives and clears on a handoff or lift. Verify natural occlusion by waves, the rail and the hull. Check the brightening in sunlight and heavy weather, then pass the rod. Confirm the other fish, gloves and deck gear keep their normal colors. No HDRP water settings change.

Compare on and off while standing and crouching. Pump toward the horizon, then back toward the water. Check the upper guide, the left hand, the white indicator against the yellow band, clearance from both gloves through a full crank at 4:3 and 16:9 and arrow contrast against foam. Look away during a run. Verify a clean return after a pass, cut, overboard, F1, reset, disconnect and lift. Check the animation near the rail where the viewing angle changes fastest. Confirm the camera feels comfortable through a whole tub.

## Live checks still needed

- **Solo** at 1080p, muted and with sound. Compare a tap to a true bite and Quick Strike. Look for one owner mark and one drag burst. Try both baits, FOV 55/78/105, reduced roll, low sensitivity, looking away, monochrome, light sky, foam, swell and storm. Check grip, sleeve, crank and line continuity, marker clamping and the HUD near work prompts. Test holding LMB, pulsing, following only the prompts and recovering from excessive ease. Delay the return to winding until a fish slips away.
- **Two players** on LAN, then [100 ms RTT and 2% loss](../Testing.md#100-ms-and-2-link). Switch during a dip, a run and a half-raised stroke. Test consent, veto, walk-away, F1, park, overboard, disconnect and rejoin. The crew sees the splash and rod. Only the angler gets the strike cue. No replay on rejoin, no extra stroke or renewed fish. Compare F3 IDs. Verify one swing, pickup, deposit and contribution, then sale, payroll and reload.
- **Six players** with one build and six open mics. Strike together, cross lines, pass a rod, reserve four lifts, park two alongside and finish after stowage. Check fresh-player throughput across a Q1 trip. Profile 25 Hz world traffic, 50 Hz inputs, actual NGO and transport headers, drops, oversize warnings, HDRP sample counts and frame time. Send the Unity patch, branch SHA, test XML, logs, first bad tick and both recordings for a mismatch.

## Shared edits to reconcile

- `SeaTrial.Controls.cs` adds the F1 option and calls FrameFishing at the end of the normal first-person CameraPose. Keep 0.9.3's EyeMotion after CameraPose. Hide the crosshair and generic prompts during the owner HUD. `SeaTrial.cs` prepares and releases dial textures, destroys the bite clip and clears focus on recovery or disconnect. No changes to input capture or network handling.
- `Tests/Scenarios.cs` registers ten new cases. `Tests/CommsScenarios.cs`, `Tests/FightScenarios.cs` and `Tools/Checks/FightBench.cs` pass separate state to each direct solver call. `Tools/Checks/Program.cs` registers both benchmarks. Keep sibling registrations. `AnglingBench.cs` waits for observed deck contact within a deadline.
- The state lives in Watch per rail. Use a distinct `FightState` per hook in custom direct tests. Keep the same state through transfers. No changes to CrewPeer, the wire layout, saves, movement, ocean, hull, stowage, pricing, quota or XP rules.
