// The thread of smoke above a lit cigarette, on one upright quad that ViceView turns to the camera.
// It is in Resources so that a build always includes it: only code refers to it.
Shader "Minnow/Cigarette smoke"
{
    Properties
    {
        [HideInInspector] _FoamLight("Radiance and fog extinction", Vector) = (2500,2200,1800,0) // The daylight on white water, copied from HullContact.
        [HideInInspector] _Place("Crew place", Float) = 0 // 0 to 5, so that no two smokers have the same curls.
    }
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent+20" "RenderType"="Transparent" }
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
            float4 _FoamLight;
            float _Place;
            struct In { float3 pos:POSITION; float2 uv:TEXCOORD0; }; // uv = across the quad, and up it from the lit end.
            struct Out { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; float4 light:TEXCOORD1; }; // light = colour, and how much fog and nearness leave of it.
            Out Vert(In v)
            {
                Out o;
                float3 world=TransformObjectToWorld(v.pos); // Relative to the camera, as HDRP has it.
                float away=length(GetAbsolutePositionWS(world)-_WorldSpaceCameraPos.xyz); // Metres from the eye.
                o.pos=TransformWorldToHClip(world);
                o.uv=v.uv;
                // Smoke is a little darker than foam. The player's own, right at the eye, is thinner so that it hides nothing.
                o.light=float4(_FoamLight.rgb*.8*GetCurrentExposureMultiplier(),
                    exp(-_FoamLight.w*away)*lerp(.45,1,smoothstep(.2,.8,away)));
                return o;
            }
            // Random value from 0 to 1 for a grid point p.
            float Hash(float2 p)
            {
                float3 v=frac(p.xyx*float3(.103,.109,.107));
                v+=dot(v,v.yzx+33.3);
                return frac((v.x+v.y)*v.z);
            }
            // The same, smooth between the grid points.
            float Noise(float2 p)
            {
                float2 i=floor(p),f=frac(p); // Grid point, and the way to the next one.
                f=f*f*(3-2*f);
                return lerp(lerp(Hash(i),Hash(i+float2(1,0)),f.x),
                    lerp(Hash(i+float2(0,1)),Hash(i+1),f.x),f.y);
            }
            float4 Frag(Out i):SV_Target
            {
                float up=i.uv.y;                            // 0 at the lit end, 1 where the smoke is gone.
                float flow=up-.7*fmod(_Time.y,600);         // Everything that depends on this rises. The wrap keeps the noise exact.
                float seed=7*_Place;                        // Where in the noise this smoker's curls are.
                float middle=.5+up*(.62*(Noise(float2(3*flow,seed))-.5)+.25*(Noise(float2(8*flow,seed+3))-.5)); // The thread wanders more as it rises.
                float across=(i.uv.x-middle)/(.03+.24*up);  // Distance from the thread's middle, in its own widths.
                float curl=.6*Noise(float2(1.7*across+5*_Place,6*flow));
                curl+=.4*Noise(float2(4*across+3*curl+9,13*flow)); // Fine strands, bent by the broad ones.
                float thick=exp(-2.5*across*across)*smoothstep(.25+.2*up,.8,curl+.35*(1-up)); // Whole at the lit end, torn into wisps above.
                float fade=smoothstep(0,.04,up)*pow(saturate(1-up),1.3)*smoothstep(0,.12,min(i.uv.x,1-i.uv.x)); // Nothing left at any edge of the quad.
                float3 warm=float3(.5,.08,.01)*exp(-25*up); // The coal lights the first few centimetres. It shows at night.
                return float4(i.light.rgb+warm,.6*thick*fade*i.light.a);
            }
            ENDHLSL
        }
    }
}
