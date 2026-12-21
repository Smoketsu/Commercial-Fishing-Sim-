# Bell Bank | The fog watch

**Scope** — Optional local practice on `design/1.5-bell-bank`. The package includes the prior offshore work and this exercise, both above GitHub base `05fe55d`. Use the incremental bundle or the file overlay once. No push, merge, release or changes to the campaign, shared ocean code, fish rules, transactions or multiplayer protocol.

## Run the exercise

In a clean worktree at the base, run `git fetch /path/to/Bell-Bank-Fog.bundle refs/heads/design/1.5-bell-bank`, inspect `git diff HEAD FETCH_HEAD` and use `git switch --detach FETCH_HEAD` for review. Generate Sea Trial, then use **Minnow → Practice → Build Bell Bank from Sea Trial**. The builder picks a unique scene name. Use a clean generated directory for BellSmoke, which expects BellBank.unity.

At the pier leave seed 83 selected, choose **2** for Outer Rib, press **L** to enable the fog run and **Enter** to depart. The exercise stays on for the voyage. F8 resets to the pier, where L restores ordinary practice. F remains the standard manual weather control outside the exercise.

- **Captain** — Use WASD to steer and adjust throttle. Space selects neutral. Use the arrows to look, left Ctrl with an arrow to lean, or left Shift to look farther aft. Read the instrument heading. In this drill the helm gives the side and type of a ringing bell instead of a continuous range and bearing.
- **Mate** — Hold N for the chart. Tap Q to send a snapshot of the next course, distance and bottom depth. A resolved, unambiguous second fix can add the current fish layer. Release N, then press Q at the helm to acknowledge. The call expires in ten seconds. Route revisions and the V seat handoff invalidate it. A blocked plot needs correcting before another call. No command moves the rudder.
- **Sounder** — Hold N continuously for acquisition. Below five knots the standard search sector widens to 64°. The forward range is 55 m and fish sampling reaches 12 m deep. The bottom history and fish search have different depth limits. Use the middle mouse button to share a resolved fix. The captain still has to choose an approach. Losing the sector can lose the return.

## What the 65-second film shows

| Film | Crew action |
|---|---|
| 0:00 | Depart on 048°. Identify Low to starboard by its single strike. |
| 0:11 | The peaks appear through an opening. The boat eases down as the next bank obscures both. |
| 0:22 | The chart shows 075° and the bottom is about 21 m down. The captain reads back the heading. |
| 0:26 | Listen for breakers to port. The paired mark confirms the outbound leg. Wait for the charted bend before turning to 065°. |
| 0:38 | Birds prompt a turn toward 050° and a reduction to about 3.2 kn. |
| 0:45 | The forward sounder resolves a return. The crew keeps it in the beam. |
| 0:55 | The second fix allows a shared mark. The crew lines up another pass. No gear is set. |

Shots are real-time extracts of a single portable simulation. The browser exercise uses six matched pairs with identical camera, vessel and sea time. Drag the divider, listen to each clip or open the mate’s observations. At the grounds, compare the two fixes. The clock in the drill shows both simulation time and film time.

## What passed

The reduced vessel model ran at 50 Hz. Across 429.14 s the boat centre stayed at least 41.76 m outside the reef radius and 46.82 m beyond the paired mark’s 2 m allowance. Peak absolute roll was 6.34°. The first resolved return occurred at 393.20 s and 48.5 m. A second came at 402.20 s and 34.7 m. The measured layer ran from 0.7 to 8.7 m, and the shared mark succeeded. These results cover this seed and scripted approach only.

The portable tests cover 20,001 fog samples, obstruction, report expiry, route changes, one acknowledgement per call, conflicting or stale echoes, both model runs and the existing 100-seed suite. Checks.txt contains the separate 208 portable PASS lines. Drill.txt records a headless Chromium check of six image pairs, audio playback, instrument views, answer feedback, reset and mobile layout width. Media.txt records stream verification. Echo azimuth and distance in fog.csv are undefined when progress is zero. Layer fields are decimetres. The range column is the fog mean free path in metres.

## Pending Unity review

- Compile in the project editor and run BellTests and BellSmoke.SeparateBank. Check F and L independently, timed acknowledgements, blocked routes, route consumption, seat changes and F8. Verify HUD and chart legibility at 720p and 1080p.
- Compare the helm through E699–728 and the closest approach to the reef, then E885–975 where visibility improves. The profile varies with easting, from a 975 m clear mean free path down to 37 m in the thickest patch. These are attenuation parameters. They do not establish a hard visibility threshold.
- Repeat the earlier HDRP water flicker checks in Bell-Bank-Unity.md. Check distant SSR, sky, glass, spray and near-water edges during yaw. The preview attenuates reflected geometry and spray. This does not establish an HDRP fix.
- Verify stereo placement, intelligibility over engine load, mute and captions in play. Check performance on hardware. The practice scene is single-computer. Networked roles and voice transport remain untested.

The film uses the project hull, moving gauges, an offline OpenGL renderer and real Plotter pixels. The vessel controller uses a scripted, rounded bearing to a nearby feeding group to stand in for spotting birds. In the game the player makes the turn. The exercise uses a chart-space fog profile. Water, lighting, reflections, traffic, chart zoom, audio timing and framing in the film are preview treatments. The dialogue demonstrates cooperation. It is separate from the Unity text readback feature.

## Reproduction and credits

Use the prerequisite exports from Bell-Bank-Offshore.md through the Blender viewer export. Choose a fresh directory and substitute `--fog` for `--outbound`. Allow 6 GB temporary space. From the repository root, with `out` set to that absolute directory, run the following.

```sh
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/BellBank -- --fog "$out"
python3 Tools/BellBank/fog_film.py "$out" 1152
python3 Tools/BellBank/fog_stills.py "$out" 1152
# Copy the supplied lines directory into "$out" for the identical voice takes.
bash Tools/BellBank/encode-fog.sh "$out"
python3 Tools/BellBank/fog_drill.py "$out"
node Tools/BellBank/check-fog.cjs "$out" /path/to/chromium
```

The film has English crew dialogue, a boat-only alternate audio stream and optional captions. The synthetic voices were generated with Piper 1.3.0 using [en_US-libritts-high](https://huggingface.co/rhasspy/piper-voices/tree/main/en/en_US/libritts/high), speakers 0 and 43. [LibriTTS by Zen and collaborators](https://openslr.org/60/) is credited under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Lines were newly written, synthesized, trimmed, filtered, spatially mixed and captioned for the preview. To generate alternate takes use `python3 Tools/BellBank/fog_calls.py /path/to/en_US-libritts-high.onnx "$out/lines"` with the matching model JSON and an empty lines folder. Model weights and voice software are excluded. See Gull-Audio-Credits.md for the existing gull recordings.
