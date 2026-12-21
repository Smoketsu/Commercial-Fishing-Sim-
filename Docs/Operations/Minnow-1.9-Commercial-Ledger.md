# Shared commercial inventory and transactions

**Ready for a private Unity trial. Keep live progression off.** This update supersedes the inventory and transaction prototype sections of the first 1.9 readiness review. The current game path uses Minnow.Core and Payday. The .ops19 journal remains an independent regression fixture.

## Scope and results

The isolated branch is `integration/1.9-commercial-operations`. The full bundle requires base `13275557ba6375d1f417c2629348cac3f6715a17`. The previous trial ended at `be59f1a`. The new core and regression commit is `be730d1`, Unity integration is `c1ce5b0`, and matched gear tests are `405de40`. No remote branch changed.

| Trial | Result |
|---|---|
| Shared inventory | Atomic admission, duplicate sample rejection, slot pressure, active tub, preparation, ice, bait and loss. Six and twelve slots used in company tests. Twenty slots tested separately. |
| Buyer and payroll | Existing bell, deadline, sinking, settlement, signer, wage and award paths. Guest captain, zero wage, failed writes, reload, late tow, deadline flood and replay passed. |
| Equipment | Net, Heron, rack and icer purchase ledger. Fit rejection, unauthorized request, altered price, concurrent writer and stale revision tested. |
| Checkpoints | CFY2, CFY3 and CFY4 synthetic copies passed CFY5 conversion. No original profile was used. Second writer, damaged copy and lost acknowledgement covered. |
| Compilation | Core and scenario tests compiled separately against .NET Standard 2.1. Both runtime define sets passed C# 9 syntax parsing. No Unity assembly compile, player build, scene or live network run was available. |
| Economy | 60 price rows match. Reproduced 170,000 contracts and 510,000 days. Eight outputs, including the daily gzip, matched the prior files byte for byte. The economic study still models travel and human handling. |

### Matched game logic

Each scenario ran for 2, 3, 4, 5 and 6 seats, giving 30 sales. The earlier contracts were funded by scripted boxes, with a scripted safe berth. The measured trip uses the 1.8 practice stock, actual receiver and net or hauler. The buyer records a single sale. The practice receiver relinquishes the items and cannot sell them. The test reloads the unpaid checkpoint, rejoins seats, signs a $1 test wage for one seat and $0 for the others, and compares the public report to the saved balance. The test wages are inputs only.

| Return | Sale on time |
|---|---:|
| 12 herring, net closed | $450 |
| 7 herring, gap escape | $263 |
| 7 herring, under-net escape | $263 |
| 4 cod and 2 halibut, end A | $270 |
| Same six, end B with a blocked table and rejoin | $270 |
| End B with one cod used for bait | $230 |

Seven herring are one $150 box and one $112.50 box. The buyer rounds the second to $113. Freshness remains keyed to first air. Ice fixes the grade. The buyer applies the tow discount before rounding each secured batch. Tow credit stays zero, loose cargo is lost and a disaster overrides a deadline tow.

## Host integration

1. Create one Payday per company. In a trial build the host opens a separate CFY5 slot. Existing protocol 17 and CFY4 remain the default. Never point the trial at the ordinary Payday directory.
2. At departure bind the host gear adapter to that company, its new generation and its Watch. Recreate the adapter after departure, replay or a change of host. Resolve the existing stock reservation on that Watch once. Submit only committed samples. Client intent must pass the gear owner's reach, current lease, timing, safety and stock checks before this boundary.
3. Call `SeaTrial.CommitLanding(generation, expectedLandingRevision, changes)` on the server, between host ticks when the two clocks agree. Use the current `LandingRevision` when issuing a new operation. A refused operation leaves the sender in control. Avoid retrying with a newly invented lot or sample. Retire the source owner immediately on acceptance. The practice handoff is demonstrated in `CompanyVoyage.cs`. No fish, value, catch mask or installation permission travels from a guest in the order command.
4. A batch is keyed by lot and item offset. The stock identity is school and sample. Use the same identity for each change of custody. Submit a complete sealed box together, using zero-based contiguous commercial slots. A partial box is final. Unsealed commercial tub uses slot −1. Rod boxes remain in their original six-pad representation. Rod and commercial cargo share capacity and settlement. Never submit the same rod catch on both paths. Pollock remains unpriced and is refused at commercial intake.
5. The on-board report gives count, mass, revision and sale batches. Host checkpoints retain item evidence after sale. Guest reports omit profile keys, private commit tokens and sample identities. The largest measured guest report was 1,569 bytes. Measure reliable fragmentation and roster churn in Unity.
6. Purchase approval checks signer, quote, revision, generation, cash, prerequisites, ownership and host fitting. Bind `SeaTrial.CanInstall` to the real hull fit validator. The optional simulated fitting flag exercises ledger ownership in an isolated trial only. No physical deck model changes. A real validator takes precedence. After commit, fitters must derive installed state from the saved orders, including on reload.
7. CFY5 replays signed receipts and ordered debits to check every opening. Equipment changes cash only. The next contract archives completed days and resets credit on signing. A failed save freezes the pending intent. An acknowledgement lost after atomic replacement is recognized by the same private commit ID. A different writer cannot reuse that success. An interrupted sailing day replays with its original seed and target, without its transient cargo. Q3 ends the trial.

## Reproduce and test

Unzip the package. Run from the extracted folder with the .NET 8 SDK and Python 3.10 or newer. The portable source includes pinned dependencies.

```sh
python Portable/Tools/Operations/ledger-check.py
dotnet run -c Release --project Portable/Tools/Checks
python Portable/Tools/Operations/reproduce.py
```

The first command runs the matched buyer checks. The second includes HoldLimits, CommercialTrip and UnpaidGuestReturn. The third repeats the whole economic study. Evidence is in Portable/Docs/Operations/Evidence/CFY5. The earlier readiness and historical logs predate this change.

In a disposable repository clone with the base commit, place the extracted bundle one directory above the clone. These commands leave the current checkout intact.

```sh
git bundle verify ../Commercial.bundle
git fetch ../Commercial.bundle refs/heads/integration/1.9-commercial-operations:refs/heads/review/commercial-ledger
git worktree add ../commercial-trial review/commercial-ledger
```

An alternative is `Game-only.patch` against the same base. It includes the two earlier 1.9 game fixes. Use one import method. For a trial starting with a disposable legacy checkpoint, the following command requires an unused destination in an existing folder.

```sh
dotnet run -c Release --project Portable/Tools/Operations -- trial-copy copied-company.bin company-review.bin
```

### Unity owner checklist

- Use matching builds with `MINNOW_COMMERCIAL` for protocol 20 (19 before the Tin Minnow longline kit) and optionally `MINNOW_OPS_TRACE`. Use a new slot or place the disposable CFY5 copy in `Application.persistentDataPath/Payday-Commercial/company-review.bin` and select review. Resume with the original host profile on the test machine. Verify ordinary builds still use protocol 17 and reject trial slots.
- Run Edit Mode and Play Mode, reopen the generated scene, then connect two PCs. Test rejected mixed versions and host-only landing. Enable **Host simulated fittings in this trial slot** only for ledger testing. Confirm the desk is locked without a fitter or the simulation flag. Transfer captaincy, double-confirm the same order, disconnect the guest captain, and verify one debit on both clients and disk.
- Use the current gear owner's adapter to repeat the six returns above. Observe the hold HUD, mooring and final quote. Delay reports relative to world snapshots, reconnect during a transfer and reopen an unpaid settlement. Check for one sale, one XP award and one wage per seat. Compare host and guest traces at 100 ms round trip and 2% loss.
- Run two-, four- and six-player physical checks. The trial applies commercial mass once on Minnow pads or a centerline fallback. B3 load placement and the rack versus sorter clearance remain unverified. The existing scene still needs real gear, geography and fitting providers. No placeholder equipment should be treated as a physical installation.
- To roll back, return to the previous build without the trial define and retain the separate files for diagnosis. Never replace an original company with the trial copy. No merge or publication has been authorized.
