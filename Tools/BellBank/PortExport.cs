using System;
using System.Linq;
using System.IO;
using System.Text.Json;
using Minnow;
using static Minnow.BellWater;
using V=System.Numerics.Vector3;
partial class Bench
{
    static void Port(string file=null)
    {
        V[] original=(V[])Land[0].Clone(),cap=BellPort.DryCap();
        Check(original.SequenceEqual(Land[0])&&cap.Length==original.Length,"original shoreline modified");
        for(int i=0;i<cap.Length;i++)
        {
            if(i<9||i>13)Check(cap[i]==original[i],"unexpected cap change");
            else Check(Gap(cap[i],original)<-.1f,"cap must recede inland");
            if(i>=8&&i<=13)for(int j=0;j<=100;j++)
                Check(Gap(V.Lerp(cap[i],cap[i+1],j*.01f),original)<=.001f,"cap over water");
        }
        var batches=new BellPort().Faces;
        var again=new BellPort().Faces;
        int count=0;
        foreach(var pair in batches)
        {
            var pts=pair.Value;
            Check(pts.SequenceEqual(again[pair.Key]),"port seed");
            Check(pts.Count%3==0 && pts.Count<65536,"16 bit mesh");
            for(int j=0;j<pts.Count;j+=3)
            {
                var a=pts[j];var b=pts[j+1];var c=pts[j+2];
                Check(V.Cross(b-a,c-a).LengthSquared()>1e-10f,"invalid facet "+pair.Key+" "+a);
                V normal=V.Cross(b-a,c-a);
                var u=BellFinish.Project(a,normal,pair.Key);
                var v=BellFinish.Project(b,normal,pair.Key)-u;
                var w=BellFinish.Project(c,normal,pair.Key)-u;
                Check(MathF.Abs(v.X*w.Y-v.Y*w.X)>1e-12f,"UV collapse "+a);
                count++;
            }
            foreach(var p in pts)
            {
                if(p.X<=3.01f)continue;
                Check((p.Z<283||p.Z>317||p.X<=208.45f) && Land.Where((_,i)=>i==0||i>2).Any(poly=>Gap(P(p.X,p.Z),poly)<=.001f),"water intrusion "+p);
                Check(p.X<197||p.Z<304.8f||p.Z>307.2f||p.Y>=2.2f,"cart lane "+p);
            }
        }
        Check(batches.Count<=32&&count<60000,"port budget");
        Check(batches["292E33"].Any(p=>p.Y>=36&&p.X>=152&&p.X<=156),"stack");
        // First opaque port surface on each nominal sightline. This isolates port
        // occlusion from the wheelhouse, atmospheric visibility and the live camera.
        string First(V eye,V target)
        {
            float distance=float.PositiveInfinity;
            V ray=V.Normalize(target-eye);
            string paint="";
            foreach(var batch in batches)
            {
                var f=batch.Value;
                for(int j=0;j<f.Count;j+=3)
                {
                    var ab=f[j+1]-f[j];var ac=f[j+2]-f[j];
                    V p=V.Cross(ray,ac),offset=eye-f[j],q=V.Cross(offset,ab);
                    float det=V.Dot(ab,p);
                    if(Math.Abs(det)<1e-7f)continue;
                    float u=V.Dot(offset,p)/det,v=V.Dot(ray,q)/det,d=V.Dot(ac,q)/det;
                    if(u<0||v<0||u+v>1||d<=0||d>=distance)continue;
                    paint=batch.Key;distance=d;
                }
            }
            return paint;
        }
        foreach(float h in new[]{2.1f,2.4f,2.7f})
        {
            V far=new V(393.43f,h,300);
            // Sample two metres of each stripe. The access ladder crosses the centre.
            foreach(float band in new[]{29.2f,33.2f})
            {
                var stripe=Enumerable.Range(-4,9).Select(j=>First(far,new V(154,band,315+j*.25f))).ToArray();
                Check(stripe.Count(c=>c=="E4E3CE")>=6&&stripe.All(c=>c=="E4E3CE"||c=="96A1A1"),"stack occlusion");
            }
            var gable=Enumerable.Range(-4,9).Select(j=>First(new V(273.43f,h,300),new V(190,9.41f,293+j*.25f)));
            Check(gable.All(c=>c=="A13B2B"||c=="802E24"),"gable occlusion");
        }
        Console.WriteLine("PASS clear port geometry to both bands at 171 m and red gable at 51 m, 3 eye heights");
        Console.WriteLine($"PASS Bell Quay: {count} triangles, {batches.Count} batches, repeatable, UV areas, cap, land vertices, ice lane and buyer separation");
        if(file!=null)File.WriteAllText(file,JsonSerializer.Serialize(batches.ToDictionary(k=>k.Key,k=>k.Value.Select(v=>new[]{v.X,v.Z,v.Y}))));
    }
}
