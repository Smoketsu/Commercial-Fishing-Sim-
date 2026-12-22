using System;
using Minnow.Icing;
using Unity.Netcode;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Object = UnityEngine.Object;

namespace Minnow.Editor
{
    // Makes the icing practice scene from a copy of the Sea Trial, the same way the deck pusher trial is made.
    public static class IcingBuilder
    {
        const string Dir = TrialBuilder.Dir + "/Icing";      // generated files, not in Git
        public const string Scene = Dir + "/Icing.unity";
        // Colours by paint number. IcingDeck.View.cs lists what each one is for.
        static readonly string[] Colors = { "4B5A5E", "1A2C35", "FFAF28", "28B5E4", "3FA35B", "D8473A", "E6E8E4", "8B63C7", "CDDFDA",
            "20282A", "DDF1F7", "BFE3EE", "F2C230", "2FA36B", "1D4650", "E9ECE6", "8A4B2F", "FFF3C4" };

        [MenuItem("Minnow/Icing 2.2/Generate White Shelf practice")]
        public static void Generate()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            string source = TrialBuilder.Dir + "/SeaTrial.unity"; // scene copied for its camera, sky and network objects
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(source)) throw new InvalidOperationException("Generate Sea Trial first");
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder(TrialBuilder.Dir, "Icing");
            var scene = EditorSceneManager.OpenScene(source);
            if (!EditorSceneManager.SaveScene(scene, Scene)) throw new InvalidOperationException("Cannot save the practice copy");
            var trial = Object.FindFirstObjectByType<SeaTrial>(); // main game controller, removed from the copy below
            var obj = new GameObject("IcingPeer", typeof(NetworkObject), typeof(IcingPeer));
            var prefab = PrefabUtility.SaveAsPrefabAsset(obj, Dir + "/IcingPeer.prefab"); // one is spawned per player
            Object.DestroyImmediate(obj);
            if (!prefab) throw new InvalidOperationException("IcingPeer prefab");
            var deck = new GameObject("Icing practice").AddComponent<IcingDeck>();
            deck.net = trial.net; deck.transport = trial.transport; deck.eyes = trial.eyes; deck.sea = trial.ocean;
            deck.net.NetworkConfig = new NetworkConfig
            {
                NetworkTransport = deck.transport, PlayerPrefab = prefab, EnableSceneManagement = false,
                ConnectionApproval = true, TickRate = 50, ProtocolVersion = IcingDeck.Protocol
            };
            EditorUtility.SetDirty(deck.net);
            trial.view.hull.gameObject.SetActive(false);
            if (trial.view.tote) trial.view.tote.gameObject.SetActive(false);
            if (trial.harbor) trial.harbor.gameObject.SetActive(false);
            if (trial.inlet) trial.inlet.gameObject.SetActive(false);
            trial.vessel.gameObject.SetActive(false);
            Object.DestroyImmediate(trial.gameObject);
            deck.paint = new Material[Colors.Length];
            for (int i = 0; i < Colors.Length; i++) deck.paint[i] = Paint(i);
            EditorUtility.SetDirty(deck);
            if (!EditorSceneManager.SaveScene(scene)) throw new InvalidOperationException("Practice save");
            AssetDatabase.SaveAssets();
        }

        static Material Paint(int i)
        {
            string path = Dir + "/Paint" + i + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!mat) { mat = new Material(Shader.Find("HDRP/Lit")); AssetDatabase.CreateAsset(mat, path); }
            ColorUtility.TryParseHtmlString("#" + Colors[i], out var c);
            mat.SetColor("_BaseColor", c);
            mat.SetFloat("_Smoothness", i == 10 || i == 11 || i == 14 ? .82f : .4f); // ice and sea are glossy
            mat.SetFloat("_Metallic", i == 1 || i == 8 ? .5f : .05f);
            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        [MenuItem("Minnow/Icing 2.2/Build Windows player")]
        public static void Build()
        {
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(Scene)) throw new InvalidOperationException("Generate the practice first");
            var report = BuildPipeline.BuildPlayer(new[] { Scene }, "Build/Icing/Icing.exe", BuildTarget.StandaloneWindows64, BuildOptions.Development);
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded) throw new InvalidOperationException("Icing build failed");
        }
    }
}
