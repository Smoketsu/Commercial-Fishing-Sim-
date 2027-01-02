# Harbor on foot · 1.7

Between trips the crew can close the desk and walk around Gull Inlet. They can step off the boat, look over the gear and the boats on offer, and buy at the spot. Nothing about money, prices or saves changed. The network version did, because older builds don't know the walking mode, so everyone needs the same new build.

## Use it

1. The desk still opens by itself after every trip. A crew in a hurry can sign, buy and depart from it without walking.
2. Press **Esc**, or **Walk the quay** at the top of the desk. **Esc** again brings the whole desk back.
3. Walk as at sea: **WASD**, **Shift** to run, **Ctrl** to crouch, **Space** to jump. The gangway is at the boat's stern.
4. Walk up to a stop and press **E**.

| Stop | What opens |
| --- | --- |
| Buyer and crew desk | The whole desk: receipts, payroll, officers, chart and departure. |
| Outfitter | Training, boots, coat and reel, and later the [better ones](Upgrades.md), paid from your own wallet. |
| Boat gear | The net, the line kit and [better parts for every boat](Upgrades.md), paid by the company. **Look at the net** or **line kit** draws it on Tin Minnow's rail first. |
| Boats for sale | The Blue Heron and the Northbound, paid by the company. A captain who owns both picks the next one here. The Northbound is on offer only in a game built with her model. |

South of the boats board a pier leads to [Lantern Row](Lantern-Row.md), with a bar, a casino and Madam Pearl's. **E** at a counter there opens that counter's own menu.

- Until the crew owns a Blue Heron, one lies at the south end of the quay in commercial and test companies. Walk past the boats board, up the platform and over her stern. **E** at a ladder goes down to the hold and back up.
- Looking at a kit is only on your own screen. It costs nothing, and the others don't see it.
- Anyone may look. Only the captain can spend company money, with the same review and confirm steps as before. The host still decides every purchase.
- The catch is still sold from the boat: **M** ties up, holding **H** sells.
- There is no clock in port. Walking earns and costs nothing.
- Anyone who falls between the quay and the boat stays in that gap, squeezed between the two, and can swim or be hauled along it to a ladder.
- Anyone who falls in can swim to the yellow ladder, or press **E** to be put back on the quay.
- When the captain departs, everyone still on the quay is brought aboard. The depart button says how many that is.
- If a save fails, the desk comes back for everyone until the host retries.
- A bought or chosen boat is at the quay at once. Anyone who stood on the old one is moved to the quay.
- The Blue Heron has steps over her stern. The Northbound is boarded through the gap in her stern rail.
- Boats and boat gear are sold once the company has cleared its first contract. Commercial and test companies sell them after their first paid trip, as before.

## How it works

`Core/Quayside.cs` holds all the rules and no Unity code. The host runs it for everyone, and a guest runs the same code ahead of the host for their own feet. In port the boat lies level and still, so positions are plain world metres. She lies alongside the quay in port and leaves from the middle of the berth, as before.

The Blue Heron on display uses the same model and the same floor, wall and hold rules as a bought one. She is not the crew's boat: `Deck.Big` stays false, her deck is empty, and she is hidden whenever a trip is running. Buying her moves that same model to the crew's berth.

A kit in port is drawn but not solid, because two players can look at different kits.

The solid sizes in `Quayside.Props` must match what `InletArt` draws. The stack of empty totes moved 0.55 m toward the wall so two people can pass it. Changing the art needs **Minnow → 1 Generate and open Sea Trial**.

## Names in the code

| Name | Where | Meaning |
| --- | --- | --- |
| `Mode.Ashore` | `Motor.cs` | On foot in port, on the quay or on the moored boat. Added last, so older numbers keep their meaning. |
| `Protocol`, `TestProtocol` | `SeaTrial.cs` | Network versions: 666 for ordinary builds, 667 for commercial builds, 670 for test companies. Practice modes have no port and their own numbers. |
| `Sailor.Afoot` | `Motor.cs` | Walking, at sea or in port. Used for steps, arms and eye height. |
| `Stop` | `Quayside.cs` | The places that open part of the desk, and from `Bar` on the counters of [Lantern Row](Lantern-Row.md). |
| `Top`, `Landing` | `Quayside.cs` | Height of the quay and gangway planks above flat water, 0.702 and 0.75 m. |
| `step` | `Quayside.cs` | Highest step a person walks up, 0.45 m. |
| `slope` | `Quayside.cs` | How far under a floor falling feet can be and still land on it, 0.1 m. The Blue Heron's steps rise 0.07 m under a sprint in one tick. The Northbound's stairs are steeper, up to 0.14 m, and there `step` lifts the feet. Without it a jump through the Blue Heron's wheelhouse door went through the sloping floor, and the player stayed stuck under it. |
| `hips` | `Quayside.cs` | Depth of the feet under water at which a person swims, 0.32 m. |
| `GangwayAft`, `GangwayFore` | `Quayside.cs` | Edges of the gangway along the quay, metres from the berth middle. |
| `QuayEdge`, `GangwayEnd` | `Quayside.cs` | Edge of the quay and seaward end of the gangway for each boat. |
| `Moored` | `Quayside.cs` | Where each boat's deck origin lies in port. |
| `Stile`, `StileX`, `StileHalf` | `Quayside.cs` | Steps over the Blue Heron's stern: each tread's edges and height, their middle and half width, in deck metres. The way through (`Doorway`) is as wide as they are, or somebody who comes down on their edge can't move. |
| `Foot`, `Head` | `Quayside.cs` | Water and quay ends of the rescue ladder. |
| `wet`, `clear` | `InletShore.cs` | In `Swimmer`: the swimmer's place moved clear of the land, then clear of the boat as well. When both do not fit, the swimmer goes halfway between them. |
| `side`, `Beside` | `Watch.cs` | In `StepRing`: how far from the middle of the boat the ring clears her side (2.74, 3.81 or 5.05 m), and whether a hauled ring is that close beside her. There, up to half a metre ahead of her bow (7.65, 10.1 or 17.9 m from her middle), it passes between her and the quay. Within 1 m of the stern ladder and 12 cm inside `side` it is crossing behind her, and stays astern even when she backs. |
| `Stops`, `Reach` | `Quayside.cs` | Name and standing place of each stop, and how near is near enough, 1.3 m. |
| `Props` | `Quayside.cs` | Solid things on the quay, measured from the berth. |
| `Spot` | `Quayside.cs` | A clear place on the quay for each crew slot. |
| `port` in `ShipView.Mooring` | `ShipView.cs` | She lies at the quay between trips, so her stern line goes to a nearer post, clear of the gangway. |
| `ashore` | `SeaTrial.Harbor.cs` | This player closed the desk and is walking. |
| `section` | `SeaTrial.Harbor.cs` | Part of the desk on screen. |
| `Walking` | `SeaTrial.Harbor.cs` | This screen shows the harbor instead of the desk. |
| `AtQuay` | `SeaTrial.Harbor.cs` | Host only. The crew is in port and free to walk. |
| `OnShow` | `Quayside.cs`, `InletFrame` | The crew could still buy a Blue Heron, so one is on display. |
| `show` | `Quayside.cs`, `SeaTrial.Harbor.cs` | The value of `OnShow` handed to the walking rules. |
| `Display` | `Quayside.cs` | Where her deck origin lies and which way she points. |
| `ShowLeft`, `ShowRight`, `ShowAft`, `ShowFore` | `Quayside.cs` | Edges of the platform to her stern, metres from the berth. |
| `ladders` | `Quayside.cs` | Deck and hold ends of her two inside ladders, in her deck metres. |
| `Below`, `Ladder` | `Quayside.cs` | Whether a person is in a hold, and the far end of a ladder within reach (1.1 m on the Blue Heron). |
| `reach` | `Quayside.cs` | How close to an end of a Northbound ladder the feet must be, .8 m as at sea. Her ladder ends are `NorthboundHull.Ladders`. |
| `Around` | `Quayside.cs` | Keeps swimmers out of her hull. |
| `ShipView.Display` | `ShipView.cs` | Lays her model at the quay, or gives it back to the crew's boat. |
| `tryKit` | `SeaTrial.Harbor.cs` | Kit this player asked to see. Cleared when the crew returns to port. |
| `PortKit` | `SeaTrial.Harbor.cs` | Kit drawn on Tin Minnow in port: `tryKit`, or else the one chosen for the next trip. |
| `idleLine` | `SeaTrial.Harbor.cs` | Stowed line kit used only for drawing. |
| `idlePlant` | `SeaTrial.Heron.cs` | An empty working deck, drawn aboard the Blue Heron until a trip starts. |
| `InletMotion.Gangway` | `InletMotion.cs` | Shows the gangway of the boat in port, and of the one on display. Hides them all at sea. |

## Checks

- `QuayWalk` walks all six crew places from each boat to every stop and back aboard, and the Northbound's bridge stair in port.
- `QuayEdge` falls in, climbs the ladder, then steps 60,000 random ticks for each boat without entering a solid.
- `DisplayWalk` walks all six crew places aboard the Blue Heron on display, down to her hold, back up and off again.
- `python Tools/CrewTrial/pair.py harbor` walks a scripted host and guest in two windows of a development build. [Crew tests](CrewTests.md) explains it.
- `HarborSmoke` in Play Mode visits every stop, looks at both kits, goes aboard the display boat, swims, changes boats and departs. With a screen it saves pictures to `Harbor` in the game's temporary folder.
