using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    // The Ocean retains the light's intensity and colour, fog and weather exposure.
    // Only touch the local volume instance and the direction of the existing sun.
    internal sealed class InletDaylight
    {
        VolumeProfile profile;
        VisualEnvironment environment;
        GradientSky gradient;
        PhysicallyBasedSky sky;
        Light sun;
        HDAdditionalLightData data;
        Quaternion original;
        bool interacts,overridden;
        int skyType;
        float previousExposure;
        float seenLight,seenAt;    // Sky brightness in stops at the last call, and the game time it last changed.
        float drawnLight,nextDraw; // Brightness the reflections were last asked to match, and the earliest game time to ask again.
        bool exposureOverride;
        static readonly Vector3 Moonward=new Vector3(.55f,.72f,-.42f).normalized; // Toward the moon, about 46 degrees up. It stands still all night.

        public void Show(Ocean ocean,float seconds)
        {
            if(!ocean || !ocean.sun || !ocean.sky){Restore();return;}
            var active=ocean.sky.profile;
            if(profile!=active || sun!=ocean.sun)
            {
                Restore();
                if(!active || !active.TryGet(out environment) || !active.TryGet(out gradient) ||
                   environment.skyType.value!=(int)SkyType.Gradient ||
                   !ocean.sun.TryGetComponent(out data))return;
                profile=active;
                sun=ocean.sun;
                original=sun.transform.rotation;
                interacts=data.interactsWithSky;
                skyType=environment.skyType.value;
                overridden=environment.skyType.overrideState;
                if(!profile.TryGet(out sky))
                {
                    sky=profile.Add<PhysicallyBasedSky>();
                    sky.updateMode.Override(EnvironmentUpdateMode.Realtime);
                }
                previousExposure=sky.exposure.value;
                exposureOverride=sky.exposure.overrideState;
                data.interactsWithSky=true;
            }
            sun.transform.rotation=Quaternion.LookRotation(-InletSun.Direction(seconds).U(),Vector3.up);
            // One sky from clear to full rain. Swapping to the gradient sky part way made the whole
            // sky, the reflections and the shadows' color jump in a single frame.
            float ev=gradient.exposure.value;
            if(ocean.Night)sun.transform.rotation=Quaternion.LookRotation(-Moonward,Vector3.up);
            environment.skyType.Override((int)SkyType.PhysicallyBased);
            sky.exposure.Override(ocean.Night?0:StormLight.SkyLift(ev,-sun.transform.forward.y));
            sky.colorSaturation.Override(ocean.Night?1:1-.75f*StormLight.Cover(ev)); // Gray under cloud.
            // Reflections and ambient light follow every 8 s, which shows as steps while a storm comes or goes.
            // So refresh once for every visible step in the sky, and once more when it has settled.
            // The sun lights this sky, so count its stops too: two kinds of weather can share a sky EV.
            float light=ev+Mathf.Log(Mathf.Max(1,sun.intensity),2); // Sky brightness in stops.
            if(light!=seenLight){seenLight=light;seenAt=Time.time;}
            float moved=Mathf.Abs(light-drawnLight); // Stops the reflections are behind.
            bool draw=Time.time>=nextDraw && (moved>.07f || moved>0 && Time.time-seenAt>.5f);
            if(draw){drawnLight=light;nextDraw=Time.time+.1f;}
            // Under cloud a low sun would change this every frame, and HDRP computes the sky's tables again for each new exposure.
            sky.exposure.value=StormLight.Steady(sky.exposure.value);
            sky.updatePeriod.Override(8f);
            if(draw && RenderPipelineManager.currentPipeline is HDRenderPipeline pipeline)pipeline.RequestSkyEnvironmentUpdate();
        }

        public void Restore()
        {
            if(!profile)return;
            if(sun)sun.transform.rotation=original;
            if(data)data.interactsWithSky=interacts;
            if(sky)
            {
                sky.exposure.value=previousExposure;
                sky.exposure.overrideState=exposureOverride;
                sky.colorSaturation.Override(1);
            }
            if(environment)
            {
                environment.skyType.value=skyType;
                environment.skyType.overrideState=overridden;
            }
            profile=null;
        }
    }
}
