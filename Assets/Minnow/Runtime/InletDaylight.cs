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
                    sky.updatePeriod.Override(8f);
                }
                previousExposure=sky.exposure.value;
                exposureOverride=sky.exposure.overrideState;
                data.interactsWithSky=true;
            }
            sun.transform.rotation=Quaternion.LookRotation(-InletSun.Direction(seconds).U(),Vector3.up);
            // Reuse the ocean's gradient in dense fog and squalls. Keep the solar
            // direction advancing behind cloud cover so clearings stay in phase.
            float ev=gradient.exposure.value;
            environment.skyType.Override(ev<9.55f?skyType:(int)SkyType.PhysicallyBased);
            sky.exposure.Override(ev-10);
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
