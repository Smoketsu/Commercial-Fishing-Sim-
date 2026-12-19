using UnityEngine;
using UnityEngine.Rendering;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // A weather volume anchored to chart metres. One draw, no particle or
    // collider on the storm itself. Local spray and Rain remain camera effects.
    public sealed class SquallBank : MonoBehaviour
    {
        public Shader shader;
        MeshRenderer surface;
        Mesh mesh;
        Material material;

        void Build()
        {
            const int slices=80;
            // Tapered rain shaft and a wider shelf of cloud, from bottom to top.
            float[] heights={-6,12,33,42,36,29,33,54,84,104,109};
            float[] radius={.83f,.86f,.91f,.91f,.001f,.87f,1.21f,1.34f,1.16f,.72f,.001f};
            var vertices=new Vector3[heights.Length*slices];
            var uv=new Vector2[vertices.Length];
            var tris=new int[(heights.Length-2)*slices*6];
            int k=0;
            for(int row=0;row<heights.Length;row++)
            for(int j=0;j<slices;j++)
            {
                float a=2*Mathf.PI*j/slices;
                int index=row*slices+j;
                float puff=row<4 ? 0:Mathf.Sin(a*7+row)*3+Mathf.Sin(a*13+row)*2;
                vertices[index]=new Vector3(Mathf.Cos(a)*radius[row],heights[row]+puff,Mathf.Sin(a)*radius[row]);
                uv[index]=new Vector2(row<4 ? 0:1,radius[row]);
                if(row==0 || row==4)continue;
                int next=row*slices+(j+1)%slices;
                tris[k++]=index;tris[k++]=next;tris[k++]=index-slices;
                tris[k++]=next;tris[k++]=next-slices;tris[k++]=index-slices;
            }
            mesh=new Mesh{name="Rain and cloud bank",vertices=vertices,uv=uv,triangles=tris};
            gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            surface=gameObject.AddComponent<MeshRenderer>();
            surface.shadowCastingMode=ShadowCastingMode.Off;
            surface.receiveShadows=false;
            material=new Material(shader);
            surface.sharedMaterial=material;
        }
        public void Hide(){if(surface)surface.enabled=false;}
        public void Show(StormFront cell,int until,V hull)
        {
            float distance=V.Distance(cell.Center,hull);
            if(!shader || !cell.Active || distance>=850){Hide();return;}
            if(!surface)Build();
            surface.enabled=true;
            transform.position=cell.Center.U();
            transform.localScale=new Vector3(cell.X,1,cell.Z);
            float t=-until*Motor.Dt;
            float phase=Mathf.Repeat(t+2.55f,18.5f);
            float flash=Mathf.Exp(-Mathf.Pow((phase-9)/.17f,2));
            material.SetVector("_Storm",new Vector4(t,cell.Speed,cell.Power*Mathf.Clamp01((850-distance)/250),flash));
        }
        void OnDestroy()
        {
            if(mesh)Destroy(mesh);
            if(material)Destroy(material);
        }
    }
}
