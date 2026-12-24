using UnityEngine;
using UnityEngine.Rendering;

namespace Minnow
{
    // A transparent bounds mesh supplies rays only. Cloud layers and cove
    // volumes are evaluated in world space, independently of boat position.
    public sealed class InletAtmosphere : MonoBehaviour
    {
        public InletView owner;
        public Shader shader;
        public Texture2D density;
        public Mesh boundsMesh;
        public bool Submitted {get;private set;}
        Material material;

        void Awake()
        {
            if(!shader || !shader.isSupported || !density || !boundsMesh)return;
            material=new Material(shader){name="Gull Inlet air"};
            material.SetTexture("_AirNoise",density);
        }

        void LateUpdate()
        {
            Submitted=false;
            if(owner.Night)return; // Clouds and mist are painted in daylight colors.
            if(!material || !owner.isActiveAndEnabled || !owner.scenery || !owner.atmosphere)return;
            var camera=owner.Viewer;
            var air=owner.Air;
            if(!camera || camera.transform.position.y<0 || (air.Clouds<.001f && air.Mist<.003f))return;
            var sun=owner.SunDirection;
            material.SetVector("_Breeze",new Vector4(air.Shift,air.Direction,air.Clouds,air.Mist));
            material.SetVector("_Daylight",new Vector4(sun.x,sun.y,sun.z,air.Warmth));
            material.SetFloat("_Simple",owner.lowDetail?1:0);
            var options=new RenderParams(material){camera=camera,shadowCastingMode=ShadowCastingMode.Off,
                receiveShadows=false,lightProbeUsage=LightProbeUsage.Off};
            Graphics.RenderMesh(options,boundsMesh,0,
                Matrix4x4.TRS(camera.transform.position,Quaternion.identity,Vector3.one*16));
            Submitted=true;
        }

        void OnDestroy(){if(material)Destroy(material);}
    }
}
