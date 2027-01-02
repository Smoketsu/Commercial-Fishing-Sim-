# Pelicans

Pelicans wait near every berth. On about one trip in three they are after the catch: when the crew starts the sale, they come down and steal fish until somebody slaps them away. Nothing in the game explains this beforehand, so it is a secret for players to find.

**Status:** the rules are checked without Unity. Nobody has played it in Unity or over a network yet. The pelican is drawn in code, without a detailed model. All numbers are Claude's first guesses.

Pelicans are here because Nate asked for them. Brown pelicans only stray to Maine, and none live in Iceland or Alaska, so they are the one bird that does not follow the real place, see [Birds](Birds.md).

## How it plays

- **Usual trips:** two pelicans sit near the berth, on the quay's posts in Gull Inlet and on the water elsewhere. They do nothing.
- **Trips with a raid:** there are six. That is the only sign.
1. Tie up and hold **H** to sell. If at least 8 fish can be stolen, the pelicans come first and the sale waits. **M** does nothing until they are gone.
2. A pelican dives, lands on deck and pulls at a fish. After 2 seconds it flies off with the fish, which is missing from the sale.
3. Stand beside it and right click. The slap sends it back up without a fish. After three slaps that pelican gives up and flies home.
4. After 45 seconds, or as soon as every pelican has given up or they have enough, the last ones leave and the sale goes through by itself.

- One player meets three pelicans, two meet four, three meet five, and bigger crews six. The hired deckhand does not count and does not slap.
- They take at most one in five of the fish they could take. They leave one fish in every box, and never touch tuna, halibut, live crab or fish that are not in a closed box.
- There is no raid on a company's first day, or when less than about 75 seconds of the day are left. No sale becomes late because of one.
- There is no raid while the boat has a leak or water in her, or when a squall is about to hit. If that starts during a raid, the sale goes through at once, because a boat that sinks is paid nothing.
- If the boat drifts off her lines, the pelicans go home and take nothing more. The next sale of that trip has none.
- If the sale does not go through after a raid, the warning strip says so for 8 seconds, and the crew sells again.
- Only free hands slap: not while holding fish, a rod, a line, a harpoon, the net's winch, a tote or a patch, and not while the left button or **T** is held down for work, for example to haul the gillnet. A slap stops no other key, so an emergency stop pressed with it still works.
- With a pelican in reach, a right click slaps it and does not shove a crewmate. **L** always stays [rock paper scissors](Rock-Paper-Scissors.md).
- To try it, host a test session, get at least 11 fish into boxes, press **Pelicans** in the [test menu](Test-Menu.md) and sell.

Not in: a reward for losing nothing, pelicans that react while they sit, and sounds of their own. They use the sounds of the slap, the wind and a landed fish. Every stolen fish looks like a mackerel.

## How it works

The host decides everything and sends the state of the raid at each change, and ten times a second while it goes on. A guest only sends "slap". A stolen fish is really taken out of the hold, so the receipt and the save need no new fields. The network numbers (`Protocol`) must go up with the version that includes this, because `RaidRpc` and `ActionKey.Shoo` are new.

| File | What it does |
| --- | --- |
| [Pelicans.cs](../Assets/Minnow/Core/Pelicans.cs) | Rules, timing, landing places, where each bird is drawn |
| [BirdLife.cs](../Assets/Minnow/Core/BirdLife.cs) | Where they wait |
| [CommercialHold.cs](../Assets/Minnow/Core/CommercialHold.cs), [FirstFish.cs](../Assets/Minnow/Core/FirstFish.cs) | `Loot` and `Steal` for the gear's boxes and for the rods' boxes |
| [SeaTrial.Pelicans.cs](../Assets/Minnow/Runtime/SeaTrial.Pelicans.cs) | When a raid begins, the key, words, sounds, and the birds on screen |
| [SeaTrial.Payday.cs](../Assets/Minnow/Runtime/SeaTrial.Payday.cs) | `Sell`: the sale, which a raid can hold up |

### Numbers to tune

All in `PelicanRaid`. Times are ticks, 50 a second.

| Variable | Value | Meaning |
| --- | --- | --- |
| `Odds` | 3 | One trip in this many has a raid |
| `Least` | 8 | Fewest fish they could take that are worth a raid |
| `Share` | 5 | They take one in this many of those fish, and no more |
| `Most` | 6 | Pelicans there can be |
| `Long` | 2250 | Time in which they come down, 45 seconds |
| `Coming` | 150 | Flight from their places to the boat, and home again |
| `Diving` | 90 | Way down to the deck. This is the crew's warning |
| `Grabbing` | 100 | Time on deck until it has a fish |
| `Rising` | 125 | Way back up |
| `Soonest`, `Latest` | 50, 200 | Shortest and longest time over the boat between two dives |
| `Pause` | 150 | Time between the end and the receipt. The last bird gets home in it, and everybody can read what they took |
| `Told` | 400 | Time for which the crew reads that the sale did not go through |
| `Late` | 20 | Ticks before it lands in which a slap already hits it |
| `Nerves` | 3 | Slaps until one gives up |
| `Spare` | 3750 | Ticks the day must still have for a raid to begin |
| `Reach` | 1.7 | How near a person must be to slap one, metres |
| `Room` | 2.2 | They land at least this far from everybody where they can, metres |

### State

| Variable | Meaning |
| --- | --- |
| `PelicanRaid.Stage` | `None`: nothing yet on this trip. `Called`: the test menu wants one at the next sale. `Here`: it goes on. `Over`: done for this trip. `Refused`: done too, but the sale did not go through |
| `Left`, `Age` | Ticks in which new dives can still come, or until the sale once it is over, or for which a refused sale is still told, and ticks since it began |
| `Stolen`, `Limit` | Fish they have, and the most they take |
| `A` to `F` | The birds, in the order of `BirdLife.Roost` |
| `Pelican.Act` | `Away`, `Come`, `Circle`, `Dive`, `Grab`, `Rise` or `Home` |
| `Pelican.Nerve`, `By` | Slaps until it gives up, and the crew slot of whoever slapped it last, plus 1 |
| `Pelican.Fish`, `Left`, `Spot` | The fish in its bill, ticks left of this act, and where it lands in deck metres |
| `PelicanRaid.Landings` | Open places on the deck of the crew's boat |
| `Watch.Raid`, `raidDice` | The host's raid, and what chooses when and where they land |
| `BirdLife.Pod`, `posts`, `PostX`, `PostTop` | Pelicans on a day with a raid, and the free posts of the quay |
| `BirdLife.pelicans`, `pod` | The ones on posts, and the ones on the water |
| `BirdLife.Flown` | Which of them are away on a raid, a bit each |
| `BirdRoll.Pod` | Where they float at The Sounding, whose harbor is too narrow to search for room |
| `Watch.Threatened` | The boat has a leak, water in her or a squall about to hit, so the sale must not wait |
| `Watch.CanSwat`, `Working` | The one rule for free hands, and the buttons that count as work. The host asks it with the live game (`Shoo`), the key and the prompt with what their computer last heard (`PelicanBy`) |
| `Watch.GearInHand`, `Set.Working` | Whether somebody holds something of the gear or of the longline |
| `Payday.Moored` | Tied up and lying still enough to sell |
| `Watch.RefuseSale`, `DangerLines.NotSold` | Ends the raid with a sale that did not go through, and the words for it |
| `raidSeen`, `raidReceived` | The raid as this screen last heard it, and when |
| `steal` | What takes a fish out of the hold for a pelican |
| `swatAt`, `SwatFrom`, `SwatFor` | When each crew slot last slapped one, and the part of the slap's motion that is shown, seconds |
| `raiderWay`, `raiderFish`, `RaiderId` | Where each drawn raider looks, the fish in its bill, and what is added to its number |
| `BirdView.Raiders` | The raiding birds to draw in this frame |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Pelican` checks where they wait in every region, that every landing place on all three boats is open and can be reached, a raid with nobody slapping and one with every bird slapped, how they fly, that stolen fish are missing from both holds and from the receipt while the books stay valid, that no raid holds up the sale of a boat in danger, and whose hands are free. `PelicanSmoke` in PlayTests plays one raid in Unity and saves pictures. It has not been run yet.
