using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    /// <summary>
    /// Imports the crew models made by Tools/Crew and hands them to a generated boat, which dresses its crew at start.
    /// Without the model files the box crew is left as it was.
    /// </summary>
    public sealed class CrewArt : AssetPostprocessor
    {
        const string Source="Assets/Minnow/Art/Crew";            // Everything export.py writes.

        void OnPreprocessTexture()
        {
            if(!assetPath.StartsWith(Source+"/"))return;
            var importer=(TextureImporter)assetImporter;         // Settings of the map being imported.
            bool normal=assetPath.EndsWith("-Normal.png");       // Tangent-space bumps.
            bool mask=assetPath.EndsWith("-Mask.png");           // Metal, occlusion, unused, smoothness.
            importer.textureType=normal ? TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=!normal && !mask;
            importer.alphaSource=mask ? TextureImporterAlphaSource.FromInput:TextureImporterAlphaSource.None;
        }

        void OnPreprocessModel()
        {
            if(!assetPath.StartsWith(Source+"/"))return;
            var importer=(ModelImporter)assetImporter;           // Settings of the FBX being imported.
            importer.materialImportMode=ModelImporterMaterialImportMode.None;
            importer.animationType=ModelImporterAnimationType.Generic; // Keeps the skeleton. CrewFigure moves it.
            importer.avatarSetup=ModelImporterAvatarSetup.NoAvatar;
            importer.importAnimation=false;
            importer.preserveHierarchy=true;                     // Keep a plain root above Blender's turned armature.
        }

        /// <summary>Gives v the crew bodies, their wardrobe and the paint they share.</summary>
        public static void Dress(ShipView v)
        {
            v.wardrobe=AssetDatabase.LoadAssetAtPath<TextAsset>(Source+"/Wardrobe.json");
            if(!v.wardrobe)return;
            var found=AssetDatabase.FindAssets("t:Model",new[]{Source}); // One FBX per body shape.
            v.crewBodies=System.Array.ConvertAll(found,id=>AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GUIDToAssetPath(id)));

            string folder=TrialBuilder.Dir+"/Crew";
            Directory.CreateDirectory(folder);AssetDatabase.Refresh();
            var paints=JsonUtility.FromJson<CrewWardrobe>(v.wardrobe.text).Paints;
            // HDRP mask strip: metal, occlusion, unused, smoothness. One pixel per paint, in linear values.
            // Both assets are refreshed in place, because boats in other scenes already point at them.
            var shine=AssetDatabase.LoadAssetAtPath<Texture2D>(folder+"/CrewShine.asset");
            if(!shine)
            {
                shine=new Texture2D(paints.Length,1,TextureFormat.RGBA32,false,true){filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp};
                AssetDatabase.CreateAsset(shine,folder+"/CrewShine.asset");
            }
            else if(shine.width!=paints.Length)shine.Reinitialize(paints.Length,1);
            for(int i=0;i<paints.Length;i++)shine.SetPixel(i,0,new Color(paints[i].Metal,1,0,1-paints[i].Rough));
            shine.Apply(false);EditorUtility.SetDirty(shine);
            var paint=AssetDatabase.LoadAssetAtPath<Material>(folder+"/CrewPaint.mat");
            if(!paint)
            {
                paint=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(paint,folder+"/CrewPaint.mat");
            }
            paint.SetTexture("_MaskMap",shine);
            paint.SetFloat("_MetallicRemapMin",0);paint.SetFloat("_MetallicRemapMax",1);
            paint.SetFloat("_SmoothnessRemapMin",0);paint.SetFloat("_SmoothnessRemapMax",1);
            HDMaterial.ValidateMaterial(paint);
            EditorUtility.SetDirty(paint);
            v.crewPaint=paint;
        }
    }
}
