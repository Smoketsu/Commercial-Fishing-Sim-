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
    foreach(var faces in part.Value.Faces.Values)
    {
        batches++;
        for(int i=0;i<faces.Count;i+=3)
        {
            Vector3 a=faces[i],b=faces[i+1],c=faces[i+2];
            float area=Vector3.Cross(b-a,c-a).Length();
            if(!float.IsFinite(area) || area<1e-8f)
                throw new Exception($"Invalid triangle in {part.Key}");
            count++;
        }
    }
    Console.WriteLine($"{part.Key,-19} {count,6} triangles");
    total+=count;
}
Console.WriteLine($"{total} triangles / {boat.Parts.Count} meshes / {batches} submeshes");
if(args.Length==1)
{
    float[] Blender(Vector3 v)=>new[]{v.X,v.Z,v.Y};
    var data=boat.Parts.ToDictionary(p=>p.Key,p=>new {
        pivot=Blender(p.Value.Pivot),
        faces=p.Value.Faces.ToDictionary(q=>q.Key,q=>q.Value.Select(v=>Blender(v+p.Value.Pivot)))
    });
    File.WriteAllText(args[0],JsonSerializer.Serialize(data));
}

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
