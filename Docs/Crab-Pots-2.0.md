# Northbound 2.0 • Set and recover pot 003

**Unity integration request** — Pull the latest `feature/2.0-crab-pots` and test both seats aboard Northbound A2 R6. Please return the tested SHA, both logs, the phase CSVs and actual host, guest and side-by-side gameplay MP4s. Post results or artifact links in [the integration reply](Integration-Reply-2.0-crab-pots.md) on this branch. Keep the scripted pair and two-human sessions labeled separately.

This branch adds a full cycle to the isolated two-seat drill. The new deck format **NB07** omits the old static table. Regenerate the deck and rebuild both players with protocol 203. The host carries one pot through launch, settlement, buoy pickup, block feed, powered haul, braking, guiding and latching. A lost guest freezes that pot until a replacement connects.

## Build the player

1. Use the matching Unity 6 HDRP project with the Input System, NGO 2.4.4, Transport 2.5.2 and the complete Assets/Minnow from this branch. Use a disposable copy of the project. Do not regenerate Sea Trial. Stop any prior LAN test.
2. Get the 2.1 art in a separate worktree from the repository root. If the full R6 model is already unpacked, only the final command is needed with its path. StageR6 requires Python and NumPy. It checks the pinned digest, converts axes and winding once, and emits the review deck beside the script. It requires no glTF package or package changes.

```powershell
git fetch origin design/2.1-northbound
git worktree add --detach ../NB20-Art f069181db333244d5e4cd2894558d7af3e0da3a1
py -3 ../NB20-Art/Tools/Northbound/R6/Unpack.py full
py -3 Tools/CrabPots/StageR6.py ../NB20-Art/Tools/Northbound/R6/Northbound-A2-R6.glb
```

3. Choose **Minnow → Trials → Northbound 2.0 LAN pair**. Select **Tools/CrabPots/Northbound.deck.bytes**. The command creates a separate folder in the Unity test project with a material, deck file and Pair scene. It does not change shared build settings. Verify that the asset and material are assigned. Leave that scene open.
4. Choose **Minnow → Trials → Build Northbound LAN Windows**. The build includes just that scene. Allow multiple instances in the test project. Use matching Windows x64 players. No Steam, Relay, remote services or separate machines are required.

For unattended builds, after staging the deck, close the disposable project and run its Unity 6 editor with `-batchmode -quit -projectPath "<absolute project>" -buildTarget Win64 -executeMethod Minnow.Pots.NorthboundPairMenu.Batch -nbDeck "<absolute path to Northbound.deck.bytes>" -logFile "<build log>"`. This creates a new trial scene and builds just that scene.

## First priority — two full deployments

From the repository root, update the player path for the Windows test rig. Install FFmpeg on PATH and Python 3 with the Windows launcher for automatic encoding. Keep both windows visible. Allow several GB for raw frames.

```powershell
powershell -NoProfile -File Tools/CrabPots/Launch-Pair.ps1 -Player "C:\Unity\FishingTrial\Build\NorthboundPair\NorthboundPair.exe" -Cycle -Encode
```

The script starts one host and one guest over Unity Transport on 127.0.0.1 UDP 7820. It uses `-nbAuto -nbCycle` on both. For fast checks omit `-Encode`. To retain only PNGs and CSVs use `-Capture` instead. With encoding enabled, the printed log folder contains video-1 and video-2. Each has NB20-host.mp4, NB20-client.mp4 and NB20-pair.mp4, with the host on the left. Captures are silent. The pair retains elapsed time including stalls and aligns the first frames. Use CSV ticks to compare a specific event.

1. Host at the winch, guest on deck. Confirm the station views differ. Watch the table tilt only after clearance, the roller release, buoy separation, touchdown and the same cage lifting from its resting position. Check that the guide sees the marker and feeds the line through the block. Record the full cycle to both supports and green latch.
2. Host on deck, guest at the winch. The guest disconnects during the loaded haul and rejoins with a new connection. Verify the pause and continuation at the same position, with no duplicate pot, reset, skipped haul or stale owner input.

Both players must exit 0 and report **PASS NB20**, tick 3114, runs 2, mode SetScript, joins 2, drops 1, resumed 1. Each side checks the result and the server compares the guest's received pose with its own. Missing output, a failed video encode or timeout requires investigation. Return the logs even if the build fails.

| Event | Reference tick at 50 Hz |
|---|---:|
| Cage leaves rollers | 206 |
| Seabed contact at 21 m | 704 |
| Ready for pickup | 765 |
| Hook cast | 851 |
| Powered haul | 1365 |
| Landing solver takes over | 2264 |
| Brake pressed / released | 2576 / 2843 |
| Latch accepted | 3020 |
| Capture ends | 3114 |

These are portable test expectations. Look for zero rail force and about 9.03 kN table peak. Report measured Unity values, visibility of the gate and line, contact errors, pauses, stutters and any exceptions.

## Haul-only regressions

From the repository root, substitute the absolute path of the test project if needed.

```powershell
powershell -NoProfile -File Tools/CrabPots/Launch-Pair.ps1 -Player "C:\Unity\FishingTrial\Build\NorthboundPair\NorthboundPair.exe" -Capture
```

The launcher starts one host and one joining player on 127.0.0.1 UDP 7820 with independent logs. It uses `-nbHost -nbAuto` and `-nbJoin 127.0.0.1 -nbAuto`. Neither window requires keyboard focus. Leave both visible during capture. For a faster test without PNGs omit `-Capture`. Each process writes a final **PASS NB20** or **FAIL NB20** line with tick, counts and terminal state, and exits 0 or 1. The launcher requires success on both. Its log directory is printed at startup. A timeout or missing result is a failure.

| Run | Host / guest | Expected |
|---|---|---|
| 1 | Brake / guide | Zero rail strike, both supports, one secured pot |
| 2 | Brake / guide | No guide pull, rail strike, eventual latch |
| 3 | Brake / guide | Late brake, strike, latch refused |
| 4 | Guide / brake | Client disconnects under tension around tick 540, returns with a new connection, takes the brake and finishes the same load |

The two clients send only their assigned controls in scripted mode. Each run compares the guest's received final pose to the server's full pose before proceeding. Require tick 1000, four matched results, two connections, one disconnect and one resumption per process. Collect exceptions and both logs on failure. The controlled pause while the station is vacant is deliberate in this practice scene. It does not model an unattended live winch on a sailing trip.

## Requested footage

Each client with `-nbCapture` records its Unity Game view and a timestamped frames.csv to a separate directory printed as **NB20 capture**. Allow disk space for several thousand PNGs. Record both windows at the same resolution. After both processes exit, use the corresponding folders from one run. Run the command in a fresh output directory per pair. FFmpeg must be on PATH.

```powershell
py -3 Tools/CrabPots/EncodePair.py "<host capture folder>" "<client capture folder>"
```

Return **NB20-host.mp4**, **NB20-client.mp4**, **NB20-pair.mp4**, the two CSVs, the logs and the tested SHA. Use separate links or artifact storage for videos. The encoder uses actual rendered frames from both players and preserves elapsed gaps. It creates silent video, aligns each view by its first recorded frame and holds the last frame. Compare CSV rows by tick when inspecting differences. Please add results and links in Docs/Integration-Reply-2.0-crab-pots.md on this feature branch. Do not substitute the prior offline movie.

## Two people

Run the same build on each PC without `-nbAuto`. Host on the local network, enter the host's address on the second machine and join. To record this run, launch each player with `-nbCapture`. One player per machine avoids focus conflicts. With both players connected, use Tab before starting to swap jobs. The host presses **R** for a manual set and retrieve. **4** runs the full scripted check, **H** starts the manual haul-only drill and **1–3** select its scripted cases. Press **C** for camera options. Record both human views with the same player build and no automation flags.

1. Deckhand holds F to confirm a clear line. Winch holds Space until the pot rolls. Releasing either before the stops retract lowers the table. Let go once released.
2. Wait for settlement. Deckhand holds F to cast and retrieve, releases F at the rail, then taps E to feed the block. The gate closes after the feed.
3. Winch holds Space to haul. Release once the landing phase begins. Follow the station countdown to press again for braking, then release to lower.
4. Deckhand holds F during the guide interval, releases and taps E when both supports are seated. The live cycle allows 120 seconds including time waiting for input. R restarts with a fresh generation.

For the haul-only mode, use the same final two controls.

- Brake station holds Space to arrest payout and releases it once to lower.
- Guide station holds F to check the swing, releases F, then taps E when seated. Earlier latches are refused.
- The host assigns two fixed stations. No free walking, voice, company saves, catch transactions or broader Sea Trial protocol changes are included. A disconnected guest can relaunch and rejoin. Use the same station input when returning under load.
- Repeat with operator roles reversed. Check the visibility of the lever, guide and latch, delay in the controls, hull clearance and whether the crew can judge the moment without the clock. Record real network impairment separately from the ordered-input tests.

## Braking fix and portable evidence

The old replay applied at 9.23 s, between 50 Hz input ticks. The local pair used 9.24 s. The old Unity driver released the late case at 14.58 s even though its report listed 15.53 s. Reading one force per render frame also missed short spikes. All reference runs now use one 50 Hz schedule, with 20 physics steps per command. The solver accumulates peak forces every millisecond. Live inputs use timestamped keyboard edges, never a correction toward a successful result.

| Drill | Brake on | Release | Guide | Latch | Rail / table peaks, N |
|---|---:|---:|---|---:|---|
| Coordinated | 462 | 729 | 601–652 | 905 | 0 / 9,150 |
| No guide | 462 | 729 | none | 905 | 22,966 / 19,809 |
| Late | 510 | 729 | 601–652 | 905 | 33,129 / 10,327 |

Ticks are zero-based, measured from the first visible frame. Divide by 50 for seconds. Late is now exactly 48 ticks (0.96 s) later, with the same release. The old **Northbound 2.0 continuous haul** menu remains an offline proxy for quick checks. Read the new peak fields instead of estimating from rendered frames. Do not reuse the old frame-based PlayDriver as the timing reference.

Run both commands with .NET 8 from Tools/CrabPots.

```powershell
dotnet run -c Release
dotnet run -c Release -- --loopback
```

The portable checks cover the solver, handoff, leases, invalid inputs, both roles, 24 haul-only comparisons and 40 cycle comparisons with five different disconnect points. The two-process loopback test uses TCP as an ordered test link. Neither test runs Unity Transport. Unity compilation, live NGO play, human feedback and actual footage must be verified on the Unity machine.

## Scope

The dedicated NGO practice session has its own protocol 203. The host simulates once per pair of ordered commands and returns complete poses. It pauses on a missing command, clears queued controls on a disconnect and refuses old generations, wrong roles and duplicates. The second station remains required throughout. This protects the trial result at the cost of visible stalls under poor connectivity.

The trial uses the R6 deck, hull, gear, two station figures, markings and surface colors with simplified shading. It replaces the stationary review load and overlapping gear with the active rig. Check the R6 credits in Tools/Northbound/R6 on the art branch. The trial wave follows the transverse solver and the vessel rolls and heaves. This fixed-station drill uses a 2D transverse cage model, a 21 m practice bottom, 26.47 m of line, a short settling interval, a preset hook aim, a moving launcher and one brake stroke. The buoy and line payout are modeled for this exercise. Free soak, catch generation and economic rewards are excluded. The old haul-only modes start during a scripted pickup. It does not yet use production HDRP water, a freely piloted vessel, articulated player bodies or the full 3D rope and crew collision model.
