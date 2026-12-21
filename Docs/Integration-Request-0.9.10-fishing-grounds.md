# Gull Inlet • Captain and Navigator gameplay capture

Please test the current `feature/0.9.10-fishing-grounds` head in an isolated Unity worktree. Return **both full gameplay videos** and a synchronized side-by-side video from the same run. Keep changes and results on the feature branch. Leave main, releases and company saves alone. This follow-up builds on integrated main `89c6e98`.

## Record the Tin Minnow

1. Use a graphics-backed Windows desktop and the project's Unity 6000.0.58f1 HDRP setup. Run Edit Mode and the Sea Trial smoke tests. Choose **Minnow → 1 Generate and open Sea Trial**, then **Minnow → 2 Build Windows test player**. Use that development executable twice. Keep both windows unminimized.
2. From the repository root run the following command with Python 3 and FFmpeg with libx264 on PATH.

```powershell
python Tools/GroundsPair/capture.py --exe Build/SeaTrial/Minnow.exe --width 1600
```

The launcher waits for the Captain, joins the Navigator over loopback UDP 17883, then records both final framebuffers including the HUD. Override the port with `--port`. A fresh folder under `Build/GroundsPair` holds both player logs and one folder per seat. Reserve about 1 GB for frames. Use `--width 1280` if either view stalls and repeat at 1920 for the legibility check. The recorder targets 20 fps. This is a silent capture, unsuitable for performance sign-off.

If FFmpeg is absent the raw take remains available. Encode on a machine with FFmpeg using `python Tools/GroundsPair/capture.py --encode "path-to-take"`. Without Python, create a fresh directory and run the same development player twice from separate terminals with `-screen-fullscreen 0 -screen-width 1600 -screen-height 900 -groundsPort 17883 -groundsTake "absolute-existing-directory" -groundsSeat Captain`. Wait for `Captain/ready`, then use the same arguments with `-groundsSeat Navigator`. Give each a distinct `-logFile`. Keep the host and guest on the same PC for the shared timestamp clock.

## What the cameras should show

- Both players spawn on deck. Once the guest joins, practice resets at seed 83 with the vessel staged 48 m behind the first coastal school on heading 006°. Only the starting position uses a school coordinate. The run exercises real local commands, host simulation, crew RPCs and independent first-person views. It does not test hunting from port, human input devices, catching or selling.
- The Captain walks through the cabin door and takes the wheel. The Navigator follows, looks at the port table and pauses for **Hold N  Open chart and sonar**. Verify a readable key badge, a correctly oriented lit screen, no duplicate monitoring line or overlapping arms, and legible depths when enlarged.
- The Navigator claims the table, resolves a return, shares the flag and waits for a second observation. The Captain advances on the first mark. The Navigator sends an intercept with the regular plot command. Check that the Captain sees the same flag, heading and waypoint, and that the vessel responds. Releasing the station should close the chart and preserve the shared fix.
- Also try the normal human controls without launcher flags. Hold and release N, tap middle mouse on a resolved return and press I once drift is established. Walk away, check a second crew member's occupied prompt, then verify the original fixed-school preset still shows its legacy scan. Check rescues retain priority.

## Return evidence

Please put `Captain.mp4`, `Navigator.mp4`, `Captain-Navigator.mp4` (Captain left), both frame CSVs and a short findings report under `Docs/Grounds/Unity/` and link them from `Docs/Integration-Reply-0.9.10-fishing-grounds.md`. Keep individual Git objects under GitHub limits. Report tested SHA, build, resolution, version, GPU, visual issues and anything skipped. Return partial evidence and the first error if blocked. Keep the raw frame directories and player builds out of Git.

The encoder matches real UTC timestamps, preserves observed latency, and holds frames across readback gaps. It checks the prompt repaint, live station ownership, resolved return, two observations, shared mark and matching route revision and waypoint, and release. A missing stage, unfinished seat or gap over 500 ms marks the videos as partial. Confirm visuals manually even when the checks pass.

## Portable verification before Unity

- `dotnet run --project Tools/GroundsPair` checks five prompt states and 18 rehearsals on the real Watch, Motor, InputWindow and Navigator with an approximate hull response. It varies delayed observations across 0, 4, 8, 12, 15 and 18 physics ticks. It does not run Unity or the transport.
- `dotnet run -c Release --project Tools/Checks` and `dotnet run -c Release --project Tools/Checks -- ground-link` cover the general suite and separate UDP plot replication under loss.
- Original [integration notes](DynamicGrounds-0.9.10.md) and [player guide](Navigator-Guide.md).
