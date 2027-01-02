# Scallop dredging on the Blue Heron

A fourth gear on the [Blue Heron](BlueHeron-Working-Boat.md)'s winch, at Bell Bank and in Gull Inlet. A steel dredge is dragged over rocky ground. One pull over a marked bed brings up about 25 scallops and some rock, and one along a whole row of beds about 75. The crew clears the deck, opens every shell by hand and ices only the meat.

![The dredge on the stern deck, its catch behind it, and the port in the bulwark where rock goes out](Scallops/Deck.jpg)

*The real models at their places aboard, rendered outside Unity. The barred hatch in the deck is shut here.*

**Status:** the rules pass the portable checks outside Unity. The drawing code compiles against Unity's own engine modules, except for calls into the render pipeline, input and network packages, which that check cannot see. Two scripted players went through a whole trip in Unity with version 39. What was changed after that, the float on the wire, the water and rock of the rising dredge, the place of the keys and the meat on the benches, has not run there, and nobody has played it by hand. Nate's playtest of 1 January 2027 found it a bit boring, so there are now three times as many beds, two to four times as many scallops in a pull, and flags, labels and chart marks that show where they are. Those have not been seen in Unity yet. Every number marked trial is a first guess. **Generate Sea Trial again**, or none of the new models show.

## How to play it

| Step | Where | Key |
| --- | --- | --- |
| Fit the dredge. R changes ring net, trawl, shrimp net, dredge and back, and leaves out what has no ground in this water | Winch controls at the stern | R |
| Go to a bed. Four orange buoys with yellow flags stand round each one, a label over the nearest points the way from any distance, and the chart shows them all in amber. The panel at the top right has distance and bearing too | Wheel | W and S, A and D |
| Drop the dredge and tow it slowly between the flags. A large orange float shows where the dredge is, 30 m behind the boat | Winch controls, then wheel | E |
| Watch what goes in. The panel says "Scallops in the dredge" with a count and "+2" when two more came in, or "Only rock in the dredge". Scallops rattle and make the orange float on the wire jump, rock only knocks and twitches it. The float hangs off the starboard quarter, where the skipper sees it through the after windows | Anywhere aboard | |
| Slow down below 3 knots and haul. For the last 4 seconds the dredge hangs over the stern and swings, so stay clear | Winch controls | E |
| Tip it out | Forward end of the dredge | E |
| Push the pile to starboard. Rock goes out of the port in the bulwark, scallops drop through the bars of the hatch | Stern deck | Pusher: hold the left mouse button and walk |
| Throw one by hand. Scallops go down the hatch, everything else goes over the side | Beside it | R, with free hands |
| Shuck: slide the knife slowly across, flick the shell open, then slide slowly to scoop the meat out | Sorting table | Hold the left mouse button on a shell and turn the look |
| Bag the meat with E, [ice it](Bench-Games.md) and stow it | Benches, chute and hold | E, and the left mouse button at the ice |

- **Line up the row.** Every ground has three beds in a row, 45 m apart. One slow pull along all three brings about 75 scallops, which is 19 boxes or more, because each bed fills boxes of its own. Across one bed it is about 25.
- **A bed that is fished out loses its flags**, its label and its mark on the chart. They come back the next day, or at once when the weak link breaks and the catch falls back.
- **Slow is always right.** Faster than about 3.9 knots in 20 m of water, or 2.9 in 30 m, the dredge lifts off the bottom and catches nothing.
- **A boulder** stops the dredge, and the tight wire holds the boat back. Put the engine in neutral for a second and it rolls off. Pull on for four seconds and the weak link breaks: what was in the dredge is lost, and it has to be hauled and shot again. Each bed has three boulders on or beside it, in the same places every day, so a crew can learn them.
- **In a swell** the hanging dredge swings with the roll and knocks down anyone it hits. The winch controls are within its reach when it swings far.
- **Rock left on deck** slides with the boat, and the next haul lands on top of it. What lies there also takes the room of the next haul, whichever net brings it: with 96 pieces in the net and on deck together none of them takes more, and the panel says "Clear the deck first".
- **Too fast with the knife** and it slips: into your glove while the shell is shut, which stops that hand for just over a second, or into the meat once it is open. Torn meat still sells. Tear the same one twice and it is lost.
- **Several people** can shuck at the same table, each with a knife, and one can push rock while another shucks. One person can do it all, more slowly, and the [deckhand](Deckhand.md) does everything but the steering.
- **Now and then** the pile holds somebody's boot, underpants or a beer can.

Scallops travel in bags of 40, and a bag sells for [$48](Prices.md). Four bags fill a box. The tables below count bags.

## What is true and what is chosen

NOAA Fisheries describes the dredge as a [mouth frame with a collection bag, towed at about 2.5 knots](https://www.fisheries.noaa.gov/national/bycatch/fishing-gear-dredges), and says that [most boats land shucked meats, and that crews use 4-inch rings so that small scallops fall through](https://www.fisheries.noaa.gov/species/atlantic-sea-scallop). The game leaves out the turtle deflector and the size limit. The beds, speeds, boulders and share of rock are made up for play. Bell Bank stands for north Iceland. The scallop there is the Iceland scallop, which lives [in bays and fjords at less than 80 m](https://www.hafogvatn.is/static/extras/images/scallop_2025_techreport_en.html). Húnaflói on the north coast gave 18,000 tonnes from 1970 to 2003. The fishery closed in 2003, and only a small one is left in the west, so dredging at Bell Bank is the game's own idea. Both regions use the model of the American sea scallop. Even 45 scallops a tow is far fewer than a real one, because every shell is opened by hand.

## What a script lands

| Measured | Result |
| --- | --- |
| One slow tow over each of the 24 beds | 24 to 27 scallops, 5 rocks |
| One slow tow along a row of three beds | 76 scallops, 12 rocks, 21 boxes |
| Two people, two beds, one landing | 12 boxes with 48 scallops in 6.8 minutes, walking not counted |
| Part of that: clearing the deck by hand, and shucking | 40 and 112 seconds, by a script that never slips |
| 12 boxes | $2,304 for scallops of the usual size, against a most-asked quota of $2,450 in Gull Inlet and $1,225 at Bell Bank |
| One player who only steers, with the deckhand | 9 boxes in 11.6 minutes, with one bed in each tow, most of it below a knot |

## Names and values

Positions on the boat are model metres: X starboard, Y up, Z forward from the transom. 50 ticks are a second.

The beds and the rubble, in [Scallops.cs](../Assets/Minnow/Core/Scallops.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `ScallopGround.Kind`, `MarketFish.Scallop` | 13 | Number of scallops among the schools and in the books. They must be equal |
| `ScallopGround.In(id)`, `All`, `Here` | | The beds of a region, those of the region the game is in, and whether it has any |
| `bell`, `gull`, `none` | 12, 12, 0 beds | Three beds each on Bell rocks, Middle shell, North shell and Rib gravel; Lamp, East, South and North gravel; and the beds of every other region |
| `Name`, `Point`, `Stock` | 32 each | Name of the ground on the job chart, which its three beds share, middle in world metres, and scallops on it each new day. At most 32. Trial |
| `turn`, `Boulder(k)` | | Where a bed's first boulder lies, degrees, and the place of boulder `k`: 4, 8.5 and 13 m from the middle |
| `Radius`, `Boulders` | 9, 3 | Size of a bed, metres, and boulders on and beside it. Trial |
| `Patches`, `Apart` | 3, 45 m | Beds on one ground, and metres between two of them. In the list the middle one comes first. Trial |
| `Thin` | 8 | With fewer scallops left a bed counts as done. Trial |
| `Flag` | 8 m | How far east or west and north or south of the middle each of its four flag buoys stands |
| `Ground(name, east, north, turn, row)` | | The three beds of one ground. `row`: the way they lie, degrees from north. `turn`: for the first bed, 50 more for each of the others |
| `Bell(name, east, north, turn, row)`, `Join` | | A ground at Bell Bank, in the measures of `BellWater.P`, and all grounds of a region in one list |
| `RubbleLook` | Rock, Shell, Crab, Boot, Pants, Can | What a piece of rubble is |
| `Rubble.Kind` | 100 | Its number on deck. Never in a school or in the books |
| `Rubble.Step`, `Most` | 8, 12 | Metres of bottom that bring up one piece, and most pieces in one haul. With the 76 scallops of a whole row that is 88 pieces, just within the 96 of `Heap`. So the crew clears the deck before the next pull. Trial |
| `Piece(key)`, `Look(mark)`, `Name(mark)` | | Makes a piece from any number, tells what it is, and what a prompt calls it. The look travels in the place where a fish has its freshness |
| `n`, `dice` | 0 to 59 | In `Piece`: the scrambled number, and the roll. One piece in sixty was lost by somebody, 33 are rock, 17 shell and 9 crab |

The dredge, in [HeronTrawl.cs](../Assets/Minnow/Core/HeronTrawl.cs):

| Name | Value | Meaning |
| --- | --- | --- |
| `Dredging` | | The dredge is on the winch |
| `Next` | | The gear that R fits now |
| `HalfDredge` | 6 | Half the width of bottom it clears, metres. Wider than the steel, because nobody sees the bed. Trial |
| `steel`, `rises` | 60, 20 | It hangs at 60 − 20 × pace metres, with pace in metres a second. Trial |
| `plunge`, `touch` | 1.5 s, .5 m | Time it takes to follow a new pace, and how near the bottom it digs. Trial |
| `bump` | 2.5 | A boulder this close stops it, metres. Trial |
| `Fast`, `stuck` | | A boulder holds it, and which ones have held it on this tow, a bit each in 64. None holds it twice |
| `spring`, `strain`, `Hold` | 60,000 N/m, 200,000 N | Pull of the wire for each metre it is stretched, the most it pulls, and the force on the boat now. `Vessel` puts it on the stern, on the host only. Trial |
| `idle`, `slackTicks` | 50 | Ticks with the engine in neutral, and how many free it. Trial |
| `pull`, `weakTicks`, `Broke` | 200 | Ticks of pulling on, how many break the weak link, and that it is broken. Trial |
| `past`, `way` | | In `Heave`: metres the wire is stretched, and the direction from the dredge to the boat |
| `dragged`, `pieces` | | Metres since the last piece of rubble, and pieces this trip |
| `Keep`, `Bag` | | Scallops in the dredge, and everything in it |
| `Beds` | 16 bits | Beds with at least `Thin` scallops left, a bit each in the order of `All`. `HeronShip` sets it five times a second, and the deck packet carries it to every screen |
| `Heap`, `Stuffed`, `Pieces` | 96 | Most pieces in a net and on deck together, whether that many are there, and how many there are. It is the number of places in the bed for loose fish, `SpillBed.Capacity` |
| `PortAft`, `PortFore` | 2.6, 5.4 | Ends of the port in the starboard bulwark |
| `Hang`, `wire`, `calm` | 4 s, 3.2 m, .35 /s | How long it hangs at the end of a haul, the wire it swings on, and how fast a swing dies out. Trial |
| `Sway`, `swing` | at most 1.2 m | How far it has swung to starboard, and how fast it moves |
| `hits`, `hurts` | .8 m, .35 m/s | It knocks down whoever is this close, while it moves faster than this. Trial |
| `Hung(left, sway)` | | Where the hanging dredge is, `left` seconds before the end of the haul |
| `loose` | | What can lie on deck, by its number in the packet |
| `Bed.Rock`, `Blades`, `Leaves` | | Which pieces are rubble, both pushers in this tick, and where a piece leaves the deck. The flap of the port lets out what a blade pushes, not what the sea moves |

Shucking, `ShuckTable` in Scallops.cs. The hands are those of [the shrimp table](Shrimp.md#names-and-values), in SortTable.cs:

| Name | Value | Meaning |
| --- | --- | --- |
| `Shell` | Shut, Slit, Open | One scallop: `On` the table, `Stage`, `Torn` once, `Cut` metres the knife has slid, `At` its place, `Seat` who has the knife in it, or −1 |
| `Most` | 4 | Scallops in a box |
| `Across` | .2 | Metres the knife slides through a shell, or under its meat. Trial |
| `Slip` | 1.2 | Fastest slide that does not slip, and slowest flick that opens the shell, metres a second. Trial |
| `reach`, `leave`, `wide` | .15, .32, .8 | How close the hand must be to put the knife in, how far from the middle it comes out, and how wide a flick may go before the knife comes out, metres. Trial |
| `sting`, `rest`, `wait` | 60, 25 | Ticks a cut glove hurts, ticks before a finished box moves on, and ticks left of those |
| `Busy`, `Left`, `Clean`, `Lost` | | A box lies there, shells still to do, ready to move on, and which meats were cut to pieces |
| `Load`, `Clear`, `Leave`, `Held`, `Step`, `Write`, `Read` | | Put a box on, empty it, let go for a crew slot that changes hands, the shell a crew slot works on, run one tick, and the packet |
| `Act(seat, down, fresh)` | | One tick of one hand. `down`: the button is held. `fresh`: since this tick. SortTable calls it, and its own version sorts shrimp and crab as before |
| `HandAt`, `HandSpeed`, `HandSlide`, `slide`, `Sting` | | In SortTable.cs: where a hand is, how fast it turns, how far it cuts in this tick, those metres for each crew slot, and hurt it. The cut is the way of the last six ticks shared out over six, so a turn that arrives in one long frame counts in full |

The rest:

| Name | Where | Meaning |
| --- | --- | --- |
| `Job.FitDredge` | HeronWatch.cs | Fits the dredge. At the end of the list, because the number goes over the network |
| `layout` = 157 | HeronShip.cs | Version of the deck packet: 150 brought 3 bytes more for the dredge and the shucking table, 153 two more for `Beds`. 151 was for net mending and 152 for the ring net. 154 is all of them together, 155 sends the turn of a fish on deck in one byte, 156 is for the [games at the benches](Bench-Games.md), and 157 sends how many animals are in the net (`Ringed`, 4 bytes, see [Prices.md](Prices.md)) |
| `Worth(s)` | HeronShip.cs | Whether the sounder points to school `s`. A scallop bed needs `Thin` scallops, any other school one fish |
| `Some(t)` | HeronShip.cs | Words for what is in the net |
| `Pile(t)` | HeronShip.cs | The panel's line on what lies loose on deck, each kind by its own name. `t`: the trawl gear, which holds the pile. Null for a clear deck |
| `Catch(p, gained)` | HeronShip.cs | The panel's line on what is in the dredge, from the tow until the last scallop has slid out. `p`: the ship as this screen sees it. `gained`: scallops that came in just now, 0 for none. Null when there is nothing to tell |
| `Population.WithScallops` | Grounds.cs | Stocks the beds, on trips of the Blue Heron only. Scallops stay where they lie and nothing frightens them |
| `ScallopGrams` = 35 | NetHaul.cs | Weight of one meat, which is all that goes in the box |
| 13 cm | FishMark.cs | Usual width of a shell. Each has its own size, see [Fish size](Fish-Size.md) |
| `CatchPlan` row | Contracts.cs | Scallop contracts, for the Blue Heron only. $2,800 a day |
| `neutral`, `stopped`, `idle`, `CountNeutral(ship)` | Deckhand.Big.cs | Ticks in a row that the engine has been in neutral with no boulder holding the dredge, how many tell the deckhand to haul (250, which is 5 seconds), the largest engine setting that counts as neutral, and the count, made in every tick whatever the deckhand is doing. `idle` is 5 percent, forward or back. No key sets the lever to exactly 0. The 10 percent that free a boulder would be too much, because she still tows at about a knot with them |
| `Target`, `Point`, `Open`, `stage` | Deckhand.Big.cs | The contract's catch, look at a place on a table, shuck one shell, and the stage of the one in its hand in the last tick |
| `Protocol` and the practice numbers | SeaTrial.cs, SeaTrial.Ice.cs | Not raised here. Whoever joins the next version raises them. Everybody needs the same build |

Where the beds are, for the crew to see:

| Name | Where | Meaning |
| --- | --- | --- |
| `Flags(t, sea)`, `flags`, `Corners` | ScallopView.cs | Places the four buoys of each bed in `t.Beds`. They float on the drawn sea, `sea`, and are hidden where the boat is over them. They stand there with any gear on the winch |
| `tall`, `sight` | ScallopView.cs | 2.5 times as large as the real `FlagBuoy` model, so about 4 m high, and drawn within 450 m. Trial |
| `trip` | TrawlView.cs | The orange float, .9 m across, on the surface straight above the dredge while it is towed |
| `ScallopPins()`, `near` | SeaTrial.Heron.cs | Labels with the distance over the nearest three beds. Only with the dredge fitted and room for more. The very nearest also points the way when it is out of view |
| `InView(at)` | SeaTrial.Plotter.cs | Whether a world point is on this player's screen. The chart's markers use it too |
| `Plotter.Beds` | Plotter.cs | The same bits for the chart: an amber disk for each bed, and "Scallops" beside the middle one of a row. At the pier it shows every bed, and off the Blue Heron none |

What the screen shows, in [ScallopView.cs](../Assets/Minnow/Runtime/Heron/ScallopView.cs), called from `TrawlView`:

| Name | Value | Meaning |
| --- | --- | --- |
| `plate`, `big` | .95 m, 1.3 | Height of the table's plate, and how much larger than life scallops are drawn, so that they stand out from rock |
| `ajar`, `open`, `hinge` | 14°, 112° | How far the upper shell stands open once cut and once flicked, and the point it turns about |
| `eye`, `parked`, `rest` | .95 m | From the middle of the dredge to its lifting ring, where it hangs behind the transom, and where it lies on deck |
| `add`, `free`, `hurt`, `circle` | | Copies a model into the scene, colours of a hand and a cut hand, and the shape of its ring |
| `dredge`, `load`, `drawn` | | The dredge, the rock between its rings, which sinks as it empties, and whether it was drawn in the last frame |
| `kept`, `full` | 36 | The scallops drawn between its rings: as many as are really in it, up to 36. `full` is how high the catch stands, .35 to 1 |
| `Skin(u, v)` | | The top of the bag, to lay those scallops on. `u`: −1 to 1 across. `v`: 0 at the mouth to 1 at the tail |
| `Shake(t)`, `shook`, `jolt`, `steady` | .4 m, .1 m, 2.5 /s | How far the float on the wire is thrown: when something last went in, how far that throws it for scallops and for rock, and how fast it comes to rest. It hums .06 m wide on a boulder. Trial |
| `telltale`, `knee`, `along` | 3.1 m | In TrawlView.cs: the float, .36 m across, where it is now, and how much wire is between it and the crane's block (`HeronNets.Crane`). The crane holds that out to starboard while it tows, because the frame between the after windows hides the middle of the stern from the wheel |
| `hadKeep`, `hadRock` | | Most scallops and rubble so far on this tow, so that each shakes the wire once. `hadKeep` is −1 before the first tow is seen, so whoever joins during one sees no false catch |
| `Aloft(left, sway)` | 2.4 m, 1 m | Where the dredge hangs on its way aboard: its highest point, and where the winch lets go. `left`: seconds to the end of the haul |
| `lay`, `landed`, `high`, `drop` | | It lay on deck in the last frame, when it was let go, from what height, and the height of the fall that `NetBall.Drop` describes, which is made larger and slower for the dredge |
| `Roll(slot, one, moved)`, `rolled`, `round`, `low` | .07 m, .058 m | Turns a rock as it slides over the deck. `slot`: its place in the pile. `one`: its model. `moved`: its way in this frame. The others: how each has rolled, a rock's radius, and the height of its middle. Each screen rolls its own, because it changes nothing in the game |
| `table`, `shells`, `tops`, `meats`, `lid`, `knives`, `rings` | 4 and 6 | Everything on the table: four shells with their upper halves, meats and how far each is open now, and a knife and a ring for each crew slot |
| `Piece`, `Meat`, `Over` | | One loose piece on deck, one meat on a bench, and the way of a piece that goes over the side |
| `Dredge(w, t)`, `Show(w, me, near)` | | One frame of the dredge, and of the table. `me`: your crew slot. `near`: share of the way to a new place in this frame |
| `kinds` | | In TrawlView.cs: what each model on deck shows now. For rubble its look is added, times 256 |
| `heardFast`, `heardBroke`, `heardOver`, `heardShells`, `heardKeep`, `heardRock`, `heardPile`, `heardDredge` | | In SeaTrial.Heron.cs: the same of the last frame, or for `heardKeep` and `heardRock` the most so far on this tow, so each sound plays once |
| `gained`, `gainEnd` | 3 s | In SeaTrial.Heron.cs: scallops that came in just now, and until when the panel shows them |
| `DredgeWater`, `DredgeDrops`, `breaks`, `force`, `low` | 180 drops, 3.7 s | In SeaTrial.Heron.cs: white water where the dredge comes up and water running out of its rings, most drops at once, when it breaks the surface before the end of the haul, how strong the white water is, 0 to 1, and how high on the bag a drop leaves it, 0 at its lower end to 1. Trial |
| `size`, `stretch` | 1, 2.6 | In SeaTrial.Ski.cs: how large the drops of `Boil` are against its usual ones, .4 for the dredge, and half the length of a `FlyingDrop` in radii. Falling water is drawn as longer streaks |
| `AtTable` | .84 | In SeaTrial.Heron.cs: this player works at the table with shells or shrimp on it. The keys are then shown lower, at this share of the screen's height, and do not cover the nearest shells |
| `Benches` | | In HeronTrawl.cs: the next box at each bench, see [Sort, gut and ice](Bench-Games.md). BenchView.cs draws the finished meat on the second in one row, .18 m apart, clear of the front edge, and on the third in the box of ice |

The models are `ScallopDredge`, `Scallop`, `DeckRock` and `FreeingPort`, made by [Tools/Quay](../Tools/Quay/README.md). Crab, boot, underpants, beer can and knife are models the game had. The picture on the job slip is `MenuFish-Scallop.png`.

## Known limits

- The [practice day](Tutorials.md) has no lesson for scallops, and the scripted test campaign does not play them.
- There is no hole in the hull behind the port. The port is a dark frame on the bulwark, and rock passes through it.
- Pushed scallops never go out of the port.
- A build from before this cannot open a save with a scallop contract or scallops in the hold.

## Checks

```powershell
dotnet run -c Release --project Tools/Checks -- only Scallop
dotnet run -c Release --project Tools/Checks -- only SoloScallop
```

- `ScallopBeds`: depth, open water and distance of every bed, and that the scallops and boulders stay put.
- `ScallopTow`: one slow tow over each bed, one along a row, a bed that loses its flags, too fast, and gear that must not catch them.
- `ScallopBoulder`: slacking off, pulling on until it breaks, and the pull on a boat with real hull forces.
- `ScallopDeck`: the panel's line on the catch, the swing, who it hits, rock out of the port, scallops down the hatch, and a full deck.
- `ScallopLeftRock`: dredges of rock that nobody clears, then a trawl and a shrimp net on top. Never more than 96 pieces, and every packet can be read.
- `ScallopShucking`: a clean shell, a cut glove, torn and lost meat, two people at one table, and damaged packets.
- `ScallopTrip`: a whole trip from the winch to the hold and its value, in both regions.
- `SoloScallop`: the deckhand does all of it for one player.

In Unity, still to look at: the flags, labels and the float above the dredge, 48 scallops on deck at once, the float on the wire from the helm, water running out of the rising dredge, a swing in a swell, the drop on deck, the sounds, and whether a slow slide with a normal mouse feels right.
