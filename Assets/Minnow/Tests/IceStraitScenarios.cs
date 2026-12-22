using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        static void IceStraitChart()
        {
            var map=IceStrait.Map;
            Check(map.Clearance(Harbor.Berth)>10 && map.Clearance(IceStrait.P(20,20))<0,"Berth or land");
            for(int r=0;r<IceStrait.Routes.Length;r++)
            {
                var route=IceStrait.Routes[r];
                for(int i=1;i<route.Length;i++)
                    Check(map.Leg(route[i-1],route[i],9),IceStrait.Names[r]+" is blocked at turn "+i);
            }
            Check(!map.Leg(IceStrait.P(800,320),IceStrait.P(800,850)),"Sailed over Anvil Island");
            foreach(var b in IceStrait.Bergs)
                Check(map.Clearance(b.Point)<0 && map.Depth(b.Point+V.UnitX*(b.Radius+12))>6,"Berg away from open water");
            float deepest=0;
            for(int e=5;e<IceStrait.Width;e+=20)for(int n=5;n<IceStrait.Height;n+=20)
            {
                V p=IceStrait.P(e,n);
                float depth=map.Depth(p);
                deepest=System.Math.Max(deepest,depth);
                Check(depth>0==map.Clearance(p)>0,"Depth on land");
            }
            Check(deepest>45 && deepest<58,"Trench depth "+deepest);
        }
        static void IceStraitShelter()
        {
            var map=IceStrait.Map;
            Check(map.Exposure(IceStrait.Cove)<.3f,"Cove "+map.Exposure(IceStrait.Cove));
            Check(map.Exposure(IceStrait.P(1560,780))==1 && map.Exposure(IceStrait.P(1700,980))==1,"Open mouth");
            float Mean(V[] route) // Average exposure along a route, sampled every ten metres.
            {
                float sum=0;int count=0;
                for(int i=1;i<route.Length;i++)
                    for(float d=0,length=V.Distance(route[i-1],route[i]);d<length;d+=10){sum+=map.Exposure(V.Lerp(route[i-1],route[i],d/length));count++;}
                return sum/count;
            }
            float south=Mean(IceStrait.Routes[0]),north=Mean(IceStrait.Routes[1]);
            Check(north>south+.2f,$"South {south} north {north}");
            float longer=BellWater.Distance(IceStrait.Routes[0])-BellWater.Distance(IceStrait.Routes[1]); // Extra metres for the safe way.
            Check(longer>50,"South is only longer by "+longer);
        }
        static void IceStraitFish()
        {
            var map=IceStrait.Map;
            var sea=map.Open(83);var again=map.Open(83);
            var samples=new FishSample[32];
            for(int tick=0;tick<3000;tick++)
            {
                if(tick%500==0)
                    for(int i=1;i<sea.Groups.Length;i++)
                    {
                        var s=sea.Groups[i];
                        Check(s.Center==again.Groups[i].Center,"Same seed, other fish");
                        Check(map.Clearance(s.Center)>s.Radius*1.42f,"School "+i+" ashore");
                        int n=sea.Query(i,sea.Tick,samples,out _);
                        for(int k=0;k<n;k++)Check(samples[k].Depth>.5f && samples[k].Depth<map.Depth(samples[k].Point),"Fish in the seabed");
                    }
                sea.Advance(Harbor.Berth,0,0);again.Advance(Harbor.Berth,0,0);
            }
            // Rods find the mackerel by the pier, and never the herring or the bottom fish.
            int first=sea.Patch(sea.Groups[1].Center);
            Check(first==1 && sea.Groups[1].Species==StockKind.Mackerel,"Pier head mackerel");
            for(int i=map.Banks.Length+1;i<sea.Groups.Length;i++)Check(sea.Patch(sea.Groups[i].Center)<0,"Rod on net or bottom fish");
            foreach(var g in map.Bottom)Check(map.Depth(g.Point)>=12,"Too shallow for "+g.Name);
        }
        // The company game's switch moves every kit's fish here and back again.
        static void IceStraitRegion()
        {
            try
            {
                Region.Use(RegionId.IceStrait);
                Check(Region.Now.Code==IceStrait.Id && !Region.Now.Open && Region.Now.From==4,"Region row");
                Check(Soundings.Depth(IceStrait.Cove)==IceStrait.Map.Depth(IceStrait.Cove) && Soundings.Leg(IceStrait.Routes[0][0],IceStrait.Routes[0][1]),"Depth and coast");
                var watch=new Watch();watch.EnableGrounds(83);
                Check(watch.Grounds.Groups.Length==1+IceStrait.Map.Banks.Length+IceStrait.Map.Herring.Length+IceStrait.Map.Bottom.Length,"Schools");
                Check(BottomGround.All==IceStrait.Map.Bottom && HerringGround.All==IceStrait.Map.Herring && Minnow.Banks.All==IceStrait.Map.Banks,"Grounds");
            }
            finally{Region.Use(RegionId.GullInlet);}
        }
    }
}
