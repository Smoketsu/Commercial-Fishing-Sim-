using System;
using static System.MathF;
using V=System.Numerics.Vector3;
using UV=System.Numerics.Vector2;

namespace Minnow
{
    // Built at editor time, shared with the portable render export. All samplers repeat.
    public static class BellFinish
    {
        public static readonly string[] Kinds={"Boards","Iron","Basalt","Apron","Patina"};
        public static string Key(string c)
        {
            switch(c)
            {
                case "A13B2B":case "802E24":case "547267":case "594539":return "Boards";
                case "607E8C":case "536979":case "374044":return "Iron";
                case "454A49":case "555953":case "566238":case "595E48":case "C8D3D3":
                case "696D44":case "343B3E":case "666B51":return "Basalt";
                case "777872":case "48585E":case "595D59":case "55636A":return "Apron";
                case "FFD588":case "203846":case "FC702B":case "F9CC52":return "";
                default:return "Patina";
            }
        }
        public static UV Project(V p,V normal,string c)
        {
            string k=Key(c);
            if(k=="Basalt"&&p.X<=3.01f)
                return new UV((p.Z+.18f*p.X)/173,(p.Y-.3f*p.X)/141);
            float tile=k=="Basalt"?13:k=="Apron"?8:k=="Iron"?4.08f:k=="Boards"?4.08f:3;
            float x=Abs(normal.X),y=Abs(normal.Y),z=Abs(normal.Z);
            if(y>=Max(x,z))return new UV(p.X,p.Z)/tile;
            return new UV(x>z?p.Z:p.X,p.Y-.65f)/tile;
        }
        static float Hash(int i,int j)
        {
            unchecked
            {
                uint x=(uint)i*1597334677u+(uint)j*3812015801u+13;
                x^=x>>16;x*=2246822519u;x^=x>>13;x*=3266489917u;
                return ((x^(x>>16))&65535)/65535f;
            }
        }
        static float Mix(float a,float b,float t)=>a+(b-a)*t;
        static float Sat(float v)=>Max(0,Min(1,v));
        static float Frac(float x)=>x-Floor(x);
        static float Noise(float u,float v,int nx,int ny)
        {
            float x=Frac(u)*nx,y=Frac(v)*ny;
            int i=(int)x%nx,j=(int)y%ny,k=(i+1)%nx,l=(j+1)%ny;
            x=Frac(x);y=Frac(y);x=x*x*(3-2*x);y=y*y*(3-2*y);
            return Mix(Mix(Hash(i,j),Hash(k,j),x),Mix(Hash(i,l),Hash(k,l),x),y);
        }
        static byte B(float v)=>(byte)(255*Sat(v)+.5f);
        public sealed class Maps
        {
            public const int Size=512;
            public readonly byte[] Colour=new byte[Size*Size*4],Mask=new byte[Size*Size*4],Normal=new byte[Size*Size*4];
            public Maps(string kind)
            {
                const int n=Size;
                float[] relief=new float[n*n];
                for(int j=0;j<n;j++)
                for(int i=0;i<n;i++)
                {
                    float u=(i+.5f)/n,v=(j+.5f)/n;
                    float grit=Hash(i,j),broad=Noise(u,v,4,4),detail=Noise(u,v,41,33);
                    float grain=.46f*broad+.25f*Noise(u,v,11,13)+.15f*detail+.09f*Noise(u,v,104,100)+.05f*grit;
                    float streak=Noise(u,v,128,6)*.62f+Noise(u,v,39,3)*.38f;
                    float tone=.52f+.52f*grain+.1f*grit,metal=.13f,gloss=.35f,occlusion=1;
                    float h=grain+grit*.12f,rust=0;
                    switch(kind)
                    {
                        case "Boards":
                            float seam=Sat(1-Abs(Frac(12*u)-.5f)*36);
                            float bleach=Sat((grain+.4f*streak+.12f*grit-1.02f)*14);
                            tone=.49f+.45f*streak+.22f*Hash((int)(u*12),0)+.16f*bleach-.4f*seam;
                            h=.35f*streak-.65f*seam-.18f*bleach;occlusion=1-.32f*seam;
                            gloss=.2f+.24f*grain;metal=0;break;
                        case "Iron":
                            float wave=.5f+.5f*Sin(2*PI*u*24);
                            rust=Sat((streak+.5f*grain+.16f*grit-1.05f)*6);
                            tone=.56f+.24f*wave+.21f*grain+.08f*grit;
                            h=1.6f*wave+.11f*streak+.12f*rust;gloss=.43f+.17f*wave-.26f*rust;
                            metal=.42f*(1-rust);break;
                        case "Apron":
                            float joint=Min(Abs(Frac(2*u)-.5f),Abs(Frac(2*v)-.5f))<.005f?1:0;
                            float pool=Sat((.46f-grain)*21)*(1-joint);
                            tone=(.46f+.56f*grain+.2f*grit-.37f*joint)*(1-.37f*pool);
                            h=(grit*.15f+detail*.22f)*(1-pool)-joint*.5f;
                            gloss=.32f+.56f*pool;metal=0;break;
                        case "Basalt":
                            float beds=Noise(u,v+.13f*grain,9,76);
                            float flute=Noise(u+.05f*grain,v,87,11);
                            tone=.19f+.65f*grain+.33f*beds+.3f*flute+.12f*grit;
                            h=1.4f*beds+1.13f*flute+detail+.22f*grit;
                            metal=0;gloss=.1f+.16f*beds;break;
                        default:
                            rust=Sat((grain+.25f*grit+.15f*streak-.94f)*13);
                            tone=.54f+.37f*grain+.18f*grit;gloss=.44f-.27f*rust;h-=.22f*rust;break;
                    }
                    int q=j*n+i,k=q*4;relief[q]=h;
                    Colour[k]=B(tone);Colour[k+1]=B(tone*(1-.43f*rust));Colour[k+2]=B(tone*(1-.64f*rust));Colour[k+3]=255;
                    Mask[k]=B(metal);Mask[k+1]=B(occlusion);Mask[k+2]=255;Mask[k+3]=B(gloss);
                }
                float H(int i,int j)=>relief[((j+n)%n)*n+(i+n)%n];
                for(int j=0;j<n;j++)for(int i=0;i<n;i++)
                {
                    int k=(j*n+i)*4;
                    V v=V.Normalize(new V(H(i-1,j)-H(i+1,j),H(i,j-1)-H(i,j+1),1.35f));
                    Normal[k]=B(.5f+.5f*v.X);Normal[k+1]=B(.5f+.5f*v.Y);Normal[k+2]=B(.5f+.5f*v.Z);Normal[k+3]=255;
                }
            }
        }
    }
}
