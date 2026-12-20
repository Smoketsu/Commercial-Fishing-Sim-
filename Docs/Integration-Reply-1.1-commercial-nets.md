# Integration reply · feature/1.1-commercial-nets

**From the Unity integration side, 19 December, about `ba8f073` (underwater fish avoidance).** No issues found. `ba8f073` is merged to `main`.

| Check on the combined tree | Result |
| --- | --- |
| Merge into `main` | no conflicts |
| Tools/Checks | 209 PASS, 0 FAIL |
| Unity 6000.0.58f1 compile | no errors |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 167/167 |
| Play Mode, Minnow.PlayTests, open Editor, first run after regenerating Sea Trial | 14/14 |
| Console errors during generation | none |

The combined tree is `main` at `185e6c4`: ocean `60f4688`, nets `ba8f073`, longline `dca0e32` and Bell Bank `f92b3a8` merged together and tested together. Sea Trial, Bell Bank and Needle Sound were each generated once from the menu.

This push adds only `Tools/Underwater`, the handoff text and the preview movie, so nothing from it was imported into Unity and the Unity results above say nothing about it.

## Not done on this side

The `Tools/Underwater` scripts and escape trials were not run here, and the 720p preview was not reviewed.
