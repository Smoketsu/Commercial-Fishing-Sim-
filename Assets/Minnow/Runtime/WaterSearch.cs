using System;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine.Rendering.HighDefinition;

namespace Minnow
{
    /// <summary>
    /// Finds the height of the drawn sea at one place. HDRP's own ProjectPointOnWaterSurface runs the search as ordinary C#. HDRP also has
    /// the same search as a Burst job, which is machine code made for it, so this runs that job for one place, at once, on the calling thread.
    /// A boat under way asks for about 200 heights a frame.
    /// </summary>
    public sealed class WaterSearch : IDisposable
    {
        public bool Slow;                       // Use HDRP's ordinary search, for comparing the two.
        NativeArray<float3> target,start;       // One place each, world metres: where the height is wanted, and where the search begins.
        NativeArray<float3> found,normal,candidate,direction; // The answer: the point on the water, its slope, the undisturbed point it came from, and the water's current there.
        NativeArray<float> error;               // How far off the answer is, metres.
        NativeArray<int> steps;                 // Steps the search took.

        /// <summary>The same as water.ProjectPointOnWaterSurface.</summary>
        /// <param name="water">The sea.</param>
        /// <param name="query">Where to look, and how exactly.</param>
        /// <param name="hit">The answer. Only good when this returns true.</param>
        public bool Find(WaterSurface water,WaterSearchParameters query,out WaterSearchResult hit)
        {
            var sea=default(WaterSimSearchData); // The waves of this moment, read back from the graphics card, or worked out on the processor, as HDRP is set.
            if(Slow || !water.FillWaterSearchData(ref sea))return water.ProjectPointOnWaterSurface(query,out hit);
            if(!target.IsCreated)Create();
            target[0]=query.targetPositionWS;start[0]=query.startPositionWS;
            new WaterSimulationSearchJob
            {
                simSearchData=sea,targetPositionWSBuffer=target,startPositionWSBuffer=start,
                error=query.error,maxIterations=query.maxIterations,
                includeDeformation=query.includeDeformation,excludeSimulation=query.excludeSimulation,outputNormal=query.outputNormal,
                projectedPositionWSBuffer=found,normalWSBuffer=normal,errorBuffer=error,
                candidateLocationWSBuffer=candidate,directionBuffer=direction,stepCountBuffer=steps
            }.Run(1);
            hit=new WaterSearchResult{projectedPositionWS=found[0],normalWS=normal[0],error=error[0],
                candidateLocationWS=candidate[0],currentDirectionWS=direction[0],numIterations=steps[0]};
            // The job does not say when its search fails. It then leaves the point at exactly zero, so let HDRP's own search decide.
            return !hit.projectedPositionWS.Equals(float3.zero) || water.ProjectPointOnWaterSurface(query,out hit);
        }

        void Create()
        {
            NativeArray<T> One<T>() where T:struct=>new NativeArray<T>(1,Allocator.Persistent);
            target=One<float3>();start=One<float3>();found=One<float3>();normal=One<float3>();
            candidate=One<float3>();direction=One<float3>();error=One<float>();steps=One<int>();
        }

        /// <summary>Frees the memory. The next search makes it again.</summary>
        public void Dispose()
        {
            if(!target.IsCreated)return;
            target.Dispose();start.Dispose();found.Dispose();normal.Dispose();
            candidate.Dispose();direction.Dispose();error.Dispose();steps.Dispose();
        }
    }
}
