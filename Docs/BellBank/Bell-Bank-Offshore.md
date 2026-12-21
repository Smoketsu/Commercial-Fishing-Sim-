# Bell Bank • Outer Rib from the helm

This is a local practice update on `design/1.5-bell-bank` based on `05fe55d`. The incremental bundle needs that base. No change to shared ocean code, campaign, chart geometry, stock rules, economy, network messages or encounters. The earlier integration reply covered the previous revision.

## Watch and navigate

The one-minute film cuts between eight real-time excerpts of one 433.82-second outward run. The dashboard uses the vessel trace. Turn on the English subtitle track for the mate's calls. The accompanying Outer-Rib.html opens offline. Pick a view, drag the passage clock or play the whole track at 8×. The still for each leg has its own time. The chart uses 5 Hz track samples and a 10 m depth grid. Passage.csv contains 25 Hz navigation data.

| Film | Action | What the crew can check |
|---|---|---|
| 0:00 | Cast off at Bell Quay | Look left along the herring works, then find the peaks ahead on 048°. |
| 0:10 | Single bell | Leave the drum to starboard. The mate calls the distance to the bend. |
| 0:15 | First bend | At E520 N570, turn right to 075°. Staying on the first heading takes the boat toward the reef. |
| 0:21 | Split Teeth | Match the two summits to the chart. The apparent gap is inside the same exclusion. |
| 0:28 | White water | Keep the skerries to port. The navigator watches the margin to the reef. |
| 0:38 | Double bell | Confirm both diamonds to starboard. At E1100 N730, turn left to 065°. |
| 0:44 | Outer Rib | Reduce speed as activity appears off the port bow. |
| 0:51 | Feeding birds | Check successive returns before choosing a set. This run stops short of showing a catch. |

## Unity integration

In a clean worktree based on 05fe55d, fetch the bundle with `git fetch /path/to/Bell-Bank-Offshore.bundle refs/heads/design/1.5-bell-bank`. Inspect `git diff HEAD FETCH_HEAD` and use `git switch --detach FETCH_HEAD` for testing. Alternatively, Overlay holds the changed files only. Use one method. Keep integration separate from main.

1. Generate Sea Trial, then choose **Minnow → Practice → Build Bell Bank from Sea Trial**. Start with an empty generated BellBank scene path because the builder chooses a unique filename and BellSmoke expects the original path.
2. Run BellTests and BellSmoke.SeparateBank. Check the materials, a single active HDRP WaterSurface, three rock meshes, four feeding groups, launch, and return to Sea Trial.
3. Open BellBank. Choose 2 with seed 83, then Enter. Use WASD, Space for neutral and N for the chart. Hold a left or right arrow for 70°. Add left Ctrl to lean and look 36° off the bow or left Shift to look aft at 115°. Release to recenter. Try F for fog, U for audio and F8 for reset. Check head clearance, instrument readability and comfort on a rolling deck.
4. Confirm breakers originate at the moving waterline. Check the engine, air, water and impact levels against both bells. Check activity appears only on feeding groups within view and vanishes in fog or behind land. Compare the exposed leg against the harbor. The scene requests a gradual rise in tuned Ocean.LocalSea, up to 0.34. Stock water does not apply that blend. No extra water sheet is created.
5. Recheck the prior flicker report in Bell-Bank-Unity.md. Record fixed and panning views around the quay, distant reef, wake and bright reflections. Compare SSR, transparent SSR, antialiasing and contact effects one at a time. Inspect Frame Debugger, HDRP projection misses and frame cost near the reef. One active water component alone cannot establish temporal stability.

## Evidence and limits

The portable run uses the reduced 50 Hz vessel model, steering controller and dynamic grounds on seed 83. Minimum horizontal distances from the boat centre were 41.77 m beyond the 115 m reef exclusion and 46.78 m beyond the paired mark's 2 m allowance. Minimum chart clearance was 11.30 m including berth. Peak roll was 5.42°. For all 450 physics steps of the last shot, group 2 was feeding to port with clear chart sightline and vessel speed below 3 kn. Closest range in that shot was 22.74 m. These are model results, not hull collision or live sonar guarantees.

Trial.txt includes 5,280 added basalt triangles, 101,674 active spray samples, 501 poses per bird, 100 regional seeds and 1,498,600 habitat samples. Checks.txt contains 208 portable PASS lines. Chart.txt covers eight stills, playback, end time and a 375 px viewport.

The video is an offline OpenGL render using the project hull, helm, terrain, marks and population trace. It excludes the old harbor export's flat water triangles and uses one displaced sea, filtered ripples and a mirrored scenery pass. The offshore slopes, illumination, mist, surface foam, bird silhouettes and shot framing are preview treatments. Unity uses HDRP water, a dynamic spray mesh, the original coast and manual steering. The film mixes project sounds separately, including the gull recordings credited in Docs/Gull-Audio-Credits.md. Captions illustrate crew communication. No autopilot, voice actor or new sonar UI ships in practice. Unity compilation, Edit and Play tests, HDRP flicker, performance, live audio and multiplayer remain unverified for this change.

## Reproduce

Use .NET 8, Blender 4.3, Python 3 with NumPy, SciPy, Pillow and ModernGL with EGL, and FFmpeg. Start at the repository root. Allow at least 5 GB temporary space for gauge frames, geometry and the movie. Use a fresh output directory because the renderer resumes existing frames.

```sh
mkdir -p ../offshore
out="$(cd ../offshore && pwd)"
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Loft -- "$out/hull.json"
dotnet run -c Release --project Tools/BellBank -- --port "$out/port.json"
dotnet run -c Release --project Tools/BellBank -- --surfaces "$out"
dotnet run -c Release --project Tools/BellBank -- --shift "$out/shift"
dotnet run -c Release --project Tools/BellBank -- --air "$out"
dotnet run -c Release --project Tools/BellBank -- --outbound "$out"
blender -b -P Tools/BellBank/harbor.py -- "$out/hull.json" "$out/" 640 "$out/port.json" --viewer
python3 Tools/BellBank/offshore.py "$out" 1280
bash Tools/BellBank/encode-offshore.sh "$out"
node Tools/BellBank/check-track.cjs "$out" /path/to/chromium
```

The last command needs Playwright. The chart itself requires only a browser.
