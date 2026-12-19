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
        for(int mesh=0;mesh<16;mesh++)
        {
            int n=reader.ReadInt32(),count=reader.ReadInt32();
            if(n<=0 || n>65535 || count<=0 || count%3!=0 || (mesh%2==1 && count!=12))
                throw new Exception("Tree topology");
            triangles[mesh]=count/3;
            for(int vertex=0;vertex<n;vertex++)
            {
                Vector3 Read()=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
                var p=Read();var normal=Read();
                float u=reader.ReadSingle(),v=reader.ReadSingle();
                if(!float.IsFinite(p.LengthSquared()+normal.LengthSquared()+u+v) ||
                    Math.Abs(normal.Length()-1)>.002f || p.Y<-.07f || p.Y>1.04f ||
                    u<0 || v<0 || u>1 || v>1 || (v>.5f)!=(mesh%2==1))throw new Exception("Tree vertex or UV");
            }
            for(int i=0;i<count;i++)if(reader.ReadUInt16()>=n)throw new Exception("Tree index");
        }
        if(data.ReadByte()!=-1)throw new Exception("Trailing tree data");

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
