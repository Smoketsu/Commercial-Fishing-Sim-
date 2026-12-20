Shader "Minnow/Sailing foam"
{
    Properties
    {
        _Froth("Aerated water", 2D) = "gray" {}
        _Spume("Breaking spray", 2D) = "black" {}
        [HideInInspector] _HasSpume("Spray loaded", Float) = 0
        _Lace("Foam edges", 2D) = "gray" {}
        [HideInInspector] _HasFoamMaps("Maps loaded", Float) = 0
    }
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
            Texture2D _Froth, _Lace, _Spume;
            SamplerState sampler_Froth;
            float _HasFoamMaps, _HasSpume;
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
            float Spume(float2 uv,float frame)
            {
                float2 tile=float2(fmod(frame,4),3-floor(frame*.25));
                return _Spume.Sample(sampler_Froth,(tile+uv*.96+.02)*.25).r;
            }
            float4 Frag(Out i) : SV_Target
            {
                float edge=saturate(1-dot(i.uv.xy,i.uv.xy));
                if(i.uv.w<-2.5)
                {
                    float age=saturate(-i.uv.w-3);
                    float f=age*15;
                    float2 uv=i.uv.xy*.5+.5;
                    float a=lerp(Spume(uv,floor(f)),Spume(uv,min(15,floor(f)+1)),frac(f));
                    if(_HasSpume<.5)a=edge*Noise(uv*21);
                    float life=smoothstep(0,.12,age)*(1-smoothstep(.36,1,age));
                    return float4(.83,.94,.98,a*life*i.uv.z*.86);
                }
                if(i.uv.w<-1.5)
                {
                    float2 st=i.uv.xy*float2(6,3.4)-float2(0,_Time.y*5);
                    float curl=Noise(st)+.5*Noise(3.9*st);
                    float air=smoothstep(.66,1.54,curl+.55*Noise(13*st+curl));
                    float3 tint=lerp(float3(.036,.21,.24),float3(.84,.94,.95),air);
                    return float4(tint,i.uv.z*(.53+.46*air));
                }
                if(i.uv.w<0) return float4(.83,.95,1,edge*i.uv.z);
                if(i.uv.w>8.5)
                {
                    float v=i.uv.x;
                    float2 q=float2(v-_Time.y*1.48,i.uv.y*.88);
                    float curl=Noise(q*float2(1.9,3.8));
                    float fringe=_Lace.Sample(sampler_Froth,q*.82+curl*.13).r;
                    float air=smoothstep(.28,.88,curl*.79+fringe*.88);
                    float cut=1-smoothstep(.07,.94,v+(.46-air)*.7);
                    float3 col=lerp(float3(.09,.39,.43),float3(.90,.97,.95),air);
                    return float4(col,cut*i.uv.z*(.54+.46*air)*(1-smoothstep(.72,1,v)));
                }
                if(i.uv.w>3)
                {
                    bool prop=i.uv.w>4.5;
                    float2 uv=i.uv.xy;
                    float t=_Time.y;
                    float2 st;
                    float shape,white;
                    if(prop)
                    {
                        // Jet momentum turns the foam over. Anchor the fine
                        // bubbles to the surface across overlapping footprints.
                        float2 water=i.world;
                        float2 curl=float2(Noise(water*1.15+t*.94),Noise(water.yx*1.36-t*.66))-.5;
                        float surge=Noise(water*.82+curl+float2(.1,.79)*t);
                        float2 drift=uv+curl*.42;
                        st=water*.63+curl*.56+t*float2(.09,.21);
                        shape=saturate(edge*1.91)*(1-smoothstep(.39,1.22,length(drift)));
                        white=.09+.42*surge+.12*sin(uv.y*6+t*7+i.uv.w);
                    }
                    else
                    {
                        st=float2(uv.x*2.47,uv.y*.34);
                        float roll=Noise(st*2.2+t*.32);
                        float ridge=.33+.25*(roll-.5);
                        float crest=1-smoothstep(.025,.27,abs(uv.x-ridge));
                        float tongue=1-smoothstep(.24,.90+.10*roll,uv.x);
                        shape=saturate(tongue+.23*crest)*smoothstep(0,.18,uv.x);
                        white=.018+.31*crest+.17*roll;
                    }
                    float2 at=st+Noise(st*3.1-t*.3)*.17;
                    float lace=_Lace.Sample(sampler_Froth,at*.62).r;
                    float froth=_Froth.Sample(sampler_Froth,at.yx*1.14+t*.03).r;
                    if(_HasFoamMaps<.5){lace=Noise(at*7)*.52;froth=Noise(at*16)*.52;}
                    float density=shape*i.uv.z;
                    float air=smoothstep(.45,1.14,white+lace*.92+froth*.74+.10*density);
                    float3 tint=lerp(float3(.014,.27,.29),float3(.85,.98,.97),air);
                    return float4(tint,saturate(density*(.43+.57*air+.44*froth)));
                }
                // Surface history uses metres in world space so the foam stays
                // behind when the boat turns. Only the short-lived eddies move.
                bool trail=i.uv.w<3;
                bool jet=i.uv.w<1.5;
                float age=trail ? i.uv.y : 0;
                float2 p=i.world;
                float2 flow=float2(Noise(p*.39+_Time.y*.21),Noise(p*.48-_Time.y*.17))-.5;
                float2 st=p+flow*.69;
                float eddy=Noise(st*1.08+flow);
                float froth=_Froth.Sample(sampler_Froth,st*.18+_Time.y*float2(.023,-.014)).r;
                float lace=_Lace.Sample(sampler_Froth,st.yx*.41+flow*.17).r;
                if(_HasFoamMaps<.5)
                {
                    froth=Noise(st*3.8)*.56;
                    lace=Noise(st*11)*.49;
                }
                float turbulence=saturate(.56*eddy+.93*froth+.62*lace-.14);
                float x=abs(i.uv.x+.34*flow.x+.16*(eddy-.5));
                float envelope=trail ? 1-smoothstep(.18,1,x) : saturate(edge*1.5);
                if(trail)envelope*=1-smoothstep(.81,1,abs(i.uv.x));
                // Dense white bubbles collapse first. Thin strands separate
                // from the remaining blue-green patch as it spreads.
                float density=i.uv.z*envelope;
                float cloud=saturate(density*(1.15+eddy*.53));
                float air=smoothstep(.57,1.16,turbulence+.52*density-.017*age);
                if(jet)air*=.62+.38*exp(-age*.55);
                float veins=saturate(.20+1.19*lace+.72*froth+.53*eddy);
                float islands=smoothstep(.14,.81,turbulence+.28*density-.009*age);
                float thin=jet ? .74 : .34;
                float opacity=saturate(cloud*lerp(thin,1,air)*(.29+.78*islands)*veins);
                if(jet)opacity=max(opacity,cloud*.50*(.48+eddy));
                float3 deep=jet ? float3(.018,.30,.31) : float3(.055,.24,.27);
                float3 surface=lerp(float3(.23,.62,.64),float3(.91,.97,.93),veins);
                return float4(lerp(deep,surface,air),opacity);
            }
            ENDHLSL
        }
    }
}
