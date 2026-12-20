# Unity test request • Blue Heron B3.3 and Tin Minnow

Branch `review/heron-minnow-markings` builds on `4605514`, the B3.1 revision in the last Unity reply. This includes the B3.2 visual changes and B3.3 lettering pass. The prior Windows pass applies to B3.1 only. Please keep your existing work intact and test in a separate checkout.

## First pass

1. Regenerate both scenes using **Minnow → Blue Heron → Generate and open B3** and **Minnow → 1 Generate and open Sea Trial**. Check the Console and reopen both scenes. Confirm Livery.png imports in sRGB with mipmaps and the two generated tackle palettes are 256 × 128. Rebuild both Windows players.
2. Check Blue Heron from the helm, sorting line and pack station under matching exposure. The previous player captures were dark in these views. Also photograph the hold at close range. Check the five dial faces, sightline through the wheel, crate tallies and barcode orientation on both sides. Move a loaded crate down the chute, stow it, close the gate and release it. Check for flickering and texture bleed while moving.
3. Check Tin Minnow's two hull inscriptions, wheelhouse name, rotating wheel badge, channel 16, deck sockets 1–6, tray lid and six numbered covers. Open the ice lid through its full arc. Confirm the live gauges, gear palette, throw and retrieval still work. The Pier 07 recovery lettering uses the same helper.
4. Repeat the six-seat Windows drill in [the B3.1 instructions](BlueHeron-B31.md). Expected action counts in seat order are `1/2/17/2/8/8`. Return logs for all six and a short in-game clip during active hauling, processing and stowage if possible. Identify scripted seats and any live remote clients separately.

## Measurement and reply

Use the same build settings, camera, resolution, lighting and crate load on both revisions. Compare triangles, draw calls, SetPass calls, texture memory and CPU/GPU frame time after warmup. Note the actual box count. If available use the earlier B3.2 scene to isolate the decal change. A B3.1 comparison includes the larger visual refit as well.

Offline counts for reference, in triangles

| Assembly | Before | Updated |
|---|---:|---:|
| Heron, B3.2 to B3.3 with 48 placed boxes | 183,658 | 173,272 |
| Heron, one of each source template | 161,652 | 160,242 |
| Minnow base, 28 meshes | 100,500 | 93,892 |
| Six separate locker covers and one tray lid | 6,956 | 3,932 |

The two Heron rows count the same change differently. Each crate now has 456 triangles. The offline replay matched 1,951 ticks, with 8 Heron and 19 Loft checks passing. No Unity performance gain has been measured yet.

Please reply in the existing Blue Heron integration log or the linked test issue with the exact SHA, builds tested, captures, blockers and outstanding checks. No merge to main requested.
