# Main menu, keys and the first trip

![Picture of the menu made in Blender from the game's own models](MainMenu/Scene.jpg)

This is a picture made in Blender, not a screenshot. The boards, the page panel and the moving animals have not been seen in Unity yet.

## The menu

The options hang on a bell buoy in Gull Inlet. Click a board, or use the arrow keys and Enter. The buoy lurches and its bell rings. Esc goes back a page.

| Board | What it does |
| --- | --- |
| Continue | Opens your newest company. Shown once you have one |
| Start a company | Name a new company or pick a saved one, and choose whether friends get a join code |
| Join a crew | Type a join code or the host's IP address |
| Learn to fish | Solo rod practice beside a school that stays put. The first board until you have a company |
| Practice | Fishing with moving schools, nets, longline, Blue Heron, Ice Strait, Northbound, and **More** for test companies and the other practice decks |
| Your crew member | Opens the character creation screen on Tin Minnow's deck. Shown when the crew models are in the build |
| Settings | Keys, view, and sound with the HUD |
| Quit | Closes the game. It says Back on other pages, and Cancel while connecting |

Only companies you run yourself are listed. A damaged save is left out and left alone on disk. Typing its name still shows what is wrong with it.

A build with every trial opens straight into this menu. The other decks each restart the program, so nothing leaks between them. Left Ctrl + Left Shift + M, pressed twice, comes back. In the Unity Editor those buttons are hidden, because a restart would open a second editor.

The port you host on and the port of a friend you join are kept apart (`port` and `joinPort` in `SeaTrial.Controls.cs`). The friend's port is asked for only when you type an IP address.

## Changing keys

Open **Settings → Keys**, or **Change keys** in the F1 menu during a trip. Click a key, then press the new one. If that key already had a job, the two trade places, so no job is ever without a key. On-screen prompts show your own keys, with the letters printed on your keyboard.

A key you are already holding is never taken as the new one. Any key held while the keys change must be let go and pressed again. Leaving the page stops the choice.

The mouse, Esc, F1 to F11 and 1 to 3 cannot be changed. Trials with their own scene print fixed keys, so they always use the standard ones.

## The first-trip guide

A card on the right at sea, and a line at the top of the desk, say what to do next: find a second player, sign the target, find fish, catch, ice, head home, tie up and sell, and pay the crew. It shows in Learn to fish and on the first day of a new company. It turns itself off after the first signed payroll. **Settings → View → First-trip guide** turns it on or off.

## What each part of the code does

| File | Job |
| --- | --- |
| `Core/KeyMap.cs` | Which key does which job. Rules only |
| `Runtime/Keys.cs` | Changes each key press to the game's own key before anything reads it |
| `Core/FirstTrip.cs` | Works out the step and its advice from state every player already has. Sends and saves nothing |
| `Runtime/SeaTrial.FirstTrip.cs` | Draws the card and the line at the desk |
| `Runtime/SeaTrial.MainMenu.cs` | The boards' words, the pages and the panel |
| `Runtime/MenuScene.cs` | The buoy, bell, seals, gulls, shark, distant boat and camera |
| `Runtime/InletView.cs` | `Idle` sends porpoises and a whale past, at sunrise |
| `Tools/Menu/buoy.py` | Makes the buoy, the seals' rock and the shark |

### Settings kept on the computer

| Name in PlayerPrefs | Meaning | Default |
| --- | --- | --- |
| `minnow.keys` | Changed keys, such as `E=F;F=E`: the game's key, then yours. A damaged line gives the standard keys | empty |
| `minnow.guide` | 1 shows the first-trip guide | 1 |
| `minnow.online` | 1 hosts a company with a join code, when the build has an online service | 1 |

### Values you may want to change

All are in `Runtime/MenuScene.cs` unless another file is named.

| Value | Meaning | Now |
| --- | --- | --- |
| `Eye`, `Yaw`, `Pitch`, `Lens` | Place, heading, tilt and height of view of the camera | (-10, 2.6, 20) m, -22.8°, -3.1°, 31° |
| `Tilts` | How crooked each board hangs, degrees | up to 3 |
| `passAt`, `Crossing` | When the next shark comes, and how long it takes to cross | first after 12 s, then every 40 to 70 s; 13 s |
| Range in `Shark` | Seconds between passes | 27 to 57 |
| `Idle` round in `InletView.cs` | Porpoises from 0 to 36 s, whale from 45 to 81 s, then again | 90 s |
| `secondsForSky` in `InletView.cs` | Time of day behind the menu, seconds after sunrise | 70 |
| Delay in `Begin`, `SeaTrial.MainMenu.cs` | How long the bell is heard before a trip starts | 0.45 s |
| `HomeSeconds` in `Core/FirstTrip.cs` | Time left when the guide says to head home | 300 s |

## Making the buoy again

`python Tools/Menu/buoy.py` takes about 2.5 minutes and needs the `bpy` package, 5.x. It replaces the files in `Assets/Minnow/Art/Astra/MenuBuoy`. Then run **Minnow → Import Astra models** and **Minnow → 1  Generate and open Sea Trial**. A scene generated before this menu existed shows plain buttons instead of the buoy.

The menu's letters are Lilita One, by Juan Montoreano, under the [SIL Open Font License](../Assets/Minnow/Runtime/Resources/LilitaOne-OFL.txt).

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks` runs `KeysTradePlaces` and `FirstTripSteps`.
- **In Unity, Play Mode:** `MainMenuSmoke` checks the boards, the shark, starting and leaving a trip, and that a changed key reaches the game. With a screen it saves pictures of every page to `MainMenu` in the program's temporary folder.
