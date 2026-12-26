using System;
using System.Collections.Generic;
using System.Linq;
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
        // The Northbound follows every charted course under her own rudder, without touching a coast, the pier or an iceberg.
        static void IceStraitNorthbound()=>OnNorthbound(()=>
        {
            var map=IceStrait.Map;const float dt=Motor.Dt;
            foreach(V room in new[]{IceStrait.Cove,IceStrait.P(1560,780)})Check(map.Clearance(room)>25,"Too tight to turn round in");
            Check(new NorthboundShip().Context(0,Minnow.Icing.BoatIce.Rack,false,false,out _)==CrabJob.None,"Another prompt hides the tool rack");
            for(int r=0;r<IceStrait.Routes.Length;r++)foreach(bool home in new[]{false,true})
            {
                // Leaving, she goes straight ahead past the pier before she turns. A turn beside it swings her stern to within 2 m.
                V[] route=home?IceStrait.Routes[r].Reverse().ToArray():IceStrait.Routes[r].Prepend(Harbor.Berth).ToArray();
                if(!home)route[1]+=60*V.UnitZ;
                V at=route[0],go=V.Zero;                   // Middle of the boat, and her speed.
                V first=route[1]-route[0];
                float yaw=home?MathF.Atan2(first.X,first.Z):0,spin=0,least=99; // Heading and turn rate, radians. Least water beside the hull, metres.
                int next=1,ticks=0;V where=V.Zero;         // Turning point ahead, time, and where the least water was on the chart.
                for(;next<route.Length && ticks<50*900;ticks++)
                {
                    V fore=new V(MathF.Sin(yaw),0,MathF.Cos(yaw)),side=new V(fore.Z,0,-fore.X),to=route[next]-at;
                    if(to.Length()<25){next++;continue;}
                    float off=MathF.Atan2(V.Dot(to,side),V.Dot(to,fore)); // Where the next turning point lies, radians off the bow.
                    float rudder=Math.Clamp(3*off-4*spin,-1,1),throttle=MathF.Abs(off)>.5f?.35f:.8f;
                    float surge=V.Dot(go,fore),sway=V.Dot(go,side);
                    // The level forces of Vessel.Drive, as in NorthboundStability.
                    float turn=rudder*(surge+throttle*1.35f)*NorthboundHull.RudderForce/NorthboundHull.DryKg;
                    go+=(fore*(throttle*NorthboundHull.Thrust/NorthboundHull.DryKg+Hydro.Drag(surge)*NorthboundHull.DragScale)-side*(sway*(1.3f+.4f*MathF.Abs(sway))+turn))*dt;
                    spin+=(turn*NorthboundHull.SternArm-spin*NorthboundHull.YawDamping)/NorthboundHull.Inertia.Y*dt;spin*=1-.6f*dt;
                    at+=go*dt;yaw+=spin*dt;
                    if(ticks%10!=0)continue;
                    foreach(float z in new[]{-17f,-8,0,8,17})foreach(float x in new[]{-1f,1})
                    {
                        V edge=at+fore*z+side*(x*MathF.Max(0,NorthboundHull.HalfBeam(z)-.3f)); // A point on her side.
                        float gap=map.Clearance(edge);
                        if(gap<least){least=gap;where=IceStrait.EN(edge);}
                    }
                }
                Check(next==route.Length && least>5,$"{IceStrait.Names[r]} {(home?"home":"out")}: {least:F1} m to spare at {where}, {ticks/50} s");
            }
        });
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
            // Rods find the pollock by the pier, and never the herring or the bottom fish.
            int first=sea.Patch(sea.Groups[1].Center);
            Check(first==1 && sea.Groups[1].Species==StockKind.Pollock,"Pier head pollock");
            for(int i=map.Banks.Length+1;i<sea.Groups.Length;i++)Check(sea.Patch(sea.Groups[i].Center)<0,"Rod on net or bottom fish");
            foreach(var g in map.Bottom)Check(map.Depth(g.Point)>=12,"Too shallow for "+g.Name);
        }
        // The company game's switch moves every kit's fish here and back again.
        static void IceStraitRegion()
        {
            try
            {
                Region.Use(RegionId.IceStrait);
                Check(Region.Now.Code==IceStrait.Id && Region.Now.Open && Region.Now.From==4,"Region row");
                Check(!CrabGround.Here,"Gull Inlet's crab grounds");
                Check(Soundings.Depth(IceStrait.Cove)==IceStrait.Map.Depth(IceStrait.Cove) && Soundings.Leg(IceStrait.Routes[0][0],IceStrait.Routes[0][1]),"Depth and coast");
                var watch=new Watch();watch.EnableGrounds(83);
                Check(watch.Grounds.Groups.Length==1+IceStrait.Map.Banks.Length+IceStrait.Map.Herring.Length+IceStrait.Map.Bottom.Length,"Schools");
                Check(BottomGround.All==IceStrait.Map.Bottom && HerringGround.All==IceStrait.Map.Herring && Minnow.Banks.All==IceStrait.Map.Banks,"Grounds");
                // Seed 0 has no squall, so this is the steady wind alone.
                var clear=new StormFront(0,0);V open=IceStrait.P(1900,800);
                Check(!clear.Active && clear.Swell(open)==0 && clear.Sea(open)>.4f && clear.Sea(IceStrait.Cove)<.1f && clear.Rain(open)==0,$"Swell follows the shelter: {clear.Sea(open)} open, {clear.Sea(IceStrait.Cove)} in the cove");
            }
            finally{Region.Use(RegionId.GullInlet);}
            Check(new StormFront(0,0).Sea(V.Zero)==0,"Gull Inlet keeps its calm");
            // Offered from contract four, always with freezing weather, and never for crab.
            Contract[] Desks(int period)=>Enumerable.Range(0,60).SelectMany(n=>Contracts.Offers(Firm(n),period,4,600,x=>x==Installation.Heron))
                .Where(o=>o.Region==RegionId.IceStrait).ToArray(); // Ice Strait jobs on 60 desks. period: contract to be signed.
            var jobs=Desks(4);
            Check(Desks(3).Length==0 && jobs.Length>=30 && jobs.All(o=>o.Weather==TripWeather.Freezing && !CommercialHold.Live(o.Fish) && o.Fish!=MarketFish.Mackerel),"Ice Strait jobs "+jobs.Length);
        }
        // The drawn shore stays on the charted one, so nobody hits ice they cannot see or sails through a hill.
        static void IceStraitShapes()
        {
            var pieces=new IceArt().Pieces.Concat(new IceArt(true).Pieces).ToArray(); // The harbor and cove head, then the rest.
            int corners=pieces.Sum(p=>p.Points.Count);
            Check(corners>300000 && corners<1140000,$"Coast has {corners/3} triangles");
            float worst=-99,high=0;V where=V.Zero; // Farthest any drawn land reaches over open water, and the highest point.
            foreach(var piece in pieces)
            {
                Check(piece.Normals.Count==piece.Points.Count && piece.Uv.Count==piece.Points.Count && (piece.Surface==IceArt.Lamp || IceArt.Surfaces.Contains(piece.Surface)),"Piece "+piece.Surface);
                foreach(var p in piece.Points)
                {
                    high=MathF.Max(high,p.Y);
                    V c=IceStrait.EN(p);
                    if(p.Y<.3f || p.Y>12 || c.X<0 || c.Z<0 || c.X>IceStrait.Width || c.Z>IceStrait.Height)continue;
                    float gap=float.MaxValue;
                    foreach(var poly in IceStrait.Land)gap=MathF.Min(gap,BellWater.Gap(Fishery.Flat(p),poly));
                    if(gap>worst){worst=gap;where=c;}
                }
            }
            Check(worst<1.5f,$"The coast hangs {worst:F1} m over the water at {where}");
            // Corners of one triangle that take their texture from different layouts squeeze dozens of repeats into it, seen as stripes.
            int striped=0;                                // Trodden-snow edges with more than one repeat per half metre, slivers aside.
            foreach(var piece in pieces.Where(p=>p.Surface=="TroddenSnow"))
                for(int i=0;i<piece.Points.Count;i++)
                {
                    int j=i%3==2?i-2:i+1;                 // The triangle's next corner.
                    if((piece.Uv[i]-piece.Uv[j]).Length()>1+2*V.Distance(piece.Points[i],piece.Points[j]))striped++;
                }
            Check(striped==0,$"Trodden snow has {striped} striped edges");
            Check(high>60 && high<260,"Highest point "+high);
            for(int n=0;n<IceStrait.Land.Length;n++)
            {
                var wall=new List<V>();var top=new List<V>();
                IceCoast.Foot(n,wall,top);
                Check(wall.Count==6*IceStrait.Land[n].Length && top.Count==3*(IceStrait.Land[n].Length-2),"Foot "+n);
                for(int i=0;i<wall.Count;i+=3)
                {
                    // Unity draws and collides with the side a clockwise triangle faces.
                    V mid=(wall[i]+wall[i+1]+wall[i+2])/3,face=V.Normalize(V.Cross(wall[i+1]-wall[i],wall[i+2]-wall[i]));
                    Check(BellWater.Gap(Fishery.Flat(mid+face*.5f),IceStrait.Land[n])>0,"Wall faces inland "+n);
                }
                for(int i=0;i<top.Count;i+=3)Check(V.Cross(top[i+1]-top[i],top[i+2]-top[i]).Y>0,"Top faces down "+n);
            }
            for(int i=0;i<IceStrait.Bergs.Length;i++)
            {
                var b=IceStrait.Bergs[i];float wide=0,tall=0; // Reach at the waterline and height.
                var faces=IceCoast.Berg(i);
                foreach(var p in faces){tall=MathF.Max(tall,p.Y);if(p.Y<1)wide=MathF.Max(wide,Fishery.Flat(p).Length());}
                Check(wide<=b.Radius && wide>b.Radius*.8f && tall>b.Tall*.8f && tall<b.Tall*1.4f,$"Berg {i} is {wide:F1} by {tall:F1}");
                for(int s=0;s<360;s+=7)                   // The surf lies on the ice, and the ice doesn't lean back over the water.
                {
                    float a=s*MathF.PI/180,reach=IceStrait.BergReach(i,new V(MathF.Cos(a),0,MathF.Sin(a)));
                    Check(reach<=wide && reach>b.Radius*.8f,$"Berg {i} waterline {reach:F1} m at {s} degrees");
                }
                Check(faces.Where(p=>p.Y<0 && p.Y>-5).All(p=>Fishery.Flat(p).Length()>IceStrait.BergReach(i,Fishery.Flat(p))),$"Berg {i} has a gap under its edge");
            }
        }
    }
}
