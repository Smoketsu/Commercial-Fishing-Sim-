# Bell Point • Kiln crossing

The previous helm video lost the visible shaft behind the chimney for frames 158–160 at 25 fps. An individual ray hitting the kiln was applied to a whole strip of atmospheric light. The contact light still uses the true first hit. A separate filtered volume now models how much of the surrounding beam lights the haze. The spread and partial-shadow response are artistic approximations. No temporal history, changes to rotation, water, boat movement or buying rules are involved.

## Evidence

Bell-Point-Sweep.mp4 shows a new 12-second offline render. Bell-Point-Kiln.mp4 compares the previous and new encoded footage at quarter speed, starting at source frame 135. Look at 3.8 seconds in the comparison. No optical interpolation was applied.

The video check measured local contrast in columns 68–127 and 380–439, rows 130–239 of frames 145–174. It took each column's highest gray value minus its median, then the median of those differences. The largest change between adjacent frames fell from 37.5 to 4.5 and from 59.5 to 3.5, respectively. These two measurements apply to this recorded camera angle only. See Kiln.csv and Video-Test.txt.

The portable geometry test covers 72 independent rays. The atmospheric test samples 24, 25, 30, 60 and 120 Hz through the kiln bearing at 112 m. The general log has 208 PASS entries. Unity compilation, shader appearance, runtime cost and the new capture command remain unverified.

## Unity handoff

Use the bundle on a repository with base 05fe55d31171bd6c98248ffcceae936dc3eee359. It includes the earlier Bell Bank work on design/1.5-bell-bank. Alternatively copy Overlay onto that base once.

```sh
git bundle verify /path/to/Bell-Point-Kiln.bundle
git fetch /path/to/Bell-Point-Kiln.bundle refs/heads/design/1.5-bell-bank
git diff --stat 7d05f29 FETCH_HEAD
git worktree add --detach ../bell-kiln-review FETCH_HEAD
```

Generate Sea Trial and choose **Minnow → Practice → Build Bell Bank from Sea Trial**. Run BellTests and BellSmoke. In Bell Bank Play Mode at the pier, open the BellPractice component menu and choose **Capture kiln crossing (Play Mode at pier)**. Leave Game view visible and controls untouched. The editor action starts a temporary night exercise at the recorded approach position and writes 51 Game view PNGs to a unique directory under Application.temporaryCachePath. The Console reports the directory. It resets to the pier afterward. Inspect frames 22–28. The optic advances 1.2° per frame from 150° to 210° with the normal live ocean. The motion and exposure will differ from the offline recording.

Also test a real-time run with P. Check TAA on and off, dynamic shadows at the lantern, first-night setup cost, F8 and repeated entry. Confirm one active water surface. Verify the 720 × 25 × 65 R8 texture is sampled linearly, wraps only in azimuth, and is freed on scene exit. It adds about 1.12 MiB of raw data. The atmospheric approximation uses the stationary harbor mesh. A moving occluder or a new HDRP temporal artifact requires separate diagnosis.

## Rebuild

Follow Bell-Quay-Night.md through the Blender export. Re-export the beacon for both beam.f32 and scatter.r8. Supply the prior 7d05f29 video for comparison. Omit the second argument to render only the new cut.

```sh
dotnet run -c Release --project Tools/BellBank -- --beam
dotnet run -c Release --project Tools/BellBank -- --beacon "$out"
python3 Tools/BellBank/beam_watch.py "$out" 1152 smooth
bash Tools/BellBank/encode-kiln.sh "$out" "$old"
python3 Tools/BellBank/check-kiln.py "$old" "$out/Bell-Point-Sweep.mp4"
```
