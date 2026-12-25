// The burning end of a lit cigarette: red-hot cracks between black crust and grey ash, from the model's own colours.
// It ignores lamps, which washed it out to a pale disc. It is in Resources so that a build always includes it: only code refers to it.
Shader "Minnow/Cigarette ember"
{
    Properties
    {
        [HideInInspector] _FoamLight("Radiance and fog extinction", Vector) = (2500,2200,1800,0) // The daylight on white water, copied from HullContact.
        [HideInInspector] _Coal("Model colours", 2D) = "red" {} // The cigarette's colour sheet. Its coal is red and black.
    }
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent" "RenderType"="Transparent" }
        Pass
        {
            Name "ForwardOnly"
            Tags { "LightMode"="ForwardOnly" }
            Cull Back ZWrite On ZTest LEqual
            Blend One Zero, Zero One // Solid. It is in the transparent queue only because this pass alone cannot join HDRP's solid objects.
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            float4 _FoamLight;
            TEXTURE2D(_Coal);
            SAMPLER(sampler_Coal);
            struct In { float3 pos:POSITION; float2 uv:TEXCOORD0; };      // uv = place on the colour sheet.
            struct Out { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; };
            Out Vert(In v)
            {
                Out o;
                o.pos=TransformObjectToHClip(v.pos);
                o.uv=v.uv;
                return o;
            }
            float4 Frag(Out i):SV_Target
            {
                float3 paint=SAMPLE_TEXTURE2D(_Coal,sampler_Coal,i.uv).rgb;
                float heat=smoothstep(.05,.8,paint.r-paint.b); // 0 on crust and ash, 1 in the hottest cracks.
                float breath=.85+.15*sin(2.1*_Time.y);          // The coal slowly brightens and dims.
                float3 glow=float3(1.4,.2*heat,.01)*heat*breath;  // As bright on screen at noon as at night, and past white in red, so it can bloom.
                return float4(glow+paint*_FoamLight.rgb*.25*GetCurrentExposureMultiplier(),1);
            }
            ENDHLSL
        }
    }
}
