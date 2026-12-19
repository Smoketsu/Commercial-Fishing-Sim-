using System;
using System.IO;
using System.Numerics;
using Minnow;

var face=new HelmFace(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
CheckSymbols();
var helm=new HelmReadout();
string dir=args.Length==0 ? null:args[0];
if(dir!=null) Directory.CreateDirectory(dir);
float heading=9;
for(int i=0;i<300;i++)
{
    float t=i/25f;
    float lever=t<5 ? .75f:t<8 ? 0:t<10 ? -.5f:0;
    float speed=t<3 ? t*2:t<5 ? 6:t<8 ? 6-2*(t-5):t<10 ? -1.4f*(t-8):-2.8f+1.4f*(t-10);
    float rudder=t>=1 && t<7 ? -MathF.Sin((t-1)*MathF.PI/3):0;
    heading+=rudder*10*.04f;
    var q=Quaternion.CreateFromAxisAngle(Vector3.UnitY,heading*MathF.PI/180);
    var v=Vector3.Transform(new Vector3(t>=7 && t<=9 ? 1.2f:0,0,speed),q);
    var water=new Bilge{Left=(int)Math.Max(0,(t-2)*630),Pump=(byte)(t>=3 && t<6 || t>=9 ? 1:0),
        Critical=(ushort)Math.Max(0,(t-2-5000f/630)*50)};
    var engine=new Instruments{Heat=(byte)Math.Min(100,30+t*7),Blocked=(byte)(t>=8 ? 1:0),Red=(byte)(t>=10 ? 1:0)};
    helm.Sample(new Frame(t<7 ? Vector3.Zero:Harbor.Berth,q,v,default,default),lever,rudder,engine,water,0,1,.04f);
    face.Paint(helm);
    if(dir!=null) File.WriteAllBytes(Path.Combine(dir,$"{i:D3}.rgba"),face.Pixels);
    if(i%25==0) Console.WriteLine($"{t:F1}s  {helm.Degrees:000}  {helm.Knots:F1} kn  {helm.Rpm:F0} est  safe={helm.Safe}");
}

// Inspect production RGBA at the pointer tip and discharge. A changed background
// color alone must not count as an on/off cue.
void CheckSymbols()
{
    int RGB(int x,int y)
    {
        int p=4*((HelmFace.Height-y-1)*HelmFace.Width+x);
        return (face.Pixels[p]<<16)|(face.Pixels[p+1]<<8)|face.Pixels[p+2];
    }
    var sample=new HelmReadout{Limit=2};
    foreach(int direction in new[]{-1,0,1})
    {
        sample.Rudder=direction;
        face.Paint(sample);
        int x=448+direction*78,y=direction==0 ? 102:157;
        if(RGB(x,y)!=(direction<0 ? 0xFF7855:direction>0 ? 0x70E1D1:0xFFF4DB))
            throw new Exception("Steering pointer on wrong side");
    }
    foreach(int level in new[]{0,2500,4000,5000})
    {
        sample.Water=new Bilge{Left=level,Critical=(ushort)(level>=5000 ? 1:0)};
        foreach(byte pump in new byte[]{0,1,0})
        {
            sample.Water.Pump=pump;
            face.Paint(sample);
            bool jet=RGB(599,345)==0x70E1D1,slash=RGB(576,328)==0xADC7CB;
            if(jet!=(pump==1) || slash!=(pump==0)) throw new Exception("Pump state is ambiguous");
        }
    }
    sample.Inside=true;
    sample.Safe=true;
    face.Paint(sample);
    if(RGB(843,341)!=0x70E1D1) throw new Exception("Missing docking check");
    sample.Safe=false;
    face.Paint(sample);
    if(RGB(849,344)!=0xFFBE58) throw new Exception("Missing slowdown arrow");
    Console.WriteLine("PASS  Steering extremes and center, pump transitions at four flood levels, dock symbols");
}
