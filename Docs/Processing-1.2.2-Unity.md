# Processing 1.2.2 · Unattended six-player capture

**Unity integration request** — Please run all three takes on the Windows integration PC, return the actual gameplay clips and publish the results under Docs/Integration-Reply-1.2.2-processing.md. This directly addresses the [1.2.1 recording blocker](Integration-Reply-1.2.1-processing.md). One PC, six separate development players, no focus switching, OBS, FFmpeg installation or new packages required.

## Run from the repository root

1. Pull feature/1.2-processing into a disposable worktree and import the changed Minnow sources, including the two new .cs files and their metas. Record the SHA. Keep company saves and production scenes untouched. Run Tools/Checks and Tools/Processing. Run the Edit Mode suite and ProcessingSmoke.BothPracticeDecks after generating.
2. In Unity, generate Sea Trial if needed. Use **Minnow → Processing 1.2 → Generate both practice decks** and **Build both Windows trials**. Verify Heron protocol 1212 and use its new development build. Close old Heron trials using UDP 7792. Use a logged-in graphics session. Keep the player windows rendered. No batch mode or headless graphics flags.
3. Use Python 3.9+ and a new output directory. Reserve several GB. The launcher creates separate directories for each route, waits for each ready signal, verifies the six manifests, then releases the six processes before starting the next route. It manages only processes it launched.

```powershell
py -3 Tools/Processing/six.py Build/Processing/Heron/Trial.exe Build/Processing/Six-01
```

Default capture is P1, P3 and P6 at 960×540 targeting eight samples per second. All six windows render. The other three use 640×360. For a lighter first run, or to repeat only a failed take, use a fresh path and one of the examples below. A log-only run provides no video. Change camera selection with a comma-separated list of seats. Use --width 1280 --fps 15 for a higher quality second run if the GPU has headroom.

```powershell
py -3 Tools/Processing/six.py Build/Processing/Heron/Trial.exe Build/Processing/Six-Smoke --capture none
py -3 Tools/Processing/six.py Build/Processing/Heron/Trial.exe Build/Processing/Six-Recovery --route recovery --capture 1,3 --width 800 --fps 5
```

## What to return first

Please send the short .mov files below with host and guest results even if another route fails. Use Docs/Processing/Unity/Six/ followed by the route name. Each clip uses actual rendered camera frames and their observed elapsed time. The first view should show hands and product and the second should show how a partner helped. Open the movies or inspect the corresponding JPGs to rule out black, obstructed or frozen views. Keep the originals if conversion is required.

| Take | Priority clips | Expected evidence |
|---|---|---|
| manual | P1/Stroke-P1.mov, P3/Stroke-P3.mov, P6/Ice-P6.mov | Handoff, uniform sweep, four guided strokes per tray, ice and seal. 24 prepared cod, six boxes, $1,200 secured. |
| powered | P3/Feed-P3.mov, P1/Feed-P1.mov, P6/Seal-P6.mov | Six feeds, Steady to Fast, preventive service, refill and stow. Same catch and $1,200. |
| recovery | P1/NoPower-P1.mov, P3/Divert-P3.mov, P1/Jam-P1.mov | Pump stops the cutter mid-cycle. One whole batch goes to the hand table. Restart, jam, stop, clear and restart. The last load runs in Steady. 20 prepared plus four whole cod, six boxes, $1,160. |

Keep the full numbered movies in each seat directory as well. They use silent Motion JPEG in QuickTime with the original JPEG data, split around 64 MB. There is no artificial motion or repeated frame generation. If the integration PC cannot play the container, send the .mov files for downstream conversion. If upload limits intervene, retain full takes locally and return selected clips plus frame CSVs, representative original JPEGs, the six result files, host trace and first failure. Each camera's frames.csv pairs a host tick with local milliseconds. Align different PCs or processes by tick. Report measured capture cadence separately from game frame rate.

## How to read the tests

- The host opens loopback only and gates each cue on an accepted action. Guests observe their own replicated picture and send ordinary movement and work RPCs. The four-byte cue is appended only in this opt-in trial. Stale cues cannot replay. No crew position, cargo, grade, wear or success state is injected. Normal interactive practice keeps its original wire format and keyboard path.
- P1 operates the knife or services the cutter, P2 draws and passes, P3 receives and feeds, P4 sorts or manages load, P5 ices or refills, P6 seals and stows. They walk from normal spawns. The scripted routine uses preassigned roles and ordered actions. It demonstrates the workflow and recovery. It cannot establish human enjoyment, parallel throughput or performance on separate PCs.
- The initial mixed session waits for six ready files. Epoch 2 starts the matched cod run. The F9 slate and host logging turn on automatically. Each participant must see six active seats, matching cents, six boxes and no remaining product. The host checks inventory, losses, power hold and jam state. The Python wrapper also checks the action trace, requested frames and fault evidence. For a direct recheck use `py -3 Tools/Processing/take.py check Build/Processing/Six-01/manual/P1.log 2 manual` with powered or recovery substituted as needed.
- A missing seat, stalled cue, incorrect manifest, lost fish, capture error or absent fault evidence fails the run. Keep the first failure. Report the seat, cue, host tick, build SHA and how far the crew got. Review held trays, clipped hands and legibility at the cod guide and pad. Do not convert unattended results into a human six-player acceptance claim.

## Local evidence before Unity

[Portable runs](Processing-1.2.2-checks.txt) exercise actual host movement and aim and six independent controllers. The walking tests use zero, three or seven ticks of one-way model delay, with 2% sampled drops on delayed movement and picture delivery. Reliable actions are delayed. These are synthetic link conditions. The first recovery run stopped on a second cutter jam. The final crew selects Steady for the last batch using the existing brake control. All nine route and timing combinations reconciled. The [original test plan](Processing-1.2.1-Unity.md) still applies for human trials, contact, relief and free-choice work.
