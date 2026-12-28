Shader "Minnow/Squall bank"
{
    SubShader
    {
        Tags { "RenderPipeline"="HDRenderPipeline" "Queue"="Transparent-20" "RenderType"="Transparent" }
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

            struct In { float3 p:POSITION; };
            struct Out { float4 clip:SV_POSITION; float3 ray:TEXCOORD0; };
            Out Vert(In i)
            {
                Out o;
                float3 w=TransformObjectToWorld(i.p);
                o.clip=TransformWorldToHClip(w);
                o.ray=w-GetCameraPositionWS();
                return o;
            }

            // Begin portable weather pass. Inputs are camera and ray in absolute
            // metres, and distance to the first opaque surface.
            float4 _Storm; // signed seconds, velocity, fade with distance, flash
            float4 _Track; // centre XZ, rain radii XZ
            Texture3D<float> _SquallNoise;
            SamplerState sampler_SquallNoise;
            float Field(float3 q)
            {
                return _SquallNoise.SampleLevel(sampler_SquallNoise,q/64.0,0);
            }
            // Clip a view ray to an axis-aligned layer. Truncate at scene depth
            // so the bank cannot draw through the deck, village or cabin.
            float2 Span(float3 eye,float3 inv,float3 lo,float3 hi,float stop)
            {
                float3 a=(lo-eye)*inv,b=(hi-eye)*inv;
                float3 nearHit=min(a,b),farHit=max(a,b);
                return float2(max(0,max(nearHit.x,max(nearHit.y,nearHit.z))),
                              min(stop,min(farHit.x,min(farHit.y,farHit.z))));
            }
            // Clip a view ray to an upright oval column round the storm. eye: from the storm's middle, metres. k: one over its half widths, X and Z.
            // The samples divide the clipped ray, so the column must have no corners. A box shows each one as a hard edge or as stripes.
            float2 Column(float3 eye,float3 d,float2 k)
            {
                float2 e=eye.xz*k,v=d.xz*k;             // Eye and ray where the column is a circle of radius 1.
                float a=max(dot(v,v),1e-9),b=dot(e,v);
                float q=b*b-a*(dot(e,e)-1);             // Below 0 when the ray misses the column.
                if(q<=0)return 0;
                q=sqrt(q);
                return float2(max(0,(-b-q)/a),(q-b)/a);
            }
            float4 WeatherRay(float3 camera,float3 d,float stop)
            {
                float3 eye=camera-float3(_Track.x,0,_Track.y);
                float3 inv=(step(0,d)*2-1)/max(abs(d),.00001);
                float2 r=_Track.zw;
                float t=_Storm.x;
                float4 sum=0;
                // Sample along horizontal chords. Clamping the sample interval
                // to the top of the rain layer makes vertical bands fan apart.
                float2 rain=Column(eye,d,float2(.64,.31)/r); // The veil below is gone inside it.
                // Bend the far end down to 1000 m up for steep rays, or their samples all lie above the rain and leave a hole overhead. Smoothly, so no edge shows.
                float up=rain.y*max(0,d.y)/1000;        // Height of that end, in kilometres. Below 0 when the storm lies behind, so no pow here.
                rain.y=min(stop,rain.y/sqrt(1+up*up));
                if(rain.y>rain.x && min(eye.y+d.y*rain.x,eye.y+d.y*rain.y)<94 && max(eye.y+d.y*rain.x,eye.y+d.y*rain.y)>0)
                {
                    float span=rain.y-rain.x;
                    // Slanted curtains separated by clear gaps. Rain continues
                    // past the observer without a near-side surface crossing.
                    [loop] for(int k=0;k<8;k++)
                    {
                        float u=(k+.5)/8;
                        float ds=span*(.34+1.32*u)/8;
                        float rangeM=rain.x+span*u*(.34+.66*u);
                        float3 p=eye+d*rangeM;
                        if(p.y>94 || p.y< -2)continue;
                        // Where this rain left the cloud. It leans along the storm's way and across it, so it slants from nearly every side.
                        float2 st=p.xz+float2(.084*_Storm.y,.2)*p.y;
                        // A veil of scud, mist and distant showers extends along
                        // the front beyond the rain that reaches the deck.
                        float2 uv=st/r;
                        float streaks=Field(float3(st.x*.004,.003*t,st.y*.014+.003*p.y));
                        float veil=1-smoothstep(.38,1.0,length(uv*float2(.74,.36))+.3*(.46-streaks));
                        float f=1-smoothstep(.22,1.05,length(uv));
                        float3 q=float3(st.x*.019,(p.y+9*t)*.005,st.y*.036);
                        float b=Field(q);
                        // Shafts about 14 m wide, the same both ways. Narrower ones turn into bars, because the eight samples lie far apart.
                        float streak=Field(float3(st.x*.07,(p.y+9*t)*.007,st.y*.07));
                        float mist=(.62*f+veil*(.17+.57*streaks))*(1-smoothstep(28,94,p.y));
                        mist*=smoothstep(6,36,rangeM)*smoothstep(-2,0,p.y);
                        float a=1-exp(-ds*mist*(.001+.010*b*b+.005*streak));
                        float3 col=lerp(float3(.046,.075,.109),float3(.245,.325,.415),saturate(.47*streak+.42*b+.32*(1-f)-.13*streaks));
                        col+=float3(.08,.11,.18)*_Storm.w;
                        sum+=(1-sum.a)*a*float4(col,1);
                    }
                }
                float2 cloud=Span(eye,inv,float3(-3*r.x,14,-5*r.y),float3(3*r.x,190,5*r.y),stop); // Only limits the height. Its sides lie outside the oval below.
                float2 oval=Column(eye,d,float2(.49,.295)/r); // The cloud thins out inside it, see cover.
                cloud=float2(max(cloud.x,oval.x),min(cloud.y,oval.y));
                if(cloud.y>cloud.x && sum.a<.995)
                {
                    float ds=(cloud.y-cloud.x)/20;
                    [loop] for(int j=0;j<20;j++)
                    {
                        float3 p=eye+d*(cloud.x+(j+.5)*ds);
                        float3 q=(p+float3(-.28*t*_Storm.y,0,.44*t))*float3(.017,.034,.013);
                        float broad=Field(q);
                        float n=.57*broad+.28*Field(q*2.27+7)+.15*Field(q*5.87);
                        float2 offset=p.xz/r;
                        float cover=length(offset*float2(.54,.325));
                        float edge=1-smoothstep(.59,1.0,cover+.29*(.52-n));
                        float base=36+56*(.5-broad)+16*cover+26*(.5-n);
                        float layer=smoothstep(base,base+21,p.y)*(1-smoothstep(98,183,p.y));
                        float density=edge*layer*smoothstep(.24,.72,n+.12*layer-.18*cover);
                        float a=1-exp(-ds*.074*density);
                        float lit=saturate(.34+.52*smoothstep(33,154,p.y)+.23*(1-edge)+1.12*(.52-n));
                        float3 col=lerp(float3(.025,.044,.072),float3(.39,.48,.545),lit*lit);
                        col+=float3(.29,.36,.54)*_Storm.w*exp(-abs(p.z-14)*.019);
                        sum+=(1-sum.a)*a*float4(col,1);
                        if(sum.a>.995)break;
                    }
                }
                // Feather distant layers into the horizon. RGB is premultiplied.
                float haze=.56*smoothstep(320,1450,length(eye.xz));
                sum.rgb=lerp(sum.rgb,sum.a*float3(.23,.296,.355),haze);
                // What is nearly closed closes all the way. The sun's disc is so bright that a hundredth of it still shows white.
                // Alpha must be exactly 1 there. A hair less on some pixels lets the sun through as white dots.
                float closed=min(1,1.06*sum.a);
                return float4(sum.rgb*(closed/max(sum.a,.000001)),closed)*_Storm.z;
            }
            // End portable weather pass.
            float4 Frag(Out i):SV_Target
            {
                float3 d=normalize(i.ray);
                float depth=LoadCameraDepth(uint2(i.clip.xy));
                float forward=max(.001,abs(mul((float3x3)UNITY_MATRIX_V,d).z));
                float stop=LinearEyeDepth(depth,_ZBufferParams)/forward;
                return WeatherRay(_WorldSpaceCameraPos,d,stop);
            }
            ENDHLSL
        }
    }
}
