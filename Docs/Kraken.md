# The kraken

This is **part one**: plain grey arms on the Blue Heron, without the animal they belong to. It is there to find out whether the fight is fun. The octopus, the storm that always hangs round it, its ground in The Sounding and its contracts come later. For now it only comes when a host calls it.

Nate's rules: get every sucker off in time and it just leaves. Otherwise it picks the whole boat out of the water and throws her. Its grip bends the hull. All the numbers are first guesses and have not been played.

## How to call it

| Where | How |
| --- | --- |
| Blue Heron practice, as host | **Ctrl + F4**, or **Kraken** in the pause menu under Drills |
| A test company at sea on the Blue Heron, as host | **Kraken** in the [test menu](Test-Menu.md) |

It is refused on the other boats, while she is aground, tied up, towed, leaking or bothered by sharks, when a squall would reach her within 190 seconds where she lies, in the 90 quiet seconds after the last one, and where it could not throw her into deep water. While it is here, the squall, leak and grounding drills are refused, and she can't be tied up or sell her catch. **F8** starts a practice over.

## What the crew sees

1. **Something below, 25 seconds.** An alarm, and the water boils harder and harder on both sides. Get 60 m away and it loses her. That costs nothing.
2. **The grip, 60 seconds.** Two or three arms come over the rails and hold her where she is. The side bends in under each arm and gets deeper every 10 seconds. The left seam opens after 15 seconds and the right one after 30.
   The button only pries then. The sorting table and other gear beside the arm don't feel it until you let go and press again.
   Stand beside an arm and hold the **left mouse button** to pry with a gaff. The yellow sucker at the tip comes off first, and the tip draws back to the next one. One person needs 2.5 seconds for a sucker, and two at one arm need half of that. A sucker that is left half done sticks again. An arm without suckers slides off.
3. **All off in time.** The arms sink back. She keeps her net, her fish and her dents. The leaks stay until somebody patches them.
4. **Too slow.** It lifts her clear of the sea and holds her there for a moment, 4 seconds in all. Then she flies about 450 m in 10 seconds.
   Hold **Q** and you ride her down. The wheel, the wheelhouse and the hold are safe without it. Everybody else flies beside her, swims, and is back on deck after the usual 35 seconds, but never before she has landed. Nobody dies of the throw.
   Until she is down, nothing goes from her into the sea: no anchor, net, life ring, hook, skis or lure. Whoever is skiing or hangs on the ring's line when she is lifted, swims. A lure is taken in, and a hook that is out or has caught something is lost. The prompts for all of this are hidden meanwhile.
   A player who joins in the air has 3 seconds to take hold. If the connection drops out while somebody holds Q, they still hold on for about a second.
5. **The landing.** She comes down upright in deep open water, with her bottom pushed in and both seams open. A net in the water and every crate that is not behind a closed gate or in somebody's arms are gone. After that, 90 quiet seconds: no sharks and no second kraken.

| Players alive | Arms | Suckers on each |
| --- | --- | --- |
| 1 | 2 | 6 |
| 2 or 3 | 2 | 10 |
| 4 or more | 3 | 12 |

Five things that are easy to miss:

- **She can't sink while it holds her, nor in the 90 quiet seconds after it.** The water stops rising at half of what sinks her, and all of it runs out when she is lifted. The seams open again on landing. Without the limit she would go down before the throw, or 35 seconds after the landing, just before those who were thrown are back to patch her. When the quiet time is over she has another 22 seconds.
- **Where no deep water is in reach it lets her go.** She may drift somewhere shallow in the warning. The arms then slide off when the time is up, and she isn't thrown. Dug hard into the bottom or on the launch's line, she isn't grabbed at all, or it lets go at once. A launch that is still on its way when she is lifted goes home.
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
| `Runtime/KrakenView.cs` | Draws the arms, the suckers and the gaffs |
| `Runtime/Vessel.cs` | `Carry`: moves the hull along the path instead of the sea |
| `Runtime/Northbound/NorthboundDents.cs`, `Runtime/ShipView.cs` | Bend the Blue Heron's hull too. Scraped plating uses the material that the Northbound's prefab carries |
| `Runtime/RopeTube.cs` | `Draw` can now take a thickness for each point |
| `Tests/KrakenScenarios.cs`, `PlayTests/KrakenSmoke.cs` | Tests outside and inside Unity |

## Every value

### Rules: `Kraken` in `Core/Kraken.cs`

Times are ticks, 50 a second.

| Value | Setting | Meaning |
| --- | --- | --- |
| `Warning` | 1250 | From the first sign to the grip, 25 s |
| `Hold` | 3000 | Time to get every sucker off, 60 s |
| `Sinking` | 150 | Time the arms take to slide back, 3 s |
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
| `Squeeze` | 500 | Ticks between two presses of an arm, 10 s |
| `First`, `More` | 400000, 110000 J | Energy of the first press and of each one after. About 0.17 m deep at first and 0.40 m at the end |
| `Bottom` | 110000 J | Energy of each of the three dents in the bottom, about 0.16 m deep |
| `Groove` | 1.35 m | Half the length of the groove up and down the side |
| `Flee` | 60 m | Distance at which it loses her during the warning |
| `High` | 7 m | How far it lifts her |
| `Farthest`, `Step` | 450, 50 m | Longest throw, and how much shorter it tries where no water is deep enough |
| `Room`, `Deep` | 40, 12 m | Water this far round the landing place must be this deep |
| `Berth` | 150 m | Least distance from the pier at landing |
| `Splash`, `Glide` | 6, 8 m/s | Speed down and speed ahead when she meets the water again |
| `Kick` | 3 m/s | How much faster than her somebody who let go flies up and out |
| `Reach` | 1.5 m | How close to an arm's place a person must stand to pry |
| `Most` | 3 | Arms there can be |
| `rails` | right at Z 0.9, left at Z -5.1, right at Z -5.3 | Side and place of each arm along the deck, metres from the deck's middle. `Side`, `Along` and `Stand` read it |

What changes during an attack:

| Field | Meaning |
| --- | --- |
| `Stage` | Away, Warning, Grip, Leaving, Lift, Flight or Over |
| `Left` | Ticks left in this stage |
| `Each` | Suckers every arm began with |
| `Prying` | Crew slots that pry in this tick, a bit each |
| `A`, `B`, `C` | The arms. `KrakenArm.Left`: suckers still stuck. `KrakenArm.Pried`: ticks of work on the next one |
| `From` | Where the warning came, then where it holds her, then where the lift began |
| `Turn` | How she lay when the lift began |
| `Way`, `Far` | Direction and length of the throw |

Worked out from those: `Suckers` (left on all arms), `Here` (it is about), `Busy` (the same with the quiet time), `Carries` (it moves the boat), `Aloft` (ticks since the lift began), `At` (arm a person can pry at), `Throws` (whether the throw takes somebody off her), `Path` and `Speed` (place, position and speed at any tick of the lift and the flight).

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
| `HullDent.Narrow` | 0.5 m | Half its width |
| `HullDent.Cup`, `Ring` | 0.3, 0.1 m | Distance between two sucker marks, and the size of each mark's bright ring |
| `HullDent.groove` | yes or no | This dent is a groove with sucker marks |

### Drawing: `Runtime/KrakenView.cs`

| Value | Setting | Meaning |
| --- | --- | --- |
| `Rings`, `Fine` | 44, 96 | Points along a drawn arm, and points in which its curve is measured |
| `Stuck` | 2.9 m | Length of arm that carries suckers |
| `Tip` | 0.22 m | From the tip to the first sucker |
| `Thin`, `Thick`, `Taper` | 0.06 m, 0.3 m, 0.075 | Half the thickness at the tip and at most, and what it gains per metre |
| `Reach` | 1.2 s | Time an arm takes to come up or slide back |
| `Pull` | 6 m/s | How fast a tip draws back to the next sucker |
| `Hook` | 2.15 m | From the gaff's after grip to its hook |
| `Way` | 11 points | The way of an arm from the sea over the rail to the deck |
| `grown`, `drawn`, `next`, `ready` | one for each arm | How much of it is out, how far its tip has drawn back, where the sucker to pry is, and whether that is known yet |
| `place`, `turn` | | The hull that the arms hold. They stay behind when she is thrown |
| `Bar`, `BarWay`, `Grip` | | This player's hands on the gaff, for `LineHands` in `SeaTrial.Squid.cs` |

### Network and hull: `Runtime`

| Value | Meaning |
| --- | --- |
| `KrakenImage.Tick`, `Epoch`, `State` | When it was sent, the trial it belongs to, and the whole `Kraken`. Sent at each change, ten times a second during an attack and once a second in the quiet time |
| `krakenSeen`, `krakenReceived`, `krakenView` | The last image, when it came, and the drawn arms |
| `Vessel.carried` | The kraken has her in the air. Weight, water and collisions are off |
| `ShipView.heronDents` | Bends the Blue Heron's hull. Made at her first dent |

The version that takes this in must raise the network numbers, because `KrakenRpc` is new and each dent takes 32 bytes instead of 28.

## Limits

- The models of the Blue Heron's hull, hold, rails and lettering are now readable in Unity, so that they can bend. Unity imports them again once.
- The arms are plain tubes and pass through people. The gaff appears in your hands when you pry, and is stretched or squeezed to reach the sucker.
- The hired deckhand does not help yet.
- Ice, piers and the bottom still leave no dents on the Blue Heron, as before.
- The throw goes in one of 16 directions. In our tests from every 250 m of all regions it was at least 150 m long, and at least three quarters of the throws went the full 450 m.
- Crates in the chute are not lost, and a gate that is still closing already protects its rack.
- Somebody on the roof, at the lure or being carried reads "Hold Q", but has to leave that first.
- Somebody whose connection breaks in the middle of their own flight goes on with it when they rejoin.
