using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    /// <summary>
    /// Imports the crew model made by Tools/Crew and puts one on each deckhand of a generated boat.
    /// Without the model files the box crew is left as it was.
    /// </summary>
    public sealed class CrewArt : AssetPostprocessor
    {
        const string Source="Assets/Minnow/Art/Crew/";           // one folder per character, written by export.py
        const string Stem=Source+"Fisherman/Fisherman";          // shared start of every file of the first character

        void OnPreprocessTexture()
        {
            if(!assetPath.StartsWith(Source))return;
            var importer=(TextureImporter)assetImporter;         // settings of the map being imported
            bool normal=assetPath.EndsWith("-Normal.png");       // tangent-space bumps
            bool mask=assetPath.EndsWith("-Mask.png");           // metallic, occlusion, unused, smoothness
            importer.textureType=normal?TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=!normal && !mask;
            importer.alphaSource=mask?TextureImporterAlphaSource.FromInput:TextureImporterAlphaSource.None;
        }

        void OnPreprocessModel()
        {
            if(!assetPath.StartsWith(Source))return;
            var importer=(ModelImporter)assetImporter;           // settings of the FBX being imported
            importer.materialImportMode=ModelImporterMaterialImportMode.None;
            importer.animationType=ModelImporterAnimationType.Generic; // keeps the skeleton; CrewFigure moves it
            importer.avatarSetup=ModelImporterAvatarSetup.NoAvatar;
            importer.optimizeGameObjects=false;
            importer.importAnimation=false;
        }

        /// <summary>Adds the modelled fisherman to all six deckhands. v: the boat. coats: each one's coat colour, as hex.</summary>
        public static void Dress(ShipView v,string[] coats)
        {
            var model=AssetDatabase.LoadAssetAtPath<GameObject>(Stem+".fbx");
            if(!model)return;
            Directory.CreateDirectory(TrialBuilder.Dir+"/Crew");
            var clean=Map("Colour");var frost=Map("Frost");
            var body=Paint("Body",Color.white,clean);
            var ice=Paint("Ice",new Color(.81f,.89f,.93f),null,.88f);
            var teal=Paint("Grip",new Color(0,.536f,.53f),null,.4f);
            var band=Paint("Band",new Color(.95f,.71f,.17f),null,.5f);
            v.figures=new CrewFigure[v.sailors.Length];
            for(int i=0;i<v.sailors.Length;i++)
            {
                var copy=(GameObject)PrefabUtility.InstantiatePrefab(model,v.sailors[i]);
                PrefabUtility.UnpackPrefabInstance(copy,PrefabUnpackMode.Completely,InteractionMode.AutomatedAction);
                copy.name="Fisherman";
                copy.transform.localPosition=Vector3.zero;copy.transform.localRotation=Quaternion.identity;
                foreach(var animator in copy.GetComponentsInChildren<Animator>())Object.DestroyImmediate(animator);
                var figure=v.figures[i]=copy.AddComponent<CrewFigure>();
                foreach(var part in copy.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                {
                    // Arms reach well past the resting shape, so keep the bounds wide enough to hold them.
                    part.localBounds=new Bounds(part.localBounds.center,part.localBounds.size+Vector3.one*1.2f);
                    if(part.name=="Fisherman")figure.skin=part;
                    if(part.name=="Ice")figure.ice=part;
                    if(part.name=="Grips")figure.grips=part;
                }
                ColorUtility.TryParseHtmlString("#"+coats[i],out var dye);
                // Slot order is set in export.py: the coat, then everything else. The band, then the cuff.
                figure.skin.sharedMaterials=new[]{Paint("Coat"+(i+1),Color.Lerp(dye,new Color(.42f,.39f,.36f),.3f),clean),body};
                figure.ice.sharedMaterial=ice;
                figure.grips.sharedMaterials=new[]{band,teal};
                figure.ice.gameObject.SetActive(false);figure.grips.gameObject.SetActive(false);
                figure.clean=clean;figure.frost=frost;
                foreach(Transform child in v.sailors[i])
                {
                    int side=child.localPosition.x>0?1:0;        // left, then right
                    if(child.name=="Boot")figure.boots[side]=child;
                    if(child.name.EndsWith(" shoulder"))figure.shoulders[side]=child;
                }
            }
        }

        static Texture2D Map(string name)
        {
            var map=AssetDatabase.LoadAssetAtPath<Texture2D>(Stem+"-"+name+".png");
            if(!map)throw new FileNotFoundException("Missing "+Stem+"-"+name+".png");
            return map;
        }

        /// <summary>Makes or refreshes one material. colour: its tint. map: the baked paint, or null for a plain colour. smooth: shine of a plain one.</summary>
        static Material Paint(string name,Color colour,Texture2D map,float smooth=.4f)
        {
            string path=TrialBuilder.Dir+"/Crew/"+name+".mat";
            var material=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!material)
            {
                material=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(material,path);
            }
            material.SetColor("_BaseColor",colour);
            if(map)
            {
                material.SetTexture("_BaseColorMap",map);
                material.SetTexture("_NormalMap",Map("Normal"));
                material.SetTexture("_MaskMap",Map("Mask"));
                material.SetFloat("_MetallicRemapMin",0);material.SetFloat("_MetallicRemapMax",1);
                material.SetFloat("_SmoothnessRemapMin",0);material.SetFloat("_SmoothnessRemapMax",1);
            }
            else material.SetFloat("_Smoothness",smooth);
            HDMaterial.ValidateMaterial(material);
            EditorUtility.SetDirty(material);
            return material;
        }
    }
}
