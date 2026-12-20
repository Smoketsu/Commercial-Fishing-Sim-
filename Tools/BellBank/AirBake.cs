using System;
using System.IO;
using Minnow;
using static System.MathF;
partial class Bench
{
    // Sample the same periodic inlet field used by the HLSL layers. Offline only.
    static void BakeStratus(string folder)
    {
        var map=InletAir.Density();
        float N(float x,float y)
        {
            float At(int i,int j)=>map[(j&511)*512+(i&511)]/255f;
            x=x*512-.5f;y=y*512-.5f;
            int i=(int)Floor(x),j=(int)Floor(y);
            x-=i;y-=j;
            return (1-y)*((1-x)*At(i,j)+x*At(i+1,j))+y*((1-x)*At(i,j+1)+x*At(i+1,j+1));
        }
        float S(float a,float b,float t){float f=Math.Clamp((t-a)/(b-a),0,1);return f*f*(3-2*f);}
        const int w=2048,h=512;
        foreach(int layer in new[]{0,1,2})
        {
            using var file=new BinaryWriter(File.Create(Path.Combine(folder,"Stratus"+layer+".tga")));
            file.Write(new byte[]{0,0,2,0,0,0,0,0,0,0,0,0});file.Write((ushort)w);file.Write((ushort)h);file.Write((byte)32);file.Write((byte)8);
            for(int j=0;j<h;j++)for(int i=0;i<w;i++)
            {
                float n=(i+.5f)/w*2200-1100,y=(j+.5f)/h*410;
                float mid=layer==0?91:layer==1?147:228;
                float span=layer==0?41:layer==1?74:123;
                float x=(n-8.96f*3.2f)*.00093f+layer*.334f;
                float v=y*.0034f+layer*.27f;
                float broad=N(x*.48f,.41f*layer+.67f);
                float f=N(x,v)+.34f*(N(2.81f*x,2.11f*v)-.5f);
                float envelope=Abs((y-mid+(broad-.5f)*84)/span);
                float a=S(.33f,.67f,f)*(1-S(.13f,1.03f,envelope+.33f-f*.69f))*(layer==0?.55f:.84f);
                float c=Math.Clamp(.76f+.51f*(f-N(x+.012f,v+.045f))+.13f*(y-mid)/span,.40f,.98f);
                file.Write((byte)(255*c));file.Write((byte)(247*c));file.Write((byte)(224*c));file.Write((byte)(a*255));
            }
        }
    }
}
