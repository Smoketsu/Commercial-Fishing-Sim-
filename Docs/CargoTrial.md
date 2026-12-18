# 0.4 · Shared cargo tote

This branch starts the physical interaction milestone with one turquoise tote on the starboard working deck. It is based on foundation commit `5eb299f`. Keep any newer Unity fixes when integrating. The crew grab, escape, shove, knockdown and recovery actions are still outstanding.

## Unity agent handoff

1. Save current Unity changes in your integration branch. Compare the changes since `5eb299f` with this branch. Merge source changes into a test branch or port the changed C# files into the template project. Preserve your local package, water, physics and connection fixes. The installer is for fresh projects.
2. Regenerate via **Minnow → 1 Generate and open Sea Trial** in a clean copy. Preserve any manual scene edits first. The ShipView now references Cargo tote 01 and the generated HUD reads Cargo Trial 0.4. If keeping a hand-edited scene, copy the generated tote and wire ShipView.tote. Host and guests require the same protocol 4 build. Rebuild and share one Windows player folder.
3. Run the Edit Mode suite and the updated Play Mode smoke test. The latter checks the generated model, deck placement and refusal of a distant claim in addition to the foundation checks. Check the camera for clipping while turning near rails and crouching. Compare host and guest over the [delayed connection](Testing.md).
4. Use F3 to record tote state, owner and revision on both screens. Zero owner means free. Compare stable snapshots after network transit. Keep the 0.3 regression results separate.

## First test

Find the turquoise bin with yellow grips just aft of the starboard crew spawn. Stand within 1.6 m, turn toward it, and press **E**. At an overlapping station, **E** stays assigned to the station and **F** picks up the tote. A short range directly underfoot also works. Use **G** to drop, or **left click** to throw. Aim low into a rail, then high over it. The host can use **F9** to return only the tote. **F8** resets the entire trial.

A carrier moves at 72% speed. Carrying occupies both hands. It prevents helm control, ballast changes, ring pickup and reeling. Jumping, stepping off, a forced overboard event, respawning or disconnecting releases the tote. Release combines the carrier's last measured deck velocity and the hull velocity at the hand. The overboard hotkey drops it at the last real hand location before relocating the player.

## Live checks still needed

- Two people press E on the same tote. Repeat from all six slots. Exactly one owner should appear. Drop it and have the other person pick it up. Verify late inputs cannot claim it again.
- Repeat while turning, crouching and reversing. Try to take it through the cabin wall. Drop it beside the ballast and check that the host cannot move a load into the same space.
- Disconnect a carrier and reconnect. Verify exactly one tote remains and the replacement player can pick it up. Test a late join while another player is carrying it.
- Run the 20-cycle rescue test with two, then six people in rough water. One person takes the ring and another takes the tote, then walks off the open stern. Confirm release, swimming, ring catch, reeling, ladder return and a free ring. Retrieve or reset the tote between trials. Log F9 if used for setup. Count forced player recovery as failure.
- In calm water unload the ballast. Compare mean list when supporting the tote to port and starboard. Expect a small difference from a 32 kg simulated load. Inspect at least one loss over the rail to ensure the weight no longer acts on the boat.

## Tested outside Unity

Run `dotnet run --project Tools/Checks` from the repository root. The portable core also compiled against .NET Standard 2.1. These results use scripted hull motion and a simplified sea.

| Scenario | Result |
| --- | --- |
| Shared simulation cases | All 12 passed, including claim rejection, stale commands, handoff, moving drops, rail contact, sliding and departure |
| Moving rescue with a tote before forced overboard | 20/20 with two slots and 20/20 with six. The rescuer picks up the ring. The swimmer drops the tote and is recovered |
| Throw sweep | 2,376 combinations across six starting positions on a translating and turning hull. 1,612 deck landings, 764 water entries, zero unresolved after seven seconds |
| Two competing claims over synthetic delay | 20/20 single winners, matching end states, 46/2,224 messages lost |
| Six competing claims over synthetic delay | 20/20 single winners, matching end states, 123/6,625 messages lost |

The claim model delays each leg 50 ms, drops messages with probability 2%, retries missing reliable actions after 100 ms and sends deliberately stale duplicates. It checks authoritative decisions and convergence of copies. It does not execute NGO or model its precise retransmission strategy. Unity Editor, Windows player and live network tests remain unverified here.

## Design boundaries

The host stores one value in Watch and transmits it with the existing snapshot. Every change of state increments a revision. Take, drop and throw requests include the last observed revision. The server verifies the sender, hand availability, distance, facing, clear reach and state. A rejected tote request cannot accidentally activate a nearby station. Prediction adjusts carrier speed and local presentation. Only the host moves a loose tote.

The tote uses the existing axis-aligned solids, friction and a swept ballistic path. Its weight acts downward at the support point. It does not change the Rigidbody inertia tensor. It stays upright, can pass through people, and has no damage, tipping or inventory. A floating tote drifts until the host resets it. Player collision and snagging belong in a separate pass after the current rescue path is verified.
