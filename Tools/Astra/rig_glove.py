"""Give the finished WorkGlove finger bones, so it can grip. Free: Astra is not asked.

    python Tools/Astra/rig_glove.py WorkGlove.fbx [picture-folder]      (needs `pip install bpy`)

Rewrites the FBX with one armature: Hand (root, at the wrist), Cuff (from the wrist back along the arm), Index1-3, Middle1-3, Ring1-3,
Little1-3 and Thumb1-2. Each bone starts at its joint. The mesh, its texture layout and the textures stay the same.
Bones lie along their local Y. Turning a finger bone about its local X by a positive angle curls it into the palm.
Bones from an earlier run are replaced. Stops with an error, and leaves the file alone, when a joint loses over a third of its thickness in a fist or a rod
grip. With a picture folder it also renders the glove open, half closed, in the rod grip and as a fist.
"""
import math
import sys
from pathlib import Path

import bpy                    # first: mathutils only exists once bpy is loaded
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

# Joint centres in Blender metres from the wrist: knuckle, middle joint, end joint, tip. Left hand, palm down.
JOINTS = {
    "Index": [(-.039, -.083, 0), (-.0436, -.1214, 0), (-.0465, -.1451, 0), (-.0496, -.1707, 0)],
    "Middle": [(-.013, -.087, 0), (-.0147, -.129, 0), (-.0157, -.1549, 0), (-.0168, -.1829, 0)],
    "Ring": [(.013, -.087, 0), (.0145, -.1256, 0), (.0155, -.1495, 0), (.0165, -.1752, 0)],
    "Little": [(.039, -.083, 0), (.043, -.1159, 0), (.0454, -.1363, 0), (.0481, -.1583, 0)],
    "Thumb": [(-.036, -.032, -.010), (-.0723, -.0567, -.0198), (-.0622, -.1026, -.0294)],
}
# Per pose: curl of the three finger joints in degrees, then the directions the two thumb bones point in.
POSES = {
    "open": ((0, 0, 0), None),
    "half": ((35, 45, 28), ((-.62, -.72, -.45), (.25, -.85, -.5))),
    "rod": ((58, 74, 42), ((-.60, -.20, -.78), (.40, -.50, -.77))),
    "fist": ((78, 92, 55), ((-.65, -.30, -.70), (.55, -.40, -.73))),
}
WRIST = (.008, .034)          # metres behind the wrist: centre of the bend between Hand and Cuff, and how far it fades out on either side
SOFT = .011                   # metres before and after a joint over which the bend is spread
KEEP = 2 / 3                  # share of its thickness every joint must keep


def step(x):
    """Smooth 0 to 1 ramp over x = -1 to 1."""
    x = np.clip((x + 1) / 2, 0, 1)
    return x * x * (3 - 2 * x)


def weights(points):
    """Share of each bone in every point. points: (n, 3) metres. Returns (bone names, (n, bones) array)."""
    names, columns, near = ["Hand"], [np.zeros(len(points))], []
    for finger, joints in JOINTS.items():
        chain = np.array(joints)
        starts, ways = chain[:-1], np.diff(chain, axis=0)
        lengths = np.linalg.norm(ways, axis=1)
        ways /= lengths[:, None]
        gap, along = np.full(len(points), np.inf), np.zeros(len(points))    # distance to the finger, distance along it
        for i, (start, way, length) in enumerate(zip(starts, ways, lengths)):
            t = (points - start) @ way
            low = -1 if i == 0 else 0                        # the first bone runs on backwards into the palm
            on = np.clip(t, low, length if i < len(lengths) - 1 else 1)
            far = np.linalg.norm(points - start - on[:, None] * way, axis=1)
            closer = far < gap
            gap[closer], along[closer] = far[closer], (on + lengths[:i].sum())[closer]
        begins = np.concatenate([[0], np.cumsum(lengths)[:-1]])
        turned = [step((along - b) / SOFT) for b in begins] + [np.zeros(len(points))]
        near.append((gap, [1 - turned[0]] + [turned[i] - turned[i + 1] for i in range(len(begins))]))
        names += [f"{finger}{i + 1}" for i in range(len(begins))]
    closeness = np.array([np.maximum(gap, .001) ** -8 for gap, _ in near])   # nearest finger wins, webbing is shared
    closeness /= closeness.sum(0)
    for share, (_, parts) in zip(closeness, near):
        columns[0] = columns[0] + share * parts[0]
        columns += [share * part for part in parts[1:]]
    cuff = step((points[:, 1] - WRIST[0]) / WRIST[1])        # 0 in the hand, 1 in the cuff
    names.append("Cuff")
    columns.append(columns[0] * cuff)
    columns[0] = columns[0] * (1 - cuff)
    table = np.stack(columns, 1)
    table[table < np.sort(table, 1)[:, -4:-3]] = 0           # Unity uses at most four bones per point
    table[table < .004] = 0
    return names, table / table.sum(1, keepdims=True)


def across(way):
    """Axis a finger curls about, so that a positive turn brings it down into the palm."""
    return way.cross(Vector((0, 0, -1))).normalized()


def add_bones(glove):
    """Build the armature and tie glove to it. Returns the armature object."""
    points = np.array([v.co[:] for v in glove.data.vertices])
    names, table = weights(points)
    arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    hand = arm.data.edit_bones.new("Hand")
    hand.head, hand.tail = (0, 0, 0), (0, -.08, 0)
    hand.align_roll(Vector((0, 0, 1)))
    cuff = arm.data.edit_bones.new("Cuff")
    cuff.head, cuff.tail, cuff.parent = (0, 0, 0), (0, .08, 0), hand
    cuff.align_roll(Vector((0, 0, 1)))
    for finger, joints in JOINTS.items():
        parent = hand
        for i, (head, tail) in enumerate(zip(joints, joints[1:])):
            bone = arm.data.edit_bones.new(f"{finger}{i + 1}")
            bone.head, bone.tail, bone.parent = head, tail, parent
            way = (bone.tail - bone.head).normalized()
            bone.align_roll(across(way).cross(way))          # local X is the curling axis
            parent = bone
    bpy.ops.object.mode_set(mode="OBJECT")
    for i, name in enumerate(names):
        group = glove.vertex_groups.new(name=name)
        for v in np.flatnonzero(table[:, i]):
            group.add([int(v)], float(table[v, i]), "REPLACE")
    glove.parent = arm
    glove.modifiers.new("Rig", "ARMATURE").object = arm
    return arm


def pose(arm, name):
    """Bend the glove into one of POSES."""
    curl, thumb = POSES[name]
    for bone in arm.pose.bones:
        bone.rotation_mode, bone.rotation_quaternion = "QUATERNION", Quaternion()
        if bone.name not in ("Hand", "Cuff") and not bone.name.startswith("Thumb"):
            bone.rotation_quaternion = Quaternion((1, 0, 0), math.radians(curl[int(bone.name[-1]) - 1]))
    bpy.context.view_layer.update()
    for i, way in enumerate(thumb or ()):
        bone = arm.pose.bones[f"Thumb{i + 1}"]
        now = (bone.tail - bone.head).normalized()
        turn = now.rotation_difference(Vector(way).normalized()).to_matrix().to_4x4()
        spot = Matrix.Translation(bone.head)
        bone.matrix = spot @ turn @ spot.inverted() @ bone.matrix
        bpy.context.view_layer.update()


def thickness(glove, arm):
    """Metres of rubber through each joint, from the back of the finger to its pad. Other fingers do not count."""
    spots = np.array([v.co[:] for v in glove.data.vertices])                 # unbent
    shape = glove.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    bent = [v.co for v in shape.vertices]
    found = {}
    for finger, joints in JOINTS.items():
        for i in range(len(joints) - 1):
            bone = arm.pose.bones[f"{finger}{i + 1}"]
            own = np.linalg.norm(spots - np.array(joints[i]), axis=1) < .026
            tree = BVHTree.FromPolygons(bent, [p.vertices for p in glove.data.polygons if own[list(p.vertices)].all()])
            up = (bone.z_axis + bone.parent.z_axis).normalized() if i else bone.z_axis
            if not i:                                        # the knuckle's own bend, seen from the palm
                rest = arm.data.bones[bone.name].z_axis
                up = (bone.z_axis + rest).normalized()
            hits = [tree.ray_cast(bone.head, side) for side in (up, -up)]
            found[bone.name] = sum(hit[3] if hit[0] else 0 for hit in hits)
    return found


def shoot(glove, arm, folder):
    """Render poses.png: a row for each pose, seen from the back, the palm side and the thumb side."""
    from build import save
    scene = bpy.context.scene
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (.55, .62, .7, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = .8
    scene.world = world
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.rotation_euler = 3, (.8, .15, -.6)
    camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    camera.data.lens, camera.data.clip_start = 60, .01
    for item in (sun, camera):
        scene.collection.objects.link(item)
    scene.camera, scene.render.engine, scene.cycles.device = camera, "CYCLES", "CPU"
    scene.cycles.samples, scene.cycles.use_denoising = 16, False
    wide, tall = scene.render.resolution_x, scene.render.resolution_y = 520, 430
    scene.view_settings.view_transform = "Standard"
    rows, shot = [], folder / "view.png"
    for name in POSES:
        pose(arm, name)
        rows.append([])
        for way in ((-.35, -.7, 1), (-.2, -.7, -1), (-1, -.25, .15)):
            way = Vector(way).normalized()
            camera.location = Vector((0, -.05, -.01)) + way * .62
            camera.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = str(shot)
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(str(shot), check_existing=False)
            pixels = np.empty(wide * tall * 4, np.float32)
            image.pixels.foreach_get(pixels)
            rows[-1].append(pixels.reshape(tall, wide, 4))
            shot.unlink()
    save(np.vstack([np.hstack(row) for row in reversed(rows)]), folder / "poses.png", False)    # rows are bottom first


def load(path):
    """Open an FBX in an empty scene. Returns its mesh object, with its points in Blender metres."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(path))
    return next(o for o in bpy.data.objects if o.type == "MESH")


def shape(glove):
    """Points in world metres, texture positions and corner count, to prove that nothing moved."""
    spots = np.array([(glove.matrix_world @ v.co)[:] for v in glove.data.vertices])
    return spots, np.array([d.uv[:] for d in glove.data.uv_layers[0].data]), len(glove.data.loops)


def main():
    path = Path(sys.argv[1]).resolve()
    glove = load(path)
    before = shape(glove)
    place = glove.matrix_world.copy()
    glove.parent = None
    glove.data.transform(place)
    glove.matrix_world = Matrix()
    glove.modifiers.clear()
    glove.vertex_groups.clear()
    for old in [o for o in bpy.data.objects if o.type == "ARMATURE"]:
        bpy.data.objects.remove(old)
    arm = add_bones(glove)
    pose(arm, "open")
    rest, failed = thickness(glove, arm), []
    for name in ("rod", "fist"):
        pose(arm, name)
        kept = {bone: value / rest[bone] for bone, value in thickness(glove, arm).items()}
        print(f"{name}: thickness kept", " ".join(f"{bone} {value:.0%}" for bone, value in kept.items()))
        failed += [f"{bone} in the {name}" for bone, value in kept.items() if value < KEEP]
    if len(sys.argv) > 2:
        material = glove.data.materials[0]
        if not any(n.type == "TEX_IMAGE" for n in material.node_tree.nodes):
            from build import finish                         # the FBX only names its textures
            maps = [bpy.data.images.load(str(path.with_name(f"{path.stem}-{m}.png"))) for m in ("Colour", "Normal", "Mask")]
            for image in maps[1:]:
                image.colorspace_settings.name = "Non-Color"
            maps[2].alpha_mode = "CHANNEL_PACKED"
            finish(glove, *maps)
        folder = Path(sys.argv[2]).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        shoot(glove, arm, folder)
    if failed:
        sys.exit("Too thin when bent: " + ", ".join(failed))
    pose(arm, "open")
    bpy.ops.object.select_all(action="DESELECT")
    glove.select_set(True)
    arm.select_set(True)
    fresh = path.with_name(path.stem + "-rigged.fbx")        # replaces the original only once it checks out
    bpy.ops.export_scene.fbx(filepath=str(fresh), use_selection=True, object_types={"MESH", "ARMATURE"},
                             axis_forward="-Z", axis_up="Y", bake_space_transform=True,
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", use_tspace=True,
                             add_leaf_bones=False, bake_anim=False)
    again = load(fresh)
    after = shape(again)
    bones = {b.name for o in bpy.data.objects if o.type == "ARMATURE" for b in o.data.bones}
    wanted = {"Hand", "Cuff"} | {f"{f}{i + 1}" for f, joints in JOINTS.items() for i in range(len(joints) - 1)}
    most = max(len([g for g in v.groups if g.weight > 0]) for v in again.data.vertices)
    assert bones == wanted, f"bone names changed: {bones ^ wanted}"
    assert most <= 4, f"{most} bones on one point"
    assert before[2] == after[2] and before[0].shape == after[0].shape, "the mesh changed"
    assert np.abs(before[0] - after[0]).max() < 1e-5, "points moved"
    assert np.abs(before[1] - after[1]).max() < 1e-5, "the texture layout moved"
    fresh.replace(path)
    print("Rigged:", len(bones), "bones, at most", most, "per point, mesh and texture layout unchanged")


if __name__ == "__main__":
    main()
