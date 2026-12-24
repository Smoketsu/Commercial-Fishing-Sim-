# Sea junk

On the way out, old crates, barrels, suitcases and bathtubs float by. The crew hooks them, hauls them in and pries them open. Status: the rules are checked without Unity on all three boats. Not yet played in Unity or over a network.

## How to play

1. Once the boat has sailed for about 30 seconds, something drifts ahead with a big red flag on it. **Look straight at it** and the whole crew gets a marker.
2. The captain swings past, within about 12 m.
3. Look a little above it and press **E** to throw the hook. A miss costs nothing: throw again.
4. At the rail, press **E** to pull. When it dives, only the flag stays above boiling white water and the rope goes tight: **wait**. The third pull during a dive lets it off the hook. More hands pull faster.
5. Above 8 knots the rope runs out, and at 30 m the piece is lost.
6. It lands on open deck, clear of everybody's feet and of the fish crate. Press **E** a few times to pry it open.

Beside a rod, both keys show: **E** for the junk and **R** for the rod.

What may be inside: a giant rubber duck, a garden gnome, a disco ball, a plastic flamingo or a trophy. Those stay on the wheelhouse roof, every day, for this company. The duck can be [ridden behind the boat](Water-Skiing.md#the-rubber-duck). Or a seal, a boxing glove on a spring, or a smaller box.

- Nothing in it is worth money or takes up cargo space.
- No junk comes to a boat that is slow or lying still, or during a tutorial. The next piece comes after about 70 seconds of sailing.
- To see one at once: **Sea junk ahead** in the [test menu](Test-Menu.md).

## How it works

The host decides everything and sends the piece at each change, once a second, and ten times a second while it is on the rope. Guests send only what they want to do. What is inside stays with the host until it is open. The finds of a company are saved on the host's computer, not in the company save, so a new host starts with an empty roof.

| File | What it does |
| --- | --- |
| [SeaJunk.cs](../Assets/Minnow/Core/SeaJunk.cs) | Rules: drifting, spotting, the hook, the rope and the contents |
| [SeaTrial.Junk.cs](../Assets/Minnow/Runtime/SeaTrial.Junk.cs) | Key, messages, words, sounds and the player's own hands |
| [JunkView.cs](../Assets/Minnow/Runtime/JunkView.cs) | Draws the piece, hook, rope, contents and roof. A detailed model takes the place of the simple shapes when `ShipView.GearNames` and the scene have it: `Junk` with the name of the kind or the find, such as `JunkGnome`. The hook is `GrapnelHook` and the seal is `HarbourSeal`. A container has a child `Lid` |

### Rules, in `SeaJunk`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Least` | 2.5 | Boat speed that brings junk, m/s |
| `First`, `Rest` | 1500, 3500 | Ticks of 1/50 second under way before the first piece, and between two |
| `Ahead`, `Aside` | 110, 28 | Metres in front of the boat that it appears, and at most to either side |
| `Sight` | 100 | Metres from which it can be spotted |
| `Throw`, `Catch` | 20, 1.7 | Metres at which the hook is offered, and from the junk that still hook it |
| `Gone` | 60 | Metres behind the boat at which it is left behind |
| `Reach`, `Beside` | 3.2, 1.8 | Metres from the rope at the rail to pull, and from the piece to pry |
| `Room`, `Dip` | 1.1, 1.4 | Metres it keeps from everybody's feet and from the fish crate when it lands (0.4 more on the side where the lid opens), and that a dive takes it under |
| `JunkView.Lids` | 235, 255, 200, 225 | Degrees the lid of the crate, barrel, suitcase and bathtub opens, so that its far end rests on the deck |
| `Pull`, `Slip` | 0.9, 2.2 | Metres won by a pull, and lost by one during a dive |
| `Fast`, `Longest` | 4, 30 | Boat speed above which the rope runs out, m/s, and metres of rope |
| `Breath`, `Grace` | 9, 20 | Ticks between two pulls of one person, and of a dive that still forgive a pull |
| `Lid` | 6 | Blows that open it |
| `Show`, `Dry` | 1500, 6000 | Ticks the contents stay out, and that a shut piece waits on deck |
| `Keepers` | 5 | Prizes that stay on the roof |
| `Watch.Dive` | 50 | Ticks a dive lasts |

### The piece, in `Junk`

| Variable | Meaning |
| --- | --- |
| `Phase`, `Left` | Adrift, Thrown, Hooked, Aboard or Opened, and the ticks left of it. While hooked, of this calm spell or dive |
| `Kind`, `Small` | Crate, barrel, suitcase or bathtub, and 1 when it came out of another one |
| `Prize` | What came out. Default until it is open |
| `Number` | Rises with every piece |
| `User`, `Spotter` | Who threw the hook or opened it, and who saw it first |
| `Point` | World metres while adrift, then deck metres |
| `Hook`, `Speed` | The flying hook, deck metres, and its speed over the ground, m/s |
| `Rail`, `Rope` | Where the rope crosses the rail, deck metres, and metres of rope from there |
| `Diving`, `Slips` | 1 during a dive, and pulls made during one |
| `Hits`, `Pullers` | Blows on the lid, and the crew places that just pulled, one bit each |
| `Kept` | What stands on the roof, one bit for each `JunkPrize` |

### Host only, in `Watch`

| Variable | Meaning |
| --- | --- |
| `JunkChange` | Rises when guests must hear something at once |
| `junkWait`, `junkTick` | Ticks under way until the next piece, and ticks counted |
| `inside` | The contents |
| `lastPull`, `gazed` | Tick of each crew place's last pull, and ticks they have looked at the junk |
| `junkLuck` | Where junk drifts and what is in it |

### On screen, in `SeaTrial.Junk.cs` and `JunkView.cs`

| Variable | Meaning |
| --- | --- |
| `JunkPref` | Start of the setting that keeps a company's roof, followed by its save name |
| `JunkCheer`, `Heave` | Seconds that the words about the contents stay (5), and that one pull takes the arms (0.35) |
| `junkSeen`, `junkSince` | The last state received, and when its phase changed |
| `junkShared`, `junkEpoch`, `junkSaved` | Host: the last change sent, the trip it started for, and the roof as last saved |
| `junkOffer`, `junkAct`, `junkPull` | E belongs to the junk now, what it would do, and when this player last pulled |
| `Pieces`, `Swing`, `Grown` | Straight pieces in the rope (8), seconds from the water to the deck (0.7), and times its size that the flag is drawn from 70 m away (1.6) |
| `near`, `from`, `under` | Where the piece is drawn, where its swing aboard began, and how far it is pulled under |
| `flight`, `speed` | The hook as each screen flies it, and its speed |
| `Protocol` | 346, commercial 347, test company 350, practices 348 to 355. Everybody needs the same build |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Junk` plays one piece on each boat, then 200 pieces to see that every find turns up. `JunkSmoke` hooks and opens one in the real scene in Unity.
