# 1.1.1 • Tin Minnow deckhand take

Please return a playable, continuous first-person Unity recording of the guest running the winch with a separate skipper. Keep the HUD, sound, moving hull, full drum limit and empty brake in frame. A complete take starts at zero, shows a moving set to 110 m, pauses at capacity, recovers all the empty web and holds at zero. Include a second short rescue take. Do not substitute a contact sheet, the underwater concept or a solo Editor run.

## Automated pair

Use **Minnow → 1 Generate and open Sea Trial** and **Minnow → 2 Build Windows test player**. Keep the Development build enabled. Run from the repository root with Python 3.9+ and a fresh destination for each run. Point --player to the actual build if it lives in the integration project. Allow about 2 GB per run and leave both windows unminimized. No FFmpeg installation is required.

```powershell
python Tools/NetPair/pair.py C:\Temp\Net111-Set --player C:\FishingTrial\Build\SeaTrial\Minnow.exe
python Tools/NetPair/pair.py C:\Temp\Net111-Rescue --player C:\FishingTrial\Build\SeaTrial\Minnow.exe --rescue
```

The launcher starts two Windows players on loopback UDP 17771 using the same build and the real NGO practice session. The host writes a ready file before the guest starts. The script positions the crew once, then sends normal helm commands, owner requests and held inputs. It turns to port using the physical vessel, eases off and allows recovery after a full brake. It never sets deployed length, edits water or moves the hull. The guest looks between the controls and the web through the regular first-person camera. The rescue drill separately stages a stumble at the stern during payout and uses the existing grab/release RPC. It must show a rescue grip and a braked, unattended drum before set-down. Inputs are scripted, so repeat with people for control feel, timing and voice.

The launcher requires both results, checks the recorded phase sequence on both seats and rejects a cut, reset, crew change or short set. The runtime requires a peak marker separation over 15 m on the moving set. Pickup and purse closure are outside this test. Expect roughly two minutes plus launch time. On timeout, retain the partial files and report the last inputs, drive state, length and load. Check for a startup failure, a stalled render window or a clutch yielding repeatedly before retrying.

## Human pass

With two people on separate PCs, launch the deckhand development player with the following optional recording flag. Select Join net rig normally. The other player hosts net practice, steers around the set and slows before recovery. Use standard E, LMB and Shift + LMB controls. Record one fresh set per run, leave the game after the final hold, then encode. This mode only captures the screen and CSV, up to ten minutes. For live game sound use the usual gameplay recorder with the crew's consent.

```powershell
.\Build\SeaTrial\Minnow.exe -net111 record C:\Temp\Net111-Human -screen-fullscreen 0 -screen-width 1280 -screen-height 720
python Tools/NetPair/pair.py C:\Temp\Net111-Human --encode
```

Observe if either hand obscures the brake or needle, the grip slides as the lever reverses, or the arms intersect the console when looking aft. Verify the normal rod grip and empty hands after release. Listen for hydraulic load, the drum and relief. Check Gear mute, voice ducking, and quiet after disconnect. Repeat the manual second-seat stop, rescue, link-loss and swell checks in the [corrective plan](../../Docs/Commercial-Net-Fishing-1.1.md#two-player-corrective-pass).

## Evidence to return

- Return **Net-Deckhand.mp4** and **Net-Rescue.mp4** if FFmpeg is present. Otherwise attach the self-contained **Net-Deckhand.avi** and **Net-Rescue.avi**. The built-in Python writer uses Motion JPEG and optional PCM. No installer is needed. Keep the movies out of Git history. Use the same GitHub prerelease asset workflow as the longline captures and post direct download links in the [1.1 reply](../../Docs/Integration-Reply-1.1-commercial-nets.md).
- Include tested SHA, Unity version, host/guest result.txt and frames.csv, console failures, longest frame gap, and sound availability. The scripted guest attempts stereo listener capture. Verify the recording by ear. Label two processes on one PC separately from two people on independent PCs. If the second pass is unavailable, send the scripted take first.
- Frames target 15 Hz. The packager holds the last displayed frame through gaps to preserve elapsed time. If stalls exceed half a second or HUD text clips, return the evidence and repeat at lower rendering cost. Recording adds GPU readback and JPEG work. Use a separate unrecorded session for performance numbers.
