using System.Linq;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine.SceneManagement;

namespace Minnow.Editor
{
    /// <summary>
    /// Stops every player build that would pack a Sea Trial scene generated before a model was added.
    /// </summary>
    sealed class SceneAgeCheck : IProcessSceneWithReport
    {
        public int callbackOrder=>0;                             // Order among such checks. It makes no difference here.
        // Unity calls this for each scene it packs. scene: that scene. report: the build, or null when only entering Play mode.
        public void OnProcessScene(Scene scene,BuildReport report)
        {
            if(report==null)return;                              // SeaTrial.Awake refuses in Play mode.
            foreach(var trial in scene.GetRootGameObjects().SelectMany(root=>root.GetComponentsInChildren<SeaTrial>(true)))
            {
                string missing=trial.view.MissingGear();         // Models this scene was generated without.
                if(missing!=null)
                    throw new BuildFailedException("Generate Sea Trial again. "+scene.path+" has no "+missing+".");
            }
        }
    }
}
