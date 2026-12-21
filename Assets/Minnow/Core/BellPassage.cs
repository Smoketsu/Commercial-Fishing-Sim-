using System;
using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;
namespace Minnow
{
    // Above-water detail in the existing Split Teeth exclusion. Local origin at Reef.
    public static class BellPassage
    {
        public const int Bursts=12, Spray=64, Gulls=9, WingVertices=36;
        public static float Exposure(V position)=>Math.Clamp((BellWater.EN(position).X-335)/640,0,1);
        // Two articulated wings, in the local frame of a currently feeding group.
        public static void Gull(int i,float t,V[] vertices,int k)
        {
            float a=t*(.59f+.022f*i)+i*2.4f;
            V radial=new V(Sin(a),0,Cos(a)),along=new V(Cos(a),0,-Sin(a));
            V c=(5+i*.8f)*radial+V.UnitY*(1.23f+(3+i*.42f)*(.55f+.5f*Cos(2*a)));
            void Tri(V p,V q,V r)
            {
                vertices[k++]=p;vertices[k++]=q;vertices[k++]=r;
                vertices[k++]=r;vertices[k++]=q;vertices[k++]=p;
            }
            for(int side=-1;side<=1;side+=2)
            {
                V elbow=c+.48f*side*radial+V.UnitY*(.18f+.19f*Sin(16*t+i));
                V tip=c+.94f*side*radial+V.UnitY*(.12f+.48f*Sin(16*t+i-.55f))-.19f*along;
                Tri(c+.2f*along,c-.28f*along,elbow+.12f*along);
                Tri(c-.28f*along,elbow-.13f*along,elbow+.12f*along);
                Tri(elbow+.12f*along,elbow-.13f*along,tip);
            }
        }
        public static V Foot(int side)=>Soundings.Unit(164.58f)*(side==0?-34:32)+Soundings.Unit(74.58f)*(side==0?-8:6);
        public static V Break(int i)
        {
            // Windward faces and a few breaking skerries along the outer lip.
            if(i>=8)return Soundings.Unit(107+(i-8)*32)*(78+8*Sin(i*2));
            int side=i/4;
            return Foot(side)+Soundings.Unit(65+51*(i%4))*(side==0?25:21);
        }
        public static V Drop(int i,int j,float t,out float size)
        {
            float period=4.35f+.6f*Cos(i*3);
            float time=(t+17+i*.77f+.22f*Sin(j*8.7f))%period;
            float speed=5.6f+3.3f*Sin(j*11.7f+i);
            float age=time*4.905f/speed;
            size=age>=1?0:(.28f+.32f*(1+Cos(2.37f*j)))*(1-age*.8f);
            V spread=Soundings.Unit(j*137.5f)*(1.5f+time*2.5f);
            return size==0?V.Zero:spread+new V(-time*1.6f,.26f+time*(speed-4.905f*time),0);
        }
        public static V[] Columns()
        {
            var vertices=new List<V>();
            void Prism(V c,float radius,float h,float a)
            {
                V Point(int k,bool high)
                {
                    float angle=a+k*60;
                    return c+Soundings.Unit(angle)*radius*(high?.74f:1.05f)+
                        (high?new V(-.095f*h,h+.13f*radius*Sin(angle*PI/180),.05f*h):-V.UnitY*3);
                }
                void Tri(V x,V y,V z){vertices.Add(x);vertices.Add(y);vertices.Add(z);}
                for(int k=0;k<6;k++)
                {
                    V a0=Point(k,false),b=Point(k+1,false),u=Point(k,true),v=Point(k+1,true);
                    Tri(a0,b,u);Tri(u,b,v);
                    if(k>0&&k<5)Tri(Point(0,true),u,v);
                }
            }
            for(int s=0;s<2;s++)
            for(int j=0;j<145;j++)
            {
                float a=j*137.508f,r=Sqrt((j+1)/145f);
                var origin=Foot(s)+Soundings.Unit(a)*r*(s==0?31:24);
                float h=(s==0?33:20)*Pow(1-r,1.38f)*(1+.32f*Sin(j*37))+.9f+1.1f*Cos(j);
                Prism(origin,2.5f+1.3f*Cos(j*17),h,a);
            }
            for(int i=8;i<Bursts;i++)for(int j=0;j<10;j++)
                Prism(Break(i)+Soundings.Unit(j*137)*(.58f*j),1.83f+.53f*Cos(j*8),1.1f+Sin(i+j),j*29);
            return vertices.ToArray();
        }
    }
}
