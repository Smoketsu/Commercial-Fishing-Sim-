# Crew voice

Voice travels through the game's own connection between the host and guests. There is no separate voice service, and nothing is recorded or saved.

## How it plays

- **Nearby.** With the mic on, crew within 18 m hear you. You get quieter from 2 m out and are silent at 18 m, so someone who drifts off fades away.
- **Radio.** Hold V and the whole crew hears you at full volume, at any distance. Ghosts can only use the radio.
- **Where.** At sea and in port, both at the desk and walking the quay. Not while the game is syncing, during a recovery, or after a failed save.
- **Muted.** Nobody hears you while the F1 menu, the order wheel or the voice settings are open, or while another window has focus.

## Turning it on

At the pier, choose **Crew voice** on the desk. At sea, press F1 and choose **Crew voice and per-player volume**. Pick a microphone or leave it on **System default**, then choose **Enable microphone**. The game turns it on again next time, until you turn it off. The choice is saved for the Windows account, so anyone else who plays on it starts with the mic on too. If a mic fails, choose **Try the microphone again** or **Turn microphone off**.

Talk while the settings are open. The bar shows what the mic hears, and only sound that passes the yellow line is sent. Move the threshold left if normal talking does not reach it.

## What the mic readout means

| Readout, top right or on the desk | Meaning |
| --- | --- |
| Mic off | The mic was never turned on, or it failed. It shows for 20 seconds after joining and after each departure if you have company, and stays if the mic failed. |
| Mic on · No sound from it | The mic is open but has been completely silent for 4 seconds. Check its mute switch, the chosen device, and Windows microphone privacy. |
| Mic on | Listening. The line under the words moves with your voice. If it moves but never says Speaking, lower the threshold. |
| Mic on · Muted while settings are open | Close the voice settings to be heard. |
| Mic on · Hold V to talk | You are a ghost, so only the radio works. |
| Speaking · 2 in reach | Your voice is being sent, and two crewmates are close enough. |
| Speaking · Nobody in reach | Your voice is being sent, but everyone is more than 18 m away. Hold V. |
| A crewmate's name | They are talking, and this is where they are. Yellow is radio, green is nearby. |

"In reach" is about distance. It cannot tell whether a crewmate has muted you or turned their sound down.

## Settings and variables

Saved for each Windows account under `minnow.deck.`:

| Key | Meaning |
| --- | --- |
| `mic` | 1 if the player turned the mic on, 0 if off. Default 0, so a mic never opens before the player asks. |
| `input` | Name of the chosen microphone. Empty follows the system default. |
| `threshold` | Loudness in dB that nearby speech must reach to be sent, -65 to -30. Default -49. |

In [Comms.cs](../Assets/Minnow/Core/Comms.cs) and [VoiceInput.cs](../Assets/Minnow/Core/VoiceInput.cs):

| Name | Meaning |
| --- | --- |
| `Speech.Range` = 18 | Metres at which nearby speech ends. The host checks it, and playback fades to zero there. |
| `Speech.Rate` = 16000 | Audio samples per second on the network. |
| `Speech.Samples` = 320 | Samples, and bytes, in one 20 ms packet. That is 16 KB/s for each listener while someone talks, before headers. Silence is not sent, except while V is held. |

In [SeaTrial.Voice.cs](../Assets/Minnow/Runtime/SeaTrial.Voice.cs):

| Name | Meaning |
| --- | --- |
| `capture`, `device` | The open microphone's sound buffer and name. An empty name is the system default. |
| `meterDb` | Loudness shown by the bar, in dB. It falls slowly so a peak stays visible. |
| `SoundDb` = -70 | Loudness in dB that proves the mic delivers sound. |
| `micHeard`, `micSilent` | Whether the open mic has delivered any sound, and the seconds without it so far. |
| `micTried` | This connection has already restored the player's saved choice. |
| `micNotice` | Time until which the "Mic off" reminder may show. |
| `ShownScreen` | The screen on show, in [SeaTrial.Payday.cs](../Assets/Minnow/Runtime/SeaTrial.Payday.cs). It stays on the desk while a purchase reaches guests, so voices do not skip. |
| `Scripted` | A test script or recording is playing, so no mic may open. |
| `voiceShown` | Last frame that drew the voice settings. The mic is muted and tested while they show. |
| `transmitUntil`, `previousRadio` | Time until which the readout says you are being sent, and whether by radio. |

Scripted test runs and storm recordings never use a microphone.
