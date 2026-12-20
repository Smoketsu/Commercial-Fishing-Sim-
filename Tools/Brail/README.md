# Tin Minnow • First lift

A stand-alone 24-second rehearsal for Commercial Net Fishing 1.1, set at the port quarter. The film cuts between the winch, the rail, the pole and the trip line. Each view looks through a crew member’s eyes.

## Try it

Open [Crew-Drill.html](Crew-Drill.html) from the checkout in a desktop browser with H.264 and AAC support. Press the gold control or Space. Watch film runs the sequence without stops. The drill controls playback of recorded motion. You can change when the crew proceeds and whether the hopper is ready. The scoop follows the filmed path.

1. Press Start drill, watch the last web come in and set the brake when the drum stops.
2. Hold for one stroke of the rail ratchet. Release and hold again. The keeper holds the gathered web while the crew changes jobs.
3. Hold to lower and sweep the brail, the smaller scoop carried on the boom. Release midway to hold position. Resume and call the winch operator for the lift.
4. Look for the open palm. It means hold. After the hand drops, pull and hold until the bag opens. An early attempt leaves all four fish in the brail.
5. Try **Fill one slot** before release. With three slots free the receiver cannot take the whole batch. Select **Clear hopper**, then pull again. The toggle stands in for another player clearing the intake.

## Crew plan

For two players, let one operator brake the drum, work the hoist, check the hopper and reach the trip line. The other gathers the web and guides the pole. A holding brake and latched strap let them change stations. A positioning assist could hold the load during a handoff. The trial models the hold through paused footage. It does not simulate walks between stations.

With four players the helm keeps the pocket on the working side, the operator controls the drum and boom, the rail hand steers the scoop and the receiver checks space before pulling. A fifth can tend the web independently. A sixth can clear the intake and call capacity. The review captions, take-up percentage and offsets are diagnostic. Use the keeper, swing, visible hand signal and line tension as the main cues in play.

## What was measured

The incoming set contains nine tags at 29.50 seconds in Underwater-set.csv. This trial follows tags 1, 3, 6 and 8 through one lift. Five stay in the pocket. The 24 seconds are compressed for review. The receiver is a four-slot mock. No economy or inventory is written.

- motion.py integrates horizontal basket motion every 5 ms. It uses a small-angle pendulum approximation with 0.82 m effective length, boom acceleration, prescribed wave forcing, and extra stiffness and damping from a guided pole. The comparison switches off that guidance with identical inputs. The tuning illustrates a possible game feel. It has no field calibration.
- The boom, pole grips, strap, net shape, steering input and release are directed animation. A raised fold of web keeps its bottom below the scoop. Fish swim along staged paths, then drop with gravity and a scripted bounce. The renderer uses a stylized vessel mock-up. It does not solve full cloth, hand contact, hydraulic loads or hull response.
- check.py samples the approach and release at 100 Hz and estimates the dip clearance against mesh sections at 20 Hz. These are geometric estimates for this take. They do not guarantee collision-free motion on other approaches. Read checks.txt and crew-path.csv for the numbers. Positions are deck-local metres with Y up.
- Trial/Trial.cs is a separate .NET 8 mock of host decisions. A full strap and successful sweep permit loading. Release requires power rearmed after a stop, a current request, a ready signal, room for the whole load, at least 0.32 m of pull, speed below 0.30 m/s and a 0.28 m envelope inside the hopper. These are game test values. The mock accepts once on release. Film counts advance as fish cross the lip. A live receiver would reserve before opening and commit individual arrivals against their original IDs.
- Before Unity integration, check reach and visibility on the actual deck, lifting with the helm moving, interruptions during the drop, disconnects, competing controls and duplicate requests under latency. The live player controller, network and persistent ledger are outside this trial.

## Reproduce

From `Tools/Brail`, use .NET 8 for the mock and Python 3 with NumPy, ModernGL, cairocffi, Linux EGL, Cairo and FFmpeg with libx264 and AAC for the render. DM Sans and DM Mono are the preferred fonts. Audio-credits.md identifies the recorded cues.

```sh
python3 check.py
dotnet run --project Trial/HaulTrial.csproj
python3 mix.py
bash make.sh
bash finish.sh
```

The last command replaces the [tracked film](../../Docs/NetFishing/Minnow-1.1-Brail.mp4). The included checks.txt and trial.txt capture the local test results.
