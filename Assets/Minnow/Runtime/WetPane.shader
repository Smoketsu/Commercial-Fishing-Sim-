Shader "Minnow/Windshield water"
{
    Properties { _Film("Surface height", 2D) = "black" {} }
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent+30" "RenderType"="Transparent" }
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
            TEXTURE2D(_Film);
            SAMPLER(sampler_Film);
            float4 _Film_TexelSize;
            struct In { float3 pos:POSITION; float2 uv:TEXCOORD0; };
            struct Out { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; };
            Out Vert(In v)
            {
                Out o;
                o.pos=TransformObjectToHClip(v.pos);
                o.uv=v.uv;
                return o;
            }
            float HeightAt(float2 uv)
            {
                return SAMPLE_TEXTURE2D_LOD(_Film,sampler_Film,uv,0).r;
            }
            float4 Frag(Out i):SV_Target
            {
                float2 f=_Film_TexelSize.xy;
                float2 dx=ddx(i.uv)/f, dy=ddy(i.uv)/f;
                // Follow the radius of the rubber gaskets and isolate atlas edges.
                float2 q=(frac(i.uv*float2(3,1))-.5)*float2(.736,.98);
                clip(.053-length(max(abs(q)-float2(.314,.436),0)));
                float h=HeightAt(i.uv);
                clip(h-.018);
                float2 slope=float2(HeightAt(i.uv+float2(f.x,0))-HeightAt(i.uv-float2(f.x,0)),
                    HeightAt(i.uv+float2(0,f.y))-HeightAt(i.uv-float2(0,f.y)));
                float2 bend=float2(dot(slope,dx),dot(slope,dy));
                float2 screen=i.pos.xy*_ScreenSize.zw;
                float3 col=SampleCameraColor(clamp(screen+clamp(bend,-1,1)*.023,.001,.999),0);
                col*=.78+.31*h+.41*slope.y;
                col+=float3(.75,.90,1)*(.055*h+.78*smoothstep(.15,.59,dot(slope,float2(-.4,.88))));
                col+=float3(.41,.57,.69)*smoothstep(.48,.79,length(slope))*.4;
                return float4(col,smoothstep(.02,.31,h)*.93);
            }
            ENDHLSL
        }
    }
}
