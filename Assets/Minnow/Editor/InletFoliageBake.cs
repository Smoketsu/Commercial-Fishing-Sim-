using System.IO;
using System.IO.Compression;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    internal static class InletFoliageBake
    {
        const string Source="Assets/Minnow/Art/Inlet";
        const string Folder=TrialBuilder.Dir+"/Inlet/";
        public static void Build(InletView owner,InletArt art)
        {
            var forest=owner.gameObject.AddComponent<InletForest>();
            forest.owner=owner;
            forest.trees=art.Forest.ConvertAll(t=>new InletForest.Tree{
                root=t.root.U(),height=t.height,yaw=t.yaw,model=t.model}).ToArray();
            forest.leaves=MaterialFor(Canopy());
            forest.meshes=new Mesh[16];
            using var bytes=new MemoryStream(AssetDatabase.LoadAssetAtPath<TextAsset>(Source+"Trees.bytes").bytes);
            using var reader=new BinaryReader(new GZipStream(bytes,CompressionMode.Decompress));
            for(int i=0;i<forest.meshes.Length;i++)forest.meshes[i]=ReadMesh(reader,i);
        }

        static Mesh ReadMesh(BinaryReader reader,int index)
        {
            string path=Folder+"Timber"+index+".asset";
            var mesh=AssetDatabase.LoadAssetAtPath<Mesh>(path);
            bool fresh=!mesh;
            if(fresh)mesh=new Mesh{name="Timber "+index};else mesh.Clear();
            int n=reader.ReadInt32(),count=reader.ReadInt32();
            var points=new Vector3[n];var normals=new Vector3[n];var uv=new Vector2[n];
            Vector3 Read()=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
            for(int i=0;i<n;i++)
            {
                points[i]=Read();normals[i]=Read();
                uv[i]=new Vector2(reader.ReadSingle(),reader.ReadSingle());
            }
            var triangles=new int[count];
            for(int i=0;i<count;i++)triangles[i]=reader.ReadUInt16();
            mesh.vertices=points;mesh.normals=normals;mesh.uv=uv;mesh.triangles=triangles;
            mesh.RecalculateBounds();mesh.RecalculateTangents();
            if(fresh)AssetDatabase.CreateAsset(mesh,path);else EditorUtility.SetDirty(mesh);
            return mesh;
        }

        static Texture2D Canopy()
        {
            const string path=Folder+"Canopy.asset";
            var png=new Texture2D(2,2);
            if(!ImageConversion.LoadImage(png,AssetDatabase.LoadAssetAtPath<TextAsset>(Source+"Canopy.bytes").bytes))
                throw new InvalidDataException("Inlet canopy PNG");
            var atlas=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            bool fresh=!atlas;
            if(fresh)atlas=new Texture2D(png.width,png.height,TextureFormat.RGBA32,5,false)
                {name="Canopy",wrapMode=TextureWrapMode.Clamp,filterMode=FilterMode.Trilinear};
            atlas.SetPixels32(png.GetPixels32());atlas.Apply();
            Object.DestroyImmediate(png);
            if(fresh)AssetDatabase.CreateAsset(atlas,path);else EditorUtility.SetDirty(atlas);
            return atlas;
        }

        static Material MaterialFor(Texture2D atlas)
        {
            const string path=Folder+"Timber.mat";
            var mat=AssetDatabase.LoadAssetAtPath<Material>(path);
            bool fresh=!mat;
            if(fresh)mat=new Material(Shader.Find("HDRP/Lit"));
            mat.SetTexture("_BaseColorMap",atlas);
            mat.SetFloat("_Smoothness",.16f);
            mat.SetFloat("_AlphaCutoffEnable",1);
            mat.SetFloat("_AlphaCutoff",.34f);
            mat.SetFloat("_DoubleSidedEnable",1);
            mat.enableInstancing=true;
            HDMaterial.ValidateMaterial(mat);
            if(fresh)AssetDatabase.CreateAsset(mat,path);else EditorUtility.SetDirty(mat);
            return mat;
        }
    }
}
