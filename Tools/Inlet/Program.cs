using Minnow;
using Minnow.Editor;
using System;
using System.IO;
using System.Linq;
using System.Numerics;
using System.Text.Json;
var art=new InletArt();
Console.WriteLine($"{art.Parts.Count} parts, {art.Parts.Sum(p=>p.Paint.Count)} triangles");
foreach(var part in art.Parts)
{
    LandChecks.Check(part);
    if(part.Points.Count!=3*part.Paint.Count || !part.Points.All(p=>float.IsFinite(p.LengthSquared())))throw new Exception(part.Name);
    // Otherwise a model and the simple shapes it replaces are drawn in the same place. A bird's simple wings are parts of their own.
    bool wing=part.Motion==InletMotion.Wing && art.Parts[part.Parent].Models.Count>0;
    if((part.Models.Count>0 || wing) && !part.Replaced)throw new Exception(part.Name+" would show twice");
}
var motion=new InletMotionSet();
for(int seed=0;seed<200;seed++)
{
    var test=new InletFrame{AtSea=true,Seed=seed,Time=56};
    var pass=Inlet.Schedule(test);
    if(pass.Kind==Crossing.Porpoises && pass.North==82 && pass.Age<15){Console.WriteLine($"Seed {seed} start {pass.Start}");break;}
}
if(args.Length==0){Bench.Run(art);return;}
var folder=args[0];
Directory.CreateDirectory(folder);
if(args.Contains("--air"))AirReview.Export(folder,art);
using(var trees=new BinaryWriter(File.Create(Path.Combine(folder,"forest.bin"))))
foreach(var tree in art.Forest)
{
    trees.Write(tree.root.X);trees.Write(tree.root.Y);trees.Write(tree.root.Z);
    trees.Write(tree.height);trees.Write(tree.yaw);trees.Write((float)tree.model);
}
using(var daylight=new BinaryWriter(File.Create(Path.Combine(folder,"sun.bin"))))
for(int second=0;second<=InletSun.Span;second++)
{
    var dir=InletSun.Direction(second);
    daylight.Write(dir.X);daylight.Write(dir.Y);daylight.Write(dir.Z);
}
using var file=new BinaryWriter(File.Create(Path.Combine(folder,"scene.bin")));
var parts=art.Parts;
file.Write(parts.Count);
foreach(var part in parts)
{
    file.Write(part.Points.Count);
    for(int i=0;i<part.Points.Count;i++)
    {
        var v=part.Points[i];
        file.Write(v.X);file.Write(v.Y);file.Write(v.Z);file.Write(part.Paint[i/3]);
    }
}
// Optional near/far table for the moving helm inspection. Keep the original binary format.
if(args.Contains("--lod"))
{
    var reduced=new InletArt(true);
    using var stream=new BinaryWriter(File.Create(Path.Combine(folder,"detail.bin")));
    stream.Write(parts.Count);
    for(int i=0;i<parts.Count;i++)
    {
        var p=parts[i];
        stream.Write(p.Parent);stream.Write(p.Range);
        var far=i<reduced.Parts.Count?reduced.Parts[i]:null;
        if(far==null || far.Points.Count>=p.Points.Count){stream.Write(0);continue;}
        stream.Write(far.Points.Count);
        for(int j=0;j<far.Points.Count;j++)
        {
            var v=far.Points[j];
            stream.Write(v.X);stream.Write(v.Y);stream.Write(v.Z);stream.Write(far.Paint[j/3]);
        }
    }
}
var frames=new Matrix4x4[parts.Count];
var visible=new bool[parts.Count];
for(int j=0;j<76*24;j++)
{
    float t=j/24f;
    float time=t<13?0:t<30?t-13:t<38?t+9:t<43?t+10:t<54?t+23:t<60?t-49:1100+t;
    var f=new InletFrame{Shift=t,AtSea=t>=13,Buyer=true,Wind=1,Time=time,Seed=8,
        Preview=t>=54 && t<60?Crossing.Whale:Crossing.None,Hull=new Vector3(0,0,t<13?-96:t<30?-96+5.65f*(t-13):t<38?-6:t<60?42:-96)};
    if(args.Length>1 && args[1]=="--village")
    {
        f.Time=t>=38?1150:0;
        f.AtSea=false;f.Hull=Harbor.Berth;
        f.Shift=t+3*13.4f-13;
    }
    motion.Sample(f);
    for(int i=0;i<parts.Count;i++)
    {
        var part=parts[i];
        var p=motion.Pose(part.Motion,part.Id,part.Origin,f);
        if(p.Water>=0)p.Position.Y+=.033f*MathF.Sin(t*2+p.Position.Z*.43f);
        var m=Matrix4x4.CreateScale(p.Scale)*Matrix4x4.CreateFromQuaternion(p.Rotation)*Matrix4x4.CreateTranslation(p.Position);
        int parent=part.Parent;
        visible[i]=p.Visible && (parent<0 || visible[parent]);
        frames[i]=parent<0?m:m*frames[parent];
        if(!visible[i])frames[i]=Matrix4x4.CreateTranslation(0,-500,0);
        m=frames[i];
        foreach(float x in new[]{m.M11,m.M12,m.M13,m.M14,m.M21,m.M22,m.M23,m.M24,m.M31,m.M32,m.M33,m.M34,m.M41,m.M42,m.M43,m.M44})file.Write(x);
    }
}
