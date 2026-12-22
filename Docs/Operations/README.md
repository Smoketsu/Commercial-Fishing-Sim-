# Unity multiplayer trial • 1.9

Start with [the commercial ledger handoff](Minnow-1.9-Commercial-Ledger.md). Use a separate checkout of `integration/1.9-commercial-operations` on both machines. The trial uses `MINNOW_COMMERCIAL` on both builds, protocol 23 (raised by the [Tin Minnow longline kit](../Longline/TinMinnow-Kit.md) and [net](../TinMinnow-Net.md)) and a separate Payday-Commercial slot. Enable `MINNOW_OPS_TRACE` to compare host and guest. The default build still uses protocol 17. Keep main and existing profiles separate.

The handoff's bundle imports apply only to the offline package. For this GitHub branch use a full clone with the feature histories available. From the repository root, run `python Tools/Operations/ledger-check.py` and `dotnet run -c Release --project Tools/Checks`. For the archived economic run use [the daily records instructions](Days/README.md). The 17 segments reconstruct the exact original archive.

## What this study does and does not test

`Tools/Operations` is an archived study. It runs the current buyer and ledger code from `Assets/Minnow/Core` against pinned older copies of the marine, processing, longline and Bell Bank rules, so the published results can be reproduced. A pass says nothing about the current marine or processing rules. Use `Tools/Marine` and `Tools/Processing` for those.

## Commit cross-reference

GitHub assigned new commit IDs on upload. The following commits have the same source content as their local counterparts. The final packaging commit adds the segmented daily records, these notes and the restore script.

| Local bundle | GitHub | Scope |
|---|---|---|
| `f8f55ff` | `0dad3c4` | Retain first-air age across throws and recover unpaid manifest authority |
| `be59f1a` | `223164e` | Exercise commercial cargo, power, species, settlement and matched crew economics |
| `be730d1` | `4170cd9` | Add shared commercial custody, CFY5 trial checkpoints and recoverable company transactions |
| `c1ce5b0` | `4e82773` | Connect the private Unity trial to the buyer, order desk, load and redacted reports |
| `405de40` | `ab416c2` | Settle actual marine trial catches through Payday for every crew size and verify buyer prices |
| `fe8106c` | `73d4ae3` | Document CFY5 trial setup, replay evidence and Unity acceptance checks |
