# Loose props

In a storm the mugs, plates, cutlery, flask, logbook and pencil on the Northbound's bridge and mess table slide about and fall to the floor. So do the coffee mug and the vacuum flask on Tin Minnow's console. In an ordinary sea they stay where they are. Everything is back in its place in port and at the start of a trip. The Blue Heron has no such props.

A mug or plate that reaches the floor breaks: six shards fly off, shrink and are gone after 1.3 seconds. Cutlery, the flask, the logbook and the pencil lie on the floor for four seconds and are gone too.

**Everybody sees the same.** Only the host works out where things go. It sends the guests every thing that is out of its place, ten times a second while something moves, and once a second otherwise, for players who join later. A guest's game moves its props there within .12 seconds and decides nothing itself, so a mug can't be broken for one player and whole for another for longer than the message takes. Only the shards are made on each screen. Whoever joins later finds the props gone, without shards or sound.

A message is 13 bytes and 10 for each thing out of its place, so at most 343, and it gets shorter as things break. The props never touch the crew. A mug loses its coffee when it goes over.

## Where things are

| File | What it does |
| --- | --- |
| `Core/LooseProps.cs` | The movement, the size of every prop, where it stands, and the furniture round it |
| `Core/LooseProps.Share.cs` | What the host sends, and how a guest follows it |
| `Runtime/LooseView.cs` | Their objects, drawn only from close by, and the shards. It cuts them from the model itself, so `LooseGear.fbx` must stay readable (Read/Write in the import settings) |
| `Runtime/SeaTrial.Loose.cs` | When they are tidied and sent, and the sounds: `Smash`, or `Latch` for what does not break |
| `Tools/Quay/models.py`, `LooseGear` | The Northbound's models |
| `Editor/Loft.Personal.cs` | Tin Minnow's mug and flask |
| `Tests/LoosePropsScenarios.cs` | `LooseThings`: still in port and in the middle sea, falling and breaking in a storm, never outside their room, and the same for a late guest and for one who loses four messages in five |

## Numbers to change

All of these are trial values, to be judged in the game.

| Variable | Now | Meaning |
| --- | --- | --- |
| `Kind.Grip` | .15 to .24 | Slope a prop holds on to, as sideways pull over weight. Lower it to make things slide sooner. The middle sea reaches .09 on the Northbound and .15 on Tin Minnow, and a storm from the side .38 and more |
| `Kind.Radius`, `Height` | the models | Size in metres |
| `Kind.Nest` | .011 plate, .013 logbook | How high the next thing stands on it, metres. 0: nothing can |
| `Kind.Breaks` | mugs, plates | It breaks on the floor |
| `Lies` | 4 | How long anything else lies on the floor, seconds |
| `Kind.Flat` | plates, cutlery, book, pencil | It never ends up on its side |
| `Slab.Lip` | .01 to .023 | Height of a raised edge, metres. A prop hops over at the square root of 9.81 × `Lip`, in m/s |
| `Moving` | .75 | Friction while sliding, as a share of `Grip` |
| `Tip` | .36 | Pull over weight that throws a prop over any raised edge |
| `Drop` | .1 | A longer fall than this turns a mug over, metres |
| `Clear` | 1.5 | How fast a prop is pushed out of furniture, m/s |
| `Longest` | .02 | Longest step of the movement, seconds |
| `Beat` | .12 | Time a guest takes to reach the place in the newest message, seconds. Keep it a little above the .1 between two messages |
| `LooseView.Pieces`, `Life` | 6, 1.3 | Shards of one mug or plate, and how long they are seen, seconds |
| `LooseView.Smallest` | .012 | Share of the screen's height below which a prop is not drawn |

A new prop needs a line in `Northbound` or `Minnow` in `LooseProps.cs`, and its furniture there as a slab: left, right, aft, forward, underside, top and raised edge. The host counts all props of a boat in one 64-bit number, so a boat can have at most 64.
