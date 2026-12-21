# Foundation verification · 18 December 2026

> **0.9.1** · [Current Unity handoff and stabilization results](Stabilization.md). · Use [Full Loop](FullLoop.md) for current setup and the Unity checklist. The current protocol number is in [SeaTrial.cs](../Assets/Minnow/Runtime/SeaTrial.cs). Earlier milestone notes follow for reference.

**0.5 Tin Minnow** · [Vessel setup, controls and Unity handoff](TinMinnow.md) · [Crew interactions](CrewTrial.md) · [Cargo tote](CargoTrial.md). Regenerate Sea Trial and share one protocol 6 build. The foundation notes retain the earlier baseline.

## Executed in the development workspace

The portable C# core compiled against .NET Standard 2.1 with zero errors and warnings. The console harness used SDK 8.0.408. Run it from the repository root with `dotnet run --project Tools/Checks`. No Unity assemblies are loaded by that harness.

| Check | Observed result | Boundary |
| --- | --- | --- |
| Idle | Six crew kept exactly the same local positions over 30,000 fixed steps (10 simulated minutes) | Scripted hull translation, heave, pitch and roll |
| Jump and walk | Point-velocity takeoff within 0.0001 m/s, subsequent deck catch, cabin, rail and brace assertions passed | Core geometry only |
| Weight and coast | Rest support, dry probe, center shift, drag-only distance and speed assertions passed | Scalar force calculations |
| Station and permissions | Six seats, seventh rejected, one winner, release on leave, rejoin, single ring, occupied load slot, lamp switch and invalid/stale input checks passed | Direct calls to host rules |
| Ladder | 20 consecutive walks through the stern gap, swims and climbs | Scripted moving hull over level water |
| Ring | 20 stationary throws, catches, tows and climbs | Swimmer positioned beside ring for the catch |
| MovingRescue | 20 cycles with two crew slots and 20 with six. Each uses rack pickup, forced overboard, aimed throw, automated swim, catch, haul and return | Hull travels at 2 m/s with oscillating pose. Flat water. No networking. Other crew stand still |
| Synthetic input link | 900 of 45,008 messages dropped, 0.107 m peak correction, 0.0000 m final error | 100 ms round trip, 2% independent loss, seed 528, 10 simulated minutes. Sideways movement, static hull, ideal clocks. Tests InputWindow and a model of command replay |
| UDP proxy | 955 of 1,000 local echoes returned, median 103.37 ms round trip | Real loopback UDP echoes with independent loss on both legs, no NGO traffic |
| Reduced probe solver | RMS roll of 0.48°, 4.20° and 11.73° for 0.03, 0.26 and 0.72 m sinusoidal amplitudes. Port and starboard equilibrium list +4.92° and −4.92° | Two degrees of freedom, fixed heading, 120 simulated seconds per case. These inputs are independent of the HDRP presets |

**Outstanding** — Unity import, package resolution, installer execution on Windows, Edit Mode and Play Mode tests, HDRP water projection, Rigidbody behavior, Windows build, real networking and the combined 20-cycle stress test have not been run. The portable checks cannot establish player comfort, physics stability in HDRP or acceptance under latency.

## First local verification

1. Use [the install instructions](../README.md). Capture Unity patch, HDRP version, GPU and the first console error if any. Reopen the generated scene after import.
2. Open **Window → General → Test Runner**. Run Minnow.Tests in Edit Mode. Run Minnow.PlayTests in Play Mode with graphics enabled and UDP 7777 free. The smoke test loads the generated scene, starts a host, checks native query success after warm-up, forces a swim, respawns and restarts. Do this in the fresh project, with no unsaved scene work.
3. Start manually. Watch F3 after warm-up. Samples should rise on the host and failures should stop rising in calm water. If all samples fail, inspect Water support in the active HDRP asset, camera water/refraction settings, the global Water Rendering override and the Ocean's Script Interactions setting. The temporary sea-level fallback disqualifies a water test. A guest standing on deck may have zero local samples.
4. Drive in each preset. Record pitch, list, lift, frame time and any visible surface mismatch. Check neutral coasting from the same speed, reverse steer and sudden throttle changes. Move ballast port, starboard and off in calm water and compare mean list on both machines. Confirm F8 resets station, hull and cargo. Watch for oscillation that grows after returning to calm.
5. Build once and use the same files for all guests. Start with no added delay. Check that the guest sees the current pose when joining a moving vessel. Repeat with induced latency. Do not count automated core trials toward multiplayer acceptance.

## 100 ms and 2% link

On each guest with Python 3 installed, start one proxy before joining. Use the host's actual private IPv4 in place of the example.

```powershell
py -3 .\Tools\lag.py 192.168.1.20 --listen 7778 --dest 7777 --ms 50 --loss 0.02 --seed 1601
```

In the game join **127.0.0.1 port 7778**. The proxy forwards to the real host. It adds 50 ms per leg and drops each datagram with probability .02. The base network delay is additional. Measure the guest's F3 RTT, then adjust the per-leg delay to approximately half the difference between 100 ms and base RTT. A request and reply can each be lost. For local host tests use 127.0.0.1 as the proxy's host argument. For multiple guests on one computer use separate listener ports and seeds. Stop with Ctrl+C. The guest's in-game port must point at its own proxy. The host never connects through that proxy.

## Live acceptance run

Use [TrialLog.csv](TrialLog.csv) and preserve failed attempts. First run with a host and one guest, then repeat with a host and five guests. Check all three seas and run the full 20 cycles in rough water for each crew size. Switch which guest goes overboard. Use the rack pickup for this milestone. Repeat with physical cargo pickup after 0.4.

1. At steady low speed, take the ring. Have the guest stand still, walk the cabin and jump while turning. Record local foot coordinates before and after the idle interval. Compare host and guest recordings for jitter, corrections, railing passage or feet under the deck.
2. Walk the guest through the stern gap. Confirm both screens show Swim. Turn or reduce throttle to close the distance. Throw from the stern toward the guest. Have the swimmer take the ring, then haul from the rack. Check that the same swimmer returns, the ring becomes available exactly once and nobody stays in Towed or Climbing.
3. Repeat a direct ladder recovery with the boat still moving slowly. Check that jumping near the stern carries forward momentum. Record F7 or F8 use as a failed attempt.
4. Separately attempt two simultaneous helm claims. Disconnect the winner while steering, let someone else claim, then reconnect. Repeat holding the ring and during a tow. Stop the host and check that guests return to the connection screen and can join the next session.
5. Repeat once without the proxy to separate transport symptoms from motor faults. Report stalls, visible correction, failed projection counts, inconsistent ownership, permanent local drift, any duplicated object or stranded player. Capture the relevant host and guest logs and the tick of first divergence.

Use the host's and guest's Player.log or Editor.log, F3 screenshots and a screen recording for subjective motion. On Windows, player logs are under `%USERPROFILE%\AppData\LocalLow\<CompanyName>\<ProductName>`. Save each before restarting. A run with a stranded player, duplicate ring, unresolved drift, conflicting ownership or forced reset does not pass.
