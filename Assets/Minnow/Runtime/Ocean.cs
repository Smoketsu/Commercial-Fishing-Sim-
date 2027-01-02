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
        public Shader surf;             // Surf.shader, for SurfView. Set when the scene is generated.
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
        readonly WaterSearch searcher=new WaterSearch(); // Finds every water height, for the rules and for the picture.
        // Finds them the slow way, for comparing the two.
        public bool SlowSearch {get=>searcher.Slow;set=>searcher.Slow=value;}
        void OnDisable()=>searcher.Dispose();
        void OnDestroy(){searcher.Dispose();if(streaks)Destroy(streaks);} // A search while switched off makes the memory again.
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
            // A sea stays up after the wind drops. Shelter (localSea) is a place, not weather, so it still calms at once.
            float settle=localSea<0 && TargetSea<Severity ? Time.fixedDeltaTime/settings.settleSeconds:delta; // Largest swell change this step.
            Severity=Mathf.MoveTowards(Severity,TargetSea,settle);
            shortSea=Mathf.MoveTowards(shortSea,TargetChop,delta);
            smoothGain=Mathf.MoveTowards(smoothGain,Gain,delta);
            Bands();
        }

        // Show the sea that is asked for now, with no swell left over. Host and guests both call it when
        // the trial restarts (a new epoch), so every boat rides the same water.
        public void Settle()
        {
            if(!settings || Stock || !configured)return;
            Severity=TargetSea;shortSea=TargetChop;smoothGain=Gain;
            Bands();
        }

        Vector3 Profile(float strength)=>strength<1 ? Vector3.Lerp(settings.calm,settings.moderate,strength)
            : Vector3.Lerp(settings.moderate,settings.rough+settings.stormLift,strength-1);

        // HDRP's foam for an amount from the profile. The little that a calm sea has looks like pale animals under lamps, so nights go without it.
        float Whitecaps(float amount)=>Mathf.Clamp(Night?amount-1.2f*settings.calm.z:amount,.001f,1);
        void Bands()
        {
            var a=Profile(Severity);
            // The calm streaks drift slowly downwind and fill with ripples as the wind gets up.
            float wind=settings.direction*Mathf.Deg2Rad,drift=.4f*water.simulationTime; // Way of the wind, radians, and metres drifted so far.
            water.waterMaskOffset=drift*new Vector2(Mathf.Cos(wind),Mathf.Sin(wind));
            water.waterMaskRemap=new Vector2(Mathf.Clamp01(.1f+.55f*shortSea),1);       // Ripples left in the calmest streak, and outside the streaks.
            // Changing wind, patch size or orientation invalidates the spectrum.
            // Vary only amplitude, roughness and foam over the same travelling waves.
            float t=water.simulationTime;
            if(EncounterEnabled)
            {
                var chopNow=Profile(shortSea);
                SeaEncounter.Groups(t,Severity,out float swell,out float chop);
                water.largeBand0Multiplier=Mathf.Clamp01(a.x*smoothGain*swell);
                water.largeBand1Multiplier=Mathf.Clamp01(chopNow.y*smoothGain*chop);
                float share=Mathf.Lerp(1,settings.foamShare,shortSea-1); // Only a sea above the middle state loses foam.
                water.simulationFoamAmount=Whitecaps(chopNow.z*share*chop*(look?.Foam ?? 1));
                float rain=Mathf.InverseLerp(72000,11500,DayLux); // How dark the cloud is, 0 to 1 in full rain. Drops roughen the sea until it mirrors the sky less sharply.
                water.startSmoothness=.966f-settings.glassCut-.025f*shortSea-.02f*(chop-1)-.05f*rain;
                return;
            }
            float group=Mathf.Sin(.43f*t)*Mathf.Sin(.19f*t+1.7f);
            water.largeBand0Multiplier=Mathf.Clamp01(a.x*smoothGain*(1+.045f*group));
            water.largeBand1Multiplier=Mathf.Clamp01(a.y*smoothGain*(1+.085f*group));
            water.simulationFoamAmount=Whitecaps(a.z*(1+.15f*group)*(look?.Foam ?? 1));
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
                if(Mathf.Abs(delta)>1)Settle();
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
        SeaLook look=SeaLook.Of(RegionId.GullInlet); // Look of the water. Practice scenes keep this one. Null shows the darker one in the settings.
        /// <summary>Shows a region's water. next: its look, or null for the one in the settings. Boats ride the same in all of them. May be called every frame.</summary>
        public void Look(SeaLook next)
        {
            if(next==look)return;
            look=next;
            if(configured)Paint(); // Otherwise the first Set paints it.
        }
        // Writes color, what shows through, clarity, glow and ripples. The whitecaps follow the weather, in Bands. Ripples are only drawn: the search for wave heights leaves them out.
        void Paint()
        {
            bool tuned=settings && !Stock; // Stock shows HDRP's own water color and glow.
            var own=tuned?look:null;       // The region's look, where it counts.
            water.scatteringColor=tuned?settings.waterColor:new Color(0,.27f,.23f);
            Tint();
            var glow=own!=null?own.Glow.U():tuned?settings.waterGlow:new Vector3(.1f,.1f,.3f); // Everywhere, high water, steep crests.
            water.ambientScattering=glow.x;water.heightScattering=glow.y;water.displacementScattering=glow.z;
            water.refractionColor=own!=null?new Color(own.Through.X,own.Through.Y,own.Through.Z):new Color(0,.45f,.65f); // HDRP's own blue without a look.
            water.absorptionDistance=own?.Down ?? (tuned?7.4f:5);
            water.ripplesWindSpeed=tuned?Mathf.Min(settings.rippleWind*(own?.Ripple ?? 1),15):8; // km/h. HDRP takes 15 at most.
        }
        // Writes what has to follow the sunlight: the moving bright lines under water and the color of a region's water. Costs nothing: HDRP reads both every frame.
        /// <summary>Call it after giving the sun another color or strength.</summary>
        public void Tint()
        {
            if(!settings || Stock || !sun)return;                     // HDRP's own sea keeps what Set and Paint wrote.
            float cloud=Mathf.InverseLerp(ClearTint.b,StormTint.b,sun.color.b); // Share of blue light, 0 under a clear sun and 1 under storm cloud or the moon.
            water.causticsIntensity=1-cloud;                          // Only clear sunlight gathers into lines.
            if(look==null)return;                                     // The menu's sea keeps its color.
            if(sun.intensity<5000)cloud=0;                            // Lux. By moonlight the yellow deck lamp counts, which would turn the storm's color olive green.
            var color=look.Color*System.Numerics.Vector3.Lerp(System.Numerics.Vector3.One,SeaLook.Overcast,cloud);
            water.scatteringColor=new Color(color.X,color.Y,color.Z);
        }
        Texture2D streaks;             // Strength of each wave over the sea, for HDRP's water mask: the ripples in blue.
        static Texture2D Streaks(float wind)
        {
            const int size=128;        // Pixels on a side.
            var ripples=SeaLook.Streaks(size,wind);
            var pixels=new Color32[ripples.Length];
            for(int i=0;i<pixels.Length;i++)pixels[i]=new Color32(255,255,(byte)(255*ripples[i]),255);
            var picture=new Texture2D(size,size,TextureFormat.RGBA32,true,true){name="Calm streaks",wrapMode=TextureWrapMode.Repeat};
            picture.SetPixels32(pixels);picture.Apply(true,true);
            return picture;
        }
        /// <summary>Fills the view with water when a wave goes over the eye. under: whether the player is in the sea. Costs time even above water, so only then,
        /// and never aboard, because the Heron's hold lies below the waterline. May be called every frame.</summary>
        public void Dive(bool under){if(water.underWater!=under)water.underWater=under;}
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
                    water.ripplesChaos=tuned?.64f:.8f;
                    water.startSmoothness=.95f;
                    // Light bent by the ripples. Seen through more than about .65 m the crests cross over each other, and a net tears into loops.
                    water.maxRefractionDistance=tuned?.6f:1;  // Metres of water that bend the view.
                    water.causticsBand=tuned?2:1;             // Waves that gather the sunlight into bright lines: 2 the ripples, 1 the short swell.
                    water.virtualPlaneDistance=tuned?10:5;    // Metres below the surface where those lines are in focus. HDRP smooths the ripples first, so at 3 they were a blur.
                    water.causticsTilingFactor=tuned?2:1;     // HDRP draws the pattern at half its true size. This undoes it.
                    water.causticsIntensity=.5f;              // Strength of those lines. Tint sets it for the tuned sea.
                    if(tuned && !streaks)streaks=Streaks(settings.direction);
                    water.waterMask=tuned?streaks:null;       // Red and green, the two swells, stay full, so boats ride the same.
                    water.waterMaskExtent=new Vector2(420,420); // Metres until the streaks repeat.
                    Paint();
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
            bool first=Weather<0; // Nothing on screen yet to ease from.
            Weather=weather;front=-1;
            SetLighting(weather,first);
        }
        float front=-1;
        Exposure lens;
        float clearEV;
        public float CameraEV=>lens?lens.fixedExposure.value:float.NaN;
        // Share of its strength that a lamp in a closed room needs to look the same as in clear weather. 1 then, and .23 in full rain, when the camera has opened up for the dark sea.
        public float RoomLight=>lens?Mathf.Pow(2,lens.fixedExposure.value-clearEV):1;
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
            if(amount<0)SetLighting(Weather,true);
            else Front(amount);
        }
        void Illuminate(float skyEV,float stops)
        {
            var profile=sky.profile;
            if(profile.TryGet<GradientSky>(out var gradient))
                gradient.exposure.Override(LegacyStormPresentation ? skyEV:StormLight.Overcast(skyEV));
            if(!profile.TryGet<Exposure>(out var current) || current.mode.value!=ExposureMode.Fixed)return;
            // Always derive the target from the local volume's original setting.
            // Repeated front updates must never accumulate stops.
            if(lens!=current){lens=current;clearEV=lens.fixedExposure.value;}
            lens.fixedExposure.Override(clearEV-(LegacyStormPresentation ? 0:stops));
        }
        // For a scene that sets its own light, such as Bell Bank's practice. stops: how far the lens opens past clear weather.
        public void OpenLens(float stops){if(lens)lens.fixedExposure.Override(clearEV-stops);}
        public void Front(float amount)
        {
            Front(amount,true);
        }
        // amount: storm strength 0 to 1, or below 0 for the plain weather light.
        // cut: false during play, so that starting, ending or skipping a storm eases instead of snapping.
        public void Front(float amount,bool cut)
        {
            if(front==amount)
            {
                if(cut && fade>0){fade=0;ShowLight();}
                return;
            }
            bool jump=front<0 || amount<0 || Mathf.Abs(amount-front)>.06f;
            front=amount;
            if(amount<0) {SetLighting(Weather,cut);return;}
            Light(Mathf.Lerp(72000,11500,amount),Color.Lerp(ClearTint,StormTint,amount),
                Mathf.Lerp(10,8.2f,amount),amount,Mathf.Lerp(1f/2100,1f/85,amount*amount),cut,jump);
        }
        // The weather's light. x: ln of the sun's lux. y: sky EV before StormLight.Overcast.
        // z: stops the camera opens up for the storm. Faded as stops, in step with the sun's ln, so a clearing
        // storm only ever gets brighter. w: ln of the fog's density per metre.
        Vector4 light,gap;     // light: what the weather asks for now. gap: how far the screen was from it at the last jump.
        Color tint,tintGap;    // The same two for the sun's color.
        float fade;            // Share of the gap still showing, 1 at a jump and 0 once settled.
        Vector4 Shown=>light+gap*Mathf.SmoothStep(0,1,fade);
        Color ShownTint=>tint+tintGap*Mathf.SmoothStep(0,1,fade);

        // cut: show it at once. Otherwise jump: ease from what is on screen. Neither: a small step of a change under way.
        void Light(float lux,Color color,float skyEV,float storm,float density,bool cut,bool jump)
        {
            var next=new Vector4(Mathf.Log(lux),skyEV,StormLight.Stops(storm),Mathf.Log(density));
            if(cut)fade=0;
            else if(jump){gap=Shown-next;tintGap=ShownTint-color;fade=1;}
            light=next;tint=color;
            ShowLight();
        }
        float clear=1; // How many times farther than usual one sees in good weather.
        public void Clear(float times)
        {
            if(clear==times)return;
            clear=times;
            if(sun && sky && Weather>=0)ShowLight(); // Below 0, no weather has been set yet.
        }
        const float MoonLux=500;                       // Moonlight. The clear noon sun gives 72,000. Trial.
        const float NightStops=3.2f;                   // How far the camera opens past its clear daylight setting at night. Trial.
        const float NightStorm=.35f;                   // Share of the moonlight that full rain takes away. Trial.
        static readonly Color MoonTint=new Color(.62f,.74f,1);
        static readonly Color ClearTint=new Color(1,.92f,.78f),StormTint=new Color(.73f,.82f,1); // Color of the sunlight in clear weather, and under cloud.
        public bool Night {get;private set;}           // The sun stands in for the moon.
        public float Skylight=>Night?MoonLux/72000:1;  // Share of the day's light that comes from the sky. The sky is lit by the moon then.
        public float DayLux {get;private set;}=72000;  // What the sun would give now by day. Tells how stormy it is, also at night.
        public void SetNight(bool on)
        {
            if(Night==on)return;
            Night=on;
            if(sun && sky && Weather>=0)ShowLight();   // Below 0, no weather has been set yet.
        }
        void ShowLight()
        {
            var now=Shown;
            DayLux=Mathf.Exp(now.x);
            float storm=Mathf.InverseLerp(72000,11500,DayLux); // 0 clear to 1 full rain.
            sun.intensity=Night?MoonLux*(1-NightStorm*storm):DayLux;
            sun.color=Night?MoonTint:ShownTint;
            Tint();
            Illuminate(now.y,Night?NightStops:now.z);
            if(sky.profile.TryGet<Fog>(out var fog))
            {
                // The clear air of a region counts fully in good weather and not at all in a storm. The two numbers are Front's fog, metres.
                float good=Mathf.InverseLerp(Mathf.Log(85),Mathf.Log(2100),-now.w);
                float sight=Mathf.Exp(-now.w)*Mathf.Pow(clear,good); // Metres until two thirds is lost.
                fog.meanFreePath.Override(sight);
                LampGlow.Air(sight,lens?lens.fixedExposure.value:12.6f); // 12.6: the clear day's setting.
            }
            if(sun.TryGetComponent(out HDAdditionalLightData beams))beams.volumetricDimmer=StormLight.SunHaze(storm); // Counts only on High graphics, see SeaTrial.Graphics.
        }
        // Writes nothing once settled. Bell Bank's practice sets its own light every frame.
        void Update()
        {
            if(fade<=0)return;
            fade=Mathf.MoveTowards(fade,0,Time.deltaTime/(settings ? settings.lightSeconds:6));
            ShowLight();
        }
        void SetLighting(int weather,bool cut)=>
            Light(weather==0 ? 72000:weather==1 ? 30000:11500,weather==0 ? ClearTint:StormTint,
                weather==2 ? 8.2f:weather==1 ? 9.4f:10,weather==2 ? 1:weather==1 ? StormLight.Middle:0,1f/(weather==0 ? 2100:weather==1 ? 370:85),cut,true);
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
            bool available=searcher.Find(water,query,out var hit);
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
                    available=searcher.Find(water,query,out hit);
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
