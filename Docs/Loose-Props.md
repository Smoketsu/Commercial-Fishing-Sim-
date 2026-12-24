# Loose props

In a storm the mugs, plates, cutlery, flask, logbook and pencil on the Northbound's bridge and mess table slide about and fall to the floor. So do the coffee mug and the vacuum flask on Tin Minnow's console. In an ordinary sea they stay where they are. Everything is back in its place in port and at the start of a trip. The Blue Heron has no such props.

They are only drawn. They never touch the crew, and nothing about them goes over the network: each player's game works them out from the boat it draws, so two players can see the same mug in different places. A mug loses its coffee when it goes over.

## Where things are

| File | What it does |
| --- | --- |
| `Core/LooseProps.cs` | The movement, the size of every prop, where it stands, and the furniture round it |
| `Runtime/LooseView.cs` | Their objects, drawn only from close by |
| `Runtime/SeaTrial.Loose.cs` | When they are tidied, and the sound of a fall |
| `Tools/Quay/models.py`, `LooseGear` | The Northbound's models |
| `Editor/Loft.Personal.cs` | Tin Minnow's mug and flask |
| `Tests/LoosePropsScenarios.cs` | `LooseThings`: still in port and in the middle sea, falling in a storm, never outside their room |

## Numbers to change

All of these are trial values, to be judged in the game.

| Variable | Now | Meaning |
| --- | --- | --- |
| `Kind.Grip` | .15 to .24 | Slope a prop holds on to, as sideways pull over weight. Lower it to make things slide sooner. The middle sea reaches .09 on the Northbound and .15 on Tin Minnow, and a storm from the side .38 and more |
| `Kind.Radius`, `Height` | the models | Size in metres |
| `Kind.Nest` | .011 plate, .013 logbook | How high the next thing stands on it, metres. 0: nothing can |
| `Kind.Flat` | plates, cutlery, book, pencil | It never ends up on its side |
| `Slab.Lip` | .01 to .023 | Height of a raised edge, metres. A prop hops over at the square root of 9.81 × `Lip`, in m/s |
| `Moving` | .75 | Friction while sliding, as a share of `Grip` |
| `Tip` | .36 | Pull over weight that throws a prop over any raised edge |
| `Drop` | .1 | A longer fall than this turns a mug over, metres |
| `Clear` | 1.5 | How fast a prop is pushed out of furniture, m/s |
| `Longest` | .02 | Longest step of the movement, seconds |
| `LooseView.Smallest` | .012 | Share of the screen's height below which a prop is not drawn |

A new prop needs a line in `Northbound` or `Minnow` in `LooseProps.cs`, and its furniture there as a slab: left, right, aft, forward, underside, top and raised edge.
