# The button on the Northbound's bridge

On the Northbound's bridge, on the console along the starboard windows and beside the red mug, sits a big red button. Its sign says **DO NOT PRESS**.

Stand in front of it, look at it and press **E**:

- The ship blares: rave music with sirens and her own horn, loud over the whole deck.
- Coloured lamps sweep the pot deck and the bow, laser beams fan out over the sea, and spots of light turn on the walls of the bridge.
- Everybody aboard hears and sees the same, and is told who pressed it.
- Everybody with empty hands dances, and **left click on the beat** adds a move, as under [the disco ball](Sea-Junk.md#the-disco-ball).
- The button stays down until somebody presses **E** on it again. That stops everything.

It costs nothing, changes nothing about the fishing, and works only at sea. If the disco ball is on, the button takes over from it.

The music goes quiet while an alarm sounds or somebody calls on the radio. In a tutorial the button does nothing and is not offered.

**Flashing light.** The lamps brighten once a beat, which is twice a second. More than three flashes a second can bring on a seizure, so do not raise it. With **Fewer flashes** in the settings the lamps, the beams and the spots of light stand still and do not pulse. Only the colours drift, once around in 16 seconds. `RavePressed` checks the lamps' brightness and colour in every second of the tune, also where it starts over. Nobody has measured the whole picture on screen, with everything moving at once.

## Where it is made

| File | What it does |
| --- | --- |
| [Rave.cs](../Assets/Minnow/Core/Rave.cs) | Rules: who can press it, how bright the light is and which colour it has |
| [Party.cs](../Assets/Minnow/Core/Party.cs) | The party itself, shared with the disco ball: the host owns it, everybody hears one beat, and the moves |
| [RaveView.cs](../Assets/Minnow/Runtime/RaveView.cs) | Lamps, laser beams, and the spots of light on the bridge |
| [SeaTrial.Party.cs](../Assets/Minnow/Runtime/SeaTrial.Party.cs), [SeaTrial.Junk.cs](../Assets/Minnow/Runtime/SeaTrial.Junk.cs) | Music and dancing, and the hint and the key |
| `RaveButton` in [models.py](../Tools/Quay/models.py) | The button. `rave` in [screens.py](../Tools/Quay/screens.py) draws its sign |
| [rave.py](../Tools/Sound/rave.py) | Writes the music, `DeckAudio/Rave.wav`. All of it is made there except the horn, the game's own CC0 recording `TugHorn` |
| `RavePressed` in [SeaJunkScenarios.cs](../Assets/Minnow/Tests/SeaJunkScenarios.cs) | The check: who can press it, stopping, taking over, and how often the lamps brighten. `PartyStalls` checks that a bad connection does not blink the party |

After a change to the model, generate Sea Trial again. A scene generated before the button existed does not start at all, because `ShipView.GearNames` requires `RaveButton`.

## Values

| Name | Value | Meaning |
| --- | --- | --- |
| `Rave.On` | 2 | `Party.On` while the rave lasts. The disco ball uses 1 |
| `Rave.Reach` | 1.6 | Metres from the eyes to the button to press it |
| `Rave.Aim` | .94 | How straight they must look at it: within 20 degrees |
| `Rave.Low` | .3 | Share of the light left just before the next beat |
| `Rave.Fade` | .17 | Seconds in which the light of a beat falls to about a third |
| `Rave.Slow` | 16 | Seconds once around the colours with fewer flashes, as long as the music |
| `Rave.Button`, `Speaker` | | Middle of the button, and where the music comes from: over the bridge windows. Deck metres |
| `Rave.Glow`, `Shade` | 0 to 1 | Brightness, and place on the wheel of colours, at a time in the music |
| `NorthboundHull.RaveBox` | 2.86, .82 above the bridge floor, 7.1 | Foot of the button. A mug that slides bumps into it, see `LooseProps` |
| `JunkAct.Rave` | | What a guest asks the host for |
| `Watch.PressRave` | | The host's answer: starts, takes over or stops |
| `Watch.StartParty` | | Changes the party for both the ball and the button |
| `RaveView.Washes`, `Lasers` | 4, 10 | Coloured lamps over the deck, and laser beams |
| `RaveView.Long`, `Wide` | 70, .045 | Length and width of a beam, metres |
| `RaveView.Bar` | 45° | Turn of the sweep in one beat: there and back in two bars. With fewer flashes nothing sweeps |
| `RaveView.Day`, `Dark` | .6, 9000 | Light of a lamp on the deck: share of the daylight, and what it adds to that, lux |
| `RaveView.LaserDay`, `LaserDark` | .5, 6000 | The same for how bright a beam is, nits |
| `root`, `dots`, `washes`, `lasers`, `beams` | | Holder of all of it, spots of light, lamps, beams, and a material for each beam |
| `raveView` | | The lights on this screen. Built at the first rave |
| `NorthboundView.cap`, `PressRave` | 9 mm | The red cap, and how far down it stays |
| `ShipView.Crabber` | | The Northbound's own root, which the lights hang on |
| `minDistance`, `maxDistance` in `ShowParty` | 18, 110 | Metres to which the music is at full strength, and at which it is gone. The disco ball has 4 and 55 |
| `Hush`, `loud` | .2 | Share of the music left under an alarm or a radio call, and the share now |

In `rave.py`:

| Name | Value | Meaning |
| --- | --- | --- |
| `R` | 24000 | Samples a second |
| `BEAT` | 12000 | Samples in a beat: 120 beats a minute, which the dancing is judged against |
| `N` | 32 beats | Length of the loop, 16 seconds |
| `HERE`, `RES` | | Folder of the script, and the game's `Resources` |
| `rng` | seed 7 | Random numbers, the same every time |
| `LATE` | .24 | Seconds until the horn's recording is at full strength |
