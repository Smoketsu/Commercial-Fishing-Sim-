Shader "Minnow/Bell air"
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
            float _Drift;
            float4 _LightStation;
            float4 _SweepAxis;
            Texture2D<float> _AirNoise;
            SamplerState sampler_AirNoise;
            float AirNoise(float2 uv,float mip)
            {
                return _AirNoise.SampleLevel(sampler_AirNoise,uv,mip);
            }

            // High layer from InletAir
            float4 CloudBank(float3 eye,float3 ray)
            {
                const float Low=.04; // Lowest clouds, as in InletAir. Below it each column of sky drew as a vertical streak.
                if(ray.y<Low || _Breeze.z<.001)return float4(0,0,0,0);
                float2 offset=float2(_Breeze.x*_Breeze.y,.085*_Breeze.x);
                float elevation=ray.y;
                float lod=2.3*(1-smoothstep(.033,.21,elevation));
                float2 p=eye.xz+ray.xz*(max(24.0,240.0-eye.y)/elevation);
                float2 uv=(p-5.8*offset)*float2(.00078,.00103);
                float n=AirNoise(uv,lod);
                float airy=0;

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

            // West ridge shelves. The first solid hit occludes each one independently.
            float4 Shelf(float4 behind,float3 eye,float3 ray,float stop,float plane,float layer,float mid,float span)
            {
                if(ray.x>=-.001)return behind;
                float t=(plane-eye.x)/ray.x;
                if(t<=0 || t>=stop)return behind;
                float3 p=eye+t*ray;
                if(p.y<8 || p.y>410)return behind;
                float x=(p.z+96-3.2*_Breeze.x)*.00093+layer*.334;
                float v=p.y*.0034+layer*.27;
                float broad=AirNoise(float2(.48*x,.41*layer+.67),0);
                float f=AirNoise(float2(x,v),0)+.34*(AirNoise(float2(2.81*x,2.11*v),0)-.5);
                float envelope=abs((p.y-mid+(broad-.5)*84)/span);
                float a=smoothstep(.33,.67,f)*(1-smoothstep(.13,1.03,envelope+.33-f*.69))*(layer<.5?.55:.84);
                a*=1-smoothstep(780.0,1100.0,abs(p.z+96));
                a*=1-smoothstep(.10,.65,_Breeze.w);
                float value=clamp(.76+.51*(f-AirNoise(float2(x+.012,v+.045),0))+.13*(p.y-mid)/span,.4,.98);
                return behind*(1-a)+float4(float3(.89,.97,1)*value*a,a);
            }

            float4 BellLayer(float3 eye,float3 ray,float stop,float openSky)
            {
                float4 result=float4(0,0,0,0);
                if(openSky>.5)result=CloudBank(eye,ray);
                if(stop<=5 || eye.y<0)return result;
                if(ray.y<-.0001)stop=min(stop,-eye.y/ray.y);
                result=Shelf(result,eye,ray,stop,-681,2,228,123);
                result=Shelf(result,eye,ray,stop,-513,1,147,74);
                result=Shelf(result,eye,ray,stop,-340,0,91,41);
                if(ray.y>.21 && eye.y>7)return result;
                float mass=Vapor(eye,ray,stop,float3(55,1,-96+_Drift),float3(74,5,96))
                          +Vapor(eye,ray,stop,float3(-15,2.2,34+.58*_Drift),float3(79,7,106));
                float alpha=.57*(1-exp(-.046*mass*_Breeze.w));
                return result*(1-alpha)+float4(float3(.67,.75,.8)*alpha,alpha);
            }
            // Light-space occlusion against the BellPort mesh, independent of camera depth.
            // Solid receivers still use the first surface. Haze uses integrated coverage.
            Texture3D<float> _BeamScatter;
            SamplerState sampler_BeamScatter;
            float FogLight(float3 q)
            {
                float r=max(.01,length(q.xz));
                float3 p=float3(atan2(q.x,q.z)*114.591559,q.y/r*125+14,r/8);
                return _BeamScatter.SampleLevel(sampler_BeamScatter,(p+.5)/float3(720,25,65),0);
            }
            Texture2D<float> _BeamDepth;
            float LitAt(int2 cell,float radius)
            {
                int2 p=int2((cell.x+1440)%1440,clamp(cell.y,0,24));
                float z=_BeamDepth.Load(int3(p,0));
                return 1-smoothstep(z-.6,z+.6,radius);
            }
            float VisibilityAt(float3 q,float bias)
            {
                float r=max(.01,length(q.xz));
                float2 uv=float2(atan2(q.x,q.z)*229.183118,q.y/r*125+14);
                int2 cell=int2(floor(uv));
                float2 f=frac(uv);
                r-=bias;
                return lerp(lerp(LitAt(cell,r),LitAt(cell+int2(1,0),r),f.x),
                            lerp(LitAt(cell+int2(0,1),r),LitAt(cell+int2(1,1),r),f.x),f.y);
            }
            float3 BeamGlow(float3 eye,float3 ray,float stop)
            {
                float3 a=_SweepAxis.xyz;
                float3 p=eye-_LightStation.xyz;
                float ca=dot(ray,a);
                float u=clamp((ca*dot(p,a)-dot(p,ray))/max(.0001,1-ca*ca),0.,stop);
                float3 q=p+ray*u;
                float s=dot(q,a);
                float3 result=0;
                if(s>0&&s<510&&u>.5)
                {
                    float width=.95+.061*s;
                    float d=length(q-s*a)/width;
                    if(d<1.4)
                    {
                        float weight=(.31*exp(-22*d*d)+.26*exp(-4.5*d*d))*(1-smoothstep(24.,510.,s))/(1+.005*s);
                        float facing=.72+.58*saturate(dot(a,normalize(p)));
                        result=float3(.96,.92,.81)*(FogLight(q)*facing*weight*exp(-u*.00187));
                    }
                }
                // A small patch of scattered light at the first visible opaque receiver.
                float3 hit=p+ray*stop;
                float reach=dot(hit,a);
                if(reach>3&&reach<510&&stop>5)
                {
                    float d=length(hit-reach*a)/(.95+.061*reach);
                    if(d<1.25)
                    {
                        float flux=(.35*exp(-6*d*d)+.13*exp(-2.8*d*d))/(1+.00002*reach*reach);
                        result+=float3(1,.92,.72)*flux*VisibilityAt(hit,2)*(1-smoothstep(410.,510.,reach))*exp(-stop*.00114);
                    }
                }
                return result;
            }
            float4 Frag(Varying i):SV_Target
            {
                float3 ray=normalize(i.ray);
                float depth=LoadCameraDepth(uint2(i.clip.xy));
                float forward=max(.001,abs(mul((float3x3)UNITY_MATRIX_V,ray).z));
                float stop=LinearEyeDepth(depth,_ZBufferParams)/forward;
                float4 sky=BellLayer(_WorldSpaceCameraPos,ray,stop,depth==UNITY_RAW_FAR_CLIP_VALUE?1.0:0.0);
                if(_LightStation.w>.5)
                {
                    sky.rgb*=float3(.13,.20,.30);
                    if(depth==UNITY_RAW_FAR_CLIP_VALUE)
                    {
                        float disc=length(ray-normalize(_Daylight.xyz));
                        sky.rgb+=float3(.65,.78,1.)*(1.-sky.a)*(.23*exp(-disc*7.)+1.-smoothstep(.017,.019,disc));
                    }
                    sky.rgb+=BeamGlow(_WorldSpaceCameraPos,ray,stop);
                }
                return sky;
            }
            ENDHLSL
        }
    }
}
