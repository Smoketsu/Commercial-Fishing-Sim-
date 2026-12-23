# 0.9.1 · Foundation stabilization

**Unity agent — start with the two-PC run below.** This branch builds on [0.9 main](https://github.com/Smoketsu/Commercial-Fishing-Sim-/commit/f52de2779482d739ddcf4f4bbf748e29b5e16148). Use the same binary on every machine. Protocol 15 and save format CFY4 are unchanged. Preserve local edits, back up the Payday directory and use disposable companies. No quota, price, XP curve or talent tuning.

## Unity work still open

1. Follow [the upgrade instructions](../README.md#first-launch-on-windows). Update Assets/Minnow in the Unity 6000.0 LTS HDRP project and run **Minnow → 1 Generate and open Sea Trial**. Resolve compile errors, including any NGO code generation failures, before testing. Record the exact patch and branch SHA.
2. Run Edit Mode (73 core cases) and Play Mode (five smoke tests). Save both XML reports and the Editor log. The new `RestoreUnsignedFloodAndBuyCoat` uses a temporary slot. It starts a host, seeds a real unsigned receipt with an absent captain, restarts, reclaims authority, submits payroll twice, buys a coat and restarts again. Expect one receipt, $125 treasury and $0 host wallet with the coat equipped. It calls the host handler directly. Test the UI and actual guest RPCs separately.
3. Build once via **Minnow → 2**. Confirm the host and one guest can connect normally. Repeat through [the lag proxy](Testing.md#100-ms-and-2-link), targeting 100 ms measured RTT and 2% loss each way. Keep a copy of each Player.log before relaunching. Check F3 corrections and dropped or oversized message warnings, particularly with six mics.
4. Use [Full Loop controls](FullLoop.md#controls-for-this-pass) to run one uninterrupted three-day company with a guest captain. Then repeat with four and six players. Budget 60–90 minutes per run. Keep results from failures. Use a fresh slot when restarting a completed company.

| Day | Exercise | Expected |
| --- | --- | --- |
| 1 | Select jobs, sail out, work a school, return, tie up, hold H, review and sign. Pay one player at least $75. Buy the coat. | First sales count once, the wallet pays, and the wearer is back on deck after 30 seconds in the water on day two. |
| 2 | Let an unpumped leak sink the boat. Disconnect the guest captain during the tug shot. Rejoin with the same guest profile during the tow. | Returning guests see the current shot or the settled desk. One loss, no sale, earlier credit retained. An eligible mate or the host can sign. Confirm the returning captain needs reappointment. |
| 3 | Reappoint the guest, depart, catch and sell. Compare all receipts and wallets before and after relaunch. | Exactly three days. Cleared or failed matches eligible sales. A failed company resets run training and gear while retaining best levels. |

For a shorter reproduction use a separate practice session for the visuals. F2/F4/F5 cannot verify persisted company outcomes. Repeat the company recovery with host skip, a guest missing the end of the tow and a host reload before signature. Compare both screens. No actions should be available against mismatched revisions.

### Specific regressions

- Repeat pickup, fall, ring attachment, haul and reboarding 20 times per crew size on a moving boat. Rotate swimmers. Record [TrialLog.csv](TrialLog.csv), adding four-player rows as needed. Fail on a stranded player, duplicate owner, inconsistent rescue, unintended slide or forced respawn. Repeat the ladder approach without the ring.
- Suppress guest packets for four seconds while remaining connected, then walk and jump once. Acknowledgements must resume. Verify an earlier jump is never replayed.
- Hold N from two nearby players. Have the higher slot start first. At the chart and engine only the operator gets monitoring time. Check the other player's occupied label. Disconnect the navigator at 100% contact. A new occupant must resolve a contact again. Confirm clearing an intake also starts fresh after an operator change.
- Save a paid day with a guest captain and mate. Reload without the mate and depart. Bring that mate back at settlement, then disconnect the captain. Only someone on that day's manifest can sign.
- Try proximity near and beyond 18 m, V near the same listener, ghost radio, mute, focus changes, unplug, reconnect and all six players talking. Listen for echo, cutouts and queued proximity overriding radio. Voice remains opt-in. Verify no transmission in the F1 menu or while the voice settings are open. Voice works at the pier, see [crew voice](Voice.md).
- Filter host Editor.log or development Player.log for `[Minnow QA]` after each committed sale or loss. Divide ticks by 50 for seconds. First fish tick zero means none landed. Engine time counts station occupancy. Work seconds use the XP activity rules. Ghost seconds count local simulation time while connected. The maximum continuous quiet period excludes time in harbor and breaks across disconnects. `reviewIdle=True` flags at least 120 seconds without counted work. Ask whether the player was waiting, planning, or coordinating on voice. Record role changes, first ghost feedback and whether the crew wanted another day.

Return the revision, Unity patch, build outcome, test XML, QA lines and live trial rows. For failures include the first bad tick, reproduction, both views and a private copy of the save. Keep profiles and saves out of Git. Fix and rerun failing cases before calling the foundation stable.

## What ran outside Unity

Reproduce from the repository root with .NET 8 and Python 3.

```sh
dotnet run -c Release --project Tools/Checks
dotnet run -c Release --project Tools/Economy
python3 Tools/Checks/udp_soak.py
```

- All 73 portable scenarios passed. Four new cases failed against 0.9 first. A move beyond the receive window permanently stopped input, two contenders could earn time on one station, a recycled slot inherited a resolved chart and an absent mate could inherit payroll. The receive allowance now grows with silent host ticks. Each host step still consumes at most one move. The voice queue also checks sequence before resetting a route so stale packets cannot erase newer speech.
- The scripted 10-minute movement link peaked at 0.107 m correction and ended at 0.0000 m error. The additional moving rescue test used prepared positions, 50 ms per leg and 2% random loss. Each of two, four and six crew completed 20 cycles. The slowest cycle was 7.44 seconds. This checks the core with a prescribed hull and replicated observations.
- 180 recovery timelines passed, including 90 mid-tow joins. Thirty bell wins and thirty tow wins produced sixty single payrolls. The all-sales loop passed at every size. The separate 40,000-contract baseline matched [the original CSV](Payday-Economy.csv) byte for byte.
- The new storm bench runs three days per crew size with prepared hull and fresh catches, real duty, heat and flood ticks, guest command, purchases, a failed settlement write, retry, mid-tow captain replacement, public report ordering and disk checks. Each first payroll is $125 per player. Two $600 sales and one total loss give the following expected outcomes. These are controlled inputs, so they cannot estimate human win rates.

| Crew | Target | Banked | Treasury | Q1 outcome |
| ---: | ---: | ---: | ---: | --- |
| 2 | $840 | $1,200 | $1,150 | Cleared |
| 3 | $1,020 | $1,200 | $1,025 | Cleared |
| 4 | $1,200 | $1,200 | $900 | Cleared |
| 5 | $1,380 | $1,200 | $775 | $180 short |
| 6 | $1,560 | $1,200 | $650 | $360 short |

### Local UDP measurements

Each 30-second run used one actual loopback lag proxy per guest with 50 ms added per direction and 2% independent loss. The load uses 72-byte inputs at 50 Hz, 1,208-byte snapshots at 25 Hz and 320-byte dummy audio frames for simultaneous speech. Echo probes measure RTT. Counts below show received / sent datagrams.

| Crew | Median RTT | p95 | Input | World | Voice |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 101.67 ms | 103.14 ms | 1,474 / 1,500 | 733 / 748 | 2,936 / 2,997 |
| 4 | 101.96 ms | 104.73 ms | 4,411 / 4,500 | 2,199 / 2,244 | 17,621 / 17,973 |
| 6 | 101.93 ms | 104.28 ms | 7,364 / 7,500 | 3,655 / 3,740 | 44,038 / 44,925 |

The socket test omits Unity transport headers, batching, serialization, routing logic and microphone capture. A separate .NET Standard 2.1 compatibility compile of runtime and tests passed with older Unity references, two temporary Rigidbody API substitutions and stand-ins for the missing packages and test APIs. Unity Editor, Windows, real NGO sessions, audio quality, HDRP performance and human downtime remain unverified.
