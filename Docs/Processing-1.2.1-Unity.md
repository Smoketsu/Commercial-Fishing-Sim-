# Processing 1.2.1 · Unity retest and six-player recording request

**Unattended Windows integration** — Use [the six-player launcher and recording instructions](Processing-1.2.2-Unity.md) for the scripted run. The instructions below cover the separate human playtest.

Please return **two continuous in-game recordings of the same six-person crew** using the Heron processing practice scene. The first covers manual preparation and the second covers powered processing. Include synchronized first-person host and guest footage. Keep the original speed, HUD and game audio. Target 1080p60 and report actual frame rate. Also capture a short jam and recovery sequence from each side of the line.

## Setup

- Take the 1.2.1 change on feature/1.2-processing in a clean worktree. The original 1.2 is on main. Preserve unrelated branch work and saves. Keep changes isolated. Rebuild both trial scenes and players with the [generator and build instructions](Processing-1.2.md#open-the-trials). Old clients are incompatible. Verify 1211 for Minnow and 1212 for Heron. Company protocol and payouts are unchanged.
- Run the existing checks, ProcessingTests and ProcessingSmoke.BothPracticeDecks. Record the SHA, build, setup and first failures. The [previous Unity reply](Integration-Reply-1.2-processing.md) predates these changes. Results in [the current log](Processing-1.2-checks.txt) use portable C# with scripted positions. The six-seat regression feeds commands to one host and reads serialized pictures. It exercises no Unity cameras, live transport or human input.
- Start one Windows host and five independent guests on the same trial. Prefer separate PCs and people. Clearly label any scripted input or same-PC runs. The normal client requires window focus. Show accepted actions from all six seats. Do not count idle windows, teleports, offline renders or the portable runner as gameplay. State that the Heron practice flat uses simulated catch and power. If the full vessel already supports this workflow, return a separate clip there too.
- Press F9 on the host and recording guest. This shows the epoch, host tick and last accepted processing action by seat. It also enables the host action trace in Player.log. F9 itself does not start a recording. Start OBS game capture before reset, then use **left Shift + F8** on host for six four-cod scoops. Show all six seats before the first draw and after the final latch. Use the epoch and tick to align cameras.

## Matched takes

Keep draws at four for both clean takes. Rotate the roles after every two scoops. Leave the fixed assistance controls available. Finish with 24 cod, six stowed boxes and no lost fish. Expect $1,200 secured at 100% prepared grade. Explain any grade drop with the clock. Practice always shows zero banked.

| Seat | Hand processing | Powered processing |
|---|---|---|
| 1 | Brake and call oldest well | Set lift pace and monitor queue |
| 2 | Draw and pass loaded tray | Draw and feed sorter |
| 3 | Lay down and sort or sweep | Choose cod route and cover feed |
| 4 | Guide blade and collect cod | Inspect wear and service cutter |
| 5 | Deposit, ice and seal | Refill ice and seal at output |
| 6 | Lift, pass and stow | Lift and stow, call for space |

1. **Hand table.** Film fish one, ten and 24. Show the short stroke, directional pull and tap assist. A whole cod can go directly to ice. During one deliberate stroke have another player open the chest. The cut must finish. Repeat with a contested fish and verify only one preparation premium. In a separate mixed run, test wrong-bin recovery and the group sweep.
2. **Powered.** Keep the cod routed to the blade. Service before the jam. Include a healthy switch from Fast to Steady at the brake, with another player explaining the consequence. Leave F9 on from reset through last stow. Repeat the routes in reverse order and allow a free-choice hybrid run. Record first and last latch, retries, time to ice, per-seat forced waiting, frame times and what the crew chooses next.

## Failure and readability checks

- **Batch control.** At a well use 1–4 to set the maximum per draw, then R. Split one four-fish scoop between two workers. Compare preparation with immediate icing near a grade boundary. Verify no duplication and the same value for equivalent product.
- **Service.** Debris accrues from actual blade travel and cod count. Fast full loads add 40 percentage points, half loads 20 and a steady full load about 13.3. Idle and blocked output add none. Interrupting a moving cutter adds 3.33 points per fish once per trip. At 70% look for debris and warning. Let it reach 100%, verify a running clear is refused, E stop, R clean, E restart. Check the retained load finishes once. Do not hard-code the old two-second jam time.
- **Power.** At the brake R changes pace and E brakes. Fast requests six units before the pump. Steady requests four at half lift and knife speed. Run the pump mid-cut in Fast with brake off. Check held progress, uniced aging and manual sorter diversion. Restore capacity, then restart locally. Repeat in Steady with the pump already running. The combined demand should fit six units. Compare the load before and after each change.
- **Visibility.** Check the Minnow chest-to-pad approach, braced and standing, from both screens. The prompt should direct a player to the gold pad until within stow range. With a sealed box verify the pad stays visible. Repeat on Heron. Capture disconnect recovery and 20 handoffs with 100 ms round trip and 2% loss each way. Report any crossing where one worker blocks another.
- **Replay.** Ask which station people would choose again, who helped them, what they changed on the next batch and when automation left someone watching. Time forced waits separately from voluntary watchkeeping. Repeat pause and recovery with a pair.

## Capture and return

Use OBS for game sound. An optional silent Windows fallback records only a named window via Python 3 and FFmpeg with gdigrab and libx264. Use a unique exact window title, check a short take for black frames first and return focus to the game. The commands below show examples. Substitute the window title, host log and actual epoch numbers.

```powershell
python Tools/Processing/take.py record "Exact trial window title" Manual-Host.mp4 --seconds 240
python Tools/Processing/take.py check Host.log 2 manual
python Tools/Processing/take.py check Host.log 3 powered
```

Use a fresh log per host process. The checker verifies accepted actions, seat coverage and the final manifest for each clean take. It cannot prove human participation or video quality. Keep failed runs and raw logs. Return links to Manual and Powered MP4s and a recovery clip, a paired host/guest event, performance notes and test status in Docs/Integration-Reply-1.2.1-processing.md. Mark any missing recordings or unavailable tests explicitly.
