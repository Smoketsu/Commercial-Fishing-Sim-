using System;
using Minnow.Heron;
using System.IO;
using System.IO.Compression;
using System.Collections.Generic;

static class Check
{
    public static void All()
    {
        var test=new HeronTests();
        foreach(Action scenario in new Action[]{test.Trip,test.Service,test.Storm,test.Crew,test.SixMuster,test.SixDelayed,test.Shove,Bundle}){
            scenario();Console.WriteLine("PASS "+scenario.Method.Name);
        }
    }
    static void Bundle()
    {
        using var resource=typeof(Check).Assembly.GetManifestResourceStream("mesh");
        using var stream=new GZipStream(resource,CompressionMode.Decompress);
        using var reader=new BinaryReader(stream);
        if(reader.ReadUInt32()!=0x314D3342)throw new InvalidDataException();
        var names=new HashSet<string>();
        for(int n=reader.ReadByte();n>0;n=reader.ReadByte()){
            var name=System.Text.Encoding.ASCII.GetString(reader.ReadBytes(n));
            reader.ReadBytes(12);int count=reader.ReadInt32();
            if(count%3!=0||count<=0||!names.Add(name)||reader.ReadBytes(count*18).Length!=count*18)
                throw new InvalidDataException(name);
        }
        foreach(string id in new[]{"01_Hull","drum","wing","shoal","crewPlan","boxP0","boxP1","boxP2","boxP3",
            "swing","camLever","warning","toggle","arm","palm","link","Steel_Hold","Mist_Hold","crank","brake","grip",
            "skid0","skid1","light0","light1","light2","slot0","slot1","gate0","gate1",
            "Steel_Roll00","Steel_Roll01","Steel_Roll02","Steel_Roll10","Steel_Roll11","Steel_Roll12"})
            if(!names.Contains(id))throw new InvalidDataException(id);
    }
}
