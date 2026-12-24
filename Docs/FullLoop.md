# Full Loop 0.9 · Unity integration and playtest

For the latest tests and fixes, follow [0.9.1 Stabilization](Stabilization.md).

Use `feature/0.9-full-loop` based on [the 0.8.1 merge](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/ffd6f7a87d83f6d0784f4d7c52f5f7676c5f0af0). The test is one Q1 contract on the Tin Minnow in Gull Inlet. Keep the existing 21-minute day, six boxes, mackerel prices, deadlines, danger outcomes and [deferred large-crew decision](Payday-Economy.md#deferred-balance-decision--revisit-after-live-q1-trials). The net kit and other boats are outside this build.

## First session

1. Preserve local Unity edits and back up the Payday folder under the game's persistent data path. Follow [Windows setup](../README.md#first-launch-on-windows) in a separate Unity 6.0 LTS HDRP project. The installer refuses to overwrite an existing source directory. Use a new slot for live tests. The reader accepts CFY2 and CFY3. The first successful write creates CFY4, which older builds cannot open.
2. Regenerate **Minnow → 1 Generate and open Sea Trial** to wire the new practice buoy and network prefab. Run Edit Mode and Play Mode, including the company, storm and recovery smoke tests. Build Windows via **Minnow → 2** and use that same protocol **15** build on all PCs. No paid services or new package dependencies.
3. Start with two players. One alone can sail too, with a [hired deckhand](Deckhand.md). Choose **Host company** and **Join crew**. Use a different callsign on each client. Reuse that same callsign and local profile to rejoin. The host can appoint a guest captain. Each player opens their own locker, chooses a job tab and presses **Train** for that job. Selecting the tab alone just inspects the job. Depart with two or more players.
4. Enable voice individually at the pier or through **F1 → Crew voice**. Use headsets. Transmission starts only at sea with the game focused and menus closed. Check proximity and V before sailing far. Cues and orders work with every mic turned off.
5. Sail north toward the birds, catch and stow fish, then return inside the berth markers. Press **M** below the helm operator's docking limit and hold **H** to sell. Sign every wage, including zeroes. Check the receipt and open the locker before the next departure. The closing day resolves after payroll.
6. Repeat with four and six players. Time a real 60–90 minute session per crew size. Include one session with a guest captain and one with a crew member reconnecting during the tow.

## Controls for this pass

| Input | Where | Expected |
| --- | --- | --- |
| N held | Chart, left of helm | Scan ahead. Slow to 5 kn for a wider cone. Keep contact for three seconds before talents. The readout includes depth, density and likely species. |
| Middle mouse tap | On deck or helm | Mark the station in view. At a fully resolved chart contact, mark the school instead. Anyone can call for help. |
| Hold middle mouse and move | At sea | Up for Help, right for Repair, down for Brace, left for Return. Release to send. The central option is a normal ping. |
| N held | Moving helm or open engine hatch | Monitor a working station. The first eligible operator retains the station while holding the control. |
| E then B | Stern service hatch | [Pull the weed off a fouled intake](Repairs.md). E opens the hatch. Throttling back also cools the engine. Watch for a half-speed redline. |
| B | At either rail | Hook the orange test buoy near the inlet at world X 6, Z −12. Its baseline reach is 2.5 m. This empty buoy exercises hook reach once per trip without generating a catch. |
| V held | With mic enabled | Crew radio replaces proximity audio. Sailing alone, a tap orders the [hired deckhand](Deckhand.md). |
| F1 | At sea | Enable or disable capture, mute individual speakers or set playback volume. F3 toggles diagnostics. |
| F2, F4, F5 | Host practice | [Preview recovery or exercise the storm](Recovery.md#run-the-sequence). Practice cannot award company XP or spend cash. |

## Training and gear

Training follows the selected job across every station. A different crew member can take over without losing the ship's progress. The operator supplies the applicable learned bonus regardless of their current training focus. Progress and shopping lock at departure, including a replay of an unfinished day.

| Job | First row choices per rank |
| --- | --- |
| Captain, steering | Soft Dock adds 5% to safe speed. Steady Turn reduces loose tote travel 6% on a slow turn. Fine Throttle cuts forward-to-neutral delay 8% when reversing. |
| Captain, sonar | Fish Sign reduces contact time 10%. Wide Sweep adds 5° at low speed. Deep Scan adds 5% to the 12 m depth limit. |
| Chief engineer | Cold Start increases idle cooling 8%. Clear Intake lets the hook be 3 degrees further off per rank. Early Warning gives five seconds of forecast. |
| Deckhand | Light Touch widens the tension limit 5%. Quick Strike adds 0.2 seconds when a bite starts. Buoy Hook adds 0.5 m of reach. |

One choice per row, up to four ranks. The captain has two rows, steering and sonar, and pays for both from the same points. Total cost by rank is 1, 2, 4 and 6 ordinary points. Rank selection replaces the previous pick. Refunds are free. Level 2 unlocks at 60 XP. Further rows remain out of scope. Two or three trips will generally expose only the lower ranks. The level-20 signature point stays reserved.

The First mate was a job of its own until the sonar moved to the wheel. A save from then is converted when it is opened: First mate experience is added to the captain's, up to the usual cap of 2,400, and the skills stay. If the captain's points can't pay for both rows, the sonar skill drops to the rank they can pay for. The chart table is still open to everyone, whatever they train. The first time a converted company is saved, the file from before is kept next to it, named like `company-1.bin.first-mate-12`. An older version of the game may refuse a converted save, and leaves the file alone. To go back to that version, rename the kept file to `company-1.bin`. What happened since is not in it.

Each active minute earns 4 XP. Add 8 for each of two distinct contributions, then apply the lower of 100 and five times active minutes, rounded down. Activities include steering, movement on deck, reeling, monitoring and repairs. The prototype bridges three seconds between work inputs. It excludes time inside the berth. Contribution types include lifting a catch, stowing a box, a repair, clearing an intake, an acted-on ghost warning, or marking a school from which a fish is deposited within 30 seconds. Host activity belongs to the manifest seat through reconnects. The receipt saves XP and job together, including after a tow. A lost contract resets learned jobs and kit while retaining best levels in that company's final record.

The GDD's $50 boots and $75 coat spend personal wages. The prototype gives boots 20% less severe-wave shove and the coat puts its wearer back on deck five seconds sooner. The service intake fouls at 70% heat. Above 90% throttle, heat builds 0.35 a second, or 0.75 when fouled. Redline doubles the speed used in the drag calculation to halve steady top speed until heat drops below 75%. These effect sizes, sonar depths, order timing and activity thresholds need playtesting.

## Network and save checks

- `Core/PortView.cs` pairs each public report with the host book revision in the latest world snapshot. An active recovery takes precedence. Stale or absent records wait for a match. Guests request missing reports again. The host still validates the stage, authority, revision, trip and lines as applicable. Purchases, job choices, receipts and payroll use the existing save transaction and retry path.
- Delay each transport channel separately. Try a sale, loss, early skip, guest rejoin, payroll and next departure. Verify no usable old desk, missing harbor or duplicate result. Reload an unsigned receipt and retry an interrupted write. Save and reload gear before the next departure. Check zero wages, leaving the captain offline, and switching operators mid-task.
- `Core/Comms.cs` and `Runtime/SeaTrial.Voice.cs` carry crew voice. [Crew voice](Voice.md) has the current rules and settings. The mic starts disabled and the choice is remembered. Enabling it opens the system default unless the player picked a device. Audio uses 16 kHz mono with 320 companded bytes per 20 ms of speech. The host forwards each frame once to eligible listeners. Proximity cuts off at 18 m. V uses the same stream for radio and ducks machinery. Speaker tags show location. Voice is absent from checkpoints. There is no hosted voice service, echo cancellation, end-to-end encryption or public Internet support. Local mute and volume are per connection.
- Check gain, delay, clipping, distant radio, voice switching, headset removal, focus loss, mute, recovery and disconnect. Verify no voice echo for nearby radio, no self playback and no ghost proximity. Look for stale station names or stacked markers. Check the 0.8.1 rescue sequence at [100 ms round trip and 2% loss](Testing.md#100-ms-and-2-link).
- The raw portable snapshot measured **1,208 bytes** and the redundant input packet **72 bytes**. Profile NGO headers, unreliable delivery size, dropped frames and allocations with six open microphones. Confirm there are no oversized packet warnings. The audio traffic estimate is 16 KB/s per active speaker before headers and fan-out.
- Record roles, job levels, XP, ghost downtime, time spent monitoring, earnings, engine heat, voice usability and minutes per trip. Capture both screens for a mismatched receipt or a failed recovery. Preserve a copy of the test save.

## Evidence and next decision

Run `dotnet run -c Release --project Tools/Checks` with .NET 8. All 69 scenarios passed here. The additional checks covered 180 simulated recovery timelines, plus the following five scripted companies. Each worked 20 minutes and had two contributions per day, sold six prepared full fresh boxes per trip, and reloaded between days. Everyone received $50 and then $75, bought both items and reached rank 2. This tests accounting and persistence with fixed inputs.

| Players | Target | Eligible sales | Cash after payroll | XP each |
| ---: | ---: | ---: | ---: | ---: |
| 2 | $840 | $1,800 | $1,750 | 288 |
| 3 | $1,020 | $1,800 | $1,625 | 288 |
| 4 | $1,200 | $1,800 | $1,500 | 288 |
| 5 | $1,380 | $1,800 | $1,375 | 288 |
| 6 | $1,560 | $1,800 | $1,250 | 288 |

The separate 40,000-contract economy runner reproduced the previous CSV byte for byte. It omits storms, upgrades and operator skill. A CFY3 file written by the baseline code with a flood and $75 wage loaded, funded the coat and restored under CFY4 with the same treasury. A compatibility compile used older Unity engine reference assemblies, two legacy Rigidbody property substitutions in a temporary copy and stand-ins for NGO, input and HDRP. **Unity 6 compilation, code generation, Windows audio, actual networking and human pacing remain unverified.**

Prioritize a real two-PC company through payroll, an upgrade and a mid-recovery reconnect. Repeat on four and six PCs and compare idle time for engineers and ghosts before moving to foundation stabilization.
