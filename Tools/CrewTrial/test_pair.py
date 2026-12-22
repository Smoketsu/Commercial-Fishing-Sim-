"""Check that pair.py accepts good reports and refuses bad ones. Run: python Tools/CrewTrial/test_pair.py"""
from pair import CASES, compare

# What both windows should report for each case, then what only the host adds.
BOTH = {"result": "complete", "protocol": "17", "loss": "None", "deposited": "0", "gross": "0",
        "cash": "200", "wallets": "0/0", "living": "2", "iced": "0"}
HOST = {"left": "0", "back": "0", "ended": "0", "all-dead": "0", "exposed": "0"}
GOOD = {  # case: (changes in both, changes in the host, changes in the guest)
    "rejoin": ({"stage": "Sailing", "living": "1"}, {"left": "2000", "back": "3100"}, {"rejoined": "Sailing"}),
    "absent": ({"stage": "Settlement", "loss": "Wipe"}, {"left": "2000", "ended": "5000"}, {}),
    "last": ({"stage": "Settlement", "loss": "Wipe"}, {"ended": "4000", "exposed": "1749"}, {}),
    "hold": ({"stage": "Sailing", "iced": "1"},
             {"held-when-lost": "True", "fish-aboard": "1", "caught": "1", "fish-aboard-after": "0"},
             {"rejoined": "Sailing", "hands-on-return": "-1"}),
    "sale": ({"stage": "Paid", "deposited": "1", "gross": "25", "wallets": "10/15"}, {"caught": "1"},
             {"rejoined": "Paid", "sold-for": "25"}),
    "harbor": ({"stage": "Sailing", "walking": "True", "ashore": "True", "mate-ashore": "True", "new-boat": "True", "aboard": "True"},
               {"stragglers": "True"}, {"correction": "0.004"}),
}
# case, window, name, wrong value. Each must turn a pass into a failure.
BAD = [("rejoin", 0, "ended", "2001"), ("rejoin", 0, "back", "5200"), ("absent", 0, "ended", "2001"),
       ("absent", 0, "ended", "6000"), ("last", 0, "all-dead", "3000"), ("last", 0, "exposed", "900"),
       ("hold", 0, "fish-aboard", "2"), ("hold", 1, "hands-on-return", "3"), ("hold", 1, "iced", "0"),
       ("sale", 1, "cash", "185"), ("sale", 0, "wallets", "20/30"), ("sale", 1, "result", "failed: no sale"),
       ("sale", 1, "rejoined", "Settlement"),
       ("harbor", 1, "aboard", "False"), ("harbor", 0, "mate-ashore", "False"), ("harbor", 1, "correction", "0.6")]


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
print(f"PASS {len(CASES)} good runs accepted, {len(BAD)} bad runs refused")
