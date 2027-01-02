# Gull Inlet · 0.9.7 Unity handoff

Use [feature/0.9.7-environment](https://github.com/Smoketsu/Commercial-Fishing-Sim-/tree/feature/0.9.7-environment) in an isolated test project. The base is integrated main at f8ca8387e9fc96c48a69c72942ae21a18d7eb756. This includes ocean, movement and the latest fishing camera at checkout. The separate vessel refit and interactions branches remain separate. Portable verification is complete. Unity acceptance is open.

| Branch revision | Contents |
| --- | --- |
| ff1c30d4c667438378ebbae50ec745fa609ad605 | World anchors, shore contact, schedule and shared state |
| 1ad667ca1d9189e11e8b585bdb0142ab545ea8e9 | Artwork, behavior, generation, presentation, developer controls |
| f7c012ca854fa7cd6ff65c5711720dc9b537a220 | Tests, performance harness, sightlines and preview source |

## Wind, drifting clouds and coastal mist

**Regenerate Sea Trial after pulling the branch.** If main already has b50372c, include the textured foliage and sun commits below as well. The environment changes applied cleanly in a temporary index based on 60e148b. Preserve the integrated audio and boat work. No edits to Ocean, SquallBank, the Tin Minnow or gameplay state are needed.

The existing shift clock and east/west warning direction drive all motion. The forest applies a traveling bend per root with a separate branch ripple on each shared near mesh. Bend fades from 150 to 210 m. Two cloud layers sample the same periodic density texture at different heights and velocities. Four shallow volumes follow the coves and Kettle in world space. Rays stop at scene depth, the water plane or the edge of each pocket.

The air pass draws for the sailing camera at Transparent−40, behind the ocean team's squall at Transparent−20. It reads the existing 72,000 to 11,500 light intensity range while danger is enabled. If ocean lighting changes, check that mapping. The local mist clears by 60% front strength and the ordinary clouds clear by 91%. No new global fog, rain, light or wind controller is installed.

### Unity acceptance

1. Generate twice. Inspect one InletAtmosphere, its cube mesh, InletAir shader and 512 × 512 R8 density asset. Confirm that generation adds no collider. Run FixedShoreAndPracticeReturn in Play Mode. Compare Atmosphere on and off at the world root. Off should freeze foliage and hide the pass while the sun and simulation continue.
2. At X −66 and Z 121 head south at 6.1 m/s. Watch the starboard windows for mist leaking through pillars or appearing in front of nearby hardware. Stop near (−76, 50) and look west-southwest at the cove, then check (−74, 99) toward the treetops. Inspect moving shadows, fixed roots, alpha edges, the 76 m transition and any temporal smearing. Check both crew and exterior views, including the horizon and reflected sky. The overlay runs on the game camera only, with no separate reflection-camera pass.
3. Compare morning, midday and late return. Repeat with a distant squall, then in the rain core. Check that buoys, rescue subjects and the berth remain legible, the rain band draws over ordinary clouds, and mist clears under the front. Check the weather transition after a rejoin. Low Detail retains near-tree sway and a single cloud layer, skips branch uploads and omits mist.
4. Capture GPU timings and the Frame Debugger with Atmosphere on and off at the same pose and resolution. Check shader variants in a standalone player. The portable tests exclude Unity mesh uploads, HDRP compositing, native water and live multiplayer.

### Validation and preview

The branch matched all 95 baseline scenarios and their diagnostic output. The temporary main overlay passed the Inlet harness and produced 200 PASS lines from Checks. The motion checks cover 2,400 samples and 101 front strengths. Forcing all 7,431 roots and 5,792 vertex weights through the portable math took 0.379 ms median, 0.471 ms p95 and zero managed allocation over 1,200 measured iterations. The shared shader math passed 8,192 rays per view for motion, depth clipping, berth clearance, storm suppression and both detail settings. Shaderc compiled vertex and fragment HLSL with stand-ins for HDRP camera helpers. Unity compilation and GPU timings remain open.

Gull-Inlet-Wind-and-Mist.mp4 is a 36-second offline render at 24 fps with normal-speed shots. At 0 s the helm passes the shore. At 9 s the camera settles near the cove. At 16 s the view turns to the crowns in stronger wind. At 26 s the view cuts to the village from the water. The air pass reads the shader functions, density map, wind samples and solar positions from the branch. The camera track, lighting, water, reflection and audio mix approximate the game.

To reproduce, follow **Rebuild the helm preview** below through the boat export, then use these commands from the checkout root. Use a separate scratch folder for the earlier reel.

```sh
dotnet run -c Release --project Tools/Inlet -- "$out" --village --lod --air
python3 Tools/Inlet/air_checks.py "$out"
tools="$PWD/Tools/Inlet"
cd "$out"
export VILLAGE=pilot W=1280 INLET_AIR=1
python3 "$tools/movie.py" 0 12
python3 "$tools/movie.py" 12 24
python3 "$tools/movie.py" 24 36
python3 "$tools/pilot_mix.py" main --air
bash "$tools/finish-air.sh"
```

## Textured foliage and moving sun (previous pass)

**Regenerate Sea Trial after integration.** Main at 60e148b already contains the earlier southbound route. Apply the environment changes after b50372c, including the [Quaternius asset bank](GullInlet-Trees.md) at e932aa9 and Unity code at e1c3df5. Keep the integrated 0.9.8 gull audio and vessel refit. A three-way application in a temporary index retained both. No changes to Ocean, TrialBuilder, the ship, collision, network state or trip rules are needed.

1. Run **Minnow → 1 Generate and open Sea Trial** twice. Inspect one InletForest on the world root with 7,431 instances, sixteen meshes and one instanced HDRP Lit material. The 6,502 mature mainland stems stay in place. The total includes village trees, island trees and new edge saplings. Check for clipped foliage, missing bark, bright borders and white or pink cards in a player build. Keep instancing and alpha-test shader variants in that build.
2. Run FixedShoreAndPracticeReturn. In the Game view use Scrub at 0, 630 and 1,259 seconds. The existing sun should move east to south to west, at elevations near 6°, 53° and 6°. Toggle Solar Sky off to restore the original direction and gradient. Scenery off must also remove the forest while the solid coast remains active.
3. Check clear, fog, advancing front, squall and clearing. The local HDRP volume uses Physically Based Sky in all weather, grayed by `StormLight.Cover` and brightened by `StormLight.SkyLift`. Ocean retains intensity, color, fog and gradient exposure. There must be no visible step while a storm comes or goes. Check the reflected disc, moving shadows, helm glare, deep shadows on deck and late return lamps. The sky lighting refresh period is eight seconds in steady weather and a tenth of a second while the weather changes. There is no additional timer or change to the 21-minute trip.
4. Repeat the helm route below and watch the tree silhouettes in both directions. At 76 m full models give way to four-triangle crossed cutouts from the same meshes. Low Detail switches at 34 m, stops forest shadows and drops stands past 900 m. Check transitions and inspect the Frame Debugger for instanced submissions. Compare GPU time, texture overdraw and shadow cost against b50372c.

The portable branch checks reproduced all 95 scenarios and diagnostics byte for byte. The new checks validated all mesh indices and UVs, matching roots, 63,000 solar steps and 625 route samples. Before frustum culling the route selected 81,038–181,866 tree triangles across all stands, peaking at 33,084 on Low Detail. The other 108 parts account for 249,020 full triangles. Motion sampling over 256 simulated days and the two- and six-crew fixtures passed. Checks and the Inlet harness also passed on the temporary 60e148b overlay. These are CPU and geometry checks. Unity compilation, Play Mode and GPU timings remain open.

The 36-second offline reel follows the helm at normal speed for 26 seconds and then shows 810–1,260 trip seconds from the water at 45× speed. It reads the tree meshes, atlas, positions and solar directions directly. Water, clouds, light scattering, color, reflections, shadows and audio mixing are preview approximations. The Unity code uses the HDRP atmosphere and existing weather. The preview cloud pattern is specific to the offline renderer.

## Forest and helm revision (previous pass)

Integrate c48bb7f on top of the western mainland. At review time main 788a815 contained the previous mainland, the revised Tin Minnow and the gull audio integration. Keep those vessel and audio changes. Regenerate Sea Trial twice. The new Timber partial and its metadata are required. Generated meshes use different part indices. Rebuild the player and use the same shore profile on every client.

- The ordered profile now has 116 control points and remains the shared source for the terrain, hull wall and swimmers. Curved beaches, worn granite, driftwood and low juniper replace the uniform shore strip. The new cuts change individual clearances along the coast. All landmarks remain in place. No new gameplay events, audio bindings, ocean queries, HUD changes or vessel changes.
- The 6,502 mainland trees sit in 18 sections. Every root is sampled on the actual ground triangles. Both detail levels keep the same placements, with a 165 m switch per section in normal mode. Check the profile at weather transitions. Inspect collision at the point near (−85, 78) and the small beach near (−102, 56). Check the inside corners, casts, docking and the old dry join. The existing Play Mode ray evaluates the updated edge automatically.
- Reproduce the preview on a clear day from the helm at X −66, Z 133, heading 180°, 6.1 m/s (11.9 kn). Pan from just right of the bow through the starboard window then back to the village. Stop the comparison at Z −25.6 after 26 seconds. Slow before the piers. Repeat in Low Detail. Capture the shoreline at 7, 14 and 17 s and compare against the offline film. The 59° review lens, slight head lean, vessel motion, light, reflections, static instruments and stereo mix are approximations. No steering or camera script is attached in play.
- All 95 portable scenarios and diagnostics matched the previous mainland output. The runtime-independent core and art compiled against .NET Standard 2.1. Bench checked the 625 stations including endpoints with 10 m clearance, 98 dry cross-sections, 116 terrain bends, 110,265 ledge vertex checks and matching tree totals. The wet boundary and all encounter checks passed. The actual hull collision, HDRP visibility, GPU timing and live multiplayer still need Unity verification.
- Full art now totals 668,318 triangles in 130 parts and 1,946 palette colors. The reduced meshes remove 439,634 triangles before culling. The moving route selected between 110,388 and 140,409 mainland forest triangles before frustum culling. Use the 0.9.9 performance card on main for memory, shadow cost and frame timing against the previous 373,617-triangle full set. Portable pose medians and p95 during offline rendering were 9.77 and 14.67 µs at the quay, 6.81 and 10.66 µs on the grounds, with zero measured allocations. These timings exclude rendering.

## Western mainland revision (previous pass)

Pull the complete environment branch, including the waterfront revision, before regenerating. At integration check, main at 53dc1f5 carried the earlier island version. Keep the movement, ocean, refit, audio and interaction changes on main. All code changes since 1705bd1 stay inside the environment assignment.

- The western wall at X −137 previously ended in water. The hillside now overlaps a fixed mainland from Z −5200 to +5200 extending west to X −4800. Its endpoints are beyond the normal 3,500 m camera range from the harbor. The land is finite. Two bays flank the port and the northern headland reaches X −85 at Z 78. The eastern grounds, reverse approach, tow, light, schools and berth retain their coordinates. Sailing behind the old town through the hillside is closed.
- InletMainland supplies the same ordered shore to the terrain, an independent static MeshCollider and swimmer projection. Keep the generated WesternShore.asset. Switching graphics off should leave the boundary intact. Run FixedShoreAndPracticeReturn for the new collider count and disabled-scenery ray. Steer and swim along the new faces at both ends of town, including the joins near (−46, −158) and (−97, −61). Test swell, two clients, reconnect and recovery. No edits to water physics, saves or networking. All peers should use the same build.
- Compare from (133, 96, 34) looking at (−66, 15, −83), then at the helm heading south near (10, 2.43, 31) looking to starboard. Verify the ridge remains behind the town through the detail switch. The offline 28-second reel cuts to the revised world at 3 seconds and to the helm at 15. Water, light, sound and camera travel are review effects. Unity GPU and collision checks were pending.
- All 95 portable cases and their diagnostics matched the prior branch output. WetBoundary now also tests the mainland bends, joins, caps and dry footprint. The mesh harness verified all 64 control points, identical ground vertices in both detail levels and 98 cross-sections one metre apart behind the former edge. Minimum sampled ground elevation was 1.02 m above still water. The core and art compiled against .NET Standard 2.1. The 256-day encounter and simulated network results below were unchanged.
- At 8b71737 the geometry was 111 parts, 373,617 triangles and 1,827 atlas colors. Reduced meshes save 221,386 triangles before culling. During offline rendering the 12,000-sample pose benchmarks measured median and p95 of 6.02 and 9.81 µs at the quay, 9.63 and 10.58 µs on the grounds, zero measured allocations. Use the 0.9.9 performance card on main for Unity measurements, including shadows at the quay.

## Waterfront revision

**Regenerate Sea Trial after pulling 9c3919c.** The generated motion indices and the part order have changed. Do not open an older generated scene in Play Mode. No edits to ocean physics, Tin Minnow, marker positions, the shore contact model, networking or fish handling are required for this revision.

- Approach the north face at (−50, 3.6, −20) looking toward (−65, 9, −66). The hillside rises behind five tide houses, with an open pot landing between them. Find the white steeple, water tank, mixed hardwoods, firs and the green hull of Moss. Check the far mesh transition at 165 m and Low Detail. The spaces under the timber braces stay inside the solid coast. They are not navigable passages.
- At (−11.97, 2.21, −92.05) watch Sol weigh the blue tote. At (−10.52, 2.04, −82.98) follow Mac's alternating pulls to the coil. Both rigs use planted boots with two segments per limb. Scrub 13.4 s for a complete scale cycle and 3.85 s for a pair of pulls. Check clips against the roller bed, incoming shutter, hands, deck edges and ropes from both sides. The scale, ice and line are scenery. There is no economic event or physics tether.
- At 1,150 seconds check porch lamps, the lit sash windows and the sagging string of lights along the timber walk. Verify intensity and visibility in HDRP fog. The 50 s review reel cuts from the previous bank to the revised bank at 3 s, moves to Sol at 13 s and Mac at 26 s, then shows Moss at 32 s and the late shift at 38 s. The opening uses the previous branch export, not the original prototype. Water, light, camera and sound are offline stand-ins. The final mesh cleanup drops 256 zero-area or near-zero-area cap triangles and stabilizes the distant foundations.

## Run the scene

1. Back up project edits and company slots. Follow [Windows setup](../README.md#first-launch-on-windows) for a fresh Unity 6000.0 LTS HDRP 17 project. For an existing project replace the imported Assets/Minnow source with this complete branch including metadata. Keep the generated folder and its GUIDs. Resolve package imports first.
2. Run **Minnow → 1 Generate and open Sea Trial** twice. Confirm one Gull Inlet world root at identity, eight shore colliders, one company buyer with the original fender, four berth lamps and one set of rigs. Check the Console and verify that the generated Inlet folder reuses the two materials, texture and mesh GUIDs. Nothing requires manual scene wiring.
3. Run Edit Mode and Play Mode including FixedShoreAndPracticeReturn and NativeDisplacementContactAndCut. Save XML, Editor.log and graphics settings. Build once with **Minnow → 2 Build Windows test player**. Distribute that exact build to every tester. Protocol 15 and CFY4 stay unchanged. Older peers lack the shore constraints.
4. Host practice starts by the real schools. The village remains visible. The landing and its people follow the company quay and disappear on tow. In a company, look left before sailing, leave north and return between the original markers below the docking limit. Use M and hold H. Check one settlement and one payroll following immediate sale, late tow, flood, wipe, skip, failed write with retry, guest reconnect and unsigned reload. Compare both screens during out-of-order reports and snapshots. Follow [Full Loop](FullLoop.md) and [Recovery](Recovery.md).

## What to look for

Coordinates use Unity world metres in X, Z. The original boat-following 17-shape ring is gone. All land remains fixed. The 93 m run to the first schools still has no forced channel, route gate or wave shelter.

| Feature | Position | Cue |
| --- | --- | --- |
| Co-op | −16.8, −96 | Teal roof, stencil, blue totes, yellow hand, line tender and ochre boom. The berth remains at 0, −96 with half extents 8 and 12. |
| Net Loft Row | West of −30, −96 | Hillside houses, poles and tank at −54, −104. The green neighbor is at −27.85, −71. |
| Needle Point | −36, −47 | Tapered white light, dark gallery, six-second pulse and red keeper's house. Starboard coming home. |
| The Sisters | 30, −55 and 45, −42 | Unequal leaning stacks with pale waterlines. Port coming home. |
| Kettle Cove | 58, −16 | Seal ledge and hauled skiff on the western lip of the eastern island. |
| Active feeding | Near ±13, −3 and later 13, 42 | Existing diving flock and foam remain exclusive fishing cues. The practice buoy remains at 6, −12. |

Nate approved solid hull and swimmer edges without damage or grounding mechanics. InletShore defines the same radii and retaining walls used for hull colliders and the swimmer projection. The original quay only applies in company play. Watch uses it for swimmers, floating and attached rescue lines. SeaTrial predicts the same swimmer clearance. Coast contact uses the existing hull rigidbody. No new forces, landing, vehicle, save, RPC or gear rules. The green boat stays at its own mooring with limited heave and a late unloading motion. There is no traffic lane safe for every approach. No new island navigation AI or pathfinding for lines around distant rocks. Test pinch points, cast clipping, a ring landing behind an obstruction and escape from the hull at a wall. Airborne gear still follows existing trajectories.

At the pier the host tick advances shifts even with the trip clock stopped. At sea the public PortCodec report carries Receipt.Seed. PortSync checks the revision against Snapshot.BookRevision before using it. Elapsed seconds derive from DayClock with at most 40 ms of visual lead. Practice uses Hold.Clock and seed 8. Crossings use independent integer choices in seven slots. No state advances on culling. Vessel position, velocity, throttle, active school offsets, disturbance, lines, swimmers and rescue targets affect display only. Weather closes the shutter, changes the line tender’s stance and suppresses crossings. The existing HDRP fog and sky remain authoritative. Late lamps and stack depletion add shift cues without adding a solar clock.

Apart from the credited Quaternius foliage, the environmental meshes and motions are authored in C# in Editor/InletArt and Core/Inlet*. The supplied village, vessel and commercial handling references and GDD Revision 3 informed the shapes, wardrobe and palette. No reference photos or purchased assets are embedded. InletBuilder bakes a shared grain atlas and two HDRP materials, and a third for the land, see [Land-Materials.md](Land-Materials.md). InletView reuses renderers, water heights and four spatial audio sources. InletView.OnCue exposes shutter, breath, blow and halyard positions for 0.9.8. Review levels alongside radio, bite, distress and the buyer bell.

## Local review and capture

Select the world root in Play Mode. Use the Game view alongside Scene view to inspect transforms. Scenery hides visual parts and sound only. Low Detail retains landmarks and encounter timing, removes small details, selects reduced coast meshes and caps updates at 20 Hz. ActivePieces, Queries and FailedQueries are runtime properties for inspection. Development controls are compiled only for the Editor and development players.

- With no connection, enable Scrub and Preview Station. Pick Quay, Departure, Kettle, Crossing, Whale or Home. Route moves the departure and return eye. This lets the art team study the route without moving a live boat. The title UI can remain in Game view. Use the Scene view or capture from the camera for clean frames.
- Seconds controls local elapsed time and worker phase. Use 0–13 for the tote, 900–1150 for yard lights. Seed 8 with Force None starts a natural northern passage at 54 s. Try 57–86 s looking north from Z 67. Force Porpoises or Whale and scrub Encounter Seconds from 0–36. The whale blows near 6–9. For the cove clear Force, select Seal Dive and use 5–13. Birds and fry are resident. Clear all preview switches before a real run. Scrubbing never writes or pauses a live company.
- Match berth eye (7,4,−87) looking at (−15,3.15,−96), helm (0,2.43,−93.43) looking north at 78° vertical, port rail (−1.4,2.43,−99) looking west, waterline (−4,.27,−100) looking at (−14,1,−92), outer helm (13,2.43,39.43) looking toward (−7,2,−66). Record the uncut helm run, a close lift and release, cove dive, both guest and host bearings on a crossing, and the return. Only stage the whale after an ordinary day.
- The earlier 76 s film is an offline reconstruction. It uses the generated environment meshes and motion, exported main hull and an approximate original berth and ridge field. Film water, sky, sound, sunset, boat path and cameras are independent review effects. The pod uses seed 8. The whale is forced. The matched stills include the final retaining-wall rocks and raised shutter adjustment made after the film. Neither artifact substitutes for capture of HDRP, the fishing HUD or an actual crew.

## Earlier waterfront benchmark

Reproduce with .NET 8 in the repository root.

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Inlet
```

- Baseline 90 core scenarios passed. Final 95 passed. The prior output matched exactly after removing the five new PASS lines. This includes 144 bait transfers and landings, 180 recovery timelines with 90 mid-tow joins, all five storm contracts, 864 reduced sea runs and moving rescues and ladder cycles at two, four and six crew. New scenarios exercise reverse and recovery clearances, active schools, swimmer contact with and without the buyer, shared seed delivery, spacing, pause, return, reset, weather, rejoin, and 12 paired 960-tick fishing and danger comparisons with and without pose sampling.
- At 10 Hz across 256 simulated 21-minute days using the seeded 45-second squall and a fixed observation hull, 642 pod passages and 27 whale passages reached surface contact. Thirteen days had neither. Longest gap was a full 1,260 seconds. There were 13,724 near-channel seal surface onsets and 11,898 cove surface onsets under the bench thresholds. Seven gulls, one cormorant, two resting seals and a 22-fish group are resident assets with distance and visibility rules. Counts measure available events, not player recognition.
- A synthetic 25 Hz snapshot model used 50 ms downstream plus jitter for a nominal 100 ms RTT, 2% random loss and a forced ten-second gap in a known crossing. Two crew yielded 1,300 equal same-time observations, 11 drops, one rejoin and up to 0.275 m of position lag. Six yielded 6,500, 64 drops, five rejoins and 0.320 m. This compares the schedule against itself at shared time and measures lag against current time. It does not run NGO, transport or the Unity camera.
- The core and InletArt sources built for .NET Standard 2.1 with zero warnings and errors. This pass reproduced all 95 portable scenarios and the additional diagnostics from c629bcd with byte-identical output. CrewChecks samples 60 seconds at 120 Hz inclusive. Maximum joint and grip error was 0.0000002 m, longest arm segment 0.353 m and longest leg segment 0.399 m. The largest step between hand samples was 0.0098 m. The bench also compares the actual foundation vertices of the upper lane across both detail levels.
- Geometry changed from 78 pieces and 105,844 triangles to 108 pieces and 326,357 triangles. The two detail levels share 1,780 atlas entries. Reduced meshes save 204,781 triangles before visibility culling. Check GPU and shadow costs at the co-op before release. The increased triangle count is a rendering risk. The CPU harness ran on Linux AMD EPYC 9V74 with .NET 8 Release, 4,000 warm-ups and 12,000 evaluations per location during offline rendering. Both samples reported zero managed bytes allocated in the timed kernel.

| Portable pose evaluation | Median | p95 | Peak visible parts | Peak water groups |
| --- | ---: | ---: | ---: | ---: |
| Quay | 9.19 µs | 13.74 µs | 95 | 4 |
| Grounds | 6.21 µs | 6.35 µs | 100 | 5 |

The harness includes pose math and approximate visibility. It excludes renderer submission, Unity transforms and native wave queries. The runtime caps shared display samples at seven per update and slows distant queries. Measure actual draws, queries and frame times separately.

### Windscreen

Tools/Inlet/Sightlines.py tests five evenly spaced heights per anchor against exported non-glass vessel triangles. Standard eye height 1.63 m over a deck at 0.80 m. The first trial near stack at 31, −51 cleared 1/5 from the berth. Moving it to 30, −55 cleared 5/5. The isolated 0.9.5 export at 4606ba1 gave identical counts at 1.47, 1.63 and 1.81 m to the base export for each corresponding ray. These figures exclude waves, terrain overlap, HUD and the camera crop.

| Hull and heading | Tower | Near stack | Far stack |
| --- | ---: | ---: | ---: |
| Berth north | 5 | 5 | 5 |
| West school south | 4 | 5 | 0 |
| East school south | 5 | 5 | 4 |
| Outer school south | 5 | 5 | 5 |
| Offset 22, 13 south | 5 | 5 | 3 |

The far stack aligns with the window post from the western school on a due-south heading. Confirm the reveal when turning onto the berth bearing. Do not move helm hardware to compensate.

### Unity acceptance still required

Unity Editor, Windows builds, live multiplayer and human blind trials were unavailable on this Linux worker. No Unity frame-rate or visual pass is claimed.

1. Run **Minnow → 3 Profile three seas (solo host)** on matching base and branch builds. Capture 1920×1080 on identical quality and hardware at the quay and offshore with scenery on, off and Low Detail. Warm up 90 frames, then collect at least 300 per condition. Record CPU and GPU median/p95, batches, shadows, GC, peak pieces, DisplaySamples, DisplayMisses and gameplay samples. Check for shader stripping, mesh seams, shutter clearance, floating contact rings, light intensity, seal transitions, rigging stretch, door motion, culling and weather cuts in calm, swell and storm. Verify the submerged view and the real hull edge from every side.
2. Use [the proxy procedure](Testing.md#100-ms-and-2-link) with two and six people. Compare phase and bearing from the helm and rail, rejoin mid-pod and mid-tow, play the controls and settlement cases above and repeat a wet rescue at the wall. Capture the first failure and both logs. Confirm warnings remain audible and genuine feeding birds remain legible.
3. For the blind trial show a new skipper one clear outbound run. Start the return off-axis. Ask them to point home and name two cues without a waypoint. Ask the deckhand which flock means fish. Log wrong turns, time, false calls and spontaneous animal callouts. Repeat in moderate swell. Verify in fog that the existing instruments and berth lamps still work.

## Integration ownership

For 0.9.9 preserve the one TrialBuilder binding, replace only the old shed in BoatBuilder.Harbor and remove only the old coast creation and translation in BoatBuilder.Inlet and FishView. Keep every new 0.9.2 tackle binding and 0.9.5 tray, gauge and lid change. SeaTrial.cs adds the component, display call, offline camera and swimmer projection. Core/Watch.cs adds the company quay flag and water boundary checks. Preserve 0.9.3 motion, 0.9.4 calls and 0.9.6 interactions when combining those files. Append all sibling cases in Tests/Scenarios.cs. Keep the generated scene out of version control. Ocean.DisplayHeight and existing weather state are read only. No edits to ocean shaders, wake, player camera during play, Tin Minnow fittings, HUD, save or packet layouts.

## Rebuild the offline film

Use a clean temporary directory outside the repository. The offline scripts use Python 3 with NumPy, SciPy, Pillow, ModernGL and EGL, DM Sans and FFmpeg with libass and x264. The runtime has none of those dependencies.

```sh
out=$(mktemp -d)
dotnet run -c Release --project Tools/Loft -- "$out/boat.json"
dotnet run -c Release --project Tools/Inlet -- "$out"
python3 Tools/Inlet/Sightlines.py "$out/boat.json"
cp Tools/Inlet/*.py Tools/Inlet/finish.sh "$out/"
cp Assets/Minnow/Art/Inlet*.bytes "$out/"
cd "$out"
python3 movie.py 0 38
python3 movie.py 38 76
python3 mix.py
python3 captions.py
bash finish.sh
```

## Rebuild the 50-second comparison

The previous scene export comes from the unmodified environment branch at c629bcd. The current renderer accepts both formats. Use a temporary folder and run from the repository root.

```sh
out=$(mktemp -d)
mkdir -p "$out/base"
git archive c629bcd -- Assets/Minnow Tools/Inlet | tar -x -C "$out/base"
dotnet run -c Release --project "$out/base/Tools/Inlet" -- "$out/old"
dotnet run -c Release --project Tools/Loft -- "$out/boat.json"
dotnet run -c Release --project Tools/Inlet -- "$out" --village
cp Tools/Inlet/*.py Tools/Inlet/finish-village.sh "$out/"
cp Assets/Minnow/Art/Inlet*.bytes "$out/"
cd "$out"
export VILLAGE=1 W=1280
INLET_DATA=old/scene.bin python3 movie.py 0 3
python3 movie.py 3 13
python3 movie.py 13 32
python3 movie.py 32 50
bash finish-village.sh
```

## Rebuild the mainland comparison

Use the same dependencies as the earlier reels. Run from the repository root with the previous revision available locally.

```sh
out=$(mktemp -d)
mkdir -p "$out/base"
git archive 1705bd1 -- Assets/Minnow Tools/Inlet | tar -x -C "$out/base"
dotnet run -c Release --project "$out/base/Tools/Inlet" -- "$out/old" --village
dotnet run -c Release --project Tools/Loft -- "$out/boat.json"
dotnet run -c Release --project Tools/Inlet -- "$out" --village
cp Tools/Inlet/*.py Tools/Inlet/finish-coast.sh "$out/"
cp Assets/Minnow/Art/Inlet*.bytes "$out/"
cd "$out"
export VILLAGE=coast W=960
INLET_DATA=old/scene.bin python3 movie.py 0 3
python3 movie.py 3 15
python3 movie.py 15 28
bash finish-coast.sh
```

## Rebuild the helm preview

Use the same offline dependencies as above. The isolated export of integration commit 60e148b supplies the actual helm geometry and audio clips. Only the temporary copy of the neutral gauge fixture changes for the steady cruise reading. Preserve [the recording credits](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/60e148b/Docs/Gull-Audio-Credits.md) for Kinoton and mycompasstv. Run from the checkout root with both commits available.

```sh
out=$(mktemp -d)
mkdir -p "$out/main"
git archive 60e148b -- Assets/Minnow/Core Assets/Minnow/Editor Assets/Minnow/Art/Marine.bytes Assets/Minnow/Resources/DeckAudio Assets/Minnow/Audio/Gulls Tools/Loft | tar -x -C "$out/main"
sed -i 's/Harbor.Berth,Quaternion.Identity,new Vector3(1.2f,0,0)/new Vector3(-66,.8f,133),Quaternion.CreateFromAxisAngle(Vector3.UnitY,MathF.PI),new Vector3(0,0,-6.1f)/;s/0,0,new Instruments{Heat=36}/.72f,0,new Instruments{Heat=36}/' "$out/main/Tools/Loft/Program.cs"
(cd "$out/main" && dotnet run -c Release --project Tools/Loft -- ../boat.json)
dotnet run -c Release --project Tools/Inlet -- "$out" --village --lod
tools="$PWD/Tools/Inlet"
cd "$out"
export VILLAGE=pilot W=1280
python3 "$tools/movie.py" 0 13
python3 "$tools/movie.py" 13 26
python3 "$tools/movie.py" 26 36
python3 "$tools/pilot_mix.py" main --sun
bash "$tools/finish-foliage.sh"
```

To compare with the previous forest, export b50372c using its own Tools/Inlet with --village --lod into a separate directory. Point INLET_DATA at that directory’s scene.bin. Keep the same boat, lens and route. The earlier export uses its fixed light. The new export supplies forest.bin and sun.bin.
