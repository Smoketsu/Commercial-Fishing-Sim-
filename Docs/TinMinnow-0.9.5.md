# Tin Minnow 0.9.5 · Unity integration and trial card

**Feature branch** [feature/0.9.5-tin-minnow](https://github.com/Smoketsu/Commercial-Fishing-Sim-/tree/feature/0.9.5-tin-minnow) · **Base** 99342d4460110ca6c390fef1652712c09c758778 (fishing and movement included). Keep isolated for Unity acceptance. Regenerate Sea Trial before pressing Play. The old scene has obsolete needle bindings.

| GitHub commit | Scope |
| --- | --- |
| dee82eb4260181807c2aa134cdd5097eeae0ba63 | Helm sampling, HUD, physical instrument glass, type and camera integration |
| e08a70d9e6df52901a0a02176a5c8206210ffbbd | Wheel, doorway, tote position and sightlines |
| 72c79594d6108c9782d052410162524b08ad984d | Chest, tray, lid and ice station anchors |
| 85a1322619f90c9f1a4bdab9c8766cc8ea678afe | Deck fittings, lockers, service and rescue gear |
| a683b0954348b8f7b2b5d9eb8a812f8ab0e2f5a8 | Regression coverage, geometry checks and preview tools |
| be79a321d75e7ed7d4772e004c1b1677e4a91ad7 | Shared symbol panel, moving helm arrow, pump tests and port-to-starboard sweep |

The test results below are portable. The Unity Editor, Windows development build, live network, HDRP lighting, frame times and memory measurements still need a Unity workstation.

## First run

1. Back up the Unity project, hand edits and company saves. Follow the [project setup](../README.md#first-launch-on-windows) in a fresh Unity 6000.0 LTS High Definition 3D project with HDRP 17.0.x and Windows build support. Run `./Tools/Install.ps1 -Project 'C:\Unity\FishingTrial'` in PowerShell. The installer refuses to replace existing source. For an update, close Unity and replace the imported Assets/Minnow directory with this complete version, including .meta files and Art/Marine.bytes. Keep existing generated asset IDs where possible.
2. Resolve template warnings and compile. Run **Minnow → 1 Generate and open Sea Trial**. Run it again to test cache reuse and duplicate objects. Wear revision 04 adds the molded resin set. Check the console, material keywords, glyph import, orientation of Helm glass, lever and lid pivots, six locker bindings, hatch and local fishing hands.
3. Run Edit Mode and Play Mode tests, including SeaTrialSmoke, and save both XML results and the Editor log. Host practice, walk to the wheel and press E. Use C to change camera. Try F1 → Compact helm instruments, then close F1 to save. Press E to release.
4. Use **Minnow → 2 Build Windows test player** once and distribute the same development build to every tester on a trusted LAN. Protocol 15 and CFY4 are unchanged. Mixing older clients risks different deck collision and prefab IDs. Do not migrate production saves for a trial.

## What the skipper sees

**Analog panel revision.** Regenerate Sea Trial even if you imported the previous 0.9.5. The two older metal rings would cross the new instruments. The panel now has five raised alloy bezels and four physical needle caps. The gauge centers in Core/HelmFace.cs set both the painted dial locations and the 3D fittings in Editor/Loft.Details.cs. The new trim adds 880 triangles to the prior refit and retains its material and submesh counts.

The large dial reads estimated RPM. Heat and bilge flank it on the left. Speed and the helm arrow are on the right. The four lamps below the tachometer indicate intake obstruction, heat, flooding and pump operation in that order. A number in seconds under the heat lamp is the earned redline forecast. A number in seconds under the flood lamp is the remaining sinking grace period. The rotary pointer follows the throttle. There is no new ignition, fuel or electrical simulation. Both camera modes use the same instrument texture.

The active helm operator sees the physical gauges in first person. Press C to switch to the exterior camera and show the instrument overlay. Press C again to hide it and release its HUD space. The physical dashboard updates in both views. Holding the captain title alone does not show it. Nearby crew see the recessed marine monitor, wheel and lever. HelmReadout samples the vessel once on the presentation path. HelmFace paints one 896 × 384 texture for both the IMGUI overlay and the HDRP Lit base and emission maps via MaterialPropertyBlock. No new network messages, write authority, engine model, simulation ticks or camera motion. F1 hides the overlay. Disconnect, release, pilot transfer, ghost mode, port, recovery and epoch resets gate stale readings.

| Indication | Source and interpretation |
| --- | --- |
| Speed over ground | Harbor.Speed uses horizontal velocity, including sideways drift. The 0–20 kn needle damps at 12/s. The digital value retains overrange speed. The previous forward projection could read zero during a 1.2 m/s lateral slide. The new reading is 2.3 kn. |
| Docking | Harbor.Inside and Harbor.Safe use the latest hull and actual Soft Dock rank, just like the M prompt. The strict comparison uses full precision. At 2.33 kn inside the lamps the base 2.0 kn limit fails and rank 4 at 2.4 kn passes. The anchor has a dash outside the berth, down chevrons when too fast and a check when position and speed are within limits. |
| Heading and motion | Three-digit heading takes the short path through 359°/000°. Longitudinal motion engages above 0.14 kn and releases below 0.06 kn. Neutral coasting, drift and a reversing lever while still moving ahead are distinct. |
| Steering | The wheel turns with the signed rudder. The arrow sweeps up to 70° either side of vertical. Left is port, right is starboard. This is steering input after helm smoothing. Heading appears in the upper right and can lag the rudder or change under external forces. |
| Command and RPM | The rotary indicator points to R for reverse and F for forward with signed throttle or N underneath. **RPM is estimated** from 700 + 2100 × absolute lever command, limited to the current −0.55…1 range and damped at 5/s. No shaft sensor exists here. This scale has no effect on torque or heat. |
| Engine and water | Existing heat, redline, intake, earned forecast, bilge points, slowdown, pump, alarm and critical grace time. The thermometer shows heat and the flooded hull shows bilge points. A crossed-out pump is off. Discharge streams mean running, even during a flood alarm. Brief text appears for faults, slowdown and critical timers. The engine supplies forecast visibility. |

The display repaints at up to about 25 Hz for normal changes, skips equivalent frames and bypasses throttling on warnings, dock boundaries, operator and epoch changes. The 420 mm outside diameter steering rim replaces a 618 mm rim that obscured the pump and bilge. Hub, rotation, helm station and handling are unchanged. Regenerate the boat to get the smaller rim and the five aligned bezels. Projecting the full wheel and spinner sweep onto the bottom of the lamp legends at row 372 gives 1.0, 35.5 and 74.3 mm clearance at the three nominal eye heights. Check the shortest preset under live motion and HDRP exposure as the margin there is tight.

## Space and contact measurements

Hull-local metres, origin at deck center, Y up, X starboard, Z bow. The reference photos of aluminum workboats, working trawlers and loaded decks informed the compact station spacing, protected fittings, worn paint, grime and wet resin. The fleet and first-catch concepts informed color separation. The refit retains the starter boat's silhouette and footprint.

| Measurement | Before | Refit |
| --- | --- | --- |
| Walkable support length × beam | 11.00 × 4.60 | Same |
| Aft cabin door at Z 0.90 | 1.02 collision, about 0.971 at trim | 1.22 clear, 0.52 spare for a 0.70 box |
| Tote home | (1.46, 0.185, −1.16) | (1.80, 0.185, −0.38) |
| Tote to rail 4 footprint, signed axis clearance | −0.220 | +0.560 |
| Wheel pivot | (0, 1.055, 3.18) | (0, 0.947, 3.18), spinner low starboard |
| Pilot and lever | (0, 0, 2.57) and (0.68, 1.17, 3.55) | Same |
| Aft free box-center area | 17.133 m² | 17.561 m² (+2.5%) |
| Wheel / lever / lid sampled clearance to checked fixed fittings | 175 / 1086 / 332 mm | 269 / 1086 / 332 mm |

DeckBench places a nonrotating 0.70 m square on a 10 mm grid over the aft work area, excluding edge bands, chest, tote and ladder hardware without test ballast. This measures possible center positions, not total deck area or crowd flow. A sensitivity case moved the rails and stern for an 11.88 × 5.06 support rectangle, yielding 21.232 m² (+23.9%). It was a footprint study only. Clearing the obstructed fishing station and opening the door solved the measured conflicts without changing hull or harbor physics.

The strip between pad edges is about 1.008 m wide. The 1.04 × 1.00 service grate stays walkable during opening. From aft casting centers at −4.54 to the inside stern at −5.40 there is 0.86 m, or 0.58 m behind a 0.28 m radius worker. Use the center for a loaded crossing. The ladder rails leave about 0.74 m and the stern is single file.

### Ocean branch coordination

* Keep the existing support at ±5.50 longitudinally and ±2.30 laterally. The visible plated stem reaches +7.39 and transom −5.50. With fittings the measured extrema are −5.7925 to +7.535 (13.3275 overall), with fenders reaching about ±3.020. Never size buoyancy or the bow wake from accessory bounds.
* Nominal waterline Y −0.80. The 0.68 support depth places 12 probes at Y −1.48, X 0 and ±1.78, Z ±1.43 and ±4.29. Keep 0.9.4's contact stem 6.18, transom distance 5.50, half beam 2.30 and prop depth 1.28. This branch ships no changes to probes, mass, propulsion, water, collision at the waterline or wake generation.
* The 750 kg test load remains at (±1.65, 0.4, −2.5). Portable static roll stayed +4.92° port and −4.92° starboard. Verify the small shift from the loose 32 kg tote under real water, along with trim, drag, foam, spray and pier clearance.
* Unchanged landmarks include ladder (0, −0.75, −5.78), landing (0, 0, −4.68), ring (1.64, 1.08, −5.31), hatch (0, 0, −3.33), six casting positions X ±1.65 at Z −1.50, −3.43, −4.54, sockets X ±2.14 and pads X ±0.83 at Z −1.31, −2.42, −3.53. Spawns, seams, crew scale, tow and mooring anchors are unchanged.

## Close-up assets and 0.9.6 handoff

The chest now has molded edges, a seal, hinge hardware, runners, a fitted tray and a separate lid. The load shows one to four fish, flakes, a closed cap, carry and stowed states. Six numbered flush lockers replace the upright markers while preserving walkability. The refit also covers the ribbed tote with through handles, rod sockets, hatch dogs, below-grate motor and pump connections, ring cradle, ladder treads and grips, gloves, spare shackles and line. Preserve the existing deposit, ice, seal, carry and latch sequence.

* Use Core/IceStation.cs for hull-local anchors. Opening center (−1.64, 0.708, −0.35), clear lip 0.69 × 1.09, corner radius 0.046, seat Y 0.5815, tray origin (−1.64, 0.642, −0.35). Hinge (−2.045, 0.735, −0.35) rotates +87° about local Z. Keep out of the outboard sweep. Inboard, Fore and Aft identify receiving edges. UsePoint and DepositPoint retain the existing stations. The current vessel tray position agrees with this anchor.
* Preserve generated names Ice station, Ice lid, Tray, TrayCap, Flakes and Latched box 1 through 6. Port glove, Starboard glove, Spare shackles and Whipped spare line are separate meshes. Glove use, physical throwing into the opening, moving-lid contacts and new interactions remain for later work. Decorative parts add no collision obstacles.
* At 88 sampled lid angles the nearest checked vertex margin to the tray, four fish, ice and cap envelope was 1.6 mm and to the rail plane 52.4 mm. This is tight. Inspect the seal at full load before changing scale or adding animation. These are sampled geometry checks, not continuous collision detection.

## Cost and validation record

| Asset metric | Previous | This branch |
| --- | ---: | ---: |
| Loft triangles | 97,466 | 99,432 |
| Meshes / submeshes / material keys | 17 / 125 / 33 | 21 / 152 / 34 |
| Approximate vertex and index storage | 6.12 MiB | 6.19 MiB |
| Chest body / lid triangles | 7,988 / 1,268 | 8,424 / 2,148 |
| Loose tote triangles | 300 | 1,512 |
| Tackle library triangles / parts | 27,016 / 30 | 34,020 / 36 |
| Renderers per occupied storage pad | 2 | 1 |

Offline mesh estimates use unique position/normal/UV groups, 48 bytes per vertex with tangent and 16/32-bit indices. Tackle parts share an atlas and can be instanced. These counts do not predict runtime batches. The extra three 1024² resin maps cost 12 MiB as unmipped RGBA8 before platform compression. Each full panel buffer is 1.31 MiB. Allow for two managed pixel arrays, readable texture storage, a GPU copy and the 126,720-byte glyph strip. Profile text allocations and texture upload cost while turning and while flooding. Avoid allocating a separate monitor per camera.

### Reproduce from repository root

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Loft -- ../boat.json
dotnet run -c Release --project Tools/Tackle -- ../gear.json
dotnet run -c Release --project Tools/Helm -- ../frames
blender -b -P Tools/Loft/Preview.py -- ../boat.json ../TM- 1280 Driver Orbit Panel Bridge Deck Chest Open Kit Bow
cat ../frames/*.rgba | ffmpeg -f rawvideo -pixel_format rgba -video_size 896x384 -framerate 25 -i - -vf vflip -pix_fmt yuv420p ../gauge.mp4
```

Use an empty frames directory. Marine.bytes is checked in. Tools/Helm/type.py is optional for rebuilding the glyphs using Barlow Condensed Bold, Inkscape and ImageMagick. The review set uses matched Blender Cycles views from the original 0.9.1 loft and this refit. The base fishing and movement integration retained the original hull. The 300-frame gauge exercise uses the production C# painter with scripted data. It checks all four needle midpoints, the intake, forecast, redline and flood lamp thresholds, left, centered and right steering pointer pixels, pump on and off at four flood levels, and docking safe and slow-down symbols before exporting. Surrounding UI and the monitor placement in preview composites are illustrative. The renders omit live crew, berth and HDRP ocean.

* First baseline 7ad96af passed 73 scenarios. Integrated 99342d4 passed 83. The feature passed 88 plus the full benchmark runner. New cases are MarineSpeed, MarineDrive, MarineAlarm, HelmRelief and BusyDeck. Checked unrounded thresholds for all ranks, north wrap, reverse/coast, flood grace, pilot handover, disconnect and reset.
* All 15 four-rail combinations with a guest pilot, loaded runner, open hatch and chest passed across three load states (45 setups). All 1,503 center route probes beside the ice worker passed. Existing six-rail, two-crew, forepeak, stowage, landing, payroll, storm and recovery coverage ran, including 180 recovery timelines and 60 linked moving rescues across crews of 2, 4 and 6. Worst linked cycle 7.44 s. Link impairment is simulated at 100 ms RTT and 2% loss where configured.
* Loft checks passed 176 paired glazing segments, 10 open scuppers with 400 plating probes and three horizon rays at each of 1.47, 1.63 and 1.81 m. Tackle recorded 310 poses and a verified lift. Unity smoke tests were extended for generated references, shared material texture, fill stages and all six pads. Their execution is pending.
* A separate temporary portable build combining these sources with the ocean Core and checks from b35632f25194abfbc67239c82d0ff7df120ba2d2 passed 92 scenarios, 864 reduced sea trials, mooring, 32 drive comparisons, plus 60 moving rescues and 60 ladder cycles with swell. This did not merge the ocean branch or exercise its Unity presentation.

## Shared files and merge order

Start from the branch base or a descendant with fishing and movement. Keep the following edits when combining with ocean in a separate integration workspace.

| Files | Merge requirement |
| --- | --- |
| Runtime/SeaTrial.cs, SeaTrial.Controls.cs, SeaTrial.Orders.cs, SeaTrial.Outfit.cs, SeaTrial.Desk.cs | Keep the movement BodyFrame and EyeMotion, fishing prompt guards, scroll view and all F1 preferences. RefreshGauges follows blending and BodyFrame, before CameraPose. Preserve cleanup on idle, return and destroy. Keep ocean F1 and F3 additions and check HUD margins. |
| Runtime/ShipView.cs, FishView.cs, Editor/BoatBuilder.Inlet.cs, HullBake.cs and Loft partials | Keep panel and lettering in place of three old needle references. Preserve water effect bindings, fishing grip, rod, line and camera work. Retain glass, hatch, lever, lid, tray and pad placement. Regenerate the scene from source after resolving. |
| Core/Deck.cs, Tote.cs, Comms.cs, FirstFish.cs | Keep the shared door bounds, new Tote.Home and IceStation use/deposit points. Preserve the fishing and movement simulation. |
| Tests/Scenarios.cs, PlayTests/SeaTrialSmoke.cs, Tools/Checks/Program.cs, ClaimBench.cs, RescueLinkBench.cs | Combine registrations and keep the fishing benchmark switches. Keep pickup test placement relative to Tote.Home at Z + 0.9, plus swell and presence fixtures. Replacing the whole fixture with the older hard-coded location breaks pickup setup. |

## Live acceptance checklist

- [ ] Verify F1 compact persistence and F3, voice, orders, crew labels, docking, warnings, fishing prompts and crosshair at 1280×720, 1920×1080 and 2560×1080. Inspect all eye heights and FOV limits in sun, overcast, storm, glare and dim cabin. While steering, toggle C twice and verify the HUD gauges and their reserved space appear only outside. Check that the dashboard shows the current speed and bilge level immediately on return. Verify A moves the arrow left, D moves it right, release centers it and P changes the discharge symbol when the pump toggles at the hatch. Capture both C views.
- [ ] Try forward, neutral coast, reverse while moving forward, stationary and lateral drift, wrap north, full rudder, intake fault, pump and critical flooding. Approach the lamps just above and below each dock limit. Confirm the M prompt agrees. Transfer from host to guest and back, disconnect pilot, rejoin, enter port, sink, recover and reset practice with F8. Check for orphaned overlays.
- [ ] Run two crew first, then four and six on the same build, clean LAN and impaired link. Repeat with both 750 kg placements and empty deck. Work every rail, carry past a worker, service the pump, climb the ladder and complete a ring recovery while moving. Inspect handholds, rod arcs, casting sightlines, open lid and dropped tote. Deposit 1–4 fish, ice, seal, carry, stow all six, sell and reload.
- [ ] Record matching baseline and feature samples using **Minnow → 3 Profile three seas (solo host)** from each camera. Keep resolution, quality, machine and route fixed. The tool skips 90 frames then records 300 per sea, median/p95/p99 and water query misses. Save CSV and capture CPU/GPU, GC, batches, memory, texture uploads and shader behavior separately in the Unity Profiler and Frame Debugger. Repeat on the development player with crew. Attach logs, captures and any regressions before merge.
