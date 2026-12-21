using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow.Longline.Editor
{
    // Local to the generated scenes. Never edit the project's default HDRP volume.
    internal static class PracticeLighting
    {
        static T Ensure<T>(VolumeProfile profile) where T : VolumeComponent
        {
            if (!profile.TryGet<T>(out var item))
            {
                item = profile.Add<T>();
                AssetDatabase.AddObjectToAsset(item, profile);
            }
            item.active = true;
            EditorUtility.SetDirty(item);
            return item;
        }

        [MenuItem("Minnow/Longline/Verify open scene lighting")]
        public static void Verify()
        {
            var camera = Camera.main;
            var sun = RenderSettings.sun;
            var node = GameObject.Find("Practice daylight");
            var volume = node ? node.GetComponent<Volume>() : null;
            if (!camera || !sun || !volume || !volume.sharedProfile)
                throw new System.InvalidOperationException("Rebuild and reopen the longline scene first.");
            var hd = camera.GetComponent<HDAdditionalCameraData>();
            if (!hd || (hd.volumeLayerMask.value & (1 << volume.gameObject.layer)) == 0 ||
                !volume.isGlobal || !volume.enabled || volume.weight != 1 || volume.priority != 200 ||
                !volume.sharedProfile.TryGet<Exposure>(out var exposure) || !exposure.active ||
                !exposure.mode.overrideState || exposure.mode.value != ExposureMode.Fixed ||
                !exposure.fixedExposure.overrideState || !Mathf.Approximately(exposure.fixedExposure.value, 13.4f) ||
                !sun.GetComponent<HDAdditionalLightData>() || sun.type != LightType.Directional ||
                !Mathf.Approximately(sun.intensity, 72000f))
                throw new System.InvalidOperationException($"Longline lighting changed on load. Sun {sun.intensity}, profile {volume.sharedProfile.name}");
            Debug.Log($"Longline scene settings verified at {sun.intensity} lux, EV {exposure.fixedExposure.value}. Check Game view pixels separately.");
        }

        internal static Volume Install(Camera camera, string path, bool submerged)
        {
            var hd = camera.GetComponent<HDAdditionalCameraData>() ??
                     camera.gameObject.AddComponent<HDAdditionalCameraData>();
            hd.clearColorMode = HDAdditionalCameraData.ClearColorMode.Sky;
            hd.volumeLayerMask = 1; // Generated volumes are on Default.

            var sun = new GameObject("Winter sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            // HDRP initialises its native light on attachment. Set lux afterwards.
            if (!sun.GetComponent<HDAdditionalLightData>())
                sun.gameObject.AddComponent<HDAdditionalLightData>();
            sun.transform.rotation = Quaternion.Euler(submerged ? 63 : 47, -28, 0);
            sun.shadows = LightShadows.Soft;
            sun.lightUnit = UnityEngine.Rendering.LightUnit.Lux;
            sun.intensity = 72000f;
            RenderSettings.sun = sun;

            var volume = new GameObject("Practice daylight").AddComponent<Volume>();
            volume.isGlobal = true;
            volume.priority = 200;
            var profile = AssetDatabase.LoadAssetAtPath<VolumeProfile>(path);
            if (!profile)
            {
                profile = ScriptableObject.CreateInstance<VolumeProfile>();
                AssetDatabase.CreateAsset(profile, path);
            }
            // Migrate the existing EV 0 subasset on every rebuild, retaining its GUID.
            var exposure = Ensure<Exposure>(profile);
            exposure.mode.Override(ExposureMode.Fixed);
            exposure.fixedExposure.Override(13.4f);
            exposure.compensation.Override(0);
            Ensure<Tonemapping>(profile).mode.Override(TonemappingMode.ACES);
            Ensure<VisualEnvironment>(profile).skyType.Override((int)SkyType.Gradient);
            var sky = Ensure<GradientSky>(profile);
            sky.top.Override(new Color(.11f, .26f, .46f));
            sky.middle.Override(new Color(.67f, .8f, .91f));
            sky.bottom.Override(new Color(.21f, .41f, .52f));
            sky.exposure.Override(12);
            Ensure<Fog>(profile).enabled.Override(false);
            EditorUtility.SetDirty(profile);
            volume.sharedProfile = profile;

            // Runtime-only blending changes the volume weight, never the asset.
            var wet = new GameObject("Below surface").AddComponent<Volume>();
            wet.isGlobal = true;
            wet.priority = 201;
            wet.weight = submerged ? 1 : 0;
            string wetPath = path.Replace(".asset", "Underwater.asset");
            var water = AssetDatabase.LoadAssetAtPath<VolumeProfile>(wetPath);
            if (!water)
            {
                water = ScriptableObject.CreateInstance<VolumeProfile>();
                AssetDatabase.CreateAsset(water, wetPath);
            }
            var fog = Ensure<Fog>(water);
            fog.enabled.Override(true);
            fog.meanFreePath.Override(16);
            fog.baseHeight.Override(0);
            fog.maximumHeight.Override(20);
            // Lift shadows beneath the hull independently of the tested deck profile.
            var underwaterExposure = Ensure<Exposure>(water);
            underwaterExposure.mode.Override(ExposureMode.Fixed);
            underwaterExposure.fixedExposure.Override(12.1f);
            var fill = wet.gameObject.AddComponent<Light>();
            fill.type = LightType.Directional;
            if (!fill.GetComponent<HDAdditionalLightData>())
                fill.gameObject.AddComponent<HDAdditionalLightData>();
            fill.transform.rotation = Quaternion.Euler(33, 105, 0);
            fill.shadows = LightShadows.None;
            fill.color = new Color(.62f,.9f,1);
            fill.lightUnit = UnityEngine.Rendering.LightUnit.Lux;
            fill.intensity = 8500;
            fill.enabled = submerged;
            var deep = Ensure<GradientSky>(water);
            deep.top.Override(new Color(.055f, .34f, .41f));
            deep.middle.Override(new Color(.023f, .15f, .18f));
            deep.bottom.Override(new Color(.014f, .055f, .06f));
            Ensure<ColorAdjustments>(water).colorFilter.Override(new Color(.72f, .96f, 1));
            EditorUtility.SetDirty(water);
            wet.sharedProfile = water;
            return wet;
        }
    }
}
