using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    internal static class BellSurfaceBake
    {
        // Keep maps out of Resources. The copied practice scene owns the references.
        static Texture2D Write(string key,string channel,byte[] pixels)
        {
            string path=TrialBuilder.Dir+"/Bell-"+key+"-"+channel+".png";
            const int size=BellFinish.Maps.Size;
            var raw=new Texture2D(size,size,TextureFormat.RGBA32,false,true);
            try
            {
                raw.LoadRawTextureData(pixels);raw.Apply(false,false);
                File.WriteAllBytes(path,raw.EncodeToPNG());
            }
            finally{Object.DestroyImmediate(raw);}
            AssetDatabase.ImportAsset(path,ImportAssetOptions.ForceSynchronousImport);
            var importer=(TextureImporter)AssetImporter.GetAtPath(path);
            importer.textureType=channel=="Normal"?TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=channel=="Colour";
            importer.alphaSource=channel=="Mask"?TextureImporterAlphaSource.FromInput:TextureImporterAlphaSource.None;
            importer.alphaIsTransparency=false;
            importer.wrapMode=TextureWrapMode.Repeat;importer.anisoLevel=4;
            importer.mipmapEnabled=true;importer.SaveAndReimport();
            var tex=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if(!tex)throw new IOException("Missing "+path);
            return tex;
        }
        internal static Material[] Build()
        {
            var result=new Material[BellFinish.Kinds.Length];
            for(int i=0;i<result.Length;i++)
            {
                string key=BellFinish.Kinds[i],path=TrialBuilder.Dir+"/Bell-"+key+".mat";
                var m=AssetDatabase.LoadAssetAtPath<Material>(path);
                bool fresh=!m;
                if(fresh)m=new Material(Shader.Find("HDRP/Lit"));
                var maps=new BellFinish.Maps(key);
                m.SetTexture("_BaseColorMap",Write(key,"Colour",maps.Colour));
                m.SetTexture("_NormalMap",Write(key,"Normal",maps.Normal));
                m.SetTexture("_MaskMap",Write(key,"Mask",maps.Mask));
                m.SetFloat("_MetallicRemapMin",0);m.SetFloat("_MetallicRemapMax",1);
                m.SetFloat("_SmoothnessRemapMin",0);m.SetFloat("_SmoothnessRemapMax",1);
                HDMaterial.ValidateMaterial(m);
                if(fresh)AssetDatabase.CreateAsset(m,path);
                else EditorUtility.SetDirty(m);
                result[i]=m;
            }
            AssetDatabase.SaveAssets();return result;
        }
    }
}
