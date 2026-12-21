# Blue Heron frame rate

**Status: cause not found yet.** The one recorded pair of runs on the same PC gave Tin Minnow 187 FPS and Blue Heron 40.9 FPS (24.4 ms per frame). This page lists what reading the code settles and the runs that will find the cause.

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
