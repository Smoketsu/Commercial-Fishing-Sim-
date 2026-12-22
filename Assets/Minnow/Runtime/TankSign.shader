// Letters for the live crab practice signs. Unity's own text shader draws through walls. This one does not.
Shader "Minnow/Tank sign"
{
    Properties { _MainTex("Font letters", 2D) = "white" {} } // The font's letter sheet. Only its alpha is used.
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent" "RenderType"="Transparent" }
        Pass
        {
            Name "ForwardOnly"
            Tags { "LightMode"="ForwardOnly" }
            Cull Off ZWrite Off ZTest LEqual // LEqual hides a letter behind anything solid.
            Blend SrcAlpha OneMinusSrcAlpha, Zero One
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            TEXTURE2D(_MainTex);
            SAMPLER(sampler_MainTex);
            struct In { float3 pos:POSITION; float4 ink:COLOR; float2 uv:TEXCOORD0; };     // ink = letter colour, uv = place on the sheet.
            struct Out { float4 pos:SV_POSITION; float4 ink:COLOR; float2 uv:TEXCOORD0; }; // The same, with the place on screen.
            Out Vert(In v)
            {
                Out o;
                o.pos=TransformObjectToHClip(v.pos);
                o.ink=v.ink;
                o.uv=v.uv;
                return o;
            }
            float4 Frag(Out i):SV_Target
            {
                return float4(i.ink.rgb,i.ink.a*SAMPLE_TEXTURE2D(_MainTex,sampler_MainTex,i.uv).a);
            }
            ENDHLSL
        }
    }
}
