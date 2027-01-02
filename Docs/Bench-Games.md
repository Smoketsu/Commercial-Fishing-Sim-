# Sort, gut and ice

Each of the three benches on the [Blue Heron](BlueHeron-Working-Boat.md) has a small game of its own. Every box of fish goes through all three: sort it, gut it, ice it. Three people can each take a bench, so a full deck gives everybody something to do.

![The three benches: fish, a can and a crab on the rollers, the yellow line along a belly, and ice over a box](BlueHeron/Benches.jpg)

*The boat's real models with the games drawn over them, rendered outside Unity. Colours and light differ in the game.*

**Status:** the rules are checked without Unity, and the code compiles against Unity's own engine modules. It ran in Unity with version 53 and scripted players. Nobody has played it by hand yet, and one fish per box is newer than that run. Everyone aboard needs the same build. Saves and prices don't change, and Sea Trial need not be generated again.

## How to play

All three use the left mouse button and the look, like [sorting shrimp](Shrimp.md). A yellow ring shows where your hand is.

1. **Sort.** Four fish come with a beer can, a crab or both. Hold **LMB** on a fish, swing to the right and let go: it flies on to the gutting bench. Flick the rubbish away from you, over the side. The wrong way does no harm, because the thing lands on the table again. Take a crab from behind, or it pinches and that hand rests for just over a second.
2. **Gut.** One fish of each box is yours, and the machine does the rest. Hold **LMB** at the pulsing ring and draw the knife along the yellow line to the gills. Off the line the knife slips: that hand rests for 0.8 seconds and the fish starts over. Letting go is fine, the cut stays. A small fish takes one short pull. A big one has a belly to follow.
3. **Ice.** Hold **LMB** on the heap of ice to fill the scoop, then hold it over the box and move across the whole box. One scoop covers a little over half, so it takes two. When all of it is white, **E** takes the crate.

| Catch | Sort | Gut | Ice |
| --- | --- | --- | --- |
| Fish | The game above | The game above | The game above |
| [Shrimp](Shrimp.md) | Picking out crabs and small fish, as before | E | The game above |
| [Scallops](Scallops.md) | Shucking, as before | E bags the meat | The game above |

- No fish can be lost in these three games. Playing badly only takes longer. Fish that wait more than four minutes for ice are worth less, as [before](BlueHeron-Working-Boat.md).
- A box that somebody puts back on the ice bench stays iced. A half iced one keeps its ice while another box is in front of it.
- Several people can work at one bench. Only the knife is for one at a time.
- The [hired deckhand](Deckhand.md) plays all three.
- A script that never misses takes 3.3 seconds to sort a box, 1.5 to gut it and 1.6 to ice it. Testers in Unity took about 11 to sort, 6 for each fish they gutted and 3 to ice.

The one-player lesson for the ring net teaches all three.

## How it works

The host owns everything. Each bench is a `SortTable`, so the host works out a hand from where its player looks, and no new messages are needed. Guests get the state with the deck packet.

| File | What it does |
| --- | --- |
| [BenchGames.cs](../Assets/Minnow/Core/BenchGames.cs) | The three games, the boxes on the benches, and `BenchHand`, which plays them for the deckhand and the tests |
| [SortTable.cs](../Assets/Minnow/Core/SortTable.cs) | The hands. New: things that go forward and not over the side |
| [HeronShip.cs](../Assets/Minnow/Core/HeronShip.cs) | `StepBenches` moves boxes from bench to bench, and the prompts |
| [HeronTrawl.cs](../Assets/Minnow/Core/HeronTrawl.cs) | Holds the benches and puts them in the packet |
| [HeronWatch.cs](../Assets/Minnow/Core/HeronWatch.cs), [HeronDeck.cs](../Assets/Minnow/Core/HeronDeck.cs) | No key at a bench with a game, and which bench somebody stands at |
| [Deckhand.Big.cs](../Assets/Minnow/Core/Deckhand.Big.cs), [HeronCrew.cs](../Assets/Minnow/Core/HeronCrew.cs) | The hired deckhand and the scripted crew play them |
| [BenchView.cs](../Assets/Minnow/Runtime/Heron/BenchView.cs) | Draws the boxes, the line, the ice and the tools |
| [SeaTrial.Heron.cs](../Assets/Minnow/Runtime/SeaTrial.Heron.cs) | The mouse, the height of each bench, and the sounds |
| [BenchScenarios.cs](../Assets/Minnow/Tests/BenchScenarios.cs) | The tests |

Every number marked "trial" is an assumption, to be changed after people have played it.

### Sorting, in `FishTable`

| Name | Value | Meaning |
| --- | --- | --- |
| `Most` | 6 | Places on the table: 0 to 3 are the fish of the box, 4 a can, 5 a crab |
| `rest` | 10 ticks, 0.2 s | How long an empty table waits before the box moves on. Trial |
| `Busy`, `Clean`, `wait` | | A box lies on it, it is done, and the ticks until it moves on |
| `Fish(k)` | | Place `k` holds a fish. It has to go forward |
| `Onward(k)`, `Flops(k)` | | For `SortTable`: fish go forward, and nothing flops, because it has lain on deck for a while |
| `Load(fish, id)` | 1 to 4 fish | Puts a box on the table. The box's number `id` decides on the rubbish and how it lies: a third of the boxes have a can, a third a crab, a third both |
| `turn`, `on` | | In `Load`: the way a piece points, radians, and whether that place is filled |
| `ahead` | 0.45 m | In SortTable.cs: this far past the fore rim a fish has arrived. Trial |
| `Past(k)` | | In SortTable.cs: how far piece `k` is beyond the rim it has to cross |
| `Carry(k, seat, down)` | | In SortTable.cs: takes the piece's number now, because fish and rubbish leave different ways |

### Gutting, in `GutBench`

| Name | Value | Meaning |
| --- | --- | --- |
| `ByHand` | 1 | Fish of each box that are gutted by hand, 1 to 4. The machine does the others as soon as those are done. Change only this number to make the game longer or shorter. It decides how long a box takes here, and so how much two people can sell in a day, so measure [the Blue Heron's quotas](Contracts.md) again after a change. Trial |
| `Plate` | 0.92 m | Height of the board above the deck, measured on the boat's model |
| `X`, `Z` | -2.1, 6.67 | Middle of the line, model metres |
| `share`, `shortest`, `longest` | 0.45, 0.1 m, 0.32 m | The line's length against the fish's, and its limits. The shortest one still fits on the smallest herring and mackerel, 13 to 16 cm as drawn. Trial |
| `bow` | 0.18 | How far the middle of the line bends towards the player, against its length. Above about 0.2 m of line a straight pull slips. Trial |
| `start` | 0.07 m | How close to the ring the knife goes in. Trial |
| `slip` | 0.035 m | How far beside the line it slips out. Trial |
| `sting` | 40 ticks, 0.8 s | How long that hand rests then. Trial |
| `rest` | 10 ticks, 0.2 s | How long a finished box waits. Trial |
| `length`, `top`, `count` | | For each fish its line and the height of its upper side, metres, and how many there are |
| `knife`, `grip` | | Where the knife is, and how far the hand is beside it. `grip` shrinks by 7% a tick, so a press a little off the ring doesn't slip at once. Host only |
| `Box` | | Number of the box on the bench, 0 without one. Guests get 1 |
| `Now`, `Left`, `Cut`, `Seat` | | The fish under the knife, fish still to do by hand, how much of its line is cut from 0 to 1, and the crew slot that has the knife in, or -1 |
| `Busy`, `Clean`, `wait` | | As in `FishTable` |
| `Top` | | The height the hands work with. It follows the fish, so the crosshair lies on the line on a thin herring and on a thick salmon |
| `Line(u)` | | A place on the line, `u` from 0 at the vent to 1 at the gills |
| `Act` | | The knife in one tick. It checks eight places between the last one and this one, and only on the way beside the line, so neither a slow computer nor one long jump gets past the curve |
| `vent`, `gills`, `way` | | In `Act`: where the line begins and ends along the boat, and the knife's way in this tick |

### Icing, in `IceBench`

| Name | Value | Meaning |
| --- | --- | --- |
| `Cells`, `All`, `Whole` | 6, 63, 0x888888 | Parts of a box, two across and three along, the bits of all of them, and `Laid` of a covered box |
| `X`, `Z`, `Top` | -1.84, 8.17, 1.02 m | Middle of the box on the belt, and the height of the fish in it |
| `Wide`, `Long` | 0.13, 0.16 m | Size of one part |
| `HeapX`, `HeapZ`, `deep`, `along` | -2.22, 8.2, 0.2 m, 0.3 m | The heap of ice and half its size, measured on the boat's model |
| `Full`, `fill` | 30, 2 a tick | Ice in a full scoop, and how fast it fills: 0.3 s. Trial |
| `needs` | 8 | Ice that covers one part. Over the box 1 falls out in each tick. Trial |
| `Laid`, `scoop` | | Ice on each part so far, four bits each, and in each crew slot's scoop. Guests know only which parts are covered |
| `Box`, `Cover`, `Busy` | | Number of the box, one bit for each part that is covered, and whether it still needs ice |
| `Cell(n)`, `Heap(at)` | | Middle of a part, and whether a place is on the heap |
| `FishLot.Laid` | | In HeronShip.cs: the same number, kept with the box, so that no ice is lost when another box comes in front of it |

### Around the benches

| Name | Where | Meaning |
| --- | --- | --- |
| `BenchBox`, `Benches` | BenchGames.cs, HeronTrawl.cs | The next box at each bench: `Kind`, and `Fish` with the size and freshness of each. They replace `ShrimpNext`, `BenchKind` and `Bench`, which knew only one box for all three |
| `Fish`, `Gut`, `Icing` | HeronTrawl.cs | The three games |
| `Playing(bench)`, `Height(bench)` | HeronTrawl.cs | That bench has a game now, and the height its hands work with |
| `HeronDeck.Bench(p)`, `n`, `reach` | HeronDeck.cs | The bench somebody stands at: 0 sort, 1 gut, 2 ice, -1 none. It is the nearest one in reach. `reach` is 1.15 m, and 1.21 m at the ice |
| `ShrimpTable.At(h, bench)` | Shrimp.cs | Somebody stands at that bench with free hands |
| `Gutted(kind)` | HeronShip.cs | The knife goes to it at the second bench: everything but shrimp and scallops |
| `StepBenches(clock)`, `lot`, `from` | HeronShip.cs | Once a tick after the crew has worked: moves finished boxes on, loads the next ones and fills `Benches`. `lot` is the box at the front of the list `from`, and `on` the place of the box that got ice in this tick |
| `BenchHand`, `beat`, `holding`, `pouring` | BenchGames.cs | Plays any of the games from what a screen shows. Ticks since it took or let go of something, whether it holds something, and whether the scoop was full and is not empty yet |
| `layout` = 156 | HeronShip.cs | Version of the deck packet. The three games take 3 bytes while the benches are empty, and with a box on each about 70 more than before |

### On the screen

In [BenchView.cs](../Assets/Minnow/Runtime/Heron/BenchView.cs), called from `TrawlView`:

| Name | Value | Meaning |
| --- | --- | --- |
| `plate`, `belt`, `middle` | 0.95, 0.947 m, -1.84 | Height of the rollers and of the belt's edges, and the middle of the belt across the boat. Measured on the boat's model |
| `gap` | 0.69 m | From the gutting board to the fish that wait on the belt, and to those that are done |
| `longest` | 0.5 m | A longer fish is drawn this long in the box of ice, so that it fits |
| `dots`, `chips` | 15, 14 | Most marks along the line, and pieces of ice on one part |
| `l`, `marks`, `step` | | In `Gut`: the line's length, how many marks it gets, about one every 2 cm, and the metres between two. A mark is half as wide as that, so that a small fish shows between them, and the ring where the knife goes in is smaller on a short line |
| `shape`, `meat`, `scoop`, `note` | | Put the model of a fish, a scallop's meat or a scoop of shrimp under a parent, and list a fish for the label over it. From `TrawlView` |
| `fish`, `kinds`, `shrimp`, `junk`, `seen` | | Four fish for each bench and the kind they show, boxes of shrimp, the can and the crab, and what lay on the table in the last frame |
| `line`, `lineLook`, `start` | | The line along the belly, and the ring where the knife goes in |
| `tray`, `ice` | | The open box, and the ice on each part of it |
| `rings`, `ringLook`, `knives`, `scoops`, `full`, `falling` | | For each crew slot: the ring, the knife, the scoop, the ice in it and what falls out |
| `had`, `shaken` | | Ice in each scoop in the last frame, and when some last fell out, seconds |
| `free`, `hurt`, `todo`, `cut`, `circle` | | Colours of a hand and a hurt hand, of the line before and after the knife, and the shape of a ring |

In SeaTrial.Heron.cs `Playing()` is the bench with a game that you stand at, or -1. There the keys are shown lower, and the left button throws and shoves nothing. `heardJunk`, `heardKeepers`, `heardGutted`, `heardIce` and `heardIcing` are what the last frame showed, so that each sound plays once.

## Known limits

- The box, the scoop and the ice are simple shapes. The finished `IceScoop` model is not in the scene yet, and adding it would mean generating Sea Trial again.
- The crab on the sorting table turns its claws toward a hand but doesn't raise them, as the one among the shrimp does.
- The old practice scene, Blue Heron B3, keeps its single key presses.

## Checks

`dotnet run -c Release --project Tools/Checks -- only Bench` runs:

- `BenchSort`: fish only leave forward and rubbish only over the side, also on a deck that leans 9 degrees. A crab pinches from the front.
- `BenchGut`: the ring, the slip, going on with a cut, two people, an unsteady hand on small, middling and large fish of every kind, a straight pull, and one long jump.
- `BenchIce`: one scoop is not enough and two are, boxes that come back, and ice on a part that isn't covered yet. Also which bench is in reach.
- `BenchPacket`: three people at three benches, the same on a guest's screen, and damaged packets.

The scripted trips, the lesson and the hired deckhand's trips play the games too.
