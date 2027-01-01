# Bird lookout

One or two of the crew sit on the wheelhouse roof with binoculars and look for diving gulls, because gulls dive where fish feed. A flock they find shows on the captain's chart. Status: the rules are checked without Unity on all three boats. Not yet played in Unity or over a network.

## How to play

1. Go to the ladder on the wheelhouse and press **E  Climb on the roof**. It is on the starboard side of Tin Minnow and at the back of the bigger boats. There are two seats.
2. **Right click** lifts the binoculars. Sweep the horizon with the mouse.
3. Put diving birds in the middle and **left click**. Everybody sees a marker, and the captain's chart shows three small gulls.
4. The message counts your own flocks, so two lookouts can race. The first to click a flock gets it.
5. **E** climbs down.

- Flocks show up to 210 m from the boat, about four times as far as the sonar reaches.
- A marker fades after 90 seconds, because the fish swim on. Click the flock again to bring it up to date.
- A squall that hits the boat washes the lookouts down onto the deck.
- No gulls feed during night squid fishing, so the ladder is out of use then.
- The count earns nothing.

## How it works

The gulls are the ones that the game already drew over feeding schools. The click says which school was in the binoculars. The host checks it: is this player in a seat, and is that school in the direction they face? It then sends all flocks on the chart at each change and once a second. How far up the ladder someone is and which seat they have travel with the crew, and a guest moves without waiting for the host.

A quick count over a grid of open water put gulls in view in 32 to 74 percent of places, depending on the area.

| File | What it does |
| --- | --- |
| [Lookout.cs](../Assets/Minnow/Core/Lookout.cs) | Rules: the climb, the seats, finding a flock and how long it stays |
| [SeaTrial.Lookout.cs](../Assets/Minnow/Runtime/SeaTrial.Lookout.cs) | Keys, binoculars, markers and messages |
| [LookoutView.cs](../Assets/Minnow/Runtime/LookoutView.cs) | Draws the ladder and the binoculars from simple shapes |
| [Plotter.cs](../Assets/Minnow/Core/Plotter.cs) | Draws the gulls on the chart |
| `Deck.cs`, `HeronHull.cs`, `NorthboundHull.cs` | `Fixture.Roof`: where each boat's ladder stands |

### Rules, in `Lookout`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Life` | 4500 | Ticks of 1/50 second that a flock stays on the chart |
| `Climb`, `Ladder` | 1.1 (Northbound 1.6), 0.7 | Seconds to get up, and the share of them spent on the ladder |
| `Rest` | 25 | Ticks after climbing down before someone can climb again, so a second press of E does nothing |
| `Aim`, `Slack` | 1.8, 6 | Degrees from the middle of the view that count as looking at a flock, and what the host allows on top because a click arrives late |
| `Width` | worked out | `Aim`, or more for a flock so close that its gulls circle wider than that |
| `Top` | 2.61, 3.63, 5.93 | Height of the roof of Tin Minnow, the Blue Heron and the Northbound, metres above the deck. |
| `Foot`, `Edge`, `Seat` | per boat | Where the ladder stands, where whoever climbs it steps onto the roof, and the two seats, deck metres. The Northbound's seats are at the sides of her roof, where the mast and its boards cover about a quarter of the view ahead instead of nearly all of it |
| `Upright` | .85 | Share of the Northbound's ladder that goes straight up. Her roof hangs out 0.2 m over her deck, so the ladder stands in front of its edge, and the rest is the step forward onto the roof |
| `bend` | (-0.4, 5.93, -14.75) | The turn on the way to the Northbound's port seat, between her searchlight and her funnel |
| `Prompt` | text | What the ladder offers |

### A lookout's borrowed `Sailor` fields

| Variable | Meaning while `Mode` is `Lookout` |
| --- | --- |
| `Progress` | How far up they are, 0 to 1. Only at 1 can they use the binoculars |
| `Rescue` | Their seat, 0 to port and 1 to starboard |

### `FlockMark`, one flock on the chart

| Variable | Meaning |
| --- | --- |
| `East`, `North` | Where the birds were, whole metres |
| `Tick` | Host tick when it was last seen, 0 for none |
| `Crew` | Crew place of who found it, 1 to 6 |
| `Found` | Flocks that player has found this trip, with this one |

`FlockMarks` holds the last three as `A`, `B` and `C`. In `Watch`, `Birds` is that state, `BirdChange` goes up when it changes, `flocks` keeps the school under each place, `flocksFound` counts for each crew place, and `cameDown` is the tick at which each last climbed down.

`FishView.Shoals` draws the schools and gulls on the two boats without rods, and `stowed` lists what it switched off.

### This screen, in `SeaTrial`

| Variable | Value | Meaning |
| --- | --- | --- |
| `GlassFov`, `GlassRim` | 12, 0.47 | Height of the binoculars' view in degrees, and radius of each circle as a share of the screen's height |
| `GlassSpeed` | worked out | Share of the usual mouse speed while looking through them |
| `Flight` | 2.6 | Metres above the water where the gulls circle |
| `birdsSeen`, `birdsShared`, `birdsEpoch` | | Last state received, last change sent, and the trip it is for |
| `glass`, `glassMask` | | Whether the binoculars are up, and the dark round them |
| `chart.Birds`, `chart.BirdTick` | | The flocks and the time now, for the chart |
| `Protocol` | 618, commercial 619, test company 622, practices 620 to 629 | Everybody needs the same build |

## Later

- The bird system that adds real species for each area will draw flocks farther out and a few rare birds. The lookout can then reach beyond 210 m and find those too.

## Checks

- `dotnet Tools/Checks/bin/Release/net8.0/Checks.dll only Lookout`: `LookoutRoof` climbs up and down on all three boats, `LookoutBirds` finds flocks and refuses wrong clicks.
- `LookoutSmoke` in Play Mode climbs, finds a flock and climbs down in the real scene, and looks for the gulls round the Blue Heron.
