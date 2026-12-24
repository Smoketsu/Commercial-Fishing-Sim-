using UnityEngine;

namespace Minnow
{
    /// <summary>The tuna trip's stand-up rod with its reel, from the TunaRod model. Points along +Z, its reel on top and its crank on the right.</summary>
    public sealed class TunaRodView
    {
        const int Joints=8;                 // Places where the blank bends.
        const float Fore=.18f,Step=.125f;   // Where the first joint is, just past the foregrip, and from one to the next, metres from the origin.
        const float Bend=6;                 // Bend of each joint at full strain, degrees. Trial.
        /// <summary>From the origin down to the lip of the rod holder, metres. The last .05 m of the butt is below it: more would come out through the side of the upright tube, because the rod leans.</summary>
        public const float Stand=.47f;
        // Top of the spool, then of each roller up to the tip. The line runs over them. Metres from the origin.
        static readonly Vector3[] Rollers={new Vector3(0,.123f,-.2f),new Vector3(0,.0315f,.246f),new Vector3(0,.0279f,.457f),new Vector3(0,.0246f,.665f),
            new Vector3(0,.0213f,.855f),new Vector3(0,.0184f,1.022f),new Vector3(0,.0179f,1.1685f)};
        static readonly Vector3 Knob=new Vector3(.05f,-.035f,-.056f); // Middle of the crank's knob, from the crank's axle.

        public readonly Transform Root;
        readonly Transform model,spool,crank; // The copy of the model and its two moving parts.
        readonly Transform[] blank;         // The joints, each a child of the one before. Null when the mesh cannot be bent.
        readonly Transform[] thread=new Transform[Rollers.Length-1]; // The line on the rod, one straight piece between two rollers.

        // parent: the tuna gear. line: the line's material. bent: the mesh that bends, made for the first rod and used by both. Null when it cannot be.
        public TunaRodView(ShipView view,Transform parent,Material line,ref Mesh bent)
        {
            Root=NetRigView.Group(parent,"Tuna rod",Vector3.zero);
            model=view.AddGear("TunaRod",Root,Vector3.zero);
            spool=model.Find("Spool");crank=model.Find("Crank");
            for(int k=0;k<thread.Length;k++)thread[k]=NetRigView.Part(Root,PrimitiveType.Cylinder,line,Vector3.zero,Vector3.one);
            var filter=model.GetComponent<MeshFilter>();
            if(!filter || !filter.sharedMesh.isReadable)return;  // It stays straight.
            blank=new Transform[Joints];
            var bones=new Transform[Joints+1];                  // The stiff lower part, then the joints.
            bones[0]=model;
            for(int k=0;k<Joints;k++)bones[k+1]=blank[k]=NetRigView.Group(k==0?model:blank[k-1],"Blank"+k,Vector3.forward*(k==0?Fore:Step));
            if(!bent)
            {
                bent=Object.Instantiate(filter.sharedMesh);bent.name="Bending tuna rod";
                var points=bent.vertices;
                var weights=new BoneWeight[points.Length];
                for(int i=0;i<points.Length;i++)
                {
                    // Bone it follows, with a fraction: whole numbers lie halfway between two joints, so the bend is spread over both sides of each joint.
                    float along=Mathf.Clamp((points[i].z-Fore)/Step+.5f,0,Joints);
                    int low=Mathf.Min((int)along,Joints-1);
                    weights[i]=new BoneWeight{boneIndex0=low,weight0=1-(along-low),boneIndex1=low+1,weight1=along-low};
                }
                bent.boneWeights=weights;
                var poses=new Matrix4x4[bones.Length];           // From the straight rod to each bone.
                for(int k=0;k<poses.Length;k++)poses[k]=bones[k].worldToLocalMatrix*model.localToWorldMatrix;
                bent.bindposes=poses;
            }
            var stiff=model.GetComponent<MeshRenderer>();stiff.enabled=false;
            var skin=NetRigView.Group(model,"Bending rod",Vector3.zero).gameObject.AddComponent<SkinnedMeshRenderer>();
            skin.sharedMesh=bent;skin.bones=bones;skin.rootBone=model;skin.sharedMaterials=stiff.sharedMaterials;
            skin.localBounds=new Bounds(new Vector3(0,-.2f,.3f),new Vector3(.4f,1.6f,2)); // Holds it however far it bends.
        }
        // A place on the straight rod, on the bent one. at: metres from the origin. Gives world metres.
        Vector3 On(Vector3 at)
        {
            int k=blank==null?-1:Mathf.Min(Mathf.FloorToInt((at.z-Fore)/Step),Joints-1); // The joint below it.
            return k<0?model.TransformPoint(at):blank[k].TransformPoint(at-Vector3.forward*(Fore+Step*k));
        }
        /// <summary>
        /// Draws the rod and gives its tip in world metres. holder: lip of the rod holder, world metres. way: how it points. strain: 1 is a full bend.
        /// turn: angle of the crank, degrees. strung: a line is out.
        /// </summary>
        public Vector3 Show(Vector3 holder,Quaternion way,float strain,float turn,bool strung)
        {
            Root.SetPositionAndRotation(holder+way*Vector3.forward*Stand,way);
            if(blank!=null)foreach(var b in blank)b.localRotation=Quaternion.Euler(Bend*strain,0,0);
            crank.localRotation=Quaternion.Euler(turn,0,0);
            spool.localRotation=Quaternion.Euler(-2*turn,0,0);  // The gears turn it the other way, so line comes in over its top.
            for(int k=0;k<thread.Length;k++)
            {
                thread[k].gameObject.SetActive(strung);
                if(strung)TunaView.Stretch(thread[k],On(Rollers[k]),On(Rollers[k+1]),.003f);
            }
            return On(Rollers[Rollers.Length-1]);
        }
        /// <summary>Middle of the right hand, on the crank's knob, world metres.</summary>
        public Vector3 Right=>crank.TransformPoint(Knob);
        /// <summary>Middle of the left hand, round the foregrip, world metres.</summary>
        public Vector3 Left=>Root.TransformPoint(new Vector3(0,0,-.08f));
    }
}
