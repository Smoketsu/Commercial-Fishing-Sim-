# Trail a lure

One or two of the crew trail a lure behind the boat on the way out. It could be supper, it could be a boot. Status: the rules are checked without Unity on all three boats. Not yet played in Unity or over a network.

## How to play

1. Get the boat above about 6 knots. Go to the place where water skiing starts and press **B  Trail a lure**. There are two lanes.
2. **Flick the mouse up** to cast.
3. The lure swims where you look. A fish weaves about behind it. Keep the lure in front of its nose and it comes closer. Leave it and it drops back, and then another one turns up.
4. When the fish takes the lure the line dips. **Flick the mouse up** within 0.7 seconds to yank it aboard.
5. **E** leaves.

- What comes in: a fish for supper, a small one that is only bait, a boot or somebody's underpants. After one boot, the next one is the other boot.
- Tails in the bucket show the fish so far, and so does the number at the top.
- A yank while the fish is close but has not bitten frightens it.
- Below about 4 knots nothing follows.
- With the plastic flamingo from the [sea junk](Sea-Junk.md) on the roof, **Ctrl** ties it to the line in place of the lure. It skips over the waves, and what follows it is a **shark**. Yank in time and the shark comes aboard with the flamingo in its mouth. Too late, and it pulls you in. There is one flamingo for both lanes, and it stays on the roof while the host has turned pranks off.
- A squall that hits the boat knocks the line out of your hands.
- The catch earns nothing. The bait is only a joke, because the rods never run out of bait.

## How it works

[Trail.cs](../Assets/Minnow/Core/Trail.cs) works out each tick from the player, their view and the boat alone. A guest's own computer runs it at once and the host runs the same, so the yank does not wait for the network. It needs no messages of its own.

| File | What it does |
| --- | --- |
| [Trail.cs](../Assets/Minnow/Core/Trail.cs) | Rules: lanes, fish, bites, yanks and prizes |
| [SeaTrial.Trail.cs](../Assets/Minnow/Runtime/SeaTrial.Trail.cs) | Keys, prompts, sounds, words and the player's own hands |
| [TrailView.cs](../Assets/Minnow/Runtime/TrailView.cs) | Draws rod, line, lure, fish, catch and bucket. A detailed model takes the place of the simple shapes when `ShipView.GearNames` and the scene have it: `TrollingRod` with its children `Joint1` to `Joint4`, `TrollingLure`, `SeaBoot`, `Underpants`, `JunkFlamingo`, `Porbeagle`, and `CatchBucket` with its child `Handle` |
| [Watch.cs](../Assets/Minnow/Core/Watch.cs) | `ActionKey.Trail` starts, `ActionKey.Flamingo` swaps the lure for the flamingo or back, and `ActionKey.Use` leaves. `FlamingoFree`: it stands on the roof, and pranks are on |

### Rules, in `Trail`

| Variable | Value | Meaning |
| --- | --- | --- |
| `Ready`, `Out`, `Dip`, `Home` | 0 to 3 | Stages: lure in hand, behind the boat, taken by a fish, and on its way in |
| `Far`, `Pay` | 15, 14 | Metres of line, and how many run out in a second |
| `Lane`, `Wide` | 2.6, 3 | Metres from the middle of the boat to a lane, and the lure's reach to either side of the lane's middle |
| `Follow` | 4 | How fast the lure swims to where the player looks, per second |
| `Near` | 0.95 | The fish follows a lure within this many metres to either side of it |
| `Start`, `Lost` | 9, 11 | Metres behind the lure where a fish turns up, and where it gives up |
| `Close`, `Fall` | 1.8, 1 | How fast it comes nearer and drops back, m/s |
| `Shy` | 4 | A yank frightens a fish nearer than this, and it drops back as far, metres |
| `Window` | 35 | Ticks of 1/50 second to yank once the line dips |
| `Flick` | 6 | Degrees up, nearly at once, that count as a yank |
| `Settle` | 15 | Ticks before the next flick counts, so a long one is not two. A dip takes a yank at once |
| `Turn` | 30 | Ticks with the lure in hand before a cast counts, because the view first swings to the stern |
| `Fly`, `Show` | 45, 75 | Ticks that a catch flies, and that they hold it up |
| `Least` | 2 | Boat speed below which nothing follows, m/s |

`Haul` lists the catches. Out of 100: 45 fish, 17 bait, 26 boots and 12 underpants. With the flamingo: 75 sharks, 13 boots and 12 underpants.

`Pink` and `LaneOf` read the flamingo and the lane from `Rescue`. `PullIn` throws whoever loses to a shark over the stern.

### Borrowed `Sailor` fields

| Variable | Meaning while `Mode` is `Trail` |
| --- | --- |
| `Rescue` | Bit 0: their lane, 0 to port and 1 to starboard. Bit 1: the flamingo is on the line |
| `MissingGrip`, `SignalTicks` | The stage, and ticks in it, or since another fish took over |
| `Recovery` | Number of the fish that follows now. It decides how that one weaves and what the hook holds |
| `Progress` | Metres of line out |
| `Lift` | Fish caught since they began |
| `Velocity` | X: lure to starboard of the lane's middle, metres. Y: degrees the view has just gone up. Z: metres from the lure back to the fish |

### This screen, in `SeaTrial`

| Variable | Value | Meaning |
| --- | --- | --- |
| `TrailPitch` | 9 | Degrees below level where the view rests |
| `TrailOffer` | text | End of the prompt at the water ski. Left out while both lanes are taken |
| `trailing` | | This player trailed a lure in the last frame |
| `trails` | | The view, built when first needed |
| `trailStage`, `trailHeld` | | What each crew place did in the last frame, so a sound plays once |
| `odd` | | The last boot of each crew place still waits for the other one |
| `LanesTaken` | | Players who trail a lure now |
| `FlamingoHome` | | The crew has the flamingo, pranks are on, and nobody trails it |
| `Protocol` | 530, commercial 531, test company 532, practices 521 to 529 and 533 | Everybody needs the same build |

In `TrailView`, `Joints`, `Pieces` and `Tails` count the straight parts of a rod, those of a line, and the most tails in a bucket. `Length` is the rod's, in metres, and `Heel` how much of it is behind the lower hand. `Set.Whole` is true when the rod is the detailed model. `Large` (2) and `Fin` (3.8) are how many times its size the flamingo is drawn 15 m away, and the follower when it is a shark. `grown` is the flamingo's size now, 1 in the hand. `Aside` (6) is how many degrees the player's own rod points to the right, so its tip is clear of what it trails.

## Checks

- `dotnet Tools/Checks/bin/Release/net8.0/Checks.dll only Trail`: `TrailLure` fishes for ten minutes on each boat with a good hand, a slow one and one that ignores the fish. `TrailFlamingo` lands sharks, and then lets one win. `TrailSlow` checks slow boats, the flick and a frightened fish.
- `TrailSmoke` in Play Mode casts, waits for a bite and yanks, once for everything that can come in, and leaves.
- `Checks.dll sounds` checks that every sound the game's code names has a file. The full run does so too.
