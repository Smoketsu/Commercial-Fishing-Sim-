// HDRP 17.0 WaterDecal atlas contract. The pass draws one cached unit
// pressure footprint. Per-instance amplitude, rotation and size come from HDRP.
Shader "Minnow/Water pressure"
{
    Properties
    {
        [HideInInspector] _AffectDeformation("Deformation", Float) = 1
        [HideInInspector] _AffectFoam("Foam", Float) = 1
        [HideInInspector] _Shelter("Wheelhouse", Float) = 0
    }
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
            float _Shelter;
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
                if(_Shelter>.5)
                {
                    float2 edge=smoothstep(.72,1,abs(i.uv));
                    return float4(-(1-edge.x)*(1-edge.y),0,0,0);
                }
                float r=dot(i.uv,i.uv);
                float v=saturate(1-r);
                // HDRP 17 reads YZ as surface and deep foam per second.
                return float4(v*v*(1-2.25*r),2.2*v*v,2.8*v,0);
            }
            ENDHLSL
        }
    }
}
