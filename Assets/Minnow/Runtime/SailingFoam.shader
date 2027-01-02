Shader "Minnow/Sailing foam"
{
    Properties
    {
        [HideInInspector] _WakeAudit("Test material only", Float) = 0
        [HideInInspector] _FoamLight("Radiance and fog extinction", Vector) = (2500,2200,1800,0)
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
            #pragma shader_feature_local _ MINNOW_WAKE_AUDIT
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            struct In { float3 p:POSITION; float4 uv:TEXCOORD0; };
            struct Out
            {
                float4 clip:SV_POSITION;
                float4 uv:TEXCOORD0;
                float2 world:TEXCOORD1;
                float2 originalZW:TEXCOORD2;
                float4 lightAndVisibility:TEXCOORD3;
            };
            float4 _FoamLight;
            #if defined(MINNOW_WAKE_AUDIT)
            // Cloned Editor material only. 0 = original, 1 = old 8 cm trial,
            // 2 = mark protected pixels, 3 = old unlit colors,
            // 4 = omit trails and boils, 5 = previous guard and mesh.
            float _WakeAudit;
            #endif
            Out Vert(In i)
            {
                Out o;
                o.clip=TransformWorldToHClip(GetCameraRelativePositionWS(i.p));
                o.originalZW=o.clip.zw;
                bool trail=i.uv.w==1 || i.uv.w==2;
                // Age in seconds. The track widens and its station spacing
                // doubles at 2 s. Increase tolerance before the coarser rows.
                float ramp=smoothstep(.02,.16,i.uv.y);
                float allowance=lerp(.08,.16,smoothstep(.30,2.0,i.uv.y));
                #if defined(MINNOW_WAKE_AUDIT)
                if(_WakeAudit<1.5)ramp=smoothstep(.04,.30,i.uv.y);
                if(i.uv.w==10)o.clip.z=UNITY_NEAR_CLIP_VALUE*o.clip.w;
                if(i.uv.w>10 && i.uv.w<14)
                {
                    trail=true;
                    allowance=i.uv.w==11?.16:(i.uv.w==13?.04:.08);
                }
                else if(_WakeAudit<1.5)
                {
                    trail=trail && _WakeAudit>.5;
                    allowance=.08;
                }
                #endif
                bool boil=i.uv.w>4.5 && i.uv.w<8.5;
                bool contact=boil || i.uv.w==1 || i.uv.w==2;
                #if defined(MINNOW_WAKE_AUDIT)
                contact=contact && _WakeAudit>1.5 && _WakeAudit<4.5;
                #endif
                if(trail || contact)
                {
                    float3 ray=_WorldSpaceCameraPos.xyz-i.p;
                    float distanceToEye=length(ray);
                    float3 towardEye=ray/max(.001,distanceToEye);
                    float shift=min(allowance/max(.25,towardEye.y),.24);
                    shift*=smoothstep(.04,.22,towardEye.y)*ramp;
                    // The overlay mesh sits 42 mm above the sea. A prop boil
                    // can stand higher still. Test the waterline behind this
                    // small lift against opaque gear, along the SAME screen ray.
                    // Never move the rendered vertices or the sea depth test.
                    if(contact && distanceToEye>1 && towardEye.y>0)
                    {
                        float lift=boil?.10:.045;
                        float back=min(lift/max(.25,towardEye.y),.22);
                        float4 baseClip=TransformWorldToHClip(GetCameraRelativePositionWS(i.p)-towardEye*back);
                        if(baseClip.w>0)o.originalZW=baseClip.zw;
                    }
                    if(trail && distanceToEye>1 && shift>0)
                    {
                        // Preserve screen position, UV interpolation and world
                        // position. Only depth tested against the sea changes.
                        float4 test=TransformWorldToHClip(GetCameraRelativePositionWS(i.p)+towardEye*shift);
                        if(test.w>0)o.clip.z=test.z*(o.clip.w/test.w);
                    }
                }
                o.uv=i.uv;
                o.world=i.p.xz;
                // The destination water is already fogged. Attenuate the
                // contrast of this layer without adding a second sky color.
                float visibility=exp(-_FoamLight.w*distance(i.p,_WorldSpaceCameraPos.xyz));
                o.lightAndVisibility=float4(_FoamLight.rgb*GetCurrentExposureMultiplier(),visibility);
                #if defined(MINNOW_WAKE_AUDIT)
                if(_WakeAudit>2.5 && _WakeAudit<3.5)o.lightAndVisibility=1;
                #endif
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
                #if defined(MINNOW_WAKE_AUDIT)
                // Draw in index order from footprint to original depth.
                if(i.uv.w>9.5)
                {
                    if(i.uv.w<10.5)return float4(1,0,0,1);
                    if(i.uv.w<11.5)return float4(.82,0,1,1);
                    if(i.uv.w<12.5)return float4(1,.22,0,1);
                    if(i.uv.w<13.5)return float4(1,1,0,1);
                    return float4(0,.85,1,1);
                }
                #endif
                // HDRP binds its opaque depth pyramid for transparent draws.
                // The hardware test sees water as well. Require the waterline
                // to pass against solid surfaces independently.
                bool history=i.uv.w>.5 && i.uv.w<2.5;
                bool protect=history || (i.uv.w>4.5 && i.uv.w<8.5);
                #if defined(MINNOW_WAKE_AUDIT)
                if(protect && _WakeAudit>3.5 && _WakeAudit<4.5)return 0;
                if(_WakeAudit>4.5)protect=history;
                protect=protect && _WakeAudit>1.5;
                #endif
                if(protect)
                {
                    float surface=LoadCameraDepth((uint2)i.clip.xy);
                    float original=i.originalZW.x/i.originalZW.y;
                    // Interpolated clip depth and stored raster depth can
                    // round to opposite sides of a tie. Favor solid pixels
                    // within eight D24 steps, excluding cleared sky.
                    const float tie=8.0/16777215.0;
                    #if UNITY_REVERSED_Z
                    bool hidden=surface>0 && original<=surface+tie;
                    #else
                    original=(original-UNITY_NEAR_CLIP_VALUE)/(1-UNITY_NEAR_CLIP_VALUE);
                    bool hidden=surface<1 && original>=surface-tie;
                    #endif
                    if(hidden)
                    {
                        #if defined(MINNOW_WAKE_AUDIT)
                        if(_WakeAudit<2.5)return float4(1,0,1,1);
                        #endif
                        return 0;
                    }
                }
                float edge=saturate(1-dot(i.uv.xy,i.uv.xy));
                if(i.uv.w<-2.5)
                {
                    // A puff of spindrift, torn along the wind. The number tells the puffs apart.
                    float2 q=i.uv.xy*float2(1.5,1.9)+round(i.uv.w)*float2(5.7,9.1);
                    float torn=.62*Noise(q*1.7)+.38*Noise(q*5.3);
                    // Fade out in front of anything solid instead of cutting a straight line into it.
                    float gap=LinearEyeDepth(LoadCameraDepth((uint2)i.clip.xy),_ZBufferParams)-i.clip.w;
                    float body=edge*edge*smoothstep(.22,.78,torn+.3*edge)*saturate(gap*1.4);
                    return i.lightAndVisibility*float4(.87,.95,1,body*i.uv.z);
                }
                if(i.uv.w<-1.5)
                {
                    float2 st=i.uv.xy*float2(6,3.4)-float2(0,_Time.y*5);
                    float curl=Noise(st)+.5*Noise(3.9*st);
                    float air=smoothstep(.66,1.54,curl+.55*Noise(13*st+curl));
                    float3 tint=lerp(float3(.036,.21,.24),float3(.84,.94,.95),air);
                    return i.lightAndVisibility*float4(tint,i.uv.z*(.53+.46*air));
                }
                if(i.uv.w<0) return i.lightAndVisibility*float4(.83,.95,1,edge*i.uv.z);
                if(i.uv.w>8.5)
                {
                    // Keep a continuous root. Erode only the edge where the
                    // sheet thins. Spray breakup lives on the surface itself.
                    float v=i.uv.x;
                    float2 q=float2(v-_Time.y*1.21,i.uv.y*.75);
                    float curl=Noise(q*float2(2.4,4.8));
                    float fringe=_Lace.Sample(sampler_Froth,q*.73+curl*.14).r;
                    float cells=Noise(q*float2(7,21)+curl);
                    float grains=Spume(frac(q*1.6),floor(frac(_Time.y*1.3)*16));
                    float air=smoothstep(.16,.88,curl*.56+fringe*.9+cells*.32);
                    float fine=Noise(q*float2(31,63)+cells);
                    float tear=.45*air+.25*cells+.16*lerp(cells,grains,_HasSpume)+.14*fine;
                    float rim=smoothstep(.02,.83,v);
                    float fade=1-smoothstep(.04,.92,v+(.48-tear)*1.08);
                    float alpha=fade*smoothstep(-.23,.02,v)*(1-smoothstep(.60,1,v));
                    float film=lerp(1,smoothstep(.29,.72,tear+fine*.21),rim);
                    float3 col=lerp(float3(.052,.33,.37),float3(.87,.98,.96),saturate(air+.24*fine));
                    return i.lightAndVisibility*float4(col,saturate(alpha*film*i.uv.z*(.96+.38*air)));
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
                        shape=saturate(tongue+.23*crest)*smoothstep(0,.105,uv.x);
                        white=.018+.31*crest+.17*roll;
                    }
                    float2 at=st+Noise(st*3.1-t*.3)*.17;
                    float lace=_Lace.Sample(sampler_Froth,at*.62).r;
                    float froth=_Froth.Sample(sampler_Froth,at.yx*1.14+t*.03).r;
                    if(_HasFoamMaps<.5){lace=Noise(at*7)*.52;froth=Noise(at*16)*.52;}
                    float density=shape*i.uv.z;
                    float air=smoothstep(.45,1.14,white+lace*.92+froth*.74+.10*density);
                    float3 tint=lerp(float3(.014,.27,.29),float3(.85,.98,.97),air);
                    return i.lightAndVisibility*float4(tint,saturate(density*(.43+.57*air+.44*froth)));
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
                return i.lightAndVisibility*float4(lerp(deep,surface,air),opacity);
            }
            ENDHLSL
        }
    }
}
