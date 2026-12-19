// HDRP 17.0 WaterDecal atlas contract. The pass draws one cached unit
// pressure footprint. Per-instance amplitude, rotation and size come from HDRP.
Shader "Minnow/Water pressure"
{
    Properties { [HideInInspector] _AffectDeformation("Deformation", Float) = 1 }
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "ShaderGraphTargetId"="WaterDecalSubTarget" }
        Pass
        {
            Name "DeformationAndFoam"
            Cull Off ZTest Always ZWrite Off
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            struct Out { float4 clip : SV_POSITION; float2 uv : TEXCOORD0; };
            Out Vert(uint id : SV_VertexID)
            {
                Out o;
                o.clip=GetFullScreenTriangleVertexPosition(id);
                o.uv=GetFullScreenTriangleTexCoord(id)*2-1;
                return o;
            }
            float4 Frag(Out i) : SV_Target
            {
                float r=dot(i.uv,i.uv);
                float v=saturate(1-r);
                return float4(v*v*(1-2.25*r),0,0,0);
            }
            ENDHLSL
        }
    }
}
