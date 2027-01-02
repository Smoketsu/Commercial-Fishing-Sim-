using System.Collections.Generic;
using UnityEngine;
using Bone=Minnow.Heron.HeronCrane.Bone;

namespace Minnow.Heron
{
    // Bends the detailed model of the Blue Heron's crane, which is one mesh, the way HeronCrane says. Only draws.
    // Each of its meshes, near, far and shadow, gets the same skeleton: one bone for each stiff part.
    sealed class CraneView
    {
        readonly HeronCrane crane;               // Where everything is.
        readonly Transform[] bones=new Transform[HeronCrane.Bones]; // By HeronCrane.Bone, in model metres. Empty without a model that the game may read, and then the crane stands still.
        readonly Transform hold;                 // Their parent.
        readonly Transform[] beams=new Transform[2]; // The thick and the thin half of the beam that slides out of the outer boom.
        readonly Transform[] collars=new Transform[2]; // The steel collar that each of those halves slides out of.
        readonly Transform[] rams=new Transform[2]; // The cylinder on top that pushes the beam out, and the bright rod that comes out of it.
        readonly List<Object> made=new List<Object>(); // Meshes to destroy with the view.

        public bool Moves {get;}                 // It has its bones, and the cable to the mast is not in the mast's model any more.

        // deck: the boat model, with the detailed models that HeronFit put there. paint: colour of the beam. steel: bare metal, for the rod that pushes it.
        public CraneView(HeronCrane crane,Transform deck,Material paint,Material steel)
        {
            this.crane=crane;hold=NetRigView.Group(deck,"Moving crane",Vector3.zero);
            var model=deck.Find("HeronGantry");  // Null in an older scene, or on the plain boat.
            if(!model)return;
            var skins=new Dictionary<Renderer,Renderer>(); // The bent renderer for each stiff one.
            foreach(var part in model.GetComponentsInChildren<MeshFilter>(true))
            {
                if(!part.sharedMesh || !part.sharedMesh.isReadable){Debug.LogWarning("The crane stands still: import "+part.name+" again with Read/Write on.");return;}
                if(!bones[0])for(int i=0;i<bones.Length;i++)bones[i]=NetRigView.Group(hold,((Bone)i).ToString(),Vector3.zero);
                var old=part.GetComponent<MeshRenderer>();
                skins[old]=Skin(model,part,old);
            }
            foreach(var levels in model.GetComponentsInChildren<LODGroup>(true))
            {
                var lods=levels.GetLODs();
                foreach(var lod in lods)for(int i=0;i<lod.renderers.Length;i++)if(lod.renderers[i] && skins.TryGetValue(lod.renderers[i],out var skin))lod.renderers[i]=skin;
                levels.SetLODs(lods);
            }
            foreach(var old in skins.Keys)old.enabled=false;
            for(int i=0;i<2;i++)
            {
                beams[i]=NetRigView.Part(hold,PrimitiveType.Cube,paint,Vector3.zero,Vector3.one);
                collars[i]=NetRigView.Part(hold,PrimitiveType.Cube,paint,Vector3.zero,new Vector3(.39f-.05f*i,.27f-.05f*i,.1f));
                rams[i]=NetRigView.Part(hold,PrimitiveType.Cylinder,i==0?paint:steel,Vector3.zero,Vector3.one);
            }
            Cut(deck.Find("HeronMast"));
            Moves=true;Show();
        }
        // Makes the bending copy of one mesh. model: the crane, whose child it becomes, so that HeronView.DeckLamps finds it. part, old: what it replaces.
        SkinnedMeshRenderer Skin(Transform model,MeshFilter part,MeshRenderer old)
        {
            var mesh=Object.Instantiate(part.sharedMesh);made.Add(mesh);mesh.name=part.sharedMesh.name+" on bones";
            var stand=hold.worldToLocalMatrix*part.transform.localToWorldMatrix; // From the mesh to model metres.
            var points=mesh.vertices;var at=new System.Numerics.Vector3[points.Length];
            for(int i=0;i<points.Length;i++)at[i]=stand.MultiplyPoint3x4(points[i]).N();
            var first=new Bone[points.Length];var second=new Bone[points.Length];var share=new float[points.Length]; // See HeronCrane.Bind.
            HeronCrane.Bind(at,mesh.triangles,first,second,share);
            var weights=new BoneWeight[points.Length];
            for(int i=0;i<weights.Length;i++)weights[i]=new BoneWeight{boneIndex0=(int)first[i],weight0=1-share[i],boneIndex1=(int)second[i],weight1=share[i]};
            var poses=new Matrix4x4[bones.Length];for(int i=0;i<poses.Length;i++)poses[i]=stand; // At rest every bone is where its parent is.
            mesh.boneWeights=weights;mesh.bindposes=poses;mesh.UploadMeshData(true);
            var skin=new GameObject(part.name+" on bones").AddComponent<SkinnedMeshRenderer>();
            skin.transform.SetParent(model,false);skin.gameObject.layer=part.gameObject.layer;
            skin.sharedMesh=mesh;skin.bones=bones;skin.rootBone=hold;skin.quality=SkinQuality.Bone2;
            skin.localBounds=new Bounds(new Vector3(-.5f,4,4.5f),new Vector3(13,11,19)); // Wherever it reaches.
            skin.sharedMaterials=old.sharedMaterials;skin.shadowCastingMode=old.shadowCastingMode;skin.receiveShadows=old.receiveShadows;skin.renderingLayerMask=old.renderingLayerMask;
            if(old.HasPropertyBlock()){var look=new MaterialPropertyBlock();old.GetPropertyBlock(look);skin.SetPropertyBlock(look);} // Its lamp may be off already.
            return skin;
        }
        // Takes the cable to the crane's elbow out of the mast's meshes. It moves now, so TrawlView draws it.
        void Cut(Transform mast)
        {
            if(!mast)return;
            foreach(var part in mast.GetComponentsInChildren<MeshFilter>(true))
            {
                if(!part.sharedMesh || !part.sharedMesh.isReadable)continue;
                var mesh=Object.Instantiate(part.sharedMesh);made.Add(mesh);
                var stand=hold.worldToLocalMatrix*part.transform.localToWorldMatrix;
                var points=mesh.vertices;var all=mesh.triangles;var keep=new List<int>(all.Length); // Corners of the triangles, and those that stay.
                for(int i=0;i<all.Length;i+=3)
                    if(!HeronCrane.OnCable(stand.MultiplyPoint3x4((points[all[i]]+points[all[i+1]]+points[all[i+2]])/3).N())){keep.Add(all[i]);keep.Add(all[i+1]);keep.Add(all[i+2]);}
                mesh.SetTriangles(keep,0,false);mesh.UploadMeshData(true);part.sharedMesh=mesh;
            }
        }
        // Once a frame, after HeronNets.Step.
        public void Show()
        {
            if(!Moves)return;
            for(int i=0;i<bones.Length;i++){var (turn,shift)=crane.Pose((Bone)i);bones[i].localPosition=shift.U();bones[i].localRotation=turn.U();}
            var along=crane.Along.U();
            bool seen=crane.Out>.02f;            // Something of the beam sticks out.
            var turned=Quaternion.LookRotation(along,Vector3.up); // The way all its pieces face.
            for(int i=0;i<2;i++)
            {
                float half=crane.Out/2,size=half+.25f; // How far each half is out, and its length. The rest of it is inside the one before.
                beams[i].gameObject.SetActive(seen);collars[i].gameObject.SetActive(seen);rams[i].gameObject.SetActive(seen);
                beams[i].localPosition=crane.Tip.U()-along*(half*(1-i)+size/2-.04f);beams[i].localRotation=turned;
                beams[i].localScale=new Vector3(.33f-.06f*i,.21f-.06f*i,size);
                collars[i].localPosition=crane.Tip.U()-along*(crane.Out-half*i+.02f);collars[i].localRotation=turned;
                // The cylinder lies on the thick half and the rod on the thin one. Unity's cylinder is two metres long and one thick.
                rams[i].localPosition=crane.Tip.U()-along*(half*(1.5f-i)+.02f)+turned*Vector3.up*.155f;rams[i].localRotation=turned*Quaternion.Euler(90,0,0);
                rams[i].localScale=new Vector3(.085f-.035f*i,half/2+.03f,.085f-.035f*i);
            }
        }
        public void Dispose(){foreach(var one in made)Object.Destroy(one);} // The boat model destroys the rest.
    }
}
