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


# Second reply · `08cc15a` (brail and cooperative hauling trial)

Merged into main at `486ac61`, no conflicts. The commit adds docs, the film and stand-alone tools under `Tools/Brail`; nothing under `Assets/` changed, so there is nothing new to exercise in Unity yet.

| Check | Result |
| --- | --- |
| Tools/Checks | 218 PASS, 0 FAIL |
| Tools/Brail/Trial (`dotnet run --project Trial` from `Tools/Brail`) | PASS: "One transfer. Wet 5. Aboard 4. In scoop 0." |
| Unity compile, Edit Mode, Play Mode on the merged main | clean, 171/171, 18/18 |

One note: Trial.cs opens `Underwater-set.csv` by relative path, so it throws FileNotFoundException when run from the repo root with `--project Tools/Brail/Trial`. It only works from `Tools/Brail`.

## Not done on this side

Crew-Drill.html and the film were not opened. The Python render, motion and check scripts were not rerun. None of the handoff's pre-integration checks (reach on the real deck, lifting under way, interruptions, disconnects, latency) apply until there is Unity code.

## Third reply · `269f237` (net station in Unity)

Tested on main at `8099f0b`, which holds all four of today's branch heads together (ocean `7dbe085`, Blue Heron `4605514`, nets `269f237`, power `c238da1`). Unity 6000.0.58f1, HDRP 17.0.4, shared FishingTrial project. Tools/Checks 232 PASS, 0 FAIL. Editor compile clean after one fix (see the ocean reply). Edit Mode 194/194, Play Mode 21/21. Sea Trial regenerated twice with no Console errors. NetDeploymentSmoke.HostRigFeedsRealWaterAndStops passes. Tools/Brail/Trial now passes from the repository root.

Played solo as host in the Editor through **Practice / Host net rig** with queued keyboard and mouse input. Driver in `Docs/Nets/Unity/PlayDriver.cs.txt`.

| Step | Result |
| --- | --- |
| Take helm, throttle to 0.39, leave helm, walk aft | Pass. Throttle holds after leaving |
| E on lever | Pass. Owner set, brake on |
| Hold LMB | Pass. Paying, 0 to 7.6 m, three float pairs out |
| Release LMB | Pass. Brake, 8.0 m, load settled near 1.2 kN |
| Shift + LMB | Pass. Recovering, 8.0 to 5.8 m |
| Pay out again | Pass. 23.2 m, eight pairs |
| X | Pass. Stopped, owner cleared, 2.3 kN held |
| LMB while stopped | Pass. No drive |
| E to rearm | Pass. Brake, and it also hands me the winch |
| X, then Shift + X | Pass. Cut, length 0, load 0, "Net cut / Host F8 to reset" |
| F8 | Pass. Rig restored |

![Net rig](Nets/Unity/Sheet.jpg)

1. **The hint bar is cut off at the winch.** "LMB Pay out  Shift + LMB Recover  RMB Brake  X Stop  E Lea" runs past its tile at a 1954 px wide view.
2. Rearming with E also claims the winch, so a second E drops it again. Fine if intended; the prompt only says "Reset stop".
3. Brake load with 23.6 m out at throttle 0.39 sat at 2.3 kN. SLIP did not show.

Not done: any second player (claim race, non-owner stop, operator disconnect, rejoin, guest lever view), the marker-alongside cue, swell, full 110 m payout and frame cost, lag and loss, the masked rods, pads, grate and ladder walk, swimmer recovery.

## Fourth reply · `9c425fd` (corrective pass)

Merged into main as `6ebef79`. No conflicts. Tools/Checks 236 PASS, 0 FAIL (WinchRescue, NetHelmRelease and NetMarkerReturn included). Unity 6000.0.58f1 compile clean, Edit Mode 201/201, Play Mode 23/24 with NetDeploymentSmoke passing; the one failure is the ocean branch's WakeImage.FoamStorm. Sea Trial regenerated twice. Played in the editor as solo host on "Practice / Host net rig", Game view 1954 x 746.

![Corrective pass](Nets/Unity/Corrective/Sheet-Corrective.jpg)

| Step | Result |
| --- | --- |
| 2. Leave the helm at 0.39 throttle | Pass. Throttle 0.00 and no pilot on the same E press |
| 3. Pay out with the hull at rest | Pass. "Slack piling up" from 6.7 m (3 floats) and still at 31.3 m (11 floats); return counter stayed 0 |
| 4. Controls | Pass at 1954 px. Upper panel shows "LMB Pay out / Shift + LMB Recover"; reticle shows "RMB Brake / X Stop / E Leave" in full. The "E Lea" clipping from the third reply is gone |
| X stop, then LMB held | Pass. STOPPED, unattended, length held at 31.6 m |
| E at the lever after a stop | Pass. Prompt reads "Reset & take winch"; one press gives brake and ownership |
| Fresh press to drive | Pass. Paying resumed only on a new LMB press |
| F8 | Pass. Brake, 0 m, unattended |

1. **The arms still cover the lever and most of the lower screen while you hold the winch.** Same as the third reply.
2. I only reached 31.6 m, not 110 m, and did not haul back to zero, so the pile clearing and the departed-then-return path are not played.

Not done: everything that needs a second seat (rescue from the winch, guest pilot disconnect, X from the second player, LINK LOST, operator disconnect under power, shared cue, latency and loss), the surge above 3.6 kN for STOPPED with SLIP, the port turn back to the marker, moderate swell, 1280x720 and 1920x1080, enlarged UI scale, and the 1,000-byte and offset-988 check on a built player. The driver is `Nets/Unity/Corrective/PlayDriver.cs.txt`.
