#if ART
// Checks Astra's coast against the rules in request-round1.md. Prints one line per rule, with FAIL where it breaks one.
using System;using System.Linq;using System.Collections.Generic;using V=System.Numerics.Vector3;using Minnow;using static Minnow.BellWater;
static class Limits
{
    static void Say(bool good,string text)=>Console.WriteLine((good?"PASS ":"FAIL ")+text); // good: rule kept.
    public static void Check(BellArt art) // art: the coast to check.
    {
        var clock=System.Diagnostics.Stopwatch.StartNew();var again=new BellArt();double build=clock.Elapsed.TotalSeconds; // Second build and its time, seconds.
        var all=art.Pieces.Concat(art.Lighthouse).Concat(art.Buoys.SelectMany(b=>b)).ToList(); // Every piece.
        var twin=again.Pieces.Concat(again.Lighthouse).Concat(again.Buoys.SelectMany(b=>b)).ToList(); // The same from the second build.
        Say(all.Count==twin.Count&&all.Zip(twin,(a,b)=>a.Surface==b.Surface&&a.Points.SequenceEqual(b.Points)).All(x=>x),"same result twice");
        Say(build<2,$"build time {build:0.00} s (Debug)");
        Say(BellArt.Surfaces.Length<=24&&all.All(p=>p.Surface==BellArt.Lamp||BellArt.Surfaces.Contains(p.Surface)),$"{BellArt.Surfaces.Length} surfaces, all known");
        int count=all.Sum(p=>p.Points.Count)/3;Say(count<=350000,$"{count} triangles");
        foreach(var g in all.GroupBy(p=>p.Surface).OrderByDescending(g=>g.Sum(p=>p.Points.Count)))Console.WriteLine($"     {g.Key} {g.Sum(p=>p.Points.Count)/3}");
        Say(all.All(p=>p.Points.Count%3==0&&p.Normals.Count==p.Points.Count&&p.Uv.Count==p.Points.Count),"lists match");
        int thin=0,turned=0,wet=0,berth=0,apron=0,lane=0,reef=0;float far=0;V worst=default; // Broken triangles or points by rule; farthest point outside land, metres, and its place.
        var land=Land.Select(p=>p.Select(EN).ToArray()).ToArray();V rock=EN(Reef); // Chart outlines and the middle of the Teeth.
        foreach(var p in art.Pieces.Concat(art.Lighthouse))for(int i=0;i+2<p.Points.Count;i+=3)
        {
            V a=p.Points[i],b=p.Points[i+1],c=p.Points[i+2],n=V.Cross(b-a,c-a);if(!(n.LengthSquared()>1e-12f)){thin++;continue;}
            if(V.Dot(n,p.Normals[i]+p.Normals[i+1]+p.Normals[i+2])<=0)turned++;
            foreach(var q in new[]{a,b,c})
            {
                if(q.Z>283&&q.Z<317&&q.X>213.55f&&q.X<260)berth++;
                if(q.X>190.7f&&q.X<209&&q.Z>283.2f&&q.Z<316.8f&&q.Y>.75f&&q.Y<2.2f)apron++;
                if(q.X>198&&q.X<209&&q.Z>304.8f&&q.Z<307.2f&&q.Y>.75f&&q.Y<2.2f)lane++;
                if(q.Y<=.5f||q.X<0||q.Z<0||q.Z>Height||q.X>Width)continue;
                if(V.Distance(new V(q.X,0,q.Z),rock)<200){if(V.Distance(new V(q.X,0,q.Z),rock)>100)reef++;continue;}
                float g=land.Min(o=>Gap(new V(q.X,0,q.Z),o));if(g>3)wet++;if(g>far){far=g;worst=q;}
            }
        }
        Say(thin==0,$"empty triangles: {thin}");Say(turned==0,$"normals against the winding: {turned}");Say(wet==0,$"points over 3 m outside the shore: {wet}, farthest {far:0.0} m at {worst}");
        Say(reef==0,$"Teeth points over 100 m from the reef: {reef}");Say(berth==0,$"points in the berth: {berth}");Say(apron==0,$"points low on the apron: {apron}");Say(lane==0,$"points in the cart lane: {lane}");
        var near=new HashSet<(int,int)>(); // Square metres that hold a waterline.
        foreach(var p in art.Pieces)for(int i=0;i+2<p.Points.Count;i+=3){V a=p.Points[i],b=p.Points[i+1],c=p.Points[i+2];float lo=Math.Min(a.Y,Math.Min(b.Y,c.Y)),hi=Math.Max(a.Y,Math.Max(b.Y,c.Y));if(lo>0||hi<0)continue;V? from=null;for(int k=0;k<3;k++){V s=p.Points[i+k],t=p.Points[i+(k+1)%3];if((s.Y>0)==(t.Y>0))continue;V w=V.Lerp(s,t,-s.Y/(t.Y-s.Y));if(from is V start){int m=(int)V.Distance(start,w)+1;for(int j=0;j<=m;j++){V q=V.Lerp(start,w,(float)j/m);near.Add(((int)MathF.Floor(q.X),(int)MathF.Floor(q.Z)));}}from=w;}} // from: where the triangle first meets the water.
        int bare=0,shore=0;for(int o=0;o<land.Length;o++)for(int i=0;i<land[o].Length;i++){V a=land[o][i],b=land[o][(i+1)%land[o].Length];int m=(int)V.Distance(a,b);for(int j=0;j<m;j+=2){V q=V.Lerp(a,b,(float)j/m);if(q.X<1||q.Z<1||q.Z>Height-1||land.Where((_,x)=>x!=o).Any(x=>Gap(q,x)<0)||o==4&&q.X<140||q.X>208.45f&&q.X<214&&q.Z>=283&&q.Z<=317)continue;shore++;bool hit=false;for(int x=-3;x<=3&&!hit;x++)for(int z=-3;z<=3&&!hit;z++)hit=near.Contains(((int)MathF.Floor(q.X)+x,(int)MathF.Floor(q.Z)+z));if(!hit)bare++;}} // Shore points, and those without drawn ground at the water.
        Say(bare==0,$"shore points without rock or quay at the water: {bare} of {shore}");
        for(int s=0;s<2;s++){V c=rock+BellPassage.Foot(s);float top=0;foreach(var p in art.Pieces)foreach(var q in p.Points)if(V.Distance(new V(q.X,0,q.Z),c)<30)top=MathF.Max(top,q.Y);float want=s==0?42:28;Say(MathF.Abs(top-want)<want*.1f,$"{(s==0?"High":"Low")} tooth {top:0.0} m, wanted {want}");}
        string First(V eye,V to) // The surface that a straight look first meets.
        {
            V ray=V.Normalize(to-eye);float best=float.MaxValue;string hit="";
            void Try(string name,IList<V> f){for(int j=0;j<f.Count;j+=3){V u=f[j+1]-f[j],v=f[j+2]-f[j],p=V.Cross(ray,v);float d=V.Dot(u,p);if(MathF.Abs(d)<1e-7f)continue;V o=eye-f[j],q=V.Cross(o,u);float s=V.Dot(o,p)/d,t=V.Dot(ray,q)/d,l=V.Dot(v,q)/d;if(s<0||t<0||s+t>1||l<=0||l>=best)continue;best=l;hit=name+$" at {eye+ray*l}";}}
            foreach(var p in art.Pieces)Try(p.Surface,p.Points);foreach(var p in BellPort.Gear().Faces)Try("gear "+p.Key,p.Value);return hit;
        }
        foreach(float h in new[]{2.1f,2.7f}){foreach(float y in new[]{29.2f,33.2f})Console.WriteLine($"LOOK band {y} from {h}: {First(new V(393.43f,h,300),new V(154,y,315))}");Console.WriteLine($"LOOK gable from {h}: {First(new V(273.43f,h,300),new V(190,9.41f,293))}");}
    }
}
#endif
