Shader "Minnow/Inlet air"
{
    SubShader
    {
        // The ocean's squall (Transparent-20), rain and spray composite in front.
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent-40" "RenderType"="Transparent" }
        Pass
        {
            Name "ForwardOnly"
            Tags { "LightMode"="ForwardOnly" }
            Cull Front ZWrite Off ZTest Always
            Blend One OneMinusSrcAlpha, Zero One
            HLSLPROGRAM
            #pragma target 4.5
            #pragma vertex Vert
            #pragma fragment Frag
            #include "Packages/com.unity.render-pipelines.core/ShaderLibrary/Common.hlsl"
            #include "Packages/com.unity.render-pipelines.high-definition/Runtime/ShaderLibrary/ShaderVariables.hlsl"
            struct Input { float3 p:POSITION; };
            struct Varying { float4 clip:SV_POSITION; float3 ray:TEXCOORD0; };
            Varying Vert(Input i)
            {
                Varying o;
                float3 w=TransformObjectToWorld(i.p);
                o.clip=TransformWorldToHClip(w);
                o.ray=w-GetCameraPositionWS();
                return o;
            }

            float4 _Breeze; // seconds, signed wind, cloud opacity, mist weight
            float4 _Daylight; // sun direction, low sun warmth
            float _Simple;
            Texture2D<float> _AirNoise;
            SamplerState sampler_AirNoise;
            float AirNoise(float2 uv,float mip)
            {
                return _AirNoise.SampleLevel(sampler_AirNoise,uv,mip);
            }

            // Begin shared air math
            float4 CloudBank(float3 eye,float3 ray)
            {
                // The clouds end at Low, the sine of 2.3 degrees above the horizon. Lower down the layer is over 6 km
                // off, and holding it at one distance there drew each column of sky as a thin vertical streak.
                const float Low=.04;
                if(ray.y<Low || _Breeze.z<.001)return float4(0,0,0,0);
                float2 offset=float2(_Breeze.x*_Breeze.y,.085*_Breeze.x);
                float elevation=ray.y;
                float lod=2.3*(1-smoothstep(.033,.21,elevation));
                float2 p=eye.xz+ray.xz*(max(24.0,240.0-eye.y)/elevation);
                float2 uv=(p-5.8*offset)*float2(.00078,.00103);
                float n=AirNoise(uv,lod);
                float airy=0;
                if(_Simple<.5)
                {
                    // Wind shear separates high streamers from lower patches.
                    float2 high=eye.xz+ray.xz*(max(48.0,680.0-eye.y)/elevation);
                    airy=.39*smoothstep(.48,.69,AirNoise((high-10.7*offset)*float2(.00028,.00092),lod));
                    n+=.20*(AirNoise(uv*2.8+.13*offset*.006,lod+.4)-.5);
                }
                float peak=AirNoise(uv+_Daylight.xz*.026,lod+.9);
                float dense=smoothstep(.435,.611,n);
                float rim=pow(max(0.0,dot(ray,_Daylight.xyz)),12.0);
                float lit=saturate(.55+3.1*(n-peak)-.38*dense+.23*rim);
                float3 shade=lerp(float3(.38,.52,.66),float3(.28,.24,.33),_Daylight.w);
                float3 lightCol=lerp(float3(1.08,1.05,.98),float3(1.15,.55,.26),_Daylight.w);
                float3 col=lerp(shade,lightCol,lit)+rim*float3(.22,.15,.08);
                float coverage=(airy+(1-airy)*.91*dense)*_Breeze.z*smoothstep(Low,.14,ray.y);
                return float4(col*coverage,coverage);
            }

            // Clip each world-space pocket to its ellipsoid and first opaque hit.
            float Vapor(float3 eye,float3 ray,float stop,float3 center,float3 radius)
            {
                float3 p=(eye-center)/radius;
                float3 d=ray/radius;
                float a=dot(d,d),b=dot(p,d),h=b*b-a*(dot(p,p)-1);
                if(h<=0)return 0.0;
                float root=sqrt(h);
                float start=max(5.0,(-b-root)/a);
                float endAt=min(stop,(-b+root)/a);
                if(endAt<=start)return 0.0;
                float sum=0;
                float2 wind=float2(.93*_Breeze.y,.14)*_Breeze.x;
                float stepM=(endAt-start)/8;
                for(int j=0;j<8;j++)
                {
                    float t=start+(j+.5)*stepM;
                    float3 q=eye+ray*t;
                    float3 local=p+d*t;
                    float2 drift=(q.xz-wind)*.014+q.y*float2(.042,.019);
                    float field=AirNoise(drift,1.0)+.53*(AirNoise(drift*2.51+wind*.012,1.0)-.5);
                    float density=smoothstep(.36,.62,field)*smoothstep(-.14,.49,q.y);
                    float edge=saturate(1-dot(local,local)+.52*(field-.5))*(1-smoothstep(.73,1.0,dot(local,local)));
                    sum+=density*edge*edge*smoothstep(5.0,17.0,t);
                }
                return sum*stepM;
            }

            float4 InletLayer(float3 eye,float3 ray,float stop,float openSky)
            {
                float4 result=float4(0,0,0,0);
                if(openSky>.5)result=CloudBank(eye,ray);
                if(_Simple>.5 || _Breeze.w<.003 || stop<=5 || eye.y<0 || (ray.y>.21 && eye.y>4.3))return result;
                // Clip to the surface on paths toward water even without a water depth prepass.
                if(ray.y<-.0001)stop=min(stop,-eye.y/ray.y);
                float mass=Vapor(eye,ray,stop,float3(-106,1.45,111),float3(35,3.45,48))
                          +Vapor(eye,ray,stop,float3(-123,1.28,19),float3(46,3.1,33))
                          +Vapor(eye,ray,stop,float3(-88,1.25,-49),float3(38,2.9,29))
                          +Vapor(eye,ray,stop,float3(65,1.0,-25),float3(24,2.3,28));
                float alpha=.61*(1-exp(-.093*mass*_Breeze.w));
                float3 tint=lerp(float3(.71,.82,.90),float3(.91,.77,.67),_Daylight.w);
                return result*(1-alpha)+float4(tint*alpha,alpha);
            }
            // End shared air math
            float4 Frag(Varying i):SV_Target
            {
                float3 ray=normalize(i.ray);
                float depth=LoadCameraDepth(uint2(i.clip.xy));
                float forward=max(.001,abs(mul((float3x3)UNITY_MATRIX_V,ray).z));
                float stop=LinearEyeDepth(depth,_ZBufferParams)/forward;
                return InletLayer(_WorldSpaceCameraPos,ray,stop,depth==UNITY_RAW_FAR_CLIP_VALUE?1.0:0.0);
            }
            ENDHLSL
        }
    }
}
