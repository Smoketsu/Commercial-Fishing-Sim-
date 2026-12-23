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
        StrikeWaveView strikeWave; // The big wave that rolls at the boat. Built the first time a storm shows.
        void DangerIdle()
        {
            if(!showingDanger) return;
            showingDanger=false;
            StopWeather();
            if(ocean.bank)ocean.bank.Hide();
            ocean.Front(-1,false);
            Rain(0,0);
            SetGhostVision(false);
            foreach(var seam in view.seams) if(seam.gameObject.activeSelf) seam.gameObject.SetActive(false);
            strikeWave?.Hide();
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
            // shortcut: the bank is painted in daylight colors and would glow at night, so it is left out. Tint its shader if night squalls need a warning in the sky.
            if(ocean.bank && ocean.Night)ocean.bank.Hide();
            else if(ocean.bank)ocean.bank.Show(cell,risk.Until,display.Hull.Origin);
            if(risk.Spatial)
            {
                float rain=cell.Rain(display.Hull.Origin);
                severity=.28f*cell.Swell(display.Hull.Origin)+.72f*rain;
                ocean.Front(severity,false);
            }
            else ocean.Front(risk.Alert || risk.Storm || risk.Easing ? severity:-1,false);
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
            // A breaking wave crosses the boat at the host's hit time.
            // Only display samples are used, so graphics do not feed back into lift.
            float way=risk.FromEast==1 ? -1:1; // Which way it rolls along world X.
            float offset=risk.Until*.18f*(risk.FromEast==1 ? 1:-1);
            if(risk.Spatial)
            {
                var p=display.Hull.Origin;
                offset=1000;way=Mathf.Sign(cell.Speed);
                if(risk.Spent)
                {
                    // One wave a storm. After the hit it rolls on by itself at the drill's 9 m/s. Following the
                    // storm's edge would bring it back over a boat that sails along the storm.
                    if(strikeWave!=null && strikeWave.Showing)
                    {
                        way=strikeWave.Way;
                        offset=strikeWave.Offset+way*9*Time.deltaTime;
                    }
                }
                else if(cell.Active && cell.Exposure(p)>.45f)
                {
                    float z=(p.Z-cell.Center.Z)/cell.Z;
                    float span=StormFront.Core*StormFront.Core-z*z;
                    if(span>0)offset=cell.Center.X-p.X+Mathf.Sign(cell.Speed)*cell.X*Mathf.Sqrt(span);
                }
            }
            var fx=ocean.contact;
            if(strikeWave==null && fx && fx.Foam)strikeWave=new StrikeWaveView(fx);
            if(ocean.Stock || !ocean.settings)strikeWave?.Hide();
            else strikeWave?.Show(display.Hull,ocean.settings,offset,way,clock);
        }
    }
}
