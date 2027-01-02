"""The hazard stripes on a gate of the Blue Heron's fish lift, for signs.py. HeronFit hangs one on each of the two gates, which move.

Height 0 is the gate's own middle. Everything else as in heron_lift_signs.py.
"""
import os, runpy
lift = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "heron_lift_signs.py"))
ROOMS, SHEET = [], 512
SIGNS = [lift["stripes"](1.23, 0, 8.67, .72, .051, 12)]
