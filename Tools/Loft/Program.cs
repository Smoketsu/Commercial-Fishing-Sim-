using System;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using Minnow.Editor;

// Validate the exact triangle streams consumed by Unity. Optionally export for Blender.
var boat=new Loft();
int total=0, batches=0;
foreach(var part in boat.Parts)
{
    int count=0;
    foreach(var batch in part.Value.Faces)
    {
        var faces=batch.Value;
        var uv=part.Value.UVs[batch.Key];
        var normals=part.Value.Normals[batch.Key];
        for(int j=0;j<faces.Count;j++)
        {
            if(!float.IsFinite(uv[j].LengthSquared()) || !(MathF.Abs(normals[j].Length()-1)<.001f))
                throw new Exception($"Broken surface basis {part.Key}/{batch.Key}");
        }
        batches++;
        for(int i=0;i<faces.Count;i+=3)
        {
            Vector3 a=faces[i],b=faces[i+1],c=faces[i+2];
            float area=Vector3.Cross(b-a,c-a).Length();
            if(!float.IsFinite(area) || area<1e-8f)
                throw new Exception($"Invalid triangle in {part.Key}");
            Vector2 u=uv[i+1]-uv[i],v=uv[i+2]-uv[i];
            if(MathF.Abs(u.X*v.Y-u.Y*v.X)<1e-11f)
                throw new Exception($"Collapsed UV in {part.Key}/{batch.Key} at {a}");
            count++;
        }
    }
    Console.WriteLine($"{part.Key,-19} {count,6} triangles");
    total+=count;
}
Console.WriteLine($"{total} triangles / {boat.Parts.Count} meshes / {batches} submeshes");
// A triangle must fit entirely in one reserved box. Testing vertices in
// isolation would miss a long bar spanning both sides of the doorway.
foreach(string name in new[]{"Bridge keepsakes","Deck stowage"})
{
    var group=boat.Parts[name];
    var labels=group.Faces[Finishes.Print];
    if(labels.Count==0 || group.PrintUV.Count!=labels.Count ||
        group.PrintUV.Any(t=>t.X<=0 || t.X>=1 || t.Y<=0 || t.Y>=1))
        throw new Exception($"Invalid crew artwork in {name}");
    foreach(var points in group.Faces.Values)
    {
        for(int k=0;k<points.Count;k+=3)
        {
            float side=Math.Sign(points[k].X+group.Pivot.X);
            for(int i=k;i<k+3;i++)
            {
                var p=points[i]+group.Pivot;
                bool fits=name=="Bridge keepsakes" ?
                    p.X>=-1.26f && p.X<=-.46f && p.Y>=1.05f && p.Y<=1.45f && p.Z>=3.4f && p.Z<=4.29f :
                    side*p.X>=.7f && side*p.X<=1.39f && p.Y>=.15f && p.Y<=1.10f && p.Z>=.6f && p.Z<=.86f;
                if(!fits) throw new Exception($"Fitting outside {name} bounds at {p}");
            }
        }
    }
    Console.WriteLine($"PASS  {name} clearances and artwork UVs");
}

// ShipView swings the wheel and lid about local Z, the throttle about X.
// Bound the full sweep using the wheel radius and the two invariant axes.
var wheel=boat.Parts["Wheel"];
float radius=wheel.Faces.Values.SelectMany(v=>v).Max(v=>new Vector2(v.X,v.Y).Length());
static Vector3[] AtRest(Loft.Group group) =>
    group.Faces.Values.SelectMany(points=>points).Select(v=>v+group.Pivot).ToArray();
float chartEdge=AtRest(boat.Parts["Bridge keepsakes"]).Max(v=>v.X);
float wheelGap=wheel.Pivot.X-radius-chartEdge;
float leverGap=AtRest(boat.Parts["Throttle"]).Min(v=>v.X)-chartEdge;
float lidGap=AtRest(boat.Parts["Deck stowage"]).Min(v=>v.Z)-AtRest(boat.Parts["Ice lid"]).Max(v=>v.Z);
if(MathF.Min(wheelGap,MathF.Min(leverGap,lidGap))<=0)
    throw new Exception("New fittings enter a moving part's sweep envelope");
Console.WriteLine($"PASS  Sweep clearance in metres: wheel {wheelGap:F3}, lever {leverGap:F3}, lid {lidGap:F3}");

if(args.Length==1)
{
    float[] Blender(Vector3 v)=>new[]{v.X,v.Z,v.Y};
    var data=boat.Parts.ToDictionary(p=>p.Key,p=>new {
        pivot=Blender(p.Value.Pivot),
        maps=p.Value.Faces.Keys.ToDictionary(k=>k,k=>Finishes.Map(k)),
        uv=p.Value.UVs.ToDictionary(q=>q.Key,q=>q.Value.Select(t=>new[]{t.X,t.Y})),
        normals=p.Value.Normals.ToDictionary(q=>q.Key,q=>q.Value.Select(Blender)),
        faces=p.Value.Faces.ToDictionary(q=>q.Key,q=>q.Value.Select(v=>Blender(v+p.Value.Pivot)))
    });
    File.WriteAllText(args[0],JsonSerializer.Serialize(data));
}

// Each fan segment has a matching triangle on the other side of the glass.
// Measure perpendicular to the pane to account for the windshield rake.
var pane=boat.Parts["Pilothouse"].Faces["30617B"];
if(pane.Count==0 || pane.Count%6!=0) throw new Exception("Missing glass surface");
for(int i=0;i<pane.Count;i+=6)
{
    var normal=Vector3.Normalize(Vector3.Cross(pane[i+1]-pane[i],pane[i+2]-pane[i]));
    for(int j=3;j<6;j++)
    {
        var thickness=MathF.Abs(Vector3.Dot(normal,pane[i+j]-pane[i]));
        if(thickness<.0035f || thickness>.0041f) throw new Exception($"Glazing separation {thickness} m");
    }
}
Console.WriteLine($"PASS  {pane.Count/6} paired pane segments clear of coincident faces");

// Segment vs. triangle, two-sided. Test geometry, not the intentionally sealed collision windows.
static bool Hits(Vector3 start,Vector3 delta,Vector3 a,Vector3 b,Vector3 c)
{
    Vector3 p=Vector3.Cross(delta,c-a);
    float det=Vector3.Dot(b-a,p);
    if(MathF.Abs(det)<1e-8f) return false;
    float u=Vector3.Dot(start-a,p)/det;
    if(u<0 || u>1) return false;
    Vector3 q=Vector3.Cross(start-a,b-a);
    float v=Vector3.Dot(delta,q)/det;
    if(v<0 || u+v>1) return false;
    float t=Vector3.Dot(c-a,q)/det;
    return t>0 && t<1;
}
// Check both skins on a grid around every port. At the open throat the
// centreline also needs to clear the actual bars, rail structure and grates.
var hull=boat.Parts["Welded hull"];
int panels=0;
foreach(int side in new[]{-1,1})
{
    Vector3 ray=side*.26f*Vector3.UnitX;
    for(int bay=0;bay<Loft.Ports.Length;bay++)
    {
        bool drain=bay<Loft.Drains;
        float z=Loft.Ports[bay];
        Vector3 centre=new Vector3(side*2.13f,drain ? .071f : .38f,z);
        foreach(var group in new[]{hull,boat.Parts["Working deck"]})
            foreach(var mesh in group.Faces.Values)
                for(int i=0;i<mesh.Count;i+=3)
                    if(Hits(centre,ray,mesh[i],mesh[i+1],mesh[i+2]))
                        throw new Exception($"Blocked passage at {centre}");
        var skin=hull.Faces[Finishes.Shell];
        foreach(float offset in new[]{-.222f,-.101f,.012f,.106f,.223f})
            foreach(float height in new[]{.034f,.093f,.176f,.218f,.262f,.353f,.389f,.509f})
            {
                var p=new Vector3(centre.X,height,z+offset);
                bool open=MathF.Abs(offset)<.14f && (drain ? height<.132f : height>.302f && height<.45f);
                int count=0;
                for(int i=0;i<skin.Count;i+=3)
                    if(Hits(p,ray,skin[i],skin[i+1],skin[i+2])) count++;
                if(count!=(open ? 0 : 2)) throw new Exception($"Unexpected skin count {count} at {p}");
                panels++;
            }
    }
}
Console.WriteLine($"PASS  {2*Loft.Ports.Length} open passages and {panels} plating probes");

for(int preset=0;preset<3;preset++)
{
    Vector3 eye=Minnow.Deck.Pilot+Vector3.UnitY*Minnow.Deck.Eye(preset);
    foreach(float direction in new[]{-.12f,0,.12f})
    {
        bool glass=false;
        foreach(var part in boat.Parts)
            foreach(var batch in part.Value.Faces)
            {
                var points=batch.Value;
                for(int k=0;k<points.Count;k+=3)
                {
                    if(!Hits(eye-part.Value.Pivot,new Vector3(direction,0,1)*12,points[k],points[k+1],points[k+2])) continue;
                    if(batch.Key!="30617B") throw new Exception($"Horizon at {eye} obstructed by {part.Key}");
                    glass=true;
                }
            }
        if(!glass) throw new Exception("Missing glass");
    }
    Console.WriteLine($"PASS  Three horizon rays from {eye.Y} m clear windshield and bow");
}

if(args.Length==1)
{
    foreach(string key in new[]{"Plating","Hardware","Tread","Chart",Finishes.Tub,Finishes.Fender})
    {
        var m=new Finishes.Maps(key);
        int dark=255,light=0,rough=255,polished=0;
        for(int i=0;i<m.Colour.Length;i+=4)
        {
            dark=Math.Min(dark,m.Colour[i]);light=Math.Max(light,m.Colour[i]);
            rough=Math.Min(rough,m.Mask[i+3]);polished=Math.Max(polished,m.Mask[i+3]);
            if(m.Normal[i+2]<127 || m.Normal[i+3]!=255 || m.Colour[i+3]!=255)
                throw new Exception($"Invalid texture channels in {key}");
        }
        if(light-dark<45 || key!="Chart" && polished-rough<40)
            throw new Exception($"Missing surface variation on {key}");
        void Save(string type,byte[] bytes)
        {
            using var file=new BinaryWriter(File.Create(args[0]+"-"+key+"-"+type+".tga"));
            file.Write(new byte[]{0,0,2,0,0,0,0,0,0,0,0,0});
            file.Write((short)m.Width);file.Write((short)m.Height);file.Write((byte)32);file.Write((byte)8);
            for(int i=0;i<bytes.Length;i+=4) (bytes[i],bytes[i+2])=(bytes[i+2],bytes[i]);
            file.Write(bytes);
        }
        Save("Colour",m.Colour);Save("Mask",m.Mask);Save("Normal",m.Normal);
        Console.WriteLine($"Baked {key} {m.Width} x {m.Height}");
    }
}
