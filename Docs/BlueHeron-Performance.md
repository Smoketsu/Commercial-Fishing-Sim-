# Blue Heron frame rate

**Status: the slowdown did not come back, and its cause is not proven.** On 20 December one run gave Blue Heron 40.9 FPS and Tin Minnow 187. On 22 December a fresh build of commit `ff0c659` on the same PC gave:

| Run | FPS | p50 ms | p95 ms | p99 ms | main ms | gpu ms |
| --- | --- | --- | --- | --- | --- | --- |
| Tin Minnow, base-1 | 189.7 | 5.23 | 6.09 | 6.45 | 5.10 | 4.97 |
| Blue Heron, base-1 | 184.5 | 5.27 | 6.09 | 6.44 | 5.26 | 5.09 |
| Tin Minnow, base-2, PC in use | 183.9 | 5.34 | 6.42 | 7.24 | 5.32 | 5.11 |

This is one valid Blue Heron run. The graphics card was 97 to 98% busy on both boats, so nothing was capping Blue Heron near 41 FPS. Between the merge that the slow run tested (`e3c8371`) and main at `1b95237`, no Blue Heron file changed. The ocean changes were to a height search that Blue Heron does not use. That leaves the state of the PC, or something in that older build, as the likely causes. Timing the old build again would help separate them.

Nate closed the investigation on 22 December, judging that other programs were using the PC's power at the time. That is the most likely explanation, not a measured one: the old build was not timed again. GTA VI is very probably not the program, because its log shows it closed at 3:45 PM on 20 December and the slow run was after 11:05 PM. If the slowdown returns, start with the runs below.

## Settled by reading the code

| Question | Answer |
| --- | --- |
| Is there a frame cap in the project's code? | No. `VesselEvidence` turns VSync and the cap off for both boats, and nothing in the Blue Heron scene turns them back on. A cap set by Windows or the graphics driver is not ruled out. |
| Why were Blue Heron's CPU and GPU times empty? | Unity reports them in development builds, or in release builds with Frame Timing Stats on. `HeronBuilder` makes a release build without that setting. `TrialBuilder` makes a development build of Tin Minnow. |
| Do the boats use the same sea, camera and quality? | Both call `TrialBuilder.Environment` and `TrialBuilder.CameraRig`. Tin Minnow then changes its sky and weather while running. |
| Is Blue Heron's own game code heavy? | Nothing heavy stands out. It has not been timed. |

The integration reply calls both players non-development builds, but the Tin Minnow builder in this repository makes a development one. Check the `development=` value in each `system.txt`.

## Suspects to switch off

`-vesselWithout` removes parts for a timing run only. Normal play is unchanged.

| Name | What it removes |
| --- | --- |
| `sea` | Drawing and simulating the ocean |
| `shadows` | Sun shadows |
| `lamps` | The ten small lights on the boat |
| `glass` | The wheelhouse windows |
| `hull` | Every visible part of the boat, including its shadows |
| `hud` | The text boxes on screen |

## Runs

Build both players. Close other Unity work, keep the game window in front, and use a new output folder each time.

    python Tools/Heron/VesselRun.py profile Evidence/base-1 --seats 1
    python Tools/Heron/VesselRun.py profile Evidence/no-sea --seats 1 --boat heron --without sea

Repeat the second line for each name, then repeat the first as `base-2`. If the two base runs differ by more than 10%, something else was using the PC and the set is not valid.

## Columns in frames.csv

| Column | Meaning |
| --- | --- |
| `elapsed_ms` | Time between frames. This is what the player feels. |
| `cpu_ms` | Whole processor time for the frame, including waiting |
| `main_ms` | Work on the thread that runs the game code |
| `wait_ms` | Time that thread waited to show the frame |
| `render_ms` | Work on the thread that sends drawing to the graphics card |
| `gpu_ms` | Work on the graphics card |

A high `gpu_ms` means drawing is the cost. A high `main_ms` or `render_ms` means processor work is. If all three are low and `elapsed_ms` is still about 24, something is capping the frame rate.
