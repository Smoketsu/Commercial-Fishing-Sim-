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
        float lastEV,changing;  // Sky EV at the last call, and the game time until which reflections refresh often.
        bool exposureOverride;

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
            environment.skyType.Override((int)SkyType.PhysicallyBased);
            sky.exposure.Override(StormLight.SkyLift(ev,-sun.transform.forward.y));
            sky.colorSaturation.Override(1-.75f*StormLight.Cover(ev)); // Gray under cloud.
            // Reflections and ambient light follow every 8 s, which shows as steps while a storm comes or goes.
            if(ev!=lastEV){lastEV=ev;changing=Time.time+1;}
            sky.updatePeriod.Override(Time.time<changing?.1f:8f);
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
