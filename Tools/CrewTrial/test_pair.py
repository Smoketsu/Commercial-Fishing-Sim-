"""Check that pair.py accepts good reports and refuses bad ones. Run: python Tools/CrewTrial/test_pair.py"""
from pair import CASES, compare

# What both windows should report for each case, then what only the host adds.
BOTH = {"result": "complete", "protocol": "17", "loss": "None", "deposited": "0", "gross": "0",
        "cash": "200", "wallets": "0/0", "living": "2", "iced": "0"}
HOST = {"left": "0", "back": "0", "ended": "0"}
GOOD = {  # case: (changes in both, changes in the host, changes in the guest)
    "overboard": ({"stage": "Sailing", "swam": "35"}, {}, {}),
    "hold": ({"stage": "Sailing", "iced": "1"},
             {"held-when-lost": "True", "fish-aboard": "1", "caught": "1", "fish-aboard-after": "0"},
             {"rejoined": "Sailing", "hands-on-return": "-1"}),
    "sale": ({"stage": "Paid", "deposited": "1", "gross": "25", "wallets": "10/15"}, {"caught": "1"},
             {"rejoined": "Paid", "sold-for": "25"}),
    "harbor": ({"stage": "Sailing", "walking": "True", "ashore": "True", "mate-ashore": "True", "new-boat": "True", "aboard": "True"},
               {"stragglers": "True"}, {"correction": "0.004"}),
    "campaign": ({"stage": "Cleared", "day-1-1": "Paid gross 600", "reopened": "Cleared period 2 cash 900"},
                 {"same-books": "True", "filled-1-1": "True", "sail-GullInlet-TinMinnow-out": "arrived in 60 s, 0 stops for land",
                  "fished-GullInlet-Rods": "booked in 200 s"}, {"rejoined": "Sailing"}),
}
# case, window, name, wrong value. Each must turn a pass into a failure.
BAD = [("overboard", 0, "ended", "2001"), ("overboard", 1, "living", "1"), ("overboard", 1, "swam", "50"),
       ("hold", 0, "fish-aboard", "2"), ("hold", 1, "hands-on-return", "3"), ("hold", 1, "iced", "0"),
       ("sale", 1, "cash", "185"), ("sale", 0, "wallets", "20/30"), ("sale", 1, "result", "failed: no sale"),
       ("sale", 1, "rejoined", "Settlement"),
       ("harbor", 1, "aboard", "False"), ("harbor", 0, "mate-ashore", "False"), ("harbor", 1, "correction", "0.6"),
       ("campaign", 1, "day-1-1", "Paid gross 575"), ("campaign", 0, "day-1-2", "Paid gross 600"), ("campaign", 0, "same-books", "False"),
       ("campaign", 1, "reopened", "Cleared period 2 cash 0"), ("campaign", 0, "filled-1-1", "False"), ("campaign", 0, "trouble-1-1", "late True None"),
       ("campaign", 0, "sail-GullInlet-TinMinnow-out", "FAILED at 10 20 in 600 s"), ("campaign", 0, "fished-GullInlet-Rods", "LOST in 90 s")]


def reports(case):
    both, host, guest = GOOD[case]
    return [{**BOTH, **HOST, **both, **host}, {**BOTH, **both, **guest}]


for name in CASES:
    assert compare(name, *reports(name)) == [], (name, compare(name, *reports(name)))
    assert compare(name, {}, {}), name
for name, window, key, value in BAD:
    seen = reports(name)
    seen[window][key] = value
    assert compare(name, *seen), (name, key, value)
host, guest = reports("campaign")
del guest["rejoined"]  # Only the first guest leaves and comes back.
assert compare("campaign", host, guest) and not compare("campaign", host, guest, True)
print(f"PASS {len(CASES)} good runs accepted, {len(BAD)} bad runs refused")
