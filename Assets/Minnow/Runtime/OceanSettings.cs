using UnityEngine;

namespace Minnow
{
    [CreateAssetMenu(menuName="Minnow/Ocean settings")]
    public sealed class OceanSettings : ScriptableObject
    {
        [Header("Stable HDRP spectrum (km/h and degrees)")]
        [Range(10,80)] public float swellWind=54;
        [Range(0,15)] public float rippleWind=10;
        public float direction=32, crossWind=68;
        [Range(0,1)] public float chaos=.51f;
        [Header("Long swell, short swell, whitecaps")]
        public Vector3 calm=new Vector3(.10f,.17f,.08f);
        public Vector3 moderate=new Vector3(.35f,.44f,.32f);
        public Vector3 rough=new Vector3(.90f,.90f,.64f);
        [Tooltip("Extra long swell, shorter waves and foam in rough seas only. Zero restores the previous profile.")]
        public Vector3 stormLift=new Vector3(.10f,.08f,.14f);
        [Range(1,10)] public float blendSeconds=3;
        [Tooltip("Seconds for the swell to drop by one sea state once the wind is gone. Sailing into shelter still uses Blend Seconds.")]
        [Range(1,30)] public float settleSeconds=12;
        [Tooltip("Seconds for sun, sky, fog and exposure to reach a new weather.")]
        [Range(.5f,15)] public float lightSeconds=6;
        [Header("Look of the water. None of these change wave height or how boats float.")]
        [Tooltip("Color of light coming back out of the water. HDRP's own default has no red and little strength, so the sea turned black.")]
        public Color waterColor=new Color(.045f,.16f,.175f);
        [Tooltip("How much of that color shows everywhere, on high water, and on steep crests.")]
        public Vector3 waterGlow=new Vector3(.30f,.75f,.80f);
        [Tooltip("Share of the whitecaps drawn in a full storm, fading in from the middle sea state. At 1 a storm is one sheet of foam.")]
        [Range(0,1)] public float foamShare=.65f;
        [Tooltip("Surface roughness added on top of the older look, so light spreads instead of mirroring like glass.")]
        [Range(0,.1f)] public float glassCut=.018f;
        [Header("Drive")]
        [Range(0,.3f)] public float launchBoost=.2f;
        [Header("Waterline relative to the deck origin (m)")]
        [Min(1)] public float stem=6.18f, transom=5.5f, halfBeam=2.3f;
        [Min(.1f)] public float propDepth=1.28f;
        [Header("Raised forepeak lip relative to deck origin (m)")]
        [Min(3)] public float lipForward=7.36f;
        [Min(0)] public float lipHeight=.95f;
        [Header("Local effects")]
        [Range(0,1)] public float sound=.32f;
        [Range(0,2)] public float spray=1;
        [Range(8,30)] public float wakeSeconds=24;
        [Range(0,1.5f)] public float displacement=1;
    }
}
