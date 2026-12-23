using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // The Sounding's map: a boat fits at the berth and along every named route, with enough water under it.
        static void SoundingChart()
        {
            Check(SoundingWater.Clearance(Harbor.Berth)>10 && SoundingWater.Clearance(SoundingWater.P(20,20))<0,"Berth or land");
            Check(SoundingWater.Names.Length==SoundingWater.Routes.Length,"Route names");
            for(int r=0;r<SoundingWater.Routes.Length;r++)
            {
                var route=SoundingWater.Routes[r]; // Turns of one route, world metres.
                for(int i=1;i<route.Length;i++)
                {
                    int steps=(int)V.Distance(route[i-1],route[i])+1; // One check a metre.
                    for(int s=0;s<=steps;s++)
                    {
                        V p=V.Lerp(route[i-1],route[i],(float)s/steps);
                        float gap=SoundingWater.Clearance(p),deep=SoundingWater.Depth(p); // Open water beside the boat and under it, metres.
                        Check(gap>9,SoundingWater.Names[r]+" is blocked before turn "+i+", gap "+gap);
                        Check(deep>4,SoundingWater.Names[r]+" is too shallow before turn "+i+", depth "+deep);
                    }
                }
            }
            // The measured floor: a harbor of some 8 m, and deep water in the bay.
            float harbor=SoundingWater.Depth(Harbor.Berth),bay=SoundingWater.Depth(SoundingWater.P(1900,1400));
            Check(harbor>5 && harbor<12 && bay>100,"Sea floor, harbor "+harbor+", bay "+bay);
        }
        // The Sounding as a region: water that stops and floats a boat, grounds the crew can reach, fish, and offers from contract six.
        static void SoundingRegion()
        {
            var map=SoundingMap.Map;
            Check(Region.Of(RegionId.TheSounding).Code==SoundingMap.Id && !Region.Of(RegionId.TheSounding).Open,"closed, and the same name as its chart");
            try
            {
                Region.Use(RegionId.TheSounding);
                Check(Soundings.Depth(Harbor.Berth)>4 && !Region.Shoal(Harbor.Berth),"berth");
                Check(map.Depth(ChartedWater.P(300,1100))<1 && map.Clearance(ChartedWater.P(300,1100))>25,"mud flats are open but shallow");
                Check(Shoals.Touches(NavHull(ChartedWater.P(300,1100)),Soundings.Depth,out _),"the mud holds a keel");
                foreach(var route in SoundingWater.Routes)for(int i=1;i<route.Length;i++)Check(map.Leg(route[i-1],route[i],9),"a clear way out");
                foreach(var land in map.Land)WalkShore(map.Clearance,land);
                foreach(var goal in new[]{ChartedWater.P(700,300),ChartedWater.P(1300,100),ChartedWater.P(1300,1700),ChartedWater.P(2200,800)})
                    SailAt(map.Clearance,map.Bare,ChartedWater.P(1100,600),goal);
                // Every ground is deep, clear of land, and at most one turn away from the harbor's mouth.
                V mouth=SoundingWater.Routes[1][3]; // Where the way out reaches the bay.
                void Reach(V p,string name,float room,float deep)
                {
                    float depth=map.Depth(p); // Metres of water there.
                    Check(map.Clearance(p)>room && depth>deep && depth<65 && map.Leg(mouth,p),"no way to "+name+", depth "+depth+", room "+map.Clearance(p));
                }
                foreach(var g in map.Bottom)Reach(g.Point,g.Name,80,30);
                foreach(var g in map.Herring)Reach(g.Point,g.Name,60,25);
                foreach(var b in map.Banks)Reach(b.Point,b.Name,40,15);
                var w=new Watch();w.StartTrip(5);w.FitLine(true);w.EnableGrounds(5);
                Check(w.Grounds.Groups.Count(g=>g.Species==StockKind.Cod)==3 && w.Grounds.Groups.Count(g=>g.Species==StockKind.Halibut)==2 &&
                    w.Grounds.Groups.Count(g=>g.Species==StockKind.Herring)==4,"schools");
            }
            finally{Region.Use(RegionId.GullInlet);}
            AllOpen(()=>
            {
                Contract[] Desk(int period)=>Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),period,4,600,x=>x==Installation.LineKit)).ToArray();
                Check(Desk(5).All(c=>c.Region!=RegionId.TheSounding) && Desk(6).Count(c=>c.Region==RegionId.TheSounding)>=20,"offered from contract six");
            });
        }
        // The scenery stands on what the chart knows, its lists match, and the budget holds.
        static void SoundingScenery()
        {
            int faces=0; // Triangles in all.
            void Part(string surface,string[] known,System.Collections.Generic.List<V> points,System.Collections.Generic.List<V> normals,int uv)
            {
                Check(known.Contains(surface),"unknown surface "+surface);
                Check(points.Count%3==0 && normals.Count==points.Count && uv==points.Count,"lists differ");
                faces+=points.Count/3;
                foreach(var p in points)
                    if(p.Y>.5f && p.Y<4 && SoundingWater.Clearance(p)>1.5f)throw new Exception("scenery over open water "+ChartedWater.EN(p));
                foreach(var n in normals)Check(Math.Abs(n.Length()-1)<.02f,"normal of "+surface);
            }
            foreach(var p in new SoundingArt().Pieces)Part(p.Surface,SoundingArt.Surfaces.Append(SoundingArt.Lamp).ToArray(),p.Points,p.Normals,p.Uv.Count);
            foreach(var p in new SoundingLand().Pieces)Part(p.Surface,SoundingLand.Surfaces.Append(SoundingArt.Lamp).ToArray(),p.Points,p.Normals,p.Uv.Count);
            Check(faces>250000 && faces<=430000,"scenery of "+faces+" triangles");
            Check(SoundingArt.Surfaces.Concat(SoundingLand.Surfaces).Distinct().Count()==SoundingArt.Surfaces.Length+SoundingLand.Surfaces.Length,"two surfaces share a name");
        }
    }
}
