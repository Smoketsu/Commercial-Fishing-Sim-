using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Minnow.Processing;
using Object = UnityEngine.Object;
namespace Minnow.Editor
{
    public static class ProcessingBuilder
    {
        const string Dir = TrialBuilder.Dir + "/Processing";
        public const string Small = Dir + "/Minnow.unity", Big = Dir + "/Heron.unity";
        [MenuItem("Minnow/Processing 1.2/Generate both practice decks")]
        public static void Generate()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
                return;
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())
                return;
            string source = TrialBuilder.Dir + "/SeaTrial.unity";
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(source))
                throw new InvalidOperationException("Generate Sea Trial first.");
            if (!AssetDatabase.IsValidFolder(Dir))
                AssetDatabase.CreateFolder(TrialBuilder.Dir, "Processing");
            var go = new GameObject("ProcessingPeer");
            go.AddComponent<NetworkObject>();
            go.AddComponent<ProcessingPeer>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(go, Dir + "/ProcessingPeer.prefab");
            Object.DestroyImmediate(go);
            if (!prefab)
                throw new InvalidOperationException("Practice prefab");
            foreach (bool big in new[] { true, false })
            {
                var scene = EditorSceneManager.OpenScene(source);
                // Save as a new active scene BEFORE altering any object.
                if (!EditorSceneManager.SaveScene(scene, big ? Big : Small))
                    throw new InvalidOperationException("Practice copy");
                var trial = Object.FindFirstObjectByType<SeaTrial>();
                var demo = new GameObject("Processing practice").AddComponent<ProcessingDeck>();
                demo.heron = big;
                demo.ship = trial.view;
                demo.eyes = trial.eyes;
                demo.sea = trial.ocean;
                demo.net = trial.net;
                demo.transport = trial.transport;
                demo.net.NetworkConfig = new NetworkConfig
                {
                    NetworkTransport = demo.transport,
                    PlayerPrefab = prefab,
                    EnableSceneManagement = false,
                    ConnectionApproval = true,
                    TickRate = 50,
                    ProtocolVersion = (ushort)(big ? 1202 : 1201)
                };
                EditorUtility.SetDirty(demo.net);
                demo.ship.fish.gameObject.SetActive(false);
                if (demo.ship.tote)
                    demo.ship.tote.gameObject.SetActive(false);
                if (trial.harbor)
                    trial.harbor.gameObject.SetActive(false);
                if (trial.inlet)
                    trial.inlet.gameObject.SetActive(false);
                trial.vessel.gameObject.SetActive(false);
                Object.DestroyImmediate(trial.gameObject);
                demo.templates = new GameObject("Processing models").transform;
                demo.templates.gameObject.SetActive(false);
                foreach (string key in "well stop basket board bin guide sort cut chill cleats blade snag chest out tote cap frost silver cod loin glove knife scoop".Split(' '))
                    Bake(key, demo.templates);
                if (!EditorSceneManager.SaveScene(scene))
                    throw new InvalidOperationException("Practice save");
            }
            AssetDatabase.SaveAssets();
        }
        [MenuItem("Minnow/Processing 1.2/Build both Windows trials")]
        public static void Build()
        {
            foreach (string path in new[] { Small, Big })
            {
                var report = BuildPipeline.BuildPlayer(new[] { path }, "Build/Processing/" + System.IO.Path.GetFileNameWithoutExtension(path) + "/Trial.exe",
                    BuildTarget.StandaloneWindows64, BuildOptions.Development);
                if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
                    throw new InvalidOperationException(path);
            }
        }
        static void Bake(string key, Transform parent)
        {
            var model = new GameObject(key).transform;
            model.SetParent(parent, false);
            // One mesh per material instead of hundreds of child renderers.
            foreach (var group in Kit.Make(key).GroupBy(p => p.material))
            {
                var pieces = group.Select(p =>
                {
                    var go = GameObject.CreatePrimitive(p.shape == "tube" ? PrimitiveType.Cylinder : p.shape == "oval" ? PrimitiveType.Sphere : PrimitiveType.Cube);
                    var mesh = go.GetComponent<MeshFilter>().sharedMesh;
                    Object.DestroyImmediate(go);
                    return new CombineInstance
                    {
                        mesh = mesh,
                        transform = Matrix4x4.TRS(new Vector3(p.x, p.y, p.z),
                        Quaternion.Euler(p.rx, p.ry, p.rz), new Vector3(p.w, p.shape == "tube" ? p.h * .5f : p.h, p.d))
                    };
                }).ToArray();
                string path = Dir + "/" + key + "-" + group.Key + ".asset";
                var combined = AssetDatabase.LoadAssetAtPath<Mesh>(path);
                bool fresh = !combined;
                if (fresh)
                    combined = new Mesh();
                else
                    combined.Clear();
                combined.indexFormat = IndexFormat.UInt32;
                combined.CombineMeshes(pieces);
                if (fresh)
                    AssetDatabase.CreateAsset(combined, path);
                else
                    EditorUtility.SetDirty(combined);
                string paint = Dir + "/" + group.Key + ".mat";
                var mat = AssetDatabase.LoadAssetAtPath<Material>(paint);
                if (!mat)
                {
                    mat = new Material(Shader.Find("HDRP/Lit"));
                    ColorUtility.TryParseHtmlString("#" + group.Key, out var color);
                    mat.SetColor("_BaseColor", color);
                    mat.SetFloat("_Metallic", group.Key == "779094" || group.Key == "C5D2CC" ? .65f : .08f);
                    mat.SetFloat("_Smoothness", .49f);
                    AssetDatabase.CreateAsset(mat, paint);
                }
                var child = new GameObject(group.Key);
                child.transform.SetParent(model, false);
                child.AddComponent<MeshFilter>().sharedMesh = combined;
                child.AddComponent<MeshRenderer>().sharedMaterial = mat;
            }
        }
    }
}
