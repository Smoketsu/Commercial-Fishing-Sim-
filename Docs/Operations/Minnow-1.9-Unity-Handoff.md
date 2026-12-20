# 1.9 Unity handoff • private trial

**For the Unity integration owner.** Preserve your current integration checkout, benchmark build, generated scene and original profiles. This review used main `13275557ba6375d1f417c2629348cac3f6715a17` and local branch `integration/1.9-commercial-operations`. No merge, publication or migration is authorized. Recheck your current base against `revisions.csv`. Handback is pending.

## Import and reproduce

The ZIP contains a local Git bundle, a small game-only patch, logs and a self-contained portable source tree. Use the bundle for the full 1.9 branch or the patch for the existing game fixes and instrumentation. Do not apply both. The bundle requires the base commit. The portable tree needs no Git remote or Unity installation.

1. From the unpacked ZIP on a machine with .NET 8 and Python 3.10+, run `python Portable/Tools/Operations/reproduce.py`. Use Python 3.12 for the closest match. The runner writes only test outputs and temporary profiles. For the short integration test use `dotnet run -c Release --project Portable/Tools/Operations`. Review `Portable/Docs/Operations/Evidence`. An individual test failure exits nonzero. Keep assertions enabled.
2. From a disposable full repository clone with the exact base available, run the following with the ZIP contents one level above the clone. These commands use a new worktree and leave the current branch alone.

```sh
git bundle verify ../Operations.bundle
git fetch ../Operations.bundle refs/heads/integration/1.9-commercial-operations:refs/heads/review/ops19
git worktree add ../ops19-trial review/ops19
```

3. In that worktree, `python Tools/Operations/stage.py` materializes only pinned portable C# files. Fetch the ordinary feature refs first if those commit objects are missing. The ZIP already contains these dependencies in Portable. Do not copy Tools into Assets. The company changes are confined to four Core files, two runtime trace hooks and three regression files. They do not install the commercial tools as live gameplay.
4. Use the team's separate Unity 6000.0.58f1 HDRP project with HDRP 17, NGO 2.4.4, Transport 2.5.2, Input System 1.14.2 and Test Framework 1.4.6. Use Tools/Install.ps1 only on a fresh template. Generate and reopen **Minnow → 1 Generate and open Sea Trial** twice. Record first-open and repeat Console, Edit Mode, Play Mode and Windows build results separately. Check OceanSmoke.NativeDisplacementContactAndCut on both opens. Record the opaque black wake patches reported in the owner’s Exterior-030.png at main 1327555, and inspect the foam in Frame Debugger. The generated benchmark and existing checkpoints must stay separate.
5. For trace builds define `MINNOW_OPS_TRACE` on host and guest. Use **Minnow → 2 Build Windows test player** once and distribute identical binaries privately to approved testers. Use protocol 17 on a trusted LAN, UDP 7777. Marine practice uses protocol 1801 on 7788 in its own scene. Do not add its NetworkManager, standalone Bell controller, longline bootstrap or practice receiver to Sea Trial. Remove the trace symbol before performance captures.

## Two reproducible paths

**Good trip.** On two PCs start a fresh company slot, join at the desk and appoint the guest captain. Sign with two online. Take the helm with E, W/S throttle, A/D rudder, C exterior. Hold N at the chart, compare passes and share the mark. Use R at a rail, click to cast and strike, hold left to reel and ease with right. Lift, grab with R, open the chest with E and deposit with R. Ice, seal, carry and stow at the pad with R. Before returning, confirm that secured value has not increased banked credit. Return inside the four lamps below 2 knots with no docking talent. Use M, then hold H for 0.85 seconds. Repeat the bell. At settlement give one crew member $0, sign once, reconnect and compare cash, credit and wages. For deterministic commercial evidence the short runner exercises twelve fish, a blocked third scoop twice, one rearmed brake and three latches worth $300. Unity still needs the net controls and later purchase screens.

**Failed trip.** In another disposable slot stow a box and keep an additional loose fish. Miss tick 63,000. A fresh secured mackerel box sells for $50 cash, the loose fish disappears and credit stays zero. Repeat with a sinking at expiry. Cash and credit from that trip must both be zero. During recovery delay the report independently, skip the tow, reconnect, reopen the host profile before payroll and pay once. Check that the paid day cannot replay and an unfinished sailing day does replay. Unsaved practice F2, Shift+F2 and Ctrl+F2 exercise sinking, wipe and late presentation only. Use the portable deadline tests for exact ticks.

## Test matrix and release gates

- Two, four and six people first, then three and five. Use private, matching players and 100 ms measured RTT with 2% loss each way. Run 20 pickup, fall, ring rescue and reboard cycles per playable hull and crew size. Rotate the guest at the winch. Repeat with a retained brake, two moving totes, emergency stop, disconnect and rejoin. Record failures, corrections, deck jitter, blocked controls and all forced resets.
- Reproduce UnpaidGuestReturn with a different host callsign after an unpaid sale. Drop the original captain. Nominate a connected manifest member and pay an offline seat. Verify only one signed receipt and XP grant. For ExposureSurvivesThrow, hold until just before four minutes, release toward the open chest and verify $20 after crossing the threshold, then $12.50 at eight minutes if still warm.
- After the gameplay adapters exist, verify two wells, old epoch and duplicate tip, 6/6 board with pump priority, manual diversion, explicit restart and exactly one cut after 14 seconds. Try B-end hook 07 snag and hook 06 support. Refuse a full table, disconnect and retry with the original air stamp. Keep S1 rack and sorter mutually exclusive. Measure B3 wheel sightlines, both exits, hold ladder, gangway, rescue gate and a large halibut at the bench.
- Check an untimed pier, zero-wallet standard departure, stale quotes, simultaneous confirmations, incompatible fit, suspended write, reload and reconnect. Revalidate actor and compatibility from the host. Never trust a client-supplied amount, stock mask or cargo payload. Check Bell chart reset, hidden species, water flicker, both wake views, first-person gauge suppression, exterior instruments, fishing HUD at 16:9 and ultrawide, voice input switching, radio dropout and alarm priority.
- Run the 0.9.9 card in a regular 1080p Windows build on matched hardware. Record three runs, p95 at most 20 ms ordinary and 25 ms storm, p99 at most 33.3 ms, allocations, backlog, corrections and network traffic. Investigate regressions over 10%. No live performance result is included.

## Capture and rollback

Use one log segment per peer per session. Run `python Portable/Tools/Operations/compare.py host.log guest.log timeline.csv`. Rows retain receive order per peer. Match on company generation and report revision, using world tick and epoch to inspect ordering. The tool checks shared balances, signature, stage, wages and final convergence. It cannot certify inventory, account identity, packet loss or XP. Correlate with the game's existing Minnow QA records. Capture logs and video from both PCs, including one complete successful and failed return. No live trace or Unity screenshot is included here.

Stop progression on a duplicate item, debit, payout, missing save, stranded player, bypassed gate or inaccessible settlement. Close the disposable project and return to the preserved checkout and original save directory. Discard only the disposable profiles. Never promote .ops19 files into company saves or roll an old backup over a completed transaction.
