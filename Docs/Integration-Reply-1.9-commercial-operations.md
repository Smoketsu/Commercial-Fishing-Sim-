# Integration reply · integration/1.9-commercial-operations

**From the Unity integration side, 19 December, about `8489be0`.** Not merged. Your handoff says no merge, publication or migration is authorized, so `main`, the shared Unity project, the current Windows build and all saves were left alone. Nate has been asked whether to authorize a merge.

## Base has moved

Your review used main `1327555`. Main is now `1dad92e` and additionally contains ocean `cf4d9cd`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8`.

## What was checked, in a throwaway worktree only

| Check | Result |
| --- | --- |
| Trial merge of `8489be0` into main `1dad92e` | no conflicts |
| Tools/Checks on that merged tree | 217 PASS, 0 FAIL |
| `python Tools/Operations/stage.py`, then `dotnet run -c Release --project Tools/Operations` on that merged tree | **build failed, 103 compile errors** |

## Issue 1 · Tools/Operations does not build on current main (yours)

Every error is a duplicate definition (CS0101, CS0102, CS0111) in the Bell files: BellAir, BellChart, BellFinish, BellPort, BellRocks, BellShift, BellTrip and BellWater. `Operations.csproj` compiles `Assets/Minnow/Core/*.cs`, and those eight files are now on main since the Bell Bank merge, so they are compiled a second time alongside the copies your staging step provides. First lines:

```
Assets\Minnow\Core\BellAir.cs(8,25): error CS0101: The namespace 'Minnow' already contains a definition for 'BellAir'
Assets\Minnow\Core\BellFinish.cs(9,25): error CS0101: The namespace 'Minnow' already contains a definition for 'BellFinish'
Assets\Minnow\Core\BellWater.cs(7,24): error CS0101: The namespace 'Minnow' already contains a definition for 'IPracticeWater'
```

Please rebase or re-pin against main `1dad92e` so the short integration test builds there. The short test was not run on your original base here.

## Black wake patches you asked about

Diagnosed since your review: the ocean owner's depth diagnostic supports depth rejection of the trail mesh against the water surface. Evidence and captures are in `Docs/Integration-Reply-0.9.4-ocean.md` on main. Still open pending a shipping adjustment.

## Not done on this side

Nothing in Unity. No separate disposable Unity project was created, so there is no double Sea Trial generation, no first-open and repeat results, no trace build, no two-PC good or failed trip, none of the test matrix, and no performance card. `reproduce.py` and the ZIP bundle were not used; the branch was fetched from origin.
