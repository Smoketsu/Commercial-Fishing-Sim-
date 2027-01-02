using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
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
        const string Backdrop="Assets/Minnow/Art/Menu/Backdrop.png"; // the main menu's far view, painted by Tools/Menu/backdrop.py
        const string Output=TrialBuilder.Dir+"/Astra";           // generated materials and prefabs, not in git

        // Models whose simple version (Tools/Quay/far_minnow.py) also casts the shadow of the detailed one. The number is the share of the
        // screen's height at which the two change places. Those versions differ by about 4 mm, under a pixel there: the mast at 16 m, the windlass at 9 m, the ring at 6 m.
        static readonly Dictionary<string,float> Share=new Dictionary<string,float>{{"HeronHelm",.35f},{"HeronHull",.35f},{"HeronHold",.35f},{"HeronEngine",.35f},{"HeronWheelhouse",.35f},{"HeronGantry",.35f},{"HeronRails",.35f},{"HeronMast",.35f},{"HeronNetGear",.16f},{"HeronWinchPower",.16f},{"HeronRescue",.16f},{"NorthboundCabins",.35f},{"NorthboundHull",.35f},{"NorthboundHouse",.35f},{"NorthboundForedeck",.35f},{"NorthboundDeck",.35f},{"NorthboundRails",.35f},{"NorthboundMast",.35f},{"NorthboundEngine",.35f},{"NorthboundStairs",.35f},{"NorthboundWells",.35f},{"NorthboundColdHold",.35f},{"NorthboundFloors",.35f},{"MinnowMast",.35f},{"MinnowWindlass",.16f},{"MinnowRing",.13f}};

        // Models with words or numbered dials painted on them, besides those named ...Signs or QuaySign... Their colours keep full size on Low graphics.
        static readonly string[] Words={"IntakePanel","PowerBoard","EngineBoard","BridgeGauges","HeronControls","QuayScale","QuayNameBoard","QuayBoatBoard","CircBox","HeronLine","BeerCan","Cigarette",
            "BridgeGlow","BridgeOutfit","RaveButton","LooseGear","ShipChartTable","MossBoat","MinnowRing","QuayCrane","HaulerBrake","ShipCrane","CraneStand","RowGate","RowBarCounter","RowSlot","RowRoulette","RowCage"};

        void OnPreprocessTexture()
        {
            var importer=(TextureImporter)assetImporter;         // settings of the map being imported
            if(assetPath==Backdrop)
            {
                importer.alphaSource=TextureImporterAlphaSource.FromInput;  // 1 on the land, for the cut-out
                importer.wrapMode=TextureWrapMode.Clamp;
                importer.textureCompression=TextureImporterCompression.CompressedHQ; // keeps the sky free of steps
                importer.maxTextureSize=4096;
                return;
            }
            if(!assetPath.StartsWith(Source))return;
            bool normal=assetPath.EndsWith("-Normal.png");       // tangent-space bumps
            bool mask=assetPath.EndsWith("-Mask.png");           // metallic, occlusion, unused, smoothness
            importer.textureType=normal?TextureImporterType.NormalMap:TextureImporterType.Default;
            importer.sRGBTexture=!normal && !mask;
            bool net=assetPath.EndsWith("-Net.png")||assetPath.EndsWith("Signs-Colour.png"); // see-through netting of a far version, or lettering
            importer.alphaSource=mask || net?TextureImporterAlphaSource.FromInput:TextureImporterAlphaSource.None;
            importer.alphaIsTransparency=net;
            importer.ignoreMipmapLimit=assetPath.EndsWith("-Colour.png") && (assetPath.Contains("Signs/") || assetPath.Contains("/QuaySign") ||
                System.Array.Exists(Words,n=>assetPath.StartsWith(Source+n+"/"))); // lettering stays sharp on Low
            importer.maxTextureSize=4096;                        // Unity's own limit of 2048 would blur the largest models
        }

        void OnPreprocessModel()
        {
            if(!assetPath.StartsWith(Source))return;
            var importer=(ModelImporter)assetImporter;           // settings of the FBX being imported
            if(System.Array.Exists(NorthboundDents.Detailed,n=>assetPath.StartsWith(Source+n+"/")) || System.Array.Exists(NorthboundDents.Heron,n=>assetPath.StartsWith(Source+n+"/")))
                importer.isReadable=true;                        // plating that ice or the kraken bends in the game
            if(assetPath.EndsWith("/LooseMackerel.fbx") || assetPath.EndsWith("/LooseHerring.fbx"))importer.isReadable=true; // TrawlView bends the limp fish
            if(assetPath.StartsWith(Source+"HeronGantry/") || assetPath.StartsWith(Source+"HeronMast/"))importer.isReadable=true; // CraneView moves the crane, and its cable on the mast
            importer.materialImportMode=ModelImporterMaterialImportMode.None;
            bool bones=assetPath.EndsWith("/WorkGlove.fbx");     // the only model with a skeleton; GloveHand bends it
            importer.animationType=bones?ModelImporterAnimationType.Generic:ModelImporterAnimationType.None;
            if(bones)importer.avatarSetup=ModelImporterAvatarSetup.NoAvatar;
            importer.preserveHierarchy=bones;                    // keeps a plain root above Blender's turned skeleton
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
                if(name=="CodEnd")material.SetFloat("_DoubleSidedEnable",1); // Its loose strands are single sheets, also seen from below.
                bool neon=name.StartsWith("RowNeon");            // The signs of Lantern Row, bright enough to draw the eye by night.
                if(name=="BridgeGlow" || neon)                   // Lit screens and lamps of the Northbound's bridge, as bright as her other displays.
                {
                    material.SetTexture("_EmissiveColorMap",Load<Texture2D>(stem+"-Colour.png"));
                    material.SetColor("_EmissiveColor",Color.white*(neon?9000:3500)); // Nits.
                    material.SetFloat("_EmissiveExposureWeight",1);
                }
                if(File.Exists(stem+"-Glow.png"))                // The glass of its lamps in the colour of their light, see Tools/Astra/glow.py.
                {
                    material.SetTexture("_EmissiveColorMap",Load<Texture2D>(stem+"-Glow.png"));
                    material.SetColor("_EmissiveColor",Color.white*3500); // Nits.
                    material.SetFloat("_EmissiveExposureWeight",1);
                }
                bool signs=name.EndsWith("Signs");               // flat cards of Tools/Astra/signs.py: lettering, whose clear parts show the wall
                if(signs)
                {
                    material.SetFloat("_SurfaceType",1);material.SetFloat("_BlendMode",0); // see-through, with ordinary blending
                    material.SetFloat("_EnableBlendModePreserveSpecularLighting",0); // otherwise the clear parts shine too
                    material.SetFloat("_TransparentSortPriority",-48); // drawn before mist and rain, like Bell Bank's marks
                }
                HDMaterial.ValidateMaterial(material);
                EditorUtility.SetDirty(material);

                var copy=(GameObject)PrefabUtility.InstantiatePrefab(model); // temporary scene copy to save from
                foreach(var part in copy.GetComponentsInChildren<Renderer>())
                {
                    part.sharedMaterial=material;
                    if(signs)part.shadowCastingMode=ShadowCastingMode.Off;
                }
                if(Share.TryGetValue(name,out float share))AddSimple(copy,stem,material,share);
                else if(File.Exists(stem+"-Far.fbx"))AddFar(copy,stem,path,material);
                if(File.Exists(stem+"-Net.fbx"))                 // loose netting that belongs to the model at every distance
                {
                    var loose=(GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>(stem+"-Net.fbx"));
                    loose.name="Net";
                    loose.transform.SetParent(copy.transform,false);
                    foreach(var part in loose.GetComponentsInChildren<Renderer>())
                    {
                        part.sharedMaterial=Netting(stem,path);
                        part.shadowCastingMode=ShadowCastingMode.Off; // its clear parts would cast a solid shadow
                    }
                }
                PrefabUtility.SaveAsPrefabAsset(copy,Output+"/"+name+".prefab");
                Object.DestroyImmediate(copy);
                made++;
            }
            AssetDatabase.SaveAssets();
            Debug.Log("Astra models ready: "+made+" in "+Output);
        }

        /// <summary>
        /// Puts one model into the scene or prefab being built, and returns it. name: model name, e.g. NetWinchFrame.
        /// parent: object it hangs from. at: where its base goes, in the parent's metres. yaw: turn about the vertical, degrees.
        /// </summary>
        public static Transform Place(string name,Transform parent,Vector3 at,float yaw=0)
        {
            var copy=((GameObject)PrefabUtility.InstantiatePrefab(Prefab(name),parent)).transform;
            copy.name=name;                                      // later code finds it by this name
            copy.localPosition=at;
            copy.localRotation=Quaternion.Euler(0,yaw,0);
            return copy;
        }
        /// <summary>The finished model as an asset, with its material. Makes them all when this one is missing. name: model name.</summary>
        internal static GameObject Prefab(string name)
        {
            string path=Output+"/"+name+".prefab";               // written by Build
            if(!File.Exists(path))Build();
            return Load<GameObject>(path);
        }

        /// <summary>
        /// Adds a simple version for the distance, which near by only casts the shadow. copy: model being built. stem: start of its file names.
        /// material: its material, which both share. share: size on the screen at which they change places, see Share.
        /// </summary>
        static void AddSimple(GameObject copy,string stem,Material material,float share)
        {
            var near=new List<Renderer>(copy.GetComponentsInChildren<Renderer>()); // the detailed model, and the shadow it uses
            foreach(var part in near)part.shadowCastingMode=ShadowCastingMode.Off;
            Renderer Add(string name)                            // one more copy of the simple shape
            {
                var simple=(GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>(stem+"-Far.fbx"));
                simple.name=name;
                simple.transform.SetParent(copy.transform,false);
                var look=simple.GetComponentInChildren<Renderer>();
                look.sharedMaterial=material;
                return look;
            }
            var shadow=Add("Shadow");shadow.shadowCastingMode=ShadowCastingMode.ShadowsOnly;near.Add(shadow);
            var levels=copy.AddComponent<LODGroup>();
            levels.SetLODs(new[]{new LOD(share,near.ToArray()),new LOD(0,new[]{Add("Far")})}); // 0: never hidden
            levels.RecalculateBounds();
        }

        /// <summary>Makes or refreshes the see-through material of a model's netting. stem: start of its file names. path: its own material file.</summary>
        static Material Netting(string stem,string path)
        {
            string netPath=path.Replace(".mat","-Net.mat");      // material asset for the netting
            var net=AssetDatabase.LoadAssetAtPath<Material>(netPath);
            if(!net)
            {
                net=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(net,netPath);
            }
            net.SetTexture("_BaseColorMap",Load<Texture2D>(stem+"-Net.png"));
            net.SetFloat("_Smoothness",.3f);
            net.SetFloat("_SurfaceType",1);                      // see-through
            net.SetFloat("_BlendMode",0);                        // ordinary alpha blending, which stays calm where cut-out edges shimmer
            net.SetFloat("_EnableBlendModePreserveSpecularLighting",0); // otherwise the empty gaps shine too, like a milky pane
            net.SetFloat("_DoubleSidedEnable",1);
            net.renderQueue=3000;
            HDMaterial.ValidateMaterial(net);
            EditorUtility.SetDirty(net);
            return net;
        }

        /// <summary>
        /// Adds a simple version that Unity shows from far away. copy: model being built. stem: start of its file names.
        /// path: its material file. material: its material, which the far frame shares.
        /// </summary>
        static void AddFar(GameObject copy,string stem,string path,Material material)
        {
            var net=Netting(stem,path);                          // see-through material of the netting
            var near=copy.GetComponentsInChildren<Renderer>();   // the detailed model
            var far=(GameObject)PrefabUtility.InstantiatePrefab(Load<GameObject>(stem+"-Far.fbx")); // the simple one
            far.transform.SetParent(copy.transform,false);
            var simple=far.GetComponentsInChildren<Renderer>();  // its bars and its netting
            foreach(var part in simple)part.sharedMaterial=part.name=="Net"?net:material;
            var levels=copy.AddComponent<LODGroup>();
            // Numbers are the share of screen height the model fills. A 2 m pot changes about 6 m away, and is never hidden.
            levels.SetLODs(new[]{new LOD(.22f,near),new LOD(0,simple)});
            levels.fadeMode=LODFadeMode.CrossFade;               // blend the two versions briefly instead of jumping
            levels.animateCrossFading=true;
            levels.RecalculateBounds();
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
