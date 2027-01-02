# Sound pass

What was silent or wrong, and what plays now. Every recording is CC0, which allows use in a commercial game. Sources and recordists are in [Recorded-Sound-Credits.md](Recorded-Sound-Credits.md).

Nobody has judged these by ear yet. The takes were picked from their descriptions, loudness curves and spectrograms.

| When | Before | Now (`Resources/DeckAudio`) |
| --- | --- | --- |
| Someone is shoved | Silent | `Shove0` or `Shove1`. The same one can play twice in a row |
| Someone is grabbed | Silent | The existing `HitGloves` |
| Someone is thrown | Silent | `Whoosh` |
| Someone falls down | Silent | `Thud` |
| A line is cast, a line parts | Silent | `Cast`, `Snap` |
| A storm is overhead | Wind and rain only | Also `Thunder0`, `Thunder1`. None in Ice Strait's snow |
| The keel strikes bottom | A breaking wave | `Scrape` |
| Net closed at the bottom | Six seconds of engine | `Clunk` |
| Longline snags or crosses | Engine, or 13 seconds of wind | `Groan` |
| Longline emergency stop | Six seconds of engine | `Clunk` |
| Longline end goes in, net scooped | Seven seconds of spray | `Splash` |
| Crab pot launched, landed | A latch | `Splash`, `Clunk` |
| Winches and conveyor motors run | A two second take that faded out and in | `WinchRun`, a seamless loop |
| Crab tank pump | A generated hum | The existing `Bilge` recording |
| Dice roll | Six seconds of engine | `Dice` |
| A beer is opened, a cigarette lit | A latch, a wiper blade | `Can`, `Lighter` |
| Rock paper scissors slap | A fish hitting the deck | `Smack0` or `Smack1`. The same one can play twice in a row |
| A mug or plate breaks on the floor in a storm | A latch | `Smash` |
| Anchor dropped or raised | Silent | `AnchorChain` |
| The captain holds H at the wheel | Silent | `Horn`, a seamless loop. See [Horn](Horn.md) |
| Bell buoys at Bell Bank in the main game | A bell every 4 seconds | A bell every 30 seconds |
| Engine on the two big boats | Same as Tin Minnow | Same recording, slower and deeper |

## Numbers to tune

| Name | File | Value | Meaning |
| --- | --- | --- | --- |
| `BigEngine` | `SeaTrial.DeckSound.cs` | 0.72 | Engine speed and pitch on the big boats, as a share of Tin Minnow's |
| `BellPause` | `BellScenery.cs` | 30 s, 4 s in the fog and night practices | Time from one bell buoy's stroke to the other's. The practices are steered by ear |
| `ThunderFrom` | `SeaTrial.StormSound.cs` | 0.6 | Storm strength, 0 to 1, from which it thunders |
| `nextThunder` | `SeaTrial.StormSound.cs` | 4 to 11 s, then 16 to 44 s | Time of the next clap |
| `thunderGain` | `SeaTrial.StormSound.cs` | 0.35 to 0.75 | Loudness of each clap |
| `heardRail`, `heardTable`, `heardDown` | `SeaTrial.Northbound.cs` | | Pot at the rail, crab on the table and pots on the bottom in the last frame. A change picks the sound |

The third number of each `Spot(...)` call is that sound's loudness, 0 to 1. All sounds follow the existing volume sliders. Thunder, engines and winches also dip while someone talks on the radio.
