# Blue Heron B3.1 | Six active seats

For the Unity integration agent. Follow [B3 installation](BlueHeron-1.4.md) with this branch. Keep the test separate from company progression. The [B3 findings](Integration-Reply-1.4-blue-heron.md) are the baseline.

## Reproduce in Unity

1. Use the full branch version of Assets/Minnow. Regenerate B3 and run the seven HeronTests in Edit Mode. Rebuild **Minnow → Blue Heron → Build Windows practice**. The snapshot now includes course and drill start tick, so regenerate with protocol 141 and use the same build for all seats. Let the Windows player run multiple instances. Close any previous UDP 7784 hosts.
2. Start recording before launch. Run the command below from the repository, pointing it at the Unity player. The launcher starts one host and five local clients in sequence. Each player logs readiness before the next launches. Keep all six running. It does not record the desktop or close the players.
3. Return the six role logs from the printed directory, a video with all six windows visible and separate deck and hold captures. V toggles exterior and H toggles help. Record hardware, Unity version, quality, actual FPS and any stalls. Compare default Editor and player helm lighting from the same position. The agent running Unity should report failures even when the portable replay completes.

```powershell
.\Tools\Heron\Launch-Six.ps1 -Player 'C:\FishingTrial\Build\BlueHeron\BlueHeron.exe'
```

Manual alternative for the standalone Unity build — start one process with `-b31Host`, then five with `-b31Join`. Give every process a different `-logFile`. Without these flags play is manual. Every automated client runs HeronDrill against its received state, sending normal MoveRpc and UseRpc calls. The test bypasses physical keyboard events. It has no authority to set cargo, steer via transforms or bypass interaction checks.

| Seat | Task | Reference accepted actions |
| --- | --- | ---: |
| Skipper | Take helm, follow the plotted course below 3 kn, begin turn home | 1 plus continuous controls |
| Mate | Plot 012°, observe deck from aft of bridge, return and plot 192° | 2 |
| Engineer | Descend, receive four crates, alternate P3 and S3, close gates | 17 |
| Winch | Shoot and haul once | 2 |
| Processor | Sort four batches, then cut four | 8 |
| Packer | Carry four iced crates across the lane into the chute | 8 |

The drill starts three simulation seconds after all six spawn. Look for B31 PASS in Skipper.log. It requires six live seats, work from every seat, the return mark, exactly 100 kg, two boxes in each target rack, both doors shut with animation complete and an empty chute. A missing seat or a route exceeding 80 simulation seconds yields INCOMPLETE. A failed join before the sixth spawn requires checking the corresponding process log. The exercise ends on the return turn. No port arrival or sale is simulated.

## Manual regression runs

- Join mid-trip. Check that assigned starting points leave the central lane and both ladder landings clear. Block a joiner's normal starting point and verify use of a spare position.
- Reproduce Missed latch. Verify normal walking stops at the crates. Carry one, brace with Q and walk into grounded crates to push them aside toward the sides. Verify P3 can be reached, all six can be recovered and the 1,200 kg total stays unchanged. Try bracing with a second player across the aisle.
- Terminate a client carrying a crate on each level. After the first input the host expires a silent peer after 175 physics ticks (3.5 simulation seconds), with an initial loading allowance of 500 extra ticks. Check movement, inventory, late packets and rejoin. A player sending stationary input stays solid. Check for false disconnects under slow frames and loss.
- Recheck occupation of a ladder landing, same-crate contention, auxiliary power during hauling, the seventh seat refusal and the original Sea Trial. Record wall-clock timing. Test packet loss separately on LAN.
- Check the task lights, matte forward trim, workstation readability and all oilskin poses. The replay uses approximate procedural limbs. Look for hand clipping in both rack doors and close to the chute. The film use a separate spectator renderer.

## Portable evidence

```bash
dotnet run --project Tools/Heron -- --test
dotnet run --project Tools/Checks
dotnet run --project Tools/Heron -- --crew /tmp/crew.jsonl
```

B3.1 portable run — eight checks passed, plus 217 existing PASS lines. The live C# host and five child processes used local TCP lockstep, with a full HeronWire snapshot for each client at each tick. The 1,951-tick reference completed with 38 accepted interactions, 100 kg stowed and all five clients confirming tick and mass before each step. The separate SixDelayed test uses 25 Hz snapshots six or seven ticks old, skips one in thirteen movement inputs and interrupts winch power. Shove tests returning one crate directly to P3 through the obstruction. These checks provide no Unity transport, graphics or performance measurements.

Optional film rendering on Linux — place the reference crew.jsonl in an empty working directory, then run `bash /path/to/repo/Tools/Heron/Replay/render.sh` there. Requires Python with NumPy, Pillow, SciPy, ModernGL and an EGL backend, FFmpeg and DejaVu Sans Bold or Inter and Barlow Condensed. The edit and game audio mix are timed to this 39-second drill. Cameras, animation and shading are illustrative. Timing, positions, net phase, doors, inventory, heading and speed come from the simulation. This remains the timed B3 practice net. Unity HDRP, the Windows launcher and actual NGO behavior await testing.
