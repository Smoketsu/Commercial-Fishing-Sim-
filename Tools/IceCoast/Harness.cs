// Runs IceArt against the real chart, measures every limit in the request, and writes its triangles and maps as plain data.
using System;using System.Collections.Generic;using System.IO;using System.Linq;
using Minnow;using V=System.Numerics.Vector3;using UV=System.Numerics.Vector2;
static class Harness
{
    static int Main(string[] a)
    {
        string dir=a[0];var bad=new List<string>();var land=IceStrait.Land;var clock=System.Diagnostics.Stopwatch.StartNew();
        var art=new IceArt();Console.WriteLine($"build {clock.ElapsedMilliseconds} ms, unoptimised");
        var parts=art.Pieces;
        bool same=parts.SelectMany(q=>q.Points).SequenceEqual(new IceArt().Pieces.SelectMany(q=>q.Points));Console.WriteLine("two runs identical: "+same);if(!same)bad.Add("not repeatable");
        // The rest of the coast, when the file has the constructor IceArt(bool far). It is counted apart and drawn with the harbor.
        var maker=typeof(IceArt).GetConstructor(new[]{typeof(bool)});var away=maker==null?new List<IceArt.Piece>():((IceArt)maker.Invoke(new object[]{true})).Pieces.ToList();
        int distant=away.Sum(q=>q.Points.Count)/3;if(maker!=null){Console.WriteLine($"far coast: {distant} triangles (limit 120000), highest {away.SelectMany(q=>q.Points).Max(p=>p.Y):0} m");if(distant>120000)bad.Add("far coast over 120,000 triangles");if(away.SelectMany(q=>q.Points).Max(p=>p.Y)>200)bad.Add("far coast has spikes");
            foreach(var g in away.GroupBy(q=>q.Surface))Console.WriteLine($"  far {g.Key}: {g.Sum(q=>q.Points.Count)/3}");}
        int tris=0,thin=0,flip=0;
        // Worst place outside the outlines: 0 low rock (-1..12 m), 1 low and beside the pier or quay, 2 above 12 m. And counts per surface.
        var worst=new (float g,V at,string s)[3];var over=new Dictionary<string,int>();
        var cuts=new Dictionary<float,List<(V a,V b)>>{[0]=new List<(V,V)>(),[-1]=new List<(V,V)>()};
        var roof=new Dictionary<(int,int),float>(); // Highest surface below 3 m over the pier, half-metre cells.
        var all=new List<(V,V,V)>();
        foreach(var q in parts.Concat(away))
        {
            if(q.Points.Count%3!=0||q.Normals.Count!=0&&(q.Normals.Count!=q.Points.Count||q.Uv.Count!=q.Points.Count)){bad.Add("list lengths in "+q.Surface);continue;}
            for(int i=0;i<q.Points.Count;i+=3)
            {
                tris++;V x=q.Points[i],y=q.Points[i+1],z=q.Points[i+2],c=V.Cross(y-x,z-x);
                if(!float.IsFinite(c.LengthSquared())){bad.Add("not finite in "+q.Surface);break;}
                if(c.Length()<1e-5f)thin++;else if(q.Normals.Count>0&&V.Dot(c,q.Normals[i]+q.Normals[i+1]+q.Normals[i+2])<0)flip++;
                all.Add((x,y,z));
                int n=(int)Math.Clamp(MathF.Ceiling(MathF.Max(V.Distance(x,y),MathF.Max(V.Distance(y,z),V.Distance(z,x)))/2),1,40);
                for(int j=0;j<=n;j++)for(int k=0;k+j<=n;k++)
                {
                    V p=x+(y-x)*((float)j/n)+(z-x)*((float)k/n);if(p.Y<-1)continue;
                    float g=land.Min(l=>BellWater.Gap(new V(p.X,0,p.Z),l));if(g<=.02f)continue;
                    float built=MathF.Min(BellWater.Gap(new V(p.X,0,p.Z),land[3]),BellWater.Gap(new V(p.X,0,p.Z),land[4]));
                    int kind=p.Y>12?2:built<=3.05f?1:0;
                    if(g>worst[kind].g)worst[kind]=(g,IceStrait.EN(p)+new V(0,p.Y,0),q.Surface);
                    if(g>(kind==2?1.5f:kind==1?.6f:.05f)){string key=q.Surface+(kind==2?" above 12 m":kind==1?" by the pier or quay":" low, open water");over.TryGetValue(key,out int m);over[key]=m+1;}
                }
                foreach(float h in cuts.Keys)
                {
                    var cut=new List<V>();
                    foreach(var (s,e) in new[]{(x,y),(y,z),(z,x)})if((s.Y<h)!=(e.Y<h))cut.Add(V.Lerp(s,e,(s.Y-h)/(s.Y-e.Y)));
                    if(cut.Count==2)cuts[h].Add((cut[0],cut[1]));
                }
                V A=IceStrait.EN(x),B=IceStrait.EN(y),C=IceStrait.EN(z);
                float d=(B.X-A.X)*(C.Z-A.Z)-(C.X-A.X)*(B.Z-A.Z);if(MathF.Abs(d)<1e-7f)continue;
                for(int u=Math.Max(0,(int)MathF.Floor((MathF.Min(A.X,MathF.Min(B.X,C.X))-130)*2));u<=Math.Min(167,(int)((MathF.Max(A.X,MathF.Max(B.X,C.X))-130)*2));u++)
                for(int v=Math.Max(0,(int)MathF.Floor((MathF.Min(A.Z,MathF.Min(B.Z,C.Z))-283)*2));v<=Math.Min(67,(int)((MathF.Max(A.Z,MathF.Max(B.Z,C.Z))-283)*2));v++)
                {
                    float px=130.25f+u*.5f,pz=283.25f+v*.5f,s=((px-A.X)*(C.Z-A.Z)-(C.X-A.X)*(pz-A.Z))/d,t=((B.X-A.X)*(pz-A.Z)-(px-A.X)*(B.Z-A.Z))/d;
                    if(s<0||t<0||s+t>1)continue;float h=x.Y+(y.Y-x.Y)*s+(z.Y-x.Y)*t;
                    if(h<3&&(!roof.TryGetValue((u,v),out float old)||h>old))roof[(u,v)]=h;
                }
            }
        }
        var names=parts.Select(q=>q.Surface).Distinct().ToList();
        tris-=distant;parts=parts.Concat(away).ToList();names=parts.Select(q=>q.Surface).Distinct().ToList();
        Console.WriteLine($"triangles {tris} (limit 200000), pieces {parts.Count}, zero-area {thin}, normals against winding {flip}, surfaces used {names.Count}, listed {IceArt.Surfaces.Length} (limit 18)");
        foreach(var g in art.Pieces.GroupBy(q=>q.Surface))Console.WriteLine($"  {g.Key}: {g.Sum(q=>q.Points.Count)/3}");
        if(tris>200000)bad.Add("over 200,000 triangles");if(IceArt.Surfaces.Length>18)bad.Add("over 18 surfaces");if(flip>0)bad.Add("normals against winding");
        string[] what={"between -1 and 12 m, over open water (limit 0)","between -1 and 12 m, within 3 m of pier or quay (limit 0.6, chain 3)","above 12 m (limit 1.5)"};
        for(int i=0;i<3;i++)Console.WriteLine($"farthest outside the outlines {what[i]}: {worst[i].g:0.00} m at chart {worst[i].at.X:0.0},{worst[i].at.Z:0.0} height {worst[i].at.Y:0.0}, {worst[i].s}");
        foreach(var o in over){Console.WriteLine($"  past its limit: {o.Key}, {o.Value} sample points");if(!o.Key.EndsWith("quay"))bad.Add("outside the outline: "+o.Key);}
        // The shore that must exist: Land[0], north 180..720 under 320 east, and the cove point.
        foreach(var cut in cuts)
        {
            int count=0,miss=0;float far=0;V at=default;foreach(var l in maker==null?land.Take(1):land.Take(3))
            for(int i=0;i<l.Length;i++)
            {
                V s=l[i],e=l[(i+1)%l.Length];int n=(int)(V.Distance(s,e)/4)+1;
                for(int k=0;k<n;k++)
                {
                    V p=V.Lerp(s,e,(float)k/n),c=IceStrait.EN(p);
                    if(maker!=null){if(c.X<2||c.Z<2||c.X>1998||c.Z>1498)continue;}else if(!(c.Z>=190&&c.Z<=710&&c.X<310&&c.X>1||c.X>1045&&c.X<1100&&c.Z>70))continue;
                    if(land.Any(o=>o!=l&&BellWater.Gap(p,o)<(Array.IndexOf(land,o)<3?.5f:2)))continue; // Beside the pier, or a border between two outlines, which is no shore.
                    float g=cut.Value.Count==0?999:cut.Value.Min(w=>BellWater.Edge(p,new V(w.a.X,0,w.a.Z),new V(w.b.X,0,w.b.Z)));
                    count++;if(g>4)miss++;if(g>far){far=g;at=c;}
                }
            }
            Console.WriteLine($"shore at {cut.Key} m: {miss} of {count} chart points have no drawn surface within 4 m, largest gap {far:0.0} m at chart {at.X:0},{at.Z:0}");
            if(miss>0)bad.Add($"shore missing at {cut.Key} m");
        }
        int cells=168*68,flat=roof.Count(r=>MathF.Abs(r.Value-.65f)<.04f),up=roof.Count(r=>r.Value>=.69f);
        int lane=0,clear=0;foreach(var r in roof)if(r.Key.Item2>=12&&r.Key.Item2<56){lane++;if(MathF.Abs(r.Value-.65f)<.04f)clear++;}
        Console.WriteLine($"pier deck: {100f*flat/cells:0}% of it is at 0.65 m, {100f*up/cells:0}% has something on it, {100f*(cells-roof.Count)/cells:0}% has no surface; middle 22 m of its width {100f*clear/Math.Max(1,lane):0}% clear");
        float top=art.Pieces.SelectMany(q=>q.Points).Max(p=>p.Y);Console.WriteLine($"highest point {top:0} m (90 to 170 wanted)");if(top<90||top>170)bad.Add("highest point out of range");
        foreach(var mesh in new[]{("harbor",art.Pieces.Select(q=>(q.Surface,q.Points))),("far",away.Select(q=>(q.Surface,q.Points)))})
        {
            var under=new List<(float a,V c,string s,float y)>();
            foreach(var q in mesh.Item2)if(q.Item1=="Snow"||q.Item1=="Shale"||q.Item1=="Gneiss")for(int i=0;i<q.Item2.Count;i+=3)
            {var x=V.Cross(q.Item2[i+1]-q.Item2[i],q.Item2[i+2]-q.Item2[i]);float s=x.Length()/2;if(s>.4f&&x.Y/(2*s)<-.03f)under.Add((s,(q.Item2[i]+q.Item2[i+1]+q.Item2[i+2])/3,q.Item1,x.Y/(2*s)));}
            Console.WriteLine($"overhang, {mesh.Item1}: {under.Count} rock or snow triangles face down, {under.Sum(u=>u.a):0} m2");
            foreach(var u in under.OrderByDescending(u=>u.a).Take(14))Console.WriteLine($"    {u.a:0.0} m2 {u.s} at chart {u.c.X+225:0},{u.c.Z+396:0} height {u.c.Y:0}, up {u.y:0.00}");
        }
        // Icicle tips by the pier and quay: pointed ice triangles whose lowest corner hangs under a deck edge. Four per icicle.
        int tips=0;float longTip=0;foreach(var q in art.Pieces)if(q.Surface=="BlueIce")for(int i=0;i<q.Points.Count;i+=3)
        {
            var c=new[]{q.Points[i],q.Points[i+1],q.Points[i+2]}.OrderBy(v=>v.Y).ToArray();float e=c[0].X+225,n=c[0].Z+396;
            if(e<125||e>240||n<270||n>362||c[0].Y>1.1f||c[0].Y<-.6f)continue;
            if(MathF.Abs(c[1].Y-c[2].Y)<.002f&&c[1].Y-c[0].Y>.03f&&V.Distance(c[1],c[2])<.12f){tips++;longTip=MathF.Max(longTip,(c[1].Y-c[0].Y)/.62f);}
        }
        Console.WriteLine($"pier and quay icicles: about {tips/4}, longest {longTip:0.00} m");
        var dice=new Random(5);var spots=new List<string>();
        while(spots.Count<40)
        {
            bool cove=spots.Count>=32;float e=cove?930+dice.Next(130):100+dice.Next(500),n=cove?80+dice.Next(250):150+dice.Next(570);
            if(IceStrait.Map.Clearance(IceStrait.P(e,n))>4)spots.Add($"[{e},{n}]");
        }
        File.WriteAllText(Path.Combine(dir,"points.json"),"["+string.Join(",",spots)+"]");
        using(var o=new BinaryWriter(File.Create(Path.Combine(dir,"mesh.bin"))))
        {
            o.Write(parts.Count);
            foreach(var q in parts)
            {
                o.Write(System.Text.Encoding.ASCII.GetBytes(q.Surface.PadRight(32).Substring(0,32)));o.Write(q.Points.Count);o.Write(1);
                bool full=q.Normals.Count>0;
                foreach(var p in q.Points){o.Write(p.X);o.Write(p.Y);o.Write(p.Z);}
                for(int i=0;i<q.Points.Count;i++){V n=full?q.Normals[i]:V.UnitY;o.Write(n.X);o.Write(n.Y);o.Write(n.Z);}
                for(int i=0;i<q.Points.Count;i++){UV t=full?q.Uv[i]:default;o.Write(t.X);o.Write(t.Y);}
            }
        }
        clock.Restart();
        foreach(string s in IceArt.Surfaces)
        {
            var m=new IceArt.Maps(s);int S=IceArt.Maps.Size,n=S*S*4;
            if(S!=1024||m.Colour.Length!=n||m.Normal.Length!=n||m.Mask.Length!=n){bad.Add("map size of "+s);continue;}
            // A seam shows as a jump across the border that is much larger than the usual step between neighbours.
            double edge=0,usual=0,mean=0;
            for(int i=0;i<S;i++)for(int k=0;k<3;k++)
            {
                edge+=Math.Abs(m.Colour[(i*S)*4+k]-m.Colour[(i*S+S-1)*4+k])+Math.Abs(m.Colour[i*4+k]-m.Colour[((S-1)*S+i)*4+k]);
                usual+=Math.Abs(m.Colour[(i*S+500)*4+k]-m.Colour[(i*S+501)*4+k])+Math.Abs(m.Colour[(500*S+i)*4+k]-m.Colour[(501*S+i)*4+k]);
            }
            for(int i=0;i<n;i+=4)mean+=Math.Pow((m.Colour[i]*.2126+m.Colour[i+1]*.7152+m.Colour[i+2]*.0722)/255,2.2);
            Console.WriteLine($"  map {s}: mean brightness {mean/(S*S):0.00} linear, border step {edge/(6*S):0.0} against {usual/(6*S):0.0} inside{(edge>2.5*usual+3*S?"  SEAM":"")}");
            if(edge>2.5*usual+3*S)bad.Add("seam in "+s);
            File.WriteAllBytes(Path.Combine(dir,s+".rgba"),m.Colour.Concat(m.Normal).Concat(m.Mask).ToArray());
        }
        foreach(var s in names)if(s!=IceArt.Lamp&&!IceArt.Surfaces.Contains(s))bad.Add("no maps for "+s);
        Console.WriteLine($"maps {clock.ElapsedMilliseconds} ms, unoptimised");
        foreach(var b in bad.Distinct())Console.WriteLine("FAIL "+b);
        Console.WriteLine(bad.Count==0?"ALL CHECKS PASS (back faces are counted with the pictures)":"CHECKS FAILED");return 0;
    }
}
