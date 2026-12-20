using System;
using System.Linq;
using System.IO;
using System.Text.Json;
using Minnow;
using V=System.Numerics.Vector3;
using static Minnow.BellWater;
partial class Bench
{
    static void Air(string folder=null)
    {
        var flock=new V[BellAir.Birds*BellAir.GullVertices];
        var start=new V[flock.Length];
        var rig=new BellShift.Piece[BellShift.Limit];
        var bounds=new System.Collections.Generic.List<V>();
        foreach(var face in new BellPort().Faces.Values)
        for(int j=0;j<face.Count;j+=3)
        {
            var min=V.Min(face[j],V.Min(face[j+1],face[j+2]));
            var max=V.Max(face[j],V.Max(face[j+1],face[j+2]));
            if(max.Y>4 && max.X>188){bounds.Add((max+min)/2);bounds.Add((max-min)/2);}
        }
        var boxes=bounds.ToArray();
        float gap=999;
        void Measure(V bird,V center,V half)
        {
            // Conservative sphere enclosing wings, against each triangle or part box.
            float d=V.Max(V.Abs(bird-center)-half,V.Zero).Length();
            gap=Math.Min(gap,d-1);
        }
        var hull=BellPort.Tender().Faces;
        var radius=hull.Values.SelectMany(p=>p).Max(p=>MathF.Sqrt(p.X*p.X+p.Z*p.Z));
        float sea=999,tracks=999,minBird=999,stack=999;
        using var writer=folder==null?null:new BinaryWriter(File.Create(Path.Combine(folder,"air.bin")));
        void Write(V v){writer.Write(v.X);writer.Write(v.Y);writer.Write(v.Z);}
        for(int i=0;i<=4200;i++)
        {
            float t=i*.04f;
            for(int boat=0;boat<2;boat++)
            {
                V q=BellAir.Boat(boat,t,out V course),p=P(q.X,q.Z);
                sea=Math.Min(sea,Map.Clearance(p)-radius);
                foreach(var path in Routes)for(int j=1;j<path.Length;j++)
                    tracks=Math.Min(tracks,Edge(p,path[j-1],path[j])-radius);
                Check(Math.Abs(course.Length()-1)<.0001f&&V.Dot(BellAir.Boat(boat,t+.01f,out _)-q,course)>0,"traffic course");
                if(writer!=null&&i%2==0&&i<600){Write(q);Write(course);}
            }
            if(i>600)continue;
            int count=BellShift.Sample(t,rig);
            for(int k=0;k<BellAir.Birds;k++)
            {
                V b=BellAir.Bird(k,t,flock,k*BellAir.GullVertices);
                for(int j=0;j<BellAir.GullVertices;j++)
                    Check(V.Distance(b,flock[k*BellAir.GullVertices+j])<1,"bird bound");
                for(int j=0;j<boxes.Length;j+=2)Measure(b,boxes[j],boxes[j+1]);
                for(int j=0;j<count;j++)
                {
                    var part=rig[j];
                    Measure(b,part.Center,(V.Abs(part.Right)+V.Abs(part.Up)+V.Abs(part.Forward))*.5f);
                }
                minBird=Math.Min(minBird,b.Y);
                stack=Math.Min(stack,MathF.Sqrt((b.X-154)*(b.X-154)+(b.Z-315)*(b.Z-315)));
                Check(b.X>190&&b.Y>6.9f,"resident gull");
            }
            if(i==0)Array.Copy(flock,start,flock.Length);
            if(writer!=null&&i%2==0&&i<600)foreach(var p in flock)Write(p);
        }
        for(int i=0;i<flock.Length;i++)Check(V.Distance(start[i],flock[i])<.002f,"flight seam");
        Console.WriteLine($"Traffic hull allowance {radius:F2} m, minimum water clearance {sea:F2} m, course gap {tracks:F2} m, minimum bird center {minBird:F2} m, stack gap {stack:F2} m");
        Console.WriteLine($"Quay and shift to wing envelope gap {gap:F2} m");
        Check(gap>.2f,"resident bird over waterfront");
        Check(sea>18&&tracks>30,"traffic clearances");
        Check(BellAir.Contact(35,1)>.6&&BellAir.Contact(171,1)<.22&&BellAir.Contact(171,0)>.8,"fog envelope");
        if(folder!=null)
        {
            BakeStratus(folder);
            File.WriteAllBytes(Path.Combine(folder,"air.r8"),InletAir.Density());
            File.WriteAllText(Path.Combine(folder,"tender.json"),JsonSerializer.Serialize(hull.ToDictionary(k=>k.Key,k=>k.Value.Select(v=>new[]{v.X,v.Y,v.Z}))));
        }
        Console.WriteLine("PASS 4201 traffic samples per lane, 601 flight samples per bird, optical envelope");
    }
}
