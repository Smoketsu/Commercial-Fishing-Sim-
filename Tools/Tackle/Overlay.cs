using System;
using System.IO;
using System.Numerics;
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
            var dial=new FightDial.Layout(W/scale,H/scale,rod.Tension);
            if(!Matrix3x2.Invert(dial.NeedleToHud,out var inverse))
                throw new InvalidOperationException("Invalid dial transform");
            const float dialSize=FightDial.Size*FightDial.Scale;
            Paint(dial.X,dial.Y,dialSize,dialSize,(x,y)=>{
                var uv=Vector2.Transform(new Vector2(x+dial.X,y+dial.Y),inverse);
                uint needle=FightDial.Needle(uv.X,uv.Y);
                return needle!=0 ? needle:FightDial.Meter(x/FightDial.Scale,y/FightDial.Scale);
            });
            foreach(int sign in new[]{-1,1})
            {
                bool on=turn==sign;
                float size=on ? 1:.77f;
                float w=FightDial.ArrowWidth*size,h=FightDial.ArrowHeight*size;
                Paint(dial.ArrowX(sign)-w*.5f,dial.ArrowY-h*.5f,w,h,(x,y)=>{
                    float u=(sign>0 ? x:w-x)/size;
                    return on ? FightDial.Active(u,y/size):FightDial.Quiet(u,y/size);
                });
            }
        }
        output.Write(bytes);
    }
}
