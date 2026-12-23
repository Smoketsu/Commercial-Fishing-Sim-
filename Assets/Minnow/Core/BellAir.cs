using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Visual signals only. No population, weather simulation, route or company writes.
    public static class BellAir
    {
        public const int Birds=7,Boats=2;
        public const float Tide=168,Flight=24;
        public const int GullVertices=48;
        public static float Drift(float seconds)=>96*Sin(2*PI*seconds/180);
        // The practice's daylight under cloud. mist: 0 in clear air to 1 in full fog.
        public static float SkyEV(float mist)=>10.5f-.8f*mist; // Brightness of the sky and of the fog, in stops.
        public static float Stops(float mist)=>1+1.1f*mist;    // How far the camera opens past its clear weather setting.
        public static float Range(float mist)=>1/((1-mist)/975+mist/106);
        public static float Contact(float metres,float mist)=>Exp(-Max(0,metres)/Range(mist));
        // Returns chart east, height and north. Align the bow with the direction of travel.
        public static V Boat(int i,float seconds,out V course)
        {
            float a=2*PI*seconds/Tide+(i==0?-.64f:1.62f);
            V x=i==0?new V(37,0,0):new V(88,0,0);
            V z=i==0?new V(0,0,83):new V(0,0,-39);
            course=V.Normalize(-Sin(a)*x+Cos(a)*z);
            return (i==0?new V(194,0,470):new V(508,0,260))+Cos(a)*x+Sin(a)*z;
        }
        // Intermittent flaps with the distal joint lagging the inner wing.
        // The seven residents orbit the quays. Feeding birds remain under Grounds.
        public static V Bird(int i,float time,V[] points,int offset)
        {
            float phase=2*PI*(time%Flight)/Flight;
            float a=phase+i*2.39f,r=22+2*i;
            float beat=phase*(63+2*i)+i;
            float power=.08f+.92f*Max(0,Sin(phase*3+i));
            V center=new V(225+r*Cos(a),8.3f+1.55f*i+1.32f*Sin(2*a),294+1.19f*r*Sin(a));
            // Climb over the hoist before turning along the quay. The climb and
            // derivative vanish outside the crane approach.
            float dx=(center.X-205)/11,dz=(center.Z-308)/15;
            float clear=Max(0,1-dx*dx-dz*dz);
            float lift=4*clear*clear;
            center.Y+=lift;
            float slope=-16*clear*(-dx*Sin(a)/11+dz*1.19f*Cos(a)/15);
            V f=V.Normalize(new V(-Sin(a),2.64f*Cos(2*a)/r+slope,1.19f*Cos(a)));
            V side=V.Normalize(V.Cross(V.UnitY,f));
            V up=V.Cross(f,side);
            side=V.Normalize(side+up*.205f);up=V.Cross(f,side);
            int k=offset;
            void Panel(V u,V v,V w)
            {
                points[k++]=center+u;points[k++]=center+v;points[k++]=center+w;
                points[k++]=center+w;points[k++]=center+v;points[k++]=center+u;
            }
            for(int s=-1;s<=1;s+=2)
            {
                float b=.18f+power*.58f*Sin(beat),d=-.12f+power*.75f*Sin(beat-.54f);
                V elbow=.41f*(side*(s*Cos(b))+up*Sin(b));
                V tip=elbow+.47f*(side*(s*Cos(d))+up*Sin(d))-f*.153f;
                Panel(f*.16f,elbow+.095f*f,elbow-.11f*f);
                Panel(f*.16f,elbow-.11f*f,-f*.16f);
                Panel(elbow+.095f*f,tip,elbow-.11f*f);
                Panel(.32f*f-.034f*up,-.31f*f+.114f*s*side,-.095f*up-.13f*f);
            }
            return center;
        }
    }

    public sealed partial class BellPort
    {
        // Small shore tender. Local Y is up, bow along +Z, waterline at zero.
        BellPort(bool tender)
        {
            if(!tender){Tower();return;}
            float[] z={-8,-6,2,5,7.4f,8.3f},w={1.94f,2.6f,2.58f,2.04f,1.01f,.05f};
            float[] h={1.9f,1.7f,1.7f,2.12f,2.6f,2.8f};
            V Rim(int k,int s,int row)=>At(s*w[k]*(row==0?.68f:1),row==0?-1.4f:row==1?.22f:row==2?h[k]-.16f:h[k],z[k]);
            for(int i=0;i<5;i++)
            {
                for(int j=0;j<3;j++)for(int s=-1;s<=1;s+=2)
                {
                    int a=s>0?i:i+1,b=s>0?i+1:i;
                    Face(j==0?Rust:j==1?Blue:Lime,Rim(a,s,j),Rim(a,s,j+1),Rim(b,s,j+1),Rim(b,s,j));
                }
                Face(Tin,Rim(i,-1,3),Rim(i+1,-1,3),Rim(i+1,1,3),Rim(i,1,3));
            }
            for(int j=0;j<3;j++)foreach(int i in new[]{0,5})
            {
                int s=i==0?1:-1;
                Face(Blue,Rim(i,s,j),Rim(i,-s,j),Rim(i,-s,j+1),Rim(i,s,j+1));
            }
            Box(Lime,0,2.98f,2.32f,3.86f,2.78f,4.35f);
            Box(Glass,0,3.85f,2.32f,4,.93f,4.45f);
            Box(Tar,0,4.44f,2.32f,4.29f,.23f,4.87f);
            for(int i=-1;i<=1;i++)
            {
                Box(Lime,0,3.85f,2.32f+i*1.48f,4.03f,1,.085f);
                Box(Lime,i*1.28f,3.85f,2.32f,.085f,1,4.51f);
            }
            Box(Tar,0,5.94f,.35f,.17f,7.8f,.17f);
            Box(Lime,0,7.8f,.35f,3.1f,.11f,.13f);
            Box(Lamp,0,9.96f,.35f,.24f,.22f,.24f);
            Box(Lamp,0,4.5f,4.83f,.56f,.13f,.15f);
            for(int s=-1;s<=1;s+=2)
            {
                Bar(Tar,At(0,9,.35f),At(2*s,1.8f,-6),.05f);
                Bar(Gold,At(s*1.9f,1.62f,-5.1f),At(s*1.5f,5,-5.9f),.21f);
                Box(Lime,2.43f*s,2.46f,-2.6f,.066f,.064f,6.7f);
                for(int i=0;i<5;i++)Box(Lime,2.43f*s,2,-5.8f+1.54f*i,.07f,.98f,.07f);
            }
            Box(Gold,0,5,-5.9f,3.2f,.25f,.26f);
            Round(Tar,0,1.62f,-3.04f,1.32f,1.26f);
            Round(Gold,0,2.7f,-3.04f,1.34f,.16f);
        }
        public static BellPort Tender()=>new BellPort(true);
    }
}
