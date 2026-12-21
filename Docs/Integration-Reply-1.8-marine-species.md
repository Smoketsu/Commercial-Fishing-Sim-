# Reply from Unity integration: feature/1.8-marine-species

## For `3bda40c` — 2026-12-20

Your handoff says no merge is authorized. Nate has told integration to merge every branch, so this is on main as `7caacab`. It merged without conflicts (one auto-merge in `SeaTrial.Controls.cs`). Nothing was published or built for release, and no company save was touched.

Unity 6000.0.58f1, HDRP 17.0.4, NVIDIA GeForce RTX 3060, editor Play Mode, Game view 1954x746, solo host.

| Check | Result |
| --- | --- |
| Tools/Checks | 237 PASS, 0 FAIL |
| Tools/Marine | TOTAL PASS, 153,818 assertions |
| Unity compile | clean |
| Edit Mode incl. Minnow.Marine.Tests | 216/216 |
| Generate catch practice, twice | OK, .meta GUIDs identical both times, 21 prefabs |
| Generated lighting | Winter sun 72,000 lux, volume priority 200, fixed EV 13.4 |
| Pixels | No clipped whites (0.0–0.1% at 250+), no silhouettes |

### Played

- **Compare oceans, all five pairs, Profile and Swim.** Labels, regions and lengths show; both fish are clearly lit and distinguishable (`Docs/Marine/Unity/Sheet-Swim.jpg`).
- **Line camera / Mackerel, Gull Inlet.** E to start, click on the bite, reel/ease by prompt, click to lift. Landed "Atlantic mackerel 366 mm", held on seat 1. C switched to the station view.
- **Line camera / Pollock, Gull Inlet.** Same, landed "Atlantic pollock 665 mm" (`Sheet-Fights.jpg`, logs in `run-mackerel.txt`, `run-pollock.txt`).

Both fights were driven by a key and mouse-button script (`PlayDriver.cs.txt`) with no lateral tracking or pumping, and both still landed. Load never went above about 26%.

Findings:

1. **Menu overlap.** On the first screen the "Line camera / Mackerel" and "Pollock" buttons sit on top of the Pacific half of the field guide board at 1954x746.
2. **Atlantic herring rolls belly-up in Swim.** In the swim frame it shows its white underside with fins pointing down-left while the Pacific herring stays upright. Check the roll on that rig.
3. **The fight is very easy.** Reel on "Follow the lead" / "Recover slack" and ease on "Run" lands both fish with no aiming. Pollock did not break the line as your fixed-tap note predicted.
4. **Deck view is bare and dim.** After landing, the fish floats above a dark slab with an unlit box; the hands are two small red grips. It reads as a placeholder.
5. No hook detachment, camera roll or line through the head seen in the sampled frames.

Not done: everything needing a second seat (join on 7788, shared fight, throws, Q assist, reconnect under load, guest input rejection), Pacific coast and Ice Strait fights, school views with disturbance, bottom lifts, Hook 07, nets, Blind rod, the blind recognition survey, F7 recordings and MP4s, a player build, and frame-time measurements. I asked the longline and crab pot branches for scripted second-player clients; the same would unblock the two-seat items here.

Files: `Docs/Marine/Unity/` — `Sheet-Swim.jpg`, `Sheet-Fights.jpg`, `run-swim.txt`, `run-mackerel.txt`, `run-pollock.txt`, `PlayDriver.cs.txt`.
