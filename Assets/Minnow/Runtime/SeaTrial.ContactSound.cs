using UnityEngine;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        readonly AudioClip[] footsteps=new AudioClip[9];
        readonly AudioSource[] contactSources=new AudioSource[18];
        readonly AudioLowPassFilter[] contactFilters=new AudioLowPassFilter[18];
        readonly float[] contactLevel=new float[18];
        float contactVolume=1;

        void PrepareContacts()
        {
            for(int i=0;i<footsteps.Length;i++)
            {
                var samples=ContactAudio.Bake((FootCue)i);
                var clip=AudioClip.Create("Minnow "+(FootCue)i,samples.Length,1,ContactAudio.Rate,false);
                clip.SetData(samples,0);
                footsteps[i]=clip;
            }
            for(int i=0;i<contactSources.Length;i++)
            {
                var child=new GameObject("Crew contact "+i);
                child.transform.SetParent(transform,false);
                var a=contactSources[i]=child.AddComponent<AudioSource>();
                a.playOnAwake=false;
                a.dopplerLevel=0;a.minDistance=1.5f;a.maxDistance=14;
                a.rolloffMode=AudioRolloffMode.Linear;
                a.priority=165;
                contactFilters[i]=child.AddComponent<AudioLowPassFilter>();
                contactFilters[i].enabled=false;
            }
        }

        void Sound(int i,FootCue cue,Vector3 point,float level,float speed=1)
        {
            // Protect entry/landing tails from stroke, breath and gear sounds.
            int channel=cue==FootCue.Splash || cue==FootCue.Landing ? 0:
                cue==FootCue.Drip || cue==FootCue.Breath ? 2:1;
            var a=contactSources[i*3+channel];
            bool own=tracks[i].Id==Me;
            a.transform.position=point;
            a.spatialBlend=own ? 0:1;
            a.clip=footsteps[(int)cue];
            a.pitch=speed;
            contactLevel[i*3+channel]=level*(own ? 1:.72f);
            a.volume=contactLevel[i*3+channel]*contactVolume*Level(Bus.Gear);
            a.Play();
        }

        void SubmergeContacts(bool under)
        {
            if(muffled==under) return;
            muffled=under;
            foreach(var filter in contactFilters)
            {
                if(!filter) continue;
                filter.cutoffFrequency=1900;
                filter.enabled=under;
            }
        }
        bool muffled;
    }
}
