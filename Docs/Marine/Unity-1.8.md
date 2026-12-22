# Marine species and catch behavior · Unity practice handoff

**Unity integration request** • 20 December 2026 • `feature/1.8-marine-species` based on [63bb880](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/63bb880b5e11888643a5a9491e27a3d86512ccf5).

Please run the isolated branch in Unity and return **actual Game view footage of regional swimming and fish fighting the line** from two connected seats. Keep the test separate from main, releases, the company save and the current public build. No merge or publication is authorized. The generated Catch Practice scene uses the host simulation and staged gear stations. Identify this as Unity practice gameplay. It does not demonstrate a full company voyage.

## Priority capture list

1. Generate as described below. Verify that the camera sees the scene after reopening. Check 72,000 lux and EV 13.4 on the generated profile. Check actual pixels for clipped whites or silhouettes before spending time on the full run. Keep a failed frame and the Console if this fails.
2. Record all five swimming pairs using **Solo / Compare oceans → Swim**. Keep the profile and regional labels visible. Then capture a connected pair of school views at Bell Bank and Ice Strait, including a disturbance and the recovery. Capture at least one full bottom lift and settle on each coast. Distinguish the solo viewer from a networked run.
3. For the first two-player fight use **Gull Inlet → Line camera / Mackerel**. Let the second player join on UDP 7788 first. Both sides start F7 recording. Host presses **E** to start the bite timer. Click on Bite, track and pump with the mouse, hold left to wind, right to ease, click alongside. Leave one player on the hook close-up. Have the other press **C** for the station view. This changes only the local camera. Return the uninterrupted strike, run, lift and throw or drop. Repeat on Pacific coast study, then with pollock in Gull Inlet and Ice Strait. Watch for a detached hook, camera roll or line through the head.
4. Choose **Line camera / Hook 07** in Needle Sound and White Shelf. E starts the exercise. Clear the snag using the controls below. Record the pull on 06 through support and the tray, including seat two's Q input. Continue to a cod, clearing the tray and table between hooks. Show the same landed fish on both seats. These are authored encounters using live input. Herring use a net, so record the shallow-hem drill separately.
5. Repeat a **Blind rod** session. There should be no fish model or identity before landing. Check departure, reconnect under load, guest input rejection, single stock debit, receipt retry and record identity. Report build hash, Unity version, host and guest roles, tests, inputs, any desync and failures. Record fresh evidence on this branch separately from any future vessel integration.

## Getting the footage back

F7 toggles silent Game view recording in the editor or development player, up to 60 seconds per clip. It writes JPEGs at up to 20 fps plus `frames.csv` and `capture.txt` beneath `Application.persistentDataPath/MarineEvidence`. The Console prints the path. Use a visible Game view at 1280 × 720 or above and time scale 1. Check the first seconds before the full pass. The readback can affect frame times. Recheck input latency with capture off.

Run `python Tools/Marine/gameview.py "<capture directory>"` with FFmpeg installed. If it is missing, return the original frame folders as ZIPs with their CSVs and metadata for encoding. A direct Game view screen recording is also fine. Return the clips, SHA and test results to Nate in the integration chat or a private branch reply at `Docs/Integration-Reply-1.8-marine-species.md`. Do not substitute offline renders. Do not include saves or personal logs.

## Compare the regional pairs

After generating the scene, choose **Solo / Compare oceans**. Switch species, then toggle **Swim** and **Profile**. Both fish use one metre scale and independent seeded lengths. The viewer follows one individual per side and never opens a trip. Set Summer or Winter on the menu first. Back returns to the regional selector.

For schools and gear, choose the area and season at the bottom left, then host a drill. Clients inherit those settings. Use **Tab** for the mounted field marks. **F1** cycles through the comparison plate, handling notes and play. **F2** opens the host journal. Switch between regional and all-water bests. Prior nine-field rows remain available under all waters. Use the coast-wide solo recognition drill for hidden rod and hauler cues.

| Practice waters | Available stock |
| --- | --- |
| Gull Inlet | Atlantic mackerel and Atlantic pollock |
| Bell Bank | Atlantic herring |
| Needle Sound | Atlantic cod and Atlantic halibut. Free-search longlining permits one incidental halibut index. The scripted hook drill still guarantees the teaching sequence. |
| Ice Strait | Pacific herring, Alaska pollock, Pacific cod and Pacific halibut |
| White Shelf | Alaska pollock, Pacific cod and Pacific halibut |
| Pacific coast study | Pacific mackerel only. This reference exercise does not add a campaign port. |

The host assigns regional species to a single population in the existing compressed practice inlet. Calendar simulation and map-specific bathymetry remain outside this trial. The season selector sets migration speed, preferred bottom depth, vertical feeding layers and observation pace. The summer and winter choices are game presets. In the controlled observation camera the study patch stays fixed, and the displayed samples also supply sonar. Gear modes draw from the host population and use their own gear-specific paths.

| Family | Atlantic cue | Pacific cue | Typical cm, Atlantic / Pacific |
| --- | --- | --- | --- |
| Mackerel | Elongated school, greater side pressure | Tighter group, stronger run toward the rod | 37 / 34 |
| Herring | Steadier depth, follows the curtain earlier | Dips farther, seeks a shallow lower edge | 26 / 22.2 |
| Pollock | Larger first dive, smaller follow-up | Two more even dives | 61 / 51 |
| Cod | Longer glide, slower knocks | Steady tail, quicker taps | 72 / 66 |
| Halibut | Longer rest, lower lift and sustained load | Earlier lift and wider lateral pull | 115.5 / 107 |

**Verification.** Portable tests include repeated simulation ticks, full rod landings and processing on both coasts in both seasons, net retention and sale retries, hook 07 to supported hook 06 on both coasts, new packet fields and old log compatibility. The summer shallow-hem exercise retained 7 of 12 in Bell Bank and 6 of 12 in Ice Strait. Winter retained 7 and 4. The detailed offline bottom test checked 41 seconds of cod and 48 seconds of halibut per ocean. Minimum clearance was 2.44 mm across all cases. Live Unity lighting, camera framing, client interpolation, NGO transport and physical contact remain unverified. Test both host and joining player on matching builds. Compare the same sample after reconnect and watch the near fin through a full turn.

## What is ready to try

Choose Needle Sound or White Shelf for the two hook calls. At 07, watch whether the line stays put as you ease. At 06, hold the brake while a second player steadies the cradle. The same halibut should keep its length and time out of water through handoff and icing.

1. In the complete clone, fetch and check out a separate worktree for the feature branch. Use this checkout directly. It supersedes the previous ZIP.

   ```sh
   git fetch origin feature/1.8-marine-species
   git worktree add --detach ../Marine18Review FETCH_HEAD
   ```

2. Use the repository installer on a fresh Unity 6.0 LTS High Definition 3D project. Match the team’s 6000.0.58f1 setup, HDRP 17, Input System 1.14.2, Netcode for GameObjects 2.4.4, Transport 2.5.2 and Test Framework 1.4.6. With an existing disposable Unity copy at that exact revision, copy the feature checkout’s Assets/Minnow contents with the editor closed. Preserve the existing .meta files of the two modified Core scripts.
3. Choose **Minnow → Marine 1.8 → Generate catch practice**. This writes Assets/MinnowMarineLab/CatchPractice.unity, wet skin, eye and fin materials, skinned meshes, twenty fish prefabs and the network player. Run twice and check GUID stability. Run Minnow.Marine.Tests in Edit Mode. The assembly includes a generated-prefab inventory test. Use only this scene in a temporary build profile. Build on one PC and use identical binaries.
4. Host a practice station or join by trusted LAN IPv4 on UDP 7788. This station uses a separate NGO protocol 1803. Seat 1 operates the gear. Seat 2 receives throws. Seats 2–6 can assist at the brake. They share station state and can choose the local fight view independently. No independent walking or Steam identity claim is implemented here.
5. Esc leaves. To roll back, close the disposable project and return to the prior worktree. Only Assets/MinnowMarineLab is generated by this menu. Keep test records under persistentDataPath/Marine18Practice separate from company slots. The sole PlayerPrefs setting is Marine18Practice-Epoch. No build profile changes are made.

## Controls

| Station | Exercise |
|---|---|
| Five underwater views | Hold left mouse to disturb the group. A scripted observer moves through a second pass. Watch the depth band, confidence and alarm. The underwater camera is for review. A deep fish can be visible to this camera while absent from the sounder. |
| Blind rod | The teaching cast starts on a shallow sample. Wait for the bite and click. Hold left mouse to reel. Ease with right mouse. Track laterally with the mouse and pump by lifting. Click again alongside. If you break off, leave and restart. The actual FightDial graphic and FishFight calculations are reused. |
| Deck | L toggles gloves. Left click throws to the opposite palm. Seat 2 holds R to intercept. G drops. R recovers nearby loose fish. E at the host toggles the practice chest. I deposits from the held station. T aims at the chest. The two fixed palms stand in for walking reach. |
| Nets | Compare closing, open-side and shallow-hem runs. After lock, E brails up to four fish per stroke through the processing wells and ices the accepted slice. Skip this step and the committed fish remain in gear. |
| Hook 07 | 2 hauls. When snagged, tap 4 to pay out for about 1.6 seconds. Right-click brakes. Hold A to reduce the side angle below 34%. E tests. Press 2, then E at the rail to return 07. Press 2 again. At 06 a helper presses Q before the operator presses E, or the solo operator presses E twice under brake. Continue E to unhook, lift, lay, receive and ice. At the last step P prepares and ices cod, B spends it as bait. The test carriage moves from control to bench. |
| Chart | Hold Tab to look at the physical board. F1 cycles the two plates. F2 shows the host’s practice personal bests. |
| Solo blind recognition | A five-second trial hides names until a call. Choose a guess, intended next action, experience and confidence. Submit after 1.5 seconds. Calm or swell starts a new trial. The common-motion condition is randomly assigned to 25% of cases. All trials are silent. Run python Tools/Marine/score.py on calls-atlantic.csv or calls-pacific.csv to separate matrices by gear, control, swell and experience. Rows contain actual, guess, action, confidence, experience, tick, control and swell. Index order follows the choices in Calls.cs. |

## Coordination map

| Persistent species proposal | Local kind and drill | Processing in this trial |
|---|---|---|
| 1 Mackerel | StockKind.Mackerel preserved. Rod in Gull Inlet. The stock adapter also admits shallow net samples. | Intake.Mackerel 0. Whole $100 per box. |
| 2 Herring | BellWater Ribbon 2. Scripted ring in Bell Bank habitat. | Intake.Herring 2. Whole $150. |
| 3 Pollock | Gull Inlet, feeding edge of a deeper layer. Rod only. | Intake.Pollock 4. Eligible for ice and records. Sale blocked. |
| 4 Cod | Needle Sound, Hauler.Species.Cod 1. | Intake.Cod 1. Whole $160, prepared $200 or bait. |
| 5 Halibut | Needle Sound, Hauler.Species.Halibut 2. | Intake.Halibut 3. Whole $220. Two supports. Throw and bait denied. |

The region labels select practice habitats. There is no change to the region unlocks or to Bell Bank’s scene. The source group is independent of the renderer slot, local kind, lot ordinal and hook number. Do not cast between enums. The two shared Core changes are an optional sample callback, motion profile setter and enum extension in Grounds.cs and opt-in species parameters in FishFight.cs. Calls without a species retain the old calculation. No branch changed the company Watch lifecycle in this package.

**Gear owners.** The trial creates one Watch and one Population per practice trip, and records the epoch. One low-ID allocator serves the 1.1 and 1.6 adapters. Rods use Population.NextRodOperation. A FishSample bit can be held once. Rods resolve on deposit or loss. Net lock commits a wet lot once. The 1.2 Offer, Reserve and Tip excerpt owns scoop capacity. Only accepted items move forward. Hook support closes the stock once. Direct receiving validates the current set, operation, sample, hook and air time, then puts an Item into the table bin. It cannot manufacture a scoop. Each table item is either processed once or held for a retry. A lost committed catch stays debited. The manual trial limits storage to six homogeneous four-fish boxes, including partial boxes. Gear stations are mutually exclusive in this scene.

**Scope of reuse.** The 1.1 underwater trial provides the sole curtain solver. Its circular payout completion time and sink rate vary here. The 12 identities are a selected subset of the finite school. Swimming during the set is its local swept-path experiment. The 1.6 owner’s [dca0e32](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/dca0e3293d78a3b52c9f22cb4306013724afe9c5) supplies the isolated hauler, support, bottom, lease and snag code. The known 12-hook return assigns authored indices to the two school types. It is a reproducible substitute for aligning a regional bottom track with the moving school. Voyage.Find also checks real positions in an unscripted query test. The saved 1.2 review supplies the intake subset and processing item. It has no remote integration branch in the checked inventory. The extensions live under Minnow.Marine to avoid collisions. Reconcile the extensions with their owners before production use. No full 1.2 automation, live 1.3 load scheduling, B3 vessel or region merge is implied.

**Networking and records.** Commands are owner-checked and sequenced. The host sends full presentation snapshots at 12.5 Hz. Public rod information excludes unseen kind and source bits. Underwater review cameras intentionally show animated fish. Rejoining repopulates the display and frees the former seat. The host journal uses a pending file and replacement. In this scene the credited angler or set owner is practice seat 1. Helpers are recorded separately. A reusable record filter also tests a guest owner. Stable account claims and per-guest durable synchronization await the company owner’s approval. The laboratory does not write XP, payouts, quotas, cosmetics or company saves.

## Physical observations and limitations

The original Pacific measurement board is [to scale](Measure.jpg). Compare [silhouettes](Silhouettes.jpg) before checking markings. Ten original meshes use 14 transforms with weighted spine and tail, jaw, opercula, pectorals and a barbel control. Other fin rays bend with the adjoining spine. Separate flatfish axes keep the eye pair uppermost. One world unit in the source body becomes the seeded length in metres. The first four visible fish use the detailed meshes and up to twelve use light meshes. This is a bounded pool by index. Distance sorting and GPU instancing remain open. GLB review rigs use the same geometry at typical length, with nine preview actions each. Unity generates its own procedural animation rig and needs no third-party importer.

| Pacific reference | Low / typical / upper length in cm | Reference mass at typical length | Exceptional per 100,000 |
|---|---|---|---|
| Mackerel | 22 / 34 / 55 | 410 g | 929 |
| Herring | 15.5 / 22.2 / 33 | 110 g | 961 |
| Pollock | 32 / 51 / 82 | 1.1 kg | 1,029 |
| Cod | 41 / 66 / 104 | 3.05 kg | 965 |
| Halibut | 72 / 107 / 179 | 13.3 kg | 999 |

These are proposed game distributions. The seed, species, group and sample determine a bounded percentile. Mass scales with length cubed plus a bounded condition factor. Trophy cutoff defaults to 9900 of 10000. No premium. No throws for halibut or items above 8 kg. The large 1.790 m test specimen weighs 58.569 kg. It fits the trial’s 1.88 m cradle but exceeds the 1.60 m bench by 190 mm. Do not shrink it. Test an extended tray and the hold turn on B3 with two and six crew before approval. The load probe sends 62.071 kg of iced fish once through Hydro.Centre on a 26,500 kg reference hull at Deck.Cargo(+1). Center shifts 3.86 mm starboard and 5.84 mm aft. This static center-of-mass result is not a dynamic trim measurement.

## Validation and open gates

- Run `dotnet run --project Marine.csproj -c Release` inside Tools/Marine with .NET 8. [Portable output](Portable.txt) covers identities, stale claims, retry, mixed pricing, grip, two-ended return, observer form, packet ordering and full control sequences. The assertion count includes repeated ticks. The [mesh check](Meshes.txt) comes from `python validate_meshes.py`.
- The six-fish return yielded $270 in comparison value, or $230 with one cod diverted. The same lengths came back from either end. At 12,000 and 24,000 ticks an uniced sample drops to 80% and 50%. Zero air time is valid. Prices remain integer cents. Pollock generates no receipt. No company sale ran.
- Original unregionalized control seed 27 yielded 12 retained, 7 retained with 5 through the side, and 7 retained with 5 below the weighted edge. The same five tags 03, 04, 06, 08 and 11 left in both escape cases. Fish centers plus the 1.1 margin determine clearance. Fins can still overlap the strand. The deep and open-side outcomes are authored experiments.
- A recorded response policy landed both rods. Fixed taps brought the mackerel alongside and broke the pollock line. This proves a difference in the input response. No player recognition accuracy has been measured. Chance is one half for rods and one third for haul calls. The 100 synthetic submissions only check matrix and form integrity.
- The packet model uses 50 Hz ticks, alternating two or three ticks each way and 2% independent loss. It exercises 2, 4 and 6 seats on a school display. The six-seat run sent about 42.3 kB/s of aggregate snapshot payload before framing. This excludes transport overhead, voice and client acknowledgments. Timing in the log covers the portable practice step. Host and guest frame times, GC, draw calls, active bodies, 0.9.9 regressions and actual network play have not been measured.
- Separate .NET Standard 2.1 builds checked Core and Marine. A temporary Unity interface stand-in caught reference and C# errors in editor and runtime files. No Unity Editor, IL postprocessing, prefab generation, Edit Mode run, player build, live network test or verified gameplay capture was available. Run a real build on the integration machine. Check HUD fit, clear colors, exposure, transparency, rod and lead alignment, palm entry, gill flex, actual audio, side access, drops, tray and chest collisions. Rejoin during the fight, throw, cradle and icing in real clients. Record a paired video and compare matched 0.9.9 camera and storm profiles.
- The lab uses a flat practice surface and anchored hands. Its controlled flight and impact proxy do not replace the moving-deck sweep. Existing Sea Trial throws, audio and rescue controls remain separate. Birds, boils, directional sound, B3 clearance, adaptive visibility, automated processing and shared production profiles remain integration work. The blind survey is silent. The recording of a participant is opt-in via submission.
- The three MP4s are silent offline OpenGL reviews. School formations, hands and camera poses are staged. Rod load, slack and movement come from the C# traces. Haul cues use the signature functions with a common baseline. The net and deck transfer replays use recorded coordinates. They are separate from the generated Unity scene.

## Migration proposal for 1.9

Keep the old six slots readable. Store each occupied slot as species ID, item count and integer cents with checked totals. Add ordered item receipts keyed by durable company and trip IDs, gear operation and ordinal, with the source group and sample retained. Legacy byte values decode as mackerel cents times 50. Never write the new values into old bytes. Back up, validate totals and grades, write a versioned temporary checkpoint and atomically replace only after readback. Persist applied sale IDs in the same transaction as quota and cash. Use a matching transport schema and reject old clients before load. Roll back by restoring the pre-upgrade file with the matching executable. Review account-owned journal credit separately. No migration is executed here.

The herring roll and the easy rod fights reported from Unity are covered in [Fights and herring](Fights.md).

See [provenance and build notes](Sources.md).
