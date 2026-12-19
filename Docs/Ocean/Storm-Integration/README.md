# Unity storm integration • 0.9.4

Start with the [Unity assignment](Minnow-0.9.4-Unity-Storm-Prompt.md). It covers the moving squall fix in [8c4f949](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/8c4f949612070d72e88fb45df32d1c610140d6c1) and the [ocean integration notes](../../Ocean-0.9.4.md).

Use the [23-second comparison video](Minnow-Squall-Playback.mp4) and the image below as offline references. The playback copy keeps all 575 frames at 1152 × 648 and 25 fps. The revised bank appears at 0:03 and the helm sequence begins at 0:08. Compare the lower image with the Unity test capture at 560 m.

![Previous and revised storm profiles from the same camera](Minnow-Squall-Profile.jpg)

Return eight original gameplay screenshots in matched helm and exterior pairs, a comparison sheet, and the three HDRP test captures. Report the build, settings and any mismatches.

## Original MP4

The playable copy above is ready to open after a normal Git checkout. For pixel-level comparisons, the two files in `Original/` contain the exact original MP4 split to fit the upload limit. Git LFS is unnecessary. To reconstruct it, run one of the following from this directory, with the output file outside the checkout.

**Windows PowerShell**

```powershell
cmd.exe /d /c 'copy /b "Original\Minnow-Squall-Revised.mp4.01"+"Original\Minnow-Squall-Revised.mp4.02" "%TEMP%\Minnow-Squall-Revised.mp4"'
Get-FileHash "$env:TEMP\Minnow-Squall-Revised.mp4" -Algorithm SHA256
```

**Linux or macOS**

```sh
cat Original/Minnow-Squall-Revised.mp4.01 Original/Minnow-Squall-Revised.mp4.02 > "${TMPDIR:-/tmp}/Minnow-Squall-Revised.mp4"
shasum -a 256 "${TMPDIR:-/tmp}/Minnow-Squall-Revised.mp4"
```

Expected SHA-256 is `01a27c8e7d02729ce4e5ab63bc045bc49f734d064c4bcea7b1f1ff8a694e70f6`.
