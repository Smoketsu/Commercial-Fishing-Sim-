# Updates

The game looks for a newer version when it opens. If there is one, a box on the main menu offers it. The player presses **Download**, can play meanwhile, and then presses **Restart to update**. Only the parts of the game that changed are downloaded.

**Status:** tried on 28 December 2026 with two throwaway builds on one PC, served from that PC. Seven updates, six of them disturbed on purpose, all ended in a complete game. No version has been published yet, and a download from GitHub by the game has not been tried. See [Check in Unity](#check-in-unity).

Only a build made with a version number updates itself. Every other build, such as one for tests, never looks and never shows the box.

## Set it up once

On the PC that makes the builds, in Unity: **Minnow → Updates → Make the signing key (once)**. It saves the key in `.minnow\update-key.xml` in your user folder.

- **Keep a copy somewhere safe.** Without this key no game in anybody's hands accepts an update any more, and everyone needs a new zip.
- **Never share it or put it on GitHub.** Whoever has it, and can publish on the release page, can send every player a program.

## Publish a version

1. Make the release build as in [Release build](Release-Build.md), with `-nbVersion 37` added. The number must be higher than the last published one.
2. Test that build. It is in `Build/Version-37`, and everything in that folder is what players get. The command empties the folder first.
3. Make the update files. This takes a few minutes the first time. `-nbNotes` is optional: a text file with a sentence or two about what is new. Without `-nbVersion` it takes the newest numbered build. It stops when it finds a private key in the build or the notes.

   ```powershell
   Unity.exe -batchmode -quit -projectPath <project> -logFile <log> `
     -executeMethod Minnow.Editor.UpdateBuilder.MakeFiles -nbVersion 37 -nbNotes <notes.txt>
   ```

   **Minnow → Updates → Make update files from the newest numbered build** does the same without notes.
4. Publish everything in `Build/Update/v37`. The tag must be `v37`, the name of that folder.

   ```powershell
   gh release create v37 (Get-ChildItem Build/Update/v37).FullName --repo Smoketsu/Commercial-Fishing-Sim- --title "Version 37" --notes-file <notes.txt> --latest
   ```

   Without `gh`: make a release on the GitHub page with the tag `v37`, drop the files in, leave **Set as a pre-release** off and tick **Set as the latest release**.

The first version has to go to everyone as a zip, because older games have no updater. New players also start from a zip.

- **Don't delete old releases.** A version only holds what is new in it. The rest is still fetched from the releases before it. And a game needs the published `Minnow.update` of its own version to update at all. Without it, it tells the player to download the whole game.
- **Keep other releases marked as pre-releases.** The game asks GitHub for the latest release. If that one has no update files, players see no update.
- GitHub takes files up to 2 GiB. The packs are split below that. The zip for new players was 1.67 GB in December 2026, so it will reach the limit first.

## How it works

1. A build is cut into pieces of 16 to 256 KB. The cuts depend on the bytes around them, so when something is added, the pieces after it stay the same.
2. The list, `Minnow.update`, names every file and its pieces, with a fingerprint (SHA-256) of each. It is signed with the private key. The game knows the public key and refuses a list that anyone else signed or that was changed.
3. The game compares that list with the one of its own version and downloads the pieces it lacks. A download that breaks is tried three times.
4. It builds the whole new version in `MinnowUpdate`, beside `Minnow.exe`. Every piece is checked against the list, the ones copied from this PC as well, so a damaged file is mended on the way.
5. When the player restarts, the game writes a plan of every move, with the fingerprint of every file, and starts a small PowerShell script. Its window stays open until it is done, so the player sees that something happens.
6. Once the game has closed, the script checks that every file of the new version is there. If one is missing, for example because a virus scanner took it, nothing is moved. Then it works through the plan: old folders into `MinnowUpdate\old`, new ones in. Files of the old version that the new one no longer has go too. The script never deletes a file of the game itself, so after a swap that was cut short and lost files as well, an old one can stay behind. That does no harm. At the end it reads every new file in its place and compares it with the plan. If something fails on the way, it puts everything back, and checks that too. Then it starts the game.
7. A game opened during the swap closes again at once, because it would hold on to files that have to move.
8. The old version is deleted when the new one has started.

Saves are elsewhere on the PC and are not touched. Files a player added to the game's folder stay, also inside `Minnow_Data`. If the new version needs the place of one, or a file is only added while the swap runs, it goes to a new folder named `Your files`, `Your files 2` and so on.

**If the power fails during the swap:** the plan is still on the disk, and each step can be seen there as done or not. If the game still starts, it goes on with the swap by itself. If not, open **Repair Minnow.cmd** beside `Minnow.exe`. It is only there while a swap is open.

**In OneDrive**, Windows PowerShell shows ordinary folders with the same flag as links. The script asks Windows to hide that, which it does for cloud folders only. What still has the flag could lead to another folder. The script never goes through that. It looks at every folder on the way before the first move, and again at each one. When something is wrong before the first move, for example because a virus scanner keeps the script from asking Windows, nothing moves and the old version opens and says so. When it only shows later, the script puts the old version back, or stops with the plan as it is. After the swap it moves such a thing as a whole to `Your files`.

Scripts up to version 49 could miss a player's files in OneDrive. They leave the note `rest` in `MinnowUpdate`. Later ones leave it only when they could not save every file. When the game finds it at the start, it checks `old` and `new`: it gets the signed list of the version that is in there, and only what has both the name and the contents of a file on that list may go. Everything else moves to `Your files`. That reads the whole old version once, in the background. Without internet, or when Windows does not let the game read a folder, nothing unchecked is deleted, and the next start tries again. The same goes for a file that arrives during the check. If there is no list, everything in the folder goes to `Your files`.

Later versions must still understand the plan as it is written today, because a new version can have to finish the plan of the one before it.

The name `Repair Minnow.cmd` in the game's folder belongs to the updater. A file of your own with that name is deleted.

**If that does not work either**, for example because the PC does not allow PowerShell, put the old version back by hand:

1. Close the game, and do not open it before step 5. It would go on with the swap. Make a new folder somewhere else, for example in Downloads.
2. Look into `old` and `new` in `MinnowUpdate`. Copy anything you put into the game's folder yourself, such as a mod, into the new folder.
3. Make a second new folder. Move everything from the game's folder into it that has the same name as something in `MinnowUpdate\old`. Then move everything from `MinnowUpdate\old` into the game's folder. If `old` is empty, nothing has moved, and there is nothing to do in this step.
4. Delete `MinnowUpdate` and `Repair Minnow.cmd`. That ends the swap.
5. Start the game. Files of your own that are missing are in one of the two new folders or in `Your files`. Copy them back before you delete the new folders.

The updater only deletes things in a `MinnowUpdate` folder it made itself, which it knows by the file `About this folder.txt`. It refuses one that is a link to another place.

The update needs as much free space as the game takes, for a while.

### When Windows refuses

- **"Access to the path ...\MinnowUpdate\new is denied"**, up to version 49: the folder left by the last update is marked read-only, which OneDrive can do. Moving the game does not help, because the mark moves along. Close the game. Look into `old` and `new` in `MinnowUpdate` and take out anything you put into the game's folder yourself, such as a mod. Those versions could miss such files in a OneDrive folder. Then delete `MinnowUpdate` and start the game again. Later versions clear the mark themselves.
- **Never delete `MinnowUpdate` while `Repair Minnow.cmd` is beside `Minnow.exe`**, except in step 4 above. Then a swap is open, and that folder can hold the only copy of some files.
- A place outside OneDrive, such as Downloads, is better for the game. Desktop and Documents are often in OneDrive, and Windows can protect them against unknown programs.

### Why a numbered build is not packed

The test release build packs its data (LZ4HC), which makes the folder smaller and the first start from a hard disk about 9 seconds faster, see [Speed](Speed.md#starting-the-game). A change in packed data shifts everything after it, so most of it has to be downloaded again. Measured on builds from this repository's release page:

| From | To | Whole game | Update | Update if packed (imitated) |
| --- | --- | --- | --- | --- |
| 0.9.8 test 1 | 0.9.8 test 2 | 351 MB | 7 MB | 66 MB |
| 0.9.8 test 2 | 0.9.10 test 1 | 350 MB | 28 MB | 76 MB |

The packed column comes from an imitation of Unity's packing, not from Unity.

The game is about nine times larger now. Measured with two real builds on 28 December 2026, before and after the changes of version 37:

| | Size or time |
| --- | --- |
| Game on the disk | 3.2 GB |
| First version to publish | 1,636 MB |
| Next version to publish | 15 MB |
| What a player downloads for it | 13 MB |
| Preparing it, while the player can go on playing | 87 to 100 s |
| From **Restart to update** to the new menu | about 12 s |

Preparing takes long because all 3.2 GB are put together and checked. Since then each file is only read for one fingerprint instead of two. A second try at ef0e9f75 still took 100 s, while the PC was also running other tests, so what that saves is not known. The box now says roughly how many minutes are left, from the 5 % mark on.

That second try was one ordinary update of 1.6 MB, from a server on the same PC. All 222 files matched, and a file of the player's own in the game folder stayed. The game closed in 1.5 s, and the new version was up about 7 s later. The time estimate was added after it and has not run in Unity.

## Check in Unity

The try on 28 December 2026 covered points 1, 3, 4, 6, 8 and 9, and most of 5. Still open: points 2 and 7, a click by mouse, playing during a download, and a real download from GitHub.

Nothing here needs a published version except points 5 to 9.

1. It compiles, and the Edit Mode tests `UpdatePieces`, `UpdateSignature`, `UpdateTrip` and `UpdateSwap` pass.
2. An ordinary release build shows no version on the main menu and has no `Minnow_Data/Update.txt`.
3. A build with `-nbVersion` shows **Version** and the number at the lower right of the main menu.
4. Measure the update between two real versions: run step 3 of publishing for both and compare the sizes in the log.
5. With two versions published, take the update from the older one. Look at the box in every state, cancel once, play during a download, and restart.
6. The same with a second window of the game open: after about 30 seconds the old version comes back and says why.
7. Press **Restart to update** and open the game by hand right after it closes. That window must close by itself, and the new version opens.
8. Put a file of your own into `Minnow_Data` before an update. It must still be there after it.
9. In a copy of the game, delete `MinnowUpdate\new\Minnow.exe` right after pressing **Restart to update**. The old version must open again and say that nothing was changed.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `UpdateList` | `Core/UpdateList.cs` | The signed list. `Version`, `Notes`, `Packs`, `Pieces` and `Files` are its contents |
| `Item` | same | A file: `Path`, `Hash` of the whole file, and the numbers of its `Pieces` |
| `Piece` | same | `Hash`: fingerprint. `Size`: bytes in the file. `Pack`, `At`, `Packed`: which pack it is in, where, and how long there |
| `Least`, `Most`, `EdgeBits` | same | Smallest and largest piece, 16 and 256 KB, and how often a cut comes: every 2^16 bytes on average after the smallest size. Changing them makes the next update as large as the game |
| `Scramble` | same | The fixed random numbers that decide where cuts fall. The same warning holds |
| `Cut`, `Make`, `Sign`, `Open` | same | Cut a file, make the files to publish, sign the list, and check and read it |
| `most` | `UpdateList.Make` | Largest pack, 1.9 GB |
| `Updater` | `Core/Updater.cs` | Everything the player's game does. Knows nothing of Unity |
| `Site` | same | Address of the releases. Built into every game, so moving it needs one last update from the old place |
| `Work` | same | The folder `MinnowUpdate` |
| `Step`, `Now` | same | What the updater is doing, see the comment there |
| `Tries`, `Silence` | same | 3 tries for a download, and 30 seconds without a byte count as a broken connection |
| `Run`, `Gap` | same | At most 16 MB per request. Up to 128 KB nobody needs are fetched along to save a request |
| `here`, `got`, `missing` | same | Where this copy has each piece, where a fetched one lies in the `parts` file, and which ones to fetch |
| `hold` | same | The open `lock` file that keeps a second window from updating. It keeps it until it closes |
| `mine` | same | The files of the version this copy is, from its own signed list. What neither list names is the player's |
| `Tidy`, `Remove`, `Walk` | same | Clear away the last update when the game starts, delete a folder without following links, and list its files |
| `Mark`, `Owned`, `Link`, `Stays` | same | The file `About this folder.txt`, whether the work folder has it, whether a path is a link, and which files in the work folder are never deleted |
| `Largest` | same | Longest list the game downloads, 64 MB |
| `Hash`, `Text` | same | The fingerprint of a stream, and any fingerprint as text |
| `Plan` | same | Writes the steps for the script. `id`: ties the plan to one start of the script. `file`, `was`: length, fingerprint and path of a new and of an old file. `aside`, `in`, `keep`: moves from one place to another, for the old version, the new one and a player's files. `end`: the last line, with the fingerprint of all lines above it, so a damaged plan is refused |
| `Was`, `Theirs`, `Taken` | in `Plan` | Notes a file of the old version, whether a file is the player's, and whether the new version needs its place |
| `Clear`, `Free` | same | Like `Remove` for one in the work folder, which may stay if it is empty. Take the read-only mark off a `path`, whose attributes are `marks`. `files`: false when only empty folders may go |
| `Rescue` | same | What the paragraph above on scripts up to version 49 describes. `note`: the file `rest`. `places`: `old` and `new`. `place`: one of them. `files`: what lies there. `ours`: path and fingerprint of the game's files in that version, `number`. `data`: that version's data folder. `spare`: where the player's files go. `inside`, `to`: a file's path in `place`, and its new one. `hash`: what its contents should be. `stamp`: that version's `Update.txt`. `saved`: its answer, true when there was a note |
| `Drop`, `Way` | same | Delete a `file` if its fingerprint is `hash`, through the same open handle, `held`, that it was read with, so nothing can take its place. Stop when a folder on the way to it, `up`, is a link by now. `gone`: 1, tells Windows to delete it. `CreateFileW` and `SetFileInformationByHandle` are the Windows functions for it, used because .NET cannot delete an open file |
| `There` | same | Whether anything is at a path. Throws when Windows refuses to tell |
| `Published` | same | The signed list of version `number` |
| `RtlSetProcessPlaceholderCompatibilityMode` | same | A Windows function. With `mode` 1, OneDrive folders look ordinary to the game |
| `Get-Rest`, `Save-Rest`, `$spare` | in `Swap` | List the files in a folder without following links, and move those that are in no list to `$spare`: `Your files`, or the first such name that is free |
| `Set-Rest`, `$rest` | in `Swap` | Notes in the file `rest` that the swap or the undo is finished and checked. From then on only the player's files are saved: from `old` after a swap, from `new` after an undo |
| `Test-There` | in `Swap` | The same as `There`, in the script |
| `$whole` | in `Swap` | True for a folder or a link among the files to save. It always goes to `$spare` |
| `Test-Plain`, `$asked`, `Test-Way`, `Test-Any`, `$parent` | in `Swap` | Whether a folder is an ordinary one or a cloud folder, and whether Windows was already asked to hide the flag of those. `Test-Way` stops when a `$parent` folder on the way to a path is not ordinary. `Test-Any`: that, and then whether anything is there |
| `$unsure` | in `Swap` | True when not every file of the player's could be saved, or the folder they are in was neither ordinary nor a link. Then `rest` stays for the game |
| `Stop-Here`, `$why` | in `Swap` | Tells the player that the swap could not finish and keeps the plan. Why it had to be undone, or empty |
| `Launch`, `Running` | same | Starts the script and waits until `Running` finds its answer in the file `started` |
| `WriteThrough` | same | Writes a file and waits until it is on the disk itself |
| `Swapping`, `Held` | same | True while a script is moving this game's files. `TrialMenu` then closes the game |
| `Resume` | same | Goes on with a swap that a power cut stopped. `TrialMenu` calls it when the game starts |
| `Repair`, `CutShort` | same | The name `Repair Minnow.cmd`, and the words that send a player to it |
| `lock`, `swap` | files in `MinnowUpdate` | Held open by the window that updates, and by the script. The script takes its own before the window lets go |
| `draft`, `plan` | same | The plan before the first move, and from then until the swap is over. While `plan` exists nothing is deleted |
| `started`, `undone` | same | The script's answer that it can do the plan, with the id it was started with, and why it put everything back |
| `Stamp`, `ReadStamp` | `Core/Updater.cs` | Write and read `Minnow_Data/Update.txt`: the version in the first line, the public key after it |
| `Swap` | same | The PowerShell script. `Game`: the process to wait for. `Id`: the plan's id. `Patience`: how often it tries to move a file in use, every half second. `Cut`: only for tests, the move before which it stops, or one more than there are to stop after the last. With 99 it stops nowhere, but fails to ask Windows about OneDrive folders |
| `$again`, `$files`, `$was`, `$steps`, `$asides`, `$ins` | in `Swap` | True when it goes on with a plan that was already begun. The new files, the old ones, the moves, where each part of the old version goes, and where each part of the new one comes from |
| `$lines`, `$text` | in `Swap` | The plan's lines, and all but the last as one text |
| `Get-Hash`, `Test-Files`, `Move-Soon`, `Clear-Empty` | in `Swap` | Take a fingerprint, compare files in `$place` with a `$list` from the plan (`$full`: by fingerprint, not only by length), move something and try again while it is in use, and delete a folder without files |
| `IsSecret` | `Core/UpdateList.cs` | Whether a text holds a private key |
| `NewKey`, `PublicHalf`, `bits` | `Core/UpdateList.cs` | Make a key and take its public half. Both stop when the key has fewer than 3072 bits |
| `UpdateLeaving`, `Restarting` | `Runtime/SeaTrial.Update.cs` | True when the game must close, and from the press on Restart until then |
| `Left`, `TimeLeft` | `Core/Updater.cs` | Seconds the current step still takes, reckoned from its time and progress so far, or -1 during its first 5 %. `seconds`: how long it has run. `share`: how far it is, 0 to 1. `left` in the box is the same number |
| `clock` | same | Time since the current step began |
| `updater`, `gameVersion`, `updateStep` | `Runtime/SeaTrial.Update.cs` | The updater, this build's number, and what the box shows this frame |
| `UpdateBox` | same | Draws the box |
| `BuildFolder` | `Editor/UpdateBuilder.cs` | Folder of a numbered build, `Build/Version-<number>` |
| `KeyFile`, `MakeKey`, `PublicKey`, `MakeFiles` | `Editor/UpdateBuilder.cs` | The private key's place, and the commands above |
| `-nbVersion`, `version` | `Editor/AllTrialsBuilder.cs` | The number of a build for players. Left out, the build never updates itself |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Update` runs all four. `UpdateSwap` runs the real script and needs Windows. Elsewhere it does nothing. It stops the script before every single move, as a power cut would, and checks that the swap is then finished without a file lost. It also takes files away and changes them, and checks that the old version is back.
