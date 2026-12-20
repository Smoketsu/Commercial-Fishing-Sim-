using System.Collections.Generic;
using static System.MathF;
using V=System.Numerics.Vector3;

namespace Minnow
{
    // Unindexed facets in metres relative to the reef. The gap is cross-track so
    // that the two summits separate early in the approach, even on the inbound leg.
    public static class BellRocks
    {
        public static V[] Faces(int side)
        {
            const int slices=23,levels=8;
            var points=new V[levels+1,slices];
            var faces=new List<V>();
            var along=Soundings.Unit(74.58f);var right=Soundings.Unit(164.58f);
            float top=side==0?42:28;
            for(int j=0;j<=levels;j++)
            {
                float f=(float)j/levels;
                V center=(side==0?-34:32)*right + (side==0?-8:6)*along
                    + f*f*(side==0?7:-3)*right;
                for(int k=0;k<slices;k++)
                {
                    float a=k*PI*2/slices;
                    float r=(side==0?24:19)*(1-.82f*f)*(1+.12f*Cos(5*a)+.14f*Sin(9*a+.46f*j));
                    float y=-4+f*top+Sin(3*a+side)*2+Cos(7*a+j)*1.5f;
                    points[j,k]=center+r*(Sin(a)*right+1.18f*Cos(a)*along)+y*V.UnitY;
                }
            }
            void Tri(V a,V b,V c){faces.Add(a);faces.Add(b);faces.Add(c);}
            for(int i=0;i<slices;i++)
            {
                int k=(i+1)%slices;
                for(int j=0;j<levels;j++)
                {
                    Tri(points[j,i],points[j,k],points[j+1,i]);
                    Tri(points[j,k],points[j+1,k],points[j+1,i]);
                }
                if(i>0&&k!=0)Tri(points[levels,0],points[levels,i],points[levels,k]);
            }
            return faces.ToArray();
        }
    }
}
