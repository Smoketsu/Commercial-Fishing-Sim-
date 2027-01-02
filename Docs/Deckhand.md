# Sailing alone with a hired deckhand

One player can play the ordinary campaign alone. When only one player is connected and the captain leaves the pier, a computer deckhand comes along for that day. You steer and find the fish. The deckhand works the gear.

**Status:** the rules pass the portable checks outside Unity, and the code compiles against Unity's own modules. It has not run in Unity and nobody has played it.

## How to play it

1. Start or continue a company. On the **CREW** tab, pick who to [hire](#who-you-can-hire). Then sign and leave the pier as usual. Nobody has to join.
2. Bring the boat to the fish and stop. The panel at the bottom right says what the deckhand is doing. On the bigger boats it also tells you to slow down for the net or a pot, or to move on for the next pot.
3. Press **V** to give them the one order there is: work, or stand by. The panel says what V does next.
4. Fish yourself as well if you like. The deckhand takes another rod, line or station and leaves yours alone.
5. Sail home, tie up and sell. The deckhand never steers and never sells.

| Gear | What you do | What the deckhand does |
| --- | --- | --- |
| Rods | Stop beside a feeding school | Casts, fights, ices, and packs and stows each box of four |
| Ring net | Press V, sail the ring and come back to the marker | Works the winch, brails, and packs every box by hand: ice, lid, and onto its pad. With no box left, it throws back what it holds, lets the rest of the net go and brings the net home. While a rod fish is still loose or in someone's hands, it may hold the last box, so the deckhand waits before throwing anything away. Called away with an armful, it puts the fish on deck and picks them up again later. Stands by after each set |
| Longline | Press V, steer for setting and pick up the marker | Baits, sets, hauls, unhooks and ices one line. Fishes with a rod until then and afterwards |
| [Gillnet](Gillnets.md) | Throw the marker and set the net. Later press V and bring a marker to the hauler | Hooks it, hauls, pulls the fish free and ices them. Fishes with a rod until then and afterwards |
| Squid | Anchor on the ground. Take the lamps, which pays best | Jigs and ices. Works the lamps too when you do not |
| Tuna | Stop on the ground. Once one is on, follow it, and tow it at 1 to 6 knots while it bleeds | Baits, chums, and does every job of the fight that you leave open |
| Blue Heron, ring net | Hold her with the school in the ring | Shoots the net, waits up to 30 seconds for the whole school, hauls it, throws the fish from the deck into the hatch, [sorts, guts and ices](Bench-Games.md) them, and latches the boxes in the racks. It [mends](Net-Mending.md) no net, and waits with this one, the trawl and the shrimp net while you do |
| Blue Heron, shrimp | Tow across the mud, then stop | Fits the shrimp net, shoots, hauls, clears the deck, sorts and stows |
| Blue Heron, scallops | Tow slowly across the bed, then leave the engine in neutral for 5 seconds to have it hauled. When a boulder holds the dredge, neutral for a second or two frees it and the tow goes on | Fits the dredge, shoots, hauls, clears the deck, shucks and stows |
| Blue Heron, poles | Stop beside the school and take a [pole](Poles.md) | Nets bait, throws it, runs the spray while you hold a pole, clears the deck and stows |
| Northbound | Stop on crab ground, move 15 m between pots, come back to the buoys | Sets and lifts the pots, sorts, and carries the baskets to the wells. It lifts a pot once waiting brings no more crab, also where the ground is fished empty, sets none where nothing would be left for it, and then asks for another ground. It hangs no [bait](Bait.md), and waits with the pot while you do |

Leaks and a fouled intake come before any other work, also while the deckhand stands by. They hold on when a squall is about to strike.

The quota is the one for a crew of two. The deckhand is not one of the crew in the books, so wages, training and prices are unchanged.

## Who you can hire

You can pick somebody else before every trip, also when a day that was cut off starts again. The game keeps whoever you hired last, also after days with friends and in later contracts, and begins with the plain deckhand.

| | Takes | On deck | With a rod |
| --- | --- | --- | --- |
| Greenhorn | 10% of the day's sale | Walks slowly, a bit over a second between two jobs | Only winds |
| Deckhand | 15% | Walks, half a second | Also pumps the rod |
| Old hand | 25% | Runs, a quarter of a second. Walks the last 20 cm | Also keeps the rod pointed at the fish |

The share comes off the sale before you set wages. The PAY tab shows it under what was sold. The contract's target still counts the whole sale. A day that sells nothing costs nothing, so a company without money can always sail. Days sailed before deckhands were paid stay free.

A Tin Minnow full of rod fish and the other gear, scripted as in the table further down:

| | Greenhorn | Deckhand | Old hand |
| --- | --- | --- | --- |
| Rods, 24 mackerel, mean of 12 days | 8.1 min | 6.3 min | 5.4 min |
| Rods, pollock, mean of 12 days | 15 fish in 18 min | 21 fish in 16 min | 24 fish in 7.4 min |
| Blue Heron, ring net, 11 boxes, before it took whole schools | 3.7 min | 2.5 min | 1.9 min |
| Northbound, four baskets | 9.6 min | 8.6 min | 8.2 min |
| Squid in 18 min | $432 | $504 | $504 |
| A leak on Tin Minnow | 37 s | 31 s | 27 s |

Pollock have to be fought with the rod pointed at them. The other two do not aim, so they break about one line a day (greenhorn) or three (deckhand), and it is worth taking the pollock rods yourself.

The ring net on Tin Minnow, the gillnet, tuna and scallops hardly differ, because there the gear or the fish sets the pace.

**With friends nothing changes.** Two or more players who leave the pier together never get a deckhand. A friend cannot join in the middle of a day that began alone. The menu tells them why. They can join once you are back at the pier, and the deckhand stays ashore on the next day you sail together. Everybody needs version 25 or later, because an older game cannot read a company with a day sailed alone.

## What a day alone brings in

Scripted: the boat is held beside the fish, and the player does nothing but steer, or hold the lamps for squid. "Most asked" is the most a contract in Gull Inlet asks for one day, [in its own fish](Contracts.md#how-an-offer-is-made).

| Gear | Landed | In | Most asked |
| --- | --- | --- | --- |
| Rods | 24 lines, $384 of the usual size and [more far out](Fish-Size.md#where-the-big-ones-are) | 6.3 min | $437 |
| Ring net, one set | 12 herring, half of six boxes | 1.7 min | $586, two sets |
| Longline, one line | 4 cod | 5.4 min | $175, one line |
| Gillnet, one net of 12 cod | $720 | 5.5 min to haul and ice | $437 |
| Squid | $504 | 18 min | $612 |
| Tuna, boat lying still | 1 tuna, $2,080 | 5.5 min | $2,100 |
| Tuna, boat following it | 1 tuna, $2,600 | 4.5 min | $2,100 |
| Blue Heron, ring net | 12 boxes of the first 16 | 3.3 min | $3,500 for mackerel, so go to several schools |
| Blue Heron, shrimp | 9 boxes, $1,800 | 6 min | $1,575 |
| Blue Heron, scallops | 9 boxes, $1,728 | 11.6 min | $2,450 |
| Northbound | 6 baskets, $12,480 | 12 min | $8,750 |

A player alone signs as a crew of two, so the quota is never more than 60% of a good day: $416 for squid and $1,666 for scallops, for example.

The longline leaves boxes empty. Rod fish fill them on the same day. They bring money but don't count for a cod or halibut job.

`SoloContract` plays all of contract one: the game's own autopilot sails a boat with real hull forces out and home for three days, and the game is closed at sea once. It sold $1,221 against a quota of $560, and was done on the second day.

## Names and values

`Core/Deckhand.cs`, every boat:

| Name | Value | Meaning |
| --- | --- | --- |
| `Deckhand.Id` | largest number there is | Its crew id. The mate of practice has the same one, so a real player who joins takes its place |
| `Hire` | None, Greenhorn, Deckhand, OldHand | Who was hired for a day. Saved by number. None is a day with a crew, or from before deckhands were paid |
| `ForHire` | three rows | Who can be hired: `Who`, `Name`, `Share` in percent, `Pause`, `Pace`, and `Note`, the words on their card. Change skill here. **Do not simply change a `Share`:** a receipt keeps who was hired and not what they were paid, so a new share changes old days too, and a save whose books no longer add up will not open. Save the share with each receipt first |
| `Terms(who)` | a row of `ForHire` | The plain deckhand's for None |
| `who` | Deckhand | How skilled this one is |
| `Pause` | 60, 25 or 12 ticks | Time between two presses of a key |
| `pace` | 0.6, 1 or 1.5 | Part of a full walking pace. Over 1 runs |
| `Chest` | (-0.81, 0, -0.35) m | Where it stands to use Tin Minnow's ice chest |
| `Working` | true | The player wants it to work the gear |
| `onLine` | false | It works the longline or hauls the gillnet, and not a rod |
| `lid` | false | It opened the ice chest for the gillnet's fish, so it shuts it after the last one. It leaves it open when someone else stands at the chest or has a rod fish out of the water (`shared`) |
| `Doing` | text | What it is doing, for the panel |
| `Next` | text | What the order would do now, for the panel |
| `left` | metres | How far the place is that it walks to in this tick. An old hand runs only above 0.2 |
| `wait` | 0 to 25 ticks, more at the lamps and the tub | Time until its next press |
| `click` | counter | Number of its last press on the bigger boats, which ignore one they have seen |
| `pumping` | false | It started the bilge pump, so it stops it again |
| `bolt` | 0 to 3 | Bolt of the plate it turns |
| `seq`, `hull` | per tick | Input number and pose of the boat |
| `Footpath.Cell` | 0.1 m | Grid on which it looks for its way |
| `Footpath.floor` | per grid point | Deck height, or NaN where nobody can stand. Learned on the way |
| `Footpath.deck` | boat, rail gear, ballast, full net | The grid is learned again when one of these changes |
| `Footpath.route`, `goal` | deck metres | Points still ahead, and where they lead |
| `Footpath.rest` | 10 or 50 ticks | Wait before it looks for a way again |

`Core/Deckhand.Small.cs`, Tin Minnow:

| Name | Value | Meaning |
| --- | --- | --- |
| `Net`, `Squid`, `Tuna`, `Gill`, `Line` | null when not fitted | The gear of this trip |
| `netCrew` | one per set | The script that works the net. Its `Pause` is the deckhand's |
| `netCrew.Fresh` | true until the ring is closed | With every box full, a fresh set is not started and the panel says "Every box is full" |
| `unsettled` | true or false | A rod fish that is not iced yet holds the pad of its box. The panel says "Waiting for the rod fish" when that leaves the net's fish no box |
| `mate`, `more` | true or false | Fish for the box in the chest are in a crewmate's arms, or anywhere on their way. They go first, and until then the box stays open. The panel says "Waiting for your fish" when only yours are missing |
| `netCrew.Waits` | true or false | The same for the ring net. It brings a ring that is still out home first. Then it lets go of the winch and does not set the net again until your fish are in the box |
| `netCrew.AtWinch` | true or false | Its next job is at the winch. While you have that, the panel says "You have the winch" and it stays where it is |
| `comes` | true or false | The gillnet comes in, or will once its marker is hooked again. Until the order is taken back, fish in it keep the box open |
| `scoops`, `blocked` | true or false | At the ring net: fish lie alongside, and the well has no room for the next scoop. While more fish for the box are coming, the other kind stays in the well and on deck, unless it blocks the well |
| `surplus` | true or false | At the gillnet: the pen is full of the other kind, which has no box left. The deckhand throws an armful back to make room. With a box left for them, a full pen still closes the box in the chest |
| `shut` | a box, or none | See `CatchHold.Box`. The fish it carried did not go with those in the tub and nothing more was coming for it, so it put them down and packs that box first, unless a fish for it turns up. A later box stays open. `NetCrew.shut` is the same for the ring net |
| `Latch`, `PackBox` | | Carries the box in its arms to `CatchHold.Pad`, and does the next step for the box in the chest. For rod boxes and gillnet boxes. `NetCrew` does both for the ring net |
| `gathered` | true above 0.9, false below 0.3 | Enough squid are under the boat to go from four lamps to two |
| `pull`, `leftArm` | 20 ticks | Pace of hauling a jig line, and the arm that pulled last |
| `lastPull`, `pressed` | per tick | Buttons of the tuna work, where every press counts |

`Core/Deckhand.Big.cs`, Blue Heron and Northbound:

| Name | Value | Meaning |
| --- | --- | --- |
| `Enough` | 4 fish | Fish in the ring that are worth a haul. Fewer when the bait tank has room for only one to three more |
| `patience` | 1,500 ticks, 30 s | Longest wait with the ring net in the water |
| `Target` | the contract's fish | Tells it to fit the shrimp net or the [dredge](Scallops.md) |
| `inWater` | ticks | Time the net has been in the water |
| `jammed` | false | It locked the chute to free a jam or mend the handwheel, so it unlocks it again |
| `broken` | true or false | The chute is jammed, or a crate broke the handwheel below. The deckhand locks the feed on deck and frees or mends it below. The panel says "Freeing the chute" or "Mending the handwheel" |
| `NetBench.Wanted` | true or false | Somebody is [mending the net](Net-Mending.md), or did in the last 5 seconds. The deckhand leaves the net on the drum and the panel says "Waiting for the net to be mended" |
| `holds` | true or false | It leaves the pot on the launcher, because somebody lies in it or has a jar of [bait](Bait.md). Meanwhile it takes baskets below. A blocked return pipe and a well that is not latched come before any work on a pot |
| `hand` | | Plays the [games at the Blue Heron's benches](Bench-Games.md) for it |
| `beat`, `holding` | ticks, false | Time spent on one stray on the sorting table, and whether it is in the hand |
| `apart` | 15 m | Distance between two pots |

`Longline/Core/LineHand.cs`: `Kit` is the kit of this trip, `crew` the script for one line, `pause` the ticks between two of its actions (28, 12 or 5), and `epoch` the number of the line it began, or 0.

`Runtime/SeaTrial.Deckhand.cs`: `hand` is the deckhand of this trip, on the host only, or null. `hire` is who the player picked since the game was opened, or None. `Hiring` is who comes along next: that pick, else `LastHire`, else the plain deckhand. `HireCard` draws one of them on the CREW tab, and `HireNote` in `SeaTrial.Jobs.cs` the words above the sail button.

`Core/Payday.cs`: `Refusal` is what a guest reads when the host turns them away, `Full` is that text for a full crew, and `NoAnswer` is what they read when no reason arrived. `Crewed` is one player or more, `Alone` is exactly one outside a test company, and `Hired` is a day at sea that one player began. `Receipt.Hand` is who was hired for that day and `Receipt.HandPay` their share in dollars, rounded down. In `Depart`, `hand` is who to hire, and None means the plain deckhand. `Company.LastHire` is whoever was hired last in any contract, or None. Only the host has all the books for it.

`Core/PortCodec.Commercial.cs`: `CFYC`, `CFY9` and `CFYX`, and `CFYD` and `CFYZ` [after them](Contracts.md#names-and-values), mark saves and reports that say who was hired and [how large each fish was](Fish-Size.md): a company without commercial books, one with them, and a test company. All older saves still open.

`Core/NorthboundHull.cs`: `mount`, 0.52 m, is the tallest ledge that feet follow below the engine stair, and `Reach` says where it holds. Someone who stepped off the engine stair while running used to be shut in the port passage for good.

## Limits

- An older version of the game cannot open a company once this one has saved it, or join it.
- Only a player alone can hire, and only one deckhand. A test company never has one.
- The deckhand does not knock ice off the boat, free a net from a rock, throw the life ring or drive off sharks.
- They do not talk or shout.

## Tests

`dotnet run -c Release --project Tools/Checks only Solo` runs the days above, `SoloRods` with all three deckhands (each must be faster than the one before, fill every box and lose no fish off the deck), `SoloLooseFirst` (a loose fish comes before one still swinging aboard), `SoloTunaRail` (an old hand reaches the spot beside a tuna from everywhere, at both rails), `SoloShare` (what they are paid, and two saves from before), `SoloHandwheel` (a crate breaks the Blue Heron's handwheel, with and without a crate in the deckhand's arms), `SoloNetFull` (a net set with one box left, for herring and for a mixed catch), `SoloNetMixed` and `SoloGillMixed` (two boxes left for two kinds of fish, which fit only when no box is closed too early, with all three deckhands), `SoloNetLastFish` (the net stays home while the player holds the last fish for a box), `SoloNetCrowded` (fish for the open box are still in the net, behind a full well or far out), `SoloNetBesideWinch` (a fish lies in reach of the winch), `SoloNetOtherBox` (the player swaps the box while the deckhand is away), `SoloGillFar` (a real haul with fish for the open box far along the net, once with a full pen and one pad, and once pulled off the hauler on the way), `SoloNetYourWinch` (the player hauls while other fish lie on deck), `SoloNetWaits` (the last box is held by a loose rod fish), `SoloNetCalledAway` (told to stand by, or a leak, during that wait), `SoloNetTakesOver` (the player leaves the well and the scoop full), `SoloBreaker`, `SoloRepairs` and `SoloContract`. `dotnet run -c Release --project Tools/Longline only HiredHand` runs the longline.
