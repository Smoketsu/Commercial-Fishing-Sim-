# shark.py: is the tail a separate, untilted child, and does the skin stay closed when it swings 25 degrees each way?
import bpy, sys, math
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath="/home/astra/Astra-Models/Assets/Minnow/Art/Astra/Porbeagle/Porbeagle.fbx")
for o in bpy.data.objects: print("P",o.name,o.type,"parent",o.parent and o.parent.name,"at",[round(v,4) for v in o.matrix_world.translation],"own turn",[round(math.degrees(v),3) for v in o.matrix_local.to_euler()],"tris",sum(len(p.vertices)-2 for p in o.data.polygons) if o.type=="MESH" else 0)
B=bpy.data.objects["Porbeagle"]; T=bpy.data.objects["Tail"]; assert T.parent==B
def world(o,M=Matrix()): return [M@o.matrix_world@v.co for v in o.data.vertices]
bv=world(B); tv=world(T); al=bv+tv; print("P bounds",[(round(min(v[i] for v in al),3),round(max(v[i] for v in al),3)) for i in range(3)])
print("P body y",round(min(v.y for v in bv),3),round(max(v.y for v in bv),3),"tail y",round(min(v.y for v in tv),3),round(max(v.y for v in tv),3))
pivot=T.matrix_world.translation; bf=[tuple(p.vertices) for p in B.data.polygons]; tf=[tuple(p.vertices) for p in T.data.polygons]
btree=BVHTree.FromPolygons(bv,bf)
back=max(v.y for v in bv)
def gaps(deg,shift=0.0):
    M=Matrix.Translation(pivot+Vector((0,shift,0)))@Matrix.Rotation(math.radians(deg),4,"Z")@Matrix.Translation(-pivot); t=BVHTree.FromPolygons(world(T,M),tf)
    hole=0; n=0
    # Rays from all round towards the middle line just behind the hinge and up to the body's end: one that meets nothing sees through a gap.
    for k in range(48):
        a=2*math.pi*k/48; d=Vector((math.cos(a),0,math.sin(a)))
        for s in range(21):
            y=back-0.05+0.1*s/20; mid=Vector((pivot.x,y,pivot.z)); o=mid+d*1.5; n+=1
            if not btree.ray_cast(o,-d,1.5)[0] and not t.ray_cast(o,-d,1.5)[0]: hole+=1
    return hole,n,len(btree.overlap(t))
for deg in(-25,-12,0,12,25): print("P swing",deg,"open rays, rays, crossings",gaps(deg))
print("P control, tail pulled 12 cm back",gaps(0,.2))
