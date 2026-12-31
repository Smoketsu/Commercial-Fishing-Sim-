# Rock paper scissors

Two crewmates play a round, and the winner slaps the loser off their feet. Status: the rules are checked without Unity. Not yet played in Unity or over a network.

## How to play

1. Stand within 2 m of a crewmate and look at them. **L  Rock paper scissors** appears on their name. Press **L**.
2. They press **L** to accept. If they ignore it for 8 seconds, nothing happens.
3. Both press **1** Rock, **2** Paper or **3** Scissors within 8 seconds. The first press counts, and nobody else can see it.
4. "Rock… Paper… Scissors…", and both hands come out. The two players cannot walk from here until the slap.
5. The winner slaps the loser, who flies about 8 m if nothing is in the way. That is often overboard.

- **A draw goes again** at once, until somebody wins.
- **Nobody is slapped** if one of them does not pick in time, walks more than 3 m away before the count, or is grabbed or knocked down.
- Nobody can be asked at the wheel, with a rod, tote, ring or crate, or while down. It works at sea and on the quay.
- A [pelican](Pelicans.md) in reach gets the slap instead. That needs no pranks switch.
- The host's **Allow crew pranks** switch turns it off too.
- The [break menu](Breaks.md) closes when a round starts, because both use the number keys. A repair is put down when the count starts.
- The whole crew plays one round at a time.
- To try it alone, host a practice trip and press **F10** for a partner, who always accepts and picks at random.

A loser in the water gets back like anyone else who falls in.

## How it works

The host decides everything. Guests send only "ask" or their pick. The host sends each change of the round to everybody, and leaves the picks out until both hands are out, so a guest's computer never holds the other pick early.

| File | What it does |
| --- | --- |
| [SlapGame.cs](../Assets/Minnow/Core/SlapGame.cs) | Rules, timing, the launch, and where the arm goes |
| [SeaTrial.Slaps.cs](../Assets/Minnow/Runtime/SeaTrial.Slaps.cs) | Keys, messages, sound, words and the player's own sleeves |
| [CrewFigure.cs](../Assets/Minnow/Runtime/CrewFigure.cs) | `Play` moves the modelled crew's arm and fingers |
| [Quayside.cs](../Assets/Minnow/Core/Quayside.cs) | `Step` lets a slapped person fly in port |

| Variable | Value | Meaning |
| --- | --- | --- |
| `SlapRound.Ask`, `Choose` | 400, 400 | Time to answer and to pick, in ticks of 1/50 second |
| `Count`, `Show`, `Slap` | 75, 90, 50 | Length of the count, of the shown hands, and of the slap, ticks |
| `After` | 38 | Ticks of the slap still left when the hand lands |
| `Reach`, `Apart` | 2, 3 | Metres between the players to start, and to stay in the round |
| `Away`, `Up` | 7, 5.5 | Speed the loser leaves with, sideways and up, metres a second |
| `A`, `B`, `Winner` | network keys | Who asked, who was asked, and who won. `Winner` is 0 on a draw |
| `Phase`, `Left` | phase, ticks | Where the round is, and how long that phase still lasts |
| `SignA`, `SignB` | Rock, Paper, Scissors | The picks. Only the host has them before `Shown` |
| `Ready` | 0 to 3 | Who has picked: 1 for A, 2 for B |
| `Watch.Slap` | round | The host's round |
| `SlapMotion.Beat` | 0.5 | Seconds for one pump of the fist |
| `reach`, `way`, `palm` | vectors | Hand from the shoulder in arm lengths, along the fingers, and out of the palm |
| `slapSeen`, `slapAt` | round, seconds | The round as this screen last heard it, and when |
| `slapMine` | sign | This player's own pick, for their screen only |
| `slapHeard` | yes or no | The slap of this round has sounded |
| `playSign`, `playReach`, `playWay`, `playPalm` | one frame | What `CrewFigure.Play` was given |
| `Sailor.Thrown` | 1 | In port: flying from a slap, so the player cannot steer until they land |
| `Protocol` | 594, commercial 595, test company 598 | Network versions. Everybody needs the same build |

## Tests

`dotnet run -c Release --project Tools/Checks -- only Slap` checks both saying yes, hidden picks, all nine results, draws, calling off, and the flight at sea and in port.
