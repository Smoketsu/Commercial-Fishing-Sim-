# Release build with every trial

One command generates every practice scene again and packs them, with the company game and the [test menu](Test-Menu.md), into `Build/Release/Minnow.exe` inside the Unity project. It opens on a menu of all trials.

Unlike **Build all trials in one player (Windows)**, it leaves out Unity's development mode, and it stops with a list of names if any trial has no scene.

## Make it

1. In the repository folder, make the two large files that are not kept in Git. The last command needs NumPy.

   ```powershell
   py -3 Tools/Northbound/R6/FBX/Unpack.py
   py -3 Tools/Northbound/R6/Unpack.py full
   py -3 Tools/CrabPots/StageR6.py
   ```

2. Copy `Assets/Minnow` into the Unity project. Link that project to Unity Cloud first, see [Online play](Online-Play.md). The command stops without the link, because join codes would not work.
3. Close Unity and run this. Put quotes around paths that contain spaces.

   ```powershell
   Unity.exe -batchmode -quit -projectPath <project> -buildTarget Win64 -logFile <log> `
     -executeMethod Minnow.Editor.AllTrialsBuilder.Release `
     -nbFull <repository>\Tools\Northbound\R6\FBX\Ready\Full `
     -nbDeck <repository>\Tools\CrabPots\Northbound.deck.bytes
   ```

Unity can still log "you need to link your Unity project" in a linked project. It also says that when nobody is signed in to the editor, which is usual in an unattended build. To be sure, start the build and check that **Host online** shows a join code.

For a build that goes to players, add `-nbVersion <number>`. It then updates itself, its data is not packed, and it is written to `Build/Version-<number>`, which is emptied first. See [Updates](Updates.md).

**Minnow → Build release with every trial (Windows)** does the same from an open project. It asks for the `Full` folder if the ship was never imported, and it uses the pot scene already in the project.

It checks both paths before it changes anything, then replaces the generated scenes, so changes made to them by hand are lost.

## What a release build leaves out

- The scripted players behind the test launchers, such as `-crewSeat`, `-netSeat`, `-lineSeat` and `-heronSeat`. Use a development build for those tests.
- **F12** on the chart, which shows a host the hidden fish.
- The Blue Heron packing deck's scripted six-player check.

Everything a player can reach stays in: the test menu, the practice buttons and their F keys, and `-trial <number or title>`.

Two editor test benches are not in either build: **Longline → Generate underwater drill**, whose camera is already part of Needle Sound, and **Trials → Northbound 2.0 continuous haul**, which came before the two-player pots.

## Names

| Name | Where | Meaning |
| --- | --- | --- |
| `Release` | `AllTrialsBuilder.cs` | The command above. Refuses to run with `MINNOW_NO_TEST_MENU`. |
| `Build` | `AllTrialsBuilder.cs` | The older development build of whichever scenes exist. |
| `Package(release, pots, version)` | `AllTrialsBuilder.cs` | Makes the menu scene and the player. `release` is true for the build described here. `pots` is the crab pot scene to pack, or null. `version` is the number after `-nbVersion`, or 0. |
| `Pots()` | `AllTrialsBuilder.cs` | Finds the newest crab pot scene, used when no deck file is given. |
| `Trials` | `AllTrialsBuilder.cs` | Title, description and scene of each menu entry. An empty scene means the newest Northbound pot scene. |
| `found` | `AllTrialsBuilder.cs` | The entries whose scene exists. |
| `folder` | `AllTrialsBuilder.cs` | Where the player is written: `Build/Release`, `Build/AllTrials`, or `Build/Version-<number>` with `-nbVersion`. |
| `-nbFull`, `full` | `AllTrialsBuilder.cs` | Folder with the Northbound's model and textures. Left out, the last imported copy is used. |
| `-nbDeck`, `deck` | `AllTrialsBuilder.cs` | Deck file for the crab pot trial. Left out, the pot scene already in the project is used. |
| `Application.cloudProjectId` | Unity | ID of the linked Unity Cloud project, empty when there is none. Never put it on GitHub. |
| `Option(name)` | `AllTrialsBuilder.cs` | Reads the word after a launch option. Stops if the option is there without one. |
| `Create(source)` | `NorthboundWalkBuilder.cs` | Builds the walkable ship. `source` is the `Full` folder or null. |
| `Imported` | `NorthboundWalkBuilder.cs` | True once the ship's files were copied into the project. |
| `CheckKit(source)` | `NorthboundWalkBuilder.cs` | Stops if `source` is not the `Full` folder. |
| `Stage(src)` | `NorthboundPairMenu.cs` | Builds the crab pot scene from the deck file `src` and returns its path. |
