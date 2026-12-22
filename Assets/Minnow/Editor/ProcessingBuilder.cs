using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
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
                    ProtocolVersion = (ushort)(big ? 1212 : 1211)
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
                foreach (string key in "well stop basket board bin guide sort cut chill cleats blade snag chest out tote cap frost loin glove knife scoop".Split(' '))
                    Bake(key, demo.templates);
                Fish("silver", "AtlanticMackerel", demo.templates);
                Fish("cod", "AtlanticCod", demo.templates);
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
        // Builds a catch template from the detailed fish used in species practice.
        // key: template name ProcessingDeck looks up. species: file name in Marine/Art. parent: holder of all templates.
        static void Fish(string key, string species, Transform parent)
        {
            const string art = "Assets/Minnow/Marine/Art/";
            var model = new GameObject(key).transform;           // template root, copied for every fish on deck
            model.SetParent(parent, false);
            string paint = Dir + "/" + species + ".mat";         // saved material holding the painted skin
            var mat = AssetDatabase.LoadAssetAtPath<Material>(paint);
            if (!mat)
            {
                mat = new Material(Shader.Find("HDRP/Lit"));
                AssetDatabase.CreateAsset(mat, paint);
            }
            var skin = AssetDatabase.LoadAssetAtPath<Texture2D>(art + species + ".png");
            if (!skin)
                throw new InvalidOperationException("Missing fish skin " + species);
            mat.SetTexture("_BaseColorMap", skin);
            mat.SetFloat("_Smoothness", .6f);                    // wet skin
            mat.SetFloat("_DoubleSidedEnable", 1);               // fins are single sheets seen from both sides
            HDMaterial.ValidateMaterial(mat);
            EditorUtility.SetDirty(mat);
            // Full detail for a fish in hand, a lighter copy for the trays, and the simple schooling version far away.
            string[] names = { "Near", "Tray", "Far" };          // child object names, nearest first
            string[] files = { "", "Tray", "Shoal" };            // ending of each version's file name in Marine/Art
            var levels = new Renderer[names.Length];             // one drawn version per distance
            for (int i = 0; i < levels.Length; i++)
            {
                var child = new GameObject(names[i]);
                child.transform.SetParent(model, false);
                child.AddComponent<MeshFilter>().sharedMesh = FishMesh(art + species + files[i] + ".bytes", Dir + "/" + key + "-" + names[i].ToLowerInvariant() + ".asset");
                levels[i] = child.AddComponent<MeshRenderer>();
                levels[i].sharedMaterial = mat;
            }
            // Numbers are the fraction of screen height a fish fills: full detail above .8 (about arm's length), tray version above .08, never hidden.
            var lod = model.gameObject.AddComponent<LODGroup>();
            lod.SetLODs(new[] { new LOD(.8f, new[] { levels[0] }), new LOD(.08f, new[] { levels[1] }), new LOD(0, new[] { levels[2] }) });
            lod.RecalculateBounds();
        }
        // Reads one fish file into a still mesh. source: file to read. path: where the finished mesh is saved.
        static Mesh FishMesh(string source, string path)
        {
            const float length = .48f, nose = .22f, drop = .0115f, flat = .036f, side = .0065f; // metres: fish length, nose position ahead of the tray centre, how far a flat fish sits below an upright one, half its body width, and the sideways shift that centres its fins in the tray
            var raw = AssetDatabase.LoadAssetAtPath<TextAsset>(source);
            if (!raw)
                throw new InvalidOperationException("Missing fish " + source);
            using var r = new System.IO.BinaryReader(new System.IO.MemoryStream(raw.bytes));
            Vector3 Point() => new Vector3(r.ReadSingle(), r.ReadSingle(), r.ReadSingle());
            int count = r.ReadInt32(), faces = r.ReadInt32();    // number of points and triangles
            for (int i = 0; i < 14; i++)
                Point();                                         // skeleton joints, unused on a still fish
            var points = new Vector3[count];
            var normals = new Vector3[count];
            var uv = new Vector2[count];                         // position of each point on the painted skin
            for (int i = 0; i < count; i++)
            {
                // The file has the nose at x = 0 and tail at x = 1. Turn it so the nose faces +X, as the sorting table expects,
                // and lay it on its side with its back toward +Z, as a dead fish lies. Fins underneath fold flat against the tray.
                var p = Point();
                points[i] = new Vector3(nose - p.x * length, Mathf.Max(p.z * length, -flat) - drop, p.y * length - side);
                var n = Point();
                normals[i] = new Vector3(-n.x, n.z, n.y);
                uv[i] = new Vector2(r.ReadSingle(), r.ReadSingle());
                r.ReadSingle();                                  // joint number, unused on a still fish
            }
            var triangles = new int[faces * 3];
            for (int i = 0; i < faces; i++)
            {
                for (int j = 0; j < 3; j++)
                    triangles[i * 3 + j] = r.ReadInt32();
                r.ReadInt32();                                   // surface type, unused because one material covers the fish
            }
            var mesh = AssetDatabase.LoadAssetAtPath<Mesh>(path);
            if (!mesh)
            {
                mesh = new Mesh();
                AssetDatabase.CreateAsset(mesh, path);
            }
            mesh.Clear();
            mesh.vertices = points;
            mesh.normals = normals;
            mesh.uv = uv;
            mesh.triangles = triangles;
            mesh.RecalculateTangents();
            mesh.RecalculateBounds();
            EditorUtility.SetDirty(mesh);
            return mesh;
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
