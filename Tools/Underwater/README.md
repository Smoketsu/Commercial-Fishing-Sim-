# Tin Minnow 1.1 • Underwater trial

The [34-second film](../../Docs/NetFishing/Minnow-1.1-Underwater.mp4) follows a 16-fish school during the last part of a set. Gold marks trace fish positions in the replay. These marks and the underwater views are for design review only. The top clock follows the trial in seconds. Cuts change playback speed and switch between paired runs.

| Film time | View | What to watch |
| --- | --- | --- |
| 0–6.5 s | A | #10 clears the lateral opening while other fish turn along the older wall. |
| 6.5–13 s | A | At 5.5 simulation seconds the surface ends meet. #12 crosses beneath the younger edge at about 7.23 s. Its center is 1.77 m below mean water and the local panel drop is about 0.57 m below its float. |
| 13–19.5 s | B | Same seed and IDs, 5.4 m more distance along the approach. #12 approaches the seam, then bends toward the school along the deeper wall. |
| 19.5–30.5 s | A | Follow the fish from inside and then look up at the narrowing aperture. Gold trails locate the remaining fish through the mesh. |
| 30.5–34 s | A | Nine are in the wet pocket. The trial ends before brailing. |

## What changes the outcome?

| Run | Initial school center X | Time from joining ends to winding | Through gap | Under edge | Inside at lock | Stock committed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A • set | 10.25 m | 4 s | 4 | 3 | 9 | 9 |
| B • lead | 4.85 m | 4 s | 0 | 4 | 12 | 12 |
| Later draw | 10.25 m | 8 s | 4 | 3 | 9 | 9 |

These are three controlled runs with one school. Moving the ring ahead changes arrival time at the web. It also changes where each fish meets the seam. B still lost four fish below the edge. The last escape in A preceded even the original winch start at 9.5 s. Waiting at the controls could no longer save those fish.

**Crew implication.** Try having the navigator call the school's direction and the skipper set ahead of it. Give the deck operator a visible mark on the last wet section and a way to estimate its drop. Let them call "ends together" separately from "bottom shut". Leave the exact fish count hidden until the pocket is visible. The distance in B is a test input, not a recommended universal offset.

## Run the bench

The reference checkout is Smoketsu/Commercial-Fishing-Sim- at 0080596559f858ed92df6437159a7cd86fcee56c. The bench also reproduced the recorded traces on the 1.1 feature branch at 70bd886 and main at 6af5af2. Run from Tools/Underwater with .NET 8.

```sh
dotnet run --project Water.csproj -c Release
```

The project compiles against ../../Assets/Minnow/Core. To point at a different local checkout, supply -p:CorePath=/absolute/path/to/Assets/Minnow/Core. There are no Unity scene edits. The bench generates fresh CSV and binary files in the working directory. Reference outputs are in Recorded. CSV positions are in metres relative to the set, with Y up. The drop column measures web below the float along the fish's bearing. A zero drop is used in the gap. For fish already outside, the bearing describes the ring back toward its center. Tag numbers are one-based. In checks.txt a time of −1 indicates no event. The binary trace is sampled at 50 Hz. The CSV records every fifth tick and the tick containing an exit.

To render the silent film on Linux, install Python 3, NumPy, ModernGL, cairocffi, Cairo, EGL with OpenGL 3.3, FFmpeg with libx264, DM Sans and DM Mono. The reference Python package versions are 2.3.5, 5.13.0 and 1.7.1 respectively. After generating the traces, run bash Render.sh. The renderer uses generated meshes and a procedural water shader. The supplied viewing copy may be compressed relative to the render.

## Scope and tests

- The bench uses the repository's Population.Query, Advance, Reserve and Close against a fresh seeded test population. It places school 1 in a controlled starting arrangement, assigns local swim trajectories and retains stable IDs. An escaped ID leaves the set permanently. The host fixture commits inside IDs once at bottom closure with the existing 12-fish cap. It checks competing claims and duplicate closure separately.
- The ring has a 17 m nominal radius and 5 m of web. Final payout runs at 2.28 m/s. Each bearing starts sinking at 0.30 m/s when deployed, with small surface heave. A specified 19 s draw moves the lower radius toward zero. The float radius contracts to 3.55 m so the slant length stays within the web budget. Mean current is removed in this frame.
- Each swimmer steers toward nearby headings, maintains separation and has a preferred depth and finite acceleration. It can turn along a wall, seek a shallow lip or keep swimming through an opening. The analytic curtain is sampled in short substeps with a 9.5 cm contact margin. The film draws the recorded edges and body motion, with animated tails. Only the center and margin participate in collision. Fins and tails can overlap the web visually.
- Checks exercise a 20 m/s artificial impulse at a solid panel, an open gap and an immature or mature hem, downward motion at a sealed bottom, a stationary fish swept by the shrinking wall, maximum panel length, finite positions, route totals and stock accounting. Both filmed traces matched the reference hashes on a repeat run.
- The circular set and winch curve are prescribed. This trial excludes arbitrary hull tracks, self-contact, changing currents, drag-driven cloth, a live Unity scene, network synchronization and species calibration. The follow-up test should supply the actual roller and weighted-edge positions, check the seam with a swept body volume and compare multiple headings before tuning payouts. Do not use this trial's fixed outside swim direction for other seam orientations.
