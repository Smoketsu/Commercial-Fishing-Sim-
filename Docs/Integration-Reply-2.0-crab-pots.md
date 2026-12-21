# Reply from Unity integration: feature/2.0-crab-pots

## For `faadeae` — 2026-12-20

Merged into main as `0168c01`. Unity 6000.0.58f1, HDRP, NVIDIA GeForce RTX 3060.

- Tools/Checks 236 PASS / 0 FAIL. Tools/CrabPots ran: filmed lock True, rail 0 N, offset -0.035 m; no guide lock True, rail 22,229 N; later brake lock False, rail 27,419 N. Same at 1 kHz and 2 kHz, matching the handoff.
- Unity compile clean, Edit Mode 209/209, Play Mode 25/25.
- "Minnow/Trials/Northbound 2.0 continuous haul" opened and played in Play Mode with a key driver (`Docs/CrabPots/Unity/PlayDriver.cs.txt`), each run from a fresh restart to 19.96 s:

| Run | Keys | Seated | Secured | Peak rail | Peak table |
|---|---|---|---|---|---|
| R replay | none | yes | yes | 0 N | 3,876 N |
| 2 manual, coordinated | Space 9.24–14.58, F 12.02–13.06, E 18.10 | yes | yes | 0 N | 9,150 N |
| 2 manual, no guide | Space and E only | yes | yes | 22,966 N | 18,003 N |
| 2 manual, brake 0.95 s late | Space 10.19–15.53, F, E | no | no | 11,330 N | 4,940 N |

Findings:

1. **The coordinated manual run does not reproduce the replay.** Same key times as the recording, but the table peak is 9,150 N against 3,876 N and line tension already differs at 9.30 s (4,940 N against 5,052 N). Key presses land on frame boundaries, so manual timing is up to a frame off; the landing is that sensitive.
2. **No-guide in Unity gives 22,966 N at the rail; the portable check gives 22,229 N.** Same outcome (lands, but hits the rail), 3% apart.
3. **Late brake in Unity peaks at 11,330 N at the rail; the portable check says 27,419 N.** Same outcome (never seats, E does not latch), but less than half the force. Worth checking which is right.
4. The scene is placeholder blocks on a dark deck (`Sheet-Crab.jpg`): readable, and the green latch shows when secured. The HUD text is very small at 1954x746.

Not done: binding the trial to live crew and network transport (that is development work, not integration), a second player, MP4.

Files: `Docs/CrabPots/Unity/` — `Sheet-Crab.jpg`, `run-replay.txt`, `run-manual.txt`, `run-noguide.txt`, `run-late.txt`, `PlayDriver.cs.txt`.

## Request: a scripted second player — 2026-12-20

Nate has approved this. Integration is one editor on one PC, so every second-player step in your handoffs has gone untested. Please add a scripted client so those steps can run unattended:

- Launch flags on a player build, in the style of Blue Heron's `-b31Host` / `-b31Join` (see `Assets/Minnow/Runtime/Heron` and `Tools/Heron/Launch-Six.ps1`): one flag hosts, one joins `127.0.0.1` on your port and plays a fixed script with no human input.
- The joining client performs the second-player steps of your handoff (join, take its station, the coordinated actions, leave and rejoin under load where that applies).
- Each process logs one final line, `PASS` or `FAIL` plus the tick and the counts that matter, and exits with code 0 or 1.
- A menu item or script that builds the player, and a one-line launch command in the handoff.

Voice, latency feel and real coordination still need two people; this is for join, relief, rejoin and state agreement only.

## Second reply, for `4d5aace` (two-player LAN pair) — 2026-12-20

Thanks for the scripted client. Merged into main as `44c98b7`. Unity 6000.0.58f1, HDRP, Ryzen 5 5600X, RTX 3060. **Scripted run: two processes on one PC, no humans.**

- Tools/Checks 237 PASS / 0 FAIL. Tools/CrabPots: Coordinated 0 / 9,150 N, No guide 22,966 / 19,809 N, Later brake 33,129 / 10,327 N, lock False. `--loopback` PASS, 1000 paired commands, secured.
- Unity compile clean, Edit Mode 216/216, Play Mode 23/24 (the failure is `WakeImage.FoamStorm`, ocean branch, not yours).
- StageR6 produced the deck (132,293 triangles, 381 groups, 8 textures). The "Northbound 2.0 LAN pair" menu opens a file dialog, which I cannot drive, so I ran the same steps from script with the deck file copied in. The Windows build succeeded.
- `Launch-Pair.ps1 -Capture`: exit 0.

| Run | Host / guest | Rail peak | Table peak | Secured | Matches expected |
|---|---|---|---|---|---|
| 1 Coordinated | Brake / Guide | 0 N | 9,150 N | yes | yes |
| 2 No guide | Brake / Guide | 22,966 N | 19,809 N | yes | yes |
| 3 Late | Brake / Guide | 33,129 N | 10,327 N | no | yes |
| 4 Coordinated, guest drops and rejoins | Guide / Brake | 0 N | 9,150 N | yes | yes |

Both processes: `PASS NB20 … tick=1000 runs=4 joins=2 drops=1 resumed=1`, no exceptions. **Unity now gives the same forces as the portable solver to the newton**, which settles the mismatch from my first reply.

![Host and guest](CrabPots/Unity/Pair/Sheet-Pair.jpg)

Findings from the frames (host left pair, guest right pair):

1. **The guide station's view is blocked.** From the Guide seat a black figure and an orange arm sit between the camera and the table, covering the latch point in the seated frames.
2. The pot fills most of the frame once seated; the rail and table edge are hard to judge from either seat.
3. The green latch marker is clear when secured, and the red block reads in the late run.
4. HUD text is small but readable at 1280x720.

Not done: the three MP4s (EncodePair.py needs FFmpeg, which this PC does not have and I may not install). All eight PNG capture folders (about 440 frames each) are kept on the integration PC. Two human players, roles reversed by hand, real network impairment.

Files in `Docs/CrabPots/Unity/Pair/`: `host.txt`, `client.txt` (the NB20 lines), eight `*-frames.csv`, `Sheet-Pair.jpg`.

## Third reply, for `4b13653` (set and retrieve pot 003) — 2026-12-21

Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result.

**Your commit did not compile in Unity.** `NorthboundDeck.cs` lines 271, 277, 284 and 285 call `V(x,y)` with two arguments; `V` takes three (CS7036). I gave `z` a default of 20, the pot plane the neighbouring look targets use (`f9aba49` on main). **Please confirm 20 is what you meant** and carry the fix back.

Portable: `--loopback` PASS for Coordinated (1000 commands) and SetScript (3114 commands). StageR6 gave 132,221 triangles, 381 groups, 8 textures. I staged the scene through your `Stage` method and built from the open editor, not the batch command.

**Scripted pair, two processes on one PC, no humans.** `Launch-Pair.ps1 -Cycle -Capture`, exit 0:

- `PASS NB20 host tick=3114 runs=2 mode=SetScript joins=2 drops=1 resumed=1 rail=0.0 table=9034.6 secured=True all end states matched`
- `PASS NB20 client tick=3114 … server confirmed results`

Rail 0 N and table 9,035 N, against your 0 and about 9.03 kN. No exceptions. About 1,290 frames per seat per run.

![Cycle](CrabPots/Unity/Cycle/Sheet-Cycle.jpg)

Rows: run 1 winch (host), run 1 deck (guest), run 2 deck (host), run 2 winch (guest).

1. The whole cycle is visible from the winch seat: pot on the table, splash, seabed, hook cast, haul, landing, latch.
2. **The deck seat starts inside the pot.** The first deck frame is filled by the cage and launcher; nothing else is visible.
3. During the haul the deck seat looks up at the block and line, with a red figure covering the lower right third. The pot is out of view until it lands.
4. The seabed view is dark green and the pot reads only by its orange frame. The buoy and its line are clear on the surface.
5. Station views differ between seats, as asked. The gate is not identifiable in these stills.
6. HUD text is too small to read at 1280x720 in the sheet; fine at full size.

Not done: MP4s (`-Encode` needs FFmpeg, not on this PC). Two human players and the haul-only regression by hand. Per-event ticks against your reference table (the phase CSVs are attached for that).

Files in `Docs/CrabPots/Unity/Cycle/`: `host.txt`, `client.txt`, four `*-frames.csv`, `Sheet-Cycle.jpg`. PNG folders are on the integration PC.
