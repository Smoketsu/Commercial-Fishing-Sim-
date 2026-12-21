# Unity capture request • Bell Point lighthouse

Please test the current `design/1.5-bell-bank` head in an isolated worktree. Return a 12-second **Unity HDRP Game view** MP4 from the Tin Minnow helm and a verdict on the blink over town. Keep this pass on the isolated branch. Do not merge into main or publish a build.

The earlier reply covered f92b3a8. The lighthouse fix now on GitHub is 9ecf4f8, with the same files as local bb1ae29. The new capture is in the commit containing this request. Earlier review films were offline renders. The separate water shimmer report is still open.

## Capture

1. Use a graphics-backed Unity Editor. Generate Sea Trial and choose **Minnow → Practice → Build Bell Bank from Sea Trial**. Use the clean default generated path for BellBank.unity. Run BellTests and BellSmoke.SeparateBank.
2. Set Game view to 1280 × 720 or 1920 × 1080 at normal time scale. Keep the Game view visible and leave the controls alone. In Play Mode tests run **Minnow.BellSmoke.FullLighthouseSweep** individually. It is explicit and requires the interactive Editor.
3. Alternatively, enter Play Mode at the Bell Bank pier and open the BellPractice component menu. Select **Capture full lighthouse sweep (Play Mode at pier)**. Both paths use the same capture routine. The older kiln-only command is a shorter diagnostic.
4. The Console prints a unique BellPoint folder under Application.temporaryCachePath. It contains 300 lossless Game view frames and bearings.csv. The exercise starts near the works with a fixed helm glance and neutral throttle. The ship responds to the simulated sea and the normal lighthouse clock advances at 25 recorded frames per simulated second. No post smoothing or frame interpolation. Recording time is not a performance measurement.
5. From that folder, encode with FFmpeg. Use a new output name if one already exists.

```sh
ffmpeg -framerate 25 -start_number 0 -i Helm-%03d.png -frames:v 300 -c:v libx264 -crf 15 -pix_fmt yuv420p -movflags +faststart Bell-Point-Unity-Helm.mp4
```

## Return evidence

Inspect frames 154–164, especially 158–160 at about 6.3 seconds. Check for a one-frame or multi-frame blackout beyond the stack, abrupt brightening on the hillside, light through window posts or changes to direct shadows. The beam can legitimately foreshorten behind the tower near 10 seconds. The explicit test verifies the file sequence and angular progression only. Judge visible flicker separately at normal speed and frame by frame.

Please return the MP4, bearings.csv, original frames 157–161, branch SHA, Unity version, GPU, resolution, anti-aliasing and exposure settings, test results and any shader or Console errors in the Bell Bank integration reply or a linked artifact. If a blink remains, repeat with temporal AA off and record the first bad bearing. Also check a free-running pass and that the pier reset restores the camera and timing.
