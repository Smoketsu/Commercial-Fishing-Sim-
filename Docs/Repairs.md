# Repair games

Clearing the intake and sealing a leak used to be a held button. Each is now a short game, and both come up less often.

![The hook on the intake](Repairs/Intake.jpg)

*Drawn from the game's own models, arms and dial shapes, but outside Unity.*

## Clear the intake

1. Open the stern hatch with **E** and press **E** again. You take the hook, and the view moves in over the strainer from the side where you stand. Your body stays where it is.
2. Turn the hook with the mouse and hold **left mouse** to pull.
3. Watch the bar above the half circle. Three strands hold the strainer shut, and each gives at its own angle. The further one comes, the closer the hook is.
4. Pull a stuck strand for a second and the hook slips off. Only that strand's pull is lost, and an arrow shows which way to turn.
5. Let go after each strand or slip, then pull again.

B, E, G, Space or a step away puts the hook down. Strands that are out stay out, and anybody else can finish.

## Seal a leak

![Tightening the bolts](Repairs/Bolts.jpg)

1. Take a patch with **E** at the open stern hatch, once the pump runs, or with **T** at any time. **Left click** at the leak hangs the plate and uses the patch.
2. Look at a bolt and hold **left mouse** until it is snug. Do all four, then go round again until they are tight.
3. No bolt can get ahead of the loosest one, and the game picks one that still needs turning if you look near it. Let go after each bolt. The bolt diagonally opposite the last one turns quicker.
4. Every 6 seconds the sea surges. Hold **Q** to lean on the plate, or it loses one step of one bolt.

Two players can share it: one leans while the other turns bolts. The second one needs no patch. A half finished plate stays as you left it. **T** still works in place of left mouse.

![Leaning on the plate](Repairs/Lean.jpg)

## How often

| | Before | Now |
| --- | --- | --- |
| Full throttle from cold until the intake fouls | 70 s | 200 s |
| Heat after clearing it | 45 less | 0 |
| Fouled at full throttle until half speed | About 19 s | 40 s |
| Squall met bow on, or at 5 knots or less | One leak | None |
| Squall met fast and broadside | Two leaks | Two leaks |

Hard groundings open the same leaks as before.

## Try it

- **Tutorial:** Practice → More → Repairs teaches both, one after the other. See [Tutorials](Tutorials.md).
- **Intake:** in practice, press Home to set the heat to 68, then hold full throttle for about 6 seconds.
- **Leaks:** press F5, or pick "Two leaks" in the [test menu](Test-Menu.md).

## The rules in code

The host decides everything in [Core/Repairs.cs](../Assets/Minnow/Core/Repairs.cs), 50 times a second (one tick each time). `Runtime/SeaTrial.Repairs.cs` reads the mouse and draws. `Core/RepairDial.cs` holds the dial shapes. Snapshots are no larger than before.

**`Weed`, the intake**

| Name | Value | Meaning |
| --- | --- | --- |
| `Strands` | 3 | Strands to pull before the water flows |
| `Full` | 80 | Pull that brings one strand out |
| `Steps` | 60 | Steps of 3 degrees in the hook's half circle |
| `Near` | 4 | Steps either side of the right angle that still work. The Clear Intake talent adds 1 a rank |
| `Patience` | 50 | Ticks a stuck strand holds before the hook slips |
| `Rise`, `Sag` | 4, 6 | Pull gained or lost a tick |
| `Hook` | 16 | `Command.Panel` value for the hook at step 0 |

**The view at the intake** (`LeanIn` in `Runtime/SeaTrial.Repairs.cs`, drawing only)

| Name | Value | Meaning |
| --- | --- | --- |
| `leaned` | 0 to 1 | How far the view has moved in over the strainer. It takes .4 seconds |
| `side` | up to .3 m | How far the eyes stay back from the basket, towards the player. On the two bigger boats never aft of it, where the engine is |
| Height | .55 m | How far the eyes are above the basket |
| Field of view | 55 or less | Degrees while the view is in, so the basket fills the half circle |
| `strainerLamp` | 12,800 cd on a clear day | A lamp above the basket while the view is in. It dims as the camera opens for storms and night, so it looks the same |

Only one arm is drawn, in from the side. It is the left one to port of the strainer on the bigger boats, where the right would go into the engine (`intake` in `Core/EngineeringMotion.cs`), so nothing covers the weed.

Everybody else sees that crewmate crouched beside the strainer with a hand on the hook (`ShowHelper`, and `Take` in `Runtime/CrewFigure.cs`). It starts with the first pull, as the lid opens. `Instruments.Engineer` says who it is, so nothing new is sent. They are drawn .45 m from the strainer, also when they stand farther off. The hook's angle isn't sent, so there it points straight ahead.

**`Plate`, the leak**

| Name | Value | Meaning |
| --- | --- | --- |
| `Bolts` | 4 | Top left, top right, bottom left, bottom right |
| `Tight` | 2 | A bolt is loose at 0, snug at 1 and tight at 2 |
| `Sealed` | 81 | The plate's byte with every bolt tight |
| `First` | 3 | `Command.Panel` value for bolt 0 |
| `Turn` | 100 | Turn that finishes one step of a bolt |
| `Rate`, `Across` | 3, 5 | Turn gained a tick, and the same for the opposite bolt |
| `Aim` | | Picks the bolt: one that needs turning within 45 degrees of the middle of the view, else the nearest within 26 |
| `Beat` | 300 | Ticks from one surge to the next |
| `Warn` | 60 | Ticks of warning before a surge |
| `Surge` | 50 | Ticks a surge lasts |
| `Kick` | 20 | Ticks into the surge when it shoves the plate, which leaves room for a slow connection |

**`Instruments`, what guests receive**

| Name | Meaning |
| --- | --- |
| `Blocked` | 0 when the intake is clear, otherwise the number of this clog, from the trip's seed and the clogs before it (`Weed.Number`). It decides the angles, so they need no message |
| `Clear` | Strands out times 80, plus the pull on the current one |
| `PortPlate`, `StarPlate` | 0 without a plate, otherwise 1 plus each bolt's tightness as a base 3 digit |
| `Warming`, `Choking` | 0.35 and 0.75. Heat gained a second above 90% throttle, clear and fouled |

Everyone in a session needs this version. The protocol number changed, so an older one cannot join.
