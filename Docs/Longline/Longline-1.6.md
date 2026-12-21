# Commercial Fishing Simulator 1.6 | Needle Sound

**Private practice build for Unity integration** • 19 December 2026 • feature/1.6-longline
Base [0080596559f858ed92df6437159a7cd86fcee56c](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/0080596559f858ed92df6437159a7cd86fcee56c). The changes are additive. No edits to Sea Trial, build settings, shared scenes, company saves, quota, stock definitions, purchases or payroll. The project currently carries a Unity source overlay. Use the complete existing Unity 6 HDRP project and its packages.

For the new two-deckhand rack trial use the [first-person Unity capture procedure](Unity-Capture.md). Regenerate the practice scene and both players on the current branch before testing.

## Start with seven

1. Use the current feature/1.6-longline checkout in an isolated copy of the complete project. Keep the existing DeckAudio recordings and Minnow.Core.
2. Use the project's Unity 6000.0.58f1 installation, HDRP, NGO, Unity Transport, Input System, Collections and Test Framework. Set fixed step to 0.02 s in this practice copy. Run **Minnow → Longline → Generate Needle Sound practice**. The generator writes to Assets/MinnowGeneratedLongline and Assets/MinnowBottomLab. It creates the practice scene, crew prefab, materials and nine fittings from the kit. Generate twice, reopen NeedleSound.unity and run Minnow.Longline.Tests in Edit Mode. The scene is intentionally separate from Sea Trial. Use only this scene in a temporary multiplayer build profile.
3. Enter Play and choose **Hook 07 / broadside**. A second player can join the host address on port 7786 from the same build. The fixture permits solo debugging. Start with two for the recovery trial. The host player is already near S1. The second walks forward to the raised wheel on the port side and presses E. Look along local +Z to walk forward. Crew can exchange roles.
4. At S1 press 2. The drive catches on 07 and latches. Press E to test too early. Listen for the refusal and read the lead. Press 4 to ease for roughly 1.6 seconds, then right-click to brake. Test while broadside. Have the skipper turn left with A until the side reading is under 34% (roughly 3.4 seconds in the seeded test). E tests the load again. If strain remains high, move nearer the rock. The host requires at least 1.2 m eased, a brake, acceptable angle and at most 4.4 kN. Press 2 after the test, E to park 07, then 2 again.
5. At 06, use E twice to brace and land a halibut. A helper can steady it first with Q+T. E frees the hook and E lifts the receiving tray. Walk forward to F 6.04 before crossing to the hand table on starboard. E lays it down and E ices the whole fish. A second deckhand can now bring in 05 and a third can reset a returned leader. If the tray is still occupied, clear it before asking for another haul.
6. At the last branch, E stows the end gear. Inspect the rack and return counts. The fixture runs one set per session. Esc leaves. Host exit closes the practice ledger. Start another drill to reset.

**Playtest question** • What told you to ask for a turn, pay out slack or clear the tray? Try with F1 hiding the panel and no voice. Compare with captions enabled. Record any step needing a verbal explanation.

## Deployment in Needle Sound

Use **Set the line / rack to seabed** for the physical 12-hook exercise. The Unity empty rack, baiting and moving stock modes also enable the physical sequence. Pre-soaked fixtures skip preparation for repeatable haul tests. For portable callers outside the Unity menu use Drill.Deployment or enable PhysicalRack and PhysicalDeployment together before joining the crew.

The host advances throws at 50 Hz, samples surface height, sinks each weight onto the practice bathymetry and bounds marker drift with a 16 m pendant. The helm receives guide reaction through the existing Trial hull. A braked set keeps its paid length, including on power loss or operator departure. A deckhand walking out of reach returns the held marker to its support. Another player can finish a lifted leader. Protocol 1611 carries both weights, phase timing, handler and lift state. Bait is visible on descent until first bottom contact. Stock reservations and wet outcomes remain private.

This is a practice model. The guide load uses a horizontal spring and relative payout speed. The 6 m spans use bounded position corrections, so transient stretch during descent is possible. Live Blue Heron fittings and integration with production water and stock still need verification.

## Marker pickup and hydraulic recovery

Only a physically deployed set uses this sequence. Seeded soak and seabed fixtures keep their direct threading shortcut. Protocol 1611 replicates marker recovery phase, pull count and stroke tick. Regenerate the practice before building both seats.

1. Bring the port guide within 4.7 m of a marker including heave. Stay below 1.65 m/s and look at the float. Press E or click to hook it. J and B select a specific end.
2. Hold position below 1.1 m/s. Pull once per click or E press. Each stroke takes 0.42 seconds and recovers up to 1.04 m. Crew can alternate pulls. A fast departure before belaying loses the marker and leaves the gear in the water.
3. Secure the float at the cleat with E, then thread the hauler with E. The cleat holds while a deckhand goes to the wheel or another player takes over.
4. Press 1 or 2 to recover the end weight. Use RMB to brake. The projected line force affects the practice hull. Losing power or losing the operator sets the brake. Restoring power requires a new drive command. U follows the weight.
5. The roller stops the drive automatically. E stows the weight and exposes the first branch. The drum stays braked until the next command.

The end weight follows a constrained span using a simplified load model. The pole reach is measured from the guide. Overspeed, heave and the angle of approach affect the catch. During powered recovery test the available space and clearance before transferring these settings to Blue Heron.

## Set and return

All menu drills use seed 1607. Empty, Soaked and Seven use the same scripted 12-hook sample decisions. The shortcuts prepare and haul with the same validated commands and prescribed vessel motion. Soaked starts beside B. Seven has already processed 12 through 08. Free set uses the moving fixture stock and selectable 8, 12 or 16 slots. Harbor allows inspection and stop/reset only.

| Where | Input | What to check |
|---|---|---|
| Deck | WASD, mouse, left Ctrl | Walk relative to the hull. Crouch lowers the eyes. E enters or exits helm range. Keep one operator at the controls. |
| Rack | Scroll, aim and click, or hold left mouse | Hold to pick and lift, drag right to pierce and down to seat, then release to park. Fix loose cuts and crossed leaders at the highlighted slots. Tab toggles assisted repeat. E advances one step. G cancels a portion or drops a tray. P passes an unlifted cut to a nearby free hand. L swaps glove protection. |
| Lead marker | Hold LMB with the rack ready and release over port, or E to lift and E to throw. R allows a partial rack. G returns a held marker. | Wait for splash, then E to trip the first weight. Wait for it to clear the waterline before starting payout. |
| Payout | 1 slow or 2 normal. RMB brakes. | Aim near 0.9 or 1.8 m/s respectively. Overrun causes slack. Outrunning the drum creates resistance. On a cross, back toward the line if loaded, then stop. Below 1.1 kN use E to lift the leader and E again to lay it fair. |
| Tail marker | Brake and slow below 1.6 m/s. E trips the last weight on a full set. R finishes short after at least one hook. | Lift B and throw as for A. B splash puts the set into soak. Hold U to inspect the newest hook. The crew can pick up either marker. |
| Helm | W/S change persistent throttle, A/D turn, C exterior | Match speed to feed. Release helm for automatic throttle reduction. Left, middle and right needles represent speed, load and side pull. Keep the flags off the port rail. Use N to compare the set with the straight target. |
| Chart | Hold N. M at chart marks current guide easting. | A is gold with one band, B orange with two. The chart shows deployed positions, crew seat, elapsed soak of 01, estimated latest pickup in elapsed day time. The estimate uses a 360 m home leg and moderate weather in the practice view. It includes approach, handling, margin and a 15 second dock allowance. A blocked route returns unknown in the core. |
| Pickup | E nearest marker or J for A and B for B, then draw, belay and thread | Face the float. Reach is measured from the guide including heave. Miss above 1.65 m/s, beyond 4.7 m, or outside the aim cone. Reposition for another pass. The set stays put. |
| Drive | 1 slow, 2 normal, 3 neutral, 4 ease, right mouse brake, K emergency stop | Neutral and ease are for recovery. Brake holds material and yields the station. Emergency stop requires E reset at S1. |
| Landing | E supports, unhooks, lifts, lays down and ices by context | Hold only one tray. Halibut needs both support points. There is no heavy-fish throw. R at the table converts one eligible cod to one practice portion, permanently replacing its icing claim. |
| Cut | Brake, X to inspect, then F9 leader, F10 main or F11 abandon | Preview lasts 3.2 s and is bound to the inspecting seat and revision. Only a snag permits cuts. Both cuts sacrifice the current branch. Main cut requires retrieving the remaining section from the opposite flag. Check the visible number of reachable branches. No hidden catch forecast. |
| Crew | Middle mouse pings, F1 hides HUD | Captions follow the latest event. P transfers held portions or trays. Each slot has a claimant. The host releases claims and latches on operator loss. |
| Host drills | F5 interrupt grant, F6 put seat 2 overboard (seat 1 if alone), End settle | Test F6 with a partner. Brake and rescue take priority. Walk the outside starboard lane to the orange ring. E throws, E pulls the swimmer aboard. Return to the drive and issue a new command. |
| Review | Hold U to inspect a submerged working point | Developer camera shows sampled bed, settling line and suspended particles. Remote views hide unrevealed species. Esc disconnects. |

The dedicated scene owns all bindings. E, R, C, G, N, middle mouse and the number/function keys overlap other practice modes, so do not run this component beside SeaTrial.Controls. Rescue wins over work. Near-table R has precedence over launch R. Voice V remains free. Input routing has been reviewed in code. Live focus, remapping and controller tests are open.

## Evidence and tuning

[Portable log](Portable.txt) · [112 observations](longline-results.csv) · [pacing assumptions](longline-pace.csv) · [B2 plan](B2-route.svg)

From the repository root, run `dotnet run -c Release --project Tools/Longline` with .NET 8. The runner builds against the project's unmodified portable Core. It writes longline-results.csv in the working directory. Run `python3 Tools/Longline/pace.py` for the scheduling model. Move those outputs into this directory only when accepting new evidence.

- The known return gives cod at 02, 03, 08 and 10, halibut at 06 and 11, stripped bait at 01, 05 and 12, intact bait at 04, 07 and 09. Six secured, six iced, twelve returned, three still baited, nine spent. Retrieving in either direction and adding nine portions yielded twelve baited and zero loose. Idle waiting, dry-run prefill and station relocations in these tests are scripted.
- The counted suite ran 1,531 assertions, including duplicate work, stale epochs, power loss, cuts, pressure under brake, disconnects, transfer and close. Additional checks compare conditions, claim contention, steering and rescue. The steering test issues continuous helm commands through Trial.Move. It failed the broadside retry, corrected in 3.38 s, landed 06 and held through the first 150 ticks without a slip.
- Each crew size of 2, 4 and 6 completed 20 independent pickup, fall, throw, pull and closure state sequences. A separate test reorders public views and checks for disclosure. The command scheduler models 50 ms each way, 2% independent loss probability and retries. A 12-hook public view is 741 bytes before NGO framing. At 12.5 sends/s that is about 9.26 kB/s per recipient before framing. This is a packet model. The rescue runs place the rescuer at the ring and resolve boarding by state. Live transport, movement drift, throws, ladders, voice traffic and frame budgets are unmeasured.
- The Unity-facing scripts were syntax and type checked with temporary stand-ins against .NET Standard 2.1. No Unity Editor, NGO code generation, Game view, player build or human playtest ran here. The stand-ins are excluded from delivery.

The moving-stock experiment used seeds 1600–1615. A test carriage moves each next hook under the guide for a matched comparison. Column counts describe the instant before pickup. Hooks still underwater can continue fishing. Haul time includes prescribed tray pauses, with a longer correction on the broadside rig. Peak is across the set and recovery. Treat the numbers as tuning observations for this fixture.

| Case | Eligible | Crosses | Stripped | Reserved | Mean peak kN | Haul s |
|---|---:|---:|---:|---:|---:|---:|
| 60 s on contour | 11.88 | 0 | 1.94 | 6.81 | 1.86 | 66.63 |
| Outrun feed then correct | 11.94 | 1 | 1.81 | 7.06 | 5.37 | 70.71 |
| Bunch at rest then correct | 11.94 | 1 | 2.00 | 6.81 | 5.08 | 70.25 |
| 25 m off track | 0 | 0 | 2.62 | 0 | 1.24 | 51.40 |
| 10 s | 10.94 | 0 | 0.62 | 3.12 | 1.76 | 61.00 |
| 180 s | 11.88 | 0 | 2.88 | 8.62 | 1.91 | 68.51 |
| Broadside | 11.88 | 0 | 1.94 | 6.81 | 2.94 | 104.69 |

The planning model overlaps preparation with a 240 s outbound leg, then allows 42 s to set, 90 s to soak, 300 s to return and 15 s to dock. A missed approach adds 34 s. Hold prep uses 1.44 s per slot. Discrete prep assumes 2.4 s. Two players with hold input take an estimated 13:58, four take 13:01. At six the single-rail sequence still takes 13:01 and leaves 319 deckhand-seconds unassigned during recovery. Test a dedicated mate on the contour and a runner doing real cold-chain work before adjusting the day or prices. For two, keep the persistent brake and cradle. For three, split control and landing. Four can split chart, helm, deck and hand table. Five and six can spread preparation across all three banks. This model does not measure human idle time or include a playable port run.

## Fit and integration boundaries

**1.4 and 1.7** • B2 uses F measured from the transom, S to starboard and U up, in metres. This fixture transforms (F,S,U) to local (S,U,F), with rotation about F 9.25. For a center-origin hull use (S,U,F − 9.25). S1 replaces the sorter at F 5.17, S −2.02. Rack footprint 1.44 × 0.89, hand height 0.96. The full guard envelope, guides and removable landing sling are extra. The line runs from bin to slot, wheel at S −2.69, horizontal roller and two side rollers at F 5.22. The lead center at S −3.53 projects 130 mm past nominal beam. The outer guard reaches about −3.59, a 190 mm projection. Stow the assembly inside the rail before docking. The Harbor option is a static equipment inspection and still shows the prototype lead. Folding, quay collision and the existing B2 berth overlap need a vessel review.

Reject a straight stern lead through the stowed drum. Leave F to the purse, keep J parked, keep the hopper and E accessible, and reserve S4/S5 and D. The aft guide brace at F 5.02 is 0.31 m ahead of the nearest knee center at F 4.71. The crew handles the hook at the inboard edge and uses a pole to reach outboard. Approximate grip reach from S −1.03 is 0.66 m horizontally and below 0.81 m including the tested shoulder offsets. Cross to the table at F 6.04. B2's 2.52 m work gap leaves 0.80 m after two 0.86 m loads side by side, below the 2.69 m turn allowance. Take turns at D. Check two carried loads, roof underside, intake, visibility from the helm, propeller sweep during a turn, glove collisions and full-height service poses in the vessel scene. The portable clearance tests cover point paths and reach. Crew bodies can overlap in practice.

**0.9.10 and 1.1** • The practice bank has 64 finite samples. There is no cod or halibut mapping in main. GroundsBridge binds a specific Watch.Grounds and rejects a changed population, stale tick or unknown species. Its real-ledger test uses a temporary identification callback to check contested sample bits. Before enabling live use, pass the actual population tick, map approved species, and inject a shared, unique, positive operation allocator below 2^48 coordinated with nets. Rods retain their high namespace. Never install the fixture in a live watch. Call Interlock with the host's net-stowed and drive-isolated state and reciprocally deny net work while this kit is active. The standalone fixture always starts stowed.

**1.2 and 1.8** • Stable identity is the set epoch, hook ID and reserved operation. First air is separate from grip age. Secure support closes the reservation once. An escaped or sacrificed uncaptured branch releases once. Icing freezes grade, using four and eight minute thresholds. A cod portion removes the practice icing opportunity. Keep this exchange provisional. Carry the original lot, index, kind and air tick to Processing.Item through a future receiving API. The existing Kind omits halibut. Do not import by creating a new scoop. There is no live cutter, commercial sale, mackerel-to-bait input or production inventory transfer in this branch.

**1.3 and movement** • After safety checks, combine RequiredUnits with the winch request only if the net is isolated. Resolve AuxBoard once for all consumers and feed Supply.Units(Circuit.Winch) to Step. F5 substitutes a denied grant in practice. Replace the test frame with the B2 Frame and Ocean ISea, replace Bottom with the regional bathymetry, and apply Reaction at Frame.World(Guide) once. Omit Trial's kinematic force integration when the actual body takes over. Length projection is unilateral, with three bounded passes, a maximum 8 kN reaction and bounded velocity damping. The accelerated fixture uses one point per hook, interpolated rope, approximate end weights, and a short working-span proxy. It does not solve continuous hull collision or full hydrodynamic drag. The regional chart and route home are still fixtures. Pass the existing Line Watch rank into WatchSeconds for the 3/6/9/12 second forecast. Pot talents are unchanged.

**Character animation and network** • Drive the production hand constraints from the accepted gesture, slot and gesture tick. The trial renders articulated proxy hands, low-detail remote crew, supported sling, tail beats, a load needle, roller motion, heave, spray and drifting particles. The catch mechanism prevents heavy throws and uses the existing 150-tick protection and thrash period. Replace these poses and drop proxies with the shared skeleton, full reach solver and deck flight on integration. Snapshots carry current public state, excluding reserved species below reveal depth. Host epoch, lease, revision, sequence and reach guard commands. The practice seats are connection based. A new peer receives a fresh view and can take a vacant seat. Persistent account reclamation, host checkpoint replay, real tow settlement and profile persistence stay with the main project.

## Real operations and offline film

- [NOAA bottom longlines](https://www.fisheries.noaa.gov/national/bycatch/fishing-gear-bottom-longlines) informed the surface markers, descending end tackle and bottom rig. [Seafish](https://www.seafish.org/responsible-sourcing/fishing-gear-database/gear/long-line) distinguishes hand-baited tubs and automated cassette equipment. The compact rack combines visible individual baiting with separate return storage.
- [Alaska Department of Fish and Game, Pacific cod in Southeast Alaska](https://www.adfg.alaska.gov/FedAidPDFs/RIR.1J.2025.26.pdf#page=9) distinguishes fixed and snap-on gear. The drill keeps fixed branch identity. [Alaska halibut fishery assessment](https://www.alaskaseafood.org/wp-content/uploads/Alaska-RFM-Final-Full-Assessment-Halibut-Report-Jan-2017-final.pdf#page=21) describes powered recovery and icing.
- [NOAA gear study](https://repository.library.noaa.gov/view/noaa/9816/noaa_9816_DS1.pdf#page=135) informed the three-roller mouth and horizontal sheave. [Reporting aboard Oracle](https://pulitzercenter.org/stories/shrinking-prize-challenges-mount-alaska-and-washington-fishing-crews-halibut-decline) describes the coordination of steering, rail work and hydraulics. The cradle is a cooperative game adaptation. No real vessel procedures or load ratings are implied.
- Further viewing for the animator includes [EIS Alaska setting and hauling halibut](https://www.youtube.com/watch?v=UuDGhVpmc8o), [snap-on halibut gear](https://www.youtube.com/watch?v=9gBm7MvwT44) and [Bering Sea Pacific cod](https://vimeo.com/24255237). These were located through their public descriptions. The preview uses original choreography. No third-party video frames were incorporated.

The 34 s offline film uses the kit geometry, scripted poses, a separate OpenGL renderer and sounds already in Assets/Minnow/Resources/DeckAudio. For the sources of those recordings see the repository's Recorded-Sound-Credits.md. It demonstrates hand work at 0:00, deployment at 0:06, settling at 0:12, a failed pull and coordinated release at 0:18 and a rolling halibut at 0:26. It is neither a replay of the measured data nor a Unity capture. Rebuild the kit with Tools/Longline/fittings.py. For the film, point a sounds directory at DeckAudio and run Tools/Longline/film.py from that directory's parent with Python, NumPy, SciPy, Pillow, ModernGL, EGL, Open Sans under the Linux fonts path and FFmpeg.

## Acceptance still open

Run matching Windows players at 2, 4 and 6 seats, with measured 100 ms RTT and 2% loss each way. Capture both players during the failed test, correction, unhook and pass. Measure rope alignment, glove contact, operator departure, a guest rejoin with a tray down, power loss in swell, and twenty actual pickup, fall, rescue and ladder cycles. Compare p95 against the 0.9.9 reference on the same hardware. Record allocations, upload and frame times. Test the latest integration copy before any merge or publication.
