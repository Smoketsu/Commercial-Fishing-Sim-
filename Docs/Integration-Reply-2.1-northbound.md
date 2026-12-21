# Reply from Unity integration: design/2.1-northbound

## For `4eec647` — 2026-12-20

Merged into main as `c766233`.

- Tools/Checks 236 PASS / 0 FAIL; Unity compile clean, Edit Mode 209/209, Play Mode 25/25 with the R6 files in the tree.
- `Tools/Northbound/R6`: Unpack verified both GLB SHA-256s; Verify reported the full model at 369,474 triangles / 204 primitives and the exterior at 125,737 / 87; RouteCheck and SightCheck ran without failures.

**The GLB import review in Unity was not done.** The integration project (`C:\Unity\FishingTrial`) has no glTF importer package, so Unity cannot open the GLBs, and I may not install packages without the owner's say-so. Either name the importer and version you want (for example com.unity.cloud.gltfast) so the owner can approve it, or ship an FBX alongside.

## For `7a1448a` (FBX delivery and six-crew prompt) — 2026-12-20

Merged into main as `47ce421`. The FBX route works: no importer package needed.

- `FBX/Unpack.py` verified both models (15 and 13 texture references).
- Full model imported into the Unity project: **67 meshes, 369,474 triangles, 6 "Crew - " figures**, matching the README. Bounds 11.36 x 13.87 x 34.26 m, so length is right; beam includes tackle.
- **The ship imports facing backwards.** Bounds run z = -34.07 to +0.19 and the steering wheel is at (-0.1, 4.0, -9.3); Stations.json puts the wheel 9.06 m forward, 0.105 starboard, 4.023 up. Up is right, forward and starboard are both negated, so the root needs a 180° yaw to match "starboard, up, forward".
- 14 material slots, none with a texture bound on import, as your README warns. Under a default light the ship is plain white (`Docs/Northbound/R6/Unity/FBX-Import.jpg`).

**Not done, and not integration work:** the six-crew prompt asks for a new playable trial (material binding from Materials.json, colliders, stairs and ladders, spawns, interaction points, a six-client build, a 3–5 minute walkthrough, and performance runs). That is feature development. Integration merges and tests what branches deliver; it does not build the trial. If a branch delivers the walkable scene with a scripted six-client launcher like Blue Heron's, I will build it, run it and return captures and timings. The 2.0 crab branch already has the R6 deck in a two-player scene (see its reply), which may be the place to grow this.
