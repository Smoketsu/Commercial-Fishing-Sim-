# 0.7 Payday · Unity integration and test handoff

Use `feature/0.7-payday` in a separate project copy. Base is [0.6 Deck Catch](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/b6add6463be19a27a8362972534b348d981038f2). Keep 0.5 and 0.6 integration work separate. Design reference is Commercial Fishing Simulator GDD Revision 3, pages 3, 4, 8, 11, 13, 14, 32 and 33. Character and prop polish stays on the existing roadmap.

## Run the trial

1. Follow the [Windows setup](../README.md#first-launch-on-windows). Close Unity before replacing an earlier source drop. Keep local changes and generated asset metadata backed up. Rebuild with **Minnow → 1 Generate and open Sea Trial**. The scene needs the new harbor reference and a regenerated CrewPeer prefab. All peers use protocol **11**. No new packages.
2. Run Edit Mode and Play Mode tests. Build one Windows player with **Minnow → 2** and distribute that build. Use the Editor as host and join with the standalone player on the same machine at 127.0.0.1, or use a trusted LAN.
3. Enter a short callsign. **Host company** opens the named slot or starts a fresh company. Use a new slot for every destructive test. A fresh slot is first written on departure. A second player chooses **Join crew**. Use different callsigns on the same PC. **Host practice** runs the unsaved fishing scene at the original spawn and keeps the old solo tools.
4. At the untimed pier the host records the crew's captain and mate choices. The captain signs the first target or chooses the same loadout on later days. Two connected players are required to depart. A crew reduced to one at sea can finish. Leave the wheel with **E** before walking back to fish.
5. The boat starts between four lamps, facing north. Steer about 96 m toward the gulls, slow down and use the [first fishing trip](FirstFish.md#first-trip). Return to the buyer using the heading and distance readout. The arrival estimate uses current closing speed and disappears when you are moving away. F1 does not pause the clock.
6. Get the vessel centre inside the markers at **less than 2 knots** horizontal speed. A standing crew member or the helm operator presses **H** to confirm the sale and end the day immediately. Coming to a stop alone does not sell. The host checks the actual pose at receipt. Save the last few seconds for latency.
7. Every player sees the same daily receipt. The captain enters a whole-dollar amount for every departure seat, including their own and any offline members. Blank fields block signing. Enter **0** explicitly for no pay. Signing is final. Read earlier receipts with the day buttons. The wallet column shows the current wallet and the paid column shows that day's signed amount.
8. Disconnect from the pier to stop. Resume with the same host profile, machine and slot. The day-three result is a final ledger. Start a separate slot for another run.

## Rules and implementation choices

- Start with $200 cash. Sign for $840, $1,020, $1,200, $1,380 or $1,560 at two through six players, using the proposed GDD scale. Crew changes never rescale the signed target. Quota credit accumulates through day three even if payroll empties the company account.
- One sea day lasts 63,000 simulation ticks at 50 Hz. Text and bell warnings fire at 120 and 30 seconds remaining. A confirmed bell during the last live tick counts. Expiry immediately settles a tow, including when the boat is already inside the berth.
- Mackerel sell at $25, $20 or $12.50 each according to the 0.6 grade clock. On-time sales include latched boxes and the deposited whole fish in the current tub, including a carried tray. Fish outside the tub are excluded. For a tow, lose the tub and sell only latched boxes at 50% for cash. Apply the discount before rounding each batch to the nearest dollar, half up. The HUD's secured number counts only latched cargo at normal price. Only confirmed on-time sales change banked credit.
- The GDD leaves the speed and prototype harbor geometry open. The four lamps mark a 16 × 24 m rectangle. The pier and shed are visual guides with no collision or walking surface. H is a shared sale command. It can end an empty trip. The tow and return to mooring are immediate.
- The first contract uses the standard boat, rods and ice chest every day. The automatic checkpoint therefore starts each day with an empty hold and a fixed loadout. The seed varies bite plans. Purchases, expenses, XP, advanced gear, subsequent quotas and disaster rules have no invented stand-ins. The GDD's $300 costs and $600 purchase are illustrative and excluded here. Failure locks the company and leaves its last balances visible for audit only.

## Ownership and durability

`Core/Payday.cs` handles roster, deadline, receipts and payroll. `Watch` still owns the catch. The host captures the hold directly. Clients send an action, expected revision, optional seat and wage fields. They cannot supply sale prices, a clock or a boat pose. The host publishes the public book on changes via a reliable RPC. The normal movement snapshot adds a countdown and compact batch values. The measured .NET snapshot is 1,168 bytes before transport overhead. Profile keys stay out of the public ledger.

The host writes `Application.persistentDataPath/Payday/company-<slot>.bin`. `Core/PortCodec.cs` checks file format and SHA-256, and excludes transient connection IDs. A writer holds an exclusive lock, checks the on-disk generation, flushes a sibling temporary file and replaces the checkpoint. A save error freezes play. Retry the pending write only after correcting the error. If another host wrote a newer generation, reconnect to the current save. A corrupt file is rejected and left intact. There is no automatic repair or rollback. Back up test saves while closed.

| Last successful write | Resume behavior |
| --- | --- |
| Departure | Replay just that day with the same crew list, target, seed, opening balances and prior receipts. At least two returning seats must connect. Mid-trip cargo and vessel position are intentionally rolled back. |
| Sale or tow | Restore the spent day and unsigned wages. Do not sail or sell again before paying. |
| Signed pay | Restore balances and signed amounts. Start the next day or view the final result. |

The host records the agreed officers at the pier. A departing guest captain releases the wheel and the mate takes authority, falling back to the host. On a reload, wait for the saved captain to reconnect or have the host designate a returning officer if the captain is absent. The departure roster controls who gets paid. Up to six people can be aboard and up to 18 distinct accounts can be remembered in one Q1 slot. A returning profile keeps one wallet. New profiles are refused at sea. Disconnects release held items using the existing rules. A live return restores the saved motor state when possible. Recovery timers pause off-session. The onboard identity is a random ID stored locally per callsign. Changing the callsign, PC or PlayerPrefs can prevent rejoining. This is for trusted LAN tests only. Steam authentication, live migration and offline life simulation are outside this pass.

## Verification

Run `dotnet run --project Tools/Checks -c Release`. This exercises the actual host rules and physical file replacement in a temporary directory.

- All 50 portable scenarios passed. Cases cover partial boxes, whole tub sales, late half-dollar rounding, the last legal tick, zero and excessive pay, authority transfer, an empty company account and retry after write failure.
- Ten scripted contracts across two through six seats produced 30 departure replays, 60 pre/post-payroll reloads, and 30 rejections of stale writers. Each contract also rejected deliberately corrupted data.
- The four-seat example banked $400, $850 and $1,350 cumulatively. The $50, $0, $125 and $75 payroll left $1,300 company cash before any future expense systems.
- In 60 synthetic races, the host accepted 30 bell sales and 30 tows. Exactly one payroll committed per day. The scheduler used 50 ms each way, independent 2% loss and 100 ms retry, losing 17 of 737 transmissions. It models host arrival order without running NGO.
- Core and mesh source compiled against .NET Standard 2.1. All 61 Unity scripts passed C# 9 syntax parsing. A separate local adapter check with stand-ins for scene objects and networking exercised guest handoff, reconnect, sale, pay and reload. Unity compilation, NGO, Play Mode, Windows file replacement and human pacing still require execution.

## Unity agent acceptance run

| Trial | Expected evidence |
| --- | --- |
| Generate and launch | No missing references. Run the new one-seat pier smoke test and the existing practice smoke test. Verify the pier clock stays stopped and practice cannot add a fake company seat. |
| Guest captain | Host names a guest captain and another mate. Only the captain departs. Disconnect at the wheel. Confirm the mate takes authority and the returning guest gets the original wallet exactly once. |
| Buyer boundary | Attempt H outside the lamps, while reversing above 2 kn, and just inside at low speed. Compare the receipt on every PC. Repeat simultaneous bells with the [lag proxy](Testing.md#100-ms-and-2-link). |
| Two types of cargo | Latch one fresh four-fish box and keep one uniced fresh fish in the tub. Sell for $125 before grade loss. On a separate late run the box earns $50 cash, the tub is lost and quota credit is zero. |
| Unpaid reload | Quit the host after selling, before signing. Reopen to that receipt. Enter a zero, try an over-budget total, then sign a valid payroll. Capture cash, banked sales and every wallet. |
| Paid reload | Quit after the signature. Repeat the reconnect. Verify the receipt is read-only, balances match, no second debit occurs and the next departure advances one day. |
| Replay and closure | Interrupt day two at sea and replay from the pier. Finish day three on both sides of the target in distinct slots. Check the result stays final across another launch. |
| Six peers | Profile the reliable ledger and unreliable snapshot separately. Check packet size, clock warnings, join after a guest dropout, screen layout and readout visibility in the helm camera. |

Record Unity version, branch commit, each PC's role, day, timing, cash, wallets, signed amounts, screenshots and both logs. Prioritize any duplicate or missing credit before beginning 0.8 Danger.
