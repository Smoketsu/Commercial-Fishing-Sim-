# How many texture pixels each metre of surface gets, and how much of the texture is used.
import bpy,sys,numpy as np
n=sys.argv[1]; size=int(sys.argv[2])
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=f"/home/astra/Astra-Models/Assets/Minnow/Art/Astra/{n}/{n}.fbx")
o=next(x for x in bpy.context.scene.objects if x.type=="MESH"); bpy.context.view_layer.update(); me=o.data; me.calc_loop_triangles()
V=np.array([o.matrix_world@v.co for v in me.vertices]); U=np.array([l.uv[:] for l in me.uv_layers[0].data])
T=np.array([t.vertices[:] for t in me.loop_triangles]); L=np.array([t.loops[:] for t in me.loop_triangles])
a=np.linalg.norm(np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]),axis=1)/2
e1=U[L[:,1]]-U[L[:,0]]; e2=U[L[:,2]]-U[L[:,0]]; u=abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0])/2
print("UVSTAT area m2 %.2f, texture used %.0f%%, pixels per metre %.0f, triangles under 4 px: %.0f%%"%(a.sum(),u.sum()*100,size*np.sqrt(u.sum()/a.sum()),100*(u*size*size<4).mean()))
