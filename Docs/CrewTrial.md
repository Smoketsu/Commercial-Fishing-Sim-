# 0.4 · Crew interactions

**Branch** `feature/0.4-crew-interactions` starts at the cargo branch's `27c4346`. It includes the shared tote. The foundation and cargo branches can continue independently. This is a Unity integration candidate. The Unity scene and live multiplayer have not been executed in the development workspace.

## First five minutes

1. Integrate into a separate copy of the Unity agent's project. Preserve local foundation fixes. Compare from `27c4346` if you already have the cargo changes, or `5eb299f` for the full 0.4 change. Use the [fresh template instructions](../README.md) only for a new project.
2. Save hand-edited scenes, then run **Minnow → 1 Generate and open Sea Trial**. This builds the tote and adds shoulder pivots to the crew. Verify the title shows Vessel Trial 0.5. Build one Windows player and give all testers that same protocol 6 build.
3. Host alone with crew pranks enabled. **F10** sets you up at the stern facing a practice mate. Hold **E** until the prompt says you can throw. Walk toward the wheelhouse and release E. Repeat, this time left-clicking while still holding E. Press F10 again to reset the pair.
4. Turn off pranks in F1, close the panel, then press **F11**. The mate staggers toward the stern opening. Hold E immediately to catch them. Back away from the opening, then release E. Repeat and let the mate fall. The practice mate has no autonomous swim or escape controls. F8 clears the trial. A real guest registering removes the stand-in.
5. Run the [Edit Mode, Play Mode and link tests](Testing.md). The generated scene smoke test now invokes grab and release through the host's player RPC. A second human is still needed to evaluate escaping, remote steering and camera comfort.

## Controls

| Action | Input and behavior |
| --- | --- |
| Catch a fall | Face the slipping crew member with empty hands. Hold E to catch within 1.95 m. With pranks off you can wait with E held. A swimmer needs the ladder or life ring. |
| Help someone up | Press E near a downed player, then release. Keep holding to lift and carry. |
| Grab a standing friend | Hold E for 0.18 s within 1.6 m. Tapping E still uses nearby equipment. Facing and clear reach matter. |
| Carry and put down | Hold through the 0.4 s lift. Walk at up to 2.15 m/s. Release E or press G. Jumping and operating equipment are blocked. |
| Escape | The passenger presses Space or E once. The camera stays under the passenger's control. |
| Shove | Right-click with empty hands within 1.34 m. An open route gives a stumble. Hitting a wall or rail at speed can knock someone down. |
| Throw | Keep holding E and left-click after lifting a standing friend. Aim higher for a longer arc. Rescue carries cannot be thrown. |
| Brace | Hold Q to resist fresh prank grabs and shoves. |
| Change rules | The host can set pranks before hosting and in F1. The current setting appears on all screens. Switching them off releases prank holds and preserves rescue carries. |

## Host rules

Each successful grab links two network IDs. The server checks both players' revisions, occupancy, approach angle, reach, intervening solids and the best eligible target. A fall outranks a downed player, who outranks an ordinary grab. Pranks cannot target a helm operator, climber, swimmer or someone already in a pair. Being grabbed or shoved releases a held tote and returns a held life ring. Release messages identify the original press, so a late release cannot end a later grip. A lost grip signal also releases after 15 simulation ticks without the held button. Leaving, resetting or forcing an overboard event clears both sides.

The host places a carried player in clear space ahead of the carrier. A throw inherits the carrier's measured deck movement and the vessel's point velocity. It then uses the same world-space airborne motor as a jump. A deck landing from a throw or sufficiently hard fall causes a knockdown. Recovery takes three seconds, with five seconds of protection from pranks starting at knockdown. An assisted or forced release also grants five seconds. These timers use 50 Hz simulation ticks. A protected player can still receive help.

Visuals use provisional body and shoulder poses. There is no jointed ragdoll, hand IK, or collision with other bystanders in flight. At tight corners a carried model may overlap the carrier or a fitting. The camera follows a stabilized eye height. Verify turning inside the wheelhouse, throw trajectories near the roof, late catches and visible alignment under latency.

## Checks run on the portable simulation

The .NET Standard 2.1 core compiled without errors or warnings. Run `dotnet run --project Tools/Checks -c Release` to repeat the scenarios and stress tests.

| Check | Result |
| --- | --- |
| 18 shared scenarios | All passed, including the 12 earlier deck, rescue and cargo scenarios |
| Two slots, one passenger | 20 exclusive grips, 20 escapes, zero stale grabs accepted. 43 of 1,911 messages lost |
| Six slots, five contenders for one passenger | 20 exclusive grips, 20 escapes, zero stale grabs accepted. 112 of 5,772 messages lost |
| 1,620 throws from five deck positions on a translating and turning hull | 1,111 upright deck recoveries, 509 swimming, zero invalid or unresolved states |
| Cargo regression | All 2,376 throws resolved. Both 20-round claim tests passed |

The synthetic race model delays each direction by 50 ms, drops 2% of messages probabilistically and injects obsolete requests after escape. It uses shared host rules and copied state, with scripted grip inputs. The throw sweep uses an analytic sea. Neither test exercises Unity Transport, PhysX, HDRP, Unity's input loop or two actual clients.

## Live acceptance handoff

- Have two humans alternate roles for 20 cycles, then repeat with six players under the delayed connection. Record carrier, passenger, protection timer, RTT, host tick, sea state, forced resets and the first disagreement. Compare a direct LAN session with the proxy run.
- Attempt simultaneous grabs, immediate release before acknowledgement and a late throw after escape. Check one winner, no chains, no duplicate tote and no station change while hands are busy.
- Test catches as a crewmate walks through the stern gate. Include a second eligible target and nearby equipment. Confirm rescue priority, release on deck, normal swimming after a miss and continued access to the ring.
- Disconnect each participant in turn, join during a carry, toggle pranks during a rescue, and restart the session. Confirm no orphan, stuck input, inherited protection on a new connection or lingering practice player.
- Capture host and guest recordings for camera jumps and visible clipping. Keep the branch isolated until integration issues are resolved.
