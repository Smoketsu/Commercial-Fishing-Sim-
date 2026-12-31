using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Numerics;
using Minnow;
using Minnow.Editor;

static class CanopyChecks
{
    public static int[] Check(InletArt art,InletArt far)
    {
        if(!art.Forest.SequenceEqual(far.Forest) || art.Forest.Select(t=>t.model).Distinct().Count()!=8 ||
            art.Forest.Any(t=>!float.IsFinite(t.root.LengthSquared()+t.yaw+t.height) || t.height<=0 || t.model<0 || t.model>7))
            throw new Exception("Forest distribution");
        string bank=Path.Combine(AppContext.BaseDirectory,"../../../../../Assets/Minnow/Art/InletTrees.bytes");
        using var data=new GZipStream(File.OpenRead(bank),CompressionMode.Decompress);
        using var reader=new BinaryReader(data);
        var triangles=new int[16];
        var leaves=new Vector3[16][]; // Points of each tree model, as shares of the tree's height.
        for(int mesh=0;mesh<16;mesh++)
        {
            int n=reader.ReadInt32(),count=reader.ReadInt32();
            if(n<=0 || n>65535 || count<=0 || count%3!=0 || (mesh%2==1 && count!=12))
                throw new Exception("Tree topology");
            triangles[mesh]=count/3;
            leaves[mesh]=new Vector3[n];
            for(int vertex=0;vertex<n;vertex++)
            {
                Vector3 Read()=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
                var p=leaves[mesh][vertex]=Read();var normal=Read();
                float u=reader.ReadSingle(),v=reader.ReadSingle();
                if(!float.IsFinite(p.LengthSquared()+normal.LengthSquared()+u+v) ||
                    Math.Abs(normal.Length()-1)>.002f || p.Y<-.07f || p.Y>1.04f ||
                    u<0 || v<0 || u>1 || v>1 || (v>.5f)!=(mesh%2==1))throw new Exception("Tree vertex or UV");
            }
            for(int i=0;i<count;i++)if(reader.ReadUInt16()>=n)throw new Exception("Tree index");
        }
        if(data.ReadByte()!=-1)throw new Exception("Trailing tree data");
        for(int model=0;model<8;model++)
            if(leaves[2*model].Max(p=>new Vector2(p.X,p.Z).Length())>InletArt.Reach[model])throw new Exception("Tree model "+model+" is wider than InletArt.Reach");
        // No leaf inside the walls of a village house. The house models are 9 deep along x and 8 wide.
        var village=art.Parts.Single(p=>p.Name=="Village houses");
        if(village.Models.Count<30)throw new Exception("Village houses are missing");
        foreach(var house in village.Models)
        {
            var at=village.Origin+house.At;var turn=Quaternion.CreateFromAxisAngle(Vector3.UnitY,-house.Yaw*MathF.PI/180);
            foreach(var tree in art.Forest.FindAll(t=>Vector3.Distance(t.root,at)<30).ToArray()) // An array: .NET 8 crashed going through the list here.
            {
                var facing=Quaternion.CreateFromAxisAngle(Vector3.UnitY,tree.yaw);
                foreach(var leaf in leaves[2*tree.model])
                {
                    var p=Vector3.Transform(tree.root+tree.height*Vector3.Transform(leaf,facing)-at,turn); // In the house's own axes.
                    if(Math.Abs(p.X)<4.5f*house.Size.X && Math.Abs(p.Z)<4*house.Size.Z)throw new Exception("A tree at "+tree.root+" grows into the house at "+at);
                }
            }
        }

        var start=InletSun.Direction(0);
        var prev=start;
        for(int i=1;i<=Harbor.DayTicks;i++)
        {
            var sun=InletSun.Direction(i*Motor.Dt);
            if(!float.IsFinite(sun.LengthSquared()) || Math.Abs(sun.Length()-1)>.00001f ||
                sun.Y<.1f || sun.Z>.0001f || Vector3.Distance(sun,prev)>.0001f ||
                Math.Abs(sun.Y-InletSun.Direction(InletSun.Span-i*Motor.Dt).Y)>.00001f)
                throw new Exception("Solar path at tick "+i);
            prev=sun;
        }
        if(start.X<.99f || prev.X>-.99f || InletSun.Direction(InletSun.Span/2).Y<.79f ||
            InletSun.Direction(-1)!=start || InletSun.Direction(InletSun.Span+10)!=prev)
            throw new Exception("Solar boundaries");
        Console.WriteLine($"Canopy | {art.Forest.Count} roots | {triangles.Sum()} source triangles | {Harbor.DayTicks} solar steps");
        return triangles;
    }
}
