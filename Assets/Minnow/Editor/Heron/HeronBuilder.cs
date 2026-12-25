using System;
using Minnow.Heron;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Editor
{
    public static class HeronBuilder
    {
        const string Dir=TrialBuilder.Dir, ScenePath=Dir+"/BlueHeron.unity";
        [MenuItem("Minnow/Blue Heron/Generate and open B3")]
        public static void Generate()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new InvalidOperationException("Exit Play Mode first");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            Create();
        }
        // The boat's mesh bundle. Shared with the main scene.
        internal static TextAsset Model()
        {
            var mesh=AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/Minnow/Art/BlueHeron.bytes");
            if(!mesh)throw new InvalidOperationException("Missing B3 mesh bundle");
            return mesh;
        }
        // Saves the picture inside the bundle as an ordinary compressed one, so that the game need not unpack it. model: the bundle.
        internal static Texture2D Skin(TextAsset model)
        {
            const string path=Dir+"/BlueHeronSkin.jpg";
            var jpeg=new HeronBundle(model.bytes,false,false).Skin; // The picture, as it is in the bundle.
            if(jpeg==null)return null;                          // The oldest bundles have none.
            if(!System.IO.File.Exists(path) || !System.Linq.Enumerable.SequenceEqual(System.IO.File.ReadAllBytes(path),jpeg))System.IO.File.WriteAllBytes(path,jpeg);
            AssetDatabase.ImportAsset(path);                    // Does nothing when Unity already knows this file.
            var importer=(TextureImporter)AssetImporter.GetAtPath(path);
            // Checked every time, because the picture is not in git. Importing it again takes long, so only when a setting differs.
            // It has dials and signs, so ignoreMipmapLimit keeps it sharp on Low.
            if(importer.maxTextureSize!=4096 || importer.textureCompression!=TextureImporterCompression.CompressedHQ ||
                importer.filterMode!=FilterMode.Trilinear || importer.anisoLevel!=4 || !importer.ignoreMipmapLimit)
            {
                importer.maxTextureSize=4096;importer.textureCompression=TextureImporterCompression.CompressedHQ;
                importer.filterMode=FilterMode.Trilinear;importer.anisoLevel=4;importer.ignoreMipmapLimit=true;
                importer.SaveAndReimport();
            }
            return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        }
        // Creates or refreshes the three saved materials: worn paint, wheelhouse glass and lit instruments.
        // Shared with the main scene.
        internal static (Material paint,Material glass,Material dials) Materials()
        {
            const string path=Dir+"/BlueHeron.mat";
            var paint=AssetDatabase.LoadAssetAtPath<Material>(path);
            if(!paint){
                paint=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(paint,path);
            }
            paint.SetFloat("_DoubleSidedEnable",1);
            paint.SetFloat("_CullMode",0);
            paint.SetFloat("_CullModeForward",0);
            paint.SetFloat("_Smoothness",.29f);
            paint.EnableKeyword("_DOUBLESIDED_ON");
            paint.SetColor("_BaseColor",Color.white);
            EditorUtility.SetDirty(paint);
            HDMaterial.ValidateMaterial(paint);
            // Serialize a lit emission variant so player shader stripping sees it.
            const string dialPath=Dir+"/BlueHeronInstruments.mat";
            var dials=AssetDatabase.LoadAssetAtPath<Material>(dialPath);
            if(!dials){
                dials=new Material(paint);
                AssetDatabase.CreateAsset(dials,dialPath);
            }else dials.CopyPropertiesFromMaterial(paint);
            dials.SetTexture("_EmissiveColorMap",TrialBuilder.Black());
            dials.SetColor("_EmissiveColor",Color.white*3500f);
            dials.SetFloat("_EmissiveExposureWeight",1f);
            HDMaterial.ValidateMaterial(dials);
            EditorUtility.SetDirty(dials);
            const string panePath=Dir+"/BlueHeronGlass.mat";
            var glass=AssetDatabase.LoadAssetAtPath<Material>(panePath);
            if(!glass){
                glass=new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(glass,panePath);
            }
            glass.SetFloat("_SurfaceType",1);
            glass.SetFloat("_BlendMode",0);
            glass.SetFloat("_DoubleSidedEnable",1);
            glass.SetColor("_BaseColor",new Color(.11f,.22f,.27f,.21f));
            glass.SetFloat("_Smoothness",.76f);
            glass.renderQueue=3000;
            HDMaterial.ValidateMaterial(glass);
            EditorUtility.SetDirty(glass);
            return (paint,glass,dials);
        }
        static void Create()
        {
            if(!(GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset hd))
                throw new InvalidOperationException("An active HDRP quality level is required.");
            var mesh=Model();
            if(!AssetDatabase.IsValidFolder(Dir))AssetDatabase.CreateFolder("Assets","MinnowGenerated");
            TrialBuilder.EnableWater(hd);
            if(GraphicsSettings.defaultRenderPipeline is HDRenderPipelineAsset pipeline)TrialBuilder.EnableWater(pipeline);
            for(int i=0;i<QualitySettings.names.Length;i++)
                if(QualitySettings.GetRenderPipelineAssetAt(i) is HDRenderPipelineAsset asset)TrialBuilder.EnableWater(asset);
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var station=new GameObject("Blue Heron B3").AddComponent<HeronStation>();
            station.Sea=TrialBuilder.Environment("B3 ");
            station.Eyes=TrialBuilder.CameraRig();
            station.Hull=mesh;
            (station.Paint,station.Glazing,station.Instruments)=Materials();

            var peer=new GameObject("BlueHeronPeer");
            peer.AddComponent<NetworkObject>();
            peer.AddComponent<HeronPeer>();
            var prefab=PrefabUtility.SaveAsPrefabAsset(peer,Dir+"/BlueHeronPeer.prefab");
            UnityEngine.Object.DestroyImmediate(peer);
            if(!prefab)throw new InvalidOperationException("Missing crew prefab");
            var manager=new GameObject("B3 network");
            station.Transport=manager.AddComponent<UnityTransport>();
            station.Net=manager.AddComponent<NetworkManager>();
            station.Net.NetworkConfig=new NetworkConfig{
                NetworkTransport=station.Transport,PlayerPrefab=prefab,TickRate=50,
                EnableSceneManagement=false,ConnectionApproval=true,ProtocolVersion=HeronWire.Layout
            };
            EditorUtility.SetDirty(station.Net);
            if(!EditorSceneManager.SaveScene(scene,ScenePath))throw new InvalidOperationException("Cannot save B3");
            AssetDatabase.SaveAssets();
            Debug.Log("Blue Heron ready. Press Play and host a practice trip.");
        }
        [MenuItem("Minnow/Blue Heron/Build Windows practice")]
        public static void BuildWindows()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)return;
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            Create();
            System.IO.Directory.CreateDirectory("Build/BlueHeron");
            var report=BuildPipeline.BuildPlayer(new[]{ScenePath},"Build/BlueHeron/BlueHeron.exe",
                BuildTarget.StandaloneWindows64,BuildOptions.None);
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("B3 build failed. See Unity console.");
        }
    }
}
