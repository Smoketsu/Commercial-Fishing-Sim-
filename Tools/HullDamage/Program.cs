using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Minnow;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;

// Dents the Northbound's own meshes with the game's code, for picture.py to draw.
// usage: HullDamage MESHES OUT KNOTS...
// MESHES: folder written by "picture.py export". OUT: gets one folder for each speed.
string from=args[0],to=args[1];
const float knot=.5144f;                  // Metres a second.
const float mass=380000;                  // The Northbound's empty weight, NorthboundHull.DryKg.
var strike=new V(3.5f,-.25f,13.9f);       // Starboard bow a little above the water, deck metres.
var outward=V.Normalize(new V(.78f,0,.62f)); // Straight out of the plating there. In the game the collision gives it.

HullSkin[] Load()=>Directory.GetFiles(from,"*.skin").OrderBy(f=>f,StringComparer.Ordinal).Select(Read).ToArray();
new HullDent(HullHit.From(strike,new V(0,0,-1),outward,mass),Load()); // Warm up, so the first time below is honest.
foreach(string word in args.Skip(2))
{
    float knots=float.Parse(word,System.Globalization.CultureInfo.InvariantCulture);
    var hit=HullHit.From(strike,new V(0,0,-knots*knot),outward,mass);
    var skins=Load();
    int before=skins.Sum(s=>s.Points.Count),faces=skins.Sum(s=>s.Parts.Sum(p=>p.Count/3)); // Size of the hull as modelled.
    var watch=Stopwatch.StartNew();
    var dent=new HullDent(hit,skins);double find=watch.Elapsed.TotalMilliseconds;
    foreach(var s in skins)dent.Apply(s);
    double bend=watch.Elapsed.TotalMilliseconds;
    var scar=dent.Scar(skins);double cut=watch.Elapsed.TotalMilliseconds;
    string folder=Path.Combine(to,word);Directory.CreateDirectory(folder);
    const int wide=512,high=256;             // Dots in the scar picture.
    var colour=new byte[wide*high*4];var mask=new byte[wide*high*4];
    for(int y=0;y<high;y++)for(int x=0;x<wide;x++)
    {
        V c=dent.Scrape((x+.5f)/wide,(y+.5f)/high,out float cover,out float metal,out float smooth);
        int k=(y*wide+x)*4; // First byte of this dot.
        colour[k]=(byte)(c.X*255);colour[k+1]=(byte)(c.Y*255);colour[k+2]=(byte)(c.Z*255);colour[k+3]=(byte)(cover*255);
        mask[k]=(byte)(metal*255);mask[k+1]=255;mask[k+3]=(byte)(smooth*255);
    }
    double paint=watch.Elapsed.TotalMilliseconds;
    File.WriteAllBytes(folder+"/scar-colour.rgba",colour);File.WriteAllBytes(folder+"/scar-mask.rgba",mask);
    var names=Directory.GetFiles(from,"*.skin").OrderBy(f=>f,StringComparer.Ordinal).Select(Path.GetFileName).ToArray();
    for(int i=0;i<skins.Length;i++)Write(skins[i],folder+"/"+names[i]);
    Write(scar,folder+"/scar.skin");
    int after=skins.Sum(s=>s.Points.Count),more=skins.Sum(s=>s.Parts.Sum(p=>p.Count/3));
    Console.WriteLine($"{word} kn  {hit.Energy/1000:F0} kJ  dent {dent.Depth*100:F0} cm deep, {dent.Long*2:F1} x {dent.Wide*2:F1} m at {dent.Middle}, out {dent.Out}\n"+
        $"   corners {before} > {after}, triangles {faces} > {more}, scar {scar.Parts[0].Count/3} triangles\n"+
        $"   ms: find {find:F1}, bend {bend-find:F1}, scar {cut-bend:F1}, picture {paint-cut:F1}");
}

static HullSkin Read(string file)
{
    using var r=new BinaryReader(File.OpenRead(file));
    var s=new HullSkin();int corners=r.ReadInt32();
    for(int i=0;i<corners;i++)
    {
        s.Points.Add(new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle()));
        s.Normals.Add(new V(r.ReadSingle(),r.ReadSingle(),r.ReadSingle()));
        s.Uv.Add(new V2(r.ReadSingle(),r.ReadSingle()));
    }
    s.Parts=new List<int>[r.ReadInt32()];
    for(int k=0;k<s.Parts.Length;k++)
    {
        int count=r.ReadInt32();s.Parts[k]=new List<int>(count);
        for(int i=0;i<count;i++)s.Parts[k].Add(r.ReadInt32());
    }
    return s;
}
static void Write(HullSkin s,string file)
{
    using var w=new BinaryWriter(File.Create(file));
    w.Write(s.Points.Count);
    for(int i=0;i<s.Points.Count;i++)
    {
        V p=s.Points[i],n=s.Normals[i];V2 u=s.Uv[i];
        foreach(float f in new[]{p.X,p.Y,p.Z,n.X,n.Y,n.Z,u.X,u.Y})w.Write(f);
    }
    w.Write(s.Parts.Length);
    foreach(var part in s.Parts){w.Write(part.Count);foreach(int i in part)w.Write(i);}
}
