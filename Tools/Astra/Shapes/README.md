# Shapes of the harbors, the old dory and the tug

Made by `sh export-harbors.sh <repository> <output folder>`, with export-harbors.cs beside it. Needs only the .NET 8 SDK (Git Bash on Windows). Takes half a minute.
Metres. X east, Y up from the sea, Z north. A file's origin is the middle of its box at sea level. index.csv has where that is on the chart, the size, and "also_at": other places with nearly the same shape (each may be turned differently).
The land, rocks, snow and trees stay as they are and are not in these files. Lettering, stripes and bands are flat paint, never modelled.
Walking and collision stay as they are: keep floors, wall lines and door places within 3 cm where the crew can walk, which is the docks and what stands on them.

Hundreds of files, but far fewer models. Please make kinds, not every copy. I place, turn and size them.

| Order | Make | From | Seen from |
|---|---|---|---|
| 1 | Old cedar dory, hauled out, broken oar | gull-inlet/dory. Her own axes: bow +z, origin where her frame is drawn; stands on the beach at chart 63.5 1.57 -10, turned .34 rad | 20 m and more |
| 2 | Bell Bank's laid-up seiner on keel blocks | bell-bank-yard/all-08 | right beside it |
| 3 | Ice cart, and the yard's boxes | bell-bank/ice-cart (its round parts come out square here; it rolls along x, wheels on y .65), bell-bank-yard/all-02, -03, -10, -11 | in reach |
| 4 | Six moored fishing boats | the-sounding/boat-67 to boat-72 | the dock beside them |
| 5 | The Sounding's dock gear: crane, timber hoist, forklift, hose reel, ice shed, net, tote and pallet stacks, drums | the-sounding/dock-gear-* | in reach |
| 6 | Harbour tug, amber beacon on top at 0 7.84 .71 (the game's own light, leave it out) | tug/tug, her own axes: origin at the waterline | 10 m and more |
| 7 | Lighthouses, two | bell-bank/lighthouse, needle-sound/lighthouse. Leave the lamp and its glass a separate part | 50 m and more |
| 8 | Sheds and houses beside the piers | needle-sound/shed-*, house-*; ice-strait/waterfront-*, cottage-*, slip-winch, windsock | needle and ice: 5 m and more |
| 9 | Works at Bell Bank and White Shelf | bell-bank/works-building-09 to -17, chimney, tanks, ice-conveyor; white-shelf/hall-*, plant-*, conveyor, floodlight-* | 20 m and more |
| 10 | Bell Bank's town: about six house kinds | bell-bank/house-* | 80 m and more |
| 11 | The Sounding's town: about six kinds, and its fish plant | the-sounding/house-*, plant | 100 m and more |
| 12 | Small moored boats: two motor boats, one sailing boat, two bigger fishing boats | the-sounding/boat-01 (sail), -02, -06, -30, -74 | 50 m and more |
| 13 | Piers and quays | */pier, */quay, the-sounding/fish-dock-03, -04 | underfoot, but only their edges and piles need detail; floors stay flat |

Triangles: 20,000 in reach, 8,000 from 5 to 20 m, 3,000 farther off. Houses and small boats are drawn many times, so 3,000 with a 1024 texture, and one shared texture for a town if you can.
The distances are judged from where the crew can walk and sail, not measured in the game.
