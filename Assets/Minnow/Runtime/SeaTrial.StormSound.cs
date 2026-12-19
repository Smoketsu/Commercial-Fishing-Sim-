using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioSource gale,motor,strain;
        AudioClip tugHorn;
        // Separate sources let the flood, pump and wind change independently.
        AudioSource Loop(string label,int voice)
        {
            var a=eyes.gameObject.AddComponent<AudioSource>();
            a.playOnAwake=false;
            a.loop=true;
            a.clip=Cue(label,voice);
            return a;
        }
        static void Mix(AudioSource track,float volume,float speed=1)
        {
            track.pitch=speed;
            track.volume=Mathf.Clamp01(volume);
            if(volume>.001f)
            {
                if(!track.isPlaying) track.Play();
            }
            else if(track.isPlaying) track.Stop();
        }
        void StopWeather()
        {
            if(!gale) return;
            gale.Stop();motor.Stop();strain.Stop();warning.Stop();
        }
        void StormSound(Danger r,float severity)
        {
            var wet=r.Water;
            var load=Mathf.Clamp01(wet.Points/100);
            Mix(gale,severity*.8f,.78f+severity*.25f);
            Mix(motor,(wet.Pump==0 ? .14f+.22f*Mathf.Abs(latest.Throttle):.63f)*(Radiocall ? .32f:1),
                wet.Pump!=0 ? 1.36f:latest.Panel.Red!=0 ? .63f:.71f+Mathf.Abs(latest.Throttle)*.44f);
            Mix(strain,Mathf.Clamp01((load-.3f)*1.28f),1.1f-.28f*load);
        }
        void ReturnSound(float before)
        {
            PrepareDangerAudio();
            float t=shot.TowTime;
            float level=1-shot.Fade;
            Mix(gale,level*(shot.Sinking ? .62f+shot.Wash*.38f:.24f+shot.Wake*.22f),shot.Sinking ? .78f:1);
            Mix(strain,shot.Sinking ? level:0,Mathf.Lerp(.96f,.53f,shotTime/7));
            Mix(motor,shot.Sinking ? 0:level*(.44f+.5f*shot.Tension),.61f+shot.Tension*.36f);
            // Test crossings rather than exact ticks. Never replay a horn on late join.
            bool Cross(float mark)=>t>=mark && t-(shotTime-before)<mark && t-mark<.18f;
            if(Cross(-3.8f)) warning.PlayOneShot(crash);
            if(Cross(.72f)) warning.PlayOneShot(tugHorn);
        }
    }
}
