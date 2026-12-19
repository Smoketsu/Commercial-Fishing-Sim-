using UnityEngine;
using UnityEngine.Rendering;

namespace Minnow
{
    // A single component for all stands. The camera never moves the roots.
    public sealed class InletForest : MonoBehaviour
    {
        [System.Serializable]
        public struct Tree
        {
            public Vector3 root;
            public float height,yaw;
            public int model;
        }
        public Tree[] trees;
        public Mesh[] meshes;
        public Material leaves;
        public InletView owner;
        public int Submitted {get;private set;}
        const int Capacity=256;
        readonly Plane[] planes=new Plane[6];
        Matrix4x4[] transforms;
        Matrix4x4[][] batches;
        int[] counts;

        // One writable copy per near species. All its instances still share the
        // same draw batch. Pivot shear supplies the individual gust phase.
        sealed class Crown
        {
            public readonly Mesh mesh;
            readonly Vector3[] rest,positions,weights;
            public Crown(Mesh source)
            {
                mesh=Object.Instantiate(source);
                mesh.MarkDynamic();
                rest=source.vertices;
                weights=new Vector3[rest.Length];
                positions=new Vector3[rest.Length];
                for(int i=0;i<rest.Length;i++)weights[i]=InletAir.Weights(rest[i].N()).U();
            }
            public void Flex(Vector3 ripple)
            {
                var axis=new Vector3(.8f,.56f,.32f);
                for(int i=0;i<rest.Length;i++)
                    positions[i]=rest[i]+axis*Vector3.Dot(weights[i],ripple);
                mesh.SetVertices(positions);
            }
        }
        Crown[] crowns;
        bool[] bent;
        bool animate;

        void OnDestroy()
        {
            if(crowns!=null)
                foreach(var crown in crowns)if(crown!=null)Destroy(crown.mesh);
        }

        void Awake()
        {
            transforms=new Matrix4x4[trees.Length];
            for(int i=0;i<trees.Length;i++)
            {
                var tree=trees[i];
                transforms[i]=Matrix4x4.TRS(tree.root,Quaternion.AngleAxis(tree.yaw*Mathf.Rad2Deg,Vector3.up),
                    Vector3.one*tree.height);
            }
            crowns=new Crown[meshes.Length/2];
            bent=new bool[crowns.Length];
            for(int i=0;i<crowns.Length;i++)crowns[i]=new Crown(meshes[2*i]);
            counts=new int[meshes.Length];
            batches=new Matrix4x4[meshes.Length][];
            for(int i=0;i<meshes.Length;i++)batches[i]=new Matrix4x4[Capacity];
        }

        bool Visible(Vector3 center,float radius)
        {
            for(int i=0;i<planes.Length;i++)
                if(planes[i].GetDistanceToPoint(center)<-radius)return false;
            return true;
        }

        void LateUpdate()
        {
            Submitted=0;
            if(!owner.isActiveAndEnabled || !owner.scenery || !owner.Viewer)return;
            var camera=owner.Viewer;
            GeometryUtility.CalculateFrustumPlanes(camera,planes);
            Vector3 eye=camera.transform.position;
            bool reduced=owner.lowDetail || !SystemInfo.supportsInstancing;
            animate=owner.atmosphere && !reduced;
            System.Array.Clear(bent,0,bent.Length);
            var air=owner.Air;
            float limit=reduced?900:1800,detail=reduced?34:76;
            for(int i=0;i<trees.Length;i++)
            {
                ref Tree tree=ref trees[i];
                float d=(eye-tree.root).sqrMagnitude;
                if(d>limit*limit)continue;
                // Allow nearby occluders just behind the helm to cast shadows.
                if(d>detail*detail && !Visible(
                    tree.root+Vector3.up*(.48f*tree.height),.92f*tree.height))continue;
                int group=2*tree.model+(d>detail*detail?1:0);
                var transformMatrix=transforms[i];
                if(owner.atmosphere && d<210*210)
                {
                    var lean=air.Lean(tree.root.N(),tree.yaw,tree.height,tree.model);
                    float gain=tree.height*(1-Inlet.Ease(150,210,Mathf.Sqrt(d)));
                    transformMatrix.m01+=lean.X*gain;
                    transformMatrix.m21+=lean.Y*gain;
                }
                batches[group][counts[group]++]=transformMatrix;
                if(counts[group]==Capacity)Submit(group);
            }
            for(int i=0;i<counts.Length;i++)if(counts[i]!=0)Submit(i);
        }

        void Submit(int group)
        {
            Mesh model=meshes[group];
            if(animate && group%2==0)
            {
                int species=group/2;
                if(!bent[species])
                {
                    crowns[species].Flex(owner.Air.Ripple(species).U());
                    bent[species]=true;
                }
                model=crowns[species].mesh;
            }
            var options=new RenderParams(leaves){
                shadowCastingMode=(group%2==0 && !owner.lowDetail)?ShadowCastingMode.On:ShadowCastingMode.Off,
                receiveShadows=true,lightProbeUsage=LightProbeUsage.Off};
            if(SystemInfo.supportsInstancing)
                Graphics.RenderMeshInstanced(options,model,0,batches[group],counts[group]);
            else
                for(int j=0;j<counts[group];j++)Graphics.RenderMesh(options,model,0,batches[group][j]);
            Submitted+=counts[group];
            counts[group]=0;
        }
    }
}
