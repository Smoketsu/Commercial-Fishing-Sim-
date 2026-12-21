# Needle Sound • Unity retest and two-player capture

Use the tip of `feature/1.6-longline` in an isolated copy of FishingTrial (Unity 6000.0.58f1, HDRP 17.0.4). Leave main, project defaults and shared build settings alone. Record the Git SHA. The earlier white frames and solo results are in [the integration reply](../Integration-Reply-1.6-longline.md). The new capture still needs a human visual check.

## Check exposure after reloading

1. Run the Longline Edit Mode tests. From **Minnow → Longline** run **Generate Needle Sound practice** twice. Reopen `Assets/MinnowGeneratedLongline/NeedleSound.unity` from disk. Old generated scenes lack the new volume and fish references.
2. Run **Verify open scene lighting** after reopening and again during Play. Expect one 72,000 lux directional light with HDRP data, an active global volume at priority 200 and fixed EV 13.4. Rebuilding rewrites the old EV 0 override in place. The second volume adds the underwater grade and fog. Repeat on **Generate underwater drill** and `Assets/MinnowBottomLab/Underwater.unity`, then return to NeedleSound.
3. In the interactive Editor, use a visible Game view at 1280 × 720 or greater, normal time scale, stereo audio and fixed step 0.02. Check the waiting view before starting. Inspect rope, hook, fish skin, waterline, deck and gloves in actual pixels. If white or black, save a frame, Console and active HDRP camera exposure/volume debug view. Check the camera's exposure control frame setting, volume layer mask, competing volumes and sun lux in Play. A passing settings check alone cannot establish visibility.

## One continuous take

- Host selects **Seabed to deck / crew haul**. A second player joins the same revision of NeedleSound on port 7786, protocol 1608. The host holds the simulation at tick 1 until **Enter**. Check the guest has joined before starting. The host Editor begins recording on Enter. The guest can use F7 in a second Editor or a normal screen recording in a player build. Agree on any voice recording beforehand.
- Host **V** switches between following the hook and first person on the same Game camera. F1 toggles HUD. Guest stays in the ordinary crew view, with submerged outcomes withheld. The practice set starts mid-descent. Bites are seeded. The crew controls pickup, the hauler, brakes and handling. No automatic driver runs. This is a practice hull and a sampled sea surface, not a company voyage.
- Watch 01 lose bait, 02 take cod around 12 s and 06 take halibut around 18 s. At about 22 s, with the operator looking to port from the starting position, press **J** to pick A, then **E** to thread. Wait for each acknowledgement. Use **2** to run, **1** for slow and **RMB** to brake. The camera follows the working branch and stays on the tray until lifted. Check for a lost fish at the surface, hook separation and hull clipping. Keep the take running.
- At the rail press **E** to support a fish, **E** again to unhook. For halibut have the other hand **Q+T** to steady before support, or use a separate E press to steady. For empty hooks just unhook. With a fish in the tray, the second hand uses **E** at the rail to lift, then **E** at the starboard table to lay and **E** again to ice. Resume after each hook with **2**. Coordinate the helm to follow the line as the set advances. Stow with **E** at Tail. Expect six returned and three iced if all catches are kept. **F7** stops capture, with a 180 s limit. Stop before leaving Play.
- Repeat a manual two-player haul. Request hold with middle click, check both views, neutral with **3**, brake, transfer the controls, then disconnect the new operator under load. Verify a latched brake, rejoin, resume manually, compare tray and iced counts. Also run **Hook 07 / broadside** for a true helm correction. Ease with **4**, brake and test with **E** after 1.2 m eased, side ≤34% and load ≤4.4 kN. Save failed attempts too.

## Evidence to return

Keep the Game view focused. The Editor recorder writes original JPEGs at up to 20 fps, frames.csv, capture.txt and listener.wav when listener samples arrive under Application.persistentDataPath/LonglineEvidence. It opens no microphone. Allow space for up to 3,600 frames per seat. Three consecutive nearly white or black frames trigger a Console warning. Each CSV row counts bright and dark samples out of 288. The follow recording logs server gear alongside the Game view, while F7 recordings use the local view.

Run from the checkout with Python 3 and FFmpeg on PATH. If FFmpeg is missing on the capture PC, an installed imageio-ffmpeg Python package also works. Otherwise return the full original recording directory for encoding elsewhere.

```sh
python Tools/Longline/gameview.py "<directory printed in the Unity Console>"
```

Return GameView.mp4 for both seats, the CSV, metadata, SHA, role, audio check and any Console warnings. Report actual elapsed time, whether the operator saw the landing, whether the guest agreed on the brake and whether the camera lost the fish. Compare input latency again with capture off. Label solo runs separately.

The older **Record cod**, **Record flatfish** and **Record snag** buttons still request slow at one second where possible. The separate Underwater scene has scripted hauling and can be recorded with F7 then R. Keep those diagnostic clips separate from the continuous live session.
