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
        // Bell Bank's materials: BellFinish.Kinds for the working gear, then BellArt.Surfaces for the coast.
        internal static Material[] Build()
        {
            FadeShine();
            var gear=Paint("Bell-",BellFinish.Kinds,key=>{var m=new BellFinish.Maps(key);return (m.Colour,m.Normal,m.Mask);}); // Tubs, crane, boat.
            var coast=Paint("BellArt-",BellArt.Surfaces,key=>{var m=new BellArt.Maps(key);return (m.Colour,m.Normal,m.Mask);}); // Land, buildings, buoys.
            var all=new Material[gear.Length+coast.Length];gear.CopyTo(all,0);coast.CopyTo(all,gear.Length);
            return all;
        }
        // Switches on HDRP's Specular Fade, a project setting. Without it paint with a black _SpecularColor still turns white
        // at a flat angle to the sun. It only dims paint that reflects under 2%, and every other material here reflects 4%.
        static void FadeShine()
        {
            bool found=false; // True once the switch was seen in a settings file.
            foreach(string id in AssetDatabase.FindAssets("t:HDRenderPipelineGlobalSettings"))
            {
                var file=AssetDatabase.LoadMainAssetAtPath(AssetDatabase.GUIDToAssetPath(id)); // HDRP's settings for the whole project.
                var settings=new SerializedObject(file); // Its class has no public setter.
                var at=settings.GetIterator();            // Walks every field, down into the lists.
                while(at.Next(true))
                    if(at.name=="m_SpecularFade"&&at.propertyType==SerializedPropertyType.Boolean){at.boolValue=found=true;break;}
                if(settings.ApplyModifiedPropertiesWithoutUndo())EditorUtility.SetDirty(file); // Paint saves it with the materials.
            }
            if(!found)Debug.LogWarning("Specular Fade not found in HDRP's global settings. Bell Bank's grass will shine against the sun.");
        }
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
        // Noio Bay's materials, in the order of NoioLand.Surfaces.
        internal static Material[] Noio()
        {
            var land=Paint("Noio-",NoioLand.Surfaces,key=>{var m=new NoioLand.Maps(key);return (m.Colour,m.Normal,m.Mask);});
            // The ground's own texture is 2 m to a pixel, so fine lumps repeat over it every 8 m. Its mask leaves them out on plain sand.
            var ground=land[0];
            ground.SetTexture("_DetailMap",Write("Noio-Ground","Grain",SoundingLand.Maps.Grain()));
            ground.SetTextureScale("_DetailMap",new Vector2(512,512));
            ground.SetFloat("_DetailAlbedoScale",1.4f);ground.SetFloat("_DetailNormalScale",1.5f);ground.SetFloat("_DetailSmoothnessScale",0);
            HDMaterial.ValidateMaterial(ground);EditorUtility.SetDirty(ground);AssetDatabase.SaveAssets();
            return land;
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
                // Grass blades shade each other. As plain plastic they would shine like snow against a low sun.
                bool grass=prefix=="BellArt-"&&(keys[i]==BellArt.Turf||keys[i]==BellArt.Dry); // True for the two grass surfaces.
                m.SetFloat("_MaterialID",grass?4:1); // 4 takes the shine from _SpecularColor, 1 is the usual paint or metal.
                m.SetColor("_SpecularColor",grass?Color.black:Color.white); // Black is no shine at all, with FadeShine.
                HDMaterial.ValidateMaterial(m);
                if(fresh)AssetDatabase.CreateAsset(m,path);
                else EditorUtility.SetDirty(m);
                result[i]=m;
            }
            AssetDatabase.SaveAssets();return result;
        }
    }
}
