using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using Minnow;
using V=System.Numerics.Vector3;
using V2=System.Numerics.Vector2;

// Dents the Northbound's own meshes with the game's code, for picture.py to draw.
// usage: HullDamage MESHES OUT KNOTS-OR-SPOT...
//        HullDamage MESHES grid    strikes weakly all over the hull and checks that each dent shows where it struck
// MESHES: folder written by "picture.py export". OUT: gets one folder for each word. A number strikes the starboard bow at that many knots. A spot from the list below takes 1.5 MJ.
string from=args[0],to=args[1];
const float knot=.5144f;                  // Metres a second.
const float mass=380000;                  // The Northbound's empty weight, NorthboundHull.DryKg.
var strike=new V(3.5f,-.25f,13.9f);       // Starboard bow a little above the water, deck metres.
var outward=V.Normalize(new V(.78f,0,.62f)); // Straight out of the plating there. In the game the collision gives it.

// Places to strike: point in deck metres, then the way the thing moves.
var spots=new Dictionary<string,(V at,V push)>{
    {"stem",(new V(0,-.3f,17.5f),new V(0,0,-1))},{"port-bow",(new V(-3.6f,-.3f,14),new V(.5f,0,-1))},
    {"starboard",(new V(4.8f,-.4f,3),new V(-1,0,-.4f))},{"port-aft",(new V(-4.8f,-.6f,-12),new V(1,0,0))},
    {"quarter",(new V(4.7f,-.4f,-16.6f),new V(-1,0,.6f))},{"stern",(new V(1.2f,-.5f,-17.5f),new V(0,0,1))},
    {"keel",(new V(0,-4.2f,8),new V(0,.4f,-1))},{"bilge",(new V(3.8f,-3.6f,0),new V(-.3f,.6f,-1))}};

HullSkin[] Load()=>Directory.GetFiles(from,"*.skin").OrderBy(f=>f,StringComparer.Ordinal).Select(Read).ToArray();
if(to=="grid"){Grid();return;}
new HullDent(HullHit.From(strike,new V(0,0,-1),outward,mass),Load()); // Warm up, so the first time below is honest.
foreach(string word in args.Skip(2))
{
    var hit=spots.TryGetValue(word,out var spot)?new HullHit(spot.at,V.Normalize(spot.push),1.5e6f):
        HullHit.From(strike,new V(0,0,-float.Parse(word,System.Globalization.CultureInfo.InvariantCulture)*knot),outward,mass);
    var skins=Load();
    int before=skins.Sum(s=>s.Points.Count),faces=skins.Sum(s=>s.Parts.Sum(p=>p.Count/3)); // Size of the hull as modelled.
    var watch=Stopwatch.StartNew();
    var dent=new HullDent(hit,skins);double find=watch.Elapsed.TotalMilliseconds;
    foreach(var s in skins)HullDent.Apply(new[]{dent},s);
    double bend=watch.Elapsed.TotalMilliseconds;
    var scar=dent.Scar(skins);double cut=watch.Elapsed.TotalMilliseconds;
    string folder=Path.Combine(to,word);Directory.CreateDirectory(folder);
    const int wide=512,high=256;             // Dots in the scar picture.
    var colour=dent.Picture(wide,high,out byte[] mask);
    double paint=watch.Elapsed.TotalMilliseconds;
    File.WriteAllBytes(folder+"/scar-colour.rgba",colour);File.WriteAllBytes(folder+"/scar-mask.rgba",mask);
    var names=Directory.GetFiles(from,"*.skin").OrderBy(f=>f,StringComparer.Ordinal).Select(Path.GetFileName).ToArray();
    for(int i=0;i<skins.Length;i++)Write(skins[i],folder+"/"+names[i]);
    Write(scar,folder+"/scar.skin");
    int after=skins.Sum(s=>s.Points.Count),more=skins.Sum(s=>s.Parts.Sum(p=>p.Count/3));
    Console.WriteLine($"{word}  {hit.Energy/1000:F0} kJ  dent {dent.Depth*100:F0} cm deep, {dent.Long*2:F1} x {dent.Wide*2:F1} m at {dent.Middle}, out {dent.Out}\n"+
        $"   corners {before} > {after}, triangles {faces} > {more}, scar {scar.Parts[0].Count/3} triangles\n"+
        $"   ms: find {find:F1}, bend {bend-find:F1}, scar {cut-bend:F1}, picture {paint-cut:F1}");
}

// Weak hits every 0.7 m along the hull, from each side, ahead, astern and below. Throws when one leaves no dent where it struck.
void Grid()
{
    const float energy=110000;               // Joules, just over HullBlows.Least.
    var whole=Load();
    var rays=new List<(V from,V way)>();      // Where each thing comes from, and which way it goes.
    for(float z=-16.5f;z<17;z+=.7f)
    {
        for(float y=-3.5f;y<.2f;y+=.4f){rays.Add((new V(9,y,z),-V.UnitX));rays.Add((new V(-9,y,z),V.UnitX));}
        for(float x=-3.9f;x<4;x+=.6f)rays.Add((new V(x,-9,z),V.UnitY));
    }
    for(float x=-3.9f;x<4;x+=.6f)for(float y=-3.5f;y<.2f;y+=.4f){rays.Add((new V(x,y,22),-V.UnitZ));rays.Add((new V(x,y,-22),V.UnitZ));}
    var bad=new System.Collections.Concurrent.ConcurrentBag<string>();
    int struck=0;float farthest=0,weakest=9;  // Rays that met the hull, largest gap from hit to dent in metres, and least depth against the wanted one.
    var guard=new object();
    System.Threading.Tasks.Parallel.ForEach(rays,ray=>
    {
        float far=First(whole,ray.from,ray.way); // Metres to the hull.
        var at=ray.from+ray.way*far;
        if(far>20 || V.Dot(at,ray.way)>0)return; // Missed her, or came in through an opening and met the far side from inside.
        // Only what lies near the hit, so that a copy is cheap.
        var skins=whole.Select(s=>new HullSkin{Parts=s.Parts.Select(p=>
        {
            var near=new List<int>();
            for(int i=0;i<p.Count;i+=3)
            {
                V a=s.Points[p[i]],b=s.Points[p[i+1]],c=s.Points[p[i+2]];
                V low=V.Min(a,V.Min(b,c)),high=V.Max(a,V.Max(b,c)); // Box around the triangle.
                if(V.Distance(at,V.Clamp(at,low,high))<3){near.Add(p[i]);near.Add(p[i+1]);near.Add(p[i+2]);}
            }
            return near;
        }).ToArray()}).ToArray();
        for(int k=0;k<whole.Length;k++){skins[k].Points.AddRange(whole[k].Points);skins[k].Normals.AddRange(whole[k].Normals);skins[k].Uv.AddRange(whole[k].Uv);}
        var dent=HullDent.Bend(new[]{new HullHit(at,ray.way,energy)},skins)[0];
        float gap=V.Distance(dent.Middle,at);
        // The tyres stand 0.32 m off her side, so a hit on one is that far from its dent.
        // How far the plate at the middle of the dent went in, seen straight from outside.
        float deep=(First(skins,dent.Middle+dent.Out,-dent.Out)-First(whole,dent.Middle+dent.Out,-dent.Out))/dent.Depth;
        lock(guard){struck++;farthest=Math.Max(farthest,gap);weakest=Math.Min(weakest,deep);}
        if(gap>.35f || deep<.5f)bad.Add($"{at} pushed {ray.way}: dent {gap:F2} m away at {dent.Middle}, out {dent.Out}, {deep*100:F0}% of its depth");
    });
    Console.WriteLine($"{struck} weak hits. Farthest dent {farthest:F2} m from its hit, shallowest {weakest*100:F0}% of its depth, {bad.Count} bad");
    foreach(var line in bad.OrderBy(l=>l,StringComparer.Ordinal).Take(40))Console.WriteLine("  "+line);
    if(struck==0 || bad.Count>0)Environment.ExitCode=1;
}
// Metres along a ray to the first triangle, or 1000 when it meets none. way: one metre long.
static float First(HullSkin[] skins,V from,V way)
{
    float best=1000;
    foreach(var s in skins)foreach(var part in s.Parts)for(int i=0;i<part.Count;i+=3)
    {
        V a=s.Points[part[i]],e=s.Points[part[i+1]]-a,f=s.Points[part[i+2]]-a,h=V.Cross(way,f); // One corner and the two sides from it.
        float d=V.Dot(e,h);
        if(Math.Abs(d)<1e-9f)continue;
        V o=from-a,q=V.Cross(o,e);
        float u=V.Dot(o,h)/d,v=V.Dot(way,q)/d,t=V.Dot(f,q)/d; // Place in the triangle, and metres along the ray.
        if(u>=0 && v>=0 && u+v<=1 && t>0 && t<best)best=t;
    }
    return best;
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
