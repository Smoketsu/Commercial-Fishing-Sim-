# Architecture and remaining risks

> **0.9 branch** · Use [Full Loop](FullLoop.md) for current setup and the Unity checklist. The current protocol number is in [SeaTrial.cs](../Assets/Minnow/Runtime/SeaTrial.cs). Earlier milestone notes follow for reference.

**0.5 Tin Minnow** · [Vessel setup, controls and Unity handoff](TinMinnow.md) · [Crew interactions](CrewTrial.md) · [Cargo tote](CargoTrial.md). Regenerate Sea Trial and share one protocol 6 build. The foundation notes retain the earlier baseline.

## Authority and reference frames

The host runs one dynamic Rigidbody and six fixed crew slots at 50 Hz. A NetworkObject represents each connection. It carries commands and identity, while a separate visual model shows the crew. The player prefab deliberately has no NetworkTransform. A second transform stream would give the deck and boots different sample times.

Grounded feet are metre offsets on the hull. Walking changes those offsets. Standing still leaves them untouched. The same routine runs in the host simulation and guest prediction. A player standing still through a roll therefore has no accumulated friction error. Each visual frame transforms those offsets with the same interpolated hull used to draw the railings. Camera height follows the deck normal. The horizon slider blends rotation from yaw only to full hull attitude.

On departure the motor adds the velocity of the foot contact point to local motion and the jump impulse. Point velocity is the centre-of-mass velocity plus angular velocity crossed with the contact offset. Airborne motion integrates gravity in world space. The motor transforms the start and end into the corresponding old and new boat frames, subdivides the relative path and checks the deck plane and solids. Water entry tests feet against sampled height. Swimming uses a damped surface target and pushes outward from the hull footprint. Boarding changes to an authored ladder path in vessel coordinates and ends on the clear centerline.

A free Rigidbody for each standing player would require friction and network corrections to preserve exact contact. Parenting alone would still require handing off momentum, choosing the correct frame for collision and aligning network snapshots. The chosen approach spends complexity on those transitions. Its scope is one mostly flat deck.

## Where to change things

| Source under Assets/Minnow | Responsibility |
| --- | --- |
| Core/Deck, Motor | Collision blocks, fixtures, foot and camera-height state, world/deck transitions |
| Core/Watch | Six slots, exclusive helm, input permissions, ballast, ladder and single ring lifecycle |
| Core/Hydro, Runtime/Vessel, HullSettings | Twelve force locations, lift, immersion, resistance, mass, inertia, steering and propulsion |
| Runtime/Ocean | Native HDRP projection behind ISea.Height, global sky and water presets |
| Runtime/CrewPeer, SeaTrial, Core/InputWindow | NGO ownership, connection, redundant inputs, simulation and guest replay |
| Runtime/SeaTrial.Controls, ShipView | Local controls, diagnostics, comfort settings and interpolated visuals |
| Editor/Loft, HullBake | Procedural boat geometry and persistent mesh assets, including moving pivots |
| Editor/TrialBuilder, BoatBuilder | Generated scene, Windows build, materials, placeholder crew, collision and visual structure |

The deck is 11 × 4.6 m with +Z toward the bow. Those dimensions, the 6,400 kg light hull and the 750 kg test load are provisional engineering choices. Slot zero unloads. Putting weight on one side shifts the mass center sideways and aft, changes draft and affects acceleration. Probe lift scales with dry displacement so adding cargo actually increases immersion. Support caps and angular damping limit violent responses. This is a playability model and has no marine engineering validity.

The ocean adapter requests native surface heights with script interactions enabled and ripple evaluation disabled for CPU queries. Camera frame settings, the volume and HDRP assets all enable water. A failed or inaccurate projection returns sea level and increments the fallback counter. Host sea settings and simulation time go to guests. Their local water queries inform presentation and short prediction only. There is no separately simulated gameplay storm schedule.

## Networking

- NGO host mode over Unity Transport. The manager and its address configuration in SeaTrial are the current connection boundary. A future lobby layer can select a transport and map authenticated identities to slots without changing the motor.
- Commands include sequence, axes, look and held buttons. Each unreliable movement packet repeats the last two commands. The host validates finite ranges and owner, consumes at most one input per fixed step, suppresses repeated jump edges and times out stale axes. A number more than 128 ahead (`Ahead`) is refused, but only until nothing usable has come for more than five steps (`Patience`). Then any newer number counts, so a guest walks again after the host stood still for seconds. Reliable use requests are evaluated against the host's current pose, fixture, station and ring state.
- Every second host step sends a single snapshot with hull, sea parameters, six crew, helm, line and load. Guests reject older snapshots, interpolate the last two and replay up to 25 pending inputs after the acknowledged sequence. A short constant-angular-velocity hull extrapolation supports jumps. Small visual errors decay. Epoch changes discard stale smoothing. A guest steering the boat still waits for authoritative hull movement.
- The wire structs use unmanaged memory copies. Use the same binary and platform for all guests. After a layout change raise `Protocol`, `NetPracticeProtocol` or `LinePracticeProtocol` in [SeaTrial.cs](../Assets/Minnow/Runtime/SeaTrial.cs). The scene generator and the net and longline practice modes read their numbers from there. The diagnostic correction metric is positional error before smoothing, measured in the current movement frame. State changes are excluded.
- IDs are transport IDs plus one. Disconnect cleanup releases the helm and held ring. A rejoin gets a fresh deck slot. There is no host migration, durable reconnect identity, role gate or campaign persistence in this harness. No client sets world positions, wave controls or throttle directly. Debug overboard and respawn requests affect the sender.

## Risks to investigate in order

| Risk | Consequence and mitigation |
| --- | --- |
| Unity import and native water | No Editor execution here. Confirm template versions, shader appearance, successful queries and actual hull heave before evaluating networking. A flat fallback ocean can otherwise hide misconfiguration. |
| Timing near takeoff and boarding | Extrapolation assumes short-term constant motion. A sharp crest or rudder reversal can create a correction at touchdown. Capture tick, mode, local feet and correction on both machines. Increase the snapshot buffer only if recordings show packet jitter. |
| Simplified collision | Axis-aligned blocks, a rectangular footprint and one deck plane suit this hull. Crew can overlap. A landing on a rail or chest searches nearby clear deck. There are no sloping stairs, general moving obstacles, free deck cargo or ragdoll contacts. Test corners and the roof before extending. |
| Storm response | Presets change the native wave spectrum, sun and fog. The input presets have no measured real-world sea-state equivalence. Probe clamping, readback age, water clipping through the deck, gust transitions and capsizing need visual tests. Water exclusion, spray, rain and wake polish are pending. |
| Ring and ladder | One tether uses a simplified pull toward the stern, with assisted routing along a side. The throw has no solid-object rope collision. Test misses, bow-side swimmers, multiple swimmers, reverse and disconnect mid-haul. A fast vessel can outrun a swimmer. No exposure clock or death loop. |
| Network resilience | Direct trusted LAN only. Unauthenticated development controls, no Steam lobbies, no seat reservation or reconnection tokens. Repeat after slow frames, loss bursts and abrupt disconnects. Compare six-client host CPU, GPU, sample failures and bandwidth. |
| Comfort and placeholder assets | The camera slider scales pitch and roll together. No head bob. The external camera can clip scenery added later. Low-poly stand-ins lack final rigs, hand animation, facial expressions or final materials. |

For additional controls, add a fixture, a shared prompt and a validated action in Watch. Keep durable equipment state on the host. Extend ISea only when a second query type is required. Keep the fixed collision definitions and generated solids aligned.
