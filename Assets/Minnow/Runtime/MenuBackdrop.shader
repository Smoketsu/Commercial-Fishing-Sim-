// The painted sky, mountains and shores behind the main menu. Shows the picture's own colours, without light, fog or exposure.
// MenuScene.cs draws it twice: far off as it is, and at the shoreline with only the land cut out.
Shader "Minnow/Menu backdrop"
{
    SubShader
    {
        // After the sea, which hides the picture's foot, and before spray and foam.
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent-40" "RenderType"="Transparent" }
        Pass
        {
            Name "ForwardOnly"
            Tags { "LightMode"="ForwardOnly" }
            Cull Off ZWrite Off ZTest LEqual
            Blend SrcAlpha OneMinusSrcAlpha, Zero One
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            struct Input { float3 p:POSITION; float2 uv:TEXCOORD0; };
            struct Varying { float4 clip:SV_POSITION; float2 uv:TEXCOORD0; };
            Texture2D _Picture;             // Tools/Menu/backdrop.py paints it. Its alpha is 1 only on the land.
            SamplerState sampler_Picture;
            float _Cut;                     // 1 shows only the land, 0 the whole picture.
            Varying Vert(Input i)
            {
                Varying o;
                o.clip=TransformWorldToHClip(TransformObjectToWorld(i.p));
                o.uv=i.uv;
                return o;
            }
            float4 Frag(Varying i):SV_Target
            {
                float4 paint=_Picture.Sample(sampler_Picture,i.uv);
                return float4(paint.rgb,lerp(1,paint.a,_Cut));
            }
            ENDHLSL
        }
    }
}
