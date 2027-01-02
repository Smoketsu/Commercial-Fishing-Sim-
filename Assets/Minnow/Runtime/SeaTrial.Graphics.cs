using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
namespace Minnow
{
    // Graphics level and motion blur. Every value is this player's own, and nothing here changes the waves or the rules.
    public sealed partial class SeaTrial
    {
        const string GraphicsPref="minnow.graphics",BlurPref="minnow.blur",RaysPref="minnow.rays"; // Where the choices are kept. Written only when the player picks.
        static readonly string[] levelNames={"Low","Medium","High"};        // In the order of GraphicsLevel.
        // Parts of the picture that Low and Medium leave out.
        static readonly FrameSettingsField[] extras={FrameSettingsField.SSAO,FrameSettingsField.ContactShadows,
            FrameSettingsField.Volumetrics,FrameSettingsField.SSR,FrameSettingsField.TransparentSSR};
        static float pictureScale=100;   // Percent of the screen's size the 3D picture is drawn at. HDRP asks for it every frame.
        GraphicsLevel graphics;          // The level in use.
        bool blur;                       // Smears the picture while it moves. Off unless the player turns it on.
        Volume shadowRules;              // How many layers the sun's shadow has, and how far it reaches.
        Volume haze;                     // Lights the fog near the eye, on High only. Off behind the menu, whose picture was matched without it.
        const float HazeReach=100;       // Metres from the eye to where the light in the fog ends. Farther off the fog keeps one even color. A longer reach makes the beams coarser.

        Volume tracer;                   // Turns mirrors in the sea and on wet decks into ray-traced ones. Null until they are first wanted.
        bool rays;                       // The player wants them. They show on High only.
        const float RayReach=600;        // Metres a ray flies before it shows the sky instead. Enough for the far side of every harbor.
        /// <summary>This computer's card can trace rays, and Sea Trial was generated with ray tracing allowed.</summary>
        public static bool CanTrace=>SystemInfo.supportsRayTracing &&
            GraphicsSettings.currentRenderPipeline is HDRenderPipelineAsset hd && hd.currentPlatformRenderPipelineSettings.supportRayTracing;

        // The level the player picked, or the one that suits this computer.
        static GraphicsLevel FirstLevel()
        {
            int kept=PlayerPrefs.GetInt(GraphicsPref,-1);                   // -1: never picked on this computer.
            return kept>=0 && kept<levelNames.Length ? (GraphicsLevel)kept:
                GraphicsChoice.Suggest(SystemInfo.graphicsDeviceName,SystemInfo.graphicsMemorySize);
        }
        // Before the splash screen, because the first scene's pictures are already in memory at BeforeSceneLoad.
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSplashScreen)]
        static void FirstPictures()
        {
#if UNITY_EDITOR
            int before=QualitySettings.globalTextureMipmapLimit;            // The project's own value. The Editor would keep the game's.
            Application.quitting+=()=>SizePictures(before);
#endif
            var level=FirstLevel();
            SizePictures(GraphicsChoice.Of(level).Halved);
            Debug.Log($"Pictures at the start for {level}");                // Must name the level that PrepareGraphics logs later, or the choice can't be read this early.
        }
        // halved: see GraphicsChoice. A change loads every picture again, so only when it differs. Signs and menus are left out by their import settings.
        static void SizePictures(int halved)
        {
            if(QualitySettings.globalTextureMipmapLimit!=halved)QualitySettings.globalTextureMipmapLimit=halved;
        }

        void PrepareGraphics()
        {
            var level=FirstLevel();
            Debug.Log($"Graphics {level} on {SystemInfo.graphicsDeviceName}, {SystemInfo.graphicsMemorySize} MB");
            QualitySettings.maxQueuedFrames=1;                              // Finished frames that may wait for the card. Each one shows the mouse later.
            DynamicResolutionHandler.SetDynamicResScaler(()=>pictureScale,DynamicResScalePolicyType.ReturnsPercentage);
            UseGraphics(level,PlayerPrefs.GetInt(BlurPref,0)!=0,PlayerPrefs.GetInt(RaysPref,0)!=0);
        }
        /// <summary>Draws at this level from the next frame on. Does not save it.</summary>
        /// <param name="level">Low, Medium or High.</param>
        /// <param name="smear">Motion blur.</param>
        /// <param name="trace">Ray-traced mirrors. Only High draws them, and only on a card that can.</param>
        public void UseGraphics(GraphicsLevel level,bool smear,bool trace=false)
        {
            graphics=level;blur=smear;rays=trace;
            var choice=GraphicsChoice.Of(level);
            Trace(trace && choice.Extras && CanTrace);
            pictureScale=choice.Scale;SizePictures(choice.Halved);
            if(eyes.TryGetComponent(out HDAdditionalCameraData view))
            {
                view.customRenderingSettings=true;
                view.allowDynamicResolution=choice.Scale<100;               // At full size the upscaler would only cost time.
                view.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.MotionBlur]=true;
                view.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.MotionBlur,smear);
                // The enlarging works on every pixel of the screen, however small the picture before it.
                view.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.Bloom]=!choice.Polish;
                view.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.Bloom,choice.Polish);
                DynamicResolutionHandler.SetUpscaleFilter(eyes,choice.Polish ? DynamicResUpscaleFilter.EdgeAdaptiveScalingUpres:DynamicResUpscaleFilter.CatmullRom);
                foreach(var field in extras)
                {
                    view.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)field]=!choice.Extras ||
                        field is FrameSettingsField.SSR or FrameSettingsField.TransparentSSR; // Without a mark the project decides, and it leaves reflections on water off.
                    view.renderingPathCustomFrameSettings.SetEnabled(field,choice.Extras);
                }
            }
            if(ocean.sun && ocean.sun.TryGetComponent(out HDAdditionalLightData sun))sun.SetShadowResolution(choice.ShadowPixels);
            ocean.water.tessellation=choice.FineWater;
            if(!haze)
            {
                haze=new GameObject("Light in the fog").AddComponent<Volume>();
                haze.transform.SetParent(transform,false);
                haze.isGlobal=true;haze.priority=310;                       // Above the sea's own. It leaves the fog's thickness to the weather.
                var fog=haze.profile.Add<Fog>();                            // A copy of its own, gone with the scene.
                fog.enableVolumetricFog.Override(true);
                fog.depthExtent.Override(HazeReach);
                fog.anisotropy.Override(.5f);                               // 0 glows the same from all sides, 1 only toward the light. Some, so that beams stand out against the sun.
                fog.denoisingMode.Override(FogDenoisingMode.Gaussian);      // Evens out the grain within one frame. Using earlier frames leaves ghosts behind a moving boat.
                fog.quality.Override((int)ScalableSettingLevelParameter.Level.Medium); // HDRP's middle grid: finer costs more on the graphics card.
            }
            haze.gameObject.SetActive(choice.Extras);
            LampGlow.Draw(choice.Extras);
            if(inlet)inlet.lowDetail=!choice.FineShore;
            if(!shadowRules)
            {
                shadowRules=new GameObject("Graphics level").AddComponent<Volume>();
                shadowRules.transform.SetParent(transform,false);
                shadowRules.isGlobal=true;shadowRules.priority=300;         // Above the sea's and the menu's own.
                shadowRules.profile.Add<HDShadowSettings>();                // A copy of its own, gone with the scene.
            }
            if(shadowRules.profile.TryGet(out HDShadowSettings shadows))
            {
                shadows.cascadeShadowSplitCount.Override(choice.ShadowLayers);
                shadows.maxShadowDistance.Override(choice.ShadowReach);
                // Where the first three layers end, as shares of the reach: 8, 25 and 100 m on High, so that its long reach does not blur the shadows near the eye.
                bool far=choice.ShadowReach>300;                            // Low and Medium keep HDRP's usual shares.
                shadows.cascadeShadowSplit0.Override(far ? .016f:.05f);
                shadows.cascadeShadowSplit1.Override(far ? .05f:.15f);
                shadows.cascadeShadowSplit2.Override(far ? .2f:.3f);
            }
        }
        // Switches ray-traced mirrors on or off. HDRP then first follows each mirrored ray through the picture, as without them, and traces it through
        // the real scene only where it leaves the picture. So things the camera does not see are mirrored too. Guide: Docs/Ray-Tracing.md.
        void Trace(bool on)
        {
            if(eyes.TryGetComponent(out HDAdditionalCameraData view))
            {
                view.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.RayTracing]=true;
                view.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.RayTracing,on);
            }
            if(on && !tracer)
            {
                tracer=new GameObject("Ray-traced mirrors").AddComponent<Volume>();
                tracer.transform.SetParent(transform,false);
                tracer.isGlobal=true;tracer.priority=320;                   // Above the sea's own, whose mirrors see only the picture.
                var mirror=tracer.profile.Add<ScreenSpaceReflection>(true); // true: every number below counts. Some can't be marked one by one.
                mirror.tracing.value=RayCastingMode.Mixed;
                mirror.mode.value=RayTracingMode.Performance;
                mirror.quality.levelAndOverride=(0,true);                   // true: these numbers, not the ones of the project's quality tier.
                mirror.minSmoothness=.78f;mirror.smoothnessFadeStart=.88f;  // As in TrialBuilder: no mirror below the first, a full one above the second.
                mirror.rayLength=RayReach;
                mirror.rayMaxIterationsRT=64;                               // Most steps through the picture before the ray is traced.
                mirror.fullResolution=true;                                 // One ray for each pixel. HDRP smooths no mirrors on water, so with fewer rays the sea far off turned into bright squares.
            }
            if(tracer)tracer.gameObject.SetActive(on);
        }
        // Part of the settings, in the main menu and in the F1 menu.
        void GraphicsOptions()
        {
            MenuLook.Title("Graphics");
            int level=MenuLook.Row((int)graphics,levelNames);              // The one clicked, or the one in use.
            bool smear=MenuLook.Switch(blur,"Motion blur");
            bool trace=graphics==GraphicsLevel.High && CanTrace ? MenuLook.Switch(rays,"Ray-traced reflections"):rays; // Not offered where it can't show.
            if(level==(int)graphics && smear==blur && trace==rays)return;
            UseGraphics((GraphicsLevel)level,smear,trace);
            PlayerPrefs.SetInt(GraphicsPref,level);PlayerPrefs.SetInt(BlurPref,smear ? 1:0);PlayerPrefs.SetInt(RaysPref,trace ? 1:0);
        }
    }
}
