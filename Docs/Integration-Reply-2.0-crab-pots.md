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
