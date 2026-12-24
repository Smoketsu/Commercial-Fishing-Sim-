using System;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Object=UnityEngine.Object;

namespace Minnow
{
    // One shared worn-paint atlas and one mesh per independently moving group.
    // The generated rail fixtures are display-only and never enter the motor.
    public sealed class EngineeringKit : IDisposable
    {
        public readonly Transform Root;
        readonly Dictionary<string,Transform> parts=new Dictionary<string,Transform>();
        readonly List<Mesh> meshes=new List<Mesh>();
        readonly Texture2D atlas;
        readonly Material coating;       // Worn paint, for everything but the instruments.
        readonly Material glass,rim;     // The same atlas on the parts "glass" (dial faces) and "rim" (their metal rings).
        public Transform this[string part]=>parts[part];
        public EngineeringKit(Transform parent,string pack,Vector3 point,Quaternion attitude)
        {
            Root=new GameObject("Engineering "+pack).transform;
            Root.SetParent(parent,false);Root.localPosition=point;Root.localRotation=attitude;
            var data=Resources.Load<TextAsset>("Engineering/"+pack);
            using var input=new BinaryReader(new MemoryStream(data.bytes));
            int size=input.ReadInt32(),groups=input.ReadInt32();
            atlas=new Texture2D(2,2,TextureFormat.RGB24,true);
            if(!atlas.LoadImage(input.ReadBytes(size),true))throw new InvalidDataException(pack);
            atlas.anisoLevel=4;
            coating=new Material(Shader.Find("HDRP/Lit"));
            coating.SetTexture("_BaseColorMap",atlas);coating.SetColor("_BaseColor",Color.white);
            coating.SetFloat("_Metallic",.19f);coating.SetFloat("_Smoothness",.44f);
            // Only plain numbers differ from the coating, so no new shader variant is needed in a build.
            glass=new Material(coating);glass.SetFloat("_Metallic",0);glass.SetFloat("_Smoothness",.9f);
            rim=new Material(coating);rim.SetFloat("_Metallic",.85f);rim.SetFloat("_Smoothness",.6f);
            Vector3 Read()=>new Vector3(input.ReadSingle(),input.ReadSingle(),-input.ReadSingle());
            for(int i=0;i<groups;i++)
            {
                string name=System.Text.Encoding.ASCII.GetString(input.ReadBytes(24)).TrimEnd('\0');
                Transform t=new GameObject(name).transform;t.SetParent(Root,false);t.localPosition=Read();
                parts.Add(name,t);
                int count=input.ReadInt32();
                var v=new Vector3[count];var n=new Vector3[count];var uv=new Vector2[count];var ids=new int[count];
                for(int k=0;k<count;k++)
                {
                    v[k]=Read();n[k]=Read();uv[k]=new Vector2(input.ReadSingle(),1-input.ReadSingle());
                    ids[k]=k+2-2*(k%3);
                }
                var mesh=new Mesh{name=pack+" / "+name,vertices=v,normals=n,uv=uv,triangles=ids};
                mesh.RecalculateTangents();mesh.UploadMeshData(true);meshes.Add(mesh);
                t.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
                t.gameObject.AddComponent<MeshRenderer>().sharedMaterial=name=="glass"?glass:name=="rim"?rim:coating;
            }
        }
        public void Show(string key,bool show)
        {
            var g=parts[key].gameObject;if(g.activeSelf!=show)g.SetActive(show);
        }
        // Puts a detailed model in the place of a part, which takes the part's name. with: the model, or null to leave the part out.
        // It stays where it stands now, and further calls for that name move it.
        public void Swap(string key,Transform with)
        {
            Object.DestroyImmediate(parts[key].gameObject);parts.Remove(key); // At once, because copies of Root find parts by name.
            if(!with)return;
            with.SetParent(Root,true);with.name=key;parts.Add(key,with);
        }
        public void Dial(string key,float value)=>parts[key].localRotation=Quaternion.Euler(0,0,120-240*Mathf.Clamp01(value));
        public void Dispose()
        {
            if(Root)Object.Destroy(Root.gameObject);
            foreach(var mesh in meshes)Object.Destroy(mesh);
            Object.Destroy(atlas);Object.Destroy(coating);Object.Destroy(glass);Object.Destroy(rim);
        }
    }
}
