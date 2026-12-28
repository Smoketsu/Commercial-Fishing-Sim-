# Water skiing

Anyone who is not steering can ride a hatch cover on a rope behind the boat. Status: the rules, and a guest riding over a slow network, are checked without Unity. Not yet played in Unity or over a real network.

## How to play

1. Get the boat above 6 knots and walk to the stern. **E  Water ski** appears near the ladder.
2. **A** and **D** carve. The rope swings you out past the wake, and back again when you let go.
3. **Space** jumps. Jump just as you cross the wave of the wake and you go far higher.
4. Straighten up before you land. Land hard while still carving and you fall.
5. Boiling white water shows where the next fish will leap. Carve there and **left click** to grab it out of the air.
6. After a fall, **Space** stands you up again once a second has passed. **E** reels you in, and **C** shows you from outside.

### The rubber duck

Once the crew has fished the giant rubber duck out of the [sea junk](Sea-Junk.md), a rider can swap the board for it at any moment: **Ctrl** gets on, and off again. It leaves the wheelhouse roof while somebody rides it, and there is only one.

- It bounces off the water and slides about. **Space  Bounce** shows while you fall: press it just before you touch the water and every bounce is higher, up to 4 m. Hammering the key works far worse.
- It forgives a crooked landing, but not one from the very top.

### Good to know

- The captain decides how rough it is: speed, turns and waves all come through the rope.
- If the boat stops, you sink, and the rope brings you home by itself.
- Hitting land, a quay or the boat knocks you over. It cannot kill you, and there are no sharks for skiers.
- The whole crew except the pilot can ride at once. Ropes have six lengths.
- The number at the top counts the fish of this ride. They earn nothing and are not cargo.

## How it works

`Ski.Step` moves a rider from their input and the hull alone. The host runs it for everybody, and a guest runs the same code for themselves without waiting. A rider's place is kept relative to the boat, so a slow connection cannot pull the rope and the rider apart. A ride adds nothing to the network messages: it borrows fields of `Sailor` that are unused while skiing.

| File | What it does |
| --- | --- |
| [Ski.cs](../Assets/Minnow/Core/Ski.cs) | Rules: rope, carving, wake, jumps, falls, fish |
| [SeaTrial.Ski.cs](../Assets/Minnow/Runtime/SeaTrial.Ski.cs) | Keys, words, sounds, camera and the player's own hands |
| [SkiView.cs](../Assets/Minnow/Runtime/SkiView.cs) | Draws the cover, rope, handle, fish, and poses the rider |
| [Watch.cs](../Assets/Minnow/Core/Watch.cs) | Starts and ends a ride |
| `Deck.cs`, `HeronHull.cs`, `NorthboundHull.cs` | `Fixture.Board`: where each boat's ride starts |

### Rules, in `Ski`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Rope`, `Longer` | 17, 2.5 | Metres of the shortest rope, and how much two steps of the six lengths add |
| `Out`, `In` | 0.5, 4 | Rope paid out as a share of the boat's speed, and reeled in, m/s |
| `Aboard` | 1.6 | Metres of rope left when the rider climbs the ladder |
| `Least`, `Sink` | 3, 2.2 | Boat speed needed to start or stand up, and rider speed below which they sink, m/s |
| `Carve`, `Edge` | 1.25, 0.82 | Sideways speed as a share of the boat's, and widest swing as a share of the rope |
| `Grip`, `Slide` | 2.8, 1 | How fast the board, and a body in the water, take up a new sideways speed, 1/s |
| `Drag`, `Body` | 0.9, 4 | Slowing by the water, standing and fallen, m/s² |
| `Gravity` | 9.81 | m/s² |
| `Hop` | 2.4 | Upward speed of a jump on flat water, m/s |
| `Bump`, `Pop` | 0.3, 0.55 | Upward speed from crossing the wake, and added to a jump on it, as a share of the sideways speed |
| `Lip` | 1.1 | Metres either side of the wave where a jump counts as on it |
| `Most` | 7 | Highest upward speed, m/s |
| `Hard` | 3.2 | Falling faster than this, m/s, the rider must land straight |
| `Paddle`, `Tossed` | 1.5, 0.5 | On the duck instead of `Grip` and `Bump` |
| `Bounce`, `Flat` | 0.62, 1.2 | Share of the fall that throws the duck up again, and the slowest fall that still does, m/s |
| `Kick`, `High` | 2.2, 9 | Upward speed that a well timed bounce adds to the whole fall, and the highest, m/s |
| `Buck` | 7.5 | The duck's `Hard`, m/s |
| `Wait`, `Late` | 40, 28 | Space counts for a landing within 12 ticks (`Wait` less `Late`), and can be pressed again after 40 |
| `Dunk`, `Give` | 50, 150 | Ticks of 1/50 second in the water before standing up, and before a slow boat reels them in |
| `Gap`, `Leap`, `Half` | 200, 2.7, 0.7 | Ticks between fish, second at which one is highest, and half its time in the air, seconds |
| `Lane`, `Reach` | 6, 2.4 | How far to either side fish leap, and how near you must be to grab one, metres |

### A rider's borrowed `Sailor` fields

| Variable | Meaning while `Mode` is `Ski` |
| --- | --- |
| `Pos` | X metres to starboard and Z metres ahead of the boat, level. Y is the height above the water |
| `Velocity` | Over the ground, m/s |
| `Progress` | Metres of rope out |
| `Recovery` | Ticks since the fall, 0 while standing |
| `Rescue` | 1 while being reeled in |
| `SignalTicks` | Ticks since the ride began. Times the fish |
| `Lift`, `MissingGrip` | Fish grabbed, and the number of the last one plus 1 |
| `Duck` | 1 on the rubber duck. `ActionKey.Duck` asks the host to swap, and `Watch.DuckFree` is true while the duck stands on the roof |
| `ShoveCooldown` | On the duck: counts down from `Wait` after Space was pressed in the air |

### On screen, in `SeaTrial.Ski.cs` and `SkiView.cs`

| Variable | Meaning |
| --- | --- |
| `splash` | The burst of a fall. It moves with the fallen rider, because the rope drags them on at several m/s |
| `Dunked`, `Deck0` | Metres a fallen rider lies lower (0.98), and the top of the board above the water (0.03). The board also tilts with the wave under it, see `Slope` |
| `SkiDrops`, `BoilDrops`, `Trophy` | Drops in the air behind one board (44) and where water boils up over a fish (40), and seconds that a fish is held up (1.5) |
| `grab` | The player clicked. Goes out with the next command |
| `skiFrom` | Guest only: where the own rider was one tick ago, to draw between ticks |
| `sunk` | How far each crew place has sunk, metres. The seventh is this player's own eyes |
| `skiing`, `skiDown`, `skiAir`, `skiCaught` | What each place was doing in the last frame, to hear and see changes |
| `skiRise`, `skiDuck` | Upward speed of each place in the last frame, and whether it was on the duck, to hear it squeak. The sound is `Squeak`, a recorded rubber duck, see [the credits](Recorded-Sound-Credits.md) |
| `DuckEye`, `DuckHome` | Eyes of a rider on the duck above their feet (1.25 m), and whether it is on the roof as this screen knows it |
| `Giant`, `Draft`, `Ahead`, `Seat` | Times its size on the roof that the duck is ridden at (1.5), metres it sits in the water (0.3) and is in front of its rider (0.28), and that a crouching body is raised to sit on it (0.13) |
| `Rock` | How far the duck and its rider tip, degrees. Both are turned by the same numbers, so the rider stays on it |
| `skiTrophy`, `skiSelf` | Until when each place holds a fish up, and this player as drawn |
| `skiSwing` | Which way the own rope pulled in the last frame, degrees from the bow. The view turns as much as it does, so the rope and hands stay in view, but not while they are reeled in |
| `skiTilt` | Lean of the own view, degrees. The movement slider in the F1 menu turns it down |
| `skiers`, `skiWash` | The drawn boards and ropes, and the rush of water |
| `Pieces`, `Low`, `Eye` | Straight pieces in a rope (8), and where the handle is from the eyes of a rider in the water, metres, and from the bar of the detailed handle to its eye (0.28) |
| `Protocol` | 530, commercial 531, test company 532, practices 521 to 529 and 533. Everybody needs the same build |

`HatchCover`, `TowHandle`, `LiveMackerel` and `JunkDuck` are drawn when they are in `ShipView.GearNames` and the scene was generated with them. Without them `SkiView` draws simple shapes.

## Tests

`dotnet run -c Release --project Tools/Checks -- only Ski` checks a ride on all three boats, fish, land, the duck, and a guest with 120 ms each way and 3% of messages lost. `SkiSmoke` rides once in the real scene in Unity.
