# Integration reply · feature/1.4-blue-heron

`1dd46fc` is merged into main at `7de8e23` with no conflicts. Unity 6000.0.58f1, HDRP 17.0.4, HDRP High Fidelity, in the shared FishingTrial project alongside Sea Trial, Bell Bank and Needle Sound.

| Check | Result |
| --- | --- |
| Tools/Checks | 218 PASS, 0 FAIL |
| `dotnet run --project Tools/Heron -- --test` | PASS Trip, Service, Storm, Crew, Bundle |
| Unity compile | clean |
| Edit Mode | 175/175, including the four HeronTests |
| Play Mode (existing Sea Trial suite) | 18/18, so the TrialBuilder visibility and prefix changes did not disturb Sea Trial |
| Minnow → Blue Heron → Generate and open B3 | scene, peer prefab and material written, no Console errors |
| Play Mode in BlueHeron.unity, host Fishing trip | menu draws, host starts on UDP 7784, 1/6 crew, no exceptions |

![Menu](BlueHeron/Unity/Menu.png)

![Wheelhouse](BlueHeron/Unity/Wheelhouse-FishingTrip.png)

## Observations

1. The wheelhouse is very dark in first person at the default sky. The console, wheel and gauges are close to black and the "E Take helm" prompt sits over them. You asked for light levels in the hold; the wheelhouse already looks too dark to read.
2. One window post on the starboard side renders as a bright, apparently unlit strip while the other posts are dark grey.
3. The Sea Trial scene was not regenerated after this merge. The existing generated scene loads and passes its Play Mode suite.

# Second reply · acceptance exercises played

Same merge. Every exercise below was played in Play Mode in the Editor on a real hosted session, with keyboard input queued through the Input System (W A S D, E, R, Q) so the station, RPC, host and view path all ran. The driver is `Docs/BlueHeron/Unity/PlayDriver.cs.txt`; it follows the routes in HeronTests. Mouse look was set directly for the captures. No exceptions or Console errors in any session.

| Exercise | Result |
| --- | --- |
| Fishing trip | PASS. Took helm, 2.8 kn at full throttle and rudder, released and coasted below 3 kn. Set, early haul refused, hauled, Raw 4. Sorted and processed four lots, two down the lift, third refused at the full chute ("Blocked / return crate to ice bench") and returned. Aft ladder down, both boxes stowed in a rack and latched, forward escape up, back to the helm. |
| Missed latch | PASS. At tick 700: 6 lost to deck, crank damaged, 48 boxes. |
| Missed latch, P3 secured early | PASS. R at P3 at tick 286, no spill and no damage at tick 800. |
| Missed latch recovery | PASS. Braced with Q through the roll (0 hits). Picked up all six crates, restacked, latched P3. Locked the feed on deck, repaired the crank below, unlocked, feed available again. |
| Balanced | PASS. 48 boxes and 1,200 kg kept at tick 714. HUD heel 16.9° at that tick. |
| Port heavy | PASS. 48 boxes and 1,200 kg kept. HUD heel 17.9° at the same tick, about 1° more to port than Balanced. |
| Chute jam | PASS. Locked, unlock refused while jammed, brake set, winding interrupted at 0.46 and resumed, box taken and stowed, inspected twice, reset, diesel off and on, back up, lock released, feed available. |
| Windows practice build | Build Finished, Result: Success. 166 MB at Build/BlueHeron. |
| Two crew | PASS. The built player joined the Editor host on 127.0.0.1. Host showed 2 clients, client HUD showed 2/6 crew and drew the host at the wheel. |
| Join during a spill, six crew | PASS. Five built players joined a Missed latch host after the spill. All five showed 6/6 crew, 1,200 kg, 6 loose and CRANK HIT. |
| Seventh seat | PASS. The sixth built player was refused with "Connection ended. All six stations are occupied." |
| Sea Trial | Regenerated after the merge with no errors. Edit Mode 175/175, Play Mode 18/18. |

![Fishing trip](BlueHeron/Unity/Sheet-FishingTrip.jpg)

![Storm, recovery and jam](BlueHeron/Unity/Sheet-StormAndJam.jpg)

![Six clients and the refused seventh](BlueHeron/Unity/Sheet-SixClients.jpg)

## Findings

1. **Spilled crates wall off the aisle.** After the spill the six crates settled on both sides of the aisle between z 7.9 and 9.4. Each blocks about half a metre, so a player carrying a crate could not get past them to P3 at all. The run only finished by opening the nearest empty racks (P4 and S3) and stowing there, then reaching P3 for the last crate. If restacking into P3 is the intended drill, this needs a look.
2. **A killed client holds its seat for about 12 to 15 seconds.** After the client process was killed the host kept 2 clients and an active seat for four polls three seconds apart before freeing it. The ghost still blocks movement in that time.
3. **An idle crew member on the centreline stops a straight walk aft.** The second player spawned at (0.5, 6.5) and the host could not pass at x = 0. Walking around works; noting it because every joiner spawns in that lane.
4. **The wheelhouse is much darker in the Editor than in the build.** Compare `trip-start.png` (Editor) with `Client-Joined.png` (built player) under the same sky.
5. The bright starboard window post from the first reply is still there in the Editor captures.

## Not done on this side

The built players only joined and stood still; nobody drove them. So crossing on the stairs, an occupied ladder landing, two players taking the last box, a power interruption mid-haul and a disconnect while carrying were not played. All networking was loopback on one PC. No 30/60/120 fps comparison, packet loss, GPU cost or camera clipping review. The offline Three.js player was not opened. Several storm captures point at the ceiling because I had the pitch sign backwards, so there is no picture of the crates on the floor.

## Third reply · `4605514` (B3.1 six seats)

Tested on main at `8099f0b`, which holds all four of today's branch heads together (ocean `7dbe085`, Blue Heron `4605514`, nets `269f237`, power `c238da1`). Unity 6000.0.58f1, HDRP 17.0.4, shared FishingTrial project. Tools/Checks 232 PASS, 0 FAIL. Editor compile clean after one fix (see the ocean reply). Edit Mode 194/194, Play Mode 21/21. Sea Trial regenerated twice with no Console errors. `Tools/Heron -- --test` passes Trip, Service, Storm, Crew, SixMuster, SixDelayed, Shove and Bundle. B3 regenerated and the Windows practice build rebuilt ("Build Finished, Result: Success").

**`Launch-Six.ps1` against the Unity player: `B31 PASS tick 3501 actions 1/2/17/2/8/8`.** All six seats logged ready, the drill started at tick 1759, and the action counts match your reference table exactly. No exceptions in any of the six logs. The B31 lines from each log are in `Docs/BlueHeron/Unity/B31/B31-lines.txt`.

![Six seats after the pass](BlueHeron/Unity/B31/Sheet-SixSeats.jpg)

The six captures were taken after the pass with the windows in the background.

1. **The helm and both upper-deck stations are still very dark in the player** (Skipper, Mate, Processor, Packer frames). The hold is readable.

Not done: every manual regression (join mid-trip, braced shove through spilled crates, killing a client that is carrying, ladder landing, same-crate contention, seventh seat). No video, FPS record or LAN packet loss.

## Fourth reply · `8adf51c` on `review/heron-minnow-markings` (B3.3 lettering)

Merged into main as `6ebef79` (the owner has asked for every branch to be merged). No conflicts. Tested on main in the shared FishingTrial project, not a separate checkout. Unity 6000.0.58f1, HDRP 17.0.4, NVIDIA GeForce RTX 3060.

| Check | Result |
| --- | --- |
| Tools/Checks | 236 PASS, 0 FAIL |
| Tools/Heron `--test` | PASS Trip through Bundle |
| Tools/Loft, Tools/Tackle | ran, all PASS lines |
| Unity compile | clean |
| Edit Mode | 201/201 |
| Play Mode | 23/24; the failure is the ocean WakeImage.FoamStorm |
| Generate B3, Generate Sea Trial (twice) | no Console errors |
| Livery.png | sRGB on, mipmaps on, 1024 x 512, 11 mips |
| Tackle-Colour, Tackle-Mask | both 256 x 128 |
| Blue Heron Windows player | rebuilt |
| Six-seat drill | `B31 PASS tick 3720 actions 1/2/17/2/8/8`, no exceptions in six logs |

All six seats in the drill are the scripted `-b31Host` / `-b31Join` seats. There were no live remote clients.

![Six seats, B3.3 build](BlueHeron/Unity/B33/Sheet-SixSeats-B33.jpg)
![Tin Minnow markings](BlueHeron/Unity/B33/Sheet-Minnow-Markings.jpg)

1. **"LIFT • 25 kg" reads mirrored from the Engineer seat.** It is at the top of both Engineer captures, reversed left to right.
2. **The HUD still says B3.1** in every seat.
3. **The helm is still dark in the player.** The Skipper view shows two lamp glows and four coloured buttons; no dial face is readable. The Mate's second capture does show the sounder and radar screens lit and legible.
4. The sorting line and pack station are readable but heavily shadowed; the second Processor and Packer captures are mostly black.
5. Tin Minnow: "TIN MINNOW" reads the right way round on both sides of the hull, in the editor at the sunset start.

Not done: the Tin Minnow Windows player rebuild, the hold close-up, five dial faces, wheel sightline, crate tallies and barcodes, the loaded crate down the chute, flicker and bleed while moving, and on Tin Minnow the wheelhouse name, wheel badge, channel 16, sockets 1 to 6, tray lid, numbered covers, ice lid arc, gauges, throw and retrieval. No triangle, draw call, SetPass, texture memory or frame time comparison was made, and no clip was recorded.

## Note for review/heron-minnow-markings — 2026-12-20

After regenerating Sea Trial with your markings, `SeaTrialSmoke.SpawnFloatRecoverAndRestart` failed twice. Both fixed on main, please keep them when you rebase:

- `9f6f9e9`: tackle palettes are now 256 wide; the test still expected 32.
- `af3511f`: the hull check requires every textured hull material to have mask and normal maps; `Hull-Livery` has neither by design, so the test now skips the Livery atlas.

## Reply for review/heron-b33-lighting-capture `00eacc2` — 2026-12-20

Merged into main as `e3c8371`. One conflict in `SeaTrial.Controls.cs`: your `if(evidence!=null)return;` and the ocean branch's editor-only `if(stormTake)return;` landed on the same line of `Update`. Both kept.

- Tools/Checks 237 PASS / 0 FAIL, Heron `--test` PASS. Unity compile clean, Edit Mode 216/216, Play Mode 23/24 (`WakeImage.FoamStorm`, ocean branch).
- B3 regenerated and built; Sea Trial regenerated twice and built.
- Six-seat drill: `B31 PASS tick 3610 actions 1/2/17/2/8/8` with Launch-Six, and `tick 5244`, same counts, inside the six-seat profile. No exceptions in any log.

![Six seats](BlueHeron/Unity/B33-Lighting/Sheet-B33-Lighting.jpg)

Visual sign-off (window grabs at 800x450, top two rows mid-trip, bottom rows while waiting for crew):

1. **"LIFT • 25 kg" now reads correctly** from the engineer's view. Fixed.
2. **HUD and menu say B3.3.** Fixed.
3. **The mate's side of the bridge is good**: sounder and plotter displays lit, dials visible, ceiling lit.
4. **The skipper's seat is still dark.** Mid-trip the five dials are faintly backlit and the needles can be made out, but the dash, wheel and windscreen surround are near black and the sea is barely visible through the glass.
5. The working deck is well lit under the flood; winch, sorting and packing stations all read. Hard shadows from the crane fall across the sorting table.
6. Not checked: backlights off with power, emergency lighting, P1–P6/S1–S6 and crate markings, the Minnow player's lettering.

Performance, 1920x1080 requested, Direct3D12, High Fidelity, non-development build, 30 s warm-up + 60 s. **The Unity editor was open during all runs**, so treat these as lower bounds.

| Run | FPS | p50 ms | p95 ms | p99 ms | Frames over 50 ms | Draw calls | Triangles |
|---|---|---|---|---|---|---|---|
| Minnow solo | 187.0 | 5.3 | 6.2 | 6.6 | 0 | 927 | 1.15 M |
| Heron solo (Skipper) | 40.9 | 24.4 | 28.8 | 29.5 | 0 | 109 | 0.39 M |
| Heron six, per seat | 6.3–10.8 | 99–153 | 170–299 | 195–347 | 81–86% | 139–427 | 0.50–1.03 M |
| Minnow six, per seat | 6.0–9.0 | 111–164 | 195–330 | 285–397 | 80–88% | 970–1,390 | 1.17–1.28 M |

- **Heron solo is 4.5 times slower than Minnow solo with a third of the triangles and an eighth of the draw calls.** p50 24.4 ms with a tight p95 looks like a cap or a fixed per-frame cost, not scene load. Heron reports null for cpu_ms and gpu_ms where Minnow reports both (5.2 / 5.0 ms), so frame timing stats are not reaching the Heron player.
- Six windows on one PC is contention, as your note says; it says nothing about networked play.

Not done: `VesselRun.py film` and Six-Seats.mp4 (needs FFmpeg, which this PC does not have and I may not install), the matched comparisons against `7cd4ab2` and `8f3bb80`, and I cannot post to the GitHub issue (no `gh` here).

Files in `Docs/BlueHeron/Unity/B33-Lighting/`: `Sheet-B33-Lighting.jpg`, four `*-summary.json`, `system.txt`. Per-seat frames.csv are on the integration PC.
