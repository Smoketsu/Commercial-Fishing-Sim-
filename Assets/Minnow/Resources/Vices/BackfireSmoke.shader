// One soft ball of smoke on a quad that ShowTuning turns to the camera. Several of them make the puff of a backfire.
// It is in Resources so that a build always includes it: only code refers to it.
Shader "Minnow/Backfire smoke"
{
    Properties
    {
        [HideInInspector] _FoamLight("Radiance and fog extinction", Vector) = (2500,2200,1800,0) // The daylight on white water, copied from HullContact.
        [HideInInspector] _Place("Ball", Float) = 0 // Which ball this is, so that no two have the same curls.
        [HideInInspector] _Age("Age", Float) = 0    // 0 when it bangs, 1 when the smoke is gone.
        [HideInInspector] _Pale("Pale", Float) = 0  // Brightness on the screen, whatever the daylight: an engine room has its own lamps. 0 is soot in daylight.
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
            float _Place,_Age,_Pale;
            struct In { float3 pos:POSITION; float2 uv:TEXCOORD0; }; // uv = across the quad and up it.
            struct Out { float4 pos:SV_POSITION; float2 uv:TEXCOORD0; float4 light:TEXCOORD1; }; // light = colour, and how much fog and nearness leave of it.
            Out Vert(In v)
            {
                Out o;
                float3 world=TransformObjectToWorld(v.pos); // Relative to the camera, as HDRP has it.
                float away=length(GetAbsolutePositionWS(world)-_WorldSpaceCameraPos.xyz); // Metres from the eye.
                o.pos=TransformWorldToHClip(world);
                o.uv=v.uv;
                o.light=float4(min(_FoamLight.rgb*GetCurrentExposureMultiplier(),.6), // Never lighter than on a clear day: at night the camera opens wide, and soot must stay dark.
                    exp(-_FoamLight.w*away)*smoothstep(.15,.6,away));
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
                float2 p=i.uv*2-1;                          // From the middle, -1 to 1.
                float2 q=p*1.6+float2(17*_Place+20,9-1.5*_Age); // Where in the noise. It rolls upward with age.
                float curl=.55*Noise(q)+.3*Noise(q*2.3+4)+.15*Noise(q*5+8); // Lumps, billows and fine wisps.
                float r=length(p);                          // 1 at the edge of the ball.
                float thick=smoothstep(.25+.35*_Age,.8,curl+.75*(1-r)-.15)*smoothstep(1,.25,r); // Torn into wisps from the edge inward, and nothing at the quad's edge.
                float shade=max(.55+.6*curl+.35*p.y,.1);    // Lighter on top and in the billows.
                float3 soot=i.light.rgb*(.05+.09*_Age);     // A small share of the daylight, thinner and greyer with age.
                return float4((_Pale>0?_Pale*float3(1,.96,.9):soot)*shade,.95*thick*(1-_Age)*i.light.a);
            }
            ENDHLSL
        }
    }
}
