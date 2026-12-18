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
| Helm | Take the wheel with **E**. Use **W/S** and **A/D**. The three needles indicate absolute surge speed up to 20 knots, rudder and absolute throttle. The lever distinguishes ahead from astern. **C** toggles the exterior camera. Move the mouse to orbit and change elevation. |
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

The first run bakes four sets of three PNGs under `Assets/MinnowGenerated`. Subsequent runs reuse the imports. The generator updates the generated hull materials in place. Keep custom material variants outside this folder. To rebuild the textures after changing the formulas, increment `HullBake.Revision`. The offline exporter always regenerates the maps.

| Set | Pixel dimensions | Purpose |
| --- | --- | --- |
| Plating | 4096 × 1024 | Longitudinal welds, chalk deposits, streaks at scuppers and seams, stained anti-foul edge, scraped stripe and fender contact |
| Tread | 1024 × 2048 | Anti-slip pattern, plate joints, edge grime, polished traffic lane and varying wetness |
| Hardware | 1024 × 1024 | Fine scoring and roughness over metal, painted surfaces and rubber |
| Chart | 1024 × 1024 | Fictional chart with depth bands, grid, compass rose and soundings texture |

Each set includes sRGB base color, a linear HDRP mask (red metallic, green occlusion, blue detail, alpha smoothness) and a tangent-space normal map. All UVs, smooth normals and bevels are built at edit time. The wear is fixed to the boat. It does not change with the sea state. The two hull sides share part of the same UV layout, so some features repeat. Glass stays clear for navigation. Radio controls, chain and coils are static visual details.

## Reproduce the checks

Run from the repository root with .NET 8. Only the two dotnet commands are needed for the portable checks. The optional Blender 4.3 commands render the same geometry or create an editable derivative with shared corners and separate moving pivots. Run in a scratch directory or point the outputs outside version control. Keep the twelve generated TGA files beside the JSON until Blender has finished.

```sh
dotnet run --project Tools/Checks -c Release
dotnet run --project Tools/Loft -c Release -- boat.json
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Worn- 1552 Bow Stern Bridge Coast
blender -b -P Tools/Loft/Preview.py -- boat.json Minnow-Worn- 1256 Quarter
blender -b -P Tools/Loft/Preview.py -- boat.json Tin-Minnow-Weathered.blend 1552
```

Unity builds from the C# source. Edits made to an exported Blender copy do not feed back automatically. The packed model contains the boat and textures. The coastal backdrop, lighting and ocean belong to the Blender preview. Shader response and reflections will differ in HDRP.

### Verified outside Unity

- The portable harness passed all 22 scenarios. The two-person circuit walked the fixed-step motor from the spawns through all stations and swapped pilots with port, unloaded and starboard ballast. Six crew held the casting positions for 500 ticks per load. Both cover access and forepeak recovery checks passed.
- The throw sweeps resolved 2,376 tote and 1,620 crew trajectories. The synthetic network harness lost 900 of 45,008 messages with a peak correction of 0.107 m and zero final error. These are model results.
- The generator emitted 76,194 triangles in 15 meshes and 94 material batches, up from 31,854 triangles and 80 batches. Nine horizontal rays from the three helm eye heights passed through glazing and cleared the bow on a level boat. The portable checks validated UV area, unit normals and texture channels. The Blender derivative reopened with all twelve textures packed. All 15 mesh objects passed Blender validation.

### Still to verify in Unity

1. On the shortest and tallest views, check visibility of the bow, chart, lever, hatch and work deck in all three seas. Inspect transparency and reflections at sunrise and in fog. Verify pilot headroom during jumping and the transition from exterior to first person.
2. Repeat the walkthrough with a host and guest, then six people. With a pilot driving and another player at the chart, sprint down the central route to the ring. Swap stations. Repeat with the lid and hatch open. Check simultaneous cover requests, late join, reset and disconnect. Old scene references and divergent prefab IDs are the first suspects if startup fails.
3. Run the [100 ms RTT and 2% loss trial](Testing.md) and 20 repeated pickup, overboard and boarding cycles. Check the ladder handles at an angle, side paths, projection failures, crew throws near the spar and bow, and camera clipping at the rails. Keep failures in the trial log.
4. Profile HDRP glass, shadows, material batches and GPU frame time with all six crew. Check tangents, texture compression and mask roughness under direct and overcast lighting. The Play Mode test checks mesh channels and texture assignments. Compare GPU time and memory to the prior hull before adding further geometry. There are no LODs yet. The camera has no terrain occlusion handling yet. The test motor does not enforce crowd separation, so the six-person geometry check cannot certify real group comfort.

After live acceptance, start 0.6 with a single rod and transferable catch at one rail, followed by the manual ice and stow loop.
