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
        var names=new HashSet<string>();int vertexCount=0;
        var groups=new List<(string name,int count)>();
        byte[] diesel=null;
        for(int n=reader.ReadByte();n>0;n=reader.ReadByte()){
            var name=System.Text.Encoding.ASCII.GetString(reader.ReadBytes(n));
            reader.ReadBytes(12);int count=reader.ReadInt32();vertexCount+=count;
            if(count<=0||count>1000000)throw new InvalidDataException(name);
            var data=reader.ReadBytes(count*18);
            groups.Add((name,count));
            if(name=="Diesel_services")diesel=data;
            if(count%3!=0||!names.Add(name)||data.Length!=count*18)
                throw new InvalidDataException(name);
        }
        if(reader.ReadUInt32()!=0x32335655)throw new InvalidDataException("Expected UV32");
        int bytes=reader.ReadInt32();
        if(bytes<=0||bytes>24000000||reader.ReadBytes(bytes).Length!=bytes)throw new InvalidDataException("Atlas");
        int processed=0;
        foreach(var (name,count) in groups){
            var uv=reader.ReadBytes(4*count);
            if(uv.Length!=4*count)throw new InvalidDataException("UV length");
            processed+=count;
            float U(int i)=>BitConverter.ToUInt16(uv,4*i)/65535f;
            float V(int i)=>BitConverter.ToUInt16(uv,4*i+2)/65535f;
            if(name=="05_Helm"||name=="Navigation"){
                bool dial=name=="05_Helm";
                int lit=0;
                for(int i=0;i<count;i+=3)
                    if(HeronOptics.Backlit(dial,(U(i)+U(i+1)+U(i+2))/3,(V(i)+V(i+1)+V(i+2))/3))lit++;
                if(lit!=(dial?120:4))throw new InvalidDataException($"{name} lit triangles: {lit}");
            }
            if(name=="Diesel_services"){
                // Facing starboard, screen right is decreasing vessel Z. Check both
                // triangles on the lift plate, auxiliary legend and panel independently.
                foreach(int face in new[]{5004,5006,7100}){
                    int start=face*3;
                    for(int i=start;i<start+6;i++){
                        float x=BitConverter.ToSingle(diesel,18*i);
                        if(Math.Abs(x-(face==7100 ? .921f:face==5004?1.869f:1.876f))>.001f)
                            throw new InvalidDataException("Changed label topology");
                        for(int j=start;j<i;j++){
                            float dz=BitConverter.ToSingle(diesel,18*i+8)-BitConverter.ToSingle(diesel,18*j+8);
                            if(Math.Abs(dz)>.001f && dz*(U(i)-U(j))>=0)
                                throw new InvalidDataException("Mirrored starboard label "+face);
                        }
                    }
                }
            }
        }
        if(processed!=vertexCount||stream.ReadByte()!=-1)throw new InvalidDataException("UV count");
        foreach(string id in new[]{"Handling_rig","Guardrails","Winch_HPU","Navigation","Wheelhouse_glazing","Diesel_services","01_Hull","drum","wing","shoal","crewPlan","boxP0","boxP1","boxP2","boxP3",
            "swing","camLever","warning","toggle","arm","palm","link","Steel_Hold","Mist_Hold","crank","brake","grip",
            "skid0","skid1","light0","light1","light2","slot0","slot1","gate0","gate1",
            "Steel_Roll00","Steel_Roll01","Steel_Roll02","Steel_Roll10","Steel_Roll11","Steel_Roll12"})
            if(!names.Contains(id))throw new InvalidDataException(id);
    }
}
