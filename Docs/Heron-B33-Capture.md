# Unity handoff • B3.3 lighting and both vessel profiles

Please return evidence to [issue 1](https://github.com/Smoketsu/Commercial-Fishing-Sim-/issues/1) or the integration reply. Work in isolation from current integration. The base is main at 22f3a7d, including both SeaTrialSmoke corrections. The first commit 7cd4ab2 installs just the measurement and recording harness. The second adds the visual fixes. Keep both commits.

## First priority — actual gameplay

1. Use the Unity 6000.0 HDRP project. Compile, run the Edit and Play Mode tests and report any failures separately. Record the exact source SHA. Regenerate B3 via Minnow → Blue Heron → Generate and open B3, then Build Windows practice. Verify the station has Paint, Glazing and Instruments assigned. Also regenerate Sea Trial and build its Windows player. Enable Frame Timing Stats where supported. Keep identical quality, resolution scale, graphics API and build configuration within each comparison.
2. Close earlier players on ports 7784 and 7777. From the repository root run the commands below with Python 3.9+ and FFmpeg with libx264 installed. Use a fresh, short output directory each time. If the shared project places builds elsewhere, append --build "D:\FishingTrial\Build". The root must contain BlueHeron\BlueHeron.exe and SeaTrial\Minnow.exe with their corresponding data folders. Keep the players visible to Windows, with no minimization or suspended rendering. Allow several GB free.

        python Tools/Heron/VesselRun.py film Evidence/Trip

3. This starts a real Unity host and five local player processes, using the existing scripted inputs for six stations. No live remote players are implied. The B31 log prefix and legacy launch switches remain compatible. Require six ready lines, PASS and a complete 100 kg trip. Check the host action counts against 1/2/17/2/8/8. Watch for errors, retry counts and lost snapshots.
4. Return Six-Seats.mp4, capture.json, the six logs and the individual close views of the Skipper and Engineer. Show the haul, sort, cut, pack, chute and stow stages. The tool reads the final game framebuffer after the HUD, up to 12 samples per second per player. The silent grid follows shared 50 Hz simulation ticks and holds the last frame when samples are sparse. Check capture.json for gaps. Keep raw folders locally. To rebuild a grid from those folders, run python Tools/Heron/VesselRun.py assemble Evidence/Trip. If recording interferes with the drill, use external video capture with the existing Launch-Six.ps1 and report the deviation.

## Visual sign-off

- From the skipper and mate views, verify that the five dial faces, needles and displays can be distinguished under overcast skies. Check the sea through the windscreen, especially near the horizon. Inspect for glare and shadows at the winch, sorting, cutting, packing and feed positions. Check that the backlights shut off with power and that the low emergency lighting remains. The scales and electronic display textures still show static artwork.
- Read LIFT • 25 kg from the center aisle facing the chute. Inspect the auxiliary label and panel from the engine aisle. Verify P1–P6, S1–S6, crate markings and the B3.3 menu and HUD.
- In the Minnow player, check the hull lettering on both sides, moving lid, wheel badge, radio, locker labels, tray and live instruments.

## Second priority — return measured performance for each vessel

        python Tools/Heron/VesselRun.py profile Evidence/Solo --seats 1
        python Tools/Heron/VesselRun.py profile Evidence/Six --seats 6

Profiles never record images. The script requests 1920 × 1080 per player, with VSync and the frame cap disabled. Read actual settings in each system.txt. Run one boat only with --boat heron or --boat minnow. Six simultaneous local windows measure contention on one PC. Report them separately from solo performance and networked play on separate PCs. Tin Minnow is a stationary-input Sea Trial practice crew in swell. Heron solo is a stationary input check and Heron six includes the active fishing drill, then the remainder of the measurement window. These are different workloads. Keep per-seat numbers separate. Do not compare the boats as a ranking.

Allow 30 seconds of warm-up followed by 60 seconds per run. Return both summary.json files, per-seat system.txt, frames.csv and logs for each run. Record median, p95, p99, FPS, frames over 50 ms, draw calls, SetPass, triangles and texture memory. Counter medians omit zero or missing samples. A null value means unavailable. Use a separate development capture or Frame Debugger for missing counters. Report frame timing support, camera, weather, load and any quality settings changed. Use the raw tick column and drill log to separate active fishing from post-trip time.

For a matched lighting comparison, rebuild 7cd4ab2 in a separate checkout and repeat both profiles. For the pre-markings comparison, use 8f3bb80 in a separate checkout, cherry-pick only 7cd4ab2 there and regenerate both scenes. Keep generated materials and builds separate. The older Heron includes fewer fittings, so its comparison also includes the B3.2 refit. Compare the same boat to itself and retain raw baselines. No new merge is requested.

## Local coverage

All eight portable Heron checks passed. Bundle checks verify the dial and screen triangle selection and all three starboard UV orientations. The 1,951-tick portable six-seat trace matched the base byte for byte. Recorder assembly and statistics were tested with fixture data. Actual Unity pictures, frame times and player tests are pending.
