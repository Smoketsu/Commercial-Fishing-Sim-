// The white water where the sea meets rock, drawn on a flat strip that Runtime/SurfView.cs lays along the coast.
// The vertices ride HDRP's own waves on the graphics card, so the strip costs the processor nothing however long it is.
Shader "Minnow/Surf"
{
    Properties
    {
        [HideInInspector] _FoamLight("Radiance and fog extinction", Vector) = (2500,2200,1800,0)
        [HideInInspector] _Sea("Sea state, 0 calm to 1 storm", Float) = 0
        _Froth("Aerated water", 2D) = "gray" {}
        _Lace("Foam edges", 2D) = "gray" {}
    }
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent+14" "RenderType"="Transparent" }
        Pass
        {
            Name "ForwardOnly"
            Tags { "LightMode"="ForwardOnly" }
            Cull Off ZWrite Off ZTest LEqual
            Blend SrcAlpha OneMinusSrcAlpha, Zero One
            Stencil { Ref 1 ReadMask 1 Comp NotEqual } // 1 is HDRP's mark for a dry hold, where the sea isn't drawn either.
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #define WATER_THREE_BANDS // The game's sea has two swells and the ripples, see Ocean.Set.
            #define IGNORE_HQ_NORMAL_SAMPLE // Leaves out a filter that only the sea itself needs.
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/Water/Shaders/SampleWaterSurface.hlsl"
            // p: place on the still sea, world metres. uv: metres off the rock, metres along the coast (below 0 on an open reef), strength 0 to 1,
            // and for the sheet that climbs the rock its height, 0 at the sea to 1 at the top. That is below 0 in the flat strip.
            struct In { float3 p:POSITION; float4 uv:TEXCOORD0; };
            struct Out
            {
                float4 clip:SV_POSITION;
                float4 uv:TEXCOORD0;               // As in In.
                float2 still:TEXCOORD1;            // Place on the still sea. The pattern sticks to it, so it rides with the waves.
                float2 trueZW:TEXCOORD2;           // Clip depth before it is pulled toward the eye.
                float4 lightAndVisibility:TEXCOORD3; // Light on the foam, and the share that fog leaves.
            };
            float4 _FoamLight;                     // Light on white water in rgb, fog per metre in w. The same as the boat's wake.
            float _Sea;
            Texture2D _Froth,_Lace;
            SamplerState sampler_Froth;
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
                return lerp(lerp(Hash(i),Hash(i+float2(1,0)),f.x),lerp(Hash(i+float2(0,1)),Hash(i+1),f.x),f.y);
            }
            // One swell after another hits the rock, each stretch of coast at its own time. along: metres along the coast.
            // go: 0 as a swell hits, 1 as the next one does. power: how large this one is, .45 to 1.
            // hit: 0 most of the time, and up to 1 while the next one arrives. It hides the jump of go from 1 to 0,
            // which stands across the coast wherever one stretch is hit just before its neighbor.
            void Swell(float along,out float go,out float power,out float hit)
            {
                float beat=_Time.y*.145+2.6*Noise(float2(along*.021,3.7))+.35*Noise(float2(along*.11,9.1));
                go=frac(beat);
                hit=smoothstep(.88,1,go);
                float2 which=float2(floor(beat),along*.004);    // This swell, and the stretch of coast: 250 m each, blended.
                power=.45+.55*lerp(Noise(which),Noise(which+float2(1,0)),hit);
            }
            // How much of the sea a place gets, 0 to 1 on an open coast in a storm. strength: 0 to 1, from Core/Surf.cs.
            float Size(float strength){return strength*lerp(.22,1,_Sea);}
            // Metres the water climbs the rock now: a jump at each hit, then it runs down again.
            float Climb(float along,float strength)
            {
                float go,power,hit;Swell(along,go,power,hit);
                float size=Size(strength);
                return size*(.25+4.5*size*power*(.55+.9*Noise(float2(along*.55,power*40)))*smoothstep(0,.07,go)*exp(-4.2*go));
            }
            Out Vert(In i)
            {
                Out o;
                // The same sums HDRP does for a corner of its own sea.
                float3 at=mul(_WaterCustomTransform_Inverse,float4(i.p,1)).xyz; // The place in the sea's own frame.
                float2 across;                     // Metres the waves push it sideways.
                float3 up;                         // Metres each of the three waves lifts it.
                EvaluateSimulationDisplacement(at,across,up);
                float3 moved=at+float3(across.x,0,across.y);
                float height,low;                  // Lift in all, and that of the long waves alone, which is not used here.
                EvaluateVerticalDisplacement(moved,up,height,low);
                moved.y+=height+max(0,i.uv.w)*Climb(i.uv.y,i.uv.z);
                float3 world=TransformObjectToWorld_Water(moved); // Metres from the camera.
                o.clip=TransformWorldToHClip(world);
                o.trueZW=o.clip.zw;
                // HDRP draws far water with larger triangles than this strip, so it would dip in and out of them.
                // Pull its depth toward the eye, more with the distance. Its place on the screen stays.
                float far=length(world);
                float pull=min(.08+.035*far,.4*far);
                float4 nearer=TransformWorldToHClip(world*(1-pull/max(far,.01)));
                if(nearer.w>0)o.clip.z=nearer.z*(o.clip.w/nearer.w);
                o.uv=i.uv;
                o.still=i.p.xz;
                o.lightAndVisibility=float4(_FoamLight.rgb*GetCurrentExposureMultiplier(),exp(-_FoamLight.w*far));
                return o;
            }
            float4 Frag(Out i) : SV_Target
            {
                // Hidden by rock, hull or pier. The normal depth test misses it after the pull above.
                float solid=LoadCameraDepth((uint2)i.clip.xy);
                float depth=i.trueZW.x/i.trueZW.y;
                #if UNITY_REVERSED_Z
                clip(depth-solid);
                #else
                clip(solid-(depth-UNITY_NEAR_CLIP_VALUE)/(1-UNITY_NEAR_CLIP_VALUE));
                #endif
                float2 p=i.still;
                float t=_Time.y;
                float2 drift=float2(Noise(p*.31+t*.17),Noise(p.yx*.37-t*.14))-.5; // Slow eddies.
                float size=i.uv.y<0?i.uv.z*lerp(.45,1,_Sea):Size(i.uv.z); // Ocean swell breaks on an open reef in calm weather too, and warns a crew off it.
                float reach=1.1+6.4*size;                           // Metres off the rock where the white ends.
                float d=max(0,i.uv.x)+drift.x*1.5*saturate(size*2)+(Noise(p*1.7+drift)-.5)*.5; // Metres off the rock, with a ragged edge.
                float whole=1;                                      // Share of the white that is left on an open reef. 1 along a coast.
                if(i.uv.y<0)                                        // No rock hides the inner edge there, so both edges are torn and the breaker has gaps.
                {
                    float torn=.6*Noise(p*.21+t*.05)+.4*Noise(p*.57-t*.07); // 0 to 1, in patches of 5 and 2 metres.
                    d+=3.4*torn-3.2;
                    whole=smoothstep(0,1.6,i.uv.x+3-3.2*torn)*smoothstep(.22,.55,.7*Noise(float2(i.uv.y*.075,t*.04))+.45*torn);
                }
                float go,power,hit;Swell(i.uv.y,go,power,hit);
                float wash=max(exp(-2.6*go),hit);                   // White left from the last hit, or growing with the next.
                float rim=1-smoothstep(.10+.25*size,.35+reach*(.16+.62*wash*power),d); // Along the rock, thrown out by each hit.
                float crest=reach*(1.05-go);                        // Metres off the rock of the swell now coming in.
                float roll=exp(-pow((d-crest)/(.22+.75*size),2))*smoothstep(.25,.8,go)*(1-hit)*power*smoothstep(.12,.5,size);
                float trail=(1-smoothstep(.15*reach,reach,d))*(.18+.42*wash*power);   // Lace left floating between hits.
                float2 st=p+drift*.8;
                float froth=_Froth.Sample(sampler_Froth,st*.21+t*float2(.017,-.011)).r;
                float lace=_Lace.Sample(sampler_Froth,st.yx*.33+drift*.2).r;
                float veins=saturate(1.25*lace+.75*froth-.12);
                float thick=saturate(rim*(.55+.45*wash)+roll);      // Solid white water.
                float open=saturate(1.6*(thick+.75*trail)-(1-veins)*1.05); // Holes grow as it thins.
                float white=saturate(.55*veins+thick*.6);           // Even solid foam keeps its bubbles.
                float3 tint=lerp(float3(.16,.50,.53),float3(.90,.97,.95),white);
                float alpha=open*saturate(size*9)*(1-smoothstep(7.4,8,i.uv.x)); // Gone at the ends and the outer edge of the strip.
                if(i.uv.w>=0)                                       // The sheet on the rock: solid below, torn into drops above.
                {
                    float high=i.uv.w*Climb(i.uv.y,i.uv.z);         // Metres above the sea.
                    float2 at=float2(i.uv.y+drift.x,high+t*.5);     // The drops fall back.
                    float drops=saturate(.9*_Lace.Sample(sampler_Froth,at*.43).r+.8*_Froth.Sample(sampler_Froth,at.yx*.71).r-.1);
                    open=saturate(1.5*(1-i.uv.w)-(1-drops)*1.15+.45);
                    tint=lerp(float3(.45,.68,.70),float3(.92,.98,.97),drops);
                    alpha=open*(1-smoothstep(.55,1,i.uv.w))*saturate(size*9);
                }
                return i.lightAndVisibility*float4(tint,alpha*whole);
            }
            ENDHLSL
        }
    }
}
