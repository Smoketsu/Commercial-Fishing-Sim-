# The kraken

This is **part one**: one huge plain grey arm round the Blue Heron, 1.9 m thick, without the animal it belongs to. It is there to find out whether the fight is fun. The octopus, the storm that always hangs round it, its ground in The Sounding and its contracts come later. For now it only comes when a host calls it.

Nate's rules: get every sucker off in time and it just leaves. Otherwise it picks the whole boat out of the water and throws her. Its grip bends the hull. All the numbers are first guesses and have not been played.

## How to call it

| Where | How |
| --- | --- |
| Blue Heron practice, as host | **Ctrl + F4**, or **Kraken** in the pause menu under Drills |
| A test company at sea on the Blue Heron, as host | **Kraken** in the [test menu](Test-Menu.md) |

It is refused on the other boats, while she is aground, tied up, towed, leaking or bothered by sharks, when a squall would reach her within 190 seconds where she lies, in the 90 quiet seconds after the last one, and where it could not throw her into deep water. While it is here, the squall, leak and grounding drills are refused, and she can't be tied up or sell her catch. **F8** starts a practice over.

## What the crew sees

1. **Something below, 25 seconds.** An alarm, and the water boils harder and harder on both sides. Get 60 m away and it loses her. That costs nothing.
2. **The grip, 60 seconds.** One huge arm comes out of the sea on the right, goes over the open deck between the shelter's roof and the net winch, down the left side and under the keel, and up again on the right further forward. Its end lies along the rail toward the wheelhouse. You can walk under the arch. It starts to come up in the last 3 seconds of the warning and holds her where she is. Both sides bend in under it and get deeper every 10 seconds. The left seam opens after 15 seconds and the right one after 30.
   The button only pries then. The sorting table and other gear near the arm don't feel it until you let go and press again.
   Its suckers sit on the underside of the arch in patches: one at each rail, and for a big crew one in the middle. Stand just forward of the arm, or under it, and hold the **left mouse button** to pry with a gaff. Where E does something too, such as at the ladder down to the leaks, the prompt shows both. The yellow sucker of the nearest patch comes off first, then the next one. One person needs 2.5 seconds for a sucker, and two at one patch need half of that. A sucker that is left half done sticks again. At a rail without suckers the arm rises off the boat and stops pressing her side in.
3. **All off in time.** The arm sinks back. She keeps her net, her fish and her dents. The leaks stay until somebody patches them.
4. **Too slow.** It lifts her clear of the sea and holds her there for a moment, 4 seconds in all. Then she flies about 450 m in 10 seconds.
   Hold **Q** and you ride her down. The wheel, the wheelhouse and the hold are safe without it. Everybody else flies beside her, swims, and is back on deck after the usual 35 seconds, but never before she has landed. Nobody dies of the throw.
   Until she is down, nothing goes from her into the sea: no anchor, net, life ring, hook, skis or lure. Whoever is skiing or hangs on the ring's line when she is lifted, swims. A lure is taken in, and a hook that is out or has caught something is lost. The prompts for all of this are hidden meanwhile.
   A player who joins in the air has 3 seconds to take hold. If the connection drops out while somebody holds Q, they still hold on for about a second.
5. **The landing.** She comes down upright in deep open water, with her bottom pushed in and both seams open. A net in the water and every crate that is not behind a closed gate or in somebody's arms are gone. After that, 90 quiet seconds: no sharks and no second kraken.

| Players alive | Patches | Suckers on each |
| --- | --- | --- |
| 1 | 2 | 6 |
| 2 or 3 | 2 | 10 |
| 4 or more | 3 | 12 |

Five things that are easy to miss:

- **She can't sink while it holds her, nor in the 90 quiet seconds after it.** The water stops rising at half of what sinks her, and all of it runs out when she is lifted. The seams open again on landing. Without the limit she would go down before the throw, or 35 seconds after the landing, just before those who were thrown are back to patch her. When the quiet time is over she has another 22 seconds.
- **Where no deep water is in reach it lets her go.** She may drift somewhere shallow in the warning. The arm then slides off when the time is up, and she isn't thrown. Dug hard into the bottom or on the launch's line, she isn't grabbed at all, or it lets go at once. A launch that is still on its way when she is lifted goes home.
- **A squall can't hit her in the air.** The throw may still carry her through one. Its wave then passes below her and doesn't come back.
- **The new net is free** and on the drum at once. Charging for it can wait until the kraken comes in contracts.
- **The dents are only drawn.** They never slow her down, and they are gone after the trip.

## Where the code is

Paths are under `Assets/Minnow`. Each field also has a comment in the code.

| File | Purpose |
| --- | --- |
| `Core/Kraken.cs` | Every rule, all on the host: stages, suckers, leaks, the path of the throw, where she may land |
| `Core/Watch.cs`, `Core/BoatAnchor.cs`, `Core/Danger.cs`, `Core/SeaJunk.cs`, `Core/TowLaunch.cs` | What is refused while she is carried, and the buttons as `SortHands` passes them on |
| `Core/Threat.cs` | `SquallDue`: whether a squall would arrive within some time. The sharks use it too |
| `Core/HullDamage.cs`, `Core/HullBlows.cs` | The groove, a new kind of dent, and its place in the packet to the guests |
| `Core/HeronShip.cs`, `Core/HeronTrawl.cs` | `Shaken` and `Lose`: what falls out of her |
| `Core/DangerLines.cs` | The line at the top of the view |
| `Runtime/SeaTrial.Kraken.cs` | Drill, packet, sounds, captions, prompt, labels and boiling water |
| `Runtime/KrakenView.cs` | Draws the arm, the suckers and the gaffs |
| `Runtime/Vessel.cs` | `Carry`: moves the hull along the path instead of the sea |
| `Runtime/Northbound/NorthboundDents.cs`, `Runtime/ShipView.cs` | Bend the Blue Heron's hull too. Scraped plating uses the material that the Northbound's prefab carries |
| `Runtime/RopeTube.cs` | `Draw` can now take a thickness for each point, and a tube can have more than ten flat faces round it (`sides`, kept in `faces`) |
| `Tests/KrakenScenarios.cs`, `PlayTests/KrakenSmoke.cs` | Tests outside and inside Unity |

## Every value

### Rules: `Kraken` in `Core/Kraken.cs`

Times are ticks, 50 a second.

| Value | Setting | Meaning |
| --- | --- | --- |
| `Warning` | 1250 | From the first sign to the grip, 25 s |
| `Hold` | 3000 | Time to get every sucker off, 60 s |
| `Sinking` | 150 | Time the arm takes to slide back, 3 s |
| `Rise` | 150 | Time to lift her clear, 3 s |
| `Lift` | 200 | The same with the moment she hangs there, 4 s |
| `Flight` | 500 | Time in the air, 10 s |
| `Calm` | 4500 | Quiet time after it, 90 s |
| `Pop` | 125 | Work on one sucker by one person, 2.5 s |
| `Slip` | 2 | Ticks of work lost per tick while nobody pries |
| `FirstLeak`, `NextLeak` | 750, 1500 | When the left and the right seam open, counted from the grip |
| `Brim` | 2500 | Most water in her while it holds her and in the quiet time after it, in units of `Bilge`. Half of what sinks her |
| `Lost` | 50 | How long somebody who held on still counts as holding on while no message comes from their computer, 1 s |
| `Welcome` | 150 | Time for somebody who joins in the air to take hold, 3 s |
| `Squeeze` | 500 | Ticks between two presses of the arm, 10 s |
| `First`, `More` | 1100000, 300000 J | Energy of the first press on a side and of each one after. About 0.17 m deep at first and 0.40 m at the end |
| `Bottom` | 110000 J | Energy of each of the three dents in the bottom, about 0.16 m deep |
| `Groove` | 1.7 m | Half the length of the groove up and down the side |
| `Flee` | 60 m | Distance at which it loses her during the warning |
| `High` | 7 m | How far it lifts her |
| `Sight` | 25000 m | How far the camera sees during the flight. At the top, 130 m up, the flat sea must be drawn 20.6 km out to hide the brown ground of the sky behind it. The rest of the time it is 3500 m, or 16000 m at The Sounding and Noio Bay |
| `Farthest`, `Step` | 450, 50 m | Longest throw, and how much shorter it tries where no water is deep enough |
| `Room`, `Deep` | 40, 12 m | Water this far round the landing place must be this deep |
| `Berth` | 150 m | Least distance from the pier at landing |
| `Splash`, `Glide` | 6, 8 m/s | Speed down and speed ahead when she meets the water again |
| `Kick` | 3 m/s | How much faster than her somebody who let go flies up and out |
| `Reach` | 2 m | How close to the middle of a patch's place a person must stand to pry. Not from the hold |
| `Most` | 3 | Patches of suckers there can be |
| `Along` | Z -5.55 | Where the arm crosses the deck, metres ahead of the deck's middle. The only open part wide enough for it |
| `Side` | 1, -1, 0 | Where a patch is: right rail, left rail, middle |
| `Stand` | X 2.1, -2.1 or 0, Z -4.95 | Middle of the place to pry a patch from, metres |

What changes during an attack:

| Field | Meaning |
| --- | --- |
| `Stage` | Away, Warning, Grip, Leaving, Lift, Flight or Over |
| `Left` | Ticks left in this stage |
| `Each` | Suckers every patch began with |
| `Prying` | Crew slots that pry in this tick, a bit each |
| `A`, `B`, `C` | The patches. `KrakenPatch.Left`: suckers still stuck. `KrakenPatch.Pried`: ticks of work on the next one |
| `From` | Where the warning came, then where it holds her, then where the lift began |
| `Turn` | How she lay when the lift began |
| `Way`, `Far` | Direction and length of the throw |

Worked out from those: `Suckers` (left on the whole arm), `Here` (it is about), `Busy` (the same with the quiet time), `Carries` (it moves the boat), `Aloft` (ticks since the lift began), `At` (nearest patch a person can pry at), `Throws` (whether the throw takes somebody off her), `Path` and `Speed` (place, position and speed at any tick of the lift and the flight).

Kept by the host only, one for each crew slot, in `Watch`:

| Field | Meaning |
| --- | --- |
| `pries` | The left button belongs to the suckers until this player lets go of it |
| `held`, `silent` | Whether their last message said that they hold on, and the ticks since then |
| `welcome` | Ticks for which the throw still spares somebody who has just joined |
| `sorted` | What they press, as the rest of the game sees it: without the button that pries, and with Q kept for `Lost` ticks |

### The groove: `Core/HullDamage.cs`

| Value | Setting | Meaning |
| --- | --- | --- |
| `HullHit.Groove` | metres, 0 for a round dent | Half the length of the groove. Adds 4 bytes to each hit in the packet, which is now at most 405 bytes |
| `HullDent.Narrow` | 1.1 m | Half its width |
| `HullDent.Cup`, `Row`, `Ring` | 0.6, 0.5, 0.24 m | Distance between two sucker marks, from the groove's middle to each of the two rows, and the size of each mark's bright ring |
| `HullDent.groove` | yes or no | This dent is a groove with sucker marks |

### Drawing: `Runtime/KrakenView.cs`

| Value | Setting | Meaning |
| --- | --- | --- |
| `Rings`, `Sides`, `Fine` | 120, 28, 260 | Points along the drawn arm, flat faces round it, and points in which its curve is measured |
| `Inside` | 3.1 m | The suckers lie between this far to the right and to the left. Each patch has a third of the way |
| `Low`, `High` | 5, 60 degrees | Its two rows of suckers, turned this far from straight inward toward the bow, so that both can be seen from the working deck |
| `Thin`, `Thick`, `Taper` | 0.1 m, 0.95 m, 0.07 | Half the thickness at the tip and at most, and what it gains per metre |
| `Reach` | 3 s | Time it takes to come round the boat or slide back |
| `Give` | 0.4 m | How far it follows the side that it presses in |
| `Free` | 0.8 m | How far it rises off a rail without suckers |
| `Hook` | 2.15 m | From the gaff's after grip to its hook |
| `Steep` | 30 degrees | The most the right hand on the gaff is held out above or below level. Only the pole gets steeper, and the left hand with it, about 31 degrees at most. By a rough model of the arms your own sleeves filled up to half the picture when the sucker was overhead, and all of it when you looked 40 degrees to the left. Now it is at most about 13 % |
| `level`, `facing` | | The way to the sucker without its height, and the way the hands are held out |
| `hand`, `front` | (0.27, -0.2, 0.3) for your own, (0.36, 0.05, 0.3) for a crewmate, and 0.25 m | The right hand, metres to the right, up and ahead of your eyes or a crewmate's chest, and how much further along the pole the left one is |
| `far`, `reach` | 0.45 to 1.5 for your own, 1 to 1.5 for a crewmate | Metres from the right hand to the sucker, and the pole's length as a share of the model's |
| `behind` | 0 for your own | How far the end of a crewmate's pole sticks out behind their right hand, past their right side, metres |
| `Way`, `Rail`, `Port` | 22 points, 3, 9 | The way of the arm round the boat, and which points lie beside the right and the left rail |
| `grown`, `loose`, `ends` | | How much of it is out, how far it has risen off each rail, and where on it the suckers begin and end |
| `next`, `ready` | one for each patch | Where the sucker to pry is, and whether that is known yet |
| `place`, `turn` | | The hull that the arm holds. It stays behind when she is thrown |
| `Bar`, `BarWay`, `Grip` | | This player's hands on the gaff, for `LineHands` in `SeaTrial.Squid.cs` |

### Network and hull: `Runtime`

| Value | Meaning |
| --- | --- |
| `KrakenImage.Tick`, `Epoch`, `State` | When it was sent, the trial it belongs to, and the whole `Kraken`. Sent at each change, ten times a second during an attack and once a second in the quiet time |
| `krakenSeen`, `krakenReceived`, `krakenView` | The last image, when it came, and the drawn arm |
| `Vessel.carried` | The kraken has her in the air. Weight, water and collisions are off |
| `ShipView.heronDents` | Bends the Blue Heron's hull. Made at her first dent |

The version that takes this in must raise the network numbers, because `KrakenRpc` is new and each dent takes 32 bytes instead of 28.

### The flood in the hold: `Runtime/SeaTrial.DangerView.cs`

This is for every flood on the Blue Heron and the Northbound, not only the kraken's. A landing dents the bottom from below, so the hold floor has two humps in the middle that stand out of the first centimetres of water. They used to look like dry holes in a flat blue sheet. Now the floor shows through everywhere while the water is thin.

| Value | Setting | Meaning |
| --- | --- | --- |
| `holdWater` | color (0.12, 0.34, 0.38), opacity 0.4 to 0.93 | The paint of the water: the puddles' own without their picture. Its opacity is full from 25 points on, when it stands 15 cm deep |
| `bilgePaint` | | The plain paint that the Tin Minnow's bilge keeps |

### How far you see: `Runtime/SeaTrial.Region.cs`

| Value | Meaning |
| --- | --- |
| `sight` | How far the camera sees in most regions, as the scene has it, metres |
| `shoreSight` | The same for the region on show |
| `now` | What it should be in this frame: `Kraken.Sight` in the flight, otherwise `shoreSight` |

## Limits

- The models of the Blue Heron's hull, hold, rails and lettering are now readable in Unity, so that they can bend. Unity imports them again once.
- The arm is a plain tube and people pass through it. There is room to walk under its middle, but not at the rails. The gaff appears in your hands when you pry, and your own is stretched or squeezed to reach the sucker. A crewmate's keeps its length.
- The hired deckhand does not help yet.
- Ice, piers and the bottom still leave no dents on the Blue Heron, as before.
- The throw goes in one of 16 directions. In our tests from every 250 m of all regions it was at least 150 m long, and at least three quarters of the throws went the full 450 m.
- Crates in the chute are not lost, and a gate that is still closing already protects its rack.
- Somebody on the roof, at the lure or being carried reads "Hold Q", but has to leave that first.
- Somebody whose connection breaks in the middle of their own flight goes on with it when they rejoin.
