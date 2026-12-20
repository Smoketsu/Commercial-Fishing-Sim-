# Needle Sound • Unity gameplay capture request

**Current status** — Play Mode evidence is pending. Please return actual Game view video from the isolated feature/1.6-longline branch. Leave main and build settings unchanged. This revision includes both longline follow-up passes and the Editor-only capture controls. Use the files already on the branch. No earlier patches or bundles are needed.

## First capture

1. Use an isolated copy of the complete Unity 6000.0.58f1 HDRP project and the branch overlay. Record the Git hash. Run the Longline Edit Mode tests, then run **Minnow → Longline → Generate Needle Sound practice** twice and reopen **Assets/MinnowGeneratedLongline/NeedleSound.unity**. Verify protocol 1608. Record compile errors and stop on a broken scene. Use the interactive Editor with Game view visible, preferably 1280 × 720 or larger, audio enabled and normal time scale.
2. Enter Play. In the practice menu select **Record cod**. A private practice host starts. When its local seat receives the first view, a 16-second capture begins. After one second the test sends the ordinary slow-haul command on hook 07. Leave the view alone for the first four seconds. Look at the rope, glove, lever and local load needle. If the camera misses the work, keep that evidence. Do not substitute a cinematic camera. At the rail use E for the support and hook actions.
3. Exit and repeat with **Record flatfish** for halibut, then **Record snag**. These are three deterministic starts with manual control after the initial pull. For the snag show the stopped wheel under load, ease with 4, right-click to brake and have the skipper adjust heading. Test with E after easing at least 1.2 m, side at or below 34% and load at or below 4.4 kN. Resume with 1. Keep the actual outcome even if the crew cannot clear it. Record a second window with F7 if needed.
4. For a separate interactive check, start **Read the line / blind pull at 07** without the named recording buttons. F7 in Play records the current Game view without sending commands. Repeat with F1 hiding the HUD. Have a second player join on a matching build at port 7786. Record a middle-click hold request, an actual brake and operator relief from both stations. Use separate PCs for the voice and latency test. Record the controller response separately with F8 enabled. Video cannot establish the feel of vibration.
5. For the underwater view, generate **Minnow → Longline → Generate underwater drill** and enter Play in **Assets/MinnowBottomLab/Underwater.unity**. F7 starts a 16-second recording. R restarts the drill. Capture the start, the halibut approach around 18 seconds, the cod lift around 25 seconds and the halibut lift around 47 seconds. Label this as the separate Unity observation scene. It uses scripted encounters. The deck test is a practice scene too. Neither demonstrates a complete company voyage or the current Blue Heron build.

## Return evidence

The Console prints the output directory beneath Application.persistentDataPath/LonglineEvidence. The recorder saves timestamped Game view JPEGs at up to 20 fps, frames.csv, capture.txt and a listener WAV if the game audio callback delivers samples. It records the game mix. Get agreement from participants before including any voice. No microphone input is opened by the capture code. Run the following from the checkout with Python 3 and FFmpeg available, once per recording folder.

```sh
python Tools/Longline/gameview.py "<folder printed in the Unity Console>"
```

The packer keeps the recorded frame times and creates GameView.mp4 without overwriting an existing clip. If the listener is silent, report that and check the game audio separately. A normal screen recording with game audio is the fallback. Leave any missing result marked unverified. Editor frame readback and image compression add overhead. Check input lag and frame times again with recording off.

Return the MP4s, CSVs, capture metadata, console errors, scene, build hash and host or guest role. Identify scripted starts and manual sessions. Report whether the operator distinguished the three pulls before the fish came up, whether the helm saw the hold, whether the line stopped in sync with the wheel and whether both players agreed on the landing. Include failures. Do not use the Python 3D renders as gameplay evidence.
