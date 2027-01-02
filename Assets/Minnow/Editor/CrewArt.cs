using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    /// <summary>
    /// Imports the crew models made by Tools/Crew and gathers them in one closet, which the boat and the main menu dress crew from.
    /// Without the model files the box crew is left as it was.
    /// </summary>
    public sealed class CrewArt : AssetPostprocessor
    {
        const string Source="Assets/Minnow/Art/Crew";            // Everything export.py writes.

        void OnPreprocessTexture()
        {
            if(!assetPath.StartsWith(Source+"/"))return;
            var importer=(TextureImporter)assetImporter;         // Settings of the map being imported.
            bool normal=assetPath.EndsWith("-Normal.jpg");       // Tangent-space bumps.
            bool mask=assetPath.EndsWith("-Mask.png");           // Metal, occlusion, unused, smoothness.
            importer.maxTextureSize=4096;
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

        /// <summary>
        /// Makes or refreshes the closet: every model, one material per set of textures, and the wardrobe. Null when any model file is missing.
        /// Refreshed in place, because boats in other scenes already point at it.
        /// </summary>
        public static CrewCloset Closet()
        {
            var closet=Closet(Source,TrialBuilder.Dir+"/Crew");
            if(closet){closet.ladies=Closet(Source+"/Ladies",TrialBuilder.Dir+"/Crew/Ladies");EditorUtility.SetDirty(closet);}
            return closet;
        }
        // One closet. source: folder of its models and textures. folder: where its materials and the closet itself go.
        static CrewCloset Closet(string source,string folder)
        {
            var wardrobe=AssetDatabase.LoadAssetAtPath<TextAsset>(source+"/Wardrobe.json");
            if(!wardrobe)return null;
            var heads=AssetDatabase.LoadAssetAtPath<GameObject>(source+"/Heads.fbx");
            var bodies=System.Array.ConvertAll(JsonUtility.FromJson<CrewWardrobe>(wardrobe.text).Shapes,
                s=>AssetDatabase.LoadAssetAtPath<GameObject>(source+"/"+s.Key+".fbx"));
            if(!heads || System.Array.Exists(bodies,b=>!b))
            {
                Debug.LogWarning("Crew models are missing from "+source+". They are not drawn, or as the box crew.");
                return null;
            }
            Directory.CreateDirectory(folder);AssetDatabase.Refresh();
            var closet=AssetDatabase.LoadAssetAtPath<CrewCloset>(folder+"/Closet.asset");
            if(!closet)
            {
                closet=ScriptableObject.CreateInstance<CrewCloset>();
                AssetDatabase.CreateAsset(closet,folder+"/Closet.asset");
            }
            closet.wardrobe=wardrobe;
            closet.heads=heads;closet.bodies=bodies;
            var paints=new List<Material>{Flat(folder,"Ice","DFF2FA",.9f),Flat(folder,"Grips","F0641E",.55f)}; // Two plain ones, for what the game shows and hides.
            foreach(string file in Directory.GetFiles(source,"*-Colour.jpg"))
            {
                string set=Path.GetFileName(file).Replace("-Colour.jpg","");
                Texture2D Map(string kind)=>AssetDatabase.LoadAssetAtPath<Texture2D>(source+"/"+set+"-"+kind); // kind: end of the file name.
                var paint=Paint(folder,set);
                paint.SetColor("_BaseColor",Color.white);
                paint.SetTexture("_BaseColorMap",Map("Colour.jpg"));
                paint.SetTexture("_NormalMap",Map("Normal.jpg"));
                paint.SetTexture("_MaskMap",Map("Mask.png"));
                paint.SetFloat("_MetallicRemapMin",0);paint.SetFloat("_MetallicRemapMax",1);
                paint.SetFloat("_SmoothnessRemapMin",0);paint.SetFloat("_SmoothnessRemapMax",1);
                paints.Add(Ready(paint));
            }
            closet.paints=paints.ToArray();
            EditorUtility.SetDirty(closet);
            return closet;
        }
        // The material called name in the generated folder.
        static Material Paint(string folder,string name)
        {
            string path=folder+"/"+name+".mat";
            var paint=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(paint)return paint;
            paint=new Material(Shader.Find("HDRP/Lit"));
            AssetDatabase.CreateAsset(paint,path);
            return paint;
        }
        static Material Ready(Material paint){HDMaterial.ValidateMaterial(paint);EditorUtility.SetDirty(paint);return paint;}
        // hex: sRGB colour. smooth: 0 matt to 1 polished.
        static Material Flat(string folder,string name,string hex,float smooth)
        {
            var paint=Paint(folder,name);
            ColorUtility.TryParseHtmlString("#"+hex,out var colour);
            paint.SetColor("_BaseColor",colour);paint.SetFloat("_Smoothness",smooth);
            return Ready(paint);
        }

        /// <summary>Sets up the character creation screen in the main menu's scene: its camera, light and the spot the crew member stands on.</summary>
        public static CrewCreator Studio(Camera eye)
        {
            var closet=Closet();
            if(!closet)return null;
            var creator=new GameObject("Crew creator").AddComponent<CrewCreator>();
            creator.closet=closet;creator.eye=eye;
            eye.nearClipPlane=.05f;eye.fieldOfView=30;eye.cullingMask=~0;
            var data=eye.GetComponent<HDAdditionalCameraData>();
            if(!data)data=eye.gameObject.AddComponent<HDAdditionalCameraData>();
            data.clearColorMode=HDAdditionalCameraData.ClearColorMode.Color;
            data.backgroundColorHDR=new Color(.045f,.10f,.13f);
            var air=new GameObject("Studio light").AddComponent<Volume>(); // Soft light from all round, and a fixed exposure.
            string path=TrialBuilder.Dir+"/Crew/Studio.asset";
            var profile=AssetDatabase.LoadAssetAtPath<VolumeProfile>(path);
            if(!profile)
            {
                profile=ScriptableObject.CreateInstance<VolumeProfile>();
                AssetDatabase.CreateAsset(profile,path);
                T Part<T>() where T:VolumeComponent {var part=profile.Add<T>();AssetDatabase.AddObjectToAsset(part,profile);return part;}
                Part<VisualEnvironment>().skyType.Override((int)SkyType.Gradient);
                var sky=Part<GradientSky>();
                sky.top.Override(new Color(.55f,.68f,.80f));sky.middle.Override(new Color(.75f,.78f,.80f));sky.bottom.Override(new Color(.38f,.36f,.34f));
                sky.exposure.Override(11.6f);
                var exposure=Part<Exposure>();
                exposure.mode.Override(ExposureMode.Fixed);exposure.fixedExposure.Override(12.6f);
                EditorUtility.SetDirty(profile);
            }
            if(!profile.TryGet(out HDShadowSettings shade)){shade=profile.Add<HDShadowSettings>();AssetDatabase.AddObjectToAsset(shade,profile);} // Older copies of the asset lack it.
            shade.maxShadowDistance.Override(6);                 // Metres. Nothing stands further from this camera, and the 150 m the game uses leaves coarse specks on a face.
            shade.cascadeShadowSplitCount.Override(2);shade.cascadeShadowSplit0.Override(.4f); // The face view, up to 2.4 m away, has a shadow map to itself.
            EditorUtility.SetDirty(profile);
            air.isGlobal=true;air.sharedProfile=profile;
            // Key light from the front left, and a warm rim from behind.
            foreach(var (name,turn,power,hex) in new[]{("Key",new Vector3(32,205,0),52000f,"FFEBD2"),("Rim",new Vector3(28,40,0),30000f,"FFC48A")})
            {
                var lamp=new GameObject(name).AddComponent<Light>();
                lamp.type=LightType.Directional;lamp.transform.rotation=Quaternion.Euler(turn);
                if(!lamp.TryGetComponent(out HDAdditionalLightData extra))extra=lamp.gameObject.AddComponent<HDAdditionalLightData>();
                extra.SetShadowResolution(2048); // Pixels across each shadow map.
                ColorUtility.TryParseHtmlString("#"+hex,out var colour);
                lamp.color=colour;lamp.intensity=power;lamp.shadows=name=="Key" ? LightShadows.Soft:LightShadows.None;
            }
            return creator;
        }
    }
}
