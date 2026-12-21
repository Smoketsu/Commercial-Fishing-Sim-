> Archived comparison only. The cutoff was removed in the next revision. Follow [Bell Point continuous sweep](Bell-Point-Continuous.md) to build the current treatment.

# Bell Point lighthouse • Shoreline correction

The light still rotates once every 12 seconds. A fixed screen prevents the rotating beam from crossing the inner pier, kiln and ridge. Its light fades in over half a second from 018° to 033°, stays at full power through 094° and fades out by 109°. The lantern and tower illumination remain steady. The atmospheric beam has a softer core and fades out at the spotlight's 510 m limit.

## Review

Both shots use the same 300 positions from the recorded return, starting at simulation second 346. Look at the outer water near 2 seconds and the skyline over the kiln at 5–7 seconds. The comparison puts the original above the revision. The clean helm view shows the full window. Both are offline 3D renders using vessel and harbor sound, without the buyer overlay or dialogue. The simulation, payout and navigation route are unchanged.

## Integration

The bundle targets `design/1.5-bell-bank`. It includes the offshore, fog and night returns above base `05fe55d31171bd6c98248ffcceae936dc3eee359`, plus this correction. From a repository with the base, inspect in a separate worktree.

```sh
git bundle verify /path/to/Bell-Point-Screen.bundle
git fetch /path/to/Bell-Point-Screen.bundle refs/heads/design/1.5-bell-bank
git diff --stat e9f254d FETCH_HEAD
git worktree add --detach ../bell-point-review FETCH_HEAD
```

Alternatively, use the Overlay directory on a clean copy of the base. Follow the night exercise instructions in Docs/BellBank/Bell-Quay-Night.md for scene generation and controls. At the pier use P. Watch two full turns on approach and again inside the lamps. Verify the spotlight and beam fade together, the lantern stays visible and the moving light never sweeps the kiln. Check for beam bleed through window posts, water flicker and exposure changes. Reset with F8 and confirm the start sky and lights return. Unity compilation, EditMode, PlayMode and HDRP captures are outstanding.

## Verification and reproduction

The portable test checks the screen at 0.1° increments and tests the projected center and both edges of the 7° cone at 5 m intervals from 25 m to 510 m against Bell Water land polygons. It checks a static chart footprint. It cannot detect new 3D obstacles, reflections or visual occlusion. Recheck the angles if the headland or pier moves.

```sh
dotnet run -c Release --project Tools/BellBank -- --screen
dotnet run -c Release --project Tools/BellBank
dotnet run -c Release --project Tools/Checks
```

For the helm shot, build fresh night data through the Blender step of the night instructions. Regenerate the beacon export for the new sector table. Use an empty revised frame directory. For the optional comparison, use the renderer from e9f254d with the same beam_watch.py to generate the original frames first.

```sh
dotnet run -c Release --project Tools/BellBank -- --beacon "$out"
python3 Tools/BellBank/beam_watch.py "$out" 1152 revised
bash Tools/BellBank/encode-screen.sh "$out"
```
