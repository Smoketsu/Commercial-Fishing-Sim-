# Unity development handoff

> **0.9.1** · [Current Unity handoff and stabilization results](Stabilization.md). · Use [Full Loop](FullLoop.md) for current setup, protocol 15 and the Unity checklist. Earlier milestone notes follow for reference.

**0.5 Tin Minnow** · [Vessel setup, controls and Unity handoff](TinMinnow.md) · [Crew interactions](CrewTrial.md) · [Cargo tote](CargoTrial.md). Regenerate Sea Trial and share one protocol 6 build. The foundation notes retain the earlier baseline.

**First job** — Import this source into a fresh Unity 6000.0 HDRP project, run the [setup](../README.md) and [verification sequence](Testing.md), and return the first reproducible failure with logs, patch version and commit. Fix and rerun in small commits. All Unity integration and live acceptance remain open.

## Current implementation

| Milestone | Source delivered | Demonstration still owed |
| --- | --- | --- |
| 0.1 Crew | Input System, walking, look, crouch, jump, brace, GUI, owner-checked RPCs, six slots, shared use, diagnostics | Two machines, conflicting helm claims, abrupt disconnect and clean rejoin |
| 0.2 Ocean | HDRP setup, 12 probes, rigid hull, wheelhouse, throttle, rudder, exterior camera, sea presets, load shift | Native water success, stable response in three seas, measured load, trim and stopping distance on both screens |
| 0.4 Interactions | Shared tote, rescue and prank holds, escape, throw, shove, knockdown, practice drills | Live ownership races, throw clearance, release on interruption and comfort review |
| 0.3 Rescue | Relative motor, velocity inheritance, swim, ladder, one throwable life ring, guest prediction, independent camera tilt | Live 20-cycle runs under loss with two and six players, comfort review and correction traces |
| 0.5 Tin Minnow | Aluminum hull, glass wheelhouse, deck layout, six casting points, working covers, instruments and orbit camera | Live two- and six-player routes, glass visibility and short/tall comfort checks |

The F1 panel is development-only. It permits solo driving and instant recovery. Departures, host migration and persistent crew identity are outside this build.

## Integration checklist

- Keep the script metadata. Use the template's HDRP version. The installer is for a separate destination project. It does not turn this repository root into a Unity project. Copy any corrected scripts and tests back into the corresponding source paths.
- The reproducible scene entry point is `Minnow.Editor.TrialBuilder.Generate`. A graphics-enabled Editor can invoke it via `-executeMethod`. `Minnow.Editor.TrialBuilder.Windows` creates the development build. Inspect the first compiler or package error before rerunning the generator.
- Confirm the generated player prefab has a NetworkObject and CrewPeer, the NetworkManager uses that prefab and UnityTransport, and only the host's vessel is dynamic. Both peers must use the same generated prefab IDs. Do not add independent transform replication to grounded actors.
- If the hull is stable but players slide, compare local coordinates, the two adjacent snapshots and the interpolation time. If the boat settles at perfectly flat sea level, check projection errors before changing damping. For an air correction, compare current and previous hull frames and the acknowledged sequence.
- Run the Play Mode smoke test in an open Editor window, not in batch mode. HDRP water only updates while a camera renders, so a windowless run reports every water query as a projection failure (600 of 600 on 18 December 2026) although the scene is correct. In the open Editor the same test passes and F3 shows fallbacks only during the first seconds of startup.
- Return completed test logs, before/after metrics, remaining issues and the minimum patch. Leave generated caches, build files and private references out of Git. The architecture and limitations are in [Architecture.md](Architecture.md).

## After verification

Resolve drift, failed projections, stale ownership and stranded players first. Once the foundation and interaction checks pass, the next milestone is the 0.5 Tin Minnow walk-through with six people. Keep fishing, economy, progression and hostile encounters out of this integration.
