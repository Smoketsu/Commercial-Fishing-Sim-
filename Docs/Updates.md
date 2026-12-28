# Updates

The game looks for a newer version when it opens. If there is one, a box on the main menu offers it. The player presses **Download**, can play meanwhile, and then presses **Restart to update**. Only the parts of the game that changed are downloaded.

**Status:** tested outside Unity, with the game's own code against a small web server and on real files of older builds. The box has not been seen in Unity, and no version has been published yet. See [Check in Unity](#check-in-unity).

Only a build made with a version number updates itself. Every other build, such as one for tests, never looks and never shows the box.

## Set it up once

On the PC that makes the builds, in Unity: **Minnow → Updates → Make the signing key (once)**. It saves the key in `.minnow\update-key.xml` in your user folder.

- **Keep a copy somewhere safe.** Without this key no game in anybody's hands accepts an update any more, and everyone needs a new zip.
- **Never share it or put it on GitHub.** Whoever has it, and can publish on the release page, can send every player a program.

## Publish a version

1. Make the release build as in [Release build](Release-Build.md), with `-nbVersion 37` added. The number must be higher than the last published one.
2. Test that build. What is in `Build/Release` is what players get.
3. Make the update files. This takes a few minutes the first time. `-nbNotes` is optional: a text file with a sentence or two about what is new.

   ```powershell
   Unity.exe -batchmode -quit -projectPath <project> -logFile <log> `
     -executeMethod Minnow.Editor.UpdateBuilder.MakeFiles -nbNotes <notes.txt>
   ```

   **Minnow → Updates → Make update files from the release build** does the same without notes.
4. Publish everything in `Build/Update/v37`. The tag must be `v37`, the name of that folder.

   ```powershell
   gh release create v37 (Get-ChildItem Build/Update/v37).FullName --repo Smoketsu/Commercial-Fishing-Sim- --title "Version 37" --notes-file <notes.txt> --latest
   ```

   Without `gh`: make a release on the GitHub page with the tag `v37`, drop the files in, leave **Set as a pre-release** off and tick **Set as the latest release**.

The first version has to go to everyone as a zip, because older games have no updater. New players also start from a zip.

- **Don't delete old releases.** A version only holds what is new in it. The rest is still fetched from the releases before it.
- **Keep other releases marked as pre-releases.** The game asks GitHub for the latest release. If that one has no update files, players see no update.
- GitHub takes files up to 2 GiB. The packs are split below that. The zip for new players was 1.67 GB in December 2026, so it will reach the limit first.

## How it works

1. A build is cut into pieces of 16 to 256 KB. The cuts depend on the bytes around them, so when something is added, the pieces after it stay the same.
2. The list, `Minnow.update`, names every file and its pieces, with a fingerprint (SHA-256) of each. It is signed with the private key. The game knows the public key and refuses a list that anyone else signed or that was changed.
3. The game compares that list with the one of its own version and downloads the pieces it lacks. A download that breaks is tried three times.
4. It builds the whole new version in `MinnowUpdate`, beside `Minnow.exe`. Every piece is checked against the list, the ones copied from this PC as well, so a damaged file is mended on the way.
5. When the player restarts, a small PowerShell script waits until the game has closed, moves the old folders aside and the new ones in, and starts the game. If a file is in use it puts everything back. A game opened during the swap closes again at once, because it would hold on to files that have to move.
6. The script leaves a note of how it went. The old version is only deleted after a note that all went well, or once another whole new version has been built.
7. The new version clears `MinnowUpdate` away when it starts.

Saves are elsewhere on the PC and are not touched. Neither are other files a player keeps in the game's folder.

The update needs as much free space as the game takes, for a while. If the power fails during the seconds of the swap and the game no longer starts, move the folders in `MinnowUpdate\old` back by hand.

### Why a numbered build is not packed

The test release build packs its data (LZ4HC), which makes the folder smaller and the first start from a hard disk about 9 seconds faster, see [Speed](Speed.md#starting-the-game). A change in packed data shifts everything after it, so most of it has to be downloaded again. Measured on builds from this repository's release page:

| From | To | Whole game | Update | Update if packed (imitated) |
| --- | --- | --- | --- | --- |
| 0.9.8 test 1 | 0.9.8 test 2 | 351 MB | 7 MB | 66 MB |
| 0.9.8 test 2 | 0.9.10 test 1 | 350 MB | 28 MB | 76 MB |

The packed column comes from an imitation of Unity's packing, not from Unity. The game is about nine times larger now, 3.2 GB unpacked, and its updates have not been measured yet.

## Check in Unity

Nothing here needs a published version except the last three points.

1. It compiles, and the Edit Mode tests `UpdatePieces`, `UpdateSignature`, `UpdateTrip` and `UpdateSwap` pass.
2. An ordinary release build shows no version on the main menu and has no `Minnow_Data/Update.txt`.
3. A build with `-nbVersion` shows **Version** and the number at the lower right of the main menu.
4. Measure the update between two real versions: run step 3 of publishing for both and compare the sizes in the log.
5. With two versions published, take the update from the older one. Look at the box in every state, cancel once, play during a download, and restart.
6. The same with a second window of the game open: after about 30 seconds the old version comes back and says why.
7. Press **Restart to update** and open the game by hand right after it closes. That window must close by itself, and the new version opens.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `UpdateList` | `Core/UpdateList.cs` | The signed list. `Version`, `Notes`, `Packs`, `Pieces` and `Files` are its contents |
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
| `hold` | same | The open `lock` file that keeps a second window from updating. During the swap the script holds it |
| `Tidy`, `keep` | same | Clears away the last update when the game starts. `keep` is true when the folder `old` has to stay |
| `Swapping` | same | True while a script is moving this game's files. `TrialMenu` then closes the game |
| `started`, `done`, `undone`, `stuck` | files in `MinnowUpdate` | The script's notes: it runs, all went well, everything was put back, or not everything could be |
| `Stamp`, `ReadStamp`, `Unstamp` | same | Write, read and remove `Minnow_Data/Update.txt`: the version in the first line, the public key after it |
| `Swap` | same | The PowerShell script. `Game`: the process to wait for. `Patience`: how often it tries to move a file in use, every half second |
| `NewKey`, `PublicHalf`, `bits` | `Core/UpdateList.cs` | Make a key and take its public half. Both stop when the key has fewer than 3072 bits |
| `UpdateLeaving`, `Restarting` | `Runtime/SeaTrial.Update.cs` | True when the game must close, and from the press on Restart until then |
| `updater`, `gameVersion`, `updateStep` | `Runtime/SeaTrial.Update.cs` | The updater, this build's number, and what the box shows this frame |
| `UpdateBox` | same | Draws the box |
| `KeyFile`, `MakeKey`, `PublicKey`, `MakeFiles` | `Editor/UpdateBuilder.cs` | The private key's place, and the commands above |
| `-nbVersion`, `version` | `Editor/AllTrialsBuilder.cs` | The number of a build for players. Left out, the build never updates itself |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Update` runs all four. `UpdateSwap` runs the real script and needs Windows. Elsewhere it does nothing.
