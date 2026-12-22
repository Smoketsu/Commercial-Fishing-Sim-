"""Check the crew mesh and skeleton for all looks: python Tools/Crew/test_crew.py"""
import sys
from pathlib import Path

import bpy
from mathutils import Vector as V

sys.path.insert(0, str(Path(__file__).parent))
import crew
import look

for name, style in crew.LOOKS.items():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, body = crew.build(style)
    bones = rig.data.bones
    for v in body.data.vertices:                             # every point follows one to four bones, shares adding to 1
        assert 1 <= len(v.groups) <= 4, (name, v.index, len(v.groups))
        assert abs(sum(g.weight for g in v.groups) - 1) < 1e-4, (name, v.index)
    for b in bones:                                          # left and right match
        if b.name.endswith(".L"):
            other = bones[b.name[:-1] + "R"]
            assert (V((-b.head_local.x, *b.head_local.yz)) - other.head_local).length < 1e-5, b.name
    low = min(v.co.z for v in body.data.vertices)            # soles stand on the deck
    top = max(v.co.z for v in body.data.vertices)            # peak of the hood
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    assert abs(low) < .001 and tris < 6000, (name, low, tris)
    rest = {b.name: b.length for b in bones}
    look.stand(rig)
    high = bones["arm.L"].head_local.z                       # shoulder height
    miss = [look.hold(rig, style, s, (x, -.36, high - .18), (0, -.6, .7), (x * 4, .2, .5), .0165, 70, (x * 9, .4, -.7))
            for s, x in (("L", .1), ("R", -.1))]
    assert max(miss) < .001, (name, miss)                    # hands meet a rod in front of the chest
    for b in rig.pose.bones:                                 # posing bends joints and never stretches a bone
        assert abs((b.tail - b.head).length - rest[b.name]) < 1e-4, b.name
    print(f"{name}: {tris} triangles, {len(bones)} bones, eyes {bones['eye.L'].head_local.z:.2f} m, top {top:.2f} m, "
          f"arm {bones['arm.L'].length + bones['forearm.L'].length:.3f} m")

for slot, items in crew.WARDROBE.items():                    # every piece builds on every shape, alone and closed
    for item in items:
        for name, style in crew.LOOKS.items():
            for part in crew.pieces({**style, slot: item}).values():
                assert part.points and all(sum(w.values()) > .99 and max(f) < len(part.points) for w, f in zip(part.weights, part.faces)), (slot, item)
print("PASS")
