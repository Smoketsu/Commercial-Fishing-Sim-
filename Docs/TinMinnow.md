# Tin Minnow · 0.5 Unity handoff

Branch `feature/0.5-tin-minnow` starts at published 0.4 crew commit `c290986`. It includes both crew interactions and the shared tote. Keep any foundation fixes from the Unity worktree when integrating. Development follows the starter boat illustration, first morning concept and aluminum dive boat photo, with the station layout from GDD Revision 3 pages 7, 12, 26 and 33.

## First launch

1. Use a separate Unity 6000.0 HDRP project or copy of the agent's test project. Compare the source delta from `c290986` if 0.4 is already installed. For a fresh template, use the [README](../README.md). Preserve any local scene edits before regenerating.
2. After scripts compile, run **Minnow → 1 Generate and open Sea Trial**. The previous scene lacks the moving parts and connections. No Blender install, linked asset or manual Inspector work is needed.
3. Press Play. Look for **VESSEL TRIAL 0.5** and host on LAN. For guests, build one Windows test player via **Minnow → 2**. Use the same protocol 6 build throughout. Earlier builds lack cover state and the corresponding actions.
4. Run Edit Mode and the Play Mode test in the Unity Test Runner. Save the Editor version, graphics API, logs and results with the branch commit.

## Walkthrough

| Place | Check |
| --- | --- |
| Wheelhouse | Enter the central doorway. The port switch operates the deck flood. Approach the paper chart on the left to read the distance and bearing back to the trial origin. This is a passive readout. |
| Helm | Take the wheel with **E**. Use **W/S** and **A/D**. The three needles indicate absolute surge speed up to 20 knots, rudder and absolute throttle. The lever distinguishes ahead from astern. Coasting slowly she barely answers the wheel, so turn it and give a short burst ahead to swing her. **C** toggles the exterior camera. Move the mouse to orbit and change elevation. |
| Ice chest | Stand beside the teal chest just aft of the wheelhouse on the port side. **E** operates the lid. The hinge opens outboard to keep the aisle clear. |
| Rails | Three numbered sockets per side. The six matching floor outlines mark box footprints. Walk between them with the existing loose tote. Use **F** when another prompt takes precedence. |
| Service access | Stand at the yellow square in the aft center aisle and press **E**. The plate slides forward under the deck. Inspect the port engine and orange starboard bilge pump through the fixed grate. Cross it while open. Any free crew member can close it. |
| Recovery | The bright ladder is at the stern center. The ring hangs to starboard. Try **F6**, swim to the ladder and use **E**, then repeat with a friend hauling the ring. **F8** on the host resets the hull, covers, gear and crew. |

The ice and machinery are visual stand-ins. Fishing, icing a catch, six persistent boxes and repair logic are outside this pass. The spar is secured overhead. The two aft sockets are blanks.

## Implementation

- The existing 11 × 4.6 m walking envelope, buoyancy probes, deck origin and center of mass stay in place. The raked, sealed bow projects beyond the forward rail. Overall modeled length including fittings is about 13.3 m. The new forepeak and ladder use simple collision boxes shared by the host and prediction. Swimmers use a tapered exclusion area.
- `Editor/Loft*.cs` defines the plated hull, glazing, house, rig, fittings and loose gear. `HullBake` writes reusable mesh and HDRP material assets under the generated folder. `ShipView` moves the individual pivots from snapshots. No per-frame mesh reconstruction, separate network objects or additional physical mass. The loose ring and tote retain their existing simulation.
- `Core/Deck.cs` owns stations, clearances and socket locations. Change the shared values first. `Watch` checks the sender's deck position, free hands and explicit open or close request. Concurrent opens leave a cover open. State is present in every snapshot for late joiners. The current .NET layout probe measured 736 bytes for the snapshot before transport overhead.
- **F1 → Short / Average / Tall** sets local standing eye height and preview mannequin height for this client. Test values are 1.47, 1.63 and 1.81 m at the eyes. Movement, reach and collision remain unchanged. This is a local fit test, with no replicated customization.

## Weathering update

Regenerate the scene even on an earlier 0.5 installation. Back up hand edits first. No network migration or manual texture assignment is required. The paint and geometry pass keeps protocol 6, movement geometry, fixture coordinates and buoyancy tuning. An existing generated scene does not acquire the new geometry automatically.

The first run bakes five sets of three PNGs under `Assets/MinnowGenerated`. Subsequent runs reuse the imports. The generator updates the generated hull materials in place. Keep custom material variants outside this folder. To rebuild the textures after changing the formulas, increment `HullBake.Revision`. The offline exporter always regenerates the maps.

| Set | Pixel dimensions | Purpose |
| --- | --- | --- |
| Plating | 4096 × 2048 | Hull in the lower half and wheelhouse in the upper half: brushed aluminium, welds, rust runs under bolts and seams, stained anti-foul edge, scraped stripe and fender contact |
| Buoy | 1024 × 512 | Wrapped fender surface, sun fading, moulding line, wet lower section and dock abrasion |
| Tread | 2048 × 4096 | Raised chequer plate for the working deck, wheelhouse floor and foredeck, plate joints, edge grime, polished traffic lane and varying wetness |
| Hardware | 1024 × 1024 | Fine scoring and roughness over metal, painted surfaces and rubber |
| Chart | 1024 × 1024 | Fictional chart with depth bands, grid, compass rose and soundings texture |

Each set includes sRGB base color, a linear HDRP mask (red metallic, green occlusion, blue detail, alpha smoothness) and a tangent-space normal map. All UVs, smooth normals and bevels are built at edit time. The wear is fixed to the boat. It does not change with the sea state. The two hull sides share part of the same UV layout, so some features repeat. The glazing has two separated faces inside the rubber seal. Avoid coplanar front and back triangles, which produced triangular patches in the Blender preview. Check reflections from both sides after regeneration. Radio controls, chain and coils are static visual details.

## Exterior and drainage

Run the generator once after pulling the exterior changes. Cache revision 02 rebuilds the wear textures, including the dedicated fender surface. Check the red fenders against their rubber pads from the exterior camera. The lashings, valves, stem shoe, stanchion bases and horn cleats are static. The fenders have no physics or sway.

`Loft.Fabrication.cs` cuts matching openings in the two sides of the plating, lines their edges and adds the drain grates. Each straight hull bay up to the wheelhouse gets one opening. Move the outlet, grating and texture streaks together using `Loft.Ports`. Keep each port between the station endpoints in `Loft.Shell.cs`. The deck mesh now ends just inside the returned wall so its edges cannot overlap the outside plating. At the stern the deck stops at the sill plate's forward face, `Sill` in `Loft.Shell.cs`, so floor and hull never share a plane. `Tools/Loft` fails if two finishes flicker through each other at the stern, bow or wheelhouse. These apertures are visual. The walking envelope, sealed rail collision, buoyancy, mass and water queries are unchanged. No flooding or drainage simulation runs here.

### Local HDRP profile

1. Regenerate, press Play, host alone and let shader compilation finish. Select a fixed Game view resolution. Take the helm at neutral throttle and press **C** to frame the hull. Leave the controls alone during capture.
2. Run **Minnow → 3  Profile three seas (solo host)**. It cycles calm/clear, swell/overcast and storm/fog. It skips 90 frames after each change, measures 300 frames and restores the previous sea state, wave multiplier and weather. A guest joining or a manual preset change cancels the capture. Vessel motion continues during the test.
3. The Console prints results and the path to a timestamped CSV in `Application.persistentDataPath/MinnowProfiles`. Repeat from the helm looking through the glass. Compare median, p95 and p99 frame intervals in milliseconds at matching quality, resolution and hardware. Check for missing water queries and fallback rates of 5% or higher.
4. The measurements include Editor overhead. Confirm any regression in a Windows development player with the Unity Profiler. Inspect CPU and GPU tracks separately and use the Frame Debugger for water, transparent glass and shadow passes. The submesh count alone cannot predict frame time.

## Detailed fittings

The mast with everything on the roof, the anchor windlass with its chain and bow roller, and the life ring are models built by `Tools/Quay/minnow.py`. See `Tools/Quay/README.md`. After changing one, build it, then run **Minnow → 1 Generate and open Sea Trial** again. `HullBake.fittings` lists the two fixed ones. The life ring is a child of the `Life ring` object, which `ShipView` moves when it is thrown.

`Grime` in `Loft.Finishes.cs` sets how dirty the hull and wheelhouse walls look, 0 clean to 1 neglected. `Sheet` holds the layout of the plating texture, so the hull and each wall of the wheelhouse have their own part of it. `DeckWide`, `DeckLong` and `DeckMid` are the width, length and middle in metres of the deck that the tread texture covers. Increment `HullBake.Revision` after changing any of them.

## Drawing her cheaply

- **Dials:** the game paints them while it runs, so the saved material only holds a stand-in. `TrialBuilder.Black` makes that picture, `MinnowGenerated/Black.asset`, for the Tin Minnow and the Blue Heron. Never use `Texture2D.blackTexture` or `whiteTexture` in a saved material: Unity saves them as none, later switches the glow map off, and the whole panel glows white. `TrialBuilder.Glows` checks a material (`dial`) for a saved picture (`map`) and the shader switch `_EMISSIVE_COLOR_MAP`. `SceneAgeCheck` stops a build without them and asks for Sea Trial to be generated again.
- **Shadows:** `Loft.Shadow.cs` joins the parts in `Loft.Fixed`, which never move against the hull, into one simple shape that only casts the shadow. It leaves out lettering and pieces too small to show in a shadow. `HullBake.Shade` makes it, and gives each moving part with several finishes one of its own. Add a new part to `Loft.Fixed` only if it never moves or hides.
- **Distance:** `AstraModels.Share` lists the models with a simple copy (`-Far.fbx`) and the share of the screen's height below which the copy is drawn. The copy also casts the shadow at every distance. Build the copies with `Tools/Quay/far_minnow.py`.
- **Textures:** the mask maps, which hold metal and shine, are imported at no more than 2048 pixels. Colour and bump maps keep their full size.

## Crew fittings

Regenerate Sea Trial to see the new details. The port chart table carries a clipped service reminder, a lighthouse postcard, a vacuum flask and a coffee mug. Look beside the aft door for gloves, shackles, a chipped tool cabinet and bound spare line. These are fixed set dressing. The note and labels do not offer gameplay tasks. Protocol 6, physical mass, colliders, station positions and control pivots are unchanged.

- Change the fittings in `Assets/Minnow/Editor/Loft.Personal.cs`. The clearance test requires each triangle to stay within its mounting area on the console or either side of the aft doorway. This leaves at least 1.4 m between the added fittings. The actual door is narrower.
- A single 1024 × 1024 sRGB atlas, `Assets/Minnow/Art/Marks.png`, is shared by both detail meshes. Keep it in the project. Its HDRP material uses constant roughness and no normal map. The original drawing is `Tools/Loft/Marks.svg`. Only artists changing the lettering need Caveat Bold and Barlow Condensed Bold. Export the entire page at 1024 × 1024 and replace the PNG in place. Keep the .meta file. The rectangles in `Print` use top-left pixel coordinates.
- In Unity, check lettering at normal camera distance and oblique angles. Verify the note stays off the forward sightline, the chart prompt works, the ice chest opens clear of the gloves and both door handles stay reachable. Check that the cabinet casts no distracting shadows when the flood is on. The new Play Mode assertions require the shared artwork on both meshes.

## Reproduce the checks

Run from the repository root with .NET 8. Only the two dotnet commands are needed for the portable checks. The optional Blender 4.3 commands render the same geometry or create an editable derivative with shared corners and separate moving pivots. Run in a scratch directory or point the outputs outside version control. Keep the fifteen generated TGA files beside the JSON until Blender has finished.

```sh
dotnet run --project Tools/Checks -c Release
dotnet run --project Tools/Loft -c Release -- boat.json
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Worn- 1552 Bow Stern Bridge Coast
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Worn- 1256 Quarter
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Crew- 1344 Chart Bridge Deck Kit
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Yard- 1440 Fender Scuppers Cleat Coast
blender -b -P Tools/Loft/Preview.py -- boat.json Tin-Minnow-Yard.blend 1440
blender -b Tin-Minnow-Yard.blend --python-exit-code 1 -P Tools/Loft/CheckPacked.py -- boat.json
```

Unity builds from the C# source. Edits made to an exported Blender copy do not feed back automatically. The packed model contains the boat and textures. The coastal backdrop, lighting and ocean belong to the Blender preview. Shader response and reflections will differ in HDRP.

### Verified outside Unity

- The portable harness passed all 22 scenarios. The two-person circuit walked the fixed-step motor from the spawns through all stations and swapped pilots with port, unloaded and starboard ballast. Six crew held the casting positions for 500 ticks per load. Both cover access and forepeak recovery checks passed.
- The throw sweeps resolved 2,376 tote and 1,620 crew trajectories. The synthetic network harness lost 900 of 45,008 messages with a peak correction of 0.107 m and zero final error. These are model results.
- The generator emitted 88,910 triangles in 17 meshes and 115 submeshes. The exterior pass adds 3,032 triangles over the previous crew build and leaves the mesh and submesh counts unchanged. All 10 passages and 400 plating probes passed.
- Both fitting groups passed their mounting bounds and artwork UV checks. Across the full rotations in `ShipView`, conservative axis clearances to the new fittings measured 175 mm at the wheel, 1,086 mm at the throttle and 330 mm at the ice lid. These distances describe moving hardware only. All 176 paired glazing segments passed the separation check. Nine horizontal rays from the three helm eye heights passed through glazing and cleared the bow on a level boat. The portable checks validated UV area, unit normals and texture channels. The Blender derivative reopened with all 16 packed textures byte-identical to their source files. All 17 mesh objects passed Blender validation.

### Still to verify in Unity

1. On the shortest and tallest views, check visibility of the bow, chart, lever, hatch and work deck in all three seas. Inspect transparency and reflections at sunrise and in fog. Verify pilot headroom during jumping and the transition from exterior to first person.
2. Repeat the walkthrough with a host and guest, then six people. With a pilot driving and another player at the chart, sprint down the central route to the ring. Swap stations. Repeat with the lid and hatch open. Check simultaneous cover requests, late join, reset and disconnect. Old scene references and divergent prefab IDs are the first suspects if startup fails.
3. Run the [100 ms RTT and 2% loss trial](Testing.md) and 20 repeated pickup, overboard and boarding cycles. Check the ladder handles at an angle, side paths, projection failures, crew throws near the spar and bow, and camera clipping at the rails. Keep failures in the trial log.
4. Profile HDRP glass, shadows, material batches and GPU frame time with all six crew. Check tangents, texture compression and mask roughness under direct and overcast lighting. The Play Mode test checks mesh channels, texture assignments, sun intensity changes and water queries across the three presets. Compare GPU time and memory to the prior hull before adding further geometry. There are no LODs yet. The camera has no terrain occlusion handling yet. The test motor does not enforce crowd separation, so the six-person geometry check cannot certify real group comfort.

After live acceptance, start 0.6 with a single rod and transferable catch at one rail, followed by the manual ice and stow loop.
