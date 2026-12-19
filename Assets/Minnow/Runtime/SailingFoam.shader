Shader "Minnow/Sailing foam"
{
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent+15" "RenderType"="Transparent" }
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
            struct In { float3 p:POSITION; float4 uv:TEXCOORD0; };
            struct Out { float4 clip:SV_POSITION; float4 uv:TEXCOORD0; float2 world:TEXCOORD1; };
            Out Vert(In i)
            {
                Out o;
                o.clip=TransformWorldToHClip(GetCameraRelativePositionWS(i.p));
                o.uv=i.uv;
                o.world=i.p.xz;
                return o;
            }
            float Hash(float2 p)
            {
                float3 v=frac(p.xyx*float3(.103,.109,.107));
                v+=dot(v,v.yzx+33.3);
                return frac((v.x+v.y)*v.z);
            }
            float Noise(float2 p)
            {
                float2 i=floor(p),f=frac(p);
                f=f*f*(3-2*f);
                return lerp(lerp(Hash(i),Hash(i+float2(1,0)),f.x),
                    lerp(Hash(i+float2(0,1)),Hash(i+1),f.x),f.y);
            }
            float4 Frag(Out i) : SV_Target
            {
                float edge=saturate(1-dot(i.uv.xy,i.uv.xy));
                if(i.uv.w<-1.5)
                {
                    float2 st=i.uv.xy*float2(6,3.4)-float2(0,_Time.y*5);
                    float curl=Noise(st)+.5*Noise(3.9*st);
                    float air=smoothstep(.66,1.54,curl+.55*Noise(13*st+curl));
                    float3 tint=lerp(float3(.036,.21,.24),float3(.84,.94,.95),air);
                    return float4(tint,i.uv.z*(.53+.46*air));
                }
                if(i.uv.w<0) return float4(.83,.95,1,edge*i.uv.z);
                float2 p=i.world;
                float cloud=Noise(p*1.64+_Time.y*.4);
                float swirl=Noise(p*5.2-cloud*2+_Time.y*.24);
                float air=Noise(p*21+swirl*3);
                float foam=smoothstep(.25,.82,cloud*.41+swirl*.38+air*.42);
                float coverage=saturate(edge*(.26+foam)*i.uv.z*1.42);
                return float4(lerp(float3(.075,.32,.36),float3(.84,.95,.92),foam),coverage);
            }
            ENDHLSL
        }
    }
}
