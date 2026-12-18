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
    var data=boat.Parts.ToDictionary(p=>p.Key,p=>p.Value.Faces.ToDictionary(
        q=>q.Key,q=>q.Value.Select(v=>v+p.Value.Pivot).Select(v=>new[]{v.X,v.Z,v.Y})));
    File.WriteAllText(args[0],JsonSerializer.Serialize(data));
}
