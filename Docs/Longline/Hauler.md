# Needle Sound 1.6 • Read the line

This pass carries the underwater forces through to the deck. The goal for a first-time pair is to say what the machine is doing and decide together whether to hold, slow down, or reposition. Guessing the fish correctly earns no points.

## Run the Unity trial

Start on the isolated feature/1.6-longline branch at 276c6252a100f7d916fa7bd60aea1265f65d40d2 with the existing Unity 6 HDRP project. The delivery covers both the underwater work at 45661b1 and this pass. Use one of the installation routes in Start-Here.md. No edit to global project settings, Sea Trial, company profiles, prices or quota is required.

1. Generate **Minnow → Longline → Generate Needle Sound practice** twice and reopen Assets/MinnowGeneratedLongline/NeedleSound.unity. Use matching hosts and guests built after regeneration. The private NGO protocol is now **1608**, with 703 bytes for a 12-hook view before transport framing. The practice uses port 7786. Check the existing 0.02-second fixed step in a test profile.
2. Run Minnow.Longline.Tests, then enter Play and choose **Read the line / blind pull at 07**. The host selects one hidden encounter. Press 1 for slow. Listen and watch for four seconds before calling it. Keep the answer hidden from the other player. A fish is revealed at the rail. The original Hook 07 broadside option remains the repeatable snag exercise.
3. Try again with F1 hiding the HUD, then with the machine muted. The rope bands show travel and rollback. Follow the guide swing and both gauge needles. The line load dial uses a compressed scale to show small movements and still accommodate an 8 kN spike. F8 toggles optional feedback on the current gamepad. Keyboard and mouse still operate the machine.
4. During powered hauling, middle-click requests a hold for four seconds. An orange tab appears at both stations and the HUD identifies the caller. The request leaves control with the operator. Right-click at S1 to brake. Change seats or clear the tray, then press 1 or 2 to resume. Neutral alone does not acknowledge the call. K is still the emergency stop. A fresh drive command is required after power loss.
5. For a snag, watch the wheel stop under load. Press 4 to ease at least 1.2 m, brake, and have the pilot get the side reading down to 34% or below. If load exceeds 4.4 kN, move closer. Use E to test, then restart. A premature test holds the gear. A pair can rotate stations. The brake is persistent. Test a crew departure and rejoin under load.
6. Try the H selector at the inboard end of the rack before a normal-speed pull. Compare Steady and Priority on matched runs. Priority requests three power units for Run, steady uses two. With only two granted, the priority request falls back to steady. Below two the brake latches. The practice boat supplies its requested units unless F5 cuts power. The comparison models spare capacity for another consumer. Shared processing throughput and the engineering bus still need integration.

## Why these choices

The design input was **Commercial-Fishing-Development-Report.html**, 20 December 2026, especially the six-game comparison and trials 01, 04, 08, 09, 11 and 12. These are design applications of the review findings. None of the game reviews establishes that players can already read this machine.

| Study | Design choice here | Ask during the next crew test |
|---|---|---|
| Ships At Sea | Water and diesel remain audible. A stopped drive falls quiet even when the line stays loaded. | Did the quiet read as a secured load or a broken machine? |
| Fishing North Atlantic | Feed, pressure, rope direction and pitch follow measured motion. The blind exercise hides fish identity. | Can the deckhand explain a missed pull without an expert narrating? |
| Fishing Barents Sea | Give the operator a choice between a slower steady lift and using the available capacity for a shorter lift. | Does the pace change when a tray is occupied? |
| Dreadline | A partner can call hold and relieve the operator while the catch stays reserved. | Can a pair recover a mistake without losing or duplicating the catch? |
| Barotrauma | Repeat the load at the helm. Give a nearby player a useful hydraulic choice during healthy operation. | Did the helm or operator change an action because of the other person? |
| Void Crew | Any available player can take over after braking. No simultaneous specialist input is required. | Can two rotate, four overlap work and six contribute without blocking the controls? |

## Evidence and remaining work

- In one seeded slow-pull comparison after 120 idle ticks, the public starting packets matched byte for byte. The next 200 ticks showed five direction reversals for cod, two for halibut and zero for a snag, counting excursions beyond ±0.08 after the initial 24 ticks. Filtered final loads were 0.94, 1.32 and 5.60 kN. These are fixture observations. Heading, current and speed can change the pattern. There is no species classifier in the gauge.
- The matched halibut run took 5.08 s on steady or 4.10 s on priority. A third unit remained available for the full steady pull and for none of the priority pull. Repeat with a real processing queue before adjusting balance.
- Portable tests simulated 2, 4 and 6 seats, stale views, call expiry, overload, disconnect, relief, rejoin and claim closure. Keep these separate from playtest results. The editor scripts passed C# 9 syntax parsing only. This revision still needs Unity compile, regenerated scene, Edit Mode, host and guest captures, grip alignment, haptic stop checks, and human tests.
- The new meter samples once per physics step. The three public channels are smoothed load, signed guide deflection and impact. The latter holds briefly between snapshots. The valve response, offset and haptic strengths are game tuning. Unfocused or stale views suppress machine feedback. The indicator never reports a species.
- The 19-second offline comparison uses the earlier six-hook C# trace for 02 and 06, then a scripted pilot and deckhand in the original broadside trial. It has a separate camera, numeric graph, edited labels and audio mix. The Unity blind exercise uses 07 for all three outcomes. It has no answer labels or scrolling graph.

### Next integration trial

Start with two separate PCs, voice off, same build. Alternate the operator. Log the first action and the signal that prompted it, unplanned idle time, whether the relief succeeded and the final claim count. Repeat with headsets, overlapping radio and a storm. Compare the same four people on days one and three. Use six active crew on Blue Heron to check sightlines and traffic around the tray and alternate route. Track one catch into the commercial ledger through sale and reload on a separate integration build. The practice bank ends at icing, so it cannot verify payroll. Keep the economy unchanged.

### Reproduce from the repository root

```sh
dotnet run -c Release --project Tools/Longline
dotnet run -c Release --project Tools/Longline -- --hauler
python3 Tools/Longline/hauler_film.py
```

Use .NET 8 and the same EGL, FFmpeg, Python libraries, Inter font and project WAVs listed in Underwater.md. The hauler command writes hauler.csv. Case 0 is cod, 1 halibut, 2 snag. The trace is recorded at 50 Hz. The film runs at 25 fps. Compare the offline clips with Unity capture before accepting motion, contrast or audio levels.
