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

        void Awake()
        {
            transforms=new Matrix4x4[trees.Length];
            for(int i=0;i<trees.Length;i++)
            {
                var tree=trees[i];
                transforms[i]=Matrix4x4.TRS(tree.root,Quaternion.AngleAxis(tree.yaw*Mathf.Rad2Deg,Vector3.up),
                    Vector3.one*tree.height);
            }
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
                batches[group][counts[group]++]=transforms[i];
                if(counts[group]==Capacity)Submit(group);
            }
            for(int i=0;i<counts.Length;i++)if(counts[i]!=0)Submit(i);
        }

        void Submit(int group)
        {
            var options=new RenderParams(leaves){
                shadowCastingMode=(group%2==0 && !owner.lowDetail)?ShadowCastingMode.On:ShadowCastingMode.Off,
                receiveShadows=true,lightProbeUsage=LightProbeUsage.Off};
            if(SystemInfo.supportsInstancing)
                Graphics.RenderMeshInstanced(options,meshes[group],0,batches[group],counts[group]);
            else
                for(int j=0;j<counts[group];j++)Graphics.RenderMesh(options,meshes[group],0,batches[group][j]);
            Submitted+=counts[group];
            counts[group]=0;
        }
    }
}
