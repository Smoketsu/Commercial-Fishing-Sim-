using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using Pair=System.Numerics.Vector2;

namespace Minnow
{
    // Sample once from the existing display snapshot. No integrated offsets,
    // wind simulation, random state or additional network time.
    public readonly struct InletAir
    {
        public readonly float Shift,Direction,Strength,Clouds,Mist,Warmth;
        public InletAir(float shift,float elapsed,float wind,int sea,int weather,float front)
        {
            Shift=shift;
            Direction=wind<0?-1:1;
            float storm=Math.Clamp(front,0,1);
            float swell=Math.Clamp(sea,0,2)*.5f;
            float lowSun=1-Inlet.Ease(15,320,Min(elapsed,InletSun.Span-elapsed));
            Warmth=lowSun*(1-storm);
            Strength=.39f+.35f*swell+.26f*storm;
            Clouds=(weather==2?.16f:1)*(1-Inlet.Ease(.12f,.91f,storm));
            Mist=(.24f+.76f*lowSun)*(1-.73f*swell)*(1-Inlet.Ease(.03f,.6f,storm));
            if(weather==2)Mist*=.22f;
        }

        // A travelling gust envelope, individual crown lag and transverse recovery.
        // A shear applied to the local Y axis keeps the root exactly on the soil.
        public Pair Lean(V p,float yaw,float height,int model)
        {
            float wave=Shift*1.38f-Direction*p.X*.19f+.081f*p.Z;
            float phase=Shift*2.47f+yaw+.047f*p.Z;
            float gust=.58f+.32f*Sin(wave)+.17f*Sin(wave*1.83f+.83f*yaw);
            float flex=Strength*(model>=4?.063f:.048f)*(height<6?1.37f:1);
            return new Pair(Direction*flex*(gust+.34f*Sin(phase)),flex*.41f*Cos(phase*.86f+wave*.22f));
        }

        // Three independently moving bands on each shared near mesh. Offset
        // falls to zero at the trunk and is identical at coincident UV seams.
        public V Ripple(int model)
        {
            float a=Shift*4.6f+model*2.07f;
            return new V(Sin(a),Cos(1.33f*a),Sin(.88f*a+2.4f))*(.022f*Strength);
        }
        public static V Weights(V p)
        {
            float w=Inlet.Ease(.028f,.29f,Sqrt(p.X*p.X+p.Z*p.Z))*Inlet.Ease(.08f,.4f,p.Y);
            float top=Inlet.Ease(.54f,.91f,p.Y),bottom=1-Inlet.Ease(.23f,.62f,p.Y);
            return new V(bottom,1-top-bottom,top)*w;
        }

        // Periodic, world-space density map shared by the cloud and sea mist passes.
        public const int Size=512;
        public static byte[] Density()
        {
            var map=new byte[Size*Size];
            float Lattice(int i,int j,int n)
            {
                uint k=(uint)((i&(n-1))+n*(j&(n-1))+n*n);
                unchecked{k^=k>>16;k*=0x7feb352du;k^=k>>15;k*=0x846ca68bu;k^=k>>16;}
                return (k&65535)*(1f/65535);
            }
            float Mix(float a,float b,float f)=>a+(b-a)*f;
            for(int y=0;y<Size;y++)
            for(int x=0;x<Size;x++)
            {
                float value=0,gain=.44f;
                for(int n=8;n<=256;n*=2)
                {
                    float u=x*n/(float)Size,v=y*n/(float)Size;
                    int i=(int)u,j=(int)v;
                    u-=i;v-=j;u*=u*(3-2*u);v*=v*(3-2*v);
                    value+=gain*Mix(Mix(Lattice(i,j,n),Lattice(i+1,j,n),u),
                                    Mix(Lattice(i,j+1,n),Lattice(i+1,j+1,n),u),v);
                    gain*=.59f;
                }
                map[y*Size+x]=(byte)Math.Clamp(value*249,0,255);
            }
            return map;
        }
    }
}
