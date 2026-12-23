using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using V=System.Numerics.Vector3;
using XZ=System.Numerics.Vector2;

namespace Minnow
{
    public sealed class Ocean : MonoBehaviour, ISea
    {
        public WaterSurface water;
        public OceanSettings settings;
        public HullContact contact;
        // Local A/B switch. Retain the tuned drive, effects and HDRP spectrum.
        public bool LegacyHandling {get;set;}
        public int Revision {get;private set;}
        public bool EncounterEnabled=>settings && !Stock && !LegacyHandling;
        public bool Stock {get;private set;}
        public int DisplaySamples {get;private set;}
        public int DisplayMisses {get;private set;}
        public int DisplayRetries {get;private set;}
        public int DisplayRecovered {get;private set;}
        public int WideSearches {get;private set;}
        public int WideRecovered {get;private set;}
        public int WideLimited {get;private set;}
        int wideFrame=-1,wideThisFrame;
        public int DisplayUnavailable {get;private set;}
        public int DisplayRejected=>DisplayMisses-DisplayUnavailable;
        public int Spikes {get;private set;}
        public bool LastValid {get;private set;}
        public float Severity {get;private set;}
        public bool Unavailable=>consecutive>=50;
        int consecutive;
        bool configured;
        float smoothGain;
        readonly float[] heights=new float[Hydro.Points];
        readonly float[] times=new float[Hydro.Points];
        readonly V[] lastPosition=new V[Hydro.Points];
        public float Probe(int index,V point)
        {
            float value=Height(point);
            float elapsed=Time.fixedTime-times[index];
            if(LastValid && times[index]>0 && elapsed>0 && elapsed<.06f &&
                V.DistanceSquared(point,lastPosition[index])<.36f && Mathf.Abs(value-heights[index])>.65f)
                Spikes++;
            heights[index]=value;
            lastPosition[index]=point;
            times[index]=LastValid?Time.fixedTime:0;
            return value;
        }

        public void Compare(bool stock)
        {
            Revision++;
            Stock=stock;
            configured=false;
            Set(SeaState,Gain,Weather);
            if(contact)contact.Clear();
        }

        float localSea=-1,localChop=-1,shortSea;
        public void LocalSea(float strength)=>LocalSea(strength,strength);
        public void LocalSea(float swell,float wind)
        {
            localSea=2*Mathf.Clamp01(swell);
            localChop=Mathf.Lerp(localSea,2*Mathf.Clamp01(wind),.72f);
        }
        float TargetChop=>localChop<0 ? SeaState:localChop;
        float TargetSea=>localSea<0 ? SeaState:localSea;
        public SquallBank bank;

        void FixedUpdate()
        {
            if(!settings || Stock || !configured)return;
            float delta=Time.fixedDeltaTime/settings.blendSeconds;
            Severity=Mathf.MoveTowards(Severity,TargetSea,delta);
            shortSea=Mathf.MoveTowards(shortSea,TargetChop,delta);
            smoothGain=Mathf.MoveTowards(smoothGain,Gain,delta);
            Bands();
        }

        Vector3 Profile(float strength)=>strength<1 ? Vector3.Lerp(settings.calm,settings.moderate,strength)
            : Vector3.Lerp(settings.moderate,settings.rough+settings.stormLift,strength-1);

        void Bands()
        {
            var a=Profile(Severity);
            // Changing wind, patch size or orientation invalidates the spectrum.
            // Vary only amplitude, roughness and foam over the same travelling waves.
            float t=water.simulationTime;
            if(EncounterEnabled)
            {
                var wind=Profile(shortSea);
                SeaEncounter.Groups(t,Severity,out float swell,out float chop);
                water.largeBand0Multiplier=Mathf.Clamp01(a.x*smoothGain*swell);
                water.largeBand1Multiplier=Mathf.Clamp01(wind.y*smoothGain*chop);
                water.simulationFoamAmount=Mathf.Clamp(wind.z*chop,.001f,1);
                water.startSmoothness=.966f-.025f*shortSea-.02f*(chop-1);
                return;
            }
            float group=Mathf.Sin(.43f*t)*Mathf.Sin(.19f*t+1.7f);
            water.largeBand0Multiplier=Mathf.Clamp01(a.x*smoothGain*(1+.045f*group));
            water.largeBand1Multiplier=Mathf.Clamp01(a.y*smoothGain*(1+.085f*group));
            water.simulationFoamAmount=Mathf.Clamp(a.z*(1+.15f*group),.001f,1);
            water.startSmoothness=.966f-.025f*Severity-.007f*group;
        }

        // Run once per display frame. A new peer can join minutes into the trip.
        // Follow the interpolated hull clock and slew small errors without phase snaps.
        public void Follow(float target,bool cut)
        {
            float delta=target-water.simulationTime;
            if(cut || Mathf.Abs(delta)>1)
            {
                Revision++;
                water.simulationTime=target;
                if(settings && !Stock && Mathf.Abs(delta)>1){Severity=TargetSea;shortSea=TargetChop;smoothGain=Gain;Bands();}
                if(contact)contact.Clear();
                delta=0;
            }
            water.timeMultiplier=1+Mathf.Clamp(delta*2,-.16f,.16f);
        }
        public void ReleaseClock(){water.timeMultiplier=1;}
        public Volume sky;
        public Light sun;
        public int Misses {get;private set;}
        public int Samples {get;private set;}
        public int Weather {get;private set;}=-1;
        public int SeaState {get;private set;}=-1;
        public float Gain {get;private set;}
        public void Set(int sea,float gain,int weather)
        {
            localSea=localChop=-1;
            if (!configured || sea!=SeaState || gain!=Gain)
            {
                SeaState=sea;Gain=gain;
                if(!configured)
                {
                    Severity=shortSea=sea;smoothGain=gain;
                    bool tuned=settings && !Stock;
                    water.ripples=true;
                    water.foam=tuned;
                    water.deformation=tuned && contact && contact.deformer;
                    water.decalRegionSize=new Vector2(64,64);
                    water.largeOrientationValue=tuned?settings.direction:32;
                    water.largeChaos=tuned?settings.chaos:.8f;
                    water.ripplesMotionMode=tuned?WaterPropertyOverrideMode.Custom:WaterPropertyOverrideMode.Inherit;
                    water.ripplesOrientationValue=tuned?settings.crossWind:0;
                    water.ripplesWindSpeed=tuned?settings.rippleWind:8;
                    water.ripplesChaos=tuned?.64f:.8f;
                    water.absorptionDistance=tuned?7.4f:5;
                    water.startSmoothness=.95f;
                    water.endSmoothness=tuned?.81f:.85f;
                    if(tuned)
                    {
                        water.largeWindSpeed=settings.swellWind;
                        water.foamPersistenceMultiplier=.56f;
                        water.foamTextureTiling=.19f;
                        // Default HDRP foam curve suppresses winds under 50 km/h.
                        water.simulationFoamWindCurve=AnimationCurve.Linear(0,0,.22f,1);
                        Bands();
                    }
                    configured=true;
                }
                if(!settings || Stock)
                {
                    water.largeWindSpeed=sea==0?13:sea==1?32:57;
                    water.largeBand0Multiplier=(sea==0?.34f:sea==1?.68f:1)*gain;
                    water.largeBand1Multiplier=water.largeBand0Multiplier*.72f;
                }
            }
            if (weather==Weather) return;
            Weather=weather;front=-1;
            SetLighting(weather);
        }
        float front=-1;
        Exposure lens;
        float clearEV;
        public float CameraEV=>lens?lens.fixedExposure.value:float.NaN;
        public bool LegacyStormPresentation {get;private set;}
        #if UNITY_EDITOR
        public void CompareStormPresentation(bool legacy)
        {
            LegacyStormPresentation=legacy;
            Relight();
        }
        #endif
        /// <summary>Writes the light of the present weather again, after something else has had the sun.</summary>
        public void Relight()
        {
            if(!sun || !sky || Weather<0)return;    // Below 0, no weather has been set yet, and setting it lights the sea.
            float amount=front;front=-1;            // How far a storm front has come, 0 to 1, or -1 without one.
            if(amount<0)SetLighting(Weather);
            else Front(amount);
        }
        void Illuminate(float skyEV,float intensity)
        {
            var profile=sky.profile;
            if(profile.TryGet<GradientSky>(out var gradient))
                gradient.exposure.Override(LegacyStormPresentation ? skyEV:StormLight.Overcast(skyEV));
            if(!profile.TryGet<Exposure>(out var current) || current.mode.value!=ExposureMode.Fixed)return;
            // Always derive the target from the local volume's original setting.
            // Repeated front updates must never accumulate stops.
            if(lens!=current){lens=current;clearEV=lens.fixedExposure.value;}
            lens.fixedExposure.Override(clearEV-(LegacyStormPresentation ? 0:StormLight.Stops(intensity)));
        }
        public void Front(float amount)
        {
            if(front==amount) return;
            front=amount;
            if(amount<0) {SetLighting(Weather);return;}
            sun.intensity=Mathf.Lerp(72000,11500,amount);
            sun.color=Color.Lerp(new Color(1,.92f,.78f),new Color(.73f,.82f,1),amount);
            Illuminate(Mathf.Lerp(10,8.2f,amount),amount);
            if(sky.profile.TryGet<Fog>(out var fog))
                fog.meanFreePath.Override(1/Mathf.Lerp(1f/2100,1f/85,amount*amount));
        }
        void SetLighting(int weather)
        {
            Illuminate(weather==2 ? 8.2f:weather==1 ? 9.4f:10,weather==2?1:0);
            sun.intensity=weather==0 ? 72000 : weather==1 ? 30000 : 11500;
            sun.color=weather==0 ? new Color(1,.92f,.78f) : new Color(.73f,.82f,1);
            if (sky.profile.TryGet<Fog>(out var fog))
                fog.meanFreePath.Override(weather==0 ? 2100 : weather==1 ? 370 : 85);
        }
        public float Height(V world)=>Project(world,true);
        // Visual markers must not inflate the host simulation query counters.
        public float DisplayHeight(V world)=>Project(world,false);
        float Project(V world,bool gameplay)=>Project(world,gameplay,false,out _);
        public float DisplayPlane(V world,out Vector3 normal)=>Project(world,false,true,out normal);
        float Project(V world,bool gameplay,bool plane,out Vector3 normal)
        {
            normal=Vector3.up;
            if(gameplay) Samples++; else DisplaySamples++;
            var point=new Unity.Mathematics.float3(world.X,0,world.Z);
            var query=new WaterSearchParameters
            {
                startPositionWS=point, targetPositionWS=point,
                error=.015f, maxIterations=10, outputNormal=plane, includeDeformation=false, excludeSimulation=false
            };
            bool available=water.ProjectPointOnWaterSurface(query,out var hit);
            bool valid=available && Mathf.Abs(hit.projectedPositionWS.y)<20 && hit.error<.35f;
            if(!gameplay && !LegacyStormPresentation && available && !valid)
            {
                query.maxIterations=24;
                var target=new XZ(point.x,point.z);
                var best=hit;
                bool wide=false;
                for(int i=0;i<WakeSearch.Local+WakeSearch.Wide;i++)
                {
                    if(i==WakeSearch.Local)
                    {
                        // Only a failed local search pays for the wider stencil.
                        // Bound extra work even during widespread readback faults.
                        if(wideFrame!=Time.frameCount){wideFrame=Time.frameCount;wideThisFrame=0;}
                        WideSearches++;
                        if(++wideThisFrame>12){WideLimited++;break;}
                        wide=true;
                    }
                    var start=wide ? WakeSearch.WideStart(target,
                        new XZ(best.candidateLocationWS.x,best.candidateLocationWS.z),i-WakeSearch.Local)
                        : target+WakeSearch.LocalOffset(i);
                    query.startPositionWS=new Unity.Mathematics.float3(start.X,0,start.Y);
                    DisplayRetries++;
                    available=water.ProjectPointOnWaterSurface(query,out hit);
                    if(!available)break;
                    if(WakeSearch.Accept(hit.projectedPositionWS.y,hit.error))
                    {
                        DisplayRecovered++;
                        if(wide)WideRecovered++;
                        valid=true;
                        break;
                    }
                    if(!wide && (float.IsNaN(best.error) || hit.error<best.error))best=hit;
                }
                #if UNITY_EDITOR
                if(wide && WideSearches<=6)
                    Debug.Log($"Wake search target={world} water={water.simulationTime:F3} plane={plane} localError={best.error:F4} finalError={hit.error:F4} accepted={valid}");
                #endif
            }
            if(valid)
            {
                if(gameplay){LastValid=true;consecutive=0;}
                if(plane && hit.normalWS.y>.35f)
                    normal=new Vector3(hit.normalWS.x,hit.normalWS.y,hit.normalWS.z);
                return hit.projectedPositionWS.y;
            }
            if(!gameplay)
            {
                DisplayMisses++;
                if(!available)DisplayUnavailable++;
                if(DisplayMisses==1)
                    Debug.LogWarning($"Ocean display miss at {world}, t={water.simulationTime:F3}, available={available}, error={hit.error:G4}, plane={plane}");
                return 0;
            }
            LastValid=false;
            if(++consecutive==50) Debug.LogWarning("Minnow water unavailable for 50 consecutive queries. Discard this run and check the active HDRP asset, Water Rendering and Script Interactions.");
            Misses++;
            // Fail visibly during HDRP startup or when script interactions are disabled.
            if (Misses==1) Debug.LogWarning("Minnow: water query unavailable. Using sea level for this sample. Check F3.");
            return 0;
        }
    }
}
