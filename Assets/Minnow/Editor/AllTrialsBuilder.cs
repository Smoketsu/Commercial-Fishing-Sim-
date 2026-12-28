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
            // Add new trials at the end, because "-trial <number>" counts from the top.
            new[]{"Live crab tank","Keeping crab alive through power and pipe faults.",TankBuilder.Scene},
            new[]{"Deck pushers","Pushing a spilled catch into the hatch.",SpillBuilder.Scene},
            new[]{"White Shelf icing","Breaking and clearing ice before the boat leans.",IcingBuilder.Scene},
            new[]{"Northbound walk","The whole 34 m crab boat on foot. One player.",TrialBuilder.Dir+"/Northbound/NorthboundWalk.unity"},
        };

        // Generates every scene again, then builds them without Unity's development mode. Stops if any trial is missing.
        // Unity.exe -batchmode -quit -executeMethod Minnow.Editor.AllTrialsBuilder.Release -nbFull <Ready/Full folder> -nbDeck <deck file>
        // Add -nbVersion <number> for a build that players get and that updates itself, see Docs/Updates.md.
        // Docs/Release-Build.md explains the other two options. Without them the last imported ship and pot deck are used again.
        [MenuItem("Minnow/Build release with every trial (Windows)")]
        public static void Release()
        {
#if MINNOW_NO_TEST_MENU
            throw new System.InvalidOperationException("Remove MINNOW_NO_TEST_MENU first. It leaves out the test tools.");
#else
            if(EditorApplication.isPlayingOrWillChangePlaymode)throw new System.InvalidOperationException("Stop Play Mode first.");
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return;
            // Every input is checked before anything is deleted.
            // The game reads this same value before it asks for a join code.
            if(string.IsNullOrEmpty(Application.cloudProjectId))
                throw new System.InvalidOperationException("Link this project to Unity Cloud first, or join codes will not work. See Docs/Online-Play.md.");
            string full=Option("-nbFull"),deck=Option("-nbDeck"),pots=null;
            if(full==null&&!NorthboundWalkBuilder.Imported)
            {
                if(Application.isBatchMode)throw new System.InvalidOperationException("The Northbound was never imported. Add -nbFull <Ready/Full folder>.");
                full=EditorUtility.OpenFolderPanel("Choose Tools/Northbound/R6/FBX/Ready/Full","","");
                if(string.IsNullOrEmpty(full))return;
            }
            int version=0;                                       // 0: a test build, which never updates itself.
            string number=Option("-nbVersion");
            if(number!=null)
            {
                if(!int.TryParse(number,out version)||version<1)throw new System.ArgumentException("-nbVersion takes a whole number, such as 36.");
                UpdateBuilder.PublicKey();                       // Stops here when there is no key.
            }
            if(full!=null)NorthboundWalkBuilder.CheckKit(full);
            if(deck!=null&&!System.IO.File.Exists(deck))throw new System.IO.FileNotFoundException("No pot deck file",deck);
            if(deck==null&&(pots=Pots())==null)throw new System.InvalidOperationException("No Northbound pot scene. Add -nbDeck <deck file>.");
            // Old copies go first, so a generator that fails cannot pass off its last scene as new.
            // It also keeps Bell Bank's name, which Unity would otherwise change to "BellBank 1".
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            foreach(var t in Trials)
            {
                if(t[2]==null)continue;
                AssetDatabase.DeleteAsset(t[2]);
                if(System.IO.File.Exists(t[2]))throw new System.IO.IOException("Cannot delete the old scene "+t[2]);
            }
            // The ship comes before Sea Trial, which is where the main game looks for her. Most others copy Sea Trial.
            NorthboundWalkBuilder.Create(full);
            TrialBuilder.Generate();
            BellBuilder.Build();
            HeronBuilder.Generate();
            ProcessingBuilder.Generate();
            TankBuilder.Generate();
            SpillBuilder.Generate();
            IcingBuilder.Generate();
            if(deck!=null)pots=Minnow.Pots.NorthboundPairMenu.Stage(deck);
            // These two are in assemblies this one cannot name.
            foreach(string item in new[]{"Minnow/Longline/Generate Needle Sound practice","Minnow/Marine 1.8/Generate catch practice"})
                if(!EditorApplication.ExecuteMenuItem(item))throw new System.InvalidOperationException("Missing menu command "+item);
            Package(true,pots,version);
#endif
        }
        // The word after a launch option, or null when the option is not there. An option without its word is a mistake.
        public static string Option(string name)
        {
            var args=System.Environment.GetCommandLineArgs();
            int at=System.Array.IndexOf(args,name);
            if(at<0)return null;
            if(at+1>=args.Length||args[at+1]==""||args[at+1].StartsWith("-"))throw new System.ArgumentException("Missing the path after "+name);
            return args[at+1];
        }
        // The pot scene is staged into a folder Unity may rename, so find it by name; newest wins. Null when there is none.
        static string Pots()=>AssetDatabase.FindAssets("Pair t:Scene").Select(AssetDatabase.GUIDToAssetPath)
            .Where(p=>p.Contains("/NorthboundPair")&&p.EndsWith("/Pair.unity"))
            .OrderBy(p=>System.IO.File.GetLastWriteTimeUtc(p)).LastOrDefault();

        [MenuItem("Minnow/Build all trials in one player (Windows)")]
        public static void Build()=>Package(false,Pots());

        // release: false makes the development build and leaves out missing trials. True needs every trial.
        // pots: the Northbound pot scene, or null when there is none.
        // version: the number of a build for players, or 0 for one that never updates itself.
        static void Package(bool release,string pots,int version=0)
        {
            var menu=MakeMenu(release,pots);
            if(menu==null)return;
            string folder=version>0?UpdateBuilder.BuildFolder(version):release?"Build/Release":"Build/AllTrials"; // inside the Unity project
            if(version>0)
            {
                FileUtil.DeleteFileOrDirectory(folder);      // Whatever is left there from an earlier try would be sent to every player.
                if(System.IO.Directory.Exists(folder))throw new System.InvalidOperationException("Could not empty "+folder+". Close what uses it and try again.");
            }
            System.IO.Directory.CreateDirectory(folder);
            // A numbered build stays unpacked. In packed data one change shifts all that comes after it, so updates would be several times larger.
            var report=BuildPipeline.BuildPlayer(new[]{Menu}.Concat(menu.scenes).ToArray(),folder+"/Minnow.exe",
                BuildTarget.StandaloneWindows64,!release?BuildOptions.Development:version>0?BuildOptions.None:BuildOptions.CompressWithLz4HC);
            if(report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new System.InvalidOperationException("All trials build failed. Inspect the Console.");
            if(version>0)Updater.Stamp(folder+"/Minnow_Data",version,UpdateBuilder.PublicKey());
            Debug.Log((release?"Release":"All trials")+" built: "+string.Join(", ",menu.titles));
        }

        [MenuItem("Minnow/Make the main menu scene")]
        public static void MenuOnly(){MakeMenu(false,Pots());}

        /// <summary>Saves the main menu's scene and returns its menu, or null when the editor is busy or the person cancelled.</summary>
        /// <param name="release">True stops when any trial has no scene.</param>
        /// <param name="pots">The Northbound pot scene, or null when there is none.</param>
        public static TrialMenu MakeMenu(bool release,string pots)
        {
            if(EditorApplication.isPlayingOrWillChangePlaymode)return null;
            if(!Application.isBatchMode&&!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo())return null;
            var found=new List<string[]>();
            foreach(var t in Trials)
            {
                string path=t[2]??pots;
                if(path!=null&&AssetDatabase.LoadAssetAtPath<SceneAsset>(path))found.Add(new[]{t[0],t[1],path});
                else Debug.LogWarning("All trials: no generated scene for "+t[0]+", left out");
            }
            if(release&&found.Count<Trials.Length)
                throw new System.InvalidOperationException("Release stopped. No scene for: "+
                    string.Join(", ",Trials.Select(t=>t[0]).Except(found.Select(f=>f[0]))));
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
