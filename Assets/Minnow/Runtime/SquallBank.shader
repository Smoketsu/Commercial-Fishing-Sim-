Shader "Minnow/Squall bank"
{
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent-20" "RenderType"="Transparent" }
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
            float4 _Storm;
            struct In { float3 p:POSITION; float2 uv:TEXCOORD0; };
            struct Out { float4 clip:SV_POSITION; float3 p:TEXCOORD0; float2 uv:TEXCOORD1; float dist:TEXCOORD2; };
            Out Vert(In i)
            {
                Out o;
                float3 w=TransformObjectToWorld(i.p);
                o.clip=TransformWorldToHClip(w);
                o.dist=distance(GetAbsolutePositionWS(w),_WorldSpaceCameraPos);
                o.p=i.p*float3(130,1,95);
                o.uv=i.uv;
                return o;
            }
            float Grain(float2 p)
            {
                float3 v=frac(p.xyx*float3(.103,.109,.107));
                v+=dot(v,v.yzx+33.3);
                return frac((v.x+v.y)*v.z);
            }
            float Mist(float2 p)
            {
                float2 i=floor(p),f=frac(p);
                f=f*f*(3-2*f);
                return lerp(lerp(Grain(i),Grain(i+float2(1,0)),f.x),
                    lerp(Grain(i+float2(0,1)),Grain(i+1),f.x),f.y);
            }
            float4 Frag(Out i):SV_Target
            {
                float t=_Storm.x;
                float3 p=i.p;
                float2 q=(p.xz+p.y*float2(.16,.55))*.046+t*float2(.018,-.011);
                float n=.5*Mist(q)+.25*Mist(q*2.2)+.16*Mist(q*4.9)+.09*Mist(q*13);
                float veil=Mist(float2(p.z*.3+p.x*.16-p.y*.012*_Storm.y,t*.69+p.y*.081));
                float3 shade=lerp(float3(.042,.072,.115),float3(.35,.405,.47),n*n+smoothstep(52,108,p.y)*.32);
                float opacity=(1-smoothstep(1.12,1.42,i.uv.y+.26*(n-.5)))*.97;
                if(i.uv.x<.5)
                {
                    shade=lerp(float3(.085,.12,.185),float3(.31,.39,.48),veil*.45+n*.35);
                    opacity=(.32+.55*veil+.13*n)*smoothstep(1,21,i.dist)*(1-smoothstep(32,42,p.y));
                }
                shade+=float3(.35,.43,.62)*_Storm.w*exp(-abs(p.z-14)*.041);
                return float4(shade,saturate(opacity*_Storm.z));
            }
            ENDHLSL
        }
    }
}
