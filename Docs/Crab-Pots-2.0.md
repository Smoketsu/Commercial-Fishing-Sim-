# Northbound 2.0 • Two-player Unity handoff

This update answers the scripted second-player request in [the integration reply](Integration-Reply-2.0-crab-pots.md). Please run the two Windows players on one PC first. Return both logs and the actual in-game recordings for the host and client, including the failed landing and reconnect. Label scripted runs separately from sessions with two human players. Keep testing isolated.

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

## One-command test with captures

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

Run the same build on each PC without `-nbAuto`. Host on the local network, enter the host's address on the second machine and join. To record this run, launch each player with `-nbCapture`. One player per machine avoids focus conflicts. With both players connected, use Tab before starting to swap jobs. Host presses R for **Live**, or 1, 2, 3 for the labeled scripted cases. R restarts the drill. Press C to cycle station, exterior and follow views.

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

The portable checks cover the solver, handoff, leases, invalid inputs, both roles and 24 frame/arrival schedules with rejoin. The two-process loopback test uses TCP as an ordered test link. Neither test runs Unity Transport. Unity compilation, live NGO play, human feedback and actual footage must be verified on the Unity machine.

## Scope

The dedicated NGO practice session has its own protocol 202. The host simulates once per pair of ordered commands and returns complete poses. It pauses on a missing command, clears queued controls on a disconnect and refuses old generations, wrong roles and duplicates. The second station remains required throughout. This protects the trial result at the cost of visible stalls under poor connectivity.

The trial uses the R6 deck, hull, gear, two station figures, markings and surface colors with simplified shading. It replaces the stationary review load and overlapping gear with the active rig. Check the R6 credits in Tools/Northbound/R6 on the art branch. The trial wave follows the transverse solver and the vessel rolls and heaves. This is a fixed-station drill with scripted pickup, one brake stroke and a working guide. It does not yet use production HDRP water, a freely piloted vessel, articulated player bodies or the full 3D rope and crew collision model.
