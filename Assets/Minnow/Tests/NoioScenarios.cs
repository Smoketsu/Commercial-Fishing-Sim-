using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // Noio Bay's map: a boat fits at the berth and along every named route, with enough water under it.
        static void NoioChart()
        {
            var map=NoioBay.Map;
            Check(map.Clearance(Harbor.Berth)>10 && map.Clearance(ChartedWater.P(1400,8))<0,"berth or land");
            Check(NoioBay.Names.Length==NoioBay.Routes.Length && NoioBay.Names.Length==9,"route names");
            for(int r=0;r<NoioBay.Routes.Length;r++)
            {
                var route=NoioBay.Routes[r];                     // Turns of one route, world metres.
                Check(V.Distance(route[0],Harbor.Berth)<60,NoioBay.Names[r]+" does not start at the berth");
                for(int i=1;i<route.Length;i++)
                {
                    int steps=(int)V.Distance(route[i-1],route[i])+1; // One check a metre.
                    for(int s=0;s<=steps;s++)
                    {
                        V p=V.Lerp(route[i-1],route[i],(float)s/steps);
                        float gap=map.Clearance(p),deep=map.Depth(p); // Open water beside the boat and under it, metres.
                        Check(gap>9,NoioBay.Names[r]+" is blocked before turn "+i+", gap "+gap);
                        Check(deep>4.5f,NoioBay.Names[r]+" is too shallow before turn "+i+", depth "+deep);
                    }
                }
            }
            foreach(var reef in NoioBay.Breakers)foreach(var p in reef)foreach(var route in NoioBay.Routes)for(int i=1;i<route.Length;i++)
                Check(BellWater.Gap(p,new[]{route[i-1],route[i]})>40,"waves break on a way out at "+ChartedWater.EN(p));
            float berth=map.Depth(Harbor.Berth),sea=map.Depth(ChartedWater.P(1900,1400)); // Metres.
            Check(berth>5 && berth<9 && sea>25,"sea floor, berth "+berth+", ocean "+sea);
        }
        // Noio Bay as a region: open from contract eight, and its reefs and sandbar stop a keel although nothing walls them off.
        static void NoioRegion()
        {
            var map=NoioBay.Map;var region=Region.Of(RegionId.NoioBay);
            Check(region.Code==NoioBay.Id && region.Open && region.From==8 && region.Fish.SequenceEqual(new[]{MarketFish.Skipjack}),"open from contract eight, and the same name as its chart");
            try
            {
                Region.Use(RegionId.NoioBay);
                Check(!Region.Shoal(Harbor.Berth) && !Shoals.Touches(NavHull(Harbor.Berth),Soundings.Depth,out _),"afloat at the berth");
                int shallow=0,held=0;                             // Places far from any shore with under half a metre of water, and those that hold a keel.
                for(int e=20;e<ChartedWater.Width;e+=20)for(int n=20;n<ChartedWater.Height;n+=20)
                {
                    V p=ChartedWater.P(e,n);
                    if(map.Clearance(p)<25 || map.Depth(p)>.5f)continue;
                    shallow++;if(Shoals.Touches(NavHull(p),Soundings.Depth,out _))held++;
                }
                Check(shallow>50 && held==shallow,$"{held} of {shallow} reef and sandbar places hold a keel");
                foreach(var land in map.Land)WalkShore(map.Clearance,land);
                var squall=new StormFront(StormFront.PracticeSeed,0); // Any squall: only the shelter counts here.
                foreach(var (e,n,low,high) in new[]{(225f,300f,0f,0f),(420f,400f,.1f,.25f),(455f,980f,.1f,.25f),(1580f,820f,1f,1f),(1880f,330f,1f,1f)}) // Berth, lagoon twice, outside twice, and what may reach them.
                    Check(squall.Exposure(ChartedWater.P(e,n))>=low && squall.Exposure(ChartedWater.P(e,n))<=high,$"a squall reaches ({e}, {n}) with {squall.Exposure(ChartedWater.P(e,n)):0.00}");
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        // No job in a region without fish gets in, whether it is the current one or a finished one, from a save, a copy or what a host tells a guest.
        static void NoioJobs()
        {
            string file=Path.Combine(Path.GetTempPath(),"Minnow-"+Guid.NewGuid().ToString("N")); // Throwaway save.
            var bay=Region.Of(RegionId.NoioBay);var fish=bay.Fish;
            bool Reads(Action read){try{read();return true;}catch(InvalidDataException){return false;}} // Whether the record is accepted.
            try
            {
                bay.Fish=Array.Empty<MarketFish>();
                foreach(bool finished in new[]{false,true})      // Change the finished job, or the current one.
                foreach(var (place,fine) in new[]{(RegionId.BellBank,true),(RegionId.NoioBay,false)}) // fine: a job there is accepted.
                {
                    var p=Open(file);
                    while(p.Book.Trade==null || !p.Book.Continue)Work(p);
                    Check(p.Depart(1,p.Book.Revision),"sails "+p.Error);
                    var c=finished?p.Book.Trade.signed[0]:p.Book.Contract; // The job as it was signed.
                    var moved=new Contract(place,c.Fish,c.Days,c.Target,c.Weather,ThreatKind.None);
                    if(finished)p.Book.Trade.signed[0]=moved;else p.Book.signed=moved;
                    string job=(finished?"finished":"current")+" job in "+place;
                    Check(Reads(()=>PortCodec.ReadReport(PortCodec.Report(p.Book)))==fine,"a guest's report, "+job);
                    Check(Reads(()=>PortCodec.Copy(p.Book))==fine,"a copy, "+job);
                    p.Book.Generation++;p.Book.Trade.CommitId=Guid.NewGuid();
                    Check(Reads(()=>{PortCodec.Save(file,p.Book);PortCodec.Load(file);})==fine,"a save, "+job);
                    foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);
                }
            }
            finally{bay.Fish=fish;foreach(string end in new[]{"",".lock",".new"})File.Delete(file+end);}
        }
        // The floor that shows through the clear water is the one that stops a boat, the pieces are sound, and the budget holds.
        static void NoioGround()
        {
            var map=NoioBay.Map;int faces=0,under=0;              // Triangles in all, and corners compared with the chart.
            int seen=0,deeper=0;                                  // Places inside shallow triangles, and those drawn over 30 cm deeper than a keel finds them.
            float worst=0;                                        // Largest gap between the drawn floor and the chart's, metres.
            foreach(var p in new NoioLand().Pieces)
            {
                Check(NoioLand.Surfaces.Contains(p.Surface) || p.Surface==SoundingArt.Lamp,"unknown surface "+p.Surface);
                Check(p.Points.Count>0 && p.Points.Count%3==0 && p.Normals.Count==p.Points.Count && p.Uv.Count==p.Points.Count,"lists differ");
                faces+=p.Points.Count/3;
                for(int i=0;i<p.Points.Count;i+=3)
                {
                    V face=V.Cross(p.Points[i+1]-p.Points[i],p.Points[i+2]-p.Points[i]); // Unity shows the side that this points to.
                    Check(p.Surface=="Ground" || p.Surface=="Ridge"?face.Y>0:V.Dot(face,p.Normals[i])>0,"a triangle of "+p.Surface+" faces the wrong way at "+ChartedWater.EN(p.Points[i]));
                }
                foreach(var n in p.Normals)Check(MathF.Abs(n.Length()-1)<.02f && (n.Y>=0 || p.Surface!="Ground" && p.Surface!="Ridge"),"normal of "+p.Surface);
                if(p.Surface!=NoioLand.Surfaces[0])continue;
                for(int i=0;i<p.Points.Count;i+=3)foreach(var q in new[]{(p.Points[i]+p.Points[i+1]+p.Points[i+2])/3,(p.Points[i]+p.Points[i+1])/2,(p.Points[i+1]+p.Points[i+2])/2,(p.Points[i+2]+p.Points[i])/2})
                {
                    V c=ChartedWater.EN(q);
                    if(c.X<0 || c.Z<0 || c.X>ChartedWater.Width || c.Z>ChartedWater.Height || map.Clearance(q)<1 || map.Depth(q)>3.5f)continue;
                    seen++;if(-q.Y>map.Depth(q)+.3f)deeper++;
                }
                foreach(var q in p.Points)
                {
                    V c=ChartedWater.EN(q);
                    if(c.X<0 || c.Z<0 || c.X>ChartedWater.Width || c.Z>ChartedWater.Height || map.Clearance(q)<=0)continue;
                    under++;worst=MathF.Max(worst,MathF.Abs(map.Depth(q)+q.Y));
                }
            }
            Console.WriteLine($"      Noio Bay: {faces} triangles, floor within {worst:0.00} m of the chart at {under} corners");
            float High(string surface)=>new NoioLand().Pieces.Where(p=>p.Surface==surface).SelectMany(p=>p.Points).Max(q=>q.Y);
            float peak=High("Ridge");                             // The real crest behind the bay is some 850 m high.
            Check(peak>780 && peak<880,"the mountains are "+peak+" m high");
            var kit=new NoioLand();
            foreach(var lamp in kit.Lamps)Check(map.Clearance(lamp.At)<0 && lamp.At.Y>2 && MathF.Abs(lamp.Out.Length()-1)<.01f,"a lamp hangs over the water at "+ChartedWater.EN(lamp.At));
            // Nothing in the harbor hangs over open water, except the boats and the marks, which hulls stop at, and what stands out from the pier's face by a hand.
            foreach(var p in kit.Pieces.Where(p=>p.Surface=="Kit"))foreach(var q in p.Points)
                Check(map.Clearance(q)<1.5f || q.Y<0,"something stands in open water at "+ChartedWater.EN(q));
            Check(seen>40000 && deeper<seen/200,$"{deeper} of {seen} shallow places look deeper than they are");
            Check(under>50000 && worst<.05f,"the drawn floor is not the charted one");
            Check(faces>50000 && faces<=260000,"scenery of "+faces+" triangles");
            foreach(var surface in NoioLand.Surfaces)
            {
                var maps=new NoioLand.Maps(surface);              // The texture as the scene generator writes it.
                Check(maps.Colour.Length==maps.Mask.Length && maps.Colour.Length==maps.Normal.Length && Enumerable.Range(4,3996).Any(b=>b%4<3 && maps.Colour[b]!=maps.Colour[b%4]),surface+" is one flat color");
            }
        }
    }
}
