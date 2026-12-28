using System;
using System.Linq;
using V=System.Numerics.Vector3;

namespace Minnow
{
    public static partial class Scenarios
    {
        // The ground a job names holds that fish on real days, and the chart shows it together with the dock.
        static void JobGrounds()
        {
            var before=Region.Now.Id; // The region to go back to.
            try
            {
                foreach(var place in Region.All)foreach(var fish in place.Fish)
                {
                    Region.Use(place.Id);
                    var used=new System.Collections.Generic.HashSet<string>(); // Grounds the jobs of this fish name.
                    for(int days=Contracts.Shortest;days<=Contracts.Longest;days++)foreach(var sky in place.Weather)
                    {
                        var job=new Contract(place.Id,fish,days,1000,sky,ThreatKind.None);
                        string tag=$"{fish} at {place.Name}, {days} days"; // For the messages.
                        Check(JobChart.Pick(job) is JobSpot,"no ground for "+tag);
                        var spot=JobChart.Pick(job).Value;used.Add(spot.Name);
                        Check(Soundings.Depth(spot.Point)>9,$"{spot.Name} is too shallow for {tag}");
                        // How the generator writes the target must not move the ground.
                        Check(JobChart.Pick(new Contract(place.Id,fish,days,0,sky,ThreatKind.None)).Value.Point==spot.Point,"target moved "+tag);
                        if(CommercialHold.Live(fish)){Check(CrabGround.All.Any(g=>g.Point==spot.Point),"crab ground");continue;}
                        var kind=fish==MarketFish.Skipjack?Heron.PoleRig.Skipjack:fish==MarketFish.Tuna?TunaGround.Kind:fish==MarketFish.Salmon?SalmonRun.Kind:fish==MarketFish.Squid?SquidGround.Kind:fish==MarketFish.Shrimp?ShrimpGround.Kind:fish==MarketFish.Scallop?ScallopGround.Kind:fish==MarketFish.Mackerel?StockKind.Mackerel:fish==MarketFish.Pollock?StockKind.Pollock:fish==MarketFish.Herring?StockKind.Herring:fish==MarketFish.Cod?StockKind.Cod:StockKind.Halibut;
                        const int days20=20; // Real days to count over.
                        float near=0;        // Fish of that kind within 60 m of the ground, all days together.
                        for(int seed=0;seed<days20;seed++)
                        {
                            var sea=fish==MarketFish.Scallop?new Population(seed).WithScallops():place.Id!=RegionId.GullInlet?Region.Water.Open(seed):fish==MarketFish.Herring?Population.WithHerring(seed):fish==MarketFish.Shrimp?new Population(seed).WithShrimp():fish==MarketFish.Squid?new Population(seed).WithSquid():fish==MarketFish.Tuna?new Population(seed).WithTuna():new Population(seed,true);
                            near+=sea.Groups.Skip(1).Where(s=>s.Species==kind && Inlet.Range(s.Center,spot.Point)<60).Sum(s=>s.Stock);
                        }
                        near/=days20;
                        Check(near>=.7f*spot.Fish && near>=(fish==MarketFish.Tuna?TunaRig.Limit:12),$"{spot.Name} promises {spot.Fish:F0} but holds {near:F0} for {tag}");
                    }
                    Check(used.Count>1 || JobChart.Spots(new Contract(place.Id,fish,2,0,TripWeather.Fair,ThreatKind.None)).Length<3,"every job goes to "+used.First());
                }
                Check(JobChart.Pick(Contract.Classic(0)).Value.Name=="Lamp run","the first job starts close to the dock");
            }
            finally{Region.Use(before);}
        }
        static void JobChartPicture()
        {
            foreach(var place in Region.All)foreach(var fish in place.Fish)
            {
                var job=new Contract(place.Id,fish,3,1000,place.Weather[0],ThreatKind.None);
                const float wide=1600,high=900,top=66,right=440; // The page and what the menu covers, as in SeaTrial.Jobs.cs.
                var chart=new JobChart(job,wide,high,top,right,.5f);
                foreach(var p in new[]{Harbor.Berth,JobChart.Pick(job).Value.Point})
                {
                    var (x,y)=chart.At(p);
                    Check(x>60 && x<wide-right-60 && y>top+60 && y<high-60,$"off the chart: {fish} at {place.Name}");
                }
                // The stamp on the postcard is a small chart of its own. The ring, 48 round, has to fit on it.
                var stamp=new JobChart(job,360,452,0,0,.25f,false);
                Check(stamp.Depths.Count==0,"numbers on the stamp");
                foreach(var p in new[]{Harbor.Berth,JobChart.Pick(job).Value.Point})
                {
                    var (x,y)=stamp.At(p);
                    Check(x>50 && x<310 && y>50 && y<402,$"off the stamp: {fish} at {place.Name}");
                }
                // The picture is of this region: land is sand coloured and deep water is paper, at the places the game has them.
                int Red(V p){var (x,y)=chart.At(p);return chart.Pixels[4*((chart.H-1-(int)(y/2))*chart.W+(int)(x/2))];}
                Check(chart.Pixels.Length==4*chart.W*chart.H && chart.Depths.Count>30 && Red(JobChart.Pick(job).Value.Point)<0xFF,"picture");
                // Each depth number is in the picture as the game draws it: near its middle some pixel is darker than any depth line.
                if(place.Id==RegionId.GullInlet && fish==MarketFish.Mackerel)
                {
                    var large=new JobChart(job,wide,high,top,right,1.5f); // Three pixels to two page units.
                    foreach(var depth in large.Depths.Where(d=>d.X<wide-10 && d.Y<high-10)) // The last row and column can be off the page.
                    {
                        int dark=255;                                    // Red of the darkest pixel within 8 page units.
                        for(int u=-12;u<=12;u++)for(int v=-12;v<=12;v++)
                        {
                            int px=(int)(depth.X*1.5f)+u,py=(int)(depth.Y*1.5f)+v; // Pixel from the top left.
                            if(px>=0 && px<large.W && py>=0 && py<large.H)dark=Math.Min(dark,large.Pixels[4*((large.H-1-py)*large.W+px)]);
                        }
                        Check(dark<0x60,$"no number {depth.Metres} on the chart");
                    }
                }
                // The course is drawn only where the boat can really go straight: the first job yes, through the needles no.
                if(place.Id==RegionId.GullInlet && fish==MarketFish.Mackerel)Check(chart.Straight(JobChart.Pick(Contract.Classic(0)).Value.Point),"no course to the first job");
                if(place.Id==RegionId.NeedleSound && fish==MarketFish.Cod)Check(!chart.Straight(JobChart.Spots(job).First(s=>s.Name=="Island trench").Point),"a course over a rock");
                Check(Math.Abs(Red(Harbor.Berth-V.UnitX*45)-0xE8)<12,"no land behind the dock in "+place.Name);
            }
        }
    }
}
