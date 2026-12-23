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

        void PrepareDangerAudio()
        {
            if(warning) return;
            warning=eyes.gameObject.AddComponent<AudioSource>();
            warning.priority=18;warning.volume=Level(Bus.Alerts);warning.playOnAwake=false;warning.spatialBlend=0;
            gale=Loop("Gale");
            motor=Loop("TowDiesel");
            strain=Loop("Strain");
            thunder=eyes.gameObject.AddComponent<AudioSource>();
            thunder.playOnAwake=false;thunder.priority=100;
            tugHorn=FieldAudio.Load("TugHorn");
            hiss=FieldAudio.Load("Leak");knock=FieldAudio.Load("Knock");
            horn=FieldAudio.Load("Alarm");crash=FieldAudio.Load("WaveStrike");
            for(int i=0;i<2;i++)
            {
                var source=leaks[i]=view.seams[i].gameObject.AddComponent<AudioSource>();
                source.playOnAwake=false;source.loop=true;source.spatialBlend=1;
                source.dopplerLevel=0;source.minDistance=1.1f;source.maxDistance=10;
                source.clip=hiss;source.pitch=i==0 ? 1:.89f;
            }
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
            bool snow=IceNow!=null; // A light snow always falls there, and squalls thicken it.
            Rain(snow?Mathf.Max(.35f,streaksAmount):streaksAmount,snow || risk.FromEast==1 ? -1:1,shelter,snow);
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
            view.bilgeLevel.localPosition=Deck.Boat==Boat.Northbound?
                // Her engine room floor. A bulkhead keeps the hold dry.
                new Vector3(0,NorthboundHull.Low+Mathf.Lerp(.01f,.55f,water.Points/100),-11.3f):Deck.Big?
                // The whole hold floor, from the skirting to knee height. Its middle is .65 aft of the deck centre.
                new Vector3(0,HeronHull.Low+Mathf.Lerp(.01f,.55f,water.Points/100),-.65f):
                Deck.Hatch.U()+Vector3.up*Mathf.Lerp(-.56f,-.055f,water.Points/100);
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
