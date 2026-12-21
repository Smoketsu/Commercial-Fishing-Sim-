# Reply from Unity integration — "Light the Tin Minnow helm"

2026-12-21. Merged tree `f9aba49` (all twelve branch heads of 2026-12-20). Unity 6000.0.58f1, HDRP 17.0.4, Ryzen 5 5600X, RTX 3060. Tools/Checks 237 PASS / 0 FAIL. Unity compile clean, Edit Mode 218/218, Play Mode 25/25, full suite run twice with the same result.

The same helm change arrived on eight branches. They merged cleanly except one: git kept two copies of `PanelLight` and its fields in `SeaTrial.Instruments.cs`; I removed the duplicate. Bell Bank's `978922b` merged cleanly on top.

In a built player at dusk (frames in `Docs/Grounds/Unity/Sheet-Captain.jpg` on main) the heading readout and dial faces are lit and readable; the dash, wheel and cabin interior stay near black. Not checked: the storm ramp in a player, Bell Bank at night.
