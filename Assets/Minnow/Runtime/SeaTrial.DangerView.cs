using UnityEngine;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    public sealed partial class SeaTrial
    {
        AudioClip hiss,knock,horn,crash;
        AudioSource warning;
        readonly AudioSource[] leaks=new AudioSource[2];
        ColorAdjustments ghostGrade;
        bool ghostVision;

        // Short mono cues synthesized once per session. All cues have matching text.
        static AudioClip Cue(string name,int kind)
        {
            var samples=new float[24000];
            var random=new System.Random(721+kind);
            float low=0;
            for(int i=0;i<samples.Length;i++)
            {
                float t=i/24000f;
                float noise=(float)random.NextDouble()*2-1;
                low+=.12f*(noise-low);
                float edge=Mathf.Clamp01(Mathf.Min(t,1-t)*45);
                float beat=t<.24f ? t:t-.24f;
                samples[i]=kind switch
                {
                    0=>.20f*(noise-low)*(.75f+.22f*Mathf.Sin(t*31)),
                    1=>.55f*Mathf.Exp(-beat*28)*(Mathf.Sin(beat*1175)+low),
                    2=>edge*.22f*(Mathf.Sin(t*2060)+.65f*Mathf.Sin(t*2560)),
                    _=>edge*Mathf.Exp(-t*3)*(low+.19f*noise)
                };
            }
            var clip=AudioClip.Create(name,samples.Length,1,24000,false);
            clip.SetData(samples,0);return clip;
        }
        void PrepareDangerAudio()
        {
            if(warning) return;
            warning=eyes.gameObject.AddComponent<AudioSource>();
            warning.playOnAwake=false;warning.spatialBlend=0;
            hiss=Cue("Pressurized leak",0);knock=Cue("Pipe knock",1);
            horn=Cue("Bilge alarm",2);crash=Cue("Wave strike",3);
            for(int i=0;i<2;i++)
            {
                var source=leaks[i]=view.seams[i].gameObject.AddComponent<AudioSource>();
                source.playOnAwake=false;source.loop=true;source.spatialBlend=1;
                source.dopplerLevel=0;source.minDistance=1.1f;source.maxDistance=10;
                source.clip=hiss;source.pitch=i==0 ? 1:.89f;
            }
        }
        void StopDangerAudio()
        {
            if(hiss) Destroy(hiss);
            if(knock) Destroy(knock);
            if(horn) Destroy(horn);
            if(crash) Destroy(crash);
        }
        void DangerSounds(Snapshot next)
        {
            if(next.Risk.Enabled==0) return;
            PrepareDangerAudio();
            var r=next.Risk;
            var last=latest.Epoch==next.Epoch ? latest.Risk:default;
            if((r.Alert && !last.Alert) || (r.Water.Alarm && !last.Water.Alarm) ||
                (r.Water.Critical>0 && last.Water.Critical==0)) warning.PlayOneShot(horn);
            if(last.Until>0 && r.Until<=0) warning.PlayOneShot(crash);
            for(int i=0;i<6;i++)
            {
                var s=next.At(i);
                if(s.Mark!=Signal.None && latest.Get(s.Id).Mark==Signal.None)
                {warning.PlayOneShot(knock);break;}
            }
        }
        void SetGhostVision(bool active)
        {
            if(ghostVision==active) return;
            ghostVision=active;
            if(!ghostGrade)
            {
                var profile=ocean.sky.profile;
                if(!profile.TryGet<ColorAdjustments>(out ghostGrade)) ghostGrade=profile.Add<ColorAdjustments>(false);
            }
            ghostGrade.saturation.Override(active ? -88:0);
        }
        bool showingDanger;
        void DangerIdle()
        {
            if(!showingDanger) return;
            showingDanger=false;
            SetGhostVision(false);
            foreach(var seam in view.seams) if(seam.gameObject.activeSelf) seam.gameObject.SetActive(false);
            foreach(var foam in view.crest) if(foam.gameObject.activeSelf) foam.gameObject.SetActive(false);
            view.bilgeLevel.gameObject.SetActive(false);
        }
        void RenderDanger(Sailor s)
        {
            var risk=display.Risk;
            if(risk.Enabled==0) {DangerIdle();return;}
            showingDanger=true;
            SetGhostVision(s.Mode==Mode.Ghost);
            var water=risk.Water;
            float clock=display.Fishing.Hold.Clock*.02f;
            for(int i=0;i<2;i++)
            {
                Transform seam=view.seams[i];
                bool active=water.Open(i+1);
                seam.gameObject.SetActive(active);
                if(!active) continue;
                if(leaks[i] && !leaks[i].isPlaying) leaks[i].Play();
                for(int j=1;j<seam.childCount;j++)
                {
                    var drop=seam.GetChild(j);
                    float t=Mathf.Repeat(clock*2.7f+j*.17f,1);
                    drop.localPosition=new Vector3((i==0 ? -1:1)*(.37f-.65f*t),
                        .035f+.41f*(1-t*t),Mathf.Sin(j*5)*t*.16f);
                }
            }
            view.bilgeLevel.gameObject.SetActive(water.Total>0 && display.Hatch!=0);
            view.bilgeLevel.localPosition=Deck.Hatch.U()+Vector3.up*Mathf.Lerp(-.56f,-.055f,water.Points/100);
            // A short moving band of white water crosses the host's hit time.
            // Only display samples are used, so graphics do not feed back into lift.
            float offset=risk.Until*.18f*(risk.FromEast==1 ? 1:-1);
            for(int j=0;j<view.crest.Length;j++)
            {
                var foam=view.crest[j];
                bool active=Mathf.Abs(offset)<24;
                foam.gameObject.SetActive(active);
                if(!active) continue;
                Vector3 p=view.hull.position+new Vector3(offset+Mathf.Sin(j*15+clock*4)*.6f,0,(j-12.5f)*.82f);
                p.y=ocean.DisplayHeight(p.N())+.06f;
                foam.position=p;
                foam.localScale=new Vector3(.85f,.26f+.15f*Mathf.Sin(j+clock*8),1.22f)*
                    Mathf.Clamp01((24-Mathf.Abs(offset))*.24f);
            }
        }
    }
}
