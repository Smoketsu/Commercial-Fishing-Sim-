using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Minnow.Pots
{
    public static class NorthboundPairMenu
    {
        [MenuItem("Minnow/Trials/Build Northbound LAN Windows")]
        public static void Build()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode) return;
            var scene=UnityEngine.SceneManagement.SceneManager.GetActiveScene();
            var rig=Object.FindFirstObjectByType<NorthboundCrew>();
            if (!rig || rig.gameObject.scene!=scene || !rig.paint || !rig.vessel || string.IsNullOrEmpty(scene.path))
                throw new System.InvalidOperationException("Open the generated LAN pair scene first.");
            if(!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions {
                scenes=new[]{scene.path}, target=BuildTarget.StandaloneWindows64,
                locationPathName="Build/NorthboundPair/NorthboundPair.exe",options=BuildOptions.Development
            });
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new System.InvalidOperationException("LAN pair build failed. Inspect the build report.");
        }

        [MenuItem("Minnow/Trials/Northbound 2.0 LAN pair")]
        public static void Open()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) return;
            string src=EditorUtility.OpenFilePanel("Choose StageR6 output","", "bytes");
            if (string.IsNullOrEmpty(src) || !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            Stage(src);
        }

        public static void Batch()
        {
            if(!Application.isBatchMode) throw new System.InvalidOperationException("Use -batchmode in a disposable project.");
            var args=System.Environment.GetCommandLineArgs();
            int i=System.Array.IndexOf(args,"-nbDeck");
            if(i<0 || i+1>=args.Length) throw new System.ArgumentException("Missing -nbDeck path");
            Stage(args[i+1]);
            Build();
        }

        // src: the NB07 deck file that Tools/CrabPots/StageR6.py makes. Returns the path of the new scene.
        internal static string Stage(string src)
        {
            using(var file=new System.IO.BinaryReader(System.IO.File.OpenRead(src)))
                if(file.ReadUInt32()!=0x3730424e) throw new System.IO.InvalidDataException("Regenerate NB07 with StageR6.py");
            string dir=AssetDatabase.GUIDToAssetPath(AssetDatabase.CreateFolder("Assets","NorthboundPair"));
            if (string.IsNullOrEmpty(dir)) throw new System.IO.IOException("Cannot create trial folder");
            string dest=dir+"/Northbound.deck.bytes";
            System.IO.File.Copy(src,dest,false);
            AssetDatabase.ImportAsset(dest,ImportAssetOptions.ForceSynchronousImport);
            var shader=Shader.Find("HDRP/Unlit");
            if (!shader) throw new System.InvalidOperationException("Import the HDRP template first.");
            var paint=new Material(shader);
            AssetDatabase.CreateAsset(paint,dir+"/Northbound.mat");
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var crew=new GameObject("Northbound R6 LAN").AddComponent<NorthboundCrew>();
            crew.vessel=AssetDatabase.LoadAssetAtPath<TextAsset>(dest);
            crew.paint=paint;
            if (!crew.vessel || !EditorSceneManager.SaveScene(scene,dir+"/Pair.unity"))
                throw new System.InvalidOperationException("Could not stage Northbound LAN scene.");
            Selection.activeGameObject=crew.gameObject;
            Debug.Log("Build only "+dir+"/Pair.unity for both peers.");
            return dir+"/Pair.unity";
        }
    }
}
