using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public sealed class Ocean : MonoBehaviour, ISea
    {
        public WaterSurface water;
        public Volume sky;
        public Light sun;
        public int Misses {get;private set;}
        public int Samples {get;private set;}
        public int Weather {get;private set;}=-1;
        public int SeaState {get;private set;}=-1;
        public float Gain {get;private set;}
        public void Set(int sea,float gain,int weather)
        {
            if (sea!=SeaState || gain!=Gain)
            {
                SeaState=sea; Gain=gain;
                water.largeWindSpeed=sea==0 ? 13 : sea==1 ? 32 : 57;
                water.largeBand0Multiplier=(sea==0 ? .34f : sea==1 ? .68f : 1f)*gain;
                water.largeBand1Multiplier=water.largeBand0Multiplier*.72f;
                water.largeOrientationValue=32;
            }
            if (weather==Weather) return;
            Weather=weather;
            SetLighting(weather);
        }
        float front=-1;
        public void Front(float amount)
        {
            if(front==amount) return;
            front=amount;
            if(amount<0) {SetLighting(Weather);return;}
            sun.intensity=Mathf.Lerp(72000,11500,amount);
            sun.color=Color.Lerp(new Color(1,.92f,.78f),new Color(.73f,.82f,1),amount);
            if(sky.profile.TryGet<GradientSky>(out var gradient))
                gradient.exposure.Override(Mathf.Lerp(10,8.2f,amount));
            if(sky.profile.TryGet<Fog>(out var fog))
                fog.meanFreePath.Override(1/Mathf.Lerp(1f/2100,1f/85,amount*amount));
        }
        void SetLighting(int weather)
        {
            if(sky.profile.TryGet<GradientSky>(out var gradient))
                gradient.exposure.Override(weather==2 ? 8.2f:weather==1 ? 9.4f:10);
            sun.intensity=weather==0 ? 72000 : weather==1 ? 30000 : 11500;
            sun.color=weather==0 ? new Color(1,.92f,.78f) : new Color(.73f,.82f,1);
            if (sky.profile.TryGet<Fog>(out var fog))
                fog.meanFreePath.Override(weather==0 ? 2100 : weather==1 ? 370 : 85);
        }
        public float Height(V world)=>Project(world,true);
        // Visual markers must not inflate the host simulation query counters.
        public float DisplayHeight(V world)=>Project(world,false);
        float Project(V world,bool gameplay)
        {
            if(gameplay) Samples++;
            var point=new Unity.Mathematics.float3(world.X,0,world.Z);
            var query=new WaterSearchParameters
            {
                startPositionWS=point, targetPositionWS=point,
                error=.015f, maxIterations=10, includeDeformation=false, excludeSimulation=false
            };
            if (water.ProjectPointOnWaterSurface(query,out var hit) &&
                Mathf.Abs(hit.projectedPositionWS.y)<20 && hit.error<.35f)
                return hit.projectedPositionWS.y;
            if(!gameplay) return 0;
            Misses++;
            // Fail visibly during HDRP startup or when script interactions are disabled.
            if (Misses==1) Debug.LogWarning("Minnow: water query unavailable. Using sea level for this sample. Check F3.");
            return 0;
        }
    }
}
