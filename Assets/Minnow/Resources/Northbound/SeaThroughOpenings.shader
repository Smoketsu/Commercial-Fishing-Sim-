// Lets the sea show again where an earlier water exclusion sheet hid it. It paints nothing.
// NorthboundView puts it on walls just outside her rooms, so the sea comes back only where a door or window is open to them.
// It is in Resources so that a build always includes it: only code refers to it.
Shader "Minnow/Sea through openings"
{
    SubShader
    {
        // One after HDRP's exclusion sheets, which are at Geometry, because the last one drawn decides.
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Geometry+1" }
        Pass
        {
            Name "StencilTag"
            Tags { "LightMode"="StencilTag" } // The pass in which HDRP collects water exclusion, after the solid parts are in the depth buffer.
            Cull Off ZWrite Off ZTest LEqual
            // Bit 1 is HDRP's StencilUsage.WaterExclusion. Clearing it means that water may be drawn here.
            Stencil { WriteMask 1 Ref 0 Comp Always Pass Replace }
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            // pos: a corner of the wall, model metres.
            float4 Vert(float3 pos:POSITION):SV_POSITION { return TransformWorldToHClip(TransformObjectToWorld(pos)); }
            float4 Frag():SV_Target { return 0; }
            ENDHLSL
        }
    }
}
