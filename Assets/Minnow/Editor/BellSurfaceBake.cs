using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    internal static class BellSurfaceBake
    {
        // Keep maps out of Resources. The copied practice scene owns the references.
        // channel: Colour, Normal, Mask, Drift (a colour whose alpha is used) or Grain (plain numbers in all four).
        internal static Texture2D Write(string name,string channel,byte[] pixels)
        {
            string path=TrialBuilder.Dir+"/"+name+"-"+channel+".png";
            int size=(int)Mathf.Sqrt(pixels.Length/4); // Square maps, four bytes a pixel.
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
            importer.sRGBTexture=channel is "Colour" or "Drift";
            importer.alphaSource=channel is "Colour" or "Normal"?TextureImporterAlphaSource.None:TextureImporterAlphaSource.FromInput;
            importer.alphaIsTransparency=false;
            if(name.StartsWith("Shelf-"))importer.maxTextureSize=Mathf.Max(importer.maxTextureSize,size); // Only the White Shelf has maps over Unity's usual 2048 pixels.
            importer.wrapMode=TextureWrapMode.Repeat;importer.anisoLevel=4;
            importer.mipmapEnabled=true;importer.SaveAndReimport();
            var tex=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if(!tex)throw new IOException("Missing "+path);
            return tex;
        }
        // Bell Quay's materials, in the order of BellFinish.Kinds.
        internal static Material[] Build()=>Paint("Bell-",BellFinish.Kinds,key=>{var m=new BellFinish.Maps(key);return (m.Colour,m.Normal,m.Mask);});
        // Needle Sound's materials, in the order of NeedleArt.Surfaces.
        internal static Material[] Needle()=>Paint("Needle-",NeedleArt.Surfaces,key=>{var m=new NeedleArt.Maps(key);return (m.Colour,m.Normal,m.Mask);});
        // The Sounding's materials, in the order of SoundingArt.Surfaces and then SoundingLand.Surfaces.
        internal static Material[] Sounding()
        {
            var harbor=Paint("Sounding-",SoundingArt.Surfaces,key=>{var m=new SoundingArt.Maps(key);return (m.Colour,m.Normal,m.Mask);});
            var land=Paint("Sounding-",SoundingLand.Surfaces,key=>{var m=new SoundingLand.Maps(key);return (m.Colour,m.Normal,m.Mask);});
            // Up close the mountains' own texture is a blur, 25 m to a pixel, so a fine one repeats over them every 430 m.
            var far=land[1]; // LandFar.
            far.SetTexture("_DetailMap",Write("Sounding-LandFar","Grain",SoundingLand.Maps.Grain()));
            far.SetTextureScale("_DetailMap",new Vector2(60,60));
            far.SetFloat("_DetailAlbedoScale",1.4f);far.SetFloat("_DetailNormalScale",1);far.SetFloat("_DetailSmoothnessScale",0);
            HDMaterial.ValidateMaterial(far);EditorUtility.SetDirty(far);AssetDatabase.SaveAssets();
            ArrayUtility.AddRange(ref harbor,land);
            return harbor;
        }
        // Ice Strait's materials, in the order of IceArt.Surfaces.
        internal static Material[] Ice()=>Paint("Ice-",IceArt.Surfaces,key=>{var m=new IceArt.Maps(key);return (m.Colour,m.Normal,m.Mask);});
        // prefix: start of the file names. keys: the surfaces. draw: makes one surface's three maps, as RGBA bytes.
        internal static Material[] Paint(string prefix,string[] keys,Func<string,(byte[] Colour,byte[] Normal,byte[] Mask)> draw)
        {
            var result=new Material[keys.Length];
            for(int i=0;i<result.Length;i++)
            {
                string name=prefix+keys[i],path=TrialBuilder.Dir+"/"+name+".mat";
                var m=AssetDatabase.LoadAssetAtPath<Material>(path);
                bool fresh=!m;
                if(fresh)m=new Material(Shader.Find("HDRP/Lit"));
                var maps=draw(keys[i]);
                m.SetTexture("_BaseColorMap",Write(name,"Colour",maps.Colour));
                m.SetTexture("_NormalMap",Write(name,"Normal",maps.Normal));
                m.SetTexture("_MaskMap",Write(name,"Mask",maps.Mask));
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
