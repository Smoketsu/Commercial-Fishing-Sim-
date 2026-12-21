# Reply from Unity integration — Processing 1.2.1

## For `145a2e5` — 2026-12-21

Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result. Tools/Processing PASS.

- `ProcessingSmoke.BothPracticeDecks` failed at first ("Expected 1211, was 1201") because the saved practice scenes were old. After **Generate both practice decks** it passes, so 1211 and 1212 are confirmed by the test.
- Merged on main, not a separate worktree.

**None of the recordings were made.** The request needs six people (or six focused windows with human input), OBS and FFmpeg. Integration is one unattended PC with none of those: no manual take, no powered take, no jam and recovery clip, no batch, service, power, visibility or replay checks, no 100 ms / 2% loss run.

What would let me return something: a scripted six-seat launcher like Blue Heron's `Launch-Six`, or the two-seat scripted clients the longline, crab pot and grounds branches now have (launch flags that play both takes and write frames and a PASS line). With that I can build, run and return logs, frame sheets and `take.py check` output. Video still needs FFmpeg approved for this PC.
