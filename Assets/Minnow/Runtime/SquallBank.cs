using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // These six faces only bound integration. No part of the box is shaded as
    // a surface. Draw the exit face once, including when the camera is inside.
    public sealed class SquallBank : MonoBehaviour
    {
        public Shader shader;
        MeshRenderer surface;
        Mesh mesh;
        Material material;
        Texture3D noise;

        void Build()
        {
            var vertices=new Vector3[8];
            for(int i=0;i<8;i++)
                vertices[i]=new Vector3((i&1)==0 ? -1:1,(i&2)==0 ? -8:196,(i&4)==0 ? -1:1);
            mesh=new Mesh{name="Squall integration bounds",vertices=vertices,triangles=new[]{
                0,2,1, 1,2,3, 4,5,6, 5,7,6,
                0,4,2, 4,6,2, 1,3,5, 5,3,7,
                0,1,4, 1,5,4, 2,6,3, 3,6,7}};
            gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            surface=gameObject.AddComponent<MeshRenderer>();
            surface.shadowCastingMode=ShadowCastingMode.Off;
            surface.receiveShadows=false;
            surface.allowOcclusionWhenDynamic=false;
            material=new Material(shader);
            surface.sharedMaterial=material;

            // A small periodic volume gives filtered noise with no per-frame
            // allocation or CPU texture updates. Sampling stays in storm metres.
            const int n=64;
            var bytes=new byte[n*n*n];
            uint state=78271;
            for(int i=0;i<bytes.Length;i++)
            {
                state=unchecked(1664525u*state+1013904223u);
                bytes[i]=(byte)(state>>24);
            }
            noise=new Texture3D(n,n,n,TextureFormat.R8,false){
                name="Squall noise",wrapMode=TextureWrapMode.Repeat,filterMode=FilterMode.Bilinear};
            noise.SetPixelData(bytes,0);
            noise.Apply(false,true);
            material.SetTexture("_SquallNoise",noise);
        }
        public void Hide(){if(surface)surface.enabled=false;}
        public void Show(StormFront cell,int until,V hull)
        {
            float distance=V.Distance(cell.Center,hull);
            if(!shader || !cell.Active || distance>=1680){Hide();return;}
            if(!surface)Build();
            surface.enabled=true;
            transform.position=cell.Center.U();
            // Match the outer bounds of the upper cloud and leave a transparent margin.
            transform.localScale=new Vector3(cell.X*2.1f,1,cell.Z*3.4f);
            float t=-until*Motor.Dt;
            float phase=Mathf.Repeat(t+2.55f,18.5f);
            float flash=Mathf.Exp(-Mathf.Pow((phase-9)/.17f,2));
            // A weaker storm is as thick as a strong one, or the sun's disc shows through it. Its strength is in the sea and the wind.
            material.SetVector("_Storm",new Vector4(t,cell.Speed,Mathf.Clamp01((1680-distance)/560),flash));
            material.SetVector("_Track",new Vector4(cell.Center.X,cell.Center.Z,cell.X,cell.Z));
        }
        void OnDestroy()
        {
            if(mesh)Destroy(mesh);
            if(material)Destroy(material);
            if(noise)Destroy(noise);
        }
    }
}
