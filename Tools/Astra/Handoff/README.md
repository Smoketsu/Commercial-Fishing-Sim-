# Astra props: handoff, 22 December 2026, 4:55 PM Eastern

SCRATCHPAD in these scripts stands for the session's scratch folder on Nate's PC. Files marked Linux live in `/home/astra/crabpot-run` in the WSL system `Astra`.

## Where things stand

| Model | State |
| --- | --- |
| Porbeagle | First version pushed. One correction (`requests/Porbeagle.txt`) was running at the time of this note. |
| PackingHerring | First request was still running, on its third look at its own pictures. Not reviewed. |
| LooseHerring | Not made. Needs the finished PackingHerring, no Astra. |
| LandedHalibut, CodEnd, WorkGlove, BrailScoop, FilletKnife, CodLoin | Request texts ready in `requests/`. Start none until the coordinator says so. |

A finished build lands on Linux in `~/Astra-Models/Assets/Minnow/Art/Astra/<Name>` and `~/Astra-Models/Tools/Astra/Models/<Name>.*`. Until then its rounds are only in a temporary folder. `unfinished/` holds the newest script of each from 4:55 PM, not checked.

## To continue

1. If a build did not finish, run it again on Linux: `bash -l go.sh PackingHerring 8000 1024`, or `bash -l go.sh Porbeagle 3000 2048 --change`.
2. Look at close-ups on Windows: `bash look.sh PackingHerring 1024`, `bash look.sh Porbeagle 2048`. For the shark, also run `shark.py` on Linux: no open rays at 25 degrees, and the control with the tail pulled back must show some.
3. For a clear fault, write the correction to `<Name>.txt` on Linux and run `go.sh` with `--change`.
4. Save and push: `bash save.sh PackingHerring 1024 "message"`, `bash save.sh Porbeagle 2048 "message"`.
5. LooseHerring: `python loose_fish.py <PackingHerring folder> <LooseHerring folder> .26`, as in `loose.sh`.

Porbeagle, first version: base at 0, body middle line 0.432 m up, highest point 1.052 m, so 0.620 m above the line and 0.432 m below it. Check again after the correction.

## Next Unity turn

`unity/when11.sh` waits until the PC is free, then runs `part11.sh`. Still to see: the hand on the hauler lever (`TurnPictures.cs.txt` is already changed for it) and the nine new models in the game.
