using System;
using System.Collections.Generic;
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
            float berth=map.Depth(Harbor.Berth),sea=map.Depth(ChartedWater.P(1900,1400)); // Metres.
            Check(berth>5 && berth<9 && sea>25,"sea floor, berth "+berth+", ocean "+sea);
        }
        // Noio Bay as a region: closed until it has fish, and its reefs and sandbar stop a keel although nothing walls them off.
        static void NoioRegion()
        {
            var map=NoioBay.Map;var region=Region.Of(RegionId.NoioBay);
            Check(region.Code==NoioBay.Id && !region.Open && region.Fish.Count()==0,"closed, and the same name as its chart");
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
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
        // The floor that shows through the clear water is the one that stops a boat, the pieces are sound, and the budget holds.
        static void NoioGround()
        {
            var map=NoioBay.Map;int faces=0,under=0;              // Triangles in all, and corners compared with the chart.
            float worst=0;                                        // Largest gap between the drawn floor and the chart's, metres.
            foreach(var p in new NoioLand().Pieces)
            {
                Check(NoioLand.Surfaces.Contains(p.Surface),"unknown surface "+p.Surface);
                Check(p.Points.Count>0 && p.Points.Count%3==0 && p.Normals.Count==p.Points.Count && p.Uv.Count==p.Points.Count,"lists differ");
                Check(p.Points.Count<=65535,"a piece is too large for a mesh");
                faces+=p.Points.Count/3;
                for(int i=0;i<p.Points.Count;i+=3)
                {
                    V face=V.Cross(p.Points[i+1]-p.Points[i],p.Points[i+2]-p.Points[i]); // Unity shows the side that this points to.
                    Check(p.Surface!=NoioLand.Surfaces[1]?face.Y>0:V.Dot(face,p.Normals[i])>0,"a triangle of "+p.Surface+" faces the wrong way at "+ChartedWater.EN(p.Points[i]));
                }
                foreach(var n in p.Normals)Check(MathF.Abs(n.Length()-1)<.02f && n.Y>=0,"normal of "+p.Surface);
                if(p.Surface!=NoioLand.Surfaces[0])continue;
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
            Check(under>50000 && worst<.05f,"the drawn floor is not the charted one");
            Check(faces>50000 && faces<=200000,"scenery of "+faces+" triangles");
            foreach(var surface in NoioLand.Surfaces)
            {
                var maps=new NoioLand.Maps(surface);              // The texture as the scene generator writes it.
                Check(maps.Colour.Length==maps.Mask.Length && maps.Colour.Length==maps.Normal.Length && maps.Colour.Take(4000).Any(b=>b!=maps.Colour[0]),surface+" is one flat color");
            }
        }
    }
}
