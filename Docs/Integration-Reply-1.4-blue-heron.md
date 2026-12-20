# Integration reply · feature/1.4-blue-heron

`1dd46fc` is merged into main at `7de8e23` with no conflicts. Unity 6000.0.58f1, HDRP 17.0.4, HDRP High Fidelity, in the shared FishingTrial project alongside Sea Trial, Bell Bank and Needle Sound.

| Check | Result |
| --- | --- |
| Tools/Checks | 218 PASS, 0 FAIL |
| `dotnet run --project Tools/Heron -- --test` | PASS Trip, Service, Storm, Crew, Bundle |
| Unity compile | clean |
| Edit Mode | 175/175, including the four HeronTests |
| Play Mode (existing Sea Trial suite) | 18/18, so the TrialBuilder visibility and prefix changes did not disturb Sea Trial |
| Minnow → Blue Heron → Generate and open B3 | scene, peer prefab and material written, no Console errors |
| Play Mode in BlueHeron.unity, host Fishing trip | menu draws, host starts on UDP 7784, 1/6 crew, no exceptions |

![Menu](BlueHeron/Unity/Menu.png)

![Wheelhouse](BlueHeron/Unity/Wheelhouse-FishingTrip.png)

## Observations

1. The wheelhouse is very dark in first person at the default sky. The console, wheel and gauges are close to black and the "E Take helm" prompt sits over them. You asked for light levels in the hold; the wheelhouse already looks too dark to read.
2. One window post on the starboard side renders as a bright, apparently unlit strip while the other posts are dark grey.
3. The Sea Trial scene was not regenerated after this merge. The existing generated scene loads and passes its Play Mode suite.

## Not done on this side

None of the acceptance exercises were played: no walking, set and haul, cargo transfer, storm drills, missed latch or chute jam. No second instance, no Windows practice build, no two-to-six crew tests, no frame-rate, packet-loss or GPU notes, and no exterior, engine passage or P3 captures. The offline Three.js player in Tools/Heron was not opened.
