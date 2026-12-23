using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioSource gale,motor,strain;
        AudioClip tugHorn;
        AudioSource thunder;            // Distant thunder, in both ears.
        float nextThunder;              // Unscaled time in seconds of the next clap. 0 while no storm is overhead.
        float thunderGain;              // Loudness of the clap now sounding, 0 to 1.
        const float ThunderFrom=.6f;    // Storm strength, 0 to 1, from which it thunders.
        AudioSource rigging,roofRain,paneRain,blade;
        AudioLowPassFilter windFilter;
        Transform wiperRail;
        BladeMotion wiperMotion;
        float relativeAir;

        void PrepareRainAudio()
        {
            AudioSource Surface(string label,float x,float y,float z,float blend)
            {
                var a=Emitter(label,view.hull,new System.Numerics.Vector3(x,y,z),32);
                a.clip=library[label];a.loop=true;a.spatialBlend=blend;
                return a;
            }
            rigging=Surface("Rigging",0,4,2,0);
            windFilter=rigging.gameObject.AddComponent<AudioLowPassFilter>();
            roofRain=Surface("RoofRain",-.63f,2.38f,2.52f,.68f);
            paneRain=Surface("PaneRain",.49f,1.64f,4.5f,.85f);
            blade=Emitter("Wet sweep",view.hull,new System.Numerics.Vector3(0,1.55f,4.5f));
            blade.spatialBlend=.88f;
            // Optional on older generated hulls. Resolve the existing rail once.
            wiperRail=view.hull.Find("Wiper blades");
        }

        void SweepAudio(float dt)
        {
            if(Deck.Big || !wiperRail || !wiperRail.gameObject.activeInHierarchy || dt>.12f)
            {
                if(blade.isPlaying)blade.Stop();
                wiperMotion=default;
                return;
            }
            float x=wiperRail.localPosition.x;
            int stroke=wiperMotion.Observe(x,dt);
            blade.transform.localPosition=new Vector3(x-.334f,1.55f,4.5f);
            blade.volume=Level(Bus.Machinery)*mix.BladeGain;
            if(stroke==0 || blade.volume<=.001f)return;
            blade.clip=library[stroke>0?"BladeOut":"BladeBack"];
            blade.Play();
        }
        // Separate sources let the flood, pump and wind change independently.
        AudioSource Loop(string label)
        {
            var a=eyes.gameObject.AddComponent<AudioSource>();
            a.playOnAwake=false;
            a.loop=true;
            a.clip=FieldAudio.Load(label);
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
            if(rigging)
            {
                rigging.Stop();roofRain.Stop();paneRain.Stop();blade.Stop();wiperMotion=default;
            }
            if(!gale) return;
            gale.Stop();motor.Stop();strain.Stop();warning.Stop();
            thunder.Stop();nextThunder=0;
        }
        void StormSound(Danger r,float severity)
        {
            var wet=r.Water;
            var load=Mathf.Clamp01(wet.Points/100);
            float sea=Level(Bus.Sea);
            float air=relativeAir;
            rigging.panStereo=1.55f*breeze.panStereo;
            windFilter.cutoffFrequency=DeckDisplay.EaseCutoff(18000,980,mix.Room,mix.Under);
            Mix(rigging,sea*mix.WindHowl(severity,air),.91f+.16f*air);
            Mix(roofRain,sea*mix.Roof(severity));
            Mix(paneRain,sea*mix.Pane(severity,ocean.contact?ocean.contact.Overwash:0));
            Mix(gale,severity*.52f*Level(Bus.Sea)*mix.Outside*mix.RadioGain,.78f+severity*.25f);
            Thunder(severity);
            Mix(strain,Mathf.Clamp01((load-.3f)*1.28f)*Level(Bus.Machinery)*mix.RadioGain,1.1f-.28f*load);
        }
        // Now and then while a storm is overhead. severity: storm strength, 0 to 1. Snow squalls in Ice Strait have none.
        void Thunder(float severity)
        {
            float now=Time.unscaledTime;
            void Loudness()=>thunder.volume=thunderGain*Level(Bus.Sea)*mix.HullGain*mix.RadioGain;
            Loudness();
            if(severity<ThunderFrom || IceNow!=null){nextThunder=0;return;} // A clap already sounding rolls on.
            if(nextThunder==0)nextThunder=now+detailRandom.Next(4,12);
            if(now<nextThunder)return;
            nextThunder=now+detailRandom.Next(16,45);
            thunderGain=.35f+.4f*(float)detailRandom.NextDouble();  // Near or far.
            thunder.clip=library[detailRandom.Next(2)==0?"Thunder0":"Thunder1"];
            thunder.pitch=.88f+.2f*(float)detailRandom.NextDouble();
            thunder.panStereo=-.5f+(float)detailRandom.NextDouble();
            Loudness();thunder.Play(); // Set again, or the clap starts as loud as the last one.
        }
        void ReturnSound(float before)
        {
            PrepareDangerAudio();
            float t=shot.TowTime;
            float level=1-shot.Fade;
            Mix(gale,Level(Bus.Sea)*level*(shot.Sinking ? .62f+shot.Wash*.38f:.24f+shot.Wake*.22f),shot.Sinking ? .78f:1);
            Mix(strain,shot.Sinking ? Level(Bus.Machinery)*level:0,Mathf.Lerp(.96f,.53f,shotTime/7));
            Mix(motor,shot.Sinking ? 0:Level(Bus.Machinery)*level*(shot.Home ? .5f:.44f+.5f*shot.Tension),shot.Home ? .85f:.61f+shot.Tension*.36f);
            // Test crossings rather than exact ticks. Never replay a horn on late join.
            bool Cross(float mark)=>shotTime-before<.32f && t>=mark && t-(shotTime-before)<mark && t-mark<.18f;
            if(Cross(-3.8f)) warning.PlayOneShot(crash);
            if(!shot.Home && Cross(.72f)) warning.PlayOneShot(tugHorn);
        }
    }
}
