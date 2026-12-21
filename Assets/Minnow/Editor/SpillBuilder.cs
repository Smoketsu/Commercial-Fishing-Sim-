using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Unity.Netcode;
using Minnow.Spill;
using Object = UnityEngine.Object;

namespace Minnow.Editor
{
    public static class SpillBuilder
    {
        const string Dir = TrialBuilder.Dir + "/DeckSpill";
        public const string Scene = Dir + "/DeckSpill.unity";
        [MenuItem("Minnow/Deck spill/Generate two-player deck")]
        public static void Generate()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            string source = TrialBuilder.Dir + "/SeaTrial.unity";
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(source)) throw new InvalidOperationException("Generate Sea Trial first");
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder(TrialBuilder.Dir, "DeckSpill");
            var scene = EditorSceneManager.OpenScene(source);
            if (!EditorSceneManager.SaveScene(scene, Scene)) throw new InvalidOperationException("Cannot save practice copy");
            var trial = Object.FindFirstObjectByType<SeaTrial>();
            var obj = new GameObject("SpillPeer");
            obj.AddComponent<NetworkObject>();
            obj.AddComponent<SpillPeer>();
            var prefab = PrefabUtility.SaveAsPrefabAsset(obj, Dir + "/SpillPeer.prefab");
            Object.DestroyImmediate(obj);
            if (!prefab) throw new InvalidOperationException("SpillPeer prefab");
            var deck = new GameObject("Deck spill practice").AddComponent<SpillDeck>();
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
                ProtocolVersion = 2816
            };
            EditorUtility.SetDirty(deck.net);
            trial.view.hull.gameObject.SetActive(false);
            if (trial.view.tote) trial.view.tote.gameObject.SetActive(false);
            if (trial.harbor) trial.harbor.gameObject.SetActive(false);
            if (trial.inlet) trial.inlet.gameObject.SetActive(false);
            trial.vessel.gameObject.SetActive(false);
            Object.DestroyImmediate(trial.gameObject);
            string[] colors = { "405863", "1A2C35", "FFAF28", "28B5E4", "CDDFDA", "223638", "1B725D", "98BF83", "B3D1D6", "769CAD", "E86430" };
            deck.paint = Array.ConvertAll(colors, Paint);
            deck.fishMesh = MakeFish();
            EditorUtility.SetDirty(deck);
            if (!EditorSceneManager.SaveScene(scene)) throw new InvalidOperationException("Practice save");
            AssetDatabase.SaveAssets();
        }

        static Material Paint(string hex)
        {
            string path = Dir + "/" + hex + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!mat)
            {
                mat = new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(mat, path);
            }
            ColorUtility.TryParseHtmlString("#" + hex, out var c);
            mat.SetColor("_BaseColor", c);
            mat.SetFloat("_Smoothness", hex == "B3D1D6" || hex == "769CAD" ? .77f : .43f);
            mat.SetFloat("_Metallic", hex == "405863" ? .53f : .12f);
            mat.enableInstancing = true;
            EditorUtility.SetDirty(mat);
            return mat;
        }

        // Tapered body lying on its flank. Forward is the nose.
        static Mesh MakeFish()
        {
            var verts = new List<Vector3>();
            var tris = new List<int>();
            float[] z = { -.165f, -.115f, -.06f, .016f, .09f, .135f, .15f };
            float[] width = { .055f, .012f, .034f, .058f, .045f, .022f, .003f };
            const int sides = 10;
            for (int j = 0; j < z.Length; j++)
                for (int i = 0; i < sides; i++)
                {
                    float a = i * 2 * Mathf.PI / sides;
                    float x = Mathf.Cos(a), y = Mathf.Sin(a);
                    verts.Add(new Vector3(x * width[j], y * (j == 0 ? .004f : width[j] * .68f), z[j] + (j == 0 ? .032f * (1 - Mathf.Abs(x)) : 0)));
                    if (j == 0) continue;
                    int u = j * sides + i, v = j * sides + (i + 1) % sides;
                    tris.AddRange(new[] { u - sides, v - sides, u, u, v - sides, v });
                }
            int end = verts.Count - sides;
            for (int i = 1; i < sides - 1; i++) tris.AddRange(new[] { 0, i + 1, i, end, end + i, end + i + 1 });
            string path = Dir + "/Catch.asset";
            var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if (!mesh) { mesh = new Mesh(); AssetDatabase.CreateAsset(mesh, path); }
            mesh.Clear();
            mesh.SetVertices(verts);
            mesh.SetTriangles(tris, 0);
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            return mesh;
        }

        [MenuItem("Minnow/Deck spill/Build Windows pair")]
        public static void Build()
        {
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(Scene)) throw new InvalidOperationException("Generate deck first");
            var report = BuildPipeline.BuildPlayer(new[] { Scene }, "Build/DeckSpill/Spill.exe",
                BuildTarget.StandaloneWindows64, BuildOptions.Development);
            if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("Deck spill build failed");
        }
    }
}
