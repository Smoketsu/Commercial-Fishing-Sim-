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

// Test the actual face buffer at the sweep extremes, lamp lenses and discharge.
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
        if(RGB(607+direction*55,direction==0 ? 239:278)!=0xFF392E)
            throw new Exception("Steering pointer on wrong side");
    }
    foreach(int level in new[]{0,2500,4000,5000})
    {
        sample.Water=new Bilge{Left=level,Critical=(ushort)(level>=5000 ? 1:0)};
        foreach(byte pump in new byte[]{0,1,0})
        {
            sample.Water.Pump=pump;
            face.Paint(sample);
            int flood=level>=4000 ? 0xFF392E:level>=2500 ? 0xFFC356:0x462426;
            if(RGB(392,322)!=flood) throw new Exception("Water lamp threshold");
            bool jet=RGB(476,363)==0x49F6AA,slash=RGB(459,353)==0xE1E8EC;
            if(jet!=(pump==1) || slash!=(pump==0) || (RGB(466,322)==0x49F6AA)!=jet)
                throw new Exception("Pump lamp and symbol must agree");
        }
    }
    sample.Inside=true;
    sample.Safe=true;
    sample.Engine=new Instruments{Forecast=5};
    face.Paint(sample);
    if(RGB(846,342)!=0x49F6AA || RGB(318,322)!=0xFFC356)
        throw new Exception("Missing docking check or forecast");
    sample.Safe=false;
    sample.Engine=new Instruments{Blocked=1,Heat=100,Red=1};
    face.Paint(sample);
    if(RGB(850,345)!=0xFFC356 || RGB(318,322)!=0xFF392E || RGB(244,322)!=0xFFC356)
        throw new Exception("Missing slowdown, redline or fouled intake");
    // 50% across each scale is straight up. Check four independent needles.
    sample.Engine=default;
    sample.Engine.Heat=50;
    sample.Water=new Bilge{Left=2500};
    sample.NeedleKnots=10;
    sample.Rpm=1500;
    face.Paint(sample);
    foreach(var d in new[]{HelmFace.Tach,HelmFace.Heat,HelmFace.Bilge,HelmFace.Speed})
        if(RGB(d.X,d.Y-d.R/2)!=0xFF624A) throw new Exception("Needle calibration");
    Console.WriteLine("PASS  Four needles, steering, lamps, pump transitions at four flood levels and docking");
}
