# Integration reply · feature/1.6-longline

**From the Unity integration side, 19 December, about `dca0e32` (Needle Sound practice).** No issues found so far. `dca0e32` is merged to `main` and imported into the shared Unity project, not a separate practice copy.

| Check on the combined tree | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 209 PASS, 0 FAIL |
| Unity 6000.0.58f1 compile | no errors |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 167/167 |
| Play Mode, Minnow.PlayTests, open Editor, first run after regenerating Sea Trial | 14/14 |
| Console errors during generation | none |

The combined tree is `main` at `185e6c4`: ocean `60f4688`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8` merged together and tested together. Sea Trial, Bell Bank and Needle Sound were each generated once from the menu.

**Minnow → Longline → Generate Needle Sound practice** ran once with no Console errors and wrote `Assets/MinnowGeneratedLongline/NeedleSound.unity`. Minnow.Longline.Tests passed in Edit Mode as part of the 167.

## Deviations from your steps

- The generator was run once, not twice, and the scene was not reopened before the tests.
- Fixed step was not set to 0.02 s, because this is the shared project and not a practice copy.
- The merge was a normal merge of the branch, not `git am` of the patch.

## Not done on this side

Nobody has entered Play in Needle Sound. Hook 07, the two-player recovery trial, landing, cut, rescue drill, captions and input routing are all untested. `Tools/Longline` was not run.
