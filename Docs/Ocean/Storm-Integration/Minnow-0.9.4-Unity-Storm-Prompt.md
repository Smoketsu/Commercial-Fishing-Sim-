# Unity assignment • Tin Minnow 0.9.4 • Moving squall

Integrate the revised moving storm into the current Commercial Fishing Simulator Unity project. Return matched screenshots from the actual helm and exterior gameplay cameras. The last playtest showed a mushroom-shaped cloud in Unity that the earlier offline preview missed. We need to see what players will see.

## Integrate the specific fix

Work in Smoketsu/Commercial-Fishing-Sim-. Inspect the current integration checkout, local edits and branch history first. Preserve the other milestone changes, generated asset GUIDs, local tuning and native HDRP Water.

- Source branch `feature/0.9.4-ocean`. Read the [ocean handoff](https://github.com/Smoketsu/Commercial-Fishing-Sim-/blob/8c4f949612070d72e88fb45df32d1c610140d6c1/Docs/Ocean-0.9.4.md) and inspect [revision 8c4f949](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/8c4f949612070d72e88fb45df32d1c610140d6c1).
- Check whether the equivalent fix is already present. If the earlier moving front from `239bf65` is integrated, apply only the new revision on an isolated integration branch. Resolve conflicts against the current project. Bring in StormFront.cs, SquallBank.cs, SquallBank.shader and the associated test and handoff changes together. Do not replace the project with the feature branch or publish changes to main.
- Verify the generated Sea Trial links the bank and shader. Regenerate via **Minnow → 1 Generate and open Sea Trial** only if needed, preserving local work. Confirm the 3,500 m far clip, HDRP Water and transparent rendering. Check shader import and Console errors. Forecast 207 should span 441.6 × 376 m at the rain boundary and use 5,000 practice ticks.
- Run the Play Mode tests `BankTravelsWithHostClock` and `SquallImage.SquallFillsHorizon` with graphics enabled. Keep the logged Clear.png, Front-560m.png and Inside.png. Compare Front-560m.png against the lower panel of the supplied profile image. These diagnostic shots are separate from the gameplay captures below.

## Capture the approach

Use the Windows player if available, otherwise use Unity Game view. Report which one. Use 1920 × 1080 or higher at 16:9, the normal gameplay FOV, stock camera positions and the same graphics, exposure, time of day and HUD settings in both runs. Close menus and debug overlays. Keep the windshield, wipers, bow and cabin framing intact.

Host practice, take the helm and line up near X 8 m, Z 33 m, heading 090° at approximately 12.2 kn with 72% throttle. Start **F1 → Moving front**, close the menu and hold course. The centre should start at X 440 m, Z 33 m, moving west at 4.4 m/s. Avoid F4 and preset 3 because they bypass the moving-front comparison.

Capture each stage twice. Use the normal forward helm view and the **C** exterior camera looking forward from behind the stern. Keep the whole vessel and the approaching horizon visible. Use two repeatable runs or capture both views at the same simulation tick. Match by actual storm position relative to the boat. The times below are approximate, measured from triggering the front.

| Stage | Target | Helm PNG | Exterior PNG |
| --- | --- | --- | --- |
| Distant approach | 0–2 s, broad shelf ahead | 01-Helm.png | 01-Exterior.png |
| Building swell | About 15 s, before rain | 02-Helm.png | 02-Exterior.png |
| Rain band | About 25 s, visibility falling | 03-Helm.png | 03-Exterior.png |
| Core entry | About 31–33 s, rough water | 04-Helm.png | 04-Exterior.png |

For each pair log the elapsed time or tick, vessel X/Z, heading, speed and storm-centre X/Z. If a pair differs by more than one second, repeat it or flag the mismatch. Capture an extra helm frame during bow wash if possible without losing the matched pair.

## Send back the evidence

Attach the **eight original, full-resolution gameplay PNGs** in your reply, plus a comparison sheet with one row per stage, helm left and exterior right. Include the three diagnostic PNGs separately. If attachments are limited, show the sheet inline and provide a ZIP with the originals. Use unedited Unity captures. The supplied JPG and MP4 are offline references only.

Report the integrated commit, Unity and HDRP versions, graphics API, quality preset, FOV, test results, and any capture limitations. Check for a narrow stem or cap, visible box edges, rain inside the cabin, clouds drawing over the mast, abrupt transitions and the storm disappearing on entry. If a defect remains, keep the failing frame and explain what differs. If you fix it, recapture the same pair. If Unity cannot render, report the blocker and leave visual verification open.
