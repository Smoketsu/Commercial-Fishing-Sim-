using System;
using System.IO;
using Minnow;
using static System.MathF;

// Transparent 960 x 540 review layer. Use the same shapes and measured load as
// the game. A two-sample grid on each axis keeps the edge of the needle clear.
sealed class Overlay : IDisposable
{
    const int W=960,H=540;
    const float scale=H/850f;
    readonly byte[] bytes=new byte[W*H*4];
    readonly FileStream output;
    public Overlay(string target)=>output=File.Create(target);
    public void Dispose()=>output.Dispose();

    void Paint(float left,float top,float extentX,float extentY,Func<float,float,uint> shape)
    {
        int i0=(int)(left*scale),j0=(int)(top*scale);
        int i1=(int)Ceiling((left+extentX)*scale),j1=(int)Ceiling((top+extentY)*scale);
        for(int j=j0;j<j1;j++)
        for(int i=i0;i<i1;i++)
        {
            int red=0,green=0,blue=0,alpha=0;
            for(int a=0;a<2;a++)
            for(int b=0;b<2;b++)
            {
                float x=(i+.25f+.5f*a)/scale-left;
                float y=(j+.25f+.5f*b)/scale-top;
                uint c=shape(x,y);
                int opacity=(byte)c;
                red+=(byte)(c>>24)*opacity;green+=(byte)(c>>16)*opacity;
                blue+=(byte)(c>>8)*opacity;alpha+=opacity;
            }
            if(alpha==0) continue;
            int n=(j*W+i)*4;
            bytes[n]=(byte)(red/alpha);bytes[n+1]=(byte)(green/alpha);
            bytes[n+2]=(byte)(blue/alpha);bytes[n+3]=(byte)(alpha/4);
        }
    }
    public void Write(Rod rod,int turn)
    {
        Array.Clear(bytes,0,bytes.Length);
        if(rod.Phase==RodPhase.Fighting)
        {
            float c=W*.5f/scale;
            float angle=FightDial.Angle(rod.Tension)*PI/180;
            float radius=(FightDial.Outer+FightDial.Inner(rod.Tension))*.5f;
            const float dialSize=FightDial.Size*FightDial.Scale;
            Paint(FightDial.Left(2*c,850),FightDial.Top(2*c,850),dialSize,dialSize,(x,y)=>{
                x/=FightDial.Scale;
                y/=FightDial.Scale;
                float dx=x-FightDial.Pivot,dy=y-FightDial.Pivot;
                uint needle=FightDial.Needle((dx*Cos(angle)+dy*Sin(angle)-radius)/FightDial.PointerScale(rod.Tension)+33,
                    dy*Cos(angle)-dx*Sin(angle)+14);
                return needle!=0 ? needle:FightDial.Meter(x,y);
            });
            foreach(int sign in new[]{-1,1})
            {
                bool on=turn==sign;
                float size=on ? 1:.77f;
                float w=FightDial.ArrowWidth*size,h=FightDial.ArrowHeight*size;
                Paint(c+sign*850*.34f-w*.5f,340-h*.5f,w,h,(x,y)=>{
                    float u=(sign>0 ? x:w-x)/size;
                    return on ? FightDial.Active(u,y/size):FightDial.Quiet(u,y/size);
                });
            }
        }
        output.Write(bytes);
    }
}
