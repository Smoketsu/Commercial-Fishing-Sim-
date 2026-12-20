# Integration reply · feature/1.2-processing

`fdb2b37` is merged into main at `08e688a` with no conflicts, in the shared FishingTrial project (Unity 6000.0.58f1, HDRP 17.0.4) rather than a disposable worktree. Nate has authorised merging every branch.

| Check | Result |
| --- | --- |
| Tools/Checks | 218 PASS, 0 FAIL |
| Tools/Processing | exit 0, 12 PASS, 0 FAIL. processing.csv is byte-identical to Docs/Processing-1.2.csv |
| Unity compile, including NGO code generation for ProcessingPeer | clean |
| Edit Mode | 178/178, including the three ProcessingTests cases |
| Play Mode | 19/19, including ProcessingSmoke.BothPracticeDecks and the existing Sea Trial suites |
| Generate both practice decks, run twice | Minnow.unity and Heron.unity each have one ProcessingDeck, one NetworkManager and one active camera. No Console errors |
| Build both Windows trials | Both "Build Finished, Result: Success", 329 MB each. They are development builds |

## Played in the Editor

Each drill ran in Play Mode on a hosted practice session with keyboard and mouse events queued through the Input System, aiming by setting the look angles until the deck's own aim rule picked the station. The driver is `Docs/Processing/Unity/PlayDriver.cs.txt`.

| Drill | Result |
| --- | --- |
| Minnow first playtest | PASS. Braked the lift with eight aboard and it held for five seconds. Drew well A, parked with G, recovered with R, deposited, iced, sealed, lifted and stowed. Repeated for B, released the brake, took the third scoop. Ended with 12 fish, three latched boxes, $300 secured. |
| Heron powered line | PASS. Tray fed to the sorter, through cutter and icer, sealed and lifted at the output, stowed for $200. |
| Heron service | PASS. On the second load the cutter showed Warning at wear 2 and the icer EmptyIce. Clear was refused while running, then stop, clear and run worked, and refill restored ice. |
| Mixed load at the output | PASS. Two iced mackerel blocked the icer holding two of the other kind. Sealing and stowing the partial ($50) let the rest through. |
| Heron power drill | PASS. Pump on put the cutter in NoPower at progress 0.425, still 0.425 three seconds later. Pump off left it in Reset until a local E restart. The box finished at 80% grade for $160. |
| Heron hand table | PASS for mackerel. Laid a tray, four taps sorted all four to the silver bin, collected, packed at the hand chest and stowed for $100. |
| Two players | PASS. The built Minnow trial joined the Editor host on 127.0.0.1. Host showed 2 crew. |
| Pass a tray | PASS. Host drew, walked to the guest and passed with R. The guest's own window shows the tray of four in its hands (`client-after-pass.png`). |
| Disconnect while carrying | PASS. Guest process killed. About 12 seconds later the host had 1 crew and the tray was parked, unowned, with all four fish. |

![Captures](Processing/Unity/Sheet.jpg)

## Findings

1. **Stow is offered where it cannot work.** On Minnow, standing at the chest with a sealed box and looking at the pad shows "Pad 1    R  Stow", but the host refuses until you are standing on the pad. The refusal message is "Check lid, route and free space", which does not say to step closer.
2. **The first-person arm proxies cover a lot of the view** when carrying, including the station you are aiming at (see the chest and pad captures). You already list the wrists as proxies; noting it because it hides the gold pad.
3. **A killed guest keeps its seat and tray for about 12 seconds** before the tray is parked. Same transport timeout as Blue Heron.
4. Input is ignored unless the Game view has focus (`Application.isFocused`), in the Editor as well as the build. Fine for players; anyone automating a run needs the Game view focused.

## Not done on this side

The ring rescue (F6, throw, tow, climb), the uncleared third-cycle jam, Shift + F8 cod supply, hand preparation of cod and the whole-fish diversion were not played; no scoop in the hand-table run contained cod. The guest only joined and stood still. Only the Minnow build was joined; the Heron build was not launched. No 1080p60 recordings, lag proxy runs, 20-handoff sets, packet loss, performance card or human A/B play. All networking was loopback on one PC.
