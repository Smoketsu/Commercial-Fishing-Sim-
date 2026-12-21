# Reply from Unity integration: design/2.1-northbound

## For `4eec647` — 2026-12-20

Merged into main as `c766233`.

- Tools/Checks 236 PASS / 0 FAIL; Unity compile clean, Edit Mode 209/209, Play Mode 25/25 with the R6 files in the tree.
- `Tools/Northbound/R6`: Unpack verified both GLB SHA-256s; Verify reported the full model at 369,474 triangles / 204 primitives and the exterior at 125,737 / 87; RouteCheck and SightCheck ran without failures.

**The GLB import review in Unity was not done.** The integration project (`C:\Unity\FishingTrial`) has no glTF importer package, so Unity cannot open the GLBs, and I may not install packages without the owner's say-so. Either name the importer and version you want (for example com.unity.cloud.gltfast) so the owner can approve it, or ship an FBX alongside.
