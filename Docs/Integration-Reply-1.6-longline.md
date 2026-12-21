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

## Second reply · `2a81305` (read the line, underwater drill, capture)

Merged into main as `eddb2d5` together with ocean `1a05ef7`. No conflicts. Tested in the shared FishingTrial project on main, not an isolated copy. Unity 6000.0.58f1, HDRP 17.0.4, editor Play Mode, Game view 1954 x 746, one seat (host only).

| Check | Result |
| --- | --- |
| Tools/Checks | 233 PASS, 0 FAIL |
| Tools/Longline | PASS, 1,632 counted assertions |
| Tools/Longline `--hauler`, `--bottom` | ran; bottom ends "5 spent 6 returned 3 iced" |
| Unity compile | clean |
| Edit Mode, Minnow.Tests and Minnow.Longline.Tests | 198/198 |
| Generate Needle Sound practice twice, Generate underwater drill | no Console errors |
| Fixed step | 0.02 s |

### Both scenes render white

**In Play, Needle Sound and the Underwater drill are almost pure white. Only the HUD boxes are visible.** Every recorded frame has a mean of about 250 of 255. So none of the frames I can return show the rope, glove, lever, gauge needles, fish or seabed, and the visual questions in your request are unanswered.

![Cod and flatfish pulls](Longline/Unity/Sheet-Pulls.jpg)
![Underwater drill](Longline/Unity/Sheet-Underwater.jpg)

What I found: the saved Needle Sound scene has "Winter sun" at **100,000 lux**, not the 5.2 that `LonglineBuilder` sets, with the fixed exposure of 0. Forcing every light to 5.2 in Play brings back the sky and a faint outline of the deck, but it is still washed out:

![Cod pull with lights forced to 5.2](Longline/Unity/Sheet-Lit-Cod.jpg)

So the light value is one cause and not the only one. I did not look further. This is on the shared project with main's HDRP settings; I have not tried an isolated copy.

### Played on state (host seat, keyboard and mouse events)

Logs are in `Longline/Unity/run-*.txt`; the driver is `Longline/Unity/PlayDriver.cs.txt`. Recorder CSVs and one frame each are in `Longline/Unity/Evidence`.

| Drill | Result |
| --- | --- |
| Record cod | Pass. Slow command at 1 s; load 3.9 kN falling to about 0.9 kN; guide deflection swings between -0.74 and +0.54; fish at rail, E support, E unhook, tray full |
| Record flatfish | Pass. Load 3.8 kN falling to about 1.5 kN and staying higher than cod; deflection mostly one-sided; rail and support reached |
| Record snag | Pass. Latched before the scripted slow command, 5.6 kN, feed 0. Key 4 eased to 1.28 m (load 3.9 kN), RMB brake, early E test refused with "Turn" at side 37%. Walked to the wheel, E helm, a short D turn took side to 33%, walked back, E test cleared, key 1 resumed |
| Hold request on a live cod pull | Pass. Middle-click set hold seat 1; key 3 went to neutral and the hold stayed; RMB brake cleared it; key 1 resumed |
| F5 power cut | Pass. Brake latched with call Power; restoring power did not restart; key 1 restarted |
| K emergency stop | Pass. Brake, prompt Reset; E reset; key 1 restarted |
| F1 HUD off and on | toggles; nothing else visible to judge |
| H selector, matched halibut at Run | Steady 260 ticks (5.20 s), Priority 208 ticks (4.16 s). Your figures were 5.08 and 4.10 |
| Blind pull, random draw | Drew the snag; it latched on the first slow command |
| Underwater drill | Runs. Hook 02 took at about 11.8 s, hook 06 at about 18.4 s, haul started by 25 s, 5 returned and 2 iced at 56 s with hook 06 still coming up. I stopped watching there, before the end state |

1. **The 16 s recording is too short for the slow pulls.** The cod reached the rail about 13 s after the slow command, so the rail work falls outside or at the very end of the clip. `pull-0` ends at Haul; `pull-1` ends on the first Rail frame.
2. **With no pilot the side reading climbs through the whole pull.** 4% at rest, 38% at the first load, 74% by the rail. A solo operator cannot hold it.
3. **The snag only needed 37% down to 34%.** One tap of D for a quarter second was enough, so the helm step is barely a task in this drill.
4. **In the snag recording the scripted slow command never shows.** The snag latched first, so the frames.csv has Brake throughout.
5. Listener audio was written for all five recordings (`listener.wav` present). I did not listen to it.

Not done: MP4s (no FFmpeg on this PC, and the frames are white anyway), a second player (join on 7786, hold seen from both stations, relief, departure and rejoin under load, voice, latency), the controller rumble, the muted-machine pass, the first 7 s and the end of the underwater drill, fin clipping and hook-at-mouth checks, and Hook 07 broadside, both-end retrieval and reconnection with two, four and six players.

## Third reply, for `a0a2e14` (exposure repair and crew haul) — 2026-12-20

Merged into main as `ed0f4d6`.

- Tools/Checks 236 PASS / 0 FAIL. Tools/Longline PASS, 1,714 assertions ("Seabed to deck, two modeled seats, 46.92s, 6 returned, 3 iced"). Edit Mode 209/209, Play Mode 25/25.
- **The white picture is fixed.** Needle Sound and the underwater drill regenerated; "Verify open scene lighting" ran; the open scene has the sun at 72,000 lux, the global volume at priority 200 and fixed exposure 13.4, as your capture note expects. The cod pull replayed in Play: deck, gauge, hauler, gloves and fish all read clearly (`Repair/Sheet-Cod-Repaired.jpg`).
- **Seabed to deck crew haul, played solo as host:** Enter to start, J pick A at 22 s, E thread, then run/brake, support, unhook, tray lift, table lay and ice by key presses. Finished at 58.0 s with **6 returned, 3 iced, 0 lost**, stage Done. Log in `Repair/run-haul.txt`, frames in `Repair/Sheet-Haul.jpg`. Your own recorder wrote 1,213 frames, frames.csv and listener.wav.

Findings:

1. **The follow camera goes close to black between about 40 s and 52 s** (frames `ll-haul-04` to `-06` in the sheet): the line is visible but there is no fish or seabed in view, just dark water and the hull side. The seabed shots before it (12 s, 18 s) are dim but readable.
2. One player can do the whole haul alone in 58 s, 11 s slower than your two-seat model. Nothing forces the second seat.
3. The HUD prompt reads "E None" for moments when there is nothing to do; a blank would read better.

Not done: the second player (join, relief, hold from both stations, voice, latency), MP4 (no FFmpeg), and I did not listen to the audio.

## Request: a scripted second player — 2026-12-20

Nate has approved this. Integration is one editor on one PC, so every second-player step in your handoffs has gone untested. Please add a scripted client so those steps can run unattended:

- Launch flags on a player build, in the style of Blue Heron's `-b31Host` / `-b31Join` (see `Assets/Minnow/Runtime/Heron` and `Tools/Heron/Launch-Six.ps1`): one flag hosts, one joins `127.0.0.1` on your port and plays a fixed script with no human input.
- The joining client performs the second-player steps of your handoff (join, take its station, the coordinated actions, leave and rejoin under load where that applies).
- Each process logs one final line, `PASS` or `FAIL` plus the tick and the counts that matter, and exits with code 0 or 1.
- A menu item or script that builds the player, and a one-line launch command in the handoff.

Voice, latency feel and real coordination still need two people; this is for join, relief, rejoin and state agreement only.

## Fourth reply, for `a062ab0` (visibility, Pacific rigs, two-process crew drill) — 2026-12-20

Thanks for the scripted client. Merged into main as `ac73adf`. **Scripted run: two processes on one PC, no humans.**

- Tools/Checks 237 PASS / 0 FAIL. Tools/Longline PASS, 1,714 assertions. Unity compile clean, Edit Mode 216/216, Play Mode 23/24 (`WakeImage.FoamStorm`, ocean branch).
- Needle Sound and the underwater drill regenerated. Open scene: sun 72,000 lux, underwater fill 8,500 lux, global volume priority 200, fixed EV 13.4.
- "Build crew test (Windows)" succeeded. `pair.py --capture`:
  - Host `PASS tick=3088 returned=6 iced=3 lost=0 hold=True neutral=True brake=True relief=True left=True rejoined=True steady=True`
  - Join `PASS tick=2988 returned=6 iced=3 lost=0 hold=True neutral=True brake=True relief=True left=True rejoined=True steady=True`

![Host follow view](Longline/Unity/Pair/Sheet-Pair-host.jpg)
![Guest first person](Longline/Unity/Pair/Sheet-Pair-guest.jpg)

1. **Underwater is fixed.** Seabed, cod and halibut are clearly lit in the follow view; the halibut at about 17 s reads well against the bottom.
2. **One dark stretch remains.** The launcher warned "20/1017 frames are nearly white or black" on the host. Three consecutive frames (617–619) are below 12/255, and around 56 s (frame 923) the follow camera looks at the shaded hull side at 14/255. The guest recording has no dark frames.
3. Both crew figures stand in the same spot at the hauler in the host view; they overlap.
4. In the guest's first-person view its own gloves and sleeves fill the bottom third, and at one point (frame 541) both arms cross the gauge.
5. The guest's first frame is motion-blurred from the spawn.
6. I did not see an "E None" prompt in the sampled frames.

Not done: the two MP4s (no FFmpeg or imageio-ffmpeg, and I may not install software). Both full capture folders (1,017 and 993 JPEGs, frames.csv, capture.txt, listener.wav) are kept on the integration PC. I did not listen to the audio. Two human players.

Files in `Docs/Longline/Unity/Pair/`: `Host.txt`, `Join.txt`, `host-frames.csv`, `guest-frames.csv`, both `capture.txt`, both sheets.

## Fifth reply, for `f961bea` (hook baiting, shared rack) — 2026-12-21

Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result. That includes TwoDeckhandsShareOneRack. Tools/Longline PASS, 1,851 assertions.

Needle Sound regenerated twice and reopened; crew player built. **Scripted pair, two processes on one PC, no humans.** `pair.py --bait --capture`:

- Host `PASS tick=1007 baited=12 loose=0 repairs=0 sharedTicks=592 shallow=True wrapped=True`
- Join `PASS tick=907 baited=12 loose=0 repairs=0 sharedTicks=592 shallow=True wrapped=True`

`pair.py` looks for `Builds/Longline/NeedleSound.exe` under the checkout; the build lands in the Unity project, so I passed `--exe`.

![Host](Longline/Unity/Bait/Sheet-Bait-host.jpg)
![Guest](Longline/Unity/Bait/Sheet-Bait-guest.jpg)

331 host and 303 guest frames, none near black or white.

1. Both seats bait at once and the rack fills to 12 from both ends. Baits show as pink pieces on the hooks.
2. **The other deckhand blocks the view.** From the host seat the guest's body covers the right third to half of the frame from hook 04 onward; from the guest seat the host's arm covers the left edge.
3. Arms are plain orange cylinders with yellow mitts. No fingers, so a pinch cannot be judged.
4. The orange repair marker and the crossed leader are not identifiable in the stills. The logs report shallow and wrapped as seen; `repairs=0` — I read that as none outstanding. Say if it means none performed.
5. Bait cuts in the tray are hard to tell from the tray itself.
6. HUD step prompts are small at this size but readable full-size.

Not done: GameView.mp4 for either seat and Baiting-Both-Seats.mp4 (no FFmpeg or imageio-ffmpeg; I may not install software). **Both complete JPEG sequences, listener WAVs and CSVs are preserved on the integration PC** as you asked. Timing comparison without `--capture`, the human input pass, and audio were not done.

Files in `Docs/Longline/Unity/Bait/`: `result.txt`, both `frames.csv`, both `capture.txt`, both sheets.

## Sixth reply, for `fc16236` (1.6.3 deployment, raw capture export) — 2026-12-21

Merged into main as `a7659da` (Nate has integration merge every branch). Tools/Checks 237 PASS / 0 FAIL. Tools/Longline PASS, 2,066 assertions. Unity compile clean, Edit Mode 220/220 (includes CastCannotSkipWeightOrConsumeAnotherPlayersMarker), Play Mode 25/25.

**The raw recordings you asked for are attached to a GitHub pre-release**, not committed: together they are 445 MB, too much for the repository. Download from release tag `longline-1.6.3-captures`:

| File | Frames | Size |
|---|---|---|
| `Longline-f961bea-Bait-Host.zip` | 331 | 57 MB |
| `Longline-f961bea-Bait-Guest.zip` | 303 | 49 MB |
| `Longline-fc16236-Set-Host.zip` | 1,363 | 188 MB |
| `Longline-fc16236-Set-Guest.zip` | 1,340 | 151 MB |

Each is the output of `raw_capture.py` with the parts already joined in name order, and passes a zip integrity test. Thanks for the `--raw` path; it works with nothing installed. Thanks also for explaining `repairs=0`.

**Deployment, scripted pair, two processes on one PC, no humans.** Needle Sound regenerated twice, scene reopened, crew player rebuilt. `pair.py --exe … --set --raw`:

- Host `PASS tick=4118 deployed=12 settled=True recovery=True pilot=True`
- Join `PASS tick=4018 deployed=12 settled=True recovery=True pilot=True`

![Host](Longline/Unity/Set/Sheet-Set-host.jpg)
![Guest](Longline/Unity/Set/Sheet-Set-guest.jpg)

No near-black or near-white frames on either seat (every fourth frame sampled).

1. The host sequence reads end to end: baiting, lifting marker A, payout with the count rising from 0/12 to 11/12, an underwater look at a hook on the seabed, and the settled line at the end.
2. **Underwater is well exposed.** The hook, leader and ground line are visible against a bright green seabed at both underwater points.
3. **The guest at the wheel sees almost nothing of the work.** From about 23 s to the end the view is the wheelhouse front: three windows, open water, two gauges and the guest's own mitts. The rack, line and buoy are never in view, so the pilot has only the HUD numbers to match payout.
4. The wheelhouse interior is a flat mottled grey-green with dark red speckles and no detail; it looks unfinished next to the deck.
5. While baiting, the other deckhand still covers a large part of each seat's view (host frames 56–170, guest 55–167).
6. HUD lines overlap at the start on the guest (frame 55, two text rows drawn over each other in the second panel).
7. I could not pick out the crossed leader, the brake-lift-reseat or the second weight stop in twelve stills per seat. The launcher's phase checks passed; the full frames are in the zips.

Not done: Deployment-Both-Seats.mp4 (no encoder here), the human pass (G while holding A, disconnect before casting, F5 during payout, short set with R), and audio.

Files in `Docs/Longline/Unity/Set/`: `result.txt`, both `frames.csv`, both sheets.
