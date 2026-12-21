# Bell Point • Continuous lighthouse sweep

The screen in 0fb44b3 shut the beam off for nearly nine seconds per turn. This revision removes that cutoff. The optic keeps turning at 30° per second. Solid surfaces stop the light, and scattered light softens with distance. The steady lantern, navigation, four berth lights, buyer clock, boat and water simulation are unchanged.

## Visual review

The 12-second clean clip follows the original night approach from simulation second 346. The optional review file uses one video with three synchronized views, so switching versions preserves the exact frame. Select **Terrain** or press **3** for the new treatment. The range display reports simulated centerline reach. The controls allow pausing and stepping either direction.

| Time | What to check |
|---|---|
| 2.16 s | The beam sweeps over water with a soft outer edge. |
| 4.84 s | The shaft crosses above the roofs without switching off. |
| 6.36 s | The stack catches the centerline about 48 m from the lamp. The helm window post partly obscures the point of contact. |
| 8.76 s | The beam reaches the hillside and fades against it. |
| Around 10 s | Looking nearly along the beam from behind, the tower briefly hides its projected length. The light stays on. |

The preview uses an offline renderer with the same static geometry and distance table as the Unity implementation. The preview's camera-facing shaft and the HDRP depth pass differ. Their lighting and reflections still need comparison in Unity.

## What changed

The first night launch builds a 1,440 × 25 single-channel distance texture from the BellPort triangles. Bearings wrap through north every quarter degree. Each row represents a different vertical slope. This includes the ridge and kiln, with no need for collision proxies on the scenery. The two renderers compare each nearby depth before interpolating so the edge of one obstacle can cross part of the beam. The Unity spotlight stays on through the full turn. Its near shadow plane starts outside the glazing.

The table covers static BellPort surfaces. Moving boats and gear are outside that table. Camera depth and dynamic spotlight shadows need checking separately. The map adds approximately 141 KiB of raw texture data. Profile its one-time generation on first night launch.

## Unity review

Use the bundle with a checkout containing base 05fe55d31171bd6c98248ffcceae936dc3eee359. It contains offshore, fog, night, the superseded cutoff and this follow-up on design/1.5-bell-bank.

```sh
git bundle verify /path/to/Bell-Point-Continuous.bundle
git fetch /path/to/Bell-Point-Continuous.bundle refs/heads/design/1.5-bell-bank
git diff --stat 0fb44b3 FETCH_HEAD
git worktree add --detach ../bell-continuous-review FETCH_HEAD
```

Alternatively, copy Overlay into a clean checkout of the base. Use only one import method. Generate Sea Trial, then choose **Minnow → Practice → Build Bell Bank from Sea Trial**. Press **P** at the pier. Check two complete turns from the helm and an unobstructed view. Compare at the kiln, on the ridge and through north. Inspect clipping behind mullions, light leaks, highlight shimmer and shadow cost. Repeat F8 and P, then return to Sea Trial. Confirm there is one HDRP water surface and that the range texture is released on scene unload.

Unity compilation, EditMode, PlayMode, performance and HDRP capture remain open. The portable geometry trial checks 36,000 table entries, compares 72 direct triangle casts to within 5 cm, and verifies open water, the kiln and the western ridge. The included logs also cover the Bell Bank suite and general checks.

## Reproduction

Use the prerequisites and night export commands from Docs/BellBank/Bell-Quay-Night.md through the harbor export. Re-run the beacon export for beam.f32. Use a fresh directory for the frames.

```sh
dotnet run -c Release --project Tools/BellBank -- --beam
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/BellBank -- --beacon "$out"
python3 Tools/BellBank/beam_watch.py "$out" 1152 continuous
bash Tools/BellBank/encode-beam.sh "$out"
```

To also rebuild the switchable review, supply the same 300 frames in original and revised from e9f254d and 0fb44b3 respectively, using the matching renderer from each commit and the same beam_watch.py camera. The older cutoff renderer needs its own sector.json from that revision. Run the encoder again and check the HTML with Node, Playwright and a Chromium binary that supports H.264.

```sh
node Tools/BellBank/check-beam.cjs "$out" /path/to/chromium
```
