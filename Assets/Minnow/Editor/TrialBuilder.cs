using System;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Object=UnityEngine.Object;

namespace Minnow.Editor
{
    public static class TrialBuilder
    {
        public const string Dir="Assets/MinnowGenerated";
        const string ScenePath=Dir+"/SeaTrial.unity";

        [MenuItem("Minnow/1  Generate and open Sea Trial")]
        public static void Generate()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode) throw new InvalidOperationException("Stop Play Mode first.");
            if (!Application.isBatchMode && !EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
            var hd=GraphicsSettings.currentRenderPipeline as HDRenderPipelineAsset;
            if (hd==null) throw new InvalidOperationException("Select the High Definition 3D template and active HDRP quality level.");
            if (!AssetDatabase.IsValidFolder(Dir)) AssetDatabase.CreateFolder("Assets","MinnowGenerated");
            foreach(string cue in new[]{"Block","Exhaust","Air","Water","Spray","Bilge","Shift","Fender","Winch","Patch","Latch","Ice",
                "Slap0","Slap1","Slap2","Bow0","Bow1","Fish0","Fish1","Fish2",
                "Rigging","RoofRain","PaneRain","BladeOut","BladeBack",
                "Thunder0","Thunder1","WinchRun","Clunk","Groan","Scrape","Splash","Cast","Snap","Shove0","Shove1","Thud","Whoosh","Rev",
                "Dice","Can","Lighter","Smack0","Smack1","AnchorChain"})
            {
                var clip=AssetDatabase.LoadAssetAtPath<AudioClip>("Assets/Minnow/Resources/DeckAudio/"+cue+".wav");
                if(!clip || clip.channels!=1 || clip.frequency!=24000)
                    throw new InvalidOperationException("Missing or invalid 24 kHz mono deck audio: "+cue);
            }
            foreach(string name in FieldAudio.Names)FieldAudio.Load(name);
            EnableWater(hd);
            if (GraphicsSettings.defaultRenderPipeline is HDRenderPipelineAsset defaultHD) EnableWater(defaultHD);
            for (int i=0;i<QualitySettings.names.Length;i++)
                if (QualitySettings.GetRenderPipelineAssetAt(i) is HDRenderPipelineAsset quality) EnableWater(quality);

            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var trial=new GameObject("Sea Trial").AddComponent<SeaTrial>();
            trial.ocean=Environment();
            trial.eyes=CameraRig();
            var boat=trial.vessel=new GameObject("Tin Minnow - host physics").AddComponent<Vessel>();
            boat.tuning=Asset<HullSettings>("Hull");
            boat.seaSettings=trial.ocean.settings;
            boat.body=boat.gameObject.AddComponent<Rigidbody>();
            boat.body.isKinematic=true;
            boat.transform.position=new Vector3(0,.8f,0);
            trial.view=BoatBuilder.Build(boat);
            var glass=trial.view.hull.gameObject.AddComponent<WindshieldView>();
            glass.wetPane=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/WetPane.shader");
            if(!glass.wetPane)throw new InvalidOperationException("Missing WetPane.shader");
            trial.ocean.contact.windshield=glass;
            BuildHeron(trial);
            // Her model is too large for the repository, so it is generated once from the R6 kit. The game works without it.
            trial.view.northbound=AssetDatabase.LoadAssetAtPath<GameObject>(NorthboundWalkBuilder.Prefab);
            if(!trial.view.northbound)Debug.LogWarning("No Northbound in this game. Run Minnow/Northbound/Generate and open walkable ship first, then generate Sea Trial again.");
            BoatBuilder.BuildRecovery(trial);
            trial.harbor=BoatBuilder.BuildHarbor();
            trial.needleSurfaces=BellSurfaceBake.Needle(); // Needle Sound's textures. Gull Inlet's land uses some of them too.
            trial.inlet=InletBuilder.Build(trial.needleSurfaces);
            BindGulls(trial.inlet);
            // The main menu's view. It stays off until SeaTrial shows it, so scenes copied from this one never see it.
            var menu=new GameObject("Main menu view").AddComponent<MenuScene>();
            menu.buoy=AstraModels.Place("MenuBuoy",menu.transform,Vector3.zero);
            MenuAir(menu);
            menu.gameObject.SetActive(false);trial.menuScene=menu;
            CoastKit(RegionId.BellBank,BellSurfaceBake.Build(),null,BellBuilder.Pier()); // Textures of Bell Bank's gear and coast, and the front of her pier.
            CoastKit(RegionId.WhiteShelf,ShelfSurfaceBake.Build(),ShelfSurfaceBake.Scans()); // The White Shelf's textures, and the shapes of its scanned rock.
            CoastKit(RegionId.TheSounding,BellSurfaceBake.Sounding(),null,SoundingBuilder.Gear()); // The Sounding's textures and detailed models.
            CoastKit(RegionId.NoioBay,BellSurfaceBake.Noio(),null); // Noio Bay's sea floor, hills and pier.
            trial.iceSurfaces=BellSurfaceBake.Ice();trial.icePier=IceBuilder.Pier(); // Ice Strait's textures, and the gear on her pier.

            var prefab=new GameObject("CrewPeer");
            prefab.AddComponent<NetworkObject>();
            prefab.AddComponent<CrewPeer>();
            var asset=PrefabUtility.SaveAsPrefabAsset(prefab,Dir+"/CrewPeer.prefab");
            Object.DestroyImmediate(prefab);
            if (!asset) throw new InvalidOperationException("Crew prefab save failed");
            var manager=new GameObject("Network Manager");
            trial.transport=manager.AddComponent<UnityTransport>();
            trial.net=manager.AddComponent<NetworkManager>();
            trial.net.NetworkConfig=new NetworkConfig
            {
                NetworkTransport=trial.transport,PlayerPrefab=asset,TickRate=50,
                EnableSceneManagement=false,ConnectionApproval=true,ProtocolVersion=SeaTrial.Protocol
            };
            EditorUtility.SetDirty(trial.net);
            if (!EditorSceneManager.SaveScene(scene,ScenePath)) throw new InvalidOperationException("Scene save failed");
            EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(ScenePath,true)}
                .Concat(EditorBuildSettings.scenes.Where(s=>s.path!=ScenePath)).ToArray();
            AssetDatabase.SaveAssets();
            Debug.Log("Sea Trial ready. Press Play and select Host company or Host practice.");
        }
        // The Blue Heron's model and materials, and two invisible sheets that keep the sea out of her hold.
        static void BuildHeron(SeaTrial trial)
        {
            var view=trial.view;
            view.heronMesh=HeronBuilder.Model();view.heronSkin=HeronBuilder.Skin(view.heronMesh);
            (view.heronPaint,view.heronGlass,view.heronDials)=HeronBuilder.Materials();
            var dry=AssetDatabase.LoadAssetAtPath<Material>(NorthboundWalkBuilder.Exclusion);
            if(!dry)throw new InvalidOperationException("Missing HDRP water exclusion material");
            // Just under the main deck, for looking down the open ladder hatch.
            var sheet=NorthboundWalkBuilder.Sheet("Heron hold water exclusion",view.hull,dry);
            sheet.localPosition=new Vector3(0,-.2f,-.6f);
            sheet.localRotation=Quaternion.Euler(90,0,0);     // Face up.
            sheet.localScale=new Vector3(5.6f,12.6f,1);       // Beam and length of the hold.
            view.dryHold=sheet.gameObject;view.dryHold.SetActive(false);
            // Across the whole picture while the player is below. 6 cm is just past the camera's near limit.
            var cover=NorthboundWalkBuilder.Sheet("Below deck water exclusion",trial.eyes.transform,dry);
            cover.localPosition=Vector3.forward*.06f;
            view.dryView=cover.gameObject;view.dryView.SetActive(false);
        }
        static void BindGulls(InletView inlet)
        {
            var go=new GameObject("Resident gull calls");
            go.transform.SetParent(inlet.transform,false);
            var g=inlet.gulls=go.AddComponent<InletGulls>();
            g.birds=new Transform[GullCalls.Birds];
            foreach(var p in inlet.parts)
                if(p.kind==InletMotion.Bird && p.id>=0 && p.id<g.birds.Length)g.birds[p.id]=p.pivot;
            if(g.birds.Any(t=>!t))throw new InvalidOperationException("Missing Gull Inlet bird pivot");
            var names=Enum.GetNames(typeof(GullCalls.Take));
            g.calls=new AudioClip[names.Length];
            for(int i=0;i<names.Length;i++)
            {
                string path="Assets/Minnow/Audio/Gulls/Gull"+names[i]+".wav";
                var clip=g.calls[i]=AssetDatabase.LoadAssetAtPath<AudioClip>(path);
                if(!clip || clip.channels!=1 || clip.frequency!=24000)
                    throw new InvalidOperationException("Missing or invalid gull recording "+path);
            }
            var a=g.voice=go.AddComponent<AudioSource>();
            a.playOnAwake=false;a.loop=false;a.spatialBlend=1;a.dopplerLevel=0;
            a.minDistance=5;a.maxDistance=GullCalls.Range;
            a.rolloffMode=AudioRolloffMode.Linear;a.priority=205;
        }

        internal static void EnableWater(HDRenderPipelineAsset hd)
        {
            var settings=hd.currentPlatformRenderPipelineSettings;
            var size=settings.dynamicResolutionSettings;   // Lets a player draw the 3D picture smaller than the screen, see SeaTrial.Graphics.
            bool mirrors=settings.supportSSR && settings.supportSSRTransparent && settings.supportTransparentDepthPrepass; // Boats, cliffs and piers mirrored in the sea.
            if (mirrors && settings.supportWater && settings.supportWaterDecals && settings.supportWaterExclusion &&
                size.enabled && !size.forceResolution && size.minPercentage<=50 && size.maxPercentage>=100 &&
                settings.supportRayTracing && settings.supportedRayTracingMode==RenderPipelineSettings.SupportedRayTracingMode.Performance) return;
            size.enabled=true;size.forceResolution=false;
            size.dynResType=DynamicResolutionType.Software;                 // Works on every graphics card.
            size.upsampleFilter=DynamicResUpscaleFilter.EdgeAdaptiveScalingUpres; // FSR 1. Keeps edges sharp without needing earlier frames.
            size.minPercentage=50;size.maxPercentage=100;                   // Smallest and largest size a player's level may ask for.
            settings.dynamicResolutionSettings=size;
            settings.supportWaterExclusion=true; // Hides the sea inside the Heron's hold.
            settings.supportWaterDecals=true;
            settings.supportWater=true;
            settings.supportSSR=settings.supportSSRTransparent=settings.supportTransparentDepthPrepass=true; // Only High draws them, see SeaTrial.Graphics.
            settings.supportRayTracing=true; // Only lets a player turn it on, see SeaTrial.Graphics. Cards without it ignore this.
            settings.supportedRayTracingMode=RenderPipelineSettings.SupportedRayTracingMode.Performance; // The quick way, the only one the game uses.
            hd.currentPlatformRenderPipelineSettings=settings;
            EditorUtility.SetDirty(hd);
        }
        // Where a region's CoastSurfaces asset lies.
        internal static string KitPath(RegionId region)=>Dir+"/Resources/"+CoastSurfaces.Folder+region+".asset";
        // Saves what a region's coast needs beside the scene, for SeaTrial.Kit to load only when the crew may sail there.
        // materials, scans, pier: see CoastSurfaces.
        static void CoastKit(RegionId region,Material[] materials,TextAsset scans,GameObject pier=null)
        {
            string path=KitPath(region);
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path));AssetDatabase.Refresh();
            var kit=AssetDatabase.LoadAssetAtPath<CoastSurfaces>(path);
            bool fresh=!kit;
            if(fresh)kit=ScriptableObject.CreateInstance<CoastSurfaces>();
            kit.materials=materials;kit.scans=scans;kit.pier=pier;
            if(fresh)AssetDatabase.CreateAsset(kit,path);
            else EditorUtility.SetDirty(kit);
        }
        // A saved black picture for materials whose real one comes at runtime. Unity forgets its own Texture2D.blackTexture when it saves a
        // material, and later switches the glow map off, so the whole surface glows white.
        internal static Texture2D Black()
        {
            const string path=Dir+"/Black.asset";
            var picture=AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if(picture)return picture;
            picture=new Texture2D(4,4,TextureFormat.RGBA32,false);
            picture.SetPixels32(Enumerable.Repeat(new Color32(0,0,0,255),16).ToArray());
            picture.Apply(false,false);                           // Stay readable, or the saved asset is empty.
            AssetDatabase.CreateAsset(picture,path);
            return picture;
        }
        // Whether a material keeps its glow map: a saved picture, and the shader reads it.
        internal static bool Glows(Material dial)=>dial && dial.GetTexture("_EmissiveColorMap") is Texture map && map && AssetDatabase.Contains(map) &&
            dial.IsKeywordEnabled("_EMISSIVE_COLOR_MAP");
        static T Asset<T>(string name) where T:ScriptableObject
        {
            string path=Dir+"/"+name+".asset";
            var obj=AssetDatabase.LoadAssetAtPath<T>(path);
            if (obj) return obj;
            obj=ScriptableObject.CreateInstance<T>();
            AssetDatabase.CreateAsset(obj,path);
            return obj;
        }
        internal static Camera CameraRig()
        {
            var go=new GameObject("First person"){tag="MainCamera"};
            var cam=go.AddComponent<Camera>();cam.nearClipPlane=.045f;cam.farClipPlane=3500;
            go.AddComponent<AudioListener>();
            var data=go.GetComponent<HDAdditionalCameraData>() ?? go.AddComponent<HDAdditionalCameraData>();
            data.customRenderingSettings=true;
            data.clearColorMode=HDAdditionalCameraData.ClearColorMode.Sky;
            foreach (var f in new[]{FrameSettingsField.TransparentObjects,FrameSettingsField.Refraction,FrameSettingsField.Water,FrameSettingsField.WaterDecals,FrameSettingsField.WaterExclusion})
            {
                data.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)f]=true;
                data.renderingPathCustomFrameSettings.SetEnabled(f,true);
            }
            // HDRP smears a moving picture unless told not to. Practice scenes have no switch for it, so it stays off there.
            data.renderingPathCustomFrameSettingsOverrideMask.mask[(uint)FrameSettingsField.MotionBlur]=true;
            data.renderingPathCustomFrameSettings.SetEnabled(FrameSettingsField.MotionBlur,false);
            go.transform.position=new Vector3(8,5,-12);
            go.transform.LookAt(Vector3.up);
            return cam;
        }
        static T Component<T>(VolumeProfile p) where T:VolumeComponent
        {
            if (p.TryGet<T>(out var c)) return c;
            c=p.Add<T>();
            AssetDatabase.AddObjectToAsset(c,p);
            EditorUtility.SetDirty(p);
            return c;
        }
        // The menu's far view, and the air and light that go with it. They count only while the menu is up.
        static void MenuAir(MenuScene menu)
        {
            menu.picture=AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/Minnow/Art/Menu/Backdrop.png");
            menu.backdrop=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/MenuBackdrop.shader");
            if(!menu.picture || !menu.backdrop)throw new InvalidOperationException("Missing the menu's Backdrop.png or MenuBackdrop.shader");
            var volume=new GameObject("Menu air").AddComponent<Volume>();
            volume.transform.SetParent(menu.transform,false);
            volume.isGlobal=true;volume.priority=200;                   // Above the sea's own volume.
            var profile=volume.sharedProfile=Asset<VolumeProfile>("Menu sky");
            // The sea mirrors this sky, so its colours follow the picture: gold at the water, blue above.
            // The sky shader takes them as linear. The first Unity pictures showed a grey sea, as they were turned into sRGB here.
            Component<VisualEnvironment>(profile).skyType.Override((int)SkyType.Gradient);
            var sky=Component<GradientSky>(profile);
            sky.top.Override(new Color(.1f,.3f,.52f));
            sky.middle.Override(new Color(.95f,.5f,.28f));
            sky.bottom.Override(new Color(.05f,.16f,.2f));
            sky.gradientDiffusion.Override(1.2f);                       // How soon gold turns to blue. Lower keeps the sea warmer.
            sky.exposure.Override(13.126f);                             // Shows those colours as they are at the exposure below.
            var exposure=Component<Exposure>(profile);
            exposure.mode.Override(ExposureMode.Fixed);exposure.fixedExposure.Override(12.6f);
            var fog=Component<Fog>(profile);
            fog.enabled.Override(true);fog.meanFreePath.Override(1800); // Metres until two thirds is lost in haze.
            Component<Tonemapping>(profile).mode.Override(TonemappingMode.None); // The picture's colours are final.
            foreach(var item in profile.components)EditorUtility.SetDirty(item);
            // Soft light from behind the viewer, so the boards can be read against the sun.
            var fill=new GameObject("Menu fill light").AddComponent<Light>();
            fill.transform.SetParent(menu.transform,false);
            fill.type=LightType.Directional;
            if(!fill.GetComponent<HDAdditionalLightData>())fill.gameObject.AddComponent<HDAdditionalLightData>();
            fill.transform.rotation=Quaternion.LookRotation(new Vector3(.75f,-.55f,.8f));
            fill.shadows=LightShadows.None;fill.intensity=23000;fill.color=new Color(1,.86f,.7f).gamma; // Lux.
        }
        internal static Ocean Environment(string prefix="")
        {
            var sea=new GameObject("Coastal trial area").AddComponent<Ocean>();
            sea.water=new GameObject("HDRP Ocean").AddComponent<WaterSurface>();
            sea.water.surfaceType=WaterSurfaceType.OceanSeaLake;
            sea.water.geometryType=WaterGeometryType.Infinite;
            sea.water.scriptInteractions=true;
            sea.water.cpuEvaluateRipples=false;
            sea.bank=new GameObject("Moving squall").AddComponent<SquallBank>();
            sea.bank.shader=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/SquallBank.shader");
            sea.settings=Asset<OceanSettings>(prefix+"Sailing");
            var fx=sea.contact=sea.gameObject.AddComponent<HullContact>();
            fx.overlay=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/SailingFoam.shader");
            fx.deformer=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/SailingRidge.shader");
            if(!fx.overlay)throw new InvalidOperationException("Missing SailingFoam.shader");
            sea.surf=AssetDatabase.LoadAssetAtPath<Shader>("Assets/Minnow/Runtime/Surf.shader");
            if(!sea.surf)throw new InvalidOperationException("Missing Surf.shader");
            if(!fx.deformer)Debug.LogWarning("Using surface-only bow waves");
            Debug.Log($"Minnow Water {GraphicsSettings.currentRenderPipeline.name} / {QualitySettings.names[QualitySettings.GetQualityLevel()]} / {((HDRenderPipelineAsset)GraphicsSettings.currentRenderPipeline).currentPlatformRenderPipelineSettings.waterScriptInteractionsMode}");
            var volume=sea.sky=sea.gameObject.AddComponent<Volume>();
            volume.isGlobal=true;volume.priority=100;
            var profile=volume.sharedProfile=Asset<VolumeProfile>(prefix+"Trial sky");
            var water=Component<WaterRendering>(profile);
            water.enable.Override(true);
            Component<VisualEnvironment>(profile).skyType.Override((int)SkyType.Gradient);
            var gradient=Component<GradientSky>(profile);
            gradient.top.Override(new Color(.09f,.26f,.5f));
            gradient.middle.Override(new Color(.67f,.8f,.9f));
            gradient.bottom.Override(new Color(.25f,.44f,.53f));
            gradient.exposure.Override(10);
            var exposure=Component<Exposure>(profile);
            exposure.mode.Override(ExposureMode.Fixed);exposure.fixedExposure.Override(12.6f);
            var fog=Component<Fog>(profile);
            fog.enabled.Override(true);fog.meanFreePath.Override(2100);
            // The sea mirrors what the camera sees. HDRP leaves out everything duller than .9, which would be most of this sea: Ocean gives it .95 near by and .81 far off.
            var mirror=Component<ScreenSpaceReflection>(profile);
            mirror.SetAllOverridesTo(true);                    // The next two can't be marked one by one.
            mirror.enabled.Override(true);mirror.enabledTransparent.Override(true);
            mirror.screenFadeDistance.Override(.5f);           // Share of each half of the picture over which mirrors fade toward its edge. HDRP's .1 left an upright line beside bright snow.
            mirror.minSmoothness=.78f;mirror.smoothnessFadeStart=.88f; // No mirror below the first, a full one above the second.
            mirror.quality.levelAndOverride=(0,true);          // true: take the next number, not the one of the project's quality tier, 32 on Medium.
            mirror.rayMaxIterations=64;                        // Most steps one mirrored ray may search the picture. At 32 many gave up just short of the hull and cut it into fine stripes.
            foreach (var item in profile.components) EditorUtility.SetDirty(item);
            var light=sea.sun=new GameObject("Sun").AddComponent<Light>();
            light.type=LightType.Directional;
            // sunData: HDRP's settings for the sun. Its scripted default of 512 shadow pixels per cascade draws a sawtooth on the door frame.
            if (!light.TryGetComponent(out HDAdditionalLightData sunData)) sunData=light.gameObject.AddComponent<HDAdditionalLightData>();
            sunData.SetShadowResolution(2048);                 // Pixels across each of the four cascades.
            light.transform.rotation=Quaternion.Euler(37,-29,0);
            light.shadows=LightShadows.Soft;light.intensity=72000;
            RenderSettings.sun=light;
            return sea;
        }

        [MenuItem("Minnow/2  Build Windows test player")]
        public static void Windows()
        {
            if (!AssetDatabase.LoadAssetAtPath<SceneAsset>(ScenePath)) Generate();
            System.IO.Directory.CreateDirectory("Build/SeaTrial");
            var report=BuildPipeline.BuildPlayer(new[]{ScenePath},"Build/SeaTrial/Minnow.exe",
                BuildTarget.StandaloneWindows64,BuildOptions.Development);
            if (report.summary.result!=UnityEditor.Build.Reporting.BuildResult.Succeeded)
                throw new InvalidOperationException("Windows build failed. Inspect the Console.");
        }
    }
}
