# Shallow water and the rescue launch

Natural shores now shelve. Get too close and the keel touches the bottom. Hit it hard and the boat is stuck until the harbor launch tows her off.

## In play

- **Depth sounder.** It appears at the top of the screen when there is less than 3 m of water under the keel now, or within the next 10 seconds on this course. Below 1 m it turns red and an alarm sounds once. Everybody aboard sees it.
- **Running aground.** Tin Minnow touches about 4 m from a natural shore and the Blue Heron about 5.5 m. The bottom takes part of her weight and holds her back. After a gentle touch, go astern to get off, or ahead if the stern is on the bottom. A steep shore also lets her slide off by herself.
- **Hard aground.** Striking at about 6 knots or more digs her in. Her own engine cannot free her. Press **O** to call the launch. This also works after a gentle touch.
- **Damage.** The same hard strike opens the seam on the side that struck. Pump and patch it as after a squall. A slower touch does no damage. Practice without danger never does.
- **The tow.** The launch runs in from open water with her horn and beacon going, turns, and backs up to the boat. Her deckhand leaps across, makes the line fast and leaps back. She then pulls the boat to deep water, casts off and leaves. In the tests it took about a minute at most from call to departure. The engine stays out of gear from the moment the deckhand crosses until the line is cast off.
- **Cost.** A tow costs only time. The day's clock keeps running, and the crew can fish, pump and patch meanwhile. If the boat floats free before the line is across, the launch turns back.
- **Calmer sea.** Waves shrink to half height close to a beach and inside the harbor, and return to full height in open water.
- The harbor within 60 m of the buyer's berth is dredged, so docking is unchanged. Prices, quota and saves are unchanged. So is the tow home after a lost boat, with its own scene. A late day has [its own ending](Payday.md#out-of-time).
- **Chart.** Depths on the chart follow the same shores. Fishing grounds and fish keep their places, because only the last 15 m before land changed.

To try it, host a test company, point the bow at a natural shore, press **F1** and choose **Run aground ahead**. That digs her in like a hard strike, but opens no seam.

## How it stays the same on every screen

The depth is worked out from the chart on each computer. The host alone pushes the hull, and guests see her through the normal boat position. Wave height travels in the snapshot's existing `Gain`.

The host also runs the launch, and pulls on the real hull through the line. It sends the whole launch to guests ten times a second in `TowImage`, while she is out or the boat is dug in, and once a second otherwise. Each message is complete, so a lost one repairs itself. The launch has no collision.

This adds a message and a request, so the protocol numbers went up. All players need the same build: 44 ordinary, 45 commercial, 46 test company, 47 net practice, 48 longline practice, 49 net fishing, 50 Blue Heron practice.

## Where the code is, and what each value means

Paths are under `Assets/Minnow`.

| File | Purpose |
| --- | --- |
| `Core/Shoals.cs` | The shore slope, the push of the bottom, the sounder's numbers and the shelter from waves. Also `Watch.Aground`, `Watch.Stuck` and the damage rule |
| `Core/Grounds.cs`, `Core/BellWater.cs`, `Core/ChartedWater.cs` | `Depth` applies the slope at Gull Inlet, Bell Bank and every charted region, such as Needle Sound |
| `Core/InletMainland.cs` | `Gap`: true distance to the mainland coast |
| `Core/TowLaunch.cs` | Where the launch goes, the line's pull, the deckhand's leap, and `Watch.Held` |
| `Runtime/SeaTrial.Launch.cs` | Sends and draws the launch, deckhand and line. It reuses the tug, line and beacon of the tow home |
| `Runtime/Vessel.cs` | Applies the push to the hull, on the host |
| `Runtime/SeaTrial.Shallows.cs` | The sounder on screen, its sounds and the test tool |
| `Runtime/SeaTrial.Danger.cs` | `SetFront` sends the wave height |
| `Tests/ShoalScenarios.cs`, `PlayTests/ShoalSmoke.cs` | Tests outside and inside Unity |

| Value | Setting | Meaning |
| --- | --- | --- |
| `Rise` | 0.0393 | Depth is this times the squared metres from shore. It meets the old depth about 15 m out |
| `Dredged` | 60 m | Radius round the berth that stays deep. The shore slope returns over the next 15 m |
| `Wake` | 10 s | How far ahead the sounder looks along the course |
| `Shallow`, `Shoaling` | 3 m, 1 m | Water under the keel at which the sounder appears, and turns red |
| `Hard` | 3 m/s | Speed at which a strike opens a seam |
| `Stiff`, `Damp` | 150, 12 | How firmly the bottom pushes back per metre sunk in, and how it soaks up the blow |
| `Friction` | 0.25 | Share of the weight on the bottom that resists sliding |
| `Sunk`, `Most` | 0.8 m, 60 m/s² | Limits that keep a single step gentle |
| `Draft` | 0.68, 1.2, 2.24 m | Hull below flat water: Tin Minnow, Blue Heron, Northbound |
| `Aground`, `Stuck` | | Host only: the keel is on the bottom, and for how many ticks she has lain there almost still, 250 at most. It runs down in a second once she floats, and then a new hard strike counts |
| `Beached` | 0.7 of `Draft` | Depth under the bow where the test menu sets her aground |
| `struck` | | Ticks since a hard strike. She digs in once she slows below 1 m/s, or after a second |
| `Watch.Bed` | | Made-up water for the tests. Empty in the game |
| `Advice` | | The words on the warning strip: `held`, `touch`, `end` (negative for the stern), `call` (a launch would come), `leaving` (the last one is still near) |
| `keel`, `keelTick`, `keelEpoch` | | Each player's last lookup of the water under the boat, and the snapshot it was made for |

The launch, in `Core/TowLaunch.cs`:

| Value | Setting | Meaning |
| --- | --- | --- |
| `Line` | 9 m | Length of the tow line before it pulls |
| `Swift`, `Slow`, `Steady` | 8, 2.5, 2.4 m/s | Her speed running, backing up and towing |
| `Tail`, `Gap` | 4.65, 2.4 m | From her middle to her stern, and from her stern to the cleat while tying, at least |
| `HalfWide`, `Clear` | 2.6, 0.8 m | From her middle to her side, and between her stern and the boat's side while tying. When the boat lies at an angle she stays further out than `Gap` |
| `Turning` | 6 m | How much further out than her tying place she stops to turn round |
| `Berth` | 6 m | Water she keeps past the boat's ends while leaving |
| `Patience` | 3000 ticks | After 60 seconds of coming, or of backing up, she gives up and frees the boat. Call again if needed |
| `boat`, `toBoat`, `home` | m, degrees, degrees | While leaving: way to the boat, bearing to her, and the bearing to steer |
| `near`, `wide` | share, degrees | How deep the launch is inside the room she keeps (1 at its edge), and the least angle between her bow and the boat |
| `off`, `turn`, `past` | degrees | From the way home to the boat, and from her bow to the way home and to the boat. She never swings her bow across the boat |
| `facing`, `speed` | | True when her bow is too close to the boat, so she stops and turns on the spot. `speed` is negative while she runs astern |
| `Side(z)` | m | Half width of the boat at deck level, `z` metres along her |
| `Close`, `Waiting` | | Places worked out from the boat: where the launch lies while tying, and where she turns round |
| `Pull0` | 4.5 m/s² | Strongest pull on the whole boat |
| `Leap`, `Fast`, `Back`, `Home`, `TyingTicks` | 40, 85, 200, 245, 260 | Ticks of 1/50 second in the tying stage: he leaps, is across, leaps back, is home, and it ends |
| `Longest` | 4500 ticks | A tow that gets nowhere lets go after 90 seconds |
| `Stage`, `Ticks` | | Coming, backing, tying, towing or leaving, and for how many ticks |
| `Stern` | 0 or 1 | 1 when the line goes to the boat's stern, 0 for the bow. The launch uses the end nearer deep water |
| `Point`, `Velocity`, `Heading` | m, m/s, degrees | Where she is, how she moves, and where her bow points |
| `room` | 40 m, then 28 (Tin Minnow) or 34 (Blue Heron) | Deep water the launch looks for past the edge of the shallows. With less she isn't sent |
| `end` | | The launch is past the goal with shallows close ahead. She then lets go as soon as the boat is clear, but shallows never stop her |
| `aside`, `along` | m and direction | How far the launch is from the middle of the clear way out, and the direction she pulls to edge back to it |
| `Course`, `Goal`, `Entry` | degrees, m, m | Bearing to deep water, where the boat is let go once she also has 1 m under the keel and nothing touches, and where the launch came from |
| `Watch.Tug` | | Host only: the launch |
| `Watch.Held`, `HeldAt` | | Host only: the boat is dug in, and where. Freed when the line pulls hard, and whenever a tow ends, so nobody is stuck for good |
| `TowImage.Tick`, `Epoch`, `Held`, `State` | | Message to guests: when it was sent, which trial, whether she is dug in, and the launch |

## A new region

Its `Depth` must end with `Min(Shoals.Shelve(p,gap), ...)`, where `gap` is the distance to the nearest shore, and its `Beam` bound must allow for the same slope. `BellWater` is the example.

## Limits

- The bottom is felt at twelve points under the hull, so a rock smaller than about 2 m could pass between them.
- There are no shoals away from the shores yet.
- If no straight way to deep water exists, no launch comes, but calling her frees the boat to go astern. None of the 105 groundings tested along the Gull Inlet mainland needed this.
- The tow is not tuned for the Northbound, which cannot be sailed in the main game yet. In a trial run the pull heeled her too far.
- The launch passes through piers, islands and other gear if they are in her way. She picks a course over open water to avoid it, but on her way out she can still cross a small rock.
- To reach a boat on the beach, the launch works in as little as 1.3 m of water beside Tin Minnow and 0.3 m beside the Blue Heron. She never grounds.
- Backing up to the Northbound she can brush the hull by up to 7 cm.
- The launch keeps clear of a boat that floats off by herself, but not always of one that backs into her at full power. That happened in 39 of 4,564 tries with Tin Minnow.
- The full sweeps of `OddCorners` and `LaunchKeepsClear` run in `Tools/Checks`. Unity runs a sample, because it stops a test after 3 minutes (`Scenarios.Full`).
