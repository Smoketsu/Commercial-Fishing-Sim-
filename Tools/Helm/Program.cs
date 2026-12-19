using System;
using System.IO;
using System.Numerics;
using Minnow;

var face=new HelmFace(File.ReadAllBytes("Assets/Minnow/Art/Marine.bytes"));
var helm=new HelmReadout();
string dir=args.Length==0 ? null:args[0];
if(dir!=null) Directory.CreateDirectory(dir);
for(int i=0;i<300;i++)
{
    float t=i/25f;
    float lever=t<3 ? .75f:t<6 ? 0:t<10 ? -.5f:0;
    float speed=t<3 ? t*2:t<6 ? 6-2*(t-3):t<10 ? -.7f*(t-6):-2.8f+1.4f*(t-10);
    var q=Quaternion.CreateFromAxisAngle(Vector3.UnitY,(343+3*t)*MathF.PI/180);
    var v=Vector3.Transform(new Vector3(t>=5 && t<=7 ? 1.2f:0,0,speed),q);
    var water=new Bilge{Left=(int)Math.Max(0,(t-4)*900),Pump=(byte)(t>8 ? 1:0),
        Critical=(ushort)Math.Max(0,(t-4-5000f/900)*50)};
    var engine=new Instruments{Heat=(byte)Math.Min(100,30+t*7),Blocked=(byte)(t>=6 ? 1:0),Red=(byte)(t>=10 ? 1:0)};
    helm.Sample(new Frame(Harbor.Berth,q,v,default,default),lever,.56f*MathF.Sin(t*.65f),engine,water,0,1,.04f);
    face.Paint(helm);
    if(dir!=null) File.WriteAllBytes(Path.Combine(dir,$"{i:D3}.rgba"),face.Pixels);
    if(i%25==0) Console.WriteLine($"{t:F1}s  {helm.Degrees:000}  {helm.Knots:F1} kn  {helm.Rpm:F0} est  safe={helm.Safe}");
}
