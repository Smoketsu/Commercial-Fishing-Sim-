# Northbound A2 · R6

Commercial Fishing Simulator · Milestone 2.1 · 34 × 9 m · Six berths

## Restore the GLB files

Run `python Unpack.py` here with Python 3.10 or newer. It reconstructs both models from the compressed parts under Models and verifies each file. See the [Unity review request](../../../Docs/Northbound/R6/README.md).

## Choose a model

Open Northbound-A2-R6.glb for the whole vessel. The six meshes prefixed “Crew - ” are reference figures. Hide them when using player characters. Use Northbound-A2-R6-Exterior.glb by itself for distant views. Its origin matches the full model. It omits interior fittings and has a lower resolution for selected surface maps. Decide the actual switch distance after profiling.

Both models embed their own textures. This is an art handoff. It does not install a prefab, modify a scene or implement controls, collisions, water or multiplayer.

## Where the geometry went

| Export | Triangles R5 → R6 | Vertices R5 → R6 | glTF primitives R5 → R6 |
|---|---:|---:|---:|
| Full | 478,019 → 369,474 | 1,113,112 → 744,606 | 199 → 204 |
| Exterior | 144,197 → 125,737 | 298,789 → 269,387 | 84 → 87 |

- A single shared material covers 124 panels on the full ship. A pair of 512 × 512 color and tangent-space normal maps replaces 504 grate bars, 384 box ribs and 28 louver slats. The same surfaces now carry highlights and shading at lower geometric cost. At grazing angles the ribs and vents have less parallax. The backing plates and frames remain modeled.
- The six portable props account for 50,268 fewer triangles. The engine room saves 44,125 including its grated drains. Hull rings and fenders save 5,752 on the close model. The projected edges of the remaining bolts, pipework, gauges and controls retain geometry. The existing plate welds keep the R5 finish.
- The boots intersected a bunk drawer and frame. They now stand beside the starboard lockers at approximately 4.47 m forward and 0.82 m starboard. Check the locker swing and access under roll when animating those doors.
- The ship's R5 markings, dials, crew layout, equipment stations and machinery controls are retained. See Geometry.csv and Geometry-Exterior.csv for individual mesh costs and metrics.json for complete export totals.

## Unity review

1. Import each GLB through a glTF 2.0 importer that supports vertex colors, tangent-space normals and embedded textures. Preserve COLOR_0 multiplied by base color and check the bridge glass. Use one shared instance of “Northbound | Grates and relief” across affected renderers. The extra five primitives on the close model let each area retain its own mesh for culling. Check actual batches and frame time with a frame capture.
2. Keep Surface-Color.png in sRGB. Import Surface-Normal.png as a normal map with linear sampling and glTF tangent orientation. Use retained tangents and mipmaps. If assigning manually, verify the raised edges with a light from both sides. The rows of the sheet, from the top, are machinery and passage grates, blue bins, forecastle boxes and the vent. The lower right cell is unused. Markings.png stays at 2048 × 2048. Placement.csv describes the R5 lettering sheet, with pixel origins at its upper left. External PNG edits must be reassigned or re-embedded to update a model.
3. The origin is the transom center at main deck height. F runs forward, S starboard, U upward in meters. The GLBs use (S, U, −F). Intended Unity coordinates are (S, U, F). Check the importer before any extra reflection. ReviewCameras.json gives local eye and target positions for seven review angles, including a crouched view at the lockers. Use 16:9 and the indicated horizontal field of view. For a vertical field use twice the arctangent of tan(horizontal / 2) divided by the aspect ratio.
4. Repeat the checks with texture streaming and compression enabled. Look at oblique vents, grates near the well, tool outlines, instrument markings, bright and dim light, and distant chain and fender silhouettes. Compare draw calls, CPU and GPU frame times, and memory under matching conditions. Lower triangle counts alone do not establish a frame rate improvement.
5. Use simplified collisions and check the lower turn and aft cabin exit carrying a tote, first level and then under roll with all six players. The static tote margins are only 12 mm and 17 mm there. At the starboard window the table still hides the low target. The port window loses the buoy and latch. These obstructions match R5.

## Reproduce the checks

Run python Verify.py, python RouteCheck.py and python SightCheck.py with Python 3.10+ and NumPy. Verify checks the exports, per-mesh counts, atlas bytes, UV range, tangent orthogonality and boot placement. The layout tests use the full ship, ten sampled paths with separate 0.28 m crew and 0.43 m tote radii, and six static eye positions. They exclude dynamic loads and moving crew. Read Clearance.csv, Sightlines.csv and Stations.json for detail.

Both exports opened in Blender 4.3.2 and passed glTF Validator with zero errors and warnings. The comparison uses matching Cycles renders with temporary inspection lights, reference figures hidden and Open Image Denoise. Lighting and cameras are for review only. The Unity import and player tests remain outstanding.

## Sources

R5 provided the ship and free asset kit. Asset-Inventory.csv lists the Poly Haven CC0 sources and artists. Earlier weathering uses Rusty Metal Sheet by Amal Kumar and Metal Plate by Rob Tuytel. The lettering uses Barlow Condensed Bold. R6 surface maps follow the dimensions of the earlier modeled parts. Mesh simplification used meshoptimizer 1.3.0.
