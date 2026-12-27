using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using UnityEngine.SceneManagement;

namespace Minnow.Editor
{
    /// <summary>
    /// Stops every player build that would pack a Sea Trial or packing practice scene generated before a model or a coast's textures were added.
    /// </summary>
    sealed class SceneAgeCheck : IProcessSceneWithReport
    {
        public int callbackOrder=>0;                             // Order among such checks. It makes no difference here.
        // Unity calls this for each scene it packs. scene: that scene. report: the build, or null when only entering Play mode.
        public void OnProcessScene(Scene scene,BuildReport report)
        {
            if(report==null)return;                              // SeaTrial.Awake and ProcessingDeck.Awake refuse in Play mode.
            foreach(var practice in scene.GetRootGameObjects().SelectMany(root=>root.GetComponentsInChildren<Processing.ProcessingDeck>(true)))
                if(!practice.HasGlove)
                    throw new BuildFailedException("Generate the packing practice again. "+scene.path+" has no WorkGlove.");
            foreach(var trial in scene.GetRootGameObjects().SelectMany(root=>root.GetComponentsInChildren<SeaTrial>(true)))
            {
                string missing=trial.view.MissingGear() ?? (trial.inlet && trial.inlet.Outdated?"the quay workers' newest parts":null); // What this scene was generated without.
                if(missing!=null)
                    throw new BuildFailedException("Generate Sea Trial again. "+scene.path+" has no "+missing+".");
                if(!TrialBuilder.Glows(trial.view.panel?trial.view.panel.sharedMaterial:null) || !TrialBuilder.Glows(trial.view.heronDials))
                    throw new BuildFailedException("Generate Sea Trial again. The dials of the Tin Minnow or the Blue Heron would be blank white.");
                if(!trial.ocean.surf)
                    throw new BuildFailedException("Generate Sea Trial again. The sea would have no white water along the coasts.");
                // Off in a project last generated before the graphics levels. Low would then draw at full size without a word.
                if(!(GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset hd) || !hd.currentPlatformRenderPipelineSettings.dynamicResolutionSettings.enabled)
                    throw new BuildFailedException("Generate Sea Trial again. The project can't draw a smaller picture for Low and Medium graphics.");
                if(!trial.icePier || trial.iceSurfaces==null || trial.iceSurfaces.Length!=IceArt.Surfaces.Length || trial.iceSurfaces.Any(m=>!m))
                    throw new BuildFailedException("Generate Sea Trial again. Ice Strait's textures or pier gear are missing or incomplete.");
                foreach(var region in new[]{RegionId.BellBank,RegionId.WhiteShelf,RegionId.TheSounding,RegionId.NoioBay})
                    if(!Painted(region))
                        throw new BuildFailedException("Generate Sea Trial again. The textures of "+region+" are missing or incomplete.");
                if(!SoundingView.Whole(AssetDatabase.LoadAssetAtPath<CoastSurfaces>(TrialBuilder.KitPath(RegionId.TheSounding)).pier))
                    throw new BuildFailedException("Generate Sea Trial again. The Sounding's detailed models are missing or older than the game.");
            }
        }
        // Whether a region's textures were generated in full. The scene doesn't hold them, so without this check the coast would just be grey.
        static bool Painted(RegionId region)
        {
            var kit=AssetDatabase.LoadAssetAtPath<CoastSurfaces>(TrialBuilder.KitPath(region));
            return kit && kit.materials!=null && kit.materials.Length>0 && kit.materials.All(m=>m) && (region!=RegionId.WhiteShelf || kit.scans) && (region!=RegionId.NoioBay || kit.materials.Length==NoioLand.Surfaces.Length) && (region!=RegionId.BellBank || kit.pier && kit.pier.transform.Find("Mark Sign") && kit.pier.transform.Find("FishTubSling") && kit.pier.transform.Find("LaidUpSeiner") && kit.pier.transform.Find("IceCart") && kit.materials.Length==BellFinish.Kinds.Length+BellArt.Surfaces.Length);
        }
    }
}
