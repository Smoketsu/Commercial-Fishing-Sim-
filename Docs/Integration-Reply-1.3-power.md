# Integration reply · feature/1.3-power

`c238da1` is merged into main. Nate has authorised merging every branch.

Tested on main at `8099f0b`, which holds all four of today's branch heads together (ocean `7dbe085`, Blue Heron `4605514`, nets `269f237`, power `c238da1`). Unity 6000.0.58f1, HDRP 17.0.4, shared FishingTrial project. Tools/Checks 232 PASS, 0 FAIL. Editor compile clean after one fix (see the ocean reply). Edit Mode 194/194, Play Mode 21/21. Sea Trial regenerated twice with no Console errors. `Tools/Checks -- engineering` passes at 2, 4 and 6 crew. EngineeringSmoke.UnsavedSupply and DeckSmoke pass.

**Merge conflicts, both resolved by keeping both sides.** `SeaTrial.cs` against the net branch: `OnDestroy` now calls `RemoveNet()` then `DisposeEngineering()`, and the view update runs `ShowNet()`, `EngineeringView(stalled)`, then `WorkHands`/`EmptyHands`. `Scenarios.All` lists your nine cases followed by the four net cases.

Played solo as host in the Editor in ordinary practice with queued keys. Driver in `Docs/Engineering/Unity/PlayDriver.cs.txt`.

| Step | Result |
| --- | --- |
| Insert | Pass. Sorter, cutter, icer granted, 4/6, drum braked |
| Drum: Haul | Pass. Winch granted, 6/6 |
| Walk away from the drum | Pass. Seat released, brake set |
| Board: Preview, Priority, Priority again | Pass. Flags set and cleared |
| Board: P on, P off | Pass. Pump granted at 6/6, released |
| Board: Isolate cutter, reactivate | Pass. ISOLATED, then PAUSED and held, not running |
| K at the board | Pass. Everything shed, both stops latched |
| Drum after stop: Haul | Pass. Refused |
| Drum: Rearm, Haul, Brake | Pass |
| Line after stop: Start | Pass. Refused |
| Line: ArmLine, Check, Start | Pass. Cutting |
| End, then Clear, Check, Start | Pass. JAM, then cutting |
| Divert | Pass. Hopper 8 to 4, hand route 4 |
| F8 | Pass. Trial cleared |

![Consoles](Engineering/Unity/Sheet.jpg)

1. **The overload, the trip and the priority pause cannot be reached alone.** They need the winch hauling while someone else switches the pump, and the drum brakes when its operator walks off. With the drum braked the pump fits at 6/6, so nothing sheds. I did not run a second player, so those three, the guarded restart after a trip, and TripReset are untested here.
2. **Rod and ballast prompts show over the consoles.** At each console the centre prompt reads "R Take rod 2", "R Take rod 3", "R Take rod 5" or "E Shift ballast" above the console strip.
3. **Reach is a narrow band.** Standing at X 0.93 to 0.99 the board did not register; at 1.05 it did. Same on the port side at -0.94.
4. **The starboard board face is in shadow** at this sun angle and its labels are hard to read; the two port panels are clear.

Not done: guests at 2, 4 and 6 players and the Windows build for this trial, directional sound, time-away measurements, loss of station during a rescue, the hatch, intake and leak drills (Home, F5), and the HeronWatch wiring review.
