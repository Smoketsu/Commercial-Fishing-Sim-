# Main menu, keys and the first trip

![The approved look of the menu, painted in Blender](MainMenu/Scene.jpg)

This is the approved picture, made in Blender. It is not a screenshot. The menu has been seen in Unity once, in a release build. The fixes after that look have not.

## The menu

The options hang on a bell buoy at sunrise. Seals rest on a rock, a whale's tail rises now and then, gulls circle, a shark swims past, and Tin Minnow fishes far off. Click a board, or use the arrow keys and Enter. The buoy lurches and its bell rings. Esc goes back a page.

| Board | What it does |
| --- | --- |
| Continue | Opens your newest company. Shown once you have one |
| Start a company | Name a new company or pick a saved one, and choose whether friends get a join code |
| Join a crew | Type a join code or the host's IP address |
| Learn to fish | The [tutorial](Tutorials.md) for the rods, alone beside a school that stays put. The first board until you have a company |
| Practice | Fishing with moving schools, nets, longline, squid, [tuna](Tuna.md) and Blue Heron. **More** hangs the rest: Ice Strait, the Northbound, the [gillnet](Gillnets.md) and Repairs, with test companies and the other practice decks in the panel. Back returns to the first boards. Each has a [tutorial](Tutorials.md), except the gillnet, and Repairs is only that |
| Your crew member | Opens the character creation screen on Tin Minnow's deck. Shown when the crew models are in the build |
| Settings | Keys, view, and screen with sound |
| Quit | Closes the game. It says Back on other pages, and Cancel while connecting |

A build with a version number shows it at the lower right, and offers a newer version when there is one. See [Updates](Updates.md).

Only companies you run yourself are listed. A damaged save is left out and left alone on disk. Typing its name still shows what is wrong with it.

A build with every trial opens straight into this menu. The other decks each restart the program, so nothing leaks between them. Left Ctrl + Left Shift + M, pressed twice, comes back. In the Unity Editor those buttons are hidden, because a restart would open a second editor.

The port you host on and the port of a friend you join are kept apart (`port` and `joinPort` in `SeaTrial.Controls.cs`). The friend's port is asked for only when you type an IP address.

## Changing keys

Open **Settings → Keys**, or **Keys → Change keys** in the F1 menu during a trip. Click a key, then press the new one. If that key already had a job, the two trade places, so no job is ever without a key. On-screen prompts show your own keys, with the letters printed on your keyboard.

A key you are already holding is never taken as the new one. Any key held while the keys change must be let go and pressed again. Leaving the page stops the choice.

The mouse, Esc, F1 to F11 and 1 to 6 cannot be changed. Trials with their own scene print fixed keys, so they always use the standard ones.

## The tips for a trip

One line at the top right at sea says what to do next: find fish, catch, ice, head home, tie up and sell. A line at the top of the desk does the same for gathering the crew, signing the target and paying the crew. They show in Learn to fish and in a company with rods.

Once you have done a step on three trips, its tip stays away. Icing counts when the box is latched. **Settings → View → Tips** turns them all off. Turn it off and on again to start over, which also brings back the keys at the wheel. While the next step is to head home, the distance and heading to the buyer stay on at the top left however far out the boat is.

## What each part of the code does

| File | Job |
| --- | --- |
| `Core/KeyMap.cs` | Which key does which job. Rules only |
| `Runtime/Keys.cs` | Changes each key press to the game's own key before anything reads it |
| `Core/FirstTrip.cs` | Works out the step, its tip and when a step is learned, from state every player already has. Sends and saves nothing |
| `Runtime/SeaTrial.FirstTrip.cs` | Draws the tip at sea and the line at the desk, and keeps count of the steps done |
| `Runtime/SeaTrial.MainMenu.cs` | The boards' words, the pages and the panel. Its look is in `MenuLook.cs`, see [Menus](Menus.md) |
| `Core/GameName.cs` | The game's name on every screen |
| `Runtime/MenuScene.cs` | The buoy, bell, animals, foam, distant boat, sun and camera |
| `Runtime/MenuBackdrop.shader` | Shows the painted far view in its own colours, without light, fog or exposure |
| `Editor/TrialBuilder.cs` | `MenuAir` makes the menu's sky, haze and soft light. They count only while the menu is up |
| `Tools/Menu/buoy.py` | Makes the buoy, seals, rock, whale's tail, gulls and shark |
| `Tools/Menu/backdrop.py` | Paints the sky, sun, mountains, mist and wooded shores |

### Settings kept on the computer

| Name in PlayerPrefs | Meaning | Default |
| --- | --- | --- |
| `minnow.keys` | Changed keys, such as `E=F;F=E`: the game's key, then yours. A damaged line gives the standard keys | empty |
| `minnow.guide` | 1 shows the tips | 1 |
| `minnow.tips` | How often each step was done, two bits for each, in the order of `TripStep` | 0 |
| `minnow.tutorials` | Which tutorials are done, one bit for each `TutorialKind` | 0 |
| `minnow.graphics` | Graphics level: 0 Low, 1 Medium, 2 High. See [Graphics](Graphics.md) | picked from the graphics card |
| `minnow.blur` | 1 smears the picture while it moves | 0 |
| `minnow.online` | 1 hosts a company with a join code, when the build has an online service | 1 |

### Values you may want to change

All are in `Runtime/MenuScene.cs` unless another file is named.

| Value | Meaning | Now |
| --- | --- | --- |
| `Eye`, `Pitch`, `Lens` | Place, tilt and height of view of the camera | (0, 2.3, 6000) m, along +Z, -5.4°, 31° |
| `Front` in `SeaTrial.MainMenu.cs` | Practice boards on the first half. The buoy holds seven, and one of them is More | 6 |
| `Tilts` | How crooked each board hangs, degrees | up to 4 |
| `passAt`, `Crossing` | When the next shark comes, and how long it takes to cross | first after 12 s, then every 40 to 70 s; 13 s |
| Range in `Shark` | Seconds between passes | 27 to 57 |
| `turn`, `up` in `Animals` | When the whale's tail rises and sinks | up from 2 to 16 s, every 34 s |
| `SunSide`, `SunHigh`, `Span`, `Foot` | Place of the sun, and size of the far view. The same values stand in `backdrop.py`, so change both | 13.85°, 6.2°, 1.05, -0.03 |
| Colors in `Paint` | Tint of Tin Minnow's hull and wheelhouse in the menu only, multiplied with her own paint. At sea she looks as before | blue (0.2, 0.65, 0.95), cream (1, 0.93, 0.78) |
| `sun.intensity` in `Sunrise` | Strength of the low sun, lux. It makes the bright path on the water | 22,000 |
| `fill.intensity` in `MenuAir`, `TrialBuilder.cs` | Strength of the soft light on the boards, lux | 23,000 |
| `gradientDiffusion` in `MenuAir`, `TrialBuilder.cs` | How soon the mirrored sky turns from gold to blue. Lower keeps the sea warmer | 1.2 |
| `meanFreePath` in `MenuAir`, `TrialBuilder.cs` | Haze: metres until two thirds is lost. `_FoamLight` in `MenuScene.cs` uses the same number | 1,800 |
| `Room`, `Gap`, `Flag` in `Title`, `SeaTrial.MainMenu.cs` | Widest line of the name, distance between lines, height of the ribbon | 470, 0.9, 0.54 |
| Delay in `Begin`, `SeaTrial.MainMenu.cs` | How long the bell is heard before a trip starts | 0.45 s |
| `Enough` in `Core/FirstTrip.cs` | On how many trips a step is done before its tip stays away | 3 |
| `HomeSeconds` in `Core/FirstTrip.cs` | Time left when the tip says to head home | 300 s |

## Changing the name

Edit `Lines` and `Ribbon` in `Core/GameName.cs`. `Lines` holds the large words, one entry a line, and `Ribbon` the small ones on the red ribbon. The letters are drawn by the game, so nothing has to be painted again, and they shrink until the longest line fits.

Two places do not follow by themselves:

- **The window's title and the `.exe` details** come from **Edit → Project Settings → Player → Product Name** in Unity. That name is also part of the folder where companies are saved, so after a change the game no longer finds old companies until their files are moved to the new folder.
- `README.md` and older documents name the game in their own text.

## Making the models and the picture again

Both need the `bpy` package, 5.x.

- `python Tools/Menu/buoy.py` takes about 4 minutes and replaces the files in `Assets/Minnow/Art/Astra/MenuBuoy`.
- `python Tools/Menu/backdrop.py` takes about 5 minutes on four cores and replaces `Assets/Minnow/Art/Menu/Backdrop.png`. A number after it sets the light paths per pixel, such as `4` for a quick draft.

Then run **Minnow → Import Astra models** and **Minnow → 1  Generate and open Sea Trial**. A scene generated before this menu existed shows plain buttons instead of the buoy.

The menu's letters are Lilita One, by Juan Montoreano, under the [SIL Open Font License](../Assets/Minnow/Runtime/Resources/LilitaOne-OFL.txt).

## Tests

- **Without Unity:** `dotnet run -c Release --project Tools/Checks` runs `KeysTradePlaces` and `FirstTripSteps`.
- **In Unity, Play Mode:** `MainMenuSmoke` checks the boards, the shark, the light, starting and leaving a trip, and that a changed key reaches the game. With a screen it saves pictures of every page to `MainMenu` in the program's temporary folder.
