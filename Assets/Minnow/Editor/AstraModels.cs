using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    /// <summary>
    /// Imports models made by Tools/Astra. Unity applies the import settings by itself when files
    /// arrive. The menu then makes one HDRP material and one prefab per model.
    /// </summary>
    public sealed class AstraModels : AssetPostprocessor
    {
        const string Source="Assets/Minnow/Art/Astra/";          // one folder per model, written by astra.py
        const string Output=TrialBuilder.Dir+"/Astra";           // generated materials and prefabs, not in git

        void OnPreprocessTexture()
        {
            if(!assetPath.StartsWith(Source))return;
            var importer=(TextureImporter)assetImporter;         // settings of the map being imported
            bool normal=assetPath.EndsWith("-Normal.png");       // tangent-space bumps
            bool mask=assetPath.EndsWith("-Mask.png");           // metallic, occlusion, unused, smoothness
            importer.textureType=normal?TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=!normal && !mask;
            importer.alphaSource=mask?TextureImporterAlphaSource.FromInput:TextureImporterAlphaSource.None;
            importer.alphaIsTransparency=false;
            importer.maxTextureSize=4096;                        // Unity's own limit of 2048 would blur the largest models
        }

        void OnPreprocessModel()
        {
            if(!assetPath.StartsWith(Source))return;
            var importer=(ModelImporter)assetImporter;           // settings of the FBX being imported
            importer.materialImportMode=ModelImporterMaterialImportMode.None;
            importer.animationType=ModelImporterAnimationType.None;
            importer.importAnimation=false;
        }

        [MenuItem("Minnow/Import Astra models")]
        public static void Build()
        {
            if(!Directory.Exists(Source)){Debug.Log("No Astra models yet.");return;}
            Directory.CreateDirectory(Output);
            AssetDatabase.Refresh();
            int made=0;                                          // prefabs written this run
            foreach(string folder in Directory.GetDirectories(Source))
            {
                string name=Path.GetFileName(folder);            // model name, e.g. LobsterTrap
                string stem=Source+name+"/"+name;                // shared start of every file of this model
                var model=Load<GameObject>(stem+".fbx");
                string path=Output+"/"+name+".mat";              // material asset for this model
                var material=AssetDatabase.LoadAssetAtPath<Material>(path);
                if(!material)
                {
                    material=new Material(Shader.Find("HDRP/Lit"));
                    AssetDatabase.CreateAsset(material,path);
                }
                material.SetColor("_BaseColor",Color.white);
                material.SetTexture("_BaseColorMap",Load<Texture2D>(stem+"-Colour.png"));
                material.SetTexture("_NormalMap",Load<Texture2D>(stem+"-Normal.png"));
                material.SetTexture("_MaskMap",Load<Texture2D>(stem+"-Mask.png"));
                material.SetFloat("_MetallicRemapMin",0);material.SetFloat("_MetallicRemapMax",1);
                material.SetFloat("_SmoothnessRemapMin",0);material.SetFloat("_SmoothnessRemapMax",1);
                HDMaterial.ValidateMaterial(material);
                EditorUtility.SetDirty(material);

                var copy=(GameObject)PrefabUtility.InstantiatePrefab(model); // temporary scene copy to save from
                foreach(var part in copy.GetComponentsInChildren<Renderer>())part.sharedMaterial=material;
                PrefabUtility.SaveAsPrefabAsset(copy,Output+"/"+name+".prefab");
                Object.DestroyImmediate(copy);
                made++;
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Astra models ready: "+made+" in "+Output);
        }

        /// <summary>Loads one asset or stops with the missing path.</summary>
        static T Load<T>(string path) where T:Object
        {
            var asset=AssetDatabase.LoadAssetAtPath<T>(path);
            if(!asset)throw new FileNotFoundException("Missing "+path);
            return asset;
        }
    }
}
