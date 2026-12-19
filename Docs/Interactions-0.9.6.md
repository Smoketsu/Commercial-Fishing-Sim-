# 0.9.6 · Physical interactions and fish throwing

**Unity integration handoff** · Branch `feature/0.9.6-interactions` from integrated main `7ad96af66b6cd133ce7b7f4d87fa047f600df93b`. Core and tests `1b3b607`, Unity integration `a7410a9`. No sibling branch is required for this build.

**First playtest** — Have a friend call “Catch!” Can you raise your hands, catch a mackerel, turn and toss it into the port tray without taking a step?

## When combining with main

Main advanced to `f8ca8387e9fc96c48a69c72942ae21a18d7eb756` during this work. The published branch remains isolated on its original base. A disposable source comparison found two remaining overlapping edits at that head. The movement branch also defines Contact, so this branch uses FishImpact.

| File | Resolution tested in the disposable copy |
| --- | --- |
| Assets/Minnow/Core/FirstFish.cs | Keep main’s FishMove-based Surge and Warning. Keep this branch’s Handling with Swing, Loose, Held and Thrown. Preserve Fishing’s exclusion of all four. |
| Tools/Checks/Program.cs | Retain both argument dispatch blocks before the scenario loop. Keep the interactions benchmark after LandingBench and the other movement, pumping and ocean runs. |

The resulting portable source passed all 102 scenarios plus the combined benchmark run, including 60/60 relays. No Git merge was performed. This check covers portable C# only. Compare later main changes before integration and check the HUD and release poses in Unity.

## Build the branch

1. Follow the [foundation import](../README.md#first-launch-on-windows) for Unity 6000.0 LTS, HDRP 17, Input System and NGO 2.4.4. Use a clean project copy. For an existing import, keep local edits safe, close Unity and replace the imported Assets/Minnow source with this branch including metadata. Preserve the existing generated asset IDs. Keep CFY4 saves backed up for company testing.
2. Reopen and run **Minnow → 1 Generate and open Sea Trial**. Regeneration wires the palms, grip cuffs, remote shoulder bands, clasp pivots and marker. Previously generated scenes lack these references. There are no inspector assignments. Run Edit and Play Mode including the extended SeaTrialSmoke render checks. Record XML, Editor log, patch version and commit.
3. Use **Minnow → 2 Build Windows test player** once. Distribute that same build to all peers. **Protocol 16 supersedes the README's protocol 15 for this branch.** Keep the current dependencies. No changes to save format, payroll, quota, XP rates or purchases.
4. Start Host practice at the schools and Join crew on another machine or a second process. Use a private LAN. Repeat over the [lag proxy](Testing.md#100-ms-and-2-link) with 50 ms per direction and 2% loss.

## Controls

| Situation | Input | Result |
| --- | --- | --- |
| Loose fish | R | Pick up the marked nearest reachable fish. |
| Holding a fish | Tap left mouse | Short underhand pass along the view. Aim near the receiver's chest. |
| Holding a fish | Hold left mouse and release | Longer arc, capped at 0.70 s. The small reticle arc shows charge. |
| Empty hands | Hold left mouse | Face the incoming fish and raise hands. A fresh press is needed to throw after catching. |
| Holding a fish or box | G | Drop the fish locally or return the box. Menus and focus loss cancel a wind-up. |
| Facing the hanging gloves above the orange deck kit | E | Equip or return a free pair. Look at the cuffs from the aft side of the cabin. |
| Beside the chest | E | Open or close, including while holding a fish. |
| At the open chest | R | Deposit by hand. With empty hands use R to ice, seal and carry. Face the chest where the aft edge overlaps rail one. Face outboard for the rod. |
| Carrying the sealed tray | R at marked pad | Stow the box once. Six slots and the four-fish limit remain. |

The deck catch has no universal post-release allowance. Gloves retain eligibility for eight 20 ms ticks only for fish already moving toward the hands at release. Range, facing, occlusion and free hands still apply. Tugging, rescue, carrying, ring haul, held crew and active rods take priority. Friendly passes work with pranks off. Gloves use the existing company profile seat during a same-trip reconnect. Practice has no persistent profile seat. Replacement slots start empty. A day transition or F8 clears temporary gear.

## Slips and saves

Every pickup or midair catch gets three safe seconds. A hard wriggle builds over the next 0.60 s. At its peak the host makes one slip check. Ordinary handling has a 15% chance, sprinting 25%, and gloves prevent slips altogether. Sprinting requires measured deck speed over 3.4 m/s. Holding Shift in place keeps the ordinary odds. A secure fish settles over 0.30 s. Subsequent peaks are 2.24–3.04 s apart depending on the hook ID. Hand deposit or a deliberate release before the peak avoids the check.

A slip interrupts wind-up and sends the same fish forward and up with a little sideways motion. Its flight inherits crew and vessel motion. The thrower recoils and cannot catch their own slip. A nearby crewmate can raise hands during the warning, with or without gloves. The normal catch, collision, open tray, deck and sea rules apply. If the release is obstructed at the wrists, the fish drops locally. A missed catch preserves the previous time spent loose and the same reservation until storage or loss.

Keep Rod.Timer as the current grip age only during Held. Reset it on both acquisition paths. Keep looseAge separate. The server rolls at FishGrip.Peak and replicates the normal phase and revision with HandPose.Fumble. Clients derive the wrist and tail motion from the replicated grip age. The receive blend only follows a matching hook, successor revision and epoch. Preserve both this transition and the new fishing camera work in FishView. No additional RPC or snapshot bytes are required for slips. Use matching builds on all peers.

## Integration boundaries

- **0.9.2** keeps the fight, HUD and Lift. Keep the single existing contribution at Lift, then Swing → Loose → Held → Thrown. Thrown is handling, never fighting. Retain the new branch in StepFishing before StepCatch and retain the previous hull parameter. Reconcile Core/FirstFish.cs, Watch.Fishing.cs, DeckCatch.cs, Runtime/SeaTrial.Fishing.cs and FishView.cs by behavior. No new fishing HUD or rod poses. The original landing swing stays separate.
- **0.9.3 / 0.9.4** keep the motor, vessel and water. Core/Motor.cs adds two presentation bytes before Partner. Watch.Tick records actual displacement on deck, uses Frame.At at launch once, passes both hull frames and samples ISea. Preserve the old supported-weight rule in Vessel. On a sibling merge check that movement never adds hull velocity a second time. Do not feed deck coordinates into a world-space interpolation.
- **0.9.5** shares the current IceStation.cs contract and GUID. Keep one copy. Opening centre (−1.64, 0.708, −0.35), 0.69 × 1.09 m liner, tray centre (−1.64, 0.642, −0.35), outboard hinge at (−2.045, 0.735, −0.35), 87° travel. IceAccess.cs holds the smaller clear tray half dimensions, body, handles and glove target. Recheck those on future mesh changes. Keep the remodeled mesh and stored locker visuals. Retain PassingKit in BoatBuilder.Inlet, the shoulder bands in BoatBuilder, and the hand, clasp and stow response in FishView and ShipView. Check for double latch hardware at close range.
- **Shared controls and replication** use SeaTrial.Controls, SeaTrial.Crew, SeaTrial.Passing, SeaTrial, CrewPeer, ShipView and Editor/TrialBuilder. Keep the owned reliable HandRpc with sender, epoch, sequence, actor revision and matching held fish checks. Charge uses elapsed host ticks and aim uses the host's latest movement sample. A fast flick can lead the last received aim. Preserve the rescue guard before accepting a catch. Match the protocol constant in both setup paths and PlayTests.
- **Chest authority** uses the same edge and obstruction query for prompt, opening, deposit and packing. Hand deposit retains immediate explicit-open behavior. The host advances lid travel over 23 ticks and tests the rotating lid in hinge space. Flight needs an open request, at least 19 prior ticks of travel, clear descending rim crossing and available filling tray. Closing cancels eligibility immediately. Hand and flight both call LandFish. Reservations belong to the hook and survive changes to the tub revision. Selling or sinking counts airborne fish as uncollected.

## Measured evidence

Run from repository root with .NET 8 and Python 3.

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Checks -- passes
dotnet run -c Release --project Tools/Checks -- grip
dotnet run -c Release --project Tools/Checks -- slip-capture ../slip.json
dotnet run -c Release --project Tools/Checks -- pass-stress
dotnet run -c Release --project Tools/Checks -- capture ../passes.json
python3 Tools/Checks/udp_soak.py --seconds 15
```

The 0.9.1 base passed 73 portable cases. With centered ballast and a 1.78 m player, all three standing points were unobstructed. At (−1.64, 0, −1.30) both lookups failed. At (−0.36, 0, −0.35) only deposit succeeded. At (−0.81, 0, −0.35) both succeeded. All three and a forward corner now pass opening and deposit. Wall, rail and interior probes are rejected.

All **85** branch scenarios passed. The original 432 landing fixtures remained reachable and escaped in 4.54–9.18 s. The full suite also retained the rescue, claim, settlement and 180 recovery timeline checks. New cases cover a real hook through stow, duplicate and stale releases, a contested catch, disconnects on either side of release, overboard, glove seat restoration, hand conflicts, closed and closing lids, rim, full storage, a hand intercept above the mouth, three plus one pending, two same-tick arrivals, sale, sinking and reset. A moving release matches the expected first step to 0.1 mm tolerance.

| Crew | Valid relays caught and delivered | Simulated drops / attempts | UDP median / p95 RTT | Raw world datagrams received / sent |
| --- | --- | --- | --- | --- |
| 2 | 20 / 20 | 33 / 1,822 | 101.58 / 102.69 ms | 366 / 373 |
| 4 | 20 / 20 | 107 / 5,260 | 102.02 / 110.05 ms | 1,093 / 1,119 |
| 6 | 20 / 20 | 198 / 8,702 | 114.41 / 124.14 ms | 1,832 / 1,865 |

The relay model uses a moving hull, two active passers, remaining observers, 100 ms RTT, 2% seeded loss, reliable retries, stale intent injection and 25 Hz world updates. All replicas agreed on final ownership, count, pending, revisions, first landing and value. Zero timed-input failures in these prepared relays. The separate loopback UDP test used dummy voice and raw packet lengths. It excludes NGO and UTP framing. Neither test establishes live multiplayer behavior.

- Clean passes succeeded with both grips. In ten deliberately early releases per grip, standard hands missed all ten. Gloves caught one through eight ticks early and missed nine and ten. A wall blocked both. The measured difference was 160 ms.
- Across 3,456 throws from six rails, two powers, both lid states, three ballast positions and varied aim, 1,854 went loose, 1,590 entered water and 12 entered the tray. This is a direction sweep, not a player success rate.
- The additional 5,000 off-axis cases found potential wedging at fittings. After correcting clearance and spill direction, 3,260 reached deck, 1,727 reached water and 13 reached the tray. Longest flight was 227 ticks (4.54 s). No unresolved throws.
- A .NET Standard 2.1 compatibility compile passed for runtime, scenario tests, smoke source and the new hand generator with older engine assemblies, two temporary Rigidbody API substitutions, package/test stand-ins and a material helper stand-in. This does not exercise Editor generation, NGO codegen or HDRP.

### Grip verification

The grip run measures one peak per condition across 10,000 matched seeds. Walking and stationary Shift each produced 1,500 slips, sprinting 2,501 and gloved sprinting zero. GripRelay, GripRecovery and GripProtection cover the safe boundary, warning, interrupted wind-up, stale release and cancel, protected regrip, retained deck time, glove protection, timer wrap and deliberate throw or storage before the peak.

The slip link model uses a stationary boat, a reproducible slip, a ready receiver 2.1 m away and 200 ms reaction after the first observed warning. Each of the 2, 4 and 6 crew groups caught 20/20 with matching final ownership across replicas at 100 ms RTT, 2% simulated loss and extra stale snapshots. There were 426 dropped snapshots and one retransmitted raise across the three groups. These are prepared catches, with no claim about unprompted human reactions.

The 11.4 s offline preview uses the slip-capture trace from seed 5. Hook 310 leaves player one at tick 180 (3.60 s) and reaches player two at tick 195 (3.90 s). No throw is requested. The replay shows the same event from the receiver's view. Camera work, hands, deckhands and audio are staged. Verify the actual Unity blend separately.

### Packet budget

The actual unmanaged layouts measured 1,216 bytes per snapshot (previously 1,208) and 72 bytes per three-command input. Two sailor bytes fit alignment padding. A single Fishery ulong stores six contact counters with material codes and the lid position. Late join suppresses initial sounds. Closely spaced impacts on the same rail can coalesce between snapshots.

NGO 2.4.4 uses a 1,296-byte default nonfragmented batch limit. For a single host WorldRpc, budget 16 bytes for NetworkBatchHeader, one each for small sender, object and behaviour IDs, up to five for the method ID, one for a small message type, two for size and alignment to eight bytes. This gives **1,248 bytes and 48 bytes remaining**. Using maximum encoded ID widths including the message type gives a conservative 1,272 bytes and 24 remaining. These are derived NGO bounds. Verify the actual built wire size and peer MTU in Unity, especially after combining branches.

## Outstanding live checks and capture

1. Run host and guest with pranks off, then on. Test both directions with moving hull, a turning skipper, intermittent loss, short and tall eye presets and 1080p. Watch the remote wrists, open hands, wind-up, grip cuffs, release point, reticle and impact timing. Repeat with voice active. Check transport warnings and profiler sizes.
2. Let a new player attempt a pass and tray shot without explaining inputs. Compare the ordinary walk-up deposit. Try closing from the aft end during flight, recovering the bounce, redirecting a pass at the rim and operating the chest beside a working rail. Confirm mounted, carried, returned and latched tray states.
3. Fill the deck to six. Race two receivers, send concurrent fish, haul the ring and attempt a rescue. Drop a guest while charging and again in flight. Reconnect the same company profile, then try a different seat. Sell with one pending, repeat with a sinking, reload and compare the ledger. Record first divergent tick, hook ID, rail revision and both views.
4. Capture both Windows views at 1080p60 with F3 available for diagnostics. Film relay → direct second deposit → closed lid → hand recovery → same late pass twice, changing only gloves. The supplied 24.2-second half-speed video is an offline render of 605 host samples, with staged cameras, poses and sound. The direct clip starts with one fish already in the tray. The capture command exports simulation samples. It does not run Unity or render the movie.

5. Hold a fish through several thrashes, then repeat wearing gloves. Check both views for a warning before release, recoil during a cancelled wind-up and smooth receipt while turning. Confirm that an unattended miss stays recoverable on deck and the same reservation survives a save.

The flight proxy is a swept 52 mm radius around the body with visual tail motion. Fins do not have independent collisions. Moving hands use swept centres and current facing. Tote contact uses its current supported box. Check fast sweeps, highly tilted hulls, low overhead clearance, latch alignment, cuff clipping, grip transitions and short impact sounds in the Editor before signing off.
