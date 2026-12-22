using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Minnow.Editor
{
    public static class AllTrialsBuilder
    {
        const string Menu=TrialBuilder.Dir+"/TrialMenu.unity";
        // Scenes are the ones each trial's own generator saves. Missing ones are left out and reported.
        static readonly string[][] Trials={
            new[]{"Tin Minnow","Company game: crew, fishing, grounds, weather.",TrialBuilder.Dir+"/SeaTrial.unity"},
            new[]{"Bell Bank","Night and fog passage practice. One player.",TrialBuilder.Dir+"/BellBank.unity"},
            new[]{"Blue Heron","Second boat, six-seat practice trip.",TrialBuilder.Dir+"/BlueHeron.unity"},
            new[]{"Processing / Minnow deck","Hand and powered fish processing.",TrialBuilder.Dir+"/Processing/Minnow.unity"},
            new[]{"Processing / Heron deck","Processing line on the larger deck.",TrialBuilder.Dir+"/Processing/Heron.unity"},
            new[]{"Needle Sound longline","Baiting, setting and hauling a longline.","Assets/MinnowGeneratedLongline/NeedleSound.unity"},
            new[]{"Northbound crab pots","Two-seat pot set and retrieve.",null},
            new[]{"Marine species practice","Species, swimming and catch practice.","Assets/MinnowMarineLab/CatchPractice.unity"},
        };

        [MenuItem("Minnow/Build all trials in one player (Windows)")]
        public static void Build()
        {
            var menu=MakeMenu();
            if(menu==null)return;
            System.IO.Directory.CreateDirectory("Build/AllTrials");
            var report=BuildPipeline.BuildPlayer(new[]{Menu}.Concat(menu.scenes).ToArray(),"Build/AllTrials/Minnow.exe",
                BuildTarget.StandaloneWindows64,BuildOptions.Development);
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new System.InvalidOperationException("All trials build failed. Inspect the Console.");
            Debug.Log("All trials built: "+string.Join(", ",menu.titles));
        }

        [MenuItem("Minnow/Make the main menu scene")]
        public static void MenuOnly(){MakeMenu();}

        /// <summary>Saves the main menu's scene and returns its menu, or null when the editor is busy or the person cancelled.</summary>
        public static TrialMenu MakeMenu()
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)return null;
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return null;
            // The pot scene is staged into a folder Unity may rename, so find it by name; newest wins.
            string pots=AssetDatabase.FindAssets("Pair t:Scene").Select(AssetDatabase.GUIDToAssetPath)
                .Where(p=>p.Contains("NorthboundPair")).OrderBy(p=>System.IO.File.GetLastWriteTimeUtc(p)).LastOrDefault();
            var found=new List<string[]>();
            foreach(var t in Trials)
            {
                string path=t[2]??pots;
                if(path!=null&&AssetDatabase.LoadAssetAtPath<SceneAsset>(path))found.Add(new[]{t[0],t[1],path});
                else Debug.LogWarning("All trials: no generated scene for "+t[0]+", left out");
            }
            if(found.Count==0)throw new System.InvalidOperationException("Generate the trial scenes first.");
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            // The camera stays behind in this scene; only the menu object survives into a trial.
            var cam=new GameObject("Menu camera",typeof(Camera)).GetComponent<Camera>();
            cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=Color.black;cam.cullingMask=0;
            var menu=new GameObject("Trial menu").AddComponent<TrialMenu>();
            menu.titles=found.Select(f=>f[0]).ToArray();
            menu.notes=found.Select(f=>f[1]).ToArray();
            menu.scenes=found.Select(f=>f[2]).ToArray();
            menu.creator=CrewArt.Studio(cam);
            AssetDatabase.SaveAssets();                          // The crew's materials and the studio light.
            if(!EditorSceneManager.SaveScene(scene,Menu))throw new System.InvalidOperationException("Cannot save the trial menu");
            return menu;
        }
    }
}
