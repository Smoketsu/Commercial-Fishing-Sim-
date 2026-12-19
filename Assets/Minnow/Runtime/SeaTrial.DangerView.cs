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
            var samples=new float[24000*(kind>=4 && kind<=6 ? 4:1)];
            var random=new System.Random(721+kind);
            float low=0,rumble=0;
            for(int i=0;i<samples.Length;i++)
            {
                float t=i/24000f;
                float noise=(float)random.NextDouble()*2-1;
                low+=.12f*(noise-low);
                rumble+=.027f*(low-rumble);
                float edge=Mathf.Clamp01(Mathf.Min(t,samples.Length/24000f-t)*45);
                float phase=t*2*Mathf.PI;
                float beat=t<.24f ? t:t-.24f;
                samples[i]=kind switch
                {
                    0=>edge*(.08f*noise+.61f*low)*(.78f+.19f*Mathf.Sin(t*31)),
                    1=>.55f*Mathf.Exp(-beat*28)*(Mathf.Sin(beat*1175)+low),
                    2=>edge*.22f*(Mathf.Sin(t*2060)+.65f*Mathf.Sin(t*2560)),
                    4=>edge*(rumble*1.6f+.21f*low)*(.76f+.2f*Mathf.Sin(phase*.75f)),
                    5=>edge*(.16f*Mathf.Sin(phase*62)+.09f*Mathf.Sin(phase*93)+.42f*rumble)*
                        (.72f+.28f*Mathf.Sin(phase*15)),
                    6=>edge*Mathf.Pow(.5f+.5f*Mathf.Sin(phase*.5f),5)*
                        (.15f*Mathf.Sin(phase*113+4*Mathf.Sin(phase*3))+.34f*low+.1f*Mathf.Sin(phase*179)),
                    7=>edge*(1-Mathf.Clamp01((t-.75f)*4))*(.21f*Mathf.Sin(phase*137)+
                        .17f*Mathf.Sin(phase*183)+.09f*Mathf.Sin(phase*274)+.08f*low),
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
            warning.priority=18;warning.volume=Level(Bus.Alerts);warning.playOnAwake=false;warning.spatialBlend=0;
            gale=Loop("Gale",4);
            motor=Loop("Diesel",5);
            strain=Loop("Hull strain",6);
            tugHorn=Cue("Pier 07",7);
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
            if(gale) Destroy(gale.clip);
            if(motor) Destroy(motor.clip);
            if(strain) Destroy(strain.clip);
            if(tugHorn) Destroy(tugHorn);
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
            if(r.Water.Critical>0 && last.Water.Critical>0 && r.Water.Critical/100>last.Water.Critical/100)
                warning.PlayOneShot(horn,.57f);
            if(r.Spatial ? last.Spatial && !last.Spent && r.Spent:last.Until>0 && r.Until<=0 && r.Storm) warning.PlayOneShot(crash);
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
            StopWeather();
            if(ocean.bank)ocean.bank.Hide();
            ocean.Front(-1);
            Rain(0,0);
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
            float clock=latest.Tick*Motor.Dt+Mathf.Min(.06f,Time.unscaledTime-received);
            float severity=risk.Alert ? Recovery.Ease(Danger.Warning,0,risk.Until):
                risk.Storm ? 1:risk.Easing ? Recovery.Ease(-2750,-2250,risk.Until):0;
            var cell=risk.Plan(display.Fishing.TripSeed);
            if(ocean.bank)ocean.bank.Show(cell,risk.Until,display.Hull.Origin);
            if(risk.Spatial)
            {
                float rain=cell.Rain(display.Hull.Origin);
                severity=.28f*cell.Swell(display.Hull.Origin)+.72f*rain;
                ocean.Front(severity);
            }
            else ocean.Front(risk.Alert || risk.Storm || risk.Easing ? severity:-1);
            StormSound(risk,severity);
            bool shelter=!exterior && (s.Mode==Mode.Helm || (s.Local && Danger.InCabin(s.Pos)));
            float streaksAmount=risk.Spatial ? cell.Rain(display.Hull.Origin):shelter ? 0:severity;
            Rain(streaksAmount,risk.FromEast==1 ? -1:1,shelter);
            for(int i=0;i<2;i++)
            {
                Transform seam=view.seams[i];
                bool active=water.Open(i+1);
                seam.gameObject.SetActive(active);
                if(!active) {leaks[i].Stop();continue;}
                Mix(leaks[i],Level(Bus.Machinery)*(.76f+.24f*Mathf.Clamp01(water.Points/100))*(1-.67f*mix.Under),i==0 ? 1:.89f);
                float wet=Mathf.Clamp01((i==0 ? water.Left:water.Right)/2200f);
                seam.GetChild(0).localScale=new Vector3(.66f+.42f*wet,.009f,.48f+.68f*wet);
                for(int j=1;j<seam.childCount;j++)
                {
                    var drop=seam.GetChild(j);
                    float t=Mathf.Repeat(clock*(2.48f+.17f*(j%3))+j*.38197f,1);
                    float reach=.75f+.1f*Mathf.Sin(j*1.25f+clock*5);
                    drop.localRotation=Quaternion.Euler(0,0,(i==0 ? -1:1)*Mathf.Atan2(1.14f*t,reach)*Mathf.Rad2Deg);
                    drop.localPosition=new Vector3((i==0 ? -1:1)*(.35f-reach*t),
                        .024f+.57f*(1-t*t),Mathf.Sin(j*5)*(.015f+t*.1f));
                }
            }
            view.bilgeLevel.gameObject.SetActive(water.Total>0 && display.Hatch!=0);
            view.bilgeLevel.localPosition=Deck.Hatch.U()+Vector3.up*Mathf.Lerp(-.56f,-.055f,water.Points/100);
            // A short moving band of white water crosses the host's hit time.
            // Only display samples are used, so graphics do not feed back into lift.
            float offset=risk.Until*.18f*(risk.FromEast==1 ? 1:-1);
            if(risk.Spatial)
            {
                var p=display.Hull.Origin;
                offset=1000;
                if(cell.Active && cell.Exposure(p)>.45f)
                {
                    float z=(p.Z-cell.Center.Z)/cell.Z;
                    float span=StormFront.Core*StormFront.Core-z*z;
                    if(span>0)offset=cell.Center.X-p.X+Mathf.Sign(cell.Speed)*cell.X*Mathf.Sqrt(span);
                }
            }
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
