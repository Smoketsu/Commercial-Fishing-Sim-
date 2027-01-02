using System;
using System.Linq;
using System.Numerics;
using Minnow.Editor;

// Gull Inlet's land, whose textures InletArt.Ground.cs shares out.
static class LandChecks
{
    public static void Check(InletArt.Part part)
    {
        if(part.Soil.Count!=part.Paint.Count)throw new Exception(part.Name+": a triangle without its kind of ground");
        bool land=part.Soil.Any(s=>s!=InletArt.Soil.Plain); // True when some of it is textured.
        if(part.Name=="Western ranges • mainland" && !Enum.GetValues<InletArt.Soil>().All(part.Soil.Contains))throw new Exception("Mainland lacks a kind of ground");
        if(!land)return;
        var (normals,shares)=InletArt.Dress(part);
        for(int i=0;i<normals.Length;i++)
        {
            int t=i-i%3;                                    // This triangle's first corner.
            var face=Vector3.Cross(part.Points[t+1]-part.Points[t],part.Points[t+2]-part.Points[t]); // The way it looks.
            if(!(Math.Abs(normals[i].Length()-1)<1e-3f) || !(Vector3.Dot(normals[i],face)>0))throw new Exception(part.Name+": bad shading direction");
            var s=shares[i];
            if(!(Math.Min(s.X,Math.Min(s.Y,s.Z))>=0 && Math.Max(s.X,Math.Max(s.Y,s.Z))<=1))throw new Exception(part.Name+": share out of range "+s);
            if(part.Soil[i/3]==InletArt.Soil.Plain && s!=default)throw new Exception(part.Name+": textures on painted triangle");
        }
        Console.WriteLine($"Land | {part.Name} | {part.Soil.Count(s=>s!=InletArt.Soil.Plain)} of {part.Soil.Count} triangles textured");
    }
}
