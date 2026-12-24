# Playing online with a join code

The host gets a short code, the friends type it in, and Unity's servers (Unity Relay) pass the traffic between them. Nobody needs an IP address, a VPN or a router change. Joining by IPv4 address still works as before.

**Tested on one PC on December 22, 2026.** The Unity tests passed, and a second window joined a host with a real code. Not tested yet: two PCs or internet connections, more than one guest, a long session, a lost connection, and a company or test company online.

## Play

**Host:** in the main menu leave **Get a join code for friends** ticked when you start a company or a test company. In practice, choose **Start with friends**. The code is at the top of the port desk and at the bottom left of the F1 menu, with a **Copy** button. It lasts until you stop hosting. Every new session has a new code.

**Guest:** choose **Join a crew** and type the code. For a practice or a test company, join from the same page the host started it on. Capitals, spaces and dashes do not matter. A full IPv4 address in the same box connects directly instead.

Anyone with the code can try to join, so share it only with your crew. The game remembers the tick box. Learn to fish and the plain **Start** buttons in practice never use the internet.

Join codes cover everything in the main menu except the other practice decks. The trials with their own scene, such as Processing and Needle Sound, still use an IPv4 address.

## Set up Unity once

1. The Unity project needs `com.unity.services.multiplayer` 2.1.2. `Tools/Install.ps1` adds it to a new project. In an existing one, close Unity and add `"com.unity.services.multiplayer": "2.1.2",` under `dependencies` in `Packages/manifest.json`. The game does not compile without it.
2. In that same Unity project, open **Edit → Project Settings → Services** and link a Unity Cloud project. The link is stored in the Unity project's settings, not in this repository.
3. Build again after linking. A build made earlier says that join codes need a linked build.

Version 2.1.2 is the newest one that accepts the game's Unity Transport 2.5.2. From 2.1.3 it asks for Transport 2.6.0 or later.

## Messages

| Message | What to do |
| --- | --- |
| Join codes need a build linked to Unity Cloud | Do steps 2 and 3 above, or use the IPv4 address. |
| That is not a join code or an IPv4 address | Check the typing. Codes use only 6 7 8 9 and B C D F G H J K L M N P Q R T W. |
| No crew is using that code | Ask the host for the code shown now. |
| Unity Relay could not set up the game | Unity answered but refused. The word in brackets is its reason, such as `RateLimited` after too many tries. Wait a minute and try again. The full error is in the player log. |
| Could not reach Unity's servers | Check the internet connection. The full error is in the player log. |

## How a guest sees the boat move

The host sends where everything is 25 times a second. A guest's screen plays those updates on a clock of its own, a little behind the host. Before, it timed them by the frame on which they arrived, so the boat stopped and caught up. The clock learns how late updates tend to be and shifts by at most a fifth of its speed. When the host's game freezes, its clock loses that time for good, and two late updates in a row make the guest's clock follow at once. If one is late or lost, the boat carries on along her course for up to 60 ms, and people and loose things wait. After a new trip, a rescue scene or a boat put down elsewhere, it starts afresh. The host's own screen is unchanged.

`dotnet run -c Release --project Tools/Checks -- playback` compares the old and the new motion on seven simulated connections. It has not been tried in Unity yet.

| Name | Where | Meaning |
| --- | --- | --- |
| `Playback<T>` | `Core/Playback.cs` | The clock and the updates waiting to be shown |
| `kept`, `Kept` = 16 | `Core/Playback.cs` | Those updates, and the most it holds |
| `wait` | `Core/Playback.cs` | This PC's time minus the host time to show, seconds |
| `Learn` = .002, `Early` = .1 | `Core/Playback.cs` | Seconds the delay shifts for a late update, and the share of updates that may be later than it allows for |
| `Ahead` = 3 | `Core/Playback.cs` | Ticks of 20 ms the boat may carry on without an update |
| `Lost` = .25 | `Core/Playback.cs` | Seconds the clock may be off before it jumps instead of drifting back |
| `seen`, `late` | `Core/Playback.cs` | Newest update at the last frame, and by how many seconds the last one was later than the delay allows for |
| `drawn`, `Tick` | `Core/Playback.cs` | Time of the last frame, and the host time on screen in ticks |
| `playback` | `SeaTrial.cs` | The guest's `Playback` of snapshots. Unused by the host |
| `shownFrom`, `shownShare` | `SeaTrial.cs` | The update the picture starts from, and how far it is to the next. Up to 2.5 when that one is late |
| `reach` | `SeaTrial.Accept` | Metres the boat could have sailed since the last update. A longer jump is not smoothed |

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `Guests` = 5 | `SeaTrial.Online.cs` | Players the relay lets in besides the host. |
| `online` | `SeaTrial.Online.cs` | The host's tick box. |
| `dialing` | `SeaTrial.Online.cs` | True while waiting for Unity's servers. |
| `dialNumber` | `SeaTrial.Online.cs` | Number of the latest attempt. Answers to older or cancelled attempts are ignored. |
| `signIn` | `SeaTrial.Online.cs` | The sign-in in progress or last finished. A retry waits for it instead of starting a second one. |
| `Stale` | `SeaTrial.Online.cs` | True when this attempt was cancelled or the scene closed. It then asks Unity for nothing more. |
| `joinCode` | `SeaTrial.Online.cs` | The host's code. Empty for guests and direct games. |
| `Busy` | `SeaTrial.Online.cs` | True while connecting, playing or closing a session. The start buttons are off. |
| `Dial` | `SeaTrial.Online.cs` | Signs in, creates or looks up a code, then calls `Connect` again with the route. |
| `route` | `SeaTrial.Connect` | The way through Unity Relay. Null on a direct connection. |
| `direct` | `SeaTrial.Connect` | True when connecting by IPv4 address. |
| `udp` | `SeaTrial.Connect` | The typed port. Checked only on a direct connection. |
| `code` | `SeaTrial.Connect` | The guest's code after tidying. Null when hosting or direct. |
| `Letters` | `Core/JoinCode.cs` | The characters Unity uses in join codes. |
| `JoinCode.Read`, `JoinCode.IsAddress` | `Core/JoinCode.cs` | Decide whether the typed text is a code or an address. |
