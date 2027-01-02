# 0.7.1 Payday · Unity integration and test handoff

> **0.9 branch** · Use [Full Loop](FullLoop.md) for current setup, protocol 15 and the Unity checklist. Earlier milestone notes follow for reference.

Use `feature/0.7.1-payday-refinement` in a separate project copy, based on [0.7 Payday](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/c90d46a7f8dee8f9463b40d8d0b7215b70a826ab). Keep ongoing Unity integration separate. [The 40,000-contract study](Payday-Economy.md) uses unchanged quotas. Design reference is Commercial Fishing Simulator GDD Revision 3, pages 3, 4, 8, 11, 13, 14, 32 and 33. Character and prop polish stays on the existing roadmap.

## Run the trial

1. Follow the [Windows setup](../README.md#first-launch-on-windows). Close Unity before replacing an earlier source drop. Keep local changes and generated asset metadata backed up. Rebuild with **Minnow → 1 Generate and open Sea Trial**. Regenerate the quay collider, both mooring lines and the CrewPeer prefab. All peers use protocol **12**. Use copies of existing CFY2 saves, and keep the originals backed up. No new packages.
2. Run Edit Mode and Play Mode tests. Build one Windows player with **Minnow → 2** and distribute that build. Use the Editor as host and join with the standalone player on the same machine at 127.0.0.1, or use a trusted LAN.
3. Enter a short callsign. **Host company** opens the named slot or starts a fresh company. Use a new slot for every destructive test. A fresh slot is first written on departure. A second player chooses **Join crew**. Use different callsigns on the same PC. **Host practice** runs the unsaved fishing scene at the original spawn and keeps the old solo tools.
4. At the untimed pier the host records the crew's captain and mate choices. The captain signs the first target or chooses the same loadout on later days. Two connected players are required to depart. A crew reduced to one at sea can finish. Leave the wheel with **E** before walking back to fish.
5. The boat starts between four lamps, facing north. Steer about 96 m toward the gulls, slow down and use the [first fishing trip](FirstFish.md#first-trip). Return to the buyer using the heading and distance readout. The arrival estimate uses current closing speed plus 15 seconds for docking and shows the projected margin. It disappears when moving away. The tub indicates the next grade drop and calls for ice when full. F1 does not pause the clock.
6. Get the vessel centre inside the markers at **less than 2 knots** horizontal speed. You must first have left the rectangle. A crew member on deck or at the helm presses **M** to tie up. Check the live sale, late proceeds and any fish still outside the tub. Press **M** again to cast off, or hold **H** for 0.85 s to end the day. Release early to cancel. Zero-dollar sales are explicitly labeled. The host checks the trip, line state, sender, actual pose and time at receipt. Allow time for the hold and latency.
7. Every player sees the same daily receipt. The captain enters a whole-dollar amount for every departure seat, including their own and any offline members. Blank fields block signing. Enter **0** explicitly for no pay. Choose **Review payroll** and inspect each projected wallet, the company balance and any warning. Edit or sign. A roster change requires another review. Signing is final. The signed ledger highlights your wage and names the signer. Read earlier receipts with the day buttons. The wallet column shows the current wallet and the paid column shows that day's signed amount.
8. Disconnect from the pier to stop. Resume with the same host profile, machine and slot. The day-three result is a final ledger. Start a separate slot for another run.

## Rules and implementation choices

- Start with $200 cash. Sign for $560, $680, $800, $920 or $1,040 at two through six players. That is two thirds of the proposed GDD scale, see [Prices](Prices.md#contracts). Crew changes never rescale the signed target. Quota credit accumulates through day three even if payroll empties the company account.
- One sea day lasts 63,000 simulation ticks at 50 Hz. A planning reminder appears at three minutes. Text and bell warnings fire at 120 and 30 seconds remaining. A confirmed bell during the last live tick counts. Expiry immediately settles the late return, including when the boat is already inside the berth.
- A line of 32 mackerel of the usual size sells at $16, $13 or $8 according to the 0.6 grade clock, and [others by their weight](Fish-Size.md). On-time sales include latched boxes and the deposited whole fish in the current tub, including a carried tray. Fish outside the tub are excluded. For a late return, lose the tub and sell only latched boxes at 50% for cash. Apply the discount before rounding each batch to the nearest dollar, half up. The HUD estimates both immediate sale proceeds and cash for a late return. The receipt separates graded value, losses and rounded proceeds. The loss compares the same batches at their rounded on-time prices. Only confirmed on-time sales change banked credit.
- The GDD leaves the speed and prototype harbor geometry open. The four lamps mark a 16 × 24 m rectangle. The host hull collides with one continuous static quay face. The mooring uses a horizontal spring anchored at the position where M was accepted, yaw damping and neutral controls. Heave and roll remain active. Leaving the safe area or exceeding the limit releases the lines. The ropes to the bollards are visual. The quay has no walking surface, and the crew motor does not collide with it. Check for rope and player clipping. Selling or towing immediately resets the vessel to its pier pose.
- The first contract uses the standard boat, rods and ice chest every day. The automatic checkpoint therefore starts each day with an empty hold and a fixed loadout. The seed varies bite plans. Purchases, expenses, XP, advanced gear, subsequent quotas and disaster rules have no invented stand-ins. The GDD's $300 costs and $600 purchase are illustrative and excluded here. Failure locks the company and leaves its last balances visible for audit only.

## Ownership and durability

`Core/Payday.cs` handles roster, deadline, receipts and payroll. `Watch` still owns the catch. The host captures the hold directly. Roster and payroll decisions use the current board revision. Mooring and sale use the departure generation and line sequence so an unrelated roster change cannot void an in-flight sale. The host still rejects departed senders. The hold is a local input safeguard. The live line sequence only travels on the reliable public board. Generation and revision are already part of the 0.7 checkpoint. Clients cannot supply sale prices, a clock or a boat pose. The host publishes the public book on changes via a reliable RPC. The normal movement snapshot adds a countdown and compact batch values. The measured .NET snapshot is 1,168 bytes before transport overhead. Profile keys stay out of the public ledger.

The host writes `Application.persistentDataPath/Payday/company-<slot>.bin`. `Core/PortCodec.cs` checks file format and SHA-256, and excludes transient connection IDs. A writer holds an exclusive lock, checks the on-disk generation, flushes a sibling temporary file and replaces the checkpoint. A save error freezes play. Retry the pending write only after correcting the error. If the failed write had in fact reached the disk, Retry recognizes the same contents and continues. If another host wrote a newer generation, reconnect to the current save. A corrupt file is rejected and left intact. There is no automatic repair or rollback. Back up test saves while closed.

| Last successful write | Resume behavior |
| --- | --- |
| Departure | Replay just that day with the same target, seed, opening balances and prior receipts. One connected player is enough, and sails with a [hired deckhand](Deckhand.md). A replacement may join at the replay pier. The new manifest alone determines that day’s wages. Earlier wallets stay with the original profiles. Mid-trip cargo and vessel position are intentionally rolled back. |
| Sale or tow | Restore the spent day and unsigned wages. Do not sail or sell again before paying. |
| Signed pay | Restore balances and signed amounts. Start the next day or view the final result. |

The host records the agreed officers at the pier. A departing guest captain releases the wheel and the mate takes authority, falling back to the host. On a reload, wait for the saved captain to reconnect or have the host designate a returning officer if the captain is absent. The departure roster controls who gets paid. Up to six people can be aboard and up to 18 distinct accounts can be remembered in one Q1 slot. A returning profile keeps one wallet. New profiles are refused at sea. Disconnects release held items using the existing rules. A live return restores the saved motor state when possible. Recovery timers pause off-session. The onboard identity is a random ID stored locally per callsign. Changing the callsign, PC or PlayerPrefs can prevent rejoining. This is for trusted LAN tests only. Steam authentication, live migration and offline life simulation are outside this pass.

## Verification

Run `dotnet run --project Tools/Checks -c Release`. This exercises the actual host rules and physical file replacement in a temporary directory.

- All 53 portable scenarios passed. New cases cover last-tick disconnect, stale trip and tie-up tokens, sale at spawn, relief crew with separate wallets, freshness countdown and receipt math. Cases cover partial boxes, whole tub sales, late half-dollar rounding, the last legal tick, zero and excessive pay, authority transfer, an empty company account and retry after write failure.
- Ten scripted contracts across two through six seats produced 30 departure replays, 60 pre/post-payroll reloads, and 30 rejections of stale writers. Each contract also rejected deliberately corrupted data.
- The four-seat example banked $400, $850 and $1,350 cumulatively. The $50, $0, $125 and $75 payroll left $1,300 company cash before any future expense systems.
- In 60 synthetic races, the host accepted 30 bell sales and 30 tows. Exactly one payroll committed per day. The scheduler used 50 ms each way, independent 2% loss and 100 ms retry, losing 17 of 737 transmissions. It models host arrival order without running NGO.
- Core and mesh source compiled against .NET Standard 2.1. All 61 Unity scripts passed C# 9 syntax parsing. A separate local adapter check with stand-ins for scene objects and networking exercised guest handoff, reconnect, spawn rejection, mooring, sale, payroll review, pay and reload. Unity compilation, NGO, Play Mode, Windows file replacement and human pacing still require execution.

## Unity agent acceptance run

| Trial | Expected evidence |
| --- | --- |
| Generate and launch | No missing references. Run the new one-seat pier smoke test and the existing practice smoke test. Verify the pier clock stays stopped and practice cannot add a fake company seat. |
| Guest captain | Host names a guest captain and another mate. Only the captain departs. Disconnect at the wheel. Confirm the mate takes authority and the returning guest gets the original wallet exactly once. |
| Buyer boundary | Try M and H immediately after spawning. Leave the markers and return. Verify no tie outside, or reversing above 2 kn. Approach the quay slowly and verify contact. Tie in bounds, confirm neutral thrust, visible lines and wave motion. Cast off and retie. Tap H, cancel mid-hold, then complete a sale. Compare every receipt. Repeat simultaneous bells with the [lag proxy](Testing.md#100-ms-and-2-link). |
| Roster race | While tied, let the host hold H and disconnect another player just before delivery. A live request still counts before expiry. Try again after expiry for exactly one tow. |
| Two types of cargo | Latch one fresh four-fish box and keep one uniced fresh fish in the tub. Sell for $80 before grade loss. On a separate late run the box earns $32 cash, the tub is lost and quota credit is zero. |
| Unpaid reload | Quit the host after selling, before signing. Reopen to that receipt. Enter a zero, try an over-budget total, then sign a valid payroll. Capture cash, banked sales and every wallet. |
| Paid reload | Quit after the signature. Repeat the reconnect. Verify the receipt is read-only, balances match, no second debit occurs and the next departure advances one day. |
| Replay and closure | Interrupt day two at sea and replay from the pier with a replacement for the missing guest captain. Reassign the captain. Verify target and prior wallets. The original guest may return after settlement. Finish day three on both sides of the target in distinct slots. Check the result stays final across another launch. |
| Six peers | Profile the reliable ledger and unreliable snapshot separately. Check packet size, clock warnings, join after a guest dropout, screen layout and readout visibility in the helm camera. |

Use the [paired route procedure](Payday-Economy.md#next-evidence) for pacing. Record Unity version, branch commit, each PC's role, day, timing, cash, wallets, signed amounts, screenshots and both logs. Prioritize any duplicate or missing credit before beginning 0.8 Danger.

## Out of time

When the day runs out, the boat runs home on her own engine in the evening light. No tug comes. She passes the camera first, then draws away. The pay is as before: half price for latched boxes, nothing for the tub, no quota credit. The tug's tow home is only for a boat that sank or lost her whole crew.

In a practice session, **Left Ctrl + F2** plays it on the host. The host can press **Space** to skip it. It lasts 10 seconds.

| Value | Setting | Meaning |
| --- | --- | --- |
| `Recovery.Home` | true or false | The day ran out, so the shot has no tug and no line |
| `speed` | 5 m/s | The boat's speed |
| `Recovery.Cut` | 4.6 s | When the second shot starts. The lens and the words under the picture change then too |
| `size` | 1, 1.35 or 2.2 | How much further off the camera is for Tin Minnow, the Blue Heron and the Northbound, also in the tug's tow. A bigger boat sinks deeper by the same share. The sinking's camera starts 15.7, 21.2 or 41 m off, so the Northbound's stern stays in the picture |
| `afloat` | 0.8, 1.3 or 1.06 m | Height of each boat's deck above flat water. The sinking and the tug's tow use it too |
| `laden` | 0.25, 0 or 0 m | How much deeper Tin Minnow sits in the late return and the tug's tow. Empty, the bottom edge of her side is only 11 cm under water and showed in every trough |
| `Recovery.Bow` | m | Where the tow line is fast on this boat's bow. The rescue launch uses the same place |
| `ahead` | 0, 2.26 or 9.26 m | How much further forward that is than on Tin Minnow, so the tug keeps the same distance |
| `travel` | m | How far the boat has run |
| `Wake` | 0.85 | Strength of the foam along her sides, 0 to 1 |
| `Eye`, `Focus`, `Fade` | m, m, 0 to 1 | Where the camera is, what it looks at, and how black the picture is |
| `at`, `turn` | m, rotation | In `RideSea`: a boat's place and tilt as on flat water, which it changes. It runs for the crew's boat in every scene, and for the tug |
| `half`, `side` | m | In `RideSea`: how far from her `middle` the sea is measured, towards bow and stern and to each side. 4 and 1.6 for the tug |
| `bow`, `stern`, `port`, `starboard`, `tilt` | m, rotation | The water heights there, and how far they tilt a boat. It also rises by their average |
| `boat` | name | In `SeaTrial.Recovery.cs`: the boat the words name when she sinks or is towed home |
| `tow` | true or false | In `SeaTrial.Recovery.cs`: whether the tug and line are drawn |
| `ShowSkipper(frame)` | | In `ShipView.cs`: draws somebody at the wheel and returns that helmsman (`skipper`), so `PoseLimbs` can set the legs. `frame` is the boat as drawn |
