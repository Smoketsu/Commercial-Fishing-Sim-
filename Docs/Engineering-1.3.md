# Engineering 1.3 | Unity integration handoff

**Start in Sea Trial → Practice / Original fixed schools. Press Insert on the host before starting a flood.** The starboard panel, port drum and processing station appear in this unsaved exercise. The main menu's company mode and the separate Blue Heron B3 scene do not launch it. For the ordinary Tin Minnow service check, use the stern hatch without pressing Insert.

Fetch the branch in a clean local worktree from the repository root.

```powershell
git fetch origin feature/1.3-power
git worktree add --detach ../Minnow-Engineering FETCH_HEAD
Set-Location ../Minnow-Engineering
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Checks -- engineering
dotnet run -c Release --project Tools/Heron -- --test
```

**Integration status, 20 December 2026.** Replayed the reviewed code on main at `89f06cc8930a541990f8776fa6660221c3270b46`. Preserved the commercial test list, cargo HUD, ledger updates and separate protocol definitions. Ordinary Sea Trial stays on protocol 17. MINNOW_COMMERCIAL stays on 19. The default exercise is the acceptance target for 1.3. In the [engineering results](Engineering-1.3-results.txt) the linked tests use simulated timing. On the updated base Tools/Checks printed 218 PASS lines before and 227 after. The Blue Heron portable Trip, Service, Storm, Crew and Bundle checks passed. No live Unity or Windows multiplayer results are claimed for this branch.

**Unity agent return requested.** Record the tested commit, Editor compile and regeneration results, Windows builds and 2/4/6-player results. Capture the hatch and both panel and cutter views of a priority stop, an ignored overload and a guarded restart. Include the guest view, directional sound, any bad first action and observed time away from the panel. Repeat a loss of station during a rescue. Report what still needs wiring to HeronWatch separately. Do not overwrite B3's placeholder machinery or change the commercial ledger during this test.

## Power interface

For 1.1 and 1.2, sample demand once per 50 Hz host step, after safety and before consumers. Pass a bit per requested circuit into `AuxBoard.Resolve`. Stable bit values for Winch, Sorter, Cutter, Icer and Pump are 1, 2, 4, 8 and 16. Draw is fixed at 2, 1, 2, 1 and 2. Read `Supply.Units`, `Reason`, `Trips` and `Revision`. Clear drive on a lost grant, latch the brake in 1.1 and require new operator input. In 1.2 retain the original lot, routing, work, guard and first air tick. Drop demand on pause and only request again after a local safe resume. Gravity and bypass don't request power. Never write inventory from the breaker board.

Replay with other loads held steady. Run batch 1 for ticks [0,200), request pump and priority together for [200,500), then remove the pump request and have the operator confirm and resume. Finish once at tick 700. Uniced age equals 700 ticks, powered work equals 400. Exchange the operator at tick 200 and repeat. This proposal is local for review.

## Review build • 19 December 2026

The original local review used base `5d258d7`. The GitHub branch includes the later integration work described above. Use matching builds on all stations. The production WorldRpc layout stays intact.

The first-person film is a 40-second offline OpenGL replay using the branch meshes, the game's Oilskins rig, recorded C# state and a separate stereo mix. It uses a staged machinery space, selected camera angles and time cuts including the drain. The Unity trial uses the actual practice deck. Treat the film as a timing and interaction reference. The finished hull, live net drum and processing economy remain with their owners.

### Bring it into Unity

1. Start from the isolated worktree above. All equipment, metadata, sounds and generators are on the branch.
2. Use the existing 6000.0.58f1 HDRP setup and package list in Tools/dependencies.json. Use the repository's normal clean installation workflow for a fresh project. In an existing integration copy, preserve local edits and import the changed Assets/Minnow files with their metadata. Keep Tools and Docs outside Assets.
3. Run **Minnow → 1 Generate and open Sea Trial** twice. Check Console after each regeneration. All model packs are included. SeaTrial builds each rig once at runtime. No scene editing or manual component assignment is needed.
4. Enter Play, host ordinary practice, then connect matching guests. At the hatch, open with E. Test Home and F5 separately. F8 returns to the standard unsaved boat. On a clean practice deck press **Insert** to enable the Blue Heron load trial. The trial starts with a braked drum and four units feeding three machines. It uses the Tin Minnow as a temporary test platform. It does not install the 1.1 kit or change the company's starter boat.
5. Run Edit Mode including FoundationTests. Run Play Mode including EngineeringSmoke.UnsavedSupply, DeckSmoke and the existing SeaTrial and ocean checks. Record any first-run OceanSmoke.NativeDisplacementContactAndCut issue separately as flagged in Unity-Integration-Status. Re-run the 0.9.9 card before authorizing a merge. Roll back by returning to the original checkout and regenerating. No save migration is needed.

## Play the job

| Station | Controls and feedback |
| --- | --- |
| Stern service grate | E opens. N monitors. Home sets 68 heat in unsaved practice. Hold full ahead past 70 to foul the strainer. Ease off and check the falling needle while debris remains. Press B to [pull the weed off](Repairs.md). The screen clears and flow returns on completion. |
| Leaks | F5 opens both seams and enables the standard danger rules. On the ordinary boat P at the open hatch starts the existing pump. T takes one patch. Follow the side hiss and wet trail. [Bolt the plate over that seam](Repairs.md). Return for the second patch. Let the residual water drain. P at the helm retains its existing meaning. |
| Powered practice | Host presses Insert before flooding. Aim at a button and press U, or press Y to cycle and U to confirm. Backspace returns to aim. J releases the station. Walking away, losing the seat or going overboard releases it too. The nearest console wins. K stops drum and processing from any console. P at the starboard board controls the trial pump. T at the hatch still gets a patch. |
| Starboard board | Preview shows the next lift, without reserving power. Priority pauses cutting for pumping. Press the same control again to restore Normal. Pump requests or releases two units. Reset only clears a cold electrical trip with sufficient headroom. Isolate disconnects the cutter. Use the winch lever to isolate the drive. Reactivate each disconnect at the same fitting. |
| Port aft drum | Haul is operator-only. Brake parks the suspended test load. Losing drive discards motion demand. After a stop, use Rearm here, then Haul. The engineer can remove supply but cannot command motion from the board. |
| Port processing | Divert moves four of eight mock hopper fish to hand processing. Hold pauses cutting. End injects a visible jam in practice. Clear removes a jam while stopped. Check confirms the guard. Start resumes only when safe. After a shared stop, select ArmLine at the upper red lamp, then inspect and restart. The board cannot cancel either local stop. |
| Crew calls | Middle mouse pings use existing service and rail anchors. Call the obstruction at the hatch, pump request at rail 5, cutter condition at rail 2 or readiness at rail 3. V retains the radio mix. F1 gives the key reminder. F8, tow and return clear the trial. |

### Three runs worth comparing

**Prepared haul.** Run Preview and Priority while the cutter is active. Have a second player run the drum. Open both seams with F5. Request the pump. Demand moves from the cutter to the pump in one host step. The working pump removes three points per second against four entering. Send someone to the seam while a friend diverts incoming whole fish. The gauge reverses after the first seal. After the second, let the pump finish.

**Finish the cut.** Park the drum before asking for the pump. Its two units become available while the cut continues. Two players can leave the braked drum to repair and work the bypass. The cutter operator must explicitly inspect and resume a paused batch. A new grant never releases the brake.

**Ignore the warning.** Repeat with Normal selected and six units already in use. See 8 requested, 6 available. The new request waits. Running equipment keeps its grants. Shed an active load or accept the cutter trip on the 150th consecutive excess step. The card tests 75, 150 and 250 ticks, or 1.5, 3 and 5 seconds. Three seconds remains provisional. With two leaks and no pump the extra wait costs roughly three points per second compared with immediate pumping. The six-unit fixture only ever needs to drop the cutter. Lower-priority fallback order after the cutter is sorter then icer. Protection never sheds the pump or releases a brake.

## Integration boundaries

- **Net and processing.** Replace PowerTrial's demand sources when the actual controllers are available. The runtime currently calls RunBoard immediately before Watch.Tick. The host advances the real Danger.Water exactly once and reads only the pump grant. Keep that ordering when a consumer joins Watch. Gear checks must run before advancing the associated motor. Stop load and motion in 1.1 on a lost grant, then explicitly rearm. The starter takeoff is separate. The simulation has no net forces or new inventory writes.
- **Processing.** The fixture uses independent back-to-back sorter, cutter and icer test lots, each running 200, 400 or 300 powered ticks. The icer captures exposure only on completion. The cutter has its own lot ordinal, elapsed powered work and age even when paused. Its grade steps at 12,000 and 24,000 ticks. The eight-fish bypass represents new arrivals. Keep these test counters out of 1.2's hopper, reservation, boxing and payout ledgers. In production, use original per-fish stamps from 1.2.
- **Host and guests.** Station commands carry expected lease, actor revision, epoch, explicit verb and sequence. Derive identity from the connection. Check active danger, free deck hands, reach and ownership. Claims follow host receipt order. Emergency stop ignores ownership and lease. The host records one result state and rejects stale input. Full practice images replace prior state only at newer ticks within the epoch. The first image on join is silent. Stock recovery invalidates the trial. The existing company reconnect and eligibility rules remain in force.
- **Transport.** The practice-only named channels are minnow.power.ask.1, reliable sequenced, and minnow.power.view.1, unreliable sequenced. The latter is a full state every six steps on an odd tick. On .NET 8 the payloads measured 24 and 128 bytes. The view costs about 1,067 bytes/s per guest before headers, or 5,333 for five. No claim of captured NGO packet sizes. Confirm native layout and coalescing on the actual Windows build. Use matching binaries because protocol 17 alone cannot prove the practice extension exists. The only observable action between consecutive images is the latest. A very brief guest cue can be missed. Measure before adding a reliable event channel or changing the production protocol.
- **Vessel and navigation.** Existing flood weight, heel, drag, redline and propulsion calculations stay in control. No second speed or power model. The future Blue Heron must supply its own deck collisions and route checks. The trial's outboard display rigs are visual and do not alter the motor or mask rod sockets. Do not place the port trial machinery on top of the 1.1 cassette. The six-unit trial is an alternative fit.
- **Character, HUD and sound.** EngineeringMotion uses SeaMotion.Bend and the existing Oilskins vertices. Accepted controls animate in the first-person view. No forced tilt or station camera. Separate sounds mark contact, buzz, run-down, restricted intake and restored flow. Existing machinery gain, engine beds, patch, pump and directional leak sources remain active. Remote workers use the existing crew bodies. Full third-person tool poses, contact tuning for different eye heights, in-game voice masking and interrupt readability need Unity review.

## Space for the vessel artist

All measurements are metres. X points starboard, Z forward and Y up. Face coordinates use right and up as seen by the operator. Nominal test eyes are 1.47, 1.63 and 1.81 above deck. Check the actual Deck.Eye presets in the integrated build. Allow a standing area at least 0.9 wide and 1.0 deep in front of the controls, outside the emergency aisle. These are game clearances.

| Assembly | Face dimensions and center | Operator and motion |
| --- | --- | --- |
| Tin Minnow grate | 0.95 × 0.402, centered (0, 0.02, −3.537) with the existing 1.02 × 0.984 hatch | Approach from aft within 0.88 of the locker. Slide existing hatch forward 1.06 below deck. No door arc. Clear target at local (0, 0.026) on the inspection plate. |
| Blue Heron board | 1.32 × 1.08, case depth 0.201, center (2.05, 1.49, −2.70) | Face starboard from X 1.2–1.45. Buttons across X −0.50 to +0.50 at local Y −0.372, 0.20 pitch, 0.062 projection. Reserve a 0.68 radius per leaf for a future pair of service doors. The practice case stays closed. |
| Drum controller | 1.00 × 0.86, center (−2.05, 1.40, −4.86) | Face port from X −1.28. Button centers at −0.33, −0.11, +0.11, +0.33, Y −0.248. Allow 0.32 depth for the exposed test drum. |
| Guarded line | 1.31 × 0.89, center (−2.05, 1.40, −3.36) | Face port from X −1.28. Six buttons on the same pitch as the board at Y −0.272. Guard protrudes 0.235. Port seam is forward of this fixture. |

Practice reach is 1.19 from the rail reference at X ±2.14. Survey line of sight, rod fittings, the covered line, overhead guard, two moving trays, all six lids, ice, hatch, outboard ring and ladder on the final hull. The assisted targeting option deliberately permits selection without precision aim. Server checks use proximity and crew state. There is no final-hull obstruction ray test yet.

## Measured results

Portable .NET 8.0.408 in Linux. The original suite printed 208 PASS lines. The feature delta over the newer integration copy printed 217 and exited successfully. Nine new cases also enter the existing FoundationTests enumeration. A separate 200,000-step randomized request, isolation and reset sweep stayed within six. The checked-in simulation exercises 180 recovery timelines, including 90 mid-tow joins, and 60 settlement/payroll reloads. The optional 1.1 bench on the integration copy retained its documented immediate-throw miss on two-seat cycle 19. Confirmed-aim and delayed groups each passed 20/20 for two and six.

| Controlled case | Result |
| --- | --- |
| Flood, pump on | 60 → 70 in 10 s with two holes, then 70 → 60 in 10 s with one |
| No pump | 60 → 100 in 10 s. Critical begins on the threshold step. Alive at count 499, sunk at 500 |
| Actual repair inputs | 85 ticks held, release brace, 150 fresh ticks. First seal leaves 64.68, then 54.68 after another 10 s |
| Operator replacement | 200 work, 300 paused, 200 work. One cut at 14 s and 14 s of age. Icing interruption keeps elapsed exposure |
| Protection | Denied early reset, stale drive, overboard, lease dispute, duplicate commands, invalid actor/epoch, jam plus isolation and shared stop all checked |
| Thermal | 90% boundary, fouling, redline latch and recovery, cooling with persistent debris, intake hold and existing talent forecast passed |

### Nine scripted 21-minute watches

Each row was repeated at two, four and six seats. Identical event timing isolates the supply decision. The mock crews use scripted station placements, independent feed timers, and fixed repair starts. The quiet run has no forced fault. The others start at 60 water. The engineer doubles as runner on two seats. Larger groups use separate drum and line operators. The rescue runs below add concurrent repair. Identical results across sizes do not establish human workload equivalence.

| Run | Accepted actions and seals | Seconds away from board | Peak water | Cutter stopped | Dry after request |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quiet | 4 | 1,254.80 | 0 | 0 s | Already dry |
| Priority | 13 | 1,251.04 | 71.18 | 26.20 s | 40.24 s |
| Unprepared | 12 | 1,253.02–1,255.02 | 80.12 | 23.22 s | 43.22 s |

The unprepared line kept cutting for 149 additional ticks. That bought 2.98 seconds of work but triggered the flood alarm. All runs spent zero seconds above redline and lost no simulated grade. These are machine downtime and station occupancy measures. Human involuntary idle time, retention, wrong first action and enjoyment are unmeasured. Flag any two-minute involuntary wait over a real three-day quota. Ask fresh crews whether a rising gauge and audible discharge mean they need a patch, a reset or less throttle. Compare their first action before explaining the solution.

### Delayed transport and rescue

50 ms simulated per direction, 2% independent random loss target, retry delay for commands, duplicate and delayed images. Twenty sessions per size. The engineer was a guest. The latest-joining observer starts after 1.8 s in the larger sessions. Every observer saw one trip and converged after reset and local resume.

| Crew | Observed trip edges | Worst view delay | Lost command / image attempts | Full hopper rescues in swell |
| --- | ---: | ---: | --- | ---: |
| 2 | 20/20 | 130 ms | 0/80 and 24/1,160 | 20/20 |
| 4 | 60/60 | 250 ms | 2/82 and 61/3,180 | 20/20 |
| 6 | 100/100 | 270 ms | 3/83 and 117/5,500 | 20/20 |

The additional moving rescue fixture parks the drum, leaves the hopper full, holds the cutter and pumps throughout. At four and six the extra deckhand seals the port leak during the rescue. Worst return was 7.8 seconds. This exercises Watch, the real ring and reboarding, plus the simulated supply. It omits suspended-load collision, live packet transport, a guest captain's simultaneous helm inputs and human reaction time.

### Remaining review gates

Unity was unavailable. Edit Mode, Play Mode, Unity regeneration, Windows host/guest builds, line of sight, HUD scaling, live traffic and actual performance remain open. Test guest captain and guest engineer, join while a breaker is already tripped, disconnect during the stroke, repeat stop during reset, skip tow, and return to a clean deck. Run on separate PCs at measured 100 ms RTT and 2% each way. Check 1080p p95 ≤20 ms ordinary and ≤25 ms storm, p99 ≤33.3 ms, memory after repeated practice starts and clarity over V. Preserve the first failing trace. The runtime loads texture atlases when rigs are first built. Check the initial hitch as well as steady state.

## Reference and reproduction

The [MCA flooding guidance](https://www.gov.uk/government/publications/mgn-165-amendment-2-f-fishing-vessels-and-the-risk-of-flooding/mgn165-amendment-2-f-fishing-vessels-risk-of-flooding) informed the independent high-water warning, the seam search and the distinction between a pump and a dry bilge. [Fishing vessel survey guidance](https://assets.publishing.service.gov.uk/media/5e32e322e5274a08f0fec3b3/Fishing_Vessel_Surveys_and_Inspections__How_to_prepare_for_your_next_MCA_visit.pdf) informed lighting, guards and accessible machinery. The [marine diesel service manual](https://greenmountaingenerators.com/wp-content/uploads/2012/10/ONAN-SERVICE-MANUAL-MDJA-MDJB-MDJC-MDJE-MDJF-MARINE-DIESEL-GENSET-ENGINES-974-0750.pdf) connects restricted cooling flow and overheating. [DEIF's marine switchboard case](https://www.deif.com/cases/marine-offshore/load-shedding-system-for-offshore-project/) informed the overload warning and selective shedding. Supply units, the three-second trip, fouling threshold and patch interaction are fictional gameplay abstractions. This is not vessel operating guidance.

New equipment, wet effects, gloves animation and synthetic equipment sounds are project work. The original oilskin mesh and engine, pump, wind, winch and leak recordings come from the integrated project. See Recorded-Sound-Credits.md for the CC0 source index. The generated labels use Barlow Condensed Bold under the SIL Open Font License. No font binaries are distributed. Five packs use 31,300 triangles in total before a second seal instance. The generators reproduced identical file hashes twice in scratch. The captured C# replay was byte-identical on the newer integration copy.

The round instruments are made by `gauge` in `Tools/Engineering/models.py`: a black printed face set back behind a rolled metal rim, with a tapered needle. `dialface` paints the face. `scale` is the numbers on the main marks, `unit` the small word, `green` and `red_from` the coloured ranges from 0 to 1. The parts named `glass` and `rim` get their own shine in `EngineeringKit.cs`. The board (`Board`) in the power practice uses them. The pack `Service` is only the sea strainer: heat and bilge water are read at the helm. `PlaceStrainer` in `SeaTrial.EngineeringView.cs` puts it beside the Tin Minnow's engine, under a flap in the grate, and on the engine room floor against the diesel in the Blue Heron and the Northbound. A hose runs from a valve on the hull to its bronze head and another on to the engine. While someone clears weed, `StrainerView` in `SeaTrial.Repairs.cs` shuts the valve (`valve0`, `valve1`), opens the flap (`gate`), takes off the lid (`lid`) and lays each strand beside it. When the last strand is out, `water` fills the basket and it closes again. Pulling counts only once the lid is off, about .8 s after B. `under` holds the Tin Minnow's hoses, `floor` those and the post of the two bigger boats. Set `PACKS=Board,Service` to write only those packs, so the others keep their committed scuffs.

Use the committed assets directly. For optional visual reproduction, run from repository root on a machine with Python, NumPy, Pillow, SciPy, ModernGL, EGL, FFmpeg with libass and Barlow Condensed Bold. Set BARLOW to the installed font file and OFFLINE to an existing staging directory when running Tools/Engineering/models.py. Run sound.py and meta.py from the same tool folder using repository root as working directory. Export with `dotnet run -c Release --project Tools/Checks -- engineering-capture STAGE/frames.bin`. Pass STAGE to render.py and mix.py. In STAGE, mux with `ffmpeg -i silent.mp4 -i mix.wav -vf ass=titles.ass -c:v libx264 -crf 19 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags faststart -shortest review.mp4`. Generated sets and subtitle overlays are offline only. The printed controls and diagnostic captions are not a Unity screenshot.
