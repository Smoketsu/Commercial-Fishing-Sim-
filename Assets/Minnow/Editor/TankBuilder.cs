using System;
using Minnow.LiveCatch;
using Unity.Netcode;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering.HighDefinition;
using Object = UnityEngine.Object;

namespace Minnow.Editor
{
    // Generates the live crab practice from a copy of Sea Trial, so the main scene is never changed.
    public static class TankBuilder
    {
        const string Dir = TrialBuilder.Dir + "/LiveCatch";    // Generated files. Not kept in Git.
        public const string Scene = Dir + "/LiveCatch.unity";  // The practice scene.
        public const ushort Protocol = 2323;                   // Refuses a player running another trial.
        // Colours in the order TankDeck names them: Steel, Dark, Amber, Blue, Pale, Rubber, Water, Crab, Red.
        static readonly string[] Colors = { "405863", "1A2C35", "FFAF28", "28B5E4", "CDDFDA", "223638", "2FA9C8", "B5482A", "D8402F" };

        [MenuItem("Minnow/Live crab tank/Generate practice deck")]
        public static void Generate()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            string source = TrialBuilder.Dir + "/SeaTrial.unity"; // Supplies water, sky, camera and network setup.
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(source)) throw new InvalidOperationException("Generate Sea Trial first");
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder(TrialBuilder.Dir, "LiveCatch");
            var scene = EditorSceneManager.OpenScene(source);
            if (!EditorSceneManager.SaveScene(scene, Scene)) throw new InvalidOperationException("Cannot save practice copy");
            var trial = Object.FindFirstObjectByType<SeaTrial>();
            var obj = new GameObject("TankPeer");
            obj.AddComponent<NetworkObject>();
            obj.AddComponent<TankPeer>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(obj, Dir + "/TankPeer.prefab");
            Object.DestroyImmediate(obj);
            if (!prefab) throw new InvalidOperationException("TankPeer prefab");
            var deck = new GameObject("Live crab practice").AddComponent<TankDeck>();
            deck.net = trial.net;
            deck.transport = trial.transport;
            deck.eyes = trial.eyes;
            deck.sea = trial.ocean;
            deck.net.NetworkConfig = new NetworkConfig
            {
                NetworkTransport = deck.transport,
                PlayerPrefab = prefab,
                EnableSceneManagement = false,
                ConnectionApproval = true,
                TickRate = 50,
                ProtocolVersion = Protocol
            };
            EditorUtility.SetDirty(deck.net);
            trial.view.hull.gameObject.SetActive(false);
            if (trial.view.tote) trial.view.tote.gameObject.SetActive(false);
            if (trial.harbor) trial.harbor.gameObject.SetActive(false);
            if (trial.inlet) trial.inlet.gameObject.SetActive(false);
            trial.vessel.gameObject.SetActive(false);
            Object.DestroyImmediate(trial.gameObject);
            // Soft light from behind the sun, without shadows, so the shaded side of the tank room can be read.
            var fill = new GameObject("Shade fill").AddComponent<Light>();
            fill.type = LightType.Directional;
            if (!fill.TryGetComponent(out HDAdditionalLightData data)) data = fill.gameObject.AddComponent<HDAdditionalLightData>(); // HDRP's own light settings.
            // It must not look like a second sun: no glint on the sea, no glow in the sky or haze.
            data.affectSpecular = data.interactsWithSky = data.affectsVolumetric = false;
            fill.transform.rotation = Quaternion.Euler(40, 151, 0);
            fill.shadows = LightShadows.None;
            fill.lightUnit = UnityEngine.Rendering.LightUnit.Lux;
            fill.intensity = 14000; // Lux. The sun is 72,000.
            deck.signShader = AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/TankSign.shader");
            if (!deck.signShader) throw new InvalidOperationException("Missing TankSign.shader");
            deck.paint = Array.ConvertAll(Colors, Paint);
            EditorUtility.SetDirty(deck);
            if (!EditorSceneManager.SaveScene(scene)) throw new InvalidOperationException("Practice save");
            AssetDatabase.SaveAssets();
        }
        static Material Paint(string hex) // hex = red, green and blue as six digits.
        {
            string path = Dir + "/" + hex + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!mat) AssetDatabase.CreateAsset(mat = new Material(Shader.Find("HDRP/Lit")), path);
            ColorUtility.TryParseHtmlString("#" + hex, out var c);
            mat.SetColor("_BaseColor", c);
            mat.SetFloat("_Smoothness", .43f);
            EditorUtility.SetDirty(mat);
            return mat;
        }

        [MenuItem("Minnow/Live crab tank/Build Windows player")]
        public static void Build()
        {
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(Scene)) throw new InvalidOperationException("Generate the practice deck first");
            var report = BuildPipeline.BuildPlayer(new[] { Scene }, "Build/LiveCatch/LiveCatch.exe",
                BuildTarget.StandaloneWindows64, BuildOptions.Development);
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("Live crab build failed");
        }
    }
}
