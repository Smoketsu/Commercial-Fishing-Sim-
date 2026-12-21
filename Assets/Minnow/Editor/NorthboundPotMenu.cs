using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Minnow.Pots
{
    public static class NorthboundPotMenu
    {
        [MenuItem("Minnow/Trials/Northbound 2.0 continuous haul")]
        static void Open()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode ||
                !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            Selection.activeGameObject = new GameObject("Northbound / practice only",typeof(NorthboundPotTrial));
        }
    }
}
