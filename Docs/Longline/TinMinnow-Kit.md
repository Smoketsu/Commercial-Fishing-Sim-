# Tin Minnow longline kit: Unity handoff

A crew of two or three can bait, set and haul an eight-hook line from Tin Minnow, ice cod and halibut, and sell them through the company. Longline 1.6 rules are shared by both boats. Each boat has its own settings.

## Set up

1. Check out this branch in its own folder and open it with Unity 6000.0.58f1.
2. Choose **Minnow → 1 Generate and open Sea Trial**.
3. Choose **Minnow → 2 Build Windows test player**. Copy the same build to every PC.
4. A company can buy the kit once it has cleared its first contract. No special build is needed.

Host and guests must use the same build. The kit practice uses network version 445. Normal play uses 442 and the commercial test build 443. The net practice uses 444.

## Practice trip

1. Host presses **Practice / Host longline kit**. Guest enters the host's address and presses **Join longline kit**.
2. Stand at the two tubs behind the hauler on the port side. Look at a hook and hold **LMB** until it is baited and hung. Do all eight.
3. Steer to a ground. The top right shows the nearest cod and halibut grounds. Stack race is about 160 m from the berth.
4. At the hauler press **E** to pick up the first marker. Press and release **LMB** to throw it. Press **E** to drop the first weight.
5. Press **LMB** to pay out. The helm holds about 3 kn. When all eight hooks are out, stop the boat.
6. Press **E** to drop the end weight, **E** for the second marker, then **LMB** to throw it.
7. Wait at least a minute. Longer soaks catch more, up to a point.
8. Bring a marker within about 4.5 m of the port rail at under 3 kn. Look straight at it and press **E**.
9. Press **E** to pull it in, tie it off and thread the hauler. Press **LMB** to haul. Press **E** to stow the weight, then **LMB** to haul again.
10. At each fish the hauler stops. **E** lifts it and **E** unhooks it. A halibut needs one more **E** to steady it. **E** picks it up. In Needle Sound halibut are protected: **E** lets one go at the rail, and it counts as good work. See [Fish places](../Fish-Places.md).
11. Carry it to the ice chest. **E** opens the chest, lays the fish down and ices it. **R** cuts a cod for bait instead. If no box has room, the prompt says so, and **G** throws the fish back.
12. If the line snags, hold a course along the rope. **R** lets line out, **RMB** brakes, **E** tests the snag. If it won't come free, press **Shift + X** and then **Z** within three seconds to cut that hook off. The hook and its fish are lost.
13. After the last hook press **E** to finish, then **E** again to rack a fresh line.

| Key | Action |
| --- | --- |
| LMB, Shift + LMB | Run or slow the hauler |
| RMB | Brake |
| X | Emergency stop. **E** resets it |
| G | Put down a fish, bait or marker. At the chest, throw back a fish with no box |
| Shift + X, then Z, Shift + Z or Ctrl + Z | Cut the snagged hook, cut the line, or abandon the line |
| Delete | Practice host only: hauler power off or on |

## What is in your hands

Whoever carries a marker or a fish has both hands on it, on their own screen and on everyone else's. The marker is carried like a staff: the float low in front, and the pole back past the right shoulder, so that its flag stays out of view. A fish lies on both palms. The hauler already had its own hands.

| Name | Where | Meaning |
| --- | --- | --- |
| `Held`, `Flat` | LineKitView.cs | This player's hands are on a marker or a fish, and whether they lie flat under a fish |
| `Grips`, `Fingers`, `Thumbs` | LineKitView.cs | The middle of this player's left and right hand, and the ways its fingers and thumb point |
| `Hold(slot, mine, flat, facing, left, right, pole)` | LineKitView.cs | Lays both hands of a crew slot on what they carry. `pole`: along the marker's pole |
| `Facing(who, eye)` | LineKitView.cs | The way someone looks, level with the deck |
| `lean` = (.42, .8, -.43), `at`, `carried` | LineKitView.cs | The pole as its carrier sees it, the middle of the float, and how the marker is turned |
| `under` = .068, .045 m | LineKitView.cs | From the middle of a cod or a halibut down to its lower side. The hands lie .03 m lower |
| `KitHands(eye)`: `body`, `Own` | SeaTrial.Longline.cs | Draws this player's arms: the way they face, and a world direction as the arms see it |
| `Hold(index, ...)` | ShipView.cs | Both hands of a crewmate round something. `HoldRope` uses it too |

Still to see in Unity: the marker and both kinds of fish in your own hands and in a crewmate's, looking level and down, standing and crouched. The host throws the marker from its own place beside you, so it may jump by up to half a metre as it leaves your hands.

## Company trip

1. In a commercial test build, type a new save slot and press **New test company / First contract already cleared**. This button exists only in development builds. It fills in one finished contract, so the shop is open without playing three days first.
2. Join with a second player. As captain, press **Review LineKit $300**, then **Confirm**.
3. Sign the next contract and depart. The kit is on deck from the start of the trip.
4. Fish as above. Four fish of one kind close a box by themselves. Selling closes part-full boxes. Tying up alone does not.
5. Tie up with **M** and hold **H** to sell. Compare fish, boxes and money on both screens.

A fresh cod pays $40 and a halibut $55. Older landings pay less, as for other fish.

## What was tested, and what was not

Tested on 21 December 2026 with Unity 6000.0.58f1 on Windows.

**Automated tests**

- `Tools/Checks`, `Tools/Longline`, `Tools/Marine` and the archived ledger check pass outside Unity.
- All 237 Edit Mode tests pass on this branch joined with the latest `main`, which includes the net update. They include the purchase rule, the Tin Minnow layout and a guest who drops out mid-haul.
- The full Play Mode set ran once on the same code: 25 passed, 6 were skipped and 1 failed. The failure was a mistake in the new ordinary sale test. After the correction that test was run alone and passed. The whole set was not repeated.
- Without the kit, a full box of four mackerel sells for $100 on this branch and on `main`.
- The 6 skipped tests are the full lighthouse sweep, three storm sailing tests, and two Northbound tests that need that ship generated first.

**Scripted host and guest in two Windows game windows on one PC**

- Practice trips iced cod and halibut on separate runs, most recently two halibut. The latest company trip bought the kit for $300 and sold three cod from one part-full box for $120. Fish and money matched in both windows, and every fish was counted once.
- Cutting the hauler's power and the guest leaving each set the brake. Hooked fish were kept, and the guest rejoined and finished the haul.
- Needle Sound still sets and recovers its line. This was checked before the last fixes and the net update.

**Not tested in the game**

- Real keys and mouse, the prompts as a person meets them, and the shop buttons. The script sends the same orders without pressing keys.
- Throwing back a fish that no box has room for, in the Unity scene. It passes in the tests outside it.
- A sale of cod and halibut together, or of more than one longline box.
- Steering home and tying up by hand. The script moves the boat to the berth.
- Two separate PCs, or a crew of three or more.
- An overboard rescue with the kit fitted, and a full box of four fish. Both pass in the tests outside the scene.
- An older company save and the net practice, played by hand.

**Known look**

- The kit leaves the deck once the boat is tied up and the catch is sold.
- A held marker float covers much of the hauler. The prompts stay readable.
- A halibut being steadied is out of the guest's sight until it is lifted onto the rail.

## Checks to do in Unity

- [ ] Both builds show the kit, line, markers and fish in the same places.
- [ ] Delete (power), **RMB**, and the operator closing their game all set the brake. No fish is lost.
- [ ] A guest closes their game while hauling, rejoins, and finishes the haul.
- [ ] F6 puts a player overboard. The hauler brakes. They climb the stern ladder with the kit fitted.
- [ ] Fish and money match on both screens after a sale and after reopening the save.
- [ ] The two aft port rods are gone, and there is no way to fit the net at the same time.
- [ ] Hauler, tubs and markers look right from each player height, and at the helm.
- [ ] Needle Sound, the net practice and an older company save still work.

## Scripted host and guest

`python Tools/LineKit/pair.py` starts two windows of a development build. A scripted guest baits, sets, hauls and ices over the network while a scripted host steers. The guest drops out once while hauling and rejoins, and the host cuts the hauler power once. The script then compares both windows and saves pictures and reports in `Build/LineKit`. Add `--company` with a commercial test build to buy the kit and sell the catch too. It starts the boat on the ground and places it back at the berth, and it presses no keys, so steering home, prompts and the shop buttons still need a person.

## Purchase rules

| Item | Price | Rule |
| --- | --- | --- |
| Tin Minnow kit (`LineKit`) | $300 | One cleared contract, and no Blue Heron yet |
| Blue Heron rack (`Rack`) | $450 | Two cleared contracts and Blue Heron. Unchanged |

Either one allows cod and halibut to be sold. Old saves load without conversion, because the new item is added at the end of the list. An older build cannot open a company that owns the new kit.

## Limits

- Eight hooks, four in each tub. One line at a time.
- A fish thrown back is dead. It earns nothing and does not return to the stock.
- Bait and lost hooks are replaced free. There is no price for upkeep yet.
- Longline boxes share the six deck pads with rod boxes. Cod and halibut need separate boxes.
- Rope and markers do not collide with the hull or propellers. Players do not collide with each other, so a fish can be carried past a second player.
- The cod and halibut are simple shapes in Sea Trial. The Needle Sound models are not moved over.
- Boxes that are still part-full at the deadline are closed and paid at the late price.
- `Marine/Core/Hauler` keeps its own practice copy of the longline rules. It never runs on Tin Minnow, so it did not change.

## Where the code is, and what each value means

| File | Purpose |
| --- | --- |
| `Core/LineRig.cs` | Size, place and weight of the kit. Refuses net and longline together |
| `Longline/Core/Fitting.cs` | Every per-boat setting, each with a comment |
| `Longline/Core/DeckKit.cs` | Host: joins the line rules to crew, stock, ice and boxes |
| `Longline/Core/KitGuide.cs` | Prompts and the next step, from public state only |
| `Longline/Core/KitPacket.cs` | What guests receive |
| `Runtime/SeaTrial.Longline.cs` | Keys, messages, forces and the readout |
| `Runtime/LineKitView.cs` | Models, ropes and sound |
| `Longline/Core/LineCrew.cs` | Scripted deckhand and helm for tests |
| `Runtime/SeaTrial.LineDrill.cs` | Two-window drill. Development builds only |
| `PlayTests/LineKitSmoke.cs` | Unity play test: the kit fits, baits and brakes in the real scene |

| Value | Tin Minnow | Needle Sound | Meaning |
| --- | --- | --- | --- |
| `Counts` | 8 | 8, 12, 16 | Hooks the boat may carry |
| `Tubs` | 2 | 1 | Tubs that share the hooks evenly |
| `Slow`, `Run` | 0.6, 1.35 | 0.72, 1.8 | Hauling speed, m/s |
| `WeightSlow`, `WeightRun` | 0.6, 1.2 | 0.78, 1.55 | Speed while raising an end weight, m/s |
| `Pull` | 4,800 | 8,000 | Largest line load while hauling, N |
| `Hold` | 4,800 | 6,000 | Largest load on the brake or end weight, N |
| `Priority` | no | yes | Second pump can be switched to the hauler |
| `Safety` | no | yes | Longline runs its own helm and rescue. Sea Trial uses the game's |
| `Charted` | yes | no | Uses the game's chart depths |
| `LineRig.Mass` | 120 | none | Dry kit weight added to the hull, kg |
| `BoxFish`, `MaxBoxes` | 4, 6 | none | Fish per box, and deck pads |
| `BottomGround.Width` | 26 | none | How far a school wanders from its ground, m |
