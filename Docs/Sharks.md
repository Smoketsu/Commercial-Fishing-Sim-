# Sharks at the net

Sharks also come on some [squid](Squid.md) nights. There they foul lines instead of taking fish, and leave when the lamps go out. The rest of this page is about the net.

Sharks are the game's first threat. They follow a net that stays in the water and take fish out of it, one at a time. They never touch the boat, the crew or fish already aboard, and nobody is paid for dealing with them.

**Where they appear:** on every day of a Bell Bank herring contract whose offer says **Sharks reported**, when Tin Minnow sails with the net. About half of the Bell Bank offers for her net say so. Contract one never has them. The host of a test company can also call them with **Sharks** in the [test menu](Test-Menu.md) at sea.

## What the crew sees

1. **Trailing.** An alarm sounds, three fins circle the net in white foam, a **Sharks** label marks the one nearest the middle of the view and a notice counts down 25 seconds. Nothing is lost yet. With no fish in the net, the sharks only follow it.
2. **At the net.** Every 8 seconds a shark takes one fish, for at most a minute. The notice counts the losses.
3. **Gone.** They do not come back that day.

## Ways out

| Choice | What it costs |
| --- | --- |
| Bring the net home during the warning | Nothing |
| Scoop faster. Fish in the scoop, the well or on deck are safe | A fish for every 8 seconds |
| Stand by the well with a fish in hand and press **G** | That fish. The sharks leave the net alone for 16 seconds. The next throw counts 8 seconds after that one, and only while the net holds fish and another bite is still to come |
| Stop the winch and cut the net (**X**, then **Shift + X**) | The fish still in it, and 30 seconds to rig the spare |
| Wait | At most 7 fish of 12 |

## When they come

- The contract names the threat, and each of its days starts with it. A contract without one stays quiet.
- Sharks notice a net after 90 to 149 seconds in the water, three times sooner while it holds fish.
- At most one visit a day.
- They do not start while someone is in the water, during a squall or leak, or for 90 seconds after one. They also stay away when a squall is due within about three minutes, so that 90 quiet seconds follow them. If they have trailed an empty net until too little time is left, they keep trailing and do not attack.
- If a squall warning or a leak begins anyway, they leave at once.

## Where the code is, and what each value means

Paths are under `Assets/Minnow`. Each field also has a comment in the code.

| File | Purpose |
| --- | --- |
| `Core/Threat.cs` | Warning and pacing for any threat, and `Watch.StepThreat`, which knows about squalls, leaks and swimmers |
| `Core/NetHaul.cs` | `StepSharks`: what draws them and what a bite takes. `HaulAct.Feed`: throwing them a fish |
| `Core/HaulGuide.cs` | The **G** prompt while they are at the net |
| `Runtime/SeaTrial.Threat.cs` | Sends the threat to guests. Notice, alarm, splashes and captions |
| `Runtime/SharkView.cs` | The fins and the foam round them, and `Spot`, the place for the label. Each shark is a copy of the `Porbeagle` model, which **Generate Sea Trial** puts in the scene. The white water uses the boat's own foam, drawn by `Runtime/HullContact.cs` |
| `Tests/ThreatScenarios.cs`, `PlayTests/SharkSmoke.cs` | Tests outside and inside Unity |

| Value | Setting | Meaning |
| --- | --- | --- |
| `Threat.Warning` | 1250 | Shortest warning in ticks, 50 a second |
| `Threat.Longest` | 3000 | Longest attack in ticks |
| `Threat.Calm` | 4500 | Quiet ticks between two dangers |
| `Threat.SharkBite` | 400 | Ticks between bites |
| `Threat.SharkMeal` | 800 | Ticks one thrown fish buys |
| `Threat.Interest` | 4500 to 7450 at the start | Lure still needed before they notice. An empty net gives 1 a tick, a net with fish 3 |
| `Threat.Left`, `Next` | ticks | Time left in this stage, and until the next bite |
| `SharkView.Shallow`, `Deep` | 0.36, 3 m | Depth of a shark's middle with its fin showing, and when it is hidden or passes under the boat. At 0.36, 0.26 m of fin shows, the height Nate approved |
| `SharkView.Cut` | 0.62 m | Depth at which the fin is under. Its label and white water are gone by then |
| `SharkView.Fore` | 0.37 m | How far the fin is ahead of the body's middle at the water. The white water and the label use it |
| `SharkView.rest`, `skin` | set at the start | The tail's straight position in the model, and the model's paint with a least brightness, so that a dark fin shows on a dark sea |
| `Threat.Losses` | count | Fish taken so far |
| `Threat.Bait` | yes or no | The net holds fish they can reach |
| `Threat.Hungry` | yes or no | A thrown fish would draw them off now. Decides the **G** prompt |
| `Contract.Threat` | none or sharks | What the crew signed for. Set by `Contracts.Offers`, and read at each departure in `Runtime/SeaTrial.Payday.cs` |
| `Protocol`, `TestProtocol` | 387, 388 with `MINNOW_COMMERCIAL`, 391 for test companies | Network versions. New numbers, because host and guest each work out the offers, and these now name sharks |

### Adding another threat

1. Add its name to `ThreatKind`.
2. From the gear or place that draws it, call `Watch.StepThreat` once a tick on the host. It returns true when a strike lands.
3. Add its words to `ThreatNotice`, and its picture to `ShowThreat`.

## Try it with two windows

`python Tools/LineKit/pair.py --kit net --sharks` plays a whole set with a scripted host and guest while sharks are about, and checks that both windows agree.

## Limits

- Tin Minnow's net only. The Blue Heron's net does not draw them yet, so her offers never name them. Buying a bigger boat takes an unsigned shark job off the desk. A crew that signs for sharks and then sails with other gear or a bigger boat meets none, although the contract still says **Sharks reported**.
- They ignore swimmers.
- A scripted deckhand who never throws a fish lost 0 to 2 of 12 when the sharks came at their usual time. People are slower. Nobody has judged the balance by hand.
