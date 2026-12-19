using System;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow.Editor
{
    public sealed partial class InletArt
    {
        // A local seed keeps trunk positions, heights and species identical at both detail levels.
        static int TreeKey(V p)=>Math.Abs((int)(p.X*737+p.Z*1289+p.Y*71));
        static readonly int[] Needles={0x283e36,0x304e41,0x3e563d,0x24423e,0x41564d,0x4a5b41};
        static readonly int[] Crowns={0x566b37,0x76813a,0x536839,0x394f30,0x69743b,0x667644,
            0x827e36,0xb57627,0xac5522,0xbbb343,0x73853d,0x3d5626};
        void Trees()
        {
            var r=new Random(71291);
            float Range(float a,float b)=>a+(b-a)*(float)r.NextDouble();
            for(int belt=0;belt<3;belt++)
            {
                Begin("Gull Hill • tree belt "+belt,Bank);
                for(int i=0;i<80;i++)
                {
                    float u=Range(68+belt*11,78+belt*11),z=Range(-58,30);
                    V p=P(-u,Grade(u,z)-1,z);
                    float h=Range(6,15.4f)+belt*1.45f;
                    if(i%4==0 || (z>6 && i%3==0))Crown(p,h*.89f);else Fir(p,h);
                }
            }
            Begin("Orchard lanes",Bank);
            for(int i=0;i<72;i++)
            {
                float u=Range(16,66),z=-43+12.3f*(i%6)+Range(-.85f,.85f);
                if(z>18 && u<58 || Abs(u-24)<4 && Abs(z+8)<6)continue;
                V p=P(-u,Grade(u,z)-.51f,z);
                if(i%4==2)Fir(p,Range(8,15));else Crown(p,Range(6.8f,12.7f));
            }
            for(int i=0;i<26;i++)
            {
                float u=Range(2,64),z=Range(16.7f,21.1f);
                V p=P(-u,Grade(u,z)-.36f,z);
                if(i%5==0)Fir(p,Range(8,13));
                else Crown(p,Range(5.8f,11.2f));
            }
            for(int i=0;i<18;i++)
            {
                float u=Range(57,73),z=Range(22,31);
                Crown(P(-u,Grade(u,z)-.54f,z),Range(4,9));
            }
            for(int i=0;i<8;i++)
            {
                float z=-49+i*10.6f;
                if(z>20)continue;
                Crown(P(-9,Grade(9,z)-.45f,z),Range(5.8f,10.4f));
            }
            Begin("Bank • bayberry and dune grass",Bank,range:210,fine:true);
            for(int i=0;i<90;i++)
            {
                float u=Range(60,104),z=Range(29,34.3f);
                V p=P(-u,Grade(u,z)-.1f,z);
                float h=Range(.51f,1.25f);
                Ball(Crowns[i%6],p,P(h,h*.76f,h*.67f),6,4);
                if(!distant)Grass(p+Z*.59f,.7f);
            }
        }
        void Grass(V p,float h)
        {
            for(int j=0;j<11;j++)
            {
                V a=p+P(.25f*Cos(j*2.4f),0,.24f*Sin(j*2.4f));
                V tip=a+P(.17f*Cos(j),h*(.7f+.26f*Sin(4*j)),.16f*Sin(j));
                V edge=P(.046f,0,.049f*Cos(j));
                int c=j%3==1?0xbcb063:0x919349;
                Tri(c,a-edge,tip,a+edge);Tri(c,a+edge,tip,a-edge);
            }
        }
        void Fir(V p,float h)
        {
            int seed=TreeKey(p);
            int leaf=Needles[seed%Needles.Length];
            float width=h*(.139f+.011f*(seed%7));
            V axis=P(.07f*Sin(seed),1,.048f*Cos(seed));
            Pole(0x4d4033,p,p+axis*h*.67f,h*.019f,5,h*.009f);
            int levels=distant?3:7+seed%3;
            for(int k=0;k<levels;k++)
            {
                float f=k/(float)levels;
                V center=p+axis*h*(.15f+.72f*f);
                float radius=width*(1-.78f*f)*(.93f+.11f*Cos(seed+5*k));
                int n=distant?6:14;
                V tip=p+axis*h*Min(1,.15f+.72f*f+(distant?.42f:.27f));
                V Fringe(int i)
                {
                    float a=2*PI*i/n+seed*.04f+k*2.39f;
                    float s=i%2==0?.98f+.13f*Cos(a*3):.56f+.08f*Sin(a*2);
                    if(distant)s=.94f;
                    return center+radius*P(s*Cos(a),-.34f*s+.17f*Sin(5*a),s*Sin(a));
                }
                for(int j=0;j<n;j++)
                {
                    V a=Fringe(j),b=Fringe((j+1)%n);
                    Tri(Shade(leaf,.72f+.44f*f+.055f*(j%4)),a,tip,b);
                    Tri(Shade(leaf,.62f+.18f*f),a,b,center-Y*radius*.29f);
                }
            }
        }
        void Crown(V p,float h)
        {
            int seed=TreeKey(p);
            int c=Crowns[seed%Crowns.Length];
            float width=h*(.25f+.015f*(seed%7));
            V fork=p+P(.037f*Sin(seed),.47f,.049f*Cos(seed))*h;
            Pole(0x534435,p,fork,.032f*h,6,.017f*h);
            int count=distant?3:8;
            for(int i=0;i<count;i++)
            {
                float a=i*2.4f+seed*.63f;
                float lift=(float)i/count;
                V branch=P(Cos(a),0,Sin(a))*width*(.76f-.46f*lift);
                V end=fork+branch+Y*h*(.10f+.31f*lift+.047f*Sin(a*4));
                if(!distant)Pole(0x584331,fork-Y*.09f*h,end,.012f*h,4,.004f*h);
                float size=width*(distant?.82f:.51f+.101f*Sin(3*a));
                Ball(Shade(c,.78f+.45f*lift),end,P(size,size*1.12f,size*.91f),distant?5:7,distant?3:4);
                if(!distant)Ball(Shade(c,.9f+.44f*lift),end+branch*.34f+Y*size*.48f,new V(size*.71f),5,3);
            }
        }
    }
}
