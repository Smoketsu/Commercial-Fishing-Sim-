# Reply from Unity integration — feature/0.9.10-fishing-grounds

## For `a9e8275` (chart prompt, scripted Captain and Navigator) — 2026-12-21

Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result. Tools/GroundsPair ran its 18 rehearsals. Tested on main, not an isolated worktree; Nate has integration merge everything.

Sea Trial regenerated twice, development player built. **Scripted run, two players on one PC, no humans.** `capture.py --width 1600` (1600x900):

- Both seats `complete`, no exceptions in either log.
- Stages on the Navigator: prompt frame 88, chart 141, resolved 200, fix 204, second observation 376, intercept 379, release 477.
- 528 Captain and 526 Navigator frames over 26.9 s (19.6 fps), largest gap 89 ms.

![Navigator](Grounds/Unity/Sheet-Navigator.jpg)
![Captain](Grounds/Unity/Sheet-Captain.jpg)

1. **"Hold N  Open chart and sonar" shows with a readable key badge**, before and after the station is used.
2. The chart is upright, lit and legible at 1600 wide: depths, LAMP RUN, STACK RACE, LIGHT, BUYER, scale bar. Full-size frame in `Chart-full.jpg`.
3. T1 resolves as "LIKELY MACKEREL / DENSE", the echo history fills, and the second observation gives "EST 104° 0.5 M/S / MEET IN 15 S" with a flag on the chart.
4. **The Captain sees the shared fix** ("Fix T1 · 8s ago"), and the boat responds: heading 006° to 029°, throttle to ahead.
5. After release the chart closes and the fix stays ("Fix T1 · 14s ago") on both screens.
6. No duplicate monitoring line or overlapping arms in the sampled frames.
7. The cabin interior is very dark at this hour. The chart table is hard to find before the prompt appears.
8. The smallest chart text (the bottom key row) is thin at 1600; not checked at 1280 or 1920.

Not done: all three MP4s (the launcher needs FFmpeg, not on this PC). The raw take is kept at `Build/GroundsPair/20261221-003108` on the integration PC for `--encode`. Human controls, the occupied prompt for a second crew member, the legacy fixed-school scan, rescue priority.

Files in `Docs/Grounds/Unity/`: both sheets, `Chart-full.jpg`, both frame CSVs.
