# Processing and Automation · Unity integration handoff

**[1.2.1 Unity retest and six-player recording request](Processing-1.2.1-Unity.md)**

**Original integration trial, 20 December 2026** · `feature/1.2-processing` based on [main 89f06cc](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/89f06cc8930a541990f8776fa6660221c3270b46). [Matched runs](Processing-1.2.csv) · [Host rules](../Assets/Minnow/Core/Processing/Processing.cs) · [Line](../Assets/Minnow/Core/Processing/ProcessingPlant.cs) · [Practice](../Assets/Minnow/Core/Processing/ProcessingTrial.cs) · [Checks](../Tools/Processing/)

**First playtest** — Stop the lift with eight mackerel aboard. Draw the older well, pass the tray to a friend and call out the free count. Interrupt the job for a rescue. Finish with 12 fish, three latched boxes, $300 secured and $0 banked. Then switch boats. When the cutter stalls, see who voluntarily walks across to the hand table.

This is an importable Unity practice implementation. No company fitting, published build, purchased kit, save migration, production RPC change or automatic merge. Use the standard Sea Trial configuration for practice. Leave the production protocol and commercial symbols unchanged. The two practice executables have their own network prefabs and isolated build identifiers, 1211 and 1212. Never distribute them as a Sea Trial update.

## Open the trials

1. From the repository root, run the commands below to create a disposable worktree and run the portable checks. Import from that worktree. Skip the offline bundle and patch when using GitHub.
2. Follow the [Windows installation](../README.md#first-launch-on-windows) in a clean Unity 6000.0 LTS High Definition 3D project with HDRP 17, Input System, NGO 2.4.4 and the repository transport dependencies. The integration team's last reported editor was 6000.0.58f1. Preserve local projects and saves.
3. Generate Sea Trial once from the Minnow menu. Select **Minnow → Processing 1.2 → Generate both practice decks**. This opens copies, removes the SeaTrial controller in those copies, reuses the camera, lighting, water, boat art and crew, and bakes 21 model groups and two species-practice fish (full detail in hand, 4,000 triangles in the trays, simpler far away; `Tools/Processing/tray_fish.py` makes the tray version) under Assets/MinnowGenerated/Processing. The menu finishes in Minnow.unity. Double-click Heron.unity there for the other trial. Regenerate twice and confirm one ProcessingDeck, one NetworkManager and one active camera. Runtime builds one set of station objects beneath the moving deck.
4. In Play mode select **Host practice**. A second identical instance can join by IPv4. For two Windows players use **Minnow → Processing 1.2 → Build both Windows trials** with Windows build support installed. Look under Build/Processing/Minnow and Build/Processing/Heron. Use the same trial on every PC, on a trusted test LAN. Default UDP ports are 7791 and 7792 respectively. Esc opens a local menu. Host F8 resets the drill and increments its epoch. Shift + F8 on Heron supplies six cod scoops.
5. Run Edit Mode ProcessingTests and Play Mode ProcessingSmoke. Generate the scenes first or the smoke test will skip. Repeat the existing Sea Trial suites separately, retaining first failures. See [integration status](Unity-Integration-Status.md) for known issues, including the intermittent first ocean smoke run.

```powershell
git fetch origin refs/heads/feature/1.2-processing
git worktree add --detach ../Minnow-processing-test FETCH_HEAD
cd ../Minnow-processing-test
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Processing
```

The second runner writes processing.csv and parts.json in Tools/Processing/bin/Release/net8.0/Evidence. The first contains all 63 runs. The second exports the same fabrication primitives the editor consumes. The renderer in the review ZIP uses separate staging and cameras.

## Controls and examples

| Situation | Operation |
|---|---|
| Move and interrupt | WASD and mouse. Hold Q to brace. Within 0.85 m, a braced free player stops a parked tray. G parks a tray or returns a carried Minnow box. R recovers a tray. Aim at a free friend within 1.65 m and R passes a tray, including closed Heron boxes. |
| Receive | The scripted lift presents four fish at a time. Face the orange post aft of the hopper and E toggles the persistent brake. Aim at well A or B, set a draw limit with 1–4 and press R. Clip another compatible partial load into the same tray. A raised flag signals six or more aboard. Free counts include reservations. Seconds beside each well show its oldest exposure. |
| Minnow | Walk forward along port to the ice chest. E opens the lid. R deposits only what fits. R with free hands ices, seals, then lifts in separate actions. Ice and seal also accept mouse guidance. Look down at the gold pad and R stows. A partial uses one locker. No cutter or compulsory sort for mackerel. |
| Rescue on Minnow | Brake and park. F6 sends the local sailor overboard. Stand at the starboard ring, E takes it, aim and left-click to throw. The swimmer uses E beside the ring. Hold left at the rack through the tow and let the climb complete. Retrieve the parked tray. Direct ladder use is also available. |
| Heron hand table | Face the starboard board and R lays down the tray. Aim along its length to select a fish. Hold left and draw left for silver mackerel or right for cod. Release to place. A short tap assists. Right-click before release cancels. A wrong route leaves the fish available. R sweeps a uniform group. E at a sorted bin returns one to the board. |
| Prepare or bypass | At the cod guide, aim at a whole cod. Pull down to the near stripe and release when the guide turns green, or tap for assistance. A short unfinished stroke can be retried. Each fish earns the premium once. R collects the bin. Take uniform whole fish straight to the chest to skip cutting. A tray can hold prepared and whole cod together. |
| Heron machinery | R feeds the port sorter. With empty hands R changes the cod route between cutter and whole. Left-click diverts a waiting sorter load onto an empty hand board. A second runner can take new trays there directly. Inspect the cutter queue and output. R refills ice at the icer. At the output R seals, R lifts, R stows at the next pad. |
| Service | E stops or restarts a machine. At 70% debris appears. Stop and R clean before 100% or the cutter jams. Fast feed, more cod and interrupted cuts raise debris faster. Stop, clear, then E restart. The inlet retains its batch. Clear requires a stopped drive. Remove blocked output instead of servicing a healthy machine. |
| Power drill | With fast lift enabled and cutter running, E at the aft starboard mock pump. The cutter holds its progress and product. Work the bypass, switch the pump off and E locally restart the cutter. Restoring capacity alone leaves the trip latched. |

Two players can alternate receiving and packing. At four, split routing, receiving, icing and stowing. At six, rotate the lift stop, table, cutter, ice, runner and engineering jobs every two scoops. The practice rig has no functioning helm, rod inputs, voice channel or separate winch operator. For mixed rod and net concurrency use the portable tests until integrated. Assign steering and net operation only in the combined vessel test.

## Boundaries for integration

**Current main** — The offline review started at 5d258d7. This branch retains the integrated `CatchHold.Land(int exposure)` and reserved-slot checks in FirstFish.cs. The Unity rules live under Assets/Minnow/Core/Processing in Minnow.Core. Keep the separate Tools/Operations/Processing fixtures outside Assets. Their plant has extra host clock and power callbacks for the commercial ledger. Copying those files into the Unity project would duplicate types. Practice uses the original independent clock and mock power. The Heron practice deck is a clearance rig, separate from the full Blue Heron acceptance scene.

**Grounds and net** — Reviewed [1.1 at 70bd886](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/70bd8864b5f7044254747ee8b2d542a37672564b/Docs/Commercial-Net-Fishing-1.1.md) and [the shared-stock contract](DynamicGrounds-0.9.10.md#future-net-contract). That branch contains a standalone bench. It assigns the only hopper to 1.2. Replace Drill's scripted PresentScoop and swing with a host adapter on that branch. Keep these operations in order.

1. The grounds ledger belongs to Watch.Grounds. The net closes one reservation per committed capture. Pass a unique lot token scoped to the set and trip. Map set and lot to one positive long using a host table. Keep a fresh scoop token, source revision and original zero-based offsets in that lot. Do not reuse an offset after a spill.
2. Call Line.Offer once per slice with trip, epoch, scoop, lot, first offset, revision, one to four species and host Hold.Clock stamps at first air. Zero is valid. The intake holds the pending slice for the sender until accepted. The net still supports its weight. A return to water keeps those stamps. A duplicate range is refused. Use Left and Source to reconcile before sending more.
3. Call Transfer with a new operation ID, current source and line revisions, authenticated operator, well and Intake.Reserve. A ten-second lease reduces available space. The net validates swing, gear state, outlet inside the rim and relative speed below 0.3 m/s. OverRim accepts hull-local outlet and relative velocity. Subtract Frame.At once. Pass that host result as tipSafe with Intake.Tip and a distinct operation ID. The scripted fixture prescribes a centered safe tip.
4. Retain the first Result for every retry. It contains accepted, remaining, lost, reason and new line revision. After a refusal, use a new action when space changes. Normal overflow stays with the sender. Only a net-side guarded override of at least 100 host ticks can count real excess as lost. Cancel releases reservations. Cut discards only outstanding fish in that lot. A landed tray survives. Disconnect before Watch.Leave. Finish closes the intake on sale, wipe, tow or reset and classifies remaining unsupported inventory as losses. The trial never writes payroll.
5. Example with two mackerel in the hold and one pending hook — a full tray lands one, retains three and cannot be iced while the hook is pending. The existing Watch path locks grade, seals, carries and latches. CatchHold.Land(int exposure) preserves age. Ordinary Land() still records the current clock. Existing payday controls the on-time active tub, half-price secured late sale and zero disaster sale.

**Engineering** — Implement IPower.Allocate in place of SixUnits. In Fast the mock reserves 2 for winch, 1 for sorter, 2 for cutter and 1 for icer. Pump demand of 2 has priority over the cutter. A braked winch releases its mock demand. R at the lift brake toggles Steady, halving lift and cutting rates while reducing both requests to one each. Grant carries individual awards and a reason. This is a fixed six-unit load test, with rated requests even when machinery is idle. Drive periods are 200, 400 and 300 ticks at 50 Hz. A single cod buffer decouples the first two stations. Progress survives a power interruption. Uniced fish continue aging. The icer needs an available output to release and freeze the batch. The hand chest has independent ice. Keep breaker state, winch braking and actual refrigeration with engineering.

**Vessel and animation** — Local metres with +X starboard and +Z forward. Horizontal centers and operating locations below. Test clearance with real hull colliders and moving crew. The Heron is a 7 × 9.6 m test platform.

| Fitting | Center X, Z | Footprint and working height | Approach or service |
|---|---|---|---|
| Minnow intake | −1.78, −3.49 | 0.72 × 0.78, rim 0.85 | Inboard at X −0.86. Gate centers at Z −3.66 and −3.32. Keep the port swing clear. |
| Minnow chest | −1.64, −0.35 | 0.85 × 1.25, rim 0.708 | Existing 87° lid, IceAccess and Deck.Pad. Use X −0.82. |
| Heron intake | −2.45, −3.00 | Same two-well unit | Approach from X −1.48. Brake aft at Z −3.65. |
| Sorter, cutter, icer | −2.45 at −1.65, −0.15, 1.35 | Each 0.89 × 1.44, bed 0.90 | Inboard controls, service from X −1.45. Feed aft, release forward. Buffer at −0.94. Output at 2.65, Y 0.88. |
| Table, silver bin, cod guide | 1.65 at −1.40, −0.58, 0.25 | Each about 0.78 × 0.78, top 0.90 | Work either side from X 0.68 or 2.64. Chest at Z 1.65, Y 0.82. |
| Heron pump and pads | 1.80, −3.35 and X ±0.80 | Pump head 1.0. Pads at Z 3.85 minus 1.25 per row | Keep center route clear. Twelve flush test positions. |

Tray handle centers are ±0.344 m from center at Y +0.113. For observers the carry center sits 0.51 m forward at Y 1.015 or 0.89 when braced. The local view shifts the load left 0.22 m, down 0.13 m and back 0.13 m for pad visibility. Hook the existing crew skeleton to these anchors. Current wrists are procedural proxies. Decorative fish have no rigidbodies. The trial prescribes roll, pitch and heave. Before enabling production hull reaction, apply each supported fish's 0.6 kg once at its current support. Vessel already counts the hold and pads. Verify 1.1 fender, chock, casting socket mask, pendulum and full sweep separately.

**Networking** — ProcessingPeer is used only by the two copied scenes. Sender ownership, current seat, epoch, sequence, aimed station, reach, hands and snapshot revision guard actions. Station mutations serialize on host arrival. A concurrent loser can retry after refreshing. Sort, sweep, guide strokes, chest icing and chest sealing check the source station revision. Other actions still use the line revision. The practice wire rejects repeated sequences. The underlying transfer cache replays original results. The 629-byte complete picture every third host tick costs about 10.48 kB/s per guest before transport. A guest accepts newer epoch/tick pairs and suppresses past action audio on its first baseline. A returning practice guest gets a new seat. Persistent profile restoration remains company work. No change to WorldRpc. Test coalescing, allocations, packet loss, reconnect poses, arm clipping and cue timing before considering production.

**Economy** — Keep cod in the comparison line. Its integer cents support $160 whole and $200 prepared boxes. Mackerel grades are $25, $20 and $12.50 at 0, 12,000 and 24,000 ticks. A single existing batch byte holds at most $127.50. Future cod and herring support requires a separately approved versioned representation with species, exact cents, receipt validation, checkpoint conversion, public reports and compatibility tests. No such migration is included.

## What the tests establish

The original review printed 208 PASS lines before and after. On the updated base the [processing rerun](Processing-1.2-checks.txt) reproduced the 63-row CSV byte for byte. The processing runner exercised actual Watch, ground reservations, held rod deposit, CatchHold, Payday, disk checkpoints and signed wages. In the shared population case ten fish supplied two rod reservations and eight net fish. Four were stowed, four cut away, one rod landed and one released. The ledger ended at nine captured and one available. Duplicate transfers changed neither count. A separate partial test retained a tick-zero stamp through both thresholds and produced $133 on time, $48 late and $0 on flood or wipe.

The 50 mm floor search reached all stations and pads from the aisle in 10,524 Minnow and 14,893 Heron samples. It excludes crew obstruction and the 1.1 drum. Each of 2, 4 and 6 seats ran 20 delayed transfers with a brake, peer handoff, park, ring rescue, recovery and three latches. All 60 reconciled. Simulated drops were 21/981, 23/983 and 14/974 at independent 2% per leg with 50 ms one-way delay and 100 ms retries. The runner quantizes delays to host ticks, uses scripted station positions and direct rescue inputs, and rejects a replayed old picture. It does not send real packets or measure physical walking times.

| Four crew, seconds to last latch | Manual | Powered | Mixed |
|---|---:|---:|---:|
| Two mackerel | 7.18 | 14.88 | 7.18 |
| Twelve mackerel | 16.66 | 28.66 | 28.66 |
| Eight cod and eight mackerel | 37.52 | 54.30 | 35.60 |
| Sixteen cod at 224 seconds of age | 52.64 | 50.32 | 21.40 |
| Twenty cod with blade fouling | 63.96 | 61.90 | 42.32 |
| Sixteen cod, pump and rescue workload | 52.64 | 60.04 | 40.46 |
| Thirty-six cod | 108.12 | 97.34 | 69.02 |

The aging run paid the same estimated $640 either way. Fresh whole cod matched the value of prepared cod after a grade drop. Preserve this choice for playtesting. The six-person powered run left one seat with 92.66 cumulative unassigned seconds. Give that person another ship duty before adding a faster machine.

The 63 scheduler runs share arrival timing, initial ages, roll, 12 slots and a 90-second comparison marker. Six runs exceeded it. The scheduler continues to completion. Timings are assumptions in Comparison.cs, including 2.36 s per preparation stroke, two seconds to ice and 1.70 s to stow. They are not enforced player cooldowns. The pump case reserves two six-second crew tasks. Idle is cumulative unassigned time, an upper bound on involuntary waiting. Decisions count selected route, handling and recovery actions. Neither measure establishes enjoyment. No simulated spills occurred with the conservative tipping policy.

**Sixteen seconds** — Independent cycle capacity is four sorts and two cuts. Starting cold with all stations empty completed four sorts, one cut and zero iced boxes. The fourth sorted load waited at discharge. Priming the cutter with one previously sorted box and leaving the buffer empty produced three additional sorts, two cuts and one latched box. Finite buffer pressure explains the missing fourth sort. Both runs remove available cold output immediately at four-second boundaries.

## Live checks and rollback

Unity Editor, actual NGO code generation, Windows host and guest, profiling and human A/B play remain unverified. A compatibility build used older UnityEngine references and stand-ins for the input, networking and presentation dependencies. The 48-second review film is offline 3D staging with the procedural equipment designs and repository sound effects. It compresses actions, changes camera placement and uses illustrative timing. Its four-cod split screen is a gesture comparison.

Record each view at 1080p60. Capture the held third scoop after five seconds, Q at the parked tray, a pass to the second player, ring rescue, partial chest, each latch and final counter. On Heron repeat Shift + F8 for the same catch both ways. Record a power interruption halfway through cutting, whole-fish diversion, an uncleared 100% jam and recovery. Run 20 handoffs per crew size through the [lag proxy](Testing.md#100-ms-and-2-link) at measured 100 ms RTT and 2% loss each way. Drop a carrier, rejoin and reset mid-stroke. Keep logs and first failures. Verify no trapped players or duplicated loads. Repeat the [performance card](Minnow-0.9.9-Performance-Targets.md) in the original build too.

Alternate the first workflow between crews. Ask which job they would volunteer for, when the bypass helped and which cue explained a stoppage. Record first latch, final value, active time and forced waits by seat. The provisional service times, fault frequency, mock layout, gesture thresholds and one-buffer capacity need human feedback. Keep prices and controls provisional.

To roll back, leave the disposable worktree, open the original Sea Trial and use the original build. Generated practice assets live in their own Processing subfolder. No company checkpoint repair is needed.

## Operational references

- [FAO vessel handling guide](https://www.fao.org/flw-in-fish-value-chains/resources/resources/user-friendly-guide-to-food-safety-requirements-for-vessels/user-friendly-guide-to-food-safety-requirements-for-vessels-pdf/en/#page=23) informed the hopper gate, batch release, conveyor and hand stations.
- [FAO on ice and chilled seawater](https://www.fao.org/4/Y5013E/y5013e07.htm) informed the insulated chest, ice scoop and cold storage decision. Grade freezing is a game abstraction.
- [Carsoe onboard grading](https://carsoe.com/processing-equipment/fish-grader-system/) informed the buffered belt. Species routing replaces real checkweighing in this trial.
- [BAADER whitefish processing](https://www.baader.com/product/baader-582) informed the guided cutter and consistent feed. The depicted equipment and stop sequence are fictional game controls.
