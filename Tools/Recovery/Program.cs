using System;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
using Minnow;
using Minnow.Editor;

var tug=Loft.HarborTug().Parts["Pier 07"];
float[] ExportPoint(Vector3 v)=>new[]{v.X,v.Z,v.Y};
float[] ExportRotation(Quaternion q)=>new[]{q.W,-q.X,-q.Z,-q.Y};
foreach(var (key,verts) in tug.Faces)
{
    for(int i=0;i<verts.Count;i+=3)
    {
        var a=verts[i];
        var area=Vector3.Cross(verts[i+1]-a,verts[i+2]-a).Length();
        if(!(area>1e-8f) || !float.IsFinite(area)) throw new Exception("Bad tug face "+key);
    }
    if(tug.Normals[key].Any(n=>!float.IsFinite(n.Length()) || MathF.Abs(n.Length()-1)>.001f))
        throw new Exception("Bad normals "+key);
}
var shots=Enumerable.Range(0,18*20).Select(i=>{
    var r=Recovery.Sample(ReturnKind.Sinking,i/20f,1);
    return new {boat=ExportPoint(r.Boat),turn=ExportRotation(r.BoatRotation),tug=ExportPoint(r.Tug),yaw=ExportRotation(r.TugRotation),
        eye=ExportPoint(r.Eye),focus=ExportPoint(r.Focus),fade=r.Fade,wash=r.Wash,wake=r.Wake,
        rope=Enumerable.Range(0,17).Select(j=>ExportPoint(r.Hawser(j/16f)))};
}).ToArray();
Console.WriteLine($"{tug.Faces.Values.Sum(v=>v.Count)/3} tug triangles, {shots.Length} recovery poses");
if(args.Length==1) File.WriteAllText(args[0],JsonSerializer.Serialize(new {
    ink=tug.LiveryUV.Select(q=>new[]{q.X,q.Y}),
    mesh=tug.Faces.ToDictionary(p=>p.Key,p=>p.Value.Select(ExportPoint)),
    normals=tug.Normals.ToDictionary(p=>p.Key,p=>p.Value.Select(ExportPoint)),shots}));
