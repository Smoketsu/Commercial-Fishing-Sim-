using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Minnow.Editor
{
    /// <summary>Makes an empty studio scene for the CrewFit test.</summary>
    public static class CrewFitScene
    {
        public static void Make()
        {
            AssetDatabase.ImportAsset("Assets/Minnow/Art/Crew",ImportAssetOptions.ImportRecursive);
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var eye=new GameObject("Eye").AddComponent<Camera>();
            if(!CrewArt.Studio(eye))throw new System.Exception("No crew closet");
            AssetDatabase.SaveAssets();
            if(!EditorSceneManager.SaveScene(scene,TrialBuilder.Dir+"/CrewFit.unity"))throw new System.Exception("Scene not saved");
            Debug.Log("CrewFit scene saved");
        }
    }
}
